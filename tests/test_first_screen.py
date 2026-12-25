"""What a visitor sees and can do on the first screen, run in Node when it is installed."""

import json
from pathlib import Path
import re

import pytest

from backend.app.analyzer import analyze_spec
from tests.test_frontend import ISSUE, REPORT, SPEC, START, pytestmark, record, run, shared  # noqa: F401

STATIC = Path(__file__).parents[1] / "frontend" / "static"
PAGE = (STATIC / "index.html").read_text(encoding="utf-8")
SCRIPT = (STATIC / "app.js").read_text(encoding="utf-8")
STYLES = (STATIC / "styles.css").read_text(encoding="utf-8")
LIST = "out.html = els.issuesList.innerHTML;"


def rows(html):
    return re.findall(r"<li class=\"issue.*?</li>", html, re.S)


# Issues


def test_every_open_issue_shows_its_three_actions_and_one_stands_out():
    issues = rows(run(START + LIST)["html"])
    assert len(issues) == len(REPORT["issues"])
    for issue in issues:
        actions = re.search(r'<div class="actions">(.*?)</div>', issue, re.S).group(1)
        assert re.findall(r">(\w+)</button>", actions) == ["Fix", "Decide", "Accept"]
        assert actions.count("btn-main") == 1 and re.search(r"btn-main[^>]*>Fix<", actions)
    hidden_until_hover = re.search(r":hover[^{]*\.actions|\.actions[^{]*\{[^}]*(?:opacity: 0|visibility: hidden|pointer-events: none)", STYLES)
    assert not hidden_until_hover


def test_the_worst_issue_is_open_and_its_sentence_is_marked():
    out = run(START + LIST + "out.marks = els.specMarks.innerHTML;")
    first, *others = rows(out["html"])
    assert 'aria-expanded="true"' in first and all('aria-expanded="false"' in other for other in others)
    marked = re.search(r'<mark class="(\w+)">(.*?)</mark>', out["marks"]).groups()
    assert marked == (REPORT["issues"][0]["severity"], REPORT["issues"][0]["evidence_quotes"][0])


def test_marks_follow_the_text_and_never_become_html():
    text = "Tutors can delete   any\\nworksheet. <img src=x onerror=alert(1)> The process should be simple."
    out = run(START + f"els.specInput.value = `{text}`; renderMarks(); out.marks = els.specMarks.innerHTML; els.specInput.value = 'Something else entirely.'; renderMarks(); out.gone = els.specMarks.innerHTML;")
    assert "<mark" in out["marks"] and "<img" not in out["marks"]
    assert "<mark" not in out["gone"]


@pytest.mark.parametrize("kind", ["decisions", "suppressions"])
def test_a_settled_issue_can_be_reopened(kind):
    replies = {f"GET /api/{kind}": {"body": [record(kind)]}}
    shown = "decided" if kind == "decisions" else "accepted"
    out = run(START + f"out.open = rowsShown('action').length; state.issueFilter = '{shown}'; renderReport(); {LIST}", replies)
    assert out["open"] == len(REPORT["issues"]) - 1
    [settled] = rows(out["html"])
    assert re.findall(r">(\w+)</button>", settled) == ["Reopen"]
    assert "Priya Private" in settled and "Ask first" in settled


def test_a_changed_decision_is_open_and_first():
    replies = {"GET /api/decisions": {"body": [record("decisions", issue_id=REPORT["issues"][-1]["id"], status="pending_review")]}}
    issues = rows(run(START + LIST, replies)["html"])
    assert len(issues) == len(REPORT["issues"])
    assert re.findall(r">(\w+)</button>", issues[0]) == ["Reconfirm", "Reopen"]


# Fix


def test_fix_adds_the_question_and_selects_it():
    out = run(START + "const id = state.report.issues[0].id; applyIssueFix(id); out.once = els.specInput.value; out.selected = els.specInput.selected; applyIssueFix(id); out.twice = els.specInput.value; applyIssueFix(state.report.issues[1].id); out.both = els.specInput.value;")
    [line] = REPORT["issues"][0]["to_answer"]
    assert out["once"] == f"{SPEC}\n\n## Decisions\n{line}"
    assert out["twice"] == out["once"]
    assert out["selected"] == re.search(r"\[Decide: .*\]", line).group(0)
    assert out["both"].count("## Decisions") == 1 and out["both"].startswith(out["once"])
    assert analyze_spec("Worksheets", out["both"]).score == REPORT["score"]


def test_fix_goes_to_a_marker_that_is_already_in_the_spec():
    spec = "Tutors can publish a worksheet of up to 9 pages. If publishing fails, the tutor sees an error. Worksheets are kept for TBD."
    report = {**analyze_spec("Kept", spec).model_dump(mode="json"), "spec_version_id": "spec_1"}
    steps = f"els.specInput.value = {json.dumps(spec)}; await analyze(); applyIssueFix(state.report.issues[0].id); out.text = els.specInput.value; out.selected = els.specInput.selected;"
    out = run(steps, {"POST /api/analyze": {"body": report}})
    assert out["text"] == spec and "TBD" in out["selected"]


# How the spec was read, and what is only worth checking


def test_the_reading_is_one_line_and_says_when_it_is_unsure():
    sure = run(START + "out.line = els.readAs.innerHTML;")["line"]
    assert re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", sure)).strip() == "Read as: tutor then delete then worksheet"
    unsure = {**REPORT, "reading": {"actor": None, "action": "delete", "object": "worksheet", "certain": False, "note": "Nobody is named as doing this."}}
    assert "Nobody is named as doing this." in run(START + "out.line = els.readAs.innerHTML;", {"POST /api/analyze": {"body": unsure}})["line"]


def test_worth_checking_is_a_closed_group_that_is_not_scored():
    extra = {**ISSUE, "id": "issue_aaaaaaaaaa", "title": "Maybe vague", "severity": "low", "to_answer": []}
    report = {**REPORT, "worth_checking": [extra, {**extra, "id": "issue_bbbbbbbbbb"}, {**extra, "id": "issue_cccccccccc"}]}
    out = run(START + LIST + "out.hidden = els.worthChecking.hidden; out.summary = els.worthSummary.innerHTML; out.items = els.worthList.innerHTML;", {"POST /api/analyze": {"body": report}})
    assert not out["hidden"] and "3 things worth checking" in out["summary"] and "not scored" in out["summary"].lower()
    assert "Maybe vague" in out["items"] and "Maybe vague" not in out["html"]
    assert "Fix</button>" not in out["items"] and "severity" not in out["items"]
    assert re.search(r'<details id="worthChecking"[^>]*>', PAGE) and not re.search(r'<details id="worthChecking"[^>]*\bopen\b', PAGE)
    assert run(START + "out.hidden = els.worthChecking.hidden;")["hidden"] is True


# States. The message sits in the editor, so nothing in the results moves.

KEPT = f"{START} const before = els.issuesList.innerHTML; const score = els.scoreValue.textContent;"
AFTER = " await analyze(); out.same = els.issuesList.innerHTML === before && els.scoreValue.textContent === score && !els.report.hidden; out.status = els.editorStatus.innerHTML; out.text = els.specInput.value; out.button = els.analyzeButton.textContent;"


@pytest.mark.parametrize(("reply", "says"), [
    ({"status": 422, "body": {"detail": "This doesn't read as a requirement yet."}}, "read as a requirement yet"),
    ({"status": 422, "body": {"detail": [{"msg": "too short"}]}}, "read as a requirement yet"),
    ({"offline": True}, "reach the analyzer"),
    ({"status": 500, "body": {}}, "analyzer hit a problem"),
    ({"status": 413, "body": {"detail": "This request is too large."}}, "too large"),
])
def test_a_failed_run_explains_itself_and_keeps_the_last_results(reply, says):
    # The first run works. The second one fails.
    steps = KEPT + "replies['POST /api/analyze'] = " + json.dumps(reply) + "; els.specInput.value = 'Tutors can delete every worksheet, whatever.';" + AFTER
    out = run(steps)
    assert says in out["status"].replace("&#39;", "'") and "last run" in out["status"]
    assert out["same"] and out["text"] == "Tutors can delete every worksheet, whatever." and out["button"] == "Analyze"


@pytest.mark.parametrize(("text", "says"), [("", "Nothing to analyze yet"), ("too short", "read as a requirement yet")])
def test_too_little_text_is_explained_without_a_request(text, says):
    out = run(KEPT + f"requests.length = 0; els.specInput.value = {json.dumps(text)};" + AFTER + "out.requests = requests.length;")
    assert says in out["status"].replace("&#39;", "'") and out["same"] and out["requests"] == 0


def test_a_slow_first_answer_says_the_server_is_waking():
    steps = "window.setTimeout = (run, ms) => { if (ms >= 3000 && ms < 10000) run(); return 1; }; els.specInput.value = 'Tutors can delete any worksheet.'; const running = analyze(); out.during = els.editorStatus.innerHTML; out.button = els.analyzeButton.textContent; await running; out.after = els.editorStatus.hidden;"
    out = run(steps)
    assert "Waking the analyzer" in out["during"] and out["button"] == "Analyzing"
    assert out["after"] is True


def test_editing_marks_the_results_as_older_without_changing_them():
    out = run(START + "els.specInput.value += ' More.'; onSpecInput(); out.stale = els.staleNote.hidden; await analyze(); out.fresh = els.staleNote.hidden;")
    assert (out["stale"], out["fresh"]) == (False, True)


def test_clearing_shows_what_to_do_next():
    out = run(START + "resetWorkspace(); out.report = els.report.hidden; out.empty = els.noResults.hidden;")
    assert (out["report"], out["empty"]) == (True, False)


def test_a_clean_spec_says_so():
    clean = {**analyze_spec("Kept", "Tutors can publish a worksheet of up to 9 pages. If publishing fails, the tutor sees an error.").model_dump(mode="json"), "spec_version_id": "spec_1"}
    assert clean["issues"] == []
    out = run(START + LIST + "out.count = els.issueCount.textContent; out.verdict = els.verdictText.textContent;", {"POST /api/analyze": {"body": clean}})
    assert "None of the checks found a gap" in out["html"] and out["count"] == "No issues found" and out["verdict"] == "Compiles"


def test_a_shared_report_offers_nothing_that_would_change_it():
    out = run(LIST + "out.status = els.editorStatus.innerHTML; out.locked = els.specInput.readOnly; runPrimaryAction(); out.open = els.specInput.readOnly;", hash=shared({"report": REPORT, "spec": SPEC}))
    assert "</button>" in out["html"] and not re.search(r">(?:Fix|Decide|Accept|Reopen)</button>", out["html"])
    assert "shared report" in out["status"] and (out["locked"], out["open"]) == (True, False)


# The page itself


def test_no_leftovers_from_the_old_page():
    for text in (PAGE, SCRIPT):
        for old in ("IMPROPER INPUT", "Trust guide", "Intent compiler", "eyebrow", "pipeline", "Compile vague specs"):
            assert old.lower() not in text.lower()


def test_fonts_and_favicon_come_from_this_site():
    assert not re.search(r"(?:src|href)=\"https?://(?!github\.com)", PAGE) and "http" not in STYLES
    fonts = re.findall(r'url\("([^"]+)"\)', STYLES)
    assert len(fonts) == 3
    for path in [*fonts, "/static/favicon.svg"]:
        assert (STATIC / path.removeprefix("/static/")).exists()
    assert "SIL Open Font License" in (STATIC / "fonts" / "LICENSE.txt").read_text(encoding="utf-8")
    assert 'rel="icon"' in PAGE


def test_every_control_has_a_name_and_every_id_the_script_needs_exists():
    ids = set(re.findall(r'\bid="([^"]+)"', PAGE))
    assert set(re.findall(r'querySelector\("#([\w-]+)"\)', SCRIPT)) <= ids
    for tag in re.findall(r"<(?:input|select|textarea)\b[^>]*>", PAGE):
        name = re.search(r'\bid="([^"]+)"', tag)
        wrapped = re.search(r"<label[^>]*>(?:(?!</label>).)*" + re.escape(tag), PAGE, re.S)
        assert wrapped or name and f'for="{name.group(1)}"' in PAGE, tag


def test_the_colours_are_readable():
    def luminance(colour):
        channels = [int(colour[index:index + 2], 16) / 255 for index in (1, 3, 5)]
        red, green, blue = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in channels]
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue

    def contrast(one, two):
        light, dark = sorted((luminance(one), luminance(two)), reverse=True)
        return (light + 0.05) / (dark + 0.05)

    for selector in (r":root", r':root\[data-theme="dark"\]'):
        colours = dict(re.findall(r"--([\w-]+): (#[0-9a-f]{6});", re.search(selector + r" \{(.*?)\n\}", STYLES, re.S).group(1)))
        for ground in ("ground", "paper"):
            for ink in ("ink", "muted", "moss", "critical", "high", "medium", "low"):
                assert contrast(colours[ink], colours[ground]) >= 4.5, (selector, ink, ground)
            assert contrast(colours["line-strong"], colours[ground]) >= 3
        for severity in ("critical", "high", "medium", "low"):
            assert contrast(colours["ink"], colours[f"{severity}-tint"]) >= 4.5
        assert contrast(colours["on-moss"], colours["moss"]) >= 4.5 and contrast(colours["ink"], colours["moss-tint"]) >= 4.5


def test_motion_is_short_and_can_be_turned_off():
    for value in re.findall(r"(?:transition|animation)[\w-]*: ([^;]+);", STYLES):
        assert all(100 <= int(ms) <= 250 for ms in re.findall(r"(\d+)ms", value)), value
        assert not re.search(r"\b\d*\.?\d+s\b", value), value
    assert "prefers-reduced-motion: reduce" in STYLES and "gradient" not in STYLES


# Smaller promises


def test_a_spec_over_the_limit_is_explained_and_never_cut():
    long = "Tutors can delete any worksheet. " * 400
    out = run(KEPT + f"requests.length = 0; els.specInput.value = {json.dumps(long)}; onSpecInput(); out.typing = els.editorStatus.innerHTML;" + AFTER + "out.requests = requests.length;")
    assert "too long" in out["typing"] and "12,000" in out["status"]
    assert out["text"] == long and out["same"] and out["requests"] == 0
    assert "maxlength" not in re.search(r"<textarea[^>]*>", PAGE).group(0)


def test_changing_a_setting_runs_again_with_it():
    out = run(START + "requests.length = 0; els.strictnessSelect.value = 'ruthless'; onSettingChange(); out.sent = JSON.parse(requests[0].body).strictness;")
    assert out["sent"] == "ruthless"


def test_a_new_question_joins_the_decisions_section_wherever_it_is():
    text = "Tutors can delete any worksheet.\n\n## Decisions\n- Limit: 9 pages\n\n## Notes\nWritten by Sam."
    assert run(f"out.text = withDecisions({json.dumps(text)}, ['- Who: [Decide: who]']);")["text"] == text.replace("9 pages\n", "9 pages\n- Who: [Decide: who]\n")


def test_an_answer_that_arrives_after_clearing_is_dropped():
    out = run("els.specInput.value = 'Tutors can delete any worksheet.'; const running = analyze(); resetWorkspace(); await running; out.report = state.report; out.shown = !els.report.hidden;")
    assert out["report"] is None and not out["shown"]


def test_the_example_menu_names_the_example_only_while_it_is_in_the_editor():
    replies = {"GET /api/examples": {"body": [{"title": "Worksheets", "spec_text": SPEC}]}}
    out = run(START + "onSpecInput(); out.same = els.exampleSelect.value; els.specInput.value += ' More.'; onSpecInput(); out.edited = els.exampleSelect.value;", replies)
    assert (out["same"], out["edited"]) == ("0", "")


def test_the_summary_does_not_pin_every_gap_on_one_thing():
    report = analyze_spec("Tools", "Users can share documents with anyone using a public link. Editors must publish every post. Editors cannot publish any post.")
    assert "about" not in report.summary and "serious gap" in report.summary


def test_the_decision_form_asks_its_question_once():
    out = run(START + "openForm('decidingIssueId', state.report.issues[0].id);" + LIST)
    first = rows(out["html"])[0]
    assert "decision-form" in first and first.count(REPORT["issues"][0]["test_prompt"].replace("'", "&#39;")) == 1
