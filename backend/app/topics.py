"""Decide whether a sentence is about the thing a rule is asking about.

"A gift card expires after one year" says when something ends, but not when a booking ends. An
answer counts when it names the thing, uses "it", or names nothing else. When it names something
that may or may not belong to the thing, nobody can tell from the text, so the caller lists the
finding as worth checking instead of scoring it.
"""

from __future__ import annotations

import re

from .clauses import Clause, NounPhrase, event_subject
from .statements import Statement
from .words import SYSTEM_NOUNS, singular

# The noun for an action: "start an export" is exporting.
NOUN_FOR = {
    "export": "export", "transfer": "transfer", "refund": "refund", "booking": "book", "reservation": "reserve", "cancellation": "cancel", "deletion": "delete", "removal": "remove", "approval": "approve",
    "payment": "pay", "upload": "upload", "download": "download", "purchase": "buy", "order": "order", "subscription": "subscribe", "invitation": "invite", "invite": "invite", "update": "update", "submission": "submit",
    "registration": "register", "rental": "rent", "hire": "hire", "return": "return", "assignment": "assign", "suspension": "suspend", "delivery": "deliver", "withdrawal": "withdraw", "renewal": "renew", "import": "import",
    "publication": "publish", "restore": "restore", "handover": "hand over", "promotion": "promote", "donation": "donate", "sign-up": "sign up", "change": "change", "edit": "edit", "payout": "pay",
}
LIGHT_VERBS = {"start", "run", "make", "issue", "trigger", "perform", "do", "initiate", "launch", "begin", "carry out", "process", "create", "place"}

_SAME = (
    {"booking", "reservation", "appointment", "slot", "visit", "stay"},
    {"order", "purchase", "delivery", "checkout", "basket", "parcel"},
    {"subscription", "membership", "plan", "renewal"},
    {"rental", "rent", "hire", "loan", "booking"},
    {"invitation", "invite", "invitee"},
)
# Parts of almost anything people fill in. "The title is required" is about the event being created.
FIELDS = set(
    """title name description body text file size image photo picture date time day amount quantity number price cost note comment message reason address email phone field value entry type format
    length category tag label subject caption code colour color status limit form input detail answer content data item row column line attachment duration start end range state""".split()
)
CREDENTIALS = {"password", "passcode", "pin", "username", "sign-in", "login", "log-in", "session"}
SIGNING_IN = re.compile(r"\b(?:passwords?|passcodes?|pins?|usernames?|sign(?:ed|s|ing)?[- ]?ins?|log(?:ged|s|ging)?[- ]?ins?|sessions?)\b", re.I)
_ACCOUNT = {"account", "user", "profile", "password", "login", "sign", "register", "session", "member"}
_POINTS_AT = re.compile(r"^(?:the|this|that|these|those|their|its|his|her)\b", re.I)


def stem(word: str) -> str:
    """"cancel", "cancelled" and "cancellation" share a stem."""
    word = re.sub(r"(?:ations?|ments?|ings?|ed|es|s|als?|y|e)$", "", singular(word.lower())) if len(word) > 4 else singular(word.lower())
    return word[:-1] if re.search(r"([b-df-hj-np-tv-z])\1$", word) and len(word) > 4 else word


def stems(text: str) -> set[str]:
    return {stem(word) for word in re.findall(r"[a-z][a-z-]*", text.lower())}


def named_action(clause: Clause) -> tuple[str, str | None] | None:
    """"start an export" -> ("export", None), "issue a refund for an order" -> ("refund", "order")."""
    if not clause.object or clause.verb not in LIGHT_VERBS or clause.object.head not in NOUN_FOR:
        return None
    of = re.match(r"(?:of|for) (?:an?|the|any|all|each|every)?\s*(?P<thing>[\w-]+)", clause.tail, re.I)
    thing = singular(of.group("thing")).lower() if of else next(iter(sorted(clause.object.modifiers)), None)
    return NOUN_FOR[clause.object.head], thing


def names_for(clause: Clause, *more: str) -> set[str]:
    """Every word this spec could use for the thing the clause creates or changes."""
    words = {clause.verb.split()[0], *more}
    if clause.object:
        words |= {clause.object.head, *clause.object.modifiers}
    words |= {noun for noun, verb in NOUN_FOR.items() if verb == clause.verb}
    for group in _SAME:
        if words & group:
            words |= group
    return {stem(word) for word in words if len(word) > 2}


def about(spec, statement: Statement, names: set[str], pattern: str, parts: frozenset[str] | set[str] = frozenset()) -> bool | None:
    """True or False when the text settles it, None when the sentence may or may not be about this."""
    # "A tutor's certificate expires" is about the certificate, "the booking's status" is about the booking.
    text = re.sub(rf"\b[\w-]+(?:'s|s') (?!(?:\w+ )?(?:{'|'.join(sorted(FIELDS))})\b)", " ", statement.text.replace("’", "'"))
    if stems(text) & names:
        return True
    clauses = spec.in_statement(statement)
    saying = [clause for clause in clauses if re.search(pattern, f"{clause.text} {clause.condition}", re.I)] or clauses
    things = [thing for clause in saying for thing in _things(spec, clause)]
    if not things:
        return True
    if any(stem(thing.head) in names for thing in things):  # "it" stands for the thing
        return True
    others = {clause.object.head for clause in spec.grants if clause.object} - {thing.head for clause in saying for thing in (clause.object,) if thing and clause.grants_action}
    result: bool | None = False
    for thing in things:
        if thing.head in CREDENTIALS and not names & {stem(word) for word in _ACCOUNT}:
            continue
        owner = {stem(word) for word in thing.modifiers} & {stem(word) for word in others}
        if thing.head in parts and not owner:
            return True
        linked = any(stem(thing.head) in (words := stems(item.text)) and words & names for item in spec.statements if item.index != statement.index)
        if linked or _POINTS_AT.match(thing.text):
            result = None
    return result


def _things(spec, clause: Clause) -> list[NounPhrase]:
    """What the clause is about, leaving out people and the product itself."""
    after = clause.condition.split(" ", 1)[1] if " " in clause.condition else ""
    found = [clause.object, clause.subject, event_subject(after) if after else None]
    return [phrase for phrase in found if phrase and phrase.head and phrase.label and not spec.is_person(phrase) and phrase.head not in SYSTEM_NOUNS]
