"""The simulator and the engine that is not there."""

import json

import pytest

from docker_plugin.adapters.engine.simulator import SimulatedEngine, invented_id
from docker_plugin.adapters.engine.unsupported import NoEngine
from docker_plugin.application.ports import EngineError, EngineOff
from docker_plugin.domain.gate import Write
from docker_plugin.domain.usage import usage
from tests.application.fakes import FakeLog


def test_invented_containers_and_their_use():
    now = [100.0]
    engine = SimulatedEngine("1", lambda: now[0])
    found = {c.name: c for c in engine.containers()}
    assert found["quiet_heron"].label == "sample-project" and found["worker-2"].exit_code == 137
    before = engine.sample(found["web"].id)
    now[0] += 2
    result = usage(before, engine.sample(found["web"].id))
    assert round(result.cpu) == 37 and result.memory == 412 * 2**20
    with pytest.raises(EngineError):
        engine.sample("0" * 64)


def test_changes_are_applied_and_written_down(tmp_path):
    script = tmp_path / "containers.json"
    script.write_text(json.dumps([{"name": "web", "state": "running"}]), encoding="utf-8")
    engine, web = SimulatedEngine(str(script)), invented_id("web")
    for operation, state in (("stop", "exited"), ("start", "running"), ("restart", "running")):
        engine.write(Write(operation, web))
        assert engine.containers()[0].state == state
    assert (tmp_path / "containers.json.writes").read_text() == f"stop {web}\nstart {web}\nrestart {web}\n"
    with pytest.raises(EngineError):
        engine.write(Write("stop", invented_id("other")))
    memory_only = SimulatedEngine("1")
    memory_only.write(Write("stop", web))
    assert next(c for c in memory_only.containers() if c.name == "web").state == "exited"


@pytest.mark.parametrize(("text", "error"), [('"off"', EngineOff), ('"fail"', EngineError), ("[", EngineError)])
def test_a_file_can_play_an_engine_that_is_off_or_fails(tmp_path, text, error):
    script = tmp_path / "containers.json"
    script.write_text(text, encoding="utf-8")
    with pytest.raises(error):
        SimulatedEngine(str(script)).containers()


def test_without_a_supported_system_nothing_is_reached():
    log = FakeLog()
    engine = NoEngine("linux", log)
    with pytest.raises(EngineOff):
        engine.containers()
    with pytest.raises(EngineError):
        engine.sample("0" * 64)
    with pytest.raises(EngineError):
        engine.write(Write("stop", "0" * 64))
    assert log.lines == [("warning", "linux is not supported: no engine is read")]
