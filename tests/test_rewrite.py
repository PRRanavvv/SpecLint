"""A rewrite reorganises what the spec says and lists what is undecided. It never adds or drops a fact."""

import re

from fastapi.testclient import TestClient
import pytest

from backend.app.analyzer import analyze_spec
from backend.app.models import RiskOverlay
from tests.corpus.evaluate import load_specs, spec_text

SPECS = {spec["id"]: spec for spec in load_specs()}
PLACEHOLDER = re.compile(r"\[Decide: [^\]]+\]")
RESET = (
    "If a user forgets their password they can request a reset link from the login page. "
    "We'll send them an email with a link that lets them set a new password. The link should expire after some time. "
    "Users can't reuse their old password. Once they reset it they're logged in automatically."
)
# A specific answer for every question a rewrite can ask, by the label in front of it.
ANSWERS = {
    "Who does this": "store managers",
    "What this applies to": "invoices",
    "Who is allowed": "account owners and nobody else",
    "Acceptance": "yes, and the offer lapses after 7 days",
    "Confirming a deletion": "yes, the link works for 24 hours",
    "How it ends": "it is cancelled by the sender or lapses after 14 days",
    "Shared content after deletion": "the workspace owner takes it over",
    "After a removal": "their work moves to the project lead and they can be asked back",
    "Who cannot be removed": "the last owner",
    "After the uploader leaves": "project leads",
    "Deleting a shared file": "it disappears for everybody it was shared with",
    "Link expiry": "30 minutes",
    "Link reuse": "yes",
    "Older links": "yes",
    "Unknown email": "the same reply as for a known one",
    "Repeated requests": "5 per hour",
    "Blocked passwords": "the last 5",
    "Other sessions": "yes, both",
    "Public link": "after 30 days, or when the owner turns it off",
    "Valid input": "a title of 1 to 80 letters, no repeats",
    "If it fails": "an error next to the button, with nothing changed",
    "Logging and limits": "the person and the time, kept for 1 year",
    "Mandatory rules": "every rule in this list",
}


def analyze(text, title="Check", **options):
    return analyze_spec(title, text, **options)


def found(report):
    return sorted((issue.title, issue.severity.value) for issue in report.issues)


def words(text):
    return re.findall(r"[^\s*_`#>|-]+", text)


def original_part(rewrite, original):
    """The rewrite without anything it is allowed to add: a title, the reading, one heading and the questions."""
    if rewrite.startswith(original.strip()):
        return rewrite[: len(original.strip())]
    before, heading, body = rewrite.split("\n## Decisions\n")[0].partition("## Requirements\n")
    assert heading and re.fullmatch(r"(?:# .+\n\n)?(?:Primary actor: .+\.\n)?(?:Primary object: .+\.\n)?\n?", before)
    return body


def fill(rewrite, answer):
    def replace(match):
        label, question = match.group("label"), match.group("question")
        return f"- {label}: {answer(label, question)}"

    return re.sub(r"^- (?P<label>.+): \[Decide: (?P<question>[^\]]+)\]$", replace, rewrite, flags=re.M)


def real_answer(label, question):
    if label in ANSWERS:
        return ANSWERS[label]
    if '" or "' in label or label.startswith('"both rules"'):
        return "the first rule applies, except on paid plans"
    if label.startswith('"it"'):
        return "the " + re.search(r"means the (.+?)(?:,| or )", question).group(1)
    if "file types" in question:
        return "PDF, PNG and JPG"
    return "within 2 seconds"


@pytest.fixture(scope="module")
def reports():
    return {spec_id: analyze(spec_text(spec), spec["title"]) for spec_id, spec in SPECS.items()}


corpus = pytest.mark.parametrize("spec_id", SPECS)


# Nothing gained, nothing lost


@corpus
def test_the_score_does_not_move_until_a_question_is_answered(reports, spec_id):
    before = reports[spec_id]
    after = analyze(before.rewritten_spec, before.title)
    assert (after.score, after.verdict, found(after)) == (before.score, before.verdict, found(before))
    assert sorted(issue.title for issue in after.worth_checking) == sorted(issue.title for issue in before.worth_checking)


@pytest.mark.parametrize("options", [
    {"strictness": "lenient"}, {"strictness": "ruthless"}, {"domain": "health", "risk_overlays": [RiskOverlay.auth, RiskOverlay.pii]}, {"domain": "internal_tooling"},
], ids=str)
def test_the_score_does_not_move_in_other_settings(options):
    for spec in SPECS.values():
        before = analyze(spec_text(spec), spec["title"], **options)
        after = analyze(before.rewritten_spec, spec["title"], **options)
        assert (after.score, found(after)) == (before.score, found(before)), spec["id"]


@corpus
def test_every_original_word_is_kept_in_order_and_none_is_added(reports, spec_id):
    original = spec_text(SPECS[spec_id])
    assert words(original_part(reports[spec_id].rewritten_spec, original)) == words(original)


@corpus
def test_everything_added_is_an_open_question(reports, spec_id):
    _, _, decisions = reports[spec_id].rewritten_spec.partition("\n## Decisions\n")
    assert all(PLACEHOLDER.search(line) for line in decisions.splitlines() if line.strip())


@corpus
def test_rewriting_a_rewrite_changes_nothing(reports, spec_id):
    once = reports[spec_id].rewritten_spec
    assert analyze(once, SPECS[spec_id]["title"]).rewritten_spec == once


@pytest.mark.parametrize("spec_id", [spec_id for spec_id, spec in SPECS.items() if spec["quality"] == "good"])
def test_a_clean_spec_comes_back_untouched(reports, spec_id):
    if not reports[spec_id].issues:
        assert reports[spec_id].rewritten_spec == spec_text(SPECS[spec_id]).strip()


@corpus
def test_every_scored_issue_has_an_open_question(reports, spec_id):
    report = reports[spec_id]
    assert len(PLACEHOLDER.findall(report.rewritten_spec)) >= len(report.issues)


@corpus
def test_no_requirement_is_missing_from_the_traceability_of_a_rewrite(reports, spec_id):
    before = reports[spec_id]
    after = analyze(before.rewritten_spec, before.title, source_spec_text=spec_text(SPECS[spec_id]))
    assert [(row.requirement, len(row.tests)) for row in after.traceability] == [(row.requirement, len(row.tests)) for row in before.traceability]


def test_a_rewrite_does_not_raise_a_bad_score():
    """"Use + re-run" once took this from 22 to 100 without a single new fact."""
    spec = SPECS["workspace-admin-nested"]
    before = analyze(spec_text(spec), spec["title"])
    after = analyze(before.rewritten_spec, spec["title"])
    assert before.score < 40 and after.score == before.score and after.verdict == "does_not_compile"


# Answers


@corpus
def test_real_answers_clear_the_issues(reports, spec_id):
    report = reports[spec_id]
    answered = fill(report.rewritten_spec, real_answer)
    assert not PLACEHOLDER.search(answered)
    after = analyze(answered, report.title)
    assert found(after) == []
    assert after.score == 100


@pytest.mark.parametrize("vague", ["soon", "TBD", "as needed", "?", "something reasonable", "to be decided later", "asap", "maybe"])
def test_vague_answers_clear_nothing(reports, vague):
    for spec_id, report in reports.items():
        after = analyze(fill(report.rewritten_spec, lambda *_: vague), report.title)
        assert found(after) == found(report), spec_id


def test_one_answer_clears_one_issue():
    before = analyze("Editors can publish articles. The page should load quickly. Editors can delete any article.")
    for label, title in (("If it fails", "Failure behavior is not specified"), ("Logging and limits", "Security and abuse controls are unstated")):
        after = analyze(fill(before.rewritten_spec, lambda name, question: ANSWERS[name] if name == label else f"[Decide: {question}]"))
        assert set(found(before)) - set(found(after)) == {(title, "medium")}


def test_an_issue_with_several_questions_needs_every_answer():
    before = analyze(RESET, "Password reset")
    assert "- Link expiry: [Decide: link expiry time]" in before.rewritten_spec
    title = "Reset link lifecycle is incomplete"
    partly = analyze(before.rewritten_spec.replace("[Decide: link expiry time]", "30 minutes"), "Password reset")
    assert title in {issue.title for issue in partly.issues}
    fully = analyze(fill(partly.rewritten_spec, real_answer), "Password reset")
    assert title not in {issue.title for issue in fully.issues}


@pytest.mark.parametrize(("answer", "clears"), [
    ("30 minutes", True), ("2 hours after it is sent", True), ("never", True), ("when the password is changed", True),
    ("soon", False), ("a short time", False), ("after a while", False), ("quickly", False), ("a few minutes", False), ("yes", False), ("blue", False),
])
def test_a_time_question_needs_a_time(answer, clears):
    rewrite = fill(analyze(RESET, "Password reset").rewritten_spec, real_answer).replace("- Link expiry: 30 minutes", f"- Link expiry: {answer}")
    assert ("Reset link lifecycle is incomplete" not in {issue.title for issue in analyze(rewrite, "Password reset").issues}) is clears


@pytest.mark.parametrize(("answer", "clears"), [
    ("within 2 seconds", True), ("90% of searches return in 1 second", True), ("results appear before the person stops typing", True),
    ("fast", False), ("very quickly", False), ("as quickly as the old one", False), ("faster than before", False), ("good enough for users", False),
])
def test_a_vague_word_needs_something_to_check(answer, clears):
    before = analyze("Agents can view tickets. Search must be fast.")
    after = analyze(fill(before.rewritten_spec, lambda *_: answer))
    assert (after.issues == []) is clears


def test_a_too_vague_answer_is_pointed_out():
    before = analyze("Agents can view tickets. Search must be fast.")
    issue = analyze(fill(before.rewritten_spec, lambda *_: "soon")).issues[0]
    assert '"soon"' in issue.why_it_matters


def test_an_answer_becomes_a_requirement_with_a_test():
    before = analyze("Editors can publish an article.", "Publishing")
    after = analyze(before.rewritten_spec.replace(PLACEHOLDER.search(before.rewritten_spec).group(0), "the editor sees an error and the article stays a draft"), "Publishing")
    row = next(row for row in after.traceability if "stays a draft" in row.requirement)
    assert after.issues == [] and row.tests


def test_an_answer_written_as_a_normal_sentence_also_counts():
    before = analyze("Editors can publish an article.", "Publishing")
    line = next(line for line in before.rewritten_spec.splitlines() if "[Decide" in line)
    after = analyze(before.rewritten_spec.replace(line, "- If publishing fails, the editor sees an error."), "Publishing")
    assert after.issues == []


# Placeholders


LOADED = (
    "[Decide: only admins must confirm, it expires after 30 minutes, works once, cancels older links, shows an error, retries, 403, is written to the audit log, "
    "at most 5 per hour, 10 MB, required, unique, the same response for unknown emails, sessions, 2FA, the recipient accepts, the owner cannot be removed, for everyone]"
)


@pytest.mark.parametrize("place", ["own line", "inside a sentence", "heading", "link", "two lines", "nested", "unclosed"])
def test_text_inside_a_placeholder_never_satisfies_a_rule(reports, place):
    loaded = {"link": f"{LOADED}(http://example.test/error)", "two lines": LOADED.replace(", works", ",\nworks"), "nested": LOADED.replace("retries", "[or retries]"), "unclosed": LOADED[:-1]}.get(place, LOADED)
    for spec_id, spec in SPECS.items():
        text = spec_text(spec)
        if place == "inside a sentence":
            if not text.endswith("."):
                continue
            text = f"{text[:-1]} {loaded}."
        else:
            text = f"{text}\n\n{'## ' if place == 'heading' else '- '}{loaded}"
        before = {issue.title for issue in reports[spec_id].issues}
        assert before <= {issue.title for issue in analyze(text, spec["title"]).issues}, spec_id


def test_a_placeholder_someone_typed_counts_as_an_issue():
    clean = "Editors can publish an article of up to 900 words. If publishing fails, the editor sees an error."
    assert analyze(clean).issues == []
    report = analyze(f"{clean} Published articles are kept for [Decide: how long].")
    assert [issue.title for issue in report.issues] == ["An open question is still unanswered"]
    assert "[Decide: how long]" in report.issues[0].evidence
    assert report.verdict != "compiles"
    assert report.rewritten_spec.count("[Decide") == 1


def test_brackets_that_are_not_placeholders_are_left_alone():
    report = analyze("Editors can publish an article [see the style guide]. If publishing fails, the editor sees an error [code 12].")
    assert report.issues == []


# Shape


def test_prose_becomes_one_requirement_per_line():
    rewrite = analyze("Editors can publish an article. Published articles are visible to everyone.", "Publishing").rewritten_spec
    assert rewrite == (
        "# Publishing\n\nPrimary actor: editor.\nPrimary object: article.\n\n## Requirements\n"
        "- Editors can publish an article.\n- Published articles are visible to everyone.\n\n"
        "## Decisions\n- If it fails: [Decide: what happens if the article can't be published]"
    )


def test_a_structured_spec_keeps_its_layout():
    spec = "## Publishing\n\n1. Editors can **publish** an article.\n   See [the guide](https://example.test/guide).\n\n| Role | Can |\n|---|---|\n| Editor | delete drafts |"
    report = analyze(spec)
    assert report.rewritten_spec.startswith(f"{spec}\n\n## Decisions\n- ")


def test_questions_say_what_they_are_about():
    rewrite = analyze(
        "Deleted files are kept for 30 days. Deleted files are removed immediately and cannot be restored. Search must be fast.", "Files"
    ).rewritten_spec
    assert '- "Deleted files are kept for 30 days" or "Deleted files are removed immediately and cannot be restored": [Decide: ' in rewrite
    assert '- "fast" in "Search must be fast": [Decide: ' in rewrite


def test_a_rewrite_can_always_be_sent_back_to_the_api():
    from backend.app.main import app

    client = TestClient(app)
    text = " ".join(f"Editors can quickly publish article{number}." for number in range(400))[:11990]
    first = client.post("/api/analyze", json={"title": "Long", "spec_text": text}).json()
    second = client.post("/api/analyze", json={"title": "Long", "spec_text": first["rewritten_spec"], "source_spec_text": text})
    assert second.status_code == 200
    assert (second.json()["score"], second.json()["rewritten_spec"]) == (first["score"], first["rewritten_spec"])


def test_a_line_that_already_has_a_placeholder_gets_a_readable_question():
    rewrite = analyze("Agents can view tickets. Search must be fast [Decide: how fast].").rewritten_spec
    assert '- "fast" in "Search must be fast": [Decide: a limit, a time or a result someone can check]' in rewrite
    assert analyze(rewrite).rewritten_spec == rewrite


def test_the_last_note_before_a_list_is_not_a_heading():
    report = analyze("Agents can view tickets\nReplies arrive in a reasonable time\n\n- Agents can close a ticket")
    assert "Unverifiable language needs a measurable target" in {issue.title for issue in report.issues}


@pytest.mark.parametrize("spec", [
    "## Limits [Decide: which plan]\n\n- Agents can view tickets.",
    "Limits [Decide: which plan]:\n- Agents can view tickets.",
    "| Role [Decide: which plan] | Can |\n|---|---|\n| Agent | view tickets |",
])
def test_a_placeholder_outside_the_requirements_still_counts(spec):
    assert [issue.title for issue in analyze(spec).issues] == ["An open question is still unanswered"]


def test_new_questions_join_an_existing_decisions_section():
    spec = "Editors can publish an article.\n\n## Decisions\n- Launch market: Norway first.\n\n## Contacts\nAsk the web team."
    rewrite = analyze(spec).rewritten_spec
    before, after = rewrite.split("- If it fails: [Decide: ")
    assert before == "Editors can publish an article.\n\n## Decisions\n- Launch market: Norway first.\n"
    assert after.endswith("\n\n## Contacts\nAsk the web team.")
    assert analyze(rewrite).rewritten_spec == rewrite


# "TBD" and friends, typed by hand

CLEAN = "Editors can publish an article of up to 900 words. If publishing fails, the editor sees an error."


@pytest.mark.parametrize("marker", ["TBD", "tbd", "TBC", "TODO", "to be decided", "To be confirmed", "(TBD)", "[TBC]", "[TODO: ask legal]", "TBD: ask legal"])
def test_a_typed_marker_is_an_open_question(marker):
    assert analyze(CLEAN).issues == []
    report = analyze(f"{CLEAN} Published articles are kept for {marker}.")
    assert [issue.title for issue in report.issues] == ["An open question is still unanswered"]
    assert marker.strip("()[]").split(":")[0] in report.issues[0].evidence
    assert report.verdict != "compiles"
    assert analyze(report.rewritten_spec).score == report.score
    assert marker in report.rewritten_spec


@pytest.mark.parametrize("line", [
    "TODO: show an error message when publishing fails",
    "- TBD: the editor sees an error if publishing fails",
    "TODO show an error message when publishing fails",
    "[TBC: publishing fails with an error]",
])
def test_a_note_to_decide_something_does_not_settle_it(line):
    titles = {issue.title for issue in analyze(f"Editors can publish an article.\n\n{line}").issues}
    assert {"Failure behavior is not specified", "An open question is still unanswered"} <= titles


def test_a_note_ends_with_its_sentence():
    report = analyze("Editors can publish an article. TODO: check the word limit. Editors can delete any article.")
    assert "delete" in report.intent.actions


@pytest.mark.parametrize("text", [
    "Users can add a todo to a list. If saving fails, the user sees an error.",
    "Users can share a TODO list with a friend. If sharing fails, the user sees an error.",
    "The winner is to be decided by a vote. Members can vote once. If voting fails, the member sees an error.",
])
def test_ordinary_uses_of_the_words_are_not_open_questions(text):
    assert "An open question is still unanswered" not in {issue.title for issue in analyze(text).issues}


@pytest.mark.parametrize("marker", ["TBD", "TBC", "TODO", "todo", "to be decided", "TBD, probably 30 minutes"])
def test_a_typed_marker_never_answers_a_question(marker):
    before = analyze(RESET, "Password reset")
    after = analyze(fill(before.rewritten_spec, lambda *_: marker), "Password reset")
    assert (after.score, found(after)) == (before.score, found(before))


# One gap, one question


@pytest.mark.parametrize("vague", ["The link should expire after some time.", "The link expires soon.", "Reset links are only valid for a while."])
def test_a_vague_link_expiry_is_asked_about_once(vague):
    before = analyze(f"Users can request a password reset link by email. {vague}", "Password reset")
    assert sum("expir" in line.lower() or "some time" in line or "soon" in line for line in before.rewritten_spec.split("## Decisions")[1].splitlines()) == 1
    assert "- Link expiry: [Decide: link expiry time]" in before.rewritten_spec
    answered = analyze(before.rewritten_spec.replace("[Decide: link expiry time]", "30 minutes"), "Password reset")
    assert "Unverifiable language needs a measurable target" not in {issue.title for issue in answered.issues}
    assert "Link expiry: [Decide" not in answered.rewritten_spec


def test_other_vague_words_in_the_same_sentence_are_still_asked_about():
    rewrite = analyze("Users can request a password reset link by email. The link should be simple and expire after some time.").rewritten_spec
    assert '- "simple" in "The link should be simple and expire after some time": [Decide: ' in rewrite
    assert "- Link expiry: [Decide: link expiry time]" in rewrite


def test_a_vague_expiry_outside_a_password_reset_keeps_its_own_question():
    rewrite = analyze("Hosts can invite guests by email. Invitations expire after some time.").rewritten_spec
    assert '- "some time" in "Invitations expire after some time": [Decide: ' in rewrite


# Questions that do not fit

MORE = re.compile(r"\n\n(\d+) more open questions? (?:is|are) listed in the issues\.$")


def _long(size, sentence="Editors can quickly publish article{0}. "):
    return "".join(sentence.format(number) for number in range(1000))[:size].rsplit(".", 1)[0] + "."


@pytest.mark.parametrize("size", [6000, 11000, 11900, 11960, 11999])
@pytest.mark.parametrize("bulleted", [False, True])
def test_a_long_rewrite_says_how_many_questions_were_left_out(size, bulleted):
    text = _long(size, "- Editors can quickly publish article{0}.\n" if bulleted else "Editors can quickly publish article{0}. ")
    report = analyze(text, "Long")
    asked = len(PLACEHOLDER.findall(report.rewritten_spec))
    left_out = MORE.search(report.rewritten_spec)
    assert left_out and int(left_out.group(1)) == len(report.issues) - asked > 0
    again = analyze(report.rewritten_spec, "Long")
    assert (again.score, found(again), again.rewritten_spec) == (report.score, found(report), report.rewritten_spec)


def test_the_note_goes_away_once_everything_fits():
    report = analyze("Editors can publish an article.\n\n## Decisions\n- If it fails: [Decide: what happens]\n\n4 more open questions are listed in the issues.")
    assert "more open question" not in report.rewritten_spec
    assert [issue.title for issue in report.issues] == ["Failure behavior is not specified"]


def test_a_short_rewrite_has_no_such_note(reports):
    assert not any("listed in the issues" in report.rewritten_spec for report in reports.values())


@pytest.mark.parametrize("size", [11900, 11999])
def test_the_longest_rewrite_still_fits_the_api(size):
    from backend.app.main import app

    client = TestClient(app)
    text = _long(size)
    first = client.post("/api/analyze", json={"title": "Long", "spec_text": text}).json()
    second = client.post("/api/analyze", json={"title": "Long", "spec_text": first["rewritten_spec"], "source_spec_text": text})
    assert second.status_code == 200 and second.json()["score"] == first["score"]


# What the Fix button adds to a spec


@corpus
def test_a_fix_adds_the_question_and_only_an_answer_settles_it(spec_id, reports):
    report, text = reports[spec_id], spec_text(SPECS[spec_id])
    for issue in report.issues:
        assert issue.to_answer or issue.title == "An open question is still unanswered"
        if not issue.to_answer:
            continue
        added = f"{text}\n\n## Decisions\n" + "\n".join(issue.to_answer)
        asked = analyze(added, SPECS[spec_id]["title"])
        assert (asked.score, found(asked)) == (report.score, found(report))
        answered = analyze(fill(added, real_answer), SPECS[spec_id]["title"])
        assert answered.score > report.score or report.score == 0
