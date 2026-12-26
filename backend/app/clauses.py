"""Read who does what to what, from sentence structure.

There is no language model and no part-of-speech tagger here. The parser looks for the few shapes
requirements are written in ("<actor> can <verb> <object>", "<object> must be <verb>ed by <actor>",
"As a <actor>, I want to ...", "The app lets <actor> ...") and records how sure it is.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import re

from .statements import Statement
from .words import (
    NOT_PEOPLE,
    NOUN_VERBS,
    HAPPENS,
    STATIVE,
    SYSTEM_NOUNS,
    VERBS,
    COPULAR,
    base_of_gerund,
    base_of_participle,
    base_of_present,
    is_person,
    is_plural,
    singular,
)

TOKEN = re.compile(r'"[^"]*"|“[^”]*”|\d{1,2}:\d{2}\b|\d{1,3}(?:,\d{3})+(?![\d,])|[A-Za-z0-9$€£#@][\w$€£#@%\'’./+-]*|[,;:()/]')

BE = {"is", "are", "was", "were", "be", "been", "being", "gets"}
DETERMINERS = {"a", "an", "the", "this", "that", "these", "those", "their", "his", "her", "its", "my", "our", "your", "own", "whose"}
QUANTIFIERS = {"all", "any", "each", "every", "both", "some", "several", "multiple", "many", "more", "most", "another", "other", "no", "one", "either", "such", "same", "different", "new", "existing", "whole", "entire", "additional", "further", "current"}
NOT_ROLES = NOT_PEOPLE | SYSTEM_NOUNS | set(NOUN_VERBS)
EVERYBODY = {"anyone", "anybody", "everyone", "everybody", "nobody", "one"}
PRONOUNS = {"it", "they", "them", "he", "she", "him", "this", "these", "those", "themselves", "itself", "each other", "one"}
PREPOSITIONS = {"by", "for", "from", "with", "within", "to", "into", "onto", "in", "on", "at", "between", "during", "via", "through", "using", "without", "over", "under", "per", "as", "above", "below", "across", "against", "about", "than", "like", "toward", "towards", "around", "near", "beyond", "including", "regardless", "based", "outside", "inside", "out", "off", "up", "down", "together", "along", "instead"}
SUBORDINATORS = {"when", "whenever", "if", "unless", "until", "till", "before", "after", "once", "while", "because", "so", "where", "wherever", "except", "although", "though", "since", "provided", "whether", "even"}
# A reason says why a rule exists, not when it applies: "so nobody loses work", "to avoid mistakes", "because it is costly".
REASON = re.compile(r"(?:so(?! (?:long|far|much|many|on|forth)\b)|because|in order (?:not )?to|for (?:\w+ )?reasons?\b|to (?:avoid|prevent|reduce|minimi[sz]e|ensure|make sure|protect))\b", re.I)
AIM = re.compile(r"(?:in order|to|for)\b", re.I)  # these end at the next condition, the others only at a comma before one
BUILT_FOR = {"build", "configure", "design", "intend", "make", "program", "set", "train", "use"}  # "built to prevent leaks" is the rule itself
RELATIVES = {"who", "whom", "that", "which", "whose", "whoever"}
CONJUNCTIONS = {"and", "or", "but", "then", ","}
MEASURES = {"second", "minute", "hour", "day", "week", "month", "year", "time", "percent", "%", "character", "word", "mb", "gb", "kb", "tb", "byte", "ms", "degree", "times", "attempt", "business"}
ADVERBS = {"also", "always", "never", "only", "not", "then", "automatically", "just", "still", "again", "now", "even", "anonymously", "online", "offline", "immediately", "instantly", "ever", "already", "either", "no", "longer", "first", "instead", "later", "later,", "both", "additionally", "optionally", "currently", "twice"}
LY_ADJECTIVES = {"daily", "weekly", "monthly", "yearly", "hourly", "quarterly", "early", "friendly", "family", "reply", "supply", "assembly", "anomaly", "only", "likely", "elderly", "nightly", "bimonthly", "july", "italy", "fly", "apply"}

PARTICLES = {
    "sign": {"up", "in", "out", "off"}, "log": {"in", "out", "off"}, "turn": {"on", "off"}, "switch": {"on", "off"}, "opt": {"in", "out"},
    "check": {"in", "out"}, "roll": {"back"}, "set": {"up"}, "back": {"up"}, "fill": {"in", "out"}, "clock": {"in", "out"},
    "pick": {"up"}, "drop": {"off"}, "look": {"up"}, "carry": {"out"}, "shut": {"down"}, "hand": {"over"}, "scale": {"up", "down"},
    "cash": {"out"}, "top": {"up"}, "call": {"off"}, "send": {"back"}, "give": {"back"}, "lock": {"out"}, "add": {"up"},
}
# "Type in a code" acts on the code, "type in the chat" does not, so these need a closer look at what follows.
PARTICLE_OR_PLACE = {"type": {"in"}, "key": {"in"}, "hand": {"in"}, "turn": {"in"}, "trade": {"in"}, "send": {"in"}, "put": {"in", "on"}, "try": {"on"}, "pass": {"on"}, "take": {"over"}}
PLACES = {"app", "bar", "box", "browser", "cell", "channel", "chat", "column", "console", "document", "editor", "field", "form", "page", "row", "search", "sheet", "terminal", "thread", "window"}
ALWAYS_PARTICLES = {"up", "out", "off", "down", "back", "away", "aside"}
MOVES = {"browse", "climb", "come", "drive", "go", "move", "navigate", "page", "run", "scroll", "swipe", "travel", "walk", "work"}  # "scroll down the page"
OBJECT_AFTER_PREPOSITION = {
    "sign up": {"for", "to"}, "subscribe": {"to"}, "apply": {"for"}, "search": {"for"}, "reply": {"to"}, "respond": {"to"},
    "comment": {"on"}, "vote": {"for", "on", "in"}, "listen": {"to"}, "opt out": {"of"}, "opt in": {"to"}, "log in": {"to", "into"},
    "sign in": {"to", "into"}, "register": {"for"}, "enrol": {"in", "on", "for"}, "enroll": {"in", "for"}, "participate": {"in"},
    "pay": {"for"}, "ask": {"for"}, "switch": {"to", "between"}, "navigate": {"to"}, "react": {"to"}, "unsubscribe": {"from"}, "donate": {"to"},
    "connect": {"to"}, "chat": {"with"}, "upgrade": {"to"}, "downgrade": {"to"}, "look": {"for", "at"}, "browse": {"through"},
    "bid": {"on"}, "check in": {"to", "for"}, "check out": {"of"}, "wait": {"for"}, "click": {"on"}, "tap": {"on"}, "agree": {"to"},
}

ACTS_ON_PEOPLE = {"invite", "add", "remove", "assign", "notify", "email", "message", "contact", "block", "ban", "suspend", "approve", "promote", "tell", "ask", "remind", "call", "hire", "help", "warn", "alert", "deactivate"}
# Adjectives that can follow the noun they describe: "make the album public".
DESCRIBES_IT = {
    "free", "present", "absent", "late", "early", "public", "private", "open", "shut", "blank", "empty", "full", "active", "inactive", "complete", "incomplete", "ready", "unavailable", "anonymous",
    "mandatory", "optional", "visible", "invisible", "hidden", "unread", "unpaid", "safe", "clean", "correct", "wrong", "valid", "invalid", "online", "offline",
}
QUESTIONS = {"where", "whether", "how", "which", "what"}
GIVING = {"give", "send", "assign", "offer", "show", "grant", "email", "pay", "issue", "lend", "sell", "award", "hand"}

MODALS = [
    (re.compile(pattern, re.I), force, negative)
    for pattern, force, negative in (
        (r"(?:can|could|may|might|must|shall|should|will|would)(?: not|n't)? (?:only )?be able to\b", "permission", None),
        (r"(?:is|are)(?: not| no longer|n't)? (?:able|allowed|permitted|authorized|authorised|entitled|free) to\b", "permission", None),
        (r"(?:is|are) (?:prohibited|forbidden|barred|prevented|blocked) from\b", "permission", True),
        (r"(?:is|are) unable to\b", "permission", True),
        (r"(?:is|are)(?: not|n't)? (?:required|supposed|expected|obliged) to\b", "obligation", None),
        (r"(?:does|do) not (?:have|need) to\b", "option", False),
        (r"(?:has|have|needs?|wants?|would like|wishes?|ought) to\b", "obligation", None),
        (r"(?:cannot|can't|can not|can never|may not|may never|can no longer|may no longer|could not)\b", "permission", True),
        (r"(?:must|shall|should|will)(?: not| never|n't)\b|(?:won't|shan't)\b", "obligation", True),
        (r"(?:does|do)(?: not|n't)\b", "fact", True),
        (r"(?:can|may|could|might)\b", "permission", False),
        (r"(?:must|shall|should|will|would)\b", "obligation", False),
    )
]


@dataclass(frozen=True)
class NounPhrase:
    text: str  # as written: "their own comments"
    label: str  # singular, without determiners: "comment"
    head: str
    bare: str = ""  # as written, without determiners: "comments"
    modifiers: frozenset[str] = frozenset()
    quantifier: str = ""
    limit: int | None = None
    owned: bool = False
    plural: bool = False
    pronoun: bool = False
    person: bool = False


@dataclass(frozen=True)
class Clause:
    statement: int
    text: str
    force: str  # permission, obligation, option, fact, event or imperative
    actors: tuple[NounPhrase, ...] = ()
    actor_note: str = ""  # "with an expired plan"
    exclusive: bool = False
    negative: bool = False
    verb: str = ""
    passive: bool = False
    object: NounPhrase | None = None
    more_objects: tuple[NounPhrase, ...] = ()
    tail: str = ""
    condition: str = ""
    state: bool = False  # "Notes are visible to ..." has no action
    certain: bool = True
    subject: NounPhrase | None = None

    @property
    def is_action(self) -> bool:
        if self.verb == "see" and self.force == "permission":  # "nurses can see patient charts"
            return True
        return bool(self.verb) and not self.state and self.verb.split()[0] not in STATIVE - {"close", "show", "leave", "run", "pass", "end"}

    @property
    def grants_action(self) -> bool:
        """Someone may, must or does perform an action, as opposed to a rule about a thing."""
        return self.is_action and self.force != "fact"


@dataclass
class _Context:
    person: NounPhrase | None = None
    thing: NounPhrase | None = None
    subject: NounPhrase | None = None
    people: frozenset[str] = frozenset()  # nouns this spec uses for people

    def is_person(self, phrase: NounPhrase) -> bool:
        return is_person(phrase.head) or phrase.head in self.people


@dataclass
class _Verb:
    start: int
    end: int
    verb: str
    force: str
    negative: bool = False
    passive: bool = False
    state: bool = False
    known: bool = True
    adverb_only: bool = False


def parse(statements: list[Statement]) -> list[Clause]:
    """Two passes: the first learns who the spec's people are ("Baristas can ..."), the second uses it."""
    first = _parse_all(statements, frozenset())
    people = frozenset(
        actor.head
        for clause in first
        if clause.force == "permission" and clause.is_action and clause.object and not clause.passive
        for actor in clause.actors
        if actor.head and actor.head.isalpha() and _could_be_a_person(actor.head, first)
    )
    clauses = _parse_all(statements, people) if any(not is_person(head) for head in people) else first
    return [_mark_people(clause, people) for clause in clauses]


def _parse_all(statements: list[Statement], people: frozenset[str]) -> list[Clause]:
    context = _Context(people=people)
    return [clause for statement in statements for clause in _parse_statement(statement, context)]


def _could_be_a_person(head: str, clauses: list[Clause]) -> bool:
    """Not a known thing, and not something the spec also creates, sends, stores or measures."""
    if is_person(head):
        return True
    if head in SYSTEM_NOUNS or head in NOT_PEOPLE or head in NOUN_VERBS:
        return False
    return not any(clause.object and clause.object.head == head and clause.is_action and clause.verb not in ACTS_ON_PEOPLE for clause in clauses)


def _mark_people(clause: Clause, people: frozenset[str]) -> Clause:
    def mark(phrase: NounPhrase | None) -> NounPhrase | None:
        return replace(phrase, person=is_person(phrase.head) or phrase.head in people) if phrase else None

    return replace(
        clause, actors=tuple(mark(actor) for actor in clause.actors), object=mark(clause.object),
        more_objects=tuple(mark(item) for item in clause.more_objects), subject=mark(clause.subject),
    )


def noun_phrase(text: str) -> NounPhrase | None:
    return _noun_phrase(_tokens(text), 0)[0]


def people_in(text: str) -> tuple[list[NounPhrase], str]:
    """The people a list starts with, and what follows them: "managers and admins only"."""
    tokens, found, position = _tokens(text), [], 0
    while position < len(tokens):
        phrase, used = _noun_phrase(tokens, position)
        if not phrase or phrase.pronoun or phrase.limit is not None or not (is_person(phrase.head) or phrase.plural and phrase.head not in NOT_ROLES or phrase.head in EVERYBODY):
            break
        found.append(phrase)
        position = used
        joined = position
        while joined < len(tokens) and tokens[joined].lower() in {"and", "or", ","}:
            joined += 1
        if joined == position or joined == len(tokens):
            break
        position = joined
    return found, " ".join(tokens[position:])


def event_subject(text: str) -> NounPhrase | None:
    """"a session" in "a session expires"; None when the text has no verb, as in "sign-in"."""
    tokens = _tokens(text)
    found = _find_verb(tokens, plain=False)
    return _noun_phrase(tokens[: found.start], 0)[0] if found and found.start else None


# Statements to simple clauses


def _parse_statement(statement: Statement, context: _Context) -> list[Clause]:
    text = _expand(statement.text).rstrip(" .!?;:,")
    if statement.kind == "given":
        _remember_given(text, context)
        return []

    if story := re.match(r"^as (?:an? |the )?(?P<actor>[^,]+?),? i (?:want|need|would like|'d like|wish|can|should|must|will|am able)\b(?: to be able)?(?P<to> to)? ?(?P<rest>.+)$", text, re.I):
        rest = re.split(r",?\s+(?:so that|so i|in order to|because)\b", story.group("rest"), maxsplit=1, flags=re.I)[0]
        actor = story.group("actor")
        if story.group("to") or _tokens(rest)[0].lower() in VERBS:
            text = f"{actor} can {rest}"
        else:
            wanted = noun_phrase(rest)
            person = noun_phrase(actor)
            context.person = person
            return [Clause(statement.index, rest, "permission", (person,) if person else (), verb="have", object=wanted, certain=False)]

    if question := re.match(r"^(?P<modal>can|could|may|must|should|will) (?P<rest>.+)$", text, re.I):  # "can users delete their account?"
        words = _tokens(question.group("rest"))
        if verb_at := next((at for at in range(1, min(len(words), 5)) if words[at].lower() in VERBS), 0):
            text = f"{' '.join(words[:verb_at])} {question.group('modal').lower()} {' '.join(words[verb_at:])}"

    if wish := re.match(r"^(?:i|we) (?:want|need|would like) (?P<actor>.+?) to (?:be able to )?(?P<rest>\w.+)$", text, re.I):
        text = f"{wish.group('actor')} can {wish.group('rest')}"

    clauses: list[Clause] = []
    for segment in _segments(text):
        condition, main = _leading_condition(segment)
        if condition:
            _remember_condition(condition, context)
        for piece in _coordinate(main, statement.kind):
            clause = _simple_clause(piece, condition, statement, context, clauses)
            if clause:
                clauses.append(clause)
                _remember(clause, context)
    return _share_objects(clauses)


MAKE_SURE = re.compile(r"^(?:please )?(?:make|be) sure (?:that )?(?=\w+ \w)", re.I)


def _expand(text: str) -> str:
    text = text.replace("’", "'")
    for short, full in (("'ll", " will"), ("'re", " are"), ("'ve", " have")):
        text = re.sub(rf"\b(\w+){short}\b", rf"\1{full}", text)
    text = re.sub(r"(?<!\w)'([^'\n]{1,80})'(?!\w)", r'"\1"', text)  # the app says 'Seat taken'
    text = MAKE_SURE.sub("", text)
    return re.sub(r"\b(it|that|there|he|she|who)'s\b", r"\1 is", text, flags=re.I)


def _segments(text: str) -> list[str]:
    parts: list[str] = []
    for part in re.split(r"\s*;\s*", text):
        head, separator, rest = part.partition(": ")
        if separator and _find_verb(_tokens(head)) and (verb := _find_verb(_tokens(rest))) and verb.start > 0:
            parts.extend([head, rest])
        else:
            parts.append(part)
    return [part for part in parts if part.strip()]


def _leading_condition(text: str) -> tuple[str, str]:
    first = text.split(maxsplit=1)[0].lower() if text.split() else ""
    if first not in SUBORDINATORS | {"as", "for", "in", "within", "on", "at", "during", "by", "upon", "given", "from"} and not REASON.match(text):
        return "", text
    if first == "as" and not re.match(r"as (?:soon|long|far) as\b", text, re.I):
        return "", text
    reason = bool(REASON.match(text))
    for comma in re.finditer(r",\s+(?:then\s+)?", text):
        rest = text[comma.end() :]
        tokens = _tokens(rest)
        verb = _find_verb(tokens, imperative=True)
        if verb and (verb.start > 0 or tokens[0].lower() in VERBS) and tokens[0].lower() not in {"and", "or"}:
            return "" if reason else text[: comma.start()].strip(), rest.strip()
    if reason and first != "because":
        return "", text
    tokens = _tokens(text)
    finite = [index for index in range(1, len(tokens)) if _finite_at(tokens, index)]
    needed = 2 if first in SUBORDINATORS and first not in {"after", "before", "until"} else 1
    if len(finite) >= needed:
        verb_at = finite[1] if len(finite) > 1 and first in SUBORDINATORS else finite[0]
        for start in range(verb_at - 1, 1, -1):
            if tokens[start].lower() in DETERMINERS | PRONOUNS | {"all", "each", "every", "only"}:
                return "" if reason else " ".join(tokens[:start]), " ".join(tokens[start:])
    return "", text


def _without_reasons(tokens: list[str], start: int) -> list[str]:
    """Drop what only explains the rule, and keep a condition that follows it: ", unless a manager agrees"."""
    kept = list(tokens)
    while (at := next((index for index in range(start, len(kept)) if REASON.match(" ".join(kept[index : index + 4]))), None)) is not None:
        aim = AIM.match(kept[at])
        end = next((index for index in range(at + 1, len(kept)) if kept[index].lower() in SUBORDINATORS - {"so", "because", "even"} and (aim or kept[index - 1] == ",")), len(kept))
        while at > start and kept[at - 1] == ",":
            at -= 1
        kept = kept[:at] + kept[end:]
    return kept


def _coordinate(text: str, kind: str) -> list[str]:
    """Split "X can A a and B b, but Y cannot C" into clauses that each have a subject and verb."""
    tokens = _tokens(text)
    verb = _find_verb(tokens, imperative=True)
    if not verb:
        return [text]
    pieces: list[str] = []
    shared = _shared_prefix(tokens, verb)
    current = tokens[: verb.end]
    index = verb.end
    has_object = False
    reason = 0
    while index < len(tokens):
        token = tokens[index].lower()
        if not reason and token in {"so", "because"} and REASON.match(" ".join(tokens[index : index + 2])):
            reason = index
        if token in CONJUNCTIONS and index + 1 < len(tokens):
            skip = index + 1
            while skip < len(tokens) and tokens[skip].lower() in {"and", "or", "but", "then", "also", ","}:
                skip += 1
            right = tokens[skip:]
            split = _starts_clause(right, verb, has_object)
            if reason and (split != "own" or not _find_verb(tokens[reason + 1 : index])):  # "so nobody can edit or delete them"
                split = ""
            if split == "own":
                pieces.append(" ".join(current))
                return pieces + _coordinate(" ".join(right), kind)
            if split == "modal":
                subject = tokens[: verb.start]
                pieces.append(" ".join(current))
                return pieces + _coordinate(" ".join(subject + right), kind)
            if split == "verb":
                pieces.append(" ".join(current))
                instead = verb.negative and right[0].lower() in {"see", "get", "receive"}  # "cannot book and see an error"
                current = [*(tokens[: verb.start] if instead else shared), right[0]]
                has_object = False
                index = skip + 1
                continue
        if token not in ADVERBS and token not in CONJUNCTIONS:
            has_object = True
        current.append(tokens[index])
        index += 1
    pieces.append(" ".join(current))
    return pieces


def _shared_prefix(tokens: list[str], verb: _Verb) -> list[str]:
    return tokens[: verb.end - max(1, len(verb.verb.split()))] if verb.verb else tokens[: verb.end]


def _starts_clause(right: list[str], verb: _Verb, has_object: bool) -> str:
    if not right:
        return ""
    first = right[0].lower()
    after = right[1].lower() if len(right) > 1 else ""
    joined = " ".join(right[:6])
    if any(pattern.match(joined) for pattern, _, _ in MODALS) or first in BE - {"being", "been"}:
        return "modal" if verb.start > 0 else ""
    if first in {"not", "never"}:
        return ""
    if verb.passive:
        if base_of_participle(first) and (not after or after in PREPOSITIONS | SUBORDINATORS | CONJUNCTIONS | ADVERBS | {"of"}):
            return "verb"
    elif verb.verb and not verb.state:
        inflected = verb.force in {"fact", "event"} and base_of_present(first)
        base = first in VERBS
        follows = after in DETERMINERS | PRONOUNS | {"all", "any", "each", "every", "another", "up", "one"} or after[:1].isdigit()
        if not has_object and first not in DETERMINERS and (base or inflected or after not in PREPOSITIONS) and re.match(r"[a-z]", first):
            return "verb"
        if (base or inflected) and (first not in NOUN_VERBS and singular(first) not in NOUN_VERBS or follows):
            if not (inflected and not base and is_plural(first) and not follows and singular(first) in NOUN_VERBS):
                return "verb"
        if verb.force != "fact" and follows and re.match(r"[a-z]+$", first) and first not in DETERMINERS | QUANTIFIERS | PREPOSITIONS | SUBORDINATORS and not is_plural(first):
            return "verb"
    nested = _find_verb(right)
    if nested and nested.start > 0:
        before = {token.lower() for token in right[: nested.start]}
        if not before & (SUBORDINATORS | RELATIVES | {","} | (PREPOSITIONS - {"for", "in", "on", "with", "to", "of", "from"})):
            return "own"
    return ""


# One clause


def _simple_clause(text: str, condition: str, statement: Statement, context: _Context, earlier: list[Clause]) -> Clause | None:
    text, trailing = _trailing_condition(text)
    condition = "; ".join(part for part in (condition, trailing) if part)
    force = "event" if statement.kind == "when" else ""

    if possible := re.match(r"^(?:it (?:should|must|shall|will|is) (?:be )?possible|(?:the )?ability)(?: for (?P<actor>.+?))? to (?P<rest>.+)$", text, re.I):
        actor = possible.group("actor")
        if actor:
            text = f"{actor} can {possible.group('rest')}"
        else:
            verb, end = _verb_phrase(_tokens(possible.group("rest")), 0)
            return _finish(statement, text, "permission", (), "", False, False, verb, _tokens(possible.group("rest")), end, condition, context)
    if grant := re.match(r"^(?:(?P<subject>.+?)\s+)?(?P<negative>(?:does|do|must|should|will|shall) not |never |cannot |doesn't |don't )?(?:(?:should|must|shall|will|can|may) )?(?P<verb>lets?|allows?|enables?|permits?|helps?)\s+(?P<rest>.+)$", text, re.I):
        described = re.search(r"\b(?:that|which|who)$", grant.group("subject") or "", re.I)
        granted = None if described else _granted(grant.group("rest"), grant.group("verb"))
        if granted:
            modal = "cannot" if grant.group("negative") else "can"
            text = f"{granted[0]} {modal} {granted[1]}"
    elif blocked := re.match(r"^(?:.+? )?(?:prevents?|stops?|blocks?) (?P<actor>.+?) from (?P<verb>\w+ing)\b(?P<rest>.*)$", text, re.I):
        text = f"{blocked.group('actor')} cannot {base_of_gerund(blocked.group('verb'))}{blocked.group('rest')}"

    tokens = _tokens(text)
    found = _find_verb(tokens, imperative=True)
    if not found:
        return None
    subject_tokens = tokens[: found.start]
    if not subject_tokens and found.start == 0:
        return _finish(statement, text, force or "imperative", (), "", False, found.negative, found.verb, tokens, found.end, condition, context, certain=False)
    actors, note, exclusive, negative = _subject(subject_tokens, context)
    negative = negative != found.negative if negative else found.negative

    if found.passive:
        target = actors[0] if actors else None
        rest = tokens[found.end :]
        verb, rest = _separate_particle(found.verb, rest)
        agents, only_by, tail_tokens = _agents(rest, context, found.adverb_only, trailing)
        only_by = only_by and bool(agents)
        return Clause(
            statement.index, text, force or found.force, tuple(agents), "", only_by, negative, verb, True, target,
            tuple(actors[1:]), " ".join(tail_tokens), condition, certain=bool(target) and found.known, subject=target,
        )
    if found.state:
        return Clause(
            statement.index, text, force or found.force, (), note, exclusive, negative, "be", False, None, (),
            " ".join(tokens[found.end :]), condition, state=True, subject=actors[0] if actors else None,
        )
    follows = tokens[found.end].lower() if found.end < len(tokens) else ""
    if found.verb in COPULAR and follows not in PREPOSITIONS | DETERMINERS:
        return Clause(
            statement.index, text, force or found.force, (), note, exclusive, negative, found.verb, False, None, (),
            " ".join(tokens[found.end :]), condition, state=True, subject=actors[0] if actors else None,
        )
    clause = _finish(
        statement, text, force or found.force, tuple(actors), note, exclusive, negative, found.verb, tokens, found.end, condition, context,
        certain=found.known,
    )
    if found.adverb_only and clause.force == "permission":
        clause = replace(clause, tail=f"only {clause.tail}".strip())
    return clause


def _finish(statement, text, force, actors, note, exclusive, negative, verb, tokens, end, condition, context, certain=True) -> Clause:
    verb, rest = _separate_particle(verb, tokens[end:])
    while rest and (rest[0].lower() in ADVERBS - {"no", "both"} and not _names_a_kind(rest, 0) or (rest[0].lower().endswith("ly") and rest[0].lower() not in LY_ADJECTIVES)):
        rest = rest[1:]
    if rest and rest[0].lower() in OBJECT_AFTER_PREPOSITION.get(verb, ()):
        rest = rest[1:]
    while len(rest) > 1 and (rest[0].lower() in QUESTIONS or rest[0].lower() in {"many", "much"}):
        rest = rest[1:]
    says_that = bool(rest) and rest[0].lower() == "that" and _find_verb(rest[1:])
    target, used = (None, 0) if says_that else _noun_phrase(rest, 0)
    if target and verb in GIVING and (context.is_person(target) or target.pronoun) and used < len(rest) and (rest[used].lower() in DETERMINERS | QUANTIFIERS or rest[used][:1].isdigit()):
        given, width = _noun_phrase(rest, used)
        if given and not given.pronoun:  # "give a guest a door code"
            rest = [*rest[used:width], "to", *rest[:used], *rest[width:]]
            target, used = _noun_phrase(rest, 0)
    if target and target.pronoun:
        known = context.thing if target.head in {"it", "this"} or not context.person else context.thing or context.person
        target = replace(known, text=target.text, pronoun=True, quantifier="", limit=None) if known else target
        certain = certain and bool(known)
    more: list[NounPhrase] = []
    tail = rest[used:]
    if target and not target.pronoun:
        while tail and tail[0].lower() in {"and", "or", ","}:
            step = 2 if len(tail) > 1 and tail[1].lower() in {"and", "or"} else 1
            extra, width = _noun_phrase(tail[step:], 0)
            if not extra or extra.pronoun:
                break
            more.append(extra)
            tail = tail[step + width :]
    verb, tail = _late_particle(verb, tail)
    return Clause(
        statement.index, text, force, actors, note, exclusive, negative, verb, False, target, tuple(more), " ".join(tail), condition,
        certain=certain and (not actors or bool(actors[0].label)), subject=actors[0] if actors else None,
    )


def _granted(rest: str, verb: str) -> tuple[str, str] | None:
    if match := re.match(r"^(?P<actor>[^,]+?) to (?P<rest>\w.*)$", rest, re.I):
        if not verb.lower().startswith("let") and _tokens(match.group("rest"))[0].lower() not in DETERMINERS:
            return match.group("actor"), match.group("rest")
    if not verb.lower().startswith(("let", "help")):
        return None
    tokens = _tokens(rest)
    start = 1 if tokens and tokens[0].lower() in DETERMINERS | QUANTIFIERS else 0
    for index in range(start + 1, min(len(tokens), start + 5)):
        word = tokens[index].lower()
        if word in VERBS or (is_plural(tokens[index - 1]) and word not in PREPOSITIONS | CONJUNCTIONS):
            return " ".join(tokens[:index]), " ".join(tokens[index:])
    return None


def _trailing_condition(text: str) -> tuple[str, str]:
    tokens = _tokens(text)
    found = _find_verb(tokens, imperative=True)
    if not found:
        return text, ""
    tokens = _without_reasons(tokens, found.end + (found.verb.split(" ")[0] in BUILT_FOR))
    for index in range(found.end, len(tokens)):
        word = tokens[index].lower()
        if word == "once" and (index + 1 == len(tokens) or tokens[index + 1].lower() in {"a", "an", "per", "every", "daily", ",", "right"}):
            continue
        if index == found.end and word in QUESTIONS:  # "can see where every truck is"
            continue
        if word in SUBORDINATORS or (word == "as" and index + 2 < len(tokens) and tokens[index + 1].lower() in {"soon", "long"}):
            return " ".join(tokens[:index]).rstrip(" ,"), " ".join(tokens[index:])
    return " ".join(tokens), ""


# Verbs


def _finite_at(tokens: list[str], index: int) -> bool:
    word = tokens[index].lower()
    return word in BE - {"be", "been", "being"} or any(pattern.match(" ".join(tokens[index : index + 6])) for pattern, _, _ in MODALS) or _agrees(tokens, index)


def _agrees(tokens: list[str], index: int) -> bool:
    """A present-tense verb that agrees with the noun before it: "the system emails", "drivers scan"."""
    if index == 0:
        return False
    word = tokens[index].lower()
    before = tokens[index - 1].lower()
    after = tokens[index + 1].lower() if index + 1 < len(tokens) else ""
    if after in BE or after in {"can", "cannot", "must", "should", "shall", "may", "will", "can't"}:
        return False
    if before in DETERMINERS | PREPOSITIONS | {"and", "or", ",", "of", "to", "any", "each", "every", "all"} and before not in {"it", "this", "that"}:
        return False
    many = is_plural(before) or before in {"they", "we", "you", "i", "who"}
    if word in {"has", "does"}:
        return not is_plural(before) or before in {"staff", "data"}
    if word in {"have", "do"}:
        return many
    if many:
        known = word in VERBS or word in STATIVE
        if known and after and _is_particle(word, tokens[index + 1 :]):  # "guests type in a code"
            return True
        if not known:
            return is_person(before) and is_plural(before) and after in DETERMINERS and word.isalpha() and word not in PREPOSITIONS | SUBORDINATORS | RELATIVES | ADVERBS | CONJUNCTIONS and not word.endswith(("s", "ed", "ing"))
        return known and (word not in NOUN_VERBS or after in DETERMINERS | QUANTIFIERS | PRONOUNS | {""} or after[:1].isdigit() or is_plural(after))
    base = base_of_present(word)
    if not base:
        return word.endswith("s") and after in DETERMINERS and word.isalpha() and word not in PREPOSITIONS | DETERMINERS | PRONOUNS | ADVERBS and singular(word) != word
    if after.endswith("ing") or after and _is_particle(base, tokens[index + 1 :]):
        return True
    if base in NOUN_VERBS and before not in SYSTEM_NOUNS | PRONOUNS:
        return not after or after in DETERMINERS | QUANTIFIERS | PRONOUNS | PREPOSITIONS | SUBORDINATORS or after[:1].isdigit() or not is_plural(after) and base not in {"set"} and is_person(before)
    return True


NOT_A_THING = set(
    """first second third last next previous latest newest oldest largest smallest biggest best worst larger smaller bigger longer shorter higher lower newer older cheaper better worse rest extra available
    selected remaining following necessary required desired relevant home today tomorrow yesterday tonight anything everything something nothing thing stuff none everywhere anywhere here there half lot default""".split()
)
ORDINAL = re.compile(r"(?:\d+(?:st|nd|rd|th)|(?:four|fif|six|seven|eigh|nin|ten|eleven|twelf|hundred|thousand|\w+teen|\w+tie)th)$", re.I)
LOOKS_LIKE_AN_ADJECTIVE = re.compile(r"(?:[a-z]{3,}(?:ible|ous|less|est)|(?!time|vege|cons)[a-z]{3,}(?<!t)able)$", re.I)
MASS = set(
    """ownership control data leave access money cash content feedback information stock time overtime equipment stuff work staff software code traffic food music advice help support space storage bandwidth
    credit progress inventory luggage baggage furniture homework research evidence knowledge permission consent mail water fuel power energy electricity parking training medication authentication authorization
    authorisation encryption insurance availability attendance capacity clothing jewellery jewelry merchandise paperwork footage media text history news transport travel sunlight goods""".split()
)


def names_a_thing(phrase: NounPhrase | None) -> bool:
    """False for "the ninth", "monthly" and "anything", which read badly as the name of what a rule is about."""
    if not phrase or not phrase.label or not phrase.head or len(phrase.label.split()) > 4 or re.search(r"(?:^|\s)[\d$€£]", phrase.label):
        return False
    head = phrase.head.lower()
    if not re.fullmatch(r"[a-z][a-z'-]+", head) or head in NOT_A_THING | DESCRIBES_IT | ADVERBS | PREPOSITIONS | QUANTIFIERS or ORDINAL.match(head) or LOOKS_LIKE_AN_ADJECTIVE.match(head):
        return False
    if head.endswith("ly") and head not in {"family", "reply", "supply", "assembly", "anomaly", "ally", "bully", "belly"}:
        return False
    return not (head.endswith("ed") and base_of_participle(head) and head not in {"seed", "feed", "bed", "speed"})


def countable(phrase: NounPhrase | None) -> bool:
    """The text shows that there can be one of them: "recipes", "a recipe", "their recipe", but not "money" or "feedback"."""
    if not names_a_thing(phrase):
        return False
    if re.match(r"(?:an?|one|each|every|another)\b", phrase.text, re.I):
        return True
    return phrase.head not in MASS and (phrase.plural or phrase.limit is not None or len(phrase.text.split()) > len(phrase.label.split()))


def _find_verb(tokens: list[str], imperative: bool = False, plain: bool = True) -> _Verb | None:
    lowered = [token.lower() for token in tokens]
    refusal = 1 if lowered[:1] in (["never"], ["don't"]) else 2 if lowered[:2] == ["do", "not"] else 0
    if imperative and refusal and lowered[refusal : refusal + 1] and lowered[refusal] in VERBS:  # "never show ads to children"
        verb, end = _verb_phrase(tokens, refusal)
        return _Verb(0, end, verb, "imperative", True)
    if imperative and tokens and _is_imperative(lowered):
        verb, end = _verb_phrase(tokens, 0)
        return _Verb(0, end, verb, "imperative")
    skip_to = 0
    for index, word in enumerate(lowered):
        if index < skip_to:
            continue
        if index == skip_to and index > 0 and not _finite_at(tokens, index):
            base = word if word in VERBS else base_of_present(word) or word
            verb, end = _verb_phrase(tokens, index, base)
            return _Verb(index, end, verb, "fact", known=base in VERBS)
        if word in {"when", "whenever", "if", "unless", "until", "while", "once", "after", "before", "as", "because", "since", "where"} and index > 1 and plain and (alone := _plain_verb(tokens[:index])):
            return alone  # "the drone returns home when the battery is low"
        if word in {"who", "that", "which", "whose"} and index > 0:
            skip_to = _after_relative(tokens, index)
            continue
        rest = " ".join(tokens[index : index + 7])
        for pattern, force, negative in MODALS:
            if match := pattern.match(rest):
                if index == 0 and not imperative:
                    break
                width = len(match.group(0).split())
                is_negative = bool(re.search(r"\bnot\b|n't|\bno longer\b|\bnever\b", match.group(0), re.I)) if negative is None else negative
                return _after_modal(tokens, index, index + width, force, is_negative)
        else:
            if word in BE - {"be", "been", "being"}:
                return _after_be(tokens, index, index + 1, "fact", False)
            if word == "never" and index + 1 < len(tokens) and index > 0:
                base = base_of_present(lowered[index + 1]) or lowered[index + 1]
                return _Verb(index, index + 2, base, "fact", True, known=base in VERBS)
            if _agrees(tokens, index):
                if index == len(tokens) - 1 and (earlier := _compound_verb(tokens)) and earlier.start < index:
                    return earlier  # "drafts replies to customer emails"
                base = word if word in VERBS | {"have", "do"} else base_of_present(word) or singular(word)
                verb, end = _verb_phrase(tokens, index, base)
                return _Verb(index, end, verb, "fact", known=base in VERBS | STATIVE)
    return _compound_verb(tokens) or _distant_verb(tokens) or (_plain_verb(tokens) if plain else None)


def _plain_verb(tokens: list[str]) -> _Verb | None:
    """"The drone returns home", "payments settle overnight": nothing else in the sentence can be the verb."""
    lowered = [token.lower() for token in tokens]
    named = bool(lowered) and lowered[0] in DETERMINERS | QUANTIFIERS
    for index in range(1 + named, min(len(tokens), 6)):
        word, before = lowered[index], lowered[index - 1]
        after = lowered[index + 1] if index + 1 < len(tokens) else ""
        if not word.isalpha() or not before.isalpha() or before in DETERMINERS | PREPOSITIONS | CONJUNCTIONS | QUANTIFIERS | ADVERBS or before in VERBS - set(NOUN_VERBS) and index == 1:
            continue
        clear = after in PRONOUNS or after.endswith("ly")  # "users love it", "seats recline automatically"
        ends = clear or not after or after in PREPOSITIONS | ADVERBS | DETERMINERS | QUANTIFIERS | CONJUNCTIONS | DESCRIBES_IT | {"home", "red", "green", "blue", "north", "south", "east", "west", "away", "back", "forward", "left", "right"} or after[:1].isdigit() or re.match(r"over(?:night|head)", after)
        if not ends:
            continue
        many = is_plural(before)
        base = next((base for base in (word,) if base in HAPPENS | VERBS or clear and not is_plural(word)), None) if many else next((base for base in _bases(word) if base in HAPPENS), None)
        if base and (named or many or len(tokens) > 1 and index == 1):
            return _Verb(index, index + 1, base, "fact")
        # A verb that no list knows: only after "the", "every" and the like, so that a heading is not read as a sentence.
        if named and not many and word.endswith("s") and singular(word) != word and not re.search(r"(?:est|ing|al|ive|ic|ous)$", before) and before not in NOT_A_THING | DESCRIBES_IT:
            return _Verb(index, index + 1, base_of_present(word) or singular(word), "fact", known=False)
    return None


def _bases(word: str) -> list[str]:
    return [base for base in (word[:-1] if word.endswith("s") else "", word[:-2] if word.endswith("es") else "", f"{word[:-3]}y" if word.endswith("ies") else "") if base]


def _compound_verb(tokens: list[str]) -> _Verb | None:
    """"The assistant answers customer questions": the only verb is a word that is often a noun."""
    for index in range(1, min(len(tokens) - 1, 5)):
        word, before, after = (tokens[at].lower() for at in (index, index - 1, index + 1))
        if not before.isalpha() or before in DETERMINERS | PREPOSITIONS | CONJUNCTIONS | QUANTIFIERS or not after.isalpha() or after in PREPOSITIONS | SUBORDINATORS | CONJUNCTIONS | BE:
            continue
        base = word if is_plural(before) and word in NOUN_VERBS else base_of_present(word) if not is_plural(before) else None
        # "the account changes page" names a page; "answers customer questions" acts on several things
        if base in NOUN_VERBS and any(is_plural(token) for token in tokens[index + 1 : index + 4]):
            return _Verb(index, index + 1, base, "fact")
    return None


def _distant_verb(tokens: list[str]) -> _Verb | None:
    """"Orders over $500 require approval": the noun next to the verb is not its subject."""
    for index in range(2, len(tokens)):
        word = tokens[index].lower()
        base = word if word in VERBS | STATIVE else base_of_present(word)
        if not base or base in NOUN_VERBS or tokens[index - 1].lower() in DETERMINERS | PREPOSITIONS | CONJUNCTIONS | {"of"}:
            continue
        if is_plural(tokens[index]) == is_plural(tokens[0] if tokens[0].lower() not in DETERMINERS else tokens[1]):
            continue
        verb, end = _verb_phrase(tokens, index, base)
        return _Verb(index, end, verb, "fact", known=False)
    return None


def _after_relative(tokens: list[str], relative: int) -> int:
    """Where the main verb is in "visitors who open an expired link see an error page"."""
    many = is_plural(tokens[relative - 1])

    def finite(index: int) -> bool:
        word = tokens[index].lower()
        after = tokens[index + 1].lower() if index + 1 < len(tokens) else ""
        if word in BE - {"be", "been", "being"} or any(pattern.match(" ".join(tokens[index : index + 6])) for pattern, _, _ in MODALS):
            return True
        if tokens[index - 1].lower() in DETERMINERS | PREPOSITIONS | {"or", "and", "of"}:
            return False
        matches = word in VERBS if many else bool(base_of_present(word))
        return matches and (index == relative + 1 or after in DETERMINERS | QUANTIFIERS | PREPOSITIONS or not after)

    found = [index for index in range(relative + 1, len(tokens)) if finite(index)]
    inside = [index for index in found if index <= relative + 2]
    outside = [index for index in found if index > relative + 2]
    if inside and outside:
        return outside[0]
    return (inside or outside or [len(tokens)])[0]


def _is_imperative(lowered: list[str]) -> bool:
    word = lowered[0]
    after = lowered[1] if len(lowered) > 1 else ""
    if word not in VERBS or after in BE | {"can", "must", "should", "shall", "may", "will", "cannot"}:
        return False
    if word in NOUN_VERBS:
        return after in DETERMINERS | QUANTIFIERS | PRONOUNS or (is_plural(after) and not _find_verb(lowered))
    return not (after and base_of_present(after) and after not in NOUN_VERBS and not is_plural(after))


def _after_modal(tokens: list[str], start: int, index: int, force: str, negative: bool) -> _Verb:
    only = False
    while index < len(tokens):
        word = tokens[index].lower()
        if word in {"not", "never"}:
            negative = True
        elif word == "only":
            only = True
        elif not (word in ADVERBS or (word.endswith("ly") and word not in LY_ADJECTIVES and word not in VERBS)):
            break
        index += 1
    if index >= len(tokens):
        return _Verb(start, index, "", force, negative, state=True)
    word = tokens[index].lower()
    if word == "be":
        return _with_only(_after_be(tokens, start, index + 1, force, negative), only)
    base = base_of_gerund(word) if word.endswith("ing") and base_of_gerund(word) in VERBS else word
    verb, end = _verb_phrase(tokens, index, base)
    return _Verb(start, end, verb, force, negative, adverb_only=only)


def _with_only(verb: _Verb, only: bool) -> _Verb:
    verb.adverb_only = verb.adverb_only or only
    return verb


def _after_be(tokens: list[str], start: int, index: int, force: str, negative: bool) -> _Verb:
    only = False
    begin = index
    while index < len(tokens):
        word = tokens[index].lower()
        if word in {"not", "never"}:
            negative = True
        elif word == "only":
            only = True
        elif not (word in ADVERBS or (word.endswith("ly") and word not in LY_ADJECTIVES)):
            break
        index += 1
    if index < len(tokens):
        word = tokens[index].lower()
        base = base_of_participle(word)
        after = tokens[index + 1].lower() if index + 1 < len(tokens) else ""
        if base and word not in {"open", "supposed", "based", "related"} and after not in DETERMINERS:
            return _Verb(start, index + 1, base, force, negative, True, adverb_only=only)
    return _Verb(start, begin, "", force, negative, state=True, adverb_only=only)


def _verb_phrase(tokens: list[str], index: int, base: str | None = None) -> tuple[str, int]:
    while base is None and index < len(tokens) - 1 and (tokens[index].lower() in ADVERBS or tokens[index].lower().endswith("ly") and tokens[index].lower() not in VERBS):
        index += 1
    verb = base or tokens[index].lower()
    if index + 1 < len(tokens) and _is_particle(verb, tokens[index + 1 :]) and not _starts_a_limit(verb, tokens[index + 1 :]):
        particle = tokens[index + 1].lower()
        return f"{verb} {particle}", index + 2
    return verb, index + 1


def _is_particle(verb: str, rest: list[str]) -> bool:
    """"type in a code" and "print out labels", but not "type in the chat" or "work out of the office"."""
    word, after = rest[0].lower(), [token.lower() for token in rest[1:7]]
    if word in PARTICLES.get(verb, ()):
        return True
    unsure = word in PARTICLE_OR_PLACE.get(verb, ())
    if not unsure and (word not in ALWAYS_PARTICLES or verb in MOVES or not verb.isalpha()):
        return False
    if not after or not (after[0] in DETERMINERS | QUANTIFIERS | PRONOUNS or after[0][:1].isdigit() or is_plural(after[0]) or not unsure and after[0] not in PREPOSITIONS | SUBORDINATORS | CONJUNCTIONS | {"of", "front"}):
        return False
    phrase, _ = _noun_phrase(rest, 1)
    return bool(phrase) and not (unsure and phrase.head in PLACES)


def _starts_a_limit(verb: str, rest: list[str]) -> bool:
    """"set up to 4 timers" sets timers, at most 4 of them."""
    return verb not in {"sign", "scale", "top", "clock"} and bool(re.match(r"up to (?:\d|(?:two|three|four|five|six|seven|eight|nine|ten)\b)", " ".join(rest[:3]), re.I))


def _separate_particle(verb: str, rest: list[str]) -> tuple[str, list[str]]:
    if _starts_a_limit(verb, rest):
        return verb, rest
    if rest and " " not in verb and (rest[0].lower() in PARTICLES.get(verb, ()) or rest[0].lower() in PARTICLE_OR_PLACE.get(verb, ()) and rest[1:2] and rest[1].lower() in PREPOSITIONS):  # "typed in by guests"
        return f"{verb} {rest[0].lower()}", rest[1:]
    return verb, rest


def _late_particle(verb: str, tail: list[str]) -> tuple[str, list[str]]:
    """"log the user out", "turn a flag on for 10% of traffic"."""
    if tail and " " not in verb and tail[0].lower() in PARTICLES.get(verb, set()) | PARTICLE_OR_PLACE.get(verb, set()) and (tail[0].lower() in {"out", "off", "up", "back", "down", "over"} or len(tail) == 1 or tail[1].lower() in PREPOSITIONS | {"or", "and"}):
        return f"{verb} {tail[0].lower()}", tail[1:]
    return verb, tail


# Noun phrases


def _subject(tokens: list[str], context: _Context) -> tuple[list[NounPhrase], str, bool, bool]:
    lowered = [token.lower() for token in tokens]
    exclusive = negative = False
    if match := re.match(r"^(?:no one|nobody|no \w+)(?: else)?(?: except(?: for)?| but| other than| apart from) (?P<rest>.+)$", " ".join(tokens), re.I):
        tokens, exclusive = _tokens(match.group("rest")), True
        lowered = [token.lower() for token in tokens]
    while lowered and lowered[0] in {"only", "just", "also", "then", "and", "but", "or", "otherwise", ","}:
        exclusive = exclusive or lowered[0] in {"only", "just"}
        tokens, lowered = tokens[1:], lowered[1:]
    if lowered[:2] == ["no", "one"] or lowered[:1] == ["nobody"]:
        return [NounPhrase(" ".join(tokens), "anyone", "anyone", "anyone", quantifier="any")], "", False, True
    if lowered == ["nothing"]:
        return [], "", False, True
    if lowered[:1] == ["no"]:
        negative = True
    if len(lowered) > 1 and lowered[0].endswith("ing") and base_of_gerund(lowered[0]) in VERBS and lowered[1] in DETERMINERS:
        tokens, lowered = tokens[1:], lowered[1:]
    if len(lowered) == 1 and lowered[0] in PRONOUNS | {"we", "you", "i"}:
        word = lowered[0]
        known = {"we": noun_phrase("the system"), "you": noun_phrase("the user"), "i": context.person}.get(word)
        if word == "they":
            known = context.person if context.person and context.person.plural or not context.thing else context.person or context.thing
        elif word in {"it", "this", "these", "those"}:
            known = context.thing
        if known:
            return [replace(known, text=tokens[0], pronoun=word not in {"we", "you"})], "", exclusive, negative
        return [NounPhrase(tokens[0], "", "", pronoun=True)], "", exclusive, negative

    if lowered[:1] in (["up"], ["at"], ["no"]) and LIMIT.match(" ".join(tokens[:5])):  # "up to 5 photos"
        phrase, used = _noun_phrase(tokens, 0)
        if phrase:
            return [phrase], " ".join(tokens[used:]), exclusive, False

    phrases: list[NounPhrase] = []
    note: list[str] = []
    part: list[str] = []
    cut = relative = False
    for token in [*tokens, ","]:
        word = token.lower()
        if word in {"and", "or", ",", "/", "nor"}:
            phrase, used = _noun_phrase(part, 0)
            if phrase and (not relative or not phrases or context.is_person(phrase)):
                phrases.append(phrase)
            part, cut = [], False
            continue
        if word in RELATIVES | PREPOSITIONS - {"up", "out", "off"} or (part and base_of_participle(word) and word.endswith("ed") and not cut and _is_last_or_before_preposition(tokens, token)):
            cut = True
            relative = relative or word in RELATIVES
        if cut:
            note.append(token)
        else:
            part.append(token)
    return phrases, " ".join(note), exclusive, negative


def _is_last_or_before_preposition(tokens: list[str], token: str) -> bool:
    index = tokens.index(token)
    return index + 1 < len(tokens) and tokens[index + 1].lower() in PREPOSITIONS


def _agents(rest: list[str], context: _Context, only: bool = False, trailing: str = "") -> tuple[list[NounPhrase], bool, list[str]]:
    lowered = [token.lower() for token in rest]
    for index, word in enumerate(lowered):
        if word != "by" or index + 1 >= len(rest):
            continue
        only = only or index > 0 and lowered[index - 1] == "only"
        words = rest[index + 1 :]
        if words[0].lower() == "whoever":
            text = " ".join(words)
            return [NounPhrase(text, text, "whoever", text)], only, rest[:index]
        if words[0].lower() == "only":
            only, words = True, words[1:]
        agents: list[NounPhrase] = []
        position = 0
        while position < len(words):
            phrase, used = _noun_phrase(words, position)
            only_ever = only and phrase and phrase.plural and phrase.limit is None and phrase.head not in NOT_ROLES
            if not phrase or not (context.is_person(phrase) or only_ever):  # "can only be seen by accountants"
                break
            agents.append(phrase)
            position = used
            while position < len(words) and words[position].lower() in {"and", "or", ","}:
                position += 1
        if agents:
            if words[position:] and words[position].lower() == "only" and not trailing and len(words) == position + 1:  # "by admins only"
                only, position = True, position + 1
            before = rest[: index - 1] if only and index > 0 and lowered[index - 1] == "only" else rest[:index]
            return agents, only, before + words[position:]
    return [], False, rest


LIMIT = re.compile(r"^(?:(?:between \d[\d,.]* and|up to|at most|no more than|not more than|a maximum of|maximum|max|fewer than|less than|more than|only|exactly|at least)\s+)?(?P<number>\d[\d,.]*|one|two|three|four|five|six|seven|eight|nine|ten)(?![\w-])", re.I)
NUMBER_WORDS = {word: value for value, word in enumerate("zero one two three four five six seven eight nine ten".split())}


def _names_a_kind(tokens: list[str], index: int) -> bool:
    """"online orders" are a kind of order; "report a leak online" says how."""
    after = tokens[index + 1].lower() if index + 1 < len(tokens) else ""
    return tokens[index].lower() in {"online", "offline"} and after[:1].isalpha() and after not in PREPOSITIONS | SUBORDINATORS | CONJUNCTIONS | RELATIVES | DETERMINERS | ADVERBS


def _noun_phrase(tokens: list[str], start: int) -> tuple[NounPhrase | None, int]:
    index = start
    quantifier, limit, owned = "", None, False
    bounded = LIMIT.match(" ".join(tokens[index : index + 5]))
    if bounded:
        words = len(bounded.group(0).split())
        number = bounded.group("number").lower()
        value = NUMBER_WORDS.get(number)
        if value is None:
            digits = number.replace(",", "").rstrip(".")
            value = int(digits) if digits.isdigit() else None
        if words > 1 or number not in {"one"}:
            limit = value
        index += words
        if limit is not None and words > 1 and re.match(r"(?:at least|exactly|only)", bounded.group(0), re.I):
            limit = None
    while index < len(tokens) and (word := tokens[index].lower()) in DETERMINERS | QUANTIFIERS | {"of", "only", "certain", "various"}:
        if word == "of" and index == start:
            break
        if word in PRONOUNS and (index + 1 >= len(tokens) or tokens[index + 1].lower() in PREPOSITIONS | SUBORDINATORS | CONJUNCTIONS):
            break
        owned = owned or word in {"their", "his", "her", "own", "my", "your"}
        if word in {"all", "any", "each", "every", "no", "another", "other"}:
            quantifier = quantifier or word
        index += 1
    if index < len(tokens) and tokens[index].lower() in PRONOUNS:
        word = tokens[index].lower()
        return NounPhrase(tokens[index], "", "it" if word in {"it", "this", "itself"} else "them", pronoun=True), index + 1

    words: list[str] = []
    while index < len(tokens):
        word = tokens[index].lower()
        after = tokens[index + 1].lower() if index + 1 < len(tokens) else ""
        if word == "of" and words and singular(words[-1].lower()) in {"list", "number", "set", "copy", "type", "kind", "group", "range", "pair", "bunch", "series", "ownership", "control", "maximum", "minimum", "one"} and after:
            kept = words if singular(words[-1].lower()) in {"ownership", "control"} else []
            inner, used = _noun_phrase(tokens, index + 1)
            if inner and kept:
                return replace(inner, text=" ".join(tokens[start:used]), label=f"{inner.head} {kept[-1].lower()}", head=kept[-1].lower(), modifiers=frozenset({inner.head})), used
            if inner:
                return replace(inner, text=" ".join(tokens[start:used])), used
        if word in PREPOSITIONS | SUBORDINATORS | RELATIVES | CONJUNCTIONS | {"of", ";", ":", "(", ")", "not"}:
            break
        if words and (word in DETERMINERS | {"every", "each", "all"} or word in ADVERBS and not _names_a_kind(tokens, index)):
            break
        if words and word.endswith("ly") and word not in LY_ADJECTIVES:
            break
        if words and (word in BE or after == "than" and re.search(r"(?:er|more|less)$", word)):  # "a file larger than"
            break
        if words and base_of_participle(word) and word not in {"set", "read", "cut", "put", "run", "split"} and (after in PREPOSITIONS or not after and word.endswith("ed")):
            break
        if words and word in {"they", "he", "she", "we", "you", "i", "it"}:  # "which rooms they want alarms for"
            break
        if words and word in {"available", "due", "visible", "longer", "later", "sooner", "soon", "overnight", "beforehand", "afterwards"}:
            break
        if words and word in DESCRIBES_IT and (not after or after in PREPOSITIONS | SUBORDINATORS | CONJUNCTIONS | ADVERBS | {"of"}) and words[-1].lower() != "general":
            break  # "mark each student present", "cancel a trip free of charge"
        if words and (word == "read-only" or word == "read" and after == "only"):
            break
        if words and word[0].isdigit() and singular(after) in MEASURES:  # "message each nurse 12 hours before"
            break
        words.append(tokens[index])
        index += 1
    while words and words[0].lower().endswith("ly") and words[0].lower() not in LY_ADJECTIVES and len(words) > 1:
        words = words[1:]
    if len(words) > 2 and words[-1].lower() in {"types", "formats", "kinds"} and words[0].lower() in {"common", "various", "different", "popular", "standard", "most", "typical", "usual"}:
        words = words[1:-1]
    if [word.lower() for word in words] in (["home"], ["north"], ["south"], ["east"], ["west"], ["overnight"], ["overhead"], ["red"], ["green"], ["blue"], ["fast"], ["well"], ["hard"], ["late"], ["early"], ["correctly"]):
        return None, start
    if not words or not re.search(r"[A-Za-z]{2,}", words[-1]) and not words[-1].startswith(('"', "“")):
        return None, start
    head = singular(words[-1]).lower()
    if head in MEASURES and (limit is not None or bounded or quantifier in {"each", "every"} or head == "time" and quantifier == "any" or head not in {"time", "day", "week", "month", "year", "word", "attempt"}):
        return None, start
    shown = [word if re.search(r"[A-Z]", word[1:]) or (position > 0 or index > 1) and word[0].isupper() and start + position > 0 else word.lower() for position, word in enumerate(words)]
    shown[-1] = singular(shown[-1])
    modifiers = frozenset(singular(word.lower()) for word in words[:-1])
    return NounPhrase(" ".join(tokens[start:index]), " ".join(shown), head, " ".join([*shown[:-1], words[-1] if words[-1][1:] != words[-1][1:].lower() else words[-1].lower()]), modifiers, quantifier, limit, owned, is_plural(words[-1])), index


# Context for pronouns


def _remember(clause: Clause, context: _Context) -> None:
    for actor in clause.actors:
        if not actor.pronoun and context.is_person(actor):
            context.person = actor
            break
    if clause.object and not clause.object.pronoun:
        if context.is_person(clause.object) and not clause.actors:
            context.person = clause.object
        else:
            context.thing = clause.object
    elif clause.subject and not clause.subject.pronoun and not context.is_person(clause.subject) and clause.subject.head not in SYSTEM_NOUNS:
        context.thing = clause.subject


def _remember_condition(condition: str, context: _Context) -> None:
    words = condition.split(maxsplit=1)
    if len(words) < 2:
        return
    tokens = _tokens(words[1])
    found = _find_verb(tokens)
    phrase, _ = _noun_phrase(tokens[: found.start] if found else tokens, 0)
    if phrase and not phrase.pronoun:
        if context.is_person(phrase):
            context.person = phrase
        elif not found or found.start:
            context.thing = phrase


def _remember_given(text: str, context: _Context) -> None:
    tokens = _tokens(text)
    if tokens and tokens[0].lower() == "that":
        tokens = tokens[1:]
    for index, token in enumerate(tokens):
        if index and is_person(token):
            phrase, _ = _noun_phrase(tokens[: index + 1], 0)
            context.person = phrase or context.person
            return
    phrase, _ = _noun_phrase(tokens, 0)
    if phrase and not phrase.pronoun:
        context.thing = phrase


def _share_objects(clauses: list[Clause]) -> list[Clause]:
    """In "create, edit and delete tasks" every verb acts on the tasks."""
    shared = list(clauses)
    for index in range(len(shared) - 2, -1, -1):
        clause, following = shared[index], shared[index + 1]
        if (
            clause.is_action and not clause.object and not clause.tail and not clause.passive and not clause.condition
            and following.object and not following.passive and clause.actors == following.actors and clause.statement == following.statement
            and " " not in clause.verb
        ):
            shared[index] = replace(clause, object=following.object, more_objects=following.more_objects, tail=following.tail)
    return shared


def join_words(text: str) -> str:
    return re.sub(r"\s+([,;:)])", r"\1", re.sub(r"\(\s+", "(", text)).strip(" ,")


def _tokens(text: str) -> list[str]:
    return [token.rstrip(".") if not token.startswith(('"', "“")) else token for token in TOKEN.findall(text.replace("’", "'"))]

