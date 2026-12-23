#!/usr/bin/env python3
"""make_release.py - build the release copy of PDFSearch: dist/PDFSearch-<version>.zip (1.12.0; after
Qualcite's tools/make_release.py).

The release holds only what a person needs to set PDFSearch up and use it. It is built from a list of what goes
IN (below), not a list of what stays out, so a file added to the repository later is left out of the release
until it is added here on purpose.

Left out, because they are for building, checking and moving PDFSearch only: CLAUDE*.md, tests/, the git
routines (PDFSearch-PUSH, -UPDATE, -CLONE), the server copy (server/, PDFSearch-DEPLOY, the mirror of the PDFs),
the test and one-off tools, docs/DESIGN.md, docs/FILES.md, docs/RELEASING.md, .github/ and git's own files.

    python -B tools/make_release.py            build dist/PDFSearch-<version>/ and the zip
    python -B tools/make_release.py --check    build, then unzip it elsewhere, start the program from that copy,
                                               index an invented PDF with it and find a word
    python -B tools/make_release.py --version  print the version number only
    --notes FILE                               also write this version's changelog entry to FILE

Run on GitHub by .github/workflows/release.yml. Standard library only (--check needs PDFSearch's own packages).
"""
import argparse
import fnmatch
import glob
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# -- what goes into the release -------------------------------------------------------
FOLDERS = ["app", "images", "mac"]          # copied whole, less the patterns in LEAVE_OUT
FILES = [
    "PDFSearch-RUN.bat",
    "PDFSearch-SETUP.bat",
    "LICENSE",
    "config/config.example.json",
    "docs/INSTALL-ON-A-NEW-PC.txt",
    "docs/PDFSearch-README.md",
    "docs/CHANGELOG.md",
    "docs/THIRD-PARTY-LICENCES.txt",
    "docs/HOWTO-*.md",
    "tools/PDFSearch-requirements.txt",
    "tools/index.bat",                       # the automatic updates and the command-line update
    "tools/auto-index.bat",
    "tools/install-auto-update-task.bat",
    "tools/install-desktop-shortcut.bat",
    "tools/install-components.ps1",          # called by PDFSearch-SETUP.bat: checks for and installs the components
    "tools/set-folder-icon.bat",             # called by PDFSearch-RUN.bat: the folder's icon in Explorer
    "tools/minimise-window.ps1",             # used by PDFSearch-RUN.bat console --min
    "tools/diagnose-issues.py",              # Help names it
]
LEAVE_OUT = ["__pycache__", "*.pyc", "desktop.ini", "Thumbs.db", "*.lnk", "archive"]

# Never in a release: somebody's papers, index or settings. The build stops if any is found.
NEVER = ["*.pdf", "*.db", "*.db-wal", "*.db-shm", "*.log", "*.lock", "config.json", "config.json.*"]
# What a check of the finished copy must not find.
DEVELOPMENT = ["CLAUDE.md", "CLAUDE-log.md", "tests", "server", ".github", ".git", ".gitignore", ".gitattributes",
               "PDFSearch-PUSH.bat", "PDFSearch-UPDATE.bat", "PDFSearch-CLONE.cmd", "PDFSearch-DEPLOY.bat",
               "tools/test_pdfsearch.py", "tools/make_release.py", "docs/DESIGN.md", "docs/FILES.md"]


def version():
    with open(os.path.join(ROOT, "app", "version.py"), encoding="utf-8") as f:
        return re.search(r'^__version__ = "([^"]+)"', f.read(), re.M).group(1)


def left_out(name):
    return any(fnmatch.fnmatch(name, p) for p in LEAVE_OUT)


def wanted():
    """Every file of the release, as paths relative to the PDFSearch folder."""
    out = []
    for folder in FOLDERS:
        for here, dirs, files in os.walk(os.path.join(ROOT, folder)):
            dirs[:] = sorted(d for d in dirs if not left_out(d))
            out += [os.path.relpath(os.path.join(here, f), ROOT).replace(os.sep, "/") for f in sorted(files) if not left_out(f)]
    for pattern in FILES:
        hits = sorted(os.path.relpath(h, ROOT).replace(os.sep, "/") for h in glob.glob(os.path.join(ROOT, *pattern.split("/")))
                      if os.path.isfile(h))
        if not hits:
            sys.exit("make_release: %s is in the list but not in the repository" % pattern)
        out += hits
    return sorted(set(out))


def build():
    v = version()
    name = "PDFSearch-" + v
    dist = os.path.join(ROOT, "dist")
    top = os.path.join(dist, name)
    if os.path.exists(top):
        shutil.rmtree(top)
    files = wanted()
    # PDF.js carries one small PDF of its own for its viewer in some editions; it is not anyone's paper
    bad = [p for p in files if any(fnmatch.fnmatch(os.path.basename(p), n) for n in NEVER) and not p.startswith("app/static/pdfjs/")]
    if bad:
        sys.exit("make_release: stopped, these look like papers, an index or settings: %s" % ", ".join(bad))
    for rel in files:
        dest = os.path.join(top, *rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(os.path.join(ROOT, *rel.split("/")), "rb") as f:
            data = f.read()
        if rel.endswith((".bat", ".cmd", ".ps1", ".txt")):      # as Windows needs them, wherever this is built
            data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        with open(dest, "wb") as f:
            f.write(data)
    zpath = os.path.join(dist, name + ".zip")
    if os.path.exists(zpath):
        os.remove(zpath)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in files:
            info = zipfile.ZipInfo.from_file(os.path.join(top, *rel.split("/")), name + "/" + rel)
            info.compress_type = zipfile.ZIP_DEFLATED
            if rel.endswith(".sh"):
                info.external_attr = 0o100755 << 16             # may be run on a Mac as it is
            with open(os.path.join(top, *rel.split("/")), "rb") as f:
                z.writestr(info, f.read())
    print("PDFSearch %s: %d files, %.1f MB" % (v, len(files), os.path.getsize(zpath) / 1e6))
    print("written: dist/%s.zip" % name)
    return zpath, name


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def check(zpath, name):
    """Unzip the release somewhere else, and use it: start it with no settings, choose a folder, index, search."""
    import pymupdf
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zpath) as z:
            z.extractall(tmp)
        here = os.path.join(tmp, name)
        for gone in DEVELOPMENT:
            if os.path.exists(os.path.join(here, gone)):
                sys.exit("make_release --check: %s is in the release" % gone)
        papers = os.path.join(tmp, "papers")
        os.makedirs(papers)
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 100), "The shepherd keeps the flock.")
        doc.save(os.path.join(papers, "Nobody2001.pdf"))
        port = free_port()
        os.makedirs(os.path.join(here, "config"), exist_ok=True)
        with open(os.path.join(here, "config", "config.json"), "w", encoding="utf-8") as f:
            json.dump({"port": port}, f)
        p = subprocess.Popen([sys.executable, "-B", os.path.join("app", "app.py"), "--no-browser"], cwd=here,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        base = "http://localhost:%d/" % port

        def ask(path, body=None, form=False):
            data = None if body is None else body.encode() if form else json.dumps(body).encode()
            kind = "application/x-www-form-urlencoded" if form else "application/json"
            with urllib.request.urlopen(urllib.request.Request(base + path, data, {"Content-Type": kind}), timeout=10) as r:
                return r.read().decode("utf-8")
        try:
            got = {}
            for _ in range(60):
                time.sleep(0.5)
                try:
                    got = json.loads(ask("ping"))
                    break
                except OSError:
                    if p.poll() is not None:
                        break
            if got.get("version") != version():
                sys.exit("make_release --check: the released copy did not start, or says another version (%s)" % got)
            for page in ("", "settings", "issues", "help"):
                ask(page)
            ask("settings/collection", {"roots": [papers]})
            ask("reindex", "", form=True)
            for _ in range(60):
                time.sleep(0.5)
                if not json.loads(ask("status"))["running"]:
                    break
            if "Nobody2001.pdf" not in ask("?q=shepherd+w/3+flock"):
                sys.exit("make_release --check: the released copy did not find the word in the test paper")
        finally:
            p.terminate()
            p.wait(timeout=10)
    print("check: the released copy starts, shows version %s, indexes a paper and finds it" % version())


def notes(path):
    """This version's entry in docs/CHANGELOG.md, for the GitHub release's description."""
    v = version()
    with open(os.path.join(ROOT, "docs", "CHANGELOG.md"), encoding="utf-8") as f:
        m = re.search(r"^## %s\b.*?\n(.*?)(?=^## |\Z)" % re.escape(v), f.read(), re.M | re.S)
    if not m:
        sys.exit("make_release: docs/CHANGELOG.md has no entry for %s" % v)
    with open(path, "w", encoding="utf-8") as f:
        f.write(m.group(1).strip() + "\n\n**To install:** download PDFSearch-%s.zip below, unzip it outside OneDrive, and "
                "double-click PDFSearch-SETUP.bat. **To bring an installed copy up to date:** close PDFSearch and unzip over "
                "the same folder; the settings and the index are kept.\n" % v)


def main():
    ap = argparse.ArgumentParser(description="Build the release copy of PDFSearch.")
    ap.add_argument("--check", action="store_true", help="also use the program from the unzipped release")
    ap.add_argument("--notes", metavar="FILE", help="also write this version's changelog entry to FILE")
    ap.add_argument("--version", action="store_true", help="print the version number and stop")
    a = ap.parse_args()
    if a.version:
        print(version())
        return
    if a.notes:
        notes(a.notes)
    zpath, name = build()
    if a.check:
        check(zpath, name)


if __name__ == "__main__":
    main()
