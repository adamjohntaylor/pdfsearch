"""
PDF collection indexer for PDFSearch.

Walks the folders listed in config/config.json, extracts the text of every page with
PyMuPDF (falling back to Tesseract OCR for pages with no text layer when
"ocr" is enabled), and stores page records in an SQLite database with two
FTS5 full-text indexes: one stemmed (Porter) and one exact.

Indexing is incremental: a file whose size and modification time are
unchanged since the last run is skipped; files that have disappeared are
removed from the index.

Usage:
    python indexer.py            # incremental
    python indexer.py --rebuild  # drop and rebuild everything
    python indexer.py --ocr      # force OCR on text-less pages this run
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent          # app\
ROOT = HERE.parent                                # program folder (config\ and index\ live here)
CONFIG_PATH = ROOT / "config" / "config.json"


# --------------------------------------------------------------------------- #
# Configuration and schema
# --------------------------------------------------------------------------- #
def load_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as fh:
        cfg = json.load(fh)
    cfg.setdefault("roots", [])
    cfg.setdefault("db", "index.db")
    cfg.setdefault("ocr", False)
    cfg.setdefault("ocr_language", "eng")
    cfg.setdefault("port", 5055)
    cfg.setdefault("extensions", [".pdf"])
    db = Path(cfg["db"])
    if not db.is_absolute():
        db = ROOT / db
    cfg["db_path"] = str(db)
    return cfg


SCHEMA = """
CREATE TABLE IF NOT EXISTS docs (
    id        INTEGER PRIMARY KEY,
    path      TEXT UNIQUE NOT NULL,
    filename  TEXT NOT NULL,
    folder    TEXT NOT NULL,
    title     TEXT,
    author    TEXT,
    year      INTEGER,
    mtime     REAL NOT NULL,
    size      INTEGER NOT NULL,
    npages    INTEGER NOT NULL,
    ocr_pages INTEGER NOT NULL DEFAULT 0,
    indexed_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS pages (
    id      INTEGER PRIMARY KEY,
    doc_id  INTEGER NOT NULL REFERENCES docs(id) ON DELETE CASCADE,
    page_no INTEGER NOT NULL,
    text    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS pages_doc ON pages(doc_id, page_no);

-- Stemmed index (Porter) for "leadership" ~ "leader", "leading" ...
CREATE VIRTUAL TABLE IF NOT EXISTS fts_stem USING fts5(
    text, content='pages', content_rowid='id',
    tokenize='porter unicode61 remove_diacritics 2'
);
-- Exact (unstemmed) index
CREATE VIRTUAL TABLE IF NOT EXISTS fts_exact USING fts5(
    text, content='pages', content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);
-- Token-position tables used for ordered proximity (pre/N)
CREATE VIRTUAL TABLE IF NOT EXISTS fts_stem_instance  USING fts5vocab('fts_stem',  'instance');
CREATE VIRTUAL TABLE IF NOT EXISTS fts_exact_instance USING fts5vocab('fts_exact', 'instance');

CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);

-- Extraction diagnostics: one row per problem file (replaced whenever the file is re-indexed)
CREATE TABLE IF NOT EXISTS issues (
    path        TEXT PRIMARY KEY,
    filename    TEXT NOT NULL,
    issue_type  TEXT NOT NULL,   -- scanned_pdf | encrypted | corrupted | encoding_issues | partial_extraction | unknown_error
    severity    TEXT NOT NULL,   -- error (nothing usable indexed) | warning (partly indexed)
    details     TEXT,
    pages_affected TEXT,
    detected_at REAL NOT NULL
);
"""


def connect(db_path: str) -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path, timeout=120)   # wait if another indexer run holds the lock
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript(SCHEMA)
    return con


# --------------------------------------------------------------------------- #
# Text extraction
# --------------------------------------------------------------------------- #
_WS = re.compile(r"[ \t ]+")
_HYPHEN_BREAK = re.compile(r"(\w)-\n(\w)")


def clean_text(text: str) -> str:
    """Normalise whitespace and rejoin words hyphenated across line breaks."""
    text = text.replace("\r", "")
    text = _HYPHEN_BREAK.sub(r"\1\2", text)
    text = _WS.sub(" ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def ocr_page(page: pymupdf.Page, language: str) -> str:
    """OCR a page through the tesseract command-line tool (if installed)."""
    exe = shutil.which("tesseract")
    if not exe:
        return ""
    pix = page.get_pixmap(dpi=200, colorspace=pymupdf.csGRAY)
    png = pix.tobytes("png")
    try:
        out = subprocess.run(
            [exe, "stdin", "stdout", "-l", language, "--psm", "3"],
            input=png, capture_output=True, timeout=120,
        )
        return out.stdout.decode("utf-8", "replace")
    except (subprocess.TimeoutExpired, OSError):
        return ""


PLACEHOLDERS = "\ufffd\u25a1\u25a0\u25aa\u25cf"


def text_quality_issue(text: str) -> str | None:
    """Return a label if the page text looks like an extraction failure, else None."""
    t = text.strip()
    if len(t) < 40:
        return None                      # too little to judge; handled by the page-count heuristics
    n = len(t)
    if sum(t.count(c) for c in PLACEHOLDERS) > 0.1 * n:
        return "placeholder_chars"
    printable = sum(1 for c in t if c.isprintable() or c.isspace())
    if printable < 0.7 * n:
        return "non_printable"
    alnum = sum(1 for c in t if c.isalnum() or c.isspace())
    if alnum < 0.5 * n:
        return "excessive_symbols"
    return None


def extract_year(doc: pymupdf.Document, filename: str) -> int | None:
    """Publication year from the file name (files are named firstauthorYEAR, e.g. Foucault2007.pdf).

    The first plausible four-digit year (1800-2099) in the name is used; the PDF's own
    creation date is deliberately ignored, as it usually records when the file was made,
    not when the work was published.
    """
    for m in re.finditer(r"(?<!\d)(1[89]\d{2}|20\d{2})(?!\d)", filename):
        return int(m.group(1))
    return None


class Encrypted(Exception):
    pass


def extract_document(path: Path, use_ocr: bool, language: str):
    """Return (title, author, year, [page texts], ocr_page_count, diagnostics)."""
    doc = pymupdf.open(path)
    if doc.needs_pass and not doc.authenticate(""):
        doc.close()
        raise Encrypted("password-protected; could not open with an empty password")
    md = doc.metadata or {}
    title = (md.get("title") or "").strip() or None
    author = (md.get("author") or "").strip() or None
    year = extract_year(doc, path.name)
    texts, ocr_count = [], 0
    empty_pages, quality_pages = [], []
    for i, page in enumerate(doc, start=1):
        try:
            text = page.get_text("text")
        except Exception:        # a damaged page should not sink the document
            text = ""
        if use_ocr and len(text.strip()) < 20:
            ocr_text = ocr_page(page, language)
            if ocr_text.strip():
                text, ocr_count = ocr_text, ocr_count + 1
        text = clean_text(text)
        if len(text) < 20:
            empty_pages.append(i)
        else:
            q = text_quality_issue(text)
            if q:
                quality_pages.append((i, q))
        texts.append(text)
    doc.close()
    diag = diagnose(path, texts, empty_pages, quality_pages, ocr_count)
    return title, author, year, texts, ocr_count, diag


def diagnose(path: Path, texts: list[str], empty_pages: list[int],
             quality_pages: list[tuple[int, str]], ocr_count: int):
    """Classify extraction problems the way the old PDF Catalog did. Returns None or a dict."""
    n = len(texts)
    if n == 0:
        return {"type": "corrupted", "severity": "error", "details": "no pages", "pages": ""}
    chars = sum(len(t) for t in texts)
    per_page = chars / n
    usable = n - len(empty_pages)
    pages = lambda lst: ",".join(str(p) for p in lst[:60]) + (" …" if len(lst) > 60 else "")
    size_mb = path.stat().st_size / 1e6
    if per_page < 100 or (size_mb > 1 and per_page < 500 and len(empty_pages) > n / 2):
        if ocr_count and usable >= n / 2:
            return None                    # OCR has rescued it
        return {"type": "scanned_pdf", "severity": "error" if usable == 0 else "warning",
                "details": f"appears to be a scan without a text layer ({chars} characters over {n} pages"
                           f"{', OCR applied to ' + str(ocr_count) + ' pages' if ocr_count else ''})",
                "pages": pages(empty_pages)}
    if len(quality_pages) > 0.3 * n:
        kinds = {}
        for _, k in quality_pages:
            kinds[k] = kinds.get(k, 0) + 1
        return {"type": "encoding_issues", "severity": "warning",
                "details": f"{len(quality_pages)} of {n} pages extract as symbols or placeholders "
                           f"({', '.join(f'{k} ×{v}' for k, v in kinds.items())}); the PDF's fonts probably lack a Unicode mapping",
                "pages": pages([p for p, _ in quality_pages])}
    if len(empty_pages) > max(2, 0.2 * n):
        return {"type": "partial_extraction", "severity": "warning",
                "details": f"{len(empty_pages)} of {n} pages yielded no text (blank, image-only or damaged pages)",
                "pages": pages(empty_pages)}
    return None


# --------------------------------------------------------------------------- #
# Index maintenance
# --------------------------------------------------------------------------- #
def delete_doc(con: sqlite3.Connection, doc_id: int) -> None:
    rows = con.execute("SELECT id, text FROM pages WHERE doc_id=?", (doc_id,)).fetchall()
    for pid, text in rows:
        con.execute("INSERT INTO fts_stem(fts_stem, rowid, text) VALUES('delete', ?, ?)", (pid, text))
        con.execute("INSERT INTO fts_exact(fts_exact, rowid, text) VALUES('delete', ?, ?)", (pid, text))
    con.execute("DELETE FROM pages WHERE doc_id=?", (doc_id,))
    con.execute("DELETE FROM docs WHERE id=?", (doc_id,))


def log_issue(con, path: Path, issue_type: str, severity: str, details: str = "", pages: str = "") -> None:
    con.execute("INSERT OR REPLACE INTO issues(path, filename, issue_type, severity, details, pages_affected, detected_at)"
                " VALUES(?,?,?,?,?,?,?)", (str(path), path.name, issue_type, severity, details, pages, time.time()))


def index_file(con: sqlite3.Connection, path: Path, cfg: dict, use_ocr: bool) -> str:
    st = path.stat()
    row = con.execute("SELECT id, mtime, size FROM docs WHERE path=?", (str(path),)).fetchone()
    if row and abs(row[1] - st.st_mtime) < 1 and row[2] == st.st_size:
        # unchanged — but an OCR run should revisit files recorded as scans or with empty pages
        needs_ocr = use_ocr and con.execute(
            "SELECT 1 FROM issues WHERE path=? AND issue_type IN ('scanned_pdf','partial_extraction')",
            (str(path),)).fetchone()
        if not needs_ocr:
            return "skipped", 0
    if row:
        delete_doc(con, row[0])
    con.execute("DELETE FROM issues WHERE path=?", (str(path),))
    try:
        title, author, year, texts, ocr_count, diag = extract_document(path, use_ocr, cfg["ocr_language"])
    except Encrypted as exc:
        log_issue(con, path, "encrypted", "error", str(exc))
        return "failed", 0
    except Exception as exc:  # corrupt file
        kind = "corrupted" if isinstance(exc, (RuntimeError, ValueError, pymupdf.FileDataError)) else "unknown_error"
        log_issue(con, path, kind, "error", f"{type(exc).__name__}: {exc}"[:300])
        print(f"  ! could not read {path}: {exc}", file=sys.stderr)
        return "failed", 0
    if diag:
        log_issue(con, path, diag["type"], diag["severity"], diag["details"], diag["pages"])
    cur = con.execute(
        "INSERT INTO docs(path, filename, folder, title, author, year, mtime, size, npages, ocr_pages, indexed_at)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (str(path), path.name, str(path.parent), title, author, year,
         st.st_mtime, st.st_size, len(texts), ocr_count, time.time()),
    )
    doc_id = cur.lastrowid
    for i, text in enumerate(texts, start=1):
        if not text:
            continue
        pcur = con.execute("INSERT INTO pages(doc_id, page_no, text) VALUES(?,?,?)", (doc_id, i, text))
        pid = pcur.lastrowid
        con.execute("INSERT INTO fts_stem(rowid, text) VALUES(?,?)", (pid, text))
        con.execute("INSERT INTO fts_exact(rowid, text) VALUES(?,?)", (pid, text))
    return ("updated" if row else "added"), sum(1 for t in texts if t)


def iter_pdfs(roots: list[str], extensions: list[str]):
    exts = {e.lower() for e in extensions}
    for root in roots:
        rp = Path(root)
        if not rp.exists():
            print(f"  ! folder not found: {root}", file=sys.stderr)
            continue
        for dirpath, _dirs, files in os.walk(rp):
            for f in files:
                if Path(f).suffix.lower() in exts:
                    yield Path(dirpath) / f


def missing_roots(roots: list[str]) -> list[str]:
    """Configured folders that cannot be seen right now (unmapped network drive, unmounted volume)."""
    return [r for r in roots if not Path(r).exists()]


LOCK_STALE_SECONDS = 6 * 3600     # a lock older than this is assumed left behind by a crash


class IndexBusy(RuntimeError):
    pass


def _pid_alive(pid: int) -> bool:
    """Is a process with this pid still running?  Used to recognise a lock left behind when the
    process that made it died (the server console closed mid-run, a crash, a reboot)."""
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        PROCESS_QUERY_LIMITED_INFORMATION, STILL_ACTIVE = 0x1000, 259
        handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return False                      # no such process (or no right to see it: treat as gone)
        try:
            code = wintypes.DWORD()
            if not k32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return False
            return code.value == STILL_ACTIVE
        finally:
            k32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True                           # exists, owned by someone else


def acquire_lock(db_path: str) -> str:
    """Create index\\index.lock atomically; raise IndexBusy if another run holds it.

    The web server's background thread and the Task Scheduler job are separate processes, so
    this is what stops them indexing the same files at once. The file holds the pid, the start
    time and a label, which is shown in the error."""
    lock = str(Path(db_path).with_suffix(".lock"))
    Path(lock).parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(2):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                age = time.time() - os.path.getmtime(lock)
                with open(lock, encoding="utf-8") as fh:
                    info = fh.read().strip()
            except OSError:
                age, info = 0, ""
            # The lock is abandoned if the process that wrote it is gone (e.g. the server window was
            # closed during a run) or, failing a readable pid, if it is simply very old.
            m = re.match(r"pid (\d+)", info)
            abandoned = (not _pid_alive(int(m.group(1)))) if m else (age > LOCK_STALE_SECONDS)
            if abandoned and attempt == 0:
                print(f"Taking over an abandoned index lock ({info or 'details unknown'})", flush=True)
                os.remove(lock)
                continue
            raise IndexBusy(f"another index run is in progress ({info or 'details unknown'}); "
                            f"wait for it to finish, or delete {lock} if it has crashed")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(f"pid {os.getpid()}, started {time.strftime('%d %b %Y %H:%M:%S')}, "
                     f"{'web server' if 'flask' in sys.modules else 'command line / scheduled task'}")
        return lock
    raise IndexBusy("could not create the index lock file")


def run_index(cfg: dict, rebuild: bool = False, force_ocr: bool = False, progress=None) -> dict:
    """Index everything under cfg['roots'].  `progress(done, total, path, result, pages)` is optional."""
    lock = acquire_lock(cfg["db_path"])
    try:
        return _run_index(cfg, rebuild, force_ocr, progress)
    finally:
        try:
            os.remove(lock)
        except OSError:
            pass


def _run_index(cfg: dict, rebuild: bool, force_ocr: bool, progress) -> dict:
    db_path = cfg["db_path"]
    if rebuild and os.path.exists(db_path):
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(db_path + suffix)
            except FileNotFoundError:
                pass
    con = connect(db_path)
    if rebuild:
        # Marks an unfinished rebuild; cleared when the run completes so the UI can warn meanwhile.
        con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('rebuild_started', ?)", (str(time.time()),))
        con.commit()
    use_ocr = bool(cfg.get("ocr")) or force_ocr
    if cfg.get("tesseract"):   # e.g. "C:/Program Files/Tesseract-OCR"
        os.environ["PATH"] = cfg["tesseract"] + os.pathsep + os.environ.get("PATH", "")
    if use_ocr and not shutil.which("tesseract"):
        print("  ! OCR requested but tesseract was not found; pages without a text layer will be skipped",
              file=sys.stderr)

    absent = missing_roots(cfg["roots"])
    files = list(iter_pdfs(cfg["roots"], cfg["extensions"]))
    seen = set()
    stats = {"added": 0, "updated": 0, "skipped": 0, "failed": 0, "removed": 0, "total": len(files),
             "missing_roots": absent, "removal_skipped": False}
    t0 = time.time()
    for n, path in enumerate(files, start=1):
        seen.add(str(path))
        result, npages = index_file(con, path, cfg, use_ocr)
        stats[result] += 1
        if result != "skipped":
            con.commit()
        if progress:
            progress(n, len(files), str(path), result, npages)
        elif result != "skipped":
            print(f"[{n}/{len(files)}] {result:8s} {path.name}  ({npages} pages)")

    # Remove index entries for files that no longer exist -- but not when a configured folder
    # could not be seen at all (an unmapped network drive, say), or the walk found nothing where
    # the index holds documents: either would wrongly empty the whole index.
    indexed = con.execute("SELECT COUNT(*) FROM docs").fetchone()[0]
    if absent or (not files and indexed):
        stats["removal_skipped"] = True
        why = f"folder(s) not found: {'; '.join(absent)}" if absent else "no files were found"
        print(f"  ! {why}; keeping existing index entries rather than removing them", file=sys.stderr)
    else:
        for doc_id, path in con.execute("SELECT id, path FROM docs").fetchall():
            if path not in seen:
                delete_doc(con, doc_id)
                stats["removed"] += 1
        for (path,) in con.execute("SELECT path FROM issues").fetchall():
            if path not in seen:
                con.execute("DELETE FROM issues WHERE path=?", (path,))
    con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('last_indexed', ?)", (str(time.time()),))
    if not absent:
        con.execute("DELETE FROM meta WHERE key='rebuild_started'")   # a complete pass has been made
    con.commit()
    con.execute("INSERT INTO fts_stem(fts_stem) VALUES('optimize')")
    con.execute("INSERT INTO fts_exact(fts_exact) VALUES('optimize')")
    con.commit()
    con.execute("PRAGMA optimize")   # refresh the query planner's statistics after the changes
    con.close()
    stats["seconds"] = round(time.time() - t0, 1)
    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rebuild", action="store_true", help="delete the index and rebuild from scratch")
    ap.add_argument("--ocr", action="store_true", help="OCR pages without a text layer (needs tesseract)")
    args = ap.parse_args()
    cfg = load_config()
    if not cfg["roots"]:
        sys.exit("No folders listed under \"roots\" in config\\config.json")
    print(f"Indexing {len(cfg['roots'])} folder(s) into {cfg['db_path']}")
    try:
        stats = run_index(cfg, rebuild=args.rebuild, force_ocr=args.ocr)
    except IndexBusy as exc:
        sys.exit(f"Skipped: {exc}")
    print(
        f"Done in {stats['seconds']}s: {stats['added']} added, {stats['updated']} updated, "
        f"{stats['skipped']} unchanged, {stats['removed']} removed, {stats['failed']} failed "
        f"(of {stats['total']} files)."
        + ("  Removal of vanished files was skipped because a folder was unavailable." if stats["removal_skipped"] else "")
    )


if __name__ == "__main__":
    main()
