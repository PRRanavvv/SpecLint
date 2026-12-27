"""The idea tool: what it asks by itself, and what a student sees with live questions, without them, and when they fail."""

from functools import cache
import json
from pathlib import Path
import re
import shutil
import subprocess

from fastapi.testclient import TestClient
import pytest

from backend.app import main
from tests.ai_service import GOOD, HEAD, KEY, as_text, ask, service
from tests.test_in_browser import BROWSER, TOOL, browse

HERE = Path(__file__).parent
STATIC = HERE.parent / "frontend" / "static"
PAGE = (STATIC / "idea.html").read_text(encoding="utf-8") if (STATIC / "idea.html").exists() else ""
TOUCHED = ["320x640", "360x740", "390x844", "768x1024"]
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs Node")
needs_browser = pytest.mark.skipif(not BROWSER, reason="needs Edge or Chrome")

# Four ideas whose hard part is easy to miss, each with what an honest student would tap.
IDEAS = {
    "unsend": {"app": "Team chat app", "idea": "let someone unsend a message for everyone, even if they already saw it"},
    "rent": {"app": "Group expense splitter", "idea": "auto-split recurring bills like rent and utilities when someone moves out mid-month", "taps": ["None of these"]},
    "grocery": {"app": "Shared grocery list", "idea": "let us check off items and change quantities with no signal in the store, then sync up automatically"},
    "pause": {"app": "", "idea": "let users pause their subscription for a bit instead of cancelling", "taps": ["Shows, music or an app", "Pause a paid plan for a while"]},
}


@cache
def read_all():
    given = json.dumps(list(IDEAS.values()))
    out = subprocess.run(["node", HERE / "idea_harness.mjs"], input=given, capture_output=True, encoding="utf-8")
    assert out.returncode == 0, out.stderr
    return dict(zip(IDEAS, json.loads(out.stdout)))


def asked(name):
    return "\n".join(question["ask"] for question in read_all()[name]["questions"] if question["now"]).lower()


def everything(name):
    return "\n".join(" ".join([question["ask"], *question["choices"]]) for question in read_all()[name]["questions"]).lower()


# What it asks by itself


@needs_node
@pytest.mark.parametrize(("name", "about", "words"), [
    ("unsend", "the alert on the lock screen", r"lock screen|notification|alert"),
    ("unsend", "phones that were off", r"offline|no signal|phone is off|hasn't connected|next opens"),
    ("unsend", "replies and forwards", r"repl(y|ies)|quote|forward"),
    ("unsend", "what stays in its place", r"what do the others see"),
    ("unsend", "a time limit", r"how long|until when"),
    ("unsend", "a record for the company", r"record|company|copy kept|log"),
    ("rent", "part of a month", r"part of (a|the) month|days they (stayed|lived)|by the day"),
    ("rent", "a bill that comes later", r"after they('ve)? (left|leave|move)|arrives? (late|after)|comes? after"),
    ("rent", "money that doesn't divide", r"round|paisa|doesn't divide|left over"),
    ("rent", "who says that someone left", r"who (can )?(say|mark|tell|decide)s?.*(moved|left|out)"),
    ("rent", "shares that are settled", r"already (paid|settled)|settled (bill|share|month)"),
    ("grocery", "a delete against an edit", r"(delete|remove)s?.*(while|and).*(chang|edit)"),
    ("grocery", "ticked off and added again", r"(tick|check)(ed|s)? .*(add|again)|add.*(again|back)|twice"),
    ("grocery", "two changes at once", r"change the same thing at once"),
    ("grocery", "days without signal", r"for (many |a few |three |3 )?days|how long .*(offline|without)"),
    ("pause", "the next bill", r"next (bill|payment|charge)|bill(ing)? date|which day .*(bill|charge|pay)"),
    ("pause", "how long and how often", r"how long can a pause|how often"),
    ("pause", "what still works", r"still use|still works?"),
    ("pause", "a payment that fails", r"(payment|charge|card|autopay).*(fail|doesn't go|not go through|bounce)|fail.*(restart|start)"),
])
def test_it_asks_about_what_makes_an_idea_hard(name, about, words):
    assert re.search(words, asked(name)), f"nothing about {about}:\n{asked(name)}"


@needs_node
@pytest.mark.parametrize(("name", "words"), [("unsend", r"only until it's read|before it's read"), ("grocery", r"they can only look")])
def test_no_choice_goes_against_what_the_student_said(name, words):
    assert not re.search(words, everything(name))


@needs_node
def test_a_shared_list_is_not_taken_for_a_delivery_app():
    assert not re.search(r"driver|restaurant|placing an order", " ".join(read_all()["grocery"]["offered"]).lower())


@needs_node
def test_it_asks_what_kind_of_thing_it_is_when_nobody_said():
    assert read_all()["pause"]["first"] == "What kind of subscription is it?"


# What a student sees

FLOWS = """
<body><script>
const pause = (ms) => new Promise((done) => setTimeout(done, ms));
const errors = [];
let page, frame;
async function open(size = "1366x768") {
  frame?.remove();
  frame = document.createElement("iframe");
  [frame.width, frame.height] = size.split("x");
  frame.style.border = 0;
  frame.src = "/static/idea.html";
  document.body.append(frame);
  await new Promise((done) => (frame.onload = done));
  page = frame.contentDocument;
  frame.contentWindow.addEventListener("error", (event) => errors.push(event.message));
  frame.contentWindow.addEventListener("unhandledrejection", (event) => errors.push(String(event.reason)));
}
const $ = (selector) => page.querySelector(selector);
const $$ = (selector) => [...page.querySelectorAll(selector)];
// The page's clock runs ahead of the server, so this asks the server something each time, which takes real time.
const until = async (ready, what) => {
  for (let i = 0; i < 900; i += 1) {
    if (ready()) return;
    await (await fetch("/api/health")).text();
    await pause(10);
  }
  throw new Error(`Still waiting for ${what || ready}. The page says: ${page.querySelector("main").innerText.slice(0, 600)}`);
};
const cards = () => $$("#out .card").length;
const settled = () => !$(".wait") && !$("[data-thinking]") && $("#out").textContent.trim();
async function check(idea, app = "") {
  $("#app").value = app;
  $("#idea").value = idea;
  $("#form").requestSubmit();
  await pause(20);
  await until(settled, `an answer to ${idea}`);
}
const press = async (selector, at = 0) => {
  $$(selector)[at].click();
  await pause(20);
};
const report = (all) => {
  const out = document.createElement("pre");
  out.id = "found";
  out.textContent = JSON.stringify({ ...all, errors });
  document.body.append(out);
};
const out = {};
(async () => { STEPS })().then(() => report(out)).catch((error) => report({ error: String(error.stack) }));
</script></body>
"""

LIVE = """
  await open();
  await until(() => !$("#who").textContent.includes("may poke"), "who reads the idea");
  out.told = $("#who").textContent;
  await check("unsend a message", "Team chat app");
  out.questions = cards();
  out.reading = $(".read.ai").innerText;
  while ($(".card[data-open] [data-pick]")) await press(".card[data-open] [data-pick]");
  out.head = $(".head").innerText;
  await press(".call [data-pick]", 1);
  await press("[data-show]");
  out.plan = $(".text").innerText;
  await check("unsend a message", "Team chat app");
  out.again = cards();

  await check("pause a subscription");
  out.kind = $(".ask").innerText;
  await press("[data-which]");
  await until(() => cards(), "questions for that kind");
  out.afterKind = cards();

  await check("hello there");
  out.not = $(".ask").innerText;

  await check("nasty");
  await press("[data-pick]");
  out.nasty = { images: $$("main img").length, ran: frame.contentWindow.hacked === undefined, shown: $(".read.ai").innerText };

  await check("broken off");
  out.brokenOff = { note: $(".note-line").innerText, questions: cards() };

  await check("let us check off items and change quantities with no signal in the store, then sync up automatically", "Shared grocery list");
  out.tooFew = { note: $(".note-line").innerText, questions: cards(), open: $$(".card[data-open]").length };

  await check("unsend a message", "Team chat app");
  $(".card[data-open] .own input").focus();
  $(".card[data-open] .own input").value = "only for an ho";
  $(".card[data-open] .own input").setSelectionRange(4, 4);
  frame.contentWindow.eval("redraw(() => {})"); // as when the next question arrives
  out.typing = [page.activeElement.value, page.activeElement.selectionStart];

  await check("let someone unsend a message for everyone, even if they already saw it", "Team chat app");
  out.failed = { note: $(".note-line").innerText, questions: cards() };
  await press("[data-live]");
  await until(() => $(".read.ai") && settled(), "live questions the second time");
  out.secondTry = cards();

  sessionStorage.setItem("speclint-idea", "from the landing page");
  await open();
  await until(() => cards() && settled(), "the idea from the landing page");
  out.landing = { idea: $("#idea").value, left: sessionStorage.length };
"""

OFF = """
  const sent = [];
  await open();
  const real = frame.contentWindow.fetch;
  frame.contentWindow.fetch = (address, options) => { sent.push(`${options?.method || "GET"} ${address}`); return real.call(frame.contentWindow, address, options); };
  await until(() => !$("#who").textContent.includes("may poke"), "who reads the idea");
  out.told = $("#who").textContent;
  await check("let someone unsend a message for everyone, even if they already saw it", "Team chat app");
  out.questions = cards();
  out.text = $("main").innerText;
  out.sent = sent;
  while ($(".card[data-open] [data-pick]")) await press(".card[data-open] [data-pick]");
  await press(".call [data-pick]", 1);
  await press("[data-show]");
  out.plan = $(".text").innerText;
  await press("[data-keep]");
  out.kept = $("#size").innerText;

  out.sizes = {};
  for (const size of SIZES) {
    await open(size);
    const width = () => page.documentElement.scrollWidth - frame.contentWindow.innerWidth;
    const found = { empty: width() };
    await until(() => !$("#who").textContent.includes("may poke"), "who reads the idea");
    await check("auto-split recurring bills like rent and utilities when someone moves out mid-month", "Group expense splitter");
    found.asking = width();
    await press(".ask .pick", $$(".ask .pick").length - 1);
    found.questions = cards();
    found.open = width();
    found.hidden = [];
    for (const control of $$("main :is(a, button, select, summary, textarea, input)")) {
      if (!control.checkVisibility()) continue;
      frame.contentWindow.scrollTo(0, page.documentElement.scrollHeight);
      control.focus();
      if (control.getBoundingClientRect().top < $(".top").getBoundingClientRect().bottom - 1) found.hidden.push(control.outerHTML.slice(0, 60));
    }
    out.sizes[size] = found;
  }
"""

# The page's last script comes after the server's answer, as it can on a slow connection.
LATE = """
  const last = '<script src="/static/idea/page.js" defer></' + 'script>';
  const whole = await (await fetch("/static/idea.html")).text();
  if (!whole.includes(last)) throw new Error("page.js is loaded in another way now");
  frame = document.createElement("iframe");
  frame.srcdoc = whole.replace(last, "");
  frame.width = 360;
  document.body.append(frame);
  await new Promise((done) => (frame.onload = done));
  page = frame.contentDocument;
  await until(() => frame.contentWindow.eval("live.on !== undefined"), "the server's answer");
  await pause(50);
  out.before = $("#who").textContent;
  const below = () => $("#out").getBoundingClientRect().top - $("#form").getBoundingClientRect().bottom;
  out.moved = below();
  const script = Object.assign(page.createElement("script"), { src: "/static/idea/page.js" });
  page.head.append(script);
  await new Promise((done) => (script.onload = done));
  await pause(50);
  out.after = $("#who").textContent;
  out.moved -= below();
"""

# Every control on the page that is less than 44px high, on a screen that is touched. The browser here has a mouse, so
# the rules for touch are switched on by hand.
TOUCH = """
  const touch = () => {
    for (const sheet of page.styleSheets)
      for (const { media } of sheet.cssRules)
        if (media?.mediaText.includes("(pointer: coarse)")) media.mediaText = media.mediaText.replace("(pointer: coarse)", "(min-width: 0px)");
  };
  const measure = (found, state) => {
    for (const details of $$("details")) details.open = true;
    const controls = $$("main :is(a, button, select, summary, textarea, input)").filter((control) => control.checkVisibility());
    for (const control of controls) {
      const height = (control.type === "checkbox" ? control.closest("label") : control).getBoundingClientRect().height;
      found.seen.add(control.dataset.key?.replace(/-.*/, "") || control.id || control.className || control.tagName);
      if (height < 43.9) found.small.push(`${state}: ${control.dataset.key || control.id || control.outerHTML.slice(0, 60)} ${height}`);
    }
    for (const button of $$(":is(.call, .ask, .card) button")) {
      const card = button.closest(".call, .ask, .card");
      const edge = card.getBoundingClientRect().right - parseFloat(getComputedStyle(card).paddingRight);
      if (button.checkVisibility() && button.getBoundingClientRect().right > edge + 0.5) found.outside.push(`${state}: ${button.textContent}`);
    }
    found.sideways = Math.max(found.sideways, page.documentElement.scrollWidth - frame.contentWindow.innerWidth);
  };
  for (const size of SIZES) {
    await open(size);
    touch();
    const found = { small: [], outside: [], seen: new Set(), sideways: 0 };
    measure(found, "empty");
    await check("let someone unsend a message for everyone, even if they already saw it", "Team chat app");
    measure(found, "questions");
    await press("[data-other]");
    measure(found, "not this");
    await press("[data-other]");
    while ($(".card[data-open] [data-pick]")) {
      await press(".card[data-open] [data-pick]", 1);
      measure(found, "answering");
    }
    await press(".call [data-pick]", 1);
    await press("[data-show]");
    measure(found, "plan");
    await check("auto-split recurring bills like rent and utilities when someone moves out mid-month", "Group expense splitter");
    measure(found, "which one");
    await check("pin it");
    measure(found, "unclear");
    out[size] = { ...found, seen: [...found.seen] };
  }
"""

NASTY = "<img src=x onerror=window.hacked=1>"


def play(body):
    """What the stand-in service answers to each idea."""
    said = body["messages"][1]["content"]
    if "pause a subscription" in said and "Milk" not in said:
        return as_text([{**HEAD, "kind": {"ask": "What kind of subscription is it?", "picks": ["Milk", "Music", "Something else"]}}])
    if "hello there" in said:
        return as_text([{"not": "Type something you want to add to an app."}])
    if "nasty" in said:
        return as_text([{**HEAD, "name": NASTY, "reading": NASTY, "hard": [NASTY]}, *(ask(number, why=NASTY, choices=[{"label": NASTY, "means": NASTY}, {"label": "b", "means": "b"}]) for number in range(4))])
    if "check off items" in said:  # only two questions
        return as_text(GOOD[:3])
    if "broken off" in said:
        return as_text(GOOD[:5]) + "\n" + "x" * 20_000
    return as_text(GOOD)


@cache
def live():
    failed = []

    def status(body):
        if 'Idea: "let someone' in body["messages"][1]["content"] and not failed:
            failed.append(True)
            return 500
        return 200

    with pytest.MonkeyPatch.context() as patch, service(text=play, status=status, size=400) as server:
        for name, value in {"AI_API_KEY": KEY, "AI_BASE_URL": server.url, "AI_MODEL": "a-model"}.items():
            patch.setenv(name, value)
        found = browse(FLOWS.replace("STEPS", LIVE))
        found["asked"] = [sent["body"]["messages"][1]["content"] for sent in server.seen]
    assert "error" not in found, found["error"]
    return found


@cache
def off():
    found = browse(FLOWS.replace("STEPS", OFF).replace("SIZES", json.dumps(TOOL)))
    assert "error" not in found, found["error"]
    return found


ON = "An AI will poke holes in this, so keep your secrets out of it."
WAITING = "An AI may poke holes in this, so keep your secrets out of it."


@needs_browser
def test_live_questions_can_be_answered_and_end_in_a_plan():
    found = live()
    assert found["questions"] == 7 and HEAD["name"] in found["reading"] and HEAD["hard"][0] in found["reading"]
    assert "Everything's decided" in found["head"]
    assert "## Decided" in found["plan"] and "It does." in found["plan"]
    assert not re.search(r"undefined|\[object|null", found["plan"]) and found["errors"] == []


@needs_browser
def test_the_page_says_who_reads_the_idea():
    assert live()["told"] == ON
    assert off()["told"] == "Your idea stays in this browser."


@needs_browser
@pytest.mark.parametrize(("key", "told"), [(KEY, ON), ("", "Your idea stays in this browser.")], ids=["with a key", "without a key"])
def test_the_page_says_who_reads_the_idea_even_when_its_last_script_is_late(key, told, monkeypatch):
    """The server's answer used to be lost then, and the page never said that an idea goes to an AI service."""
    for name, value in {"AI_API_KEY": key, "AI_BASE_URL": "http://127.0.0.1:1/v1", "AI_MODEL": "a-model"}.items():
        monkeypatch.setenv(name, value)
    found = browse(FLOWS.replace("STEPS", LATE))
    assert "error" not in found, found["error"]
    assert (found["before"], found["after"]) == (WAITING, told)
    assert found["moved"] == 0  # a shorter line must not pull the page up under a thumb


@needs_browser
def test_the_same_idea_is_only_paid_for_once():
    assert live()["again"] == 7
    assert sum('Idea: "unsend a message"' in said for said in live()["asked"]) == 1


@needs_browser
def test_live_questions_get_the_situations_the_page_recognised():
    said = next(said for said in live()["asked"] if 'Idea: "let someone' in said)
    assert "Notes from other projects" in said and "alert" in said


@needs_browser
def test_it_asks_what_kind_and_then_asks_again_with_the_answer():
    found = live()
    assert "What kind of subscription is it?" in found["kind"] and found["afterKind"] == 7
    assert found["kind"].count("Something else") == 1  # the page's own
    assert any("pause a subscription" in said and "Kind of app: \"Milk\"" in said for said in found["asked"])


@needs_browser
def test_something_that_is_not_an_idea_gets_a_friendly_answer():
    assert "Type something you want to add" in live()["not"]


@needs_browser
def test_what_the_service_writes_is_only_ever_shown_as_text():
    assert live()["nasty"] == {"images": 0, "ran": True, "shown": live()["nasty"]["shown"]} and NASTY in live()["nasty"]["shown"]


@needs_browser
def test_a_failure_leaves_the_student_with_questions_and_another_try():
    found = live()
    assert found["brokenOff"]["questions"] == 4 and "may be more" in found["brokenOff"]["note"]
    assert found["failed"]["questions"] > 5 and "ready-made" in found["failed"]["note"]
    assert found["secondTry"] == 7


@needs_browser
def test_too_few_live_questions_are_replaced_and_the_first_one_is_open():
    few = live()["tooFew"]
    assert few["questions"] > 5 and few["open"] == 1 and "ready-made" in few["note"]


@needs_browser
def test_an_answer_being_typed_is_not_lost_when_the_next_question_arrives():
    assert live()["typing"] == ["only for an ho", 4]


@needs_browser
def test_an_idea_from_the_landing_page_is_checked_at_once_and_not_kept():
    assert live()["landing"] == {"idea": "from the landing page", "left": 0}


@needs_browser
def test_without_a_key_it_asks_its_own_questions_and_sends_nothing():
    found = off()
    assert found["questions"] > 5 and found["errors"] == []
    assert not [request for request in found["sent"] if not request.endswith("/api/health")]
    assert not re.search(r"\bAI\b|ready-made", found["text"])
    assert "## Decided" in found["plan"] and not re.search(r"undefined|\[object|\{\w+\}", found["plan"])
    assert "Your project so far" in found["kept"]


@needs_browser
@pytest.mark.parametrize("size", TOOL)
def test_it_fits_every_screen(size):
    found = off()["sizes"][size]
    assert max(found["empty"], found["asking"], found["open"]) <= 0 and found["questions"] > 5, found
    assert found["hidden"] == []

@cache
def touched():
    found = browse(FLOWS.replace("STEPS", TOUCH).replace("SIZES", json.dumps(TOUCHED)))
    assert "error" not in found, found["error"]
    return found


@needs_browser
@pytest.mark.parametrize("size", TOUCHED)
def test_every_control_is_big_enough_for_a_thumb(size):
    found = touched()[size]
    assert found["small"] == []
    assert {"app", "idea", "pick", "own", "twist", "other", "SUMMARY", "team", "show", "copy", "have"} <= set(found["seen"])
    assert found["sideways"] <= 0 and found["outside"] == []



# How it is put together


def test_the_page_is_served_with_everything_it_needs():
    with TestClient(main.app) as client:
        assert client.get("/idea").text == PAGE
        for path in [*re.findall(r'(?:src|href)="(/static/[^"]+)"', PAGE), "/static/idea/meaning.js", "/static/idea/features.js"]:
            assert client.get(path).status_code == 200, path


def test_the_two_big_files_wait_until_they_are_needed():
    assert "meaning.js" not in PAGE and "features.js" not in PAGE
    assert sum((STATIC / path).stat().st_size for path in re.findall(r'src="/static/([^"]+)"', PAGE)) < 500_000


def test_it_looks_and_switches_like_the_other_pages():
    tool = (STATIC / "index.html").read_text(encoding="utf-8")
    icon = r'id="themeToggle".*?(<svg.*?</svg>)'
    tags = [re.findall(r"<[^>]+>", re.search(icon, page, re.S).group(1)) for page in (PAGE, tool)]
    assert tags[0] == tags[1]
    assert '"speclint-stone-theme"' in re.search(r"<script>(.*?)</script>", PAGE, re.S).group(1)  # before the page is drawn
