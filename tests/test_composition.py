"""The composition root: which engine is used where."""

from __future__ import annotations

import threading

import pytest

from docker_plugin import main as root
from docker_plugin.adapters.engine.client import DockerEngine
from docker_plugin.adapters.engine.simulator import SimulatedEngine
from docker_plugin.adapters.engine.unsupported import NoEngine
from tests.application.fakes import FakeLog


def test_the_simulator_wins_everywhere():
    for system in ("win32", "darwin", "linux"):
        engine = root.choose_engine({"DOCKER_PLUGIN_SIMULATOR": "1"}, system, FakeLog())
        assert isinstance(engine, SimulatedEngine)


def test_one_engine_per_system(monkeypatch):
    pipe = object()
    monkeypatch.setattr(root.transport, "connect_pipe", lambda: pipe, raising=False)
    windows = root.choose_engine({}, "win32", FakeLog())
    assert isinstance(windows, DockerEngine) and windows._connect is pipe
    assert isinstance(root.choose_engine({}, "darwin", FakeLog()), DockerEngine)
    assert isinstance(root.choose_engine({"DOCKER_PLUGIN_SIMULATOR": ""}, "linux", FakeLog()), NoEngine)


def test_arguments():
    args = root.parse_args(["-port", "28196", "-pluginUUID", "u", "-registerEvent", "registerPlugin", "-info", "{}"])
    assert (args.port, args.pluginUUID, args.registerEvent) == (28196, "u", "registerPlugin")


def test_missing_arguments_are_logged(caplog):
    with pytest.raises(SystemExit):
        root.main([], startup_delay=0)
    assert "Stream Dock starts this program" in caplog.text


def test_main_runs_until_the_connection_ends(monkeypatch):
    events = []

    class FakePlugin:
        def __init__(self, port, uuid, register, factory, on_wake=None):
            events.append(("plugin", port, uuid, register, on_wake is not None))
            self.stopped = threading.Event()

        def start(self):
            events.append("start")
            self.stopped.set()

    monkeypatch.setattr(root, "Plugin", FakePlugin)
    monkeypatch.setenv("DOCKER_PLUGIN_SIMULATOR", "1")
    root.main(["-port", "1", "-pluginUUID", "u", "-registerEvent", "r", "-info", "{}"], startup_delay=0)
    assert events == [("plugin", 1, "u", "r", True), "start"]
