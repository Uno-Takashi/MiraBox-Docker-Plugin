"""A view model for every state (data-model.md, design.md)."""

import pytest

from docker_plugin.application import presenter
from docker_plugin.application.monitor import Snapshot
from docker_plugin.domain.controls import Settings
from docker_plugin.domain.usage import Usage
from tests.data_containers import box

MB = 2**20
WEB, IDLE = box("web"), box("db", "exited", exit_code=0)


def ok(*found, usage=None):
    return Snapshot("ok", found, usage or {})


@pytest.mark.parametrize(
    ("found", "state", "caption", "numbers"),
    [
        ((WEB, IDLE), "normal", "ALL OK", (1, 1, 2, 0)),
        ((WEB, box("a", health="unhealthy"), box("b", "restarting")), "unhealthy", "1 UNHEALTHY", (3, 0, 3, 1)),
        ((WEB, box("b", "restarting")), "restarting", "1 RESTARTING", (2, 0, 2, 0)),
        ((IDLE,), "idle", "ALL STOPPED", (0, 1, 1, 0)),
    ],
)
def test_overview(found, state, caption, numbers):
    m = presenter.overview("Knob", Settings(theme="green"), ok(*found))
    assert (m["view"], m["kind"], m["theme"], m["state"], m["caption"]) == ("overview", "knob", "green", state, caption)
    assert (m["running"], m["stopped"], m["total"], m["unhealthy"]) == numbers


def test_overview_after_a_failed_read_keeps_the_numbers():
    m = presenter.overview("Keypad", Settings(), Snapshot("failed", (WEB,)))
    assert (m["kind"], m["state"], m["caption"], m["running"]) == ("key", "error", "READ ERR", 1)


@pytest.mark.parametrize(
    ("snapshot", "state", "big", "caption"),
    [
        (None, "loading", "--", ""),
        (Snapshot("off"), "off", "OFF", "DOCKER"),
        (Snapshot("failed"), "error", "--", "READ ERR"),
        (Snapshot("ok"), "empty", "0", "NO CONTAINERS"),
    ],
)
@pytest.mark.parametrize("view", [presenter.overview, presenter.container])
def test_messages(view, snapshot, state, big, caption):
    m = view("Knob", Settings(), snapshot)
    assert (m["view"], m["state"], m["big"], m["caption"]) == ("message", state, big, caption)


@pytest.mark.parametrize(
    ("use", "shown"),
    [
        (Usage(37.4, 412 * MB, 4096 * MB), ("37%", 37, "412 MB", 10)),
        (Usage(215.2, 3482 * MB, 4096 * MB), ("215%", 100, "3.4 GB", 85)),
        (Usage(None, 1023.7 * MB, None), ("--", 0, "1.0 GB", 0)),
        (Usage(0.0, None, None), ("0%", 0, "--", 0)),
        (None, ("--", 0, "--", 0)),
    ],
)
def test_the_use_of_a_container(use, shown):
    m = presenter.container("Knob", Settings(), ok(WEB, usage={WEB.id: use} if use else {}))
    assert (m["cpu"], m["cpu_bar"], m["memory"], m["memory_bar"]) == shown
    assert (m["label"], m["state"], m["caption"]) == ("web", "running", "RUNNING")


@pytest.mark.parametrize(
    ("container", "state", "caption"),
    [
        (box(health="healthy"), "healthy", "HEALTHY"),
        (box(health="starting"), "starting", "STARTING"),
        (box(health="unhealthy"), "unhealthy", "UNHEALTHY"),
        (box(state="paused"), "paused", "PAUSED"),
        (box(state="restarting"), "restarting", "RESTARTING"),
        (box(state="created"), "created", "CREATED"),
        (box(state="removing"), "removing", "REMOVING"),
        (box(state="dead"), "dead", "DEAD"),
        (box(state="exited", exit_code=0), "stopped", "STOPPED"),
        (box(state="exited", exit_code=137), "exited", "EXIT 137"),
        (box(state="something-new"), "other", "UNKNOWN"),
    ],
)
def test_the_state_of_a_container(container, state, caption):
    m = presenter.container("Knob", Settings("web"), ok(container))
    assert (m["state"], m["caption"], m["label"]) == (state, caption, "web")


def test_a_container_that_is_gone_keeps_its_name():
    for snapshot in (ok(IDLE), ok()):
        m = presenter.container("Knob", Settings("web"), snapshot)
        assert (m["view"], m["label"], m["state"], m["caption"]) == ("container", "web", "missing", "NOT FOUND")


def test_a_container_after_a_failed_read():
    m = presenter.container("Knob", Settings("web"), Snapshot("failed", (WEB,), {WEB.id: Usage(5, MB, None)}))
    assert (m["state"], m["caption"], m["cpu"]) == ("error", "READ ERR", "5%")


def control(snapshot, settings=None, busy=None, hold=None):
    return presenter.control("Keypad", settings or Settings("web"), snapshot, busy, hold)


@pytest.mark.parametrize(
    ("container", "operation", "glyph", "ready", "hint"),
    [
        (WEB, "toggle", "stop", True, "HOLD TO STOP"),
        (box("web", "exited"), "toggle", "start", True, "HOLD TO START"),
        (WEB, "restart", "restart", True, "HOLD TO RESTART"),
        (box("web", "paused"), "toggle", "stop", False, "PAUSED"),
        (box("web", "dead"), "toggle", "start", False, "DEAD"),
    ],
)
def test_control_says_what_a_hold_does(container, operation, glyph, ready, hint):
    settings = Settings("web", operation)
    m = control(ok(container), settings)
    assert (m["glyph"], m["ready"], m["hold"]) == (glyph, ready, None) and m["state"] != "holding"
    pressed = control(ok(container), settings, hold=40)
    assert pressed["caption"] == hint and pressed["hold"] == (40 if ready else None)


@pytest.mark.parametrize(
    ("busy", "caption"), [("stop", "STOPPING..."), ("start", "STARTING..."), ("restart", "RESTARTING...")]
)
def test_control_while_a_change_is_under_way(busy, caption):
    m = control(ok(WEB), busy=busy, hold=20)
    assert (m["state"], m["caption"], m["glyph"], m["ready"], m["hold"]) == ("busy", caption, busy, False, None)


def test_control_without_something_to_control():
    assert control(ok(WEB), Settings())["caption"] == "CHOOSE ONE"
    assert control(Snapshot("off"))["caption"] == "DOCKER" and control(None)["state"] == "loading"
    for snapshot in (ok(IDLE), ok()):
        m = control(snapshot, hold=0)
        assert (m["caption"], m["ready"], m["hold"]) == ("NOT FOUND", False, None)
    failed = control(Snapshot("failed", (WEB,)), hold=0)
    assert (failed["caption"], failed["ready"]) == ("READ ERR", False)
