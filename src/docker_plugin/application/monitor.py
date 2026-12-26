"""One poller for all controls: it asks the engine only while a control is visible, or when someone asks."""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from ..domain.containers import Container, counts, is_up, ordered
from ..domain.usage import Sample, Usage, usage
from .ports import Engine, EngineError, EngineOff, Log

SECOND_SAMPLE = 0.5  # seconds: processor use needs two samples, so a new container is read again soon

Wanted = Callable[[Sequence[Container]], str | None]


@dataclass(frozen=True)
class Snapshot:
    status: str  # "ok", "off" (no engine) or "failed": `containers` are then those of the last good read
    containers: tuple[Container, ...] = ()
    usage: Mapping[str, Usage] = field(default_factory=dict)


@dataclass(frozen=True)
class _Subscriber:
    on_read: Callable[[], None]
    wanted: Wanted  # the id of the container whose use the control shows


def _nothing(containers: Sequence[Container]) -> None:
    return None


class Monitor:
    def __init__(self, engine: Engine, log: Log):
        self._engine = engine
        self._log = log
        self._lock = threading.Lock()
        self._subscribers: dict[str, _Subscriber] = {}
        self._requests: list[Callable[[bool], None]] = []
        self._snapshot: Snapshot | None = None
        self._samples: dict[str, Sample] = {}  # only the monitor's thread uses it
        self._logged: str | None = None
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def snapshot(self) -> Snapshot | None:
        with self._lock:
            return self._snapshot

    # --- controls ---
    def subscribe(self, context: str, on_read: Callable[[], None], wanted: Wanted = _nothing) -> None:
        """Read for this control from now on; `on_read` is called on the monitor's thread after every read."""
        with self._lock:
            self._subscribers[context] = _Subscriber(on_read, wanted)
        self._wake.set()

    def unsubscribe(self, context: str) -> None:
        with self._lock:
            self._subscribers.pop(context, None)
            if not self._subscribers:
                self._snapshot = None  # an old reading must not greet the next control

    def read_now(self, done: Callable[[bool], None] | None = None) -> None:
        """Read soon; `done(ok)` is called on the monitor's thread, before the controls are told."""
        if done is not None:
            with self._lock:
                self._requests.append(done)
        self._wake.set()

    # --- reading ---
    def run_once(self) -> float | None:
        """One read, if anyone needs it; the seconds until the next one, or None when nobody does."""
        with self._lock:
            requests, self._requests = self._requests, []
            subscribers = list(self._subscribers.values())
        if not subscribers and not requests:
            self._samples = {}
            return None
        fresh, first = self._read(subscribers)
        with self._lock:
            # Requests are answered from the fresh reading even when no control is visible; it is dropped below.
            self._snapshot = fresh
        for done in requests:
            self._call(lambda done=done: done(fresh.status == "ok"))
        for subscriber in subscribers:
            self._call(subscriber.on_read)
        with self._lock:
            if not self._subscribers:
                self._snapshot = None
        return min(SECOND_SAMPLE, self._engine.interval) if first else self._engine.interval

    def _read(self, subscribers: Sequence[_Subscriber]) -> tuple[Snapshot, bool]:
        """The new snapshot, and whether a container was sampled for the first time."""
        try:
            containers = ordered(self._engine.containers())
        except EngineOff:
            self._samples = {}
            self._tell("Docker is off")
            return Snapshot("off"), False
        except Exception as e:  # whatever fails, the display says so and the next pass tries again
            self._tell(f"read failed: {e if isinstance(e, EngineError) else type(e).__name__}", bad=True)
            last = self.snapshot
            return Snapshot("failed", last.containers, last.usage) if last else Snapshot("failed"), False
        n = counts(containers)
        self._tell(f"containers: {n.running} running, {n.stopped} stopped, {n.unhealthy} unhealthy")
        wanted = {self._wanted(s, containers) for s in subscribers}
        before, self._samples = self._samples, {}
        found: dict[str, Usage] = {}
        for container in containers:
            if container.id not in wanted or not is_up(container):
                continue
            try:
                sample = self._engine.sample(container.id)
            except Exception:  # it may have just stopped: its use is unknown, the rest of the reading holds
                continue
            self._samples[container.id] = sample
            found[container.id] = usage(before.get(container.id), sample)
        return Snapshot("ok", containers, found), any(id not in before for id in self._samples)

    def _wanted(self, subscriber: _Subscriber, containers: Sequence[Container]) -> str | None:
        try:
            return subscriber.wanted(containers)
        except Exception as e:  # one broken control must not stop the others
            self._log.error(f"a control failed: {type(e).__name__}")
            return None

    def _tell(self, message: str, bad: bool = False) -> None:
        """Log a change once. Never a container's name."""
        if message != self._logged:
            (self._log.warning if bad else self._log.info)(message)
            self._logged = message

    def _call(self, callback: Callable[[], None]) -> None:
        try:
            callback()
        except Exception as e:  # one broken control must not stop the others
            self._log.error(f"a control failed: {type(e).__name__}")

    # --- the thread ---
    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="monitor", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.is_set():
            self._wake.clear()
            # None (nothing visible): sleep until a control appears or someone asks.
            self._wake.wait(self.run_once())

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
