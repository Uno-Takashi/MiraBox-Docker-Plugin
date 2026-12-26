"""Guards for the whole suite."""

import time

import pytest

from docker_plugin.adapters.engine import transport

_SLEEP = time.sleep


@pytest.fixture(autouse=True)
def _the_shared_sleep_is_never_replaced(monkeypatch):
    """A test that replaces `time.sleep` itself makes every background thread (timers of other tests) spin on the
    stand-in: patch the module's own name (`library.sleep`, `main.sleep`) instead. Runs before monkeypatch undoes."""
    yield
    assert time.sleep is _SLEEP, "a test replaced time.sleep for every thread; patch the module's own name instead"


@pytest.fixture(autouse=True)
def _no_real_engine(monkeypatch):
    """Whatever a test does by mistake, the real engine's addresses are out of reach."""
    monkeypatch.setattr(transport.connect_unix, "__defaults__", (("/nonexistent/docker-plugin-tests.sock",),))
    if hasattr(transport, "connect_pipe"):
        monkeypatch.setattr(transport.connect_pipe, "__defaults__", (r"\\.\pipe\docker-plugin-tests-nonexistent",))
