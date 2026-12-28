"""One visitor's slow specs must never keep anyone else waiting."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

from fastapi.testclient import TestClient
import pytest

from backend.app import main
from backend.app.analyzer import analyze_spec
from backend.app.checking import Busy, Checks, TooSlow, Unreadable
from backend.app.models import SpecAnalysisRequest
from tests.corpus.evaluate import load_specs, spec_text

ROOT = Path(__file__).resolve().parents[1]
ORDINARY = {"title": "Group chat", "spec_text": "Students can create a group chat for their project. Anyone in the group can add or remove people. Messages should load fast."}
# Repeated to 12,000 characters, each of these takes from 14 seconds to over 16. Found by trying every pattern in the analyzer on text made from itself.
SLOW = ["Students can post a message " + part * 4000 for part in ("if ", "or ", "for, ", "la, ", "s, ", "if\n", "someone else, ")] + ["Given a, when aa, " * 700]
WORST = [text[:12000] for text in SLOW]


@contextmanager
def a_server():
    """The real server, as Render runs it: visitors are told apart by the address Cloudflare saw."""
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--port", str(port), "--log-level", "error"], cwd=ROOT, env={**os.environ, "RENDER": "true"},
    )
    try:
        yield port
    finally:
        process.kill()
        process.wait()


def ask(port, path, visitor, body=None, patience=30.0):
    """The status and how long it took. A status of 0 means that no answer came in time."""
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=patience)
    start = time.monotonic()
    try:
        connection.request("POST" if body else "GET", path, json.dumps(body) if body else None, {"Content-Type": "application/json", "CF-Connecting-IP": visitor})
        response = connection.getresponse()
        response.read()
        return response.status, time.monotonic() - start
    except OSError:
        return 0, time.monotonic() - start
    finally:
        connection.close()


def test_twenty_of_the_worst_specs_from_one_visitor_keep_nobody_else_waiting():
    with a_server() as port, ThreadPoolExecutor(20) as pool:
        for _ in range(100):
            if ask(port, "/api/health", "203.0.113.1", patience=1)[0] == 200:
                break
            time.sleep(0.1)
        assert ask(port, "/api/analyze", "203.0.113.1", ORDINARY)[0] == 200
        attack = [pool.submit(ask, port, "/api/analyze", "198.51.100.1", {"spec_text": WORST[i % len(WORST)]}, 8) for i in range(20)]
        time.sleep(1)  # all twenty have arrived
        for _ in range(3):
            for path, body in (("/api/health", None), ("/api/analyze", ORDINARY)):
                status, took = ask(port, path, "203.0.113.1", body, patience=3)
                assert (status, took < 2) == (200, True), f"{path} took {took:.1f} seconds"
        assert not any(one.done() for one in attack), "The twenty specs were not being checked, so this measured nothing."


@pytest.fixture
def make():
    made = []

    def checks(**settings):
        made.append(Checks(**settings))
        return made[-1]

    yield checks
    for each in made:
        each.close()


def spec(text, **more):
    return SpecAnalysisRequest(spec_text=text, **more)


def test_every_spec_gets_exactly_the_report_the_analyzer_gives(make):
    checks = make()

    async def ask_for_all(specs):
        return [await checks.check("someone", each) for each in specs]

    specs = [spec(text, title=each["title"][:140], strictness=strictness) for each in load_specs() if len(text := spec_text(each)) >= 20 for strictness in ("balanced", "ruthless")]
    expected, asked = [], []
    for each in specs:
        try:
            expected.append(analyze_spec(**dict(each)).model_dump_json())
        except ValueError:
            continue
        asked.append(each)
    assert len(asked) > 400
    assert [report.model_dump_json() for report in asyncio.run(ask_for_all(asked))] == expected


def test_a_spec_that_takes_too_long_is_stopped_and_the_next_one_works(make):
    checks = make(workers=1, seconds=0.5)

    async def two():
        with pytest.raises(TooSlow):
            await checks.check("someone", spec(WORST[0]))
        # It was replaced before the next visitor's turn, so that visitor doesn't wait for a new one to start.
        assert checks._workers[0].process.poll() is None
        return await checks.check("another", SpecAnalysisRequest(**ORDINARY))

    assert asyncio.run(two()).score == analyze_spec(**ORDINARY).score


def test_the_page_is_told_to_check_one_feature_at_a_time(make, monkeypatch):
    monkeypatch.setattr(main, "checks", make(seconds=0.3))
    answer = TestClient(main.app).post("/api/analyze", json={"spec_text": WORST[0]})
    assert (answer.status_code, answer.json()["detail"]) == (413, "This spec takes too long to check. Check one feature at a time.")


def test_a_visitor_uses_one_process_and_later_specs_wait_their_turn(make):
    checks = make(seconds=1, patience=0.5)

    async def three():
        slow = asyncio.create_task(checks.check("busy", spec(WORST[0])))
        await asyncio.sleep(0.1)
        with pytest.raises(Busy):
            await checks.check("busy", SpecAnalysisRequest(**ORDINARY))
        assert (await checks.check("another", SpecAnalysisRequest(**ORDINARY))).score == analyze_spec(**ORDINARY).score
        with pytest.raises(TooSlow):
            await slow
        await checks.check("busy", SpecAnalysisRequest(**ORDINARY))  # and then it is this visitor's turn again

    asyncio.run(checks.warm_up())
    asyncio.run(three())


def test_no_turn_in_time_says_when_to_try_again(monkeypatch):
    class Full:
        async def check(self, *_):
            raise Busy

    monkeypatch.setattr(main, "checks", Full())
    answer = TestClient(main.app).post("/api/analyze", json=ORDINARY)
    assert (answer.status_code, answer.json()["retry_after"], answer.headers["Retry-After"]) == (429, 10, "10")


def test_a_process_that_died_is_replaced(make):
    checks = make(workers=1)

    async def check():
        return await checks.check("someone", SpecAnalysisRequest(**ORDINARY))

    first = asyncio.run(check())
    checks._workers[0].process.kill()
    checks._workers[0].process.wait()
    assert asyncio.run(check()) == first


def test_text_that_is_not_a_requirement_is_refused_in_the_same_words(make):
    async def check():
        await make().check("someone", spec("qwrtp zxcvb qwrtp zxcvb"))

    with pytest.raises(Unreadable) as refused:
        asyncio.run(check())
    with pytest.raises(ValueError) as before:
        analyze_spec("T", "qwrtp zxcvb qwrtp zxcvb")
    assert str(refused.value) == str(before.value)


def test_a_failure_says_where_and_never_quotes_the_spec():
    from backend.app import worker

    kind, words = worker.answer(b'{"spec_text": "secret"}')
    assert kind == "broken" and "secret" not in words


def test_the_checking_process_never_gets_the_ai_key(make, monkeypatch):
    from backend.app import checking

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-0")
    seen = {}
    real = checking.subprocess.Popen
    monkeypatch.setattr(checking.subprocess, "Popen", lambda *args, **settings: seen.update(settings["env"]) or real(*args, **settings))
    asyncio.run(make(workers=1).warm_up())
    assert seen and "OPENAI_API_KEY" not in seen
