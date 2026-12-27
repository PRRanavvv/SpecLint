"""What only a real browser can tell: where the landing page's header links land, and whether the tool's parts fit.

Uses the Edge or Chrome that is already installed, and is skipped where there is none.
"""

from contextlib import suppress
from functools import cache, partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from threading import Thread

import pytest
from fastapi.testclient import TestClient

from backend.app import main
from backend.app.main import WORKSPACE_HEADER, app

FRONTEND = Path(__file__).parents[1] / "frontend"
PLACES = (
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)
BROWSER = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "msedge", *PLACES))), None)
pytestmark = pytest.mark.skipif(not BROWSER, reason="needs Edge or Chrome")

DESKTOPS = ["1366x650", "1366x768", "1440x900"]
PHONES = ["360x740", "390x844"]
SMALL_PHONES = ["320x640", *PHONES]
TEXTS = {
    "seven": "Students can create a group chat for their project. Anyone in the group can add or remove people. Messages should load fast.",
    "unsure": "Delete the worksheet.",
    "unnamed": "It should sync with the calendar automatically.",
    "unread": "Reports are nice and the thing.",
    "long": "Teachers can assign weekly project review sessions. Anyone can delete any review session. Sessions should load quickly.",
}
TOOL = ["360x740", "390x844", "768x1024", "1024x600", "1366x650", "1440x900"]

# Presses each link in a frame of that size and notes where its section is once the page has stopped.
MEASURE = """
<body><script>
const pause = (ms) => new Promise((done) => setTimeout(done, ms));
async function open(size, address) {
  const frame = document.createElement("iframe");
  [frame.width, frame.height] = size.split("x");
  frame.style.border = 0;
  frame.src = address;
  document.body.append(frame);
  await new Promise((done) => (frame.onload = done));
  await frame.contentDocument.fonts.ready;
  return frame;
}
async function measure(size) {
  const frame = await open(size, "/static/landing.html");
  const page = frame.contentDocument;
  const box = (selector) => page.querySelector(selector).getBoundingClientRect();
  const found = {};
  for (const link of page.querySelectorAll(".top nav a[href^='#'], .top .btn")) {
    if (!link.checkVisibility()) continue;
    frame.contentWindow.scrollTo(0, 0);
    link.click();
    await pause(150);
    const [first, last] = { "#how": ["#how h2", "#rows"], "#graph": ["#graph h2", ".data summary"], "#limits": ["#limits h2", "#limits .src"], "#idea": ["#ideaForm", "#ideaForm"] }[link.hash];
    const covers = [".top", ...(innerWidthOf(frame) < 861 ? [".stage"] : [])].map((cover) => box(cover).bottom);
    found[link.hash] = { above: Math.round(box(first).top - Math.max(...covers)), below: Math.round(frame.height - box(last).bottom) };
  }
  frame.remove();
  return found;
}

// The tool at its fullest: Context open and a message in the editor. Then the focus goes to things that are above the window.
async function measureTool(size) {
  const frame = await open(size, "/static/index.html");
  const page = frame.contentDocument;
  await pause(300);
  const box = (selector) => page.querySelector(selector).getBoundingClientRect();
  type(page, Array(40).fill("Students can rate food.").join("\\n"));
  page.querySelector("#contextButton").click();
  await pause(50);
  const reach = Math.round(frame.contentWindow.innerHeight - box(".editor").bottom);
  page.querySelector("#editorStatus").hidden = false;
  page.querySelector("#editorStatus").innerHTML = "<p><strong>A message</strong>That takes two lines of text on a phone, or more than that.</p>";
  await pause(50);
  const found = { reach, writing: Math.round(box("#specInput").height), below: Math.round(box(".editor").bottom - box(".bottom").bottom), sideways: page.documentElement.scrollWidth - frame.contentWindow.innerWidth, hidden: [] };
  for (const control of page.querySelectorAll("main :is(a, button, select, summary, textarea, input)")) {
    if (!control.checkVisibility()) continue;
    frame.contentWindow.scrollTo(0, page.documentElement.scrollHeight);
    control.focus();
    if (control.getBoundingClientRect().top < box(".top").bottom - 1) found.hidden.push(control.id || control.textContent.trim().slice(0, 30));
  }
  frame.remove();
  return found;
}
// The words the tool opens with when the landing page passes an idea on, and what is seen of the sample before that.
async function measureIdea() {
  sessionStorage.setItem("speclint-idea", "Students can rate food.");
  const frame = await open("1366x650", "/static/index.html");
  const page = frame.contentDocument;
  const found = { text: page.querySelector("#specInput").value, title: page.querySelector("#titleInput").value, shown: page.querySelector("#specInput").checkVisibility({ visibilityProperty: true }), left: sessionStorage.length };
  frame.remove();
  return found;
}

// The page's clock runs ahead of the server, so this asks the server something each time, which takes real time.
const until = async (ready) => {
  for (let i = 0; i < 600; i += 1) {
    if (ready()) return;
    await (await fetch("/api/health")).text();
    await pause(10);
  }
  throw new Error(`Still waiting for ${ready}`);
};
const type = (page, text) => {
  const input = page.querySelector("#specInput");
  input.value = text;
  input.dispatchEvent(new Event("input"));
};
const check = async (page, text) => {
  type(page, text);
  page.querySelector("#analyzeButton").click();
  await until(() => page.querySelector("#staleNote").hidden && page.querySelector("#analyzeButton").textContent === "Check it");
  await pause(300);
};

// The lines of text a phone shows between the headline and the first issue.
function linesAbove(page) {
  const [from, to] = [page.querySelector("#issuesHeading").getBoundingClientRect().bottom, page.querySelector("#issuesList > li").getBoundingClientRect().top];
  const middles = [page.querySelector("#issueFilter").getBoundingClientRect()];
  const words = page.createTreeWalker(page.querySelector("#report"), NodeFilter.SHOW_TEXT);
  while (words.nextNode()) {
    const box = words.currentNode.parentElement;
    if (!words.currentNode.textContent.trim() || !box.checkVisibility() || box.closest(".hidden-label, select")) continue;
    const range = page.createRange();
    range.selectNodeContents(words.currentNode);
    middles.push(...range.getClientRects());
  }
  const lines = middles.map((box) => (box.top + box.bottom) / 2).filter((middle) => middle > from && middle < to).sort((one, two) => one - two);
  return lines.filter((middle, index) => !index || middle - lines[index - 1] > 9).length;
}
async function measureLines(size) {
  localStorage.clear(); // nothing is decided yet
  const frame = await open(size, "/static/index.html");
  const page = frame.contentDocument;
  page.documentElement.style.scrollbarWidth = "none"; // it takes no room on a phone
  await pause(200);
  const found = { sample: linesAbove(page) };
  type(page, "Students can rate food.");
  found.changed = linesAbove(page);
  for (const [name, text] of Object.entries(TEXTS)) {
    await check(page, text);
    found[name] = linesAbove(page);
  }
  page.querySelector('[data-action="decide"]').click();
  page.querySelector(".settle").elements.decisionNote.value = "Yes";
  page.querySelector(".settle").elements.owner.value = "Sam";
  page.querySelector(".settle").requestSubmit();
  await until(() => page.querySelector("#shortText").textContent.includes("decided"));
  found.decided = linesAbove(page);
  found.says = page.querySelector("#shortText").textContent;
  frame.remove();
  return found;
}

// How tall the box is with little text, more, less again, and far too much.
async function measureBox(size) {
  const frame = await open(size, "/static/index.html");
  const page = frame.contentDocument;
  await pause(200);
  const [input, editor] = [page.querySelector("#specInput"), page.querySelector(".editor")];
  const spare = () => input.clientHeight - input.scrollHeight;
  const found = { sample: editor.offsetHeight };
  const line = "Students can rate food.";
  const typed = [1, 3, 8, 9, 8, 2, 40].map((count) => {
    type(page, Array(count).fill(line).join("\\n"));
    return { count, tall: input.offsetHeight, fits: spare() >= 0, at: Math.round(input.getBoundingClientRect().top + frame.contentWindow.scrollY) };
  });
  found.typed = typed;
  found.tallest = editor.offsetHeight;
  type(page, line);
  found.held = input.offsetHeight;
  page.querySelector("#exampleSelect").value = "1";
  page.querySelector("#exampleSelect").dispatchEvent(new Event("change"));
  await pause(100);
  found.replaced = input.offsetHeight;
  frame.remove();
  return found;
}
const innerWidthOf = (frame) => frame.contentWindow.innerWidth;
const report = (all) => {
  const out = document.createElement("pre");
  out.id = "found";
  out.textContent = JSON.stringify(all);
  document.body.append(out);
};
(async () => {
  const all = {};
  for (const size of SIZES) all[size] = await measure(size);
  all.idea = await measureIdea();
  all.lines = {};
  for (const size of SMALL) all.lines[size] = await measureLines(size);
  all.box = {};
  for (const size of TOOL) all.box[size] = await measureBox(size);
  all.tool = {};
  for (const size of TOOL) all.tool[size] = await measureTool(size);
  report(all);
})().catch((error) => report({ error: String(error.stack) }));
</script></body>
"""


def landings():
    found = measured_once()
    assert "error" not in found, found["error"]
    return found


@cache
def measured_once():
    return browse(MEASURE.replace("SIZES", json.dumps(DESKTOPS + PHONES)).replace("TOOL", json.dumps(TOOL)).replace("SMALL", json.dumps(SMALL_PHONES)).replace("TEXTS", json.dumps(TEXTS)))


def browse(script):
    """Runs a page of measurements next to the real site and API, and gives back what it found."""
    class Handler(SimpleHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/api/"):
                return self.ask_the_api()
            if self.path != "/measure":
                return super().do_GET()
            page = ("<!doctype html>" + script).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(page)

        def do_POST(self):
            self.ask_the_api()

        def ask_the_api(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            passed_on = {name: value for name, value in self.headers.items() if name in ("Content-Type", WORKSPACE_HEADER)}
            main.visits.clear()  # one page asks for all sizes, so it would look like one busy visitor
            answer = api.request(self.command, self.path, content=body, headers=passed_on)
            self.send_response(answer.status_code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            with suppress(ConnectionError):  # the page may have moved on
                self.wfile.write(answer.content)

        def log_message(self, *_):
            pass

    api = TestClient(app)
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(FRONTEND)))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            options = ["--headless=new", "--no-first-run", "--no-sandbox", "--force-prefers-reduced-motion", "--virtual-time-budget=60000", f"--user-data-dir={profile}"]
            page = subprocess.run([BROWSER, *options, "--dump-dom", f"http://127.0.0.1:{server.server_port}/measure"], capture_output=True, encoding="utf-8", timeout=90).stdout
    finally:
        server.shutdown()
    found = re.search(r'<pre id="found">(.*?)</pre>', page, re.S)
    return json.loads(html.unescape(found.group(1))) if found else {"error": "The page did not finish."}  # remembered either way


@pytest.mark.parametrize("size", DESKTOPS)
@pytest.mark.parametrize("link", ["#how", "#graph", "#limits", "#idea"])
def test_a_header_link_shows_its_whole_section(size, link):
    """At 1366x650 "How it works" used to land 80px too low, which cut off the last question."""
    place = landings()[size][link]
    assert place["above"] >= 0 and place["below"] >= 0, place


@pytest.mark.parametrize("size", PHONES)
def test_the_header_link_on_a_phone_shows_the_whole_box(size):
    assert list(landings()[size]) == ["#idea"]  # the other links don't fit there
    place = landings()[size]["#idea"]
    assert place["above"] >= 0 and place["below"] >= 0, place


@pytest.mark.parametrize("size", TOOL)
def test_the_tools_editor_holds_everything_in_it(size):
    """On a phone, opening Context used to push the text and the buttons out of the box."""
    tool = landings()["tool"][size]
    assert tool["below"] >= 0 and tool["writing"] >= 120, tool
    assert tool["sideways"] <= 0
    if size in ("1366x650", "1440x900"):  # "Check it" stays in sight, however long the text
        assert tool["reach"] >= 0, tool


@pytest.mark.parametrize("size", TOOL)
def test_the_header_never_covers_what_has_the_focus(size):
    assert landings()["tool"][size]["hidden"] == []


def test_an_idea_from_the_landing_page_is_in_the_editor():
    assert landings()["idea"] == {"text": "Students can rate food.", "title": "", "shown": True, "left": 0}


@pytest.mark.parametrize("size", SMALL_PHONES)
def test_a_phone_shows_at_most_three_lines_above_the_first_issue(size):
    lines = landings()["lines"][size]
    assert lines.pop("says") == "1 decided, 3 smaller gaps open."
    assert set(lines) == {"sample", "changed", *TEXTS, "decided"} and all(1 < count <= 3 for count in lines.values()), lines


@pytest.mark.parametrize("size", TOOL)
def test_the_text_box_fits_its_text(size):
    box = landings()["box"][size]
    width, height = map(int, size.split("x"))
    today = 440 if 768 <= width < 960 else min(max(380, 0.62 * height), 480) if width < 768 else min(max(420, height - 104), 600)
    assert box["sample"] < today - 40 and box["tallest"] <= today + 1, box  # shorter than it always was, and never taller
    fullest = box["typed"][-1]["tall"]
    assert all(step["fits"] or step["tall"] == fullest for step in box["typed"]) and not box["typed"][-1]["fits"]  # then it scrolls


@pytest.mark.parametrize("size", TOOL)
def test_the_text_box_does_not_jump_while_someone_types(size):
    box = landings()["box"][size]
    heights = [step["tall"] for step in box["typed"]]
    assert heights == sorted(heights) and len({step["at"] for step in box["typed"]}) == 1, box  # it only grows, downwards
    assert box["held"] == heights[-1] > box["replaced"]  # it fits again once the text is replaced
