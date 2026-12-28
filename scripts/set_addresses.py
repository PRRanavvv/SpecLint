"""Write the public addresses into the pages, once both services exist.

python -m scripts.set_addresses --site https://your-page.vercel.app --api https://your-service.onrender.com
"""

import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "frontend" / "static"


def _origin(address: str) -> str:
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+\.[A-Za-z]+/?", address):
        raise ValueError(f"This is not a site address such as https://example.com: {address!r}")
    return address.rstrip("/")


def set_addresses(site: str, api: str, folder: Path = STATIC, readme: Path = ROOT / "README.md", hosting: Path = ROOT / "vercel.json") -> None:
    site, api = _origin(site), _origin(api)
    pages = {}
    for file, address in (("landing.html", f"{site}/"), ("idea.html", f"{site}/idea"), ("index.html", f"{site}/app")):
        page = (folder / file).read_text(encoding="utf-8")
        for name, value in (("og:url", address), ("og:image", f"{site}/static/share.png")):
            page, found = re.subn(rf'(<meta property="{name}" content=")[^"]*', rf"\g<1>{value}", page)
            if found != 1:
                raise ValueError(f"{file} should have exactly one {name}")
        pages[file] = page
    config = (folder / "config.js").read_text(encoding="utf-8")
    config = re.sub(r"\{.*\}", lambda _: json.dumps({"apiBaseUrl": api}, indent=2), config, flags=re.S)
    about, found = re.subn(r"(?m)^Demo: .*$", f"Demo: {site}", readme.read_text(encoding="utf-8"))
    if found != 1:
        raise ValueError("README.md should have exactly one line that starts with Demo:")
    # Browsers only let the page talk to the addresses named here.
    rules, found = re.subn(r"connect-src 'self'[^;]*;", f"connect-src 'self' {api};", hosting.read_text(encoding="utf-8"))
    if found != 1:
        raise ValueError("vercel.json should have exactly one connect-src")
    readme.write_text(about, encoding="utf-8", newline="\n")
    for file, page in pages.items():
        (folder / file).write_text(page, encoding="utf-8", newline="\n")
    (folder / "config.js").write_text(config, encoding="utf-8", newline="\n")
    hosting.write_text(rules, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    options = argparse.ArgumentParser(description="Write the public addresses into the pages.")
    options.add_argument("--site", required=True, help="where the page is, for example https://your-page.vercel.app")
    options.add_argument("--api", required=True, help="where the API is, for example https://your-service.onrender.com")
    chosen = options.parse_args()
    set_addresses(chosen.site, chosen.api)
    print("Wrote landing.html, idea.html, index.html, config.js, README.md and vercel.json. Commit all six.")
