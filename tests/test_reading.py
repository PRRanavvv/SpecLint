"""How the analyzer reads a spec: layout, sentence structure, tests and traceability."""

import time

import pytest

from backend.app.analyzer import analyze_spec


def titles(report):
    return {issue.title for issue in report.issues}


def requirements(report):
    return [item.requirement.split(": ", 1)[1] for item in report.traceability]


def linked_tests(report, text):
    by_id = {test.id: test for test in report.acceptance_tests}
    row = next(item for item in report.traceability if text in item.requirement)
    return [by_id[test_id] for test_id in row.tests]


# Layout


def test_each_bullet_is_one_requirement_and_headings_are_not():
    report = analyze_spec("Uploads", "## Uploads\n\n- Members can upload files\n* Files must be PDF\n1. Admins can delete a file\n2) Uploads are logged")
    assert requirements(report) == [
        "Members can upload files",
        "Files must be PDF",
        "Admins can delete a file",
        "Uploads are logged",
    ]


@pytest.mark.parametrize("lead_in", ["Admins can:", "- Admins can:", "Admins can do the following:", "**Admins can:**"])
def test_nested_bullets_inherit_their_lead_in(lead_in):
    report = analyze_spec("Admin", f"{lead_in}\n  - invite members\n  - remove members from the workspace")
    assert {"invite", "remove"} <= set(report.intent.actions)
    assert report.reading.actor == "admin"
    assert "Actor is missing" not in titles(report)
    assert len(report.traceability) == 2


def test_negative_lead_in_makes_negative_rules():
    report = analyze_spec("Guests", "Guests cannot:\n- delete projects\n- export reports\n\nGuests can export reports.")
    issue = next(issue for issue in report.issues if issue.title == "Two rules contradict each other")
    assert issue.evidence_quotes == ["export reports", "Guests can export reports."]


def test_a_lead_in_stops_at_the_end_of_its_list():
    report = analyze_spec("Roles", "Admins can:\n- delete projects\n\nMembers can view projects.")
    assert requirements(report)[-1] == "Members can view projects."


def test_wrapped_lines_are_one_sentence():
    report = analyze_spec("Notes", "Travellers can write a note for each stop on\na trip. Notes are visible only to the\ntraveller who wrote them.")
    assert requirements(report) == [
        "Travellers can write a note for each stop on a trip.",
        "Notes are visible only to the traveller who wrote them.",
    ]


def test_given_when_then_becomes_its_own_acceptance_test():
    report = analyze_spec("Uploads", "Scenario: Big file\n  Given a member on the project page\n  When they upload a file over 10 MB\n  Then the upload is rejected with an error")
    test = linked_tests(report, "the upload is rejected")[0]
    assert (test.given, test.when, test.then) == (
        "a member on the project page",
        "they upload a file over 10 MB",
        "the upload is rejected with an error",
    )


def test_out_of_scope_items_are_not_linted():
    report = analyze_spec("Calendar", "Members can add an event.\n\n## Out of scope\n- Fast search\n- Deleting events")
    assert "Unverifiable language needs a measurable target" not in titles(report)
    assert len(report.traceability) == 1


# Sentence structure, with words that are in no word list


@pytest.mark.parametrize(
    ("spec", "actor", "action", "object_"),
    [
        ("Beekeepers can inspect a hive every week.", "beekeeper", "inspect", "hive"),
        ("The curator must catalogue each new artefact within 5 days.", "curator", "catalogue", "artefact"),
        ("As a violinist, I want to transpose a score so that I can play it in another key.", "violinist", "transpose", "score"),
        ("When the kiln reaches 1200 degrees, the controller shall close the gas valve.", "controller", "close", "gas valve"),
        ("Stewards should be able to quickly reseat passengers.", "steward", "reseat", "passenger"),
        ("The app lets gardeners plot a flower bed.", "gardener", "plot", "flower bed"),
        ("Invoices can be disputed by suppliers for 10 days.", "supplier", "dispute", "invoice"),
        ("Referees are allowed to overturn a decision.", "referee", "overturn", "decision"),
        ("Subscribers can sign up for a tasting.", "subscriber", "sign up", "tasting"),
    ],
)
def test_actor_action_and_object_come_from_structure(spec, actor, action, object_):
    reading = analyze_spec("Untitled spec", spec).reading
    assert (reading.actor, reading.action, reading.object, reading.certain) == (actor, action, object_, True)


def test_missing_object_is_critical_only_when_the_verb_needs_one():
    vague = analyze_spec("Workflow", "Users can view and edit whenever needed.")
    assert vague.severity_counts["critical"] == 1
    assert not vague.reading.certain
    assert vague.reading.object is None
    fine = analyze_spec("Accounts", "Visitors can register with an email address.")
    assert fine.severity_counts["critical"] == 0


# Whole words


@pytest.mark.parametrize("spec", [
    "Guests can view the breakfast menu.",
    "Drivers can load goods onto a truck.",
    "Admins can schedule a cleanup.",
    "Nurses can print an uneasy patient's chart.",
    "Members can disconnect a calendar.",
])
def test_words_inside_other_words_do_not_trigger_rules(spec):
    report = analyze_spec("Words", spec)
    assert "Unverifiable language needs a measurable target" not in titles(report)
    assert "connect" not in report.intent.actions


def test_evidence_uses_the_sentence_with_the_whole_word():
    report = analyze_spec("Menu", "Guests can view the breakfast menu. The menu page should be fast.")
    issue = next(issue for issue in report.issues if issue.title.startswith("Unverifiable"))
    assert issue.evidence == "The menu page should be fast."


def test_a_measured_claim_is_not_vague():
    report = analyze_spec("Speed", "Guests can view the menu. The menu page should be fast: it loads within 2 seconds.")
    assert "Unverifiable language needs a measurable target" not in titles(report)


# Contradictions


@pytest.mark.parametrize("spec", [
    "Members can delete their own posts. Members cannot delete posts written by other people.",
    "Free users can upload files of up to 10 MB. Paid users can upload files of up to 100 MB.",
    "Editors can publish an article after review. Editors cannot publish an article before review.",
    "Only admins can delete projects. Admins can delete projects within 30 days.",
    "Drafts are deleted after 30 days. Published posts are kept for 5 years.",
    "Every member can comment. Members can only comment 5 times per hour.",
])
def test_compatible_rules_are_not_contradictions(spec):
    assert "Two rules contradict each other" not in titles(analyze_spec("Rules", spec))


@pytest.mark.parametrize(("spec", "first", "second"), [
    ("Only owners can archive a board. Everyone can archive a board.", "Only owners", "Everyone"),
    ("Receipts are stored for 10 years. Receipts are deleted after 30 days.", "10 years", "30 days"),
    ("Tokens expire after 1 hour. Tokens expire after 7 days.", "1 hour", "7 days"),
    ("Pilots can swap shifts. Shifts cannot be swapped.", "Pilots can", "cannot be swapped"),
    ("Users can upload images of up to 5 MB. The maximum image size is 2 MB.", "5 MB", "2 MB"),
])
def test_contradictions_quote_both_sentences(spec, first, second):
    issue = next(i for i in analyze_spec("Rules", spec).issues if i.title == "Two rules contradict each other")
    assert first in issue.evidence_quotes[0] and second in issue.evidence_quotes[1]
    assert issue.severity == "critical"


# Scored issues and the "worth checking" group


def test_unsure_findings_are_separate_and_cost_nothing():
    report = analyze_spec("Sorting", "Shoppers can sort products. Shoppers can sort by price. The list shows a quick filter bar. If loading fails, an error is shown.")
    assert [issue.title for issue in report.worth_checking] == ["Unverifiable language needs a measurable target"]
    assert not report.issues
    assert (report.score, report.verdict) == (100, "compiles")


def test_a_spec_with_only_low_issues_still_compiles():
    report = analyze_spec(
        "Dashboard notes",
        "Admins can view a dashboard note. The page should be simple. If loading fails, an error is shown.",
        domain="internal_tooling",
    )
    assert [issue.severity for issue in report.issues] == ["low"]
    assert (report.score, report.verdict) == (96, "compiles")


# Acceptance tests and traceability


def test_acceptance_tests_use_the_spec_terms_and_limits():
    report = analyze_spec("Tickets", "Visitors can buy up to 8 tickets per event. Only organisers can cancel an event. If the card is declined, the visitor sees the reason.")
    happy, limit = linked_tests(report, "Visitors can buy")[:2]
    assert (happy.when, happy.then) == ("the visitor tries to buy 8 tickets per event", "the tickets are bought")
    assert "9 tickets" in limit.when
    denied = linked_tests(report, "Only organisers")[-1]
    assert "not an organiser" in denied.given and "cancel an event" in denied.when
    declined = linked_tests(report, "card is declined")[0]
    assert (declined.when, declined.then) == ("the card is declined", "the visitor sees the reason")


def test_each_requirement_links_to_its_own_tests():
    report = analyze_spec("Clinic", "Patients can book an appointment. Doctors can cancel an appointment. The page should be easy to use.")
    booked, cancelled, vague = report.traceability
    assert booked.tests and cancelled.tests and not set(booked.tests) & set(cancelled.tests)
    assert vague.tests == [] and vague.open_questions


def test_every_test_id_is_unique_and_every_link_resolves():
    report = analyze_spec("Clinic", "Patients can book an appointment.\nPatients can book an appointment.\nNurses can cancel an appointment.")
    ids = [test.id for test in report.acceptance_tests]
    assert len(ids) == len(set(ids))
    assert {test_id for item in report.traceability for test_id in item.tests} <= set(ids)


def wording(report):
    return [f"Given {test.given}, when {test.when}, then {test.then}" for test in report.acceptance_tests]


def test_times_in_plain_facts_reach_the_acceptance_tests():
    report = analyze_spec("Invitations", "Admins can invite people by email. An invitation expires after 7 days. After 10 days the invitation is deleted.")
    assert any("expires after 7 days" in text for text in wording(report)), wording(report)
    assert any("10 days" in text and "deleted" in text for text in wording(report)), wording(report)


def test_a_condition_stays_with_every_outcome_it_controls():
    report = analyze_spec("Invitations", "Admins can invite people by email. If the email bounces, the invitation is marked as failed and the admin can resend it.")
    marked = [test for test in report.acceptance_tests if "marked as failed" in test.then]
    assert marked and all("the email bounces" in test.when for test in marked), wording(report)


def test_a_described_denial_is_not_read_as_a_broken_rule():
    report = analyze_spec("Refunds", "Only managers can refund an order. Other roles receive a 403 error.")
    denial = next(test for test in report.acceptance_tests if "403" in test.then)
    assert "breaks the rule" not in denial.given
    assert "manager tries" not in denial.when


def test_test_names_are_not_repeated():
    report = analyze_spec("Invitations", "Only admins can send invitations. Admins can send at most 50 invitations per day.")
    names = [test.name for test in report.acceptance_tests]
    assert len(names) == len(set(names)), names


def test_an_unmet_precondition_is_not_a_failure_path():
    report = analyze_spec("Joining", "Admins can invite people to a project. If they don't have an account, they sign up first.")
    assert "Failure behavior is not specified" in {issue.title for issue in report.issues}


@pytest.mark.parametrize("spec", [
    "Archived chats are kept for 60 days. Archived chats are deleted 7 days after they are archived.",
    "Guests can change a reservation until 6 hours before arrival. Guests cannot change reservations.",
])
def test_event_based_times_and_flat_bans_are_compared(spec):
    assert "Two rules contradict each other" in titles(analyze_spec("Rules", spec))


@pytest.mark.parametrize("spec", [
    "Guests can change a reservation until 6 hours before arrival. After that, guests cannot change reservations.",
    "Archived chats are kept for 60 days. Archived chats are deleted 7 days after the workspace is closed.",
])
def test_times_with_another_starting_point_are_not_contradictions(spec):
    assert "Two rules contradict each other" not in titles(analyze_spec("Rules", spec))


@pytest.mark.parametrize("spec, object_", [
    ("Teachers can give a student a hall pass.", "hall pass"),
    ("The clerk can send the customer a receipt.", "receipt"),
    ("Admins can assign a volunteer a shift.", "shift"),
])
def test_the_thing_given_is_the_object_not_the_receiver(spec, object_):
    assert analyze_spec("Desk", spec).reading.object == object_


def test_must_be_approved_is_not_a_data_limit():
    assert "Data constraints are missing" in titles(analyze_spec("Claims", "Drivers can submit an expense. Expenses must be approved by a manager."))


@pytest.mark.parametrize("failure", ["If the connection is lost, the draft is kept.", "If the app crashes, the draft is restored.", "When the network goes down, the draft is kept."])
def test_interruptions_count_as_failure_behaviour(failure):
    assert "Failure behavior is not specified" not in titles(analyze_spec("Drafts", f"Writers can publish an article. {failure}"))


def test_handing_over_control_is_a_sensitive_transfer():
    report = analyze_spec("Fleet", "Fleet managers can hand over control of a vehicle to another driver.")
    assert {"Security and abuse controls are unstated", "Receiving party consent is unspecified"} <= titles(report)


def test_people_are_learned_from_the_spec_not_only_from_a_list():
    report = analyze_spec("Bar menu", "Baristas can create a drink. Drinks can be archived by baristas. They must pick a size for each drink.")
    assert report.reading.certain and report.intent.actors == ["barista"]
    assert "Data constraints are missing" in titles(report)
    archived = linked_tests(report, "archived by baristas")[0]
    assert archived.when.startswith("the barista tries to archive")
    assert "the barista" in linked_tests(report, "must pick a size")[0].when


def test_things_that_can_do_something_are_not_people():
    report = analyze_spec("Uploads", "Members can upload a file. A file can contain up to 100 pages. The link can open the file.")
    assert report.intent.actors == ["member"]


def test_scheduled_system_work_is_not_an_abuse_risk():
    report = analyze_spec("Cleanup", "The system shall delete temporary files after 2 days. If a deletion fails, the system retries it.")
    assert "Security and abuse controls are unstated" not in titles(report)


def test_display_toggles_do_not_need_a_failure_path():
    report = analyze_spec("Player", "Listeners can turn subtitles on or off. Listeners can mute the player.")
    assert "Failure behavior is not specified" not in titles(report)


@pytest.mark.parametrize("spec, actor, object_", [
    ("Dispatchers can see where each truck is.", "dispatcher", "truck"),
    ("Nurses can see patient charts.", "nurse", "patient chart"),
    ("Managers can check how many orders are open.", "manager", "order"),
    ("Residents can vote in a survey once.", "resident", "survey"),
])
def test_things_people_look_at_or_vote_in_are_objects(spec, actor, object_):
    reading = analyze_spec("Overview", spec).reading
    assert (reading.actor, reading.object) == (actor, object_)


def test_permission_tables_are_read_as_rules():
    report = analyze_spec("Access", "| Role | Can | Cannot |\n|---|---|---|\n| Admin | delete projects | delete the workspace |\n| Member | view projects | |")
    names = [test.name for test in report.acceptance_tests]
    assert names[:3] == ["Admin can delete the project", "Admin cannot delete the workspace", "Member can view the project"]
    assert ["delete projects"] in [issue.evidence_quotes for issue in report.issues]


def test_a_spec_with_nothing_readable_does_not_compile_cleanly():
    report = analyze_spec("Fields", "Titles are 80 characters. Due dates are optional.")
    assert report.reading.object is None and report.verdict != "compiles"
    assert "No clear action" in report.summary


def test_a_spec_at_the_size_limit_is_quick():
    text = " ".join(f"Role{number} can edit item{number} reports." for number in range(400))[:12000]
    started = time.perf_counter()
    analyze_spec("Long", text)
    analyze_spec("Long", ("Users can upload files. " * 500)[:12000])
    assert time.perf_counter() - started < 2.5


def test_the_failure_question_is_about_the_quoted_sentence():
    report = analyze_spec("Tickets", "Visitors can buy a ticket. Visitors can send a message to the organiser.")
    issue = next(issue for issue in report.issues if issue.title == "Failure behavior is not specified")
    assert ("message" in issue.test_prompt) == ("message" in issue.evidence)


def test_facts_about_time_become_tests_about_time():
    report = analyze_spec("Files", "Deleted files are kept for 30 days. Sessions expire after 20 minutes. Users can delete a file.")
    kept, expired = (linked_tests(report, text)[0] for text in ("kept for 30", "Sessions expire"))
    assert (kept.given, kept.when) == ("a deleted file", "less than 30 days have passed")
    assert (expired.given, expired.when) == ("a session", "20 minutes have passed")


def test_starting_points_keep_their_words():
    report = analyze_spec("Sessions", "Sessions expire 12 hours after sign-in. When a session expires, the system shows a sign-in page. The system sends a daily summary.")
    expired, shown, sent = (linked_tests(report, text)[0] for text in ("12 hours after", "session expires", "daily summary"))
    assert (expired.when, expired.then) == ("12 hours have passed", "sessions expire 12 hours after sign-in")
    assert shown.given == "a session"
    assert sent.given == "the system"
