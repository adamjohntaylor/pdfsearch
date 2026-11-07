#!/usr/bin/env bash
# PDFSearch - start the search server (macOS / Linux counterpart of ..\PDFSearch-RUN.bat).
# Lives in mac/ so the program root stays Windows-only; see mac/README-MAC.md.
# Creates the Python environment on first run. Needs python3 (3.11+) on PATH;
# on a Mac: "brew install python" (and "brew install tesseract" if OCR is wanted).
set -e
cd "$(dirname "$0")/.."   # the program folder (parent of mac/)
if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 was not found. Install Python 3 (e.g. from python.org or Homebrew) and run this again."
    exit 1
fi
if [ ! -x ".venv/bin/python" ]; then
    echo "Creating Python environment ..."
    python3 -m venv .venv
    .venv/bin/python -m pip install --quiet --upgrade pip
    .venv/bin/python -m pip install --quiet -r tools/PDFSearch-requirements.txt
fi
exec .venv/bin/python app/app.py
