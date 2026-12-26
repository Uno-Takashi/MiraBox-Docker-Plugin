# Contract: Stream Dock <-> Docker plugin

Plugin id `com.unotakashi.docker`; MiraBox Stream Dock 3.10.206 or later. The plugin connects to `ws://127.0.0.1:<port>` and
registers with the event and UUID it was started with. The protocol itself is described in the Stream Dock skill's
`references/protocol.md`.

## Events handled

| Event | Fields used | What the plugin does |
|---|---|---|
| willAppear | context, action, payload.controller, payload.settings | create the control, clear the title, draw, start reading |
| willDisappear, deleteAction | context | drop the control, cancel a hold; reading stops when none is left |
| didReceiveSettings | payload.settings | validate, cancel a hold, redraw, read |
| keyDown (control) | - | start the hold. It arrives when the key goes down, not on release (measured on the device, see `research.md`) |
| keyUp (control) | - | end the hold |
| keyUp (overview, container), dialUp, touchTap (upstream) | - | read again now; nothing on the control action |
| dialRotate (container on a knob) | payload.ticks | choose another container, save, redraw |
| sendToPlugin | payload.request | answer the property inspector |
| systemDidWakeUp (upstream) | - | read again now |

## Commands sent

| Command | When | Payload |
|---|---|---|
| setImage | the picture changed; never the same one twice in a row | target 0, PNG data URL, 144x144 or 176x112 |
| setTitle | once on willAppear | `""` |
| setSettings | a turn changed `container` | the whole settings object |
| showAlert | a read asked for by a press failed; a hold did not end in a change | none |
| sendToPropertyInspector | the messages below | |

## Property inspector

| Direction | Message |
|---|---|
| inspector -> plugin | `{"request": "listContainers"}` |
| plugin -> inspector | `{"containers": [{"id": "<name>", "name": "<name> (running)"}]}`; a dev container shown by its folder: `"<folder> - <name> (running)"` |
| plugin -> inspector, when the read failed | `{"error": "<reason>"}`; the page asks again after 5 s |
| plugin -> inspector, after a turn | `{"settings": {...}}`, the saved settings: the page saves its whole copy |

Rows: Container (`container`; not on the overview), Hold to (`operation`; control only), Look (`theme`).

## Manifest

| Action | UUID | Controllers |
|---|---|---|
| Containers overview | `com.unotakashi.docker.overview` | Keypad, Knob |
| One container | `com.unotakashi.docker.container` | Keypad, Knob |
| Start, stop or restart | `com.unotakashi.docker.control` | Keypad |

No action is offered in multi actions: they would press the control key without a hand on it. `CodePath` `docker-plugin.exe`
(Windows), `docker-plugin` (macOS).
