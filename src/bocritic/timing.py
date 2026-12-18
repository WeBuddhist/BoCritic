"""Stopwatch: how long each stage of a run takes, for the volume benchmark.

``with stopwatch() as seconds: propose_edition(...)`` fills ``seconds`` with the seconds spent in
each stage of the runs inside it. A stage inside another counts only towards itself (the KenLM
weigher's time is not also weighing time), so the stages add up to the time of the run. Outside
a stopwatch, stages cost nothing but a context-variable lookup.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter

_running: ContextVar[_Stopwatch | None] = ContextVar("stopwatch", default=None)


class _Stopwatch:
    def __init__(self) -> None:
        self.seconds: dict[str, float] = {}
        # Each stage being timed: its name, when it started, and the time spent in stages inside it.
        self._open: list[list] = []

    def start(self, name: str) -> None:
        self._open.append([name, perf_counter(), 0.0])

    def stop(self) -> None:
        name, started, inner = self._open.pop()
        elapsed = perf_counter() - started
        self.seconds[name] = self.seconds.get(name, 0.0) + elapsed - inner
        if self._open:
            self._open[-1][2] += elapsed


@contextmanager
def stopwatch() -> Iterator[dict[str, float]]:
    """Time the stages of the runs inside: seconds by stage."""
    watch = _Stopwatch()
    token = _running.set(watch)
    try:
        yield watch.seconds
    finally:
        _running.reset(token)


@contextmanager
def stage(name: str) -> Iterator[None]:
    """Count the time inside towards stage ``name`` when a stopwatch is running."""
    watch = _running.get()
    if watch is None:
        yield
        return
    watch.start(name)
    try:
        yield
    finally:
        watch.stop()
