r"""
Look closely at PDFs the indexer has flagged: why does their text not extract, and would OCR fix it?

    .venv\Scripts\python.exe tools\diagnose-issues.py                 every file on the Issues page
    .venv\Scripts\python.exe tools\diagnose-issues.py V:\PDFs\X.pdf   one or more files (or folders)
    ... --out report.csv                                             write a CSV as well as printing

For each file it reports the page count and size, whether it is encrypted, the producer and
creator from the PDF metadata, the kinds of fonts it uses and whether they carry a ToUnicode
map (the usual reason text comes out as symbols), how many pages have text / symbols / nothing,
a sample of the bad text, and the result of a trial OCR of one bad page at the indexer's render
size. Needs PyMuPDF. The structure check and the font inventory need pikepdf, which is not part
of the program's requirements: install it once into the environment with
    .venv\Scripts\python.exe -m pip install pikepdf
(a single wheel, no administrator rights); without it those two lines say so and the rest runs.

This is the script the 8 November 2026 investigation of the Issues page was built on (see
docs\CHANGELOG.md, 1.3.0); it does not change the index.
"""
from __future__ import annotations

import argparse
import collections
import csv
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

import pymupdf  # noqa: E402

from indexer import (clean_text, image_cover, load_config, ocr_page, text_quality_issue,  # noqa: E402
                     word_count)


def char_profile(t: str) -> str:
    c: collections.Counter = collections.Counter()
    for ch in t:
        o = ord(ch)
        if ch.isspace():
            c["space"] += 1
        elif ch.isalnum():
            c["alnum"] += 1
        elif o < 32 or 0x7F <= o < 0xA0:
            c["control"] += 1
        elif 0xE000 <= o <= 0xF8FF:
            c["private-use"] += 1
        else:
            c["punct"] += 1
    n = max(1, len(t))
    return ", ".join(f"{k} {v / n:.0%}" for k, v in c.most_common(3))


def structure_check(path: Path) -> str:
    """qpdf's syntax check, through pikepdf (which carries the qpdf library)."""
    try:
        import pikepdf
    except ImportError:
        return "pikepdf not installed (pip install pikepdf)"
    try:
        with pikepdf.open(path) as pdf:
            problems = pdf.check_pdf_syntax()
    except pikepdf.PasswordError:
        return "password-protected"
    except Exception as exc:  # noqa: BLE001
        return f"cannot be parsed: {type(exc).__name__}: {exc}"[:120]
    return "clean" if not problems else f"{len(problems)} warning(s): {problems[0][:90]}"


def font_summary(path: Path) -> str:
    try:
        import pikepdf
    except ImportError:
        return "pikepdf not installed (pip install pikepdf)"
    kinds: collections.Counter = collections.Counter()
    seen = set()
    try:
        with pikepdf.open(path) as pdf:
            for page in pdf.pages:
                res = page.get("/Resources") or {}
                for _name, f in (res.get("/Font") or {}).items():
                    try:
                        key = f.objgen if f.is_indirect else id(f)
                        if key in seen:
                            continue
                        seen.add(key)
                        sub = str(f.get("/Subtype", "?"))
                        if sub == "/Type0":
                            sub += "/" + str(f["/DescendantFonts"][0].get("/Subtype", "?"))
                        enc = f.get("/Encoding")
                        enc_s = "no Encoding" if enc is None else (str(enc) if isinstance(enc, pikepdf.Name)
                                                                   else "Differences")
                        kinds[f"{sub} {enc_s} {'ToUnicode' if '/ToUnicode' in f else 'NO ToUnicode'}"] += 1
                    except Exception:
                        kinds["unreadable font"] += 1
    except Exception as exc:  # noqa: BLE001
        return f"pikepdf: {type(exc).__name__}: {exc}"[:100]
    return "; ".join(f"{k} ×{v}" for k, v in kinds.most_common(4)) or "no fonts"


def diagnose(path: Path, language: str) -> dict:
    rec = {"file": path.name, "path": str(path), "size_mb": round(path.stat().st_size / 1e6, 2)}
    rec["structure"] = structure_check(path)
    try:
        doc = pymupdf.open(path)
    except Exception as exc:  # noqa: BLE001
        rec["verdict"] = f"cannot open: {exc}"
        return rec
    rec["encrypted"] = doc.needs_pass and not doc.authenticate("")
    md = doc.metadata or {}
    rec["producer"] = (md.get("producer") or "")[:50]
    rec["creator"] = (md.get("creator") or "")[:50]
    rec["pages"] = len(doc)
    rec["page_size_pt"] = f"{doc[0].rect.width:.0f} x {doc[0].rect.height:.0f}" if len(doc) else ""
    rec["fonts"] = font_summary(path)
    good, bad, empty, image_empty = 0, 0, 0, 0
    sample, first_bad = "", None
    for i, page in enumerate(doc, start=1):
        t = clean_text(page.get_text("text"))
        if len(t) < 20:
            empty += 1
            if image_cover(page) >= 0.5:
                image_empty += 1
                first_bad = first_bad or i
            continue
        q = text_quality_issue(t)
        if q:
            bad += 1
            if not sample:
                sample, first_bad = f"p{i} {q}: {t[:60]!r} ({char_profile(t)})", first_bad or i
        else:
            good += 1
    rec.update(good_pages=good, symbol_pages=bad, empty_pages=empty, image_only_pages=image_empty, sample=sample)
    if first_bad and shutil.which("tesseract"):
        o = clean_text(ocr_page(doc[first_bad - 1], language))
        rec["ocr_trial"] = f"p{first_bad}: {word_count(o)} words: {o[:70]!r}"
    elif first_bad:
        rec["ocr_trial"] = "tesseract not found"
    doc.close()
    if rec["encrypted"]:
        rec["verdict"] = "password-protected: remove the password"
    elif bad:
        rec["verdict"] = "fonts without a usable Unicode mapping: Update with OCR"
    elif image_empty:
        rec["verdict"] = "image pages: Update with OCR (handwriting and photographs will stay empty)"
    elif empty:
        rec["verdict"] = "blank pages only: not a fault"
    else:
        rec["verdict"] = "text extracts normally"
    return rec


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", help="PDF files or folders; default: the files on the Issues page")
    ap.add_argument("--out", help="also write the findings to this CSV file")
    args = ap.parse_args()
    cfg = load_config()
    if cfg.get("tesseract"):
        import os
        os.environ["PATH"] = cfg["tesseract"] + os.pathsep + os.environ.get("PATH", "")
    files: list[Path] = []
    for p in args.paths:
        pp = Path(p)
        files += sorted(pp.rglob("*.pdf")) if pp.is_dir() else [pp]
    if not args.paths:
        con = sqlite3.connect(cfg["db_path"])
        files = [Path(r[0]) for r in con.execute("SELECT path FROM issues ORDER BY issue_type, filename")]
        con.close()
        print(f"{len(files)} file(s) on the Issues page")
    rows = []
    for f in files:
        if not f.exists():
            print(f"-- {f}: not found")
            continue
        rec = diagnose(f, cfg.get("ocr_language", "eng"))
        rows.append(rec)
        print(f"\n{rec['file']}  ({rec.get('pages', '?')} pages, {rec['size_mb']} MB, {rec.get('page_size_pt', '')} pt)")
        for k in ("verdict", "structure", "producer", "creator", "fonts", "good_pages", "symbol_pages",
                  "empty_pages", "image_only_pages", "sample", "ocr_trial"):
            if rec.get(k) not in (None, "", 0):
                print(f"  {k:17s} {rec[k]}")
    if args.out and rows:
        keys = sorted({k for r in rows for k in r}, key=lambda k: (k != "file", k))
        with open(args.out, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)
        print(f"\nWritten to {args.out}")


if __name__ == "__main__":
    main()
