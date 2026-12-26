"""Settings and readings into view models: plain dictionaries the renderer draws (data-model.md)."""

from __future__ import annotations

from ..domain.containers import Container, counts, is_up, shown_state
from ..domain.controls import Settings, choose
from ..domain.gate import write_for
from .monitor import Snapshot

MB = 1024 * 1024  # as `docker stats` counts, which writes MiB
CAPTIONS = {
    "running": "RUNNING",
    "healthy": "HEALTHY",
    "starting": "STARTING",
    "unhealthy": "UNHEALTHY",
    "paused": "PAUSED",
    "restarting": "RESTARTING",
    "created": "CREATED",
    "removing": "REMOVING",
    "stopped": "STOPPED",
    "dead": "DEAD",
    "other": "UNKNOWN",
    "missing": "NOT FOUND",
    "error": "READ ERR",
}
BUSY = {"start": "STARTING...", "stop": "STOPPING...", "restart": "RESTARTING..."}


def _model(view: str, controller: str | None, settings: Settings, state: str, **values: object) -> dict:
    kind = "knob" if controller == "Knob" else "key"
    return {"view": view, "kind": kind, "theme": settings.theme, "state": state, **values}


def _message(controller: str | None, settings: Settings, state: str) -> dict:
    big, caption = {
        "loading": ("--", ""),
        "off": ("OFF", "DOCKER"),
        "error": ("--", "READ ERR"),
        "empty": ("0", "NO CONTAINERS"),
        "setup": ("--", "CHOOSE ONE"),
    }[state]
    return _model("message", controller, settings, state, big=big, caption=caption)


def _nothing_to_show(snapshot: Snapshot | None) -> str | None:
    if snapshot is None:
        return "loading"
    if snapshot.status == "off":
        return "off"
    if not snapshot.containers:
        return "error" if snapshot.status == "failed" else "empty"
    return None


def overview(controller: str | None, settings: Settings, snapshot: Snapshot | None) -> dict:
    if state := _nothing_to_show(snapshot):
        return _message(controller, settings, state)
    n = counts(snapshot.containers)
    if snapshot.status == "failed":
        state, caption = "error", CAPTIONS["error"]
    elif n.unhealthy:
        state, caption = "unhealthy", f"{n.unhealthy} UNHEALTHY"
    elif n.restarting:
        state, caption = "restarting", f"{n.restarting} RESTARTING"
    elif not n.running:
        state, caption = "idle", "ALL STOPPED"
    else:
        state, caption = "normal", "ALL OK"
    return _model(
        "overview", controller, settings, state, caption=caption, running=n.running, stopped=n.stopped,
        total=n.total, unhealthy=n.unhealthy,
    )  # fmt: skip


def _cpu(percent: float | None) -> tuple[str, int]:
    if percent is None:
        return "--", 0
    return f"{percent:.0f}%", min(100, round(percent))


def _memory(used: int | None, limit: int | None) -> tuple[str, int]:
    if used is None:
        return "--", 0
    mb = round(used / MB)
    text = f"{mb} MB" if mb < 1024 else f"{used / MB / 1024:.1f} GB"
    return text, min(100, round(used / limit * 100)) if limit else 0


def _state_and_caption(shown: Container | None, failed: bool) -> tuple[str, str]:
    state = "error" if failed else "missing" if shown is None else shown_state(shown)
    return state, f"EXIT {shown.exit_code}" if state == "exited" and shown else CAPTIONS[state]


def container(controller: str | None, settings: Settings, snapshot: Snapshot | None) -> dict:
    state = _nothing_to_show(snapshot)
    if state and not (state == "empty" and settings.container):
        return _message(controller, settings, state)
    shown = choose(snapshot.containers, settings.container)
    state, caption = _state_and_caption(shown, snapshot.status == "failed")
    use = snapshot.usage.get(shown.id) if shown else None
    cpu, cpu_bar = _cpu(use.cpu if use else None)
    memory, memory_bar = _memory(use.memory, use.limit) if use else ("--", 0)
    return _model(
        "container", controller, settings, state, caption=caption, label=shown.label if shown else settings.container,
        cpu=cpu, cpu_bar=cpu_bar, memory=memory, memory_bar=memory_bar,
    )  # fmt: skip


def control(
    controller: str | None, settings: Settings, snapshot: Snapshot | None, busy: str | None, hold: int | None
) -> dict:
    """`busy`: the operation under way. `hold`: how much of the hold has passed, in percent; None when not pressed."""
    if not settings.container:
        return _message(controller, settings, "setup")
    state = _nothing_to_show(snapshot)
    if state and state != "empty":
        return _message(controller, settings, state)
    shown = choose(snapshot.containers, settings.container)
    state, caption = _state_and_caption(shown, snapshot.status == "failed")
    write = write_for(settings.operation, shown) if shown and state != "error" else None
    if settings.operation == "restart":
        glyph = "restart"
    else:
        glyph = "stop" if shown and is_up(shown) else "start"
    if busy:
        glyph, state, caption = busy, "busy", BUSY[busy]
    elif hold is not None and write:
        state, caption = "holding", f"HOLD TO {write.operation.upper()}"
    return _model(
        "control", controller, settings, state, caption=caption, label=shown.label if shown else settings.container,
        glyph=glyph, ready=write is not None and not busy, hold=hold if state == "holding" else None,
    )  # fmt: skip
