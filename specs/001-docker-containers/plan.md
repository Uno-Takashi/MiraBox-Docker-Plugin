# Implementation Plan: Docker containers on Stream Dock

**Branch**: `feat/initial` (feature folder `specs/001-docker-containers`) | **Date**: 2026-12-27 | **Spec**: [spec.md](./spec.md)

**Note**: written by following the `speckit-plan` command, with the Stream Dock skill's additions.

## Summary

A MiraBox Stream Dock plugin for a local Docker engine: an overview of all containers and one container's state and use, on
knobs and keys, and a key that starts, stops or restarts one container when it is held for a second. The feasibility verdict
is **go** ([research.md](./research.md)). It talks to the Docker Engine API over the local named pipe (Windows) or socket
(macOS). The pictures follow [design.md](./design.md).

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: websocket-client (Stream Dock connection), Pillow (pictures); the standard library for the engine
(`http.client`, `_winapi`, `socket`); PyInstaller for the binaries. Development: pytest, pytest-cov, ruff, websockets (the fake
Stream Dock). uv with `uv.lock`.

**Storage**: action settings in Stream Dock. No files except the log.

**Testing**: pytest with branch coverage (fails under 90 %); a local HTTP server that answers like the engine; pipes and
sockets of our own; an in-memory engine; a simulator; a fake Stream Dock.

**Target Platform**: MiraBox Stream Dock 3.10.206 or later on Windows 11 with Docker Desktop (device: N4 Pro); macOS 11 or
later built and smoke-tested by CI only.

**Project Type**: desktop plugin (a PyInstaller one-file executable started by Stream Dock).

**Performance Goals**: counts within 2 s (SC-001); a change shown within 5 s (SC-002).

**Constraints**: the requests of [contracts/engine.md](./contracts/engine.md) only; asked only while a control is visible;
pictures 144x144 and 176x112; ASCII text only.

**Scale/Scope**: 3 actions; 1 to 10 placed controls; tens of containers.

## Constitution Check

*GATE: checked after the design (2026-12-27): passes.*

| Principle | How the plan meets it |
|---|---|
| I. Containers are protected | `domain/gate.py` `Write` can only be built for start, stop and restart of a full id; `tests/test_requests.py` compares every request the client sends with the contract. The hold is decided from the picture shown, and the state is read again before sending. Tests use fakes; `tests/conftest.py` puts the real endpoints out of reach; on Linux the plugin never looks for an engine. |
| II. Nothing private | no inspect request; `parse.py` keeps the contract's fields only; errors carry a status code, not the engine's text; logs hold counts; the pipe is opened anonymously. `scripts/scan_public.py` runs before every push. |
| III. Test-first | coverage gate 90 % (branch), suite without Docker or network. |
| IV. Clean Architecture | `src/docker_plugin/{domain,application,adapters}` and `main.py`; `tests/test_architecture.py`; reads run on the monitor's thread, writes on their own. |
| V. Honest states | off, empty, missing, failed and unknown have their own pictures; macOS is marked "CI only". |

## Project Structure

### Documentation (this feature)

```text
specs/001-docker-containers/
├── spec.md, research.md, design.md, design/, plan.md, data-model.md, quickstart.md, tasks.md
├── contracts/engine.md        # every request to the engine and every field read
├── contracts/streamdock.md    # events, commands, manifest
└── checklists/requirements.md
```

### Source Code (repository root)

```text
main.py, main.spec                 entry point and PyInstaller build
src/docker_plugin/
├── _version.py, main.py           version; composition root
├── domain/        containers.py (states, counts, names), usage.py, gate.py (the write gate), controls.py (settings, choice, turn)
├── application/   ports.py, monitor.py (one poller for all controls), commands.py (one change at a time), presenter.py
└── adapters/
    ├── engine/     transport.py (pipe, socket), client.py (requests), parse.py (answers), simulator.py, unsupported.py
    ├── render/     pictures.py (Pillow, themes)
    └── streamdock/ runtime.py, actions.py
com.unotakashi.docker.sdPlugin/    manifest.json, propertyInspector/, static/img/
design/, scripts/, packaging/, tests/, docs/, .github/, .devcontainer/, .claude/skills/
```

**Structure Decision**: the layout the author's other Stream Dock plugins use.

## Integration details

| Trigger | Requests |
|---|---|
| every 2 s while a control is visible | the list; for each container a visible "One container" control shows, if it runs, its stats |
| 0.5 s after a container's first stats | the same once more: processor use needs two samples |
| a press on the overview or a container, a turn, new settings, waking up | the same, at once |
| a hold of 1 s on a control key | the list, then one write, then the list |

A failed read keeps the last reading and shows `error`; a missing engine shows `off`; both are tried again at the next pass.

## Design

[design.md](./design.md); theme names in code and in the property inspector: `mono`, `status`, `green`.

## Complexity Tracking

No constitution violations.
