# PDFSearch on a Mac (or Linux)

Everything macOS-specific lives in this folder so that the program root stays
Windows-only. The Python program itself (`app/`) is platform-neutral; only the
launchers differ.

## Status (November 2026)

Only the basics exist: a launcher. The rest of the macOS port — an
installer, scheduled index updates, a Finder-clickable wrapper, detection of
synced folders — is **on hold**. The first Mac installation planned is Josh's,
at Christmas 2026, and will be set up by hand using the steps below.

## What is here

| File | What it does |
|---|---|
| `PDFSearch-RUN.sh` | Starts the server: changes to the program folder, needs `python3` on PATH, creates `.venv` and installs `tools/PDFSearch-requirements.txt` on first run, then runs `app/app.py`. Equivalent of `PDFSearch-RUN.bat` without the console cosmetics. |
| `README-MAC.md` | This file. |

## Installing by hand

1. Install Homebrew (https://brew.sh), then `brew install python` and, if OCR
   is wanted, `brew install tesseract`.
2. Copy or clone the program folder somewhere **not synced** — e.g.
   `~/Utilities/pdfSearch`. Avoid Desktop and Documents if iCloud's
   "Desktop & Documents Folders" syncing is on, and avoid
   `~/Library/CloudStorage/...` (OneDrive, Dropbox, Google Drive) and
   `~/Library/Mobile Documents` (iCloud Drive). The PDF collection itself may
   be in a synced folder; the program and index must not be.
3. Do not copy `.venv/` or `index/` from a Windows machine; both are rebuilt.
4. Create `config/config.json` from `config/config.example.json`. Use
   forward-slash paths, e.g.
   `"roots": ["/Users/josh/Library/CloudStorage/OneDrive-Personal/PDFs"]`,
   keep `"db": "index/index.db"`, and set `"tesseract": null` (Homebrew puts
   `tesseract` on PATH) or the Homebrew bin folder (`/opt/homebrew/bin` on
   Apple Silicon, `/usr/local/bin` on Intel).
5. In Terminal: `chmod +x mac/PDFSearch-RUN.sh` once, then
   `mac/PDFSearch-RUN.sh`. The first run builds the environment; the browser
   opens at `http://localhost:5055/`. Build the index with **Update index**.
6. Stop the server with Ctrl-C in Terminal.

"Open in app" uses `open`, "Show in folder" uses `open -R` (Finder); both
are handled by the helpers in `app/app.py`.

## Not done (if the port is resumed)

- `mac/setup.sh`: Homebrew-based counterpart of `PDFSearch-SETUP.bat`.
- `mac/index.sh` and `mac/auto-index.sh` plus a `launchd` agent plist in
  `~/Library/LaunchAgents` (`StartInterval` 7200, `RunAtLoad`) to replace
  the two Task Scheduler jobs.
- A `PDFSearch.command` wrapper so the server can be started from Finder.
- A macOS section in `docs/INSTALL-ON-A-NEW-PC.txt` and the README.
