#!/usr/bin/env python3
"""wording.py - the fixed words of PDFSearch's pages, and its Help, read from files Adam can edit
(1.12.0). Taken from Qualcite's app/wording.py (3.6.0, 3.6.1); the files are laid out the same way.

app/ui/wording.txt holds the headings, sub-headings, labels, words on buttons and the text of the
pop-ups; app/ui/help.txt holds Help. The templates ask for an entry with W('name') (HTML) or
Wt('name') (no markup, for a title attribute). The rules of the files are written at the top of each.

An entry a page asks for that is not in the file is shown as its name in square brackets, so a slip
is seen at once and nothing else on the page is lost. A file is read again whenever it has changed:
reload the page (F5); PDFSearch need not be started again.

Two things Help has here that Qualcite's has not: `{try}` in the first cell of a table row makes a
link that runs the query written in that cell, and an entry `[help.<id>.text-on-server]` stands in
for `[help.<id>.text]` on the shared server copy.

WHAT STAYS IN THE PROGRAM: every sentence put together from counts or from how the index stands,
and messages. Standard library only.
"""
import html
import os
import re
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "ui", "wording.txt")
ENV = "PDFSEARCH_WORDING"           # for the checks: another file to read in its place
HELP = os.path.join(HERE, "ui", "help.txt")
HELP_ENV = "PDFSEARCH_HELP"         # for the checks: another Help file

NAME = re.compile(r"^\[([a-z0-9]+(?:-[a-z0-9]+)*(?:\.[a-z0-9]+(?:-[a-z0-9]+)*)+)\]\s*$")
BLOCKS = (".pop-up", ".question", ".text", ".text-on-server")    # the endings whose words are laid out in blocks
ROW = " | "


def path(which="words"):
    if which == "help":
        return os.environ.get(HELP_ENV) or HELP
    return os.environ.get(ENV) or FILE


def parse(text):
    """The entries of the file as written: ({name: words}, [names in order], [problems])."""
    entries, order, problems, where = {}, [], [], {}
    open_ = {"name": None, "lines": [], "again": False}

    def close():
        name = open_["name"]
        if name is None or open_["again"]:
            return
        words = re.sub(r"\n{3,}", "\n\n", "\n".join(open_["lines"]).strip("\n"))
        if not words.strip():
            problems.append("%s has no words under it (line %d)." % (name, where[name]))
        entries[name] = words
        order.append(name)

    for at, line_ in enumerate(text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n"), 1):
        m = NAME.match(line_)
        if m:
            close()
            name = m.group(1)
            again = name in where
            if again:
                problems.append("%s is in the file twice (lines %d and %d). The first is used."
                                % (name, where[name], at))
            else:
                where[name] = at
            open_.update(name=name, lines=[], again=again)
            continue
        if line_.startswith("#") and not line_.startswith("##"):
            continue                               # a note
        if open_["name"] is None:
            if line_.strip():
                problems.append("Line %d comes before the first name in square brackets, and is not used." % at)
            continue
        open_["lines"].append(line_.rstrip())
    close()
    return entries, order, problems


def inline(words):
    """`code`, **bold** and *italic* as HTML. Everything else is left as written."""
    kept = []

    def keep(m):
        kept.append("<code>" + m.group(1) + "</code>")
        return "\x00%d\x00" % (len(kept) - 1)

    s = re.sub(r"`([^`\n]+)`", keep, words)
    s = s.replace("\\*", "\x01")                 # \* is a star that is not italic
    s = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>", s)
    return re.sub(r"\x00(\d+)\x00", lambda m: kept[int(m.group(1))], s).replace("\x01", "*")


def tried(row):
    """`query` {try} | meaning: the link that runs the query. Relative, so that it holds under the
    server copy's address prefix as well."""
    a, b = row
    m = re.search(r"`([^`]+)`", a)
    if "{try}" not in a or not m:
        return a, b
    link = '<a class="try" href="./?q=%s">try</a>' % quote(m.group(1), safe="")
    return a.replace("{try}", link), b


def line(words):
    """A heading, a sub-heading or the words of a button: one run of words."""
    return inline(" ".join(x.strip() for x in words.split("\n") if x.strip()))


def block(words, lead=True, table_class=""):
    """Blocks: paragraphs, rows of a two-column table, small headings; and, for Help, lists,
    notes, small print and HTML as written. Where a pop-up opens with a paragraph, that
    paragraph is its lead."""
    out, rows = [], []
    tag = '<table class="%s">' % table_class if table_class else "<table>"

    def table():
        if rows:
            out.append(tag + "".join("<tr><td>%s</td><td>%s</td></tr>" % (inline(a), inline(b))
                                     for a, b in (tried(r) for r in rows)) + "</table>")
            del rows[:]

    def items(lines, mark):
        got = []
        for x in lines:
            m = mark.match(x)
            if m:
                got.append(x[m.end():])
            elif got:
                got[-1] += " " + x                 # an item carried on to the next line
            else:
                got.append(x)
        return "".join("<li>%s</li>" % inline(x) for x in got)

    for part in re.split(r"\n\s*\n", words.strip("\n")):
        raw = part.strip("\n")
        lines = [x.strip() for x in part.split("\n") if x.strip()]
        if not lines:
            continue
        if ROW in lines[0]:
            for x in lines:
                if ROW in x:
                    a, b = x.split(ROW, 1)
                    rows.append([a.strip(), b.strip()])
                else:                              # a long row carried on to the next line
                    rows[-1][1] += " " + x
            continue
        table()
        if lines[0].startswith("<"):               # HTML, as written
            out.append("\n".join(x.strip() for x in raw.split("\n")))
            continue
        if lines[0].startswith("- "):
            out.append("<ul>" + items(lines, re.compile(r"- ")) + "</ul>")
            continue
        if re.match(r"\d+\. ", lines[0]):
            out.append("<ol>" + items(lines, re.compile(r"\d+\. ")) + "</ol>")
            continue
        m = re.match(r"(#{2,3}) (.*?)(?:\s*\{#([a-z0-9-]+)\})?$", lines[0])
        if m:
            h = "h3" if len(m.group(1)) == 2 else "h4"
            out.append("<%s%s>%s</%s>" % (h, ' id="%s"' % m.group(3) if m.group(3) else "", inline(m.group(2).strip()), h))
            lines = lines[1:]
            if not lines:
                continue
        cls = ""
        if lines[0].startswith("> "):
            cls, lines[0] = ' class="note"', lines[0][2:]
        elif lines[0].startswith("~ "):
            cls, lines[0] = ' class="small muted"', lines[0][2:]
        elif lead and not out:
            cls = ' class="lead"'
        out.append("<p%s>%s</p>" % (cls, inline(" ".join(lines))))
    table()
    return "".join(out)


def render(name, words):
    if name.endswith(BLOCKS):
        return block(words, lead=name.endswith(".pop-up"), table_class="plain" if name.startswith("help.") else "")
    return line(words)


_seen = {}


def page(which="words"):
    """What the page is given: {"words": {name: HTML}, "problems": [...], "file": path}, from
    wording.txt, or with which="help" from help.txt. Read again only when the file has changed."""
    p = path(which)
    try:
        st = os.stat(p)
        key = (p, st.st_mtime_ns, st.st_size)
    except OSError:
        key = (p, None, None)
    if which in _seen and _seen[which][0] == key:
        return _seen[which][1]
    try:
        with open(p, encoding="utf-8") as f:
            entries, order, problems = parse(f.read())
    except (OSError, UnicodeDecodeError) as err:
        entries, order = {}, []
        problems = ["%s could not be read (%s): %s" % (os.path.basename(p), p, err.__class__.__name__)]
    got = {"words": {k: render(k, entries[k]) for k in order}, "problems": problems, "file": p}
    _seen[which] = (key, got)
    return got


def words(name, which="words", **fill):
    """One entry as the page shows it (HTML), with any {name} filled in."""
    s = page(which)["words"].get(name, "[" + name + "]")
    for k, v in fill.items():
        s = s.replace("{" + k + "}", html.escape(str(v)))
    return s


def text(name, which="words", **fill):
    """One entry with no markup: for a title attribute, and for the checks."""
    s = re.sub(r"<br\s*/?>", "\n", words(name, which, **fill))
    return html.unescape(re.sub(r"<[^>]+>", "", s))


def help_sections(server=False):
    """Help in the order of the file: [(id, heading, text)]."""
    got = page("help")["words"]
    out = []
    for name in got:
        m = re.match(r"help\.([a-z0-9-]+)\.heading$", name)
        if m:
            at = "help.%s.text" % m.group(1)
            other = at + "-on-server"
            out.append((m.group(1), got[name], got[other] if server and other in got else got.get(at, "[%s]" % at)))
    return out
