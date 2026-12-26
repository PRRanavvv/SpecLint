"""Every labelled spec in tests/corpus must give exactly the issues its labels allow."""

import re

import pytest

from tests.corpus.evaluate import load_specs, run_spec

SPECS = {spec["id"]: spec for spec in load_specs()}
# Listed as worth checking: "Members can't change roles. Everyone can change their own role." and
# "Drivers must not block cards. Drivers can block their card if it is stolen."
KNOWN_MISSES = {"u2-roles": {"contradiction"}, "u4-fleet": {"contradiction"}}
# "Save the filters as a view" reads as the filter, "donate 5 euros" has no object of its own,
# and "control of a team" reads as "team control".
# In batch 4 another complete sentence is taken as the main one.
KNOWN_MISREADINGS = {"u1-donations", "u1-ownership", "u2-prd", "u4-bin", "u4-lock", "u4-museum", "u4-wifi"}


def _ids(condition):
    return [spec_id for spec_id, spec in SPECS.items() if condition(spec)]


@pytest.fixture(scope="module")
def results():
    return {spec_id: run_spec(spec) for spec_id, spec in SPECS.items()}


@pytest.mark.parametrize("spec_id", SPECS)
def test_spec_is_accepted(results, spec_id):
    assert results[spec_id].report is not None, "rejected as improper input"


@pytest.mark.parametrize("spec_id", _ids(lambda spec: spec["expect"]))
def test_expected_issues_are_reported(results, spec_id):
    assert results[spec_id].missed == KNOWN_MISSES.get(spec_id, set())


@pytest.mark.parametrize("spec_id", SPECS)
def test_no_unexpected_issues(results, spec_id):
    result = results[spec_id]
    assert not {rule: result.scored[rule] for rule in result.false_positives}


@pytest.mark.parametrize("spec_id", _ids(lambda spec: spec["quality"] == "good"))
def test_good_spec_compiles(results, spec_id):
    report = results[spec_id].report
    assert report and report.verdict == "compiles", report and (report.score, results[spec_id].scored)


@pytest.mark.parametrize("spec_id", _ids(lambda spec: "reading" in spec and spec["id"] not in KNOWN_MISREADINGS))
def test_actor_and_object_are_read_from_the_sentence(results, spec_id):
    result = results[spec_id]
    assert result.reading_ok, getattr(result.report, "reading", None)


@pytest.mark.parametrize("spec_id", _ids(lambda spec: "quotes" in spec))
def test_evidence_quotes_the_relevant_text(results, spec_id):
    for rule, quotes in SPECS[spec_id]["quotes"].items():
        evidence = " ".join(results[spec_id].scored.get(rule, []))
        assert all(quote in evidence for quote in quotes), evidence


@pytest.mark.parametrize("spec_id", _ids(lambda spec: "same_as" in spec))
def test_layout_does_not_change_the_result(results, spec_id):
    def outcome(report):
        return (
            report.score,
            report.verdict,
            sorted((issue.title, issue.severity) for issue in report.issues),
            sorted(issue.title for issue in report.worth_checking),
        )

    assert outcome(results[spec_id].report) == outcome(results[SPECS[spec_id]["same_as"]].report)


@pytest.mark.parametrize("spec_id", _ids(lambda spec: isinstance(spec["spec"], list)))
def test_evidence_never_quotes_more_than_the_relevant_line(results, spec_id):
    lines = [" ".join(line.replace("**", "").split()) for line in SPECS[spec_id]["spec"]]
    whole = " ".join(lines)
    longest = max(len(line) for line in lines)
    report = results[spec_id].report
    for issue in report.issues + report.worth_checking:
        for quote in issue.evidence_quotes:
            assert quote in whole
            assert len(quote) <= longest + 80, quote


@pytest.mark.parametrize("spec_id", SPECS)
def test_generated_text_is_specific(results, spec_id):
    report = results[spec_id].report
    generated = " ".join(
        [
            *(f"{test.name} {test.given} {test.when} {test.then}" for test in report.acceptance_tests),
            *(f"{case.scenario} {case.expected_behavior}" for case in report.edge_cases),
            report.summary,
            report.rewritten_spec,
        ]
    ).lower()
    assert "unspecified" not in generated
    assert "authorized authorized" not in generated
    assert "original requirement" not in generated
    assert "none" not in generated.split()


@pytest.mark.parametrize("spec_id", _ids(lambda spec: spec["quality"] == "good"))
def test_numbers_in_a_requirement_reach_its_tests(results, spec_id):
    report = results[spec_id].report
    tests = {test.id: f"{test.given} {test.when} {test.then}" for test in report.acceptance_tests}
    missing = [
        (number, row.requirement)
        for row in report.traceability
        for number in re.findall(r"\d+", row.requirement.split(":", 1)[1])
        if not any(re.search(rf"\b{number}", tests[test_id]) for test_id in row.tests)
    ]
    assert not missing


@pytest.mark.parametrize("spec_id", SPECS)
def test_generated_tests_have_no_filler(results, spec_id):
    for test in results[spec_id].report.acceptance_tests:
        text = f"{test.given} {test.when} {test.then}"
        assert not re.search(r"the feature is in use|situation in this rule|what this rule forbids|someone submits it", text), text
