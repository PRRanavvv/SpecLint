"""Decisions and accepted risks, kept per workspace.

A workspace is one browser. Its key is hashed on arrival, and every query below names the hash,
so a record that belongs to someone else, or to nobody, looks like a record that does not exist.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import time
from uuid import uuid4

from .models import (
    DecisionCreateRequest,
    DecisionRecord,
    DecisionStatus,
    ProjectDomain,
    ReviewResolutionRequest,
    RiskOverlay,
    SpecAnalysisResponse,
    SpecIssue,
    Strictness,
    SuppressionCreateRequest,
    SuppressionRecord,
    SuppressionReopenRequest,
    SuppressionStatus,
)
from .text_utils import compact_quote, same_rule, stable_id


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = ROOT / "backend" / "data" / "speclint.sqlite3"
SCHEMA_PATH = ROOT / "schema.sql"
SCHEMA_VERSION = 1

RETENTION_DAYS = 30
# How many of each kind of record are kept. When there are more, the oldest go, and new ones are never refused:
# otherwise one visitor could fill the space and keep everyone else from saving.
MOST_FOR_ONE = 500
MOST_IN_ALL = 20_000
_CLEAN_UP_EVERY = 3600  # seconds
_cleaned: dict[str, float] = {}

WORKSPACE_KEY = re.compile(r"[0-9a-f]{64}")


def workspace_hash(key: str | None) -> str | None:
    """The only form of the key that is ever stored. None when the key is missing or malformed."""
    return _hash_text(key) if key and WORKSPACE_KEY.fullmatch(key) else None


# The database


def _database_path() -> Path:
    return Path(os.getenv("SPECLINT_DB_PATH", DEFAULT_DB_PATH))


@contextmanager
def _database(*, write: bool = False) -> Iterator[sqlite3.Connection]:
    path = _database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, isolation_level=None)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA secure_delete = ON")  # overwrite deleted rows, not just unlink them
        _upgrade(connection)
        if time.monotonic() - _cleaned.get(str(path), float("-inf")) > _CLEAN_UP_EVERY:
            _delete_old_records(connection)
            _cleaned[str(path)] = time.monotonic()
        if write:
            with _transaction(connection):
                yield connection
        else:
            yield connection
    finally:
        connection.close()


@contextmanager
def _transaction(connection: sqlite3.Connection) -> Iterator[None]:
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        connection.execute("ROLLBACK")
        raise
    connection.execute("COMMIT")


def _version(connection: sqlite3.Connection) -> int:
    return connection.execute("PRAGMA user_version").fetchone()[0]


def _upgrade(connection: sqlite3.Connection) -> None:
    """Create the tables, or add workspaces to an older database without touching its rows."""
    if _version(connection) >= SCHEMA_VERSION:
        return
    with _transaction(connection):
        if _version(connection) >= SCHEMA_VERSION:  # another request got here first
            return
        for table in ("suppressions", "decisions"):
            columns = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
            for column in ("raw_evidence_hash", "normalized_evidence_hash", "reopened_by", "reopened_at", "reopened_reason", "workspace_hash", "updated_at"):
                if columns and column not in columns:
                    connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")
        # These allowed one record per spec and issue across all visitors.
        connection.execute("DROP INDEX IF EXISTS suppressions_one_active_idx")
        connection.execute("DROP INDEX IF EXISTS decisions_one_per_issue_idx")
        for statement in SCHEMA_PATH.read_text(encoding="utf-8").split(";"):
            connection.execute(statement)
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def delete_old_records() -> None:
    with _database() as connection:
        _delete_old_records(connection)


def _delete_old_records(connection: sqlite3.Connection) -> None:
    oldest = (datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)).isoformat()
    with _transaction(connection):
        for table in ("suppressions", "decisions", "workspace_specs"):
            connection.execute(f"DELETE FROM {table} WHERE workspace_hash IS NOT NULL AND updated_at < ?", (oldest,))


def _make_room(connection: sqlite3.Connection, table: str, workspace: str) -> None:
    """Records from before workspaces belong to nobody. They are not counted and not deleted."""
    for whose, values, most in (("workspace_hash = ?", (workspace,), MOST_FOR_ONE), ("workspace_hash IS NOT NULL", (), MOST_IN_ALL)):
        extra = connection.execute(f"SELECT count(*) FROM {table} WHERE {whose}", values).fetchone()[0] - most
        if extra > 0:
            connection.execute(f"DELETE FROM {table} WHERE rowid IN (SELECT rowid FROM {table} WHERE {whose} ORDER BY updated_at, rowid LIMIT ?)", (*values, extra))


# Specs


def version_id_for(title: str, spec_text: str, strictness: Strictness, domain: ProjectDomain, risk_overlays: list[RiskOverlay]) -> str:
    """The same for everyone who analyzes the same spec, so it never identifies a record on its own."""
    overlays = ",".join(sorted(overlay.value for overlay in risk_overlays))
    return stable_id("spec", title.strip() or "Untitled spec", strictness.value, domain.value, overlays, _hash_text(spec_text))


def save_spec_version(
    report: SpecAnalysisResponse,
    *,
    workspace: str,
    title: str,
    spec_text: str,
    strictness: Strictness,
    domain: ProjectDomain,
    risk_overlays: list[RiskOverlay],
) -> str:
    """Remember that this workspace analyzed this spec, and bring its earlier decisions along."""
    spec_version_id = version_id_for(title, spec_text, strictness, domain, risk_overlays)
    title_hash = _hash_text(f"{workspace}|{report.title}")
    with _database(write=True) as connection:
        connection.execute(
            """
            INSERT INTO workspace_specs (workspace_hash, spec_version_id, title_hash, updated_at) VALUES (?, ?, ?, ?)
            ON CONFLICT (workspace_hash, spec_version_id) DO UPDATE SET updated_at = excluded.updated_at
            """,
            (workspace, spec_version_id, title_hash, _now()),
        )
        for table in ("suppressions", "decisions"):
            _carry_forward(connection, table, workspace, title_hash, spec_version_id, report.issues)
        for table in ("suppressions", "decisions", "workspace_specs"):
            _make_room(connection, table, workspace)
    return spec_version_id


def _carry_forward(
    connection: sqlite3.Connection,
    table: str,
    workspace: str,
    title_hash: str,
    spec_version_id: str,
    issues: list[SpecIssue],
) -> None:
    """Copy this workspace's records from earlier versions of the spec. Changed evidence needs a review."""
    here = {
        row["issue_id"]
        for row in connection.execute(f"SELECT issue_id FROM {table} WHERE workspace_hash = ? AND spec_version_id = ?", (workspace, spec_version_id))
    }
    earlier: dict[str, sqlite3.Row] = {}  # the newest record for each issue
    for row in connection.execute(
        f"""
        SELECT {table}.*
        FROM {table}
        JOIN workspace_specs
          ON workspace_specs.workspace_hash = {table}.workspace_hash
         AND workspace_specs.spec_version_id = {table}.spec_version_id
        WHERE {table}.workspace_hash = ?
          AND {table}.spec_version_id != ?
          AND workspace_specs.title_hash = ?
        ORDER BY {table}.updated_at DESC
        """,
        (workspace, spec_version_id, title_hash),
    ):
        earlier.setdefault(row["issue_id"], row)

    # An issue whose evidence changed has a new ID. Match it to the newest record whose own issue is gone.
    current = {issue.id for issue in issues}
    gone = [row for issue_id, row in earlier.items() if issue_id not in current]
    for issue in issues:
        prior = earlier.get(issue.id)
        if prior is None:
            about = [row for row in gone if same_rule(row["issue_id"], issue.id)]
            prior = next((row for row in about if row["issue_title"] == issue.title), about[0] if about else None)
            if prior is not None:
                gone.remove(prior)
        if prior is None or issue.id in here or not _still_applies(prior):
            continue
        evidence = _evidence(issue.evidence)
        same = (prior["normalized_evidence_hash"] or _normalized_hash(prior["evidence_snapshot"])) == evidence["normalized_evidence_hash"]
        kept = ("owner", "reason", "expires_at", "created_by") if table == "suppressions" else ("owner", "decision_note", "created_by")
        _insert(connection, table, {
            "workspace_hash": workspace,
            "spec_version_id": spec_version_id,
            "issue_id": issue.id,
            "issue_type": issue.type.value,
            "severity": issue.severity.value,
            "issue_title": issue.title,
            **evidence,
            "evidence_hash": evidence["normalized_evidence_hash"],
            **{column: prior[column] for column in kept},
            "status": prior["status"] if same else "pending_review",
        })


def _still_applies(row: sqlite3.Row) -> bool:
    return row["status"] in ("decided", "pending_review") or row["status"] == "active" and row["expires_at"] >= date.today().isoformat()


# Records. Table and column names below come from this file, never from a request.


def _insert(connection: sqlite3.Connection, table: str, values: dict[str, str | None]) -> str:
    now = _now()
    values = {"id": f"{table[:3]}_{uuid4().hex[:12]}", **values, "created_at": now, "updated_at": now}
    connection.execute(f"INSERT INTO {table} ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})", tuple(values.values()))
    return values["id"]


def _update(connection: sqlite3.Connection, table: str, workspace: str, record_id: str, values: dict[str, str | None]) -> None:
    values = {**values, "updated_at": _now()}
    connection.execute(
        f"UPDATE {table} SET {', '.join(f'{column} = ?' for column in values)} WHERE workspace_hash = ? AND id = ?",
        (*values.values(), workspace, record_id),
    )


def _find(connection: sqlite3.Connection, table: str, workspace: str, record_id: str) -> sqlite3.Row | None:
    return connection.execute(f"SELECT * FROM {table} WHERE workspace_hash = ? AND id = ?", (workspace, record_id)).fetchone()


def _save(table: str, workspace: str, payload: SuppressionCreateRequest | DecisionCreateRequest, own: dict[str, str]) -> sqlite3.Row:
    """Replace this workspace's record for the issue, or add one."""
    evidence = _evidence(payload.evidence_snapshot)
    values = {
        "issue_type": payload.issue_type.value,
        "severity": payload.severity.value,
        "issue_title": payload.issue_title,
        **evidence,
        "evidence_hash": payload.evidence_hash or evidence["normalized_evidence_hash"],
        "owner": payload.owner,
        "created_by": payload.created_by or payload.owner,
        **own,
        **_NOT_REOPENED,
    }
    # A reopened risk stays in the log next to the new one. An issue has only one decision.
    replaces = "AND status IN ('active', 'pending_review')" if table == "suppressions" else ""
    with _database(write=True) as connection:
        existing = connection.execute(
            f"SELECT id FROM {table} WHERE workspace_hash = ? AND spec_version_id = ? AND issue_id = ? {replaces}",
            (workspace, payload.spec_version_id, payload.issue_id),
        ).fetchone()
        if existing:
            record_id = existing["id"]
            _update(connection, table, workspace, record_id, values)
        else:
            record_id = _insert(connection, table, {
                "workspace_hash": workspace, "spec_version_id": payload.spec_version_id, "issue_id": payload.issue_id, **values,
            })
            _make_room(connection, table, workspace)
        return _find(connection, table, workspace, record_id)


_NOT_REOPENED = {"reopened_by": None, "reopened_at": None, "reopened_reason": None}


def _change(table: str, workspace: str, record_id: str, values: dict[str, str | None]) -> sqlite3.Row | None:
    with _database(write=True) as connection:
        if not _find(connection, table, workspace, record_id):
            return None
        _update(connection, table, workspace, record_id, values)
        return _find(connection, table, workspace, record_id)


def _reopened(payload: SuppressionReopenRequest) -> dict[str, str | None]:
    return {"status": "reopened", "reopened_by": payload.reopened_by, "reopened_at": _now(), "reopened_reason": payload.reopened_reason}


def _list(table: str, workspace: str, spec_version_id: str | None, conditions: list[tuple[str, str]]) -> list[sqlite3.Row]:
    if spec_version_id:
        conditions = [("spec_version_id = ?", spec_version_id), *conditions]
    where = " AND ".join(["workspace_hash = ?", *(condition for condition, _ in conditions)])
    with _database() as connection:
        return connection.execute(
            f"SELECT * FROM {table} WHERE {where} ORDER BY created_at DESC",
            (workspace, *(value for _, value in conditions)),
        ).fetchall()


def list_suppressions(workspace: str, *, spec_version_id: str | None = None, status: SuppressionStatus | None = None) -> list[SuppressionRecord]:
    conditions: list[tuple[str, str]] = []
    if status in (SuppressionStatus.active, SuppressionStatus.expired):
        conditions = [("status = ?", "active"), (f"expires_at {'>=' if status == SuppressionStatus.active else '<'} ?", date.today().isoformat())]
    elif status:
        conditions = [("status = ?", status.value)]
    return [_suppression(row) for row in _list("suppressions", workspace, spec_version_id, conditions)]


def create_suppression(workspace: str, payload: SuppressionCreateRequest) -> SuppressionRecord:
    return _suppression(_save("suppressions", workspace, payload, {"reason": payload.reason, "expires_at": payload.expires_at.isoformat(), "status": "active"}))


def reopen_suppression(workspace: str, record_id: str, payload: SuppressionReopenRequest) -> SuppressionRecord | None:
    return _suppression(_change("suppressions", workspace, record_id, _reopened(payload)))


def reconfirm_suppression(workspace: str, record_id: str, payload: ReviewResolutionRequest) -> SuppressionRecord | None:
    return _suppression(_change("suppressions", workspace, record_id, {"status": "active", **_NOT_REOPENED}))


def list_decisions(workspace: str, *, spec_version_id: str | None = None, status: DecisionStatus | None = None) -> list[DecisionRecord]:
    return [_decision(row) for row in _list("decisions", workspace, spec_version_id, [("status = ?", status.value)] if status else [])]


def create_decision(workspace: str, payload: DecisionCreateRequest) -> DecisionRecord:
    return _decision(_save("decisions", workspace, payload, {"decision_note": payload.decision_note, "status": "decided"}))


def reopen_decision(workspace: str, record_id: str, payload: SuppressionReopenRequest) -> DecisionRecord | None:
    return _decision(_change("decisions", workspace, record_id, _reopened(payload)))


def reconfirm_decision(workspace: str, record_id: str, payload: ReviewResolutionRequest) -> DecisionRecord | None:
    return _decision(_change("decisions", workspace, record_id, {"status": "decided", **_NOT_REOPENED}))


def decisions_markdown(workspace: str, *, spec_version_id: str | None = None) -> str:
    decisions = list_decisions(workspace, spec_version_id=spec_version_id)
    lines = ["# SpecLint Requirements Decisions", ""]
    if not decisions:
        lines.append("No product decisions recorded.")
        return "\n".join(lines)

    for decision in decisions:
        lines.extend(
            [
                f"## {decision.issue_title}",
                "",
                f"- Decision ID: `{decision.id}`",
                f"- Spec version: `{decision.spec_version_id}`",
                f"- Issue: `{decision.issue_id}`",
                f"- Type: {decision.issue_type.value}",
                f"- Severity: {decision.severity.value}",
                f"- Status: {decision.status.value}",
                f"- Owner: {decision.owner}",
                f"- Created by: {decision.created_by}",
                f"- Created at: {decision.created_at.isoformat()}",
                "",
                "### Evidence",
                "",
                decision.evidence_snapshot,
                "",
                "### Decision",
                "",
                decision.decision_note,
                "",
            ]
        )
    return "\n".join(lines)


def _shared_fields(row: sqlite3.Row) -> dict[str, str | None]:
    columns = (
        "id", "spec_version_id", "issue_id", "issue_type", "severity", "issue_title", "evidence_snapshot", "evidence_hash",
        "raw_evidence_hash", "normalized_evidence_hash", "owner", "status", "created_by", "created_at", "reopened_by", "reopened_at", "reopened_reason",
    )
    return {column: row[column] for column in columns}


def _suppression(row: sqlite3.Row | None) -> SuppressionRecord | None:
    if row is None:
        return None
    fields = _shared_fields(row)
    if fields["status"] == "active" and row["expires_at"] < date.today().isoformat():
        fields["status"] = "expired"
    return SuppressionRecord(**fields, reason=row["reason"], expires_at=row["expires_at"])


def _decision(row: sqlite3.Row | None) -> DecisionRecord | None:
    return None if row is None else DecisionRecord(**_shared_fields(row), decision_note=row["decision_note"])


def _evidence(text: str) -> dict[str, str]:
    snapshot = compact_quote(text, limit=240)
    return {"evidence_snapshot": snapshot, "raw_evidence_hash": _hash_text(snapshot), "normalized_evidence_hash": _normalized_hash(snapshot)}


def _normalized_hash(value: str) -> str:
    return _hash_text(re.sub(r"[^\w\s]", "", re.sub(r"\s+", " ", value.strip().lower())))


def _hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
