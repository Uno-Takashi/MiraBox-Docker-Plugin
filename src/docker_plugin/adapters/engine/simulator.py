"""Invented containers, for tests and development without Docker (DOCKER_PLUGIN_SIMULATOR).

`1` uses the containers below. A path names a JSON file that is read again every time: "off", "fail", or a list of
`{"name", "state", "health", "exit_code", "cpu", "memory", "folder"}` (cpu in percent of a core, memory in MB). Changes
are applied in memory on top of it, and with a file each is also written to `<file>.writes`, one line per change.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from pathlib import Path

from ...application.ports import EngineError, EngineOff
from ...domain.containers import Container, display_name
from ...domain.gate import Write
from ...domain.usage import Sample

MB = 1024 * 1024
LIMIT = 4096 * MB
SECOND = 1_000_000_000
PROCESSORS = 4
INVENTED = [
    {"name": "web", "state": "running", "cpu": 37, "memory": 412},
    {"name": "api-gateway", "state": "running", "health": "healthy", "cpu": 215, "memory": 3482},
    {"name": "database", "state": "running", "health": "unhealthy", "cpu": 1, "memory": 96},
    {"name": "worker-2", "state": "exited", "exit_code": 137},
    {"name": "quiet_heron", "state": "exited", "exit_code": 0, "folder": "/work/sample-project"},
]


def invented_id(name: str) -> str:
    return hashlib.sha256(name.encode()).hexdigest()


class SimulatedEngine:
    def __init__(self, script: str, clock=time.monotonic):
        self._file = None if script == "1" else Path(script)
        self.interval = 2.0 if self._file is None else 0.2
        self._clock = clock
        self._lock = threading.Lock()  # the monitor and a command may ask at the same time
        self._changed: dict[str, str] = {}

    def _entries(self) -> list[dict]:
        if self._file is None:
            return INVENTED
        try:
            script = json.loads(self._file.read_text(encoding="utf-8"))
        except (OSError, ValueError):  # being replaced
            raise EngineError("simulated file not readable") from None
        if script == "off":
            raise EngineOff("simulated")
        if script == "fail":
            raise EngineError("simulated failure")
        return script

    def containers(self) -> tuple[Container, ...]:
        with self._lock:
            changed = dict(self._changed)
        found = []
        for e in self._entries():
            id = invented_id(e["name"])
            state, health, code = e["state"], e.get("health"), e.get("exit_code")
            if id in changed:
                state, health, code = changed[id], None, 0
            label = display_name(e["name"], {"devcontainer.local_folder": e.get("folder", "")})
            found.append(Container(id, e["name"], label, state, health, code))
        return tuple(found)

    def sample(self, container_id: str) -> Sample:
        entry = next((e for e in self._entries() if invented_id(e["name"]) == container_id), None)
        if entry is None:
            raise EngineError("HTTP 404")
        passed = int(self._clock() * SECOND)
        used = int(passed * entry.get("cpu", 0) / 100)
        return Sample(used, passed * PROCESSORS, PROCESSORS, entry.get("memory", 0) * MB, LIMIT)

    def write(self, write: Write) -> None:
        if all(c.id != write.container_id for c in self.containers()):
            raise EngineError("HTTP 404")
        with self._lock:
            self._changed[write.container_id] = "exited" if write.operation == "stop" else "running"
            if self._file is not None:
                with open(f"{self._file}.writes", "a", encoding="utf-8") as f:
                    f.write(f"{write.operation} {write.container_id}\n")
