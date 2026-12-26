"""The write gate (constitution I): three operations, one full container id, only in states where they make sense."""

import pytest

from docker_plugin.domain.gate import WRITES, Write, write_for
from tests.data_containers import box

ID = "ab" * 32


def test_the_only_writes():
    assert WRITES == ("start", "stop", "restart")
    assert all(Write(operation, ID).operation == operation for operation in WRITES)


@pytest.mark.parametrize("operation", ["kill", "remove", "pause", "unpause", "exec", "prune", "", "Stop", "stop?t=0"])
def test_nothing_else_can_be_built(operation):
    with pytest.raises(ValueError):
        Write(operation, ID)


@pytest.mark.parametrize("bad", ["", "web", ID[:12], ID + "0", ID.upper(), ID[:-3] + "/..", ID + "\n", "../" + ID[3:]])
def test_only_a_full_container_id(bad):
    with pytest.raises(ValueError):
        Write("stop", bad)


@pytest.mark.parametrize(
    ("state", "toggle", "restart"),
    [
        ("running", "stop", "restart"),
        ("restarting", "stop", "restart"),
        ("exited", "start", "restart"),
        ("created", "start", "restart"),
        ("paused", None, None),
        ("removing", None, None),
        ("dead", None, None),
        ("something-new", None, None),
    ],
)
def test_what_a_hold_does(state, toggle, restart):
    container = box(state=state)
    for setting, operation in (("toggle", toggle), ("restart", restart)):
        assert write_for(setting, container) == (Write(operation, container.id) if operation else None)


def test_a_container_without_a_full_id_is_never_changed():
    from dataclasses import replace

    assert write_for("toggle", replace(box(), id="abc")) is None
