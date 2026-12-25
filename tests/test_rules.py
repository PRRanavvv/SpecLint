"""Rule behaviour that later, first-run batches showed to be wrong. Sentences here are new ones."""

import pytest

from backend.app.analyzer import analyze_spec

FAILURE = "Failure behavior is not specified"


def _titles(text: str) -> set[str]:
    return {issue.title for issue in analyze_spec("Check", text).issues}


@pytest.mark.parametrize("unhappy", [
    'If the court is fully booked, the player sees "No courts left" and the next free hour.',
    "If the sensor loses power, the last reading stays on the screen.",
    "If the lane was closed in the meantime, the player gets a message with another lane.",
    "If a recording has no sound, the export button is disabled.",
])
def test_an_unhappy_path_counts_however_it_is_worded(unhappy):
    assert FAILURE not in _titles(f"Players can reserve a court for one hour and cancel it. {unhappy}")


@pytest.mark.parametrize("ordinary", [
    "If the player is a member, they get a discount.",
    "If the player has no account, they can create one.",
    "If the court is indoors, the price includes lighting.",
    "When the court is reserved, the player sees a message.",
])
def test_an_ordinary_condition_is_not_failure_behaviour(ordinary):
    assert FAILURE in _titles(f"Players can reserve a court for one hour and cancel it. {ordinary}")


@pytest.mark.parametrize("amount", ["450 characters", "500 words", "412 rows"])
def test_an_amount_is_not_an_http_error_code(amount):
    assert FAILURE in _titles(f"Editors can publish an article of up to {amount}.")


@pytest.mark.parametrize("code", ["the page returns 404", "they see a 500 error", "the API responds with HTTP 409", "the status is 503"])
def test_an_http_error_code_is_failure_behaviour(code):
    assert FAILURE not in _titles(f"Editors can publish an article of up to 90 words. For an unpublished article {code}.")


@pytest.mark.parametrize("device", ["water meter", "charger", "projector", "smoke detector", "speedometer"])
def test_a_device_is_not_a_person(device):
    reading = analyze_spec("Readings", f"The {device} must send a reading every hour. Technicians can view the reading.").reading
    assert (reading.actor, reading.object) == ("technician", "reading")


@pytest.mark.parametrize(("sentence", "thing"), [
    ("Tenants can report a leak online.", "leak"),
    ("Members can renew a passport application online or by post.", "passport application"),
    ("Agents can edit a contact offline when there is no signal.", "contact"),
    ("Managers can approve online orders.", "online order"),
])
def test_online_after_the_object_is_not_part_of_its_name(sentence, thing):
    assert analyze_spec("Check", sentence).reading.object == thing
