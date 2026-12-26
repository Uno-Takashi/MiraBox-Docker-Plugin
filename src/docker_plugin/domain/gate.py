"""The write gate (constitution I): the only requests that change anything, and when they may be made."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .containers import Container

WRITES = ("start", "stop", "restart")
_ID = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class Write:
    """One allowed change of one container. Nothing else can be built, so nothing else can be sent."""

    operation: str
    container_id: str

    def __post_init__(self) -> None:
        if self.operation not in WRITES:
            raise ValueError("not an allowed operation")
        if not _ID.fullmatch(self.container_id):
            raise ValueError("not a full container id")


def write_for(setting: str, container: Container) -> Write | None:
    """What holding the key would do to the container now; None when nothing is allowed."""
    if setting == "restart":
        operation = "restart" if container.state in ("running", "restarting", "exited", "created") else None
    elif container.state in ("running", "restarting"):
        operation = "stop"
    elif container.state in ("exited", "created"):
        operation = "start"
    else:  # paused, removing, dead: nothing is certain to work
        operation = None
    return Write(operation, container.id) if operation and _ID.fullmatch(container.id) else None
