"""Turn parsed clauses into acceptance tests, and link every requirement to the tests that cover it."""

from __future__ import annotations

from dataclasses import dataclass, field
import re

from .clauses import Clause, NounPhrase, event_subject, join_words, parse
from .contradictions import canonical
from .models import AcceptanceTest, TraceItem
from .rules import Finding, Spec
from .statements import Statement
from .text_utils import compact_quote, stable_id
from .words import READ_ONLY, SYSTEM_NOUNS, participle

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
    for finding, issue_id in findings:
        _gap_test(finding, issue_id, spec, primary, plan)
    return plan


def trace(spec: Spec, plan: TestPlan, findings: list[Finding], source: list[Statement] | None = None) -> list[TraceItem]:
    questions: dict[int, list[str]] = {}
    for finding in findings:
        for statement in finding.statements:
            questions.setdefault(statement, []).append(finding.question)
    rows = _requirement_rows(spec.statements)
    if source is None:
        links = {statement.index: (plan.by_statement.get(statement.index, []), questions.get(statement.index, [])) for statement in rows}
    else:
        rows = _requirement_rows([statement for statement in source if statement.in_scope])
        links = _match_source(rows, spec, plan, questions)
    return [
        TraceItem(requirement=f"R{number}: {compact_quote(statement.quote)}", tests=links[statement.index][0], open_questions=links[statement.index][1][:3])
        for number, statement in enumerate(rows, start=1)
    ]


def _requirement_rows(statements: list[Statement]) -> list[Statement]:
    outcomes = {statement.scenario for statement in statements if statement.kind == "then"}
    return [
        statement for statement in statements
        if not statement.background and (statement.kind in {"text", "then"} or statement.kind == "when" and statement.scenario not in outcomes)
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
        outcome = " and ".join(_outcome(clause) for clause in outcomes)
        person = _person(outcomes) or _person([primary])
        plan.add(where, outcome, _a(_who(person)) if person else _trigger_subject(outcomes[0]), _trigger(outcomes[0].condition), outcome)
    for clause in clauses:
        if clause in outcomes:
            continue
        subject = clause.subject or (clause.actors[0] if clause.actors else None)
        if clause.exclusive and clause.object:
            earlier = clause
        if clause.is_action and clause.negative:
            _denied_test(clause, plan, where)
        elif clause.is_action and (clause.force != "fact" or subject and not clause.passive and (subject.person or subject.head in SYSTEM_NOUNS)):
            _action_tests(clause, plan, where)
        elif vague:
            continue
        elif subject and subject.quantifier == "other" and earlier and not clause.is_action:
            allowed = _allowed(earlier)
            plan.add(where, _outcome(clause), f"someone who is not {allowed}", f"they try to {_full(earlier)}", _outcome(clause))
        elif clause.force == "obligation" or clause.verb == "limit" or clause.state and re.search(r"\d", clause.text):
            _constraint_test(clause, primary, plan, where)
        elif clause.text:
            _fact_test(clause, primary, plan, where)


def _trigger_subject(clause: Clause) -> str:
    phrase = event_subject(_trigger(clause.condition))
    label = phrase.label if phrase and phrase.label else _subject_label(clause)
    return _a(label) if label else "the starting point described in the spec"


def _action_tests(clause: Clause, plan: TestPlan, where: list[int]) -> None:
    actor = clause.actors[0] if clause.actors else None
    who = _who(actor) if actor else "authorised person"
    short = _short(clause)
    given = _given(clause, who)
    if clause.object:
        verb = clause.verb.split()[0]
        many = verb in PLURAL_ACTIONS and clause.object.plural or bool(clause.object.limit and clause.object.limit > 1)
        done = "shown" if verb in {"see", "view", "read", "browse"} else participle(clause.verb)
        subject = _thing(clause, many=many)
        then = f"{subject} {'are' if many or clause.object.head in {'people', 'goods', 'sales'} else 'is'} {done}"
        if verb in {"filter", "sort", "switch", "group"} or clause.force != "permission" and TIME_WINDOW.search(clause.tail):
            then = f"{then} {clause.tail}"
    else:
        then = f"the {who} can {clause.verb} {clause.tail}" if clause.force == "permission" else clause.text
    modal = {"permission": "can", "obligation": "must"}.get(clause.force, "tries to")
    limited = f"{clause.verb} {clause.object.limit} {clause.object.bare}" if clause.object and clause.object.limit else short
    plan.add(where, f"{who} {modal} {limited}", given, f"the {who} tries to {_full(clause)}", then)
    if clause.force != "permission" or actor and actor.head in SYSTEM_NOUNS:
        return
    _limit_tests(clause, who, plan, where)
    if clause.exclusive and clause.actors:
        outcome = f"the request is refused and {_thing(clause)} is not {participle(clause.verb)}" if clause.object else "the request is refused"
        plan.add(where, f"Others cannot {short}", f"someone who is not {_allowed(clause)}", f"they try to {_full(clause)}", outcome)


def _limit_tests(clause: Clause, who: str, plan: TestPlan, where: list[int]) -> None:
    if clause.object and clause.object.limit:
        limit = clause.object.limit
        unit = clause.object.bare
        rest = f" {clause.tail}" if clause.tail else ""
        plan.add(where, f"Limit of {limit} {unit}", _a(who), f"the {who} tries to {clause.verb} {limit + 1} {unit}{rest}", f"the request is refused because the limit is {limit} {unit}{rest}")
        return
    full = _full(clause)
    if match := COUNT_LIMIT.search(full):
        limit, unit = int(match.group(1)), f"{match.group(2).strip()}{match.group(3) or ''}"
        if not re.match(r"(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\b", unit):
            over = full[: match.start()] + f"{limit + 1} {unit}" + full[match.end() :]
            plan.add(where, f"Limit of {limit} {unit}", _a(who), f"the {who} tries to {over}", f"the request is refused because the limit is {limit} {unit}")
            return
    if window := TIME_WINDOW.search(clause.tail) or TIME_WINDOW.search(clause.condition):
        plan.add(where, f"Time limit to {_short(clause)}", f"{_a(who)}, after the time limit \"{window.group(0)}\" has passed", f"the {who} tries to {_short(clause)}", "the request is refused because the time limit has passed")


def _denied_test(clause: Clause, plan: TestPlan, where: list[int]) -> None:
    if not clause.object:
        who = _subject_label(clause) or "person"
        plan.add(where, clause.text, _given(clause, who), f"the {who} tries to {_short(clause)}", f"the request is refused, because {clause.text}")
        return
    actor = clause.actors[0] if clause.actors else None
    if actor and not actor.person:
        plan.add(where, clause.text, f"{_a(actor.label)} that would {_full(clause)}", f"someone tries to save the {actor.label}", f"it is refused, because {clause.text}")
        return
    who = _given(clause, _who(actor)) if actor else "anyone, whatever their role"
    plan.add(where, f"{_who(actor)} cannot {_short(clause)}" if actor else f"Nobody can {_short(clause)}", who, f"they try to {_full(clause)}", f"the request is refused and {_thing(clause)} is not {participle(clause.verb)}")


def _constraint_test(clause: Clause, primary: Clause | None, plan: TestPlan, where: list[int]) -> None:
    subject = clause.subject or (clause.object if clause.passive else None)
    thing = subject.label if subject and subject.label else "value"
    who = _person([primary])
    when = f"the {_who(who)} tries to {_short(primary)}" if who and primary else f"someone tries to save the {thing}"
    plan.add(where, clause.text, f"{_a(thing)} that breaks the rule \"{clause.text}\"", when, "it is refused with a message that names the rule")


def _fact_test(clause: Clause, primary: Clause | None, plan: TestPlan, where: list[int]) -> None:
    person = _person([primary])
    outcome = _outcome(clause)
    label = _subject_label(clause)
    if label and (passed := _time_passed(outcome)):
        plan.add(where, outcome, _a(label), passed, outcome)
    elif person and primary and primary.object and primary.statement != clause.statement:
        who = _who(person)
        when = f"the {who} has {participle(primary.verb)} {_thing(primary)}" if primary.verb.split()[0] not in READ_ONLY else f"the {who} tries to {_short(primary)}"
        plan.add(where, outcome, _a(who), when, outcome)
    else:
        plan.add(where, outcome, _a(label) if label else outcome, f"someone checks the {label or 'result'}", outcome)


def _subject_label(clause: Clause) -> str:
    phrases = (clause.subject, *clause.actors, clause.object)
    return next((_who(phrase) for phrase in phrases if phrase and phrase.label), "")


def _time_passed(text: str) -> str:
    """"kept for 30 days" is checked before 30 days are up, "expires after 7 days" once they are."""
    amount = r"(?P<time>(?P<number>\d+) (?:working |business )?(?:second|minute|hour|day|week|month|year)s?)"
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
    elif finding.rule == "failure":
        plan.add(where, f"Failure to {short} is reported", f"{_a(who)} whose connection drops partway", f"the {who} tries to {short}", f"nothing is changed and the {who} is told it failed", [issue_id])


# Wording


def _split_condition(condition: str) -> tuple[str, str]:
    """Separate what sets a rule off ("if the email bounces") from what qualifies it ("after 7 days")."""
    triggers, qualifiers = [], []
    for part in condition.split("; ") if condition else []:
        match = re.match(r"(?:when|whenever|if|once|as soon as|after)\s+(?P<rest>.+)", part, re.I)
        names_a_moment = part.lower().startswith("after ") and not event_subject(part[6:])  # "after sign-in"
        if match and not names_a_moment and not NOT_AN_EVENT.match(match.group("rest")):
            triggers.append(match.group("rest"))
        else:
            qualifiers.append(part[:1].lower() + part[1:])
    return " and ".join(triggers), " ".join(qualifiers)


NOT_AN_EVENT = re.compile(r"\d|(?:an?|some|one) (?:time|hour|day|week|month|year|while)\b|(?:needed|necessary|possible|required|appropriate)$", re.I)


def _trigger(condition: str) -> str:
    return _split_condition(condition)[0]


def _outcome(clause: Clause) -> str:
    return f"{clause.text} {_split_condition(clause.condition)[1]}".strip()


def _given(clause: Clause, who: str) -> str:
    text = f"{_a(who)} {clause.actor_note}".strip()
    trigger, qualifier = _split_condition(clause.condition)
    if trigger:
        text = f"{text}, and {trigger}"
    if qualifier and TIME_WINDOW.search(qualifier):
        return f"{text}, within the time limit \"{qualifier}\""
    return f"{text}, with the condition \"{qualifier}\" met" if qualifier else text


def _who(actor: NounPhrase) -> str:
    if actor.head == "staff":
        return f"{actor.label} member"
    return {"people": "person", "": "person"}.get(actor.label, actor.label)


def _allowed(clause: Clause) -> str:
    names = [_who(actor) for actor in clause.actors]
    return " or ".join([_a(names[0]), *names[1:]]) if names else "allowed to"


def _person(clauses: list[Clause | None]) -> NounPhrase | None:
    return next((actor for clause in clauses if clause for actor in clause.actors if actor.label and actor.person), None)


def _thing(clause: Clause, many: bool = False) -> str:
    phrase = clause.object
    assert phrase is not None
    if phrase.owned:
        return f"the {phrase.label}"
    return f"the {phrase.bare if many else phrase.label}"


def _short(clause: Clause) -> str:
    """"upload the file", with the particle where people put it: "log the user out"."""
    if not clause.object:
        return f"{clause.verb} {clause.tail}".strip()
    verb, _, particle = clause.verb.partition(" ")
    link = {"subscribe": "to", "sign up": "for", "apply": "for", "register": "for", "unsubscribe": "from", "log in": "to", "sign in": "to", "comment": "on", "reply": "to", "respond": "to", "vote": "for"}.get(clause.verb, "")
    many = verb in PLURAL_ACTIONS and clause.object.plural
    thing = f"their {clause.object.label}" if clause.object.owned else _thing(clause, many=many)
    if link:
        return f"{clause.verb} {link} {thing}"
    return f"{verb} {thing} {particle}".strip()


def _full(clause: Clause) -> str:
    phrase = clause.object
    if not phrase:
        return f"{clause.verb} {clause.tail}".strip()
    as_written = phrase.text.lower() != phrase.bare.lower() and not phrase.pronoun
    if as_written and not clause.passive:
        verb, _, particle = clause.verb.partition(" ")
        words = re.sub(r"^(?:up to|at most|no more than|a maximum of)\s+(?=\d)", "", phrase.text, flags=re.I)
        link = _short(clause).removeprefix(clause.verb).strip().split()[0]
        link = f"{link} " if link in {"to", "for", "from", "on"} else ""
        body = f"{clause.verb} {link}{words}" if link else f"{verb} {words} {particle}".strip()
    else:
        body = _short(clause)
    more = "".join(f" and {item.text}" for item in clause.more_objects)
    return f"{body}{more} {clause.tail}".strip()


def _a(noun: str) -> str:
    if noun in SYSTEM_NOUNS:
        return f"the {noun}"
    if noun in {"anyone", "everyone", "people"} or noun.startswith("whoever"):
        return noun
    vowel = noun[:1].lower() in "aeiou" and not noun.lower().startswith(("use", "uni", "one", "eu"))
    return f"{'an' if vowel else 'a'} {noun}"


def _tidy(text: str) -> str:
    text = join_words(re.sub(r"\s+", " ", text)).rstrip(".")
    text = re.sub(r"\bthe (anyone|everyone|whoever)\b", r"\1", text)
    first = text.split(" ", 1)[0]
    return text[:1].lower() + text[1:] if first[1:] == first[1:].lower() else text


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]
