"""settings.py - what the Settings page does (1.12.0): the collection's folders, OCR, and a look at a
folder for the Browse box. Written so that config\\config.json need never be edited by hand.

The file is rewritten whole, through a temporary file, so that a stop half way cannot leave half a file;
the one before it is kept beside it as config.json.bak. Keys this module does not know are kept as they are.
Nothing here touches a PDF or the index.
"""
from __future__ import annotations

import json
import os
import re
import string
import subprocess
import sys
import time
from pathlib import Path

import indexer


class SettingsError(ValueError):
    """What was asked for cannot be saved. The message is shown on the page."""


def save(changes: dict, path: Path | None = None) -> dict:
    """Write these keys into config.json and return the settings as the program will use them."""
    path = Path(path or indexer.CONFIG_PATH)
    raw = indexer.read_config_file(path)
    raw.setdefault("db", "index/index.db")
    for key, value in changes.items():
        if value is None:
            raw.pop(key, None)
        else:
            raw[key] = value
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".new")
    tmp.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if path.exists():
        path.with_name(path.name + ".bak").write_bytes(path.read_bytes())
    os.replace(tmp, path)
    return indexer.load_config()


def norm(folder: str) -> str:
    """A folder's path in one form, to compare two of them."""
    s = str(folder).replace("\\", "/").rstrip("/")
    return s.lower() if sys.platform in ("win32", "darwin") else s


def inside(a: str, b: str) -> bool:
    return norm(a).startswith(norm(b) + "/")


def clean_roots(wanted, now: list[str]) -> list[str]:
    """The folders asked for, checked. A folder already on the list may be out of reach (a drive that is
    not mapped today); a new one must be there. One folder may not be inside another: its PDFs would be
    counted twice, and taking one of the two off the list would do nothing."""
    if not isinstance(wanted, list) or not all(isinstance(x, str) for x in wanted):
        raise SettingsError("The list of folders could not be read.")
    out: list[str] = []
    known = {norm(x): x for x in now}
    for given in wanted:
        s = given.strip().strip('"').strip()          # as "Copy as path" in Explorer gives it
        if not s:
            continue
        s = os.path.expanduser(s)
        if norm(s) in known:
            s = known[norm(s)]                        # as it was, so nothing is indexed again for its spelling
        else:
            if not (os.path.isabs(s) or re.match(r"^[A-Za-z]:[\\/]", s)):
                raise SettingsError(f"{given} is not a whole path. Give it from the drive, for example V:/PDFs.")
            if not os.path.isdir(s):
                raise SettingsError(f"{given} was not found on this computer.")
            s = s.replace("\\", "/") if sys.platform == "win32" else s
            if len(s) > 3:
                s = s.rstrip("/")
        if norm(s) not in {norm(x) for x in out}:
            out.append(s)
    for a in out:
        for b in out:
            if inside(a, b):
                raise SettingsError(f"{a} is inside {b}, which already takes in its subfolders. Keep one of the two.")
    return out


def clean_ocr(ocr, language, folder) -> dict:
    language = str(language or "eng").strip()
    if not re.fullmatch(r"[A-Za-z_]+(\+[A-Za-z_]+)*", language):
        raise SettingsError("The language is Tesseract's short name for it, such as eng, or several joined by +, such as eng+fra.")
    folder = str(folder or "").strip().strip('"').strip()
    if folder.lower().endswith("tesseract.exe"):
        folder = folder[: -len("tesseract.exe")]
    folder = folder.replace("\\", "/").rstrip("/") if sys.platform == "win32" else folder.rstrip("/")
    if folder and not indexer.shutil.which("tesseract", path=folder):
        raise SettingsError(f"Tesseract is not in {folder}. Choose the folder that holds tesseract.exe, or leave the box empty.")
    return {"ocr": bool(ocr), "ocr_language": language, "tesseract": folder or None}


# --------------------------------------------------------------------------- #
# The Browse box
# --------------------------------------------------------------------------- #
def places() -> list[dict]:
    """Where a person would start looking: home, OneDrive, the drives."""
    out, seen = [], set()

    def add(label, path):
        if path and os.path.isdir(path) and norm(path) not in seen:
            seen.add(norm(path))
            out.append({"label": label, "path": path})
    add("Home", os.path.expanduser("~"))
    for key in ("OneDriveCommercial", "OneDrive"):
        add("OneDrive", os.environ.get(key))
    if sys.platform == "win32":
        for letter in string.ascii_uppercase:
            add(letter + ":", letter + ":\\")
    else:
        add("/", "/")
    return out


def look(at: str) -> dict:
    """The folders in a folder, and how many PDFs lie directly in it. Names only; nothing is opened."""
    at = os.path.abspath(os.path.expanduser(at.strip() or "~"))
    if not os.path.isdir(at):
        raise SettingsError(f"{at} was not found on this computer.")
    folders, pdfs = [], 0
    try:
        with os.scandir(at) as entries:
            for e in entries:
                try:
                    if e.is_dir():
                        if not e.name.startswith((".", "$")):
                            folders.append(e.name)
                    elif e.name.lower().endswith(".pdf"):
                        pdfs += 1
                except OSError:
                    continue
    except OSError as exc:
        raise SettingsError(f"{at} could not be opened: {exc.strerror or exc}.") from exc
    parent = os.path.dirname(at)
    return {"at": at, "parent": parent if parent != at else "", "pdfs": pdfs, "sep": os.sep,
            "folders": sorted(folders, key=str.lower), "places": places()}


# --------------------------------------------------------------------------- #
# OCR
# --------------------------------------------------------------------------- #
def _ask(exe: str, *args: str) -> str:
    try:
        out = subprocess.run([exe, *args], capture_output=True, timeout=30, **indexer.NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return (out.stdout or out.stderr).decode("utf-8", "replace")


def ocr_state(cfg: dict) -> dict:
    exe = indexer.find_tesseract(cfg)
    return {"found": bool(exe), "program": exe or "", "folder": cfg.get("tesseract") or "",
            "always": bool(cfg.get("ocr")), "language": cfg.get("ocr_language") or "eng"}


TEST_WORDS = "pastoral power and the care of the flock"


def ocr_test(cfg: dict) -> dict:
    """Draw a page with known words, have it read as a scan is read during an update, and compare."""
    import pymupdf
    exe = indexer.use_tesseract(cfg)
    if not exe:
        return {"ok": False, "why": "Tesseract was not found on this computer."}
    m = re.search(r"tesseract\s+v?([\w.\-]+)", _ask(exe, "--version"), re.I)
    version = m.group(1) if m else ""
    have = {x.strip() for x in _ask(exe, "--list-langs").splitlines()[1:] if x.strip()}
    missing = [x for x in cfg["ocr_language"].split("+") if have and x not in have]
    if missing:
        return {"ok": False, "version": version,
                "why": f"Tesseract has no language called {', '.join(missing)}. It has: {', '.join(sorted(have))}."}
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 140), TEST_WORDS, fontsize=16)
    t0 = time.time()
    got = indexer.clean_text(indexer.ocr_page(page, cfg["ocr_language"]))
    doc.close()
    seconds = round(time.time() - t0, 1)
    want = TEST_WORDS.split()
    read = sum(1 for w in want if w in got.lower().split())
    ok = read >= len(want) - 1
    return {"ok": ok, "version": version, "seconds": seconds,
            "why": "" if ok else (f"Tesseract ran, but read {read} of the {len(want)} words on the test page.")}
