r"""
Tests for PDFSearch: the query parser, and (when PyMuPDF is available) an end-to-end run over the
synthetic PDFs from make-test-pdfs.py in a temporary folder, never the real index.

    .venv\Scripts\python.exe tools\test_pdfsearch.py        plain run, prints a summary
    .venv\Scripts\python.exe -m pytest tools                 if pytest is installed

Add a case to PARSER_CASES whenever the query language changes.
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from query import QueryError, parse  # noqa: E402

# (query, expected FTS5 expression, has_ordered)
PARSER_CASES = [
    ("pastoral power", '("pastoral" AND "power")', False),
    ("pastoral AND power", '("pastoral" AND "power")', False),
    ("pastoral OR care", '("pastoral" OR "care")', False),
    ("pastoral NOT discipline", '("pastoral" NOT "discipline")', False),
    ('"pastoral power"', '"pastoral power"', False),
    ("leader*", '"leader"*', False),
    ('"pre-service teach*"', '"pre-service teach"*', False),
    ("pastoral w/5 power", 'NEAR("pastoral" "power", 5)', False),
    ("pastoral pre/5 power", 'NEAR("pastoral" "power", 5)', True),
    ("a w/3 b w/7 c", 'NEAR("a" "b" "c", 7)', False),
    ("(mentor OR coach) w/10 teacher", '(NEAR("mentor" "teacher", 10) OR NEAR("coach" "teacher", 10))', False),
    ('mentor w/3 (teacher OR "pre-service teacher")',
     '(NEAR("mentor" "teacher", 3) OR NEAR("mentor" "pre-service teacher", 3))', False),
    # precedence: proximity > NOT > AND > OR
    ("a OR b AND c", '("a" OR ("b" AND "c"))', False),
    ("a AND b OR c", '(("a" AND "b") OR "c")', False),
    ("a NOT b c", '(("a" NOT "b") AND "c")', False),
    ("a w/2 b NOT c", '(NEAR("a" "b", 2) NOT "c")', False),
    ("power pre/3 pastoral OR shepherd", '(NEAR("power" "pastoral", 3) OR "shepherd")', True),
    ("(a OR b) c", '(("a" OR "b") AND "c")', False),
    ("(a OR b) AND (c OR d)", '(("a" OR "b") AND ("c" OR "d"))', False),
    ("Pastoral AND Power", '("pastoral" AND "power")', False),      # case-insensitive
]

# Queries that must be rejected, with a fragment the message should contain
PARSER_ERRORS = [
    ('"pastoral power', "quotation"),
    ("(pastoral power", "parenthesis"),
    ("pastoral power)", "parenthesis"),
    ("pastoral AND", "ends with AND"),
    ("AND pastoral", "between two terms"),
    ("w/5 power", "between two terms"),
    ("pastoral w/5", "ends with w/5"),
    ("NOT pastoral", "NOT must follow"),
    ("a w/3 b pre/3 c", "do not mix"),
    ("a w/3 (b AND c)", "only contain terms"),
    ("()", "empty parentheses"),
    ("*", "bare *"),
    ("", "empty"),
]


def test_parser_renders_expected_fts():
    for q, expected, ordered in PARSER_CASES:
        p = parse(q)
        assert p.fts == expected, f"{q!r}: got {p.fts}, expected {expected}"
        assert p.has_ordered == ordered, f"{q!r}: has_ordered {p.has_ordered}, expected {ordered}"


def test_parser_rejects_malformed_queries():
    for q, fragment in PARSER_ERRORS:
        try:
            parse(q)
        except QueryError as exc:
            assert fragment.lower() in str(exc).lower(), f"{q!r}: message {str(exc)!r} lacks {fragment!r}"
        else:
            raise AssertionError(f"{q!r} was accepted; expected an error mentioning {fragment!r}")


def test_collect_terms_for_highlighting():
    assert parse('(mentor OR coach) w/10 "pre-service teacher" NOT principal').terms == \
        ["mentor", "coach", "pre-service", "teacher"]


# --------------------------------------------------------------------------- #
# End to end, over synthetic PDFs (skipped when PyMuPDF is not importable)
# --------------------------------------------------------------------------- #
def _have_pymupdf() -> bool:
    try:
        import pymupdf  # noqa: F401
        return True
    except ImportError:
        return False


def _make_corpus(tmp: Path) -> tuple[dict, Path]:
    import importlib.util
    spec = importlib.util.spec_from_file_location("make_test_pdfs", ROOT / "tools" / "make-test-pdfs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    pdfs = tmp / "pdfs"
    sys.argv = ["make-test-pdfs.py", str(pdfs)]
    mod.main()
    cfg = {"roots": [str(pdfs)], "db": str(tmp / "index" / "index.db"), "db_path": str(tmp / "index" / "index.db"),
           "ocr": False, "ocr_language": "eng", "port": 5055, "extensions": [".pdf"]}
    return cfg, pdfs


def _tesseract_dir() -> str | None:
    """The tesseract folder named in the real config, if any, so the OCR test can run on a machine
    where tesseract is installed but not on the PATH (the laptop, Hannah)."""
    import json
    try:
        with open(ROOT / "config" / "config.json", encoding="utf-8") as fh:
            return json.load(fh).get("tesseract")
    except (OSError, ValueError):
        return None


def test_text_quality_issue():
    if not _have_pymupdf():
        return
    from indexer import text_quality_issue
    assert text_quality_issue("Contents\nForeword ........................................ 3\nIntroduction ...... 5") is None
    assert text_quality_issue("\x01\x02\x03\x04\x05\x06\x07\x08 \x05\x0e\x05\x0f\x10\x11\x11 \x12 \x13" * 4) == "non_printable"
    assert text_quality_issue('!"#$%&\'"\n!"#$%&%"\'()*+,*&#(-.(\n%/$&.0*(12%),&*"3#()%0*#' * 2) == "excessive_symbols"
    assert text_quality_issue("" * 20) == "non_printable"      # private-use code points
    assert text_quality_issue("Ordinary prose with numbers 12, 34 and (brackets) – and dashes.") is None


def test_diagnose_classes():
    """diagnose() over hand-made page records: blank pages are not faults, image pages need OCR,
    OCR'd-and-empty pages are 'no recoverable text', symbol pages are encoding issues."""
    if not _have_pymupdf():
        return
    from indexer import diagnose
    good = lambda p: {"p": p, "chars": 1500, "quality": None, "cover": 0.0, "scan_like": False, "ocr_tried": False}
    blank = lambda p: {"p": p, "chars": 0, "quality": None, "cover": 0.0, "scan_like": False, "ocr_tried": False}
    image = lambda p, tried=False: {"p": p, "chars": 0, "quality": None, "cover": 1.0, "scan_like": True, "ocr_tried": tried}
    stamp = lambda p, tried=False: {"p": p, "chars": 40, "quality": None, "cover": 1.0, "scan_like": True, "ocr_tried": tried}
    symbols = lambda p: {"p": p, "chars": 1200, "quality": "non_printable", "cover": 0.0, "scan_like": False, "ocr_tried": False}
    texts = lambda infos: ["x" * i["chars"] for i in infos]

    infos = [good(1)] + [blank(p) for p in range(2, 10)]                 # e-book with blank versos
    assert diagnose(texts(infos), infos) is None
    infos = [stamp(p) for p in range(1, 5)]                              # scan with a copyright line per page
    d = diagnose(texts(infos), infos)
    assert d["type"] == "scanned_pdf" and d["severity"] == "error", d
    infos = [image(1)]                                                   # a one-page scan is still a scan
    assert diagnose(texts(infos), infos)["type"] == "scanned_pdf"
    infos = [good(p) for p in range(1, 8)] + [image(p) for p in range(8, 11)]   # mostly text, three image pages
    d = diagnose(texts(infos), infos)
    assert d["type"] == "partial_extraction" and d["severity"] == "warning", d
    infos = [good(p) for p in range(1, 8)] + [image(p, tried=True) for p in range(8, 11)]  # ... OCR found nothing
    assert diagnose(texts(infos), infos) is None                          # photographs: not a fault
    infos = [image(p, tried=True) for p in range(1, 4)]                  # handwriting throughout
    d = diagnose(texts(infos), infos)
    assert d["type"] == "no_text" and d["severity"] == "error", d
    infos = [good(1)] + [symbols(p) for p in range(2, 10)]
    d = diagnose(texts(infos), infos)
    assert d["type"] == "encoding_issues" and d["severity"] == "warning" and "OCR" in d["details"], d
    assert diagnose([], [])["type"] == "corrupted"


def test_end_to_end():
    if not _have_pymupdf():
        print("  (PyMuPDF not importable; end-to-end test skipped)")
        return
    from indexer import IndexBusy, acquire_lock, connect, run_index
    from search import search

    tmp = Path(tempfile.mkdtemp(prefix="pdfsearch-test-"))
    try:
        cfg, pdfs = _make_corpus(tmp)
        stats = run_index(cfg)
        assert stats["added"] == 8 and stats["failed"] == 1, stats           # Locked2001 is encrypted
        con = connect(cfg["db_path"])
        assert con.execute("SELECT COUNT(*) FROM issues WHERE issue_type='encrypted'").fetchone()[0] == 1
        assert con.execute("SELECT year FROM docs WHERE filename='Marton1981.pdf'").fetchone()[0] == 1981
        assert con.execute("SELECT year FROM docs WHERE filename='Anonymous.pdf'").fetchone()[0] is None

        # Issues: the two scans are reported (their only text is the residual line); blank pages are not
        issues = dict(con.execute("SELECT filename, issue_type FROM issues").fetchall())
        assert issues.get("Scan1999.pdf") == "scanned_pdf" and issues.get("Tiny2001.pdf") == "scanned_pdf", issues
        assert "Blank2002.pdf" not in issues, issues
        assert search(con, "metaphor").page_hits == 0                      # the scans' text is a picture
        con.close()

        # OCR: an OCR run revisits exactly the problem files and reads them, tiny pages included
        tess = _tesseract_dir()
        if tess:
            os.environ["PATH"] = tess + os.pathsep + os.environ.get("PATH", "")
        ocr_ran = bool(shutil.which("tesseract"))
        if ocr_ran:
            stats = run_index(dict(cfg, tesseract=tess), force_ocr=True)
            assert stats["updated"] == 2 and stats["skipped"] == 6, stats
            con = connect(cfg["db_path"])
            assert con.execute("SELECT COUNT(*) FROM issues WHERE issue_type='scanned_pdf'").fetchone()[0] == 0
            assert {d.filename for d in search(con, "metaphor").docs} == {"Scan1999.pdf", "Tiny2001.pdf"}
            assert con.execute("SELECT ocr_pages FROM docs WHERE filename='Tiny2001.pdf'").fetchone()[0] == 2
            con.close()
        else:
            print("  (tesseract not found; OCR part of the end-to-end test skipped)")
        con = connect(cfg["db_path"])

        # Searching: proximity, ordering, filters, sort
        r = search(con, "pastoral w/5 power")
        assert [d.filename for d in r.docs] == ["Foucault2007.pdf"], r.docs
        assert search(con, "power pre/3 pastoral").page_hits == 0          # wrong order
        assert search(con, "pastoral pre/3 power").page_hits == 1
        assert search(con, "guide", stem=True).page_hits == 1              # stemming: "guides"
        assert search(con, "guide", stem=False).page_hits == 0
        assert search(con, "mentor*", stem=False).page_hits == 2           # mentor, mentoring
        scans = {"Scan1999.pdf", "Tiny2001.pdf"} if ocr_ran else set()   # their OCR text says "pastoral" too
        assert {d.filename for d in search(con, "pastoral").docs} == {"Foucault2007.pdf", "Ball2013a.pdf", "Anonymous.pdf"} | scans
        assert {d.filename for d in search(con, "pastoral", year_from=2010).docs} == {"Ball2013a.pdf"}
        assert [d.filename for d in search(con, "pastoral OR leadership OR phenomenograph*", sort="year").docs][:2] == \
            ["Smith2019.pdf", "Ball2013a.pdf"]
        assert [d.filename for d in search(con, "pastoral OR leadership", sort="filename").docs][0] == "Anonymous.pdf"

        # HTML escaping: "p < 0.05" must survive as text, with the hit still marked
        snip = search(con, "significant").docs[0].pages[0].snippet
        assert "&lt; 0.05" in snip and "<mark>significant</mark>" in snip, snip
        assert "<" not in snip.replace("<mark>", "").replace("</mark>", ""), snip
        con.close()

        # A missing root must not empty the index
        cfg2 = dict(cfg, roots=[str(tmp / "not-there")])
        stats = run_index(cfg2)
        assert stats["removal_skipped"] and stats["removed"] == 0, stats
        con = connect(cfg["db_path"])
        assert con.execute("SELECT COUNT(*) FROM docs").fetchone()[0] == 8
        con.close()

        # ... whereas a genuinely deleted file is removed
        os.remove(pdfs / "Anonymous.pdf")
        stats = run_index(cfg)
        assert stats["removed"] == 1 and not stats["removal_skipped"], stats

        # The lock keeps a second indexer out
        lock = acquire_lock(cfg["db_path"])
        try:
            run_index(cfg)
        except IndexBusy:
            pass
        else:
            raise AssertionError("second run_index should have been refused while the lock was held")
        finally:
            os.remove(lock)
        run_index(cfg)      # and works again once released
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    failures = 0
    for name, fn in [(k, v) for k, v in globals().items() if k.startswith("test_")]:
        t0 = time.time()
        try:
            fn()
            print(f"ok    {name}  ({time.time() - t0:.1f}s)")
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print(f"FAIL  {name}: {exc}")
    print("all tests passed" if not failures else f"{failures} test(s) failed")
    sys.exit(1 if failures else 0)
