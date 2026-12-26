const SUPPRESSIONS_STORAGE_KEY = "speclint-suppressions";
const DECISIONS_STORAGE_KEY = "speclint-decisions";
const RUN_HISTORY_STORAGE_KEY = "speclint-run-history";
const WORKSPACE_STORAGE_KEY = "speclint-workspace";
const IDEA_STORAGE_KEY = "speclint-idea"; // written by landing.js
const WORKSPACE_KEY = /^[0-9a-f]{64}$/;
const THEME_STORAGE_KEY = "speclint-stone-theme";
const API_BASE_URL = (window.SPECLINT_CONFIG?.apiBaseUrl || "").replace(/\/$/, "");
const SHORTEST_SPEC = 20;
const LONGEST_SPEC = 12000;
const LONGEST_REWRITE = 12100; // a rewrite of the longest spec has to fit back in
const SAMPLE = window.SPECLINT_SAMPLE; // written by scripts/build_sample.py
const SAY_WAKING_AFTER_MS = 1000; // a server that is up answers sooner than this
const SLOW_RUN_MS = 4000;
const STOP_WAITING_AFTER_MS = 90000;
const KNOCK_AGAIN_MS = 2000;
const KNOCK_LIMIT_MS = 30000;
let sessionWorkspaceKey = null;

const state = {
  report: null,
  examples: SAMPLE.examples,
  history: loadHistory(),
  suppressions: loadSuppressions(),
  decisions: loadDecisions(),
  suppressingIssueId: null,
  decidingIssueId: null,
  issueFilter: "action",
  openIssueId: null, // the one issue that is open; its sentence is marked in the spec
  replaced: null, // what Clear, an example, Restore or the rewrite replaced, until the next edit or analysis
  tab: "tests",
  rewriteView: "formatted",
  source: null, // a sentence a tab pointed at; marked instead of the open issue's
  sourceSpecText: null,
  preserveSourceForNextRun: false,
  analyzedSpecText: null,
  analysisRequestId: 0,
  sharedReadOnly: false,
  ownRecords: null,
  checking: false,
  typed: null, // the text as it was last typed, or null once it was checked or replaced
  waking: false, // the visitor has been told the server is starting
  retry: null, // how to run again what could not be run
  work: 0, // goes up when the visitor clears their work
};

const server = { awake: false, waking: null, timer: 0 };

const strictnessCopy = {
  lenient: "Lenient takes a quarter off every penalty.",
  balanced: "Balanced uses the full penalties.",
  ruthless: "Ruthless adds a fifth to every penalty, and also flags a spec that has no firm rule in it.",
};

const TABS = ["tests", "rewrite", "trace", "history"];

const els = {
  titleInput: document.querySelector("#titleInput"),
  specInput: document.querySelector("#specInput"),
  spec: document.querySelector(".spec"),
  specMarks: document.querySelector("#specMarks"),
  specForm: document.querySelector("#specForm"),
  editorStatus: document.querySelector("#editorStatus"),
  analyzeButton: document.querySelector("#analyzeButton"),
  clearButton: document.querySelector("#clearButton"),
  exampleSelect: document.querySelector("#exampleSelect"),
  strictnessSelect: document.querySelector("#strictnessSelect"),
  domainSelect: document.querySelector("#domainSelect"),
  contextButton: document.querySelector("#contextButton"),
  contextPanel: document.querySelector("#contextPanel"),
  riskOverlayInputs: document.querySelectorAll("[name='riskOverlay']"),
  header: document.querySelector("header"),
  main: document.querySelector("main"),
  results: document.querySelector("#results"),
  noResults: document.querySelector("#noResults"),
  report: document.querySelector("#report"),
  scoreValue: document.querySelector("#scoreValue"),
  settledText: document.querySelector("#settledText"),
  settledHint: document.querySelector("#settledHint"),
  scoreHint: document.querySelector("#scoreHint"),
  wholeReading: document.querySelector("#wholeReading"),
  verdictText: document.querySelector("#verdictText"),
  sampleNote: document.querySelector("#sampleNote"),
  summaryText: document.querySelector("#summaryText"),
  shortText: document.querySelector("#shortText"),
  ledger: document.querySelector("#ledger"),
  rubricText: document.querySelector("#rubricText"),
  strictnessHelp: document.querySelector("#strictnessHelp"),
  categoryGuide: document.querySelector("#categoryGuide"),
  readAs: document.querySelector("#readAs"),
  issuesHeading: document.querySelector("#issuesHeading"),
  issueCount: document.querySelector("#issueCount"),
  staleNote: document.querySelector("#staleNote"),
  issueFilter: document.querySelector("#issueFilter"),
  filterLabel: document.querySelector("#filterLabel"),
  issuesList: document.querySelector("#issuesList"),
  worthChecking: document.querySelector("#worthChecking"),
  worthSummary: document.querySelector("#worthSummary"),
  worthList: document.querySelector("#worthList"),
  details: document.querySelector("#details"),
  intentGrid: document.querySelector("#intentGrid"),
  testsList: document.querySelector("#testsList"),
  rewriteBox: document.querySelector("#rewriteBox"),
  traceList: document.querySelector("#traceList"),
  tabs: document.querySelector("#tabs"),
  testsNote: document.querySelector("#testsNote"),
  copyTestsButton: document.querySelector("#copyTestsButton"),
  rewriteNote: document.querySelector("#rewriteNote"),
  rewriteTools: document.querySelector("#rewriteTools"),
  historyList: document.querySelector("#historyList"),
  formattedButton: document.querySelector("#formattedButton"),
  diffButton: document.querySelector("#diffButton"),
  useRewriteButton: document.querySelector("#useRewriteButton"),
  copyRewriteButton: document.querySelector("#copyRewriteButton"),
  shareButton: document.querySelector("#shareButton"),
  downloadButton: document.querySelector("#downloadButton"),
  themeToggle: document.querySelector("#themeToggle"),
  clearWorkButton: document.querySelector("#clearWorkButton"),
  clearWorkDialog: document.querySelector("#clearWorkDialog"),
  toast: document.querySelector("#toast"),
  announcer: document.querySelector("#announcer"),
};

// Theme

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

function currentTheme() {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

function setTheme(theme, { persist = true } = {}) {
  const nextTheme = theme === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = nextTheme;
  if (persist) storeTheme(nextTheme);
  const action = `Switch to ${nextTheme === "dark" ? "light" : "dark"} theme`;
  els.themeToggle.setAttribute("aria-label", action);
  els.themeToggle.setAttribute("title", action);
}

// What this browser remembers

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
    toast("Saved until you close this page. This browser blocks storage.");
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
    // Storage is blocked. The list still works until the page is closed.
  }
}

function storeDecisions() {
  if (state.sharedReadOnly) return;
  try {
    window.localStorage.setItem(DECISIONS_STORAGE_KEY, JSON.stringify(state.decisions));
  } catch {
    toast("Saved until you close this page. This browser blocks storage.");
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

// The server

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

// Once the visitor has cleared their work, nothing may follow from an answer to an older request.
async function api(path, options) {
  const { work } = state;
  const answer = await request(path, options).then((value) => () => value, (error) => () => { throw error; });
  return work === state.work ? answer() : new Promise(() => {});
}

async function request(path, options = {}) {
  const headers = { "Content-Type": "application/json" };
  if (/^\/api\/(?:analyze|decisions|suppressions)\b/.test(path)) headers["X-SpecLint-Workspace"] = workspaceKey();
  const response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const error = new Error(typeof payload.detail === "string" ? payload.detail : `Request failed: ${response.status}`);
    error.status = response.status;
    error.retryAfter = Number(payload.retry_after) || 60;
    throw error;
  }
  return response.json();
}

// A sleeping free server holds the first request, or refuses it, until it has started. This asks until it answers.
// Every call starts the 90 seconds again, so they count from the last time someone began to wait.
function wake() {
  window.clearTimeout(server.timer);
  server.waking ??= new Promise((resolve) => {
    server.end = (awake) => {
      window.clearTimeout(server.timer);
      server.awake = awake;
      server.waking = null;
      server.end = null;
      resolve(awake);
    };
    knock(server.end);
  });
  server.timer = window.setTimeout(() => server.end?.(false), STOP_WAITING_AFTER_MS);
  return server.waking;
}

async function knock(end) {
  const isUp = await answers();
  if (server.end !== end) return; // nobody waits for this any more
  if (isUp) end(true);
  else window.setTimeout(() => server.end === end && knock(end), KNOCK_AGAIN_MS);
}

// No extra headers, so the browser needs no permission request first: a sleeping server would refuse that.
async function answers() {
  const limit = new AbortController();
  const timer = window.setTimeout(() => limit.abort(), KNOCK_LIMIT_MS);
  try {
    const response = await fetch(`${API_BASE_URL}/api/health`, { signal: limit.signal });
    return response.ok && (await response.json()).app === "SpecLint";
  } catch {
    return false;
  } finally {
    window.clearTimeout(timer);
  }
}

function isAsleep(error) {
  return !error.status || [502, 503, 504].includes(error.status);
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

// Text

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
  toast.timer = window.setTimeout(() => els.toast.classList.remove("show"), 2800);
}

// The API's own names stay as they are. "Nearly there" is only said once no serious gap is open, and "No gaps found"
// when there are none, not even small ones.
function verdictLabel({ verdict, issues }) {
  if (verdict === "does_not_compile") return "Still a lot to decide";
  if (rowsShown("action").some(({ issue }) => isSerious(issue))) return "Not ready yet";
  return verdict === "compiles" && !issues.length ? "No gaps found" : "Nearly there";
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

function sentenceCase(value) {
  const text = humanize(value);
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function plural(number, noun) {
  return `${number} ${noun}${number === 1 ? "" : "s"}`;
}

// The editor

function selectedRiskOverlays() {
  return [...els.riskOverlayInputs].filter((input) => input.checked).map((input) => input.value);
}

function setRiskOverlays(overlays = []) {
  const selected = new Set(overlays);
  els.riskOverlayInputs.forEach((input) => {
    input.checked = selected.has(input.value);
  });
  renderContextButton();
}

// The closed panel still says how many of its settings were changed.
function renderContextButton() {
  const chosen = selectedRiskOverlays().length + (els.strictnessSelect.value !== "balanced") + (els.domainSelect.value !== "general");
  els.contextButton.textContent = chosen ? `Context (${chosen})` : "Context";
  els.contextButton.classList.toggle("in-use", chosen > 0);
}

function toggleContext() {
  els.contextPanel.hidden = !els.contextPanel.hidden;
  els.contextButton.setAttribute("aria-expanded", String(!els.contextPanel.hidden));
  revealMark();
}

function currentSpecText() {
  return els.specInput.value.trim();
}

function renderExamples() {
  els.exampleSelect.innerHTML =
    `<option value="">Your own idea</option>` +
    state.examples
      .map((example, index) => `<option value="${index}">${escapeHtml(example.title)}</option>`)
      .join("");
  renderExampleChoice();
}

// The menu names an example only while its text is in the editor.
function renderExampleChoice() {
  const index = state.examples.findIndex((example) => example.spec_text === els.specInput.value);
  els.exampleSelect.value = index < 0 ? "" : String(index);
}

function showStatus(title, text = "", canRetry = false) {
  const retryButton = canRetry ? `<button class="btn btn-main" type="button" data-retry>Retry</button>` : "";
  const undoButton = state.replaced ? `<button class="btn" type="button" data-undo>Undo</button>` : "";
  els.editorStatus.innerHTML = `<p><strong>${escapeHtml(title)}</strong> ${escapeHtml(text)}</p>${undoButton}${retryButton}`;
  els.editorStatus.hidden = false;
}

function hideStatus() {
  els.editorStatus.hidden = true;
  els.editorStatus.innerHTML = "";
}

// The message goes in the editor. The last results stay where they are.
function showProblem(title, text, canRetry = false) {
  const shown = isSample() ? "The results shown are the sample." : "The results shown are from your last run.";
  showStatus(title, state.report ? `${text} ${shown}` : text, canRetry);
  if (!state.report) renderNoResults();
}

const problems = {
  empty: ["Nothing to check yet", "Describe your idea, or pick an example above."],
  unclear: [
    "This doesn't read as a requirement yet",
    'Say who does what. For example: "Students can rate canteen meals from 1 to 5 stars."',
  ],
  unreachable: ["Can't reach the analyzer", "Your text is safe here. Check your connection, then try again.", true],
  offline: ["You're offline", "Your text is safe here. Try again when you're connected.", true],
  asleep: ["The analyzer isn't answering", "Your text is safe here. It may still be starting.", true],
  broken: ["The analyzer hit a problem", "Your text is safe here. Try again in a moment."],
};

function problemWith(specText) {
  if (!specText) return problems.empty;
  if (specText.length < SHORTEST_SPEC) return problems.unclear;
  if (specText.length > LONGEST_REWRITE) {
    return [
      "This is too long",
      `It has ${specText.length.toLocaleString("en")} characters and the limit is ${LONGEST_SPEC.toLocaleString("en")}. Check one feature at a time.`,
    ];
  }
  return null;
}

function problemFrom(error) {
  if (!error.status) return problems.unreachable;
  if (error.status === 429) return ["You've reached the limit for now", `Your text is safe here. Try again in ${plural(error.retryAfter, "second")}.`, true];
  if (error.status === 422) return problems.unclear;
  if (error.status === 413) return ["This is too large", "Check one feature at a time."];
  return problems.broken;
}

// `slowAfter` is how long a run may take before the page says that the server is starting.
function setAnalyzing(isAnalyzing, slowAfter = SLOW_RUN_MS) {
  els.results.setAttribute("aria-busy", String(isAnalyzing));
  els.analyzeButton.textContent = isAnalyzing ? "Checking" : "Check it";
  state.checking = isAnalyzing;
  if (!state.report) renderNoResults();
  window.clearTimeout(setAnalyzing.timer);
  state.waking = false;
  if (isAnalyzing) setAnalyzing.timer = window.setTimeout(showWaking, slowAfter);
}

function showWaking() {
  state.waking = true;
  showStatus("Waking the analyzer, this can take about a minute", "Your text stays here and is checked as soon as it's ready.");
}

function readOnlyBlocked() {
  if (!state.sharedReadOnly) return false;
  toast("This shared report is read-only.");
  return true;
}

function runPrimaryAction() {
  if (state.sharedReadOnly) toast("This is your own copy now.");
  return analyze();
}

// Only when the verdict is off screen, such as below the editor on a phone.
// After a replacement the way back has to be in view too: there, that is just above the results.
function showResults(withUndo = false) {
  const topOf = (element) => element.getBoundingClientRect().top;
  const target = withUndo && topOf(els.editorStatus) < topOf(els.results) ? els.editorStatus : els.results;
  if (topOf(target) >= coveredByHeader() && topOf(els.results) <= window.innerHeight * 0.6) return;
  target.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "start" });
}

// The header stays at the top of the window, so what is behind it can't be seen.
function coveredByHeader() {
  return Math.max(0, els.header.getBoundingClientRect().bottom);
}

function prefersReducedMotion() {
  return Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)").matches);
}

async function analyze(options = {}) {
  const { recordHistory = true, focusResult = true, replaced = "", isSecondTry = false } = options;
  leaveSharedView();
  state.retry = options;
  const title = els.titleInput.value.trim() || "Untitled idea";
  const specText = currentSpecText();
  const problem = problemWith(specText);
  const requestId = ++state.analysisRequestId; // also drops the answer to any run still going
  if (specText && !replaced) state.replaced = null;
  if (problem) {
    setAnalyzing(false);
    showProblem(...problem);
    return undefined;
  }
  if (!state.preserveSourceForNextRun) {
    state.sourceSpecText = specText;
  }
  const request = {
    title,
    spec_text: specText,
    source_spec_text: state.sourceSpecText,
    strictness: els.strictnessSelect.value,
    domain: els.domainSelect.value,
    risk_overlays: selectedRiskOverlays(),
  };
  const showDone = () => (replaced && state.replaced ? showStatus(replaced) : hideStatus());
  showDone();
  renderExampleChoice();
  if (!server.awake) {
    setAnalyzing(true, SAY_WAKING_AFTER_MS);
    const isOffline = navigator.onLine === false;
    const awake = !isOffline && (await wake());
    if (requestId !== state.analysisRequestId) return undefined;
    setAnalyzing(false);
    if (awake) return analyze(options); // reads the editor again, so nothing typed meanwhile is lost
    showProblem(...(isOffline ? problems.offline : problems.asleep));
    return undefined;
  }
  setAnalyzing(true);
  try {
    const report = await api("/api/analyze", { method: "POST", body: JSON.stringify(request) });
    if (requestId !== state.analysisRequestId) return undefined;
    await Promise.all([hydrateSuppressions(report), hydrateDecisions(report)]);
    if (requestId !== state.analysisRequestId) return undefined;
    state.report = report;
    if (recordHistory) addHistory(report, specText);
    state.analyzedSpecText = specText;
    if (specText === currentSpecText()) state.typed = null;
    state.source = null;
    state.decidingIssueId = null;
    state.suppressingIssueId = null;
    openWorstIssue();
    showDone();
    renderReport();
    els.announcer.textContent = `${issueCountText()}. Score: ${report.score} out of 100.`;
    if (focusResult) showResults(Boolean(replaced));
  } catch (error) {
    if (requestId !== state.analysisRequestId) return undefined;
    if (isAsleep(error) && !isSecondTry) {
      server.awake = false;
      return analyze({ ...options, isSecondTry: true });
    }
    showProblem(...problemFrom(error));
  } finally {
    if (requestId === state.analysisRequestId) {
      state.preserveSourceForNextRun = false;
      setAnalyzing(false);
    }
  }
  return undefined;
}

function retry() {
  return analyze({ ...state.retry, isSecondTry: false });
}

// A changed setting only means something as a new result.
function onSettingChange() {
  renderContextButton();
  if (state.report) analyze({ focusResult: false });
}

function onSpecInput() {
  if (state.report) hideStatus();
  forgetReplaced();
  state.source = null;
  holdHeight();
  renderStale();
  renderMarks();
  renderExampleChoice();
  const problem = problemWith(currentSpecText());
  if (problem && currentSpecText().length > LONGEST_REWRITE) showProblem(...problem);
  else if (state.waking) showWaking();
}

function onTitleInput() {
  forgetReplaced();
  if (state.waking) showWaking();
}

function forgetReplaced() {
  if (!state.replaced) return;
  state.replaced = null;
  hideStatus();
}

function addHistory(report, specText) {
  const previous = state.history[0];
  const title = report.title || els.titleInput.value.trim() || "Untitled idea";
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

// The box is as tall as its text. While someone types it only grows, so that nothing moves back and forth under their
// hands. It fits the text again when that is checked or replaced.
function holdHeight() {
  state.typed = els.specInput.value;
  els.spec.style.setProperty("--held", `${els.spec.offsetHeight}px`);
}

// The spec with one issue's sentence marked. It sits behind the transparent text of the editor.
function renderMarks() {
  const text = els.specInput.value;
  if (text !== state.typed) els.spec.style.setProperty("--held", "0px");
  const issue = [...(state.report?.issues || []), ...(state.report?.worth_checking || [])].find((item) => item.id === state.openIssueId);
  const spans = state.source ? sentenceSpans(text, [state.source]) : issue ? sentenceSpans(text, issue.evidence_quotes || []) : [];
  let html = "";
  let from = 0;
  for (const [start, end] of spans) {
    html += `${escapeHtml(text.slice(from, start))}<mark class="${state.source ? "source" : escapeHtml(issue.severity)}">${escapeHtml(text.slice(start, end))}</mark>`;
    from = end;
  }
  els.specMarks.innerHTML = `${html}${escapeHtml(text.slice(from))}\n`;
  els.specMarks.scrollTop = els.specInput.scrollTop;
}

// Quotes have their spaces tidied and long ones end in "...", so match word by word.
function sentenceSpans(text, quotes) {
  const spans = [];
  for (const quote of quotes) {
    const words = quote.replace(/\.\.\.$/, "").trim().split(/\s+/).filter(Boolean);
    if (!words.length) continue;
    const pattern = words.map((word) => word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("\\s+");
    const match = new RegExp(pattern).exec(text);
    if (match) spans.push([match.index, match.index + match[0].length]);
  }
  spans.sort((one, two) => one[0] - two[0]);
  return spans.filter(([start], index) => index === 0 || start >= spans[index - 1][1]);
}

// Scrolls inside the editor only, never the page.
function revealMark() {
  const mark = els.specMarks.querySelector("mark");
  if (!mark) return;
  const top = mark.offsetTop;
  const bottom = top + mark.offsetHeight;
  const view = els.specInput;
  if (top < view.scrollTop || bottom > view.scrollTop + view.clientHeight) {
    view.scrollTop = Math.max(0, top - view.clientHeight / 3);
  }
  els.specMarks.scrollTop = view.scrollTop;
}

// The results

function renderReport() {
  const report = state.report;
  if (!report) return;
  // The first result settles in. Later ones change in place.
  els.report.classList.toggle("arriving", els.report.hidden && !isSample());
  els.noResults.hidden = true;
  els.report.hidden = false;
  els.scoreValue.textContent = String(report.score);
  els.verdictText.textContent = verdictLabel(report);
  els.sampleNote.hidden = !isSample();
  els.summaryText.textContent = summaryText(report);
  renderSettled(report.issues);
  renderLedger(report);
  renderCategoryGuide(report.category_docs);
  renderReading(report.reading);
  renderIssues();
  renderStale();
  renderMarks();
  revealMark();
  renderTabs();
  releasePlace();
}

// The page opens with a finished report, so there is something to read while the server wakes.
function showSample() {
  state.report = SAMPLE.report;
  state.sourceSpecText = currentSpecText();
  state.analyzedSpecText = currentSpecText();
  openWorstIssue();
  renderReport();
}

function isSample() {
  return state.report === SAMPLE.report;
}

const isSerious = (issue) => ["critical", "high"].includes(issue.severity);

// What the headline's number means. Once something is settled, this counts what is left.
function summaryText({ summary, issues, reading }) {
  const left = rowsShown("action").map(({ issue }) => issue);
  const serious = left.filter(isSerious).length;
  if (!issues.length) return reading?.actor || reading?.object ? "" : summary; // the text may not have been understood
  if (left.length === issues.length) return seriousText(serious, left.length);
  if (!left.length) return "Every issue is decided or accepted. The spec itself still has the gaps.";
  if (serious) return `${plural(serious, "serious gap")} still open.`;
  const settled = issues.filter(isSerious).length;
  const smaller = `${plural(left.length, settled ? "smaller issue" : "issue")} still open.`;
  return settled ? `${settled === 1 ? "The serious gap is" : "The serious gaps are"} settled. ${smaller}` : smaller;
}

function seriousText(serious, all) {
  if (!serious) return all === 1 ? "It isn't a serious one." : "None of them is serious.";
  if (serious === all) return all === 1 ? "It's a serious one." : "All of them are serious.";
  return serious === 1 ? "1 is serious, and it comes first." : `${serious} are serious, and they come first.`;
}

// The score belongs to the spec, so a decision is shown next to it and never changes it.
function renderSettled(issues) {
  const decided = decisionRecords(issues).length;
  const accepted = acceptedRiskRecords(issues).length;
  const parts = [decided && `${decided} decided`, accepted && `${accepted} accepted`].filter(Boolean);
  els.settledText.hidden = !parts.length;
  els.settledText.textContent = parts.join(", ");
  els.verdictText.hidden = parts.length > 0 || !issues.length; // it describes the text, not what was decided since
  for (const hint of [els.settledHint, els.scoreHint]) {
    hint.hidden = !parts.length || state.sharedReadOnly;
    hint.textContent = "Add the answer to the spec to raise the score.";
  }
  els.shortText.textContent = shortText(els.settledText.textContent);
}

// On a phone the verdict and the summary share one line, so that the first issue is close to the headline.
function shortText(settled) {
  const { issues } = state.report;
  const left = rowsShown("action").map(({ issue }) => issue);
  const serious = left.filter(isSerious).length;
  let says = `${verdictLabel(state.report)}, ${serious || "none"} serious.`;
  if (settled) says = `${settled}, ${serious ? plural(serious, "serious gap") : plural(left.length, "smaller gap")} open.`;
  if (settled && !left.length) says = `${settled}, but the spec still has the gaps.`;
  return [isSample() && "Sample.", issues.length && says].filter(Boolean).join(" ");
}

function renderNoResults() {
  els.report.hidden = true;
  els.noResults.hidden = false;
  els.noResults.classList.toggle("waiting", state.checking);
  els.noResults.innerHTML = state.checking
    ? `<h2>Checking your idea</h2><ul class="ghosts" aria-hidden="true"><li></li><li></li><li></li><li></li></ul>`
    : `<h2>${currentSpecText() ? "Not checked yet" : "Nothing here yet"}</h2>
      <p>${currentSpecText() ? "Press Check it" : "Describe your idea or pick an example, then press Check it"}. You'll see what is still undecided, and the sentence behind each question.</p>`;
}

function renderLedger(report) {
  const { penalties = [], strictness_multiplier: multiplier, weights } = report.score_breakdown;
  const points = (value) => Number((value * multiplier).toFixed(1));
  const lost = penalties.map((item) => ({ ...item, points: points(item.count * item.weight) }));
  els.ledger.innerHTML = `
    <div class="bar" aria-hidden="true">
      ${report.score ? `<i class="left" style="--points: ${Number(report.score)}"></i>` : ""}${lost
        .map((item) => `<i class="${escapeHtml(item.severity)}" style="--points: ${item.points}"></i>`)
        .join("")}
    </div>
    <ul>
      <li class="left"><span><b>${Number(report.score)}</b> of 100</span></li>
      ${lost.map((item) => `<li class="${escapeHtml(item.severity)}"><span>${Number(item.count)} ${label(item.severity)} <b>&minus;${item.points}</b></span></li>`).join("")}
    </ul>
  `;
  els.rubricText.textContent = `Every spec starts at 100. Each critical issue takes off ${points(weights.critical)} points, high ${points(weights.high)}, medium ${points(weights.medium)} and low ${points(weights.low)}. The score stops at 0. Decided and accepted issues still count, because the spec itself hasn't changed.`;
  els.strictnessHelp.textContent = strictnessCopy[els.strictnessSelect.value] || "";
}

const THEN = `<svg width="14" height="10" viewBox="0 0 14 10" aria-hidden="true"><path d="M1 5h11M8.5 1.5L12 5 8.5 8.5" fill="none" stroke="currentColor" stroke-width="1.5" /></svg><span class="hidden-label"> then </span>`;

function renderReading(reading) {
  const parts = reading ? [reading.actor, reading.action, reading.object].filter(Boolean).map(escapeHtml) : [];
  const line = parts.length ? `<span>Read as:</span> ${parts.join(THEN)}` : "";
  const doubt = reading && !reading.certain ? escapeHtml(reading.note || "This spec was hard to read, so check that this is what you meant.") : "";
  const note = doubt && `<span>${doubt}</span>`;
  els.readAs.hidden = !line && !note;
  const whole = [line, note].filter(Boolean).join(line && note ? ". " : "");
  els.readAs.innerHTML = note ? `<span class="wide">${whole}</span><span class="narrow">${shortNote(parts, doubt)}</span>` : whole;
  // A phone may cut this line short, so it has the whole of it next to the score.
  els.wholeReading.innerHTML = whole;
  els.wholeReading.hidden = !note && parts.join("").length < 24;
}

// The same doubt in one line, for a phone.
function shortNote(parts, note) {
  if (parts.length === 3) return `Is this right? ${parts.join(THEN)}`;
  return parts.length ? note : "No clear action found, so this may miss things.";
}

function renderStale() {
  els.staleNote.hidden = !(state.report && state.analyzedSpecText !== currentSpecText());
}

function issueCountText() {
  const open = rowsShown("action").length;
  if (open) return `${plural(open, "thing")} to decide`;
  return state.report.issues.length ? "Nothing left to decide" : "No gaps found";
}

// A decision whose sentence has changed is open again, and comes first.
function rowsShown(filter) {
  const issues = state.report?.issues || [];
  const changed = pendingReviewRecords(issues).map(({ issue, kind, record }) => ({ issue, kind, record, status: "changed" }));
  const open = [...changed, ...openIssues(issues).map((issue) => ({ issue, status: "open" }))];
  const decided = decisionRecords(issues).map(({ issue, decision }) => ({ issue, kind: "decision", record: decision, status: "settled" }));
  const accepted = acceptedRiskRecords(issues).map(({ issue, suppression }) => ({ issue, kind: "suppression", record: suppression, status: "settled" }));
  return { action: open, decided, accepted, all: [...open, ...decided, ...accepted] }[filter] || open;
}

const filterNames = { action: "Open", decided: "Decided", accepted: "Accepted", all: "All" };

function openWorstIssue() {
  state.openIssueId = rowsShown(state.issueFilter)[0]?.issue.id || null;
}

// After a decision or another filter, the open issue may have left the list.
function keepOneOpen() {
  const shown = [...rowsShown(state.issueFilter).map(({ issue }) => issue), ...(state.report?.worth_checking || [])];
  if (!shown.some((issue) => issue.id === state.openIssueId)) openWorstIssue();
}

function renderIssues() {
  const rows = rowsShown(state.issueFilter);
  els.issueCount.textContent = issueCountText();
  els.issueFilter.innerHTML = Object.entries(filterNames)
    .map(([value, name]) => `<option value="${value}"${value === state.issueFilter ? " selected" : ""}>${name} (${rowsShown(value).length})</option>`)
    .join("");
  els.issuesList.innerHTML = rows.map(issueMarkup).join("") || `<li class="none">${emptyListText()}</li>`;
  els.filterLabel.hidden = !state.report.issues.length;
  const unsure = state.report.worth_checking || [];
  els.worthChecking.hidden = !unsure.length;
  els.worthSummary.innerHTML = `${plural(unsure.length, "thing")} worth checking <span>(not scored)</span>`;
  els.worthList.innerHTML = unsure.map((issue) => issueMarkup({ issue, status: "unsure" })).join("");
}

function emptyListText() {
  if (!state.report.issues.length) {
    return "None of the checks found a gap. They follow fixed rules, so have someone who knows the feature read the spec too.";
  }
  if (state.issueFilter === "decided") return "Nothing decided yet. Use Decide on an issue to record what your team chose.";
  if (state.issueFilter === "accepted") return "No accepted risks yet. Use Accept on an issue you have chosen not to fix.";
  return "Every issue has been decided or accepted.";
}

// A closed row is a title and nothing else. The sentence, the question and what to do with it are inside.
function issueMarkup({ issue, kind, record, status }) {
  const id = escapeHtml(issue.id);
  const open = state.openIssueId === issue.id;
  const quotes = issue.evidence_quotes?.length ? issue.evidence_quotes : [issue.evidence];
  const note = rowNote(kind, status);
  return `
    <li class="issue ${status === "unsure" ? "" : escapeHtml(issue.severity)}">
      <button class="issue-row" type="button" aria-expanded="${open}" aria-controls="more-${id}" data-toggle="${id}">
        <span class="name"><b>${escapeHtml(issue.title)}</b>${note ? ` <span class="note">${note}</span>` : ""}</span>
        ${status === "unsure" ? "" : `<span class="severity">${escapeHtml(sentenceCase(issue.severity))}</span>`}
      </button>
      <div class="more" id="more-${id}"${open ? "" : " hidden"}>
        <p class="quote">${quotes.filter(Boolean).map((quote) => `<mark>${escapeHtml(quote)}</mark>`).join(" ")}</p>
        ${definitions([...(record ? recordRows(kind, record, status) : []), ...detailRows(issue)])}
        ${formMarkup(issue, status) || actionsMarkup({ issue, kind, status })}
      </div>
    </li>
  `;
}

// Only where a row could be taken for an ordinary open issue.
function rowNote(kind, status) {
  if (status === "changed") return "Sentence changed";
  if (status !== "settled" || state.issueFilter !== "all") return "";
  return kind === "decision" ? "Decided" : "Accepted";
}

function formMarkup(issue, status) {
  if (status !== "open") return "";
  if (state.decidingIssueId === issue.id) return decisionForm(issue);
  return state.suppressingIssueId === issue.id ? suppressionForm(issue) : "";
}

function detailRows(issue) {
  const inForm = state.decidingIssueId === issue.id; // the form already asks the question
  return [
    inForm ? [] : ["To decide", issue.to_decide],
    ["Why", issue.why_it_matters],
    issue.base_severity ? ["Severity", `${sentenceCase(issue.severity)} here, usually ${humanize(issue.base_severity)}. ${issue.context_note || ""}`] : [],
  ];
}

function recordRows(kind, record, status) {
  const isDecision = kind === "decision";
  return [
    status === "changed" ? ["Check", `The sentence has changed since this was ${isDecision ? "decided" : "accepted"}. Does it still hold?`] : [],
    [isDecision ? "Decided" : "Accepted", isDecision ? record.decisionNote : record.reason],
    ["By", record.owner],
    isDecision ? [] : ["Until", formatDate(record.expiresAt)],
  ];
}

function definitions(rows) {
  return `<dl>${rows
    .filter(([, text]) => text)
    .map(([name, text]) => `<dt>${name}</dt><dd${name === "To decide" ? ` class="ask-first"` : ""}>${escapeHtml(text)}</dd>`)
    .join("")}</dl>`;
}

function actionsMarkup({ issue, kind, status }) {
  if (state.sharedReadOnly || status === "unsure") return "";
  const button = (action, name, main = false) =>
    `<button class="btn${main ? " btn-main" : ""}" type="button" data-action="${action}" data-kind="${escapeHtml(kind || "")}" data-issue-id="${escapeHtml(issue.id)}" aria-label="${name}: ${escapeHtml(issue.title)}">${name}</button>`;
  const buttons = {
    open: [button("fix", "Fix", true), button("decide", "Decide"), button("accept", "Accept")],
    changed: [button("reconfirm", "Reconfirm", true), button("reopen", "Reopen")],
    settled: [button("reopen", "Reopen")],
  }[status];
  return `<div class="actions">${buttons.join("")}</div>`;
}

// The landing page says that ideas aren't saved on the server. This is where a sentence of one can be.
const KEPT = `<small>Your name, your note and the sentence it's about are saved on our server and deleted 30 days after the last change.</small>`;

function decisionForm(issue) {
  return `
    <form class="settle decision-form" data-issue-id="${escapeHtml(issue.id)}">
      <p>${escapeHtml(issue.to_decide || "What did you decide?")}</p>
      <label><span>Decision</span><textarea name="decisionNote" maxlength="620" required></textarea></label>
      <label><span>Decided by</span><input name="owner" maxlength="80" autocomplete="off" required /></label>
      ${KEPT}
      <div>
        <button class="btn btn-main" type="submit">Save decision</button>
        <button class="btn" type="button" data-action="cancel" data-issue-id="${escapeHtml(issue.id)}">Cancel</button>
      </div>
    </form>
  `;
}

function suppressionForm(issue) {
  return `
    <form class="settle suppression-form" data-issue-id="${escapeHtml(issue.id)}">
      <label><span>Why is this fine to leave for now?</span><textarea name="reason" maxlength="420" required></textarea></label>
      <div>
        <label><span>Accepted by</span><input name="owner" maxlength="80" autocomplete="off" required /></label>
        <label><span>Until</span><input name="expiresAt" type="date" min="${todayIso()}" required /></label>
      </div>
      ${KEPT}
      <div>
        <button class="btn btn-main" type="submit">Accept risk</button>
        <button class="btn" type="button" data-action="cancel" data-issue-id="${escapeHtml(issue.id)}">Cancel</button>
      </div>
    </form>
  `;
}

// Opens one row and closes the last one, in place, so the list keeps its focus and anything typed in a form.
function toggleIssue(button) {
  const id = button.dataset.toggle;
  const last = state.openIssueId;
  state.openIssueId = last === id ? null : id;
  state.source = null;
  slide([...document.querySelectorAll(".issue"), els.worthChecking], () => {
    const { top } = button.getBoundingClientRect();
    if (last) showIssue(last, false);
    if (state.openIssueId) showIssue(id, true);
    // Closing a row above would pull this one away from the pointer, so scroll by as much.
    window.scrollBy({ top: button.getBoundingClientRect().top - top, behavior: "instant" });
  });
  renderMarks();
  revealMark();
}

// At the top of the page there is nothing left to scroll, so whatever still moves slides there instead of jumping.
function slide(rows, change) {
  const before = rows.map((row) => row.getBoundingClientRect().top);
  change();
  rows.forEach((row, index) => {
    const moved = before[index] - row.getBoundingClientRect().top;
    if (Math.abs(moved) < 1 || prefersReducedMotion()) return;
    row.animate?.([{ transform: `translateY(${moved}px)` }, { transform: "none" }], { duration: 160, easing: "ease-out" });
  });
}

function showIssue(id, open) {
  document.querySelector(`[data-toggle="${id}"]`)?.setAttribute("aria-expanded", String(open));
  const more = document.querySelector(`[id="more-${id}"]`);
  if (!more) return;
  more.hidden = !open;
  more.classList.toggle("opening", open);
}

function focusAction(action, issueId) {
  els.issuesList.querySelector(`[data-action="${action}"][data-issue-id="${issueId}"]`)?.focus();
}

// The tabs under the results

const MOST_TESTS = 60; // the server lists no more than this
const CHECK_FIRST = (what) => `Check an idea to see ${what}.`;

function renderTabs() {
  const { report } = state;
  if (report || state.history.length) els.details.hidden = false;
  for (const element of [els.shareButton, els.downloadButton, els.rewriteTools]) element.hidden = !report;
  document.querySelector("#tab-history").hidden = state.sharedReadOnly;
  if (state.sharedReadOnly && state.tab === "history") state.tab = "tests";
  showTab();
  renderTests(report);
  renderRewrite();
  renderIntent(report?.intent);
  renderTrace(report);
  renderHistory();
}

function showTab() {
  for (const name of TABS) {
    const tab = document.querySelector(`#tab-${name}`);
    tab.setAttribute("aria-selected", String(name === state.tab));
    tab.tabIndex = name === state.tab ? 0 : -1;
    document.querySelector(`#panel-${name}`).hidden = name !== state.tab;
  }
}

function selectTab(name) {
  // A shorter tab must not make the page jump, so keep the room below the tab row.
  els.details.style.minHeight = `${Math.floor(window.innerHeight - els.details.getBoundingClientRect().top)}px`;
  state.tab = name;
  showTab();
  // With the tab row near the bottom of the window, the new tab would open out of sight.
  if (els.details.getBoundingClientRect().top > window.innerHeight * 0.6) bringIntoView(els.details, "start");
}

function onTabKey(event) {
  const shown = TABS.filter((name) => !document.querySelector(`#tab-${name}`).hidden);
  const at = shown.indexOf(state.tab);
  const next = { ArrowRight: at + 1, ArrowLeft: at - 1 + shown.length, Home: 0, End: shown.length - 1 }[event.key];
  if (next === undefined) return;
  event.preventDefault();
  selectTab(shown[next % shown.length]);
  document.querySelector(`#tab-${state.tab}`).focus();
}

function onDetailsClick(event) {
  const button = event.target.closest("button");
  if (!button) return;
  const { source, copyTest, showIssue: issueId, showTest, run } = button.dataset;
  if (source) showSource(source);
  if (copyTest) copyTests([state.report.acceptance_tests[Number(copyTest)]]);
  if (issueId) openIssueFromTab(issueId);
  if (showTest) openTest(showTest);
  if (run) restoreHistoryRun(run);
}

function bringIntoView(element, block = "center") {
  element?.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block });
}

async function copyText(text, done) {
  try {
    await navigator.clipboard.writeText(text);
    toast(done);
  } catch {
    toast("This browser blocked copying. Select the text and copy it instead.");
  }
}

// Acceptance tests

// "R2: The owner must confirm." The number is only for the exported report.
const sentenceOf = (item) => item.requirement.replace(/^R\d+: /, "");

function renderTests(report) {
  const tests = report?.acceptance_tests || [];
  const suggested = tests.filter((test) => test.covers_issue_ids.length).length;
  els.copyTestsButton.hidden = !tests.length;
  els.testsNote.textContent = tests.length
    ? `${tests.length < MOST_TESTS ? `${plural(tests.length, "test")}.` : `The first ${MOST_TESTS} tests. A shorter spec shows all of them.`}${suggested ? ` ${suggested} ${suggested === 1 ? "is a suggestion" : "are suggestions"} for gaps in the spec, so check ${suggested === 1 ? "it matches" : "they match"} what you decide.` : ""}`
    : report ? "No tests. The spec needs a sentence that says who does what." : CHECK_FIRST("its acceptance tests");
  els.testsList.innerHTML = tests.map((test, index) => testMarkup(test, index, report)).join("");
}

function testMarkup(test, index, report) {
  const from = report.traceability.find((item) => item.tests.includes(test.id));
  const gaps = report.issues.filter((issue) => test.covers_issue_ids.includes(issue.id));
  return `
    <li class="test" id="${escapeHtml(test.id)}">
      <div>
        <h3>${escapeHtml(test.name)}</h3>
        ${from ? sourceLink(sentenceOf(from)) : ""}
        ${gaps.map((issue) => `<p>Suggested for: ${issueLink(issue)}</p>`).join("")}
      </div>
      <dl>${["given", "when", "then"].map((step) => `<dt>${sentenceCase(step)}</dt><dd>${escapeHtml(test[step])}</dd>`).join("")}</dl>
      <button class="btn" type="button" data-copy-test="${index}" aria-label="Copy: ${escapeHtml(test.name)}">Copy</button>
    </li>
  `;
}

const sourceLink = (sentence) =>
  `<button class="link" type="button" data-source="${escapeHtml(sentence)}" title="Show in the spec">&ldquo;${escapeHtml(sentence)}&rdquo;</button>`;
const issueLink = (issue) => `<button class="link" type="button" data-show-issue="${escapeHtml(issue.id)}">${escapeHtml(issue.title)}</button>`;

function copyTests(tests) {
  const text = tests.map((test) => `Scenario: ${test.name}\n  Given ${test.given}\n  When ${test.when}\n  Then ${test.then}`).join("\n\n");
  return copyText(text, tests.length === 1 ? "Test copied." : `${tests.length} tests copied.`);
}

// Marks the sentence in the editor and goes there.
function showSource(sentence) {
  if (!sentenceSpans(els.specInput.value, [sentence]).length) {
    toast("That sentence has changed since this run.");
    return;
  }
  state.source = sentence;
  renderMarks();
  revealMark();
  bringIntoView(els.specForm, "start");
  if (!window.matchMedia?.("(pointer: coarse)").matches) els.specInput.focus({ preventScroll: true });
}

function openIssueFromTab(id) {
  if (!rowsShown(state.issueFilter).some(({ issue }) => issue.id === id)) state.issueFilter = "all";
  state.openIssueId = id;
  state.source = null;
  renderIssues();
  renderMarks();
  revealMark();
  const row = document.querySelector(`[data-toggle="${id}"]`);
  row?.focus({ preventScroll: true });
  bringIntoView(row);
}

function openTest(id) {
  selectTab("tests");
  const test = document.querySelector(`[id="${id}"]`);
  if (!test) return;
  test.tabIndex = -1;
  test.addEventListener("blur", () => test.removeAttribute("tabindex"), { once: true });
  test.focus({ preventScroll: true });
  bringIntoView(test);
}

// Rewrite

function renderRewrite() {
  const rewrite = state.report?.rewritten_spec || "";
  const before = state.analyzedSpecText || "";
  const same = rewrite.trim() === before.trim();
  const questions = count(rewrite.match(/\[Decide: /g));
  els.rewriteNote.textContent = !rewrite
    ? CHECK_FIRST("it as one requirement per line")
    : same
      ? `This is already the version in the editor.${questions ? ` ${plural(questions, "open question")} left to answer.` : ""}`
      : questions
        ? `${plural(questions, "open question")} for you to answer. SpecLint never fills in an answer.`
        : "The same requirements, one per line.";
  els.useRewriteButton.hidden = same;
  const showDiff = state.rewriteView === "diff";
  els.formattedButton.setAttribute("aria-pressed", String(!showDiff));
  els.diffButton.setAttribute("aria-pressed", String(showDiff));
  els.rewriteBox.innerHTML = showDiff ? renderChanges(before, rewrite) : renderMarkdown(rewrite);
}

const withQuestions = (text) => escapeHtml(text).replace(/\[Decide: [^\]]*\]/g, (question) => `<mark class="ask">${question}</mark>`);

function renderMarkdown(markdown) {
  let html = "";
  let inList = false;
  for (const line of markdown.split("\n").filter((item) => item.trim())) {
    const item = line.startsWith("- ");
    if (item !== inList) html += item ? "<ul>" : "</ul>";
    inList = item;
    const heading = line.match(/^(#{1,6}) (.*)$/);
    if (item) html += `<li>${withQuestions(line.slice(2))}</li>`;
    else if (heading) html += heading[1].length === 1 ? `<h2>${escapeHtml(heading[2])}</h2>` : `<h3>${escapeHtml(heading[2])}</h3>`;
    else html += `<p>${withQuestions(line)}</p>`;
  }
  return html + (inList ? "</ul>" : "");
}

// The rewrite puts each sentence on its own line, so compare sentences, not lines.
function sentencesIn(text) {
  return text
    .split("\n")
    .flatMap((line) => line.replace(/^\s*(?:#+|[-*]|\d+[.)])\s+/, "").replace(/([.!?])\s+/g, "$1\n").split("\n"))
    .map((sentence) => sentence.trim())
    .filter(Boolean);
}

function renderChanges(before, after) {
  const names = { same: "", added: "Added", removed: "Removed" };
  const rows = compare(sentencesIn(before), sentencesIn(after));
  return `<ul class="changes">${rows.map(([kind, sentence]) => `<li class="${kind}"><b>${names[kind]}</b><span>${withQuestions(sentence)}</span></li>`).join("")}</ul>`;
}

// The longest common run of sentences stays; the rest was added or removed.
function compare(before, after) {
  const key = (sentence) => sentence.replace(/[.:]+$/, "");
  const [one, two] = [before.map(key), after.map(key)];
  const longest = Array.from({ length: one.length + 1 }, () => new Uint16Array(two.length + 1));
  for (let i = one.length - 1; i >= 0; i -= 1) {
    for (let j = two.length - 1; j >= 0; j -= 1) {
      longest[i][j] = one[i] === two[j] ? longest[i + 1][j + 1] + 1 : Math.max(longest[i + 1][j], longest[i][j + 1]);
    }
  }
  const rows = [];
  let [i, j] = [0, 0];
  while (i < one.length || j < two.length) {
    if (i < one.length && j < two.length && one[i] === two[j]) {
      rows.push(["same", after[j]]);
      i += 1;
      j += 1;
    } else if (j === two.length || (i < one.length && longest[i + 1][j] >= longest[i][j + 1])) {
      rows.push(["removed", before[i]]);
      i += 1;
    } else {
      rows.push(["added", after[j]]);
      j += 1;
    }
  }
  return rows;
}

// Traceability

function renderCategoryGuide(categories = []) {
  els.categoryGuide.innerHTML = categories
    .map((item) => `<dt>${escapeHtml(item.label)}</dt><dd>${escapeHtml(item.checks_for)}</dd>`)
    .join("");
}

function renderIntent(intent) {
  const groups = [
    ["Who", intent?.actors],
    ["Things", intent?.entities],
    ["Actions", intent?.actions],
    ["States", intent?.states],
    ["Firm rules", intent?.explicit_rules],
  ];
  els.intentGrid.innerHTML = groups
    .map(([name, values]) => {
      const found = values?.length ? values.map((value) => `<span>${escapeHtml(value)}</span>`).join(name === "Firm rules" ? "" : ", ") : `<span class="nothing">None found</span>`;
      return `<dt>${name}</dt><dd${name === "Firm rules" ? ` class="lines"` : ""}>${found}</dd>`;
    })
    .join("");
}

function renderTrace(report) {
  if (!report) {
    els.traceList.innerHTML = `<p class="nothing">${CHECK_FIRST("which sentence led to which test")}</p>`;
    return;
  }
  const settled = new Set([...decisionRecords(report.issues), ...acceptedRiskRecords(report.issues)].map(({ issue }) => issue.id));
  const issueMark = (id) => {
    const issue = report.issues.find((item) => item.id === id);
    return issue && `<li><span class="severity ${escapeHtml(issue.severity)}">${escapeHtml(sentenceCase(issue.severity))}</span> <span>${issueLink(issue)}${settled.has(id) ? " (settled)" : ""}</span></li>`;
  };
  const testMark = (id) => {
    const test = report.acceptance_tests.find((item) => item.id === id);
    return test && `<li><button class="link" type="button" data-show-test="${escapeHtml(id)}">${escapeHtml(test.name)}</button></li>`;
  };
  const cell = (name, marks) => {
    const found = marks.filter(Boolean);
    return `<td><span class="cell-name">${name}</span>${found.length ? `<ul>${found.join("")}</ul>` : `<span class="nothing">None</span>`}</td>`;
  };
  els.traceList.innerHTML = `
    <table>
      <thead><tr><th scope="col">Sentence</th><th scope="col">Issues</th><th scope="col">Tests</th></tr></thead>
      <tbody>${report.traceability
        .map((item) => `<tr><th scope="row">${sourceLink(sentenceOf(item))}</th>${cell("Issues", item.issues.map(issueMark))}${cell("Tests", item.tests.map(testMark))}</tr>`)
        .join("")}</tbody>
    </table>
  `;
}

// History

function renderHistory() {
  els.historyList.innerHTML =
    state.history
      .map(
        (run, index) => `
          <li>
            <button class="run" type="button" data-run="${index}">
              <b>${escapeHtml(run.title || "Untitled idea")}</b>
              <span class="run-count">${Number(run.issueCount) ? `${Number(run.issueCount)} to decide` : "Nothing open"}</span>
              <span class="run-score">${escapeHtml(run.score ?? "?")} of 100</span>
              <span class="run-time">${escapeHtml(runTime(run))}</span>
              <span class="run-restore">Restore</span>
            </button>
          </li>
        `,
      )
      .join("") || `<li class="none">Nothing here yet. The ideas you check are kept in this browser, so you can come back to them.</li>`;
}

function runTime(run) {
  const date = new Date(run.updatedAt);
  if (Number.isNaN(date.getTime())) return run.at || "";
  const time = date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
  return date.toDateString() === new Date().toDateString() ? `Today, ${time}` : `${date.toLocaleDateString("en-GB", { day: "numeric", month: "short" })}, ${time}`;
}

// Replacing the spec, and taking it back

// Everything needed to put the editor and its results back as they were, half-typed forms included.
function rememberSpec() {
  leaveSharedView();
  if (!els.titleInput.value && !els.specInput.value && !state.report) return false;
  const form = els.issuesList.querySelector(".settle");
  const { report, sourceSpecText, preserveSourceForNextRun, analyzedSpecText, openIssueId, decidingIssueId, suppressingIssueId } = state;
  state.replaced = {
    title: els.titleInput.value,
    specText: els.specInput.value,
    scrollTop: els.specInput.scrollTop,
    strictness: els.strictnessSelect.value,
    domain: els.domainSelect.value,
    riskOverlays: selectedRiskOverlays(),
    typed: form ? [...new FormData(form)] : [],
    run: { report, sourceSpecText, preserveSourceForNextRun, analyzedSpecText, openIssueId, decidingIssueId, suppressingIssueId },
  };
  state.analysisRequestId += 1; // drops the answer to any run still going
  setAnalyzing(false);
  return true;
}

function clearSpec() {
  if (rememberSpec()) {
    Object.assign(state, { report: null, sourceSpecText: null, preserveSourceForNextRun: false, analyzedSpecText: null, openIssueId: null, decidingIssueId: null, suppressingIssueId: null });
    els.titleInput.value = "";
    els.specInput.value = "";
    holdPlace();
    renderExampleChoice();
    renderMarks();
    renderNoResults();
    renderTabs();
    showStatus("Text cleared.");
  }
  focusSpec();
}

function askToClearWork() {
  els.clearWorkDialog.returnValue = "";
  els.clearWorkDialog.showModal();
}

// Everything but the theme, for the next person at a shared computer. There is no Undo, because that would keep a copy.
function clearWork() {
  leaveSharedView();
  state.work += 1;
  state.analysisRequestId += 1;
  sessionWorkspaceKey = null;
  try {
    for (const key of [SUPPRESSIONS_STORAGE_KEY, DECISIONS_STORAGE_KEY, RUN_HISTORY_STORAGE_KEY, WORKSPACE_STORAGE_KEY]) window.localStorage.removeItem(key);
    window.sessionStorage.removeItem(IDEA_STORAGE_KEY);
  } catch {
    // Storage is blocked, so nothing was kept there.
  }
  Object.assign(state, {
    report: null, history: [], suppressions: {}, decisions: {}, suppressingIssueId: null, decidingIssueId: null, issueFilter: "action", openIssueId: null,
    replaced: null, tab: "tests", source: null, sourceSpecText: null, preserveSourceForNextRun: false, analyzedSpecText: null, retry: null,
  });
  setAnalyzing(false);
  els.titleInput.value = "";
  els.specInput.value = "";
  els.strictnessSelect.value = "balanced";
  els.domainSelect.value = "general";
  setRiskOverlays([]);
  renderExampleChoice();
  renderMarks();
  renderNoResults();
  renderTabs();
  els.details.hidden = true;
  showStatus("Your work is cleared from this browser", "Close this window when you leave, because the Back button can still show what you typed.");
}

function loadExample() {
  const example = state.examples[Number(els.exampleSelect.value)];
  if (!els.exampleSelect.value || !example) return undefined;
  // Stepping through the menu with the arrow keys must not make Undo forget the visitor's own text.
  const browsing = state.replaced && state.examples.some((other) => other.spec_text === els.specInput.value);
  if (!browsing) rememberSpec();
  els.titleInput.value = example.title;
  els.specInput.value = example.spec_text;
  return analyze({ replaced: "Example loaded." });
}

function restoreHistoryRun(index) {
  const run = state.history[Number(index)];
  if (!run) return undefined;
  rememberSpec();
  els.titleInput.value = run.title || "Untitled idea";
  els.specInput.value = run.specText || "";
  els.strictnessSelect.value = run.strictness || "balanced";
  els.domainSelect.value = run.domain || "general";
  setRiskOverlays(run.riskOverlays || []);
  renderContextButton();
  state.sourceSpecText = run.specText || null;
  state.preserveSourceForNextRun = false;
  focusSpec();
  return analyze({ recordHistory: false, replaced: "Earlier run restored." });
}

function useRewrite() {
  if (readOnlyBlocked() || !state.report?.rewritten_spec) return undefined;
  const { rewritten_spec: rewrite, title } = state.report;
  rememberSpec();
  state.sourceSpecText = state.sourceSpecText || els.specInput.value.trim();
  state.preserveSourceForNextRun = true;
  els.specInput.value = rewrite;
  els.titleInput.value = title;
  focusSpec();
  return analyze({ replaced: "Rewrite in use." });
}

function undo() {
  if (!state.replaced) return;
  const { title, specText, scrollTop, strictness, domain, riskOverlays, typed, run } = state.replaced;
  state.replaced = null;
  state.source = null;
  state.analysisRequestId += 1;
  setAnalyzing(false);
  Object.assign(state, run);
  els.titleInput.value = title;
  els.specInput.value = specText;
  els.strictnessSelect.value = strictness;
  els.domainSelect.value = domain;
  setRiskOverlays(riskOverlays);
  renderContextButton();
  renderExampleChoice();
  hideStatus();
  if (state.report) {
    renderReport();
    const form = els.issuesList.querySelector(".settle");
    typed.forEach(([name, value]) => {
      if (form?.elements[name]) form.elements[name].value = value;
    });
  } else {
    renderNoResults();
    renderTabs();
    renderMarks();
  }
  focusSpec();
  els.specInput.scrollTop = scrollTop;
  els.specMarks.scrollTop = scrollTop;
  els.announcer.textContent = "Text restored.";
}

// On a touch screen, focus would open the keyboard over the page.
function focusSpec() {
  const touch = window.matchMedia?.("(pointer: coarse)").matches;
  (touch ? els.clearButton : els.specInput).focus({ preventScroll: true });
}

// Without the results the page is shorter. Keep the room it needs, so the editor stays where it is on the screen.
function holdPlace() {
  const needed = els.specForm.getBoundingClientRect().bottom - els.results.getBoundingClientRect().top;
  els.results.style.minHeight = needed > 320 ? `${needed}px` : "";
  els.main.style.minHeight = `${window.innerHeight - els.main.getBoundingClientRect().top}px`;
}

function releasePlace() {
  els.results.style.minHeight = "";
  els.main.style.minHeight = "";
}

// Fixing an issue

// Adds the issue's open questions to the spec and selects the first one, ready to type over.
// It never writes an answer, because only the author knows it.
function applyIssueFix(issueId) {
  if (readOnlyBlocked()) return;
  const issue = state.report?.issues.find((item) => item.id === issueId);
  if (!issue) return;
  const questions = issue.to_answer || [];
  const missing = questions.filter((line) => !els.specInput.value.includes(line));
  if (missing.length) els.specInput.value = withDecisions(els.specInput.value, missing);
  state.openIssueId = issueId;
  onSpecInput();
  selectQuestion(questions[0], issue);
  toast(questions.length ? "Type your answer over the selected text, then press Check it." : "Type the answer here, then press Check it.");
}

// New questions go at the end of the Decisions section, which is not always the end of the spec.
function withDecisions(text, lines) {
  const spec = text.trimEnd();
  const heading = /^## Decisions[ \t]*$/m.exec(spec);
  if (!heading) return `${spec}\n\n## Decisions\n${lines.join("\n")}`;
  const start = heading.index + heading[0].length;
  const next = spec.slice(start).search(/\n#{1,6} /);
  const end = next === -1 ? spec.length : start + next;
  return `${spec.slice(0, end).trimEnd()}\n${lines.join("\n")}${next === -1 ? "" : `\n${spec.slice(end)}`}`;
}

function selectQuestion(line, issue) {
  const text = els.specInput.value;
  let start = line ? text.indexOf(line) : -1;
  let end = start + (line?.length || 0);
  if (start >= 0) {
    start += line.indexOf("[Decide:");
  } else {
    [[start, end]] = [...sentenceSpans(text, issue.evidence_quotes || []), [text.length, text.length]];
  }
  els.specInput.focus({ preventScroll: true });
  els.specInput.setSelectionRange(start, end);
  // Measure where the selection is by marking it for a moment in the copy behind the text.
  els.specMarks.innerHTML = `${escapeHtml(text.slice(0, start))}<mark>${escapeHtml(text.slice(start, end))}</mark>${escapeHtml(text.slice(end))}\n`;
  revealMark();
  renderMarks();
  if (els.specForm.getBoundingClientRect().top < coveredByHeader()) {
    els.specForm.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "start" });
  }
}

// Recording a decision or an accepted risk

function openForm(field, issueId) {
  if (readOnlyBlocked()) return;
  if (!state.report?.issues.some((issue) => issue.id === issueId)) return;
  state.decidingIssueId = null;
  state.suppressingIssueId = null;
  state[field] = issueId;
  state.openIssueId = issueId;
  renderIssues();
  els.issuesList.querySelector(".settle textarea")?.focus();
}

function closeForm(issueId) {
  const action = state.decidingIssueId ? "decide" : "accept";
  state.decidingIssueId = null;
  state.suppressingIssueId = null;
  renderIssues();
  focusAction(action, issueId);
}

// The row has left the list or changed, so focus moves to the heading above it.
function afterRecordChange() {
  keepOneOpen();
  renderReport();
  els.issuesHeading.focus({ preventScroll: true });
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
  afterRecordChange();
  toast(backendLogged ? "Decision saved." : "Decision saved in this browser only.");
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
  afterRecordChange();
  toast(backendLogged ? "Risk accepted." : "Risk accepted in this browser only.");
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
        toast(error.message || "Could not reopen this issue.");
        return;
      }
    }
  }
  delete state.suppressions[issueId];
  storeSuppressions();
  afterRecordChange();
  toast("Issue reopened.");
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
  afterRecordChange();
  toast(onServer ? "Reconfirmed." : "Reconfirmed in this browser.");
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
        toast(error.message || "Could not reopen this issue.");
        return;
      }
    }
  }
  delete state.decisions[issueId];
  storeDecisions();
  afterRecordChange();
  toast("Issue reopened.");
}

function byOwner(record) {
  return record.owner ? ` by ${record.owner}` : "";
}

function reportMarkdown() {
  const report = state.report;
  if (!report) return "";
  const issues = openIssues(report.issues)
    .map((issue) => `- [${issue.severity}] ${issue.title}: ${issue.to_decide}`)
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
  return `# ${report.title}\n\nScore: ${report.score}/100 - ${verdictLabel(report)}\n\n${[`${issueCountText()}.`, summaryText(report)].filter(Boolean).join(" ")}\n\n## Open Issues\n${issues || "None"}\n\n## Pending Reviews\n${pendingReviews || "None"}\n\n## Requirements Decisions\n${decisions || "None"}\n\n## Accepted Risks\n${acceptedRisks || "None"}\n\n## Acceptance Tests\n${tests || "None"}\n\n## Rewritten Spec\n${report.rewritten_spec}\n`;
}

function downloadMarkdown() {
  if (!state.report) return;
  const blob = new Blob([reportMarkdown()], { type: "text/markdown" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `${state.report.title.toLowerCase().replace(/[^a-z0-9]+/g, "-") || "speclint-report"}.md`;
  anchor.click();
  URL.revokeObjectURL(url);
}

// Share links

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

function cleanIssues(issues) {
  return asObjects(issues)
    .filter((issue) => ISSUE_ID.test(issue.id))
    .map((issue) => ({
      ...pickTexts(issue, ["id", "type", "title", "evidence", "why_it_matters", "to_decide", "context_note"]),
      severity: oneOf(issue.severity, SEVERITIES, "medium"),
      base_severity: oneOf(issue.base_severity, SEVERITIES, null),
      evidence_quotes: asTexts(issue.evidence_quotes),
      to_answer: asTexts(issue.to_answer),
    }));
}

function cleanReading(reading) {
  if (!reading || typeof reading !== "object") return null;
  return { ...pickTexts(reading, ["actor", "action", "object", "note"]), certain: reading.certain === true };
}

function cleanReport(report) {
  if (!report || !Array.isArray(report.issues) || !Number.isFinite(report.score) || !VERDICTS.includes(report.verdict)) return null;
  const breakdown = report.score_breakdown || {};
  const intent = report.intent || {};
  return {
    ...pickTexts(report, ["title", "summary", "rewritten_spec"]),
    score: Math.max(0, Math.min(100, Math.round(report.score))),
    verdict: report.verdict,
    issues: cleanIssues(report.issues),
    worth_checking: cleanIssues(report.worth_checking),
    reading: cleanReading(report.reading),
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
      ...pickTexts(test, ["id", "name", "given", "when", "then"]),
      covers_issue_ids: asTexts(test.covers_issue_ids),
    })),
    traceability: asObjects(report.traceability).map((item) => ({
      requirement: asText(item.requirement),
      tests: asTexts(item.tests),
      issues: asTexts(item.issues),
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
  els.titleInput.value = asText(payload.title, 140) || "Untitled idea";
  els.specInput.value = asText(payload.spec);
  state.sourceSpecText = els.specInput.value || null;
  els.strictnessSelect.value = oneOf(payload.strictness, Object.keys(strictnessCopy), "balanced");
  els.domainSelect.value = oneOf(payload.domain, DOMAINS, "general");
  setRiskOverlays(asTexts(payload.riskOverlays));
  renderExampleChoice();
}

function setReadOnly(readOnly) {
  state.sharedReadOnly = readOnly;
  els.specInput.readOnly = readOnly;
  els.titleInput.readOnly = readOnly;
  document.body.classList.toggle("is-shared-view", readOnly);
}

function enterSharedReadOnlyView(payload) {
  const report = cleanReport(payload?.report);
  if (!report) return false;
  state.ownRecords ??= { suppressions: state.suppressions, decisions: state.decisions };
  setReadOnly(true);
  state.report = report;
  state.suppressions = cleanRecords(payload.suppressions, report.issues, ["active", "pending_review"]);
  state.decisions = cleanRecords(payload.decisions, report.issues, ["decided", "pending_review"]);
  applySharedControls(payload);
  state.analyzedSpecText = currentSpecText();
  openWorstIssue();
  renderReport();
  showStatus("This is a shared report", "You can read it but not change it. Edit a copy to try your own changes.");
  els.analyzeButton.textContent = "Edit a copy";
  return true;
}

// Starting other work gives visitors their own records back; the ones from the link are dropped.
function leaveSharedView() {
  if (!state.sharedReadOnly) return;
  setReadOnly(false);
  state.suppressions = state.ownRecords.suppressions;
  state.decisions = state.ownRecords.decisions;
  state.ownRecords = null;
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

// Text typed on the landing page. It comes through sessionStorage, never in the address, and is taken out at once.
function takeIdea() {
  try {
    const idea = asText(window.sessionStorage.getItem(IDEA_STORAGE_KEY));
    window.sessionStorage.removeItem(IDEA_STORAGE_KEY);
    return idea;
  } catch {
    return "";
  }
}

function openIdea(idea) {
  if (!idea.trim()) return false;
  els.titleInput.value = "";
  els.specInput.value = idea;
  return "idea";
}

// Events

els.specForm.addEventListener("submit", (event) => {
  event.preventDefault();
  runPrimaryAction();
});

document.body.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || !(event.ctrlKey || event.metaKey) || event.isComposing) return;
  event.preventDefault();
  const form = event.target.closest(".settle");
  if (form) form.requestSubmit();
  else runPrimaryAction();
});

els.clearButton.addEventListener("click", clearSpec);
els.clearWorkButton.addEventListener("click", askToClearWork);
els.clearWorkDialog.addEventListener("close", () => {
  if (els.clearWorkDialog.returnValue !== "clear") return;
  clearWork();
  bringIntoView(els.specForm, "start");
  focusSpec();
});
// Cleared in another tab: this one must not keep a copy, or save it again.
window.addEventListener?.("storage", (event) => {
  if (event.key === WORKSPACE_STORAGE_KEY && event.oldValue && !event.newValue) clearWork();
});
els.editorStatus.addEventListener("click", (event) => {
  if (event.target.closest("[data-undo]")) undo();
  if (event.target.closest("[data-retry]")) retry();
});
els.titleInput.addEventListener("input", onTitleInput);
els.contextButton.addEventListener("click", toggleContext);
els.strictnessSelect.addEventListener("change", onSettingChange);
els.domainSelect.addEventListener("change", onSettingChange);
els.riskOverlayInputs.forEach((input) => input.addEventListener("change", onSettingChange));
els.specInput.addEventListener("input", onSpecInput);
els.specInput.addEventListener("scroll", () => {
  els.specMarks.scrollTop = els.specInput.scrollTop;
});

els.themeToggle.addEventListener("click", () => {
  setTheme(currentTheme() === "dark" ? "light" : "dark");
});

els.exampleSelect.addEventListener("change", loadExample);

els.issueFilter.addEventListener("change", () => {
  state.issueFilter = els.issueFilter.value;
  keepOneOpen();
  renderIssues();
  renderMarks();
});

function handleIssueClick(event) {
  const row = event.target.closest("[data-toggle]");
  if (row) {
    toggleIssue(row);
    return;
  }
  const button = event.target.closest("[data-action]");
  if (!button) return;
  const { action, issueId, kind } = button.dataset;
  const act = {
    fix: () => applyIssueFix(issueId),
    decide: () => openForm("decidingIssueId", issueId),
    accept: () => openForm("suppressingIssueId", issueId),
    cancel: () => closeForm(issueId),
    reconfirm: () => reconfirmReview(kind, issueId),
    reopen: () => reopenReview(kind, issueId),
  }[action];
  Promise.resolve(act?.()).catch((error) => toast(error.message));
}

els.issuesList.addEventListener("click", handleIssueClick);
els.worthList.addEventListener("click", handleIssueClick);

els.issuesList.addEventListener("submit", (event) => {
  event.preventDefault();
  const form = event.target;
  const save = form.closest(".decision-form") ? saveDecision : saveSuppression;
  save(form.dataset.issueId, form).catch((error) => toast(error.message));
});

els.tabs.addEventListener("click", (event) => {
  const tab = event.target.closest("[role='tab']");
  if (tab) selectTab(tab.id.slice("tab-".length));
});
els.tabs.addEventListener("keydown", onTabKey);
els.details.addEventListener("click", onDetailsClick);
els.copyTestsButton.addEventListener("click", () => copyTests(state.report.acceptance_tests));

els.formattedButton.addEventListener("click", () => {
  state.rewriteView = "formatted";
  renderRewrite();
});

els.diffButton.addEventListener("click", () => {
  state.rewriteView = "diff";
  renderRewrite();
});

els.useRewriteButton.addEventListener("click", useRewrite);

els.copyRewriteButton.addEventListener("click", () => copyText(state.report.rewritten_spec, "Rewrite copied."));

els.downloadButton.addEventListener("click", downloadMarkdown);
els.shareButton.addEventListener("click", () => copyShareLink().catch((error) => toast(error.message)));

const storedTheme = getStoredTheme();
setTheme(storedTheme || currentTheme(), { persist: Boolean(storedTheme) });
renderContextButton();
renderMarks();
renderTabs();

const themePreference = window.matchMedia?.("(prefers-color-scheme: dark)");
themePreference?.addEventListener?.("change", (event) => {
  if (!getStoredTheme()) setTheme(event.matches ? "dark" : "light", { persist: false });
});

renderExamples();
wake();
const idea = takeIdea();
const loaded = loadFromHash() || openIdea(idea);
// After a reload a browser can put back what the visitor had typed. That is not the sample.
const isSampleSpec = els.specInput.value === state.examples[0].spec_text;
if (!loaded && isSampleSpec) showSample();
else if (loaded !== "analysis") analyze({ recordHistory: Boolean(loaded), focusResult: loaded === "idea" });
