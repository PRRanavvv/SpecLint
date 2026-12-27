"""The script that shows what the live site asks, once a key is in place."""

import pytest

from backend.app import main
from scripts import try_ai
from tests.ai_service import GOOD, KEY, service


@pytest.fixture
def site(monkeypatch):
    """The real API, asked without a network."""
    from fastapi.testclient import TestClient

    client = TestClient(main.app)

    def fetch(address, body=None):
        assert address.startswith("https://site.example/api/")
        path = address.removeprefix("https://site.example")
        answer = client.get(path) if body is None else client.post(path, json=body)
        return answer.status_code, answer.text

    monkeypatch.setattr(try_ai, "fetch", fetch)
    return client


def test_it_says_that_no_key_is_set(site, capsys):
    assert try_ai.main(["--api", "https://site.example/"]) == 1
    assert "off" in capsys.readouterr().out


def test_it_prints_the_questions_for_every_idea(site, capsys, monkeypatch):
    with service() as server:
        for name, value in {"AI_API_KEY": KEY, "AI_BASE_URL": server.url, "AI_MODEL": "a-model"}.items():
            monkeypatch.setenv(name, value)
        assert try_ai.main(["--api", "https://site.example"]) == 0
        assert len(server.seen) == len(try_ai.IDEAS)
        out = capsys.readouterr().out
        assert "Live questions are on." in out
        assert out.count(GOOD[1]["ask"]) == len(try_ai.IDEAS) and KEY not in out
        assert try_ai.main(["--api", "https://site.example", "--app", "Chat", "--idea", "pin a message"]) == 0
        assert "pin a message" in capsys.readouterr().out


def test_it_says_so_when_the_service_does_not_answer(site, capsys, monkeypatch):
    with service(status=401) as server:
        for name, value in {"AI_API_KEY": KEY, "AI_BASE_URL": server.url, "AI_MODEL": "a-model"}.items():
            monkeypatch.setenv(name, value)
        assert try_ai.main(["--api", "https://site.example", "--idea", "pin a message"]) == 1
    assert "log" in capsys.readouterr().out
