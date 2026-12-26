"""Smoke test of the packaged plugin: the binary against a fake MiraBox Stream Dock and simulated containers.

    uv run python scripts/exe_smoke.py                      # the binary in dist/
    uv run python scripts/exe_smoke.py -- python main.py    # any command (the tests use the source)

Places knobs and keys with DOCKER_PLUGIN_SIMULATOR=1 (invented containers) and a temporary log folder, and checks the
registration, that pictures of the exact sizes arrive, that the settings page gets the containers, that a knob turn is
saved, that the plugin exits with code 0 when the connection closes, and that its log has no error and no container's
name. Exits 1 with the reason on any failure. Never talks to a real Docker engine or a real Stream Dock.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from websockets.asyncio.server import ServerConnection, serve

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = "com.unotakashi.docker"
SIZES = {"Keypad": (144, 144), "Knob": (176, 112)}
PLACED = (
    ("overview", "Knob"),
    ("overview", "Keypad"),
    ("container", "Knob"),
    ("container", "Keypad"),
    ("control", "Keypad"),
)
TIMEOUT = 30.0


class SmokeFailure(Exception):
    pass


def default_binary() -> list[str]:
    name = "docker-plugin.exe" if sys.platform == "win32" else "docker-plugin"
    return [str(ROOT / "dist" / name)]


def png_size(url: str) -> tuple[int, int]:
    prefix = "data:image/png;base64,"
    if not url.startswith(prefix):
        raise SmokeFailure(f"not a PNG data URL: {url[:40]}")
    data = base64.b64decode(url[len(prefix) :])
    return struct.unpack(">II", data[16:24])


async def scenario(command: list[str], logs: Path) -> list[str]:
    """Run the plugin once; returns what was seen (for the report)."""
    messages: asyncio.Queue[dict] = asyncio.Queue()
    connected = asyncio.Event()
    state: dict = {}

    async def handler(ws: ServerConnection) -> None:
        state["ws"] = ws
        state["register"] = json.loads(await ws.recv())
        connected.set()
        async for raw in ws:
            await messages.put(json.loads(raw))

    async def send(event: str, context: str, **payload) -> None:
        message = {"event": event, "action": f"{PLUGIN}.{context.split()[0]}", "context": context, "payload": payload}
        await state["ws"].send(json.dumps(message))

    async def expect(event: str, context: str) -> dict:
        async with asyncio.timeout(TIMEOUT):
            while True:
                m = await messages.get()
                if m.get("event") == event and m.get("context") == context:
                    return m["payload"]

    env = {**os.environ, "PLUGIN_LOG_DIR": str(logs), "DOCKER_PLUGIN_SIMULATOR": "1"}
    seen = []
    async with serve(handler, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        args = ["-port", str(port), "-pluginUUID", "smoke", "-registerEvent", "registerPlugin", "-info", "{}"]
        proc = subprocess.Popen([*command, *args], cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)  # fmt: skip
        try:
            async with asyncio.timeout(TIMEOUT):
                await connected.wait()
            if state["register"] != {"event": "registerPlugin", "uuid": "smoke"}:
                raise SmokeFailure(f"unexpected registration {state['register']}")
            for action, controller in PLACED:
                context = f"{action} {controller}"
                await send("willAppear", context, controller=controller, settings={})
                size = png_size((await expect("setImage", context))["image"])
                if size != SIZES[controller]:
                    raise SmokeFailure(f"{context} sent {size}, expected {SIZES[controller]}")
                seen.append(f"{context} {size[0]}x{size[1]}")
            await send("sendToPlugin", "container Knob", request="listContainers")
            containers = (await expect("sendToPropertyInspector", "container Knob"))["containers"]
            seen.append("containers: " + ", ".join(c["name"] for c in containers))
            await send("dialRotate", "container Knob", ticks=1)
            if (await expect("setSettings", "container Knob"))["container"] != containers[1]["id"]:
                raise SmokeFailure("the turn did not choose the second container")
            seen.append("turn saved")
            await state["ws"].close()
            try:
                code = await asyncio.to_thread(proc.wait, TIMEOUT)
            except subprocess.TimeoutExpired:
                raise SmokeFailure("the plugin did not exit after the connection closed") from None
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
    if code != 0:
        raise SmokeFailure(f"the plugin exited with {code}")
    log = "".join(p.read_text(encoding="utf-8", errors="replace") for p in logs.glob("plugin.log*"))
    if " ERROR " in log or "Traceback" in log:
        raise SmokeFailure(f"errors in the log:\n{log[-3000:]}")
    if any(c["id"] in log for c in containers):
        raise SmokeFailure("a container's name is in the log")
    if "plugin start" not in log or "plugin stopped" not in log:
        raise SmokeFailure(f"the log is incomplete:\n{log[-3000:]}")
    return seen


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", nargs="*", help="the plugin command (default: the built binary in dist/)")
    args = parser.parse_args(argv)
    command = args.command or default_binary()
    if not args.command and not Path(command[0]).is_file():
        print(f"{command[0]} not found: build it first (uv run pyinstaller --noconfirm main.spec)", file=sys.stderr)
        return 1
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for line in asyncio.run(scenario(command, Path(tmp))):
                print(line)
    except (SmokeFailure, TimeoutError) as e:
        print(f"smoke test failed: {e or 'timed out'}", file=sys.stderr)
        return 1
    print("smoke test passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
