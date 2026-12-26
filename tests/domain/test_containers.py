"""Names, order, counts and shown states (data-model.md)."""

import pytest

from docker_plugin.domain.containers import counts, display_name, is_up, ordered, shown_state
from tests.data_containers import box

FOLDER = "devcontainer.local_folder"


@pytest.mark.parametrize(
    ("name", "folder", "shown"),
    [
        ("quiet_heron", "/work/sample-project", "sample-project"),
        ("quiet_heron7", "C:\\work\\sample\\", "sample"),
        ("quiet_heron", "/work/\u4f5c\u696d", "quiet_heron"),  # pictures draw ASCII only
        ("quiet_heron", "/", "quiet_heron"),
        ("quiet_heron", None, "quiet_heron"),
        ("sample_devcontainer-app-1", "/work/sample", "sample_devcontainer-app-1"),
    ],
)
def test_dev_containers_with_an_invented_name_show_their_folder(name, folder, shown):
    assert display_name(name, {FOLDER: folder}) == shown


def test_a_container_without_labels_keeps_its_name():
    assert display_name("quiet_heron", {}) == "quiet_heron"


def test_running_ones_come_first_then_by_the_name_shown():
    names = [box("b", "exited"), box("z"), box("x", "paused", label="Alpha"), box("a", "created")]
    assert [c.name for c in ordered(names)] == ["x", "z", "a", "b"]


def test_counts():
    n = counts([
        box("a"), box("b", health="unhealthy"), box("c", "paused", "unhealthy"), box("d", "restarting"),
        box("e", "exited", exit_code=1), box("f", "created"), box("g", "dead"),
    ])  # fmt: skip
    assert (n.running, n.stopped, n.total, n.unhealthy, n.restarting) == (4, 3, 7, 1, 1)


@pytest.mark.parametrize(
    ("container", "state", "up"),
    [
        (box(), "running", True),
        (box(health="healthy"), "healthy", True),
        (box(health="starting"), "starting", True),
        (box(health="unhealthy"), "unhealthy", True),
        (box(state="paused", health="unhealthy"), "paused", True),
        (box(state="restarting", exit_code=1), "restarting", True),
        (box(state="created"), "created", False),
        (box(state="exited", exit_code=0), "stopped", False),
        (box(state="exited"), "stopped", False),
        (box(state="exited", exit_code=137), "exited", False),
        (box(state="removing"), "removing", False),
        (box(state="dead"), "dead", False),
        (box(state="something-new"), "other", False),
    ],
)
def test_the_shown_state(container, state, up):
    assert shown_state(container) == state and is_up(container) is up


def test_a_label_that_two_share_gives_way_to_their_names():
    found = ordered([box("web"), box("quiet_heron", label="web"), box("calm_otter", label="shop")])
    assert [(c.name, c.label) for c in found] == [
        ("quiet_heron", "quiet_heron"),
        ("calm_otter", "shop"),
        ("web", "web"),
    ]
