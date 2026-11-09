"""
PDFSearch web application.

    python app.py            → http://127.0.0.1:5055

Routes
    /                      search form and results
    /export.csv            current results as CSV
    /view/<doc>/<page>     open the PDF in the bundled PDF.js viewer at that page, hits highlighted
    /pdf/<doc>/<name>      raw PDF (served to the viewer)
    /page/<page_id>        plain-text view of one indexed page with matches marked
    /open/<doc>            open the PDF in the desktop default application (e.g. Nitro)
    /reveal/<doc>          show the file in the file manager (Explorer / Finder)
    /reindex (POST)        run the indexer in the background; /status reports progress

Served on a shared machine (server/ on the UniMelb VM) the same module runs under gunicorn with
SCRIPT_NAME=/pdfsearch and "server": true in config.json; see server/README-SERVER.md.
"""
from __future__ import annotations

import csv
import html
import io
import os
import sqlite3
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from urllib.parse import quote

from flask import (Flask, Response, abort, g, jsonify, redirect, render_template,
                   request, send_file, url_for)

from indexer import connect, load_config, run_index
from query import parse
from search import QueryError, page_text_highlighted, search, to_html, tokenize_like_index
from version import __version__

HERE = Path(__file__).resolve().parent          # app\
ROOT = HERE.parent                                # program folder
app = Flask(__name__, template_folder=str(HERE / "templates"), static_folder=str(HERE / "static"))
CFG = load_config()
app.config["TEMPLATES_AUTO_RELOAD"] = True   # edits to templates/ show on the next page load
# Server mode ("server": true in config.json, set by server/remote_setup.sh on the VM): the program is
# reached over the network, so anything that acts on the host's desktop (open in app, show in folder)
# is hidden from the pages and refused by the routes. Everything else is unchanged.
SERVER_MODE = bool(CFG.get("server"))

# --------------------------------------------------------------------------- #
# Database per request
# --------------------------------------------------------------------------- #
def db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = connect(CFG["db_path"])
    return g.db


@app.context_processor
def inject_stats():
    # Every template gets the index statistics and the program version.
    try:
        return {"stats": index_stats(), "version": __version__, "server_mode": SERVER_MODE}
    except sqlite3.Error:
        return {"stats": None, "version": __version__, "server_mode": SERVER_MODE}


@app.teardown_appcontext
def close_db(_exc):
    con = g.pop("db", None)
    if con is not None:
        con.close()


def index_stats() -> dict:
    con = db()
    docs, pages = con.execute("SELECT COUNT(*), COALESCE(SUM(npages),0) FROM docs").fetchone()
    last = con.execute("SELECT value FROM meta WHERE key='last_indexed'").fetchone()
    issues = con.execute("SELECT COUNT(*) FROM issues").fetchone()[0]
    rebuild = con.execute("SELECT value FROM meta WHERE key='rebuild_started'").fetchone()
    return {
        "docs": docs, "pages": pages, "issues": issues,
        "last_indexed": time.strftime("%d %b %Y %H:%M", time.localtime(float(last[0]))) if last else "never",
        # An unfinished rebuild (started, then interrupted): the index covers only part of the collection
        "rebuild_incomplete": (time.strftime("%d %b %Y %H:%M", time.localtime(float(rebuild[0])))
                               if rebuild and not INDEX_STATE["running"] else None),
        "roots": CFG["roots"],
        "program_dir": str(ROOT),
        "db_path": CFG["db_path"],
    }


# --------------------------------------------------------------------------- #
# Background re-indexing
# --------------------------------------------------------------------------- #
INDEX_STATE = {"running": False, "kind": "", "started": "", "done": 0, "total": 0, "current": "", "result": None, "error": None}


def _reindex(rebuild: bool, ocr: bool):
    width = [0]

    def progress(done, total, path, result, pages):
        INDEX_STATE.update(done=done, total=total, current=os.path.basename(path))
        if result != "skipped":
            width[0] = max(width[0], len(str(total)))
            stamp = time.strftime("%H:%M:%S")
            label = {"added": "indexed", "updated": "re-indexed", "failed": "FAILED "}[result]
            print(f"{stamp}  [{done:>{width[0]}}/{total}]  {label:10s} {os.path.basename(path)}"
                  + (f"  ({pages} pages)" if result != "failed" else "  -> see Issues"), flush=True)

    try:
        kind = "Rebuild from scratch" if rebuild else ("Update with OCR" if ocr else "Update index")
        INDEX_STATE.update(running=True, kind=kind, started=time.strftime("%H:%M"), result=None, error=None, done=0, total=0)
        print(f"\n{time.strftime('%H:%M:%S')}  Index {'rebuild' if rebuild else 'update'}"
              f"{' with OCR' if ocr else ''} started over {'; '.join(CFG['roots'])}", flush=True)
        r = run_index(CFG, rebuild=rebuild, force_ocr=ocr, progress=progress)
        INDEX_STATE["result"] = r
        print(f"{time.strftime('%H:%M:%S')}  Done in {r['seconds']}s: {r['added']} added, {r['updated']} updated, "
              f"{r['skipped']} unchanged, {r['removed']} removed, {r['failed']} failed (of {r['total']} files).\n",
              flush=True)
    except Exception as exc:  # noqa: BLE001
        INDEX_STATE["error"] = str(exc)
        print(f"{time.strftime('%H:%M:%S')}  Indexing FAILED: {exc}", flush=True)
    finally:
        INDEX_STATE["running"] = False


@app.post("/reindex")
def reindex():
    if not INDEX_STATE["running"]:
        t = threading.Thread(target=_reindex,
                             args=(request.form.get("rebuild") == "1", request.form.get("ocr") == "1"),
                             daemon=True)
        t.start()
    return redirect(url_for("home"))


@app.get("/status")
def status():
    return jsonify(dict(INDEX_STATE, version=__version__))


# --------------------------------------------------------------------------- #
# Search
# --------------------------------------------------------------------------- #
def parse_filters():
    def intval(name):
        v = request.args.get(name, "").strip()
        return int(v) if v.isdigit() else None
    return {
        "stem": request.args.get("stem", "1") != "0",
        "folder": request.args.get("folder", "").strip() or None,
        "filename": request.args.get("filename", "").strip() or None,
        "year_from": intval("year_from"),
        "year_to": intval("year_to"),
        "within": [w.strip() for w in request.args.getlist("within") if w.strip()],
        "sort": request.args.get("sort", "relevance") if request.args.get("sort") in SORTS else "relevance",
    }


SORTS = {"relevance": "relevance", "year": "year, newest first", "year_asc": "year, oldest first", "filename": "file name"}


def highlight_terms(con, terms: list[str], stem: bool) -> str:
    """Words for the PDF viewer to highlight: the raw words plus their stems."""
    words = []
    for t in terms:
        w = t.rstrip("*")
        if w and w not in words:
            words.append(w)
        if stem:
            for s in tokenize_like_index(con, [w], "stem"):
                if len(s) >= 3 and s not in words:
                    words.append(s)
    return " ".join(words)


def _norm(p: str) -> str:
    return p.replace("\\", "/").rstrip("/").lower()


@app.template_filter("relfolder")
def relfolder(folder: str) -> str:
    """Folder shown relative to the configured root it lies under ('' when it is the root itself)."""
    f = _norm(folder)
    for root in CFG["roots"]:
        r = _norm(root)
        if f == r:
            return ""
        if f.startswith(r + "/"):
            return folder.replace("\\", "/")[len(r) + 1:]
    return folder


@app.get("/")
def home():
    q = request.args.get("q", "").strip()
    filters = parse_filters()
    result = error = None
    hl = ""
    if q:
        try:
            result = search(db(), q, **filters)
            hl = highlight_terms(db(), result.terms, filters["stem"])
        except QueryError as exc:
            error = str(exc)
        except sqlite3.OperationalError as exc:
            error = f"The search engine rejected that query: {exc}"
    return render_template("index.html", q=q, f=filters, result=result, error=error,
                           hl=hl, stats=index_stats(), indexing=INDEX_STATE, sorts=SORTS)


ISSUE_LABELS = {
    "scanned_pdf": ("Scanned, no text layer", "Image-only PDFs, or scans whose only text is a stamp such as a copyright line. Run \"Update with OCR\" (needs Tesseract), or replace with a text version."),
    "encrypted": ("Password-protected", "Could not be opened. Remove the password (Nitro: File > Protect) and re-index."),
    "corrupted": ("Corrupt or unreadable", "The PDF structure is damaged or the file is not really a PDF. Re-download or repair."),
    "encoding_issues": ("Text extracts as symbols", "Fonts without a usable Unicode mapping (bitmap Type 3 fonts, private-use encodings, ClearScan). \"Update with OCR\" reads these pages from the page image instead."),
    "partial_extraction": ("Some pages image-only", "A fifth or more of the pages are images with no text layer; \"Update with OCR\" will read them. Blank pages and dividers are not counted."),
    "no_text": ("No recoverable text", "OCR has been run and found nothing: handwriting, photographs or blank scans. Nothing more can be done short of transcribing them."),
    "unknown_error": ("Unexpected error", "See details; report it if it recurs."),
}


@app.get("/issues")
def issues_page():
    rows = db().execute(
        "SELECT path, filename, issue_type, severity, details, pages_affected, detected_at"
        " FROM issues ORDER BY issue_type, severity, filename").fetchall()
    groups: dict[str, list] = {}
    for r in rows:
        groups.setdefault(r[2], []).append({
            "path": r[0], "filename": r[1], "severity": r[3], "details": r[4], "pages": r[5],
            "when": time.strftime("%d %b %Y", time.localtime(r[6])),
            "doc_id": (db().execute("SELECT id FROM docs WHERE path=?", (r[0],)).fetchone() or [None])[0],
        })
    return render_template("issues.html", groups=groups, labels=ISSUE_LABELS, total=len(rows), stats=index_stats())


@app.get("/issues.csv")
def issues_csv():
    rows = db().execute("SELECT filename, issue_type, severity, details, pages_affected, path FROM issues"
                        " ORDER BY issue_type, filename").fetchall()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["file", "issue", "severity", "details", "pages_affected", "path"])
    w.writerows(rows)
    return Response(buf.getvalue().encode("utf-8-sig"), mimetype="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="pdfsearch_issues.csv"'})


def open_in_default_app(path: str) -> None:
    """Open a file with the operating system's default application (Windows, macOS, Linux)."""
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def reveal_in_file_manager(path: str) -> None:
    """Show a file in Explorer (selected), Finder (selected) or the Linux file manager (its folder)."""
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", path])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", path])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(path)])


def desktop_only() -> None:
    """Routes that act on this computer's desktop are refused when the program is served to others."""
    if SERVER_MODE:
        abort(404, "Not available on the server: open the PDF in the viewer instead.")


@app.get("/open-path")
def open_path():
    """Open a file that has no docs row (e.g. an encrypted PDF) in the default application."""
    desktop_only()
    path = request.args.get("p", "")
    if not path or db().execute("SELECT 1 FROM issues WHERE path=?", (path,)).fetchone() is None:
        abort(404)
    try:
        open_in_default_app(path)
    except OSError as exc:
        return f"Could not open the file: {exc}", 500
    return ("", 204)


@app.get("/help")
def help_page():
    return render_template("help.html")


@app.get("/export.csv")
def export_csv():
    q = request.args.get("q", "").strip()
    if not q:
        abort(400)
    try:
        result = search(db(), q, **parse_filters(), limit=10000)
    except QueryError as exc:
        abort(400, str(exc))
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["file", "folder", "title", "author", "year", "page", "snippet", "path"])
    for d in result.docs:
        for p in d.pages:
            snippet = html.unescape(p.snippet.replace("<mark>", "[").replace("</mark>", "]")).replace("\n", " ")
            w.writerow([d.filename, d.folder, d.title or "", d.author or "", d.year or "", p.page_no, snippet, d.path])
    data = buf.getvalue().encode("utf-8-sig")
    name = "pdfsearch_" + "".join(c if c.isalnum() else "_" for c in q)[:40] + ".csv"
    return Response(data, mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


# --------------------------------------------------------------------------- #
# Viewing and opening PDFs
# --------------------------------------------------------------------------- #
def doc_row(doc_id: int):
    row = db().execute("SELECT id, path, filename FROM docs WHERE id=?", (doc_id,)).fetchone()
    if not row:
        abort(404)
    return row


@app.get("/pdf/<int:doc_id>/<path:_name>")
def serve_pdf(doc_id: int, _name: str):
    _, path, filename = doc_row(doc_id)
    if not os.path.exists(path):
        abort(404, "The file is no longer where the index recorded it; re-index.")
    return send_file(path, mimetype="application/pdf", download_name=filename, conditional=True)


@app.get("/view/<int:doc_id>/<int:page>")
def view_pdf(doc_id: int, page: int):
    _, _path, filename = doc_row(doc_id)
    hl = request.args.get("hl", "").strip()
    file_url = url_for("serve_pdf", doc_id=doc_id, _name=filename)
    hash_part = f"#page={page}"
    zoom = request.args.get("zoom", "").strip()           # page-fit | page-width | auto (1.9.0; the pane adds it)
    if zoom in ("page-fit", "page-width", "auto"):
        hash_part += f"&zoom={zoom}"
    if hl:
        hash_part += "&search=" + quote(hl) + "&phrase=false"
    viewer = url_for("static", filename="pdfjs/web/viewer.html")   # honours a URL prefix (SCRIPT_NAME)
    return redirect(f"{viewer}?file={quote(file_url, safe='')}{hash_part}")


@app.get("/page/<int:page_id>")
def page_text(page_id: int):
    q = request.args.get("q", "").strip()
    stem = request.args.get("stem", "1") != "0"
    row = db().execute(
        "SELECT p.page_no, d.id, d.filename, d.title FROM pages p JOIN docs d ON d.id=p.doc_id WHERE p.id=?",
        (page_id,)).fetchone()
    if not row:
        abort(404)
    page_no, doc_id, filename, title = row
    hl = ""
    try:
        text = page_text_highlighted(db(), page_id, q, stem) if q else \
            to_html(db().execute("SELECT text FROM pages WHERE id=?", (page_id,)).fetchone()[0])
        if q:
            hl = highlight_terms(db(), parse(q).terms, stem)
    except QueryError:
        text = to_html(db().execute("SELECT text FROM pages WHERE id=?", (page_id,)).fetchone()[0])
    return render_template("page.html", text=text, page_no=page_no, doc_id=doc_id,
                           filename=filename, title=title or filename, q=q, stem=stem, hl=hl)


@app.get("/open/<int:doc_id>")
def open_pdf(doc_id: int):
    desktop_only()
    _, path, _ = doc_row(doc_id)
    page = request.args.get("page", "1")
    cmd = CFG.get("open_command")
    try:
        if cmd:
            subprocess.Popen([c.replace("{path}", path).replace("{page}", page) for c in cmd])
        else:
            open_in_default_app(path)
    except OSError as exc:
        return f"Could not open the file: {exc}", 500
    return ("", 204)


@app.get("/reveal/<int:doc_id>")
def reveal(doc_id: int):
    desktop_only()
    _, path, _ = doc_row(doc_id)
    try:
        reveal_in_file_manager(path)
    except OSError as exc:
        return f"Could not open the file manager: {exc}", 500
    return ("", 204)


# --------------------------------------------------------------------------- #
if __name__ == "__main__":
    import logging
    logging.getLogger("werkzeug").setLevel(logging.ERROR)   # keep the console for indexing output
    port = int(CFG.get("port", 5055))
    # Already running (the shortcut was double-clicked again)? Then just show the existing server.
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.5)
        already = probe.connect_ex(("127.0.0.1", port)) == 0
    if already:
        print(f"PDFSearch is already running at http://localhost:{port}/ - opening it in your browser.\n"
              f"(Close this window; the other PDF SEARCH SERVER window is the live one.)", flush=True)
        if "--no-browser" not in sys.argv:
            webbrowser.open(f"http://127.0.0.1:{port}/")
        time.sleep(3)
        sys.exit(0)
    url = f"http://localhost:{port}/"
    if os.environ.get("WT_SESSION"):            # Windows Terminal: print the address as a real link
        url = f"\x1b]8;;{url}\x1b\\{url}\x1b]8;;\x1b\\"
        hint = " (Ctrl+click the address to open it)"
    else:
        hint = ""
    print(f"PDF SEARCH SERVER {__version__}  -  {url}  -  program: {ROOT}\n"
          f"Leave this window open; close it to stop the server.{hint}\n", flush=True)
    if "--no-browser" not in sys.argv:
        threading.Timer(1.0, lambda: webbrowser.open(f"http://127.0.0.1:{port}/")).start()
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
