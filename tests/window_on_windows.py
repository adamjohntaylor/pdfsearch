#!/usr/bin/env python3
"""window_on_windows.py - start PDFSearch on a real Windows as a person does, with PDFSearch-RUN.bat, and see its window
open, a second start find it, and closing the window stop it (1.12.0). Run by GitHub on a Windows machine before a
release is published; not for a computer in use, since it closes the Edge of PDFSearch's own profile.

    python -B tests/window_on_windows.py FOLDER        a copy of the program with no settings of its own
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

here = os.path.abspath(sys.argv[1])
port = 5077
profile = os.path.join(os.environ["RUNNER_TEMP"], "pdfsearch-window")
env = dict(os.environ, PDFSEARCH_WINDOW_PROFILE=profile)
os.makedirs(os.path.join(here, "config"), exist_ok=True)
with open(os.path.join(here, "config", "config.json"), "w", encoding="utf-8") as f:
    json.dump({"port": port}, f)


def ping():
    try:
        return json.loads(urllib.request.urlopen("http://localhost:%d/ping" % port, timeout=5).read())
    except OSError:
        return None


def until(what, fn, seconds):
    end = time.time() + seconds
    while time.time() < end:
        got = fn()
        if got:
            print("ok    " + what, flush=True)
            return got
        time.sleep(1)
    sys.exit("FAIL  " + what)


def edges():
    """The windows of PDFSearch's own profile: (process, title)."""
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | Where-Object { $_.CommandLine -like '*pdfsearch-window*' "
          "-and $_.CommandLine -notlike '*--type=*' } | ForEach-Object { $p = Get-Process -Id $_.ProcessId; \"$($p.Id)|$($p.MainWindowTitle)\" }")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout
    return [line.split("|", 1) for line in out.splitlines() if "|" in line]


run = ["cmd", "/c", os.path.join(here, "PDFSearch-RUN.bat")]
subprocess.run(run, env=env, check=True, timeout=600)
print("ok    PDFSearch-RUN.bat made the environment and ended, leaving no console", flush=True)
until("it answers", ping, 90)
until("in a window of its own", lambda: (ping() or {}).get("window"), 60)
until("the window is titled PDFSearch", lambda: any(t.endswith("PDFSearch") for _, t in edges()), 60)
subprocess.run(run, env=env, check=True, timeout=60)
time.sleep(5)
if not ping() or len(edges()) != 1:
    sys.exit("FAIL  a second start: %s, %s" % (ping(), edges()))
print("ok    a second start finds the first", flush=True)
for pid, _ in edges():
    subprocess.run(["powershell", "-NoProfile", "-Command", "[void](Get-Process -Id %s).CloseMainWindow()" % pid])
until("closing the window stops it", lambda: ping() is None, 60)
