# AGENTS.md

Guidance for AI coding agents working on this repository. Humans: see [README.md](README.md) and
[docs/development.md](docs/development.md). `CLAUDE.md` only points here (`@AGENTS.md`). The project's rules are in
[.specify/memory/constitution.md](.specify/memory/constitution.md) (GitHub Spec Kit); the feature's spec, research,
design, plan, data model, contracts and tasks are in [specs/001-docker-containers/](specs/001-docker-containers/).

## What this is

A MiraBox Stream Dock plugin for the local Docker engine, written in Python 3.12 and packaged with PyInstaller as
`docker-plugin.exe` (Windows) and `docker-plugin` (macOS, arm64). Three actions: **Containers overview** and **One container** on
knobs (a 176x112 control-bar segment of the N4 Pro) and keys (144x144), and **Start, stop or restart** on keys, which acts only
after a held press of one second. Themes mono (default), status and green. Target: Stream Dock 3.10.206 or later on Windows 11
with Docker Desktop; macOS is built and smoke-tested by CI only. Unofficial: not affiliated with Docker, Inc. or MiraBox.

## Commands

```bash
uv sync --frozen
uv run --frozen pytest -q       # branch coverage, fails under 90 %; no Docker or Stream Dock needed
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen python scripts/screenshots.py                   # after changing the renderer or the presenter
uv run --frozen python scripts/exe_smoke.py -- python main.py   # fake Stream Dock, simulated containers
uv run --frozen python scripts/scan_public.py --commits origin/main..HEAD   # before every push
```

Building: `uv run --frozen pyinstaller --noconfirm main.spec` (on Windows or macOS), then `scripts/exe_smoke.py`,
`scripts/licenses.py` and `scripts/package.py plugin` ([docs/development.md](docs/development.md), "Building"). CI
(`ci.yml`) runs `test.yml` (Linux: lint, tests, the `docs/images` check) and `build.yml` (Windows and macOS: tests,
binary, smoke test, licence texts; one zip) on pushes to `main` and pull requests; a `v*` tag runs `release.yml`.
Runbooks: `.claude/skills/maintenance/SKILL.md` and `.claude/skills/release/SKILL.md`.

## Layers

`src/docker_plugin/`, with the dependency rule enforced by `tests/test_architecture.py`:

```
domain  <-  application  <-  adapters  <-  composition root (src/docker_plugin/main.py)
```

- `domain/`: pure Python. `containers` (states, counts, names), `usage`, `gate` (the write gate), `controls` (settings, choice, turn).
- `application/`: `ports` (`Engine`, `EngineOff`, `EngineError`, `Log`), `monitor` (one poller for all controls), `commands` (one change
  at a time per container), `presenter` (view models).
- `adapters/`: `engine/` (`transport`, `client`, `parse`, `simulator`, `unsupported`), `render/` (Pillow; imports neither the domain nor
  the application), `streamdock/` (the runtime derived from the MiraboxSpace SDK, the actions and the hold).
- `com.unotakashi.docker.sdPlugin/`: the manifest, the property inspector, the icons exported from `design/final/`.

## Spec Kit

- New or changed behaviour starts with a new feature folder through `speckit-specify`, then `speckit-plan`,
  `speckit-tasks`, `speckit-analyze`, the work, `speckit-converge`. A defect or a code-only fix gets no new folder: update
  the affected documents of the existing one, then the code.
- A fresh clone has no `.specify/feature.json` (git-ignored). Before any Spec Kit command other than
  `speckit-constitution` and `speckit-specify`, write `{"feature_directory": "specs/001-docker-containers"}` to it.
- The constitution overrides other guidance; change it only through `speckit-constitution`.

## Rules

- **Containers are protected** (constitution I). Only the requests in `specs/001-docker-containers/contracts/engine.md`;
  `tests/test_requests.py` fails when the client differs from it. The only changes are start, stop and restart, built by
  `domain/gate.py`. Never add remove, prune, kill, exec, create, pull or build, and never touch Docker Desktop, the engine or WSL.
- **Tests and CI never reach a real engine.** Use the fakes or the simulator (`DOCKER_PLUGIN_SIMULATOR=1`). A development machine's
  own engine: only reads, only with the user agreeing; a change only on a throwaway container, with the user's consent.
- **Nothing private** (II). No inspect request, no Docker configuration files. Container answers can hold secrets: never print,
  log or commit one. No container name in logs or error messages, no real container, image or project name, person's name,
  e-mail address or developer's path in the repository. Scan before every push (above).
- **Test-first** (III): tests before the code, branch coverage at least 90 %, ruff clean (line length 120). Never replace
  `time.sleep` itself (`tests/conftest.py` fails such a test): patch the module's own name.
- **Honest states** (V). Docker off is not "0 running", unknown is `--`, old values are dimmed.
- **Verified facts only.** Say where a statement was verified, or label it "upstream" or "CI only" (macOS).
- **Pictures.** Change drawing only in `adapters/render/pictures.py` and what is drawn only in the presenter; ASCII text
  only. Regenerate and commit `docs/images` (CI compares it on Linux).
- **MiraBox Stream Dock.** Do not copy into its plugins folder, quit it or restart it unless the user agrees.
- **Versions** agree in `pyproject.toml`, `manifest.json` and `src/docker_plugin/_version.py`. Add a `CHANGELOG.md` entry
  for user-visible changes. Everything in the repository is in English.

## Gotchas

- The engine answers with `Connection: close`, and `http.client` then closes its side before the body was read: `PipeSocket`
  stays open while a file made from it is, as a socket does. A fake pipe server must send that header too.
- Unfiltered `/events` carry the command and labels of every `exec`: another reason not to use them.
- The list answers with all labels and mounts (164 kB for 26 containers): keep only the contract's fields.
- One stats answer has no processor use: it takes two samples, so the monitor reads a new container again after 0.5 s.
- On Linux, WSL included, the plugin has no engine on purpose: a development run must not find the user's Docker.
- A hold sends only what the last picture that showed the state offered (`ControlAction._seen`; the hint hides the state),
  and nothing if any change of the container began since the press (`Commands.begun`). Keep both: checking `busy` at the end of
  the hold alone let a second write through.
- On some Windows machines a loopback TCP connection loses the end of an answer when the sender closes first: fake servers in
  tests wait for the client to close (`fake_engine.py`).
- Quit Stream Dock before replacing the executable; it reads the manifest only at start-up.
- The packaged plugin has no console on Windows: `logs/plugin.log` next to the executable.
