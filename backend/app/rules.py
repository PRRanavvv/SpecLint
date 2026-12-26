"""The lint rules. Each one looks at the parsed clauses and yields findings.

A finding is `sure` when the text itself shows the problem. When a rule had to guess, it is not:
those are listed as "worth checking", cost no points and never stop a spec from compiling.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
import re

from .clauses import OBJECT_AFTER_PREPOSITION, Clause, NounPhrase, event_subject, noun_phrase
from .contradictions import canonical, find_conflicts
from .decisions import Ask, asks_for, is_answer, same_label
from .links import read_links
from .models import IssueType, Severity, Strictness
from .statements import Statement
from .topics import FIELDS, SIGNING_IN, about, names_for, stems
from .words import BROAD_PEOPLE, INTRANSITIVE, MEASURED, QUALITY, READ_ONLY, SLANG_STATES, STATIVE, SYSTEM_NOUNS, VAGUE_BEFORE_NOUN, VAGUE_MANNER, VAGUE_PREDICATE, VERBS, is_person, participle, singular


@dataclass
class Spec:
    title: str
    statements: list[Statement]  # in scope only
    clauses: list[Clause]
    decisions: list[Statement] = field(default_factory=list)  # answered or open lines from the Decisions section

    def __post_init__(self) -> None:
        self.text = " ".join(_sentence(statement.text) for statement in self.statements).lower()
        self.by_index = {statement.index: statement for statement in [*self.decisions, *self.statements]}
        self.grants = [clause for clause in self.clauses if clause.grants_action]
        # What people may do, plus what the system does on its own.
        self.actions = self.grants + [
            clause for clause in self.clauses
            if clause.is_action and clause.force == "fact" and any(actor.head in SYSTEM_NOUNS or actor.person or _acts_alone(clause) for actor in clause.actors)
        ]
        self.people = {phrase.head for clause in self.clauses for phrase in (*clause.actors, clause.subject, clause.object) if phrase and phrase.person}
        self.owned = {clause.object.head for clause in self.clauses if clause.object and clause.object.owned}
        self.links = read_links(self.statements, self.clauses)

    def is_person(self, phrase: NounPhrase) -> bool:
        return is_person(phrase.head) or phrase.head in self.people

    def says(self, pattern: str) -> bool:
        return bool(re.search(pattern, self.text, re.I))

    def matching(self, pattern: str) -> list[Statement]:
        compiled = re.compile(pattern, re.I)
        return [statement for statement in self.statements if compiled.search(statement.text)]

    def answers(self, names: set[str], pattern: str, parts: frozenset[str] | set[str] = frozenset(), among: list[Statement] | None = None) -> bool | None:
        """True when a sentence matching the pattern is about these names, None when one might be, False when none is."""
        found = [about(self, statement, names, pattern, parts) for statement in (self.matching(pattern) if among is None else among)]
        return True if True in found else None if None in found else False

    def in_statement(self, statement: Statement) -> list[Clause]:
        return [clause for clause in self.clauses if clause.statement == statement.index]

    def first(self, pattern: str) -> int:
        compiled = re.compile(pattern, re.I)
        for statement in self.statements:
            if compiled.search(statement.text):
                return statement.index
        return self.statements[0].index


def _acts_alone(clause: Clause) -> bool:
    """"The chatbot answers questions" is behaviour, whatever the product calls its parts. "The invoice shows the total" is not."""
    return bool(clause.object and clause.object.label) and not clause.negative and clause.verb.split()[0] in VERBS - STATIVE - {"include", "display", "list", "cover", "say", "use", "describe", "keep", "last"}


@dataclass
class Finding:
    rule: str
    type: IssueType
    severity: Severity
    title: str
    statements: tuple[int, ...]
    why: str
    fix: str
    question: str
    sure: bool = True
    gaps: tuple[str, ...] = ()  # which parts are missing, for rules that check several
    words: str = ""  # the wording at fault
    asks: list[Ask] = field(default_factory=list)  # what is still undecided


def collect(spec: Spec, strictness: Strictness) -> list[Finding]:
    findings = [finding for check in CHECKS for finding in check(spec)]
    if strictness == Strictness.ruthless:
        findings.extend(_no_hard_rules(spec))
    return _settle(findings, spec, strictness)


def _settle(findings: list[Finding], spec: Spec, strictness: Strictness) -> list[Finding]:
    """Drop what the Decisions section answers, and report every question that is still open."""
    answers = {same_label(line.label): line for line in spec.decisions}
    kept: list[Finding] = []
    covered: set[str] = set()
    for finding in findings:
        asks = asks_for(finding.rule, finding.question, finding.gaps, [spec.by_index[index].stated for index in finding.statements], finding.words)
        finding.asks = [ask for ask in asks if not ((line := answers.get(same_label(ask.label))) and not line.questions and is_answer(line.text, ask.kind))]
        if asks and not finding.asks:
            continue
        covered |= {same_label(ask.label) for ask in finding.asks} if finding.sure else set()
        vague = [line.text for ask in finding.asks if (line := answers.get(same_label(ask.label))) and line.text and not line.questions]
        if vague:
            finding.why = f'{finding.why} The answer "{vague[0]}" is too vague to settle it.'
        kept.append(finding)
    if strictness != Strictness.ruthless:
        covered.add(same_label("Mandatory rules"))  # only asked in ruthless mode
    kept.extend(_open_question(line) for line in spec.decisions if not line.settled and same_label(line.label) not in covered)
    kept.extend(_open_question(statement) for statement in spec.statements if statement.questions)
    return kept


def _open_question(statement: Statement) -> Finding:
    return Finding(
        "open_question", IssueType.ambiguity, Severity.medium, "An open question is still unanswered", (statement.index,),
        "This part is marked as undecided, so nobody can build or test it yet.",
        "Replace the placeholder with the answer, or delete the line if it is settled somewhere else.",
        "What is the answer to this question?",
    )


# Who does what


def _primary_object(spec: Spec) -> Iterator[Finding]:
    acting = [clause for clause in spec.actions if clause.verb.split()[0] not in INTRANSITIVE | STATIVE]
    if not acting or any(clause.object for clause in spec.actions):
        return
    bare = [clause for clause in acting if not clause.tail]
    if not bare:
        return
    yield Finding(
        "primary_object", IssueType.ambiguity, Severity.critical,
        "Primary object could not be determined. Spec may be too vague to compile.",
        (bare[0].statement,),
        f"The spec says someone can {bare[0].verb}, but not what they {bare[0].verb}.",
        "Name the thing the action applies to, then define its states, ownership and limits.",
        f"What can be {_done(bare[0].verb)}?",
        sure=bare[0].verb.split()[0] in VERBS,
    )


def _actor(spec: Spec) -> Iterator[Finding]:
    allowed = [clause for clause in spec.clauses if clause.is_action and not clause.negative]
    if any(actor.label and (actor.person or clause.grants_action or actor.head in SYSTEM_NOUNS) for clause in spec.clauses for actor in clause.actors):
        return
    if any(clause.actors and _acts_alone(clause) for clause in allowed):
        return
    if not allowed:
        return
    certain = [clause for clause in allowed if clause.passive and clause.force in {"permission", "obligation"}]
    clause = (certain or allowed)[0]
    yield Finding(
        "actor", IssueType.ambiguity, Severity.high, "Actor is missing", (clause.statement,),
        "The behaviour is described, but nobody is named as the one who can do it.",
        "Name who performs each action, such as an admin, a customer or the system.",
        f"Who can {clause.verb} {_the(clause.object)}?" if clause.object else "Who does this?",
        sure=bool(certain) and not spec.says(r"\b(?:user|admin|customer|member)s?\b"),
    )


# Claims nobody can test

MAYBE_VAGUE = re.compile(r"(?<!^)\b(?P<word>simple|quick|fast|easy|nice|good|efficient|flexible|friendly|convenient|powerful)\s+[a-z]")
FILE_TYPES = re.compile(r"\b(?:common|various|standard|popular|usual|typical|most|all major)\s+(?:file|image|document|video|audio|media)?\s*(?:types?|formats?)\b", re.I)


def _vague(spec: Spec) -> Iterator[Finding]:
    for statement in spec.statements:
        text = re.sub(r"\"[^\"]*\"|“[^”]*”|\bso that\b.*|\bin order to\b.*", " ", statement.stated).strip()
        if FILE_TYPES.search(text):
            yield Finding(
                "file_types", IssueType.unverifiable_claim, Severity.medium, "Supported file types are undefined", (statement.index,),
                f"'{FILE_TYPES.search(text).group(0)}' can mean a different list to every reader.",
                "List the allowed MIME types or extensions, the maximum size, and what people see for an unsupported file.",
                "Which exact file types are supported or rejected?",
                words=FILE_TYPES.search(text).group(0),
            )
        if MEASURED.search(text) or statement.kind == "given":
            continue
        found = [(match.start("word"), match.group("word").lower()) for pattern in (VAGUE_PREDICATE, VAGUE_MANNER, VAGUE_BEFORE_NOUN) for match in pattern.finditer(text)]
        # "fast, reliable and easy" - the predicate pattern consumes the word it starts from.
        if found:
            found += [(match.start(), match.group(0).lower()) for match in re.finditer(rf"\b(?:{QUALITY})\b(?=,| and\b| or\b)", text, re.I) if match.start() < max(found)[0]]
        sure = bool(found) and not statement.background
        if not found:
            found = [(match.start("word"), match.group("word").lower()) for match in MAYBE_VAGUE.finditer(text)]
        if not found:
            continue
        words = list(dict.fromkeys(word for _, word in sorted(found)))
        gaps: tuple[str, ...] = ()
        if sure and (when := _vague_expiry(spec, statement, words)):
            words = [word for word in words if word not in when]
            if spec.links.says("reset", EXPIRY):  # another sentence gives the exact time
                if not words:
                    continue
            else:
                gaps = ("expiry",)
        yield Finding(
            "vague", IssueType.unverifiable_claim, Severity.medium, "Unverifiable language needs a measurable target", (statement.index,),
            f"{_join([repr(word) for word in [*words, *(when if gaps else [])]])} cannot be tested without a number or something a person can observe.",
            "Replace the wording with a limit, a time or a result that can be checked.",
            "When does a reset link stop working?" if gaps and not words else f"What exactly would count as {_join(words[:2], 'and')} here?" if sure else f"Is {words[0]!r} a requirement here, or just a description?",
            sure=sure, gaps=gaps, words=", ".join(words),
        )


JUDGED = (
    r"important|urgent|significant|serious|unusual(?:ly)?|strange(?:ly)?|odd(?:ly)?|weird(?:ly)?|suspicious(?:ly)?|abnormal(?:ly)?|interesting|inappropriate(?:ly)?|offensive|excessive(?:ly)?|"
    r"upset|angry|unhappy|frustrated|confused|bad(?:ly)?|poor(?:ly)?"
)
IN_A_CONDITION = re.compile(rf"\b(?:if|when|whenever|unless|once|until|as soon as)\b[^,;.]*?(?<!marked )(?<!marked as )(?<!flagged as )(?<!set to )(?<!tagged )(?<!labelled )(?P<phrase>(?:(?:something|anything|someone|an?|any)\s+)?\b(?P<word>{JUDGED}))\b", re.I)
TO_AVOID = re.compile(r"\b(?:don't|do not|doesn't|does not|never|avoid|without|won't|shouldn't)\b[^.;]{0,40}?\b(?P<word>spam(?:ming|med)?|annoy(?:ing)?|bother(?:ing)?|overwhelm(?:ing)?|bombard(?:ing)?|flood(?:ing)?|nag(?:ging)?|overload(?:ing)?)\b", re.I)
A_RATE = r"\b(?:at most|up to|no more than|maximum(?: of)?|only|limited to|more than)\b[^.]{0,30}\b(?:\d+|one|two|three|four|five)\b|\b(?:once|twice) (?:a|per|every)\b"


def _undefined_term(spec: Spec) -> Iterator[Finding]:
    """"When something important happens" and "don't spam them" leave the decision to whoever builds it."""
    for statement in spec.statements:
        text = re.sub(r"\"[^\"]*\"|“[^”]*”", " ", statement.stated)
        if statement.kind == "given" or statement.background:
            continue
        found = IN_A_CONDITION.search(text)
        if found and not MEASURED.search(found.group(0)) and not _defines(spec, found.group("word")):
            word = found.group("phrase")
            yield _undefined(statement, word, f"Nothing says what makes something {found.group('word').lower()}, so two people would build two different things.")
        elif judged := _judged_by_product(spec, statement):
            if not _defines(spec, judged):
                yield _undefined(statement, judged, f"The product has to decide what is {judged}, and nothing says how.")
        elif (avoid := TO_AVOID.search(text)) and not re.search(A_RATE, text, re.I) and not spec.answers({"message", "email", "notification", "send", "alert", "text", "push"}, A_RATE, FIELDS):
            word = avoid.group("word")
            yield _undefined(statement, word, "Nothing says how much is too much, so nobody can check it.")


def _judged_by_product(spec: Spec, statement: Statement) -> str | None:
    """"The filter hides offensive reviews": no person is there to judge them."""
    for clause in spec.in_statement(statement):
        if clause.object and clause.is_action and clause.actors and not any(actor.person for actor in clause.actors):
            if word := next((word for word in sorted(clause.object.modifiers) if re.fullmatch(JUDGED, word)), None):
                return word
    return None


def _undefined(statement: Statement, word: str, why: str) -> Finding:
    return Finding(
        "undefined_term", IssueType.ambiguity, Severity.medium, f"No one says what counts as '{word}'", (statement.index,), why,
        "Name the events, or give the number that decides it.", f"What exactly counts as '{word}'?", words=word,
    )


def _defines(spec: Spec, word: str) -> bool:
    """"An incident is important when more than 100 customers are affected", or people mark it themselves."""
    word = re.escape(word)
    return spec.says(rf"\b{word}\b (?:when|if|means?|:)|\b(?:counts? as|considered|treated as|marks?|marked|flags?|flagged|tags?|tagged|sets?|labels?)\b[^.]{{0,40}}\b{word}\b")


def _vague_expiry(spec: Spec, statement: Statement, words: list[str]) -> list[str]:
    """"The link should expire after some time" leaves one gap, and the reset link rule already asks about it."""
    about_reset = spec.links.resets and any(part.statement == statement.index for part in spec.links.about("reset"))
    if not about_reset or not re.search(r"\bexpir|\bvalid\b|\bstops? working\b", statement.stated, re.I) or not spec.links.says("reset", LINK):
        return []
    return [word for word in words if word in {"some time", "a while", "soon", "eventually", "quickly", "promptly"}]


def _pronoun(spec: Spec) -> Iterator[Finding]:
    for statement in spec.statements:
        match = re.search(r"\bit (?:is|was|will|must|should|can|has|gets|\w+s)\b", statement.text)
        if not match or statement.kind != "text":
            continue
        before = statement.text[: match.start()]
        heads: dict[str, NounPhrase] = {}
        for article in re.finditer(r"\b(?:an?|the|its|their|each|every)\s+(?=[a-z])", before, re.I):
            phrase = noun_phrase(before[article.start() :])
            if phrase and not phrase.plural and not spec.is_person(phrase) and phrase.head not in {"system", "app", "application", "platform", "site", "website"}:
                heads[phrase.head] = phrase
        if len(heads) < 2:
            continue
        labels = [phrase.label for phrase in heads.values()]
        together = any(
            clause.statement == statement.index and clause.object and clause.object.head in heads
            and any(head != clause.object.head and re.match(rf"(?:into|to|from|with|onto)\b.*\b{re.escape(head)}\b", clause.tail, re.I) for head in heads)
            for clause in spec.grants
        )
        yield Finding(
            "pronoun", IssueType.ambiguity, Severity.medium, "Pronoun reference may be ambiguous", (statement.index,),
            f"'It' could mean the {_join(labels, 'or')}, and each reading leads to different behaviour.",
            "Repeat the noun instead of using 'it'.",
            f"Does 'it' mean the {_join(labels, 'or')}?",
            sure=together, words=_join(labels, "or the"),
        )


# Who is allowed, and who agrees

SURE_SENSITIVE = {"delete", "export", "invite", "transfer", "approve", "revoke", "refund", "grant", "promote", "ban"}
MAYBE_SENSITIVE = {"share", "archive", "publish", "assign", "suspend", "demote"}
OWN_ITEM = re.compile(r"\btheir own\b|\bthey (?:own|created|uploaded|wrote|made|posted)\b|\b(?:cart|basket|bag|wish ?list|watch ?list|favou?rites|shortlist)\b", re.I)
HTTP_ERROR = r"\b[45]\d\d (?:errors?|responses?|status|pages?|codes?|not found|forbidden|unauthori[sz]ed)\b|\b(?:errors?|status(?: code)?|code|http|returns?|gets?|sees?|responds? with|shows?)(?: is| an?)? [45]\d\d(?=\s*(?:[.,;:)]|$|\b(?:and|or|when|if|with|for)\b))"
DENIAL = rf"{HTTP_ERROR}|\b(?:access denied|permissions?|not (?:allowed|permitted|authori[sz]ed)|unauthori[sz]ed|roles?)\b"


ANYTHING = {"it", "them", "anything", "something", "item", "content", "data", "record"}  # words that can stand for the thing itself


def _is_own(spec: Spec, clause: Clause) -> bool:
    return bool(clause.object and (clause.object.owned or clause.object.head in spec.owned) or OWN_ITEM.search(clause.tail))


def _permission(spec: Spec) -> Iterator[Finding]:
    if spec.says(DENIAL):
        return
    best: Finding | None = None
    for clause in spec.grants:
        if clause.negative or clause.exclusive or not clause.object or _is_own(spec, clause):
            continue
        action = canonical(clause.verb)
        broad = [actor for actor in clause.actors if actor.head in BROAD_PEOPLE or actor.quantifier in {"any", "every"}]
        members = [actor for actor in clause.actors if actor.head in {"member", "customer", "client", "employee"}]
        if clause.actor_note.startswith(("who", "with a ", "with an ")) and "link" not in clause.actor_note:
            continue
        everything = clause.object.quantifier in {"any", "all", "every"}
        public = action == "share" and re.search(r"\bpublic\b", clause.tail, re.I)
        sensitive = action in SURE_SENSITIVE or public or (everything and action not in READ_ONLY)
        if not (broad or members) or not (sensitive or action in MAYBE_SENSITIVE) or clause.object.head in {"friend", "family"}:
            continue
        bounded = any(
            other.object and (other.exclusive or other.negative) and (other.object.head == clause.object.head or canonical(other.verb) == action and other.object.head in ANYTHING)
            for other in spec.clauses
        )
        if bounded:
            continue
        who = (broad or members)[0].label
        finding = Finding(
            "permission", IssueType.permission_gap, Severity.high, "Permission boundary is underspecified", (clause.statement,),
            f"As written, any {who if who != 'anyone' else 'person'} can {clause.verb} {_the(clause.object)}. The spec does not say who cannot.",
            "Say which roles are allowed and what everyone else sees.",
            f"Which people can {clause.verb} {_the(clause.object)}, and which cannot?",
            sure=bool(broad) and bool(sensitive),
        )
        if best is None or finding.sure and not best.sure:
            best = finding
    if best:
        yield best


RECEIVER = r"(?:new|receiving|recipient|target|other|next|invited)\s+(?:owner|member|user|admin|party|person)|recipient|receiver|invitee"
AGREES = r"accept\w*|approv\w*|confirm\w*|consent\w*|declin\w*|reject\w*|agree\w*"


def _consent(spec: Spec) -> Iterator[Finding]:
    agreed = spec.matching(rf"\b(?:{RECEIVER})\b[^.]{{0,60}}\b(?:{AGREES})\b|\b(?:until|once|unless|after|when)\b[^.]{{0,30}}\baccept(?:s|ed)?\b")
    for clause in spec.grants + [clause for clause in spec.clauses if clause.passive]:
        if clause.negative or not clause.object:
            continue
        gives_control = clause.object.head in {"ownership", "control"}
        moves = clause.verb in {"transfer", "hand over", "reassign", "give", "pass", "assign"}
        to_person = re.match(r"to (?:an?|the|another|any|other|one)\b.*", clause.tail, re.I) and (phrase := noun_phrase(clause.tail[3:])) and spec.is_person(phrase)
        raises_role = clause.verb in {"promote", "grant"} or clause.object.head in {"role", "right"} and moves
        if not (moves and gives_control or clause.verb == "transfer" and to_person or raises_role):
            continue
        if any(_accepts_this(statement.text, clause) for statement in agreed):
            return
        yield Finding(
            "consent", IssueType.consent_gap, Severity.critical, "Receiving party consent is unspecified", (clause.statement,),
            "Someone can be handed ownership or control without the spec saying whether they must accept first.",
            "Say whether the receiving person must accept or decline before the change takes effect, and what happens if they do nothing.",
            "Does the receiving person need to accept before ownership or access changes?",
            sure=bool(moves and gives_control),
        )
        return


def _accepts_this(text: str, clause: Clause) -> bool:
    """"They have accepted the invitation" says nothing about accepting ownership."""
    after = re.search(rf"\b(?:{AGREES})\s+(?=(?:the|an?|their|his|her|its|this|that|any|all|each)\s)", text, re.I)
    before = re.search(rf"\b(?P<thing>(?:the|an?|their|this|that|any|each)\s+(?:[\w-]+\s+){{1,3}}?)(?:is|are|was|were|has been|have been|gets?)\s+(?:{AGREES})", text, re.I)
    phrase = noun_phrase(text[after.end() :] if after else before.group("thing")) if after or before else None
    if not phrase or phrase.person or phrase.head in {"transfer", "request", "change", "offer", "handover", "ownership", "control", "role", "right", "responsibility", "nomination"}:
        return True
    written = {singular(word) for word in re.findall(r"[a-z]+", clause.text.lower())}
    return phrase.head in written or phrase.head in {"invite", "invitation"} and clause.object.head not in {"ownership", "control"} and clause.verb != "transfer"


DELETES = r"\b(?:delet\w+|remov(?:e[sd]?|al|ing)|eras\w+|destroy\w*)\b"


CONFIRMATION = r"\bconfirmation (?:email|link|message)\b|\bconfirm email\b|\bemail before\b|\breceives? (?:a )?confirmation\b"
APPROVES = r"\b(?:must|needs? to|required to|has to|have to)\s+(?:click|approve|confirm|verify)|\b(?:click|approve|confirm|verify|clicks|approves|confirms|verifies)\s+(?:the )?(?:link|email|deletion)\b"


def _destructive(spec: Spec) -> Iterator[Finding]:
    for position, statement in enumerate(spec.statements):
        if not re.search(CONFIRMATION, statement.text, re.I) or not _confirms_deletion(spec, position):
            continue
        # The approval belongs to this deletion when it says so, or when it comes with or after the confirmation.
        if any(re.search(DELETES, item.text, re.I) or item.index >= statement.index for item in spec.matching(APPROVES)):
            continue
        yield Finding(
            "destructive", IssueType.consent_gap, Severity.critical, "Destructive confirmation consent is ambiguous", (statement.index,),
            "A confirmation is sent, but the spec does not say whether the deletion waits for the person to approve it.",
            "Say whether deletion waits for an explicit click, how long the confirmation is valid, and what happens if it is ignored.",
            "Must the person click or approve before anything is deleted?",
        )
        return


def _confirms_deletion(spec: Spec, position: int) -> bool:
    """A confirmation is about a deletion when it says so, or follows one and names no other person or event."""
    statement = spec.statements[position]
    if re.search(DELETES, statement.text, re.I):
        return True
    before = spec.statements[position - 1] if position else None
    if before is None or not re.search(DELETES, before.text, re.I):
        return False
    if re.search(r"\b(?:an?|the|their)\s+[\w-]+\s+confirmation\b|\b(?:after|when|once|if|for|of)\s+(?!(?:it|that|this|they|them|the deletion|the request)\b)", statement.text, re.I):
        return False
    known = {actor.head for clause in spec.in_statement(before) for actor in clause.actors} | {phrase.head for clause in spec.in_statement(before) if (phrase := clause.object)}
    people = {actor.head for clause in spec.in_statement(statement) for actor in clause.actors if spec.is_person(actor)}
    return people <= known | BROAD_PEOPLE | {"we", "they"}


HOLDS_DATA = {"account", "profile", "workspace", "organization", "organisation", "tenant"}
ASKS_FIRST = rf"{APPROVES}|\b(?:confirm\w*|are you sure|warn\w*|re-?enter\w*|re-?type\w*|types? (?:the|their|its)|password again)\b"
CAN_UNDO = r"\b(?:restor\w+|undo\w*|undone|recover\w*|reactivat\w*|re-?open\w*|grace period|permanent\w*|for good|irreversib\w+|(?:for|within|after) \d+ (?:hours?|days?|weeks?|months?))\b"
MUST_STAY = r"\b(?:kept|keeps?|retain\w*|remains?|stays?|preserved|anonymi[sz]\w+|law|legal\w*|tax)\b"


def _account_deletion(spec: Spec) -> Iterator[Finding]:
    for clause in spec.grants:
        if clause.negative or not clause.object or canonical(clause.verb) != "delete" or clause.object.head not in HOLDS_DATA:
            continue
        names = names_for(clause, "deletion", "data", "delete", "erase", "remove", "gone")
        settled = {
            gap: any(about(spec, statement, names, pattern) for statement in spec.matching(pattern))
            for gap, pattern in (("confirm", ASKS_FIRST), ("undo", CAN_UNDO), ("kept", r"\b(?:shared|created|invoices?|transferred|pass(?:es)? to|moves? to|reassigned)\b"))
        }
        settled["kept"] = settled["kept"] or spec.says(MUST_STAY)  # "signed leases are kept for 10 years"
        gaps = tuple(gap for gap, known in settled.items() if not known)
        if not gaps:
            return
        thing = clause.object.label
        missing = {"confirm": "whether the person must confirm it first", "undo": "whether it can be undone", "kept": "what happens to shared work and to records the law says to keep"}
        yield Finding(
            "account_deletion", IssueType.lifecycle_gap, Severity.high, f"Deleting {_a(thing)} leaves questions open", (clause.statement,),
            f"Deleting {_a(thing)} removes far more than one record. The spec does not say {_join([missing[gap] for gap in gaps], 'or')}.",
            "Say whether it needs a confirmation, how long it can be undone, and what is kept.",
            f"What happens before, and after, {_a(thing)} is deleted?",
            sure=len(gaps) > 1, gaps=gaps,  # one gap in an otherwise complete answer is worth a look
        )
        return


# States, data, failure

END_STATE = r"\b(?:expir\w+|cancel\w*|accepted|accepts|declines|pending|revok\w+|complet\w+|status|states?|refund\w*|close[sd]?|archived?|returned|withdraw\w*|terminated?|unsubscribe\w*|renew\w*|rescheduled?|released?|lapses?)\b"
TRACKED = {"order", "booking", "reservation", "appointment", "subscription", "membership", "invoice", "payment", "rental"}


def _lifecycle(spec: Spec) -> Iterator[Finding]:
    ended: list[bool] = []
    open_ended: list[tuple[Clause, str, bool, bool]] = []
    for clause in spec.grants:
        if clause.negative or not clause.object:
            continue
        head = clause.object.head
        invite = clause.verb == "invite" or clause.verb in {"send", "create", "issue"} and head in {"invite", "invitation"}
        makes = clause.verb in {"order", "book", "reserve", "subscribe", "rent", "hire"} or clause.verb in {"place", "create", "submit", "make", "open", "start", "request"} and head in TRACKED
        maybe = clause.verb == "schedule" or clause.verb in {"submit", "create", "file"} and head in {"application", "request", "claim", "ticket"}
        if not (invite or makes or maybe):
            continue
        what = "invitation" if invite else {"order": "order", "book": "booking", "reserve": "reservation", "subscribe": "subscription", "rent": "rental", "hire": "booking"}.get(clause.verb, clause.object.label)
        answer = spec.answers(names_for(clause, *what.split()), END_STATE)
        if answer:
            ended.append(True)
        else:
            open_ended.append((clause, what, invite, bool(invite or makes) and answer is False))
    # When the spec covers how one thing ends, a second one without an end is only worth a look.
    for clause, what, invite, sure in sorted(open_ended, key=lambda item: not item[3])[:1]:
        yield Finding(
            "lifecycle", IssueType.lifecycle_gap, Severity.high,
            "Invitation lifecycle is incomplete" if invite else "Lifecycle states are incomplete", (clause.statement,),
            f"The spec creates {_a(what)} but never says how it ends: cancelled, expired or completed.",
            f"List the states {_a(what)} can be in, who can change them, and which ones are final.",
            f"How can {_a(what)} be cancelled, expire or complete?",
            sure=sure and not ended,
        )


CONSTRAINT = (
    r"\b(?:unique|duplicates?|required|mandatory|optional|limit(?:s|ed)?|maximum|max|minimum|min|at most|at least|up to \d+|no more than|fewer than|less than|greater than|"
    r"between \d+|validat\w+|invalid|must (?:be (?:an?|between|in|before|after|numeric|valid|unique|shorter|longer|under|over|\d)\b|contain|have|include|match)|\d+ ?(?:characters?|words?|digits?|mb|kb|gb)|formats?|whole numbers?|numeric|empty)\b"
)
INPUT_VERBS = {"create", "submit", "upload", "write", "add", "register", "enter", "import"}
MAYBE_INPUT_VERBS = {"edit", "update", "change", "post", "send", "fill in", "record"}
NOT_INPUT = {"link", "code", "copy", "backup", "session", "token", "password", "invite", "invitation", "export", "report", "email", "reminder email", "account"}


def _data_constraints(spec: Spec) -> Iterator[Finding]:
    inputs = [clause for clause in spec.grants if clause.object and not clause.negative and clause.verb in INPUT_VERBS | MAYBE_INPUT_VERBS]
    answers = [spec.answers(names_for(clause), CONSTRAINT, FIELDS) for clause in inputs]
    if True in answers or spec.says(CONSTRAINT) and not inputs:
        return
    doubtful = None in answers  # a limit is stated, and it may or may not be about this
    maybe: Finding | None = None
    for clause in spec.grants:
        if clause.negative or not clause.object or clause.object.person or clause.object.head in NOT_INPUT or OWN_ITEM.search(clause.tail) and clause.verb == "add":
            continue
        sure = clause.verb in INPUT_VERBS and any(actor.person for actor in clause.actors)
        if not sure and (clause.verb not in MAYBE_INPUT_VERBS or maybe):
            continue
        thing = clause.object.label
        finding = Finding(
            "data_constraints", IssueType.data_constraint_gap, Severity.medium, "Data constraints are missing", (clause.statement,),
            f"People can {clause.verb} {_the(clause.object)}, but the spec sets no limits on what counts as valid.",
            f"Say which parts of {_a(thing)} are required, how large it can be, and whether duplicates are allowed.",
            f"What makes {_a(thing)} invalid, a duplicate or too large?",
            sure=sure and not doubtful,
        )
        if sure:
            yield finding
            return
        maybe = finding
    if maybe:
        yield maybe


FAILURE = (
    HTTP_ERROR + r"|\b(?:errors?|fail(?:s|ed|ure|ures|ing)?|fallback|retr(?:y|ies|ied)|tim(?:e|es|ed) out|timeouts?|offline|reject(?:s|ed)|refused?|declined|denied|invalid|unavailable|bounces?|"
    r"could not|unable to|not found|already (?:taken|exists?|used|registered)|no (?:signal|connection)|(?:connection|network|server|service|app|system) (?:drops?|crashes|breaks|(?:is|goes) (?:down|lost|out))|crash(?:es|ed)?|(?:is|are|gets?) disconnected|roll(?:s|ed)? (?:\w+ ){0,2}back|out of stock|empty state|(?:can ?not|can't) be (?:saved|sent|reached|delivered|completed|processed|loaded)|"
    + "|".join(SLANG_STATES)
    + r")\b"
)
TOGGLES = {"turn on", "turn off", "mute", "unmute", "pause", "resume", "rewind"}
HARMLESS = READ_ONLY | {"choose", "select", "click", "pick", "tap", "log", "sign", "follow", "unfollow", "like"}
DELIVERY = re.compile(r"\b(?:gets?|receives?|sends?|sent|emails?|emailed|texts?)\b.*\b(?:emails?|links?|sms|text|messages?|notifications?)\b", re.I)


GOES_WRONG = re.compile(
    r"\b(?:not|no|none|nobody|nothing|never|without|cannot|wrong|missing|lost|loses?|full|empty|taken|gone|closed|sold|late|broken|blocked|unknown|expired|"
    r"duplicate|too \w+|(?:larger|longer|more|less|fewer) than|over the|above the|below the|runs? out|stops?|dies|jams?|breaks?)\b|n't\b",
    re.I,
)
SAYS_SO = re.compile(r"\b(?:sees?|shows?|displays?|gets?|receives?|told|shown|says?)\b.*(?:\b(?:message|warning|notice|reason|alert)\b|[\"“])", re.I)
HOLDS = re.compile(r"\b(?:stays?|remains?|keeps?|kept|continues?|stops?|pauses?|disabled|waits?|refused|skipped|instead|offers?|try again|another|(?:sent|saved|done) later)\b", re.I)
# These words say something broke, so any outcome counts as an answer.
BROKE = re.compile(r"\b(?:wrong|missing|lost|broken|breaks?(?: down)?|jams?|jammed|falls?|crash\w*|dies|blocked|damaged|flooded|unplugged|disconnected|sold out|out of (?:stock|paper|order|range)|runs? out|no (?:signal|connection|internet|network|power))\b", re.I)
# "If another passenger takes the seat first", "when two editors change the same line"
COLLIDES = re.compile(r"\b(?:overlaps?|clash(?:es)?|collides?)\b|\b(?:another|some(?:one|body) else|two|both|other)\b.*\b(?:first|same|already|before|while|at once|at the same time)\b|\b(?:another|some(?:one|body) else)\b.*\b(?:takes?|books?|buys?|changes?|edits?|reserves?|claims?)\b", re.I)
# The product is not running normally: "when the app is closed", "while the phone is locked"
UNAVAILABLE = re.compile(r"\b(?:closed|expired|unknown|taken|gone|full|empty)\b|\bno (?:\w+ ){1,3}(?:is|are) (?:free|available|left|found|open|online)\b", re.I)
NOT_RUNNING = re.compile(r"\b(?:app|phone|device|tablet|laptop|computer|browser|page|tab|screen|machine|server|system|sensor|power|battery)\b.*\b(?:closed|locked|off|restart(?:s|ed)?|killed|asleep|in the background|dies|dead|empty|without)\b", re.I)
WHEN_IT_HAPPENS = re.compile(r"^(?:even )?(?:if|when|whenever|while)\s+(?P<event>.+)$", re.I)


def _handles_trouble(spec: Spec) -> list[Statement]:
    """"If the printer runs out of paper, the job stays in the queue" - no failure word, but a failure all the same."""
    found = []
    for clause in spec.clauses:
        for part in clause.condition.split("; "):
            match = WHEN_IT_HAPPENS.match(part)
            if not match:
                continue
            event, copes = match.group("event"), bool(SAYS_SO.search(clause.text) or HOLDS.search(clause.text))
            subject = event_subject(event)
            if (
                BROKE.search(event) or part.lower().startswith("if ") and UNAVAILABLE.search(event) or COLLIDES.search(event) or NOT_RUNNING.search(event) and (copes or re.search(r"\b(?:shows?|shown|sends?|sent)\b", clause.text, re.I))
                or part.lower().startswith("if ") and copes and (GOES_WRONG.search(event) or subject and subject.label and not spec.is_person(subject))
            ):
                found.append(spec.by_index[clause.statement])
    return found


NOT_DONE = r"\bif\b[^.,;]*(?:\b(?:is|are|was|were|has|have)(?: not|n't)(?: been)? \w+ed\b|\bcannot\b|\bcan't\b)"
# Trouble with these is trouble with whatever people were doing at the time.
ANY_ACTION = set(
    """request action change error message page connection network internet signal phone device operation something anything step data screen browser battery power light save attempt problem result
    payment card bank email sms text notification reason list item product stock photo file place time one""".split()
)


def _failure(spec: Spec) -> Iterator[Finding]:
    # "If the alert is not acknowledged within 5 minutes, ..." also describes an unhappy path.
    changing = [clause for clause in spec.actions if not clause.negative and clause.verb not in TOGGLES and clause.verb.split()[0] not in HARMLESS]
    if not changing:
        return
    covered = [*spec.matching(FAILURE), *spec.matching(NOT_DONE), *_handles_trouble(spec)]
    names = {name for clause in changing if not WHEN_IT_HAPPENS.match(clause.condition) for name in names_for(clause)}
    answer = spec.answers(names, f"{FAILURE}|{NOT_DONE}", ANY_ACTION, covered)
    if answer or covered and not names:
        return
    # "If a gift card is declined" may be a step of placing an order. Only sign-in trouble clearly is not.
    elsewhere = [statement for statement in covered if not SIGNING_IN.search(statement.text)]
    known = [clause for clause in changing if clause.verb.split()[0] in VERBS]
    clause = (known or changing)[0]
    delivered = next((statement.index for statement in spec.statements if DELIVERY.search(statement.text)), None)
    where = clause.statement if delivered is None else delivered
    clause = next((item for item in known or changing if item.statement == where), None)
    if clause is None:
        question = "What happens if the message is never delivered?"
    elif clause.object:
        question = f"What happens if {_cannot(clause)}?"
    else:
        question = "What happens if this fails?"
    yield Finding(
        "failure", IssueType.failure_mode_gap, Severity.medium, "Failure behavior is not specified", (where,),
        "Only the successful path is described. Nothing says what happens when it does not work.",
        "Say what people see when the action fails, whether it is retried, and what state is left behind.",
        question,
        sure=bool(known) and not elsewhere,
    )


def _cannot(clause: Clause) -> str:
    """"the reset link can't be sent", or "someone can't pay for the permit"."""
    links = OBJECT_AFTER_PREPOSITION.get(clause.verb, ())
    written = re.search(rf"\b{re.escape(clause.verb.split()[0])}\w*(?: \w+)? (?P<link>{'|'.join(sorted(links))})\b", clause.text, re.I) if links and not clause.passive else None
    if written:
        return f"someone can't {clause.verb} {written.group('link').lower()} the {clause.object.label}"
    return f"the {clause.object.label} can't be {_done(clause.verb)}"


CONTROLS = (
    r"\b(?:audit\w*|logged(?! (?:in|out|on))|recorded|history|(?:activity|security|access|event) log|written to the log|rate[- ]limit\w*|throttl\w*|captcha|"
    r"(?:at most|up to|limited to|no more than|only) [^.]{0,40}per (?:minute|hour|day))\b"
)


# Not a log and not a rate limit, but it does stop misuse.
GUARDED = (
    r"\b(?:signed (?:with|by|using)|signatures?|secret|encrypt\w*|two[- ]factor|2fa|mfa|one[- ]time code|(?:password|pin) again|re-?enter\w*|code (?:from|sent to)|"
    r"(?:second|another|different) (?:manager|admin|person|approver|owner)|(?:manager|admin|owner)s? (?:must|has to|have to|needs? to) (?:approve|confirm))\b"
)


def _only_sign_in(spec: Spec, statement: Statement) -> bool:
    rest = stems(SIGNING_IN.sub(" ", statement.text))
    return bool(SIGNING_IN.search(statement.text)) and not any(rest & names_for(clause) for clause in spec.grants)


def _personal_history(spec: Spec, statement: Statement) -> bool:
    """"Shoppers can view their order history" is a page, not an audit log."""
    clauses = [clause for clause in spec.in_statement(statement) if clause.object and clause.object.head == "history" and clause.object.owned and clause.verb in READ_ONLY]
    return bool(clauses) and not re.search(CONTROLS, re.sub(r"\bhistory\b", " ", statement.text, flags=re.I), re.I)


def _security(spec: Spec) -> Iterator[Finding]:
    # "Failed sign-ins are logged" says nothing about who exported the salaries.
    controls = [statement for statement in spec.matching(f"{CONTROLS}|{GUARDED}") if not _personal_history(spec, statement) and not _only_sign_in(spec, statement)]
    if controls:
        return
    for clause in spec.grants:
        if clause.negative or not clause.object or _is_own(spec, clause) or clause.force == "imperative":
            continue
        if clause.actors and all(actor.head in SYSTEM_NOUNS for actor in clause.actors):
            continue
        action = canonical(clause.verb)
        public = action == "share" and re.search(r"\bpublic\b", clause.tail, re.I)
        if action not in SURE_SENSITIVE - {"invite"} and not public:
            continue
        if clause.exclusive and any(item.object and item.object.head == clause.object.head and item.object.limit for item in spec.clauses):
            return
        yield Finding(
            "security", IssueType.permission_gap, Severity.medium, "Security and abuse controls are unstated", (clause.statement,),
            f"Letting people {clause.verb} {_the(clause.object)} is sensitive, but nothing says it is logged or limited.",
            "Say what is written to an audit log and whether the action is rate limited.",
            f"How would you find out who {_done(clause.verb)} {_the(clause.object)}, or stop someone misusing it?",
        )
        return


def _contradiction(spec: Spec) -> Iterator[Finding]:
    for conflict in find_conflicts(spec.clauses):
        yield Finding(
            "contradiction", IssueType.contradiction, Severity.critical, "Two rules contradict each other",
            tuple(dict.fromkeys((conflict.first.statement, conflict.second.statement))),
            conflict.reason if conflict.sure else f"{conflict.reason} They may be meant for different cases.",
            "Keep one rule, or say when each one applies.",
            "Which of these two rules is right, or when does each one apply?",
            sure=conflict.sure,
        )


# Known trouble spots


def _shared_content(spec: Spec) -> Iterator[Finding]:
    people = r"(?:user|account|member|profile)s?"
    ends = r"(?=\s*(?:[.,;:)]|$|(?:and|or|but|from|in|at|on|after|before|then|with|for|when|if|who|by|permanently|forever|is|are|immediately|within)\b))"
    deleted = spec.says(
        rf"{DELETES}\s+(?:(?:an?|the|their|his|her|its|your|my|any|all|own|other|another|old|inactive)\s+){{0,3}}(?:\w+\s)?{people}\b{ends}"
        rf"|\b{people}\b\s+(?:(?:can|will|must|may|has|have)\s+)?(?:is|are|was|were|gets?|been|being|be)\s+(?:permanently |later )?{DELETES}|\b{people} (?:deletion|removal)\b"
    )
    content = r"(?:shared (?:content|files|posts|documents)|comments|messages|posts|content)"
    stays = rf"\b{content}\b.{{0,100}}\b(?:remains?|visible|kept|preserved)\b|\b(?:remains?|kept|preserved)\b.{{0,60}}\b{content}\b"
    if deleted and spec.says(stays) and not spec.says(r"\b(?:owned by|transferred to|attributed to|orphan\w*|system-owned|workspace-owned|edit permission|moderation)\b"):
        yield Finding(
            "shared_content", IssueType.lifecycle_gap, Severity.high, "Shared content ownership after deletion is undefined", (spec.first(stays),),
            "The account can be deleted while its shared content stays, but nobody is named as owning or moderating that content afterwards.",
            "Say who owns the content afterwards, how it is attributed, and who can edit or remove it.",
            "Who owns and can edit shared content after the original person is deleted?",
        )


def _member_removal(spec: Spec) -> Iterator[Finding]:
    removals = [
        clause for clause in spec.grants
        if not clause.negative and clause.verb in {"remove", "revoke", "kick", "boot", "ban"} and clause.object
        and (clause.object.person) and re.search(r"\b(?:workspace|project|team|group|organi[sz]ation|channel)\b", f"{spec.title} {spec.text}", re.I)
    ]
    if not removals:
        return
    where = (removals[0].statement,)
    who = re.sub(r"\bpeople$", "person", removals[0].object.label)
    if not any(_after_removal(spec, removals[0], statement) for statement in spec.matching(r"\b(?:rejoin|re-?invited?|(?:created|owned) content|their (?:files|work|content|projects|tasks|comments|data)|reassigned)\b")):
        yield Finding(
            "member_removal", IssueType.lifecycle_gap, Severity.high, "Member removal lifecycle is undefined", where,
            f"Removing a {who} ends their access, but the spec does not say what happens to their work or whether they can come back.",
            "Say what happens to what they created, whether they are told, and how they can rejoin.",
            f"What happens to the removed {who} and to what they created?",
        )
    protected = r"(?:owners?|admins?|themselves|themself|self|last admin|sole admin)"
    limits = spec.matching(rf"\b{protected}\b[^.]{{0,100}}\b(?:cannot|can't|must not|not allowed|protected|except|unless)\b|\b(?:cannot|can't|must not|not allowed|protected|except|unless)\b[^.]{{0,100}}\b{protected}\b")
    if not any(re.search(rf"{DELETES}|\b(?:kick\w*|revok\w*|ban\w*|boot\w*|leav\w+|demot\w+|themsel\w+|last|sole|protected)\b", statement.text, re.I) for statement in limits):
        yield Finding(
            "protected_members", IssueType.permission_gap, Severity.high, "Protected member removal rules are undefined", where,
            "The spec does not say whether owners, other admins, or the last remaining admin can be removed.",
            "Say whether people can remove themselves, an owner, another admin, or the last admin.",
            "Who cannot be removed?",
        )


def _after_removal(spec: Spec, removal: Clause, statement: Statement) -> bool:
    """"Authors can edit their comments" is about authors, not about what a removed member leaves behind."""
    if re.search(rf"{DELETES}|\b(?:rejoin|re-?invited?|former|leav\w+)\b", statement.text, re.I):
        return True
    known = {actor.head for actor in removal.actors} | {removal.object.head}
    return all(actor.head in known or not spec.is_person(actor) for clause in spec.in_statement(statement) if clause.grants_action for actor in clause.actors)


def _uploader_delete(spec: Spec) -> Iterator[Finding]:
    uploader = r"\b(?:whoever uploaded|(?:only )?the uploader|person who uploaded)\b"
    for clause in spec.clauses:
        if canonical(clause.verb) != "delete" or clause.negative:
            continue
        actors = " ".join(actor.text for actor in clause.actors)
        if not re.search(uploader, actors, re.I) and not any(actor.head == "uploader" for actor in clause.actors):
            continue
        thing = re.escape(clause.object.head) if clause.object else "file"
        by_admin = spec.matching(r"\b(?:admin|owner|moderator)s?\b[^.]{0,80}\b(?:delete|remove)\b")
        covered = any(re.search(rf"\b(?:{thing}s?|files?|uploads?|it|them|{'|'.join(sorted(ANYTHING))})\b", statement.text, re.I) for statement in by_admin)
        if len(clause.actors) > 1 or covered or spec.says(r"\b(?:uploader|member|user)\b[^.]{0,80}\b(?:leaves|deactivated|loses access)\b"):
            return
        yield Finding(
            "uploader_delete", IssueType.permission_gap, Severity.high, "File deletion permissions are underspecified", (clause.statement,),
            "Only the uploader can delete a file, but nothing covers what happens when they leave or an admin needs it gone.",
            "Say whether admins and owners can also delete it, and what happens once the uploader has left.",
            "Who can delete a file after the uploader leaves?",
        )
        return


def _shared_delete(spec: Spec) -> Iterator[Finding]:
    shared = r"\bfiles?\b[^.]{0,120}\bshared?\b|\bshared?\b[^.]{0,120}\bfiles?\b"
    gone = r"\b(?:deleted?|removed?)\b[^.]{0,80}\b(?:permanent(?:ly)?|gone)\b|\b(?:permanent(?:ly)?|gone)\b[^.]{0,80}\b(?:deleted?|removed?)\b"
    policy = r"\b(?:for everyone|for all members|all members lose access|shared links? (?:are )?(?:removed|revoked|invalidated)|references? (?:are )?(?:removed|preserved)|only removes? (?:the )?uploader|ownership transfers?)\b"
    lost = [statement for statement in spec.matching(gone) if _about_files(spec, statement)]
    if spec.says(shared) and lost and not spec.says(policy):
        yield Finding(
            "shared_delete", IssueType.contradiction, Severity.critical, "Shared file deletion semantics conflict",
            tuple(dict.fromkeys((spec.first(shared), lost[0].index))),
            "Files can be shared and also deleted for good. The spec does not say what the people they were shared with are left with.",
            "Say whether deleting a shared file removes it for everyone, breaks shared links, or needs a new owner first.",
            "When a shared file is deleted, what happens for everyone it was shared with?",
        )


def _about_files(spec: Spec, statement: Statement) -> bool:
    if re.search(r"\b(?:files?|uploads?|attachments?|it|they|them|this)\b", statement.text, re.I):
        return True
    things = [phrase for clause in spec.in_statement(statement) for phrase in (clause.subject, clause.object) if phrase and phrase.head and not spec.is_person(phrase)]
    return not things


# Accounts and links

LINK = r"\b(?:links?|tokens?)\b"
EXPIRY = r"\b(?:expir\w+|valid for)\b[^.]{0,50}\b\d+\s*(?:minutes?|hours?|days?|m|h|d)\b"


def _reset(spec: Spec) -> Iterator[Finding]:
    links = spec.links
    if not links.resets:
        return
    once = links.says("reset", r"\b(?:one[- ]time|single[- ]use|(?:used|works?|valid) (?:only )?once|only once|once (?:it|they) (?:has|have|is|are) (?:been )?used|can(?:not|'t) be reused|invalidated? after use)\b")
    replaced = links.says("reset", r"\b(?:new|latest|another|newer)\s+(?:reset )?(?:link|token|request)\b[^.]{0,80}\b(?:invalidates?|revokes?|replaces?|cancels?)\b|\b(?:invalidates?|revokes?|replaces?|cancels?)\b[^.]{0,80}\b(?:previous|older|old|earlier)\s+(?:reset )?(?:links?|tokens?|requests?)\b")
    expires = links.says("reset", EXPIRY)
    where = links.where("reset", LINK)
    if where is not None and not (expires and once and replaced):
        yield Finding(
            "reset_link", IssueType.lifecycle_gap, Severity.high, "Reset link lifecycle is incomplete", (where,),
            "A reset link gives access to an account. The spec does not fully say when it expires, whether it works once, and whether a new one replaces it.",
            "Give the exact expiry time, say whether the link works once, and whether a new request cancels older links.",
            "When does a reset link stop working?",
            gaps=tuple(gap for gap, known in (("expiry", expires), ("once", once), ("replaced", replaced)) if not known),
        )
    neutral = spec.says(r"\b(?:same (?:response|message)|generic (?:response|message)|neutral (?:response|message)|whether or not|known and unknown|unknown (?:email|address)|(?:do(?:es)?|must) not (?:reveal|say)|without revealing|enumeration)\b")
    throttled = links.says("reset", r"\b(?:rate[- ]limit\w*|throttl\w*|cooldown|captcha|(?:requests?|emails?|times|attempts) (?:per|an|every|within an?) (?:minute|hour|day))\b")
    asked = links.where("reset", r"\brequest\w*\b[^.]{0,40}\breset\b|\breset link\b|\bemail\b|\bforg[eo]t\w*\b")
    if not (neutral and throttled):
        yield Finding(
            "reset_identity", IssueType.permission_gap, Severity.high, "Password reset identity disclosure is undefined",
            (asked if asked is not None else links.about("reset")[0].statement,),
            "A reset form can reveal which email addresses have accounts unless the reply is the same for all of them.",
            "Show the same reply for known and unknown emails, and limit repeated requests.",
            "What does someone see when the email has no account?",
            gaps=tuple(gap for gap, known in (("neutral", neutral), ("throttled", throttled)) if not known),
        )


def _password_reuse(spec: Spec) -> Iterator[Finding]:
    rule = r"\b(?:can't|cannot|must not|not allowed to|should not|shouldn't)\b[^.]{0,40}\breuse\b[^.]{0,80}\bpasswords?\b|\bold password\b"
    known = spec.matching(r"\b(?:current password|existing password|same password|(?:last|previous|prior) (?:\d+|two|three|five|ten) passwords?|password history)\b")
    # "They type their current password to change their email" is about something else.
    if spec.says(rule) and not any(re.search(r"\b(?:last|previous|prior|history|reuse|again|cannot|can't|must not|not allowed|differ\w*|block\w*)\b", item.text, re.I) for item in known):
        yield Finding(
            "password_reuse", IssueType.data_constraint_gap, Severity.medium, "Password reuse rule is underspecified", (spec.first(rule),),
            "'Old password' could mean the current one, the last few, or every password ever used.",
            "Say how many previous passwords are blocked.",
            "Which previous passwords are blocked?",
        )


def _auto_login(spec: Spec) -> Iterator[Finding]:
    rule = r"\b(?:logged in automatically|automatically logged in|auto[- ]?login|logs? (?:them|the user) in)\b"
    where = spec.links.where("reset", rule)  # signing in after joining has no other sessions to worry about
    if where is not None and not spec.says(r"\b(?:sessions?|mfa|2fa|two[- ]factor|multi-factor|re-?auth\w*|device|log(?:ged)? out|logout)\b"):
        yield Finding(
            "auto_login", IssueType.permission_gap, Severity.high, "Post-reset session behavior is undefined", (where,),
            "Signing someone in automatically changes who has access, but the spec does not cover their other sessions or two-factor checks.",
            "Say whether other sessions are signed out and whether two-factor authentication still applies.",
            "What happens to the person's other sessions?",
        )


def _public_link(spec: Spec) -> Iterator[Finding]:
    where = spec.links.where("public", LINK)
    if where is not None and not spec.links.says("public", r"\b(?:expir\w+|valid for|revok\w+|disabled?|invalidated?|rotated?|regenerated?)\b"):
        yield Finding(
            "public_link", IssueType.lifecycle_gap, Severity.high, "Public link lifecycle is incomplete", (where,),
            "A public link gives access without an account, but the spec does not say when it stops working or who can turn it off.",
            "Say when the link expires, who can revoke it, and what someone with an old link sees.",
            "When does a public link stop working, and who can turn it off?",
        )


def _no_hard_rules(spec: Spec) -> Iterator[Finding]:
    if not any(HARD_RULE.search(statement.text) for statement in spec.statements):
        yield Finding(
            "no_hard_rules", IssueType.ambiguity, Severity.medium, "No hard requirements detected", (spec.statements[0].index,),
            "The spec describes intent, but nothing in it is stated as mandatory.",
            "Add rules that use must, cannot or only.",
            "Which behaviour is mandatory, and which is optional?",
        )


HARD_RULE = re.compile(r"\b(?:must|cannot|can't|only|never|required|requires|allowed|not allowed|shall)\b", re.I)
CHECKS = (
    _primary_object, _actor, _vague, _undefined_term, _pronoun, _permission, _consent, _destructive, _account_deletion, _lifecycle, _shared_content, _member_removal,
    _uploader_delete, _shared_delete, _reset, _password_reuse, _auto_login, _public_link, _data_constraints, _failure, _security, _contradiction,
)


# Wording


def _sentence(text: str) -> str:
    return text if re.search(r"[.!?]$", text) else f"{text}."


def _the(phrase: NounPhrase) -> str:
    return f"their {phrase.label}" if phrase.owned else f"the {phrase.label}"


def _a(noun: str) -> str:
    return f"{'an' if noun[:1].lower() in 'aeiou' and not noun.lower().startswith(('use', 'uni', 'one')) else 'a'} {noun}"


def _join(items: list[str], word: str = "and") -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} {word} {items[-1]}"


def _done(verb: str) -> str:
    return participle(verb)
