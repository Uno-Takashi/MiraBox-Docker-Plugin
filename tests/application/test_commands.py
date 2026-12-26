"""One allowed change at a time per container, only in the state the picture showed."""

from dataclasses import replace

import pytest

from docker_plugin.application.commands import Commands
from docker_plugin.application.monitor import Monitor
from docker_plugin.application.ports import EngineError
from docker_plugin.domain.gate import Write
from tests.application.fakes import FakeEngine, FakeLog
from tests.data_containers import box

WEB = box("web")
STOP = Write("stop", WEB.id)


class World:
    def __init__(self):
        self.engine, self.log = FakeEngine(WEB), FakeLog()
        self.monitor = Monitor(self.engine, self.log)
        self.work = []
        self.commands = Commands(self.engine, self.monitor, self.log, self.work.append)
        self.done = []

    def run(self, write=STOP, shown=WEB):
        return self.commands.run(write, shown, self.commands.begun(shown.id), self.done.append)


@pytest.fixture
def world():
    return World()


def test_a_change_is_sent_once_and_the_container_stays_busy_until_the_next_reading(world):
    assert world.run() and world.commands.busy(WEB.id) == "stop"
    assert not world.run()  # a second hold meanwhile sends nothing
    world.work.pop()()
    assert world.engine.writes == [("stop", WEB.id)]
    assert world.commands.busy(WEB.id) == "stop" and world.done == []
    world.monitor.run_once()
    assert world.commands.busy(WEB.id) is None and world.done == [True]
    assert ("info", "stop: done") in world.log.lines and world.work == []


@pytest.mark.parametrize("now", [(), (replace(WEB, state="exited"),), (replace(WEB, name="other"),)])
def test_a_container_that_changed_is_left_alone(world, now):
    world.run()
    world.engine.found = now
    world.work.pop()()
    world.monitor.run_once()
    assert world.engine.writes == [] and world.done == [False]


@pytest.mark.parametrize(
    ("error", "logged"),
    [(EngineError("HTTP 500"), "stop failed: HTTP 500"), (RuntimeError("secret-name"), "stop failed: RuntimeError")],
)
def test_a_refused_change_is_told_and_logged_without_names(world, error, logged):
    world.engine.write_error = error
    world.run()
    world.work.pop()()
    world.monitor.run_once()
    assert world.done == [False] and ("warning", logged) in world.log.lines


def test_nothing_is_sent_when_the_check_before_it_fails(world):
    world.engine.off()
    world.run()
    world.work.pop()()
    assert world.engine.writes == []


def test_a_thread_that_does_not_start_leaves_nothing_busy(world):
    def refuse(work):
        raise RuntimeError

    commands = Commands(world.engine, world.monitor, world.log, refuse)
    with pytest.raises(RuntimeError):
        commands.run(STOP, WEB, 0, world.done.append)
    assert commands.busy(WEB.id) is None


def test_the_default_runs_in_a_thread(world):
    import threading

    sent = threading.Event()
    world.engine.write = lambda write: sent.set()
    Commands(world.engine, world.monitor, world.log).run(STOP, WEB, 0, world.done.append)
    assert sent.wait(2)
