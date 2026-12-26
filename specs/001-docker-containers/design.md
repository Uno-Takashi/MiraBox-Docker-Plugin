# Design: Docker containers on Stream Dock

Status: **candidates of 2026-12-27, waiting for the user's choice**. All names and figures are invented. The sheets were
rendered with headless Chrome; the plugin draws the device pictures itself, so letter shapes will differ a little. Docker's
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

Themes: **mono** (default), **status** (colour only for problems), **green** (green when well, amber and red for problems).

## Keys

One face per action, every state and theme: [design/keys-compared.png](design/keys-compared.png).
