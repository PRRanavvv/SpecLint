"""Write SpecLint's own results into the landing page, using the real analyzer.

Run `python -m scripts.build_landing` after changing a rule or a sentence on the page, and commit the result.
tests/test_landing.py fails when the page is out of date.

The sentences and the line under each question are the page's own copy, and stay in landing.html. This fills in
what SpecLint says about them: the title and severity of every issue, and how many are open after each sentence.
"""

from html import escape, unescape
from pathlib import Path
import re

from backend.app.analyzer import analyze_spec
from backend.app.models import SpecAnalysisResponse

LANDING_PATH = Path(__file__).resolve().parents[1] / "frontend" / "static" / "landing.html"
TITLE = "Group chat"
VERSIONS = ("Rushed", "Thought through")
NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]


def _check(sentences: list[str]) -> SpecAnalysisResponse:
    return analyze_spec(title=TITLE, spec_text=" ".join(sentences))


def _replace(page: str, pattern: str, new, times: int = 1) -> str:
    page, found = re.subn(pattern, new, page, flags=re.S)
    if found != times:
        raise ValueError(f"landing.html should match {pattern!r} {times} times, not {found}")
    return page


def _sentences(markup: str) -> list[str]:
    return [unescape(text) for text in re.findall(r"<span[^>]*>(.*?)</span>", markup, re.S)]


def _part(page: str, pattern: str) -> str:
    if not (found := re.search(pattern, page, re.S)):
        raise ValueError(f"landing.html has no {pattern!r}")
    return found[1]


def _questions(page: str) -> str:
    """The title, severity and sentence of each issue, in the row the page keeps for its rule."""
    spec = _sentences(_part(page, r'<p class="idea" id="spec">(.*?)</p>'))
    issues = {issue.rule: issue for issue in _check(spec).issues}
    rows = re.findall(r'<button type="button" data-rule="(\w+)"', page)
    if sorted(rows) != sorted(issues):
        raise ValueError(f"SpecLint finds {sorted(issues)}, but the page has rows for {sorted(rows)}")

    def row(match: re.Match) -> str:
        issue = issues[match["rule"]]
        [sentence] = issue.evidence_quotes
        severity = issue.severity.value
        return (
            f'<button type="button" data-rule="{match["rule"]}" data-sentence="{spec.index(sentence)}" data-severity="{severity}" {match["pressed"]}>'
            f"<span>{escape(issue.title, quote=False)}</span><i>{severity.capitalize()}</i>"
        )

    page = _replace(page, r'<button type="button" data-rule="(?P<rule>\w+)"[^>]*?(?P<pressed>aria-pressed="\w+")><span>.*?</span><i>.*?</i>', row, len(rows))
    return _replace(page, r"(<!-- count -->).*?(<!-- /count -->)", rf"\g<1>{NUMBERS[len(rows)]}\g<2>")


def _shrunk(page: str) -> None:
    """The page says that SpecLint finds no gaps in this one. There is nothing to write, but it has to be true."""
    text = unescape(_part(page, r'<p id="shrunk">(.*?)</p>'))
    if found := [issue.title for issue in _check([text]).issues]:
        raise ValueError(f"The shrunk version isn't free of gaps: {found}")


def _graph(page: str) -> str:
    """How many issues are open after each sentence, for both versions."""
    pair = _part(page, r'<div class="pair"[^>]*>(.*?)</section>')
    both = _sentences(pair)
    lines = [both[0::2], both[1::2]]
    open_after = [[len(_check(line[: end + 1]).issues) for end in range(len(line))] for line in lines]
    counts = iter([(name, line[end]) for end in range(len(lines[0])) for name, line in zip(VERSIONS, open_after, strict=True)])

    def label(_: re.Match) -> str:
        name, count = next(counts)
        said = "nothing left open" if not count else "1 open question" if count == 1 else f"{count} open questions"
        return f'<p data-open="{count}"><b>{name}: {said}</b>'

    page = page.replace(pair, _replace(pair, r"<p[^>]*><b>.*?</b>", label, len(both)))
    rushed, thought_through = (", ".join(map(str, line)) for line in open_after)
    spoken = f"Line graph of open questions after each sentence. The rushed version goes {rushed}. The version that was thought through goes {thought_through}."
    page = _replace(page, r'(<svg id="chart" role="img" aria-label=")[^"]*', rf"\g<1>{spoken}")
    head = "".join(f'<th scope="col">{name}</th>' for name in ("After sentence", *VERSIONS))
    rows = "".join(f'<tr><th scope="row">{end + 1}</th><td>{one}</td><td>{other}</td></tr>' for end, (one, other) in enumerate(zip(*open_after, strict=True)))
    return _replace(page, r'(<table id="numbers">).*?(</table>)', rf"\g<1><tr>{head}</tr>{rows}\g<2>")


def fill(page: str) -> str:
    _shrunk(page)
    return _graph(_questions(page))


if __name__ == "__main__":
    LANDING_PATH.write_text(fill(LANDING_PATH.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    print(f"Wrote SpecLint's results into {LANDING_PATH.name}")
