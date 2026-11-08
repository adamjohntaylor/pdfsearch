"""
Reset "No recoverable text" (no_text) rows in the Issues table so that the next "Update with OCR"
revisits those files.

Needed once on any index whose OCR run happened without Tesseract installed before 1.10.7: the
indexer then filed every scanned file as no_text ("OCR ran and found nothing"), a type later OCR
runs deliberately skip. Reads config/config.json like the program does; safe to run repeatedly.

    Windows:  .venv\\Scripts\\python.exe tools\\reset-ocr-issues.py
    VM:       cd ~/pdfsearch && .venv/bin/python tools/reset-ocr-issues.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
from indexer import connect, load_config  # noqa: E402

cfg = load_config()
con = connect(cfg["db_path"])
n = con.execute("UPDATE issues SET issue_type='scanned_pdf', severity='error'"
                " WHERE issue_type='no_text'").rowcount
con.commit()
con.close()
print(f"{n} file(s) reset from 'No recoverable text' to 'Scanned, no text layer' in {cfg['db_path']}.")
print("Now run \"Update with OCR\" (with Tesseract installed) to read them." if n else "Nothing to do.")
