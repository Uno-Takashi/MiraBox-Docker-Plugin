"""The client against a fake engine."""

import socket

import pytest

from docker_plugin.adapters.engine import client
from docker_plugin.adapters.engine.client import DockerEngine
from docker_plugin.application.ports import EngineError, EngineOff
from docker_plugin.domain.gate import Write
from tests.adapters.engine.fake_engine import ID, FakeDocker, serving


@pytest.fixture
def fake():
    return FakeDocker()


@pytest.fixture
def engine(fake):
    with serving(fake) as connect:
        yield DockerEngine(connect)


@pytest.mark.parametrize("chunked", [False, True])
def test_the_list(fake, engine, chunked):
    fake.chunked = chunked
    (web,) = engine.containers()
    assert (web.id, web.name, web.state, web.health) == (ID, "web", "running", "healthy")
    assert "secret" not in repr(web)  # commands, labels and mounts are dropped
    engine.containers()
    listing = ("GET", "/v1.56/containers/json?all=1")
    assert fake.requests == [("GET", "/_ping"), listing, listing]  # the version is asked once


@pytest.mark.parametrize(("theirs", "used"), [("1.40", "1.40"), ("1.9", "1.9"), ("1.99", "1.56"), ("2.0", "1.56")])
def test_the_version_is_the_engine_s_or_the_newest_tried(fake, engine, theirs, used):
    fake.version = theirs
    engine.containers()
    assert fake.requests[-1][1].startswith(f"/v{used}/")


@pytest.mark.parametrize("version", ["", "latest", "1.56/../x"])
def test_an_engine_without_a_version_is_refused(fake, engine, version):
    fake.version = version
    with pytest.raises(EngineError, match="unexpected answer"):
        engine.containers()
    assert fake.requests == [("GET", "/_ping")]


def test_a_sample(fake, engine):
    sample = engine.sample(ID)
    assert (sample.cpu, sample.system, sample.processors, sample.memory, sample.limit) == (500, 4000, 8, 600, 9000)
    assert fake.requests[-1] == ("GET", f"/v1.56/containers/{ID}/stats?stream=false&one-shot=true")
    with pytest.raises(EngineError):
        engine.sample("../x")
    assert len(fake.requests) == 2


@pytest.mark.parametrize("status", [204, 304])
@pytest.mark.parametrize("operation", ["start", "stop", "restart"])
def test_a_write_is_one_request(fake, engine, operation, status):
    fake.answers[f"/{operation}"] = (status, None)
    engine.write(Write(operation, ID))
    assert fake.requests[1:] == [("POST", f"/v1.56/containers/{ID}/{operation}")]


def test_a_refused_request_tells_only_its_status_and_asks_the_version_again(fake, engine):
    fake.answers["/stop"] = (500, {"message": "cannot stop container secret-name"})
    with pytest.raises(EngineError) as e:
        engine.write(Write("stop", ID))
    assert str(e.value) == "HTTP 500" and e.value.__suppress_context__ is False and e.value.__cause__ is None
    engine.containers()
    assert [path for _, path in fake.requests].count("/_ping") == 2


@pytest.mark.parametrize("body", ["not json", {"a": 1}, [1], [{"Id": 5}], [{"Id": ID}]])
def test_an_unexpected_answer_is_a_failed_read(fake, engine, body):
    fake.answers["all=1"] = (200, body)
    with pytest.raises(EngineError, match="unexpected answer"):
        engine.containers()


def test_an_endless_answer_is_refused(fake, engine, monkeypatch):
    monkeypatch.setattr(client, "MOST_BYTES", 10)
    with pytest.raises(EngineError, match="too long"):
        engine.containers()


def silent(answer=b"", keep=None):
    """A connection whose other side answers this, then closes (or stays silent when `keep` holds it)."""

    def connect(timeout):
        ours, theirs = socket.socketpair()
        ours.settimeout(0.05)
        theirs.sendall(answer)
        if keep is None:
            theirs.shutdown(socket.SHUT_WR)
        (keep if keep is not None else kept).append(theirs)
        return ours

    kept: list = []
    return connect


def test_no_answer_in_time():
    held: list = []
    with pytest.raises(EngineError, match="no answer in time"):
        DockerEngine(silent(keep=held)).containers()


@pytest.mark.parametrize("answer", [b"", b"nonsense\r\n\r\n", b"HTTP/1.1 200 OK\r\nContent-Length: 50\r\n\r\nx"])
def test_a_connection_that_ends_early(answer):
    with pytest.raises(EngineError, match="connection failed|unexpected answer"):
        DockerEngine(silent(answer)).containers()


def test_no_engine_passes_through():
    def off(timeout):
        raise EngineOff("no engine")

    with pytest.raises(EngineOff):
        DockerEngine(off).containers()
