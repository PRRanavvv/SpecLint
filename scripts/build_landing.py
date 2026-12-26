"""Write the landing page's example, using the real analyzer.

Run `python -m scripts.build_landing` after changing a rule or the example, and commit the result.
tests/test_landing.py fails when the page is out of date.
"""

from html import escape
from pathlib import Path
import re

from backend.app.analyzer import analyze_spec

LANDING_PATH = Path(__file__).resolve().parents[1] / "frontend" / "static" / "landing.html"
TITLE = "Group chat"
SENTENCES = ["Students can create a group chat for their project.", "Anyone in the group can add or remove people.", "Messages should load fast."]

# The words to highlight for each rule. The analyzer names the sentence; which words in it to mark is chosen here.
# Questions beside a sentence are in this order.
PHRASES = {
    "failure": "create a group chat",
    "data_constraints": "create a group chat",
    "permission": "Anyone in the group",
    "protected_members": "remove people",
    "member_removal": "remove people",
    "security": "remove people",
    "vague": "fast",
}
NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]


def _typeset(text: str) -> str:
    """Escaped, with curly quotes."""
    text = re.sub(r"(^|[\s(])'", "\\1\N{LEFT SINGLE QUOTATION MARK}", text)
    return escape(text.replace("'", "\N{RIGHT SINGLE QUOTATION MARK}"), quote=False)


def _question(to_decide: str) -> str:
    return to_decide[: to_decide.index("?") + 1]


def _mark(sentence: str, phrases: list[str]) -> str:
    marked = _typeset(sentence)
    for phrase in phrases:
        if phrase not in sentence:
            raise ValueError(f"{phrase!r} is not in the sentence that caused the issue: {sentence!r}")
        marked = marked.replace(_typeset(phrase), f"<mark>{_typeset(phrase)}</mark>", 1)
    return marked


def example() -> tuple[str, str]:
    """The sentences with their questions, and the heading that counts them."""
    issues = analyze_spec(title=TITLE, spec_text=" ".join(SENTENCES)).issues
    if unknown := {issue.rule for issue in issues} - set(PHRASES):
        raise ValueError(f"Choose the words to highlight for: {', '.join(sorted(unknown))}")
    issues.sort(key=lambda issue: list(PHRASES).index(issue.rule))
    if stray := [issue.rule for issue in issues if issue.evidence_quotes not in [[sentence] for sentence in SENTENCES]]:
        raise ValueError(f"These issues are about more than one sentence: {stray}")
    blocks = []
    for sentence in SENTENCES:
        beside = [issue for issue in issues if issue.evidence_quotes == [sentence]]
        phrases = list(dict.fromkeys(PHRASES[issue.rule] for issue in beside))
        asks = "\n".join(f"            <li>{_typeset(_question(issue.to_decide))}</li>" for issue in beside)
        blocks.append(f'        <div class="row">\n          <p class="feature" style="--asks: {len(beside)}">{_mark(sentence, phrases)}</p>\n          <ul class="asks">\n{asks}\n          </ul>\n        </div>')
    count = f"{NUMBERS[len(SENTENCES)].capitalize()} sentences, {NUMBERS[len(issues)]} things to decide."
    return "\n".join(blocks), count


def _put(page: str, name: str, content: str) -> str:
    page, found = re.subn(rf"(<!-- {name} -->).*?(<!-- /{name} -->)", lambda match: f"{match[1]}{content}{match[2]}", page, flags=re.S)
    if found != 1:
        raise ValueError(f"landing.html should have exactly one place for {name}")
    return page


def fill(page: str) -> str:
    blocks, count = example()
    return _put(_put(page, "example", f"\n{blocks}\n        "), "count", count)


if __name__ == "__main__":
    LANDING_PATH.write_text(fill(LANDING_PATH.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    print(f"Wrote the example in {LANDING_PATH.name}")
