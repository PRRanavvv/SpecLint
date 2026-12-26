"""The page has to work from Vercel's static hosting and from FastAPI, with the same files."""

import json
from pathlib import Path
import re

from fastapi.testclient import TestClient

from backend.app.main import STATIC_PATH, app

ROOT = Path(__file__).parents[1]
VERCEL = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8")) if (ROOT / "vercel.json").exists() else {}
PAGE = (STATIC_PATH / "index.html").read_text(encoding="utf-8")


def assets():
    """Every address of its own that the page or its styles ask for."""
    styles = (STATIC_PATH / "styles.css").read_text(encoding="utf-8")
    return sorted({path.split("?")[0] for path in re.findall(r'(?:src|href)="(/[^"]*)"', PAGE) + re.findall(r'url\("(/[^"]+)"\)', styles)})


def test_vercel_serves_the_page_at_the_root_and_every_asset_it_asks_for():
    published = ROOT / VERCEL["outputDirectory"]
    assert VERCEL["rewrites"] == [{"source": "/", "destination": "/static/index.html"}]
    assert (published / "static" / "index.html").exists()
    for path in assets():
        assert (published / path.lstrip("/")).is_file(), path


def test_vercel_publishes_only_the_page_and_builds_nothing():
    assert (VERCEL["framework"], VERCEL["buildCommand"], VERCEL["installCommand"]) == (None, "", "")
    assert [item.name for item in (ROOT / VERCEL["outputDirectory"]).iterdir()] == ["static"]


def test_fastapi_serves_the_same_page_and_assets():
    with TestClient(app) as client:
        assert client.get("/").text == PAGE
        for path in assets():
            assert client.get(path).status_code == 200, path


def test_a_page_served_by_the_api_always_talks_to_that_api(monkeypatch, tmp_path):
    """config.js names the public API for Vercel. A local copy must not send specs there."""
    with TestClient(app) as client:
        answer = client.get("/static/config.js")
    assert json.loads(re.search(r"\{.*\}", answer.text, re.S).group(0)) == {"apiBaseUrl": ""}
    assert "javascript" in answer.headers["content-type"] and answer.headers["cache-control"] == "no-cache"


def test_netlify_is_gone():
    left = [path for path in ("_redirects", "netlify.toml", "frontend/_redirects", "frontend/api-not-deployed.json", "scripts/write-netlify-config.mjs") if (ROOT / path).exists()]
    assert left == []
