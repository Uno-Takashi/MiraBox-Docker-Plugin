"""A local HTTP server that answers like the Docker Engine API, with invented containers. It records every request."""

from __future__ import annotations

import contextlib
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

ID = "ab" * 32
LIST = [
    {
        "Id": ID,
        "Names": ["/web"],
        "State": "running",
        "Status": "Up 2 hours (healthy)",
        "Health": {"Status": "healthy", "FailingStreak": 0},
        "Command": "serve --password secret-value",
        "Labels": {"secret-label": "secret-value"},
        "Mounts": [{"Source": "/secret-path"}],
    }
]
STATS = {
    "cpu_stats": {"cpu_usage": {"total_usage": 500}, "system_cpu_usage": 4000, "online_cpus": 8},
    "memory_stats": {"usage": 1000, "limit": 9000, "stats": {"inactive_file": 400}},
}


class FakeDocker:
    def __init__(self):
        self.requests: list[tuple[str, str]] = []
        self.version = "1.56"
        self.answers: dict[str, tuple[int, object]] = {}  # the end of a path -> status and body
        self.chunked = False

    def answer(self, path: str) -> tuple[int, object]:
        for end, answer in self.answers.items():
            if path.endswith(end):
                return answer
        if path == "/_ping":
            return 200, "OK"
        if "/stats" in path:
            return 200, STATS
        return (200, LIST) if path.endswith("/containers/json?all=1") else (204, None)


@contextlib.contextmanager
def serving(fake: FakeDocker):
    """Yields a `connect` for the client."""

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            fake.requests.append((self.command, self.path))
            status, body = fake.answer(self.path)
            data = b"" if body is None else body.encode() if isinstance(body, str) else json.dumps(body).encode()
            self.send_response(status)
            if fake.version:
                self.send_header("Api-Version", fake.version)
            if fake.chunked:
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                for part in (data[: len(data) // 2], data[len(data) // 2 :], b""):
                    self.wfile.write(f"{len(part):x}\r\n".encode() + part + b"\r\n")
            else:
                if status not in (204, 304):
                    self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        do_POST = do_GET

        def log_message(self, *args):
            pass

    class Server(HTTPServer):
        def shutdown_request(self, request):
            """Closes after the client did: on Windows the end of an answer can be lost when the server closes first."""
            with contextlib.suppress(OSError):
                request.settimeout(2)
                while request.recv(4096):
                    pass
            self.close_request(request)

    server = Server(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
    thread.start()
    try:
        yield lambda timeout: socket.create_connection(server.server_address, timeout)
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
