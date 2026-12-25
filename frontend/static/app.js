const SUPPRESSIONS_STORAGE_KEY = "speclint-suppressions";
const DECISIONS_STORAGE_KEY = "speclint-decisions";
const RUN_HISTORY_STORAGE_KEY = "speclint-run-history";
const WORKSPACE_STORAGE_KEY = "speclint-workspace";
const WORKSPACE_KEY = /^[0-9a-f]{64}$/;
let sessionWorkspaceKey = null;

const state = {
  report: null,
  examples: [],
  history: loadHistory(),
  suppressions: loadSuppressions(),
  decisions: loadDecisions(),
  suppressingIssueId: null,
  decidingIssueId: null,
  issueFilter: "action",
  severityFilter: "all",
  rewriteView: "formatted",
  sourceSpecText: null,
  preserveSourceForNextRun: false,
  analyzedSpecText: null,
  analysisRequestId: 0,
  sharedReadOnly: false,
  ownRecords: null,
};

const API_BASE_URL = (window.SPECLINT_CONFIG?.apiBaseUrl || "").replace(/\/$/, "");
const THEME_STORAGE_KEY = "speclint-stone-theme";

const strictnessCopy = {
  lenient: "Lenient - early-stage ideas, ignores minor gaps, flags only blockers.",
  balanced: "Balanced - close to planning, default rubric, catches real holes.",
  ruthless: "Ruthless - pre-engineering handoff, flags everything, expect 8-12 issues on any real spec.",
};

const fastTrackSeverities = new Set(["critical", "high"]);
const baselineIssueTypes = new Set([
  "permission_gap",
  "consent_gap",
  "data_constraint_gap",
  "lifecycle_gap",
  "failure_mode_gap",
  "contradiction",
]);
const overlayIssueTypes = {
  auth: new Set(["permission_gap", "consent_gap", "lifecycle_gap", "failure_mode_gap", "data_constraint_gap"]),
  payments: new Set(["permission_gap", "consent_gap", "data_constraint_gap", "lifecycle_gap", "failure_mode_gap"]),
  pii: new Set(["permission_gap", "consent_gap", "data_constraint_gap"]),
  public_sharing: new Set(["permission_gap", "lifecycle_gap", "failure_mode_gap", "data_constraint_gap"]),
  high_availability: new Set(["failure_mode_gap", "lifecycle_gap", "data_constraint_gap"]),
};
const overlayKeywords = {
  auth: ["auth", "authentication", "session", "mfa", "2fa", "password", "token", "role", "permission", "access"],
  payments: ["payment", "payments", "invoice", "billing", "refund", "charge", "checkout", "transaction"],
  pii: ["pii", "personal", "email", "profile", "account", "data", "retention", "export"],
  public_sharing: ["public", "share", "sharing", "link", "viewer", "guest", "unauthenticated"],
  high_availability: ["timeout", "retry", "fallback", "offline", "unavailable", "failure", "dependency", "availability"],
};
const els = {
  titleInput: document.querySelector("#titleInput"),
  specInput: document.querySelector("#specInput"),
  specForm: document.querySelector("#specForm"),
  editorPanel: document.querySelector("#editor"),
  heroBand: document.querySelector("#heroBand"),
  issuesPanel: document.querySelector("#issues"),
  newSpecButton: document.querySelector("#newSpecButton"),
  analyzeButton: document.querySelector("#analyzeButton"),
  clearButton: document.querySelector("#clearButton"),
  exampleSelect: document.querySelector("#exampleSelect"),
  strictnessSelect: document.querySelector("#strictnessSelect"),
  domainSelect: document.querySelector("#domainSelect"),
  riskOverlayInputs: document.querySelectorAll("[name='riskOverlay']"),
  strictnessHelp: document.querySelector("#strictnessHelp"),
  scoreValue: document.querySelector("#scoreValue"),
  scoreLabel: document.querySelector("#scoreLabel"),
  scoreCard: document.querySelector(".score-card"),
  scoreGauge: document.querySelector("#scoreGauge"),
  scoreProgress: document.querySelector("#scoreProgress"),
  criticalCount: document.querySelector("#criticalCount"),
  highCount: document.querySelector("#highCount"),
  mediumCount: document.querySelector("#mediumCount"),
  lowCount: document.querySelector("#lowCount"),
  severityToggles: document.querySelectorAll("[data-severity-filter]"),
  verdictText: document.querySelector("#verdictText"),
  summaryText: document.querySelector("#summaryText"),
  intentBadge: document.querySelector("#intentBadge"),
  pipelineState: document.querySelector("#pipelineState"),
  pipelineSteps: document.querySelectorAll("[data-pipeline-step]"),
  rubricText: document.querySelector("#rubricText"),
  intentNarrative: document.querySelector("#intentNarrative"),
  intentGrid: document.querySelector("#intentGrid"),
  issueCount: document.querySelector("#issueCount"),
  issueFilters: document.querySelectorAll("[data-issue-filter]"),
  issuesList: document.querySelector("#issuesList"),
  categoryGuide: document.querySelector("#categoryGuide"),
  testsList: document.querySelector("#testsList"),
  rewriteBox: document.querySelector("#rewriteBox"),
  traceList: document.querySelector("#traceList"),
  historyList: document.querySelector("#historyList"),
  sidebarHistory: document.querySelector("#sidebarHistory"),
  formattedButton: document.querySelector("#formattedButton"),
  diffButton: document.querySelector("#diffButton"),
  useRewriteButton: document.querySelector("#useRewriteButton"),
  copyRewriteButton: document.querySelector("#copyRewriteButton"),
  shareButton: document.querySelector("#shareButton"),
  downloadButton: document.querySelector("#downloadButton"),
  themeToggle: document.querySelector("#themeToggle"),
  themeToggleLabel: document.querySelector("#themeToggleLabel"),
  toast: document.querySelector("#toast"),
};

function getStoredTheme() {
  try {
    const theme = window.localStorage.getItem(THEME_STORAGE_KEY);
    return theme === "dark" || theme === "light" ? theme : null;
  } catch {
    return null;
  }
}

function storeTheme(theme) {
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // The selected theme still applies for this page load if storage is blocked.
  }
}

function systemTheme() {
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function currentTheme() {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

function setTheme(theme, { persist = true } = {}) {
  const nextTheme = theme === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = nextTheme;
  if (persist) storeTheme(nextTheme);
  const isDark = nextTheme === "dark";
  els.themeToggle?.setAttribute("aria-pressed", String(isDark));
  els.themeToggle?.setAttribute("aria-label", isDark ? "Switch to day mode" : "Switch to dark mode");
  els.themeToggle?.setAttribute("title", isDark ? "Switch to day mode" : "Switch to dark mode");
  if (els.themeToggleLabel) {
    els.themeToggleLabel.textContent = isDark ? "Dark mode" : "Day mode";
  }
}

function loadSuppressions() {
  try {
    const raw = window.localStorage.getItem(SUPPRESSIONS_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : {};
    return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : {};
  } catch {
    return {};
  }
}

function storeSuppressions() {
  if (state.sharedReadOnly) return;
  try {
    window.localStorage.setItem(SUPPRESSIONS_STORAGE_KEY, JSON.stringify(state.suppressions));
  } catch {
    toast("Suppression saved for this session, but browser storage is blocked.");
  }
}

function loadDecisions() {
  try {
    const raw = window.localStorage.getItem(DECISIONS_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : {};
    return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : {};
  } catch {
    return {};
  }
}

function loadHistory() {
  try {
    const raw = window.localStorage.getItem(RUN_HISTORY_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.slice(0, 12) : [];
  } catch {
    return [];
  }
}

function storeHistory() {
  try {
    window.localStorage.setItem(RUN_HISTORY_STORAGE_KEY, JSON.stringify(state.history.slice(0, 12)));
  } catch {
    toast("Run history is available for this session, but browser storage is blocked.");
  }
}

function storeDecisions() {
  if (state.sharedReadOnly) return;
  try {
    window.localStorage.setItem(DECISIONS_STORAGE_KEY, JSON.stringify(state.decisions));
  } catch {
    toast("Decision saved for this session, but browser storage is blocked.");
  }
}

function todayIso() {
  const today = new Date();
  today.setMinutes(today.getMinutes() - today.getTimezoneOffset());
  return today.toISOString().slice(0, 10);
}

function formatDate(value) {
  if (!value) return "no expiry";
  return new Date(`${value}T00:00:00`).toLocaleDateString([], {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function activeSuppression(issueId) {
  const suppression = state.suppressions[issueId];
  if (!suppression?.expiresAt) return null;
  if (suppression.status && suppression.status !== "active") return null;
  return suppression.expiresAt >= todayIso() ? suppression : null;
}

function pendingSuppression(issueId) {
  const suppression = state.suppressions[issueId];
  return suppression?.status === "pending_review" ? suppression : null;
}

function activeDecision(issueId) {
  const decision = state.decisions[issueId];
  if (!decision) return null;
  return !decision.status || decision.status === "decided" ? decision : null;
}

function pendingDecision(issueId) {
  const decision = state.decisions[issueId];
  return decision?.status === "pending_review" ? decision : null;
}

function openIssues(issues = []) {
  return issues.filter(
    (issue) =>
      !activeSuppression(issue.id) &&
      !activeDecision(issue.id) &&
      !pendingSuppression(issue.id) &&
      !pendingDecision(issue.id),
  );
}

function acceptedRiskRecords(issues = []) {
  return issues
    .map((issue) => ({ issue, suppression: activeSuppression(issue.id) }))
    .filter((record) => record.suppression);
}

function decisionRecords(issues = []) {
  return issues
    .map((issue) => ({ issue, decision: activeDecision(issue.id) }))
    .filter((record) => record.decision);
}

function pendingReviewRecords(issues = []) {
  return issues
    .flatMap((issue) => {
      const records = [];
      const suppression = pendingSuppression(issue.id);
      const decision = pendingDecision(issue.id);
      if (suppression) records.push({ issue, kind: "suppression", record: suppression });
      if (decision) records.push({ issue, kind: "decision", record: decision });
      return records;
    });
}

function severityCountsForIssues(issues = []) {
  return issues.reduce(
    (counts, issue) => {
      counts[issue.severity] = (counts[issue.severity] || 0) + 1;
      return counts;
    },
    { critical: 0, high: 0, medium: 0, low: 0 },
  );
}

// This browser's own part of the decision log. The key travels only in a header: never put it in a URL, a link or a log.
function workspaceKey() {
  try {
    const stored = window.localStorage.getItem(WORKSPACE_STORAGE_KEY);
    if (WORKSPACE_KEY.test(stored)) return stored;
  } catch {
    // Storage is blocked. The key below lasts until the page is closed.
  }
  if (!sessionWorkspaceKey) {
    const bytes = crypto.getRandomValues(new Uint8Array(32));
    sessionWorkspaceKey = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
  }
  try {
    window.localStorage.setItem(WORKSPACE_STORAGE_KEY, sessionWorkspaceKey);
  } catch {
    // Same as above.
  }
  return sessionWorkspaceKey;
}

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json" };
  if (/^\/api\/(?:analyze|decisions|suppressions)\b/.test(path)) headers["X-SpecLint-Workspace"] = workspaceKey();
  const response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const error = new Error(typeof payload.detail === "string" ? payload.detail : `Request failed: ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

function normalizeSuppression(record) {
  if (!record) return null;
  return {
    suppressionId: record.id || record.suppressionId || null,
    specVersionId: record.spec_version_id || record.specVersionId || null,
    issueId: record.issue_id || record.issueId || null,
    owner: record.owner || "",
    reason: record.reason || "",
    expiresAt: record.expires_at || record.expiresAt || "",
    title: record.issue_title || record.title || "",
    type: record.issue_type || record.type || "",
    severity: record.severity || "",
    evidenceSnapshot: record.evidence_snapshot || record.evidenceSnapshot || "",
    evidenceHash: record.evidence_hash || record.evidenceHash || "",
    rawEvidenceHash: record.raw_evidence_hash || record.rawEvidenceHash || "",
    normalizedEvidenceHash: record.normalized_evidence_hash || record.normalizedEvidenceHash || "",
    acceptedAt: record.created_at || record.acceptedAt || "",
    status: record.status || "active",
  };
}

function applySuppressionRecord(record) {
  const normalized = normalizeSuppression(record);
  if (!normalized?.issueId) return;
  state.suppressions[normalized.issueId] = normalized;
}

function normalizeDecision(record) {
  if (!record) return null;
  return {
    decisionId: record.id || record.decisionId || null,
    specVersionId: record.spec_version_id || record.specVersionId || null,
    issueId: record.issue_id || record.issueId || null,
    owner: record.owner || "",
    decisionNote: record.decision_note || record.decisionNote || "",
    title: record.issue_title || record.title || "",
    type: record.issue_type || record.type || "",
    severity: record.severity || "",
    evidenceSnapshot: record.evidence_snapshot || record.evidenceSnapshot || "",
    evidenceHash: record.evidence_hash || record.evidenceHash || "",
    rawEvidenceHash: record.raw_evidence_hash || record.rawEvidenceHash || "",
    normalizedEvidenceHash: record.normalized_evidence_hash || record.normalizedEvidenceHash || "",
    createdAt: record.created_at || record.createdAt || "",
    status: record.status || "decided",
  };
}

function applyDecisionRecord(record) {
  const normalized = normalizeDecision(record);
  if (!normalized?.issueId) return;
  state.decisions[normalized.issueId] = normalized;
}

async function hydrateSuppressions(report) {
  if (!report?.spec_version_id) return;
  try {
    const records = await api(`/api/suppressions?spec_version_id=${encodeURIComponent(report.spec_version_id)}`);
    records.reverse().forEach(applySuppressionRecord); // newest last, so it wins
    storeSuppressions();
  } catch {
    // Local suppressions still work when the backend decision log is unavailable.
  }
}

async function hydrateDecisions(report) {
  if (!report?.spec_version_id) return;
  try {
    const records = await api(`/api/decisions?spec_version_id=${encodeURIComponent(report.spec_version_id)}`);
    records.forEach(applyDecisionRecord);
    storeDecisions();
  } catch {
    // Local decisions still work when the backend requirements log is unavailable.
  }
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function toast(message) {
  els.toast.textContent = message;
  els.toast.classList.add("show");
  window.clearTimeout(toast.timer);
  toast.timer = window.setTimeout(() => els.toast.classList.remove("show"), 2600);
}

function verdictLabel(verdict) {
  return {
    compiles: "Compiles",
    compiles_with_warnings: "Compiles with warnings",
    does_not_compile: "Does not compile",
  }[verdict] || "Waiting for input";
}

function humanize(value) {
  return String(value || "").replaceAll("_", " ");
}

function label(value) {
  return escapeHtml(humanize(value));
}

function count(items) {
  return Number(items?.length) || 0;
}

function severityIcon(severity) {
  return severity === "critical" ? "&#128721;" : "&#9888;&#65039;";
}

function tags(items, empty = "None detected") {
  if (!items?.length) return `<span class="empty-state">${empty}</span>`;
  return items.map((item) => `<span class="tag">${escapeHtml(item)}</span>`).join("");
}

function intentTags(items) {
  if (!items?.length) return `<span class="empty-slot">None detected</span>`;
  return items
    .map((item, index) => `<span class="tag intent-tag" style="--tag-i: ${index}">${escapeHtml(item)}</span>`)
    .join("");
}

function selectedRiskOverlays() {
  return [...els.riskOverlayInputs].filter((input) => input.checked).map((input) => input.value);
}

function issueSearchText(issue) {
  return [
    issue.type,
    issue.title,
    issue.evidence,
    issue.suggestion,
    issue.test_prompt,
    issue.context_note,
  ]
    .filter(Boolean)
    .join(" ")
    .toLowerCase();
}

function issueMatchesOverlay(issue, overlay) {
  if (overlayIssueTypes[overlay]?.has(issue.type)) return true;
  const text = issueSearchText(issue);
  return (overlayKeywords[overlay] || []).some((keyword) => text.includes(keyword));
}

function isOverlayRelevantIssue(issue, overlays = selectedRiskOverlays()) {
  if (!overlays.length) return true;
  return baselineIssueTypes.has(issue.type) || overlays.some((overlay) => issueMatchesOverlay(issue, overlay));
}

function isFastTrackIssue(issue, overlays = selectedRiskOverlays()) {
  return fastTrackSeverities.has(issue.severity) && isOverlayRelevantIssue(issue, overlays);
}

function fastTrackCandidates(issues = []) {
  const overlays = selectedRiskOverlays();
  return openIssues(issues).filter((issue) => isFastTrackIssue(issue, overlays));
}

function fastTrackOpenIssues(issues = [], { respectSeverityFilter = true } = {}) {
  const candidates = fastTrackCandidates(issues);
  if (!respectSeverityFilter || state.severityFilter === "all") return candidates;
  return candidates.filter((issue) => issue.severity === state.severityFilter);
}

function firstMinorRisk(issues = []) {
  const overlays = selectedRiskOverlays();
  return (
    openIssues(issues).find((issue) => isOverlayRelevantIssue(issue, overlays) && !isFastTrackIssue(issue, overlays)) ||
    openIssues(issues)[0] ||
    null
  );
}

function syncOverlayToggleState() {
  els.riskOverlayInputs.forEach((input) => {
    input.closest(".overlay-toggle")?.classList.toggle("active", input.checked);
  });
}

function currentSpecText() {
  return els.specInput.value.trim();
}

function isReportStale() {
  return Boolean(state.report && state.analyzedSpecText !== currentSpecText());
}

function isUsingRewrite() {
  const specText = currentSpecText();
  const generatedDraft = specText.includes("\n## Decisions\n");
  return Boolean(state.report?.rewritten_spec && (specText === state.report.rewritten_spec.trim() || generatedDraft));
}

function workflowState() {
  if (document.body.classList.contains("is-analyzing")) return "diagnose";
  if (!state.report || isReportStale()) return "draft";
  if (!isUsingRewrite()) return "tighten";
  return "finalize";
}

function workflowCopy(step = workflowState()) {
  return {
    draft: { label: "Analyze", state: "Drafting" },
    diagnose: { label: "Analyzing", state: "Analyzing" },
    tighten: { label: "Analyze", state: "Ready to tighten" },
    finalize: { label: "Analyze", state: "Ready to save" },
  }[step];
}

function updateWorkflowUi() {
  const step = workflowState();
  const copy = workflowCopy(step);
  if (els.analyzeButton) {
    els.analyzeButton.textContent = copy.label;
    els.analyzeButton.dataset.workflowAction = step;
  }
  if (els.pipelineState) els.pipelineState.textContent = copy.state;
  els.pipelineSteps.forEach((item) => {
    const active = item.dataset.pipelineStep === step;
    item.classList.toggle("active", active);
    if (active) {
      item.setAttribute("aria-current", "step");
    } else {
      item.removeAttribute("aria-current");
    }
  });
}

function currentModeCopy() {
  const domain = humanize(els.domainSelect?.value || "general");
  const overlays = selectedRiskOverlays();
  const overlayText = overlays.length ? ` Risk overlays: ${overlays.map(humanize).join(", ")}.` : " No risk overlays selected.";
  return `${strictnessCopy[els.strictnessSelect.value]} Domain: ${domain}.${overlayText}`;
}

function setRiskOverlays(overlays = []) {
  const selected = new Set(overlays);
  els.riskOverlayInputs.forEach((input) => {
    input.checked = selected.has(input.value);
  });
  syncOverlayToggleState();
}

async function loadExamples() {
  state.examples = await api("/api/examples");
  els.exampleSelect.innerHTML =
    `<option value="">Examples</option>` +
    state.examples
      .map((example, index) => `<option value="${index}">${escapeHtml(example.title)}</option>`)
      .join("");
}

function setAnalyzing(isAnalyzing) {
  document.body.classList.toggle("is-analyzing", isAnalyzing);
  document.body.classList.toggle("focus-mode", false);
  els.heroBand?.setAttribute("aria-busy", String(isAnalyzing));
  els.analyzeButton.disabled = isAnalyzing || state.sharedReadOnly;
  updateWorkflowUi();
}

function readOnlyBlocked() {
  if (!state.sharedReadOnly) return false;
  toast("Shared analysis links are read-only.");
  return true;
}

function runPrimaryAction() {
  if (readOnlyBlocked()) return;
  analyze().catch((error) => toast(error.message));
}

function focusDiagnostics() {
  els.issuesPanel?.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

async function analyze({ recordHistory = true, focusResult = true } = {}) {
  leaveSharedView();
  const title = els.titleInput.value.trim() || "Untitled spec";
  const specText = els.specInput.value.trim();
  if (specText.length < 20) {
    renderInputRejected();
    toast("IMPROPER INPUT");
    return;
  }
  if (!state.preserveSourceForNextRun) {
    state.sourceSpecText = specText;
  }
  const requestId = ++state.analysisRequestId;
  const snapshot = {
    title,
    specText,
    sourceSpecText: state.sourceSpecText,
    strictness: els.strictnessSelect.value,
    domain: els.domainSelect.value,
    riskOverlays: selectedRiskOverlays(),
  };
  setAnalyzing(true);
  try {
    const report = await api("/api/analyze", {
      method: "POST",
      body: JSON.stringify({
        title: snapshot.title,
        spec_text: snapshot.specText,
        source_spec_text: snapshot.sourceSpecText,
        strictness: snapshot.strictness,
        domain: snapshot.domain,
        risk_overlays: snapshot.riskOverlays,
      }),
    });
    if (requestId !== state.analysisRequestId) return;
    state.report = report;
    await hydrateSuppressions(report);
    if (requestId !== state.analysisRequestId) return;
    await hydrateDecisions(report);
    if (requestId !== state.analysisRequestId) return;
    if (recordHistory) addHistory(report, snapshot.specText);
    state.analyzedSpecText = snapshot.specText;
    renderReport();
    if (focusResult) focusDiagnostics();
  } catch (error) {
    if (requestId !== state.analysisRequestId) return;
    if (error.status === 422) {
      renderInputRejected();
      toast("IMPROPER INPUT");
    } else {
      toast(error.message);
    }
  } finally {
    if (requestId === state.analysisRequestId) {
      state.preserveSourceForNextRun = false;
      setAnalyzing(false);
    }
  }
}

function addHistory(report, specText) {
  const previous = state.history[0];
  const title = report.title || els.titleInput.value.trim() || "Untitled spec";
  if (previous?.specText === specText && previous?.title === title) {
    previous.delta = report.score - previous.score;
    previous.score = report.score;
    previous.verdict = report.verdict;
    previous.issueCount = openIssues(report.issues).length;
    previous.rewrittenSpec = report.rewritten_spec || "";
    previous.at = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    previous.updatedAt = new Date().toISOString();
    storeHistory();
    return;
  }
  state.history.unshift({
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    title,
    score: report.score,
    verdict: report.verdict,
    issueCount: openIssues(report.issues).length,
    delta: previous ? report.score - previous.score : 0,
    specText,
    strictness: els.strictnessSelect.value,
    domain: els.domainSelect.value,
    riskOverlays: selectedRiskOverlays(),
    rewrittenSpec: report.rewritten_spec || "",
    at: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    updatedAt: new Date().toISOString(),
  });
  state.history = state.history.slice(0, 12);
  storeHistory();
}

function renderReport() {
  const report = state.report;
  if (!report) return;
  const visibleIssues = openIssues(report.issues);
  renderScore(report);
  els.summaryText.textContent = report.summary;
  els.strictnessHelp.textContent = currentModeCopy();
  renderSeverityCounts(severityCountsForIssues(visibleIssues));
  renderRubric(report.score_breakdown);
  renderIntent(report.intent);
  renderIssues(report.issues);
  renderCategoryGuide(report.category_docs);
  renderTests(report.acceptance_tests);
  renderTrace(report.traceability);
  renderRewrite();
  renderHistory();
  updateWorkflowUi();
}

function renderInputRejected() {
  state.report = null;
  state.suppressingIssueId = null;
  state.decidingIssueId = null;
  state.analyzedSpecText = null;
  renderEmptyScore({ label: "Improper input", verdict: "IMPROPER INPUT", status: "rejected" });
  els.summaryText.textContent = "Write a real product requirement before running SpecLint.";
  els.rubricText.textContent = "No score generated. This input was rejected before analysis.";
  els.strictnessHelp.textContent = currentModeCopy();
  if (els.intentBadge) els.intentBadge.textContent = "Intent: rejected input";
  els.intentNarrative.className = "intent-narrative empty-state";
  els.intentNarrative.textContent = "No intent extracted.";
  els.intentGrid.className = "intent-grid empty-state";
  els.intentGrid.textContent = "IMPROPER INPUT";
  els.issueCount.textContent = "0 issues";
  els.issuesPanel?.classList.remove("has-blockers", "has-diagnostics");
  els.issuesList.className = "issue-list empty-state";
  els.issuesList.textContent = "IMPROPER INPUT";
  els.testsList.className = "test-list empty-state";
  els.testsList.textContent = "No tests generated.";
  els.traceList.className = "trace-list empty-state";
  els.traceList.textContent = "No traceability map generated.";
  els.rewriteBox.className = "rewrite-box empty-state";
  els.rewriteBox.textContent = "IMPROPER INPUT";
  renderHistory();
  renderSeverityCounts({});
  updateWorkflowUi();
}

function renderSeverityCounts(counts = {}) {
  els.criticalCount.textContent = counts.critical || 0;
  els.highCount.textContent = counts.high || 0;
  if (els.mediumCount) els.mediumCount.textContent = counts.medium || 0;
  if (els.lowCount) els.lowCount.textContent = counts.low || 0;
  renderSeverityFilterState();
}

function scoreStatus(score) {
  if (score < 50) return "low";
  if (score <= 80) return "medium";
  return "high";
}

function scoreStatusForReport(score, verdict) {
  if (verdict === "does_not_compile") return "low";
  return scoreStatus(score);
}

function prefersReducedMotion() {
  return Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)").matches);
}

function animateNumber(el, from, to, { duration = 600 } = {}) {
  if (!el) return;
  if (prefersReducedMotion() || from === to) {
    el.textContent = to;
    return;
  }
  const start = performance.now();
  const distance = to - from;
  window.cancelAnimationFrame(animateNumber.frame);
  const tick = (now) => {
    const progress = Math.min(1, (now - start) / duration);
    const eased = 1 - Math.pow(1 - progress, 3);
    el.textContent = Math.round(from + distance * eased);
    if (progress < 1) animateNumber.frame = window.requestAnimationFrame(tick);
  };
  animateNumber.frame = window.requestAnimationFrame(tick);
}

function renderScore(report, { animate = true } = {}) {
  const score = Math.max(0, Math.min(100, Number(report.score) || 0));
  const status = scoreStatusForReport(score, report.verdict);
  const previous = /^\d+$/.test(els.scoreValue.textContent) ? Number(els.scoreValue.textContent) : 0;
  els.scoreCard?.setAttribute("data-status", status);
  els.scoreLabel?.setAttribute("data-status", status);
  animateNumber(els.scoreValue, animate ? previous : score, score);
  els.scoreLabel.textContent = verdictLabel(report.verdict);
  els.verdictText.innerHTML = `
    <span class="hero-score">${score}/100</span>
    <span class="hero-verdict status-${status}">${escapeHtml(verdictLabel(report.verdict))}</span>
  `;
  updateScoreProgress(score, { animate });
}

function renderEmptyScore({ label = "No report", verdict = "Waiting for input", status = "waiting" } = {}) {
  window.cancelAnimationFrame(animateNumber.frame);
  els.scoreCard?.setAttribute("data-status", status);
  els.scoreLabel?.setAttribute("data-status", status);
  els.scoreValue.textContent = "--";
  els.scoreLabel.textContent = label;
  els.verdictText.textContent = verdict;
  updateScoreProgress(0, { animate: false });
}

function updateScoreProgress(score = 0, { animate = true } = {}) {
  const safeScore = Math.max(0, Math.min(100, Number(score) || 0));
  const status = scoreStatus(safeScore);
  if (els.scoreProgress) {
    window.cancelAnimationFrame(updateScoreProgress.frame);
    const from = animate && !prefersReducedMotion() ? Number(els.scoreProgress.value) || 0 : safeScore;
    els.scoreProgress.setAttribute("aria-valuenow", String(safeScore));
    els.scoreProgress.setAttribute("data-status", status);
    if (!animate || prefersReducedMotion() || from === safeScore) {
      els.scoreProgress.value = safeScore;
    } else {
      const start = performance.now();
      const distance = safeScore - from;
      const tick = (now) => {
        const progress = Math.min(1, (now - start) / 600);
        const eased = 1 - Math.pow(1 - progress, 3);
        els.scoreProgress.value = Math.round(from + distance * eased);
        if (progress < 1) updateScoreProgress.frame = window.requestAnimationFrame(tick);
      };
      updateScoreProgress.frame = window.requestAnimationFrame(tick);
    }
  }
  if (els.scoreGauge) {
    els.scoreGauge.style.setProperty("--score-angle", `${safeScore * 3.6}deg`);
    els.scoreGauge.setAttribute("data-status", status);
  }
}

function renderRubric(breakdown) {
  if (!breakdown) return;
  const weights = breakdown.weights || {};
  const penaltyText = breakdown.penalties.length
    ? breakdown.penalties
        .map((item) => `${item.count} ${item.severity} x ${item.weight}`)
        .join(" + ")
    : "no penalties";
  els.rubricText.textContent = `${breakdown.explanation} Weights: critical ${weights.critical}, high ${weights.high}, medium ${weights.medium}, low ${weights.low}. Current math: 100 - (${penaltyText}) x ${breakdown.strictness_multiplier} = ${state.report.score}.`;
}

function renderIntent(intent) {
  const actorText = intent.actors.length ? intent.actors.join(", ") : "an unspecified actor";
  const actionText = intent.actions.length ? intent.actions.join(", ") : "an unspecified action";
  const entityText = intent.entities.length ? intent.entities.join(", ") : "an unspecified object";
  const badgeActor = intent.actors[0] || "actor";
  const badgeAction = intent.actions[0] || "acts on";
  const badgeEntity = intent.entities[0] || "object";
  if (els.intentBadge) {
    els.intentBadge.textContent = `Intent: ${badgeActor} ${badgeAction} ${badgeEntity}`;
  }
  els.intentNarrative.className = "intent-narrative";
  els.intentNarrative.textContent = `SpecLint reads this as: ${actorText} can ${actionText} ${entityText}. Use this to spot missing relationships, not as final truth.`;

  const blocks = [
    ["Who", intent.actors, "Roles or people named in the spec."],
    ["Objects", intent.entities, "Things the feature changes or exposes."],
    ["Actions", intent.actions, "Verbs that need permission, failure, and test behavior."],
    ["States", intent.states, "Lifecycle labels that need transitions."],
    [
      "Explicit rules",
      intent.explicit_rules,
      "Hard rules use words like must, cannot, only, required, or not allowed. If this is empty, the spec is mostly soft intent.",
    ],
  ];
  els.intentGrid.className = "intent-grid";
  els.intentGrid.innerHTML = blocks
    .map(
      ([label, values, help]) => `
        <section class="intent-block">
          <h3>${label}</h3>
          <p>${escapeHtml(help)}</p>
          <div class="tag-row">${intentTags(values)}</div>
        </section>
      `,
    )
    .join("");
}

function renderIssues(issues) {
  const visibleIssues = openIssues(issues);
  const acceptedRisks = acceptedRiskRecords(issues);
  const decisions = decisionRecords(issues);
  const pendingReviews = pendingReviewRecords(issues);
  const acceptedCount = acceptedRisks.length;
  renderIssueFilterState();
  els.issueCount.textContent = `${visibleIssues.length} open${pendingReviews.length ? ` + ${pendingReviews.length} review` : ""}${decisions.length ? ` + ${decisions.length} decided` : ""}${acceptedCount ? ` + ${acceptedCount} accepted` : ""}`;
  const shouldOpenDrawer =
    visibleIssues.length > 0 ||
    state.issueFilter !== "action" ||
    pendingReviews.length > 0 ||
    decisions.length > 0 ||
    acceptedCount > 0;
  els.issuesPanel?.classList.toggle("has-blockers", visibleIssues.length > 0);
  els.issuesPanel?.classList.toggle("has-diagnostics", shouldOpenDrawer);
  if (!issues.length) {
    els.issuesList.className = "issue-list empty-state";
    els.issuesList.textContent = "No lint issues found.";
    return;
  }
  els.issuesList.className = "issue-list";
  const sections = [];
  let animationIndex = 0;
  if (state.issueFilter === "action" || state.issueFilter === "all") {
    sections.push(
      visibleIssues
        .map((issue) => {
          const markup = issueMarkupFor(issue, animationIndex);
          animationIndex += 1;
          return markup;
        })
        .join(""),
    );
  }
  if (state.issueFilter === "review" || state.issueFilter === "all") {
    sections.push(pendingReviewMarkup(pendingReviews, animationIndex));
    animationIndex += pendingReviews.length;
  }
  if (state.issueFilter === "all") {
    sections.push(decisionMarkup(decisions, animationIndex));
    animationIndex += decisions.length;
  }
  if (state.issueFilter === "accepted" || state.issueFilter === "all") {
    sections.push(acceptedRiskMarkup(acceptedRisks, animationIndex));
  }
  const markup = sections.join("");
  els.issuesList.innerHTML = markup || `<div class="empty-state">${emptyIssueFilterCopy()}</div>`;
}

function issueStyle(index) {
  return `style="--i: ${Number(index) || 0}"`;
}

function issueMarkupFor(issue, index = 0) {
  const existing = state.suppressions[issue.id] || {};
  const isSuppressing = state.suppressingIssueId === issue.id;
  const isDeciding = state.decidingIssueId === issue.id;
  return `
        <article class="issue-item" ${issueStyle(index)}>
          <div class="issue-topline">
            <div class="tag-row">
              <span class="severity-pill severity-${escapeHtml(issue.severity)}">${label(issue.severity)}</span>
              ${
                issue.base_severity
                  ? `<span class="tag context-tag">${label(issue.base_severity)} -> ${label(issue.severity)}</span>`
                  : ""
              }
              <span class="tag">${label(issue.type)}</span>
              ${issue.context_note ? `<span class="tag context-tag">${escapeHtml(issue.context_note)}</span>` : ""}
            </div>
            ${
              state.sharedReadOnly
                ? ""
                : `
                  <div class="issue-actions">
                    <button class="cta-button compact apply-fix" type="button" data-issue-id="${escapeHtml(issue.id)}">Fix</button>
                    <button class="cta-button compact decide-issue" type="button" data-issue-id="${escapeHtml(issue.id)}">Decide</button>
                    <button class="cta-button compact suppress-issue" type="button" data-issue-id="${escapeHtml(issue.id)}">Accept</button>
                  </div>
                `
            }
          </div>
          <h3>${escapeHtml(issue.title)}</h3>
          <div class="issue-grid">
            <span class="issue-label">Evidence</span>
            <p>${escapeHtml(issue.evidence)}</p>
            <span class="issue-label">Why it matters</span>
            <p>${escapeHtml(issue.why_it_matters)}</p>
            <span class="issue-label">Suggested fix</span>
            <p>${escapeHtml(issue.suggestion)}</p>
            <span class="issue-label">Question to answer</span>
            <p>${escapeHtml(issue.test_prompt)}</p>
          </div>
          ${
            isDeciding
              ? `
                <form class="decision-form" data-issue-id="${escapeHtml(issue.id)}">
                  <div>
                    <strong>Decide on this requirement</strong>
                    <p>Capture the product or security call that resolves this warning.</p>
                  </div>
                  <div class="decision-fields">
                    <label>
                      <span>Owner</span>
                      <input name="owner" maxlength="80" value="" placeholder="Decision owner" required />
                    </label>
                    <label class="decision-note">
                      <span>Decision</span>
                      <textarea name="decisionNote" maxlength="620" rows="3" placeholder="What did the team decide?" required></textarea>
                    </label>
                  </div>
                  <div class="button-row">
                    <button class="primary compact" type="submit">Save decision</button>
                    <button class="ghost-button compact cancel-decision" type="button">Cancel</button>
                  </div>
                </form>
              `
              : ""
          }
          ${
            isSuppressing
              ? `
                <form class="suppression-form" data-issue-id="${escapeHtml(issue.id)}">
                  <div>
                    <strong>Accept this risk</strong>
                    <p>Record why the team is choosing not to fix this warning right now.</p>
                  </div>
                  <div class="suppression-fields">
                    <label>
                      <span>Owner</span>
                      <input name="owner" maxlength="80" value="${escapeHtml(existing.owner || "")}" placeholder="Risk owner" required />
                    </label>
                    <label>
                      <span>Expires</span>
                      <input name="expiresAt" type="date" min="${todayIso()}" value="${escapeHtml(existing.expiresAt || "")}" required />
                    </label>
                    <label class="suppression-reason">
                      <span>Reason</span>
                      <textarea name="reason" maxlength="420" rows="3" placeholder="Why is this acceptable for now?" required>${escapeHtml(existing.reason || "")}</textarea>
                    </label>
                  </div>
                  <div class="button-row">
                    <button class="primary compact" type="submit">Save suppression</button>
                    <button class="ghost-button compact cancel-suppression" type="button">Cancel</button>
                  </div>
                </form>
              `
              : ""
          }
        </article>
      `;
}

function renderIssueFilterState() {
  const buttons = [...els.issueFilters];
  const activeIndex = Math.max(
    0,
    buttons.findIndex((button) => button.dataset.issueFilter === state.issueFilter),
  );
  const group = buttons[0]?.parentElement;
  group?.style.setProperty("--filter-count", String(buttons.length || 1));
  group?.style.setProperty("--filter-index", String(activeIndex));
  buttons.forEach((button) => {
    const active = button.dataset.issueFilter === state.issueFilter;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
  });
}

function renderSeverityFilterState() {
  els.severityToggles.forEach((button) => {
    const active = button.dataset.severityFilter === state.severityFilter;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
  });
}

function emptyIssueFilterCopy() {
  if (state.issueFilter === "accepted") return "No accepted risks for this run.";
  if (state.issueFilter === "review") return "No pending reviews for this run.";
  if (state.issueFilter === "all") return "No diagnostics in this view.";
  return "No action-required issues. Decisions, pending reviews, and accepted risks are still available in All.";
}

function ownerRow(record) {
  return record.owner ? `<span class="issue-label">Owner</span><p>${escapeHtml(record.owner)}</p>` : "";
}

function pendingReviewMarkup(records, startIndex = 0) {
  if (!records.length) return "";
  return `
    <section class="pending-review-group" aria-label="Pending reviews">
      <div class="accepted-risk-header">
        <div>
          <strong>Needs review</strong>
          <p>The warning text changed, so the prior decision needs a quick human check.</p>
        </div>
        <span class="count-pill">${records.length}</span>
      </div>
      ${records
        .map(
          ({ issue, kind, record }, index) => `
            <article class="issue-item pending-review" ${issueStyle(startIndex + index)}>
              <div class="issue-topline">
                <div class="tag-row">
                  <span class="severity-pill severity-${escapeHtml(issue.severity)}">${label(issue.severity)}</span>
                  ${
                    issue.base_severity
                      ? `<span class="tag context-tag">${label(issue.base_severity)} -> ${label(issue.severity)}</span>`
                      : ""
                  }
                  <span class="tag">${label(issue.type)}</span>
                  <span class="tag">Needs review</span>
                  <span class="tag">${kind === "decision" ? "Decision" : "Accepted risk"}</span>
                </div>
                ${
                  state.sharedReadOnly
                    ? ""
                    : `
                      <div class="issue-actions">
                        <button class="ghost-button compact reconfirm-review" type="button" data-review-kind="${escapeHtml(kind)}" data-issue-id="${escapeHtml(issue.id)}">Reconfirm</button>
                        <button class="ghost-button compact reopen-review" type="button" data-review-kind="${escapeHtml(kind)}" data-issue-id="${escapeHtml(issue.id)}">Reopen</button>
                      </div>
                    `
                }
              </div>
              <h3>${escapeHtml(issue.title)}</h3>
              <div class="issue-grid">
                ${ownerRow(record)}
                <span class="issue-label">Previous call</span>
                <p>${escapeHtml(kind === "decision" ? record.decisionNote : record.reason)}</p>
                <span class="issue-label">Current evidence</span>
                <p>${escapeHtml(record.evidenceSnapshot || issue.evidence)}</p>
              </div>
            </article>
          `,
        )
        .join("")}
    </section>
  `;
}

function acceptedRiskMarkup(records, startIndex = 0) {
  if (!records.length) return "";
  return `
    <section class="accepted-risk-group" aria-label="Accepted risks">
      <div class="accepted-risk-header">
        <div>
          <strong>Accepted risks</strong>
          <p>These warnings are documented decisions, not silent ignores.</p>
        </div>
        <span class="count-pill">${records.length}</span>
      </div>
      ${records
        .map(
          ({ issue, suppression }, index) => `
            <article class="issue-item accepted-risk" ${issueStyle(startIndex + index)}>
              <div class="issue-topline">
                <div class="tag-row">
                  <span class="severity-pill severity-${escapeHtml(issue.severity)}">${label(issue.severity)}</span>
                  ${
                    issue.base_severity
                      ? `<span class="tag context-tag">${label(issue.base_severity)} -> ${label(issue.severity)}</span>`
                      : ""
                  }
                  <span class="tag">${label(issue.type)}</span>
                  <span class="tag">Accepted risk</span>
                </div>
                ${
                  state.sharedReadOnly
                    ? ""
                    : `<button class="ghost-button compact restore-issue" type="button" data-issue-id="${escapeHtml(issue.id)}">Reopen</button>`
                }
              </div>
              <h3>${escapeHtml(issue.title)}</h3>
              <div class="issue-grid">
                ${ownerRow(suppression)}
                <span class="issue-label">Expires</span>
                <p>${escapeHtml(formatDate(suppression.expiresAt))}</p>
                <span class="issue-label">Reason</span>
                <p>${escapeHtml(suppression.reason)}</p>
              </div>
            </article>
          `,
        )
        .join("")}
    </section>
  `;
}

function decisionMarkup(records, startIndex = 0) {
  if (!records.length) return "";
  return `
    <section class="decision-group" aria-label="Requirements decisions">
      <div class="accepted-risk-header">
        <div>
          <strong>Requirements log</strong>
          <p>These warnings were resolved by an explicit product or security decision.</p>
        </div>
        <span class="count-pill">${records.length}</span>
      </div>
      ${records
        .map(
          ({ issue, decision }, index) => `
            <article class="issue-item decided-issue" ${issueStyle(startIndex + index)}>
              <div class="issue-topline">
                <div class="tag-row">
                  <span class="severity-pill severity-${escapeHtml(issue.severity)}">${label(issue.severity)}</span>
                  ${
                    issue.base_severity
                      ? `<span class="tag context-tag">${label(issue.base_severity)} -> ${label(issue.severity)}</span>`
                      : ""
                  }
                  <span class="tag">${label(issue.type)}</span>
                  <span class="tag">Decided</span>
                </div>
              </div>
              <h3>${escapeHtml(issue.title)}</h3>
              <div class="issue-grid">
                ${ownerRow(decision)}
                <span class="issue-label">Decision</span>
                <p>${escapeHtml(decision.decisionNote)}</p>
                <span class="issue-label">Evidence</span>
                <p>${escapeHtml(decision.evidenceSnapshot || issue.evidence)}</p>
              </div>
            </article>
          `,
        )
        .join("")}
    </section>
  `;
}

function renderCategoryGuide(categories = []) {
  if (!els.categoryGuide) return;
  if (!categories.length) {
    els.categoryGuide.className = "category-guide empty-state";
    els.categoryGuide.textContent = "Run analysis to see the lint categories.";
    return;
  }
  els.categoryGuide.className = "category-guide";
  els.categoryGuide.innerHTML = categories
    .map(
      (item) => `
        <article>
          <h3>${escapeHtml(item.label)}</h3>
          <p>${escapeHtml(item.checks_for)}</p>
        </article>
      `,
    )
    .join("");
}

function renderTests(tests) {
  if (!tests.length) {
    els.testsList.className = "test-list empty-state";
    els.testsList.textContent = "No tests generated.";
    return;
  }
  els.testsList.className = "test-list";
  els.testsList.innerHTML = tests
    .map(
      (test) => `
        <article class="test-item">
          <h3>${escapeHtml(test.name)}</h3>
          <p><strong>Given</strong> ${escapeHtml(test.given)}</p>
          <p><strong>When</strong> ${escapeHtml(test.when)}</p>
          <p><strong>Then</strong> ${escapeHtml(test.then)}</p>
          ${
            count(test.covers_issue_ids)
              ? `<div class="tag-row"><span class="tag">Covers ${count(test.covers_issue_ids)} lint issue${count(test.covers_issue_ids) === 1 ? "" : "s"}</span></div>`
              : ""
          }
        </article>
      `,
    )
    .join("");
}

function renderTrace(items) {
  if (!items.length) {
    els.traceList.className = "trace-list empty-state";
    els.traceList.textContent = "No traceability map generated.";
    return;
  }
  els.traceList.className = "trace-list";
  els.traceList.innerHTML = items
    .map(
      (item) => `
        <article class="trace-item">
          <h3>${escapeHtml(item.requirement)}</h3>
          <p><strong>Suggested tests:</strong> ${count(item.tests)}</p>
          <p><strong>Open questions:</strong> ${escapeHtml(item.open_questions.join(" | ") || "none")}</p>
        </article>
      `,
    )
    .join("");
}

function renderRewrite() {
  const report = state.report;
  if (!report?.rewritten_spec) {
    els.rewriteBox.className = "rewrite-box empty-state";
    els.rewriteBox.textContent = "Run analysis to generate a tighter version.";
    return;
  }
  els.formattedButton.classList.toggle("active", state.rewriteView === "formatted");
  els.diffButton.classList.toggle("active", state.rewriteView === "diff");
  els.rewriteBox.className = `rewrite-box ${state.rewriteView === "diff" ? "diff-box" : "markdown-doc"}`;
  if (state.rewriteView === "diff") {
    els.rewriteBox.innerHTML = renderDiff(els.specInput.value, report.rewritten_spec);
  } else {
    els.rewriteBox.innerHTML = renderMarkdown(report.rewritten_spec);
  }
}

function renderMarkdown(markdown) {
  const lines = markdown.split("\n");
  let html = "";
  let inList = false;
  for (const line of lines) {
    const heading = line.match(/^(#{1,6}) (.*)$/);
    if (heading) {
      if (inList) {
        html += "</ul>";
        inList = false;
      }
      const tag = heading[1].length === 1 ? "h3" : "h4";
      html += `<${tag}>${escapeHtml(heading[2])}</${tag}>`;
    } else if (line.startsWith("- ")) {
      if (!inList) {
        html += "<ul>";
        inList = true;
      }
      html += `<li>${escapeHtml(line.slice(2))}</li>`;
    } else if (line.trim()) {
      if (inList) {
        html += "</ul>";
        inList = false;
      }
      html += `<p>${escapeHtml(line)}</p>`;
    }
  }
  if (inList) html += "</ul>";
  return html;
}

function renderDiff(original, rewritten) {
  const originalLines = original.split("\n").map((line) => line.trim()).filter(Boolean);
  const rewrittenLines = rewritten.split("\n").map((line) => line.trim()).filter(Boolean);
  const originalSet = new Set(originalLines);
  const rewrittenSet = new Set(rewrittenLines);
  const removed = originalLines
    .filter((line) => !rewrittenSet.has(line))
    .map((line) => `<div class="diff-line removed">- ${escapeHtml(line)}</div>`)
    .join("");
  const added = rewrittenLines
    .filter((line) => !originalSet.has(line))
    .map((line) => `<div class="diff-line added">+ ${escapeHtml(line)}</div>`)
    .join("");
  return removed + added || `<div class="empty-state">No text changes detected.</div>`;
}

function renderHistory() {
  const emptyCopy = "No saved runs yet.";
  if (!state.history.length) {
    if (els.historyList) {
      els.historyList.className = "history-list empty-state";
      els.historyList.textContent = emptyCopy;
    }
    if (els.sidebarHistory) {
      els.sidebarHistory.className = "sidebar-history empty-state";
      els.sidebarHistory.textContent = emptyCopy;
    }
    return;
  }
  const sidebarMarkup = state.history
    .map(
      (run, index) => `
        <button class="sidebar-history-item" type="button" data-index="${index}">
          <strong>${escapeHtml(run.title || "Untitled spec")}</strong>
          <span>${escapeHtml(run.score ?? "--")}/100 &middot; ${escapeHtml(run.at || "saved")}</span>
        </button>
      `,
    )
    .join("");
  const detailMarkup = state.history
    .map((run, index) => {
      const delta = Number(run.delta) || 0;
      const deltaMarkup = delta
        ? `<small class="score-delta ${delta > 0 ? "positive" : "negative"}">${delta > 0 ? "+" : ""}${delta} from previous</small>`
        : `<small class="score-delta">baseline</small>`;
      return `
        <button class="history-item" type="button" data-index="${index}">
          <span>${escapeHtml(run.at || "saved")}</span>
          <strong>${escapeHtml(run.score ?? "--")}/100</strong>
          <small>${escapeHtml(run.title || "Untitled spec")}</small>
          <small>${Number(run.issueCount) || 0} blocker${run.issueCount === 1 ? "" : "s"}</small>
          ${deltaMarkup}
        </button>
      `;
    })
    .join("");
  if (els.sidebarHistory) {
    els.sidebarHistory.className = "sidebar-history";
    els.sidebarHistory.innerHTML = sidebarMarkup;
  }
  if (els.historyList) {
    els.historyList.className = "history-list";
    els.historyList.innerHTML = detailMarkup;
  }
}

function restoreHistoryRun(index) {
  const run = state.history[Number(index)];
  if (!run) return;
  els.titleInput.value = run.title || "Untitled spec";
  els.specInput.value = run.specText || "";
  els.strictnessSelect.value = run.strictness || "balanced";
  els.domainSelect.value = run.domain || "general";
  setRiskOverlays(run.riskOverlays || []);
  state.sourceSpecText = run.specText || null;
  state.preserveSourceForNextRun = false;
  state.analyzedSpecText = null;
  els.strictnessHelp.textContent = currentModeCopy();
  syncOverlayToggleState();
  toast("Restored run. Re-running analysis.");
  analyze({ recordHistory: false, focusResult: false }).catch((error) => toast(error.message));
}

function resetWorkspace({ focus = true } = {}) {
  leaveSharedView();
  state.report = null;
  state.sourceSpecText = null;
  state.preserveSourceForNextRun = false;
  state.analyzedSpecText = null;
  state.suppressingIssueId = null;
  state.decidingIssueId = null;
  els.titleInput.value = "Untitled spec";
  els.specInput.value = "";
  renderEmptyScore({ label: "No report", verdict: "Waiting for input", status: "waiting" });
  els.summaryText.textContent = "Paste a product spec and run SpecLint.";
  if (els.intentBadge) els.intentBadge.textContent = "Intent: waiting for draft";
  els.rubricText.textContent = "Score is out of 100. Penalties appear here after analysis.";
  els.strictnessHelp.textContent = currentModeCopy();
  renderSeverityCounts({});
  els.issuesPanel?.classList.remove("has-blockers", "has-diagnostics");
  els.issueCount.textContent = "0 issues";
  els.issuesList.className = "issue-list empty-state";
  els.issuesList.textContent = "No issues yet.";
  els.intentNarrative.className = "intent-narrative empty-state";
  els.intentNarrative.textContent = "No intent extracted yet.";
  els.intentGrid.className = "intent-grid empty-state";
  els.intentGrid.textContent = "No intent extracted yet.";
  els.testsList.className = "test-list empty-state";
  els.testsList.textContent = "No tests generated yet.";
  els.traceList.className = "trace-list empty-state";
  els.traceList.textContent = "No traceability map yet.";
  els.rewriteBox.className = "rewrite-box empty-state";
  els.rewriteBox.textContent = "Run analysis to generate a tighter version.";
  renderHistory();
  updateWorkflowUi();
  if (focus) els.specInput.focus();
}

function applyIssueFix(issueId) {
  if (readOnlyBlocked()) return;
  const issue = state.report?.issues.find((item) => item.id === issueId);
  if (!issue) return;
  const line = `- ${issue.suggestion}`;
  if (els.specInput.value.includes(issue.suggestion)) {
    toast("That fix is already in the draft.");
    return;
  }
  const divider = els.specInput.value.includes("Clarifications to add:")
    ? ""
    : "\n\nClarifications to add:";
  const nextDraft = `${els.specInput.value.trim()}${divider}\n${line}`;
  const selectionStart = Math.max(0, nextDraft.length - line.length);
  els.specInput.value = nextDraft;
  els.editorPanel?.scrollIntoView({ behavior: "smooth", block: "start" });
  els.specInput.focus();
  els.specInput.selectionStart = selectionStart;
  els.specInput.selectionEnd = nextDraft.length;
  els.specInput.scrollTop = els.specInput.scrollHeight;
  toast("Fix added. Re-run SpecLint to check it.");
}

function openSuppressionForm(issueId) {
  if (readOnlyBlocked()) return;
  if (!state.report?.issues.some((issue) => issue.id === issueId)) return;
  state.suppressingIssueId = issueId;
  state.decidingIssueId = null;
  renderReport();
}

function cancelSuppressionForm() {
  state.suppressingIssueId = null;
  renderReport();
}

function openDecisionForm(issueId) {
  if (readOnlyBlocked()) return;
  if (!state.report?.issues.some((issue) => issue.id === issueId)) return;
  state.decidingIssueId = issueId;
  state.suppressingIssueId = null;
  renderReport();
}

function cancelDecisionForm() {
  state.decidingIssueId = null;
  renderReport();
}

async function saveDecision(issueId, form) {
  if (readOnlyBlocked()) return;
  const formData = new FormData(form);
  const owner = String(formData.get("owner") || "").trim();
  const decisionNote = String(formData.get("decisionNote") || "").trim();
  if (!owner || !decisionNote) {
    toast("Owner and decision are required.");
    return;
  }
  const issue = state.report?.issues.find((item) => item.id === issueId);
  if (!issue) return;
  const localRecord = {
    owner,
    decisionNote,
    title: issue.title,
    type: issue.type,
    severity: issue.severity,
    evidenceSnapshot: issue.evidence,
    createdAt: new Date().toISOString(),
    status: "decided",
  };
  let backendLogged = false;
  if (state.report?.spec_version_id) {
    try {
      const remoteRecord = await api("/api/decisions", {
        method: "POST",
        body: JSON.stringify({
          spec_version_id: state.report.spec_version_id,
          issue_id: issue.id,
          issue_type: issue.type,
          severity: issue.severity,
          issue_title: issue.title,
          evidence_snapshot: issue.evidence,
          owner,
          decision_note: decisionNote,
          created_by: owner,
        }),
      });
      applyDecisionRecord(remoteRecord);
      backendLogged = true;
    } catch {
      state.decisions[issueId] = localRecord;
    }
  } else {
    state.decisions[issueId] = localRecord;
  }
  state.decidingIssueId = null;
  storeDecisions();
  renderReport();
  toast(backendLogged ? "Decision saved to requirements log." : "Decision saved locally.");
}

async function saveSuppression(issueId, form) {
  if (readOnlyBlocked()) return;
  const formData = new FormData(form);
  const owner = String(formData.get("owner") || "").trim();
  const reason = String(formData.get("reason") || "").trim();
  const expiresAt = String(formData.get("expiresAt") || "").trim();
  if (!owner || !reason || !expiresAt) {
    toast("Owner, reason, and expiry are required.");
    return;
  }
  if (expiresAt < todayIso()) {
    toast("Choose an expiry date that has not passed.");
    return;
  }
  const issue = state.report?.issues.find((item) => item.id === issueId);
  if (!issue) return;
  const localRecord = {
    owner,
    reason,
    expiresAt,
    title: issue.title,
    type: issue.type,
    severity: issue.severity,
    evidenceSnapshot: issue.evidence,
    acceptedAt: new Date().toISOString(),
    status: "active",
  };
  let backendLogged = false;
  if (state.report?.spec_version_id) {
    try {
      const remoteRecord = await api("/api/suppressions", {
        method: "POST",
        body: JSON.stringify({
          spec_version_id: state.report.spec_version_id,
          issue_id: issue.id,
          issue_type: issue.type,
          severity: issue.severity,
          issue_title: issue.title,
          evidence_snapshot: issue.evidence,
          owner,
          reason,
          expires_at: expiresAt,
          created_by: owner,
        }),
      });
      applySuppressionRecord(remoteRecord);
      backendLogged = true;
    } catch {
      state.suppressions[issueId] = localRecord;
    }
  } else {
    state.suppressions[issueId] = localRecord;
  }
  state.suppressingIssueId = null;
  storeSuppressions();
  renderReport();
  toast(backendLogged ? "Risk accepted and logged." : "Risk accepted locally.");
}

async function restoreIssue(issueId) {
  if (readOnlyBlocked()) return;
  const suppression = state.suppressions[issueId];
  if (!suppression) return;
  if (suppression.suppressionId) {
    try {
      await api(`/api/suppressions/${encodeURIComponent(suppression.suppressionId)}/reopen`, {
        method: "PATCH",
        body: JSON.stringify({
          reopened_by: suppression.owner || "Unknown",
          reopened_reason: "Reopened from the SpecLint report.",
        }),
      });
    } catch (error) {
      // 404: the server restarted without this record, so only this browser's copy is left to reopen.
      if (error.status !== 404) {
        toast(error.message || "Could not reopen this warning.");
        return;
      }
    }
  }
  delete state.suppressions[issueId];
  storeSuppressions();
  renderReport();
  toast("Warning reopened.");
}

async function reconfirmReview(kind, issueId) {
  if (readOnlyBlocked()) return;
  const isDecision = kind === "decision";
  const records = isDecision ? state.decisions : state.suppressions;
  const record = records[issueId];
  if (!record) return;
  const recordId = isDecision ? record.decisionId : record.suppressionId;
  let onServer = false;
  if (recordId) {
    try {
      const remoteRecord = await api(`/api/${isDecision ? "decisions" : "suppressions"}/${encodeURIComponent(recordId)}/reconfirm`, {
        method: "PATCH",
        body: JSON.stringify({
          reviewed_by: record.owner || "Unknown",
          review_note: "Reconfirmed from the SpecLint report.",
        }),
      });
      (isDecision ? applyDecisionRecord : applySuppressionRecord)(remoteRecord);
      onServer = true;
    } catch (error) {
      if (error.status !== 404) throw error;
    }
  }
  if (!onServer) {
    records[issueId] = { ...record, decisionId: null, suppressionId: null, status: isDecision ? "decided" : "active" };
  }
  (isDecision ? storeDecisions : storeSuppressions)();
  renderReport();
  toast(onServer ? "Review reconfirmed." : "Reconfirmed in this browser.");
}

async function reopenReview(kind, issueId) {
  if (readOnlyBlocked()) return;
  if (kind === "decision") {
    await reopenDecision(issueId);
    return;
  }
  await restoreIssue(issueId);
}

async function reopenDecision(issueId) {
  if (readOnlyBlocked()) return;
  const decision = state.decisions[issueId];
  if (!decision) return;
  if (decision.decisionId) {
    try {
      await api(`/api/decisions/${encodeURIComponent(decision.decisionId)}/reopen`, {
        method: "PATCH",
        body: JSON.stringify({
          reopened_by: decision.owner || "Unknown",
          reopened_reason: "Reopened from the SpecLint report.",
        }),
      });
    } catch (error) {
      if (error.status !== 404) {
        toast(error.message || "Could not reopen this decision.");
        return;
      }
    }
  }
  delete state.decisions[issueId];
  storeDecisions();
  renderReport();
  toast("Decision reopened.");
}

function useRewrite({ rerun = false } = {}) {
  if (readOnlyBlocked()) return;
  if (!state.report?.rewritten_spec) {
    toast("Run analysis first.");
    return;
  }
  state.sourceSpecText = state.sourceSpecText || els.specInput.value.trim();
  state.preserveSourceForNextRun = true;
  els.specInput.value = state.report.rewritten_spec;
  els.titleInput.value = state.report.title;
  toast(rerun ? "Using rewrite and re-running." : "Rewrite moved into the editor.");
  updateWorkflowUi();
  if (rerun) analyze().catch((error) => toast(error.message));
}

function byOwner(record) {
  return record.owner ? ` by ${record.owner}` : "";
}

function reportMarkdown() {
  const report = state.report;
  if (!report) return "";
  const issues = openIssues(report.issues)
    .map((issue) => `- [${issue.severity}] ${issue.title}: ${issue.suggestion}`)
    .join("\n");
  const acceptedRisks = acceptedRiskRecords(report.issues)
    .map(
      ({ issue, suppression }) =>
        `- [${issue.severity}] ${issue.title}: accepted${byOwner(suppression)} until ${suppression.expiresAt}. Reason: ${suppression.reason}`,
    )
    .join("\n");
  const decisions = decisionRecords(report.issues)
    .map(
      ({ issue, decision }) =>
        `- [${issue.severity}] ${issue.title}: decided${byOwner(decision)}. Decision: ${decision.decisionNote}`,
    )
    .join("\n");
  const pendingReviews = pendingReviewRecords(report.issues)
    .map(
      ({ issue, kind, record }) =>
        `- [${issue.severity}] ${issue.title}: ${kind === "decision" ? "decision" : "accepted risk"} needs review${byOwner(record)}.`,
    )
    .join("\n");
  const tests = report.acceptance_tests
    .map((test) => `- ${test.name}: Given ${test.given}, when ${test.when}, then ${test.then}.`)
    .join("\n");
  return `# ${report.title}\n\nScore: ${report.score}/100 - ${verdictLabel(report.verdict)}\n\n${report.summary}\n\n## Open Issues\n${issues || "None"}\n\n## Pending Reviews\n${pendingReviews || "None"}\n\n## Requirements Decisions\n${decisions || "None"}\n\n## Accepted Risks\n${acceptedRisks || "None"}\n\n## Acceptance Tests\n${tests || "None"}\n\n## Rewritten Spec\n${report.rewritten_spec}\n`;
}

function downloadMarkdown() {
  if (!state.report) {
    toast("Run analysis first.");
    return;
  }
  const blob = new Blob([reportMarkdown()], { type: "text/markdown" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `${state.report.title.toLowerCase().replace(/[^a-z0-9]+/g, "-") || "speclint-report"}.md`;
  anchor.click();
  URL.revokeObjectURL(url);
}

async function copyShareLink() {
  const hasReport = Boolean(state.report);
  const payload = {
    version: 1,
    title: els.titleInput.value,
    spec: els.specInput.value,
    strictness: els.strictnessSelect.value,
    domain: els.domainSelect.value,
    riskOverlays: selectedRiskOverlays(),
    ...(hasReport ? sharedReport() : {}),
  };
  const address = `#${hasReport ? "analysis" : "spec"}=${encodeHashPayload(payload)}`;
  try {
    await navigator.clipboard.writeText(`${location.origin}${location.pathname}${address}`);
    toast(hasReport ? "Read-only link copied. It includes the spec and your decisions, without names." : "Draft share link copied.");
  } catch {
    history.replaceState(null, "", address);
    toast(hasReport ? "Read-only analysis link is in the address bar." : "Draft share link is in the address bar.");
  }
}

// Only what the reader of this one report needs: no names, no record IDs, nothing from other specs.
function sharedReport() {
  const { spec_version_id: _, ...report } = state.report;
  const suppressions = {};
  const decisions = {};
  for (const { id } of report.issues) {
    const suppression = activeSuppression(id) || pendingSuppression(id);
    const decision = activeDecision(id) || pendingDecision(id);
    if (suppression) suppressions[id] = { reason: suppression.reason, expiresAt: suppression.expiresAt, status: suppression.status || "active" };
    if (decision) decisions[id] = { decisionNote: decision.decisionNote, status: decision.status || "decided" };
  }
  return { report, suppressions, decisions, sharedAt: new Date().toISOString() };
}

function encodeHashPayload(payload) {
  const json = JSON.stringify(payload);
  const bytes = new TextEncoder().encode(json);
  let binary = "";
  bytes.forEach((byte) => {
    binary += String.fromCharCode(byte);
  });
  return btoa(binary).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
}

function decodeHashPayload(value) {
  try {
    const padded = value.replaceAll("-", "+").replaceAll("_", "/").padEnd(Math.ceil(value.length / 4) * 4, "=");
    const binary = atob(padded);
    const bytes = Uint8Array.from(binary, (char) => char.charCodeAt(0));
    return JSON.parse(new TextDecoder().decode(bytes));
  } catch {
    return JSON.parse(decodeURIComponent(value));
  }
}

// Anyone can write a link, so nothing in it is trusted: keep only known fields, with the types the page expects.
const asText = (value, limit = 13000) => (typeof value === "string" ? value.slice(0, limit) : "");
const asNumber = (value) => (Number.isFinite(value) ? value : 0);
const asList = (value) => (Array.isArray(value) ? value.slice(0, 500) : []);
const asTexts = (value) => asList(value).filter((item) => typeof item === "string");
const asObjects = (value) => asList(value).filter((item) => item && typeof item === "object");
const oneOf = (value, allowed, fallback) => (allowed.includes(value) ? value : fallback);
const pickTexts = (item, names) => Object.fromEntries(names.map((name) => [name, asText(item[name])]));

const SEVERITIES = ["critical", "high", "medium", "low"];
const VERDICTS = ["compiles", "compiles_with_warnings", "does_not_compile"];
const DOMAINS = ["general", "fintech", "health", "ecommerce", "internal_tooling"];
const ISSUE_ID = /^issue_[0-9a-f]{10}$/;

function cleanReport(report) {
  if (!report || !Array.isArray(report.issues) || !Number.isFinite(report.score) || !VERDICTS.includes(report.verdict)) return null;
  const breakdown = report.score_breakdown || {};
  const intent = report.intent || {};
  return {
    ...pickTexts(report, ["title", "summary", "rewritten_spec"]),
    score: Math.max(0, Math.min(100, Math.round(report.score))),
    verdict: report.verdict,
    issues: asObjects(report.issues)
      .filter((issue) => ISSUE_ID.test(issue.id))
      .map((issue) => ({
        ...pickTexts(issue, ["id", "type", "title", "evidence", "why_it_matters", "suggestion", "test_prompt", "context_note"]),
        severity: oneOf(issue.severity, SEVERITIES, "medium"),
        base_severity: oneOf(issue.base_severity, SEVERITIES, null),
      })),
    score_breakdown: {
      explanation: asText(breakdown.explanation),
      strictness_multiplier: asNumber(breakdown.strictness_multiplier),
      weights: Object.fromEntries(SEVERITIES.map((severity) => [severity, asNumber(breakdown.weights?.[severity])])),
      penalties: asObjects(breakdown.penalties).map((item) => ({
        severity: oneOf(item.severity, SEVERITIES, "medium"),
        count: asNumber(item.count),
        weight: asNumber(item.weight),
      })),
    },
    intent: Object.fromEntries(["actors", "entities", "actions", "states", "explicit_rules"].map((name) => [name, asTexts(intent[name])])),
    category_docs: asObjects(report.category_docs).map((item) => pickTexts(item, ["label", "checks_for"])),
    acceptance_tests: asObjects(report.acceptance_tests).map((test) => ({
      ...pickTexts(test, ["name", "given", "when", "then"]),
      covers_issue_ids: asTexts(test.covers_issue_ids),
    })),
    traceability: asObjects(report.traceability).map((item) => ({
      requirement: asText(item.requirement),
      tests: asTexts(item.tests),
      open_questions: asTexts(item.open_questions),
    })),
  };
}

function cleanRecords(records, issues, statuses) {
  const clean = {};
  for (const { id } of issues) {
    const record = records && Object.hasOwn(records, id) ? records[id] : null;
    if (!record || typeof record !== "object") continue;
    clean[id] = {
      ...pickTexts(record, ["owner", "reason", "decisionNote"]),
      expiresAt: /^\d{4}-\d{2}-\d{2}$/.test(record.expiresAt) ? record.expiresAt : "",
      status: oneOf(record.status, statuses, statuses[0]),
    };
  }
  return clean;
}

function applySharedControls(payload) {
  els.titleInput.value = asText(payload.title, 140) || "Untitled spec";
  els.specInput.value = asText(payload.spec);
  state.sourceSpecText = els.specInput.value || null;
  els.strictnessSelect.value = oneOf(payload.strictness, Object.keys(strictnessCopy), "balanced");
  els.domainSelect.value = oneOf(payload.domain, DOMAINS, "general");
  setRiskOverlays(asTexts(payload.riskOverlays));
  els.strictnessHelp.textContent = currentModeCopy();
}

function enterSharedReadOnlyView(payload) {
  const report = cleanReport(payload?.report);
  if (!report) return false;
  state.ownRecords ??= { suppressions: state.suppressions, decisions: state.decisions };
  state.sharedReadOnly = true;
  state.report = report;
  state.suppressions = cleanRecords(payload.suppressions, report.issues, ["active", "pending_review"]);
  state.decisions = cleanRecords(payload.decisions, report.issues, ["decided", "pending_review"]);
  applySharedControls(payload);
  state.analyzedSpecText = currentSpecText();
  document.body.classList.add("is-shared-view");
  renderReport();
  updateWorkflowUi();
  return true;
}

// Starting other work gives visitors their own records back; the ones from the link are dropped.
function leaveSharedView() {
  if (!state.sharedReadOnly) return;
  state.sharedReadOnly = false;
  state.suppressions = state.ownRecords.suppressions;
  state.decisions = state.ownRecords.decisions;
  state.ownRecords = null;
  document.body.classList.remove("is-shared-view");
  history.replaceState(null, "", location.pathname);
}

function loadFromHash() {
  const [, kind, value] = location.hash.match(/^#(analysis|spec)=(.*)$/) || [];
  if (!kind) return false;
  try {
    const payload = decodeHashPayload(value);
    if (kind === "analysis" && enterSharedReadOnlyView(payload)) return kind;
    if (kind === "spec" && asText(payload.spec)) {
      applySharedControls(payload);
      return kind;
    }
  } catch {
    // Not a link this page made.
  }
  toast("This share link is damaged, so the example is shown instead.");
  return false;
}

els.specForm.addEventListener("submit", (event) => {
  event.preventDefault();
  runPrimaryAction();
});

els.analyzeButton.addEventListener("click", () => {
  runPrimaryAction();
});

els.newSpecButton?.addEventListener("click", () => {
  resetWorkspace();
});

els.clearButton.addEventListener("click", () => {
  resetWorkspace();
});

els.strictnessSelect.addEventListener("change", () => {
  els.strictnessHelp.textContent = currentModeCopy();
});

els.domainSelect?.addEventListener("change", () => {
  els.strictnessHelp.textContent = currentModeCopy();
});

els.riskOverlayInputs.forEach((input) => {
  input.addEventListener("change", () => {
    syncOverlayToggleState();
    els.strictnessHelp.textContent = currentModeCopy();
    if (state.report) renderReport();
  });
});

els.specInput.addEventListener("focus", () => {
  document.body.classList.add("focus-mode");
});

els.specInput.addEventListener("input", () => {
  if (document.activeElement === els.specInput) document.body.classList.add("focus-mode");
  updateWorkflowUi();
});

els.specInput.addEventListener("blur", () => {
  document.body.classList.remove("focus-mode");
});

els.themeToggle?.addEventListener("click", () => {
  setTheme(currentTheme() === "dark" ? "light" : "dark");
});

els.issueFilters.forEach((button) => {
  button.addEventListener("click", () => {
    state.issueFilter = button.dataset.issueFilter || "action";
    renderReport();
  });
});

els.severityToggles.forEach((button) => {
  button.addEventListener("click", () => {
    const nextFilter = button.dataset.severityFilter || "all";
    state.severityFilter = state.severityFilter === nextFilter ? "all" : nextFilter;
    if (state.issueFilter !== "action") state.issueFilter = "action";
    renderSeverityFilterState();
    renderReport();
  });
});

els.exampleSelect.addEventListener("change", () => {
  const index = Number(els.exampleSelect.value);
  const example = state.examples[index];
  if (!example) return;
  els.titleInput.value = example.title;
  els.specInput.value = example.spec_text;
  state.sourceSpecText = example.spec_text;
  analyze().catch((error) => toast(error.message));
});

els.issuesList.addEventListener("click", (event) => {
  const applyButton = event.target.closest(".apply-fix");
  if (applyButton) {
    applyIssueFix(applyButton.dataset.issueId);
    return;
  }
  const suppressButton = event.target.closest(".suppress-issue");
  if (suppressButton) {
    openSuppressionForm(suppressButton.dataset.issueId);
    return;
  }
  const decideButton = event.target.closest(".decide-issue");
  if (decideButton) {
    openDecisionForm(decideButton.dataset.issueId);
    return;
  }
  const restoreButton = event.target.closest(".restore-issue");
  if (restoreButton) {
    restoreIssue(restoreButton.dataset.issueId).catch((error) => toast(error.message));
    return;
  }
  const reconfirmButton = event.target.closest(".reconfirm-review");
  if (reconfirmButton) {
    reconfirmReview(reconfirmButton.dataset.reviewKind, reconfirmButton.dataset.issueId).catch((error) =>
      toast(error.message),
    );
    return;
  }
  const reopenReviewButton = event.target.closest(".reopen-review");
  if (reopenReviewButton) {
    reopenReview(reopenReviewButton.dataset.reviewKind, reopenReviewButton.dataset.issueId).catch((error) =>
      toast(error.message),
    );
    return;
  }
  if (event.target.closest(".cancel-suppression")) {
    cancelSuppressionForm();
    return;
  }
  if (event.target.closest(".cancel-decision")) {
    cancelDecisionForm();
  }
});

els.issuesList.addEventListener("submit", (event) => {
  const suppressionForm = event.target.closest(".suppression-form");
  const decisionForm = event.target.closest(".decision-form");
  const form = suppressionForm || decisionForm;
  if (!form) return;
  event.preventDefault();
  if (decisionForm) {
    saveDecision(form.dataset.issueId, form).catch((error) => toast(error.message));
  } else {
    saveSuppression(form.dataset.issueId, form).catch((error) => toast(error.message));
  }
});

els.formattedButton.addEventListener("click", () => {
  state.rewriteView = "formatted";
  renderRewrite();
});

els.diffButton.addEventListener("click", () => {
  state.rewriteView = "diff";
  renderRewrite();
});

els.useRewriteButton.addEventListener("click", () => useRewrite({ rerun: true }));

els.copyRewriteButton.addEventListener("click", async () => {
  if (!state.report?.rewritten_spec) {
    toast("Run analysis first.");
    return;
  }
  await navigator.clipboard.writeText(state.report.rewritten_spec);
  toast("Rewritten spec copied.");
});

els.downloadButton.addEventListener("click", downloadMarkdown);
els.shareButton.addEventListener("click", () => copyShareLink().catch((error) => toast(error.message)));

function handleHistoryClick(event) {
  const button = event.target.closest(".history-item");
  const sidebarButton = event.target.closest(".sidebar-history-item");
  const target = button || sidebarButton;
  if (!target) return;
  restoreHistoryRun(target.dataset.index);
}

els.historyList?.addEventListener("click", handleHistoryClick);
els.sidebarHistory?.addEventListener("click", handleHistoryClick);

const storedTheme = getStoredTheme();
setTheme(storedTheme || currentTheme() || systemTheme(), { persist: Boolean(storedTheme) });
syncOverlayToggleState();
renderSeverityFilterState();
updateWorkflowUi();
renderHistory();

const themePreference = window.matchMedia?.("(prefers-color-scheme: dark)");
themePreference?.addEventListener?.("change", (event) => {
  if (!getStoredTheme()) setTheme(event.matches ? "dark" : "light", { persist: false });
});

loadExamples()
  .then(() => {
    const loaded = loadFromHash();
    if (loaded === "analysis") return null;
    return analyze({ recordHistory: loaded === "spec", focusResult: false });
  })
  .catch((error) => toast(error.message));
