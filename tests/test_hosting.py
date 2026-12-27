"""The page has to work from Vercel's static hosting and from FastAPI, with the same files."""

import json
from pathlib import Path
import re

from fastapi.testclient import TestClient
import pytest

from backend.app.main import STATIC_PATH, app
from scripts.set_addresses import set_addresses

ROOT = Path(__file__).parents[1]
VERCEL = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8")) if (ROOT / "vercel.json").exists() else {}
PAGE = (STATIC_PATH / "index.html").read_text(encoding="utf-8")
LANDING = (STATIC_PATH / "landing.html").read_text(encoding="utf-8")
IDEA = (STATIC_PATH / "idea.html").read_text(encoding="utf-8")


def assets():
    """Every file of its own that the pages or their styles ask for."""
    styles = "".join((STATIC_PATH / name).read_text(encoding="utf-8") for name in ("styles.css", "landing.css", "idea.css", "site.css"))
    return sorted({path.split("?")[0] for path in re.findall(r'(?:src|href)="(/static/[^"]*)"', PAGE + LANDING + IDEA) + re.findall(r'url\("(/[^"]+)"\)', styles)})


def test_vercel_serves_the_landing_page_the_tool_and_every_asset_they_ask_for():
    published = ROOT / VERCEL["outputDirectory"]
    assert VERCEL["rewrites"] == [{"source": "/", "destination": "/static/landing.html"}, {"source": "/idea", "destination": "/static/idea.html"}, {"source": "/app", "destination": "/static/index.html"}]
    for rewrite in VERCEL["rewrites"]:
        assert (published / rewrite["destination"].lstrip("/")).is_file()
    for path in assets():
        assert (published / path.lstrip("/")).is_file(), path


def test_vercel_publishes_only_the_page_and_builds_nothing():
    assert (VERCEL["framework"], VERCEL["buildCommand"], VERCEL["installCommand"]) == (None, "", "")
    assert [item.name for item in (ROOT / VERCEL["outputDirectory"]).iterdir()] == ["static"]


def test_fastapi_serves_the_same_pages_and_assets():
    with TestClient(app) as client:
        assert (client.get("/").text, client.get("/idea").text, client.get("/app").text) == (LANDING, IDEA, PAGE)
        for path in assets():
            assert client.get(path).status_code == 200, path


def test_a_returning_visitor_gets_the_new_files_after_a_change():
    """Without this, browsers kept old scripts for days and showed a new page with an old script."""
    with TestClient(app) as client:
        for path in ("/", "/idea", "/app", "/static/idea/page.js", "/static/site.css"):
            answer = client.get(path)
            assert answer.headers["cache-control"] == "no-cache", path  # keep it, but ask first
            assert client.get(path, headers={"If-None-Match": answer.headers["etag"]}).status_code == (304 if path.startswith("/static/") else 200)


def test_a_page_served_by_the_api_always_talks_to_that_api(monkeypatch, tmp_path):
    """config.js names the public API for Vercel. A local copy must not send specs there."""
    with TestClient(app) as client:
        answer = client.get("/static/config.js")
    assert json.loads(re.search(r"\{.*\}", answer.text, re.S).group(0)) == {"apiBaseUrl": ""}
    assert "javascript" in answer.headers["content-type"] and answer.headers["cache-control"] == "no-cache"


def test_netlify_is_gone():
    left = [path for path in ("_redirects", "netlify.toml", "frontend/_redirects", "frontend/api-not-deployed.json", "scripts/write-netlify-config.mjs") if (ROOT / path).exists()]
    assert left == []


# How links to the page look


def meta(page):
    return dict(re.findall(r'<meta (?:property|name)="([^"]+)" content="([^"]*)"', page))


@pytest.mark.parametrize("page", [LANDING, IDEA, PAGE], ids=["landing", "idea tool", "spec tool"])
def test_a_link_to_a_page_has_a_title_a_text_and_a_picture(page):
    found = meta(page)
    assert found["og:type"] == "website" and found["twitter:card"] == "summary_large_image"
    assert found["og:title"] == re.search("<title>(.*?)</title>", page).group(1) and found["og:description"] == found["description"]
    assert found["og:image:alt"] == meta(LANDING)["og:image:alt"]  # they all show the same picture
    picture = (STATIC_PATH / "share.png").read_bytes()
    size = [int.from_bytes(picture[at : at + 4], "big") for at in (16, 20)]
    assert picture[:4] == b"\x89PNG" and size == [1200, 630] == [int(found["og:image:width"]), int(found["og:image:height"])]


def copy_of_the_site(folder):
    for name in ("landing.html", "idea.html", "index.html", "config.js"):
        (folder / name).write_bytes((STATIC_PATH / name).read_bytes())
    (folder / "README.md").write_bytes((ROOT / "README.md").read_bytes())
    return folder


def test_both_addresses_are_set_with_one_command_and_can_be_changed(tmp_path):
    site = copy_of_the_site(tmp_path)
    for name in ("first", "second"):
        set_addresses(f"https://{name}.example/", f"https://{name}-api.example/", site, site / "README.md")
        landing, idea, tool, config = ((site / file).read_text(encoding="utf-8") for file in ("landing.html", "idea.html", "index.html", "config.js"))
        assert [meta(page)["og:url"] for page in (landing, idea, tool)] == [f"https://{name}.example/", f"https://{name}.example/idea", f"https://{name}.example/app"]
        for page in (landing, idea, tool):
            assert meta(page)["og:image"] == f"https://{name}.example/static/share.png"
        assert f"\nDemo: https://{name}.example\n" in (site / "README.md").read_text(encoding="utf-8")
        assert json.loads(re.search(r"\{.*\}", config, re.S).group(0)) == {"apiBaseUrl": f"https://{name}-api.example"}
    assert "first.example" not in landing + idea + tool and "first-api" not in config


@pytest.mark.parametrize("address", ["speclint.example", "http://speclint.example", "https://speclint.example/app", "https://a.example\"><script>", ""])
def test_an_address_that_would_not_work_is_refused(tmp_path, address):
    site = copy_of_the_site(tmp_path)
    before = [path.read_bytes() for path in sorted(site.iterdir())]
    with pytest.raises(ValueError):
        set_addresses(address, "https://api.example", site, site / "README.md")
    assert [path.read_bytes() for path in sorted(site.iterdir())] == before


def test_the_pages_and_their_picture_name_the_same_site():
    landing, idea, tool = meta(LANDING), meta(IDEA), meta(PAGE)
    assert (idea["og:url"], tool["og:url"]) == (f"{landing['og:url']}idea", f"{landing['og:url']}app")
    assert landing["og:image"] == idea["og:image"] == tool["og:image"] == f"{landing['og:url']}static/share.png"
