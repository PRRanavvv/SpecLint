"""The landing page: SpecLint's results on it are real, it reads without JavaScript, and older links still open."""

import html
import json
from pathlib import Path
import re
import shutil
import subprocess

from fastapi.testclient import TestClient
import pytest

from backend.app.analyzer import analyze_spec
from backend.app.main import app
from scripts import build_landing

ROOT = Path(__file__).parents[1]
STATIC = ROOT / "frontend" / "static"
PAGE = (STATIC / "landing.html").read_text(encoding="utf-8")
STYLES = "".join((STATIC / name).read_text(encoding="utf-8") for name in ("site.css", "landing.css"))
SCRIPT = (STATIC / "landing.js").read_text(encoding="utf-8")
SPEC = "Students can create a group chat for their project. Anyone in the group can add or remove people. Messages should load fast."
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs Node")


def plain(markup):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<!--.*?-->|<[^>]+>", "", markup))).strip()


def part(pattern):
    return re.search(pattern, PAGE, re.S).group(1)


def rows():
    found = re.findall(r'data-rule="(\w+)" data-sentence="(\d)" data-severity="(\w+)" aria-pressed="\w+"><span>(.*?)</span><i>(\w+)</i><em>(.*?)</em>', PAGE)
    return [tuple(html.unescape(text) for text in row) for row in found]


# What SpecLint says


def test_every_result_on_the_page_is_what_the_analyzer_says_today():
    assert build_landing.fill(PAGE) == PAGE, "Run: python -m scripts.build_landing"


def test_the_seven_questions_are_the_seven_issues():
    issues = analyze_spec(title="Group chat", spec_text=SPEC).issues
    sentences = [plain(sentence) for sentence in re.findall(r"<span[^>]*>(.*?)</span>", part(r'id="spec">(.*?)</p>'))]
    assert " ".join(sentences) == SPEC
    shown = {(rule, title, severity, word.lower(), sentences[int(sentence)]) for rule, sentence, severity, title, word, _ in rows()}
    assert shown == {(issue.rule, issue.title, issue.severity.value, issue.severity.value, *issue.evidence_quotes) for issue in issues}
    assert len(rows()) == len(issues) == 7
    assert "It's seven decisions." in plain(PAGE) and "seven pieces" in PAGE


def test_someone_who_types_the_same_idea_into_the_tool_gets_the_same_seven():
    """The tool sends no title of its own for an idea from this page."""
    named, unnamed = (analyze_spec(title=title, spec_text=SPEC) for title in ("Group chat", "Untitled spec"))
    assert [issue.title for issue in named.issues] == [issue.title for issue in unnamed.issues]


def test_the_shrunk_version_has_no_gaps():
    report = analyze_spec(title="Group chat", spec_text=plain(part(r'id="shrunk">(.*?)</p>')))
    assert (report.issues, report.score) == ([], 100)
    assert "SpecLint finds no gaps here. That doesn't make it perfect" in plain(PAGE)


def test_both_lines_of_the_graph_are_counted_by_the_analyzer():
    pairs = re.findall(r'<p data-open="(\d)"><b>(.*?)</b><span>(.*?)</span></p>', PAGE)
    assert len(pairs) == 12
    for start, name in enumerate(("Rushed", "Thought through")):
        sentences = [html.unescape(sentence) for _, _, sentence in pairs[start::2]]
        counts = [len(analyze_spec(title="Group chat", spec_text=" ".join(sentences[: end + 1])).issues) for end in range(6)]
        assert [int(count) for count, _, _ in pairs[start::2]] == counts
        assert f"{', '.join(map(str, counts))}." in part(r'id="chart" role="img" aria-label="([^"]*)"')
        assert [int(cells[start]) for cells in re.findall(r"<tr><th scope=\"row\">\d</th><td>(\d)</td><td>(\d)</td></tr>", PAGE)] == counts
        for count, (_, label, _) in zip(counts, pairs[start::2], strict=True):
            assert label == f"{name}: " + ("nothing left open" if not count else f"{count} open question{'s' if count > 1 else ''}")


@pytest.mark.parametrize(
    ("before", "after", "problem"),
    [
        ("Messages should load fast.</span></p>\n          <div", "Messages load within 2 seconds.</span></p>\n          <div", "has rows for"),
        ("New messages appear within 2 seconds. If a message can't be sent,", "New messages appear quickly. If a message can't be sent,", "isn't free of gaps"),
    ],
)
def test_a_result_that_is_no_longer_true_stops_the_script(before, after, problem):
    assert PAGE.count(before) == 1
    with pytest.raises(ValueError, match=problem):
        build_landing.fill(PAGE.replace(before, after))


def test_the_line_under_a_question_stays_the_pages_own():
    """It is page copy. The script that writes SpecLint's results never touches it, and it never speaks for SpecLint."""
    lines = [line for *_, line in rows()]
    assert all(lines) and not any("SpecLint" in line for line in lines)
    assert "The line under them, in <em>, is this page's own." in PAGE
    changed = PAGE.replace(f"<em>{lines[0]}</em>", "<em>Another line.</em>")
    assert changed != PAGE and build_landing.fill(changed) == changed


def test_the_holdout_numbers_are_the_recorded_ones():
    record = (ROOT / "tests" / "holdout-results.md").read_text(encoding="utf-8")
    recorded = [re.search(rf"\| {name} \| (\d+) of (\d+) \|", record).groups() for name in ("Complete specs that compile with no scored issue", "Thin specs with at least one scored issue", "Expected gaps found")]
    shown = re.findall(r'<li><b>[^<]*</b><span>(\d+) of (\d+)</span><div class="cells" aria-hidden="true">(.*?)</div>', PAGE)
    assert [(found, total) for found, total, _ in shown] == recorded
    for found, total, cells in shown:
        assert (cells.count('<i class="y">'), cells.count("<i")) == (int(found), int(total))


# What the page promises


def test_the_links_go_where_they_say():
    links = {plain(text): address for address, text in re.findall(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', PAGE, re.S)}
    code = "https://github.com/PRRanavvv/SpecLint"
    assert links["See every spec and result"] == f"{code}/blob/main/tests/holdout-results.md"
    assert links["MIT license"] == f"{code}/blob/main/LICENSE"
    assert (ROOT / "tests" / "holdout-results.md").is_file() and (ROOT / "LICENSE").is_file()
    for address in re.findall(r'href="#([\w-]+)"', PAGE):
        assert f'id="{address}"' in PAGE, address


def test_an_idea_never_goes_into_an_address():
    box = part(r"(<form.*?</form>)")
    assert "name=" not in box  # a form without JavaScript sends only what has a name
    assert re.findall(r"location\.assign\((.*?)\);", SCRIPT) == ["tool"] and 'const tool = idea.value.trim().length > 600 ? "/app" : "/idea";' in SCRIPT
    # The one request wakes a sleeping server, and has nothing of the visitor's in it.
    assert re.findall(r"fetch\((.*)\)\.catch", SCRIPT) == ["`${api}/api/health`"] and SCRIPT.count("fetch(") == 1
    assert not re.search(r"XMLHttpRequest|sendBeacon", SCRIPT)
    assert re.findall(r"localStorage\.\w+\(.*\)", SCRIPT) == ['localStorage.setItem("speclint-stone-theme", root.dataset.theme)']  # only the theme is kept


def test_the_page_reads_without_javascript():
    text = plain(re.sub(r"<script>.*?</script>", "", part(r"<body>(.*?)</body>"), flags=re.S))
    for wanted in (SPEC, *(row[3] for row in rows()), *(row[5] for row in rows()), "Rushed: 6 open questions", "only 35 in 100", "only about a third", "Nothing to decide, nothing to build."):
        assert wanted in text
    # Only the parts that need JavaScript are hidden without it, and anything folded away waits for it.
    without = re.findall(r":root:not\(\[data-js\]\) :is\((.*?)\) \{ display: none; \}", STYLES)
    assert without == [".theme, .box, .seg, .steps, .plot svg, #pile, .lab"]
    for rule in re.findall(r"^(.*?) \{[^}]*(?:display: none|visibility: hidden)", STYLES, re.M):
        if re.search(r"\[data-pane\]|\.rows|\.pair|\.others", rule):
            assert all("[data-js]" in one for one in rule.split(", ")), rule


def test_the_dark_theme_is_the_same_however_it_was_chosen():
    system = re.search(r':root:not\(\[data-theme="light"\]\) \{(.*?)\}', STYLES, re.S).group(1)
    chosen = re.search(r':root\[data-theme="dark"\] \{(.*?)\}', STYLES, re.S).group(1)
    assert system.split() == chosen.split()


def test_the_switch_uses_the_tools_control_and_saved_choice():
    tool, tool_script = ((STATIC / name).read_text(encoding="utf-8") for name in ("index.html", "app.js"))
    icon = r'id="themeToggle".*?(<svg.*?</svg>)'
    assert re.findall(r"<[^>]+>", re.search(icon, PAGE, re.S).group(1)) == re.findall(r"<[^>]+>", re.search(icon, tool, re.S).group(1))
    for name in ("speclint-stone-theme", "Switch to ${"):
        assert name in SCRIPT and name in tool_script
    assert '"speclint-stone-theme"' in re.search(r"<script>(.*?)</script>", PAGE, re.S).group(1)  # before the page is drawn


def test_both_pages_are_served():
    with TestClient(app) as client:
        assert client.get("/").text == PAGE
        assert client.get("/app").text == (STATIC / "index.html").read_text(encoding="utf-8")


def test_the_page_says_where_an_idea_can_go():
    text = plain(PAGE)
    assert "it may be sent to an AI service to write the questions" in text and "your idea isn't saved on our server" in text
    assert "not AI" not in text  # the idea tool can use one


def test_the_rejected_fonts_are_gone():
    fonts = {path.name for path in (STATIC / "fonts").iterdir()}
    assert {"Geologica-Latin.woff2", "Geologica-LICENSE.txt"} <= fonts
    assert not any(name.startswith(("Gabarito", "Atkinson")) for name in fonts)


# Links from before this page existed


@needs_node
@pytest.mark.parametrize(
    "hash, goes_to",
    [("#analysis=abc-_1", "/app#analysis=abc-_1"), ("#spec=xyz", "/app#spec=xyz"), ("", None), ("#how", None), ("#analysis", None)],
)
@pytest.mark.parametrize("theme, shown", [("dark", "dark"), ("light", "light"), (None, None), ("purple", None)])
def test_share_links_open_in_the_tool_and_the_theme_follows_it(hash, goes_to, theme, shown):
    script = re.search(r"<script>(.*?)</script>", PAGE, re.S).group(1)
    around = f"""
      const went = [], later = {{}};
      const location = {{ hash: {json.dumps(hash)}, replace: (to) => went.push(to) }};
      const localStorage = {{ getItem: (key) => (key === "speclint-stone-theme" ? {json.dumps(theme)} : "wrong key") }};
      const document = {{ documentElement: {{ dataset: {{}} }} }};
      const addEventListener = (name, run) => (later[name] = run);
      {script}
      const atOnce = went.splice(0);
      later.hashchange();
      console.log(JSON.stringify([atOnce, went, document.documentElement.dataset.theme ?? null]));
    """
    out = subprocess.run(["node", "-e", around], capture_output=True, text=True, check=True).stdout
    expected = [goes_to] if goes_to else []
    assert json.loads(out) == [expected, expected, shown]
