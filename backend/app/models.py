from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator


class Strictness(str, Enum):
    lenient = "lenient"
    balanced = "balanced"
    ruthless = "ruthless"


class ProjectDomain(str, Enum):
    general = "general"
    fintech = "fintech"
    health = "health"
    ecommerce = "ecommerce"
    internal_tooling = "internal_tooling"


class RiskOverlay(str, Enum):
    auth = "auth"
    payments = "payments"
    pii = "pii"
    public_sharing = "public_sharing"
    high_availability = "high_availability"


class Severity(str, Enum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"


class SuppressionStatus(str, Enum):
    active = "active"
    expired = "expired"
    pending_review = "pending_review"
    reopened = "reopened"


class DecisionStatus(str, Enum):
    decided = "decided"
    pending_review = "pending_review"
    reopened = "reopened"


class IssueType(str, Enum):
    ambiguity = "ambiguity"
    missing_edge_case = "missing_edge_case"
    unverifiable_claim = "unverifiable_claim"
    permission_gap = "permission_gap"
    consent_gap = "consent_gap"
    lifecycle_gap = "lifecycle_gap"
    data_constraint_gap = "data_constraint_gap"
    failure_mode_gap = "failure_mode_gap"
    contradiction = "contradiction"


MAX_SPEC_LENGTH = 12000
# A rewrite must fit back into the request it came from, with the line that counts unlisted questions.
MAX_REWRITE_LENGTH = MAX_SPEC_LENGTH + 100


class SpecAnalysisRequest(BaseModel):
    title: str = Field(default="Untitled spec", max_length=140)
    spec_text: str = Field(min_length=20, max_length=MAX_REWRITE_LENGTH)
    source_spec_text: str | None = Field(default=None, max_length=MAX_REWRITE_LENGTH)
    strictness: Strictness = Strictness.balanced
    domain: ProjectDomain = ProjectDomain.general
    risk_overlays: list[RiskOverlay] = Field(default_factory=list, max_length=5)


class SpecIssue(BaseModel):
    id: str
    rule: str = ""  # which check found it; the title is written for people and can change
    type: IssueType
    severity: Severity
    base_severity: Severity | None = None
    title: str
    evidence: str
    evidence_quotes: list[str] = Field(default_factory=list)
    why_it_matters: str
    to_decide: str
    to_answer: list[str] = Field(default_factory=list)  # lines for the spec, one for each open question
    context_note: str | None = None
    context_multiplier: float | None = None


class ScorePenalty(BaseModel):
    severity: Severity
    count: int
    weight: int
    subtotal: float


class ScoreBreakdown(BaseModel):
    base_score: int = 100
    strictness: Strictness
    strictness_multiplier: float
    domain: ProjectDomain = ProjectDomain.general
    risk_overlays: list[RiskOverlay] = Field(default_factory=list)
    weights: dict[Severity, int]
    penalties: list[ScorePenalty] = Field(default_factory=list)
    total_penalty: float
    explanation: str


class CategoryDoc(BaseModel):
    type: IssueType
    label: str
    checks_for: str


class ExtractedIntent(BaseModel):
    actors: list[str] = Field(default_factory=list)
    entities: list[str] = Field(default_factory=list)
    actions: list[str] = Field(default_factory=list)
    states: list[str] = Field(default_factory=list)
    explicit_rules: list[str] = Field(default_factory=list)


class Reading(BaseModel):
    """How the main requirement was understood, so a wrong reading is easy to spot."""

    actor: str | None = None
    action: str | None = None
    object: str | None = None
    certain: bool = False
    note: str | None = None


class EdgeCase(BaseModel):
    title: str
    scenario: str
    expected_behavior: str


class AcceptanceTest(BaseModel):
    id: str
    name: str
    given: str
    when: str
    then: str
    covers_issue_ids: list[str] = Field(default_factory=list)


class TraceItem(BaseModel):
    requirement: str
    tests: list[str] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)  # issue ids


class SpecAnalysisResponse(BaseModel):
    spec_version_id: str | None = None
    title: str
    domain: ProjectDomain = ProjectDomain.general
    risk_overlays: list[RiskOverlay] = Field(default_factory=list)
    verdict: Literal["compiles", "compiles_with_warnings", "does_not_compile"]
    score: int = Field(ge=0, le=100)
    score_breakdown: ScoreBreakdown
    severity_counts: dict[Severity, int]
    category_docs: list[CategoryDoc]
    strictness_note: str
    domain_note: str
    summary: str
    intent: ExtractedIntent
    reading: Reading
    issues: list[SpecIssue] = Field(default_factory=list)
    worth_checking: list[SpecIssue] = Field(default_factory=list)
    edge_cases: list[EdgeCase] = Field(default_factory=list)
    acceptance_tests: list[AcceptanceTest] = Field(default_factory=list)
    traceability: list[TraceItem] = Field(default_factory=list)
    rewritten_spec: str


class ExampleSpec(BaseModel):
    title: str
    spec_text: str


class SuppressionCreateRequest(BaseModel):
    spec_version_id: str = Field(default="local", max_length=80)
    issue_id: str = Field(max_length=80)
    issue_type: IssueType
    severity: Severity
    issue_title: str = Field(max_length=180)
    evidence_snapshot: str = Field(max_length=600)
    evidence_hash: str | None = Field(default=None, max_length=80)
    owner: str = Field(min_length=1, max_length=120)
    reason: str = Field(min_length=1, max_length=600)
    expires_at: date
    created_by: str | None = Field(default=None, max_length=120)

    @field_validator("expires_at")
    @classmethod
    def expiry_must_not_be_past(cls, value: date) -> date:
        if value < date.today():
            raise ValueError("expires_at must not be in the past")
        return value


class SuppressionReopenRequest(BaseModel):
    reopened_by: str = Field(default="Unknown", max_length=120)
    reopened_reason: str | None = Field(default=None, max_length=600)


class ReviewResolutionRequest(BaseModel):
    reviewed_by: str = Field(default="Unknown", max_length=120)
    review_note: str | None = Field(default=None, max_length=600)


class SuppressionRecord(BaseModel):
    id: str
    spec_version_id: str
    issue_id: str
    issue_type: IssueType
    severity: Severity
    issue_title: str
    evidence_snapshot: str
    evidence_hash: str
    raw_evidence_hash: str
    normalized_evidence_hash: str
    owner: str
    reason: str
    expires_at: date
    status: SuppressionStatus
    created_by: str
    created_at: datetime
    reopened_by: str | None = None
    reopened_at: datetime | None = None
    reopened_reason: str | None = None


class DecisionCreateRequest(BaseModel):
    spec_version_id: str = Field(default="local", max_length=80)
    issue_id: str = Field(max_length=80)
    issue_type: IssueType
    severity: Severity
    issue_title: str = Field(max_length=180)
    evidence_snapshot: str = Field(max_length=600)
    evidence_hash: str | None = Field(default=None, max_length=80)
    owner: str = Field(min_length=1, max_length=120)
    decision_note: str = Field(min_length=1, max_length=800)
    created_by: str | None = Field(default=None, max_length=120)


class DecisionRecord(BaseModel):
    id: str
    spec_version_id: str
    issue_id: str
    issue_type: IssueType
    severity: Severity
    issue_title: str
    evidence_snapshot: str
    evidence_hash: str
    raw_evidence_hash: str
    normalized_evidence_hash: str
    owner: str
    decision_note: str
    status: DecisionStatus
    created_by: str
    created_at: datetime
    reopened_by: str | None = None
    reopened_at: datetime | None = None
    reopened_reason: str | None = None


class IdeaRequest(BaseModel):
    """One rough idea. The notes are ids of SpecLint's own questions, and the server looks their words up."""

    idea: str = Field(min_length=1, max_length=600)
    app: str = Field(default="", max_length=60)
    kind: str = Field(default="", max_length=60)
    notes: list[Annotated[str, Field(max_length=60)]] = Field(default_factory=list, max_length=40)

    @field_validator("idea", "app", "kind", mode="before")
    @classmethod
    def trimmed(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value
