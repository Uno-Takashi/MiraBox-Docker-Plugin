"""Ports: what the application needs from the outside, as protocols the adapters implement."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from ..domain.containers import Container
from ..domain.gate import Write
from ..domain.usage import Sample


class EngineError(Exception):
    """A request that failed. The message is safe to log: a kind or a status code, never a name or an answer."""


class EngineOff(EngineError):
    """There is no engine to talk to: its pipe or socket does not exist or refuses."""


class Engine(Protocol):
    interval: float  # seconds between two reads

    def containers(self) -> Sequence[Container]:
        """Every container, stopped ones too; raises EngineOff or EngineError."""

    def sample(self, container_id: str) -> Sample:
        """The counters of a running container; raises EngineError."""

    def write(self, write: Write) -> None:
        """Send one allowed change and wait for its end; raises EngineError."""


class Log(Protocol):
    def info(self, message: str) -> None: ...
    def warning(self, message: str) -> None: ...
    def error(self, message: str) -> None: ...
