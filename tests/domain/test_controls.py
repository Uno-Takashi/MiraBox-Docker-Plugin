"""Settings, the choice and the turn."""

import pytest

from docker_plugin.domain.controls import Settings, choose, read_settings, turn
from tests.data_containers import box

A, B, C = box("a"), box("b"), box("c", "exited")
ALL = (A, B, C)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ({}, Settings()),
        (
            {"container": "web-1.x_y", "operation": "restart", "theme": "green"},
            Settings("web-1.x_y", "restart", "green"),
        ),
        ({"container": 5, "operation": "kill", "theme": ["mono"]}, Settings()),
        ({"container": "../web"}, Settings()),
        ({"container": "-web"}, Settings()),
        ({"container": "w" * 256}, Settings()),
        ({"container": "web\n"}, Settings()),
    ],
)
def test_settings_are_checked(raw, expected):
    assert read_settings(raw) == expected


def test_the_choice():
    assert choose(ALL, "") is A and choose((), "") is None
    assert choose(ALL, "b") is B
    assert choose(ALL, "gone") is None  # never replaced by another one


@pytest.mark.parametrize(
    ("chosen", "ticks", "then"),
    [("", 1, "b"), ("a", 1, "b"), ("a", 2, "c"), ("b", 9, "c"), ("c", -1, "b"), ("b", -9, "a"), ("gone", 1, "a")],
)
def test_a_turn_steps_and_stops_at_the_ends(chosen, ticks, then):
    settings = Settings(chosen, theme="green")
    assert turn(ALL, settings, ticks) == Settings(then, theme="green")


@pytest.mark.parametrize(("chosen", "ticks"), [("", -1), ("a", -3), ("c", 2), ("b", 0)])
def test_a_turn_against_an_end_changes_nothing(chosen, ticks):
    settings = Settings(chosen)
    assert turn(ALL, settings, ticks) is settings
    assert turn((), settings, 1) is settings
