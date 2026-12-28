"""Two visitors who analyze the same built-in example must never see or change each other's records."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import secrets
import shutil
import sqlite3
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from backend.app import main, storage, models
from backend.app.main import app
from backend.app.models import ExampleSpec

EXAMPLE = ExampleSpec(
    title="Transfer workspace ownership",
    spec_text="Workspace admins can transfer ownership to another member. The current owner should confirm the transfer and the new owner gets notified. The transfer should be simple and safe.",
)
HEADER = "X-SpecLint-Workspace"
OLD_SCHEMA = Path(__file__).parent / "fixtures" / "schema-before-workspaces.sql"
EXPIRES = (date.today() + timedelta(days=30)).isoformat()


@pytest.fixture
def database(tmp_path, monkeypatch):
    path = tmp_path / "speclint.sqlite3"
    monkeypatch.setenv("SPECLINT_DB_PATH", str(path))
    return path


class Visitor:
    def __init__(self, key=None):
        self.key = key or secrets.token_hex(32)
        self.client = TestClient(app, headers={HEADER: self.key})

    def analyze(self, text=EXAMPLE.spec_text, title=EXAMPLE.title, **settings):
        response = self.client.post("/api/analyze", json={"title": title, "spec_text": text, **settings})
        assert response.status_code == 200
        return response.json()

    def save(self, kind, report, note, issue=None):
        issue = issue or report["issues"][0]
        fields = {"decision_note": note} if kind == "decisions" else {"reason": note, "expires_at": EXPIRES}
        response = self.client.post(f"/api/{kind}", json={
            "spec_version_id": report["spec_version_id"], "issue_id": issue["id"], "issue_type": issue["type"], "severity": issue["severity"],
            "issue_title": issue["title"], "evidence_snapshot": issue["evidence"], "owner": f"Owner of {note}", **fields,
        })
        assert response.status_code == 200
        return response.json()

    def list(self, kind, **params):
        response = self.client.get(f"/api/{kind}", params=params)
        assert response.status_code == 200
        return response.json()

    def patch(self, kind, record, action):
        return self.client.patch(f"/api/{kind}/{record['id']}/{action}", json={})

    def export(self, **params):
        return self.client.get("/api/decisions/export", params=params).text


@pytest.fixture
def pair(database):
    return Visitor(), Visitor()


def note_of(record):
    return record.get("decision_note") or record.get("reason")


def rows(path, sql, *params):
    with closing(sqlite3.connect(path)) as connection:
        return connection.execute(sql, params).fetchall()


both = pytest.mark.parametrize("kind", ["decisions", "suppressions"])


# Two visitors, the same example


@both
def test_a_list_only_holds_the_visitors_own_records(pair, kind):
    ana, ben = pair
    report, same = ana.analyze(), ben.analyze()
    assert report["spec_version_id"] == same["spec_version_id"]
    ana.save(kind, report, "Ana's call")
    assert ben.list(kind) == [] and ben.list(kind, spec_version_id=same["spec_version_id"]) == []
    assert [note_of(record) for record in ana.list(kind)] == ["Ana's call"]


@both
def test_deciding_the_same_issue_overwrites_nobody_else(pair, kind):
    ana, ben = pair
    first = ana.save(kind, ana.analyze(), "Ana's call")
    second = ben.save(kind, ben.analyze(), "Ben's call")
    assert first["id"] != second["id"]
    again = ana.save(kind, ana.analyze(), "Ana's second call")
    assert again["id"] == first["id"]
    assert [note_of(record) for record in ana.list(kind)] == ["Ana's second call"]
    assert ben.list(kind) == [second]


@both
@pytest.mark.parametrize("action", ["reopen", "reconfirm"])
def test_another_visitors_record_looks_like_one_that_does_not_exist(pair, kind, action):
    ana, ben = pair
    record = ana.save(kind, ana.analyze(), "Ana's call")
    ben.analyze()
    before = ana.list(kind)
    guessed = ben.patch(kind, record, action)
    missing = ben.patch(kind, {"id": record["id"][:-3] + "zzz"}, action)
    assert guessed.status_code == missing.status_code == 404
    assert guessed.json() == missing.json()
    assert ana.list(kind) == before


@both
def test_each_visitor_can_reopen_and_reconfirm_their_own(pair, kind):
    ana, _ = pair
    record = ana.save(kind, ana.analyze(), "Ana's call")
    assert ana.patch(kind, record, "reopen").json()["status"] == "reopened"
    assert ana.patch(kind, record, "reconfirm").json()["status"] == record["status"]


def test_an_export_only_holds_the_visitors_own_decisions(pair):
    ana, ben = pair
    report = ana.analyze()
    ana.save("decisions", report, "Ana's call")
    ben.analyze()
    for params in ({}, {"spec_version_id": report["spec_version_id"]}):
        assert "Ana's call" in ana.export(**params)
        assert "Ana" not in ben.export(**params) and "No product decisions recorded." in ben.export(**params)


@both
@pytest.mark.parametrize("edit", ["simple and safe!", "simple, quick and safe."])
def test_a_new_version_only_carries_the_visitors_own_records(pair, kind, edit):
    ana, ben = pair
    text = EXAMPLE.spec_text.replace("simple and safe.", edit)
    vague = "vague"
    for visitor, note in ((ana, "Ana's call"), (ben, None)):
        report = visitor.analyze()
        if note:
            visitor.save(kind, report, note, next(issue for issue in report["issues"] if issue["rule"] == vague))
    theirs = ben.analyze(text)
    assert ben.list(kind) == []
    mine = ana.analyze(text)
    assert mine["spec_version_id"] == theirs["spec_version_id"]
    [carried] = ana.list(kind, spec_version_id=mine["spec_version_id"])
    assert note_of(carried) == "Ana's call"
    assert carried["status"] == ("pending_review" if "quick" in edit else {"decisions": "decided", "suppressions": "active"}[kind])
    assert ben.list(kind) == []


@both
def test_a_reopened_record_stays_reopened(pair, kind):
    ana, _ = pair
    issue = lambda report: next(issue for issue in report["issues"] if issue["type"] == "unverifiable_claim")  # noqa: E731
    first = ana.analyze()
    ana.save(kind, first, "Ana's call", issue(first))
    second = ana.analyze(EXAMPLE.spec_text.replace("safe.", "safe!"))
    [carried] = ana.list(kind, spec_version_id=second["spec_version_id"])
    ana.patch(kind, carried, "reopen")
    assert ana.analyze(EXAMPLE.spec_text.replace("safe.", "safe!"))["spec_version_id"] == second["spec_version_id"]
    assert [record["status"] for record in ana.list(kind, spec_version_id=second["spec_version_id"])] == ["reopened"]
    third = ana.analyze(EXAMPLE.spec_text.replace("simple and safe.", "simple and safe"))
    assert ana.list(kind, spec_version_id=third["spec_version_id"]) == []


# The key


@pytest.mark.parametrize("key", [None, "", "short", "g" * 64, "A" * 64, "a" * 63, "a" * 65, "a" * 4000, "' OR 1=1 --", "a" * 32 + " " + "a" * 31])
@pytest.mark.parametrize(("method", "path"), [
    ("GET", "/api/decisions"), ("POST", "/api/decisions"), ("GET", "/api/decisions/export"),
    ("PATCH", "/api/decisions/dec_1/reopen"), ("PATCH", "/api/decisions/dec_1/reconfirm"),
    ("GET", "/api/suppressions"), ("POST", "/api/suppressions"),
    ("PATCH", "/api/suppressions/sup_1/reopen"), ("PATCH", "/api/suppressions/sup_1/reconfirm"),
])
def test_a_missing_or_malformed_key_is_refused(database, method, path, key):
    response = TestClient(app).request(method, path, headers={} if key is None else {HEADER: key}, json=None if method == "GET" else {})
    assert response.status_code == 400
    assert "workspace key" in response.json()["detail"]
    assert not key or len(key) < 10 or key not in response.text


@pytest.mark.parametrize("key", [None, "short"])
def test_analysis_without_a_key_works_and_saves_nothing(database, key):
    response = TestClient(app).post("/api/analyze", headers={} if key is None else {HEADER: key}, json=EXAMPLE.model_dump())
    assert response.status_code == 200
    assert response.json()["issues"] and response.json()["spec_version_id"] is None
    assert not database.exists()


def test_the_key_is_only_stored_as_a_hash_and_never_sent_back(pair, database, caplog):
    ana, _ = pair
    with caplog.at_level("DEBUG"):
        report = ana.analyze()
        ana.save("decisions", report, "Ana's call")
        ana.save("suppressions", report, "Ana's call")
        said = [str(report), str(ana.list("decisions")), str(ana.list("suppressions")), ana.export(), caplog.text]
    stored = b"".join(path.read_bytes() for path in database.parent.iterdir())
    hashed = rows(database, "SELECT DISTINCT workspace_hash FROM decisions")[0][0]
    assert ana.key.encode() not in stored and hashed.encode() in stored
    assert not any(ana.key in text or hashed in text for text in said)


def test_answers_for_one_visitor_are_never_cached(pair):
    ana, _ = pair
    for path in ("/api/decisions", "/api/suppressions", "/api/decisions/export"):
        assert ana.client.get(path).headers["cache-control"] == "no-store"


# What is stored, and for how long


def test_the_spec_itself_is_not_stored(pair, database):
    ana, _ = pair
    marker, title = "zebrafish", "Quarterly aardvark plan"
    report = ana.analyze(f"Admins can delete a project. The {marker} report should be simple.", title)
    stored = b"".join(path.read_bytes() for path in database.parent.iterdir())
    assert marker.encode() not in stored and title.encode() not in stored
    vague = next(issue for issue in report["issues"] if marker in issue["evidence"])
    record = ana.save("decisions", report, "Ana's call", vague)
    assert marker in record["evidence_snapshot"] and len(record["evidence_snapshot"]) <= 240


def test_records_are_deleted_after_the_retention_period(pair, database):
    ana, ben = pair
    for kind in ("decisions", "suppressions"):
        ana.save(kind, ana.analyze(), "Ana's old call")
    old = (datetime.now(timezone.utc) - timedelta(days=storage.RETENTION_DAYS, minutes=1)).isoformat()
    with closing(sqlite3.connect(database)) as connection:
        for table in ("decisions", "suppressions", "workspace_specs"):
            connection.execute(f"UPDATE {table} SET updated_at = ?", (old,))
        connection.commit()
    ben.save("decisions", ben.analyze(), "Ben's new call")
    storage.delete_old_records()
    assert ana.list("decisions") == ana.list("suppressions") == []
    assert len(ben.list("decisions")) == 1
    assert b"Ana's old call" not in database.read_bytes()


def numbered(number, kind="decisions"):
    fields = {"decision_note": f"Note {number}"} if kind == "decisions" else {"reason": f"Note {number}", "expires_at": EXPIRES}
    return {
        "spec_version_id": "spec_1", "issue_id": f"iss_{number}", "issue_type": "ambiguity", "severity": "low",
        "issue_title": "T", "evidence_snapshot": "E", "owner": "O", **fields,
    }


@pytest.mark.parametrize("kind", ["decisions", "suppressions"])
def test_one_browser_keeps_its_newest_records_up_to_a_limit(pair, monkeypatch, kind):
    monkeypatch.setattr(storage, "MOST_FOR_ONE", 3, raising=False)
    ana, ben = pair
    ben.client.post(f"/api/{kind}", json=numbered(0, kind))
    for number in range(5):
        assert ana.client.post(f"/api/{kind}", json=numbered(number, kind)).status_code == 200
    assert [note_of(record) for record in ana.list(kind)] == ["Note 4", "Note 3", "Note 2"]
    assert [note_of(record) for record in ben.list(kind)] == ["Note 0"]  # nobody else loses anything


@pytest.mark.parametrize("kind", ["decisions", "suppressions"])
def test_new_keys_do_not_get_around_the_limit_for_everyone(database, monkeypatch, kind):
    monkeypatch.setattr(storage, "MOST_IN_ALL", 4, raising=False)
    visitors = [Visitor() for _ in range(7)]
    for number, one in enumerate(visitors):
        assert one.client.post(f"/api/{kind}", json=numbered(number, kind)).status_code == 200
    assert [len(one.list(kind)) for one in visitors] == [0, 0, 0, 1, 1, 1, 1]


def test_checked_specs_are_limited_too(pair, database, monkeypatch):
    monkeypatch.setattr(storage, "MOST_FOR_ONE", 3, raising=False)
    monkeypatch.setattr(storage, "MOST_IN_ALL", 5, raising=False)
    ana, ben = pair
    versions = [ana.analyze(title=f"Spec {number}")["spec_version_id"] for number in range(5)]
    assert {row[0] for row in rows(database, "SELECT spec_version_id FROM workspace_specs")} == set(versions[2:])
    for number in range(3):
        ben.analyze(title=f"Spec {number}")
    assert rows(database, "SELECT count(*) FROM workspace_specs") == [(5,)]


def test_a_changed_record_counts_as_new(pair, monkeypatch):
    monkeypatch.setattr(storage, "MOST_FOR_ONE", 2, raising=False)
    ana, _ = pair
    first, _ = (ana.client.post("/api/decisions", json=numbered(number)).json() for number in range(2))
    ana.patch("decisions", first, "reopen")
    ana.client.post("/api/decisions", json=numbered(2))
    assert {record["decision_note"] for record in ana.list("decisions")} == {"Note 0", "Note 2"}


def test_records_from_before_workspaces_are_never_removed_for_room(old_database, monkeypatch):
    monkeypatch.setattr(storage, "MOST_IN_ALL", 1, raising=False)
    _, copy = old_database
    ownerless = "SELECT count(*) FROM decisions WHERE workspace_hash IS NULL"
    Visitor().list("decisions")
    before = rows(copy, ownerless)
    for number in range(3):
        Visitor().client.post("/api/decisions", json=numbered(number))
    assert rows(copy, ownerless) == before != [(0,)]
    assert rows(copy, "SELECT count(*) FROM decisions WHERE workspace_hash IS NOT NULL") == [(1,)]


def test_the_readme_gives_the_limits_the_server_uses():
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    assert f"{storage.MOST_FOR_ONE:,} of each kind for one browser and {storage.MOST_IN_ALL:,} for everyone together" in readme


# An empty or broken database


def test_a_server_that_restarted_with_an_empty_database_still_works(pair, database):
    ana, _ = pair
    record = ana.save("decisions", ana.analyze(), "Ana's call")
    database.unlink()
    assert ana.list("decisions") == []
    assert ana.patch("decisions", record, "reopen").status_code == 404
    assert ana.save("decisions", ana.analyze(), "Ana's call")["status"] == "decided"


@both
def test_a_storage_outage_gives_a_clear_error(pair, kind):
    ana, _ = pair
    with patch.object(storage.sqlite3, "connect", side_effect=sqlite3.OperationalError("disk I/O error")):
        response = ana.client.get(f"/api/{kind}")
    assert response.status_code == 503
    assert "disk" not in response.text


# Upgrading a database from before workspaces


@pytest.fixture(params=["latest", "oldest"])
def old_database(request, tmp_path, monkeypatch):
    """A copy of a database written by the old version, with records nobody owns."""
    original = tmp_path / "original.sqlite3"
    now = "2026-10-01T09:00:00+00:00"
    with closing(sqlite3.connect(original)) as connection:
        connection.executescript(OLD_SCHEMA.read_text(encoding="utf-8"))
        version = storage.version_id_for(EXAMPLE.title, EXAMPLE.spec_text, models.Strictness.balanced, models.ProjectDomain.general, [])
        connection.execute(
            "INSERT INTO spec_versions VALUES (?, ?, ?, 'hash', 'balanced', 'general', '[]', 50, 'does_not_compile', '[]', '[]', 'rewrite', ?)",
            (version, EXAMPLE.title, EXAMPLE.spec_text, now),
        )
        for table, prefix, last in (("decisions", "dec", ""), ("suppressions", "sup", "")):
            extra = ("decision_note", "'Old call'", "decided") if table == "decisions" else ("reason, expires_at", f"'Old call', '{EXPIRES}'", "active")
            for issue in TestClient(app).post("/api/analyze", json=EXAMPLE.model_dump()).json()["issues"]:
                connection.execute(
                    f"INSERT INTO {table} (id, spec_version_id, issue_id, issue_type, severity, issue_title, evidence_snapshot, evidence_hash, owner, {extra[0]}, status, created_by, created_at) "
                    f"VALUES (?, ?, ?, ?, ?, ?, ?, 'hash', 'Old owner', {extra[1]}, '{extra[2]}', 'Old owner', ?)",
                    (f"{prefix}_{issue['id'][-10:]}", version, issue["id"], issue["type"], issue["severity"], issue["title"], issue["evidence"], now),
                )
        if request.param == "oldest":
            for table in ("decisions", "suppressions"):
                for column in ("raw_evidence_hash", "normalized_evidence_hash"):
                    connection.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
        connection.commit()
    copy = tmp_path / "copy.sqlite3"
    shutil.copy(original, copy)
    monkeypatch.setenv("SPECLINT_DB_PATH", str(copy))
    return original, copy


def test_old_records_are_kept_but_belong_to_nobody(old_database):
    original, copy = old_database
    ana = Visitor()
    report = ana.analyze()
    for kind, prefix in (("decisions", "dec"), ("suppressions", "sup")):
        assert ana.list(kind) == [] and ana.list(kind, spec_version_id=report["spec_version_id"]) == []
        old = {"id": rows(original, f"SELECT id FROM {kind}")[0][0]}
        assert ana.patch(kind, old, "reopen").status_code == ana.patch(kind, old, "reconfirm").status_code == 404
        ana.save(kind, report, "Ana's call")
        assert len(ana.list(kind)) == 1
    assert "Old" not in ana.export()
    changed = ana.analyze(EXAMPLE.spec_text.replace("safe.", "safe!"))
    assert not any("Old" in note_of(record) for kind in ("decisions", "suppressions") for record in ana.list(kind, spec_version_id=changed["spec_version_id"]))


def test_an_upgrade_changes_no_old_record_and_runs_twice(old_database):
    original, copy = old_database
    ana = Visitor()
    ana.save("decisions", ana.analyze(), "Ana's call")
    storage.delete_old_records()
    ana.analyze()
    for table in ("spec_versions", "decisions", "suppressions"):
        columns = ", ".join(row[1] for row in rows(original, f"PRAGMA table_info({table})"))
        owned = "" if table == "spec_versions" else "WHERE workspace_hash IS NULL"
        assert rows(copy, f"SELECT {columns} FROM {table} {owned} ORDER BY id") == rows(original, f"SELECT {columns} FROM {table} ORDER BY id")
    assert rows(copy, "PRAGMA integrity_check") == [("ok",)]


def test_first_requests_that_arrive_together_upgrade_once(old_database):
    ana = Visitor()
    with ThreadPoolExecutor(8) as pool:
        reports = list(pool.map(lambda _: ana.analyze(), range(16)))
        saved = list(pool.map(lambda number: ana.save("decisions", reports[0], f"Call {number}"), range(16)))
    assert {report["spec_version_id"] for report in reports} == {reports[0]["spec_version_id"]} != {None}
    assert len({record["id"] for record in saved}) == len(ana.list("decisions")) == 1


def test_every_unique_index_includes_the_workspace(old_database):
    Visitor().analyze()
    _, copy = old_database
    for table in ("decisions", "suppressions", "workspace_specs"):
        unique = [row[1] for row in rows(copy, f"PRAGMA index_list({table})") if row[2]]
        keyed = [[column[2] for column in rows(copy, f"PRAGMA index_info('{name}')")] for name in unique]
        assert keyed and all("workspace_hash" in columns for columns in keyed if columns != ["id"])


# Request sizes and other sites


def test_an_oversized_request_is_refused(database):
    client = TestClient(app)
    huge = b'{"spec_text": "' + b"a" * (main.MAX_REQUEST_BYTES + 1) + b'"}'
    assert client.post("/api/analyze", content=huge).status_code == 413
    chunks = (huge[start:start + 65536] for start in range(0, len(huge), 65536))
    assert client.post("/api/analyze", content=chunks).status_code == 413


def test_the_longest_allowed_request_fits(database):
    text = ("Admins can delete a project. " + "\U0001f600" * 12000)[:12000]
    escaped = TestClient(app).post("/api/analyze", content=json.dumps({"spec_text": text, "source_spec_text": text}))
    assert escaped.status_code != 413


def test_other_sites_are_refused_by_default(database):
    preflight = {"Origin": "https://evil.example", "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": HEADER}
    client = TestClient(app)
    assert "access-control-allow-origin" not in client.get("/api/health", headers={"Origin": "https://evil.example"}).headers
    assert "access-control-allow-origin" not in client.options("/api/decisions", headers=preflight).headers


def test_only_configured_sites_may_send_the_key():
    small = FastAPI()
    small.get("/api/decisions")(lambda: [])
    main.allow_origins(small, main.parse_origins(" https://speclint.example/ , *, null, http://localhost:5173,not a url"))
    client = TestClient(small)

    def preflight(origin, header=HEADER):
        return client.options("/api/decisions", headers={"Origin": origin, "Access-Control-Request-Method": "PATCH", "Access-Control-Request-Headers": header})

    allowed = preflight("https://speclint.example")
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == "https://speclint.example"
    assert "access-control-allow-credentials" not in allowed.headers
    assert preflight("http://localhost:5173").status_code == 200
    for origin in ("https://evil.example", "null", "https://speclint.example.evil.example"):
        assert preflight(origin).status_code == 400 and "access-control-allow-origin" not in preflight(origin).headers
    assert preflight("https://speclint.example", "X-Other").status_code == 400
