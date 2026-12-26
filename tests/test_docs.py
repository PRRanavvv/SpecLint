"""What the README promises has to be true of the files next to it."""

import json
from pathlib import Path
import re

ROOT = Path(__file__).parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
CORPUS = (ROOT / "tests" / "corpus" / "README.md").read_text(encoding="utf-8")
HOLDOUT = (ROOT / "tests" / "holdout-results.md").read_text(encoding="utf-8")
RESULTS = ROOT / "tests" / "corpus" / "results"


def row(name):
    totals = json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))
    rules = totals["rules"].values()
    expected, found, wrong = (sum(rule[key] for rule in rules) for key in ("expected", "found", "false_positives"))
    return [totals["specs"], found, expected, wrong, totals["good_specs_that_compile"], totals["good_specs"], totals["readings_correct"], totals["readings_checked"]]


def table(start, text=CORPUS):
    """The numbers in the table row that starts like this."""
    line = re.search(rf"^\| {re.escape(start)} \|(.*)$", text, re.M).group(1)
    return [int(number) for number in re.findall(r"\d+", line)]


def test_the_first_run_numbers_are_the_recorded_ones():
    batches = [row(f"unseen-{number}-first-run") for number in range(1, 5)]
    assert [table(str(number)) for number in range(1, 5)] == batches
    assert table("All") == [sum(column) for column in zip(*batches)]


def test_the_tuned_numbers_are_the_recorded_ones():
    specs, *others = row("final-rules")
    assert table(str(specs)) == others


def test_the_readme_gives_the_holdout_as_it_was_recorded():
    for mine, recorded in {
        "Complete specs that passed with no scored issue": "Complete specs that compile with no scored issue",
        "Thin specs that were flagged": "Thin specs with at least one scored issue",
        "Expected gaps found": "Expected gaps found",
        "Contradictions found (part of the 20)": "Contradictions found (included in the 20)",
        "Clearly wrong critical issues": "Clearly wrong critical issues",
    }.items():
        assert table(mine, README) == table(recorded, HOLDOUT)
    _, found, expected, *_ = table("All")
    assert f"found {found} of {expected} expected issues" in README


def test_every_file_the_docs_point_to_exists():
    for name in ("README.md", "DEPLOY.md", "tests/corpus/README.md"):
        for target in re.findall(r"\]\((?!https?://)([^)#]+)(?:#[^)]*)?\)", (ROOT / name).read_text(encoding="utf-8")):
            assert ((ROOT / name).parent / target).exists(), f"{name}: {target}"
