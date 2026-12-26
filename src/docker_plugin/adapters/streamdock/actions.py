"""The three actions on keys and knobs (contracts/streamdock.md).

A visible control subscribes to the monitor, which tells it after every read; it draws only when its view model changed.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace

from ...application import presenter
from ...application.commands import Commands
from ...application.monitor import Monitor, Snapshot
from ...domain import controls
from ...domain.containers import Container
from ...domain.gate import Write, write_for
from ..render.pictures import picture as render_picture
from .runtime import Action, Plugin, log

HOLD_STEPS = 5
HOLD_STEP = 0.2  # seconds: a hold of one second, drawn in five steps
HINT = 1.5  # seconds the hint stays after a short press


def _later(seconds: float, work: Callable[[], None]) -> None:
    timer = threading.Timer(seconds, work)
    timer.daemon = True
    timer.start()


@dataclass
class Services:
    monitor: Monitor
    commands: Commands
    picture: Callable[[Mapping], str] = render_picture
    later: Callable[[float, Callable[[], None]], None] = _later


class DockerAction(Action):
    """What the three actions share: drawing after every read, the settings, the settings page's list."""

    def __init__(self, action: str, context: str, settings: dict, plugin: Plugin, services: Services):
        super().__init__(action, context, settings, plugin)
        self.services = services
        self._visible = False
        self._model: dict | None = None
        self._draw_lock = threading.Lock()

    @property
    def checked(self) -> controls.Settings:
        return controls.read_settings(self.settings)

    def view(self, snapshot: Snapshot | None) -> dict:
        raise NotImplementedError

    def wanted(self, containers: Sequence[Container]) -> str | None:
        """The id of the container whose processor and memory use this control shows."""
        return None

    # --- lifecycle ---
    def on_appeared(self) -> None:
        self._visible = True
        self.set_title("")
        try:
            self.redraw()
        finally:  # a first picture that fails must not stop the readings: the next one draws again
            self.services.monitor.subscribe(self.context, self.redraw, self.wanted)

    def on_will_disappear(self) -> None:
        with self._draw_lock:  # a redraw already running on another thread finishes first
            self._visible = False
        self.services.monitor.unsubscribe(self.context)

    def on_did_receive_settings(self, settings: dict) -> None:
        super().on_did_receive_settings(settings)
        self.redraw()
        self.services.monitor.read_now()  # the use of another container may be wanted now

    # --- input ---
    def on_key_up(self, payload: dict) -> None:
        self.services.monitor.read_now(self._pressed)

    def on_dial_up(self, payload: dict) -> None:
        self.services.monitor.read_now(self._pressed)

    def on_send_to_plugin(self, payload: dict) -> None:
        if payload.get("request") == "listContainers":
            self.services.monitor.read_now(self._list_containers)

    # --- after a read, on the monitor's thread ---
    def _pressed(self, ok: bool) -> None:
        if not ok:
            self.alert()

    def alert(self) -> None:
        if self._visible:
            self.show_alert()

    def _list_containers(self, ok: bool) -> None:
        snapshot = self.services.monitor.snapshot
        if not ok or snapshot is None:
            off = snapshot is not None and snapshot.status == "off"
            self.send_to_inspector({"error": "Docker is not running" if off else "the containers could not be read"})
            return
        found = []
        for c in snapshot.containers:
            name = c.name if c.label == c.name else f"{c.label} - {c.name}"
            found.append({"id": c.name, "name": f"{name} ({c.state})"})
        self.send_to_inspector({"containers": found})

    # --- drawing ---
    def redraw(self) -> None:
        with self._draw_lock:
            if not self._visible:
                return
            snapshot = self.services.monitor.snapshot
            model = self.view(snapshot)
            if model != self._model:
                self.set_image(self.services.picture(model))
                self._model = model  # only once drawn: a picture that failed is tried again
            self.on_drawn(model, snapshot)

    def on_drawn(self, model: dict, snapshot: Snapshot | None) -> None:
        """The control now shows this."""


class OverviewAction(DockerAction):
    def view(self, snapshot: Snapshot | None) -> dict:
        return presenter.overview(self.controller, self.checked, snapshot)


class ContainerAction(DockerAction):
    def view(self, snapshot: Snapshot | None) -> dict:
        return presenter.container(self.controller, self.checked, snapshot)

    def wanted(self, containers: Sequence[Container]) -> str | None:
        shown = controls.choose(containers, self.checked.container)
        return shown.id if shown else None

    def on_dial_rotate(self, payload: dict) -> None:
        ticks = payload.get("ticks")
        snapshot = self.services.monitor.snapshot
        if type(ticks) is not int or snapshot is None:
            return
        current = self.checked
        turned = controls.turn(snapshot.containers, current, ticks)
        if turned != current:
            self.set_settings({**self.settings, "container": turned.container})
            self.send_to_inspector({"settings": self.settings})  # an open settings page saves its whole copy
            self.redraw()
            self.services.monitor.read_now()


@dataclass(frozen=True)
class _Hold:
    """A press that is still down: what it will do, decided from the picture shown when it began."""

    write: Write | None = None
    shown: Container | None = None
    begun: int = 0  # changes of the container begun before the press


def _same(a: Container, b: Container) -> bool:
    return (a.id, a.name, a.state) == (b.id, b.name, b.state)


class ControlAction(DockerAction):
    """A held press starts, stops or restarts the one container set for the key. A short press changes nothing."""

    def __init__(self, action: str, context: str, settings: dict, plugin: Plugin, services: Services):
        super().__init__(action, context, settings, plugin, services)
        self._hold_lock = threading.Lock()
        self._hold: _Hold | None = None  # set while the key is down and the change was not sent yet
        self._seen = _Hold()  # what the last picture that showed the state offered; the hint hides the state
        self._press = 0  # counts the presses: a timer of an earlier press does nothing
        self._progress: int | None = None  # percent of the hold; None when no hint is shown

    def view(self, snapshot: Snapshot | None) -> dict:
        settings = self.checked
        shown = controls.choose(snapshot.containers, settings.container) if snapshot and settings.container else None
        busy = self.services.commands.busy(shown.id) if shown else None
        with self._hold_lock:
            seen = self._seen.shown
            if self._hold is None and not (shown and seen and _same(shown, seen)):
                self._progress = None  # another state than before the hint: show it
        return presenter.control(self.controller, settings, snapshot, busy, self._progress)

    def on_drawn(self, model: dict, snapshot: Snapshot | None) -> None:
        if model["state"] != "holding":
            self._seen = self._offer(snapshot)

    def _offer(self, snapshot: Snapshot | None) -> _Hold:
        """What holding the key would do according to this reading."""
        settings = self.checked
        if not settings.container or snapshot is None or snapshot.status != "ok":
            return _Hold()
        shown = controls.choose(snapshot.containers, settings.container)
        write = write_for(settings.operation, shown) if shown else None
        if write is None or self.services.commands.busy(write.container_id):
            return _Hold()
        return _Hold(write, shown)

    # --- the hold ---
    def on_key_down(self, payload: dict) -> None:
        hold = self._offered()
        log.info("control key: down, %s", hold.write.operation if hold.write else "nothing to do")
        with self._hold_lock:
            self._press += 1
            press = self._press
            self._hold = hold
            self._progress = 0
        self.redraw()
        self.services.later(HOLD_STEP, lambda: self._step(press, 1))

    def _offered(self) -> _Hold:
        """What the picture on the key offers; nothing when the last reading is already another than the one drawn."""
        seen = self._seen
        if seen.shown is None:
            return seen
        begun = self.services.commands.begun(seen.shown.id)  # first: a change begun from here on is noticed by `run`
        now = self._offer(self.services.monitor.snapshot)
        return replace(now, begun=begun) if now.shown and _same(now.shown, seen.shown) else _Hold()

    def _step(self, press: int, step: int) -> None:
        with self._hold_lock:
            if press != self._press or self._hold is None:
                return
            hold = self._hold
            finished = step >= HOLD_STEPS
            if finished:
                self._hold = None
                self._progress = None
            else:
                self._progress = step * 100 // HOLD_STEPS
        if finished:
            self._act(hold)
        else:
            self.redraw()
            self.services.later(HOLD_STEP, lambda: self._step(press, step + 1))

    def _act(self, hold: _Hold) -> None:
        if hold.write is None or hold.shown is None or not self._visible:
            self.alert()
        elif not self.services.commands.run(hold.write, hold.shown, hold.begun, self._pressed):
            self.alert()  # another change of this container is under way, or was during the hold
        self.redraw()

    def on_key_up(self, payload: dict) -> None:
        log.info("control key: up")
        with self._hold_lock:
            if self._hold is None:
                return  # the hold was long enough, or it was cancelled
            self._hold = None
            self._progress = 0
            press = self._press
        self.redraw()
        self.services.later(HINT, lambda: self._forget_hint(press))

    def _forget_hint(self, press: int) -> None:
        with self._hold_lock:
            if press != self._press or self._hold is not None:
                return
            self._progress = None
        self.redraw()

    def _cancel(self) -> None:
        with self._hold_lock:
            self._press += 1
            self._hold = None
            self._progress = None
            self._seen = _Hold()  # until a picture with the new settings is there

    def on_will_disappear(self) -> None:
        self._cancel()
        super().on_will_disappear()

    def on_did_receive_settings(self, settings: dict) -> None:
        self._cancel()
        super().on_did_receive_settings(settings)

    def on_dial_up(self, payload: dict) -> None:
        """The action is for keys only; a knob or a touch never changes a container."""


_CLASSES: dict[str, type[DockerAction]] = {
    "overview": OverviewAction,
    "container": ContainerAction,
    "control": ControlAction,
}


def action_factory(services: Services) -> Callable[[str, str, dict, Plugin], DockerAction | None]:
    def create(action: str, context: str, settings: dict, plugin: Plugin) -> DockerAction | None:
        kind = _CLASSES.get(action.rsplit(".", 1)[-1])
        return kind(action, context, settings, plugin, services) if kind else None

    return create
