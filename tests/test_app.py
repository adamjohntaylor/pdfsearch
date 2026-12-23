#!/usr/bin/env python3
"""test_app.py - the checks of the program round the search engine (1.12.0): who may ask, the Settings page, the
words of the pages, the index job, the window of its own, and the release. The engine's own checks are
tools/test_pdfsearch.py.

    python -B tests/test_app.py            (on Windows: tools\\Check-on-Windows.bat runs both)

Invented PDFs in a temporary folder only. The real settings, index and collection are never read: the program
is run from a copy.
"""
import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="pdfsearch-app-"))
HERE = TMP / "PDFSearch"                         # a copy of the program, with its own config and index
shutil.copytree(ROOT / "app", HERE / "app", ignore=shutil.ignore_patterns("__pycache__"))
(HERE / "config").mkdir()
CONFIG = HERE / "config" / "config.json"
PDFS = TMP / "pdfs"


def make_pdfs():
    spec = importlib.util.spec_from_file_location("make_test_pdfs", ROOT / "tools" / "make-test-pdfs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    argv, out, sys.argv = sys.argv, sys.stdout, ["make-test-pdfs.py", str(PDFS)]
    with open(os.devnull, "w") as nowhere:
        sys.stdout = nowhere
        try:
            mod.main()
        finally:
            sys.argv, sys.stdout = argv, out


make_pdfs()
CONFIG.write_text(json.dumps({"roots": [str(PDFS)], "db": "index/index.db", "port": 5055, "kept": "as it is"}), encoding="utf-8")
sys.path.insert(0, str(HERE / "app"))
import app as program                            # noqa: E402
import indexer                                   # noqa: E402
import settings                                  # noqa: E402
import window                                    # noqa: E402
import wording                                   # noqa: E402

client = program.app.test_client()
OTHER = {"Origin": "https://elsewhere.example"}


def finish():
    for _ in range(600):
        if not program.INDEX_STATE["running"]:
            return
        time.sleep(0.05)
    raise AssertionError("the index job did not end")


def update(**form):
    r = client.post("/reindex", data=form)
    finish()
    return r


def quiet(fn, *a, **k):
    out, err = sys.stdout, sys.stderr
    with open(os.devnull, "w") as nowhere:
        sys.stdout = sys.stderr = nowhere
        try:
            return fn(*a, **k)
        finally:
            sys.stdout, sys.stderr = out, err


def setUpModule():
    quiet(update)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


class WhoMayAsk(unittest.TestCase):
    """Until 1.12.0 a page of any website could delete and rebuild the index by posting a form."""

    def test_a_form_of_another_site_is_refused(self):
        before = dict(program.INDEX_STATE)
        for headers in (OTHER, {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site", "Origin": "http://localhost:8765"},
                        {"Origin": "null"}):
            r = client.post("/reindex", data={"rebuild": "1"}, headers=headers)
            self.assertEqual(r.status_code, 403, headers)
        self.assertEqual(before["ended"], program.INDEX_STATE["ended"])
        for path in ("/stop", "/open/1", "/reveal/1", "/open-path?p=x", "/settings/collection", "/settings/ocr",
                     "/settings/look", "/settings/ocr-test", "/outside"):
            self.assertEqual(client.post(path, json={}, headers=OTHER).status_code, 403, path)

    def test_our_own_pages_and_no_browser_at_all_are_let_in(self):
        for headers in ({"Sec-Fetch-Site": "same-origin"}, {"Origin": "http://localhost"}, {}):
            self.assertEqual(client.post("/settings/look", json={"at": str(TMP)}, headers=headers).status_code, 200, headers)

    def test_nothing_is_done_by_following_a_link(self):
        for path in ("/open/1", "/reveal/1", "/open-path?p=x", "/reindex", "/stop"):
            self.assertEqual(client.get(path).status_code, 405, path)

    def test_only_this_computers_names(self):
        for host, code in (("localhost:5055", 200), ("127.0.0.1:5055", 200), ("pdfsearch:5055", 200), ("[::1]:5055", 200),
                           ("elsewhere.example", 403), ("localhost.elsewhere.example:5055", 403)):
            self.assertEqual(client.get("/ping", headers={"Host": host}).status_code, code, host)

    def test_not_in_another_sites_frame(self):
        self.assertEqual(client.get("/").headers["X-Frame-Options"], "SAMEORIGIN")


class Pages(unittest.TestCase):
    def test_every_page(self):
        for path in ("/", "/?q=pastoral", "/?q=pastoral&within=power", "/?q=zzzz", "/?q=(", "/issues", "/index", "/settings", "/help",
                     "/issues.csv", "/export.csv?q=pastoral", "/status", "/ping"):
            r = client.get(path)
            self.assertEqual(r.status_code, 200, path)
            if "csv" not in path:
                self.assertNotRegex(r.get_data(as_text=True), r"\[[a-z0-9-]+(\.[a-z0-9-]+)+\]", path)     # a name with no words

    def test_the_text_of_a_page_cannot_be_markup(self):
        body = client.get("/?q=significant").get_data(as_text=True)
        self.assertIn("&lt; 0.05", body)
        self.assertIn("&lt;script&gt;", client.get("/?q=<script>").get_data(as_text=True))

    def test_the_server_copy(self):
        program.SERVER_MODE = True
        try:
            body = client.get("/settings", headers={"Host": "127.0.0.1:8095"}).get_data(as_text=True)
            self.assertNotIn('id="save-roots"', body)
            self.assertIn("shared copy on the server", body)
            self.assertNotIn("open in app", client.get("/?q=pastoral").get_data(as_text=True))
            self.assertIn("University server", client.get("/help").get_data(as_text=True))
            for path in ("/settings/collection", "/settings/ocr", "/settings/look", "/open/1", "/reveal/1"):
                self.assertEqual(client.post(path, json={}).status_code, 404, path)
            self.assertEqual(client.post("/reindex", headers={"Sec-Fetch-Site": "cross-site"}).status_code, 403)
        finally:
            program.SERVER_MODE = False

    def test_under_an_address_prefix(self):
        """On the server the program is at /pdfsearch: every address must carry it."""
        for path in ("/", "/?q=pastoral", "/index", "/settings", "/issues", "/help"):
            body = client.get(path, environ_overrides={"SCRIPT_NAME": "/pdfsearch"}).get_data(as_text=True)
            for a in re.findall(r'(?:href|src|action|data-url|data-do|data-pdf)="(/[^"]*)"', body):
                self.assertTrue(a.startswith("/pdfsearch/"), "%s on %s" % (a, path))


class Words(unittest.TestCase):
    def test_the_files_have_no_problems(self):
        for which in ("words", "help"):
            self.assertEqual(wording.page(which)["problems"], [])

    def test_every_name_asked_for_is_there_and_every_entry_is_used(self):
        have, asked = set(wording.page()["words"]), set()
        for f in (HERE / "app" / "templates").glob("*.html"):
            s = f.read_text(encoding="utf-8")
            asked |= set(re.findall(r"Wt?\('([a-z0-9.-]+\.[a-z-]*[a-z])'", s))
            asked |= {x for pair in re.findall(r"'([a-z0-9-]+(?:\.[a-z0-9-]+)+)' if \w+(?:\.\w+)? else '([a-z0-9-]+(?:\.[a-z0-9-]+)+)'", s) for x in pair}
            for name in re.findall(r"popup\('[\w-]+', '([a-z.-]+)'\)", s):
                asked |= {name + ".pop-up", name + ".pop-up-title"}
        asked |= {"common.%s.%s" % (p, k) for p in ("server", "this-computer") for k in ("label", "hint")}
        asked |= {"search.example-%s.label" % x for x in ("near", "order", "phrase", "groups", "prefix", "not")}
        asked |= {"index.%s.%s" % (x, k) for x in ("update", "ocr") for k in ("button", "hint")}
        asked |= {"index.page.%s.label" % x for x in ("ready", "working", "unfinished", "empty")}
        self.assertEqual(asked - have, set(), "asked for, not in wording.txt")
        self.assertEqual(have - asked, set(), "in wording.txt, used nowhere")

    def test_every_link_in_help_leads_somewhere(self):
        for server in (False, True):
            body = "".join('<i id="%s">%s' % (i, t) for i, h, t in wording.help_sections(server))
            ids = set(re.findall(r'id="([\w-]+)"', body))
            pop = " ".join(wording.page()["words"].values())
            for at in re.findall(r'href="#([\w-]+)"', body) + re.findall(r'href="help#([\w-]+)"', pop):
                self.assertIn(at, ids)

    def test_every_query_help_offers_can_be_run(self):
        from urllib.parse import unquote
        from query import parse
        found = re.findall(r'class="try" href="\./\?q=([^"]+)"', "".join(t for _, _, t in wording.help_sections()))
        self.assertGreater(len(found), 15)
        for q in found:
            parse(unquote(q))

    def test_a_change_shows_at_once(self):
        f = TMP / "wording.txt"
        f.write_text(Path(wording.FILE).read_text(encoding="utf-8").replace("Query examples", "Try one of these"), encoding="utf-8")
        os.environ[wording.ENV] = str(f)
        try:
            self.assertIn("Try one of these", client.get("/").get_data(as_text=True))
        finally:
            del os.environ[wording.ENV]


class Settings(unittest.TestCase):
    def setUp(self):
        self.before = CONFIG.read_bytes()

    def tearDown(self):
        CONFIG.write_bytes(self.before)
        program.CFG.clear()
        program.CFG.update(indexer.load_config())

    def save(self, roots):
        r = client.post("/settings/collection", json={"roots": roots})
        return r.status_code, r.get_json().get("error", "")

    def test_a_folder_is_added_and_the_rest_of_the_file_kept(self):
        more = TMP / "more papers"
        more.mkdir(exist_ok=True)
        self.assertEqual(self.save([str(PDFS), '"%s"' % more]), (200, ""))
        got = json.loads(CONFIG.read_text(encoding="utf-8"))
        self.assertEqual([settings.norm(x) for x in got["roots"]], [settings.norm(PDFS), settings.norm(more)])
        self.assertEqual(got["kept"], "as it is")
        self.assertEqual(CONFIG.with_name("config.json.bak").read_bytes(), self.before)
        self.assertEqual(len(program.CFG["roots"]), 2)                       # in use at once

    def test_what_is_refused(self):
        (PDFS / "sub").mkdir(exist_ok=True)
        for roots, says in ((["papers"], "not a whole path"), ([str(TMP / "not there")], "was not found"),
                            ([str(PDFS), str(PDFS / "sub")], "is inside"), ("x", "could not be read")):
            code, error = self.save(roots)
            self.assertEqual(code, 400)
            self.assertIn(says, error)
        self.assertEqual(CONFIG.read_bytes(), self.before)

    def test_a_folder_out_of_reach_may_stay(self):
        gone = str(TMP / "unmapped")
        self.assertEqual(settings.clean_roots([gone, str(PDFS), str(PDFS)], [gone]),
                         [gone, str(PDFS).replace("\\", "/") if os.name == "nt" else str(PDFS)])

    def test_backslashes_typed_by_hand(self):
        """14 November 2026: a second folder typed with backslashes stopped the program."""
        f = TMP / "hand.json"
        f.write_text('{"roots": ["O:/Nota Bene/PDFs", "O:\\Nota Bene\\More"], "db": "index/index.db"}', encoding="utf-8")
        self.assertEqual(indexer.read_config_file(f)["roots"], ["O:/Nota Bene/PDFs", "O:\\Nota Bene\\More"])
        f.write_text('{"roots": [', encoding="utf-8")
        with self.assertRaises(indexer.ConfigError):
            indexer.read_config_file(f)
        self.assertEqual(indexer.read_config_file(TMP / "none.json"), {})

    def test_ocr(self):
        ok = {"ocr": True, "language": "eng", "folder": ""}
        self.assertEqual(client.post("/settings/ocr", json=ok).status_code, 200)
        self.assertTrue(program.CFG["ocr"])
        for change in ({"language": "eng; del"}, {"folder": str(TMP)}):
            self.assertEqual(client.post("/settings/ocr", json=dict(ok, **change)).status_code, 400, change)

    def test_the_ocr_test(self):
        r = client.post("/settings/ocr-test").get_json()
        if not indexer.find_tesseract(program.CFG):
            self.assertFalse(r["ok"])
            self.skipTest("tesseract is not on this computer")
        self.assertTrue(r["ok"], r)
        program.CFG["ocr_language"] = "zzz"
        self.assertIn("zzz", client.post("/settings/ocr-test").get_json()["why"])

    def test_browse(self):
        r = client.post("/settings/look", json={"at": str(TMP)}).get_json()
        self.assertIn("pdfs", r["folders"])
        self.assertEqual(client.post("/settings/look", json={"at": str(PDFS)}).get_json()["pdfs"], 9)
        self.assertEqual(client.post("/settings/look", json={"at": str(TMP / "no")}).status_code, 400)


class TheIndexJob(unittest.TestCase):
    def test_it_says_how_it_went(self):
        quiet(update, **{"from": "index"})
        body = client.get("/index").get_data(as_text=True)
        self.assertIn("Update index, from these pages", body)
        self.assertIn("8 unchanged", body)

    def test_stop_keeps_what_was_read(self):
        real, seen = indexer.index_file, []

        def slow(*a):
            seen.append(1)
            if len(seen) == 3:
                client.post("/stop")
            return real(*a)
        indexer.index_file = slow
        try:
            quiet(update, rebuild="1")
        finally:
            indexer.index_file = real
        self.assertEqual(len(seen), 3)
        self.assertIn("Stopped at file 3 of 9", program.INDEX_STATE["note"])
        self.assertIn("Not finished", client.get("/index").get_data(as_text=True))
        self.assertFalse(Path(program.CFG["db_path"]).with_suffix(".lock").exists())
        quiet(update)
        with program.app.app_context():
            self.assertEqual(program.index_stats()["docs"], 8)
        self.assertGreater(program.INDEX_STATE["result"]["skipped"], 0)      # carried on, not begun again
        self.assertNotIn("Not finished", client.get("/index").get_data(as_text=True))

    def test_two_presses_start_one_job(self):
        real, n = program._reindex, []
        program._reindex = lambda *a: n.append(a)
        try:
            client.post("/reindex")
            client.post("/reindex")
            time.sleep(0.1)
            self.assertEqual(len(n), 1)
        finally:
            program._reindex = real
            program.INDEX_STATE["running"] = False

    def test_the_automatic_update_is_not_an_error(self):
        lock = indexer.acquire_lock(program.CFG["db_path"])
        try:
            self.assertIn("automatic update is running", client.get("/index").get_data(as_text=True))
            quiet(update)
            self.assertIsNone(program.INDEX_STATE["error"])
            self.assertIn("automatic update", program.INDEX_STATE["note"])
        finally:
            os.remove(lock)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ItsWindow(unittest.TestCase):
    """The start with --window, with a small program standing in for Edge: it runs until its file is gone."""

    def setUp(self):
        self.port = free_port()
        self.kept = CONFIG.read_bytes()
        CONFIG.write_text(json.dumps({"roots": [str(PDFS)], "db": "index/index.db", "port": self.port}), encoding="utf-8")
        self.open = TMP / ("open-%d" % self.port)
        self.open.write_text("")
        edge = TMP / "edge.py"
        edge.write_text("import os, sys, time\nopen(%r, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n"
                        "while os.path.exists(%r): time.sleep(0.1)\n" % (str(TMP / "edge.log"), str(self.open)))
        stand = TMP / "edge"
        stand.write_text("#!/bin/sh\nexec %s %s \"$@\"\n" % (sys.executable, edge))
        stand.chmod(0o755)
        self.env = dict(os.environ, PDFSEARCH_WINDOW_BROWSER=str(stand), PDFSEARCH_WINDOW_PROFILE=str(TMP / "profile"))

    def tearDown(self):
        CONFIG.write_bytes(self.kept)

    def start(self):
        return subprocess.Popen([sys.executable, "-B", str(HERE / "app" / "app.py"), "--window"], env=self.env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def ping(self):
        for _ in range(100):
            try:
                return json.loads(urllib.request.urlopen("http://localhost:%d/ping" % self.port, timeout=5).read())
            except OSError:
                time.sleep(0.1)
        raise AssertionError("it did not start")

    def test_the_command(self):
        c = window.command("msedge.exe", "http://localhost:5055/", "folder")
        self.assertEqual(c[1:3], ["--app=http://localhost:5055/", "--user-data-dir=folder"])
        self.assertIn("--disable-sync", c)

    @unittest.skipIf(os.name == "nt", "the stand-in for Edge is a shell script; on Windows the real window is tried by hand")
    def test_closing_the_window_stops_it_and_a_second_start_shows_it(self):
        first = self.start()
        try:
            self.assertTrue(self.ping()["window"])
            second = self.start()
            said, _ = second.communicate(timeout=20)
            self.assertEqual(second.returncode, 0)
            self.assertIn("already running", said)
            self.assertIsNone(first.poll())
            self.open.unlink()                               # the window is closed
            self.assertEqual(first.wait(timeout=20), 0)
        finally:
            if first.poll() is None:
                first.kill()
            first.stdout.close()
        self.assertIn("--app=http://localhost:%d/" % self.port, (TMP / "edge.log").read_text())

    @unittest.skipIf(os.name == "nt", "as above")
    def test_a_port_another_program_has(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", self.port))
            s.listen()
            self.assertEqual(program.who_is_on(self.port), {})
            p = self.start()
            try:
                self.port += 1
                self.assertEqual(self.ping()["app"], "PDFSearch")
            finally:
                p.kill()
                p.communicate()

    def test_the_window_is_kept_for_the_index(self):
        class Shut:
            alive = staticmethod(lambda: False)
        real, stopped, rest = program.WINDOW, [], time.sleep
        program.WINDOW, program.INDEX_STATE["running"] = Shut, True
        naps = []

        def nap(s):
            naps.append(s)
            if len(naps) == 5:
                self.assertEqual(stopped, [])                # the window is shut, and it has not stopped
                program.INDEX_STATE["running"] = False
        program.time.sleep = nap
        try:
            program.watch_window(lambda: stopped.append(1))
        finally:
            program.time.sleep, program.WINDOW, program.INDEX_STATE["running"] = rest, real, False
        self.assertEqual(stopped, [1])


class TheRelease(unittest.TestCase):
    def test_what_goes_in(self):
        if not (ROOT / "tools" / "make_release.py").exists():
            self.skipTest("not a copy of the repository")
        sys.path.insert(0, str(ROOT / "tools"))
        import make_release as mr
        files = mr.wanted()
        for f in ("app/app.py", "app/ui/wording.txt", "app/static/pdfjs/web/viewer.html", "images/PDFSearch.ico", "PDFSearch-SETUP.bat", "LICENSE"):
            self.assertIn(f, files)
        for f in files:
            self.assertFalse(any(f == d or f.startswith(d + "/") for d in mr.DEVELOPMENT), f)
        self.assertNotIn("config/config.json", files)


if __name__ == "__main__":
    unittest.main(verbosity=1)
