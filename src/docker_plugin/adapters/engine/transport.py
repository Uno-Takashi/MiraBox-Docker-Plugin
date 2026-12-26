"""Connections to a local Docker engine: the Windows named pipe, a Unix socket on macOS. Never a network address.

`_winapi` is the standard library's own pipe layer (multiprocessing uses it); it is imported only on Windows. The pipe
is opened so that whoever serves it cannot act as the user (SECURITY_ANONYMOUS), as Docker's own client does.
"""

from __future__ import annotations

import io
import os
import socket
import sys
import time
from collections.abc import Callable, Sequence

from ...application.ports import EngineError, EngineOff

PIPE = r"\\.\pipe\docker_engine"
MAC_SOCKETS = ("~/.docker/run/docker.sock", "/var/run/docker.sock")

Connect = Callable[[float], object]  # a time limit in seconds -> what http.client needs of a socket


def connect_unix(paths: Sequence[str] = MAC_SOCKETS) -> Connect:
    def connect(timeout: float) -> socket.socket:
        for path in paths:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            try:
                sock.connect(os.path.expanduser(path))
                return sock
            except (FileNotFoundError, ConnectionRefusedError):
                sock.close()
            except OSError as e:
                sock.close()
                raise EngineError(f"cannot open the socket ({type(e).__name__})") from None
        raise EngineOff("no engine")

    return connect


if sys.platform == "win32":  # pragma: no cover - covered on Windows by tests/adapters/engine/test_pipe.py
    import _winapi

    _SECURITY_ANONYMOUS = 0x00100000  # SECURITY_SQOS_PRESENT, with the anonymous level (0)
    _ERROR_FILE_NOT_FOUND = 2
    _ERROR_PIPE_BUSY = 231

    class _PipeReader(io.RawIOBase):
        def __init__(self, pipe: PipeSocket):
            self._pipe = pipe

        def readable(self) -> bool:
            return True

        def readinto(self, buffer) -> int:
            data = self._pipe.recv(len(buffer))
            buffer[: len(data)] = data
            return len(data)

        def close(self) -> None:
            if not self.closed:
                super().close()
                self._pipe.reader_closed()

    class PipeSocket:
        """The part of a socket that http.client uses, on a named pipe, with a time limit for every step."""

        def __init__(self, handle: int, timeout: float):
            self._handle = handle
            self._timeout = timeout
            self._readers = 0
            self._closed = False

        def _finish(self, overlapped, error: int) -> int:
            """Wait for a started read or write; the bytes moved."""
            try:
                if error == _winapi.ERROR_IO_PENDING:
                    waited = _winapi.WaitForMultipleObjects([overlapped.event], False, int(self._timeout * 1000))
                    if waited != _winapi.WAIT_OBJECT_0:
                        raise TimeoutError
            except BaseException:
                overlapped.cancel()
                overlapped.GetOverlappedResult(True)
                raise
            return overlapped.GetOverlappedResult(True)[0]

        def sendall(self, data) -> None:
            view = memoryview(data).cast("B")
            while view:
                view = view[self._finish(*_winapi.WriteFile(self._handle, bytes(view), overlapped=True)) :]

        def recv(self, size: int) -> bytes:
            try:
                overlapped, error = _winapi.ReadFile(self._handle, size, overlapped=True)
                moved = self._finish(overlapped, error)
            except BrokenPipeError:
                return b""  # the other side closed: the end of the answer
            return bytes(overlapped.getbuffer()[:moved])

        def makefile(self, mode: str = "rb", buffering: int = -1) -> io.BufferedReader:
            self._readers += 1
            return io.BufferedReader(_PipeReader(self), 65536)

        def reader_closed(self) -> None:
            self._readers -= 1
            self._close_if_unused()

        def close(self) -> None:
            """As a socket does: the pipe stays open while a file made from it is (http.client relies on that)."""
            self._closed = True
            self._close_if_unused()

        def _close_if_unused(self) -> None:
            if self._closed and self._readers <= 0 and self._handle:
                handle, self._handle = self._handle, 0
                _winapi.CloseHandle(handle)

    def connect_pipe(address: str = PIPE) -> Connect:
        access = _winapi.GENERIC_READ | _winapi.GENERIC_WRITE
        flags = _winapi.FILE_FLAG_OVERLAPPED | _SECURITY_ANONYMOUS

        def connect(timeout: float) -> PipeSocket:
            deadline = time.monotonic() + timeout
            while True:
                try:
                    handle = _winapi.CreateFile(address, access, 0, 0, _winapi.OPEN_EXISTING, flags, 0)
                    return PipeSocket(handle, timeout)
                except OSError as e:
                    if e.winerror == _ERROR_FILE_NOT_FOUND:
                        raise EngineOff("no engine") from None
                    if e.winerror != _ERROR_PIPE_BUSY or time.monotonic() > deadline:
                        raise EngineError(f"cannot open the pipe (error {e.winerror})") from None
                time.sleep(0.02)  # every instance of the pipe is taken for a moment

        return connect
