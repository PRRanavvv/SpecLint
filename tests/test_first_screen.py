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
SHARED = (STATIC / "site.css").read_text(encoding="utf-8")
LIST = "out.html = els.issuesList.innerHTML;"


def rows(html):
    return re.findall(r"<li class=\"issue.*?</li>", html, re.S)


# Issues


def shown(row):
    """What a row shows without being opened, and what opening it adds."""
    body = re.search(r'<div class="more[^"]*" id="more-[^"]*"( hidden)?>(.*)', row, re.S)
    return row[: body.start()], body.group(2), not body.group(1)


def buttons(html):
    return re.findall(r">(\w+)</button>", html)


def test_only_the_open_issue_shows_its_actions_and_one_stands_out():
    issues = rows(run(START + LIST)["html"])
    assert len(issues) == len(REPORT["issues"])
    for number, issue in enumerate(issues):
        closed, body, is_open = shown(issue)
        assert is_open == (number == 0)
        assert "data-action" not in closed  # nothing to press but the row itself
        assert buttons(body) == ["Fix", "Decide", "Accept"]
        assert body.count("btn-main") == 1 and re.search(r"btn-main[^>]*>Fix<", body)


def test_a_closed_row_is_only_a_title_and_a_severity():
    _, second, *_ = rows(run(START + LIST)["html"])
    row = re.search(r'<button class="issue-row"[^>]*aria-expanded="false"[^>]*>(.*?)</button>', second, re.S).group(1)
    issue = REPORT["issues"][1]
    assert re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", row)).replace("&#39;", "'").strip() == f"{issue['title']} {issue['severity'].capitalize()}"
    assert issue["evidence_quotes"][0].replace("'", "&#39;") in shown(second)[1]  # the sentence is inside


def test_nothing_in_the_issue_list_waits_for_a_mouse():
    for rule in re.findall(r"[^{}]*:hover[^{]*\{[^}]*\}", STYLES):
        assert not re.search(r"display|visibility|opacity|height", rule), rule


PRESS = "const press = (id) => toggleIssue({ dataset: { toggle: id }, getBoundingClientRect: () => ({ top: 0 }) }); const ids = state.report.issues.map((issue) => issue.id); const opened = () => { renderIssues(); return [...els.issuesList.innerHTML.matchAll(/aria-expanded=\"true\"[^>]*data-toggle=\"(\\w+)\"/g)].map((match) => match[1]); };"


def test_one_issue_is_open_at_a_time():
    out = run(START + PRESS + "out.ids = ids; press(ids[1]); out.second = opened(); out.mark = els.specMarks.innerHTML; press(ids[1]); out.none = opened();")
    assert out["second"] == [out["ids"][1]] and out["none"] == []
    assert REPORT["issues"][1]["evidence_quotes"][0] in re.search(r"<mark[^>]*>(.*?)</mark>", out["mark"]).group(1).replace("&#39;", "'")


def test_something_worth_checking_shares_the_one_open_place():
    extra = {**ISSUE, "id": "issue_aaaaaaaaaa", "title": "Maybe vague", "severity": "low", "to_answer": []}
    out = run(START + PRESS + "press('issue_aaaaaaaaaa'); out.main = opened(); out.worth = els.worthList.innerHTML;", {"POST /api/analyze": {"body": {**REPORT, "worth_checking": [extra]}}})
    assert out["main"] == [] and 'aria-expanded="true"' in out["worth"]


def test_the_next_issue_opens_when_one_is_decided():
    out = run(START + PRESS + "out.ids = ids; state.decisions[ids[0]] = { status: 'decided', decisionNote: 'Yes', owner: 'Sam' }; afterRecordChange(); out.opened = opened();")
    assert out["opened"] == [out["ids"][1]]


def test_a_form_takes_the_place_of_the_actions():
    first = rows(run(START + "openForm('decidingIssueId', state.report.issues[0].id);" + LIST)["html"])[0]
    assert buttons(first) == ["Cancel"] and "Save decision" in first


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
    name = "decided" if kind == "decisions" else "accepted"
    out = run(START + f"out.open = rowsShown('action').length; state.issueFilter = '{name}'; renderReport(); {LIST}", replies)
    assert out["open"] == len(REPORT["issues"]) - 1
    [settled] = rows(out["html"])
    assert buttons(settled) == ["Reopen"]
    assert "Priya Private" in settled and "Ask first" in settled


def test_a_changed_decision_is_open_and_first():
    replies = {"GET /api/decisions": {"body": [record("decisions", issue_id=REPORT["issues"][-1]["id"], status="pending_review")]}}
    issues = rows(run(START + LIST, replies)["html"])
    assert len(issues) == len(REPORT["issues"])
    assert buttons(issues[0]) == ["Reconfirm", "Reopen"]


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
    assert out["same"] and out["text"] == "Tutors can delete every worksheet, whatever." and out["button"] == "Check it"


@pytest.mark.parametrize(("text", "says"), [("", "Nothing to check yet"), ("too short", "read as a requirement yet")])
def test_too_little_text_is_explained_without_a_request(text, says):
    out = run(KEPT + f"requests.length = 0; els.specInput.value = {json.dumps(text)};" + AFTER + "out.requests = requests.length;")
    assert says in out["status"].replace("&#39;", "'") and out["same"] and out["requests"] == 0


def test_a_slow_first_answer_says_the_server_is_waking():
    steps = "window.setTimeout = (run, ms) => { if (ms >= 3000 && ms < 10000) run(); return 1; }; els.specInput.value = 'Tutors can delete any worksheet.'; const running = analyze(); out.during = els.editorStatus.innerHTML; out.button = els.analyzeButton.textContent; await running; out.after = els.editorStatus.hidden;"
    out = run(steps)
    assert "Waking the analyzer" in out["during"] and out["button"] == "Checking"
    assert out["after"] is True


def test_editing_marks_the_results_as_older_without_changing_them():
    out = run(START + "els.specInput.value += ' More.'; onSpecInput(); out.stale = els.staleNote.hidden; await analyze(); out.fresh = els.staleNote.hidden;")
    assert (out["stale"], out["fresh"]) == (False, True)


def test_clearing_shows_what_to_do_next():
    out = run(START + "clearSpec(); out.report = els.report.hidden; out.empty = els.noResults.hidden;")
    assert (out["report"], out["empty"]) == (True, False)


def test_a_clean_spec_says_so():
    clean = {**analyze_spec("Kept", "Tutors can publish a worksheet of up to 9 pages. If publishing fails, the tutor sees an error.").model_dump(mode="json"), "spec_version_id": "spec_1"}
    assert clean["issues"] == []
    out = run(START + LIST + "out.count = els.issueCount.textContent; out.verdict = els.verdictText.textContent;", {"POST /api/analyze": {"body": clean}})
    assert "None of the checks found a gap" in out["html"] and out["count"] == "No gaps found" and out["verdict"] == "No gaps found"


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
    assert not re.search(r"(?:src|href)=\"https?://(?!github\.com)", PAGE) and "http" not in STYLES + SHARED
    assert re.findall(r'url\("([^"]+\.woff2)"\)', STYLES + SHARED) == ["/static/fonts/Geologica-Latin.woff2"]
    assert {path.name for path in (STATIC / "fonts").iterdir()} == {"Geologica-Latin.woff2", "Geologica-LICENSE.txt"}
    assert "SIL Open Font License" in (STATIC / "fonts" / "Geologica-LICENSE.txt").read_text(encoding="utf-8")
    assert 'rel="icon"' in PAGE and (STATIC / "favicon.svg").exists()


def test_the_tool_has_the_landing_pages_header():
    landing = (STATIC / "landing.html").read_text(encoding="utf-8")
    header = lambda page: re.search(r'<header class="top">(.*?)</header>', page, re.S).group(1)  # noqa: E731
    one, two = (re.findall(r'<path[^>]*>|href="/?(#\w+|https[^"]+)"', header(page)) for page in (landing, PAGE))
    assert [link for link in one if link not in ("#top", "#idea")] == two
    for page in (landing, PAGE):
        assert '<link rel="stylesheet" href="/static/site.css" />' in page
    assert not re.search(r"#[0-9a-f]{3,8}\b", re.sub(r"(?m)^[^{\n]*\{", "", STYLES))  # every colour is a shared one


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

    def mixed(ink, ground, part):
        return "#" + "".join(f"{round(int(ink[at:at + 2], 16) * part + int(ground[at:at + 2], 16) * (1 - part)):02x}" for at in (1, 3, 5))

    for selector in (r":root", r':root\[data-theme="dark"\]'):
        colours = dict(re.findall(r"--([\w-]+): (#[0-9a-f]{6});", re.search(selector + r" \{(.*?)\n\}", SHARED, re.S).group(1)))
        for ground in ("bg", "raise"):
            for ink in ("ink", "soft", "crit"):
                assert contrast(colours[ink], colours[ground]) >= 4.5, (selector, ink, ground)
            assert contrast(colours["ink"], mixed(colours["tone"], colours[ground], 0.2)) >= 4.5  # a marked sentence
            assert contrast(colours["ink"], mixed(colours["ink"], colours[ground], 0.15)) >= 4.5  # a quiet button
            assert contrast(colours["tone"], colours[ground]) >= 3  # the focus ring
        assert contrast(colours["btn-ink"], colours["btn"]) >= 4.5


def test_motion_is_short_and_can_be_turned_off():
    for value in re.findall(r"(?:transition|animation)[\w-]*: ([^;]+);", STYLES):
        assert all(100 <= int(ms) <= 250 for ms in re.findall(r"(\d+)ms", value)), value
        assert not re.search(r"\b\d*\.?\d+s\b", value), value
    assert "prefers-reduced-motion: reduce" in SHARED and "gradient" not in STYLES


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


def test_strictness_and_domain_wait_inside_context_with_their_defaults():
    panel = re.search(r'<fieldset id="contextPanel"[^>]* hidden>(.*?)</fieldset>', PAGE, re.S).group(1)
    assert re.findall(r'<select id="(\w+)"', panel) == ["strictnessSelect", "domainSelect"]
    assert '<option value="balanced" selected>' in panel and panel.index('value="general"') < panel.index('value="fintech"')


def test_the_closed_context_button_says_how_much_was_changed():
    out = run("out.none = els.contextButton.textContent; els.strictnessSelect.value = 'ruthless'; els.domainSelect.value = 'health'; onSettingChange(); out.two = els.contextButton.textContent; clearSpec(); out.kept = els.contextButton.textContent;")
    assert out == {"none": "Context", "two": "Context (2)", "kept": "Context (2)"}


def test_a_new_question_joins_the_decisions_section_wherever_it_is():
    text = "Tutors can delete any worksheet.\n\n## Decisions\n- Limit: 9 pages\n\n## Notes\nWritten by Sam."
    assert run(f"out.text = withDecisions({json.dumps(text)}, ['- Who: [Decide: who]']);")["text"] == text.replace("9 pages\n", "9 pages\n- Who: [Decide: who]\n")


def test_an_answer_that_arrives_after_clearing_is_dropped():
    out = run("els.specInput.value = 'Tutors can delete any worksheet.'; const running = analyze(); clearSpec(); await running; out.report = state.report; out.shown = !els.report.hidden;")
    assert out["report"] is None and not out["shown"]


def test_the_example_menu_names_the_example_only_while_it_is_in_the_editor():
    out = run("els.specInput.value = state.examples[1].spec_text; onSpecInput(); out.same = els.exampleSelect.value; els.specInput.value += ' More.'; onSpecInput(); out.edited = els.exampleSelect.value;")
    assert (out["same"], out["edited"]) == ("1", "")


def test_the_summary_does_not_pin_every_gap_on_one_thing():
    report = analyze_spec("Tools", "Users can share documents with anyone using a public link. Editors must publish every post. Editors cannot publish any post.")
    assert "about" not in report.summary and "serious gap" in report.summary


def test_the_decision_form_asks_its_question_once():
    out = run(START + "openForm('decidingIssueId', state.report.issues[0].id);" + LIST)
    first = rows(out["html"])[0]
    assert "decision-form" in first and first.count(REPORT["issues"][0]["to_decide"].replace("'", "&#39;")) == 1


# Clear, and taking it back

LOOK = "const look = () => JSON.stringify([els.titleInput.value, els.specInput.value, els.strictnessSelect.value, els.domainSelect.value, state.report?.score ?? null, state.openIssueId, els.report.hidden, els.staleNote.hidden, els.specMarks.innerHTML]);"
CLEARED = START + LOOK + "els.titleInput.value = 'My title'; els.specInput.value += ' One more line.'; onSpecInput(); const before = look(); clearSpec();"


def test_clearing_happens_at_once_and_offers_undo():
    out = run(CLEARED + "out.text = [els.titleInput.value, els.specInput.value]; out.report = els.report.hidden; out.status = els.editorStatus.innerHTML; out.hidden = els.editorStatus.hidden;")
    assert out["text"] == ["", ""] and out["report"] is True and out["hidden"] is False
    assert re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", out["status"])).strip() == "Text cleared. Undo"
    assert "confirm(" not in SCRIPT


def test_undo_brings_back_title_text_settings_and_results():
    out = run(CLEARED + "els.strictnessSelect.value = 'ruthless'; els.domainSelect.value = 'health'; onSettingChange(); undo(); out.same = look() === before; out.status = els.editorStatus.hidden;")
    assert out == {"same": True, "status": True}


def test_undo_goes_away_with_the_next_edit():
    for edit in ("els.specInput.value = 'T'; onSpecInput();", "els.titleInput.value = 'T'; onTitleInput();"):
        out = run(CLEARED + edit + "out.hidden = els.editorStatus.hidden; undo(); out.report = state.report;")
        assert out["hidden"] is True and out["report"] is None


def test_undo_goes_away_with_the_next_analysis():
    out = run(CLEARED + "els.specInput.value = 'Tutors can delete any worksheet.'; await analyze(); out.hidden = els.editorStatus.hidden; undo(); out.text = els.specInput.value;")
    assert out == {"hidden": True, "text": "Tutors can delete any worksheet."}


def test_pressing_analyze_or_clear_on_an_empty_editor_keeps_undo():
    out = run(CLEARED + "await analyze(); out.status = els.editorStatus.innerHTML; clearSpec(); undo(); out.same = look() === before;")
    assert "Nothing to check yet" in out["status"] and "Undo" in out["status"] and out["same"]


def test_clearing_an_empty_page_offers_nothing_to_undo():
    out = run(CLEARED + "els.specInput.value = 'T'; onSpecInput(); els.specInput.value = ''; onSpecInput(); clearSpec(); out.hidden = els.editorStatus.hidden;")
    assert out["hidden"] is True


# The other three ways to lose what is in the editor

HALF_TYPED = START + LOOK + "els.titleInput.value = 'My title'; els.specInput.value += ' One more line.'; onSpecInput(); const before = look();"
REPLACING = {
    "Example loaded.": "state.examples = [{ title: 'Password reset flow', spec_text: 'Users can reset their password by email.' }]; els.exampleSelect.value = '0'; await loadExample();",
    "Earlier run restored.": "state.history = [{ title: 'Older', specText: 'Tutors can delete any worksheet.', strictness: 'ruthless', domain: 'health', riskOverlays: [] }]; await restoreHistoryRun(0);",
    "Rewrite in use.": "await useRewrite();",
}
STATUS = "out.hidden = els.editorStatus.hidden; out.status = els.editorStatus.innerHTML;"


def words(html):
    return re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", html)).strip()


@pytest.mark.parametrize(("message", "replace"), REPLACING.items())
def test_replacing_the_spec_offers_undo_which_brings_everything_back(message, replace):
    out = run(HALF_TYPED + replace + STATUS + "out.changed = look() !== before; undo(); out.same = look() === before; out.gone = els.editorStatus.hidden;")
    assert out["changed"] and not out["hidden"] and words(out["status"]) == f"{message} Undo"
    assert out["same"] and out["gone"]


@pytest.mark.parametrize("replace", REPLACING.values())
def test_undo_of_a_replacement_goes_away_with_the_next_edit_or_analysis(replace):
    for step in ("onSpecInput();", "await analyze();"):
        out = run(HALF_TYPED + replace + "const now = els.specInput.value;" + step + STATUS + "undo(); out.kept = els.specInput.value === now;")
        assert out["hidden"] and out["kept"]


@pytest.mark.parametrize("replace", REPLACING.values())
def test_undo_is_still_offered_when_the_replacement_cannot_be_analyzed(replace):
    out = run(HALF_TYPED + "replies['POST /api/analyze'] = { offline: true };" + replace + STATUS + "undo(); out.same = look() === before;")
    assert "reach the analyzer" in out["status"] and "Undo" in out["status"] and out["same"]


def test_trying_several_examples_still_undoes_to_the_visitors_own_text():
    two = "state.examples = [{ title: 'A', spec_text: 'Tutors can delete any worksheet.' }, { title: 'B', spec_text: 'Tutors can share any worksheet.' }];"
    out = run(HALF_TYPED + two + "for (const pick of ['0', '1']) { els.exampleSelect.value = pick; await loadExample(); } undo(); out.same = look() === before;")
    assert out["same"]


def test_undo_drops_the_answer_still_on_its_way():
    out = run(HALF_TYPED + "state.examples = [{ title: 'A', spec_text: 'Tutors can delete any worksheet.' }]; els.exampleSelect.value = '0'; const going = loadExample(); undo(); await going; out.same = look() === before; out.button = els.analyzeButton.textContent;")
    assert out == {"same": True, "button": "Check it"}


# Decisions beside the score

SETTLED = "out.score = els.scoreValue.textContent; out.settled = els.settledText.hidden ? '' : els.settledText.textContent; out.hint = els.settledHint.hidden ? '' : els.settledHint.textContent;"
HINT = "Add the answer to the spec to raise the score."


def test_a_decision_shows_beside_the_score_without_changing_it():
    plain = run(START + SETTLED)
    assert (plain["settled"], plain["hint"]) == ("", "")
    decided = run(START + SETTLED, {"GET /api/decisions": {"body": [record("decisions")]}})
    assert decided["score"] == plain["score"] == str(REPORT["score"])
    assert "1 decided" in decided["settled"] and "accepted" not in decided["settled"] and decided["hint"] == HINT


def test_accepted_risks_are_counted_on_their_own():
    other = record("suppressions", issue_id=REPORT["issues"][1]["id"])
    out = run(START + SETTLED, {"GET /api/decisions": {"body": [record("decisions")]}, "GET /api/suppressions": {"body": [other]}})
    assert "1 decided" in out["settled"] and "1 accepted" in out["settled"] and out["hint"] == HINT


def test_how_to_raise_the_score_is_said_once():
    assert PAGE.count(HINT) + SCRIPT.count(HINT) == 1
    out = run(START + "for (const issue of state.report.issues) state.decisions[issue.id] = { status: 'decided', decisionNote: 'Yes', owner: 'Sam' }; renderReport(); out.html = els.issuesList.innerHTML; out.rubric = els.rubricText.textContent;")
    assert "raise" not in out["html"] + out["rubric"]


def test_a_decision_waiting_for_review_is_not_counted_as_decided():
    out = run(START + SETTLED, {"GET /api/decisions": {"body": [record("decisions", status="pending_review")]}})
    assert out["settled"] == ""


def test_a_shared_report_shows_the_count_but_does_not_ask_for_edits():
    saved = {REPORT["issues"][0]["id"]: {"status": "decided", "decisionNote": "Yes", "owner": "Sam"}}
    out = run(SETTLED, hash=shared({"report": REPORT, "spec": SPEC, "decisions": saved}))
    assert "1 decided" in out["settled"] and out["hint"] == ""


@pytest.mark.parametrize(("name", "says"), [("all", "Decided"), ("action", None)])
def test_a_settled_row_says_so_where_it_sits_among_open_ones(name, says):
    issues = rows(run(START + f"state.issueFilter = '{name}'; renderReport();" + LIST, {"GET /api/decisions": {"body": [record("decisions")]}})["html"])
    assert [("Decided" in shown(issue)[0]) for issue in issues] == ([False] * (len(issues) - 1) + [bool(says)])


# What the summary says once something is settled

LEFT = """
    const make = (severity, index) => ({ ...state.report.issues[0], id: `issue_000000000${index}`, severity });
    state.report.issues = SEVERITIES_HERE.map(make);
    for (const index of SETTLED_HERE) state.decisions[`issue_000000000${index}`] = { status: "decided", decisionNote: "Yes", owner: "Sam" };
    renderReport();
    out.summary = els.summaryText.textContent;
"""


@pytest.mark.parametrize(
    ("severities", "settled", "says"),
    [
        (["high", "medium", "low"], [], "1 is serious, and it comes first."),
        (["critical", "high", "low"], [], "2 are serious, and they come first."),
        (["high", "high"], [], "All of them are serious."),
        (["high"], [], "It's a serious one."),
        (["medium", "low"], [], "None of them is serious."),
        (["low"], [], "It isn't a serious one."),
        (["high", "medium", "low"], [0], "The serious gap is settled. 2 smaller issues still open."),
        (["critical", "high", "low"], [0, 1], "The serious gaps are settled. 1 smaller issue still open."),
        (["critical", "high", "low"], [0], "1 serious gap still open."),
        (["medium", "low"], [0], "1 issue still open."),
        (["high", "low"], [0, 1], "Every issue is decided or accepted. The spec itself still has the gaps."),
    ],
)
def test_the_summary_counts_what_is_left(severities, settled, says):
    out = run(START + LEFT.replace("SEVERITIES_HERE", json.dumps(severities)).replace("SETTLED_HERE", json.dumps(settled)))
    assert out["summary"] == says


@pytest.mark.parametrize("reading, short", [
    ({"actor": None, "action": "delete", "object": "worksheet", "certain": False, "note": "Nobody is named as doing this."}, "Nobody is named as doing this."),
    ({"actor": "student", "action": "share", "object": "draft", "certain": False, "note": "This sentence was hard to read, so check that this is what you meant."}, "Is this right? student"),
    ({"actor": "teaching assistant", "action": "schedule", "object": "project review session", "certain": True, "note": None}, "</span> teaching assistant"),
])
def test_what_a_phone_shortens_is_still_there_in_full(reading, short):
    out = run(START + "out.line = els.readAs.innerHTML; out.whole = els.wholeReading.innerHTML; out.hidden = els.wholeReading.hidden;",
              {"POST /api/analyze": {"body": {**REPORT, "reading": reading}}})
    assert short in out["line"] and out["hidden"] is False
    for part in ("actor", "action", "object", "note"):
        assert (reading[part] or "Read as") in out["whole"]


def test_a_phone_still_says_how_to_raise_the_score():
    settle = "state.decisions[state.report.issues[0].id] = { status: 'decided', decisionNote: 'Yes', owner: 'Sam' }; renderReport();"
    out = run(START + f"out.before = els.scoreHint.hidden; {settle} out.after = els.scoreHint.hidden; out.says = els.scoreHint.textContent;")
    assert out == {"before": True, "after": False, "says": "Add the answer to the spec to raise the score."}
    fold = PAGE[PAGE.index('<details class="how">'):PAGE.index("</details>")]
    assert 'id="scoreHint" class="narrow"' in fold and 'id="wholeReading" class="narrow"' in fold


VERDICT = """
    state.report.verdict = 'VERDICT_HERE';
    state.report.issues = SEVERITIES_HERE.map((severity, index) => ({ ...state.report.issues[index], severity }));
    for (const index of SETTLED_HERE) state.decisions[state.report.issues[index].id] = { status: 'decided', decisionNote: 'Yes', owner: 'Sam' };
    renderReport();
    out.says = verdictLabel(state.report);
    out.shown = els.verdictText.textContent;
    out.export = reportMarkdown();
"""


@pytest.mark.parametrize(
    ("verdict", "severities", "settled", "says"),
    [
        ("does_not_compile", ["high", "high", "medium"], [], "Still a lot to decide"),
        ("compiles_with_warnings", ["high", "medium"], [], "Not ready yet"),
        ("compiles_with_warnings", ["critical"], [], "Not ready yet"),
        ("compiles", ["high"], [], "Not ready yet"),
        ("compiles_with_warnings", ["high", "high", "low"], [0], "Not ready yet"),  # one of the two is still open
        ("compiles_with_warnings", ["high", "low"], [0], "Nearly there"),
        ("compiles_with_warnings", ["medium", "low"], [], "Nearly there"),
        ("compiles", ["low"], [], "Nearly there"),  # small gaps are still gaps
        ("compiles", [], [], "No gaps found"),
    ],
)
def test_the_verdicts_are_friendly_and_true(verdict, severities, settled, says):
    """"Nearly there" used to be said with a serious gap open."""
    script = VERDICT.replace("VERDICT_HERE", verdict).replace("SEVERITIES_HERE", json.dumps(severities)).replace("SETTLED_HERE", json.dumps(settled))
    out = run(START + script)
    assert out["says"] == out["shown"] == says and f"/100 - {says}\n" in out["export"]
    for old in ("Does not compile", "Compiles", "ready to build"):
        assert old not in SCRIPT and old not in PAGE


def test_the_headline_counts_what_there_is_to_decide():
    out = run(START + "out.first = els.issueCount.textContent; out.export = reportMarkdown(); for (const issue of state.report.issues) state.decisions[issue.id] = { status: 'decided', decisionNote: 'Yes', owner: 'Sam' }; renderReport(); out.last = els.issueCount.textContent;")
    assert out["first"] == f"{len(REPORT['issues'])} things to decide" and out["last"] == "Nothing left to decide"
    assert out["first"] in out["export"] and REPORT["summary"] not in out["export"]


def test_text_that_was_not_understood_says_so():
    unread = {**REPORT, "issues": [], "score": 100, "verdict": "compiles_with_warnings", "summary": "No clear action was found.", "reading": {"actor": None, "action": None, "object": None, "certain": False, "note": ""}}
    assert run(START + "out.summary = els.summaryText.textContent;", {"POST /api/analyze": {"body": unread}})["summary"] == "No clear action was found."


def test_an_issue_asks_for_its_decision_in_one_row():
    body = shown(rows(run(START + LIST)["html"])[0])[1]
    assert re.findall(r"<dt>(.*?)</dt>", body) == ["To decide", "Why"]
    assert body.count("Fix") == 2  # the button and its label


# Clearing everything on a shared computer

WORK = ("speclint-suppressions", "speclint-decisions", "speclint-run-history", "speclint-workspace")
STORED = "out.stored = [...stored.keys(), ...handedOver.keys()];"
SAVED = "stored.set('speclint-stone-theme', 'dark'); state.decisions[state.report.issues[0].id] = { status: 'decided', decisionNote: 'Yes', owner: 'Sam' }; storeDecisions(); storeSuppressions();"


def test_clearing_my_work_asks_first():
    dialog = re.search(r'<dialog id="clearWorkDialog"[^>]*aria-labelledby="(\w+)".*?</dialog>', PAGE, re.S)
    assert f'<h2 id="{dialog.group(1)}">Clear my work from this browser?</h2>' in dialog.group(0)
    assert buttons(dialog.group(0).replace("Clear my work<", "Clear<").replace("Keep it<", "Keep<")) == ["Keep", "Clear"]
    assert "30 days" in dialog.group(0) and "can't undo" in dialog.group(0)
    out = run(START + SAVED + "els.clearWorkDialog.showModal = () => { out.asked = true; }; askToClearWork(); out.text = els.specInput.value;" + STORED)
    assert out["asked"] and out["text"] == SPEC and set(WORK) <= set(out["stored"])


def test_clearing_my_work_leaves_only_the_theme():
    out = run(START + SAVED + "els.strictnessSelect.value = 'ruthless'; clearWork(); out.left = [els.titleInput.value, els.specInput.value, els.strictnessSelect.value, state.report, state.history.length, Object.keys(state.decisions).length, state.replaced]; undo(); out.after = els.specInput.value; out.history = els.historyList.innerHTML; out.status = els.editorStatus.innerHTML;" + STORED)
    assert out["stored"] == ["speclint-stone-theme"]
    assert out["left"] == ["", "", "balanced", None, 0, 0, None] and out["after"] == ""
    assert "Worksheets" not in out["history"] and "data-undo" not in out["status"]


def test_the_next_visitor_gets_a_new_workspace_key():
    out = run(START + "out.first = workspaceKey(); clearWork(); out.second = workspaceKey();")
    assert out["first"] != out["second"]


@pytest.mark.parametrize("work", [
    "els.specInput.value = 'Tutors can delete any worksheet.'; analyze();",
    "saveDecision(state.report.issues[0].id, { owner: 'Sam', decisionNote: 'Yes' });",
    "saveSuppression(state.report.issues[0].id, { owner: 'Sam', reason: 'Fine', expiresAt: '2999-01-01' });",
])
def test_an_answer_on_its_way_does_not_bring_cleared_work_back(work):
    replies = {f"POST /api/{kind}": {"body": record(kind)} for kind in ("decisions", "suppressions")}
    out = run(START + work + "clearWork(); await tick(50); await tick(50); out.report = state.report; out.count = state.history.length + Object.keys(state.decisions).length + Object.keys(state.suppressions).length;" + STORED, replies)
    assert out == {"report": None, "count": 0, "stored": []}


def test_clearing_works_where_storage_is_blocked():
    assert run(START + "clearWork(); out.text = els.specInput.value; out.report = state.report;", blocked=True) == {"text": "", "report": None}
