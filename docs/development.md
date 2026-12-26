# Development

## Set-up

```bash
uv sync --frozen               # Python 3.12 (.python-version) and the locked dependencies (uv.lock)
uv run --frozen pytest -q      # every test, branch coverage (fails under 90 %); no Docker, network or Stream Dock
uv run --frozen ruff check . && uv run --frozen ruff format --check .
```

`uv run --frozen pytest -q --no-cov tests/domain` runs a part of the suite without the coverage gate. Dependencies:
websocket-client and Pillow; for development pytest, pytest-cov, ruff, websockets (the fake Stream Dock) and
PyInstaller. `uv.lock` resolves nothing published less than a day before (`exclude-newer = "1 day"`).

The comparison of `docs/images` with what the code draws runs on Linux only (Pillow draws text slightly differently on
Windows and macOS).

### Dev Container

`.devcontainer/` (Ubuntu with uv, gh and Claude Code) runs `uv sync --frozen` after it is created and sets
`DOCKER_PLUGIN_SIMULATOR=1`, so a plugin started there shows invented containers. Your
`~/.claude` and `~/.config/gh` are bind-mounted.

### Maintenance and releases

`.claude/skills/maintenance/SKILL.md` (`/maintenance`) and `.claude/skills/release/SKILL.md` (`/release`).

## Commands

```bash
uv run --frozen python scripts/screenshots.py            # write docs/images (the README's pictures)
uv run --frozen python scripts/screenshots.py --check    # exit 1 when docs/images is not what the code draws now
uv run --frozen python scripts/exe_smoke.py              # the built binary in dist/ against a fake Stream Dock
uv run --frozen python scripts/exe_smoke.py -- python main.py   # the same smoke test on the source
uv run --frozen python scripts/licenses.py --platform windows-x86_64 --build build/main \
    --out dist/THIRD_PARTY_LICENSES-windows-x86_64.txt
uv run --frozen python scripts/package.py plugin --win dist/docker-plugin.exe \
    --licenses dist/THIRD_PARTY_LICENSES-windows-x86_64.txt
uv run --frozen python scripts/scan_public.py --commits origin/main..HEAD   # before every push
```

- `scripts/screenshots.py` draws the simulator's invented containers with the plugin's presenter and renderer, and writes
  `knob-*.png` and `key-*.png`.
- `scripts/exe_smoke.py` places every action on the simulator with a temporary log folder, and checks the registration,
  pictures of the exact sizes, the settings page's list, a saved knob turn, exit code 0 when the connection closes and a log
  without errors or names. It never talks to a real Docker engine or a real Stream Dock.
- `scripts/licenses.py` writes the full licence texts of everything a PyInstaller build bundles, traced from
  PyInstaller's tables of contents in the build folder. Run it after PyInstaller, on the system the binary is for
  (`--platform windows-x86_64` or `macos-arm64`). When anything bundled has no licence text it names it, writes
  nothing and exits 1.
- `scripts/package.py plugin` writes `dist/com.unotakashi.docker.sdPlugin.zip`: the plugin folder with the
  binaries given (`--win`, `--mac`), `LICENSE`, `THIRD_PARTY_NOTICES.md` and `THIRD_PARTY_LICENSES.txt` (joined from
  the `--licenses` files). Logs, `*.env` files and binaries left in the plugin folder are never packed.
  `--require-all` (releases) fails unless both binaries and both licence files are given; `--check-tag vX.Y.Z` fails
  unless the tag matches the version.
- `scripts/scan_public.py` scans the files git tracks (so `git add` new files first) for home-folder paths, Windows
  user folders, WSL paths, Bluetooth addresses and e-mail addresses other than no-reply ones, reads UTF-16 files too and reports files that
  are not text for a check by hand. `--commits origin/main..HEAD` also checks what the commits about to be pushed would
  publish: their authors and committers, messages and added lines. Commits here use GitHub's no-reply address
  (`git config user.email` in the clone); `--allow-git-identity` is not used. Extra words to look for, such as a name, can be
  given without committing them: `--words-file <file>` (one per line) or `SCAN_PUBLIC_WORDS` (comma-separated). Exit
  code 1 on any finding. Lists of installed software and real container names are not recognised: look at new files before a push.

## Layout

```
main.py, main.spec                         entry point and PyInstaller build
src/docker_plugin/                         the plugin, in the layers below
com.unotakashi.docker.sdPlugin/            manifest, property inspector, images (what Stream Dock loads)
.specify/, specs/                          GitHub Spec Kit: constitution; the feature's spec, research, design, plan
design/                                    icon and mockup sources; design/final holds the plugin's icons
docs/                                      this file, testing-macos.md, images/ (the README's pictures)
scripts/                                   screenshots, smoke test, licence texts, packaging, public scan
packaging/licenses/                        licence texts the build environment does not ship
tests/                                     by layer, end to end and repository-wide checks
.github/, .devcontainer/, .claude/skills/  CI, the Dev Container, the maintenance and release runbooks
```

## Layers and the dependency rule

```
domain  <-  application  <-  adapters  <-  composition root (src/docker_plugin/main.py)
```

- `domain/`: pure Python (no I/O, threads, clocks, Pillow or WebSocket). `containers.py` (states, counts, order, the name to
  show), `usage.py` (processor use from two samples), `gate.py` (the write gate: `Write` and `write_for`), `controls.py`
  (settings, choosing a container, knob turns).
- `application/`: imports only the domain and the standard library. `ports.py` (`Engine`, `EngineOff`, `EngineError`, `Log`),
  `monitor.py` (one poller for all controls, on its own thread, only while a control is visible), `commands.py` (one change at a
  time per container, on a thread of its own, after a fresh look at its state), `presenter.py` (plain view models).
- `adapters/`: `engine/transport.py` (the named pipe, the Unix socket), `engine/client.py` (the requests), `engine/parse.py` (the
  answers), `engine/simulator.py`, `engine/unsupported.py`, `render/pictures.py` (Pillow pictures from plain view models; ASCII
  text in Pillow's built-in font), `streamdock/runtime.py` (WebSocket connection and event dispatch, derived from the
  MiraboxSpace SDK), `streamdock/actions.py` (the three actions and the hold).
- `src/docker_plugin/main.py` chooses the engine for the system, or the simulator, and wires everything. The root `main.py` only
  puts `src` on the path.

`tests/test_architecture.py` enforces the rule: inner layers never import outer ones, the renderer imports neither the domain
nor the application, the engine adapters import neither the Stream Dock nor the render adapter, sockets and pipes are used only
by `transport.py`, `http` only by `client.py`, `ctypes` and `subprocess` nowhere.

## Tests

| Folder or file | What it tests, and with what |
|---|---|
| `tests/domain/` | states, counts, names, processor use, the write gate, settings, choosing and turning |
| `tests/application/` | the monitor, the commands and the presenter, with `fakes.py` (`FakeEngine`, `FakeLog`) |
| `tests/adapters/engine/` | the client against `fake_engine.py` (a local HTTP server that answers like the engine), parsing, a pipe of our own (Windows), a socket of our own (elsewhere), the simulator |
| `tests/adapters/render/` | every picture at its exact size in every state and theme; colours, bars, long names; ASCII only |
| `tests/adapters/streamdock/` | the runtime with a fake socket; the actions with the real monitor and commands, a fake engine and timers run by hand |
| `tests/e2e/test_e2e.py` | `main.py` in its own process between a fake Stream Dock (a websockets server in the test) and the simulator, with a short and a held press |
| `tests/e2e/scenario.json` | the scenario for the Stream Dock skill's `fake-streamdock.mjs` (below) |
| `tests/test_requests.py` | the requests sent are exactly those of `contracts/engine.md` |
| `tests/test_*.py` | repository-wide: the dependency rule, versions, the public scan, the plugin folder, packaging and `main.spec`, `scripts/licenses.py`, the smoke test on the source, `docs/images`, the workflows, the composition root |

`tests/conftest.py` fails any test that replaces `time.sleep` itself (it would make every background thread spin):
patch the module's own name instead (`main.sleep`). It also puts the real engine's pipe and sockets out of reach.

## Running without Docker or Stream Dock

Environment switches (read by `src/docker_plugin/main.py`):

| Variable | Effect |
|---|---|
| `DOCKER_PLUGIN_SIMULATOR=1` | invented containers from `adapters/engine/simulator.py`; starting and stopping them works in memory |
| `DOCKER_PLUGIN_SIMULATOR=<file>` | the containers in a JSON file, read again every 0.2 s: a list (see the module), `"off"` or `"fail"`; changes are also written to `<file>.writes` |
| `PLUGIN_LOG_DIR=<folder>` | where `plugin.log` goes (default: `logs/` next to the executable; from the source, `logs/` in the repository root) |

The plugin with the simulator against the Stream Dock skill's fake Stream Dock (`<skill>` is the skill's
`building-streamdock-integrations` folder; Node.js 24 or later):

```bash
DOCKER_PLUGIN_SIMULATOR=1 node <skill>/scripts/fake-streamdock.mjs \
    --plugin-dir com.unotakashi.docker.sdPlugin --scenario tests/e2e/scenario.json \
    -- uv run --frozen python main.py
node <skill>/scripts/check-plugin.mjs com.unotakashi.docker.sdPlugin   # checks the plugin folder
```

More runnable scenarios: [specs/001-docker-containers/quickstart.md](../specs/001-docker-containers/quickstart.md).

## A real engine

Tests, CI and development runs never reach a real engine. A run from the source on Windows or macOS without
`DOCKER_PLUGIN_SIMULATOR` talks to the local one: reading is harmless, but **a held control key changes a real container**. On
Linux, WSL included, the plugin never looks for an engine. A live test of a change needs its owner's consent and a throwaway
container made for it (constitution, principle I). A new request goes into the client and
`specs/001-docker-containers/contracts/engine.md` in the same change.

## Building

PyInstaller does not cross-compile: build the Windows binary on Windows and the macOS binary on macOS, or let CI do
both.

```bash
uv run --frozen pyinstaller --noconfirm main.spec     # dist/docker-plugin(.exe)
uv run --frozen python scripts/exe_smoke.py           # the binary against a fake Stream Dock, simulated containers
uv run --frozen python scripts/licenses.py --platform windows-x86_64 --build build/main \
    --out dist/THIRD_PARTY_LICENSES-windows-x86_64.txt
uv run --frozen python scripts/package.py plugin --win dist/docker-plugin.exe \
    --licenses dist/THIRD_PARTY_LICENSES-windows-x86_64.txt
```

On macOS use `--platform macos-arm64` and `--mac dist/docker-plugin`. The Windows binary has no console window (its
log is the only output); the macOS binary is a console build, which Stream Dock is expected to start without opening
a Terminal window (not observed on a Mac).

CI (`.github/workflows/ci.yml`, on pushes to `main` and pull requests) runs `test.yml` (on Linux: ruff, the tests
with coverage, the check that `docs/images` is up to date) and `build.yml` (on Windows and on macOS (arm64): the
tests, PyInstaller, the smoke test, the licence texts; then, on Linux, one zip with both binaries and
`SHA256SUMS.txt`, kept as the `release-files` artifact). macOS is built and smoke-tested there only.

### Installing for a local try

1. Quit MiraBox Stream Dock completely (right-click its tray icon, Quit).
2. Unzip `dist/com.unotakashi.docker.sdPlugin.zip` into `%APPDATA%\HotSpot\StreamDock\plugins\`, replacing
   the `com.unotakashi.docker.sdPlugin` folder if there is one.
3. Start Stream Dock: it reads the manifest only at start-up. Logs: `logs/plugin.log` next to the executable.

Coding agents do this only when the user asks (constitution, Development Workflow).

## Images

- README pictures: `scripts/screenshots.py` writes `docs/images`; commit them after changing the renderer or the
  presenter. CI's test job regenerates them on Linux and fails on any difference.
- Plugin icons (`com.unotakashi.docker.sdPlugin/static/img`): exported from `design/final/*.svg` with the
  Stream Dock skill's `svg-tools.mjs export --plugin-dir com.unotakashi.docker.sdPlugin design/final`. CI
  cannot reproduce this step and does not compare them.
- Design rounds and the user's choices:
  [specs/001-docker-containers/design.md](../specs/001-docker-containers/design.md).

## Releasing

1. Bump the version in `pyproject.toml`, `com.unotakashi.docker.sdPlugin/manifest.json` and
   `src/docker_plugin/_version.py` (`tests/test_versions.py` checks they agree), run `uv lock`, and move the
   CHANGELOG entries into a dated `## [X.Y.Z] - YYYY-MM-DD` section (the release notes are taken from it).
2. Merge with green CI, then `git tag vX.Y.Z && git push origin vX.Y.Z`.
3. `release.yml` runs the tests again, builds Windows and macOS, checks the tag against the version, and publishes
   the zip, `SHA256SUMS.txt` and build provenance. Check: `sha256sum -c SHA256SUMS.txt`,
   `gh attestation verify com.unotakashi.docker.sdPlugin.zip --repo Uno-Takashi/MiraBox-Docker-Plugin`.

The release runbook (`.claude/skills/release/SKILL.md`) does all of it and asks before anything public happens.

## Specs (GitHub Spec Kit 1.5.1)

The rules every change is checked against: `.specify/memory/constitution.md`. The feature folder
`specs/001-docker-containers/` holds `spec.md`, `research.md` (feasibility, sources, probes, decisions), `design.md` and
`design/`, `plan.md`, `data-model.md`, `contracts/` (`engine.md`: every request; `streamdock.md`: events, commands,
the manifest), `quickstart.md` (how to run and try it), `checklists/` and `tasks.md`. In Claude Code the commands are
the `/speckit-<command>` skills in `.claude/skills/`.

New or changed behaviour starts with `speckit-specify` (a new feature folder), then `speckit-plan`,
`speckit-tasks`, `speckit-analyze`, the work and `speckit-converge`. For a defect or a code-only fix, point
`.specify/feature.json` at the existing folder, update its documents (contract, research, tasks), run
`speckit-analyze`, then change the code, run the tests and `speckit-converge`, and update README.md and
CHANGELOG.md.

A fresh clone has no `.specify/feature.json` (Spec Kit git-ignores it). Before any Spec Kit command other than
`speckit-constitution` and `speckit-specify`, write it for the feature you work on, and never re-run
`speckit-specify` for that (it would create a second folder):

    echo '{"feature_directory": "specs/001-docker-containers"}' > .specify/feature.json
    bash .specify/scripts/bash/check-prerequisites.sh --json --paths-only   # FEATURE_DIR must name the folder
