r"""
Make a small folder of synthetic PDFs for testing PDFSearch without touching the real collection.

    python tools\make-test-pdfs.py [folder]        default: %TEMP%\pdfsearch-test\pdfs

The files follow the firstauthorYEAR naming convention and are written so that the queries in
tools\test_pdfsearch.py have known answers. One file is deliberately encrypted and one has text
containing "<" and ">" so that the HTML escaping of snippets is exercised. Needs PyMuPDF (it is in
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
    print(f"Wrote {len(PAGES) + 1} PDFs to {folder}")
    print(f'Point a test config at it with  "roots": ["{str(folder).replace(chr(92), "/")}"]')


if __name__ == "__main__":
    main()
