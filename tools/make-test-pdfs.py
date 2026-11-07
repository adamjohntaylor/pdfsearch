r"""
Make a small folder of synthetic PDFs for testing PDFSearch without touching the real collection.

    python tools\make-test-pdfs.py [folder]        default: %TEMP%\pdfsearch-test\pdfs

The files follow the firstauthorYEAR naming convention and are written so that the queries in
tools\test_pdfsearch.py have known answers. One file is deliberately encrypted, one has text
containing "<" and ">" so that the HTML escaping of snippets is exercised, two are image-only
"scans" (one on ClearScan-sized tiny pages) and one has blank pages. Needs PyMuPDF (it is in
the .venv), so run it with  .venv\Scripts\python.exe  from the program folder.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import pymupdf

PAGES = {
    "Foucault2007.pdf": [
        "Pastoral power is a form of power that is salvation-oriented. The shepherd exercises pastoral power over the flock.",
        "The second chapter concerns discipline and the government of souls; here power is exercised through confession.",
    ],
    "Ball2013a.pdf": [
        "Mentoring of pre-service teachers is a relationship in which the mentor guides the mentee.",
        "Teachers who mentor report that the mentoring relationship is reciprocal. The pastoral dimension of care is noted.",
    ],
    "Smith2019.pdf": [
        "Results: the effect was significant (p < 0.05) and the sample size was n > 30. Leadership scores rose.",
        "Discussion: school leaders and educational leadership frameworks are compared with governance literature.",
    ],
    "Marton1981.pdf": [
        "Phenomenography describes the qualitatively different ways in which people experience phenomena.",
        "Variation theory grew out of phenomenographic research on learning and awareness.",
    ],
    "Anonymous.pdf": [        # no year in the name
        "A document with no year in its file name. Pastoral care in Catholic schools is its subject.",
    ],
}


SCAN_TEXT = ("Scanned page about pastoral leadership in schools. The principal exercises pastoral "
             "leadership through care for staff and students alike, and the shepherd metaphor recurs.")

# Image-only files (the text is a picture, as in a scan), for the OCR and Issues logic:
#   Scan1999   A4 pages, each carrying only a residual "downloaded from" line in its text layer
#   Tiny2001   the same, on 90 x 130 pt pages as Acrobat ClearScan makes them (OCR must scale up)
#   Blank2002  one text page followed by three genuinely blank pages: not a problem file
SCANS = {"Scan1999.pdf": (595, 842), "Tiny2001.pdf": (90, 130)}


def _scan_page_image() -> bytes:
    src = pymupdf.open()
    page = src.new_page(width=595, height=842)
    page.insert_textbox(pymupdf.Rect(72, 72, 540, 770), SCAN_TEXT, fontsize=14)
    png = page.get_pixmap(dpi=150).tobytes("png")
    src.close()
    return png


def main() -> None:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.gettempdir()) / "pdfsearch-test" / "pdfs"
    folder.mkdir(parents=True, exist_ok=True)
    for name, pages in PAGES.items():
        doc = pymupdf.open()
        for text in pages:
            page = doc.new_page()
            page.insert_textbox(pymupdf.Rect(72, 72, 540, 770), text, fontsize=11)
        doc.save(folder / name)
        doc.close()
    # An encrypted file, which the indexer must report under Issues rather than crash on
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Secret text that must not be indexed.")
    doc.save(folder / "Locked2001.pdf", encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="secret", owner_pw="secret")
    doc.close()
    # Scans: two pages of image with a residual line of real text, at two page sizes
    png = _scan_page_image()
    for name, (w, h) in SCANS.items():
        doc = pymupdf.open()
        for _ in range(2):
            page = doc.new_page(width=w, height=h)
            page.insert_image(page.rect, stream=png)
            page.insert_text((4, h - 4), "Downloaded from the test corpus 2026", fontsize=max(2.0, w / 120))
        doc.save(folder / name)
        doc.close()
    doc = pymupdf.open()
    doc.new_page().insert_textbox(pymupdf.Rect(72, 72, 540, 770), "A text page followed by blank pages.", fontsize=11)
    for _ in range(3):
        doc.new_page()
    doc.save(folder / "Blank2002.pdf")
    doc.close()
    print(f"Wrote {len(PAGES) + len(SCANS) + 2} PDFs to {folder}")
    print(f'Point a test config at it with  "roots": ["{str(folder).replace(chr(92), "/")}"]')


if __name__ == "__main__":
    main()
