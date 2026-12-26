"""Write the sample report the page opens with, using the real analyzer.

Run `python -m scripts.build_sample` after changing a rule, a model or the examples, and commit the result.
tests/test_waking.py fails when the file is out of date.
"""

import json
from pathlib import Path

from backend.app.analyzer import analyze_spec
from backend.app.examples import EXAMPLES

SAMPLE_PATH = Path(__file__).resolve().parents[1] / "frontend" / "static" / "sample.js"


def build() -> str:
    report = analyze_spec(title=EXAMPLES[0].title, spec_text=EXAMPLES[0].spec_text)
    sample = {"report": report.model_dump(mode="json"), "examples": [example.model_dump(mode="json") for example in EXAMPLES]}
    return f"// Written by scripts/build_sample.py. Do not edit.\nwindow.SPECLINT_SAMPLE = {json.dumps(sample, ensure_ascii=True, indent=1)};\n"


if __name__ == "__main__":
    SAMPLE_PATH.write_text(build(), encoding="utf-8", newline="\n")
    print(f"Wrote {SAMPLE_PATH.name}")
