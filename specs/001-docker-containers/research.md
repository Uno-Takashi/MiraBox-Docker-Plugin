# Research: Docker containers on Stream Dock

## Feasibility verdict

- **Decision**: Go, approved by the user on 2026-12-27 together with the scope in `spec.md`.
- **Rationale**: the Docker Engine API is official, versioned and reachable by an ordinary Windows process through a named
  pipe, without elevation or a settings change.
- **Alternatives considered**: the `docker` command (a process per reading, output formats to parse, and it reads its own
  configuration file); `wsl.exe` with `curl` (starts a WSL process, needs a distribution with integration); TCP on
  localhost (needs a Docker settings change that exposes the engine without authentication).

## Summary

- Interface: Docker Engine API over `\\.\pipe\docker_engine` (Windows) or a Unix socket (macOS).
- Authentication: none; access to the pipe or socket is the permission.
- Limits: none found; the list grows with labels (see the probes).
- Operating systems: Windows 11 (reads verified), macOS (expected, not tested).
- Stream Dock: N4 Pro, keys 144x144, knob segments 176x112, Stream Dock 3.10.206.
- Spec Kit: 1.5.1 via `specify init --ignore-agent-tools`.

## Sources

| Source | Official or undocumented | What it covers | Checked |
|---|---|---|---|
| [Engine API changelog](https://raw.githubusercontent.com/moby/moby/master/api/docs/CHANGELOG.md) | official | one-shot stats since API 1.41, health filter since 1.25 | 2026-12-27 |
| [Resource Saver](https://docs.docker.com/desktop/use-desktop/resource-saver/) | official | the engine pauses after 5 minutes without running containers | 2026-12-27 |
| [Permission requirements on Mac](https://docs.docker.com/desktop/setup/install/mac-permission-requirements/) | official | the socket `~/.docker/run/docker.sock`; `/var/run/docker.sock` is optional | 2026-12-27 |

## Findings

| Question | Answer | Source | Checked |
|---|---|---|---|
| Elevation | not needed: the probe ran as a normal, non-administrator process | probe | 2026-12-27 |
| Push or poll | polling works; the events request answers, but no life-cycle event was seen | probe | 2026-12-27 |
| Health | in the list as `Health.Status` with API 1.56, absent with 1.40 | probe | 2026-12-27 |
| Reach on macOS | a Unix socket | upstream | 2026-12-27 |
| Exclusive access | none: many clients can use the pipe | probe (the desktop app ran too) | 2026-12-27 |
| Write risks | stop and restart interrupt whatever runs in the container | upstream | 2026-12-27 |
| Private data | the list holds commands, labels and mounts; unfiltered events repeat the labels and the command of every exec | probe | 2026-12-27 |

## Probes on the real engine

All on 2026-12-27: Windows 11, Docker Desktop 4.95.0, engine 29.8.2 (API 1.56, minimum 1.40), 26 containers of which 12 ran.
Windows Python 3.11 over the named pipe, `GET` requests only; only counts, sizes and field names were printed.

| Request | Result |
|---|---|
| `GET /_ping`, `GET /version` | 200 in 2.5 ms and 5.8 ms |
| `GET /containers/json?all=1` | 200, 164 kB, median 66 ms, longest 86 ms of 20 (long labels make most of it) |
| `GET /containers/{id}/stats?stream=false&one-shot=true` | 200, 2 kB in 3.5 ms; 12 containers one after another 32 ms; one sample only, so CPU needs two readings |
| the same without `one-shot` | 1.1 s: the engine waits for a second sample |
| `GET /events`, last 10 minutes, unfiltered | 383 kB, only `exec_*` events of other tools |
| the same, filtered to container life-cycle events | 0 bytes: none happened |
| processor time of `com.docker.backend`, share of one core, three alternating 6 s windows each | idle 2.9-3.7 %, events stream 1.0-3.7 %, list every 2 s 1.3-3.9 %: no difference beyond the noise |
| opening a pipe that does not exist | `FileNotFoundError` at once |

The plugin's own client (Python 3.12 on Windows, `GET` requests only, 2026-12-27): list and use of one container in 141 to 150 ms per reading, 0.22 s of
processor time for 60 readings, no handle left open. The engine answers with `Connection: close`: `http.client` then closes
its side of the connection before the body was read, which a pipe object must survive as a socket does.

## Verified and unverified

- Verified on the real engine: the reads above.
- Reported by the user on the device, 2026-12-27: no problem with the displays, the settings page and the pictures of the later
  additions in `design.md`.
- Verified on the device by the plugin's log and the engine's events, 2026-12-27, on a throwaway container (`sleep`, which ignores
  the stop signal): Stream Dock reports a key going down and up separately (1.38 s, 1.25 s and 1.30 s apart for holds, 0.09 s for a
  short press). The holds sent one stop, one start and one restart; the short press sent nothing. The new state was read within
  0.2 s after the engine had finished. The stop took 9 s, the start 3 s, the restart 7 s. No other container changed.
- Not verified: the cost inside Docker's virtual machine; a live life-cycle event; health (no container on the machine had a
  health check); an engine that is stopped, starting or paused by Resource Saver, and whether polling keeps it from
  pausing (the documentation does not say); an hour with controls visible; macOS.

## Risks and safety rules

- Writes: start, stop and restart of one container only (`contracts/engine.md`, the write gate).
- The inspect endpoint is not used: its answer holds environment variables.
- Dev containers and other work run on the same engine: no test writes to it.

## Plan decisions

| Decision | Rationale | Alternatives considered |
|---|---|---|
| Ask for the list every 2 s while a control is visible | one code path, no missed change after a lost stream; no cost difference was measurable | the events stream: faster, but needs a filter (the unfiltered one carries other tools' commands), reconnecting, and a list anyway |
| The standard library's `http.client` over our own pipe object | no dependency; every request is visible in one file | the `docker` package (needs pywin32, reads Docker's configuration and `DOCKER_HOST`, can do everything) |
| One-shot stats, processor use from our own two samples | 3.5 ms instead of 1.1 s | the engine's two-sample answer; the stats stream |
| Containers are remembered by name | survives re-creation; ids do not | the id; a hash of the name |
| Dev containers with an invented name show their folder's name | the invented name says nothing | always the container's name |
| Read again right before a write, and compare name and state | the picture can be 2 s old | trust the picture |
| No start or stop for a paused container | what the engine does then was not verified | let the engine decide |
| `DOCKER_HOST` and contexts are ignored | local engine only (constitution II) | follow them: could reach a remote production engine |
