-- What SpecLint stores. backend/app/storage.py runs this file on a new or older database.
--
-- Every record belongs to a workspace: one browser, known only by the SHA-256 hash of its key.
-- Records from before workspaces have no hash. They stay in the file, and no query returns them.
-- Rows that belong to a workspace are deleted 30 days after their last change, or sooner when there are too many.

-- Which specs a workspace has analyzed, so its records can follow a spec from one version to the next.
-- Neither the spec nor its title is stored: spec_version_id and title_hash are hashes.
CREATE TABLE IF NOT EXISTS workspace_specs (
    workspace_hash TEXT NOT NULL,
    spec_version_id TEXT NOT NULL,
    title_hash TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (workspace_hash, spec_version_id)
);

CREATE INDEX IF NOT EXISTS workspace_specs_updated_idx
    ON workspace_specs (updated_at);

CREATE TABLE IF NOT EXISTS suppressions (
    id TEXT PRIMARY KEY,
    workspace_hash TEXT,
    spec_version_id TEXT NOT NULL,
    issue_id TEXT NOT NULL,
    issue_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    issue_title TEXT NOT NULL,
    evidence_snapshot TEXT NOT NULL,
    evidence_hash TEXT NOT NULL,
    raw_evidence_hash TEXT,
    normalized_evidence_hash TEXT,
    owner TEXT NOT NULL,
    reason TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT,
    reopened_by TEXT,
    reopened_at TEXT,
    reopened_reason TEXT
);

CREATE INDEX IF NOT EXISTS suppressions_workspace_idx
    ON suppressions (workspace_hash, spec_version_id, issue_id);

CREATE INDEX IF NOT EXISTS suppressions_updated_idx
    ON suppressions (updated_at);

CREATE UNIQUE INDEX IF NOT EXISTS suppressions_one_active_per_workspace_idx
    ON suppressions (workspace_hash, spec_version_id, issue_id)
    WHERE status = 'active';

CREATE TABLE IF NOT EXISTS decisions (
    id TEXT PRIMARY KEY,
    workspace_hash TEXT,
    spec_version_id TEXT NOT NULL,
    issue_id TEXT NOT NULL,
    issue_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    issue_title TEXT NOT NULL,
    evidence_snapshot TEXT NOT NULL,
    evidence_hash TEXT NOT NULL,
    raw_evidence_hash TEXT,
    normalized_evidence_hash TEXT,
    owner TEXT NOT NULL,
    decision_note TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'decided',
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT,
    reopened_by TEXT,
    reopened_at TEXT,
    reopened_reason TEXT
);

CREATE INDEX IF NOT EXISTS decisions_updated_idx
    ON decisions (updated_at);

CREATE UNIQUE INDEX IF NOT EXISTS decisions_one_per_workspace_issue_idx
    ON decisions (workspace_hash, spec_version_id, issue_id);
