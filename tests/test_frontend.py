"""The browser side of workspaces and share links, run in Node when it is installed."""

import base64
import copy
import json
from pathlib import Path
import re
import shutil
import subprocess

import pytest

from backend.app.analyzer import analyze_spec
from backend.app.models import ProjectDomain

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")

HERE = Path(__file__).parent
SPEC = "Tutors can delete any worksheet. The process should be simple."
REPORT = {**analyze_spec("Worksheets", SPEC).model_dump(mode="json"), "spec_version_id": "spec_0123456789"}
ISSUE = REPORT["issues"][0]
KEY = "workspace-header"


def run(steps, replies=None, **page):
    served = {"POST /api/analyze": {"body": REPORT}, "GET /api/health": {"body": {"status": "ok", "app": "SpecLint"}}, **(replies or {})}
    result = subprocess.run(
        ["node", str(HERE / "frontend_harness.mjs")], input=json.dumps({"steps": steps, "replies": served, **page}),
        capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    return json.loads(result.stdout)


START = f"els.specInput.value = {json.dumps(SPEC)}; await analyze();"


def record(kind, **changes):
    own = {"decision_note": "Ask first"} if kind == "decisions" else {"reason": "Ask first", "expires_at": "2099-01-01"}
    return {
        "id": f"{kind[:3]}_0123456789ab", "spec_version_id": REPORT["spec_version_id"], "issue_id": ISSUE["id"], "issue_type": ISSUE["type"], "severity": ISSUE["severity"],
        "issue_title": ISSUE["title"], "evidence_snapshot": ISSUE["evidence"], "owner": "Priya Private", "created_by": "Priya Private",
        "created_at": "2026-12-01T00:00:00Z", "status": "decided" if kind == "decisions" else "active", **own, **changes,
    }


def shared(payload):
    return "#analysis=" + base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")


def opened(link):
    return json.loads(base64.urlsafe_b64decode(link.split("=", 1)[1] + "==="))


# The workspace key


def test_the_key_is_random_kept_and_sent_only_as_a_header():
    out = run(START + "out.requests = requests; out.stored = [...stored];")
    keys = {request["headers"].get("X-SpecLint-Workspace") for request in out["requests"] if re.search("analyze|decisions|suppressions", request["url"])}
    [key] = keys
    assert re.fullmatch("[0-9a-f]{64}", key)
    assert key in dict(out["stored"]).values()
    assert not any(key in request["url"] or key in (request["body"] or "") for request in out["requests"])
    assert all(request["headers"]["Content-Type"] == "application/json" for request in out["requests"] if request["body"])
    again = run(START + "out.requests = requests;", storage=dict(out["stored"]))
    assert {request["headers"]["X-SpecLint-Workspace"] for request in again["requests"] if "analyze" in request["url"]} == {key}
    assert run(START + "out.requests = requests;")["requests"][-1]["headers"]["X-SpecLint-Workspace"] != key


def test_requests_that_need_no_key_do_not_carry_it():
    out = run("out.requests = requests;")
    assert "X-SpecLint-Workspace" not in next(request for request in out["requests"] if "health" in request["url"])["headers"]


def test_a_damaged_key_is_replaced():
    out = run(START + "out.requests = requests;", storage={"speclint-workspace": "<b>nope</b>"})
    assert re.fullmatch("[0-9a-f]{64}", out["requests"][-1]["headers"]["X-SpecLint-Workspace"])


def test_blocked_storage_keeps_one_key_for_the_session():
    form = "await saveDecision(state.report.issues[0].id, {owner: 'Priya', decisionNote: 'Ask first'});"
    out = run(START + form + "out.requests = requests; out.decided = decisionRecords(state.report.issues).length;", {"POST /api/decisions": {"body": record("decisions")}}, blocked=True)
    keys = {request["headers"].get("X-SpecLint-Workspace") for request in out["requests"] if "health" not in request["url"]}
    assert len(keys) == 1 and re.fullmatch("[0-9a-f]{64}", keys.pop())
    assert out["decided"] == 1


def test_the_key_is_in_no_link_or_download():
    out = run(START + "await copyShareLink(); out.text = [...copied, ...addresses, reportMarkdown()].join(); out.key = stored.get('speclint-workspace');")
    assert out["key"] and out["key"] not in out["text"]
    assert out["key"] not in json.dumps(opened(out["text"].split(",")[0]))


# A server that restarted with an empty database


@pytest.mark.parametrize("kind", ["decisions", "suppressions"])
@pytest.mark.parametrize("action", ["reopen", "reconfirm"])
def test_records_the_server_has_lost_still_work(kind, action):
    pending = {"status": "pending_review"} if action == "reconfirm" else {}
    singular = kind[:-1]
    steps = START + (
        f"apply{singular.title()}Record({json.dumps(record(kind, **pending))}); const id = state.report.issues[0].id;"
        + (f"await reopenReview('{singular}', id);" if action == "reopen" else f"await reconfirmReview('{singular}', id);")
        + f"out.left = state.{kind}[id] || null; out.toast = els.toast.textContent; out.kept = JSON.parse(stored.get('speclint-{kind}'));"
    )
    out = run(steps, {f"PATCH /api/{kind}/.*": {"status": 404, "body": {"detail": "Not found."}}})
    if action == "reopen":
        assert out["left"] is None and out["kept"] == {}
        assert "reopened" in out["toast"]
    else:
        assert out["left"]["status"] in ("decided", "active")
        assert not out["left"].get("decisionId") and not out["left"].get("suppressionId")
        assert "this browser" in out["toast"]


def test_a_failing_server_does_not_pretend_a_record_was_reopened():
    steps = START + f"applyDecisionRecord({json.dumps(record('decisions'))}); await reopenDecision(state.report.issues[0].id); out.left = Object.keys(state.decisions); out.toast = els.toast.textContent;"
    out = run(steps, {"PATCH /api/decisions/.*": {"status": 503, "body": {"detail": "The decision log is unavailable right now."}}})
    assert out["left"] == [ISSUE["id"]] and "unavailable" in out["toast"]


def test_the_newest_accepted_risk_wins():
    replies = {"GET /api/suppressions": {"body": [record("suppressions"), record("suppressions", id="sup_old", status="reopened")]}}
    assert run(START + "out.accepted = acceptedRiskRecords(state.report.issues).length;", replies)["accepted"] == 1


# Share links


def share_steps():
    other = record("decisions", issue_id="issue_ffffffffff", decision_note="Secret plan for another spec")
    return START + f"applyDecisionRecord({json.dumps(record('decisions'))}); applyDecisionRecord({json.dumps(other)}); await copyShareLink(); out.link = copied[0]; out.addresses = addresses;"


def test_a_share_link_holds_this_reports_decisions_without_names():
    out = run(share_steps())
    text = json.dumps(opened(out["link"]))
    assert "Ask first" in text
    for private in ("Priya", "Secret plan", "dec_0123456789ab", "issue_ffffffffff", "spec_0123456789"):
        assert private not in text
    assert out["addresses"] == []  # reloading must not turn the visitor's own page into a read-only one


def test_a_share_link_opens_read_only():
    link = run(share_steps())["link"]
    out = run("out.shown = state.report.title; out.decided = decisionRecords(state.report.issues).length; out.readOnly = state.sharedReadOnly; out.html = written.join(''); out.requests = requests;", hash="#" + link.split("#")[1])
    assert (out["shown"], out["decided"], out["readOnly"]) == ("Worksheets", 1, True)
    assert "Decide</button>" not in out["html"]
    assert not any("analyze" in request["url"] for request in out["requests"])


@pytest.mark.parametrize("domain", [domain.value for domain in ProjectDomain])
def test_a_share_link_keeps_every_domain(domain):
    link = shared({"report": REPORT, "spec": SPEC, "domain": domain})
    assert run("out.domain = els.domainSelect.value;", hash=link)["domain"] == domain


def test_opening_a_share_link_never_changes_the_visitors_own_records():
    mine = {"speclint-decisions": json.dumps({"issue_aaaaaaaaaa": {"owner": "Me", "decisionNote": "Mine", "status": "decided"}})}
    link = run(share_steps())["link"]
    history = json.dumps([{"id": "1", "title": "Worksheets", "specText": SPEC, "score": 1}])
    steps = "restoreHistoryRun(0); await new Promise((done) => setTimeout(done, 20)); out.own = stored.get('speclint-decisions'); out.readOnly = state.sharedReadOnly;"
    out = run(steps, storage={**mine, "speclint-run-history": history}, hash="#" + link.split("#")[1])
    assert json.loads(out["own"]) == json.loads(mine["speclint-decisions"])
    assert out["readOnly"] is False


ATTACK = "<img src=x onerror=alert(1)>\"'><script>alert(1)</script>"


def poison(value):
    """Every string, number, flag and list replaced by an attack, one shape at a time."""
    if isinstance(value, dict):
        return {key: poison(item) for key, item in value.items()}
    if isinstance(value, list):
        return [poison(item) for item in value]
    return ATTACK


def broken_reports():
    whole = poison(REPORT)
    yield whole
    for path in ("issues", "acceptance_tests", "traceability", "category_docs"):
        for field in REPORT[path][0]:
            for bad in (ATTACK, {"length": ATTACK}, {"length": ATTACK, "0": ATTACK}, [ATTACK], None, 7):
                report = copy.deepcopy(REPORT)
                report[path][0][field] = bad
                yield report
    for field in REPORT:
        for bad in (ATTACK, {"length": ATTACK}, [ATTACK], [None], None, 7):
            yield {**copy.deepcopy(REPORT), field: bad}


def test_a_crafted_link_cannot_inject_html():
    record_ = {"owner": ATTACK, "decisionNote": ATTACK, "reason": ATTACK, "expiresAt": "9999" + ATTACK, "status": "active", "evidenceSnapshot": ATTACK, "title": ATTACK}
    payloads = []
    for report in broken_reports():
        for status in ("active", "decided", "pending_review"):
            records = {ISSUE["id"]: {**record_, "status": status}, "__proto__": record_, ATTACK: record_}
            payloads.append({"version": 1, "title": ATTACK, "spec": ATTACK, "strictness": ATTACK, "domain": ATTACK, "riskOverlays": [ATTACK], "report": report, "suppressions": records, "decisions": records})
    links = [shared(payload) for payload in payloads]
    steps = f"for (const link of {json.dumps(links)}) for (const filter of ['all', 'action', 'decided', 'accepted']) for (const view of ['formatted', 'diff']) {{ location.hash = link; state.issueFilter = filter; state.rewriteView = view; loadFromHash(); }} out.html = [...new Set(written)];"
    html = run(steps)["html"]
    assert len(html) > 20
    for text in html:
        assert "<img" not in text and "<script" not in text, text[:400]
        # Inside a tag, an attack could only add an attribute by closing the quote.
        assert not re.search(r"<[a-z][^<>]*onerror(?![^<>]*&gt;)[^<>]*>", re.sub(r'"[^"]*"', '""', text)), text[:400]


@pytest.mark.parametrize("hash_", ["#analysis=", "#analysis=%7Bbroken", "#analysis=bnVsbA", shared({"report": 5}), shared({"report": []}), shared({"report": {}}), "#spec=bnVsbA", "#spec=%5B%5D"])
def test_a_broken_link_leaves_a_working_page(hash_):
    out = run(START + "out.title = state.report.title; out.readOnly = state.sharedReadOnly;", hash=hash_)
    assert (out["title"], out["readOnly"]) == ("Worksheets", False)


def test_escaping_covers_both_kinds_of_quote():
    assert run("""out.text = escapeHtml(`<a b="c" d='e'>&`);""")["text"] == "&lt;a b=&quot;c&quot; d=&#39;e&#39;&gt;&amp;"


# The page


def test_the_page_says_it_is_a_public_demo():
    page = (HERE.parent / "frontend" / "static" / "index.html").read_text(encoding="utf-8")
    assert "This is a public demo. Don't paste anything confidential." in page
