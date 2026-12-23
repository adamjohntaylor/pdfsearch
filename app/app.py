"""
PDFSearch web application.

    python app.py            → http://127.0.0.1:5055, opened in the browser
    pythonw app.py --window  → the same in a window of its own (window.py), with no console: how
                               PDFSearch-RUN.bat starts it since 1.12.0. Closing the window stops it.

Routes
    /                      search form and results
    /export.csv            current results as CSV
    /view/<doc>/<page>     open the PDF in the bundled PDF.js viewer at that page, hits highlighted
    /pdf/<doc>/<name>      raw PDF (served to the viewer)
    /page/<page_id>        plain-text view of one indexed page with matches marked
    /open/<doc> (POST)     open the PDF in the desktop default application (e.g. Nitro)
    /reveal/<doc> (POST)   show the file in the file manager (Explorer / Finder)
    /reindex (POST)        run the indexer in the background; /status reports progress; /stop (POST) ends it
    /settings              the collection's folders, the index, OCR and how a hit is shown
    /ping                  says that this is PDFSearch, for a second start

Every request is looked at first by who_may_ask(): the program answers to this computer's own names only,
and nothing that changes anything is done at the request of a page of another website.

Served on a shared machine (server/ on the UniMelb VM) the same module runs under gunicorn with
SCRIPT_NAME=/pdfsearch and "server": true in config.json; see server/README-SERVER.md.
"""
from __future__ import annotations

import csv
import html
import io
import json
import os
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from urllib.parse import quote, urlsplit

import window

try:
    from markupsafe import Markup
    from werkzeug.serving import make_server
    from flask import (Flask, Response, abort, g, jsonify, redirect, render_template,
                       request, send_file, url_for)

    import settings
    import wording
    from indexer import ConfigError, IndexBusy, Stopped, connect, load_config, lock_holder, run_index
    from query import parse
    from search import QueryError, page_text_highlighted, search, to_html, tokenize_like_index
    from version import __version__
except ImportError as exc:
    if __name__ == "__main__" and "--window" in sys.argv:      # with no console, nobody would see why
        window.box(f"PDFSearch could not start: a part of it is missing ({exc}).\n\nRun PDFSearch-SETUP.bat, or delete the "
                   ".venv folder in PDFSearch's folder and start it again.", warn=True)
    raise

HERE = Path(__file__).resolve().parent          # app\
ROOT = HERE.parent                                # program folder
app = Flask(__name__, template_folder=str(HERE / "templates"), static_folder=str(HERE / "static"))
CONFIG_TROUBLE = ""
try:
    CFG = load_config()
except ConfigError as exc:        # said on every page, and in a box at the start; the file is left as it is
    CONFIG_TROUBLE = str(exc)
    CFG = {"roots": [], "db": "index/index.db", "db_path": str(ROOT / "index" / "index.db"), "ocr": False,
           "ocr_language": "eng", "port": 5055, "extensions": [".pdf"]}
app.config["TEMPLATES_AUTO_RELOAD"] = True   # edits to templates/ show on the next page load
# Server mode ("server": true in config.json, set by server/remote_setup.sh on the VM): the program is
# reached over the network, so anything that acts on the host's desktop (open in app, show in folder)
# is hidden from the pages and refused by the routes. Everything else is unchanged.
SERVER_MODE = bool(CFG.get("server"))

app.jinja_env.globals.update(
    W=lambda name, **fill: Markup(wording.words(name, **fill)),      # an entry of app/ui/wording.txt
    Wt=lambda name, **fill: wording.text(name, **fill))              # the same with no markup, for a title

# PDFSearch in a window of its own (window.py). OWN says whether this run was given one.
WINDOW = window.Window()
OWN = {"on": False, "url": ""}


# --------------------------------------------------------------------------- #
# Who may ask
# --------------------------------------------------------------------------- #
# "pdfsearch" is the name some of Adam's computers give 127.0.0.1 in their hosts file.
OWN_NAMES = {"localhost", "127.0.0.1", "[::1]", "pdfsearch"}


def from_own_page() -> bool:
    """True unless a browser says that the request was made by a page of another site.

    Every current browser sends Sec-Fetch-Site to localhost and to https addresses; for the plain-http
    alias it sends only Origin, which is compared with the address asked. A request with neither did not
    come from a page (curl, the health check)."""
    site = request.headers.get("Sec-Fetch-Site")
    if site:
        return site in ("same-origin", "none")
    origin = request.headers.get("Origin")
    if not origin:
        return True
    return urlsplit(origin).netloc in (request.host, request.headers.get("X-Forwarded-Host"))


@app.before_request
def who_may_ask():
    """Before 1.12.0 any website open in the same browser could have this program delete and rebuild
    its index, or open files, by posting a form to localhost; found when it was compared with Qualcite."""
    if not SERVER_MODE:      # there Apache decides who may ask, and gives the program its own address
        host = request.host.rsplit(":", 1)[0] if not request.host.endswith("]") else request.host
        if host.lower() not in OWN_NAMES:
            abort(403, "PDFSearch answers only on this computer, at localhost.")
    if request.method not in ("GET", "HEAD", "OPTIONS") and not from_own_page():
        abort(403, "That request came from another website, and was refused.")


@app.after_request
def not_in_a_frame(response):
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")      # the pane is a frame of our own
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    return response


def bad(message: str, status: int = 400):
    return jsonify(error=message), status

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
        stats = index_stats()
    except sqlite3.Error:
        stats = None
    return {"stats": stats, "version": __version__, "server_mode": SERVER_MODE, "indexing": INDEX_STATE,
            "own_window": OWN["on"], "config_trouble": CONFIG_TROUBLE}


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
INDEX_STATE = {"running": False, "kind": "", "started": "", "done": 0, "total": 0, "current": "", "changed": 0,
               "stopping": False, "result": None, "error": None, "note": None, "ended": 0}
INDEX_GUARD = threading.Lock()


def _reindex(rebuild: bool, ocr: bool):
    width = [0]

    def progress(done, total, path, result, pages):
        INDEX_STATE.update(done=done, total=total, current=os.path.basename(path),
                           changed=INDEX_STATE["changed"] + (result != "skipped"))
        if INDEX_STATE["stopping"] and done < total:
            raise Stopped
        if result != "skipped":
            width[0] = max(width[0], len(str(total)))
            stamp = time.strftime("%H:%M:%S")
            label = {"added": "indexed", "updated": "re-indexed", "failed": "FAILED "}[result]
            print(f"{stamp}  [{done:>{width[0]}}/{total}]  {label:10s} {os.path.basename(path)}"
                  + (f"  ({pages} pages)" if result != "failed" else "  -> see Issues"), flush=True)

    try:
        print(f"\n{time.strftime('%H:%M:%S')}  Index {'rebuild' if rebuild else 'update'}"
              f"{' with OCR' if ocr else ''} started over {'; '.join(CFG['roots'])}", flush=True)
        r = run_index(dict(CFG), rebuild=rebuild, force_ocr=ocr, progress=progress)
        INDEX_STATE["result"] = r
        print(f"{time.strftime('%H:%M:%S')}  Done in {r['seconds']}s: {r['added']} added, {r['updated']} updated, "
              f"{r['skipped']} unchanged, {r['removed']} removed, {r['failed']} failed (of {r['total']} files).\n",
              flush=True)
    except Stopped:
        INDEX_STATE["note"] = (f"Stopped at file {INDEX_STATE['done']:,} of {INDEX_STATE['total']:,}. What was read is kept; "
                               "the next update carries on from there.")
        print(f"{time.strftime('%H:%M:%S')}  Stopped on request. What was read is kept.", flush=True)
    except IndexBusy:
        INDEX_STATE["note"] = "The automatic update is running at this moment, so nothing was started. Try again when it has finished."
        print(f"{time.strftime('%H:%M:%S')}  Not started: another index run is in progress.", flush=True)
    except Exception as exc:  # noqa: BLE001
        INDEX_STATE["error"] = str(exc)
        print(f"{time.strftime('%H:%M:%S')}  Indexing FAILED: {exc}", flush=True)
    finally:
        INDEX_STATE.update(running=False, stopping=False, ended=int(time.time()))


def back_to(page: str | None):
    """Where a button of the index sends the reader: the page it was pressed on."""
    return redirect(url_for("index_page") if page == "index" else url_for("home"))


@app.post("/reindex")
def reindex():
    rebuild, ocr = request.form.get("rebuild") == "1", request.form.get("ocr") == "1"
    with INDEX_GUARD:                    # "running" is set here, not in the thread: two quick presses start one job
        start = not INDEX_STATE["running"]
        if start:
            kind = "Rebuild from scratch" if rebuild else ("Update with OCR" if ocr else "Update index")
            INDEX_STATE.update(running=True, kind=kind, started=time.strftime("%H:%M"), result=None, error=None,
                               note=None, done=0, total=0, changed=0, current="", stopping=False)
    if start:
        threading.Thread(target=_reindex, args=(rebuild, ocr), daemon=True).start()
    return back_to(request.form.get("from"))


@app.post("/stop")
def stop_index():
    """End the index job after the file in hand. Before there was a window of its own, closing the
    console did this."""
    if INDEX_STATE["running"]:
        INDEX_STATE["stopping"] = True
    return back_to(request.form.get("from"))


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


@app.get("/ping")
def ping():
    """For a second start: that this is PDFSearch, and, when asked by one, show the window. A page of
    another site cannot send the header."""
    shown = False
    if OWN["on"] and request.headers.get("X-PDFSearch-Show") == "1":
        shown = WINDOW.alive() or WINDOW.open(OWN["url"])
    return jsonify(app="PDFSearch", version=__version__, window=OWN["on"], shown=shown, pid=WINDOW.pid())


@app.post("/outside")
def outside():
    """A link to a website, pressed in PDFSearch's own window: it goes to the everyday browser."""
    href = str((request.get_json(silent=True) or {}).get("href", ""))
    if not OWN["on"] or not href.startswith("https://") or len(href) > 2000:
        abort(404)
    webbrowser.open(href)
    return ("", 204)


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
                           hl=hl, sorts=SORTS)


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
    return render_template("issues.html", groups=groups, labels=ISSUE_LABELS, total=len(rows))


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


@app.post("/open-path")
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
    return render_template("help.html", sections=[(i, Markup(h), Markup(t)) for i, h, t in wording.help_sections(SERVER_MODE)],
                           top=Markup(wording.words("help.heading", "help")), lede=Markup(wording.words("help.sub-heading", "help")))


# --------------------------------------------------------------------------- #
# Settings
# --------------------------------------------------------------------------- #
KINDS = {"update": "Update index", "ocr": "Update with OCR", "rebuild": "Rebuild from scratch"}


def last_run() -> dict | None:
    row = db().execute("SELECT value FROM meta WHERE key='last_run'").fetchone()
    try:
        run = json.loads(row[0]) if row else None
    except ValueError:
        return None
    if run:
        run["at"] = time.strftime("%d %b %Y, %H:%M", time.localtime(run["when"]))
        run["name"] = KINDS.get(run["kind"], run["kind"])
    return run


def root_rows() -> list[dict]:
    """The collection's folders: whether each can be reached now, and how many of its PDFs are indexed."""
    folders = [settings.norm(r[0]) for r in db().execute("SELECT folder FROM docs")]
    out = []
    for root in CFG["roots"]:
        r = settings.norm(root)
        out.append({"path": root, "there": os.path.isdir(root),
                    "docs": sum(1 for f in folders if f == r or f.startswith(r + "/"))})
    return out


@app.get("/settings")
def settings_page():
    return render_template("settings.html", roots=root_rows(), ocr=settings.ocr_state(CFG))


@app.get("/index")
def index_page():
    """The index: how it stands, its last update, and the buttons (1.13.0; a section of Settings before)."""
    return render_template("the_index.html", run=last_run(),
                           busy_elsewhere="" if INDEX_STATE["running"] else lock_holder(CFG["db_path"]))


def settings_change(make):
    """Save what `make` returns; the message of a refusal goes to the page as it is."""
    global CONFIG_TROUBLE
    desktop_only()
    try:
        fresh = settings.save(make(request.get_json(silent=True) or {}))
    except (settings.SettingsError, ConfigError) as exc:
        return bad(str(exc))
    except OSError as exc:
        return bad(f"The settings could not be written: {exc.strerror or exc}.", 500)
    CFG.clear()
    CFG.update(fresh)
    CONFIG_TROUBLE = ""
    return jsonify(saved=True)


@app.post("/settings/collection")
def settings_collection():
    return settings_change(lambda got: {"roots": settings.clean_roots(got.get("roots"), CFG["roots"])})


@app.post("/settings/ocr")
def settings_ocr():
    return settings_change(lambda got: settings.clean_ocr(got.get("ocr"), got.get("language"), got.get("folder")))


@app.post("/settings/ocr-test")
def settings_ocr_test():
    return jsonify(settings.ocr_test(CFG))


@app.post("/settings/look")
def settings_look():
    """The folders in a folder, for the Browse box."""
    desktop_only()
    try:
        return jsonify(settings.look(str((request.get_json(silent=True) or {}).get("at", ""))))
    except settings.SettingsError as exc:
        return bad(str(exc))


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


@app.post("/open/<int:doc_id>")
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


@app.post("/reveal/<int:doc_id>")
def reveal(doc_id: int):
    desktop_only()
    _, path, _ = doc_row(doc_id)
    try:
        reveal_in_file_manager(path)
    except OSError as exc:
        return f"Could not open the file manager: {exc}", 500
    return ("", 204)


# --------------------------------------------------------------------------- #
# Starting and stopping
# --------------------------------------------------------------------------- #
PORT_TRIES = 10
NO_EDGE = ("PDFSearch is open in your browser, because Microsoft Edge was not found for a window of its own.\n\n"
           "Leave this box open while you use PDFSearch. Click OK to stop it.")
STILL_BUSY = "The index is still being worked on. PDFSearch will stop by itself when that is done."


def who_is_on(port: int, show: bool = False) -> dict | None:
    """What answers on this port of this computer: None for nothing, {} for some other program, and
    what /ping says for a PDFSearch (one older than 1.12.0 is known by its /status)."""
    import http.client
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            pass
    except OSError:
        return None
    for path in ("/ping", "/status"):
        con = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
        try:
            con.request("GET", path, headers=dict({"Host": f"localhost:{port}"}, **({"X-PDFSearch-Show": "1"} if show else {})))
            answer = con.getresponse()
            got = json.loads(answer.read() or b"{}") if answer.status == 200 else {}
        except TimeoutError:
            return {}                # something is there, and it does not speak as a web server does
        except (OSError, ValueError, http.client.HTTPException):
            continue
        finally:
            con.close()
        if isinstance(got, dict) and (got.get("app") == "PDFSearch" or {"kind", "done", "version"} <= set(got)):
            return dict(got, app="PDFSearch")
    return {}


def watch_window(stop) -> None:
    """Closing the window stops PDFSearch, as closing the console did; but never while the index is being
    worked on. Then it goes on with no window and stops when that is done, unless the window has been
    opened again by then, which starting PDFSearch again does."""
    while True:
        time.sleep(1.5)
        if WINDOW.alive() or INDEX_STATE["running"]:
            continue
        time.sleep(1.5)                     # twice, a moment apart: a window being opened again
        if WINDOW.alive() or INDEX_STATE["running"]:
            continue
        stop()
        return


def stop_box(stop) -> None:
    """With neither a window of its own nor a console: a box that stays open while PDFSearch runs in the
    browser, and stops it when OK is clicked."""
    window.box(NO_EDGE)
    if INDEX_STATE["running"]:
        window.box(STILL_BUSY, warn=True)
    while INDEX_STATE["running"]:
        time.sleep(1.5)
    stop()


def main() -> int:
    import logging
    logging.getLogger("werkzeug").setLevel(logging.ERROR)   # keep the console for indexing output
    own = "--window" in sys.argv
    console = sys.stdout is not None
    if not console or sys.stderr is None:                   # pythonw: there is nothing to print to, and print would fail
        nowhere = open(os.devnull, "w", encoding="utf-8")
        sys.stdout, sys.stderr = sys.stdout or nowhere, sys.stderr or nowhere

    def tell(text, warn=False):
        print(text, flush=True) if console else window.box(text, warn=warn)

    if CONFIG_TROUBLE:
        tell(CONFIG_TROUBLE, warn=True)
    first = int(CFG.get("port", 5055))
    httpd = None
    for port in range(first, first + PORT_TRIES):
        there = who_is_on(port, show=own)
        if there and there.get("app") == "PDFSearch":       # already running (the shortcut was double-clicked again)
            print(f"PDFSearch is already running at http://localhost:{port}/ - opening it.", flush=True)
            if own and there.get("window"):
                window.to_front(int(there.get("pid") or 0))
            elif "--no-browser" not in sys.argv:
                webbrowser.open(f"http://localhost:{port}/")
            return 0
        if there is None:
            try:
                httpd = make_server("127.0.0.1", port, app, threaded=True)
                break
            except (OSError, SystemExit):                   # taken in the meantime, or reserved by Windows
                continue
    if httpd is None:
        tell(f"PDFSearch could not start: ports {first} to {first + PORT_TRIES - 1} are all in use by other programs.\n"
             f"Close one of them, or give \"port\" another number in config\\config.json.", warn=True)
        return 1
    if port != first:
        print(f"Port {first} is in use by another program, so PDFSearch is using {port} instead.", flush=True)
    url = shown = f"http://localhost:{port}/"
    if os.environ.get("WT_SESSION"):            # Windows Terminal: print the address as a real link
        shown = f"\x1b]8;;{url}\x1b\\{url}\x1b]8;;\x1b\\ (Ctrl+click the address to open it)"
    print(f"PDF SEARCH SERVER {__version__}  -  {shown}  -  program: {ROOT}", flush=True)
    # The page may be asked for before serve_forever() runs: it waits in the socket's queue.
    OWN["url"] = url
    if own:
        OWN["on"] = True                        # before the first page is asked for: it says so
        if WINDOW.open(url) and WINDOW.wait_until_there():
            print("It is in a window of its own. Close that window to stop.\n", flush=True)
            threading.Thread(target=watch_window, args=(httpd.shutdown,), daemon=True).start()
        else:
            OWN["on"] = False
    if not OWN["on"]:
        print("Leave this window open; close it to stop the server.\n", flush=True)
        if "--no-browser" not in sys.argv:
            threading.Timer(0.6, webbrowser.open, [url]).start()
        if not console:
            threading.Thread(target=stop_box, args=(httpd.shutdown,), daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
