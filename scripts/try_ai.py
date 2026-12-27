"""Show what the live questions are, after a key is added on the server. The key itself isn't needed here.

python -m scripts.try_ai --api https://your-service.onrender.com
python -m scripts.try_ai --api http://127.0.0.1:8000 --app "Team chat app" --idea "pin a message"
"""

import argparse
import json
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

# Four ideas whose hard part is easy to miss, so they show quickly whether the model is good enough.
IDEAS = [
    ("Team chat app", "let someone unsend a message for everyone, even if they already saw it"),
    ("Group expense splitter", "auto-split recurring bills like rent and utilities when someone moves out mid-month"),
    ("Shared grocery list", "let us check off items and change quantities with no signal in the store, then sync up automatically"),
    ("", "let users pause their subscription for a bit instead of cancelling"),
]


def fetch(address: str, body: dict | None = None) -> tuple[int, str]:
    request = Request(address, json.dumps(body).encode() if body else None, {"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=90) as answer:  # a sleeping server needs a while
            return answer.status, answer.read().decode()
    except HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")


def main(arguments: list[str]) -> int:
    options = argparse.ArgumentParser(description="Show what the live questions are.")
    options.add_argument("--api", required=True, help="where the API is, for example https://your-service.onrender.com")
    options.add_argument("--idea", help="your own idea, instead of the four that come with this script")
    options.add_argument("--app", default="", help="the kind of app the idea is for")
    chosen = options.parse_args(arguments)
    api = chosen.api.rstrip("/")
    try:
        service = json.loads(fetch(f"{api}/api/health")[1]).get("ai")
        if not service:
            print("Live questions are off. Either no key is set, or the server hasn't restarted since you added it.")
            return 1
        print(f"Live questions are on, written by: {service}")
        for app, idea in [(chosen.app, chosen.idea)] if chosen.idea else IDEAS:
            print(f"\n{idea}{f' ({app})' if app else ''}")
            status, text = fetch(f"{api}/api/questions", {"idea": idea, "app": app})
            if status != 200:
                print(f"  No answer ({status}). The server's log says why.")
                return 1
            for line in map(json.loads, text.splitlines()):
                if kind := line.get("kind"):
                    print(f"  Asks first: {kind['ask']} {' / '.join(kind['picks'])}")
                if "ask" in line:
                    print(f"  - {line['ask']}\n      {' / '.join(choice['label'] for choice in line['choices'])}")
                if "not" in line:
                    print(f"  {line['not']}")
                if line.get("done") is False:
                    print("  It stopped early.")
    except (OSError, ValueError, AttributeError) as error:
        print(f"This address doesn't answer like SpecLint: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # an older Windows console can't show ₹ otherwise
    sys.exit(main(sys.argv[1:]))
