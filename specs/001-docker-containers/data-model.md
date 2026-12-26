# Data model: Docker containers on Stream Dock

Names here are the names in the code, the property inspector and, for the states drawn there, in `design/states-*.json`.

## Settings

| Key | Type | Allowed | Default | Used by |
|---|---|---|---|---|
| container | string | a Docker container name (`[a-zA-Z0-9][a-zA-Z0-9_.-]*`, at most 255) or empty | empty: the first running container, or the first one when none runs (One container), not set up (control) | container, control |
| operation | string | `toggle` / `restart` | `toggle` | control |
| theme | string | `mono` / `status` / `green` | `mono` | all |

Invalid values fall back to the default. Unknown keys are kept when a turn saves.

## Container

| Field | Type | Notes |
|---|---|---|
| id | string | 64 hexadecimal digits; writes need the full id |
| name | string | Docker's name, without the leading slash; the id's first 12 digits when there is none |
| label | string | the name to show: a dev container with an invented name (`word_word`) shows the last part of its project folder, if that is ASCII and no other container is shown by that name |
| state | string | Docker's word: created, running, paused, restarting, removing, exited, dead |
| health | starting / healthy / unhealthy / None | None without a health check |
| exit_code | int / None | from the status text |

Order: up (running, paused, restarting) first, then by label. Counts: running = up; stopped = the rest; unhealthy = state
`running` with that health.

## Sample and Usage

`Sample` holds the engine's counters: `cpu` and `system` (nanoseconds), `processors`, `memory` (bytes, without the inactive file
cache), `limit`. `Usage.cpu` = used / passed x processors x 100, so 100 % is one core; None with one sample, or when the counters
went back (a restart).

## Snapshot (application)

| Field | Type | Notes |
|---|---|---|
| status | `ok` / `off` / `failed` | off: no engine; failed: `containers` are those of the last good read |
| containers | tuple of Container | in the order above |
| usage | id -> Usage | only for containers that a control shows |

## Write (the gate)

| Setting | running, restarting | exited, created | paused, removing, dead, unknown |
|---|---|---|---|
| toggle | stop | start | nothing |
| restart | restart | restart (starts it) | nothing |

## The hold

`keyDown` takes the write and the container from the current reading, if that is a good one, if the last
picture that showed a state showed this one (the hint hides it), and if
no change of the container is under way; otherwise the hold ends in an alert. It shows the hint with an empty bar. Five steps of
0.2 s fill the bar; at the fifth the write is handed to the commands. `keyUp` before that cancels it, and the hint stays 1.5 s, or until the container's
state changes. A
control that disappears or gets new settings cancels it. The command reads the list again and sends the write only if the id
still has the same name and state. While it runs, the container is busy: no other write for it starts, from any key, nor from a
hold during which a change was begun. It ends
with a reading taken after the write.

## View models

Plain dictionaries with `view` (`message`, `overview`, `container`, `control`), `kind` (`knob`, `key`), `theme`, `state`, `caption` and:

| View | Fields |
|---|---|
| message (loading, off, error, empty, setup) | big |
| overview (normal, unhealthy, restarting, idle, error) | running, stopped, total, unhealthy |
| container (the shown states, missing, error) | label, cpu, cpu_bar, memory, memory_bar (bars in percent) |
| control (the same, holding, busy) | label, glyph (`start`, `stop`, `restart`), ready, hold (percent or None) |

## Turn

One container per tick in the order above, stopping at the ends; drawn at once and saved in `container`. A turn from a container
that is gone goes to the first one.
