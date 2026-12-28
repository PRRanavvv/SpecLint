"""One checking process: a spec per line in, a report per line out. checking.py starts it, and it ends when its input closes."""

from __future__ import annotations

import json
from pathlib import Path
import signal
import sys
import traceback

from .analyzer import SpecInputError, analyze_spec
from .models import SpecAnalysisRequest


def answer(line: bytes) -> list[str]:
    try:
        return ["report", analyze_spec(**dict(SpecAnalysisRequest.model_validate_json(line))).model_dump_json()]
    except SpecInputError as error:
        return ["unreadable", str(error)]
    except Exception as error:  # say where, but not the message, which can quote the spec
        place = traceback.extract_tb(error.__traceback__)[-1]
        return ["broken", f"{type(error).__name__} at {Path(place.filename).name}:{place.lineno}"]


def serve() -> None:
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # Ctrl+C is for the server, which then closes the input
    say(["ready", ""])
    for line in sys.stdin.buffer:
        say(answer(line))


def say(words: list[str]) -> None:
    sys.stdout.buffer.write(json.dumps(words).encode() + b"\n")
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    serve()
