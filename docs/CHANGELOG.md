# PDFSearch — change log

The version number lives in `app\version.py` and is shown in the page header
(after "By ajt"), in the footer, in the console banner and in `/status`.
Bump it with every change that is pushed and add a line here.
MAJOR.MINOR.PATCH: MAJOR = the index must be rebuilt or the config rewritten;
MINOR = a new feature; PATCH = a fix or a cosmetic change.

## 1.1.3 — 8 November 2026

- An index lock left behind by a process that no longer exists (the server
  window closed during a run, a crash, a reboot) is taken over at once
  instead of blocking **Update index** for six hours.

## 1.1.2 — 8 November 2026

- Version number introduced (`app\version.py`), shown in the UI, the console
  banner and `/status`; this file started.
- Fluid layout: the page fills the window up to 1600px instead of a fixed
  900px column, with side gutters that scale with the window; below 820px
  the result rows wrap, "search within" takes its own line, the footer paths
  stack and the popups go full-width; below 560px the Search button drops
  under the query box. The Issues and Help tables wrap on narrow screens.
- The "clear search results" button is now "Clear".
- `PDFSearch-PUSH.bat` uses the version as the commit message and tags the
  commit with it.

## Earlier (unnumbered)

Everything up to the 8 November 2026 work on the laptop — indexing, OCR,
the query language, the Issues page, sorting, "search within these results",
the lock file, log rotation, tests — is summarised under *State of play* in
`CLAUDE.md`. Treat it as 1.1.1.
