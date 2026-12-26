"""What is known about a container, the state a display shows, and the counts (data-model.md)."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

DEV_FOLDER = "devcontainer.local_folder"
_RANDOM_NAME = re.compile(r"[a-z]+_[a-z]+[0-9]?")  # the names Docker invents, such as "quiet_heron"
_UP = ("running", "paused", "restarting")


@dataclass(frozen=True)
class Container:
    id: str
    name: str  # Docker's name, the one kept in the settings
    label: str  # the name to show
    state: str  # Docker's word: created, running, paused, restarting, removing, exited, dead
    health: str | None = None  # starting, healthy, unhealthy; None without a health check
    exit_code: int | None = None


@dataclass(frozen=True)
class Counts:
    running: int
    total: int
    unhealthy: int
    restarting: int

    @property
    def stopped(self) -> int:
        return self.total - self.running


def display_name(name: str, labels: Mapping[str, str]) -> str:
    """The container's name; for a dev container with an invented name, its project folder's name."""
    folder = labels.get(DEV_FOLDER)
    if isinstance(folder, str) and _RANDOM_NAME.fullmatch(name):
        last = re.split(r"[\\/]", folder.rstrip("\\/"))[-1]
        if last and last.isascii() and last.isprintable():
            return last
    return name


def is_up(container: Container) -> bool:
    return container.state in _UP


def ordered(containers: Iterable[Container]) -> tuple[Container, ...]:
    """Running ones first, then by the name shown. A label that several share gives way to their own names."""
    containers = tuple(containers)
    used = Counter(c.label for c in containers)
    apart = (replace(c, label=c.name) if used[c.label] > 1 else c for c in containers)
    return tuple(sorted(apart, key=lambda c: (not is_up(c), c.label.lower(), c.name)))


def counts(containers: Sequence[Container]) -> Counts:
    return Counts(
        running=sum(is_up(c) for c in containers),
        total=len(containers),
        unhealthy=sum(c.state == "running" and c.health == "unhealthy" for c in containers),
        restarting=sum(c.state == "restarting" for c in containers),
    )


def shown_state(container: Container) -> str:
    """The state of the pictures (design/states-container.json)."""
    if container.state == "running":
        return container.health or "running"
    if container.state == "exited":
        return "exited" if container.exit_code else "stopped"
    return container.state if container.state in ("paused", "restarting", "created", "removing", "dead") else "other"
