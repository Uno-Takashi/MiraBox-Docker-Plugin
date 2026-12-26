# Design: Docker containers on Stream Dock

Status: **every choice made by the user on 2026-12-27** (the recommended set). All names and figures are invented. The sheets were
rendered with headless Chrome; the plugin draws the device pictures itself, so letter shapes differ a little. Docker's
logo is not used or imitated.

## Icons

[design/icons-compared.png](design/icons-compared.png): white on the left, the `flat` colour treatment on the right. Columns:
plugin and category, overview, one container, control.

| Row | Family | Description |
|---|---|---|
| 1 | filled | solid shipping containers with cut-out ribs |
| 2 | isometric | cubes with a solid top |
| 3 | outline | thin lines, sharp corners |
| 4 | rounded | thick lines, round corners |

Chosen: **filled** (row 1), in colour (the `flat` treatment, right half). The sources are in `design/final/`.

## Control bar

Each sheet shows every state in the themes mono, status and green.

| Overview ([sheet](design/overview-compared.png)) | Description |
|---|---|
| A | three equal counts: running, stopped, unhealthy; a bar below |
| B | a container picture on the left, the running count large, the rest as lines below it |
| C | running of all in large figures, a word for the health, a bar below |

| Container ([sheet](design/container-compared.png)) | Description |
|---|---|
| A | name and state above; CPU and memory side by side in large figures |
| B | name and state above; CPU and memory each with a bar |
| C | a container picture on the left, CPU large, memory small; name and state below |

Chosen: overview **C**, container **B**.

Themes, all three offered: **mono** (default), **status** (colour only for problems), **green** (green when well, amber and red for problems).

## Keys

One face per action, every state and theme: [design/keys-compared.png](design/keys-compared.png).

Approved as shown.

## States

| State | Shown as |
|---|---|
| normal / unhealthy / idle (overview) | `ALL OK` (no running container reports being unhealthy) / `1 UNHEALTHY` / `ALL STOPPED` |
| running, healthy, starting, unhealthy, paused, created, removing, dead (container) | the word in capitals; amber for starting and dead, red for unhealthy, in the colour themes |
| stopped, exited | `STOPPED` after exit code 0, `EXIT 137` in amber after another one |
| missing | the chosen name, `NOT FOUND` |
| holding, busy (control) | `HOLD TO STOP` with a growing bar; `STOPPING...` with a dimmed sign |
| off, empty, setup, loading | a grey container picture with `OFF` / `0` / `--` |
| error | the last values dimmed, `READ ERR` |

The processor bar is full at one core (100 %); the memory bar shows the share of the container's limit, or of all of Docker's
memory without one.

## Later additions

- `restarting`: a container that is being restarted, for example one that keeps crashing, is not "all ok": the overview
  says `1 RESTARTING` in amber. Drawn in the approved style, not on the sheets the user approved.
- `other`: a state word the plugin does not know is shown as `UNKNOWN`. Same.
