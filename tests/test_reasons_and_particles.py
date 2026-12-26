"""Two bugs the holdout showed: a reason hid a contradiction, and "type in a code" had no object.

The sentences here come from other products than the ones in the holdout.
"""

from collections import Counter
import re

import pytest

from backend.app.analyzer import SpecInputError, analyze_spec
from tests.corpus.evaluate import load_specs, spec_text


def conflicts(text):
    report = analyze_spec("Check", text)
    return [issue.title for issue in report.issues if issue.rule == "contradiction"]


def rules(text, title="Check"):
    report = analyze_spec(title, text)
    return Counter(issue.rule for issue in report.issues)


# A reason is not a condition

REASONS = [
    "so nobody breaks anything", "so that nobody loses work", ", so mistakes stay rare", "to avoid mistakes", "in order to avoid mistakes", "to prevent mix-ups", "because mistakes are costly",
    ", because mistakes are costly", "because of past mistakes", "so students and parents can trust them", "so nobody can edit or delete them by accident", "for safety reasons",
]


@pytest.mark.parametrize("reason", REASONS)
@pytest.mark.parametrize("wide, narrow", [
    ("Anyone in the ward can edit charts.", "Only nurses can edit charts{}."),
    ("Members can cancel bookings.", "Members cannot cancel bookings{}."),
    ("Every coach can delete lineups.", "Lineups can be deleted only by referees{}."),
    ("Visitors can view floor plans.", "Floor plans are visible only to guards{}."),
])
def test_a_reason_does_not_hide_a_contradiction(wide, narrow, reason):
    plain = conflicts(f"{wide} {narrow.format('')}")
    ending = reason if reason.startswith(",") else f" {reason}"
    assert plain and conflicts(f"{wide} {narrow.format(ending)}") == plain
    assert conflicts(f"{wide[:-1]}{ending}. {narrow.format('')}") == plain


@pytest.mark.parametrize("opening", ["To avoid mistakes", "Because mistakes are costly", "So nobody loses work", "So that nobody loses work", "In order to prevent mix-ups"])
def test_a_reason_can_come_first(opening):
    assert conflicts(f"Any clerk can void receipts. {opening}, only managers can void receipts.")


@pytest.mark.parametrize("text", [
    "Members can edit bookings. Members cannot edit bookings to avoid mistakes when the class has started.",
    "Members can edit bookings. Members cannot edit bookings after the class starts so nobody loses a place.",
    "Any clerk can void receipts. Only managers can void receipts so nobody cheats, if the receipt is over $500.",
    "Drivers can swap shifts. Drivers cannot swap shifts because of the rota, unless a manager agrees.",
    "Guests can post reviews so long as they stayed. Guests cannot post reviews so long as they are blocked.",
])
def test_a_condition_next_to_a_reason_still_counts(text):
    assert not conflicts(text)


@pytest.mark.parametrize("reason", ["so nobody gets lost", "because people are busy", "to avoid mistakes"])
def test_a_reason_does_not_hide_a_vague_word(reason):
    assert rules(f"Visitors can book a tour. The map should be simple {reason}.")["vague"] == 1


def test_words_in_a_reason_are_not_rules():
    text = "Coaches can export the lineup{}. The export is a CSV file."
    assert rules(text.format(" so that nobody gets confused")) == rules(text.format(""))


def with_reason(text, reason):
    return re.sub(r"(?<=[a-z)])\.(?=\s|$)", f" {reason}.", text)


@pytest.mark.parametrize("reason", ["so nobody messes it up", "so that nobody is surprised", "to avoid mistakes", "because mistakes are costly"])
def test_a_reason_after_every_corpus_sentence_changes_no_issue(reason):
    changed = []
    for spec in load_specs():
        text = spec_text(spec)
        try:
            before, after = (rules(version, spec["title"]) for version in (text, with_reason(text, reason)))
        except SpecInputError:
            continue
        if before != after:
            changed.append((spec["title"], before, after))
    assert changed == []
