"""Refuse bodies that are larger than any real spec, and visitors who ask too often."""

from collections import OrderedDict, deque
from collections.abc import Callable
import ipaddress
import math
import time

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# Two specs at their longest, with every character escaped, fit in this.
MAX_REQUEST_BYTES = 320 * 1024


class RequestSizeLimit:
    """Checks the declared length first, then counts, because the length can be missing or wrong."""

    def __init__(self, app: ASGIApp, limit: int = MAX_REQUEST_BYTES) -> None:
        self.app = app
        self.limit = limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        declared = dict(scope["headers"]).get(b"content-length", b"0")
        if not declared.isdigit() or int(declared) > self.limit:
            return await self._refuse(scope, receive, send)
        body = b""
        while True:
            message = await receive()
            if message["type"] != "http.request":
                return
            body += message.get("body", b"")
            if len(body) > self.limit:
                return await self._refuse(scope, receive, send)
            if not message.get("more_body"):
                break
        sent = False

        async def replay() -> Message:
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, replay, send)

    async def _refuse(self, scope: Scope, receive: Receive, send: Send) -> None:
        await JSONResponse({"detail": "This request is too large. A spec can have up to 12,000 characters."}, status_code=413)(scope, receive, send)


def visitor(scope: Scope, on_render: bool) -> str:
    """Who is asking.

    Everything that reaches a Render service has passed through Cloudflare, which writes the address it saw in
    CF-Connecting-IP and refuses requests that bring their own. X-Forwarded-For keeps whatever the visitor put in it,
    so it is never read. Away from Render nothing sits in front, and the address of the connection is used.
    """
    if not on_render:
        return _network((scope.get("client") or ("", 0))[0]) or "unknown"
    seen = [value for name, value in scope["headers"] if name == b"cf-connecting-ip"]
    return _network(seen[0].decode("latin-1")) if len(seen) == 1 and _network(seen[0].decode("latin-1")) else "unknown"


def _network(address: str) -> str:
    """The address, or for IPv6 the /64 that one home or office gets. Empty when it is not an address."""
    try:
        parsed = ipaddress.ip_address(address.strip())
    except ValueError:
        return ""
    if parsed.version == 4:
        return str(parsed)
    if parsed.ipv4_mapped:
        return str(parsed.ipv4_mapped)
    return str(ipaddress.ip_network((int(parsed), 64), strict=False))


class Visits:
    """The times of each visitor's requests in the last minute. Kept in memory only, for one server process."""

    def __init__(self, clock: Callable[[], float] = time.monotonic, window: int = 60, most_visitors: int = 10_000) -> None:
        self.clock = clock
        self.window = window
        self.most_visitors = most_visitors
        self._times: OrderedDict[str, deque[float]] = OrderedDict()  # the visitor who was let in last is last

    def __len__(self) -> int:
        return len(self._times)

    def clear(self) -> None:
        self._times.clear()

    def wait_for(self, who: str, limit: int) -> int:
        """0 when the request may go ahead, or the seconds until the next one may."""
        now = self.clock()
        while self._times and next(iter(self._times.values()))[-1] <= now - self.window:
            self._times.popitem(last=False)
        times = self._times.get(who, deque())
        while times and times[0] <= now - self.window:
            times.popleft()
        if len(times) >= limit:
            return max(1, math.ceil(times[0] + self.window - now)) if times else self.window
        times.append(now)
        self._times[who] = times
        self._times.move_to_end(who)
        if len(self._times) > self.most_visitors:
            self._times.popitem(last=False)
        return 0


class RateLimit:
    """Analyzing and live questions have their own allowances, because they cost the most. The page and the health check are free."""

    def __init__(self, app: ASGIApp, visits: Visits, analyses: int, questions: int, requests: int, on_render: bool) -> None:
        self.app = app
        self.visits = visits
        self.costly = {"/api/analyze": ("analyze", analyses), "/api/questions": ("questions", questions)}
        self.requests = requests
        self.on_render = on_render

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in {"/", "/api/health"} or scope["path"].startswith("/static/"):
            return await self.app(scope, receive, send)
        kind, limit = self.costly.get(scope["path"], ("other", self.requests))
        if wait := self.visits.wait_for(f"{kind} {visitor(scope, self.on_render)}", limit):
            answer = JSONResponse(
                {"detail": f"Too many requests in one minute. Try again in {wait} second{'' if wait == 1 else 's'}.", "retry_after": wait},
                status_code=429,
                headers={"Retry-After": str(wait)},
            )
            return await answer(scope, receive, send)
        await self.app(scope, receive, send)
