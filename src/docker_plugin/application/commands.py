"""Carries out one allowed change at a time per container, away from the connection and the monitor.

Before anything is sent the containers are read again: the change is made only if the container still is in the state
the picture showed. A container stays busy until a reading taken after the change is there, and a hold that was already
going on when a change began sends nothing, even if that change is over by then.
"""

from __future__ import annotations

import threading
from collections.abc import Callable

from ..domain.containers import Container
from ..domain.gate import Write
from .monitor import Monitor
from .ports import Engine, EngineError, Log

Done = Callable[[bool], None]


def _in_a_thread(work: Callable[[], None]) -> None:
    threading.Thread(target=work, name="command", daemon=True).start()


class Commands:
    def __init__(
        self, engine: Engine, monitor: Monitor, log: Log, start: Callable[[Callable[[], None]], None] = _in_a_thread
    ):
        self._engine = engine
        self._monitor = monitor
        self._log = log
        self._start = start
        self._lock = threading.Lock()
        self._busy: dict[str, str] = {}  # container id -> operation
        self._begun: dict[str, int] = {}  # container id -> changes begun so far

    def busy(self, container_id: str) -> str | None:
        """The operation under way for the container."""
        with self._lock:
            return self._busy.get(container_id)

    def begun(self, container_id: str) -> int:
        """How many changes of the container were begun so far; a hold remembers it for `run`."""
        with self._lock:
            return self._begun.get(container_id, 0)

    def run(self, write: Write, shown: Container, begun: int, done: Done) -> bool:
        """Start the change unless one is under way or was begun since; `done(ok)` follows the reading after it."""
        with self._lock:
            if write.container_id in self._busy or begun != self._begun.get(write.container_id, 0):
                return False
            self._busy[write.container_id] = write.operation
            self._begun[write.container_id] = begun + 1
        try:
            self._start(lambda: self._work(write, shown, done))
        except Exception:
            self._release(write)
            raise
        return True

    def _release(self, write: Write) -> None:
        with self._lock:
            self._busy.pop(write.container_id, None)

    def _work(self, write: Write, shown: Container, done: Done) -> None:
        ok = self._send(write, shown)

        def finish(read: bool) -> None:
            self._release(write)
            done(ok)

        self._monitor.read_now(finish)

    def _send(self, write: Write, shown: Container) -> bool:
        try:
            now = next((c for c in self._engine.containers() if c.id == write.container_id), None)
            if now is None or (now.name, now.state) != (shown.name, shown.state):
                self._log.info(f"{write.operation}: not sent, the container changed")
                return False
            self._engine.write(write)
        except Exception as e:
            self._log.warning(f"{write.operation} failed: {e if isinstance(e, EngineError) else type(e).__name__}")
            return False
        self._log.info(f"{write.operation}: done")
        return True
