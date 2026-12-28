"""Checks specs in separate processes, so that a slow one keeps only its own visitor waiting.

Some patterns in the analyzer take many seconds on text made to be slow, and Python does nothing else in the same
process while a pattern is running. More threads would not help. Another process does, because the system shares the
processor between them, and a process can be stopped halfway.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from concurrent.futures import Future
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Event, Lock, Timer

from starlette.concurrency import run_in_threadpool

from .models import SpecAnalysisRequest, SpecAnalysisResponse
from .questions import SETTINGS

ROOT = Path(__file__).resolve().parents[2]
# One visitor can fill only one of them, so three can check something slow before a fourth has to wait. Each needs about
# 30 MB, and Render's free plan has 512.
WORKERS = 4
# For one check. The slowest real specs of 12,000 characters need up to 6 seconds of a whole processor. Render's free plan
# has a tenth of one, and an attack can take half of that, so a shorter limit would refuse specs that deserve a report.
SECONDS = 150
PATIENCE = 60  # seconds to wait for a turn


class Unreadable(ValueError):
    """The text is not coherent enough to check."""


class TooSlow(Exception):
    """The check was stopped at its time limit."""


class Busy(Exception):
    """No turn came in time."""


class Worker:
    """One process, for one check at a time."""

    def __init__(self) -> None:
        self.process: subprocess.Popen | None = None
        self._starting = Lock()  # the warm-up and a first visitor can both want it started

    def start(self) -> subprocess.Popen:
        with self._starting:
            return self._start()

    def _start(self) -> subprocess.Popen:
        if self.process and self.process.poll() is None:
            return self.process
        self.stop()
        env = {name: value for name, value in os.environ.items() if name not in SETTINGS}  # it needs no AI key
        self.process = subprocess.Popen([sys.executable, "-m", "backend.app.worker"], cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        if not self.process.stdout.readline():
            raise RuntimeError("The checking process did not start.")
        return self.process

    def stop(self) -> None:
        if self.process:
            self.process.kill()
            self.process.communicate()  # waits for the end and closes both pipes
            self.process = None

    def check(self, spec: SpecAnalysisRequest, seconds: float) -> SpecAnalysisResponse:
        process = self.start()
        late = Event()
        limit = Timer(seconds, lambda: (late.set(), process.kill()))
        limit.start()
        try:
            process.stdin.write(spec.model_dump_json().encode() + b"\n")
            process.stdin.flush()
            line = process.stdout.readline()
        except OSError:
            line = b""
        finally:
            limit.cancel()
            limit.join()
        if late.is_set() or not line.endswith(b"\n"):
            # A new process takes a moment. The visitor who stopped this one waits for it, not the next one.
            self.stop()
            self.start()
            if late.is_set():
                raise TooSlow
            raise RuntimeError("The checking process stopped.")
        kind, words = json.loads(line)
        if kind == "unreadable":
            raise Unreadable(words)
        if kind == "broken":
            raise RuntimeError(f"The check failed: {words}")
        return SpecAnalysisResponse.model_validate_json(words)


@dataclass(eq=False)
class _Place:
    """A place in the line. The future gets a worker when it is this visitor's turn."""

    who: str
    worker: Future = field(default_factory=Future)


class Checks:
    """Gives each visitor one check at a time, in the order they came."""

    def __init__(self, workers: int = WORKERS, seconds: float = SECONDS, patience: float = PATIENCE) -> None:
        self.seconds = seconds
        self.patience = patience
        self._workers = [Worker() for _ in range(workers)]
        self._lock = Lock()  # held only for a moment, to change the three below
        self._idle = list(self._workers)  # the first is used first, because it is the first to be ready
        self._line: list[_Place] = []
        self._being_served: set[str] = set()

    async def check(self, who: str, spec: SpecAnalysisRequest) -> SpecAnalysisResponse:
        async with self._turn(who, self.patience) as worker:
            return await run_in_threadpool(worker.check, spec, self.seconds)

    async def warm_up(self) -> None:
        """Starts the processes one after the other, so that the first visitors don't wait for it."""
        for worker in self._workers:
            await run_in_threadpool(worker.start)

    def close(self) -> None:
        for worker in self._workers:
            worker.stop()

    @asynccontextmanager
    async def _turn(self, who: str, patience: float) -> AsyncIterator[Worker]:
        place = _Place(who)
        with self._lock:
            self._line.append(place)
            self._move_up()
        try:
            await asyncio.wait([asyncio.wrap_future(place.worker)], timeout=patience)
            with self._lock:
                if place in self._line:
                    raise Busy
            yield place.worker.result()
        finally:
            with self._lock:
                if place in self._line:
                    self._line.remove(place)
                else:
                    self._being_served.discard(who)
                    self._idle.insert(0, place.worker.result())
                    self._move_up()

    def _move_up(self) -> None:
        for place in list(self._line):
            if self._idle and place.who not in self._being_served:
                self._line.remove(place)
                self._being_served.add(place.who)
                place.worker.set_result(self._idle.pop(0))
