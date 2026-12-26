"""Open questions: "[Decide: ...]" placeholders, the lines that carry them, and what counts as an answer.

A rewrite lists each gap under "## Decisions" as "- <label>: [Decide: <question>]". The label ties the
line to one question of one issue. Replacing the brackets with a specific answer settles that
question and nothing else; a placeholder or a vague answer leaves the issue as it was.
"""

from __future__ import annotations

from dataclasses import dataclass
import re

from .words import MEASURED, QUALITY, VAGUE_BEFORE_NOUN, VAGUE_MANNER, VAGUE_PREDICATE

SECTION = "Decisions"
# Closed brackets may hold one nested pair and wrap over a line; unclosed ones end with the line.
_INSIDE = r"(?:[^\[\]\n]|\n(?!\s*(?:\n|[-*#|]))|\[[^\[\]\n]*\])"
PLACEHOLDER = re.compile(rf"\[\s*decide\b{_INSIDE}{{0,1500}}\](?:\([^\s()]*\))?|\[\s*decide\b[^\n]*", re.I)
# The same thing typed by hand. What follows "TBD:" or "TODO" is a note about the gap, not a requirement.
_LATER = r"(?i:decided|confirmed|determined|defined|agreed|announced)"
_NOT_A_NOTE = r"(?!\s+(?i:list|item|app|task|note)s?\b)"  # "a TODO list" is a thing people use
_TYPED = (
    rf"[\[(]\s*(?:(?i:tbd|tbc|tba|todo)|(?i:to be) {_LATER})\b{_NOT_A_NOTE}[^\[\]()\n]*[\])]"
    r"|(?<![\"“'\w])(?i:tbd|tbc|tba|todo)\s*:[^\n.!?]*"
    rf"|(?<![\"“'\w])TODO\b(?![\"”']){_NOT_A_NOTE}[^\n.!?]*"
    r"|(?<![\"“'\w])(?i:tbd|tbc|tba)\b(?![\"”'])"
    r"|\b(?i:to be decided)\b(?!\s+by (?!the end)(?:an?|the|our|their|vote|\w+s)\b)"
    rf"|(?:(?<=\bis )|(?<=\bare )|(?<=\bfor )|(?<=: )|^)(?i:to be) {_LATER}(?=\s*(?:$|[.;,)]))"
)
_OPEN = re.compile(rf"(?i:{PLACEHOLDER.pattern})|{_TYPED}", re.M)
_FIRST_MARK = 0xE000  # private-use characters stand in for placeholders while the layout is read
_MARK = re.compile("[\ue000-\uf8ff]")


@dataclass(frozen=True)
class Ask:
    label: str
    question: str
    kind: str  # what an answer must contain: see is_answer

    @property
    def line(self) -> str:
        return f"- {self.label}: [Decide: {self.question}]"


# rule -> (gap, label, question or None for the issue's own question, kind)
_ASKS: dict[str, list[tuple[str, str, str | None, str]]] = {
    "primary_object": [("", "What this applies to", None, "thing")],
    "actor": [("", "Who does this", None, "who")],
    "permission": [("", "Who is allowed", None, "who")],
    "consent": [("", "Acceptance", "whether the receiving person must accept first, and what happens if they do nothing", "choice")],
    "destructive": [("", "Confirming a deletion", "whether deletion waits for a click, and how long the confirmation stays valid", "choice")],
    "account_deletion": [
        ("confirm", "Confirming a deletion", "whether deletion waits for a click, and how long the confirmation stays valid", "choice"),
        ("undo", "Undoing a deletion", "whether it can be restored, and for how long", "choice"),
        ("kept", "Data that stays", "what happens to shared work, and which records the law says to keep", "text"),
    ],
    "lifecycle": [("", "How it ends", None, "text")],
    "shared_content": [("", "Shared content after deletion", "who owns it, and who can edit or remove it", "text")],
    "member_removal": [("", "After a removal", "what happens to the removed person's work, and how they can come back", "text")],
    "protected_members": [("", "Who cannot be removed", "whether that includes owners, other admins or the last admin", "who")],
    "uploader_delete": [("", "After the uploader leaves", "who can delete the file", "who")],
    "shared_delete": [("", "Deleting a shared file", "what happens for everyone it was shared with", "text")],
    "reset_link": [
        ("expiry", "Link expiry", "link expiry time", "time"),
        ("once", "Link reuse", "whether a reset link works only once", "choice"),
        ("replaced", "Older links", "whether a new request cancels older links", "choice"),
    ],
    "reset_identity": [
        ("neutral", "Unknown email", "what someone sees when the email has no account", "text"),
        ("throttled", "Repeated requests", "how many reset requests are allowed, and in what time", "amount"),
    ],
    "password_reuse": [("", "Blocked passwords", "how many previous passwords cannot be used again", "amount")],
    "auto_login": [("", "Other sessions", "whether other sessions are signed out, and whether two-factor checks still apply", "choice")],
    "public_link": [("", "Public link", "when it stops working, and who can turn it off", "text")],
    "data_constraints": [("", "Valid input", None, "text")],
    "failure": [("", "If it fails", None, "text")],
    "security": [("", "Logging and limits", "what is logged, and how often this is allowed", "text")],
    "no_hard_rules": [("", "Mandatory rules", "which behaviour is required", "text")],
}
_FIXED = {_label.lower(): kind for asks in _ASKS.values() for _, _label, _, kind in asks}
_LINE = re.compile(r'^(?P<label>"[^"]*" (?:in|or) "[^"]*"|[A-Z][\w\' ]{2,40}):\s*(?P<answer>.*)$')


def asks_for(rule: str, question: str, gaps: tuple[str, ...], quotes: list[str], words: str = "") -> list[Ask]:
    """The questions that settle one issue."""
    own = question[:1].lower() + question[1:]
    own = own.rstrip("?") if own.startswith("what happens if") else own
    first = _short_quote(quotes[0]) if quotes else ""
    if rule == "undefined_term":
        return [Ask(f'"{words}" in "{first}"', "what exactly counts as this", "measure")]
    if rule == "vague":
        shared = asks_for("reset_link", question, gaps, quotes) if gaps else []  # one gap, one question
        return [*shared, *([Ask(f'"{words}" in "{first}"', "a limit, a time or a result someone can check", "measure")] if words else [])]
    if rule == "file_types":
        return [Ask(f'"{words}" in "{first}"', "the exact file types", "list")]
    if rule == "pronoun":
        return [Ask(f'"it" in "{first}"', f"whether this means the {words}", "thing")]
    if rule == "contradiction":
        label = f'"{first}" or "{_short_quote(quotes[1])}"' if len(quotes) > 1 else f'"both rules" in "{first}"'
        return [Ask(label, "which rule applies, and when", "rule")]
    return [Ask(label, text or own, kind) for gap, label, text, kind in _ASKS.get(rule, []) if not gap or gap in gaps]


def same_label(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", label.lower()).strip()


def read_line(body: str) -> tuple[str, str] | None:
    """Split a line from the Decisions section into its label and answer, if it has a known label."""
    match = _LINE.match(body)
    if not match or not (match.group("label").startswith('"') or match.group("label").lower() in _FIXED):
        return None
    return match.group("label"), match.group("answer").strip()


def kind_of(label: str) -> str:
    if not label.startswith('"'):
        return _FIXED[label.lower()]
    if '" or "' in label or label.startswith('"both rules"'):
        return "rule"
    if label.startswith('"it" '):
        return "thing"
    return "list" if re.match(r'"[^"]*(?:types?|formats?)" ', label) else "measure"


def _short_quote(text: str, limit: int = 140) -> str:
    text = re.sub(r"\s+", " ", text).strip().rstrip(".").replace('"', "'")
    return text if len(text) <= limit else f"{text[:limit].rsplit(' ', 1)[0]}..."


# Placeholders


def lift(text: str) -> tuple[str, list[str]]:
    """Swap each placeholder or typed "TBD" for one marker character, so its words never reach a rule or the layout."""
    found: list[str] = []

    def replace(match: re.Match[str]) -> str:
        found.append(re.sub(r"\s+", " ", match.group(0)))
        return chr(_FIRST_MARK + len(found) - 1)

    return _OPEN.sub(replace, _MARK.sub("", text)), found


def drop_marks(text: str) -> str:
    return re.sub(r"\s+([.,;:!?])", r"\1", re.sub(r"\s+", " ", _MARK.sub(" ", text))).strip() if _MARK.search(text) else text


def put_back(text: str, found: list[str]) -> str:
    return _MARK.sub(lambda match: found[ord(match.group(0)) - _FIRST_MARK], text)


def has_mark(text: str) -> bool:
    return bool(_MARK.search(text))


# Answers

_UNDECIDED = re.compile(
    r"\b(?:tbd|tbc|tba|todo(?!\s+(?:list|item|app|task|note)s?\b)|fixme|to be (?:decided|confirmed|determined|defined|agreed|discussed|announced)|undecided|not (?:yet )?(?:sure|decided|known|defined)|unsure|"
    r"(?:don't|do not) know|no idea|(?:will|we'll|let's) (?:decide|see|discuss)|decide later|somehow|sometimes?|someday|(?:the|as) usual|in due course|at some point|in the near future|before long|"
    r"shortly|(?:a|some) (?:short|long|little) (?:time|while)|(?:a few|several|some|a couple of) (?:seconds?|minutes?|hours?|days?|weeks?|months?|times?)|n/a)\b",
    re.I,
)
_EMPTY = {
    "a", "an", "the", "it", "is", "be", "to", "of", "for", "and", "or", "so", "as", "very", "really", "quite", "pretty", "enough", "possible", "more", "less", "too", "than", "just", "with", "in", "on", "at", "by",
    "unknown", "depends", "whatever", "something", "anything", "someone", "somebody", "somewhere", "stuff", "things", "thing", "later", "none", "nothing", "good", "ok", "okay", "fine", "maybe",
    "they", "them", "this", "that", "some", "people", "person", "before", "after", "case", "cases", "either", "both", "neither",
}
_NUMBER = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|twelve|twenty|thirty)"
_DURATION = re.compile(rf"\b{_NUMBER}[ -]?(?:working |business |calendar )?(?:s|m|h|d|ms|secs?|seconds?|mins?|minutes?|hrs?|hours?|days?|nights?|weeks?|months?|years?)\b", re.I)
_EVENT = re.compile(r"\b(?:when|once|until|as soon as|after)\s+(?:\S+\s+){1,}\S+", re.I)
_FILE_TYPE = re.compile(r"\b(?:pdf|png|jpe?g|gif|svg|webp|heic|tiff?|bmp|docx?|xlsx?|pptx?|csv|tsv|txt|rtf|md|json|xml|zip|mp[34]|m4a|mov|avi|wav|ogg|webm|step|stl|dwg|ics|eml|html?)\b|(?<!\w)\.\w{2,5}\b|\b\w+/[\w.+-]+\b", re.I)


def is_answer(text: str, kind: str) -> bool:
    """True when the text decides something. "Soon", "TBD" and "as needed" do not."""
    text = text.strip().strip(".").strip()
    if not text or text.endswith("?") or has_mark(text) or PLACEHOLDER.search(text) or _UNDECIDED.search(text):
        return False
    content = [word for word in re.findall(r"[a-z0-9][\w'-]*", text.lower()) if word not in _EMPTY and not re.fullmatch(QUALITY, word) and not re.fullmatch(rf"(?:{QUALITY})(?:er|est|r|st)", word)]
    if not content:
        return bool(re.fullmatch(r"nothing|none", text, re.I)) and kind == "amount"
    if not MEASURED.search(text) and any(pattern.search(text) for pattern in (VAGUE_MANNER, VAGUE_PREDICATE, VAGUE_BEFORE_NOUN)):
        return False
    size = len(text.split())
    if kind == "time":
        return bool(_DURATION.search(text) or _EVENT.search(text) or re.search(r"\b(?:never|no expiry|(?:does not|doesn't) expire|(?:first|one|single) use)\b", text, re.I))
    if kind == "amount":
        return bool(re.search(rf"\b(?:{_NUMBER}|all|any|every|unlimited|no limit)\b", text, re.I))
    if kind == "list":
        return bool(_FILE_TYPE.search(text))
    if kind == "choice":
        return bool(re.match(r"(?:yes|no)\b", text, re.I)) or size >= 3
    if kind == "rule":
        return size >= 2 and not re.match(r"(?:yes|no)\b", text, re.I)
    if kind == "measure":
        return not re.search(r"\benough\b", text, re.I) and (bool(re.search(rf"\b{_NUMBER}\b", text, re.I)) or size >= 4)
    if kind == "text":
        return size >= 2
    return not re.fullmatch(r"yes|no", text, re.I)  # who, thing


# Rewrite


# The last line of a rewrite that had no room for every question.
UNLISTED = re.compile(r"\n*^\d+ more open questions? (?:is|are) listed in the issues\.[ \t]*$", re.M)


def with_questions(text: str, asks: list[Ask], asked: set[str], limit: int) -> str:
    """Add a line for every question that is not in the text yet, while it still fits, and count the rest."""
    lines = text.split("\n")
    heading = next((index for index, line in enumerate(lines) if re.match(rf"^#{{1,6}}\s+{SECTION}\s*#*\s*$", line, re.I)), None)
    new: list[str] = []
    missing: dict[str, Ask] = {}
    for ask in asks:
        if same_label(ask.label) not in asked:
            missing.setdefault(same_label(ask.label), ask)
    size = len(text) + (0 if heading is not None else len(SECTION) + 5)
    for ask in missing.values():
        size += len(ask.line) + 1
        if size > limit:
            break  # the issue is still reported; only its line is left out
        new.append(ask.line)
    left_out = len(missing) - len(new)
    note = ["", f"{left_out} more open question{' is' if left_out == 1 else 's are'} listed in the issues."] if left_out else []
    if not new:
        return "\n".join([text, *note])
    if heading is None:
        return "\n".join([text, "", f"## {SECTION}", *new, *note])
    end = next((index for index in range(heading + 1, len(lines)) if re.match(r"^#{1,6}\s", lines[index])), len(lines))
    while end > heading + 1 and not lines[end - 1].strip():
        end -= 1
    return "\n".join([*lines[:end], *new, *lines[end:], *note])
