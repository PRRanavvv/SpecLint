"""The last round of general fixes: "only" in passive and "visible to" forms, titles for odd objects, plain sentences."""

import re

import pytest

from backend.app.analyzer import SpecInputError, analyze_spec


def conflicts(text):
    report = analyze_spec("Check", text)
    return [i.title for i in report.issues if i.rule == "contradiction"], [i.title for i in report.worth_checking if i.rule == "contradiction"]


ONLY_HR = [
    "Salaries are visible only to HR.", "Salaries are only visible to HR.", "Salaries are visible to HR only.", "Salaries can only be seen by HR.", "Salaries can be viewed only by HR.",
    "Salaries can be viewed by HR only.", "Salaries are shown only to HR.", "Access to salaries is limited to HR.", "Salaries are restricted to HR.", "Only HR has access to salaries.",
    "Salaries are hidden from everyone except HR.", "Salaries are not visible to anyone except HR.", "Salaries must be visible only to HR.",
]


@pytest.mark.parametrize("rule", ONLY_HR)
def test_only_is_understood_in_every_form(rule):
    sure, _ = conflicts(f"{rule} Every employee can see the salary of their team members.")
    assert sure == ["Two rules disagree on who can see salaries"]


@pytest.mark.parametrize("text", [
    "Medical notes are only visible to doctors. Receptionists can read medical notes.",
    "The audit log is accessible only to admins. Members can view the audit log.",
    "Exam papers are available only to examiners. Students can download exam papers.",
    "Managers can view payslips. Payslips are restricted to accountants.",
    "Only the owner can see invoices. Invoices are visible to members.",
    "Backups can be restored by admins only. Members can restore backups.",
    "Grades are not visible to parents. Parents can view grades.",
    "Bank details can only be seen by accountants. Drivers can see bank details.",
])
def test_the_same_conflict_in_other_products(text):
    assert conflicts(text)[0]


@pytest.mark.parametrize("text", [
    "Reports are visible only to managers and admins. Admins can see reports.",
    "Photos are visible to friends only. Strangers cannot see photos.",
    "The door code is visible to the guest only after check-in. Guests can see the door code.",
    "Files can be deleted by admins only when they are archived. Members can delete files.",
    "Grades are visible only to teachers. Students can see their own grades.",
    "Reports are visible to managers. Admins can see reports.",
    "Uploads are limited to 5 files. Members can view uploads.",
    "Access to the lab is limited to working hours. Students can view the lab.",
    "Draft posts are visible only to editors. Readers can see published posts.",
    "Contracts are visible only to lawyers. Assistants can upload contracts.",
])
def test_rules_about_seeing_that_can_both_hold(text):
    assert conflicts(text) == ([], [])


@pytest.mark.parametrize("text", [
    "The dashboard is only shown to admins. Editors see the dashboard.",
    "Only managers can see reports. Staff can share reports.",
    "Discounts are available only to members. Guests can use discounts.",
])
def test_a_likely_conflict_is_only_worth_checking(text):
    assert not conflicts(text)[0] and conflicts(text)[1]


# Titles

ODD = [
    "Players can add a ninth.", "Members can subscribe monthly.", "Customers can subscribe to the monthly.", "Users can send money.", "Fans can add a second.", "Staff can enter the larger.",
    "Users can create anything.", "Members can upload everything.", "Cooks can add extra.", "Users can submit feedback.", "Tenants can upload the latest.", "Users can add 5.", "Drivers can record the following.",
    "Riders can import the available.", "Users can delete the oldest.", "Members can export the first.", "Admins can approve the remaining.", "Users can write it.", "Anyone can share the selected.",
]


@pytest.mark.parametrize("text", ODD)
def test_a_title_never_uses_a_word_that_is_not_a_thing(text):
    report = analyze_spec("Check", f"{text} It has to work well for people.")
    for issue in report.issues + report.worth_checking:
        shown = f"{issue.title} {issue.why_it_matters} {issue.to_decide}"
        assert not re.search(r"\ban? (?:money|feedback)\b|\b(?:an?|the) (?:ninth|second|monthly|larger|anything|everything|extra|latest|5|following|available|oldest|first|remaining|selected|it)\b", shown), shown


@pytest.mark.parametrize(("text", "title"), [
    ("Users can send money.", "No one says what happens if the money can't be sent"),
    ("Players can add a ninth.", "No one says what happens if this fails"),
    ("Members can create a playlist.", "No one says what happens if the playlist can't be created"),
    ("Members can create a playlist.", "No one says what makes a playlist invalid"),
    ("Members can add money.", "No one says what input is refused"),
    ("Owners can hand over control of a team to a member.", "No one says what happens if control of the team can't be handed over"),
])
def test_titles_name_the_thing_only_when_it_is_clear(text, title):
    report = analyze_spec("Check", text)
    assert title in [issue.title for issue in report.issues + report.worth_checking]


# Plain sentences

PLAIN = [
    "The drone returns home when the battery is low.", "The lamp glows red.", "Payments settle overnight.", "The heater hums quietly at night.", "Plants wilt without water.", "Lights dim at sunset.",
    "The kettle whistles when the water boils.", "The elevator descends to the ground floor during a fire.", "The robot vacuums the kitchen every morning.", "The mower stops if it hits a stone.",
    "Notifications disappear.", "Every parcel travels by train.", "The blinds tilt towards the sun.", "Sensors wake every 10 minutes.", "The default language is English.", "All prices are in euros.",
    "An ambulance beeps while it reverses.", "Messages vanish after a day.", "Orders ship within 2 days.", "Seats recline automatically.", "The queue shrinks as people are served.",
    "Users can subscribe weekly or monthly.", "The API returns HTML over HTTPS.",
]


@pytest.mark.parametrize("text", PLAIN)
def test_a_subject_and_a_plain_verb_are_enough(text):
    report = analyze_spec("Check", text)
    assert "No one says who does this" not in [issue.title for issue in report.issues + report.worth_checking]


@pytest.mark.parametrize("text", [
    "hello how are you doing today", "lorem ipsum dolor sit amet consectetur", "qwerty asdf zxcv uiop hjkl", "the big red house on the hill", "Thanks for the great meeting yesterday!", "I love pizza with extra cheese.",
    "Once upon a time there was a king.", "What time is it in London?", "The cat sat on the mat.", "The weather is nice today.", "def foo(x): return x + 1", "SELECT * FROM users WHERE id = 1;", "Best pizza recipe with cheese and tomato",
    "function add(a, b) { return a + b; }", "How do I reset my password?", "Dear Sam, see you on Monday.", "one two three four five six",
])
def test_text_that_is_clearly_not_a_spec_is_refused(text):
    with pytest.raises(SpecInputError):
        analyze_spec("Check", text)


def test_a_plain_sentence_is_read():
    reading = analyze_spec("Check", "The drone returns home when the battery is low.").reading
    assert (reading.actor, reading.action, reading.object) == ("drone", "return", None)


def test_a_question_about_who_can_do_something_is_read_like_the_rule():
    assert analyze_spec("Check", "Can users delete their account?").reading.actor == "user"


def test_a_list_name_is_a_thing_not_a_person():
    assert not analyze_spec("Check", "Members can create a playlist.").intent.actors == ["member", "playlist"]


def test_any_time_is_not_something_people_cancel():
    report = analyze_spec("Check", "Customers can buy tickets online. They can cancel any time.")
    assert not [issue for issue in report.issues + report.worth_checking if issue.rule == "permission"]
