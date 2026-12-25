"""Turn parsed clauses into acceptance tests, and link every requirement to the tests that cover it."""

from __future__ import annotations

from dataclasses import dataclass, field
import re

from .clauses import OBJECT_AFTER_PREPOSITION, Clause, NounPhrase, event_subject, join_words, parse
from .contradictions import canonical
from .models import AcceptanceTest, TraceItem
from .rules import Finding, Spec
from .statements import Statement
from .text_utils import compact_quote, stable_id
from .words import READ_ONLY, SYSTEM_NOUNS, participle, present

MAX_TESTS = 60
PLURAL_ACTIONS = {"filter", "sort", "search", "list", "browse", "compare", "group", "export"}
COUNT_LIMIT = re.compile(r"\b(?:up to|at most|no more than|a maximum of|only)\s+(\d+)\s+((?:[\w-]+\s?){1,3}?)(?=\s+(?:per|for|in|on|with|and)\b|$|,)(\s+per \w+)?", re.I)
TIME_WINDOW = re.compile(r"\b(?:within|for|until|up to)\b.*\b(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\b.*", re.I)


@dataclass
class TestPlan:
    tests: list[AcceptanceTest] = field(default_factory=list)
    by_statement: dict[int, list[str]] = field(default_factory=dict)

    def add(self, statements: list[int], name: str, given: str, when: str, then: str, covers: list[str] | None = None) -> None:
        given, when, then = (_tidy(text) for text in (given, when, then))
        test_id = stable_id("test", name, given, when, then)
        existing = next((test for test in self.tests if test.id == test_id), None)
        if existing:
            existing.covers_issue_ids = list(dict.fromkeys([*existing.covers_issue_ids, *(covers or [])]))
        elif len(self.tests) >= MAX_TESTS:
            return
        else:
            name = self._unique(_capital(_tidy(name)))
            self.tests.append(AcceptanceTest(id=test_id, name=name, given=given, when=when, then=then, covers_issue_ids=covers or []))
        for statement in statements:
            linked = self.by_statement.setdefault(statement, [])
            if test_id not in linked:
                linked.append(test_id)

    def _unique(self, name: str) -> str:
        used = {test.name for test in self.tests}
        number = 2
        unique = name
        while unique in used:
            unique, number = f"{name} ({number})", number + 1
        return unique


def plan_tests(spec: Spec, primary: Clause | None, findings: list[tuple[Finding, str]]) -> TestPlan:
    plan = TestPlan()
    _scenarios(spec, plan)
    exclusive = None
    for statement in spec.statements:
        if statement.kind != "text" or statement.background:
            continue
        clauses = [clause for clause in spec.clauses if clause.statement == statement.index]
        vague = any(finding.rule == "vague" and statement.index in finding.statements for finding, _ in findings)
        _statement_tests(statement, clauses, primary, exclusive, plan, vague)
        exclusive = next((clause for clause in clauses if clause.exclusive and clause.object), exclusive)
    for statement in decided(spec):
        _quoted_test(statement, plan)
    for finding, issue_id in findings:
        _gap_test(finding, issue_id, spec, primary, plan)
    return plan


def trace(spec: Spec, plan: TestPlan, findings: list[Finding], source: list[Statement] | None = None) -> list[TraceItem]:
    questions: dict[int, list[str]] = {}
    for finding in findings:
        for statement in finding.statements:
            questions.setdefault(statement, []).append(finding.question)
    rows = _requirement_rows(spec.statements)
    extra = [(statement, plan.by_statement.get(statement.index, []), []) for statement in decided(spec)]
    if source is None:
        links = {statement.index: (plan.by_statement.get(statement.index, []), questions.get(statement.index, [])) for statement in rows}
    else:
        rows = _requirement_rows([statement for statement in source if statement.in_scope])
        links = _match_source(rows, spec, plan, questions)
    return [
        TraceItem(requirement=f"R{number}: {compact_quote(statement.quote)}", tests=tests, open_questions=open_questions[:3])
        for number, (statement, tests, open_questions) in enumerate([*((row, *links[row.index]) for row in rows), *extra], start=1)
    ]


def decided(spec: Spec) -> list[Statement]:
    """Answers such as "Link expiry: 30 minutes" that are not sentences of their own."""
    read = {statement.index for statement in spec.statements}
    return [statement for statement in spec.decisions if statement.settled and statement.index not in read]


def _requirement_rows(statements: list[Statement]) -> list[Statement]:
    outcomes = {statement.scenario for statement in statements if statement.kind == "then"}
    return [
        statement for statement in statements
        if statement.text and statement.kind != "decision" and not statement.background and (statement.kind in {"text", "then"} or statement.kind == "when" and statement.scenario not in outcomes)
    ]


def _match_source(rows: list[Statement], spec: Spec, plan: TestPlan, questions: dict[int, list[str]]) -> dict[int, tuple[list[str], list[str]]]:
    """After a rewrite, find the statement in the new draft that still carries each original requirement."""
    current = {_signature(clause): clause.statement for clause in reversed(spec.clauses) if _signature(clause)}
    same_text = {statement.quote.lower().rstrip("."): statement.index for statement in spec.statements}
    links = {}
    source_clauses = parse(rows)
    for statement in rows:
        match = same_text.get(statement.quote.lower().rstrip("."))
        if match is None:
            match = next((current[key] for clause in source_clauses if clause.statement == statement.index and (key := _signature(clause)) in current), None)
        links[statement.index] = ([], []) if match is None else (plan.by_statement.get(match, []), questions.get(match, []))
    return links


def _signature(clause: Clause) -> tuple[str, str, bool] | None:
    return (canonical(clause.verb), clause.object.head, clause.negative) if clause.is_action and clause.object else None


# Tests for what the spec says


def _scenarios(spec: Spec, plan: TestPlan) -> None:
    groups: dict[int, list[Statement]] = {}
    for statement in spec.statements:
        if statement.kind != "text" and statement.scenario is not None:
            groups.setdefault(statement.scenario, []).append(statement)
    for steps in groups.values():
        parts = {kind: " and ".join(step.text.rstrip(".") for step in steps if step.kind == kind) for kind in ("given", "when", "then")}
        if not parts["then"]:
            continue
        name = steps[0].section if steps[0].section and not steps[0].section.lower().startswith("feature") else parts["then"]
        plan.add([step.index for step in steps], name, parts["given"] or "the feature is available", parts["when"] or "nothing else happens", parts["then"])


def _statement_tests(statement: Statement, clauses: list[Clause], primary: Clause | None, earlier: Clause | None, plan: TestPlan, vague: bool) -> None:
    where = [statement.index]
    outcomes = [clause for clause in clauses if _trigger(clause.condition) and not (clause.grants_action and clause.force == "permission")]
    if outcomes:
        outcome = _joined_outcomes(outcomes)
        person = _person(outcomes) or _person([primary])
        plan.add(where, outcome, _a(_who(person)) if person else _trigger_subject(outcomes[0]), _trigger(outcomes[0].condition), outcome)
    for clause in clauses:
        if clause in outcomes:
            continue
        subject = clause.subject or (clause.actors[0] if clause.actors else None)
        if clause.exclusive and clause.object:
            earlier = clause
        if re.search(r"\d ?% of\b", clause.text):  # a target such as "30% of users ..." is not one person's action
            _quoted_test(statement, plan)
        elif clause.is_action and clause.negative:
            _denied_test(statement, clause, plan)
        elif clause.is_action and clause.actors and not clause.actors[0].person and clause.force != "permission" and clause.actors[0].label:
            if not vague:
                _system_test(clause, plan, where)
        elif clause.is_action and (clause.force != "fact" or subject and not clause.passive and subject.person):
            _action_tests(statement, clause, plan)
        elif vague:
            continue
        elif turned_away := TURNED_AWAY.match(clause.text):
            many = turned_away.group("be").lower() == "are" or bool(subject and subject.plural)
            plan.add(where, _outcome(clause), turned_away.group("what"), f"{'they are' if many else 'it is'} submitted", f"{'they' if many else 'it'} {turned_away.group('be')} {turned_away.group('rest')}")
        elif subject and earlier and not clause.is_action and (subject.quantifier == "other" or subject.person and not clause.actor_note and REFUSAL.search(clause.text)):
            outsider = f"someone who is not {_allowed(earlier)}" if subject.quantifier or subject.label.endswith(" else") else _a(_who(subject))
            plan.add(where, _outcome(clause), outsider, f"they try to {_full(earlier)}", _outcome(clause))
        elif _limits_input(clause):
            _constraint_test(clause, primary, plan, where)
        elif clause.text:
            _fact_test(clause, primary, plan, where)


TURNED_AWAY = re.compile(r"^(?!(?:it|they|this|these|those)\b|\w+ing (?:an?|the)\b)(?P<what>\S.*?) (?P<be>(?:is|are|will be|must be|shall be)) (?P<rest>(?:automatically )?(?:rejected|refused|declined|blocked|ignored|denied|skipped)\b.*)$", re.I)
REFUSAL = re.compile(r"\b(?:40[13]|errors?|denied|refused|not allowed)\b", re.I)
NO_PASSIVE = {"try", "have", "get", "need", "want", "work", "go", "stay", "become", "leave", "let", "agree", "wait", "help"}
VAGUE_THINGS = {"way", "time", "place", "one", "thing"}


def _joined_outcomes(clauses: list[Clause]) -> str:
    """"the app keeps the plan and shows a notice", without repeating "the app"."""
    parts: list[str] = []
    before = ""
    for clause in clauses:
        text = _outcome(clause)
        subject = clause.subject.text if clause.subject and not clause.passive else ""
        repeated = subject and subject.lower() == before.lower() and text.lower().startswith(f"{subject.lower()} ")
        parts.append(text[len(subject) + 1 :] if repeated else text)
        before = subject
    return " and ".join(parts)


def _quoted_test(statement: Statement, plan: TestPlan) -> None:
    plan.add([statement.index], statement.quote, "the finished feature", "someone checks it against the spec", _holds(statement))


def _holds(statement: Statement) -> str:
    return f"this is true: \"{compact_quote(statement.quote).rstrip('.')}\""


def _trigger_subject(clause: Clause) -> str:
    phrase = event_subject(_trigger(clause.condition))
    label = phrase.label if phrase and phrase.label else _subject_label(clause)
    return _a(label) if label else "the starting point described in the spec"


def _action_tests(statement: Statement, clause: Clause, plan: TestPlan) -> None:
    where = [statement.index]
    actor = clause.actors[0] if clause.actors else None
    who = _who(actor) if actor else ""
    given, happens = _setting(statement, clause, who)
    phrase = clause.object
    verb = clause.verb.split()[0]
    if phrase and phrase.head not in VAGUE_THINGS and verb not in NO_PASSIVE and not _link(clause):
        many = _many(phrase)
        done = "shown" if verb in {"see", "view", "read", "browse"} else participle(clause.verb)
        then = f"{_thing(clause, many=many)} {'are' if many else 'is'} {done}"
        if verb in {"filter", "sort", "switch", "group"} or clause.force != "permission" and TIME_WINDOW.search(clause.tail):
            then = f"{then} {clause.tail}"
    else:
        then = _holds(statement)
    modal = {"permission": "can", "obligation": "must"}.get(clause.force, "")
    limited = f"{phrase.limit:,} {phrase.bare}" if phrase and phrase.limit else ""
    done = f"{clause.verb if modal else present(clause.verb)} {limited}" if limited else _short(clause, "base" if modal else "present")
    inside, outside = _window(happens)
    if until := re.search(r"(?:^|; )(until (?!then\b).+)$", clause.condition):
        outside = outside or f"{_full(clause)} after the limit \"{until.group(1)}\""
    plan.add(where, f"{who or 'someone allowed'} {modal} {done}", given, _does(who, inside), then)
    if clause.force != "permission" or actor and not actor.person and actor.head in SYSTEM_NOUNS:
        return
    _limit_tests(statement, clause, who, outside, plan)
    if clause.exclusive and clause.actors:
        plan.add(where, f"Others cannot {_short(clause)}", f"someone who is not {_allowed(clause)}", f"they try to {_full(clause)}", _refused(clause))


def _limit_tests(statement: Statement, clause: Clause, who: str, too_late: str, plan: TestPlan) -> None:
    where = [statement.index]
    given = _a(who) if who else "someone allowed to do this"
    tries = "they try to" if _is_they(who) else f"the {who} tries to"
    if clause.object and clause.object.limit:
        limit, unit = clause.object.limit, clause.object.bare
        rest = f" {_tail(clause)}" if clause.tail else ""
        span = rest if re.match(r" (?:per|at|each|every)\b", rest) else ""  # "per day" is part of the limit, "by card" is not
        plan.add(where, f"Limit of {limit:,} {unit}", given, f"{tries} {clause.verb} {limit + 1:,} {unit}{rest}", f"the request is refused because the limit is {limit:,} {unit}{span}")
        return
    full = _full(clause)
    if match := COUNT_LIMIT.search(full):
        limit, unit = int(match.group(1)), f"{match.group(2).strip()}{match.group(3) or ''}"
        if not re.match(r"(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\b", unit):
            over = full[: match.start()] + f"{limit + 1} {unit}" + full[match.end() :]
            plan.add(where, f"Limit of {limit} {unit}", given, f"{tries} {over}", f"the request is refused because the limit is {limit} {unit}")
            return
    if too_late:
        plan.add(where, f"Time limit to {_short(clause)}", given, f"{tries} {too_late}", "the request is refused because the time limit has passed")


AMOUNT = r"(?P<amount>(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten) (?:working |business |calendar )?(?:second|minute|hour|day|week|month|year)s?)"
WINDOWS = [  # what is written, how it reads in time, how it reads too late
    (rf"\b(?:until|up to|up until|no later than) {AMOUNT} before\b", r"more than \g<amount> before", r"less than \g<amount> before"),
    (rf"\bwithin {AMOUNT} (?:of|after|from)\b", None, r"more than \g<amount> after"),
    (rf"\bup to {AMOUNT} (?P<side>after|in advance|ahead)\b", None, r"more than \g<amount> \g<side>"),
    (rf"\b(?:within|for|for up to) {AMOUNT}$", r"within \g<amount>", r"after more than \g<amount>"),
]
LASTS = re.compile(r"^(?:book|reserve|rent|hire|borrow|pause|mute|snooze|hold|extend|schedule|suspend|lock|keep|store|run|record|play|freeze|ban|lend)\b")


def _window(happens: str) -> tuple[str, str]:
    """The same action inside the time limit, and too late. The second is empty when there is no such limit."""
    for pattern, inside, outside in WINDOWS:
        if not re.search(pattern, happens, re.I) or inside and "within" in inside and "for " in happens and LASTS.match(happens):
            continue  # "book a room for 2 hours" is a length, not a deadline
        return re.sub(pattern, inside, happens, flags=re.I) if inside else happens, re.sub(pattern, outside, happens, flags=re.I)
    return happens, ""


def _setting(statement: Statement, clause: Clause, who: str) -> tuple[str, str]:
    """The starting point, and the action with everything that qualifies it."""
    given = f"{_a(who)} {clause.actor_note}".strip() if who else "someone allowed to do this"
    after = []
    for part in clause.condition.split("; ") if clause.condition else []:
        starts = part.lower()[:12]
        trigger = _trigger(part)
        if trigger and statement.text.lower().startswith(starts):
            given = f"{given}, and {trigger}" if re.match(r"(?:they|he|she|it)\b", trigger, re.I) or clause.actor_note else trigger
        elif part.lower().startswith("unless "):
            after.append(f", and the exception \"{part}\" does not apply")
        elif part.lower().startswith("until ") and (clause.negative or event_subject(part[6:]) and not re.search(r"\d", part)):
            after.append(f"before {part[6:]}")
        elif part:
            after.append(part[:1].lower() + part[1:])
    return given, " ".join([_full(clause), *after])


def _does(who: str, happens: str) -> str:
    if _is_they(who):
        return f"they {happens}"
    verb, _, rest = happens.partition(" ")
    return f"the {who} {present(verb)} {rest}".strip()


def _is_they(who: str) -> bool:
    return not who or who in {"anyone", "everyone", "everybody", "anybody"} or who.startswith("whoever")


def _refused(clause: Clause) -> str:
    if not clause.object or _link(clause) or clause.verb.split()[0] in NO_PASSIVE or clause.object.head in VAGUE_THINGS:
        return "the request is refused"
    many = _many(clause.object)
    done = "shown" if clause.verb in {"see", "view", "read", "browse"} else participle(clause.verb)
    return f"the request is refused and {_thing(clause, many=many)} {'are' if many else 'is'} not {done}"


def _denied_test(statement: Statement, clause: Clause, plan: TestPlan) -> None:
    where = [statement.index]
    actor = clause.actors[0] if clause.actors else None
    if not clause.object:
        who = _subject_label(clause) or "person"
        given, happens = _setting(statement, clause, who)
        plan.add(where, clause.text, given, f"the {who} tries to {happens}", f"the request is refused, because {clause.text}")
        return
    if actor and not actor.person and actor.label != "anyone":
        plan.add(where, clause.text, f"{_a(actor.label)} that would {_full(clause)}", f"someone tries to save the {actor.label}", f"it is refused, because {clause.text}")
        return
    who = _who(actor) if actor else ""
    nobody = not who or who == "anyone"
    given, happens = _setting(statement, clause, who)
    if nobody and given in {"anyone", "someone allowed to do this"}:
        given = "anyone, whatever their role"
    # A condition can replace the person as the starting point, so "they" would have nobody to refer to.
    tries = "they try to" if _is_they(who) or given.startswith(_a(who)) else f"the {who} tries to"
    plan.add(where, f"{'nobody can' if nobody else f'{who} cannot'} {_short(clause)}", given, f"{tries} {happens}", _refused(clause))


INPUT_RULE = {"be", "contain", "include", "have", "match", "start", "end", "exceed", "use"}


def _limits_input(clause: Clause) -> bool:
    """"Files must be PDF" limits what people may submit; "a change must reach every server" does not."""
    subject = clause.subject or clause.object
    if not subject or subject.person or subject.pronoun or re.search(r"\bper (?:minute|hour|day|week|month)\b|\d+ (?:second|minute|hour|day|week|month|year)", clause.text, re.I):
        return False
    if clause.verb == "limit":
        return True
    if not (clause.force == "obligation" or clause.state and re.search(r"\d", clause.text)):
        return False
    return clause.verb.split()[0] in INPUT_RULE


def _constraint_test(clause: Clause, primary: Clause | None, plan: TestPlan, where: list[int]) -> None:
    subject = clause.subject or (clause.object if clause.passive else None)
    thing = subject.label if subject and subject.label else "value"
    who = _person([primary])
    writes = who and primary and primary.verb.split()[0] not in READ_ONLY
    when = f"the {_who(who)} tries to {_short(primary)}" if writes else f"someone tries to save the {thing}"
    if re.search(r"\b(?:size|length|limit|number|maximum|minimum|total|amount|count)\b", thing, re.I):
        given = f"a value that breaks the limit \"{clause.text}\""
    else:
        given = f"{_a(thing)} that does not follow \"{clause.text}\""
    plan.add(where, clause.text, given, when, "it is refused and the reason is shown")


def _system_test(clause: Clause, plan: TestPlan, where: list[int]) -> None:
    """What the product does by itself: checked at the moment it should happen."""
    actor = clause.actors[0]
    does = f"the {actor.label} {_full(clause, 'present')} {_split_condition(clause.condition)[1]}".strip()
    name = f"{actor.label} {_short(clause, 'present')}" if clause.object else does
    phrase = clause.object
    if phrase and phrase.label and not phrase.pronoun and clause.verb in {"reject", "refuse", "ignore", "block"}:
        what = f"{phrase.text} {clause.tail}".strip()
        plan.add(where, name, what, "they are submitted" if phrase.plural else "it is submitted", f"the {actor.label} {present(clause.verb)} {'them' if phrase.plural else 'it'}")
    elif phrase and phrase.label and (passed := _time_passed(does)):
        plan.add(where, name, _a(phrase.label), passed, _once_passed(clause, does))
    else:
        scheduled = re.search(r"\b(?:every|daily|nightly|weekly|monthly|hourly|at \d)\b|\bat \d", does)
        plan.add(where, name, f"the {actor.label}", "the scheduled time comes" if scheduled else "it runs", does)


def _fact_test(clause: Clause, primary: Clause | None, plan: TestPlan, where: list[int]) -> None:
    person = _person([primary])
    outcome = _outcome(clause)
    label = _subject_label(clause)
    if label and (passed := _time_passed(outcome)):
        plan.add(where, outcome, _a(label), passed, _once_passed(clause, outcome))
    elif person and primary and primary.object and primary.statement != clause.statement:
        who = _who(person)
        looks = primary.verb.split()[0] in READ_ONLY
        when = _does(who, _full(primary, rest=False)) if looks else f"{'someone' if _is_they(who) else f'the {who}'} has {_full(primary, 'past', rest=False)}"
        plan.add(where, outcome, _a(who), when, outcome)
    else:
        plan.add(where, outcome, _a(label) if label else outcome, f"someone checks the {label or 'result'}", outcome)


def _once_passed(clause: Clause, outcome: str) -> str:
    if canonical(clause.verb) == "keep" and clause.object and clause.object.label:
        return f"the {clause.object.label} is still {participle(clause.verb)}"
    if clause.actors and clause.is_action:
        return join_words(re.sub(r"\s*\bafter \d+ (?:\w+ )?(?:second|minute|hour|day|week|month|year)s?\b", "", outcome))
    return outcome


def _subject_label(clause: Clause) -> str:
    phrases = (clause.subject, *clause.actors, clause.object)
    return next((_who(phrase) for phrase in phrases if phrase and phrase.label), "")


def _time_passed(text: str) -> str:
    """"kept for 30 days" is checked before 30 days are up, "expires after 7 days" once they are."""
    amount = r"(?<![\d.])(?P<time>(?P<number>\d+) (?:working |business )?(?:second|minute|hour|day|week|month|year)s?)"
    if match := re.search(rf"\bfor {amount}\b", text, re.I):
        return f"less than {match.group('time')} {'has' if match.group('number') == '1' else 'have'} passed"
    if match := re.search(rf"\bafter {amount}\b|\b{amount.replace('time>', 'time2>').replace('number>', 'number2>')} after\b", text, re.I):
        time, number = (match.group("time"), match.group("number")) if match.group("time") else (match.group("time2"), match.group("number2"))
        return f"{time} {'has' if number == '1' else 'have'} passed"
    return ""


# Tests for what the spec leaves open


def _gap_test(finding: Finding, issue_id: str, spec: Spec, primary: Clause | None, plan: TestPlan) -> None:
    clause = next((item for item in spec.grants if item.statement in finding.statements and item.object and not item.negative), primary)
    if not clause or not clause.object:
        return
    who = _who(clause.actors[0]) if clause.actors else "person"
    short, thing = _short(clause), _thing(clause)
    item = clause.object.label
    where = list(finding.statements)
    if finding.rule == "consent":
        plan.add(where, "Nothing changes until the new owner accepts", f"a pending {item} transfer", "the receiving party has not accepted it", f"{thing} stays with the current owner", [issue_id])
    elif finding.rule == "permission":
        plan.add(where, f"{who} without permission cannot {short}", f"{_a(who)} who should not have this permission", f"they try to {short}", f"the request is refused and {thing} is not {participle(clause.verb)}", [issue_id])
    elif finding.rule == "lifecycle":
        item = "invitation" if clause.verb == "invite" else {"book": "booking", "order": "order", "subscribe": "subscription"}.get(clause.verb, item)
        plan.add(where, f"A cancelled {item} stays cancelled", f"{_a(item)} that was cancelled or has expired", "someone tries to use it", f"the {item} stays cancelled or expired, and the reason is shown", [issue_id])
    elif finding.rule == "data_constraints":
        plan.add(where, f"Invalid {item} is refused", f"{_a(item)} with a missing, duplicate or oversized value", f"the {who} tries to {short}", f"{thing} is not saved and the message names the problem", [issue_id])
    elif finding.rule == "file_types":
        plan.add(where, f"Unsupported {item} is refused", f"{_a(item)} whose type is not on the allowed list", f"the {who} tries to {short}", "it is refused and the reason is shown", [issue_id])
    elif finding.rule == "failure":
        plan.add(where, f"Failure to {short} is reported", f"{_a(who)} whose connection drops partway", f"the {who} tries to {short}", f"nothing is changed and the {who} is told it failed", [issue_id])


# Wording


def _split_condition(condition: str) -> tuple[str, str]:
    """Separate what sets a rule off ("if the email bounces") from what qualifies it ("after 7 days")."""
    triggers, qualifiers = [], []
    for part in condition.split("; ") if condition else []:
        match = re.match(r"(?:when|whenever|if|once|as soon as|after)\s+(?P<rest>.+)", part, re.I)
        # "after sign-in", "kept for 7 years after they end"
        names_a_moment = part.lower().startswith("after ") and (not event_subject(part[6:]) or re.match(r"(?:they|it)\b", part[6:], re.I))
        if match and not names_a_moment and not NOT_AN_EVENT.match(match.group("rest")):
            triggers.append(match.group("rest"))
        else:
            qualifiers.append(part[:1].lower() + part[1:])
    return " and ".join(triggers), " ".join(qualifiers)


NOT_AN_EVENT = re.compile(r"\d|(?:an?|some|one) (?:time|hour|day|week|month|year|while)\b|(?:needed|necessary|possible|required|appropriate)$", re.I)


def _trigger(condition: str) -> str:
    return _split_condition(condition)[0]


def _outcome(clause: Clause) -> str:
    text = clause.text
    instruction = clause.object and not clause.subject and not clause.passive and text.lower().startswith(f"{clause.verb} ")
    if instruction and not clause.negative and not clause.object.pronoun and clause.verb.split()[0] not in NO_PASSIVE:
        many = _many(clause.object)  # "send a reset link" -> "the reset link is sent"
        text = f"{_thing(clause, many=many)} {'are' if many else 'is'} {participle(clause.verb)} {_tail(clause)}".strip()
    elif clause.actors and not clause.actors[0].person and not clause.actors[0].plural and clause.is_action and not clause.negative:
        text = re.sub(r"^(.*?)\bshall (?!not\b|be\b)(\w+)", lambda match: f"{match.group(1)}{present(match.group(2))}", text, count=1)
    return f"{text} {_split_condition(clause.condition)[1]}".strip()


def _who(actor: NounPhrase) -> str:
    if actor.head in {"staff", "team", "crew", "board", "committee"}:
        return f"{actor.label} member"
    return {"people": "person", "": "person", "support": "support agent"}.get(actor.label, actor.label)


def _allowed(clause: Clause) -> str:
    names = [_who(actor) for actor in clause.actors]
    if len(names) == 1 and clause.actor_note:
        return f"{_a(names[0])} {clause.actor_note}"
    return " or ".join([_a(names[0]), *names[1:]]) if names else "allowed to"


def _person(clauses: list[Clause | None]) -> NounPhrase | None:
    return next((actor for clause in clauses if clause for actor in clause.actors if actor.label and actor.person), None)


def _thing(clause: Clause, many: bool = False) -> str:
    phrase = clause.object
    assert phrase is not None
    return f"the {phrase.bare if many else phrase.label}"


LINKS = {"subscribe": "to", "sign up": "for", "apply": "for", "register": "for", "unsubscribe": "from", "log in": "to", "sign in": "to", "comment": "on", "reply": "to", "respond": "to", "vote": "for"}


def _link(clause: Clause) -> str:
    """The preposition between verb and object: "vote in a poll"."""
    if clause.verb not in OBJECT_AFTER_PREPOSITION or not clause.object or clause.passive:
        return ""
    head = clause.verb.split()[0]
    written = re.search(rf"\b{re.escape(head)}\w*(?: {re.escape(clause.verb[len(head) :].strip())})? (?P<link>{'|'.join(OBJECT_AFTER_PREPOSITION[clause.verb])})\b", clause.text, re.I)
    return written.group("link").lower() if written else LINKS.get(clause.verb, "") if clause.object.pronoun else ""


def _form(verb: str, form: str) -> str:
    return {"base": verb, "present": present(verb), "past": participle(verb)}[form]


def _many(phrase: NounPhrase) -> bool:
    if phrase.pronoun:
        return phrase.text.lower() in {"them", "they", "these", "those"}
    return phrase.plural or phrase.head in {"people", "goods", "sales"}


def _short(clause: Clause, form: str = "base") -> str:
    """"upload the file", with the particle where people put it: "log the user out"."""
    if not clause.object:
        return _full(clause, form)
    verb, _, particle = _form(clause.verb, form).partition(" ")
    many = clause.verb.split()[0] in PLURAL_ACTIONS and clause.object.plural
    thing = f"their {clause.object.label}" if clause.object.owned else _thing(clause, many=many)
    if link := _link(clause):
        return f"{verb} {particle} {link} {thing}".replace("  ", " ")
    return f"{verb} {thing} {particle}".strip()


def _full(clause: Clause, form: str = "base", rest: bool = True) -> str:
    """The action in the spec's own words, including limits and what follows the object."""
    phrase = clause.object
    tail = _tail(clause) if rest else ""
    written = re.search(rf"\b{re.escape(clause.verb)}\w*\b(?P<rest>.*)$", clause.text, re.I) if not clause.passive else None
    if not phrase:  # "try again", in the spec's words
        return f"{_form(clause.verb, form)} {written.group('rest').strip() if written and rest else tail}".strip()
    if written and re.match(r" (?:where|whether|how|which|what)\b", written.group("rest"), re.I):
        return f"{_form(clause.verb, form)}{written.group('rest')}"
    if clause.passive and tail in OBJECT_AFTER_PREPOSITION.get(clause.verb, ()):  # "items cannot be paid for"
        return f"{_form(clause.verb, form)} {tail} {_thing(clause, many=_many(phrase))}"
    if phrase.pronoun or not phrase.text:
        body = _short(clause, form)
    else:
        words = re.sub(r"^(?:up to|at most|no more than|a maximum of)\s+(?=\d)", "", phrase.text, flags=re.I)
        words = words[:1].lower() + words[1:] if words[1:2] == words[1:2].lower() else words
        words = re.sub(r"^(?:my|our|your) ", "their ", words)
        if form == "past":
            words = re.sub(r"^(?:any|each|every) (?:other )?", lambda _: _a(phrase.label).removesuffix(phrase.label), words)
        verb, _, particle = _form(clause.verb, form).partition(" ")
        body = f"{verb} {particle} {_link(clause)} {words}" if _link(clause) else f"{verb} {words} {particle}"
    more = "".join(f" and {item.text}" for item in clause.more_objects) if rest else ""
    return re.sub(r"\s+", " ", f"{body}{more} {tail}").strip()


def _tail(clause: Clause) -> str:
    return re.sub(r"^only\s+", "", clause.tail)


def _a(noun: str) -> str:
    if noun in SYSTEM_NOUNS:
        return f"the {noun}"
    if noun in {"anyone", "everyone", "everybody", "anybody", "people"} or noun.startswith("whoever"):
        return "anyone" if noun.startswith("every") else noun
    if re.match(r"[A-Z]{2,}\b", noun):  # said letter by letter: "an HR", "a PDF"
        return f"{'an' if noun[0] in 'AEFHILMNORSX' else 'a'} {noun}"
    vowel = noun[:1].lower() in "aeiou" and not noun.lower().startswith(("use", "uni", "one", "eu"))
    return f"{'an' if vowel else 'a'} {noun}"


def _tidy(text: str) -> str:
    text = join_words(re.sub(r"\s+", " ", text)).rstrip(".")
    text = re.sub(r"\bthe (anyone|everyone|whoever)\b", r"\1", text)
    first = text.split(" ", 1)[0]
    return text[:1].lower() + text[1:] if first[1:] == first[1:].lower() else text


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]
