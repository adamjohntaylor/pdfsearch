#!/usr/bin/env python3
"""browser_check.py - drive PDFSearch's pages in a headless browser, on invented PDFs, on a spare port. Not part of
test_app.py: it needs Playwright and a Chromium on this computer (a Claude session has both).

    python -B tests/browser_check.py [--shots FOLDER]

Prints one line per check and exits 1 if any failed.
"""
import argparse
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
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    print("%s  %s%s" % ("ok  " if ok else "FAIL", name, "  [%s]" % (detail,) if detail != "" and not ok else ""), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="")
    shots = ap.parse_args().shots
    from playwright.sync_api import sync_playwright
    tmp = Path(tempfile.mkdtemp(prefix="pdfsearch-browser-"))
    here = tmp / "PDFSearch"
    shutil.copytree(ROOT / "app", here / "app", ignore=shutil.ignore_patterns("__pycache__"))
    (here / "config").mkdir()
    pdfs = tmp / "pdfs"
    subprocess.run([sys.executable, "-B", str(ROOT / "tools" / "make-test-pdfs.py"), str(pdfs)], stdout=subprocess.DEVNULL, check=True)
    # one paper long enough to fill the pane, with its words on several pages
    import pymupdf
    doc = pymupdf.open()
    for n in range(1, 7):
        page = doc.new_page()
        for k in range(40):
            page.insert_text((60, 70 + 17 * k), "Line %d of page %d speaks of teachers, schools and the ordinary day." % (k, n), fontsize=11)
        page.insert_text((60, 760), "Here pastoral care meets the power of the shepherd, on page %d." % n, fontsize=11)
    (pdfs / "Themes").mkdir()
    doc.save(str(pdfs / "Themes" / "Longpaper2020.pdf"))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    (here / "config" / "config.json").write_text(json.dumps({"roots": [], "db": "index/index.db", "port": port}))
    server = subprocess.Popen([sys.executable, "-B", str(here / "app" / "app.py"), "--no-browser"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = "http://localhost:%d/" % port
    for _ in range(100):
        try:
            urllib.request.urlopen(base + "ping", timeout=2)
            break
        except OSError:
            time.sleep(0.1)
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base.rstrip("/"))
            p = ctx.new_page()
            wrong = []
            p.on("pageerror", lambda e: wrong.append(str(e)))

            def shot(name):
                if shots:
                    os.makedirs(shots, exist_ok=True)
                    p.screenshot(path=os.path.join(shots, name + ".png"))

            def rect(sel):
                return p.eval_on_selector(sel, "e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }")

            # ---- a new computer: no folder, then one chosen on the Settings page
            p.goto(base)
            check("with nothing indexed the Search page says where to begin", p.locator("#empty").is_visible())
            p.goto(base + "settings")
            check("Settings: every section is shut at first", p.locator("details.card").count() == 4 and p.locator("details.card[open]").count() == 0)
            shot("settings-shut")
            p.click("#ocr > summary h2")
            check("a click on its heading opens a section", p.locator("details.card[open]").count() == 1 and p.locator("#ocr-language").is_visible())
            p.click("#ocr > summary button.info")
            check("its i button opens the pop-up and leaves the section as it was", p.locator("dialog[open]").count() == 1 and p.locator("#ocr[open]").count() == 1)
            p.keyboard.press("Escape")
            p.click("[data-fold-all='']")
            check("Collapse all shuts them", p.locator("details.card[open]").count() == 0)
            p.click("[data-fold-all='1']")
            check("Expand all opens them", p.locator("details.card[open]").count() == 4)
            p.click("#look .to-top a")
            p.wait_for_function("scrollY === 0")
            check("Return to top, at the foot of each section, goes to the top", p.locator("details.card[open] .to-top a").count() == 4)
            check("Save waits for a change", p.locator("#save-roots").is_disabled())
            p.fill("#new-root", str(tmp / "nowhere"))
            p.click("#add-root")
            p.click("#save-roots")
            p.wait_for_selector("#roots-err:visible")
            check("a folder that is not there is refused in words", "was not found" in p.inner_text("#roots-err"))
            p.click("#roots [data-remove]")
            p.click("[data-browse=new-root]")
            p.wait_for_selector("#pick[open]")
            p.evaluate("at => { const b = document.createElement('button'); b.dataset.at = at; document.querySelector('#pick .list').appendChild(b); b.click(); }", str(tmp))
            p.wait_for_selector("#pick .list button:text-is('pdfs')")
            shot("browse")
            p.click("#pick .list button:text-is('pdfs')")
            p.wait_for_function("document.querySelector('#pick .count').textContent.startsWith('9 PDFs')")
            check("Browse shows the PDFs in a folder", True)
            p.click("#pick [data-use]")
            check("the folder is put on the list", p.locator("#roots tr").count() == 1)
            with p.expect_navigation():
                p.click("#save-roots")
            check("saved, and it says what to do next", "Press Update index" in p.inner_text("#roots-said"))
            check("the sections are as they were left when the page loads again", p.locator("details.card[open]").count() == 4)
            check("the folder is marked found", p.locator("#roots .pill.ok").count() == 1)
            shot("settings")
            links = p.locator("#nav a").all_inner_texts()
            check("Index is in the bar, immediately to the left of Settings", [x.split()[0] for x in links] == ["Search", "Issues", "Index", "Settings"], links)
            p.click("#nav a:has-text('Index')")
            check("the Index page: the index is no longer a section of Settings", p.locator("h1").inner_text().startswith("Index") and p.locator("#index-state").inner_text() == "Empty")
            p.click("#index form button.primary")
            p.wait_for_selector("#strip .said", timeout=20000)
            check("the strip says what came of it", "9 added" in p.inner_text("#strip"), p.inner_text("#strip"))
            check("an update started on the Index page comes back to it", p.url.endswith("/index"), p.url)
            shot("index")
            p.click("[data-dismiss]")
            p.reload()
            check("the strip stays away once closed", not p.locator("#strip").is_visible())
            p.goto(base + "settings")
            p.click("#test-ocr")
            p.wait_for_selector("#ocr-out .good, #ocr-out .error", timeout=60000)
            check("Test OCR now gives an answer", p.locator("#ocr-out .good").count() == 1 or not shutil.which("tesseract"), p.inner_text("#ocr-out"))
            p.goto(base + "index")
            p.click("[data-dialog=ask-rebuild]")
            check("a rebuild asks first, with the numbers", "9 documents" in p.inner_text("#ask-rebuild"))
            shot("rebuild")
            p.keyboard.press("Escape")

            # ---- searching, and the pane below
            p.goto(base)
            shot("start")
            p.fill("input.q", "pastoral w/9 power")
            p.press("input.q", "Enter")
            p.wait_for_selector("#results")
            check("results", "documents" in p.inner_text(".summary strong"), p.inner_text(".summary"))
            row = p.locator("article.doc", has_text="Longpaper2020")
            check("the subfolder is shown", row.locator(".folder").inner_text() == "Themes")
            row.locator("summary .pp").click()
            check("a click unfolds the hits", row.locator("li.hit").first.is_visible() and row.locator("li.hit").count() == 6)
            row.locator("li.hit .snip a").nth(1).click()
            f = p.frame_locator("#pane-frame")
            f.locator("mark.focus").first.wait_for()
            check("a hit opens as page text with its matches outlined", f.locator("mark.focus").count() >= 2)
            check("inside the pane there is no bar at the top", not f.locator("#top").is_visible() and not f.locator("#credit").is_visible())
            check("the outlined match is in view", f.locator("mark.focus").first.evaluate("e => { const r = e.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; }"))
            check("the hit in the pane is marked in the list", row.locator("li.hit").nth(1).evaluate("e => e.classList.contains('current')"))
            r = rect("#pane")
            check("the pane is across the lower half", r[0] == 0 and abs(r[1] - 450) < 3 and r[2] == 1440, r)
            shot("below")
            p.keyboard.press("ArrowDown")
            p.wait_for_function("document.querySelector('#pane-frame').src.includes('page/') && document.querySelectorAll('li.hit')[0] !== undefined")
            p.wait_for_timeout(500)
            check("the down arrow goes to the next hit, and the pane follows", row.locator("li.hit").nth(2).evaluate("e => e.classList.contains('current')"))
            p.click("#pane-pdf")
            f.locator(".textLayer .highlight.focus").first.wait_for(timeout=30000)
            check("open PDF here: the viewer, with the snippet's matches outlined", True)
            shot("pdf")
            p.keyboard.press("Escape")
            p.locator("body").click(position={"x": 700, "y": 230})
            p.wait_for_timeout(100)
            check("a click outside closes the pane below the results", not p.locator("#reading-pane").is_visible())
            p.click("#copy-names")
            p.wait_for_selector("#toast:visible")
            check("copy file names", "Longpaper2020" in p.evaluate("navigator.clipboard.readText()"))
            p.click("#helplink")
            p.click("#nav-search")
            check("Search in the bar goes back to the last results", p.locator("#results").count() == 1 and "w%2F9" in p.url, p.url)
            p.fill("form.within input[type=text]", "shepherd")
            p.click(".within-go")
            check("search within the results", "within results for" in p.inner_text(".trail"))

            # ---- the pane beside, chosen in Settings
            p.goto(base + "settings")
            p.select_option("#set-split", "side")
            p.goto(base + "?q=pastoral+w/9+power&sort=filename")
            p.frame_locator("#pane-frame").locator("mark.focus").first.wait_for()
            r, top = rect("#pane"), rect("#top")
            check("beside: the pane opens by itself with the first hit", p.locator("#pane-name").inner_text() != "")
            check("beside: it stands under the bar, which keeps the whole width", abs(r[1] - top[3]) < 2 and top[2] == 1440 and r[0] == 720 and r[3] == 900, (r, top))
            check("beside: the results stop where the pane begins", rect("main")[2] <= 721, rect("main"))
            shot("beside")
            p.mouse.move(720, 500); p.mouse.down(); p.mouse.move(560, 500); p.mouse.up()
            r, top = rect("#pane"), rect("#top")
            check("beside: its edge is dragged", abs(r[0] - 560) < 3 and abs(rect("main")[2] - 560) < 3 and top[2] == 1440, (r, top))

            # ---- - and +
            for _ in range(2):
                p.click("#zoom-in")
            r, top = rect("#pane"), rect("#top")
            check("+ makes the page larger, and the pane keeps its place", abs(r[1] - top[3]) < 2 and abs(top[2] - 1440) < 2 and abs(rect("main")[2] - 560) < 3 and r[2] == 1440, (r, top, rect("main")))
            shot("larger")
            p.reload()
            check("the size is kept", p.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--z').trim()") == "1.25")
            p.click("#zoom-out"); p.click("#zoom-out")

            # ---- the PDF first, whole page
            p.goto(base + "settings")
            p.select_option("#set-view", "pdf")
            p.goto(base + "?q=pastoral+w/9+power&filename=Longpaper")
            f = p.frame_locator("#pane-frame")
            f.locator(".textLayer .highlight").first.wait_for(timeout=30000)
            p.wait_for_timeout(1200)
            whole = f.locator(".page").first.evaluate("e => { const r = e.getBoundingClientRect(); return [r.top, r.bottom, innerHeight]; }")
            check("beside, a PDF shows its whole page", whole[0] >= 0 and whole[1] - 9 <= whole[2], whole)      # PDF.js draws 9 pixels of border round it
            shot("beside-pdf")
            p.evaluate("localStorage.clear()")

            # ---- the themes, chosen in Settings
            p.goto(base + "settings")
            band = "getComputedStyle(document.getElementById('top')).backgroundColor"
            seen = {p.evaluate(band)}
            for theme in THEMES[1:]:
                p.select_option("#set-theme", theme)
                seen.add(p.evaluate(band))
                check("theme %s: taken at once" % theme, p.evaluate("document.documentElement.dataset.theme") == theme)
            check("the six themes have six bands", len(seen) == 6, seen)
            p.goto(base + "?q=pastoral")
            check("the theme is kept, and is on every page", p.evaluate("document.documentElement.dataset.theme") == THEMES[-1])
            p.goto(base + "settings")
            check("Settings shows the theme chosen", p.input_value("#set-theme") == THEMES[-1])
            p.select_option("#set-theme", "plum")
            check("plum is PDFSearch as it was", p.evaluate("document.documentElement.dataset.theme") is None and p.evaluate(band) in seen)
            p.click("[data-fold-all='']")
            p.goto(base + "settings#ocr")
            check("a link to a section opens it", p.locator("#ocr[open]").count() == 1 and p.locator("details.card[open]").count() == 1)

            # ---- Help folds as Settings does
            p.goto(base + "help")
            n = p.locator("details.card").count()
            check("Help: every section is shut at first", n > 5 and p.locator("details.card[open]").count() == 0, n)
            shot("help-shut")
            p.click(".toc a >> nth=2")
            check("Help: a link in the contents opens its section", p.locator("details.card[open]").count() == 1 and p.evaluate("document.querySelector('details.card[open]').id === location.hash.slice(1)"))
            p.click("[data-fold-all='1']")
            check("Help: Expand all opens them, each with Return to top", p.locator("details.card[open]").count() == n and p.locator("details.card[open] .to-top a").count() == n)
            p.click("details.card >> nth=-1 >> .to-top a")
            p.wait_for_function("scrollY === 0")
            p.click("[data-fold-all='']")
            check("Help: Collapse all shuts them", p.locator("details.card[open]").count() == 0)
            p.goto(base + "help#reading-pane")
            p.wait_for_timeout(300)
            check("Help: a link to a heading inside a section opens that section", p.locator("details.card[open]").count() == 1 and p.locator("#reading-pane").is_visible())

            # ---- every page: pop-ups, narrow windows, no error in a script
            p.goto(base + "?q=pastoral")
            for b in p.locator("button.info").all():
                b.click()
                check("pop-up: %s" % p.locator("dialog[open] .head span").inner_text(), len(p.locator("dialog[open]").inner_text()) > 150)
                p.keyboard.press("Escape")
            p.click("[data-dialog=i-syntax]")
            shot("pop-up")
            p.mouse.click(5, 5)
            check("a click outside shuts a pop-up", p.locator("dialog[open]").count() == 0)
            for w in (420, 760, 1280, 1900):
                p.set_viewport_size({"width": w, "height": 900})
                for path in ("", "?q=pastoral+OR+leadership", "index", "settings", "issues", "help"):
                    p.goto(base + path)
                    over = p.evaluate("document.documentElement.scrollWidth - innerWidth")
                    check("%d wide, /%s: nothing runs off the side" % (w, path), over <= 0, over)
                    if w in (420, 1280):
                        shot("%d-%s" % (w, re.sub(r"\W+", "", path) or "search"))
            p.set_viewport_size({"width": 1440, "height": 900})

            # ---- every theme, light and dark: words can be read on every ground
            for theme in THEMES:
                p.evaluate("t => localStorage.setItem('pdfsearch.theme', t)", theme)
                for scheme in ("light", "dark"):
                    p.emulate_media(color_scheme=scheme)
                    for path in ("?q=pastoral+OR+leadership", "index", "settings", "issues", "help"):
                        p.goto(base + path)
                        p.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
                        if path in ("settings", "?q=pastoral+OR+leadership"):
                            shot("%s-%s-%s" % (theme, scheme, "settings" if path == "settings" else "results"))
                        weak = p.evaluate(CONTRAST)
                        check("%s, %s, /%s: every word has a contrast of 4.5 or more" % (theme, scheme, path), not weak, weak[:4])
            p.evaluate("localStorage.removeItem('pdfsearch.theme')")
            p.emulate_media(color_scheme="light")
            check("no error in any script", not wrong, wrong[:3])
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
        shutil.rmtree(tmp, ignore_errors=True)
    print("%d of %d" % (sum(RESULTS), len(RESULTS)))
    return 0 if all(RESULTS) else 1


THEMES = ("plum", "midnight", "forest", "claret", "lagoon", "graphite")      # the first is PDFSearch with no theme named

CONTRAST = r"""() => {
  const lum = c => { const f = c.map(v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
  const col = s => { const m = s.match(/[\d.]+/g).map(Number); return m.length < 4 ? m.concat(1) : m; };
  const over = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3]));
  const out = [];
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) {
    const e = n.parentElement;
    if (!n.nodeValue.trim() || !e.checkVisibility({opacityProperty: true}) || e.closest('script,style,:disabled,option')) continue;
    const grounds = [];
    for (let x = e; x; x = x.parentElement) { const g = col(getComputedStyle(x).backgroundColor); if (g[3]) { grounds.push(g); if (g[3] === 1) break; } }
    let g = [255, 255, 255];
    grounds.reverse().forEach(k => { g = over(k, g); });
    const f = over(col(getComputedStyle(e).color), g);
    const a = lum(f), b = lum(g), r = (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
    if (r < 4.5) out.push(n.nodeValue.trim().slice(0, 30) + ' ' + r.toFixed(2));
  }
  return [...new Set(out)];
}"""

if __name__ == "__main__":
    sys.exit(main())
