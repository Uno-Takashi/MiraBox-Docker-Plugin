# Testing on macOS

The Docker plugin has not been tried on macOS yet: the macOS binary is built and smoke-tested by CI only, on simulated
containers and with a fake Stream Dock. These steps check it on a real Mac with MiraBox Stream Dock. They take about 20 minutes.
Nothing is installed outside Stream Dock's plugins folder. Steps 9 to 11 change one container that you make for the test.

## What you need

- A Mac with Apple silicon (the build is arm64 only), macOS 11 or later.
- MiraBox Stream Dock 3.10.206 or later and a Stream Dock device with keys; an N4 Pro (or another device with knobs
  and a control bar) for the knob steps.
- Docker Desktop, running, with at least one container. Its socket is expected at `~/.docker/run/docker.sock`; no setting
  needs to change. Other engines (OrbStack, Colima) are found only if they provide `/var/run/docker.sock`.
- The plugin zip `com.unotakashi.docker.sdPlugin.zip`, from the
  [latest release](https://github.com/Uno-Takashi/MiraBox-Docker-Plugin/releases/latest) (or, for unreleased
  changes, from the `release-files` artifact of a CI run).

## Install

1. Quit MiraBox Stream Dock completely (its menu bar icon, Quit).
2. Unzip into `~/Library/Application Support/HotSpot/StreamDock/plugins/`, so that
   `com.unotakashi.docker.sdPlugin` is a folder there.
3. Clear the download's quarantine flag, or macOS will refuse to start the binary (it is not signed by Apple):
   `xattr -dr com.apple.quarantine ~/Library/Application\ Support/HotSpot/StreamDock/plugins/com.unotakashi.docker.sdPlugin`
4. Start Stream Dock.

## Steps and expected results

Make a throwaway container for the test (it only sleeps):

```bash
docker run -d --name plugin-test alpine sleep 100000
```

| # | Do | Expected |
|---|---|---|
| 1 | Open Stream Dock's action list | a **Docker (unofficial)** category with three actions and their icons; no Terminal window opened when Stream Dock started |
| 2 | Drag Containers overview onto a knob | within 2 seconds the running and total numbers of `docker ps -a` |
| 3 | Drag Containers overview onto a key | the running number, and the number of stopped ones |
| 4 | Drag One container onto a knob and turn it | one container after the other, running ones first, stopping at both ends |
| 5 | Turn to `plugin-test` | RUNNING, CPU near 0 %, memory as in `docker stats plugin-test --no-stream` |
| 6 | Open its settings, set Look to "Green" | Container lists all containers; RUNNING and the bars turn green |
| 7 | Drag Start, stop or restart onto a key, choose `plugin-test` in its settings | the name, a stop sign, RUNNING |
| 8 | Press the key briefly (the first time with `plugin-test`, never with a container in use) | HOLD TO STOP for a moment; the container keeps running (`docker ps`) |
| 9 | Hold the key until the bar is full | STOPPING... (Docker waits 10 seconds for this container), then EXIT 137 and a start sign |
| 10 | Hold it again | STARTING..., then RUNNING |
| 11 | Set "Hold to" to "Restart" and hold the key | RESTARTING..., then RUNNING; `docker ps` shows a fresh "Up" time |
| 12 | Quit Docker Desktop, if nothing else needs it | the controls say OFF within a few seconds |
| 13 | Start Docker Desktop | the numbers come back without a press |
| 14 | Quit Stream Dock completely and start it again | the controls come back with the same containers and settings |

Remove the test container afterwards: `docker rm -f plugin-test`.

## If something goes wrong

- The plugin's log:
  `~/Library/Application Support/HotSpot/StreamDock/plugins/com.unotakashi.docker.sdPlugin/logs/plugin.log`
- Stream Dock's own logs: look under `~/Library/Application Support/HotSpot/StreamDock/` (the exact folder is not
  verified on macOS).
- The actions do not appear, or the controls stay empty: check that step 3 of Install was done, then quit and start
  Stream Dock again.
- OFF although Docker runs: report whether `ls -l ~/.docker/run/docker.sock /var/run/docker.sock` finds a socket.

## What to send back

Open an issue (the "Bug report or platform report" form) with:

- the Mac model, macOS version, Stream Dock version and device, and `docker version`;
- for each step above: OK or not OK, and what you saw (a photo of the device helps; mind the container names on it);
- whether a Terminal window opened at any point;
- the end of `plugin.log` (it holds counts, no names).

## Uninstall

Quit Stream Dock completely, delete the `com.unotakashi.docker.sdPlugin` folder, start Stream Dock.
