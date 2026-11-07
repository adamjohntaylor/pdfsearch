"""
dtSearch-style query language → SQLite FTS5 MATCH expression.

Supported syntax (operators are case-insensitive):

    pastoral power              implicit AND
    pastoral AND power          explicit AND
    pastoral OR care
    pastoral NOT discipline     exclude pages containing "discipline"
    "pastoral power"            phrase
    leader*                     prefix wildcard
    pastoral w/5 power          unordered proximity: within 5 words
    pastoral pre/5 power        ordered proximity: "pastoral" then "power" within 5 words
    (a OR b) w/10 c             operands of w/ and pre/ may be phrases or (x OR y) groups
    mentor w/3 (teacher OR student)

Precedence, highest first:  w/N, pre/N  >  NOT  >  AND (and implicit AND)  >  OR

The parser builds a small AST.  `fts` renders it as an FTS5 expression, in
which pre/N is approximated by FTS5's unordered NEAR; the search layer then
evaluates the AST exactly for pages matching the approximation, using token
positions to enforce order (see search.py).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

TOKEN_RE = re.compile(
    r"""
    (?P<lparen>\() | (?P<rparen>\)) |
    (?P<phrase>"[^"]*") |
    (?P<prox>(?:w|pre)/\d+) |
    (?P<op>\b(?:AND|OR|NOT)\b) |
    (?P<term>[^\s()"]+)
    """,
    re.IGNORECASE | re.VERBOSE,
)


class QueryError(ValueError):
    pass


# --------------------------------------------------------------------------- #
# AST
# --------------------------------------------------------------------------- #
@dataclass
class Atom:
    """A term (possibly prefix) or a phrase."""
    words: list[str]          # lower-case words; a trailing * marks a prefix term
    phrase: bool

    def fts(self) -> str:
        if self.phrase:
            words = list(self.words)
            prefix = words[-1].endswith("*")
            words[-1] = words[-1].rstrip("*")
            return '"' + " ".join(words).replace('"', '""') + '"' + ("*" if prefix else "")
        w = self.words[0]
        prefix = w.endswith("*")
        core = w.rstrip("*").replace('"', '""')
        if not core:
            raise QueryError("a bare * is not a valid search term")
        return f'"{core}"' + ("*" if prefix else "")


@dataclass
class Group:
    """(a OR b OR c) of atoms — the only kind of group allowed as a proximity operand."""
    alternatives: list[Atom]

    def fts(self) -> str:
        return "(" + " OR ".join(a.fts() for a in self.alternatives) + ")"


@dataclass
class Prox:
    operands: list            # Atom | Group
    distance: int
    ordered: bool             # True for pre/N (all links), False for w/N

    def fts(self) -> str:
        combos = [[]]
        for opd in self.operands:
            alts = opd.alternatives if isinstance(opd, Group) else [opd]
            combos = [c + [a.fts()] for c in combos for a in alts]
        nears = [f"NEAR({' '.join(c)}, {self.distance})" for c in combos]
        return nears[0] if len(nears) == 1 else "(" + " OR ".join(nears) + ")"


@dataclass
class And:
    left: object
    right: object

    def fts(self) -> str:
        return f"({self.left.fts()} AND {self.right.fts()})"


@dataclass
class Or:
    left: object
    right: object

    def fts(self) -> str:
        return f"({self.left.fts()} OR {self.right.fts()})"


@dataclass
class Not:
    left: object
    right: object

    def fts(self) -> str:
        return f"({self.left.fts()} NOT {self.right.fts()})"


@dataclass
class Parsed:
    ast: object
    fts: str
    has_ordered: bool
    terms: list[str] = field(default_factory=list)   # plain words, for viewer highlighting


def has_ordered(node) -> bool:
    if isinstance(node, Prox):
        return node.ordered
    if isinstance(node, (And, Or, Not)):
        return has_ordered(node.left) or has_ordered(node.right)
    return False


def collect_terms(node, out: list[str]) -> None:
    if isinstance(node, Atom):
        for w in node.words:
            w = w.rstrip("*")
            if w and w not in out:
                out.append(w)
    elif isinstance(node, Group):
        for a in node.alternatives:
            collect_terms(a, out)
    elif isinstance(node, Prox):
        for o in node.operands:
            collect_terms(o, out)
    elif isinstance(node, (And, Or)):
        collect_terms(node.left, out)
        collect_terms(node.right, out)
    elif isinstance(node, Not):
        collect_terms(node.left, out)


# --------------------------------------------------------------------------- #
# Tokeniser and parser
# --------------------------------------------------------------------------- #
def tokenize(q: str):
    if q.count('"') % 2:
        raise QueryError('unbalanced quotation marks: every phrase needs an opening and a closing "')
    depth = 0
    for ch in re.sub(r'"[^"]*"', " ", q):      # parentheses inside phrases are literal
        depth += (ch == "(") - (ch == ")")
        if depth < 0:
            raise QueryError("a closing parenthesis has no matching opening one")
    if depth:
        raise QueryError("missing closing parenthesis")
    pos = 0
    for m in TOKEN_RE.finditer(q):
        if m.start() != pos and q[pos:m.start()].strip():
            raise QueryError(f"unexpected text near {q[pos:m.start()]!r}")
        pos = m.end()
        kind, text = m.lastgroup, m.group()
        if kind == "op":
            yield kind, text.upper()
        elif kind == "prox":
            op, n = text.lower().split("/")
            yield op, int(n)
        else:
            yield kind, text
    if q[pos:].strip():
        raise QueryError(f"unexpected text near {q[pos:]!r}")


class Parser:
    def __init__(self, query: str):
        self.tokens = list(tokenize(query))
        self.i = 0

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else (None, None)

    def take(self):
        tok = self.peek()
        self.i += 1
        return tok

    def parse(self) -> Parsed:
        if not self.tokens:
            raise QueryError("empty query")
        ast = self.parse_or()
        if self.peek()[0] is not None:
            raise QueryError(f"unexpected {self.peek()[1]!r}")
        terms: list[str] = []
        collect_terms(ast, terms)
        return Parsed(ast, ast.fts(), has_ordered(ast), terms)

    def parse_or(self):
        left = self.parse_and()
        while self.peek() == ("op", "OR"):
            self.take()
            left = Or(left, self.parse_and())
        return left

    def parse_and(self):
        left = self.parse_not_check()
        while True:
            kind, text = self.peek()
            if (kind, text) == ("op", "AND"):
                self.take()
                left = And(left, self.parse_not_check())
            elif (kind, text) == ("op", "NOT"):
                self.take()
                left = Not(left, self.parse_not_check())
            elif kind in ("lparen", "phrase", "term"):
                left = And(left, self.parse_not_check())       # implicit AND
            else:
                return left

    def parse_not_check(self):
        if self.peek() == ("op", "NOT"):
            raise QueryError("NOT must follow a term, e.g.  mentoring NOT coaching")
        return self.parse_prox()

    def parse_prox(self):
        first = self.parse_operand(in_prox=self._followed_by_prox())
        if self.peek()[0] not in ("w", "pre"):
            return first
        operands, ops, dists = [first], [], []
        while self.peek()[0] in ("w", "pre"):
            op, n = self.take()
            ops.append(op)
            dists.append(n)
            operands.append(self.parse_operand(in_prox=True))
        if len(set(ops)) != 1:
            raise QueryError("do not mix w/ and pre/ in one chain; use parentheses")
        return Prox(operands, max(dists), ordered=(ops[0] == "pre"))

    def _followed_by_prox(self) -> bool:
        """Look ahead: is the operand starting at self.i followed by w/N or pre/N?"""
        j, depth = self.i, 0
        while j < len(self.tokens):
            kind = self.tokens[j][0]
            if kind == "lparen":
                depth += 1
            elif kind == "rparen":
                depth -= 1
            j += 1
            if depth <= 0:
                break
        return j < len(self.tokens) and self.tokens[j][0] in ("w", "pre")

    def parse_operand(self, in_prox: bool):
        kind, text = self.take()
        if kind == "phrase":
            words = [w.lower() for w in text.strip('"').split()]
            if not words:
                raise QueryError("empty phrase")
            return Atom(words, phrase=True)
        if kind == "term":
            return Atom([text.lower()], phrase=False)
        if kind == "lparen":
            if in_prox:
                return self.parse_flat_group()
            inner = self.parse_or()
            if self.take()[0] != "rparen":
                raise QueryError("missing closing parenthesis")
            return inner
        if kind is None:
            prev = self.tokens[self.i - 2] if self.i >= 2 else (None, None)
            if prev[0] == "op":
                raise QueryError(f"the query ends with {prev[1]}; add a term after it")
            if prev[0] in ("w", "pre"):
                raise QueryError(f"the query ends with {prev[0]}/{prev[1]}; add the term that should follow")
            raise QueryError("query ends unexpectedly")
        if kind == "op":
            raise QueryError(f"{text} must come between two terms, e.g.  pastoral {text} power")
        if kind in ("w", "pre"):
            raise QueryError(f"{kind}/{text} must come between two terms, e.g.  pastoral {kind}/{text} power")
        if kind == "rparen":
            raise QueryError("empty parentheses, or a ) where a term was expected")
        raise QueryError(f"unexpected {text!r}")

    def parse_flat_group(self) -> Group:
        """`( x OR y OR z )` of terms/phrases, used as a proximity operand."""
        alts = []
        while True:
            kind, text = self.peek()
            if kind not in ("phrase", "term"):
                raise QueryError("a group used with w/ or pre/ may only contain terms or phrases joined by OR")
            alts.append(self.parse_operand(in_prox=True))
            kind, text = self.take()
            if kind == "rparen":
                return Group(alts)
            if (kind, text) != ("op", "OR"):
                raise QueryError("a group used with w/ or pre/ may only contain terms or phrases joined by OR")


def parse(query: str) -> Parsed:
    return Parser(query).parse()


if __name__ == "__main__":
    import sys
    for q in sys.argv[1:] or [
        'pastoral power', 'pastoral w/5 power', '"pastoral power" pre/10 foucault',
        '(mentor OR mentoring) w/3 (teacher OR "pre-service teacher")',
        'leader* NOT principal', 'a OR b AND c', 'power pre/3 pastoral OR shepherd',
    ]:
        p = parse(q)
        print(f"{q!r:60s} -> {p.fts}   ordered={p.has_ordered}")
