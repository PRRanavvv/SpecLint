"""The sample report shown at once, and what happens while the free server is asleep."""

import json
from pathlib import Path
import re

import pytest

from backend.app.analyzer import analyze_spec
from backend.app.examples import EXAMPLES
from scripts.build_sample import SAMPLE_PATH, build
from tests.test_frontend import REPORT, SPEC, pytestmark, run, shared  # noqa: F401

PAGE = (Path(__file__).parents[1] / "frontend" / "static" / "index.html").read_text(encoding="utf-8")
TEXT = "Tutors can delete any worksheet."
ASLEEP = {"GET /api/health": {"offline": True}}
READY = "replies['GET /api/health'] = { body: { status: 'ok', app: 'SpecLint' } };"
STATUS = "out.hidden = els.editorStatus.hidden; out.status = els.editorStatus.innerHTML;"


def words(html):
    return re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", html)).replace("&#39;", "'").strip()


# The sample


def test_the_sample_report_is_what_the_analyzer_says_today():
    assert SAMPLE_PATH.read_text(encoding="utf-8") == build(), "Run: python -m scripts.build_sample"


def test_the_page_starts_with_the_spec_the_sample_is_about():
    title = re.search(r'id="titleInput"[^>]*value="([^"]*)"', PAGE).group(1)
    text = re.search(r'<textarea id="specInput"[^>]*>(.*?)</textarea>', PAGE, re.S).group(1)
    assert (title, text) == (EXAMPLES[0].title, EXAMPLES[0].spec_text)
    assert PAGE.index("/static/sample.js") < PAGE.index("/static/app.js")


def test_the_landing_page_and_the_tool_start_from_the_same_feature():
    landing = (Path(__file__).parents[1] / "frontend" / "static" / "landing.html").read_text(encoding="utf-8")
    assert EXAMPLES[0].spec_text in words(re.search(r'id="spec"[^>]*>(.*?)</p>', landing, re.S).group(1))


def test_only_the_last_example_has_no_gaps():
    found = [len(analyze_spec(example.title, example.spec_text).issues) for example in EXAMPLES]
    assert all(found[:-1]) and found[-1] == 0


def test_the_sample_is_there_before_any_answer_and_is_labelled():
    out = run("out.score = els.scoreValue.textContent; out.shown = !els.report.hidden; out.label = !els.sampleNote.hidden; out.issues = els.issuesList.innerHTML; out.requests = requests.map(({ url }) => url); out.examples = els.exampleSelect.innerHTML; out.history = state.history.length;", ASLEEP)
    sample = json.loads(re.search(r"\{.*\}", SAMPLE_PATH.read_text(encoding="utf-8"), re.S).group(0))["report"]
    assert out["shown"] and out["label"] and out["score"] == str(sample["score"])
    assert out["issues"].count('<li class="issue') == len(sample["issues"])
    assert all(example.title in out["examples"] for example in EXAMPLES)
    assert set(out["requests"]) == {"/api/health"} and out["history"] == 0
    assert re.search(r'id="sampleNote"[^>]*>Sample<span class="wide"> report</span>', PAGE)


def test_the_label_goes_with_the_first_real_report_and_comes_back_with_undo():
    out = run(f"els.specInput.value = '{TEXT}'; await analyze(); out.real = els.sampleNote.hidden; clearSpec(); undo(); out.still = els.sampleNote.hidden;")
    assert out == {"real": True, "still": True}
    out = run("clearSpec(); undo(); out.label = !els.sampleNote.hidden;")
    assert out == {"label": True}


def test_a_shared_link_is_not_called_a_sample():
    assert run("out.label = els.sampleNote.hidden;", hash=shared({"report": REPORT, "spec": SPEC})) == {"label": True}


def test_text_the_browser_kept_after_a_reload_is_not_passed_off_as_the_sample():
    out = run("out.label = els.sampleNote.hidden; out.sent = requests.filter(({ method }) => method === 'POST').map(({ body }) => JSON.parse(body).spec_text);", page={"#specInput": TEXT})
    assert out == {"label": True, "sent": [TEXT]}


# Waking


def test_the_api_is_woken_when_the_page_opens_without_a_key_or_a_preflight():
    out = run("out.first = requests[0];")
    assert out["first"] == {"url": "/api/health", "method": "GET", "headers": {}, "body": None}


def test_a_press_before_the_server_is_up_waits_and_then_runs_by_itself():
    steps = f"els.specInput.value = '{TEXT}'; const going = analyze(); await tick(3000); {STATUS} out.text = els.specInput.value; out.sample = !els.report.hidden; out.sent = requests.filter(({{ method }}) => method === 'POST').length; {READY} await tick(3000); await going; out.after = els.editorStatus.hidden; out.verdict = state.report.spec_version_id; out.button = els.analyzeButton.textContent;"
    out = run(steps, ASLEEP)
    assert not out["hidden"] and "Waking the analyzer, this can take about a minute" in words(out["status"])
    assert out["text"] == TEXT and out["sample"] and out["sent"] == 0
    assert out["after"] and out["verdict"] == REPORT["spec_version_id"] and out["button"] == "Check it"


def test_a_server_that_answers_at_once_shows_no_waking_message():
    out = run(f"els.specInput.value = '{TEXT}'; await analyze(); out.said = written.some((html) => html.includes('Waking'));")
    assert out == {"said": False}


def test_after_90_seconds_there_is_a_retry_that_works():
    steps = f"els.specInput.value = '{TEXT}'; const going = analyze(); await tick(88000); out.early = els.editorStatus.innerHTML; await tick(3000); await going; {STATUS} out.text = els.specInput.value; out.button = els.analyzeButton.textContent; {READY} await retry(); out.verdict = state.report.spec_version_id; out.after = els.editorStatus.hidden;"
    out = run(steps, ASLEEP)
    assert "Waking" in out["early"] and "data-retry" not in out["early"]
    assert "data-retry" in out["status"] and "isn't answering" in words(out["status"]) and "sample" in words(out["status"])
    assert out["text"] == TEXT and out["button"] == "Check it" and out["verdict"] == REPORT["spec_version_id"] and out["after"]


def test_the_90_seconds_start_when_someone_starts_to_wait():
    out = run(f"await tick(80000); els.specInput.value = '{TEXT}'; const going = analyze(); await tick(60000); {STATUS} await tick(40000); await going; out.end = els.editorStatus.innerHTML;", ASLEEP)
    assert "Waking" in out["status"] and "data-retry" in out["end"]


def test_what_is_typed_while_waiting_is_what_gets_analyzed():
    steps = f"els.specInput.value = '{TEXT}'; const going = analyze(); await tick(3000); els.specInput.value += ' More.'; onSpecInput(); {STATUS} {READY} await tick(3000); await going; out.sent = requests.filter(({{ method }}) => method === 'POST').map(({{ body }}) => JSON.parse(body).spec_text); out.stale = els.staleNote.hidden;"
    out = run(steps, ASLEEP)
    assert not out["hidden"] and "Waking" in out["status"]
    assert out["sent"] == [f"{TEXT} More."] and out["stale"]


def test_pressing_analyze_twice_while_waiting_runs_once():
    out = run(f"els.specInput.value = '{TEXT}'; const one = analyze(); await tick(3000); const two = analyze(); await tick(2000); {READY} await tick(3000); await one; await two; out.sent = requests.filter(({{ method }}) => method === 'POST').length;", ASLEEP)
    assert out == {"sent": 1}


@pytest.mark.parametrize(("leave", "button"), [("clearSpec();", "Check it"), ("undo();", "Check it")])
def test_clearing_or_undoing_while_waiting_drops_the_run(leave, button):
    out = run(f"els.exampleSelect.value = '1'; const going = loadExample(); await tick(3000); {STATUS} {leave} {READY} await tick(3000); await going; out.sent = requests.filter(({{ method }}) => method === 'POST').length; out.button = els.analyzeButton.textContent; out.later = els.editorStatus.innerHTML;", ASLEEP)
    assert "Waking" in out["status"] and "Undo" in out["status"]
    assert out["sent"] == 0 and out["button"] == button and "Waking" not in out["later"]


@pytest.mark.parametrize("reply", [{"offline": True}, {"status": 502}, {"status": 503}, {"status": 504}])
def test_a_server_that_fell_asleep_again_is_woken_and_the_run_repeated(reply):
    steps = f"els.specInput.value = '{TEXT}'; await analyze(); const good = replies['POST /api/analyze']; replies['POST /api/analyze'] = {json.dumps(reply)}; replies['GET /api/health'] = {{ offline: true }}; els.specInput.value += ' More.'; const going = analyze(); await tick(3000); {STATUS} replies['POST /api/analyze'] = good; {READY} await tick(3000); await going; out.after = els.editorStatus.hidden; out.stale = els.staleNote.hidden;"
    out = run(steps)
    assert "Waking" in out["status"] and out["after"] and out["stale"]


def test_a_server_that_is_up_but_cannot_be_used_is_not_asked_forever():
    out = run(f"els.specInput.value = '{TEXT}'; replies['POST /api/analyze'] = {{ offline: true }}; await analyze(); out.sent = requests.filter(({{ method }}) => method === 'POST').length; {STATUS}")
    assert out["sent"] == 2 and "data-retry" in out["status"]


def test_without_a_connection_it_says_so_at_once():
    out = run(f"navigator.onLine = false; els.specInput.value = '{TEXT}'; await analyze(); {STATUS} out.text = els.specInput.value;", ASLEEP)
    assert "offline" in words(out["status"]) and "data-retry" in out["status"] and out["text"] == TEXT


def test_a_page_that_is_not_the_api_does_not_count_as_awake():
    """A static host answers /api/health with its own page when the API address is missing."""
    out = run(f"els.specInput.value = '{TEXT}'; const going = analyze(); await tick(95000); await going; {STATUS} out.sent = requests.filter(({{ method }}) => method === 'POST').length;", {"GET /api/health": {"body": {"hello": "there"}}})
    assert out["sent"] == 0 and "data-retry" in out["status"]


def test_reaching_the_limit_says_when_to_try_again():
    reply = {"status": 429, "body": {"detail": "Too many requests.", "retry_after": 37}}
    out = run(f"els.specInput.value = '{TEXT}'; replies['POST /api/analyze'] = {json.dumps(reply)}; await analyze(); {STATUS} out.text = els.specInput.value;")
    assert "limit" in words(out["status"]) and "37 seconds" in words(out["status"]) and out["text"] == TEXT


# An idea typed on the landing page

SENT = "out.sent = requests.filter(({ method }) => method === 'POST').map(({ body }) => JSON.parse(body).spec_text);"


def test_an_idea_from_the_landing_page_is_checked_at_once_and_only_once():
    out = run(f"{SENT} out.text = els.specInput.value; out.left = [...handedOver.keys()]; out.label = els.sampleNote.hidden; out.history = state.history.length; out.addresses = addresses;", session={"speclint-idea": TEXT})
    assert out == {"sent": [TEXT], "text": TEXT, "left": [], "label": True, "history": 1, "addresses": []}


def test_an_idea_from_the_landing_page_waits_for_a_sleeping_server():
    out = run(f"out.before = requests.filter(({{ method }}) => method === 'POST').length; await tick(1500); {STATUS} {READY} await tick(5000); {SENT}", ASLEEP, session={"speclint-idea": TEXT})
    assert out["before"] == 0 and out["sent"] == [TEXT] and "Waking" in words(out["status"])


def test_a_share_link_wins_over_an_idea_that_was_left_behind():
    out = run(f"{SENT} out.text = els.specInput.value; out.left = [...handedOver.keys()];", session={"speclint-idea": TEXT}, hash=shared({"report": REPORT, "spec": SPEC}))
    assert out == {"sent": [], "text": SPEC, "left": []}


def test_without_an_idea_or_storage_the_sample_is_shown_as_before():
    assert run(f"{SENT} out.label = !els.sampleNote.hidden;", blocked=True) == {"sent": [], "label": True}


def test_the_forms_say_that_the_server_keeps_the_sentence():
    """The landing page says that ideas aren't saved. A record keeps the sentence it is about, so it says so first."""
    out = run("const issue = SAMPLE.report.issues[0]; out.forms = [decisionForm(issue), suppressionForm(issue)];")
    for form in out["forms"]:
        assert "the sentence it's about are saved on our server and deleted 30 days after the last change" in words(form)
        assert words(form).index("saved on our server") < words(form).index("Cancel")
