"""An answer only counts when it is about the same thing, and only real conflicts are conflicts."""

import pytest

from backend.app.analyzer import analyze_spec


def run(text):
    report = analyze_spec("Check", text)
    return {issue.rule for issue in report.issues}, {issue.rule for issue in report.worth_checking}, report


@pytest.mark.parametrize(
    "text",
    [
        "The first suitcase is free. Each extra suitcase costs 25 euros.",
        "Delivery is free for members. Everyone else pays 4 euros for delivery.",
        "Late entry is free on Mondays. Visitors pay 6 euros for late entry if they come on another day.",
        "Staff can approve time off. Only managers can approve time off for more than 5 days.",
        "Members can invite friends. Only owners can invite friends to private rooms.",
        "Users can start a chat. Only admins can start an export.",
        "Authors can publish a post. Only authors and editors can publish a post.",
    ],
)
def test_rules_that_can_both_hold_are_not_a_conflict(text):
    scored, unsure, _ = run(text)
    assert "contradiction" not in scored | unsure


@pytest.mark.parametrize(
    "text",
    [
        "Agents can close a ticket. Only team leads can close a ticket.",
        "Tenants can request a repair. Drivers can order a part. Only the workshop manager can place an order.",
        "Pupils can borrow a laptop for free. A borrowing fee of 5 euros is charged for each laptop.",
        "Entry is always free. All visitors pay 8 euros for entry.",
    ],
)
def test_rules_that_cannot_both_hold_are(text):
    assert "contradiction" in run(text)[0]


@pytest.mark.parametrize(
    ("ends", "scored", "unsure"),
    [
        ("Reservations can be cancelled until noon.", False, False),  # another word for it
        ("It can be cancelled until noon.", False, False),
        ("Parking permits expire after one year.", True, False),  # something else
        ("The deposit is refunded after checkout.", False, True),  # probably part of it
        ("The cabin is released if nobody arrives by 20:00.", False, False),
    ],
)
def test_how_something_else_ends_does_not_answer_for_a_booking(ends, scored, unsure):
    found, maybe, _ = run(f"Hikers can book a cabin for up to 5 nights. {ends}")
    assert ("lifecycle" in found, "lifecycle" in maybe) == (scored, unsure)


@pytest.mark.parametrize(
    ("limit", "scored"),
    [
        ("A caption can have up to 200 characters.", False),  # part of a photo
        ("Photos can be up to 10 MB.", False),
        ("Usernames must be unique.", True),
        ("Passwords must have at least 12 characters.", True),
    ],
)
def test_a_limit_on_something_else_does_not_answer_for_an_upload(limit, scored):
    assert ("data_constraints" in run(f"Hosts can upload a photo of a room. {limit}")[0]) is scored


@pytest.mark.parametrize(
    ("trouble", "scored"),
    [
        ("If the printer jams, the label is printed again.", False),
        ("If no driver is available, the shop sees the next free time.", False),
        ("When two clerks print the same label, the second one sees a warning.", False),
        ("Wrong passwords are refused after 5 tries.", True),
        ("When the app is opened, the label is shown.", True),
    ],
)
def test_trouble_with_something_else_does_not_answer_for_the_action(trouble, scored):
    assert ("failure" in run(f"Clerks can print a shipping label. {trouble}")[0]) is scored


@pytest.mark.parametrize(
    ("text", "verb", "thing"),
    [
        ("Never show ads to children under 13.", "show", "ad"),
        ("Do not send marketing emails at night.", "send", "marketing email"),
        ("The gate opens when a member scans a card.", "open", None),
        ("The assistant drafts replies to customer emails.", "draft", "reply"),
        ("Moderators can make a thread read only.", "make", "thread"),
        ("Runners can sign up to 3 races per season.", "sign up", "race"),
        ("Make sure that couriers scan every parcel.", "scan", "parcel"),
    ],
)
def test_plain_sentences_are_read(text, verb, thing):
    from backend.app.clauses import parse
    from backend.app.statements import split_statements

    pairs = [(clause.verb, clause.object.label if clause.object else None) for clause in parse(split_statements(text))]
    run(text)  # accepted
    assert (verb, thing) in pairs, pairs


def test_deleting_an_account_names_what_is_missing():
    scored, _, report = run("Tenants can delete their account. Their data is erased.")
    issue = next(item for item in report.issues if item.rule == "account_deletion")
    assert "confirm" in issue.why_it_matters and "undone" in issue.why_it_matters and "law" in issue.why_it_matters
    assert len(issue.to_answer) == 3

    text = "Tenants can delete their account. They must confirm it by email. The account can be restored for 14 days. Signed leases are kept for 10 years."
    scored, unsure, _ = run(text)
    assert "account_deletion" not in scored | unsure
    scored, unsure, _ = run(text.replace(" They must confirm it by email.", ""))
    assert "account_deletion" not in scored and "account_deletion" in unsure


@pytest.mark.parametrize(
    ("text", "scored"),
    [
        ("The system alerts the vet when a dog acts strangely.", True),
        ("The system alerts the vet when a dog's temperature is above 39.5 degrees.", False),
        ("Owners can mark a visit as urgent. When a visit is urgent, the vet is called.", False),
        ("The app reminds owners about vaccines. Don't annoy them.", True),
        ("The app reminds owners about vaccines. Don't annoy them: send at most 2 messages a month.", False),
        ("The form should feel calm and not overwhelming.", False),
    ],
)
def test_a_word_nobody_defined(text, scored):
    assert ("undefined_term" in run(text)[0]) is scored


# General causes found by the fourth unseen batch, with other sentences


@pytest.mark.parametrize(
    ("text", "rule", "scored"),
    [
        ("Clerks can reserve a meeting room for clients. Only the office manager can make reservations.", "contradiction", True),
        ("Families can book a nanny. A nanny's first aid certificate expires after 2 years.", "lifecycle", True),
        ("Families can book a nanny. The booking's status changes to cancelled when the nanny is ill.", "lifecycle", False),
        ("The scanner blocks suspicious parcels and tells the guard.", "undefined_term", True),
        ("Guards can report suspicious parcels.", "undefined_term", False),  # a person judges
        ("Guests can print a day pass. The pass should be valid long enough for a visit.", "vague", True),
        ("Drivers can send a location. It is sent as soon as the phone reconnects.", "vague", False),
        ("Drivers can send a location. It is sent as soon as possible.", "vague", True),
        ("Guides can start a tour. If two tours overlap, the later one is moved by 15 minutes.", "failure", False),
        ("Guides can start a tour. If the microphone is unplugged, the tour pauses.", "failure", False),
    ],
)
def test_causes_from_the_fourth_batch(text, rule, scored):
    assert (rule in run(text)[0]) is scored


def test_an_object_stops_before_the_words_that_describe_it():
    assert run("Residents can choose which rooms they want alarms for.")[2].reading.object == "room"


@pytest.mark.parametrize("when", ["soon after a request", "twice a day", "again later", "instead", "overnight"])
def test_an_object_stops_before_a_time_word(when):
    assert run(f"Managers can approve refunds {when}.")[2].reading.object == "refund"
