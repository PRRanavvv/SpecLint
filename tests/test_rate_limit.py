"""How many requests one visitor may make, and who counts as one visitor behind Render's proxy."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from backend.app import main
from backend.app.limits import Visits, visitor

SPEC = {"title": "T", "spec_text": "Tutors can delete any worksheet."}
SITE = "https://speclint.example"


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


def ask(peer="10.1.2.3", **headers):
    return {"type": "http", "path": "/api/analyze", "method": "POST", "client": (peer, 5000), "headers": [(name.replace("_", "-").encode(), value.encode()) for name, value in headers.items()]}


# Who is asking


def test_on_render_the_visitor_is_the_address_cloudflare_saw():
    assert visitor(ask(cf_connecting_ip="203.0.113.7"), on_render=True) == "203.0.113.7"


@pytest.mark.parametrize("forged", [
    {"x_forwarded_for": "198.51.100.1"}, {"x_forwarded_for": "198.51.100.1, 203.0.113.7"}, {"x_real_ip": "198.51.100.1"}, {"true_client_ip": "198.51.100.1"},
    {"forwarded": "for=198.51.100.1"}, {"x_client_ip": "198.51.100.1"}, {"x_speclint_workspace": "a" * 64}, {"user_agent": "another"},
])
def test_no_header_a_visitor_can_set_changes_who_they_are(forged):
    assert visitor(ask(cf_connecting_ip="203.0.113.7", **forged), on_render=True) == "203.0.113.7"
    assert visitor(ask(peer="203.0.113.7", **forged), on_render=False) == "203.0.113.7"


def test_away_from_render_the_cloudflare_header_means_nothing():
    assert visitor(ask(peer="203.0.113.7", cf_connecting_ip="198.51.100.1"), on_render=False) == "203.0.113.7"


@pytest.mark.parametrize("headers", [{}, {"cf_connecting_ip": "not an address"}, {"cf_connecting_ip": ""}, {"x_forwarded_for": "198.51.100.1"}])
def test_on_render_everyone_without_a_known_address_shares_one_allowance(headers):
    assert visitor(ask(**headers), on_render=True) == visitor(ask(peer="198.51.100.77"), on_render=True)


def test_two_copies_of_the_header_are_not_trusted():
    scope = ask()
    scope["headers"] = [(b"cf-connecting-ip", b"198.51.100.1"), (b"cf-connecting-ip", b"203.0.113.7")]
    assert visitor(scope, on_render=True) == visitor(ask(), on_render=True)


def test_one_home_connection_is_one_visitor_in_ipv6():
    one, two, other = (visitor(ask(cf_connecting_ip=address), on_render=True) for address in ("2001:db8:1:2::1", "2001:db8:1:2:ffff::9", "2001:db8:1:3::1"))
    assert one == two != other
    assert visitor(ask(cf_connecting_ip="::ffff:203.0.113.7"), on_render=True) == "203.0.113.7"


# Counting


def test_a_visitor_can_ask_again_when_the_oldest_request_is_a_minute_old():
    clock = Clock()
    visits = Visits(clock=clock)
    assert [visits.wait_for("a", limit=2) for _ in range(3)] == [0, 0, 60]
    clock.now += 45
    assert visits.wait_for("a", limit=2) == 15 and visits.wait_for("b", limit=2) == 0
    clock.now += 15
    assert visits.wait_for("a", limit=2) == 0


def test_the_list_of_visitors_cannot_grow_without_end():
    clock = Clock()
    visits = Visits(clock=clock, most_visitors=100)
    for number in range(1000):
        visits.wait_for(str(number), limit=2)
    assert len(visits) <= 100
    clock.now += 61
    visits.wait_for("new", limit=2)
    assert len(visits) == 1


# The API


@pytest.fixture
def client(monkeypatch):
    with TestClient(main.app, headers={"Origin": SITE}) as client:
        yield client


def test_analyzing_stops_at_the_limit_with_a_clear_answer(client):
    answers = [client.post("/api/analyze", json=SPEC, headers={"X-Forwarded-For": f"198.51.100.{number}", "CF-Connecting-IP": f"198.51.100.{number}"}) for number in range(main.ANALYSES_A_MINUTE + 1)]
    assert {answer.status_code for answer in answers[:-1]} == {200}
    last = answers[-1]
    assert last.status_code == 429 and last.headers["retry-after"] == str(last.json()["retry_after"]) and 0 < last.json()["retry_after"] <= 60
    assert "Try again in" in last.json()["detail"]


def test_the_log_still_works_when_analyzing_is_used_up_and_has_a_limit_of_its_own(client):
    key = {main.WORKSPACE_HEADER: "a" * 64}
    for _ in range(main.ANALYSES_A_MINUTE + 1):
        client.post("/api/analyze", json=SPEC)
    codes = [client.get("/api/decisions", headers=key).status_code for _ in range(main.REQUESTS_A_MINUTE + 1)]
    assert set(codes[:-1]) == {200} and codes[-1] == 429


def test_the_page_and_the_health_check_are_never_limited(client):
    for _ in range(main.REQUESTS_A_MINUTE + 1):
        client.get("/api/examples")
    assert client.get("/api/examples").status_code == 429
    assert client.get("/api/health").status_code == client.get("/").status_code == client.get("/static/app.js").status_code == 200


def test_a_different_spelling_of_the_path_is_not_a_way_around(client):
    for _ in range(main.REQUESTS_A_MINUTE + 1):
        client.get("/api/examples")
    for path in ("/api/examples/", "/api//examples", "/api/examples?x=1", "/api/%65xamples"):
        assert client.get(path, follow_redirects=False).status_code != 200, path


def test_the_site_can_read_the_answer():
    """Without CORS headers the browser would report a refused request as a lost connection."""
    application = FastAPI()
    main.protect(application, [SITE], analyses=0)

    @application.post("/api/analyze")
    def analyze():
        return {}

    with TestClient(application) as client:
        answer = client.post("/api/analyze", headers={"Origin": SITE})
    assert answer.status_code == 429 and answer.headers["access-control-allow-origin"] == SITE
