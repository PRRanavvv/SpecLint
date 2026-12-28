"""What browsers may do with the pages. Vercel sends the same rules, so vercel.json is the one place they are written."""

import json
from pathlib import Path

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

HOSTING = Path(__file__).resolve().parents[2] / "vercel.json"
RULES = {header["key"]: header["value"] for header in json.loads(HOSTING.read_text(encoding="utf-8"))["headers"][0]["headers"]}
# FastAPI's own viewer loads its script from another site.
VIEWERS = {"/docs", "/redoc"}


class BrowserRules:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def send_with_rules(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.update(RULES)
                if scope["path"] in VIEWERS:
                    headers["Content-Security-Policy"] = "frame-ancestors 'none'"
            await send(message)

        await self.app(scope, receive, send_with_rules)
