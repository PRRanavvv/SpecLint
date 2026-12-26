"""The specs in the example menu. The first one is the sample the page opens with."""

from .models import ExampleSpec

EXAMPLES = [
    ExampleSpec(
        title="Transfer workspace ownership",
        spec_text=(
            "Workspace admins can transfer ownership to another member. "
            "The current owner should confirm the transfer and the new owner gets notified. "
            "The transfer should be simple and safe."
        ),
    ),
    ExampleSpec(
        title="Two-factor authentication setup",
        spec_text=(
            "Users can enable two-factor authentication from account settings. "
            "They scan a QR code and enter a verification code. "
            "The setup should be secure and easy to recover from."
        ),
    ),
    ExampleSpec(
        title="Password reset flow",
        spec_text=(
            "Users can reset their password by entering their email address. "
            "If the account exists, send a reset link. "
            "The link should expire and the process should prevent abuse."
        ),
    ),
    ExampleSpec(
        title="Connect GitHub repository",
        spec_text=(
            "Workspace admins can connect a GitHub repository to a project. "
            "The app imports pull requests and issues after authorization. "
            "The connection should be fast, reliable, and easy to disconnect."
        ),
    ),
]
