"""A client of the Docker Engine API with exactly the requests of contracts/engine.md (tests/test_requests.py)."""

from __future__ import annotations

import http.client
import json
import re
from collections.abc import Callable

from ...application.ports import EngineError, EngineOff
from ...domain.containers import Container
from ...domain.gate import Write
from ...domain.usage import Sample
from . import parse
from .transport import Connect

NEWEST_API = (1, 56)  # the newest version this client was tried with; an older engine is asked in its own version
READ_LIMIT = 5.0  # seconds without an answer
WRITE_LIMIT = 120.0  # stopping waits for the container's own grace period (10 s unless it asks for more)
MOST_BYTES = 32 * 1024 * 1024
_ID = re.compile(r"[0-9a-f]{64}")


class _Connection(http.client.HTTPConnection):
    def __init__(self, connect: Connect, timeout: float):
        super().__init__("docker", timeout=timeout)
        self._open = connect

    def connect(self) -> None:
        self.sock = self._open(self.timeout)


class DockerEngine:
    interval = 2.0

    def __init__(self, connect: Connect):
        self._connect = connect
        self._version: str | None = None

    # --- the port ---
    def containers(self) -> tuple[Container, ...]:
        return self._versioned(lambda v: parse.containers(self._get(f"/v{v}/containers/json?all=1")))

    def sample(self, container_id: str) -> Sample:
        if not _ID.fullmatch(container_id):
            raise EngineError("not a full container id")
        path = f"/containers/{container_id}/stats?stream=false&one-shot=true"
        return self._versioned(lambda v: parse.sample(self._get(f"/v{v}{path}")))

    def write(self, write: Write) -> None:
        path = f"/containers/{write.container_id}/{write.operation}"
        self._versioned(lambda v: self._request("POST", f"/v{v}{path}", WRITE_LIMIT, (204, 304)))

    # --- requests ---
    def _versioned[T](self, ask: Callable[[str], T]) -> T:
        version = self._version or self._negotiate()
        self._version = version
        return ask(version)

    def _negotiate(self) -> str:
        _, headers = self._request("GET", "/_ping", READ_LIMIT, (200,))
        found = re.fullmatch(r"(\d+)\.(\d+)", headers.get("Api-Version") or "")
        if not found:
            raise EngineError("unexpected answer")
        major, minor = min((int(found[1]), int(found[2])), NEWEST_API)
        return f"{major}.{minor}"

    def _get(self, path: str) -> object:
        body, _ = self._request("GET", path, READ_LIMIT, (200,))
        try:
            return json.loads(body)
        except ValueError:
            raise EngineError("unexpected answer") from None

    def _request(
        self, method: str, path: str, timeout: float, good: tuple[int, ...]
    ) -> tuple[bytes, http.client.HTTPMessage]:
        connection, response = _Connection(self._connect, timeout), None
        try:
            connection.request(method, path, headers={"Connection": "close"})
            response = connection.getresponse()
            body = response.read(MOST_BYTES + 1)
            status, headers = response.status, response.headers
        except TimeoutError:
            raise EngineError("no answer in time") from None
        except EngineOff:
            self._version = None  # another version may be started next
            raise
        except (OSError, http.client.HTTPException) as e:
            self._version = None
            raise EngineError(f"connection failed ({type(e).__name__})") from None
        finally:
            if response is not None:
                response.close()  # an answer that was not read to its end keeps the connection open
            connection.close()
        if len(body) > MOST_BYTES:
            raise EngineError("answer too long")
        if status not in good:
            if status == 400:  # what an engine answers that no longer speaks this version
                self._version = None
            raise EngineError(f"HTTP {status}")  # the engine's message can hold names: never passed on
        return body, headers
