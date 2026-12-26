# Contributing

Thanks for helping! Issues and pull requests are welcome.

## Reporting a problem or a platform

Open an issue with the operating system, the MiraBox Stream Dock device and version, the Docker version
(`docker version`), the action (on a key or a knob, which theme), what you expected and what you saw, and the end of
`logs/plugin.log` in the plugin's folder (Windows:
`%APPDATA%\HotSpot\StreamDock\plugins\com.unotakashi.docker.sdPlugin\logs\plugin.log`). The log holds
counts, never the names of containers; leave names out of the issue too. A report that macOS works ([docs/testing-macos.md](docs/testing-macos.md))
is as useful as a bug report.

## Pull requests

1. `uv sync`, then make your change with tests (no Docker needed: the simulator, `DOCKER_PLUGIN_SIMULATOR=1`,
   and the fakes in `tests/`; tests never reach a real engine). Keep the dependency rule of the layers.
2. `uv run pytest -q`, `uv run ruff check .` and `uv run ruff format --check .` must pass.
3. If you changed the drawing, run `scripts/screenshots.py` and commit the new `docs/images`.
4. Add a line to `CHANGELOG.md` under *Unreleased* for user-visible changes.
5. Write code, comments and docs in English.

The plugin changes nothing but the running state of one container, after a held press. Changes that remove, kill, create or
execute anything, or that reach a remote engine, will not be merged. A new request goes into the client and
`specs/001-docker-containers/contracts/engine.md` together (`tests/test_requests.py` compares them).
Larger changes start as a Spec Kit feature (`specs/<NNN-name>/`, see [docs/development.md](docs/development.md)).
