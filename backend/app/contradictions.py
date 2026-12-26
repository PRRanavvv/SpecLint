"""Find pairs of rules that cannot both hold.

Two rules are only compared when they share an action and an object. Anything that could explain
the difference (another actor, a condition, "their own", "that are locked") means there is no
contradiction, or at most one worth checking.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import combinations
import re

from .clauses import Clause, NounPhrase, people_in, noun_phrase
from .topics import NOUN_FOR, named_action, stem, stems
from .words import SAME_ACTION, SYSTEM_NOUNS, is_person, singular

SECONDS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400, "week": 604800, "month": 2592000, "year": 31536000}
DURATION = re.compile(r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*(?:working |business |calendar )?(second|minute|hour|day|week|month|year)s?\b", re.I)
NUMBER_WORDS = {word: value for value, word in enumerate("zero one two three four five six seven eight nine ten".split())}
SIZE = re.compile(r"\b(\d+(?:\.\d+)?)\s*(KB|MB|GB|TB|characters?|words?)\b", re.I)
SIZE_UNITS = {"kb": ("bytes", 1), "mb": ("bytes", 1000), "gb": ("bytes", 10**6), "tb": ("bytes", 10**9), "character": ("character", 1), "word": ("word", 1)}
UPPER_BOUND = re.compile(r"\b(?:up to|at most|maximum|max|no (?:more|larger|longer|bigger) than|limited to|limit)\b", re.I)
IMMEDIATELY = re.compile(r"\b(?:immediately|instantly|right away|straight away|at once)\b", re.I)
UNRESTRICTIVE = re.compile(r"\b(?:at any time|anytime|any time|at all|ever|whenever (?:they|he|she|you) (?:want|like)s?|permanently|again)\b", re.I)
DEADLINE = re.compile(r"(?:until|till|before|up to|within)\b", re.I)
SAME_EVENT = re.compile(r"after(?: (?:they|it|the \w+) (?:is|are|was|were|has been|have been) (\w+))?$")
VAGUE_GROUPS = {"staff", "team", "people", "member", "user", "person", "employee"}


@dataclass(frozen=True)
class Conflict:
    first: Clause
    second: Clause
    sure: bool
    reason: str
    kind: str = ""  # who, allowed, kept, time, limit or fee


def find_conflicts(clauses: list[Clause]) -> list[Conflict]:
    found: list[Conflict] = []
    seen: set[tuple[int, int]] = set()
    for first, second in _comparable_pairs([_who_may_see(clause) or clause for clause in clauses]):
        key = (first.statement, second.statement)
        if key in seen:
            continue
        for check in (_opposite, _exclusive, _keeps_and_deletes, _different_time, _different_limit):
            if conflict := check(first, second):
                seen.add(key)
                found.append(conflict)
                break
    found.extend(conflict for conflict in _free_and_charged(clauses) if (conflict.first.statement, conflict.second.statement) not in seen)
    return found


OPEN_TO = re.compile(r"^(?:not |also |only )*(?P<how>visible|viewable|readable|accessible|available|open|private|confidential)?\s*(?:only )?(?:to|from) (?:only )?(?P<who>.+)$", re.I)
ONLY_THEM = re.compile(r"\bonly(?= (?:be |ever )?(?:visible|viewable|readable|accessible|available|open|shown|displayed|to)\b)|\bto only\b", re.I)
EVERYONE = {"anyone", "anybody", "everyone", "everybody", "nobody", "one"}


def _who_may_see(clause: Clause) -> Clause | None:
    """Read "salaries are visible only to HR" and "access to salaries is limited to HR" as "only HR can view salaries"."""
    limited = clause.passive and clause.verb in {"limit", "restrict"}
    hidden = clause.passive and clause.verb == "hide"
    thing, who, exclusive, negative = clause.subject, clause.tail, limited, clause.negative or hidden
    if clause.verb == "have" and clause.object and clause.object.head == "access" and (about := re.match(r"to (.+)$", clause.tail, re.I)):
        return replace(clause, force="permission", verb="view", object=noun_phrase(about.group(1)), tail="") if clause.actors else None
    if not (clause.state or limited or hidden or clause.passive and clause.verb in {"show", "display"}):
        return None
    if about := re.match(r"(?:the )?access to (?P<thing>.+?) (?:is|are|must|should|will|can|may|shall)\b", clause.text, re.I):
        thing = noun_phrase(about.group("thing"))
    match = OPEN_TO.match(who)
    if not match or not thing or not thing.head or clause.state and not match.group("how"):
        return None
    people, rest = people_in(match.group("who"))
    if not people or limited and not all(is_person(person.head) for person in people):  # "limited to 5 files"
        return None
    exclusive = exclusive or (match.group("how") or "").lower() in {"private", "confidential"} or bool(ONLY_THEM.search(clause.text)) or who.lower().endswith("only") and not clause.condition
    condition = clause.condition
    if people[0].head in EVERYONE and (but := re.match(r"(?:except(?: for| to)?|other than|but) (.+)$", condition or rest, re.I)):
        exceptions, _ = people_in(but.group(1))
        exclusive, negative = negative, not negative
        if exclusive:
            negative = False
        people, rest, condition = exceptions, "", ""
    return replace(
        clause, force="permission", actors=tuple(people), exclusive=exclusive, negative=negative, verb="view", passive=False, state=False,
        object=thing, more_objects=(), tail=re.sub(r"\bonly$", "", rest).strip(), condition=condition, subject=people[0],
    ) if people else None


def _comparable_pairs(clauses: list[Clause]) -> list[tuple[Clause, Clause]]:
    """Only rules about the same thing can conflict, so long specs do not need every pair compared."""
    distinct = {(clause.text.lower(), clause.condition.lower(), tuple(actor.label for actor in clause.actors)): clause for clause in reversed(clauses)}
    by_thing: dict[str, list[int]] = {}
    kept = list(reversed(distinct.values()))
    named = {action[0] for clause in kept if (action := named_action(clause))}
    for index, clause in enumerate(kept):
        limit = _size_limit(clause)
        names = {phrase.head for phrase in (clause.object, clause.subject) if phrase and phrase.head} | ({limit[0]} if limit else set())
        if named and clause.actors and (action := _action(clause)[0]) in {canonical(verb) for verb in named}:
            names.add(f"to {action}")
        for name in names:
            by_thing.setdefault(name, []).append(index)
    pairs = {pair for indexes in by_thing.values() for pair in combinations(indexes, 2)}
    return [(kept[first], kept[second]) for first, second in sorted(pairs)]


def canonical(verb: str) -> str:
    return SAME_ACTION.get(verb, verb)


def _target(clause: Clause) -> NounPhrase | None:
    return clause.object or clause.subject


def _same_thing(first: NounPhrase | None, second: NounPhrase | None) -> bool:
    return bool(first and second and first.head and first.head == second.head)


def _same_action(first: Clause, second: Clause) -> bool:
    return first.is_action and second.is_action and canonical(first.verb) == canonical(second.verb) and bool(first.object) and _same_thing(first.object, second.object)


def _restriction(clause: Clause) -> str:
    return UNRESTRICTIVE.sub("", " ".join((clause.tail, clause.condition))).strip(" ,;").lower()


def _actors_overlap(allowed: Clause, denied: Clause) -> bool | None:
    """True when the ban covers someone who has the permission, None when that is unclear."""
    if not denied.actors or not allowed.actors:
        return True
    result: bool | None = False
    for banned in denied.actors:
        for actor in allowed.actors:
            if banned.quantifier in {"all", "any", "every", "no"} and banned.head in {"user", "one", "anyone", "everyone", "person"}:
                return True
            if actor.quantifier in {"all", "any", "every"} and actor.head in {"user", "anyone", "everyone", "person"} or actor.head in {"anyone", "everyone"}:
                result = None
            if banned.head != actor.head:
                continue
            if banned.modifiers == actor.modifiers:
                return True
            if not banned.modifiers:
                result = None
    return result


def _opposite(first: Clause, second: Clause) -> Conflict | None:
    if first.negative == second.negative or not _same_action(first, second):
        return None
    allowed, denied = (second, first) if first.negative else (first, second)
    if denied.force not in {"permission", "obligation", "fact"} or denied.actor_note:
        return None
    overlap = _actors_overlap(allowed, denied)
    if overlap is False:
        return None
    thing, banned = allowed.object, denied.object
    if banned.modifiers - thing.modifiers or (banned.owned and not thing.owned):
        return None
    limits, ban_limits = _restriction(allowed), _restriction(denied)
    if ban_limits and ban_limits != limits or banned.limit is not None:
        return None
    narrower = bool(thing.modifiers - banned.modifiers or (thing.owned and not banned.owned) or allowed.actor_note or allowed.condition and not DEADLINE.match(allowed.condition))
    sure = overlap is True and not narrower
    return Conflict(first, second, sure, "One rule allows this action and the other forbids it.", "allowed")


def _action(clause: Clause) -> tuple[str, str | None]:
    named = named_action(clause)
    return (canonical(named[0]), named[1]) if named else (canonical(clause.verb), clause.object.head if clause.object else None)


def _names_same_action(first: Clause, second: Clause) -> bool:
    """"Only admins can start an export" covers "members can export invoices"."""
    if not first.is_action or not second.is_action or not (named_action(first) or named_action(second)):
        return False
    (one, thing), (two, other) = _action(first), _action(second)
    return one == two and (thing is None or other is None or thing == other or thing in NOUN_FOR or other in NOUN_FOR)


# "Members can delete files in their own folder" is an exception, "export invoices as CSV" is not.
OF_OTHERS = re.compile(r"^of (?:their|his|her|the|other|all|any) (?!own\b)(?P<who>[\w -]+)$", re.I)  # "the salary of their team members" is not their own
NEEDS_VIEW = {"open", "download", "export", "print", "browse", "search", "copy"}  # nobody can do these with something they cannot see
MAY_NEED_VIEW = {"edit", "share", "use", "delete"}
NARROWS = re.compile(r"\b(?:own|their|they|them|assigned|that|which|who|on|in|from|shared|only)\b", re.I)
A_DEADLINE = re.compile(r"(?:until|till|before|up to|within|after)\b", re.I)


def _exclusive(first: Clause, second: Clause) -> Conflict | None:
    if not (first.exclusive or second.exclusive) or first.negative or second.negative:
        return None
    only, other = (first, second) if first.exclusive else (second, first)
    sees = other.verb in {"see", "view"} and other.force == "fact" and bool(other.actors) and is_person(other.actors[0].head)  # "editors see the dashboard"
    looks = canonical(only.verb) == "view" and _same_thing(only.object, other.object) and (other.is_action or sees)
    same = _same_action(first, second) or looks and (sees or canonical(other.verb) in NEEDS_VIEW | MAY_NEED_VIEW)
    if not same and not _names_same_action(first, second):
        return None
    if not only.actors or not other.actors or other.actors[0].head in SYSTEM_NOUNS:
        return None
    if other.force not in {"permission", "obligation"} and not (looks and sees):
        return None
    if only.condition or other.condition and not A_DEADLINE.match(other.condition) or only.object.owned != other.object.owned:
        return None
    if same and only.object.modifiers != other.object.modifiers:
        return None
    allowed = {actor.head for actor in only.actors}
    outsiders = [actor for actor in other.actors if actor.head not in allowed]
    if not outsiders:
        return None
    if _restriction(only) != _restriction(other) and _restriction(only).startswith(_restriction(other)):
        return None  # "only managers can approve more than 5 days" is an exception to the wider rule
    limits, wider = _restriction(only), " ".join((other.tail, other.condition)).strip()
    if (others := OF_OTHERS.match(wider)) and people_in(others.group("who"))[0]:
        wider = ""
    sure = not sees and not (looks and canonical(other.verb) in MAY_NEED_VIEW) and not allowed & VAGUE_GROUPS and (limits == _restriction(other) or not limits and not NARROWS.search(wider))
    names = " or ".join(actor.label if actor.label.isupper() else f"the {actor.label}" for actor in only.actors)
    return Conflict(first, second, sure, f"One rule limits this action to {names}, and the other also allows the {outsiders[0].label}.", "who")


FREE = re.compile(r"\b(?:free of charge|for free|at no (?:extra |additional )?(?:cost|charge)|without (?:any |an? |paying )?(?:\w+ )?(?:fee|charge|cost)|(?:is|are|always|stays?) free)\b(?! to\b)", re.I)
CHARGED = re.compile(r"\b(?:fees?|charges?)\b.*\b(?:charged|appl(?:y|ies)|due|added|paid|taken)\b|\b(?:is|are|gets?) charged\b|\bcosts?\s+\D{0,4}\d|\bpays?\b.*\d", re.I)
NOT_CHARGED = re.compile(r"\b(?:no|not|never|without|waived?)\b", re.I)
ONLY_THEN = re.compile(r"\b(?:extra|additional|further|others?|else|next|after|later|otherwise|if|when|unless|once|beyond|outside|over|more than|less than|under|from)\b", re.I)
ALWAYS = re.compile(r"\b(?:every|each|all|any|always)\b", re.I)


def _free_and_charged(clauses: list[Clause]) -> list[Conflict]:
    """"Cancel free of charge" and "a fee is charged for every cancelled trip" cannot both hold."""
    free = [clause for clause in clauses if FREE.search(_whole(clause)) and not clause.negative]
    charged = [clause for clause in clauses if CHARGED.search(_whole(clause)) and not FREE.search(_whole(clause)) and not NOT_CHARGED.search(_whole(clause))]
    found = []
    for gift in free:
        done = gift.is_action and not gift.passive or gift.passive and gift.verb != "charge"
        topic = {stem(gift.verb.split()[0])} if done and gift.verb and not gift.state else {stem(gift.subject.head)} if gift.subject and gift.subject.head else set()
        for fee in charged:
            if gift.statement == fee.statement or not topic & stems(_whole(fee)) or ONLY_THEN.search(_whole(fee)):
                continue
            payers = {phrase.head for phrase in _people(fee)}
            if payers and _people(gift) and not payers & {phrase.head for phrase in _people(gift)}:
                continue
            limited = re.search(r"\b(?:within|until|for (?!free)|over|under|if|when|before|after|up to|first)\b", _whole(gift), re.I)
            first, second = sorted((gift, fee), key=lambda clause: clause.statement)
            found.append(Conflict(first, second, bool(ALWAYS.search(_whole(fee)) or not limited), "One rule makes this free, and the other charges for it.", "fee"))
    return found[:1]


def _whole(clause: Clause) -> str:
    return f"{clause.text} {clause.condition}"


def _people(clause: Clause) -> list[NounPhrase]:
    after = re.search(r"\b(?:to|by|for) (?P<who>(?:the |all |any )?[a-z-]+)", clause.tail, re.I)
    who = singular(after.group("who").split()[-1].lower()) if after else ""
    found = [phrase for phrase in (*clause.actors, clause.subject, clause.object) if phrase and phrase.person]
    return found + ([NounPhrase(who, who, who, person=True)] if is_person(who) else [])


def _duration(clause: Clause) -> tuple[int, str] | None:
    text = " ".join((clause.tail, clause.condition)).strip().lower()
    matches = DURATION.findall(text)
    if len(matches) != 1:
        return None
    number, unit = matches[0]
    amount = NUMBER_WORDS.get(number) if number in NUMBER_WORDS else int(number)
    return amount * SECONDS[unit], re.sub(r"\s+", " ", DURATION.sub("", text)).strip(" ,;")


def _keeps_and_deletes(first: Clause, second: Clause) -> Conflict | None:
    verbs = {canonical(first.verb), canonical(second.verb)}
    if verbs != {"keep", "delete"} or first.negative or second.negative or not _same_thing(first.object, second.object):
        return None
    if first.object.modifiers != second.object.modifiers and first.object.modifiers and second.object.modifiers:
        return None
    keep, delete = (first, second) if canonical(first.verb) == "keep" else (second, first)
    kept = _duration(keep)
    if not kept or not kept[1].startswith("for") or delete.force != "fact":
        return None
    deleted = _duration(delete)
    if IMMEDIATELY.search(delete.tail) and not delete.condition:
        deleted = (0, "after")
    if not deleted or deleted[0] == kept[0]:
        return None
    # "2 days after they are deleted" starts from the same moment as "deleted comments are kept for 14 days".
    start = SAME_EVENT.match(deleted[1])
    if not start or start.group(1) and start.group(1) not in keep.object.modifiers | delete.object.modifiers | {"deleted", "removed"}:
        return None
    return Conflict(first, second, deleted[0] < kept[0], "One rule keeps this data for longer than the other rule allows.", "kept")


def _different_time(first: Clause, second: Clause) -> Conflict | None:
    if first.negative or second.negative or not first.verb or first.verb != second.verb or first.state or second.state:
        return None
    left, right = _target(first), _target(second)
    if not _same_thing(left, right) or left.modifiers != right.modifiers or left.owned != right.owned:
        return None
    if {actor.label for actor in first.actors} != {actor.label for actor in second.actors} or first.actor_note != second.actor_note:
        return None
    one, two = _duration(first), _duration(second)
    if not one or not two or one[1] != two[1] or one[0] == two[0]:
        return None
    return Conflict(first, second, True, "The two rules give different times for the same thing.", "time")


def _size_limit(clause: Clause) -> tuple[str, str, float, frozenset[str]] | None:
    match = SIZE.search(clause.text)
    if not match or not UPPER_BOUND.search(clause.text) or clause.negative:
        return None
    thing = _target(clause)
    if not thing:
        return None
    words = [word for word in singular(thing.label.lower()).split() if word not in {"maximum", "max", "size", "length", "limit", "total"}]
    if not words:
        return None
    unit, factor = SIZE_UNITS[singular(match.group(2).lower())]
    return words[-1], unit, float(match.group(1)) * factor, frozenset(words[:-1])


def _different_limit(first: Clause, second: Clause) -> Conflict | None:
    people = [{actor.label for actor in clause.actors} for clause in (first, second)]
    if first.condition or second.condition or people[0] and people[1] and people[0] != people[1]:
        return None
    reason = "The two rules set different limits for the same thing."
    one, two = _size_limit(first), _size_limit(second)
    if one and two and one[:2] == two[:2] and one[3] == two[3] and one[2] != two[2]:
        return Conflict(first, second, True, reason, "limit")
    if (
        first.object and second.object and first.object.limit and second.object.limit and first.object.limit != second.object.limit
        and first.verb == second.verb and first.negative == second.negative and first.object.label == second.object.label
        and first.tail.lower() == second.tail.lower() and people[0] == people[1]
    ):
        return Conflict(first, second, True, reason, "limit")
    return None
