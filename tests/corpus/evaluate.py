"""Score the analyzer against the labelled corpus.

    python -m tests.corpus.evaluate                     # every corpus file
    python -m tests.corpus.evaluate tests/holdout.json  # one file in the same format
    python -m tests.corpus.evaluate --json              # machine-readable
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
from pathlib import Path
import re

from backend.app.analyzer import SpecInputError, analyze_spec

CORPUS_DIR = Path(__file__).parent

# Rules are identified by the issue title, the only thing that has stayed stable between versions.
RULE_BY_TITLE = {
    "Primary object could not be determined. Spec may be too vague to compile.": "primary_object",
    "Actor is missing": "actor",
    "Unverifiable language needs a measurable target": "vague",
    "Supported file types are undefined": "file_types",
    "Permission boundary is underspecified": "permission",
    "Receiving party consent is unspecified": "consent",
    "Destructive confirmation consent is ambiguous": "destructive",
    "Invitation lifecycle is incomplete": "lifecycle",
    "Lifecycle states are incomplete": "lifecycle",
    "Data constraints are missing": "data_constraints",
    "Failure behavior is not specified": "failure",
    "Security and abuse controls are unstated": "security",
    "Possible contradiction between universal and restrictive rules": "contradiction",
    "Two rules contradict each other": "contradiction",
    "Pronoun reference may be ambiguous": "pronoun",
    "Shared content ownership after deletion is undefined": "shared_content",
    "Member removal lifecycle is undefined": "member_removal",
    "Protected member removal rules are undefined": "protected_members",
    "File deletion permissions are underspecified": "uploader_delete",
    "Shared file deletion semantics conflict": "shared_delete",
    "Reset link lifecycle is incomplete": "reset_link",
    "Password reset identity disclosure is undefined": "reset_identity",
    "Password reuse rule is underspecified": "password_reuse",
    "Post-reset session behavior is undefined": "auto_login",
    "Public link lifecycle is incomplete": "public_link",
    "No hard requirements detected": "no_hard_rules",
    "An open question is still unanswered": "open_question",
}


@dataclass
class Result:
    spec: dict
    report: object | None
    scored: dict[str, list[str]] = field(default_factory=dict)
    unsure: dict[str, list[str]] = field(default_factory=dict)

    @property
    def missed(self) -> set[str]:
        return set(self.spec["expect"]) - set(self.scored)

    @property
    def false_positives(self) -> set[str]:
        return set(self.scored) - set(self.spec["expect"]) - set(self.spec.get("optional", []))

    @property
    def reading_ok(self) -> bool | None:
        wanted = self.spec.get("reading")
        if not wanted:
            return None
        found = read_actor_and_object(self.report)
        return all(_same_noun(found[part], value) for part, value in wanted.items())


def spec_text(spec: dict) -> str:
    text = spec["spec"]
    return "\n".join(text) if isinstance(text, list) else text


def load_specs(paths: list[Path] | None = None) -> list[dict]:
    files = paths or sorted(CORPUS_DIR.glob("*.json"))
    return [spec for path in files for spec in json.loads(Path(path).read_text(encoding="utf-8"))]


def run_spec(spec: dict) -> Result:
    try:
        report = analyze_spec(spec["title"], spec_text(spec))
    except SpecInputError:
        return Result(spec, None)
    return Result(
        spec,
        report,
        _by_rule(report.issues),
        _by_rule(getattr(report, "worth_checking", [])),
    )


def read_actor_and_object(report) -> dict[str, str | None]:
    if report is None:
        return {"actor": None, "object": None}
    if hasattr(report, "reading"):
        return {"actor": report.reading.actor, "object": report.reading.object}
    # Reports from before `reading` existed only state it in the rewrite.
    lines = dict(re.findall(r"^Primary (actor|object): (.+)\.$", report.rewritten_spec, re.M))
    return {"actor": lines.get("actor"), "object": lines.get("object")}


def summarize(results: list[Result]) -> dict:
    rules: dict[str, dict[str, int]] = {}
    for result in results:
        expected = set(result.spec["expect"])
        for rule in expected | set(result.scored) | set(result.unsure):
            row = rules.setdefault(
                rule, {"expected": 0, "found": 0, "missed": 0, "missed_but_unsure": 0, "false_positives": 0, "unsure": 0}
            )
            row["expected"] += rule in expected
            row["found"] += rule in expected and rule in result.scored
            row["missed"] += rule in result.missed
            row["missed_but_unsure"] += rule in result.missed and rule in result.unsure
            row["false_positives"] += rule in result.false_positives
            row["unsure"] += rule in result.unsure
    good = [result for result in results if result.spec["quality"] == "good"]
    readings = [result.reading_ok for result in results if result.reading_ok is not None]
    return {
        "specs": len(results),
        "rejected": [result.spec["id"] for result in results if result.report is None],
        "rules": dict(sorted(rules.items())),
        "good_specs": len(good),
        "good_specs_that_compile": sum(1 for r in good if r.report and r.report.verdict == "compiles"),
        "readings_checked": len(readings),
        "readings_correct": sum(readings),
    }


def _by_rule(issues) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for issue in issues:
        found.setdefault(RULE_BY_TITLE.get(issue.title, issue.title), []).append(issue.evidence)
    return found


def _same_noun(actual: str | None, wanted: str) -> bool:
    """"order" and "paid order" name the same thing; "order" and "order total" do not."""
    if not actual:
        return False
    left, right = (re.sub(r"s\b", "", text.lower()).split() for text in (actual, wanted))
    shorter, longer = sorted((left, right), key=len)
    return longer[-len(shorter):] == shorter


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--verbose", action="store_true", help="list every miss and false positive")
    options = parser.parse_args()
    results = [run_spec(spec) for spec in load_specs(options.files)]
    summary = summarize(results)
    if options.json:
        print(json.dumps(summary, indent=2))
        return
    print(f"{'rule':<18}{'expected':>9}{'found':>7}{'missed':>8}{'(unsure)':>10}{'false pos':>11}{'unsure':>8}")
    totals = dict.fromkeys(("expected", "found", "missed", "missed_but_unsure", "false_positives", "unsure"), 0)
    for rule, row in summary["rules"].items():
        for key in totals:
            totals[key] += row[key]
        print(_row(rule, row))
    print(_row("TOTAL", totals))
    print(f"\nspecs {summary['specs']}, rejected {len(summary['rejected'])} {summary['rejected']}")
    print(f"good specs that compile: {summary['good_specs_that_compile']}/{summary['good_specs']}")
    print(f"actor and object read correctly: {summary['readings_correct']}/{summary['readings_checked']}")
    if options.verbose:
        for result in results:
            notes = [
                *(f"MISS {rule}" for rule in sorted(result.missed)),
                *(f"FALSE {rule}: {result.scored[rule]}" for rule in sorted(result.false_positives)),
            ]
            if result.reading_ok is False:
                notes.append(f"READING {read_actor_and_object(result.report)} wanted {result.spec['reading']}")
            if result.spec["quality"] == "good" and (not result.report or result.report.verdict != "compiles"):
                notes.append("DOES NOT COMPILE")
            if notes:
                print(f"\n{result.spec['id']}", *notes, sep="\n  ")


def _row(name: str, row: dict[str, int]) -> str:
    return (
        f"{name:<18}{row['expected']:>9}{row['found']:>7}{row['missed']:>8}{row['missed_but_unsure']:>10}"
        f"{row['false_positives']:>11}{row['unsure']:>8}"
    )


if __name__ == "__main__":
    main()
