"""The Windows named pipe, against a pipe of our own with a random name."""

import sys
import threading
import uuid

import pytest

from docker_plugin.adapters.engine import transport
from docker_plugin.adapters.engine.client import DockerEngine
from docker_plugin.application.ports import EngineError, EngineOff
from docker_plugin.domain.gate import Write
from tests.adapters.engine.fake_engine import ID

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="named pipes are Windows only")

DUPLEX, OVERLAPPED = 0x3, 0x40000000


class PipeServer:
    """Answers `answers` one connection after another; None: reads the request and never answers."""

    def __init__(self, *answers):
        self.name = rf"\\.\pipe\docker-plugin-tests-{uuid.uuid4().hex}"
        self.requests: list[bytes] = []
        self.release = threading.Event()
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._serve, args=(answers,), daemon=True)
        self._thread.start()
        assert self._ready.wait(5)

    def _serve(self, answers):
        import _winapi

        handles = [_winapi.CreateNamedPipe(self.name, DUPLEX, 0, len(answers), 65536, 65536, 0, 0) for _ in answers]
        self._ready.set()
        for handle, answer in zip(handles, answers, strict=True):
            try:
                _winapi.ConnectNamedPipe(handle, overlapped=False)
            except OSError as e:
                if e.winerror != _winapi.ERROR_PIPE_CONNECTED:
                    raise
            self.requests.append(_winapi.ReadFile(handle, 65536)[0])
            if answer is None:
                self.release.wait(5)
            else:
                _winapi.WriteFile(handle, answer)
                try:
                    _winapi.ReadFile(handle, 1)  # until the client closes: closing first would drop the answer
                except OSError:
                    pass
            _winapi.CloseHandle(handle)


def http(body: bytes, status=b"200 OK"):
    # "Connection: close", as the real engine answers: http.client then closes its side before the body was read
    head = b"HTTP/1.1 %s\r\nApi-Version: 1.50\r\nConnection: close\r\nContent-Length: %d\r\n\r\n"
    return head % (status, len(body)) + body


def test_a_list_and_a_write_over_the_pipe():
    listing = b'[{"Id": "%s", "Names": ["/web"], "State": "running", "Status": "%s"}]' % (ID.encode(), b"x" * 200_000)
    server = PipeServer(http(b"OK"), http(listing), b"HTTP/1.1 204 No Content\r\n\r\n")
    engine = DockerEngine(transport.connect_pipe(server.name))
    assert [c.name for c in engine.containers()] == ["web"]
    engine.write(Write("start", ID))
    assert server.requests[2].startswith(b"POST /v1.50/containers/" + ID.encode() + b"/start HTTP/1.1\r\n")


def test_no_pipe_means_no_engine():
    with pytest.raises(EngineOff):
        transport.connect_pipe(rf"\\.\pipe\docker-plugin-tests-{uuid.uuid4().hex}")(1)


def test_an_engine_that_never_answers_runs_into_the_limit():
    server = PipeServer(None)
    pipe = transport.connect_pipe(server.name)(0.2)
    pipe.sendall(b"GET /_ping HTTP/1.1\r\n\r\n")
    with pytest.raises(TimeoutError):
        pipe.recv(10)
    pipe.close()
    pipe.close()
    server.release.set()


def test_a_pipe_whose_instances_are_all_taken():
    server = PipeServer(None)
    first = transport.connect_pipe(server.name)(1)
    with pytest.raises(EngineError, match="error 231"):
        transport.connect_pipe(server.name)(0.1)
    first.sendall(b"x")
    first.close()
    server.release.set()
