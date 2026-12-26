"""The landing page: its example is real analyzer output, and links from before it existed still open."""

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

STATIC = Path(__file__).parents[1] / "frontend" / "static"
PAGE = (STATIC / "landing.html").read_text(encoding="utf-8")
SPEC = "Students can create a group chat for their project. Anyone in the group can add or remove people. Messages should load fast."


def plain(markup):
    text = html.unescape(re.sub(r"<[^>]+>", "", markup))
    return re.sub(r"\s+", " ", text.translate({0x2018: "'", 0x2019: "'"})).strip()


def test_the_example_is_what_the_analyzer_says_today():
    assert build_landing.fill(PAGE) == PAGE, "Run: python -m scripts.build_landing"


def test_the_page_shows_the_whole_spec_and_one_question_for_every_issue():
    report = analyze_spec(title="Group chat", spec_text=SPEC)
    sentences = [plain(found) for found in re.findall(r'<p class="feature"[^>]*>(.*?)</p>', PAGE, re.S)]
    questions = [plain(found) for found in re.findall(r"<li>(.*?)</li>", PAGE, re.S)]
    assert " ".join(sentences) == SPEC
    assert len(questions) == len(report.issues) == 7
    for issue in report.issues:
        assert sum(issue.to_decide.startswith(question) for question in questions) == 1, issue.to_decide


def test_every_question_stands_beside_the_sentence_that_caused_it():
    report = analyze_spec(title="Group chat", spec_text=SPEC)
    blocks = re.findall(r'<p class="feature"[^>]*>(.*?)</p>\s*<ul class="asks">(.*?)</ul>', PAGE, re.S)
    for issue in report.issues:
        beside = [plain(sentence) for sentence, asks in blocks if any(issue.to_decide.startswith(plain(ask)) for ask in re.findall(r"<li>(.*?)</li>", asks, re.S))]
        assert beside == issue.evidence_quotes


def test_the_count_in_the_heading_is_the_real_one():
    heading = re.search(r"<!-- count -->(.*?)<!-- /count -->", PAGE, re.S).group(1)
    assert plain(heading) == "Three sentences, seven things to decide."


def test_a_new_kind_of_issue_stops_the_script_instead_of_being_left_out(monkeypatch):
    monkeypatch.delitem(build_landing.PHRASES, "failure")
    with pytest.raises(ValueError, match="failure"):
        build_landing.fill(PAGE)


def test_a_phrase_has_to_be_in_the_sentence_that_caused_the_issue(monkeypatch):
    monkeypatch.setitem(build_landing.PHRASES, "vague", "slowly")
    with pytest.raises(ValueError, match="slowly"):
        build_landing.fill(PAGE)


def test_both_pages_are_served():
    with TestClient(app) as client:
        assert client.get("/").text == PAGE
        assert client.get("/app").text == (STATIC / "index.html").read_text(encoding="utf-8")
    assert 'href="/app"' in PAGE


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node")
@pytest.mark.parametrize(
    "hash, goes_to",
    [("#analysis=abc-_1", "/app#analysis=abc-_1"), ("#spec=xyz", "/app#spec=xyz"), ("", None), ("#example", None), ("#analysis", None)],
)
def test_share_links_from_before_the_landing_page_open_in_the_tool(hash, goes_to):
    script = re.search(r"<script>(.*?)</script>", PAGE, re.S).group(1)
    around = f"""
      const went = [], later = {{}};
      const location = {{ hash: {json.dumps(hash)}, replace: (to) => went.push(to) }};
      const localStorage = {{ getItem: () => null }}, matchMedia = () => ({{ matches: false }});
      const document = {{ documentElement: {{ dataset: {{}} }} }};
      const addEventListener = (name, run) => (later[name] = run);
      {script}
      const atOnce = went.splice(0);
      later.hashchange();
      console.log(JSON.stringify([atOnce, went]));
    """
    out = subprocess.run(["node", "-e", around], capture_output=True, text=True, check=True).stdout
    expected = [goes_to] if goes_to else []
    assert json.loads(out) == [expected, expected]
