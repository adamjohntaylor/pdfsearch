"""
Search layer: runs a parsed query against the FTS5 index, applies ordered
proximity (pre/N) constraints using token positions, and groups page hits
by document.
"""
from __future__ import annotations

import html
import sqlite3
from dataclasses import dataclass, field

from query import And, Atom, Group, Not, Or, Parsed, Prox, QueryError, parse

TOKENIZERS = {
    "stem": "porter unicode61 remove_diacritics 2",
    "exact": "unicode61 remove_diacritics 2",
}

# FTS5's snippet()/highlight() are given these sentinels rather than <mark> tags, so that the page
# text itself can be HTML-escaped afterwards: a page reading "p < 0.05" must not become a broken tag.
MARK_OPEN, MARK_CLOSE = "\x01", "\x02"


def to_html(text: str) -> str:
    """Escape extracted text for the templates, turning the sentinels into <mark> tags."""
    return (html.escape(text, quote=False)
            .replace(MARK_OPEN, "<mark>").replace(MARK_CLOSE, "</mark>"))


@dataclass
class PageHit:
    page_id: int
    page_no: int
    snippet: str
    rank: float


@dataclass
class DocHit:
    doc_id: int
    path: str
    filename: str
    folder: str
    title: str | None
    author: str | None
    year: int | None
    npages: int
    pages: list[PageHit] = field(default_factory=list)
    best_rank: float = 0.0

    @property
    def display_title(self) -> str:
        # Always the filename: embedded PDF titles are too often DOIs or junk.
        return self.filename


@dataclass
class SearchResult:
    query: str
    fts: str
    docs: list[DocHit]
    page_hits: int
    truncated: bool
    terms: list[str]


# --------------------------------------------------------------------------- #
# Tokenising query operands with the same tokenizer as the index
# --------------------------------------------------------------------------- #
def tokenize_like_index(con: sqlite3.Connection, words: list[str], mode: str) -> list[str]:
    """Return the index-side tokens (stemmed if mode == 'stem') for a word sequence."""
    text = " ".join(w.rstrip("*") for w in words)
    con.execute("DROP TABLE IF EXISTS temp.tok")
    con.execute("DROP TABLE IF EXISTS temp.tok_v")
    con.execute(f"CREATE VIRTUAL TABLE temp.tok USING fts5(text, tokenize='{TOKENIZERS[mode]}')")
    con.execute("CREATE VIRTUAL TABLE temp.tok_v USING fts5vocab('temp', 'tok', 'instance')")
    con.execute("INSERT INTO temp.tok(rowid, text) VALUES(1, ?)", (text,))
    rows = con.execute("SELECT term, offset FROM temp.tok_v ORDER BY offset").fetchall()
    return [t for t, _ in rows]


def positions_of_sequence(con: sqlite3.Connection, page_id: int, seq: list[str],
                          prefix_flags: list[bool], mode: str) -> list[int]:
    """Start offsets within `page_id` at which the token sequence occurs."""
    inst = f"fts_{mode}_instance"
    per_token: list[set[int]] = []
    for tok, is_prefix in zip(seq, prefix_flags):
        if is_prefix:
            rows = con.execute(
                f"SELECT offset FROM {inst} WHERE term >= ? AND term < ? AND doc = ?",
                (tok, tok + "￿", page_id)).fetchall()
        else:
            rows = con.execute(f"SELECT offset FROM {inst} WHERE term = ? AND doc = ?",
                               (tok, page_id)).fetchall()
        per_token.append({r[0] for r in rows})
        if not per_token[-1]:
            return []
    return sorted(p for p in per_token[0] if all((p + k) in per_token[k] for k in range(1, len(seq))))


def operand_positions(con, page_id: int, operand, mode: str) -> list[tuple[int, int]]:
    """(start, length) for every occurrence of an Atom, or of any alternative in a Group."""
    atoms = operand.alternatives if isinstance(operand, Group) else [operand]
    out = []
    for atom in atoms:
        flags = [w.endswith("*") for w in atom.words]
        seq = tokenize_like_index(con, atom.words, mode)
        if not seq:
            continue
        flags = (flags + [False] * len(seq))[:len(seq)]
        for p in positions_of_sequence(con, page_id, seq, flags, mode):
            out.append((p, len(seq)))
    return out


def ordered_chain_holds(con, page_id: int, prox: Prox, mode: str) -> bool:
    """a pre/N b pre/N c: each operand starts after the previous one ends, within N words."""
    chains = [(p, p + ln) for p, ln in operand_positions(con, page_id, prox.operands[0], mode)]
    for opd in prox.operands[1:]:
        nxt = operand_positions(con, page_id, opd, mode)
        chains = [(s, p + ln) for (s, e) in chains for (p, ln) in nxt if p >= e and p - e <= prox.distance]
        if not chains:
            return False
    return True


def fts_row_matches(con, page_id: int, fts_expr: str, mode: str) -> bool:
    row = con.execute(f"SELECT 1 FROM fts_{mode} WHERE rowid = ? AND fts_{mode} MATCH ?",
                      (page_id, fts_expr)).fetchone()
    return row is not None


def evaluate(con, page_id: int, node, mode: str) -> bool:
    """Exact evaluation of the query AST on one page (only needed when pre/N is present)."""
    if isinstance(node, Prox) and node.ordered:
        return fts_row_matches(con, page_id, node.fts(), mode) and ordered_chain_holds(con, page_id, node, mode)
    if isinstance(node, And):
        return evaluate(con, page_id, node.left, mode) and evaluate(con, page_id, node.right, mode)
    if isinstance(node, Or):
        return evaluate(con, page_id, node.left, mode) or evaluate(con, page_id, node.right, mode)
    if isinstance(node, Not):
        return evaluate(con, page_id, node.left, mode) and not evaluate(con, page_id, node.right, mode)
    return fts_row_matches(con, page_id, node.fts(), mode)


# --------------------------------------------------------------------------- #
# Main search
# --------------------------------------------------------------------------- #
def search(con: sqlite3.Connection, query: str, *, stem: bool = True,
           folder: str | None = None, year_from: int | None = None, year_to: int | None = None,
           filename: str | None = None, within: list[str] | None = None,
           sort: str = "relevance", limit: int = 2000, snippet_words: int = 40) -> SearchResult:
    """Run `query`. `within` is a list of earlier queries: the search is confined to documents
    that match every one of them (anywhere in the document, not necessarily on the same page).
    `sort` orders the documents: relevance (BM25), year (newest first), year_asc, or filename."""
    parsed: Parsed = parse(query)
    mode = "stem" if stem else "exact"
    fts = f"fts_{mode}"

    where = [f"{fts} MATCH ?"]
    params: list = [parsed.fts]
    for prior in within or []:
        where.append(f"p.doc_id IN (SELECT DISTINCT pp.doc_id FROM {fts} f2 JOIN pages pp ON pp.id = f2.rowid WHERE f2.{fts} MATCH ?)")
        params.append(parse(prior).fts)
    if folder:
        where.append("d.folder LIKE ?")
        params.append(f"%{folder}%")
    if year_from:
        where.append("d.year >= ?")
        params.append(year_from)
    if year_to:
        where.append("d.year <= ?")
        params.append(year_to)
    if filename:
        where.append("d.filename LIKE ?")
        params.append(f"%{filename}%")

    sql = f"""
        SELECT p.id, p.doc_id, p.page_no,
               snippet({fts}, 0, ?, ?, ' … ', ?) AS snip,
               bm25({fts}) AS rank,
               d.path, d.filename, d.folder, d.title, d.author, d.year, d.npages
        FROM {fts}
        JOIN pages p ON p.id = {fts}.rowid
        JOIN docs d  ON d.id = p.doc_id
        WHERE {' AND '.join(where)}
        ORDER BY rank
        LIMIT ?
    """
    rows = con.execute(sql, [MARK_OPEN, MARK_CLOSE, snippet_words] + params + [limit + 1]).fetchall()
    truncated = len(rows) > limit
    rows = rows[:limit]

    docs: dict[int, DocHit] = {}
    page_hits = 0
    for (pid, doc_id, page_no, snip, rank, path, filename, folder_, title, author_, year, npages) in rows:
        if parsed.has_ordered and not evaluate(con, pid, parsed.ast, mode):
            continue
        page_hits += 1
        d = docs.get(doc_id)
        if d is None:
            d = docs[doc_id] = DocHit(doc_id, path, filename, folder_, title, author_, year, npages, [], rank)
        d.pages.append(PageHit(pid, page_no, to_html(snip), rank))
        d.best_rank = min(d.best_rank, rank)

    for d in docs.values():
        d.pages.sort(key=lambda h: h.page_no)
    if sort == "year":
        ordered_docs = sorted(docs.values(), key=lambda d: (-(d.year or 0), d.best_rank))
    elif sort == "year_asc":
        ordered_docs = sorted(docs.values(), key=lambda d: (d.year or 9999, d.best_rank))
    elif sort == "filename":
        ordered_docs = sorted(docs.values(), key=lambda d: d.filename.lower())
    else:
        ordered_docs = sorted(docs.values(), key=lambda d: d.best_rank)

    terms = []
    for t in parsed.terms:
        if t not in terms:
            terms.append(t)
    return SearchResult(query, parsed.fts, ordered_docs, page_hits, truncated, terms)


def page_text_highlighted(con: sqlite3.Connection, page_id: int, query: str, stem: bool = True) -> str:
    """Full page text with every match wrapped in <mark>."""
    parsed = parse(query)
    fts = "fts_stem" if stem else "fts_exact"
    row = con.execute(
        f"SELECT highlight({fts}, 0, ?, ?) FROM {fts} WHERE rowid = ? AND {fts} MATCH ?",
        (MARK_OPEN, MARK_CLOSE, page_id, parsed.fts)).fetchone()
    if row:
        return to_html(row[0])
    row = con.execute("SELECT text FROM pages WHERE id = ?", (page_id,)).fetchone()
    return to_html(row[0]) if row else ""


__all__ = ["search", "page_text_highlighted", "QueryError", "SearchResult", "DocHit", "PageHit"]
