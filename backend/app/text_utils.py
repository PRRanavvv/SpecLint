from __future__ import annotations

import hashlib
import re


def stable_id(prefix: str, *parts: object) -> str:
    raw = "|".join(str(part) for part in parts)
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]
    return f"{prefix}_{digest}"


def compact_quote(text: str, limit: int = 180) -> str:
    text = re.sub(r"\s+", " ", text.strip())
    if len(text) <= limit:
        return text
    return f"{text[: limit - 1].rstrip()}..."


def issue_id(rule: str, evidence: str) -> str:
    """The first half says which rule found the issue, so a record can follow it when the sentence changes."""
    return stable_id("issue", rule)[:10] + stable_id("issue", rule, evidence)[10:]


def same_rule(one: str, two: str) -> bool:
    return one[:10] == two[:10]
