"""For systems without Stream Dock: never talks to an engine, so a developer's own Docker stays untouched."""

from __future__ import annotations

from ...application.ports import EngineError, EngineOff, Log
from ...domain.containers import Container
from ...domain.gate import Write
from ...domain.usage import Sample


class NoEngine:
    interval = 60.0

    def __init__(self, system: str, log: Log):
        log.warning(f"{system} is not supported: no engine is read")

    def containers(self) -> tuple[Container, ...]:
        raise EngineOff("not supported")

    def sample(self, container_id: str) -> Sample:
        raise EngineError("not supported")

    def write(self, write: Write) -> None:
        raise EngineError("not supported")
