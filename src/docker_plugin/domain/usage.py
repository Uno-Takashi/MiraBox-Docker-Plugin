"""Processor and memory use of a running container, counted as `docker stats` counts them."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Sample:
    """One reading of the engine's counters."""

    cpu: int  # processor time the container used, in nanoseconds
    system: int  # processor time of the whole machine, in nanoseconds
    processors: int
    memory: int | None  # bytes, without the file cache that can be dropped
    limit: int | None  # bytes


@dataclass(frozen=True)
class Usage:
    cpu: float | None  # percent of one processor core; None until there are two samples
    memory: int | None
    limit: int | None


def usage(before: Sample | None, now: Sample) -> Usage:
    return Usage(_cpu(before, now), now.memory, now.limit)


def _cpu(before: Sample | None, now: Sample) -> float | None:
    if before is None:
        return None
    used, passed = now.cpu - before.cpu, now.system - before.system
    if used < 0 or passed <= 0:  # the container was restarted, or no time passed
        return None
    return used / passed * now.processors * 100
