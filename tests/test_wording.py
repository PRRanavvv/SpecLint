"""Generated acceptance tests must read like something a person wrote, or quote the spec."""

import re

import pytest

from backend.app.analyzer import analyze_spec
from backend.app.text_utils import issue_id, same_rule
from tests.corpus.evaluate import load_specs, run_spec


def _tests(text, title="Check"):
    return [(test.given, test.when, test.then) for test in analyze_spec(title, text).acceptance_tests]


@pytest.mark.parametrize(("sentence", "expected"), [
    ("Shoppers can remove an item before paying.", ("a shopper", "the shopper removes an item before paying", "the item is removed")),
    ("Curators can apply a label to a photo.", ("a curator", "the curator applies a label to a photo", "the label is applied")),
    ("Registrars can change a grade after the term closes.", ("a registrar", "the registrar changes a grade after the term closes", "the grade is changed")),
    ("If a card is declined, the donor can enter a new card.", ("a card is declined", "the donor enters a new card", "the card is entered")),
    ("Moderators can turn comments off.", ("a moderator", "the moderator turns comments off", "the comments are turned off")),
    ("Everyone can change their own photo.", ("anyone", "they change their own photo", "the photo is changed")),
])
def test_an_allowed_action_is_described_as_happening(sentence, expected):
    assert _tests(sentence)[0] == expected


@pytest.mark.parametrize(("sentence", "within", "beyond"), [
    ("Patients can cancel an appointment until 24 hours before it starts.", "the patient cancels an appointment more than 24 hours before it starts", "the patient tries to cancel an appointment less than 24 hours before it starts"),
    ("Admins can restore a deleted file for 30 days.", "the admin restores a deleted file within 30 days", "the admin tries to restore a deleted file after more than 30 days"),
    ("Agents can refund an order within 14 days of delivery.", "the agent refunds an order within 14 days of delivery", "the agent tries to refund an order more than 14 days after delivery"),
    ("Patients can book a visit up to 90 days in advance.", "the patient books a visit up to 90 days in advance", "the patient tries to book a visit more than 90 days in advance"),
])
def test_a_time_limit_is_tested_on_both_sides(sentence, within, beyond):
    tests = _tests(sentence)
    assert tests[0][1] == within
    assert (beyond, "the request is refused because the time limit has passed") in [test[1:] for test in tests]


@pytest.mark.parametrize("sentence", [
    "Shoppers can pay another way.",
    "Readers can subscribe to a weekly digest.",
    "30% of weekly active analysts save at least one view.",
])
def test_a_sentence_that_cannot_be_turned_round_is_quoted(sentence):
    assert any(f'"{sentence.rstrip(".")}"' in then for _, _, then in _tests(sentence))


def test_what_happened_first_keeps_its_preposition():
    tests = _tests("Members can vote in a poll. Votes are anonymous.")
    assert ("a member", "the member has voted in a poll", "votes are anonymous") in tests


def test_clock_times_keep_their_shape():
    assert any("at 08:30" in then for *_, then in _tests("Marketers can write a newsletter. Newsletters are sent every day at 08:30."))


def test_nobody_reads_as_nobody():
    names = [test.name for test in analyze_spec("Holds", "No one can delete a held document.").acceptance_tests]
    assert names[0] == "Nobody can delete the held document"


def test_a_group_acts_through_its_members():
    assert any(given == "someone who is not a legal team member" for given, *_ in _tests("Only the legal team can lift a hold."))


def test_a_rule_about_the_system_is_not_tested_as_bad_input():
    tests = _tests("Release engineers can turn a flag on. A change must reach every server within 30 seconds.")
    assert ("a release engineer", "the release engineer has turned a flag on", "a change must reach every server within 30 seconds") in tests


def test_a_rule_about_input_is_tested_with_input_that_breaks_it():
    tests = _tests("Members can upload files. Files must be PDF or PNG.")
    assert ('a file that does not follow "Files must be PDF or PNG"', "the member tries to upload the file", "it is refused and the reason is shown") in tests


def test_what_the_system_does_later_is_checked_later():
    tests = _tests("The system shall delete imported files after 30 days.")
    assert tests[0] == ("an imported file", "30 days have passed", "the system deletes imported files")


def test_a_retention_time_is_checked_before_it_runs_out():
    assert ("a message", "less than 7 years have passed", "the message is still stored") in _tests("Members can send a message. Messages are stored for 7 years.")


def test_a_size_comparison_is_not_part_of_the_name():
    assert _tests("The system shall reject a file larger than 200 MB.")[0] == ("a file larger than 200 MB", "it is submitted", "the system rejects it")


@pytest.mark.parametrize(("text", "expected"), [
    ("Writers can delete their own drafts.", ("a writer", "the writer deletes their own drafts", "the drafts are deleted")),
    ("Pilots can undo a checklist step.", ("a pilot", "the pilot undoes a checklist step", "the checklist step is undone")),
    ("Dispatchers can see where every van is.", ("a dispatcher", "the dispatcher sees where every van is", "the van is shown")),
    ("Overlapping shifts are rejected with an error.", ("overlapping shifts", "they are submitted", "they are rejected with an error")),
    ("Couriers can record between 1 and 2,500 parcels.", ("a courier", "the courier records between 1 and 2,500 parcels", "the parcels are recorded")),
    ("Up to 4 images can be attached.", ("someone allowed to do this", "they attach 4 images", "the images are attached")),
    ("Members can cancel a reminder until it is sent.", ("a member", "the member cancels a reminder before it is sent", "the reminder is cancelled")),
    ("Members can renew a loan twice.", ("a member", "the member renews a loan twice", "the loan is renewed")),
    ("Contracts are stored for 7 years after they end.", ("a contract", "less than 7 years have passed", "the contract is still stored")),
])
def test_wording_agrees_and_loses_nothing(text, expected):
    assert _tests(text)[0] == expected


@pytest.mark.parametrize("rule", [
    "The donor gets a receipt by email within 10 minutes.",
    "The donor stays signed in for 30 days.",
    "A donation link is valid for 30 minutes.",
    "A donation link is limited to 100 visits per hour.",
])
def test_only_rules_about_input_are_tested_as_bad_input(rule):
    assert not any("does not follow" in given for given, *_ in _tests(f"Donors can create a donation link. {rule}"))


def test_what_people_see_instead_is_not_part_of_the_ban():
    tests = _tests("Trainees cannot book a lab and see the first day they can.")
    assert not any("try to see" in when for _, when, _ in tests)


def test_people_who_are_refused_are_the_starting_point():
    tests = _tests("Only admins can send invites; members and guests see a 403 error.")
    assert ("a member", "they try to send invites", "members and guests see a 403 error") in tests


def test_a_limit_is_written_the_way_people_write_numbers():
    tests = _tests("Donors can give between 5 and 5,000 euros by card.")
    assert ("a donor", "the donor tries to give 5,001 euros by card", "the request is refused because the limit is 5,000 euros") in tests


def test_people_described_by_what_they_did_are_not_outsiders():
    tests = _tests("Only owners can revoke a link. Visitors who open an old link see an error page.")
    assert not any("revoke" in when for given, when, _ in tests if given == "a visitor")


def test_a_story_is_retold_about_the_person():
    assert _tests("As a coach, I want to invite my players by email.")[0][1] == "the coach invites their players by email"


@pytest.mark.parametrize(("text", "outcome"), [
    ("Members can order a book. If the order is late, email a voucher.", "the voucher is emailed"),
    ("Members can order a book. When the order ships, send the tracking codes by text message.", "the tracking codes are sent by text message"),
    ("Members can order a book. When the order ships, the shop sends a voucher.", "the shop sends a voucher"),
])
def test_an_instruction_becomes_a_result(text, outcome):
    assert outcome in [then for *_, then in _tests(text)]


@pytest.mark.parametrize(("text", "question"), [
    ("Tutors can upload a worksheet.", "What happens if the worksheet can't be uploaded?"),
    ("Tutors can hand over a class to a colleague.", "What happens if the class can't be handed over?"),
    ("Tutors can invite their assistants.", "What happens if the assistant can't be invited?"),
    ("Drivers can pay for a permit.", "What happens if someone can't pay for the permit?"),
    ("Readers can subscribe to a magazine.", "What happens if someone can't subscribe to the magazine?"),
    ("Residents can vote in a survey.", "What happens if someone can't vote in the survey?"),
    ("Accountants can pay an invoice.", "What happens if the invoice can't be paid?"),
])
def test_the_failure_question_sounds_natural(text, question):
    issue = next(issue for issue in analyze_spec("Check", text).issues if issue.rule == "failure")
    assert issue.to_decide.startswith(question)


# Issue titles name the problem in this spec


@pytest.mark.parametrize(
    ("text", "rule", "title"),
    [
        ("Editors can publish an article. The page should load quickly.", "vague", "'quickly' can't be tested"),
        ("Admins can transfer ownership to another member.", "consent", "The new owner may not have agreed"),
        ("Admins can transfer ownership to another member.", "failure", "No one says what happens if the transfer fails"),
        ("Clerks can adjust the stock count.", "failure", "No one says what happens if the stock count can't be adjusted"),
        ("Tenants can book a parking space.", "lifecycle", "No one says how a booking ends"),
        ("Users can delete their account. All their data is removed.", "account_deletion", "An account could be deleted by mistake"),
        ("Members can export invoices. Only accountants can export invoices.", "contradiction", "Two rules disagree on who can export invoices"),
        ("Riders can cancel a trip for free. A fee is charged for every cancelled trip.", "contradiction", "Two rules disagree on whether there is a fee"),
        ("Users can export customer data.", "permission", "No limit on who can export customer data"),
    ],
)
def test_the_title_names_the_problem(text, rule, title):
    assert [issue.title for issue in analyze_spec("Check", text).issues if issue.rule == rule] == [title]


def test_no_title_in_the_corpus_talks_about_the_checker():
    for spec in load_specs():
        report = run_spec(spec).report
        for issue in [*report.issues, *report.worth_checking] if report else []:
            assert not re.search(r"underspecified|unstated|incomplete|undefined|unspecified|\bNone\b", issue.title), issue.title
            assert issue.title[0] in "'" or issue.title[0].isupper()
            assert len(issue.title) <= 110 and not issue.title.endswith(".")
            assert "?" in issue.to_decide, issue.title


def test_an_issue_keeps_the_mark_of_its_rule_when_the_sentence_changes():
    first, second = (
        {issue.rule: issue.id for issue in analyze_spec("Check", f"Editors can publish an article. The page should be {words}.").issues}
        for words in ("simple", "simple and quick")
    )
    assert first["vague"] != second["vague"] and same_rule(first["vague"], second["vague"])
    assert not same_rule(first["vague"], first["failure"])


def test_every_rule_has_its_own_mark():
    rules = {issue.rule for spec in load_specs() if (report := run_spec(spec).report) for issue in report.issues + report.worth_checking}
    assert len({issue_id(rule, "")[:10] for rule in rules}) == len(rules) > 20


@pytest.mark.parametrize(
    ("text", "rule", "why", "question"),
    [
        ("Anyone in the group can remove people.", "permission", "As written, anyone can remove people. The spec does not say who can't.", "Who can remove people, and who can't?"),
        ("Anyone in the group can remove people.", "security", "Letting someone remove people is sensitive, and it can be misused.", "How would you find out who removed people, or stop someone misusing it?"),
        ("Any member can export invoices.", "permission", "As written, any member can export invoices. The spec does not say who can't.", "Who can export invoices, and who can't?"),
        ("Owners can transfer ownership to another member.", "security", "Letting someone transfer ownership is sensitive, and it can be misused.", "How would you find out who transferred ownership, or stop someone misusing it?"),
        ("Managers can delete a badge.", "security", "Letting someone delete the badge is sensitive, and it can be misused.", "How would you find out who deleted the badge, or stop someone misusing it?"),
    ],
)
def test_a_question_names_things_the_way_people_do(text, rule, why, question):
    [issue] = [issue for issue in analyze_spec("Check", text).issues if issue.rule == rule]
    assert (issue.why_it_matters, issue.to_decide.split("? ")[0] + "?") == (why, question)
