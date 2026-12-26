"""Deterministic, rule-based requirements linting.

Pipeline: text -> statements (statements.py) -> clauses (clauses.py) -> findings (rules.py,
contradictions.py) -> score, acceptance tests and traceability (acceptance.py).
"""

from __future__ import annotations

from dataclasses import replace
import re

from .acceptance import plan_tests, trace
from .clauses import Clause, noun_phrase, parse
from .decisions import PLACEHOLDER, UNLISTED, drop_marks, lift, same_label, with_questions
from .models import (
    MAX_SPEC_LENGTH,
    CategoryDoc,
    EdgeCase,
    ExtractedIntent,
    IssueType,
    ProjectDomain,
    Reading,
    RiskOverlay,
    ScoreBreakdown,
    ScorePenalty,
    Severity,
    SpecAnalysisResponse,
    SpecIssue,
    Strictness,
)
from .rules import FAILURE, HARD_RULE, Finding, Spec, collect
from .severity_config import adjusted_severity, calibration_for, domain_note
from .statements import Statement, one_per_line, reads_as_rule, split_statements
from .text_utils import compact_quote, issue_id, stable_id
from .words import SLANG, SLANG_STATES, SYSTEM_NOUNS, participle, singular

STATE_TERMS = {
    "accepted",
    "active",
    "archived",
    "cancelled",
    "deleted",
    "disabled",
    "draft",
    "expired",
    "failed",
    "inactive",
    "invited",
    "locked",
    "paid",
    "pending",
    "published",
    "refunded",
    "rejected",
    "removed",
    "sent",
    "shipped",
    "suspended",
    "visible",
}

SEVERITY_WEIGHTS = {
    Severity.critical: 28,
    Severity.high: 17,
    Severity.medium: 9,
    Severity.low: 4,
}

STRICTNESS_MULTIPLIERS = {
    Strictness.lenient: 0.75,
    Strictness.balanced: 1.0,
    Strictness.ruthless: 1.2,
}

STRICTNESS_NOTES = {
    Strictness.lenient: "Lenient - early-stage ideas, ignores minor gaps, flags only blockers.",
    Strictness.balanced: "Balanced - close to planning, default rubric, catches real holes.",
    Strictness.ruthless: "Ruthless - pre-engineering handoff, flags everything, expect 8-12 issues on any real spec.",
}

CATEGORY_DOCS = [
    CategoryDoc(
        type=IssueType.ambiguity,
        label="Ambiguity",
        checks_for="Missing actors, unclear references, and wording that can be implemented multiple ways.",
    ),
    CategoryDoc(
        type=IssueType.unverifiable_claim,
        label="Unverifiable claim",
        checks_for="Words like fast, easy, simple, or soon that need measurable pass/fail criteria.",
    ),
    CategoryDoc(
        type=IssueType.permission_gap,
        label="Permission gap",
        checks_for="Sensitive actions without role boundaries, denial behavior, or abuse controls.",
    ),
    CategoryDoc(
        type=IssueType.consent_gap,
        label="Consent gap",
        checks_for="Transfers of ownership, role, or access where the receiving party may need to accept or decline.",
    ),
    CategoryDoc(
        type=IssueType.lifecycle_gap,
        label="Lifecycle gap",
        checks_for="Objects with states such as invited, expired, paid, cancelled, or failed but no transitions.",
    ),
    CategoryDoc(
        type=IssueType.data_constraint_gap,
        label="Data constraint gap",
        checks_for="Persistent data without limits, uniqueness, ownership, retention, or validation rules.",
    ),
    CategoryDoc(
        type=IssueType.failure_mode_gap,
        label="Failure mode gap",
        checks_for="Happy-path-only specs that omit errors, retries, timeouts, empty states, or recovery.",
    ),
    CategoryDoc(
        type=IssueType.contradiction,
        label="Contradiction",
        checks_for="Rules that cannot both be true unless the spec defines explicit precedence.",
    ),
]


class SpecInputError(ValueError):
    """Raised when input is not coherent enough to lint as a product spec."""


def analyze_spec(
    title: str,
    spec_text: str,
    strictness: Strictness = Strictness.balanced,
    source_spec_text: str | None = None,
    domain: ProjectDomain = ProjectDomain.general,
    risk_overlays: list[RiskOverlay] | None = None,
) -> SpecAnalysisResponse:
    domain = ProjectDomain(domain)
    overlays = risk_overlays or []
    title = PLACEHOLDER.sub("", title)
    everything = split_statements(spec_text)
    decisions = [statement for statement in everything if statement.kind == "decision"]
    # An answer written as a full sentence is a requirement like any other.
    statements = [
        replace(statement, kind="text") if statement.kind == "decision" else statement
        for statement in everything
        if statement.in_scope and (statement.kind != "decision" or statement.settled and reads_as_rule(statement))
    ]
    clauses = parse([statement for statement in statements if statement.text])
    _validate(drop_marks(lift(spec_text)[0]), clauses)
    spec = Spec(title.strip(), statements, clauses, decisions)
    primary = _primary_clause(spec)
    reading = _with_answers(_read(spec, primary), spec)

    findings = _dedupe(collect(spec, strictness))
    issues = [(finding, _issue(finding, spec)) for finding in findings if finding.sure]
    worth_checking = [_issue(finding, spec) for finding in findings if not finding.sure]
    scored = _apply_domain_context([issue for _, issue in issues], domain, overlays)

    edge_cases = _edge_cases(scored, reading)
    plan = plan_tests(spec, primary, [(finding, issue.id) for finding, issue in issues])
    source = split_statements(source_spec_text) if source_spec_text and source_spec_text.strip() != spec_text.strip() else None
    score, score_breakdown = _score(scored, strictness, domain, overlays)
    verdict = _verdict(score, scored, reading)
    intent = _extract_intent(spec)
    return SpecAnalysisResponse(
        title=title.strip() or "Untitled spec",
        domain=domain,
        risk_overlays=overlays,
        verdict=verdict,
        score=score,
        score_breakdown=score_breakdown,
        severity_counts=_severity_counts(scored),
        category_docs=CATEGORY_DOCS,
        strictness_note=STRICTNESS_NOTES[strictness],
        domain_note=domain_note(domain, overlays),
        summary=_summary(verdict, scored, reading),
        intent=intent,
        reading=reading,
        issues=scored,
        worth_checking=worth_checking,
        edge_cases=edge_cases,
        acceptance_tests=plan.tests,
        traceability=trace(spec, plan, [(finding, issue.id) for finding, issue in issues], source),
        rewritten_spec=_rewrite(title, spec_text, everything, sorted((finding for finding, _ in issues), key=_urgency), reading),
    )


CODE = re.compile(r"\bSELECT\b.+\bFROM\b|=>|\b(?:def|function|class|const|var|let) \w+ ?[({=]|[{};]\s*$|<\w+[^>]*>.*</\w+>", re.S)
A_QUESTION = re.compile(r"\s*(?:how|what|when|where|why|who|which|is|are|do|does|did|am) [^.!]*\?\s*", re.I)
CHAT = re.compile(r"^\s*(?:hello|hi|hey|dear|thanks?|thank you|good (?:morning|afternoon|evening)|once upon)\b|\b(?:i|i'm|my|me|you're|was|were|today|yesterday|tomorrow)\b", re.I)


def _validate(spec_text: str, clauses: list[Clause]) -> None:
    """Accept any sentence with a subject and a plain verb. Reject noise, code, questions and small talk."""
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9_-]*", spec_text.lower())
    acronyms = {token.lower() for token in re.findall(r"\b[A-Z][A-Z0-9]+\b", spec_text)}
    has_requirement = any(
        clause.force != "fact" or clause.is_action or re.search(r"\d", f"{clause.text} {clause.condition}") for clause in clauses
    )
    says_something = not CHAT.search(spec_text) and any(clause.subject and clause.subject.label and (clause.verb != "be" or clause.tail) for clause in clauses)
    other = bool(CODE.search(spec_text)) or bool(re.fullmatch(rf"(?:{A_QUESTION.pattern})+", spec_text, re.I))
    if len(tokens) < 2 or other or not (has_requirement or says_something) or _weird_token_ratio([token for token in tokens if token not in acronyms]) >= 0.45:
        raise SpecInputError(
            "This doesn't read as a requirement yet. Say who does what, for example: "
            "Patients can cancel an appointment until 24 hours before it starts."
        )


# Reading


def _primary_clause(spec: Spec) -> Clause | None:
    """The main requirement: the first one that matches the title, or else the first complete one."""
    complete = [
        clause for clause in spec.actions
        if clause.object and clause.object.label and clause.actors and clause.actors[0].label and not clause.negative and clause.object.head != "error"
    ]
    granted = [clause for clause in complete if clause.grants_action] or complete
    # "If the card is declined, the donor can try another card" is a side path, not the main one.
    granted = [clause for clause in granted if not re.search(FAILURE, clause.condition, re.I)] or granted
    title_words = {singular(word) for word in re.findall(r"[a-z]+", spec.title.lower())}
    by_title = [clause for clause in granted if clause.object.head in title_words or clause.verb in title_words]
    people = [clause for clause in granted if clause.actors[0].person]
    named = [clause for clause in spec.actions if clause.object and clause.object.label and not clause.negative]
    alone = [clause for clause in spec.clauses if clause.force == "fact" and clause.actors and clause.actors[0].label and not clause.negative]  # "the drone returns home"
    for group in (people if people and people[0] in by_title else [], people[:1], by_title, granted, named, spec.actions, alone):
        if group:
            return group[0]
    return None


def _read(spec: Spec, clause: Clause | None) -> Reading:
    if clause is None:
        return Reading(note="No clear action was found, so the results below may miss things.")
    actor = clause.actors[0].label if clause.actors and clause.actors[0].label else None
    target = clause.object.label if clause.object and clause.object.label else None
    if target == "ownership" and clause.actors and clause.actors[0].modifiers:
        target = f"{' '.join(clause.actors[0].label.split()[:-1])} ownership"
    note = None
    if not actor:
        note = "Nobody is named as doing this."
    elif not target and not (clause.force == "fact" and clause.certain):
        note = f"The spec does not say what is being {_acted(clause)}."
    elif not clause.certain:
        note = "This sentence was hard to read, so check that this is what you meant."
    return Reading(
        actor=SLANG.get(actor or "", actor), action=SLANG.get(clause.verb, clause.verb), object=SLANG.get(target or "", target),
        certain=note is None, note=note,
    )


def _with_answers(reading: Reading, spec: Spec) -> Reading:
    """Take "Who does this: store managers" from the Decisions section when the rules do not say."""
    for part, label in (("actor", "who does this"), ("object", "what this applies to")):
        line = next((line for line in spec.decisions if same_label(line.label) == label and line.settled), None)
        phrase = noun_phrase(line.text) if line and not getattr(reading, part) else None
        if phrase and phrase.label:
            reading = reading.model_copy(update={part: phrase.label, "certain": True, "note": None})
    return reading


def _acted(clause: Clause) -> str:
    return participle(clause.verb)


def _extract_intent(spec: Spec) -> ExtractedIntent:
    actors: list[str] = []
    entities: list[str] = []
    for clause in spec.clauses:
        people = [phrase for phrase in (*clause.actors, clause.subject, clause.object) if phrase and phrase.label and phrase.person]
        actors.extend(phrase.label for phrase in people)
        if clause.object and clause.object.label and (clause.is_action or clause.passive):
            entities.append(clause.object.label)
    if not actors:
        actors = [actor.label for clause in spec.actions for actor in clause.actors if actor.head in SYSTEM_NOUNS]
    words = {singular(word) for word in re.findall(r"[a-z][a-z-]+", spec.text)}
    states = {word for word in re.findall(r"[a-z]+", spec.text) if word in STATE_TERMS} | {SLANG_STATES[word] for word in words if word in SLANG_STATES}
    return ExtractedIntent(
        actors=sorted({SLANG.get(actor, actor) for actor in actors}),
        entities=sorted({SLANG.get(entity, entity) for entity in entities}),
        actions=sorted({SLANG.get(clause.verb, clause.verb) for clause in spec.actions}),
        states=sorted(states),
        explicit_rules=[statement.text for statement in spec.statements if HARD_RULE.search(statement.text)][:8],
    )


# Findings to issues


def _issue(finding: Finding, spec: Spec) -> SpecIssue:
    quotes = [compact_quote(spec.by_index[index].quote) for index in finding.statements]
    evidence = " / ".join(quotes)
    return SpecIssue(
        id=issue_id(finding.rule, evidence),
        rule=finding.rule,
        type=finding.type,
        severity=finding.severity if finding.sure else Severity.low,
        title=finding.title,
        evidence=evidence,
        evidence_quotes=quotes,
        why_it_matters=finding.why,
        to_decide=" ".join(part for part in (finding.question, finding.hint) if part),
        to_answer=[ask.line for ask in finding.asks],
    )


def _dedupe(findings: list[Finding]) -> list[Finding]:
    seen: set[tuple[str, tuple[int, ...]]] = set()
    unique = []
    for finding in findings:
        if (finding.title, finding.statements) not in seen:
            seen.add((finding.title, finding.statements))
            unique.append(finding)
    return unique


def _urgency(finding: Finding) -> int:
    return [Severity.critical, Severity.high, Severity.medium, Severity.low].index(finding.severity)


def _sort_issues(issues: list[SpecIssue]) -> list[SpecIssue]:
    severity_order = {Severity.critical: 0, Severity.high: 1, Severity.medium: 2, Severity.low: 3}
    return sorted(issues, key=lambda issue: severity_order[issue.severity])


def _apply_domain_context(
    issues: list[SpecIssue],
    domain: ProjectDomain,
    overlays: list[RiskOverlay],
) -> list[SpecIssue]:
    adjusted: list[SpecIssue] = []
    for issue in issues:
        calibration = calibration_for(issue.type, domain, overlays)
        next_severity = adjusted_severity(issue.severity, calibration.multiplier)
        if next_severity == issue.severity:
            adjusted.append(issue)
            continue
        adjusted.append(
            issue.model_copy(
                update={
                    "base_severity": issue.severity,
                    "severity": next_severity,
                    "context_note": calibration.reason,
                    "context_multiplier": calibration.multiplier,
                }
            )
        )
    return _sort_issues(adjusted)


def _score(
    issues: list[SpecIssue],
    strictness: Strictness,
    domain: ProjectDomain,
    overlays: list[RiskOverlay],
) -> tuple[int, ScoreBreakdown]:
    multiplier = STRICTNESS_MULTIPLIERS[strictness]
    counts = _severity_counts(issues)
    penalties = [
        ScorePenalty(
            severity=severity,
            count=counts[severity],
            weight=weight,
            subtotal=round(counts[severity] * weight * multiplier, 2),
        )
        for severity, weight in SEVERITY_WEIGHTS.items()
        if counts[severity]
    ]
    total_penalty = round(sum(penalty.subtotal for penalty in penalties), 2)
    score = max(0, min(100, round(100 - total_penalty)))
    breakdown = ScoreBreakdown(
        strictness=strictness,
        strictness_multiplier=multiplier,
        domain=domain,
        risk_overlays=overlays,
        weights=SEVERITY_WEIGHTS,
        penalties=penalties,
        total_penalty=total_penalty,
        explanation="Score is out of 100: 100 minus severity-weighted issue penalties, adjusted by strictness and domain context.",
    )
    return score, breakdown


def _severity_counts(issues: list[SpecIssue]) -> dict[Severity, int]:
    return {
        severity: sum(1 for issue in issues if issue.severity == severity)
        for severity in Severity
    }


def _verdict(score: int, issues: list[SpecIssue], reading: Reading) -> str:
    unread = reading.actor is None and reading.object is None
    if not unread and all(issue.severity == Severity.low for issue in issues):
        return "compiles"
    if any(issue.severity == Severity.critical for issue in issues) or score < 55:
        return "does_not_compile"
    return "compiles_with_warnings"


def _summary(verdict: str, issues: list[SpecIssue], reading: Reading) -> str:
    serious = sum(1 for issue in issues if issue.severity in {Severity.critical, Severity.high})
    if reading.actor is None and reading.object is None and not issues:
        return "No clear action was found, so this result may miss problems. Say who does what."
    if verdict == "compiles":
        minor = f" It has {_count(len(issues), 'minor issue')}." if issues else ""
        return f"This spec is clear enough to build and test.{minor}"
    if verdict == "does_not_compile":
        return f"This spec is not ready to build. It has {_count(serious or len(issues), 'serious gap' if serious else 'gap')}."
    detail = f", {serious} of them serious" if serious else ""
    return f"This spec is close, but needs tightening. SpecLint found {_count(len(issues), 'issue')}{detail}."


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


# Edge cases and rewrite


def _edge_cases(issues: list[SpecIssue], reading: Reading) -> list[EdgeCase]:
    actor = reading.actor or "person"
    thing = reading.object or "item"
    action = f"{reading.action or 'change'} the {thing}"
    present = {issue.type for issue in issues}
    cases = [
        (IssueType.permission_gap, "Someone without permission tries it", f"A person who should not be allowed to tries to {action}.", "The request is refused, the reason is shown, and nothing changes."),
        (IssueType.consent_gap, "The other person declines or does nothing", f"The {actor} starts a change to the {thing}, but the person it affects never agrees to it.", "Nothing changes until they agree."),
        (IssueType.lifecycle_gap, "The item is already finished", f"The {actor} acts on the {thing} after it has expired, completed or been cancelled.", "It stays in its final state and the reason is shown."),
        (IssueType.data_constraint_gap, "Duplicate or invalid data", f"The {actor} submits a duplicate, malformed or oversized {thing}.", "Nothing is saved and the message names the problem."),
        (IssueType.failure_mode_gap, "The action fails partway", f"The connection drops while the {actor} tries to {action}.", "No partial change is saved, and the person is told it failed."),
    ]
    found = [EdgeCase(title=title, scenario=scenario, expected_behavior=expected) for kind, title, scenario, expected in cases if kind in present]
    return found or [EdgeCase(title="Nothing to show", scenario=f"There is no {thing} yet.", expected_behavior="An empty state explains what to do next.")]


def _rewrite(title: str, spec_text: str, statements: list[Statement], findings: list[Finding], reading: Reading) -> str:
    """The original sentences, one requirement per line, followed by the questions nobody has answered.

    Nothing is added except questions, so the score stays where it was until one of them is answered.
    """
    text = UNLISTED.sub("", spec_text).strip()
    asks = [ask for finding in findings for ask in finding.asks]
    if not asks:
        return text
    asked = {same_label(statement.label) for statement in statements if statement.kind == "decision"}
    body = _as_list(title, text, statements, reading) or text
    return with_questions(body, asks, asked, MAX_SPEC_LENGTH)


def _as_list(title: str, text: str, statements: list[Statement], reading: Reading) -> str | None:
    bullets = one_per_line(text)
    if bullets is None:
        return None
    heading = [f"# {title.strip()}", ""] if title.strip() and title.strip().lower() != "untitled spec" else []
    summary = [f"Primary {part}: {name}." for part, name in (("actor", reading.actor), ("object", reading.object)) if name and "." not in name and reading.certain]
    listed = "\n".join([*heading, *summary, *([""] if summary else []), "## Requirements", bullets])
    # Bullets must say exactly what the prose said; if a sentence would be read differently, keep the prose.
    before, after = ([(item.text, item.quote, item.kind, item.in_scope, item.background) for item in version] for version in (statements, split_statements(listed)))
    return listed if before == after and len(listed) <= MAX_SPEC_LENGTH else None


# Noise detection


def _weird_token_ratio(tokens: list[str]) -> float:
    candidates = [token for token in tokens if len(token) >= 4]
    if not candidates:
        return 0.0
    weird_count = sum(1 for token in candidates if _looks_like_noise(token))
    return weird_count / len(candidates)


def _looks_like_noise(token: str) -> bool:
    if len(token) >= 4 and not re.search(r"[aeiouy]", token):
        return True
    # "monthly" and "subscribe" have four consonants in a row, but not five, and not at the start.
    if re.search(r"^[bcdfghjklmnpqrstvwxz]{4}|[bcdfghjklmnpqrstvwxz]{5}", token):
        return True
    if re.search(r"(.)\1\1", token):
        return True
    return False
