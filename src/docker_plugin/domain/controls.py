"""A control's settings, the container it shows and what a turn of the knob does (data-model.md)."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from .containers import Container

ACTIONS = ("overview", "container", "control")
THEMES = ("mono", "status", "green")
OPERATIONS = ("toggle", "restart")
_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,254}")


@dataclass(frozen=True)
class Settings:
    container: str = ""  # a container's name; empty: the first one (container), or not set up (control)
    operation: str = "toggle"
    theme: str = "mono"


def _one_of(value: object, allowed: tuple[str, ...]) -> str:
    return value if isinstance(value, str) and value in allowed else allowed[0]


def read_settings(raw: Mapping) -> Settings:
    """Checked settings; anything invalid becomes the default."""
    name = raw.get("container")
    return Settings(
        name if isinstance(name, str) and _NAME.fullmatch(name) else "",
        _one_of(raw.get("operation"), OPERATIONS),
        _one_of(raw.get("theme"), THEMES),
    )


def choose(containers: Sequence[Container], name: str) -> Container | None:
    """The container of that name, or the first one when none was chosen. One that is gone is not replaced."""
    if not name:
        return containers[0] if containers else None
    return next((c for c in containers if c.name == name), None)


def turn(containers: Sequence[Container], settings: Settings, ticks: int) -> Settings:
    """Step through the containers, stopping at the ends."""
    if not containers or ticks == 0:
        return settings
    shown = choose(containers, settings.container)
    index = 0 if shown is None else containers.index(shown) + ticks
    turned = containers[max(0, min(index, len(containers) - 1))]
    return settings if turned == shown else replace(settings, container=turned.name)
