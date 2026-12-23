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
    python indexer.py --ocr      # OCR text-less, image-only and symbol-text pages this run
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
class ConfigError(ValueError):
    """config.json could not be read. The message is in plain words, for a person."""


def read_config_file(path: Path | None = None) -> dict:
    """config.json as it stands, or {} when there is none yet.

    A path typed by hand with single backslashes ("O:\\Nota Bene\\PDFs") is not valid JSON and used to
    stop the program (14 Nov 2026). Where the file cannot be read as it is, it is read once more with
    every single backslash doubled, which is what was meant."""
    path = Path(path or CONFIG_PATH)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return {}
    try:
        got = json.loads(text)
    except ValueError as exc:
        try:
            got = json.loads(re.sub(r'(?<!\\)\\(?![\\"])', r"\\\\", text))
        except ValueError:
            raise ConfigError(f"The settings file {path} could not be read: {exc}. Put it right in Notepad, or "
                              f"rename it and choose the folders again on the Settings page.") from exc
    if not isinstance(got, dict):
        raise ConfigError(f"The settings file {path} does not hold settings.")
    return got


def load_config() -> dict:
    cfg = read_config_file()
    cfg.setdefault("roots", [])
    cfg.setdefault("db", "index/index.db")
    cfg.setdefault("ocr", False)
    cfg.setdefault("ocr_language", "eng")
    cfg.setdefault("port", 5055)
    cfg.setdefault("extensions", [".pdf"])
    # "~" in paths is the user's home folder (used by the VM's config, whose home is not /home/<user>)
    cfg["roots"] = [os.path.expanduser(r) for r in cfg["roots"]]
    db = Path(os.path.expanduser(cfg["db"]))
    if not db.is_absolute():
        db = ROOT / db
    cfg["db_path"] = str(db)
    return cfg


def tesseract_folders() -> list[str]:
    """Where Tesseract's Windows installers put it, for all users and for one user."""
    return [os.path.join(base, *tail) for base, tail in (
        (os.environ.get("ProgramFiles"), ("Tesseract-OCR",)),
        (os.environ.get("LOCALAPPDATA"), ("Programs", "Tesseract-OCR"))) if base]


def find_tesseract(cfg: dict) -> str | None:
    """The tesseract program an OCR run would use, or None: the folder named in the settings, then
    the PATH, then the usual places."""
    named = cfg.get("tesseract")
    return ((shutil.which("tesseract", path=named) if named else None) or shutil.which("tesseract")
            or shutil.which("tesseract", path=os.pathsep.join(tesseract_folders()) or os.devnull))


def use_tesseract(cfg: dict) -> str | None:
    """find_tesseract(), put first on this process's PATH so that ocr_page() uses that one."""
    exe = find_tesseract(cfg)
    if exe:
        folder = os.path.dirname(exe)
        path = os.environ.get("PATH", "")
        if path.split(os.pathsep)[0] != folder:
            os.environ["PATH"] = folder + os.pathsep + path
    return exe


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
    issue_type  TEXT NOT NULL,   -- scanned_pdf | partial_extraction | encoding_issues | no_text | encrypted | corrupted | unknown_error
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


# Since 1.12.0 the program may run with no console (pythonw), and then Windows would open a console window
# for every page Tesseract reads, unless told not to (CREATE_NO_WINDOW).
NO_WINDOW = {"creationflags": 0x08000000} if sys.platform == "win32" else {}

OCR_TARGET_PX = 2200     # long edge of the image given to Tesseract, whatever the page's nominal size
OCR_MIN_DPI = 200        # but never below this for an ordinary page
OCR_MAX_PX = 4500        # and never above this (posters, plans)
OCR_SHORT_TEXT = 300     # a page with less text than this that is mostly image is treated as a scan
IMAGE_PAGE_COVER = 0.5   # fraction of the page covered by images for it to count as "mostly image"
WORD = re.compile(r"[^\W\d_]{3,}")


def word_count(text: str) -> int:
    """Alphabetic words of three or more letters: the measure of whether text is real."""
    return len(WORD.findall(text))


def image_cover(page: pymupdf.Page) -> float:
    """Fraction of the page area covered by images (clipped to the page; overlaps may exceed 1)."""
    try:
        area = abs(page.rect)
        if not area:
            return 0.0
        total = 0.0
        for info in page.get_image_info():
            r = pymupdf.Rect(info["bbox"]) & page.rect
            if not r.is_empty:
                total += abs(r)
        return total / area
    except Exception:
        return 0.0


def page_is_uniform(page: pymupdf.Page) -> bool:
    """Does the page render as (nearly) one flat colour -- a blank scan, a coloured divider?"""
    try:
        pix = page.get_pixmap(dpi=12, colorspace=pymupdf.csGRAY)
        s = pix.samples
        if not s:
            return True
        hist = [0] * 256
        for b in s:
            hist[b] += 1
        mode = max(range(256), key=hist.__getitem__)
        # Pixels well away from the dominant shade: ink, a photograph, scanner shading is ignored
        off = sum(1 for b in s if abs(b - mode) > 40)
        return off < 0.005 * len(s)
    except Exception:
        return False


def ocr_page(page: pymupdf.Page, language: str) -> str:
    """OCR a page through the tesseract command-line tool (if installed).

    The render is sized in pixels, not dpi: Acrobat ClearScan files, among others, declare
    pages of ~90 x 130 pt, which at 200 dpi make a 250-pixel image that Tesseract cannot
    read; ordinary pages still get at least 200 dpi."""
    exe = shutil.which("tesseract")
    if not exe:
        return ""
    long_edge = max(page.rect.width, page.rect.height) or 1.0
    zoom = max(OCR_MIN_DPI / 72, OCR_TARGET_PX / long_edge)
    zoom = min(zoom, OCR_MAX_PX / long_edge)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY)
    png = pix.tobytes("png")
    try:
        out = subprocess.run(
            [exe, "stdin", "stdout", "-l", language, "--psm", "3"],
            input=png, capture_output=True, timeout=120, **NO_WINDOW,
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
    t = re.sub(r"([^\w\s])\1{2,}", r"\1", t)   # dot leaders and rules ("......", "-----") are not symbols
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
    texts, ocr_count, pages_info = [], 0, []
    # OCR only counts as tried when Tesseract is actually there: otherwise a page would be filed as
    # "OCR ran and found nothing" (no_text), which a later OCR run never revisits (seen on the VM,
    # 8 Nov 2026, whose first pass ran before Tesseract was installed).
    use_ocr = use_ocr and bool(shutil.which("tesseract"))
    for i, page in enumerate(doc, start=1):
        try:
            text = clean_text(page.get_text("text"))
        except Exception:        # a damaged page should not sink the document
            text = ""
        quality = text_quality_issue(text) if len(text) >= 20 else None
        # Image coverage is only needed for pages that look thin or wrong (it costs a display-list pass)
        cover = image_cover(page) if (len(text) < OCR_SHORT_TEXT or quality) else 0.0
        scan_like = cover >= IMAGE_PAGE_COVER and len(text) < OCR_SHORT_TEXT
        ocr_tried = False
        # OCR a page that has no text, text that is symbols rather than words (fonts without a
        # Unicode mapping), or an image page carrying only a residual line (a copyright or
        # "downloaded from" stamp on a scan) -- not just text-less pages, as before 1.3.0.
        if use_ocr and (len(text) < 20 or quality or scan_like):
            ocr_tried = True
            ocr_text = clean_text(ocr_page(page, language))
            if word_count(ocr_text) > word_count(text):
                text, ocr_count = ocr_text, ocr_count + 1
                quality = text_quality_issue(text) if len(text) >= 20 else None
            elif quality and word_count(text) < 20:
                text, quality = "", None      # symbol salad that OCR could not better: index nothing
            if not text and page_is_uniform(page):
                cover, scan_like = 0.0, False  # a blank or flat-coloured scan: blank by design, not a fault
        pages_info.append({"p": i, "chars": len(text), "quality": quality, "cover": cover,
                           "scan_like": scan_like, "ocr_tried": ocr_tried})
        texts.append(text)
    doc.close()
    diag = diagnose(texts, pages_info)
    return title, author, year, texts, ocr_count, diag


def diagnose(texts: list[str], pages_info: list[dict]):
    """Classify extraction problems. Returns None or a dict for the issues table.

    Page classes: blank (no text, no image: a verso, a divider -- by design); needs_ocr (an
    image page with no or only a residual text layer that OCR has not been run over); bad
    (text that is symbols rather than words, OCR not run); unrecovered (OCR was run over an
    image or symbol page and found nothing -- handwriting, photographs, blank scans); good."""
    n = len(texts)
    if n == 0:
        return {"type": "corrupted", "severity": "error", "details": "no pages", "pages": ""}
    pages = lambda lst: ",".join(str(p) for p in lst[:60]) + (" …" if len(lst) > 60 else "")
    blank, needs_ocr, bad, unrecovered, good = [], [], [], [], []
    for pi in pages_info:
        empty = pi["chars"] < 20
        if empty and pi["cover"] < 0.05:
            blank.append(pi["p"])
        elif pi["quality"]:
            bad.append((pi["p"], pi["quality"]))
        elif (empty or pi["scan_like"]) and not pi["ocr_tried"]:
            needs_ocr.append(pi["p"])
        elif empty:
            unrecovered.append(pi["p"])        # OCR was tried and found nothing
        else:
            good.append(pi["p"])
    content = n - len(blank)                   # pages that could be expected to carry text
    if content == 0:
        return {"type": "no_text", "severity": "error",
                "details": f"all {n} pages are blank (no text layer and no images)", "pages": ""}
    if needs_ocr and (len(needs_ocr) > max(2, 0.2 * content) or len(needs_ocr) == content):
        mostly = len(needs_ocr) >= content / 2
        return {"type": "scanned_pdf" if mostly else "partial_extraction",
                "severity": "error" if not good else "warning",
                "details": f"{len(needs_ocr)} of {n} pages are image-only or carry only a line or two of text"
                           f"{' (a scan)' if mostly else ''}; run Update with OCR to read them",
                "pages": pages(needs_ocr)}
    if len(bad) > 0.3 * content:
        kinds: dict[str, int] = {}
        for _, k in bad:
            kinds[k] = kinds.get(k, 0) + 1
        return {"type": "encoding_issues", "severity": "error" if not good else "warning",
                "details": f"{len(bad)} of {n} pages extract as symbols or placeholders "
                           f"({', '.join(f'{k} ×{v}' for k, v in kinds.items())}); the PDF's fonts lack a usable "
                           f"Unicode mapping; run Update with OCR to read them from the page image",
                "pages": pages([p for p, _ in bad])}
    if unrecovered and (not good or len(unrecovered) >= content / 2):
        return {"type": "no_text", "severity": "error" if not good else "warning",
                "details": f"{len(unrecovered)} of {n} pages have no recoverable text: OCR found nothing "
                           f"(handwriting, photographs or blank scans)",
                "pages": pages(unrecovered)}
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
        # unchanged — but an OCR run should revisit files recorded as scans, with image pages, or
        # with symbol text (OCR reads those from the page image); 'no_text' rows have had OCR already
        needs_ocr = use_ocr and con.execute(
            "SELECT 1 FROM issues WHERE path=? AND issue_type IN ('scanned_pdf','partial_extraction','encoding_issues')",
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


class Stopped(Exception):
    """Raised by a progress callback to end a run between two files. What has been read is kept,
    and the next run carries on from there."""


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


def lock_holder(db_path: str) -> str:
    """What the index lock says of the run that holds it, or "" when no live run does."""
    try:
        info = Path(db_path).with_suffix(".lock").read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    m = re.match(r"pid (\d+)", info)
    return info if m and _pid_alive(int(m.group(1))) else ""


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


def record_run(con: sqlite3.Connection, rebuild: bool, ocr: bool, stats: dict, stopped: bool) -> None:
    """How the last run went, for the Settings page: whoever started it, the pages or the scheduled task."""
    con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('last_run', ?)", (json.dumps({
        "when": time.time(), "kind": "rebuild" if rebuild else ("ocr" if ocr else "update"),
        "by": "page" if "flask" in sys.modules else "schedule", "stopped": stopped,
        **{k: stats[k] for k in ("added", "updated", "skipped", "failed", "removed", "total", "missing_roots", "removal_skipped")},
    }),))
    con.commit()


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
    if use_ocr and not use_tesseract(cfg):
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
            try:
                progress(n, len(files), str(path), result, npages)
            except Stopped:
                con.commit()
                record_run(con, rebuild, force_ocr, stats, stopped=True)
                con.close()
                raise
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
    record_run(con, rebuild, force_ocr, stats, stopped=False)
    con.execute("PRAGMA optimize")   # refresh the query planner's statistics after the changes
    con.close()
    stats["seconds"] = round(time.time() - t0, 1)
    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rebuild", action="store_true", help="delete the index and rebuild from scratch")
    ap.add_argument("--ocr", action="store_true",
                    help="OCR pages with no text layer, image pages with a residual line, and pages whose text "
                         "extracts as symbols (needs tesseract)")
    args = ap.parse_args()
    try:
        cfg = load_config()
    except ConfigError as exc:
        sys.exit(str(exc))
    if not cfg["roots"]:
        sys.exit("No folders to index yet: choose them on PDFSearch's Settings page")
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
