"""The three actions on keys and knobs (contracts/streamdock.md) with an in-memory engine and hand-run timers."""

import json
from dataclasses import replace

import pytest

from docker_plugin.adapters.streamdock import actions
from docker_plugin.adapters.streamdock.actions import HINT, HOLD_STEP, HOLD_STEPS, Services, action_factory
from docker_plugin.adapters.streamdock.runtime import Plugin
from docker_plugin.application.commands import Commands
from docker_plugin.application.monitor import Monitor
from docker_plugin.application.ports import EngineError
from tests.application.fakes import FakeEngine, FakeLog
from tests.data_containers import box

WEB, DB, OLD = box("web"), box("db"), box("old", "exited", exit_code=0)


class Dock:
    """A plugin whose messages, timers and command threads are recorded and run by hand."""

    def __init__(self, *found):
        self.engine, self.log = FakeEngine(*found), FakeLog()
        self.monitor = Monitor(self.engine, self.log)
        self.work, self.timers, self.drawn, self.sent = [], [], [], []
        self.commands = Commands(self.engine, self.monitor, self.log, self.work.append)
        self.services = Services(self.monitor, self.commands, self.draw, lambda s, work: self.timers.append((s, work)))
        self.plugin = Plugin(1, "u", "r", action_factory(self.services), on_wake=self.monitor.read_now)
        self.plugin.send = self.sent.append

    def draw(self, model):
        self.drawn.append(model)
        return f"picture {len(self.drawn)}"

    def event(self, name, context="c", action="container", **payload):
        message = {"event": name, "context": context, "action": f"com.unotakashi.docker.{action}", "payload": payload}
        self.plugin.handle(json.dumps(message))

    def appear(self, action="container", controller="Knob", context="c", **settings):
        self.event("willAppear", context, action, controller=controller, settings=settings)
        self.monitor.run_once()

    def events(self, name):
        return [m for m in self.sent if m["event"] == name]

    def tick(self, seconds=HOLD_STEP):
        """Let the next timer run out."""
        wait, work = self.timers.pop(0)
        assert wait == seconds
        work()

    def finish(self):
        """Run the command threads, then the reading that follows them."""
        while self.work:
            self.work.pop(0)()
        self.monitor.run_once()


@pytest.fixture
def dock():
    return Dock(WEB, DB, OLD)


@pytest.fixture
def key(dock):
    dock.appear("control", "Keypad", container="web")
    return dock


# --- what the actions share ---


@pytest.mark.parametrize(
    ("action", "controller"),
    [
        ("overview", "Knob"),
        ("overview", "Keypad"),
        ("container", "Knob"),
        ("container", "Keypad"),
        ("control", "Keypad"),
    ],
)
def test_appearing_draws_then_reads(dock, action, controller):
    dock.event("willAppear", action=action, controller=controller, settings={"container": "web"})
    assert [m["event"] for m in dock.sent] == ["setTitle", "setImage"] and dock.drawn[0]["state"] == "loading"
    dock.monitor.run_once()
    assert dock.drawn[-1]["view"] == action and dock.drawn[-1]["kind"] == ("knob" if controller == "Knob" else "key")


def test_a_first_picture_that_fails_does_not_stop_the_readings(dock):
    dock.services.picture = lambda model: 1 / 0
    dock.event("willAppear", action="overview", controller="Knob", settings={})
    dock.services.picture = dock.draw
    dock.monitor.run_once()
    assert dock.drawn[-1]["running"] == 2


def test_the_same_picture_is_not_drawn_or_sent_twice(dock):
    dock.appear("overview")
    dock.monitor.run_once()
    assert len(dock.drawn) == len(dock.events("setImage")) == 2


@pytest.mark.parametrize(("controller", "event"), [("Keypad", "keyUp"), ("Knob", "dialUp"), ("Knob", "touchTap")])
@pytest.mark.parametrize("action", ["overview", "container"])
def test_a_press_reads_again_and_changes_nothing(dock, action, controller, event):
    dock.appear(action, controller)
    dock.monitor._wake.clear()
    dock.event("keyDown", action=action)
    assert not dock.monitor._wake.is_set() and dock.timers == []
    dock.event(event, action=action)
    assert dock.monitor._wake.is_set()
    dock.monitor.run_once()
    assert dock.events("showAlert") == [] and dock.engine.writes == [] and dock.work == []


def test_a_press_that_cannot_read_flashes_an_alert(dock):
    dock.appear("overview")
    dock.engine.broken()
    dock.monitor.run_once()
    assert dock.events("showAlert") == [] and dock.drawn[-1]["state"] == "error"
    dock.event("dialUp")
    dock.monitor.run_once()
    assert dock.events("showAlert") == [{"event": "showAlert", "context": "c"}]
    dock.event("dialUp")
    dock.event("willDisappear")
    dock.monitor.run_once()
    assert len(dock.events("showAlert")) == 1  # a control that is gone shows nothing


def test_a_hidden_control_draws_nothing_and_stops_the_readings(dock):
    dock.appear("overview")
    action = dock.plugin.actions["c"]
    dock.event("willDisappear")
    count = len(dock.drawn)
    action.redraw()
    assert len(dock.drawn) == count and dock.monitor.run_once() is None


def test_settings_change_the_picture_and_the_container_whose_use_is_read(dock):
    dock.appear("container")
    assert dock.engine.sampled[-1] == DB.id and dock.drawn[-1]["label"] == "db"  # the first running one
    dock.event("didReceiveSettings", settings={"container": "web", "theme": "green"})
    dock.monitor.run_once()
    assert dock.engine.sampled[-1] == WEB.id
    assert (dock.drawn[-1]["label"], dock.drawn[-1]["theme"]) == ("web", "green")


def test_overview_reads_no_use(dock):
    dock.appear("overview")
    assert dock.engine.sampled == []


def test_waking_up_reads_again(dock):
    dock.monitor._wake.clear()
    dock.event("systemDidWakeUp")
    assert dock.monitor._wake.is_set()


def test_unknown_actions_are_refused(dock):
    assert action_factory(dock.services)("com.unotakashi.docker.remove", "c", {}, dock.plugin) is None


# --- the settings page ---


def test_the_inspector_gets_the_containers():
    dock = Dock(WEB, box("quiet_heron", "exited", label="sample-project"))
    dock.appear("overview")
    dock.event("sendToPlugin", request="something else")
    dock.event("sendToPlugin", request="listContainers")
    dock.monitor.run_once()
    (answer,) = dock.events("sendToPropertyInspector")
    assert answer["payload"] == {
        "containers": [
            {"id": "web", "name": "web (running)"},
            {"id": "quiet_heron", "name": "sample-project - quiet_heron (exited)"},
        ]
    }


@pytest.mark.parametrize(
    ("break_it", "message"), [("off", "Docker is not running"), ("broken", "the containers could not be read")]
)
def test_the_inspector_is_told_when_there_is_no_list(dock, break_it, message):
    dock.appear("control", "Keypad")
    getattr(dock.engine, break_it)()
    dock.event("sendToPlugin", request="listContainers")
    dock.monitor.run_once()
    assert dock.events("sendToPropertyInspector")[-1]["payload"] == {"error": message}


# --- the turn ---


def test_a_turn_chooses_saves_and_draws(dock):
    dock.appear("container", other=1)
    dock.event("dialRotate", ticks=1)
    assert dock.events("setSettings")[-1]["payload"] == {"other": 1, "container": "web"}
    assert dock.drawn[-1]["label"] == "web"
    (told,) = dock.events("sendToPropertyInspector")  # an open settings page must not save the old choice again
    assert told["payload"] == {"settings": {"other": 1, "container": "web"}}
    dock.monitor.run_once()
    assert dock.engine.sampled[-1] == WEB.id
    dock.event("dialRotate", ticks=5)
    count = len(dock.sent)
    dock.event("dialRotate", ticks=1)
    for bad in ("1", None, True, 1.5):
        dock.event("dialRotate", ticks=bad)
    assert dock.drawn[-1]["label"] == "old" and len(dock.sent) == count


def test_turns_do_nothing_before_a_reading_or_on_the_overview(dock):
    dock.event("willAppear", controller="Knob", settings={})
    dock.event("dialRotate", ticks=1)
    dock.appear("overview", context="o")
    dock.event("dialRotate", "o", "overview", ticks=1)
    assert dock.events("setSettings") == []


# --- the held key ---


def test_a_hold_of_a_second_stops_a_running_container_once(key):
    key.event("keyDown")
    assert (key.drawn[-1]["caption"], key.drawn[-1]["hold"]) == ("HOLD TO STOP", 0)
    shown = []
    for _ in range(HOLD_STEPS - 1):
        key.tick()
        shown.append(key.drawn[-1]["hold"])
    assert shown == [20, 40, 60, 80] and key.work == []
    key.tick()
    assert key.drawn[-1]["caption"] == "STOPPING..." and key.timers == [] and len(key.work) == 1
    key.event("keyUp")
    key.engine.found = (WEB, DB, OLD)
    key.work.pop()()
    assert key.engine.writes == [("stop", WEB.id)]
    key.engine.found = (replace(WEB, state="exited", exit_code=0), DB, OLD)
    key.monitor.run_once()
    assert key.drawn[-1]["caption"] == "STOPPED" and key.drawn[-1]["glyph"] == "start"
    assert key.events("showAlert") == [] and key.work == []


def hold(dock, context="c"):
    dock.event("keyDown", context)
    for _ in range(HOLD_STEPS):
        dock.tick()
    dock.event("keyUp", context)


@pytest.mark.parametrize(
    ("name", "operation", "sent"),
    [
        ("old", "toggle", ("start", OLD.id)),
        ("web", "restart", ("restart", WEB.id)),
        ("web", "nonsense", ("stop", WEB.id)),
    ],
)
def test_a_hold_does_what_the_key_is_set_to(dock, name, operation, sent):
    dock.appear("control", "Keypad", container=name, operation=operation)
    hold(dock)
    dock.finish()
    assert dock.engine.writes == [sent]


@pytest.mark.parametrize("steps", range(HOLD_STEPS))
def test_a_short_press_changes_nothing_and_shows_the_hint_for_a_moment(key, steps):
    key.event("keyDown")
    for _ in range(steps):
        key.tick()
    key.event("keyUp")
    key.tick()  # the timer of the press that ended
    assert key.drawn[-1]["caption"] == "HOLD TO STOP" and key.drawn[-1]["hold"] == 0
    key.tick(HINT)
    assert key.drawn[-1]["caption"] == "RUNNING"
    key.finish()
    assert key.engine.writes == [] and key.timers == [] and key.events("showAlert") == []


def test_short_presses_do_not_add_up(key):
    for _ in range(HOLD_STEPS + 2):
        key.event("keyDown")
        key.event("keyUp")
    while key.timers:
        key.timers.pop(0)[1]()
    key.finish()
    assert key.engine.writes == [] and key.drawn[-1]["caption"] == "RUNNING"


def test_a_repeated_key_down_starts_again(key):
    key.event("keyDown")
    key.tick()
    key.event("keyDown")
    key.timers.pop(0)[1]()  # the first press's timer: nothing
    assert key.drawn[-1]["hold"] == 0
    for _ in range(HOLD_STEPS):
        key.tick()
    key.finish()
    assert key.engine.writes == [("stop", WEB.id)]


@pytest.mark.parametrize("event", ["willDisappear", "deleteAction", "didReceiveSettings"])
def test_a_control_that_leaves_or_changes_during_a_hold_sends_nothing(key, event):
    key.event("keyDown")
    key.tick()
    key.event(event, settings={"container": "db"})
    while key.timers:
        key.timers.pop(0)[1]()
    key.finish()
    assert key.engine.writes == [] and key.events("showAlert") == []


@pytest.mark.parametrize("settings", [{}, {"container": "gone"}])
def test_a_hold_without_a_container_alerts(dock, settings):
    dock.appear("control", "Keypad", **settings)
    hold(dock)
    dock.finish()
    assert dock.engine.writes == [] and len(dock.events("showAlert")) == 1


@pytest.mark.parametrize("trouble", ["off", "broken"])
def test_a_hold_without_a_good_reading_alerts(key, trouble):
    getattr(key.engine, trouble)()
    key.monitor.run_once()
    hold(key)
    assert key.work == [] and len(key.events("showAlert")) == 1


def test_a_hold_before_the_first_reading_alerts(dock):
    dock.event("willAppear", action="control", controller="Keypad", settings={"container": "web"})
    hold(dock)
    assert dock.work == [] and len(dock.events("showAlert")) == 1


def test_a_container_that_changed_after_the_picture_is_left_alone(key):
    key.event("keyDown")
    key.engine.found = (replace(WEB, state="exited", exit_code=0),)
    for _ in range(HOLD_STEPS):
        key.tick()
    key.finish()
    assert key.engine.writes == [] and len(key.events("showAlert")) == 1
    assert key.drawn[-1]["caption"] == "STOPPED"


def test_a_change_seen_during_the_hold_does_not_turn_a_stop_into_a_start(key):
    key.event("keyDown")
    key.engine.found = (replace(WEB, state="exited", exit_code=0),)
    key.tick()
    key.monitor.run_once()  # the picture now offers to start
    for _ in range(HOLD_STEPS - 1):
        key.tick()
    key.finish()
    assert key.engine.writes == []


def test_a_second_hold_while_busy_sends_nothing(key):
    key.appear("control", "Keypad", "other", container="web", operation="restart")
    hold(key)
    hold(key, "other")
    assert len(key.work) == 1 and [m["context"] for m in key.events("showAlert")] == ["other"]
    key.finish()
    assert key.engine.writes == [("stop", WEB.id)]


@pytest.mark.parametrize("second", ["c", "other"])
@pytest.mark.parametrize("refused", [False, True])
def test_a_hold_begun_while_a_change_is_under_way_sends_nothing(key, second, refused):
    """Also when that change ends before the hold does, and the container looks as before."""
    key.engine.write_error = EngineError("HTTP 500") if refused else None
    key.appear("control", "Keypad", "other", container="web", operation="restart")
    hold(key, "other")
    key.event("keyUp", "other", "control")
    key.timers.clear()
    key.event("keyDown", second, "control")
    key.tick()
    key.finish()
    sent = len(key.events("showAlert"))
    for _ in range(HOLD_STEPS - 1):
        key.tick()
    key.finish()
    assert key.engine.writes == [("restart", WEB.id)] and len(key.events("showAlert")) == sent + 1


def test_a_change_from_another_key_during_the_hold_stops_it(key):
    key.appear("control", "Keypad", "other", container="web", operation="restart")
    key.event("keyDown", "c", "control")
    first = key.timers.pop()
    hold(key, "other")
    key.finish()  # the restart is over before the first key's second is
    key.timers.append(first)
    for _ in range(HOLD_STEPS):
        key.tick()
    key.finish()
    assert key.engine.writes == [("restart", WEB.id)] and len(key.events("showAlert")) == 1


def test_a_hold_does_only_what_the_picture_offered(key):
    """The container ended after the picture was drawn: the press meant "stop", so it must not start it."""
    key.engine.found = (replace(WEB, state="exited", exit_code=0),)
    with key.monitor._lock:  # as between the monitor's new snapshot and the redraw that follows it
        key.monitor._snapshot = replace(key.monitor._snapshot, containers=key.engine.found)
    hold(key)
    key.finish()
    assert key.engine.writes == [] and len(key.events("showAlert")) == 1


@pytest.mark.parametrize(("before", "after"), [("exited", "running"), ("running", "exited")])
def test_a_change_of_state_behind_the_hint_is_shown_and_must_be_seen_first(before, after):
    """ "HOLD TO RESTART" looks the same for every state, so the picture must first show the new one."""
    old, new = (replace(WEB, state=s, exit_code=0 if s == "exited" else None) for s in (before, after))
    key = Dock(old)
    key.appear("control", "Keypad", container="web", operation="restart")
    key.event("keyDown", "c", "control")
    key.event("keyUp", "c", "control")
    key.timers.clear()
    assert key.drawn[-1]["state"] == "holding"
    key.engine.found = (new,)
    with key.monitor._lock:  # the new reading is there, the redraw that follows it is not
        key.monitor._snapshot = replace(key.monitor._snapshot, containers=(new,))
    hold(key)
    key.finish()
    assert key.engine.writes == [] and len(key.events("showAlert")) == 1
    assert key.drawn[-1]["caption"] == {"running": "RUNNING", "exited": "STOPPED"}[after]
    hold(key)  # now the picture shows it
    key.finish()
    assert key.engine.writes == [("restart", WEB.id)]


def test_a_new_state_ends_the_hint(key):
    key.event("keyDown", "c", "control")
    key.event("keyUp", "c", "control")
    key.engine.found = (replace(WEB, state="exited", exit_code=0),)
    key.monitor.run_once()
    assert key.drawn[-1]["caption"] == "STOPPED"


def test_a_press_just_as_the_hint_ends_counts(key):
    key.event("keyDown", "c", "control")
    key.event("keyUp", "c", "control")
    key.timers.clear()
    key.plugin.actions["c"]._progress = None  # the hint is over, the redraw that follows is not done yet
    hold(key)
    key.finish()
    assert key.engine.writes == [("stop", WEB.id)] and key.events("showAlert") == []


def test_new_settings_whose_picture_fails_offer_nothing(key):
    def broken(model):
        raise ValueError("no picture")

    key.services.picture = broken
    key.event("didReceiveSettings", "c", "control", settings={"container": "db"})
    key.services.picture = key.draw
    assert key.plugin.actions["c"]._offered().write is None


def test_a_refused_change_alerts(key):
    key.engine.write_error = EngineError("HTTP 500")
    hold(key)
    key.finish()
    assert len(key.events("showAlert")) == 1 and key.drawn[-1]["caption"] == "RUNNING"


def test_the_control_action_on_a_knob_changes_nothing(dock):
    dock.appear("control", "Knob", container="web")
    for event in ("dialDown", "dialUp", "touchTap"):
        dock.event(event)
    dock.event("dialRotate", ticks=1)
    assert dock.timers == [] and dock.work == [] and dock.events("setSettings") == []


def test_the_real_timer_runs_once():
    import threading

    rang = threading.Event()
    actions._later(0.01, rang.set)
    assert rang.wait(2)


def test_presses_are_logged_without_names(key, caplog):
    """Whether and when Stream Dock reports a key going down and up is what a report about a hold needs."""
    with caplog.at_level("INFO", logger="docker-plugin"):
        key.event("keyDown", "c", "control")
        key.event("keyUp", "c", "control")
    assert [r.getMessage() for r in caplog.records] == ["control key: down, stop", "control key: up"]
