"""A stand-in for the AI service, so that no test costs money."""

from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
import time

KEY = "sk-test-0123456789abcdefghij"
IDEA = {"idea": "let someone unsend a message for everyone, even if they already saw it", "app": "Team chat app"}
HEAD = {"name": "Unsend for everyone", "reading": "Take back a message after people read it.", "hard": ["already seen"], "kind": None}


def ask(number, **changes):
    return {"ask": f"Question {number}?", "why": "Because.", "choices": [{"label": "Yes", "means": "It does.", "adds": []}, {"label": "No", "means": "It doesn't.", "adds": ["refund"]}], **changes}


GOOD = [HEAD, *(ask(number) for number in range(7))]


def as_text(lines):
    return "\n".join(line if isinstance(line, str) else json.dumps(line, ensure_ascii=False) for line in lines)


class Service(BaseHTTPRequestHandler):
    """Speaks the part of the chat completions format that OpenAI, DeepSeek and others share."""

    def do_POST(self):
        plan = self.server.plan
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.seen.append({"path": self.path, "key": self.headers["Authorization"], "body": body})
        status = plan["status"](body) if callable(plan.get("status")) else plan.get("status", 200)
        if status != 200:
            self.send_response(status)
            for name, value in plan.get("headers", {}).items():
                self.send_header(name, value)
            self.end_headers()
            param = plan["param"](body) if "param" in plan else None
            self.wfile.write(json.dumps({"error": {"message": f"Incorrect API key provided: {KEY}", "code": plan.get("code"), "param": param}}).encode())
            return
        if not body["stream"]:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"choices": [{"index": 0, "message": {"role": "assistant", "content": plan.get("text", as_text(GOOD))}}]}).encode())
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        try:
            self.say(": keep-alive\n\n")
            self.piece({"role": "assistant", "content": None, "reasoning_content": '{"ask":"a thought, not an answer"}\n'})
            text = plan.get("text", as_text(GOOD))
            text = text(body) if callable(text) else text
            size = plan.get("size", 37)
            for at in range(0, len(text), size):
                time.sleep(plan.get("pause", 0))
                self.piece({"content": text[at:at + size]})
            if plan.get("drop"):
                return
            self.say('data: {"choices":[],"usage":{"total_tokens":9}}\n\n')
            self.say("data: [DONE]\n\n")
        except OSError:
            self.server.hung_up.append(True)

    def piece(self, delta):
        self.say(f"data: {json.dumps({'choices': [{'index': 0, 'delta': delta}]})}\n\n")

    def say(self, text):
        self.wfile.write(text.encode())
        self.wfile.flush()

    def log_message(self, *_):
        pass


@contextmanager
def service(**plan):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Service)
    server.plan, server.seen, server.hung_up = plan, [], []
    server.url = f"http://127.0.0.1:{server.server_port}/v1"
    Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
