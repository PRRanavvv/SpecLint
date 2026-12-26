"""Two bugs the holdout showed: a reason hid a contradiction, and "type in a code" had no object.

The sentences here come from other products than the ones in the holdout.
"""

from collections import Counter
import re

import pytest

from backend.app.analyzer import SpecInputError, analyze_spec
from backend.app.clauses import parse
from backend.app.statements import split_statements
from tests.corpus.evaluate import load_specs, spec_text


def conflicts(text):
    report = analyze_spec("Check", text)
    return [issue.title for issue in report.issues if issue.rule == "contradiction"]


def rules(text, title="Check"):
    report = analyze_spec(title, text)
    return Counter(issue.rule for issue in report.issues)


def read(sentence):
    clause = parse(split_statements(sentence))[0]
    return clause.verb, clause.object.label if clause.object else None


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


# Verbs with a particle


@pytest.mark.parametrize("sentence, verb, thing", [
    ("Guests can type in a door code.", "type in", "door code"),
    ("Guests can type a door code in.", "type in", "door code"),
    ("Guests type in a door code.", "type in", "door code"),
    ("The guest types in a door code.", "type in", "door code"),
    ("Nurses can key in the dosage.", "key in", "dosage"),
    ("Pupils can hand in an essay.", "hand in", "essay"),
    ("Pupils can hand in essays before Friday.", "hand in", "essay"),
    ("Teachers can hand out worksheets.", "hand out", "worksheet"),
    ("Admins can take down a listing.", "take down", "listing"),
    ("Editors can bring back an old draft.", "bring back", "draft"),
    ("Clerks can print out a label.", "print out", "label"),
    ("Clerks can cross off an item.", "cross off", "item"),
    ("Hosts can send out invitations.", "send out", "invitation"),
    ("Agents can close out a ticket.", "close out", "ticket"),
    ("Staff can put up a poster.", "put up", "poster"),
    ("Buyers can try on a frame.", "try on", "frame"),
    ("Buyers can trade in a phone.", "trade in", "phone"),
    ("Admins can lock down the site.", "lock down", "site"),
    ("Managers can set aside a budget.", "set aside", "budget"),
    ("Members can sign up for a class.", "sign up", "class"),
    ("Tenants can turn on the heating.", "turn on", "heating"),
    ("Tenants can turn the heating on.", "turn on", "heating"),
    ("Door codes can be typed in by guests.", "type in", "door code"),
])
def test_a_verb_with_a_particle_has_its_object(sentence, verb, thing):
    found, label = read(sentence)
    assert found == verb and label and label.endswith(thing)


@pytest.mark.parametrize("sentence, verb, thing", [
    ("Players can type in the chat.", "type", None),
    ("Drivers can type in the search box.", "type", None),
    ("Visitors can scroll down the page.", "scroll", None),
    ("Staff can work out of the office.", "work", None),
    ("Tenants can pay in cash.", "pay", None),
    ("Users can book in advance.", "book", None),
    ("Staff can put the order in the queue.", "put", "order"),
    ("Codes are typed in the chat.", "type", "code"),
    ("Members can pick up to 5 cards.", "pick", "card"),
])
def test_a_preposition_is_not_a_particle(sentence, verb, thing):
    found, label = read(sentence)
    assert (found.split()[0], label) == (verb, thing)


@pytest.mark.parametrize("text", [
    "The balance updates.", "The balance should update.", "The balance should update quickly.", "The scoreboard must update.", "Balances update.", "Users should update.", "The system updates.",
    "The feed should refresh.", "The map should reload when the driver moves.", "Files should sync.", "The list should sort.", "The form should submit.", "The app should update.", "The total can update.",
    "Members can sign up. The counter should update.", "Guests can type in the chat. The unread count should update.",
])
def test_a_thing_that_changes_by_itself_needs_no_object(text):
    assert not rules(text)["primary_object"]


@pytest.mark.parametrize("text, title", [("Admins can delete.", "No one says what can be deleted"), ("Customers can update.", "No one says what can be updated"), ("The system should delete.", "No one says what can be deleted")])
def test_a_missing_object_is_still_reported(text, title):
    assert title in [issue.title for issue in analyze_spec("Check", text).issues]


@pytest.mark.parametrize("text, title", [
    ("Guests can type in a door code.", "No one says what happens if the door code can't be typed in"),
    ("Admins can shut down the greenhouse.", "No one says what happens if the greenhouse can't be shut down"),
    ("Cooks can break down an order.", "No one says what happens if the order can't be broken down"),
    ("Clerks can tear off a ticket.", "No one says what happens if the ticket can't be torn off"),
])
def test_titles_use_the_right_form_of_the_verb(text, title):
    report = analyze_spec("Check", text)
    assert title in [issue.title for issue in (*report.issues, *report.worth_checking)]
