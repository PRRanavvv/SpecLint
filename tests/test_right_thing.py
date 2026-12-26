"""A rule must match the thing it is about, not the first noun that looks like it.

Two mistakes are covered: quoting or blaming a sentence about something else, and letting a
rule about something else count as the answer.
"""

import pytest

from backend.app.analyzer import analyze_spec

RESET = "Reset link lifecycle is incomplete"
IDENTITY = "Password reset identity disclosure is undefined"
PUBLIC = "Public link lifecycle is incomplete"
CONSENT = "Receiving party consent is unspecified"
DELETION = "Destructive confirmation consent is ambiguous"
UPLOADER = "File deletion permissions are underspecified"
SHARED_FILES = "Shared file deletion semantics conflict"
SHARED_CONTENT = "Shared content ownership after deletion is undefined"
PROTECTED = "Protected member removal rules are undefined"
REMOVED = "Member removal lifecycle is undefined"
PERMISSION = "Permission boundary is underspecified"
AUTO_LOGIN = "Post-reset session behavior is undefined"
REUSE = "Password reuse rule is underspecified"
CONTROLS = "Security and abuse controls are unstated"

RESET_LINE = "Subscribers can ask for a password reset link"
PUBLIC_LINE = "Curators can make a public link to a gallery"


def _issues(text: str) -> dict:
    return {issue.title: issue for issue in analyze_spec("Check", text).issues}


def _prose(*lines: str) -> str:
    return " ".join(f"{line}." for line in lines)


def _bullets(*lines: str) -> str:
    return "\n".join(f"- {line}" for line in lines)


def _headings(*lines: str) -> str:
    return "\n\n".join(f"## Part {number}\n\n{line}." for number, line in enumerate(lines, 1))


LAYOUTS = pytest.mark.parametrize("layout", [_prose, _bullets, _headings])
ORDERS = pytest.mark.parametrize("lines", [(RESET_LINE, PUBLIC_LINE), (PUBLIC_LINE, RESET_LINE)], ids=["reset first", "public first"])


# Reset links and public links


@LAYOUTS
@ORDERS
def test_each_link_issue_quotes_its_own_link(layout, lines):
    issues = _issues(layout(*lines))
    assert issues[RESET].evidence_quotes == [RESET_LINE + ("" if layout is _bullets else ".")]
    assert issues[IDENTITY].evidence_quotes == issues[RESET].evidence_quotes
    assert issues[PUBLIC].evidence_quotes == [PUBLIC_LINE + ("" if layout is _bullets else ".")]


@LAYOUTS
@ORDERS
def test_the_expiry_of_one_link_does_not_answer_for_the_other(layout, lines):
    reset_known = _issues(layout(*lines, "The reset link expires after 45 minutes"))
    assert PUBLIC in reset_known
    assert "- Link expiry: [Decide: link expiry time]" not in reset_known[RESET].to_answer
    public_known = _issues(layout(*lines, "The public link expires after 9 days"))
    assert PUBLIC not in public_known
    assert "- Link expiry: [Decide: link expiry time]" in public_known[RESET].to_answer


@pytest.mark.parametrize("follow_up", ["The link expires after 45 minutes.", "It expires after 45 minutes.", "It is valid for 45 minutes."])
def test_a_link_without_a_name_is_the_one_just_mentioned(follow_up):
    after_reset = _issues(f"{PUBLIC_LINE}. {RESET_LINE}. {follow_up}")
    assert PUBLIC in after_reset and len(after_reset[RESET].to_answer) == 2
    after_public = _issues(f"{RESET_LINE}. {PUBLIC_LINE}. {follow_up}")
    assert PUBLIC not in after_public and len(after_public[RESET].to_answer) == 3


def test_a_heading_says_which_link_a_line_is_about():
    text = "## Password reset\n\n- Subscribers can ask for a link by email\n- The link expires after 45 minutes\n\n## Public links\n\n- Curators can make a public link to a gallery\n- The link shows the gallery title"
    issues = _issues(text)
    assert len(issues[RESET].to_answer) == 2
    assert issues[RESET].evidence_quotes == ["Subscribers can ask for a link by email"]
    assert PUBLIC in issues


def test_a_rule_for_every_link_covers_both():
    issues = _issues(f"{RESET_LINE}. {PUBLIC_LINE}. All links expire after 2 days.")
    assert PUBLIC not in issues and len(issues[RESET].to_answer) == 2


def test_two_links_in_one_sentence_are_kept_apart():
    issues = _issues(f"{RESET_LINE}. {PUBLIC_LINE}. A public link expires after 9 days, but the reset link works only once.")
    assert PUBLIC not in issues
    assert [line.split(":")[0] for line in issues[RESET].to_answer] == ["- Link expiry", "- Older links"]


@pytest.mark.parametrize("other", ["Sessions expire after 45 minutes.", "An invite link expires after 45 minutes.", "API tokens are valid for 45 days."])
def test_something_else_expiring_does_not_answer_for_a_reset_link(other):
    assert "- Link expiry: [Decide: link expiry time]" in _issues(f"{RESET_LINE}. {other}")[RESET].to_answer


@pytest.mark.parametrize("text", [
    "Planners can reset the chart filters and copy a link to the chart.",
    "Planners can reset a public link.",
    "Planners can reset the board. Curators can make a public link to a gallery.",
])
def test_resetting_something_else_is_not_a_password_reset(text):
    assert not {RESET, IDENTITY} & set(_issues(text))


def test_a_reset_by_code_has_no_reset_link():
    issues = _issues(f"Subscribers can reset their password with a code. {PUBLIC_LINE}.")
    assert RESET not in issues and {IDENTITY, PUBLIC} <= set(issues)


def test_the_reset_issue_quotes_the_reset_and_not_another_email():
    issues = _issues("The shop sends each receipt by email. Subscribers can ask for a password reset.")
    assert issues[IDENTITY].evidence_quotes == ["Subscribers can ask for a password reset."]


@pytest.mark.parametrize("other", ["Partners can send 90 requests per hour to the API.", "Digest emails go out 2 times per day."])
def test_a_limit_on_something_else_does_not_limit_reset_requests(other):
    lines = _issues(f"{RESET_LINE}. {other}")[IDENTITY].to_answer
    assert any(line.startswith("- Repeated requests") for line in lines)


@pytest.mark.parametrize("limit", ["Requests are limited to 3 requests per hour.", "Each person can do this 3 times per hour.", "Reset requests are rate limited."])
def test_a_limit_on_reset_requests_counts(limit):
    lines = _issues(f"{RESET_LINE}. {limit}")[IDENTITY].to_answer
    assert not any(line.startswith("- Repeated requests") for line in lines)


def test_a_vague_public_expiry_is_not_a_question_about_the_reset_link():
    issues = _issues(f"{RESET_LINE}. {PUBLIC_LINE}. The public link should expire after some time.")
    vague = issues["Unverifiable language needs a measurable target"]
    assert not any("Link expiry" in line for line in vague.to_answer)
    assert "- Link expiry: [Decide: link expiry time]" in issues[RESET].to_answer


def test_opening_a_page_without_an_account_is_not_a_public_link():
    assert PUBLIC not in _issues("Visitors can browse the catalogue without signing in. Subscribers get a confirmation link after joining.")


def test_a_shared_link_opened_without_an_account_is_public():
    assert PUBLIC in _issues("Curators can share a gallery with a link. People can open it without signing in.")


@pytest.mark.parametrize("ends", ["Curators can revoke access.", "Curators can revoke it at any time.", "The gallery link is disabled when the curator leaves."])
def test_ending_public_access_still_counts(ends):
    assert PUBLIC not in _issues(f"{PUBLIC_LINE}. {ends}")


def test_signing_in_after_joining_is_not_part_of_a_reset():
    assert AUTO_LOGIN not in _issues("New subscribers are logged in automatically after they join.")
    assert AUTO_LOGIN in _issues(f"{RESET_LINE}. After choosing a new password they are logged in automatically.")


def test_changing_an_email_with_the_current_password_does_not_define_reuse():
    issues = _issues("Subscribers cannot reuse an old password. Subscribers type their current password to change their email.")
    assert REUSE in issues
    assert REUSE not in _issues("Subscribers cannot reuse an old password. The last 4 passwords are blocked.")


# Deletion, ownership and permissions


def test_a_receipt_is_not_a_deletion_confirmation():
    assert DELETION not in _issues("Sellers can delete a listing. Buyers receive a confirmation email after paying.")
    assert DELETION not in _issues("Sellers can delete a listing. Sellers receive an order confirmation email.")


def test_a_deletion_confirmation_is_still_found():
    assert DELETION in _issues("Sellers can delete their shop. They receive a confirmation email.")
    assert DELETION in _issues("Sellers can delete their shop. We send a confirmation email first.")


def test_verifying_something_else_does_not_approve_a_deletion():
    assert DELETION in _issues("New sellers must verify their phone number. Sellers can delete their shop. They receive a confirmation email.")
    assert DELETION not in _issues("Sellers can delete their shop. They receive a confirmation email. They must click the link before the shop is deleted.")


def test_accepting_an_invitation_is_not_accepting_ownership():
    transfer = "Captains can transfer team ownership to another player."
    assert CONSENT in _issues(f"An invited player joins once they have accepted the invitation. {transfer}")
    assert CONSENT in _issues(f"Players join after they accept the club terms. {transfer}")
    assert CONSENT not in _issues(f"{transfer} The new owner must accept the transfer first.")
    assert CONSENT not in _issues(f"{transfer} Nothing changes until the other player accepts.")


def test_a_limit_on_deleting_one_thing_does_not_protect_another():
    assert PERMISSION in _issues("Anyone can delete a photo. Only curators can delete galleries.")
    assert PERMISSION not in _issues("Anyone can delete a photo. Only curators can delete photos of other people.")


def test_deleting_something_else_does_not_cover_an_uploader_who_left():
    assert UPLOADER in _issues("Only the uploader can delete a recording. Admins can delete a studio.")
    assert UPLOADER not in _issues("Only the uploader can delete a recording. Admins can delete any recording after 30 days.")


def test_only_files_that_are_gone_conflict_with_shared_files():
    assert SHARED_FILES not in _issues("Players can share files with their team. Deleted seasons are gone permanently.")
    assert SHARED_FILES in _issues("Players can share files with their team. Deleted files are gone permanently.")


def test_deleting_a_draft_is_not_deleting_a_person():
    assert SHARED_CONTENT not in _issues("Players can delete a draft. Comments remain visible to other players and members.")
    assert SHARED_CONTENT not in _issues("Members can delete a draft. Comments remain visible.")
    assert SHARED_CONTENT in _issues("Members can delete their account. Their comments remain visible.")
    assert SHARED_CONTENT in _issues("Admins can suspend a user. When a user is deleted, comments remain visible.")


def test_other_limits_on_admins_do_not_protect_them_from_removal():
    remove = "Admins can remove a member from the project."
    assert PROTECTED in _issues(f"{remove} Admins cannot edit receipts.")
    assert PROTECTED not in _issues(f"{remove} The owner cannot be removed.")
    assert PROTECTED not in _issues(f"Admins can remove any member except the owner from the project.")


def test_editing_your_own_comments_says_nothing_about_a_removed_member():
    remove = "Admins can remove a member from the project."
    assert REMOVED in _issues(f"{remove} Authors can edit their comments.")
    assert REMOVED not in _issues(f"{remove} Their comments go to the project owner.")


def test_an_order_history_is_not_an_audit_log():
    assert CONTROLS in _issues("Admins can export receipts. Shoppers can view their order history.")
    assert CONTROLS not in _issues("Admins can export receipts. Each export is kept in the history.")


# Answers in other words still count


RESET_ANSWERED = [
    "If a tenant forgets their password, they enter their email and receive a reset link. The link expires after 20 minutes. It can be used once. A new request cancels the older link. The same message is shown for unknown emails. Requests are rate limited.",
    "## Forgotten password\n\n- Tenants request a link by email\n- Expires after 20 minutes\n- Works only once\n- A new request cancels the previous link\n- Same message whether or not the email exists\n- At most 5 requests per hour",
    "A tenant can reset a forgotten password. We email a secure link that is valid for 20 minutes and works once. Asking again invalidates the previous link. The page shows the same message for every email. Limit: 5 requests per hour per email address.",
    "Tenants can request a password reset link. Sessions expire after 8 hours. The reset link expires after 20 minutes, can only be used once and a newer link replaces the previous link. Unknown emails get the same response. Limited to 5 emails per hour.",
    "Password reset tokens expire after 20 minutes. Tokens are single-use. A new token invalidates the previous token. Tenants can request a password reset token by email. The same response is shown for unknown emails. The endpoint is rate limited.",
    "# Accounts\n\n## Sign in\n\n- Drivers sign in with email and password\n- Login attempts are limited to 5 attempts per hour\n\n## Reset\n\n- Drivers can request a password reset link\n- The link expires after 1 hour, works only once, and a new link cancels the previous link\n- Same response for unknown emails\n- 3 requests per hour",
]
PUBLIC_ANSWERED = [
    "Hosts can create a shareable link. Access expires after 30 days.",
    "Hosts can create a shareable link for a trip. Shared trips expire after 30 days.",
    "Anyone with the link can view the trip without an account. Links expire after 7 days.",
    "Hosts can publish a trip and get a public link. Hosts can unpublish the trip, and the link is disabled.",
    "Given a public link, when the host revokes it, then viewers see a message. Hosts can create a public link.",
]


@pytest.mark.parametrize("text", RESET_ANSWERED)
def test_a_complete_reset_is_not_asked_about(text):
    assert not {RESET, IDENTITY} & set(_issues(text))


@pytest.mark.parametrize("text", PUBLIC_ANSWERED)
def test_a_complete_public_link_is_not_asked_about(text):
    assert PUBLIC not in _issues(text)


@pytest.mark.parametrize("text", [
    "Owners can transfer ownership to a member. The member receives a request and ownership moves only after they accept.",
    "Owners can transfer a studio to another member. The new owner must accept the studio within 7 days.",
    "Admins can promote a member. The member must accept the new role.",
])
def test_accepting_the_thing_itself_is_consent(text):
    assert CONSENT not in _issues(text)


def test_a_removed_group_of_people_is_one_person():
    issue = _issues("Leaders can remove people from a project.")[REMOVED]
    assert "a people" not in issue.why_it_matters and "removed person" in issue.test_prompt
