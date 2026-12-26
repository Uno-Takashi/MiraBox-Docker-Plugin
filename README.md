# Docker for MiraBox Stream Dock

An unofficial plugin for MiraBox Stream Dock, not affiliated with or endorsed by Docker, Inc. or MiraBox. It shows the
containers of the Docker engine on this computer on the N4 Pro's control bar and on keys: how many run, one container's
state, processor and memory use, and a key that starts, stops or restarts one container when you hold it.

![The overview on a knob in the themes White, Colour for problems and Green](docs/images/knob-overview.png)

The containers in these pictures are invented (`scripts/screenshots.py` draws them with the plugin's own renderer).

## The actions

### Containers overview (knob or key)

How many containers run, and how many there are (knob) or are stopped (key). Paused and restarting ones count as running.

| Shows | Means |
|---|---|
| ALL OK | no running container reports being unhealthy; one without a health check reports nothing |
| 1 UNHEALTHY | a container's own health check fails |
| 1 RESTARTING | Docker is restarting a container, for example one that keeps crashing |
| ALL STOPPED, NO CONTAINERS | none runs; there is none |
| OFF, DOCKER | the Docker engine is not running |
| grey, READ ERR | the last read failed; the last numbers stay and the plugin keeps trying |

### One container (knob or key)

![One container on a knob: running, healthy and unhealthy, in the three themes](docs/images/knob-container.png)

Its name, state, CPU and memory. Turn the knob to step through the containers, running ones first; the choice is saved. CPU is
counted as `docker stats` counts it: 100 % is one processor core, and the bar is full there. The memory bar is the share of the
container's limit, or of all of Docker's memory when it has none. A stopped container shows STOPPED, or its exit code (EXIT 137)
when that is not 0. NOT FOUND: the chosen container no longer exists; when one with its name is created again, the control follows
it. Dev containers with an invented name show the name of their project folder, unless another
container is shown by that name.

![Exited, stopped, not found, no containers, Docker off and read error](docs/images/knob-states.png)

A press on either action reads again at once. The plugin asks every 2 seconds while a control is visible, and stops
asking when none is.

### Start, stop or restart (key only)

![The key: running, being held, stopping, exited, set to restart, not set up](docs/images/key-control.png)

Choose the container in the key's settings. **Hold the key for a second**: the bar fills, then the container is stopped if it
runs, or started if it is stopped; or restarted, if you set the key to that. **A short press changes nothing** and shows what
holding would do. Stopping interrupts whatever runs in the container.

The plugin reads the container's state again before it sends anything: if it changed since the picture was drawn, nothing is
sent and the key flashes an alert. A paused container is left alone.

### Settings

| Setting | Values | Default |
|---|---|---|
| Container (not on the overview) | one of the containers | the first running one, or the first one when none runs; the control key does nothing until you choose |
| Hold to (control key) | Start or stop, whichever applies; Restart | Start or stop |
| Look | White, Colour for problems only (amber, red), Green (green, then amber and red) | White |

## Requirements

- MiraBox Stream Dock 3.10.206 or later on Windows 11 (Windows 10 is not tested), or on macOS 11 or later with Apple silicon (the
  macOS build is not tested on a Mac: see [What was tested](#what-was-tested)).
- A Stream Dock device; the control bar needs a device with knobs, such as the N4 Pro.
- Docker Desktop with Linux containers. No setting of Docker needs to change. An engine that runs only inside WSL, without
  Docker Desktop, and remote engines (`DOCKER_HOST`, contexts, TCP, SSH) are not reached.

## Install

1. Download `com.unotakashi.docker.sdPlugin.zip` and `SHA256SUMS.txt` from the
   [latest release](https://github.com/Uno-Takashi/MiraBox-Docker-Plugin/releases/latest) and check the zip against
   `SHA256SUMS.txt`. To try unreleased changes, take the zip from the `release-files` artifact of a CI run, or build it
   yourself ([docs/development.md](docs/development.md), "Building").
2. **Quit MiraBox Stream Dock completely** (right-click its tray icon, Quit): it keeps running in the background otherwise.
3. Unzip into the plugins folder, so that `com.unotakashi.docker.sdPlugin` is a folder there:
   - Windows: `%APPDATA%\HotSpot\StreamDock\plugins\`
   - macOS: `~/Library/Application Support/HotSpot/StreamDock/plugins/`. The binary is not signed by Apple; clear the
     download's quarantine flag once:
     `xattr -dr com.apple.quarantine ~/Library/Application\ Support/HotSpot/StreamDock/plugins/com.unotakashi.docker.sdPlugin`
4. Start Stream Dock and drag an action from the **Docker (unofficial)** category onto a knob or a key.

**Update**: quit Stream Dock completely, replace the `com.unotakashi.docker.sdPlugin` folder, start Stream Dock.
**Uninstall**: quit Stream Dock completely, delete that folder, start Stream Dock.

## Privacy and safety

- **What it can change**: start, stop and restart one container, after a held press. Nothing else: it cannot remove, kill, create
  or change containers, images, volumes or networks, run commands in them, or start or stop Docker. Every request is listed in
  [contracts/engine.md](specs/001-docker-containers/contracts/engine.md), and a test compares the code with that list.
- **What it reads**: the list of containers and the use of the ones shown. It never asks for environment variables, and drops
  commands, labels and mounts that come with the list (it uses one label, the folder of a dev container).
- **No network.** It talks to Stream Dock and to Docker's local pipe or socket. It reads no Docker configuration or credentials. No
  telemetry.
- **Names stay local.** The log holds counts and when a control key went down and up, never names. The name of a chosen container is kept in Stream Dock's settings.

## Troubleshooting

The log is `logs/plugin.log` next to the executable, in the plugin folder.

| Problem | Fix |
|---|---|
| The actions do not appear | Check that `com.unotakashi.docker.sdPlugin` is a folder directly in the plugins folder, then quit Stream Dock completely and start it again: it reads new plugins only at start-up. |
| OFF although Docker runs | Check that `docker ps` works in PowerShell (Windows) or a terminal (macOS), not only inside WSL. |
| READ ERR | Docker Desktop may still be starting. If it stays, look at the end of the log. |
| The held key flashes an alert | Usually nothing was changed: no container is chosen, it is gone or paused, its state had just changed, Docker is off or could not be read, or another start or stop of it was under way during the hold. If Docker refused or did not answer in time, look at the state the key shows next. |
| Holding the key does nothing | Hold it until the bar is full, a full second. The log says `control key: down` and `up`: when both have the same time, Stream Dock did not report the hold; please open an issue. |
| macOS: the plugin does not start | Clear the quarantine flag (Install, step 3). |

To report a problem, open an issue with the end of `plugin.log` ([CONTRIBUTING.md](CONTRIBUTING.md)).

## What was tested

- **Reading on Windows 11** with Docker Desktop 4.95.0 (engine 29.8.2, API 1.56), 26 containers: the list, states, and one
  container's use (2026-12-27, [research.md](specs/001-docker-containers/research.md)).
- **On the device**: Stream Dock on Windows 11 with an N4 Pro (2026-12-27): the user reported no problem with the displays and the
  settings page. On a throwaway container a held key stopped, started and restarted it, once each, and a short press sent nothing.
- **With fakes only**: health checks (no container on the test machine had one); an engine that
  is off or does not answer.
- **macOS**: built and smoke-tested by CI on simulated containers, not run on a Mac. Steps to try it:
  [docs/testing-macos.md](docs/testing-macos.md).
- **Not known**: whether asking every 2 seconds keeps Docker Desktop's Resource Saver from pausing an engine without running
  containers. Controls that are not visible ask nothing.

## Development

[docs/development.md](docs/development.md) (set-up, tests, the simulator, building, releasing) and [AGENTS.md](AGENTS.md) (for
coding agents). How it was specified, researched and designed (GitHub Spec Kit):
[specs/001-docker-containers/](specs/001-docker-containers/) and the [constitution](.specify/memory/constitution.md).

## License

[MIT](LICENSE). Parts of the plugin runtime are derived from the MiraboxSpace StreamDock-Plugin-SDK (MIT); that notice and the
list of the software bundled in the binaries are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Not affiliated with or endorsed by Docker, Inc. or MiraBox. "Docker" is a trademark of Docker, Inc.; "MiraBox" and "Stream Dock"
are names of MiraBox. They are used only to say what the plugin works with.
