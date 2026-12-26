# Quickstart: Docker containers on Stream Dock

Prerequisites: uv, Python 3.12, Node.js 24+ for the skill's checks (`<skill folder>`). Scenarios 1 to 4 need no Docker, network
or Stream Dock.

## 1. Tests

    uv run --frozen pytest -q
    uv run --frozen ruff check . && uv run --frozen ruff format --check .

Expected: all pass, branch coverage at least 90 %.

## 2. The plugin folder

    node <skill folder>/scripts/check-plugin.mjs com.unotakashi.docker.sdPlugin

Expected: no errors.

## 3. Against a fake Stream Dock and the simulator

    DOCKER_PLUGIN_SIMULATOR=1 node <skill folder>/scripts/fake-streamdock.mjs --plugin-dir com.unotakashi.docker.sdPlugin --scenario tests/e2e/scenario.json -- uv run --frozen python main.py

Expected: the plugin registers; every picture is 144x144 (keys) or 176x112 (knobs).

## 4. The binary's smoke test

    uv run --frozen python scripts/exe_smoke.py -- uv run --frozen python main.py

Expected: registers, draws, saves a turn, exits when the connection closes, logs no error and no name.

## 5. On the device (with the user)

1. Quit Stream Dock (tray icon), copy the plugin folder with the binary into `%APPDATA%\HotSpot\StreamDock\plugins\`, start
   Stream Dock.
2. Overview on a knob: the counts appear within 2 s (SC-001) and equal `docker ps -a` (SC-003).
3. One container on a knob: turn through the containers; state, CPU and memory agree with `docker stats` (SC-003).
4. Control on a key **without a container set**: a short press does nothing, a hold of a second flashes an alert. This shows, without
   any risk, that Stream Dock reports the key going down and up separately. Do not set a container that is in use before this passed.
5. Only with the user's consent, on a throwaway container made for it: hold to stop, hold to start, hold with Restart; each
   shows within 5 s after Docker finished, which takes up to 10 s for a stop (SC-002).
6. Whenever Docker Desktop is closed anyway: the controls say OFF, and come back by themselves afterwards.

Record what was seen in `research.md`. macOS: `docs/testing-macos.md`.
