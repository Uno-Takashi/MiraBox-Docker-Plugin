"""One poller for all controls."""

import threading
import time
from dataclasses import replace

from docker_plugin.application.monitor import SECOND_SAMPLE, Monitor
from docker_plugin.application.ports import EngineError
from tests.application.fakes import FakeEngine, FakeLog
from tests.data_containers import box

WEB, DB = box("web"), box("db", "exited", exit_code=1)


def nothing():
    pass


def setup(*found):
    engine, log = FakeEngine(*found), FakeLog()
    return engine, log, Monitor(engine, log)


def test_nothing_is_asked_without_controls():
    engine, _, monitor = setup(WEB)
    assert monitor.run_once() is None and engine.reads == 0


def test_one_read_serves_every_control_and_no_use_is_read_unasked():
    engine, _, monitor = setup(DB, WEB)
    told = []
    monitor.subscribe("a", lambda: told.append("a"))
    monitor.subscribe("b", lambda: told.append("b"))
    assert monitor.run_once() == 2.0
    assert engine.reads == 1 and engine.sampled == [] and told == ["a", "b"]
    assert monitor.snapshot.status == "ok" and monitor.snapshot.containers == (WEB, DB)  # running ones first


def test_use_is_read_once_for_the_containers_shown():
    engine, _, monitor = setup(WEB, DB)
    for context in "ab":
        monitor.subscribe(context, nothing, lambda found: WEB.id)
    monitor.subscribe("c", nothing, lambda found: DB.id)  # stopped: it has no use
    assert monitor.run_once() == SECOND_SAMPLE  # processor use needs a second sample soon
    assert engine.sampled == [WEB.id] and monitor.snapshot.usage[WEB.id].cpu is None
    assert monitor.run_once() == 2.0
    assert monitor.snapshot.usage[WEB.id].cpu == 100.0 and set(monitor.snapshot.usage) == {WEB.id}


def test_a_container_that_cannot_be_sampled_has_no_use():
    engine, log, monitor = setup(WEB)
    engine.samples[WEB.id] = EngineError("HTTP 404")
    monitor.subscribe("a", nothing, lambda found: WEB.id)
    assert monitor.run_once() == 2.0
    assert monitor.snapshot.status == "ok" and monitor.snapshot.usage == {}


def test_a_failure_keeps_the_last_reading_and_recovers():
    engine, log, monitor = setup(WEB)
    monitor.subscribe("a", nothing)
    monitor.run_once()
    engine.broken()
    monitor.run_once()
    monitor.run_once()
    assert monitor.snapshot.status == "failed" and monitor.snapshot.containers == (WEB,)
    assert [m for level, m in log.lines if level == "warning"] == ["read failed: HTTP 500"]
    engine.fail = None
    monitor.run_once()
    assert monitor.snapshot.status == "ok"


def test_a_first_failure_has_no_containers():
    engine, _, monitor = setup(WEB)
    engine.broken()
    monitor.subscribe("a", nothing)
    monitor.run_once()
    assert monitor.snapshot.status == "failed" and monitor.snapshot.containers == ()


def test_no_engine_is_not_a_failure_and_forgets_the_containers():
    engine, log, monitor = setup(WEB)
    monitor.subscribe("a", nothing)
    monitor.run_once()
    engine.off()
    monitor.run_once()
    assert monitor.snapshot.status == "off" and monitor.snapshot.containers == ()
    assert log.lines[-1] == ("info", "Docker is off")


def test_an_unexpected_error_is_a_failed_read_and_its_text_is_not_logged():
    engine, log, monitor = setup(WEB)
    engine.fail = RuntimeError("secret-name")
    monitor.subscribe("a", nothing)
    monitor.run_once()
    assert monitor.snapshot.status == "failed" and log.lines == [("warning", "read failed: RuntimeError")]


def test_changes_are_logged_once_and_never_with_a_name():
    engine, log, monitor = setup(WEB, DB)
    monitor.subscribe("a", nothing)
    monitor.run_once()
    monitor.run_once()
    engine.found = (replace(WEB, health="unhealthy"), DB)
    monitor.run_once()
    assert log.lines == [
        ("info", "containers: 1 running, 1 stopped, 0 unhealthy"),
        ("info", "containers: 1 running, 1 stopped, 1 unhealthy"),
    ]


def test_a_request_is_answered_from_the_new_reading_before_the_controls():
    engine, _, monitor = setup(WEB)
    told = []
    monitor.subscribe("a", lambda: told.append("control"))
    monitor.read_now(lambda ok: told.append((ok, monitor.snapshot.containers)))
    monitor.run_once()
    engine.broken()
    monitor.read_now(lambda ok: told.append(ok))
    monitor.run_once()
    assert told == [(True, (WEB,)), "control", False, "control"]


def test_a_request_without_a_visible_control_is_answered_and_forgotten():
    _, _, monitor = setup(WEB)
    seen = []
    monitor.read_now(lambda ok: seen.append(monitor.snapshot is not None))
    monitor.run_once()
    assert seen == [True] and monitor.snapshot is None


def test_the_last_control_leaving_forgets_the_reading():
    _, _, monitor = setup(WEB)
    monitor.subscribe("a", nothing)
    monitor.run_once()
    monitor.unsubscribe("a")
    monitor.unsubscribe("a")
    assert monitor.snapshot is None


def test_one_broken_control_does_not_stop_the_others():
    _, log, monitor = setup(WEB)
    told = []

    def broken(*_):
        raise KeyError("secret-name")

    monitor.subscribe("a", broken, broken)
    monitor.subscribe("b", lambda: told.append("b"))
    monitor.run_once()
    assert told == ["b"]
    assert [m for level, m in log.lines if level == "error"] == ["a control failed: KeyError"] * 2


def test_the_thread_reads_when_a_control_appears_and_stops():
    engine, _, monitor = setup(WEB)
    monitor.start()
    time.sleep(0.05)
    assert monitor.running and engine.reads == 0
    read = threading.Event()
    monitor.subscribe("a", read.set)
    assert read.wait(2)
    monitor.stop()
    assert not monitor.running
    Monitor(engine, FakeLog()).stop()  # never started
