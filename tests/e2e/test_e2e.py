"""End to end: the real plugin process (main.py) between a fake MiraBox Stream Dock and the simulator."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path

from websockets.asyncio.server import serve

from docker_plugin.adapters.engine.simulator import invented_id
from docker_plugin.adapters.render.pictures import picture

ROOT = Path(__file__).resolve().parents[2]
SIZES = {"overview": (176, 112), "container": (176, 112), "control": (144, 144)}
WEB = {"name": "web", "state": "running"}  # no "cpu": its use stays 0 %, so every picture can be foretold
OLD = {"name": "old-secret-name", "state": "exited", "exit_code": 0}


def overview(state, caption, running, total, unhealthy=0):
    return picture({"view": "overview", "kind": "knob", "theme": "mono", "state": state, "caption": caption,
                    "running": running, "stopped": total - running, "total": total,
                    "unhealthy": unhealthy})  # fmt: skip


def message(state, big, caption, kind="knob"):
    return picture({"view": "message", "kind": kind, "theme": "mono", "state": state, "big": big, "caption": caption})


def container(label, state, caption, cpu="--", memory="--"):
    return picture({"view": "container", "kind": "knob", "theme": "mono", "state": state, "caption": caption,
                    "label": label, "cpu": cpu, "cpu_bar": 0, "memory": memory, "memory_bar": 0})  # fmt: skip


def control(state, caption, glyph, ready=True, hold=None):
    return picture({"view": "control", "kind": "key", "theme": "green", "state": state, "caption": caption,
                    "label": "web", "glyph": glyph, "ready": ready, "hold": hold})  # fmt: skip


class Session:
    def __init__(self):
        self.messages: list[tuple[float, dict]] = []
        self.connection = None
        self.connected = asyncio.Event()

    async def handler(self, connection):
        self.connection = connection
        self.connected.set()
        async for text in connection:
            self.messages.append((time.monotonic(), json.loads(text)))

    async def send(self, event, context, **payload):
        action = f"com.unotakashi.docker.{context}"
        message = {"event": event, "context": context, "action": action, "payload": payload}
        await self.connection.send(json.dumps(message))
        return time.monotonic()

    async def wait(self, event, context, value=None, since=0.0, timeout=10.0):
        """The time of the first such message (with this picture, when given)."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for t, m in self.messages:
                if t >= since and m["event"] == event and m.get("context") == context:
                    if value is None or m["payload"].get("image") == value:
                        return t
            await asyncio.sleep(0.02)
        raise AssertionError(f"no {event} for {context}")


async def scenario(tmp: Path) -> tuple[Session, int, str]:
    session, script, writes = Session(), tmp / "engine.json", tmp / "engine.json.writes"

    def play(*entries):
        new = tmp / "new.json"
        new.write_text(json.dumps(entries[0] if isinstance(entries[0], str) else entries), encoding="utf-8")
        for _ in range(50):  # Windows refuses while the plugin has the file open
            try:
                new.replace(script)
                return time.monotonic()
            except PermissionError:
                time.sleep(0.01)
        raise AssertionError("the simulator's file could not be replaced")

    play(WEB, OLD)
    env = {**os.environ, "DOCKER_PLUGIN_SIMULATOR": str(script), "PLUGIN_LOG_DIR": str(tmp / "logs")}
    async with serve(session.handler, "127.0.0.1", 0) as server:
        port = str(server.sockets[0].getsockname()[1])
        args = ["-port", port, "-pluginUUID", "uuid-e2e", "-registerEvent", "registerPlugin", "-info", "{}"]
        process = subprocess.Popen([sys.executable, str(ROOT / "main.py"), *args], env=env)
        try:
            await asyncio.wait_for(session.connected.wait(), 20)
            sent = await session.send("willAppear", "overview", controller="Knob", settings={})
            shown = await session.wait("setImage", "overview", overview("normal", "ALL OK", 1, 2))
            assert shown - sent < 2  # SC-001
            await session.send("willAppear", "container", controller="Knob", settings={})
            await session.wait("setImage", "container", container("web", "running", "RUNNING", "0%", "0 MB"))
            await session.send(
                "willAppear", "control", controller="Keypad", settings={"container": "web", "theme": "green"}
            )
            await session.wait("setImage", "control", control("running", "RUNNING", "stop"))

            # a turn chooses the next container; the settings page gets the list
            await session.send("dialRotate", "container", ticks=1)
            await session.wait("setSettings", "container")
            await session.wait("setImage", "container", container("old-secret-name", "stopped", "STOPPED"))
            await session.send("sendToPlugin", "container", request="listContainers")
            await session.wait("sendToPropertyInspector", "container")

            # trouble, and back
            changed = play({**WEB, "health": "unhealthy"}, OLD)
            seen = await session.wait("setImage", "overview", overview("unhealthy", "1 UNHEALTHY", 1, 2, 1))
            assert seen - changed < 5  # SC-002, with the simulator's interval
            play("fail")
            await session.wait("setImage", "overview", overview("error", "READ ERR", 1, 2, 1))
            play("off")
            await session.wait("setImage", "overview", message("off", "OFF", "DOCKER"))
            await session.wait("setImage", "control", picture({"view": "message", "kind": "key",
                               "theme": "green", "state": "off", "big": "OFF", "caption": "DOCKER"}))  # fmt: skip
            back = play(WEB, OLD)
            await session.wait("setImage", "control", control("running", "RUNNING", "stop"), since=back)

            # a short press sends nothing, a held one stops the container once
            await session.send("keyDown", "control")
            await asyncio.sleep(0.4)
            await session.send("keyUp", "control")
            await asyncio.sleep(1.2)
            assert not writes.exists()
            pressed = await session.send("keyDown", "control")
            await session.wait("setImage", "control", control("stopped", "STOPPED", "start"), since=pressed)
            await session.send("keyUp", "control")
            await session.wait("setImage", "overview", overview("idle", "ALL STOPPED", 0, 2))
            assert not [m for _, m in session.messages if m["event"] == "showAlert"]
            await session.connection.close()
            code = await asyncio.to_thread(process.wait, 10)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
    return session, code, writes.read_text(encoding="utf-8")


def test_the_plugin_from_registration_to_the_end(tmp_path):
    session, code, writes = asyncio.run(scenario(tmp_path))
    assert code == 0 and writes == f"stop {invented_id('web')}\n"
    assert session.messages[0][1] == {"event": "registerPlugin", "uuid": "uuid-e2e"}
    images = [(m["context"], m["payload"]["image"]) for _, m in session.messages if m["event"] == "setImage"]
    for context, image in images:
        data = base64.b64decode(image.removeprefix("data:image/png;base64,"))
        assert struct.unpack(">II", data[16:24]) == SIZES[context]
    for context in SIZES:
        own = [image for c, image in images if c == context]
        assert all(a != b for a, b in zip(own, own[1:], strict=False))  # never the same picture twice in a row
    log = (tmp_path / "logs" / "plugin.log").read_text(encoding="utf-8")
    assert "plugin stopped" in log and "stop: done" in log and " ERROR " not in log and "Traceback" not in log
    assert "secret-name" not in log and "web" not in log  # FR-006
