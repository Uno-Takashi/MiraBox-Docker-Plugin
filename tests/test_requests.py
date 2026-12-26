"""Constitution I and II: the client can send exactly the requests of contracts/engine.md, on a local endpoint only."""

import re
from pathlib import Path

from docker_plugin.adapters.engine.client import READ_LIMIT, WRITE_LIMIT, DockerEngine
from docker_plugin.domain.gate import WRITES, Write
from tests.adapters.engine.fake_engine import ID, FakeDocker, serving

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "docker_plugin"
CONTRACT = (ROOT / "specs" / "001-docker-containers" / "contracts" / "engine.md").read_text(encoding="utf-8")


def files_with(pattern: str) -> set[str]:
    found = re.compile(pattern)
    return {p.relative_to(SRC).as_posix() for p in SRC.rglob("*.py") if found.search(p.read_text(encoding="utf-8"))}


def test_the_client_sends_what_the_contract_lists():
    fake = FakeDocker()
    with serving(fake) as connect:
        engine = DockerEngine(connect)
        engine.containers()
        engine.sample(ID)
        for operation in WRITES:
            engine.write(Write(operation, ID))
    sent = {f"{method} {path.replace('1.56', '<version>').replace(ID, '<id>')}" for method, path in fake.requests}
    listed = set(re.findall(r"^\| `((?:GET|POST) [^`]+)`", CONTRACT, re.M))
    assert sent == listed
    # The public methods of the client are the port's: there is no other way to send anything.
    assert {n for n in vars(DockerEngine) if not n.startswith("_")} == {"interval", "containers", "sample", "write"}
    assert f"| {WRITE_LIMIT:.0f} s |" in CONTRACT and f"| {READ_LIMIT:.0f} s |" in CONTRACT


def test_one_place_builds_requests_and_one_opens_connections():
    assert files_with(r'"(?:GET|POST|PUT|DELETE|HEAD|PATCH)"') == {"adapters/engine/client.py"}
    assert files_with(r"\bhttp\.client\b|\burllib\b") == {"adapters/engine/client.py", "adapters/engine/transport.py"}
    assert files_with(r"\bsocket\.socket\b|CreateFile") == {"adapters/engine/transport.py"}
    code = (SRC / "adapters" / "engine" / "transport.py").read_text(encoding="utf-8")
    assert "AF_INET" not in code and "create_connection" not in code


def test_no_process_no_docker_configuration_no_other_endpoint():
    assert files_with(r"\bsubprocess\b|\bos\.system\b|\bos\.popen\b|\bPopen\b") == set()
    assert files_with(r"DOCKER_HOST|DOCKER_CONFIG|config\.json|DOCKER_CONTEXT|tcp://|ssh://") == set()
    addresses = {m for p in SRC.rglob("*.py") for m in re.findall(r"[~/\w.]*docker\.sock|pipe\\\w+", p.read_text())}
    assert addresses == {"~/.docker/run/docker.sock", "/var/run/docker.sock", "pipe\\docker_engine"}
    assert all(a.replace("pipe\\", "") in CONTRACT for a in addresses)


def test_inspect_and_events_are_not_used():
    assert files_with(r"/events|/inspect|/logs|/exec|/kill|containers/\{[^}]+\}/json") == set()
