"""The Unix socket, against a server of our own in a temporary folder."""

import socket
import sys
import tempfile
import threading
from pathlib import Path

import pytest

from docker_plugin.adapters.engine.client import DockerEngine
from docker_plugin.adapters.engine.transport import connect_unix
from docker_plugin.application.ports import EngineError, EngineOff
from tests.adapters.engine.fake_engine import ID

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Windows uses the named pipe")
LIST = b'[{"Id": "%s", "Names": ["/web"], "State": "running"}]' % ID.encode()


@pytest.fixture
def folder():
    with tempfile.TemporaryDirectory(prefix="dp") as short:  # a socket's path must be short on macOS
        yield Path(short)


def answer(server, count):
    for _ in range(count):
        connection, _ = server.accept()
        with connection:
            request = connection.recv(4096)
            body = b"OK" if request.startswith(b"GET /_ping") else LIST
            head = b"HTTP/1.1 200 OK\r\nApi-Version: 1.50\r\nContent-Length: %d\r\n\r\n" % len(body)
            connection.sendall(head + body)


def test_the_first_socket_that_answers_is_used(folder):
    stale, path = folder / "stale.sock", folder / "docker.sock"
    with socket.socket(socket.AF_UNIX) as gone:
        gone.bind(str(stale))  # a file left behind by an engine that ended: it refuses
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(str(path))
        server.listen()
        thread = threading.Thread(target=answer, args=(server, 2), daemon=True)
        thread.start()
        engine = DockerEngine(connect_unix((str(folder / "missing.sock"), str(stale), str(path))))
        assert [c.name for c in engine.containers()] == ["web"]
        thread.join(2)


def test_no_socket_means_no_engine(folder):
    with pytest.raises(EngineOff):
        connect_unix((str(folder / "missing.sock"),))(1)


def test_a_socket_that_cannot_be_opened_is_an_error(folder):
    with pytest.raises(EngineError) as e:
        connect_unix((str(folder / ("x" * 200)),))(1)  # too long for a socket's path
    assert not isinstance(e.value, EngineOff) and "x" * 20 not in str(e.value)
