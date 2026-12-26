"""The specs in the example menu. The first one is the sample the tool opens with, and the last one has no gaps."""

from .models import ExampleSpec

EXAMPLES = [
    ExampleSpec(
        title="Group chat",
        spec_text=(
            "Students can create a group chat for their project. "
            "Anyone in the group can add or remove people. "
            "Messages should load fast."
        ),
    ),
    ExampleSpec(
        title="Lost and found",
        spec_text=(
            "Students can post lost items with a photo. "
            "The finder can message the owner. "
            "Old posts are deleted after a while."
        ),
    ),
    ExampleSpec(
        title="Canteen food ratings",
        spec_text=(
            "Students can rate canteen meals from 1 to 5 stars. "
            "Anyone can edit a review. "
            "The average rating should update quickly."
        ),
    ),
    ExampleSpec(
        title="Sharing class notes",
        spec_text=(
            "Students can upload their class notes. "
            "Anyone with the link can download them. "
            "The page should be easy to search."
        ),
    ),
    ExampleSpec(
        title="Group chat, made smaller",
        spec_text=(
            "Students on a project can post messages of up to 500 characters in its group chat. "
            "New messages appear within 2 seconds. "
            "If a message can't be sent, it stays in the box and the student sees \"Not sent, try again\"."
        ),
    ),
]
