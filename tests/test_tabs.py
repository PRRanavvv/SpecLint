"""The four tabs under the results, run in Node when it is installed."""

import html
import json
from pathlib import Path
import re

import pytest

from backend.app.acceptance import MAX_TESTS
from backend.app.analyzer import analyze_spec
from tests.test_frontend import REPORT, SPEC, START, pytestmark, record, run, shared  # noqa: F401

PAGE = (Path(__file__).parents[1] / "frontend" / "static" / "index.html").read_text(encoding="utf-8")
TABS = ["tests", "rewrite", "trace", "history"]
KEY = "const press = (key) => onTabKey({ key, preventDefault() {} });"


def text(markup):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", markup))).strip()


def items(markup):
    return re.findall(r"<li.*?</li>", markup, re.S)


# The tab row


def test_every_tab_names_its_panel_and_every_panel_its_tab():
    assert re.findall(r'role="tab" id="tab-(\w+)" aria-controls="panel-(\w+)"', PAGE) == [(name, name) for name in TABS]
    for name in TABS:
        assert re.search(rf'id="panel-{name}"[^>]*role="tabpanel"[^>]*aria-labelledby="tab-{name}"[^>]*tabindex="0"', PAGE)
    assert PAGE.count('aria-selected="true"') == 1
    row = PAGE[PAGE.index('class="tab-row"'):PAGE.index('role="tabpanel"')]
    assert row.index("tab-history") < row.index("shareButton") < row.index("downloadButton")


@pytest.mark.parametrize(
    ("keys", "tab"),
    [
        (["ArrowRight"], "rewrite"), (["ArrowRight", "ArrowRight"], "trace"), (["ArrowLeft"], "history"),
        (["End"], "history"), (["End", "ArrowRight"], "tests"), (["End", "Home"], "tests"), (["a"], "tests"),
    ],
)
def test_arrow_keys_move_between_tabs(keys, tab):
    out = run(START + KEY + "".join(f"press('{key}');" for key in keys) + "out.tab = state.tab; out.shown = TABS.filter((name) => !find(`#panel-${name}`).hidden);")
    assert (out["tab"], out["shown"]) == (tab, [tab])


def test_a_shared_report_has_no_history_tab():
    link = shared({"report": REPORT, "spec": SPEC})
    out = run(KEY + "out.hidden = find('#tab-history').hidden; press('End'); out.tab = state.tab;", hash=link)
    assert out == {"hidden": True, "tab": "trace"}


def test_without_a_report_the_tabs_say_what_they_need():
    out = run(START + "els.specInput.value = 'x'; clearSpec(); out.tests = els.testsNote.textContent; out.rewrite = els.rewriteNote.textContent; out.trace = els.traceList.innerHTML; out.actions = els.shareButton.hidden && els.downloadButton.hidden && els.rewriteTools.hidden; undoClear(); out.back = els.testsList.innerHTML; out.shown = !els.shareButton.hidden;")
    assert out["actions"] is True and out["shown"] is True
    assert all("Analyze a spec" in out[name] for name in ("tests", "rewrite", "trace"))
    assert len(items(out["back"])) == len(REPORT["acceptance_tests"])


# Acceptance tests


def test_each_test_shows_its_steps_its_sentence_and_copy():
    out = run(START + "out.html = els.testsList.innerHTML;")
    rows = items(out["html"])
    assert len(rows) == len(REPORT["acceptance_tests"])
    for row, test in zip(rows, REPORT["acceptance_tests"]):
        assert re.findall(r"<dt>(\w+)</dt>", row) == ["Given", "When", "Then"]
        source = next(item["requirement"].split(": ", 1)[1] for item in REPORT["traceability"] if test["id"] in item["tests"])
        for part in (test["name"], test["given"], test["when"], test["then"], source):
            assert part in text(row)
        assert "data-source=" in row and "data-copy-test=" in row


def test_a_test_written_for_a_gap_is_marked_as_a_suggestion():
    out = run(START + "out.html = els.testsList.innerHTML;")
    for row, test in zip(items(out["html"]), REPORT["acceptance_tests"]):
        titles = [issue["title"] for issue in REPORT["issues"] if issue["id"] in test["covers_issue_ids"]]
        assert ("Suggested" in row) == bool(titles)
        assert all(title in text(row) for title in titles)


def test_copy_gives_one_test_or_all_of_them():
    out = run(START + "await copyTests(state.report.acceptance_tests.slice(0, 1)); await copyTests(state.report.acceptance_tests); out.copied = copied;")
    test = REPORT["acceptance_tests"][0]
    one, every = out["copied"]
    assert one == f"Scenario: {test['name']}\n  Given {test['given']}\n  When {test['when']}\n  Then {test['then']}"
    assert every.startswith(one + "\n\nScenario: ") and every.count("Scenario:") == len(REPORT["acceptance_tests"])


def test_a_source_sentence_is_marked_in_the_spec_until_something_else_is():
    out = run(START + "showSource('The process should be simple.'); out.marks = els.specMarks.innerHTML; toggleIssue({ dataset: { toggle: state.report.issues[0].id }, getBoundingClientRect: () => ({ top: 0 }) }); out.after = els.specMarks.innerHTML; showSource('Not in the spec.'); out.toast = els.toast.textContent;")
    assert '<mark class="source">The process should be simple.</mark>' in out["marks"]
    assert 'class="source"' not in out["after"]
    assert "changed" in out["toast"]


# Rewrite


def test_open_questions_stand_out_and_are_counted():
    out = run(START + "out.html = els.rewriteBox.innerHTML; out.note = els.rewriteNote.textContent;")
    questions = re.findall(r"\[Decide: [^\]]*\]", REPORT["rewritten_spec"])
    assert [html.unescape(mark) for mark in re.findall(r'<mark class="ask">(.*?)</mark>', out["html"])] == questions
    assert out["note"].startswith(f"{len(questions)} open question")


def changes(before, after):
    out = run(f"out.html = renderChanges({json.dumps(before)}, {json.dumps(after)});")
    return [(re.search(r'class="(\w+)"', row).group(1), text(row)) for row in items(out["html"])]


def test_changes_are_named_in_words_and_kept_in_order():
    before = "Tutors can delete any worksheet. The old rule goes.\nThe process should be simple."
    after = "# Worksheets\n\n- Tutors can delete any worksheet.\n- The process should be simple.\n\n## Decisions\n- If it fails: [Decide: what then]"
    assert changes(before, after) == [
        ("added", "Added Worksheets"), ("same", "Tutors can delete any worksheet."), ("removed", "Removed The old rule goes."),
        ("same", "The process should be simple."), ("added", "Added Decisions"), ("added", "Added If it fails: [Decide: what then]"),
    ]


def test_a_rewrite_that_changes_nothing_says_so():
    report = {**REPORT, "rewritten_spec": SPEC}
    out = run(START + "out.note = els.rewriteNote.textContent; out.use = els.useRewriteButton.hidden;", {"POST /api/analyze": {"body": report}})
    assert out["use"] is True and "already" in out["note"]


# Traceability


def test_every_sentence_lists_its_issues_and_tests():
    for item in REPORT["traceability"]:
        sentence = item["requirement"].split(": ", 1)[1]
        assert item["issues"] == [issue["id"] for issue in REPORT["issues"] if sentence in issue["evidence_quotes"]]
    out = run(START + "out.html = els.traceList.innerHTML;")
    rows = re.findall(r"<tr>.*?</tr>", out["html"], re.S)[1:]
    assert len(rows) == len(REPORT["traceability"])
    for row, item in zip(rows, REPORT["traceability"]):
        for issue in REPORT["issues"]:
            assert (f'data-show-issue="{issue["id"]}"' in row) == (issue["id"] in item["issues"])
        assert row.count("data-show-test=") == len(item["tests"])


def test_after_a_rewrite_the_original_sentences_still_link_to_their_issues():
    text_ = "Tutors can delete any worksheet. The process should be simple."
    first = analyze_spec("Worksheets", text_)
    second = analyze_spec("Worksheets", first.rewritten_spec, source_spec_text=text_)
    assert [len(item.issues) for item in second.traceability] == [len(item.issues) for item in first.traceability] != [0, 0]


def test_opening_an_issue_from_a_tab_finds_it_behind_the_filter():
    out = run(START + "const id = state.report.issues[1].id; state.issueFilter = 'decided'; openIssueFromTab(id); out.filter = state.issueFilter; out.open = state.openIssueId === id;")
    assert out == {"filter": "all", "open": True}


# History


def test_history_shows_score_title_and_time_and_restores_with_one_click():
    run_ = {"id": "1", "title": "Worksheets", "specText": SPEC, "score": 41, "issueCount": 3, "updatedAt": "2026-12-01T09:30:00Z", "at": "09:30"}
    out = run(
        "out.html = els.historyList.innerHTML; await restoreHistoryRun(0); out.text = els.specInput.value; out.sent = requests.filter((request) => request.url.includes('analyze')).length;",
        storage={"speclint-run-history": json.dumps([run_])},
    )
    [row] = items(out["html"])
    assert row.count("<button") == 1 and all(part in text(row) for part in ("41", "Worksheets", "1 Dec", "Restore"))
    assert out["text"] == SPEC and out["sent"] == 1


def test_an_empty_history_explains_itself():
    assert "this browser" in run("out.html = els.historyList.innerHTML;")["html"]


# Rows that move because one above them closed


def test_rows_slide_from_where_they_were():
    steps = """
        window.matchMedia = () => ({ matches: false });
        const moves = [];
        const row = (before, after) => { let calls = 0; return { getBoundingClientRect: () => ({ top: calls++ ? after : before }), animate: (frames, options) => moves.push([frames[0].transform, options.duration]) }; };
        slide([row(300, 300), row(400, 250), row(450, 700)], () => {});
        out.moves = moves;
    """
    assert run(steps)["moves"] == [["translateY(150px)", 160], ["translateY(-250px)", 160]]


def test_a_full_list_says_there_may_be_more():
    tests = [{**REPORT["acceptance_tests"][0], "id": f"test_{index:010d}", "covers_issue_ids": []} for index in range(MAX_TESTS)]
    note = "out.note = els.testsNote.textContent;"
    assert run(START + note, {"POST /api/analyze": {"body": {**REPORT, "acceptance_tests": tests}}})["note"] == f"The first {MAX_TESTS} tests. A shorter spec shows all of them."
    assert "first" not in run(START + note)["note"]
