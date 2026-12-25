"""Split a pasted spec into statements: one requirement each, whatever the layout.

Prose, bullets, numbered lists, headings, one-per-line notes and Given/When/Then all end up
as the same list, so the rules never need to know how the text was laid out.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re

from .decisions import SECTION, UNLISTED, drop_marks, has_mark, is_answer, kind_of, lift, put_back, read_line

BULLET = re.compile(r"^(?P<indent>\s*)(?:[-*+•‣◦▪·–—]|\(?(?:\d{1,3}(?:\.\d{1,3})*|[a-zA-Z]|[ivx]{1,4})[.)])\s+(?:\[[ xX]\]\s*)?(?P<body>\S.*)$")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(?P<body>.+?)\s*#*$")
BOLD_LINE = re.compile(r"^\s*(\*\*|__)(?P<body>[^*_]+)\1:?\s*$")
GHERKIN_BLOCK = re.compile(r"^\s*(?:Feature|Scenario(?: Outline)?|Background|Example|Rule):\s*(?P<body>.*)$", re.I)
GHERKIN_STEP = re.compile(r"^\s*(?P<word>Given|When|Then|And|But)\b\s+(?P<body>\S.*)$", re.I)
INLINE_GHERKIN = re.compile(r"^Given\s+(?P<given>.+?),?\s+when\s+(?P<when>.+?),?\s+then\s+(?P<then>.+)$", re.I)
LABEL = re.compile(r"^([A-Z][\w /-]{1,30}):\s+(?=\S)")
GENERATED = re.compile(r"^Primary (?:actor|object): [^.]+\.$")  # the two lines a rewrite puts on top
GENERIC_SECTION = re.compile(r"^(?:(?:functional|business|user|general) )?(?:requirements?|rules?|features?|details?|scope|notes?|criteria|acceptance criteria|decisions|summary|overview)$", re.I)
TABLE_RULE = re.compile(r"^\s*\|?[\s:|-]+\|[\s:|-]*$")

OUT_OF_SCOPE = re.compile(r"^(?:explicitly )?(?:out[- ]of[- ]scope|not in scope|non[- ]?goals?|not included|won't do|excluded|future (?:work|ideas|versions?)|later)\b", re.I)
CONTEXT = re.compile(r"^(?:background|motivation|context|problem(?: statement)?|rationale|why)\b", re.I)

ABBREVIATION = re.compile(r"\b(?:e\.g|i\.e|etc|vs|approx|no|dr|mr|mrs|ms|st|a\.m|p\.m|fig|max|min)\.$", re.I)
MODAL_START = re.compile(r"^(?:can|cannot|can't|must|mustn't|shall|should|may|will|won't|have to|has to|need to|needs to|(?:is|are) (?:not )?(?:able|allowed|permitted|required) to)\b", re.I)
FINITE = re.compile(r"\b(?:can|cannot|can't|must|shall|should|may|will|won't|is|are|was|were|has|have|does|do)\b", re.I)
OPEN_ENDED = re.compile(
    r"\b(?:can|cannot|can't|must|must not|mustn't|shall|shall not|should|should not|may|may not|will|will not|won't|"
    r"to|not|never|only|be|able to|allowed to|has|have|contains?|includes?|shows?|lists?|validates?|supports?|records?|stores?|sends?|displays?)$",
    re.I,
)
FILLER_LEAD_IN = re.compile(r"\s*\b(?:do|perform|take|carry out)?\s*(?:all of |any of |one of )?(?:the |these |any of the )?(?:following|these)(?: (?:things|actions|tasks|operations|steps))?$", re.I)
WRAPS_ON = re.compile(r"(?:,|\b(?:a|an|the|of|to|and|or|in|on|at|for|with|by|from|as|is|are|be|must|can|should|will|that|which|their|its|his|her|your|our|not|no|than|per|into))$", re.I)


@dataclass
class Statement:
    text: str  # complete enough to parse alone, including any inherited lead-in
    quote: str  # what the author wrote on this line, used as evidence
    kind: str = "text"  # text, given, when, then or decision
    section: str = ""
    in_scope: bool = True
    background: bool = False  # explains the problem and does not state a requirement
    scenario: int | None = None
    index: int = field(default=-1, compare=False)
    questions: tuple[str, ...] = ()  # "[Decide: ...]" placeholders on this line
    label: str = ""  # for a line in the Decisions section, what it decides

    @property
    def stated(self) -> str:
        """The original wording without its open questions."""
        return drop_marks(lift(self.quote)[0])

    @property
    def settled(self) -> bool:
        return self.kind == "decision" and not self.questions and is_answer(self.text, kind_of(self.label))


@dataclass
class _Line:
    kind: str  # heading, bullet, step, row, plain or blank
    body: str
    indent: int = 0
    word: str = ""


def split_statements(spec_text: str) -> list[Statement]:
    marked, questions = lift(UNLISTED.sub("", spec_text))
    statements = _split(marked)
    seen = "".join(statement.quote for statement in statements)
    # A question in a heading, a label or a table header belongs to no requirement, but it is still open.
    statements.extend(Statement("", mark, section="") for mark in re.findall("[\ue000-\uf8ff]", marked) if mark not in seen)
    for index, statement in enumerate(statements):
        statement.index = index
        if questions:
            statement.questions = tuple(put_back(mark, questions) for mark in statement.quote if has_mark(mark))
            statement.text, statement.quote = drop_marks(statement.text), put_back(statement.quote, questions)
            statement.section, statement.label = drop_marks(statement.section), put_back(statement.label, questions)
    return statements


def _split(spec_text: str) -> list[Statement]:
    statements: list[Statement] = []
    section = ""
    in_scope, background = True, False
    scenario = 0
    last_step = ""
    lead_ins: list[tuple[int, str]] = []

    lines = _join_wrapped(_classify(spec_text))
    for position, line in enumerate(lines):
        following = next((item for item in lines[position + 1 :] if item.kind != "blank"), None)
        if line.kind == "blank":
            continue
        if line.kind == "heading":
            section = _clean(line.body).rstrip(":").strip()
            in_scope = not OUT_OF_SCOPE.match(section)
            background = bool(CONTEXT.match(section))
            lead_ins = []
            scenario, last_step = scenario + 1, ""
            continue
        body = _clean(line.body)
        if line.kind == "step":
            word = line.word.lower()
            if word == "given" and last_step == "then":
                scenario += 1
            last_step = word if word in {"given", "when", "then"} else last_step or "given"
            statements.append(Statement(body, body, last_step, section, in_scope, background, scenario))
            continue

        if section.lower() == SECTION.lower() and (decision := read_line(body)):
            statements.append(Statement(decision[1], body, "decision", section, label=decision[0]))
            continue
        if line.kind == "row":
            statements.append(Statement(f"{line.word} {body}", body, "text", section, in_scope, background))
            continue
        if line.kind == "bullet":
            lead_ins = [item for item in lead_ins if item[0] < line.indent]
        else:
            lead_ins = []
        has_children = bool(following and following.kind == "bullet" and (line.kind == "plain" or following.indent > line.indent))
        inherited = lead_ins[-1][1] if lead_ins else ""
        above = lines[position - 1] if position else None
        in_a_list = line.kind == "plain" and above and above.kind == "plain" and len(body.split()) >= 4 and not body.endswith(":")
        if has_children and not in_a_list and (lead_in := _lead_in(body)) is not None:
            if not lead_in and OUT_OF_SCOPE.match(body):
                in_scope = False
            depth = -1 if line.kind == "plain" else line.indent
            lead_ins.append((depth, _attach(inherited, lead_in) if lead_in else inherited))
            if not lead_in:
                section = body.rstrip(":").strip()
            continue
        if line.kind == "plain" and body.endswith(":") and not FINITE.search(body):
            section = body.rstrip(":").strip()
            in_scope = not OUT_OF_SCOPE.match(section)
            background = bool(CONTEXT.match(section))
            continue

        label = LABEL.match(body)
        scoped = in_scope and not (label and OUT_OF_SCOPE.match(label.group(1)))
        for sentence in _sentences(body):
            quote = sentence
            if (label := LABEL.match(sentence)) and _reads_alone(sentence[label.end() :]):
                sentence = sentence[label.end() :]
            if inline := INLINE_GHERKIN.match(sentence):
                scenario += 1
                for kind in ("given", "when", "then"):
                    part = inline.group(kind).strip(" ,")
                    statements.append(Statement(part, part, kind, section, scoped, background, scenario))
                continue
            text = _attach(inherited, sentence) if inherited else _attach_role(section, sentence, line.kind)
            statements.append(Statement(text, quote, "text", section, scoped, background))
    return statements


def _classify(spec_text: str) -> list[_Line]:
    raw_lines = spec_text.replace("\r\n", "\n").replace("\r", "\n").expandtabs(4).split("\n")
    steps = [match.group("word").lower() for raw in raw_lines if (match := GHERKIN_STEP.match(_unbullet(raw)))]
    is_gherkin = "then" in steps and ("when" in steps or "given" in steps)
    lines: list[_Line] = []
    columns: list[str] = []
    for position, raw in enumerate(raw_lines):
        if not raw.strip() or GENERATED.match(raw.strip()) or raw.strip().startswith("```") or TABLE_RULE.match(raw) or re.fullmatch(r"\s*([-*_=]\s?){3,}", raw):
            lines.append(_Line("blank", ""))
        elif match := HEADING.match(raw) or GHERKIN_BLOCK.match(raw):
            lines.append(_Line("heading", match.group("body")))
        elif (match := BOLD_LINE.match(raw)) and not FINITE.search(match.group("body")):
            lines.append(_Line("heading", match.group("body")))
        elif is_gherkin and (match := GHERKIN_STEP.match(_unbullet(raw))):
            lines.append(_Line("step", match.group("body"), word=match.group("word")))
        elif match := BULLET.match(raw):
            lines.append(_Line("bullet", match.group("body"), len(match.group("indent"))))
        elif raw.strip().startswith("|"):
            cells = [cell.strip() for cell in raw.strip().strip("|").split("|")]
            if position + 1 < len(raw_lines) and TABLE_RULE.match(raw_lines[position + 1]):
                columns = cells
            elif any(MODAL_START.match(column) for column in columns[1:]):  # "| Role | Can | Cannot |"
                rules = [(column, cell) for column, cell in zip(columns[1:], cells[1:]) if MODAL_START.match(column) and re.search(r"\w{2}", cell)]
                lines.extend(_Line("row", cell, word=f"{cells[0]} {column.lower()}") for column, cell in rules)
            else:
                lines.append(_Line("bullet", " ".join(cells)))
        else:
            lines.append(_Line("plain", raw.strip(), len(raw) - len(raw.lstrip())))
    return lines


def _unbullet(raw: str) -> str:
    match = BULLET.match(raw)
    return match.group("body") if match else raw


def _join_wrapped(lines: list[_Line]) -> list[_Line]:
    """Rejoin a sentence that was wrapped over several lines, but keep one-per-line notes apart."""
    joined: list[_Line] = []
    for line in lines:
        previous = joined[-1] if joined else None
        if line.kind == "plain" and previous and previous.kind in {"plain", "bullet", "step"}:
            unfinished = not re.search(r"[.!?:]$", previous.body) and (line.body[0].islower() or WRAPS_ON.search(previous.body))
            same_paragraph = previous.kind == "plain" and re.search(r"[.!?]$", previous.body)
            hanging = previous.kind == "bullet" and line.indent > previous.indent
            if unfinished or same_paragraph or hanging:
                previous.body = f"{previous.body} {line.body}"
                continue
        joined.append(_Line(line.kind, line.body, line.indent, line.word))
    return joined


def _lead_in(body: str) -> str | None:
    """Return the text that nested items inherit, "" for a plain label, or None if it is a full sentence."""
    has_colon = body.endswith(":")
    text = body.rstrip(": ").strip()
    trimmed = FILLER_LEAD_IN.sub("", text).strip()
    if trimmed and trimmed != text:
        text = trimmed
        if FINITE.search(text):
            return text
    if OPEN_ENDED.search(text):
        return text
    if not has_colon:
        return None if FINITE.search(text) or re.search(r"[.!?]$", body) else ""
    return text if FINITE.search(text) and len(text.split()) <= 8 else ""


def _attach(lead_in: str, item: str) -> str:
    if not lead_in or _reads_alone(item):
        return item
    head = item.split(maxsplit=1)[0]
    if head[0].isupper() and not (len(head) > 1 and head[1:] != head[1:].lower()):
        item = item[0].lower() + item[1:]
    return f"{lead_in} {item}"


def _attach_role(section: str, sentence: str, kind: str) -> str:
    """Under a heading such as "Admins", the bullet "can invite members" is about admins."""
    if kind == "bullet" and section and len(section.split()) <= 3 and not GENERIC_SECTION.match(section) and MODAL_START.match(sentence):
        return f"{section} {sentence[0].lower()}{sentence[1:]}"
    return sentence


def _reads_alone(text: str) -> bool:
    """True when the text has its own subject: words before the first finite verb."""
    match = FINITE.search(text)
    if not match or match.start() == 0:
        return False
    before = text[: match.start()]
    return not re.search(r"\b(?:that|who|which|if|when|unless|until|while|after|before|where)\b", before, re.I)


def _sentences(text: str) -> list[str]:
    pieces: list[str] = []
    ends = [match.end() for match in re.finditer(r"[.!?][\"')\]]*\s+(?=[\"'(\[]?[A-Z0-9\ue000-\uf8ff])", text)]
    for piece in (text[start:end].strip() for start, end in zip([0, *ends], [*ends, len(text)])):
        if pieces and ABBREVIATION.search(pieces[-1]):
            pieces[-1] = f"{pieces[-1]} {piece}"
        else:
            pieces.append(piece)
    return [piece for piece in pieces if re.search(r"\w", piece) or has_mark(piece)]


def _clean(text: str) -> str:
    text = re.sub(r"!?\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"(\*\*|__|`)", "", text)
    text = re.sub(r"(?<!\w)[*_](\S[^*_]*\S|\S)[*_](?!\w)", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def one_per_line(spec_text: str) -> str | None:
    """Turn plain prose into bullets, word for word. None when the text has a layout of its own to keep."""
    raw_lines = spec_text.split("\n")
    marked, questions = lift("\n".join(raw_lines))
    lines = _join_wrapped(_classify(marked))
    plain = [line for line in lines if line.kind != "blank"]
    if any(line.kind != "plain" or line.body.endswith(":") for line in plain) or any(GENERATED.match(raw.strip()) for raw in raw_lines):
        return None
    if any((label := LABEL.match(line.body)) and OUT_OF_SCOPE.match(label.group(1)) for line in plain):
        return None
    bullets = "\n".join(f"- {sentence}" for line in plain for sentence in _sentences(re.sub(r"\s+", " ", line.body)))
    return put_back(bullets, questions)


def reads_as_rule(statement: Statement) -> bool:
    """"The agent sees an error" can stand alone; "30 minutes" and "yes, they must" cannot."""
    return kind_of(statement.label) not in {"rule", "thing"} and not re.match(r"(?:yes|no|it|they|he|she|this|that)\b", statement.text, re.I) and _reads_alone(statement.text)
