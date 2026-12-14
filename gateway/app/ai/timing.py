"""Monotonic spans scoped to a single assistant request."""

from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter

request_trace = ContextVar("request_trace", default=None)


@contextmanager
def span(stage):
    trace = request_trace.get()
    if trace is None:
        yield
        return
    started = perf_counter()
    try:
        yield
    finally:
        durations = trace["timings_ms"]
        durations[stage] = round(durations.get(stage, 0) + (perf_counter() - started) * 1000, 3)
