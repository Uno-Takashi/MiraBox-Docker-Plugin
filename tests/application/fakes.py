"""In-memory stand-ins for the ports. No test reaches a real engine."""

from __future__ import annotations

from docker_plugin.application.ports import EngineError, EngineOff
from docker_plugin.domain.containers import Container
from docker_plugin.domain.usage import Sample


class FakeEngine:
    interval = 2.0

    def __init__(self, *found: Container):
        self.found = found
        self.fail: Exception | None = None
        self.reads = 0
        self.sampled: list[str] = []
        self.samples: dict[str, Exception] = {}
        self.writes: list = []
        self.write_error: Exception | None = None

    def off(self):
        self.fail = EngineOff("no engine")

    def broken(self, message="HTTP 500"):
        self.fail = EngineError(message)

    def containers(self):
        self.reads += 1
        if self.fail:
            raise self.fail
        return self.found

    def sample(self, container_id):
        self.sampled.append(container_id)
        if container_id in self.samples:
            raise self.samples[container_id]
        n = len(self.sampled)
        return Sample(n * 100, n * 400, 4, 50 * 2**20, 100 * 2**20)

    def write(self, write):
        self.writes.append((write.operation, write.container_id))
        if self.write_error:
            raise self.write_error


class FakeLog:
    def __init__(self):
        self.lines: list[tuple[str, str]] = []

    def info(self, message):
        self.lines.append(("info", message))

    def warning(self, message):
        self.lines.append(("warning", message))

    def error(self, message):
        self.lines.append(("error", message))
