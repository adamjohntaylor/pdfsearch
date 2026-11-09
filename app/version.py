r"""
PDFSearch version — the single place the number lives.

Bump it with every change that is pushed, and add a line to docs\CHANGELOG.md
saying what the change was. MAJOR.MINOR.PATCH:
    MAJOR  a change that needs the index rebuilt or the config rewritten
    MINOR  a new feature (query operator, filter, page, script)
    PATCH  a fix or a cosmetic change

Read by app.py (page header, footer, console banner, /status) and by anything
else that needs to say which build it is: ``from version import __version__``.
"""
__version__ = "1.10.13"
