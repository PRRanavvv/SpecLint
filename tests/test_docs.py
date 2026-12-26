"""What the README promises has to be true of the files next to it."""

import json
from pathlib import Path
import re

ROOT = Path(__file__).parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
RESULTS = ROOT / "tests" / "corpus" / "results"


def row(name):
    totals = json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))
    rules = totals["rules"].values()
    expected, found, wrong = (sum(rule[key] for rule in rules) for key in ("expected", "found", "false_positives"))
    return [totals["specs"], found, expected, wrong, totals["good_specs_that_compile"], totals["good_specs"], totals["readings_correct"], totals["readings_checked"]]


def table(start):
    """The numbers in the table row that starts like this."""
    line = re.search(rf"^\| {re.escape(start)} \|(.*)$", README, re.M).group(1)
    return [int(number) for number in re.findall(r"\d+", line)]


def test_the_first_run_numbers_are_the_recorded_ones():
    batches = [row(f"unseen-{number}-first-run") for number in range(1, 5)]
    assert [table(str(number)) for number in range(1, 5)] == batches
    assert table("All") == [sum(column) for column in zip(*batches)]


def test_the_tuned_numbers_are_the_recorded_ones():
    specs, *others = row("final-rules")
    assert table(str(specs)) == others


def test_every_file_the_docs_point_to_exists():
    for name in ("README.md", "DEPLOY.md"):
        for target in re.findall(r"\]\((?!https?://)([^)#]+)\)", (ROOT / name).read_text(encoding="utf-8")):
            assert (ROOT / target).exists(), f"{name}: {target}"
