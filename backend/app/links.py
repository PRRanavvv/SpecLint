"""Work out which link each sentence is about.

A spec can mention a password reset link, a public link and an invite link. A rule about one of
them must not quote, or be answered by, a sentence about another. A sentence that names its link
belongs to that link. One that only says "the link" or "it" belongs to the link named last, or to
the one its heading names.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re

from .clauses import Clause
from .statements import Statement
from .words import BROAD_PEOPLE, SYSTEM_NOUNS, VERBS, base_of_present, is_person, singular

LINK = re.compile(r"\b(?:links?|tokens?)\b", re.I)
NO_SIGN_IN = re.compile(r"\bwithout (?:signing in|login|logging in|authentication|an account)\b", re.I)
_PUBLIC = re.compile(r"\b(?:public|shareable|shared)\b.{0,40}\blink\b|\blink\b.{0,40}\bpublic\b|\b(?:public|shareable|shared) links\b", re.I)
_RESET = re.compile(
    r"\bpassword\b[^.]{0,80}\breset\b|\breset\b[^.]{0,80}\bpassword\b|\bforg[eo]t\w*\b[^.]{0,80}\bpassword\b"
    r"|\breset (?:links?|tokens?|codes?|emails?|requests?|page|form|flow)\b|\blinks?\b[^.]{0,20}\bto reset (?:it|them)\b",
    re.I,
)
RESET_FLOW = re.compile(  # "reset link" alone is enough, "reset the filters and copy a link" is not
    r"\bpassword\b[^.]{0,80}\breset\b|\breset\b[^.]{0,80}\bpassword\b|\breset (?:links?|tokens?)\b|\bforg[eo]t\w*\b[^.]{0,80}\bpassword\b", re.I
)
_NAMED = re.compile(r"(?:^|(?P<before>[\w'’-]+)\s+)(?P<name>[\w'’-]+)[ -](?:links?|tokens?)\b", re.I)
_EVERY = re.compile(r"\b(?:all|every|any|each) (?:\w+ )?(?:links?|tokens?)\b", re.I)
_DETERMINERS = {"a", "an", "the", "this", "that", "these", "those", "each", "every", "any", "all", "no", "its", "their", "his", "her", "your", "our", "my", "same", "such", "one", "another", "both", "of", "new"}
_PLAIN = _DETERMINERS | {
    "old", "older", "oldest", "latest", "newest", "newer", "previous", "earlier", "first", "second", "last", "next", "current", "active", "unused", "used", "expired", "valid", "invalid",
    "working", "single", "one-time", "single-use", "unique", "secure", "temporary", "and", "or", "to", "with", "by", "via", "from", "for", "in", "on", "as", "if", "when", "until", "once", "after", "before",
    "the", "is", "are", "only", "more", "other", "private", "that", "than", "email", "emailed", "sms", "text", "following", "specific", "special", "direct", "simple", "broken", "existing", "correct", "wrong", "shared", "public", "same", "repeated", "too", "many",
}
# Things a sentence can name while still talking about the link.
_AROUND = {
    "link", "token", "code", "url", "request", "email", "message", "it", "access", "sharing", "expiry", "expiration", "lifetime", "validity", "attempt", "time", "minute", "hour", "day", "one", "page",
    "reset", "password", "response", "reply", "endpoint", "form", "limit", "rate", "address", "try", "window", "user", "limited",
}
_SPLIT = re.compile(r"\s*;\s*|,\s+(?:and|but|while|whereas)\s+|\s+(?:but|while|whereas)\s+", re.I)
_ANYONE = BROAD_PEOPLE | {"account", "customer", "member", "client", "owner", "they", "one"}


@dataclass
class Part:
    statement: int
    text: str
    kinds: frozenset[str] = frozenset()
    named: bool = False


@dataclass
class Links:
    """The sentences about each kind of link: "reset", "public" or the word in front of another one."""

    parts: list[Part] = field(default_factory=list)
    resets: bool = False  # the spec describes a password reset

    def about(self, kind: str) -> list[Part]:
        return [part for part in self.parts if kind in part.kinds]

    def says(self, kind: str, pattern: str) -> bool:
        compiled = re.compile(pattern, re.I)
        return any(compiled.search(part.text) for part in self.about(kind))

    def where(self, kind: str, pattern: str) -> int | None:
        """The first sentence about this link that matches, preferring one that names it over "every link"."""
        compiled = re.compile(pattern, re.I)
        found = [part for part in self.about(kind) if compiled.search(part.text)]
        return min(found, key=lambda part: (len(part.kinds) > 1 and not part.named, part.statement)).statement if found else None


def read_links(statements: list[Statement], clauses: list[Clause]) -> Links:
    by_statement: dict[int, list[Clause]] = {}
    for clause in clauses:
        by_statement.setdefault(clause.statement, []).append(clause)
    parts: list[Part] = []
    unnamed: list[Part] = []
    current: frozenset[str] = frozenset()
    around: set[str] = set()  # nouns and people used where the current link was named
    section = ""
    for statement in statements:
        if statement.section != section:
            section = statement.section
            current = _kinds(section) or current
        pieces = [piece for piece in _SPLIT.split(statement.text) if piece.strip()]
        for piece in pieces:
            part = Part(statement.index, piece)
            named = _kinds(piece)
            if named and current and named <= around - {"reset", "public"}:
                named = current  # "a public link to a gallery ... the gallery link"
            if named:
                around = (around if named == current else set()) | _nouns(piece)
                current = named
                part.kinds, part.named = named, True
            elif _EVERY.search(piece) or LINK.search(piece) and not current:
                unnamed.append(part)  # every link, or a link before any was named
                around |= _nouns(piece)
            elif LINK.search(piece) or _continues(piece, by_statement.get(statement.index, []), around, len(pieces) > 1):
                part.kinds = current
                if not current and unnamed:
                    unnamed.append(part)
            parts.append(part)
    every = frozenset(kind for part in parts for kind in part.kinds)
    # "Share a gallery with a link. People can open it without signing in."
    if not every and any(NO_SIGN_IN.search(part.text) for part in unnamed):
        every = frozenset({"public"})
    for part in unnamed:
        part.kinds = every
    resets = any(RESET_FLOW.search(text) for text in {*(statement.text for statement in statements), *(statement.section for statement in statements)})
    return Links(parts, resets and any("reset" in part.kinds for part in parts))


def _kinds(text: str) -> frozenset[str]:
    found = {kind for kind, pattern in (("reset", _RESET), ("public", _PUBLIC)) if pattern.search(text)}
    if LINK.search(text) and NO_SIGN_IN.search(text):
        found.add("public")
    if found:
        return frozenset(found)
    for match in _NAMED.finditer(text):
        name, before = match.group("name").lower(), (match.group("before") or "").lower()
        if name in _PLAIN or name.isdigit() or re.fullmatch(r"\d.*", name):
            continue
        if before not in _DETERMINERS and before and (name in VERBS or base_of_present(name) in VERBS):
            continue  # "the app sends links"
        found.add(name)
    return frozenset(found)


def _nouns(text: str) -> set[str]:
    return {singular(word) for word in re.findall(r"[a-z][\w'-]+", text.lower())}


def _continues(text: str, clauses: list[Clause], around: set[str], partial: bool) -> bool:
    """Whether a sentence that names no link still talks about the one before it: "It works once", "Expires after a day"."""
    if re.match(r"(?:it|they|this|these|those)\b", text, re.I) or partial and not clauses:
        return True
    if any(word.lower() not in _PLAIN | _AROUND | around and not word.isdigit() for word in re.findall(r"([\w-]+) (?:requests|emails|messages|attempts)\b", text, re.I)) and not clauses:
        return False  # "Digest emails go out twice a day"
    points_back = re.search(r"\b(?:it|them)\b", text, re.I)  # "when the editor revokes it"
    for clause in clauses:
        for phrase in (clause.subject, clause.object):
            if not phrase or not phrase.head:
                continue
            if phrase.person or is_person(phrase.head):
                if phrase.head not in _ANYONE | around and not points_back:
                    return False
            elif phrase.head not in _AROUND | SYSTEM_NOUNS | around or {word for word in phrase.modifiers if not word.isdigit()} - around - _AROUND - _PLAIN:
                return False
    return True
