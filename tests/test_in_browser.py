"""What only a real browser can tell: where the header links of the landing page land.

Uses the Edge or Chrome that is already installed, and is skipped where there is none.
"""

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

# Presses each link in a frame of that size and notes where its section is once the page has stopped.
MEASURE = """
<body><script>
const pause = (ms) => new Promise((done) => setTimeout(done, ms));
async function measure(size) {
  const frame = document.createElement("iframe");
  [frame.width, frame.height] = size.split("x");
  frame.style.border = 0;
  frame.src = "/static/landing.html";
  document.body.append(frame);
  await new Promise((done) => (frame.onload = done));
  const page = frame.contentDocument;
  await page.fonts.ready;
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
const innerWidthOf = (frame) => frame.contentWindow.innerWidth;
(async () => {
  const all = {};
  for (const size of SIZES) all[size] = await measure(size);
  const out = document.createElement("pre");
  out.id = "found";
  out.textContent = JSON.stringify(all);
  document.body.append(out);
})();
</script></body>
"""


@cache
def landings():
    class Handler(SimpleHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/measure":
                return super().do_GET()
            page = ("<!doctype html>" + MEASURE.replace("SIZES", json.dumps(DESKTOPS + PHONES))).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(page)

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(FRONTEND)))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            options = ["--headless=new", "--no-first-run", "--no-sandbox", "--force-prefers-reduced-motion", "--virtual-time-budget=20000", f"--user-data-dir={profile}"]
            page = subprocess.run([BROWSER, *options, "--dump-dom", f"http://127.0.0.1:{server.server_port}/measure"], capture_output=True, encoding="utf-8", timeout=90).stdout
    finally:
        server.shutdown()
    return json.loads(html.unescape(re.search(r'<pre id="found">(.*?)</pre>', page, re.S).group(1)))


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
