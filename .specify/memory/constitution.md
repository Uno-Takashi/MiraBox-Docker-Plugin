<!--
Sync Impact Report
Version change: template -> 1.0.0 -> 1.0.1 (PATCH: principle IV names what application code may use)
Added principles in 1.0.0: I Containers are protected; II Nothing private leaves the engine; III Test-first against fakes;
IV Clean Architecture; V Verified facts, honest states
Added sections: Product Constraints; Development Workflow
Removed sections: none
Follow-ups: none
-->
# Docker Plugin Constitution

## Core Principles

### I. Containers are protected (NON-NEGOTIABLE)

- The plugin sends only the requests listed in `specs/*/contracts/engine.md`. The only requests that change anything are
  start, stop and restart of one container, and they pass one write gate in the domain layer.
- It MUST NOT remove, prune, kill, create, pull, build, exec or attach, MUST NOT read logs or files of a container, and
  MUST NOT start, stop or configure Docker Desktop, the engine or WSL. A new kind of write amends this principle first.
- A write happens only after a deliberate gesture (a held key) on a control set up for one named container, and only while
  the container is in the state the picture showed.
- Tests and CI MUST NOT reach a real engine: they use fakes, a local fake engine and a simulator. During development a
  real engine is only read. A live test of a write needs the user's consent and a throwaway container made for it.

Rationale: a container may hold someone's running work; a control on a desk must never interrupt it by accident.

### II. Nothing private leaves the engine

- Container answers can hold secrets (environment variables, commands, labels, mounts). The plugin MUST NOT call the
  inspect endpoint, keeps only the fields named in the contract, and drops the rest while parsing.
- Container, image and project names MUST NOT be logged. They are drawn on the user's own controls, and one name is kept
  in the settings of the control that follows it.
- The plugin MUST NOT read Docker's credential or configuration files, and talks only to a local pipe or socket: no
  network, no TCP or SSH engines.
- The repository MUST NOT contain a person's e-mail address, a path from a developer's machine, or real container, image
  or project names. Every push is preceded by a scan.

### III. Test-first against fakes

- Tests are written before the code they cover: domain and application tests, adapter tests against a fake engine, and an
  end-to-end test that starts the plugin with a fake Stream Dock and the simulator.
- The suite passes with no Docker, no network and no Stream Dock. Branch coverage stays at or above 90 %; `ruff check` and
  `ruff format --check` pass.

### IV. Clean Architecture

- `domain <- application <- adapters <- composition root`. The domain is pure Python (no I/O, threads or clocks);
  application code reaches the engine only through ports and imports no I/O library or clock; it may use threads. The renderer takes plain view models. A test fails
  when an inner layer imports an outer one.
- Requests to the engine run off the WebSocket thread, and each has a time limit.

### V. Verified facts, honest states

- Every statement about Stream Dock or Docker is verified (versions, OS and date) or labelled "upstream" with its source,
  "CI only" or "unverified".
- The display MUST NOT present a guess as a reading: an old value is shown as old, an unknown value as unknown, and an
  engine that does not answer is shown as such, never as "0 running".

## Product Constraints

- Unofficial: the README's first paragraph says the plugin is not affiliated with or endorsed by Docker, Inc. or MiraBox;
  names are used only to say what it works with, and Docker's logo is not used or imitated.
- The user makes every user-facing choice: the spec, go / no-go, icons, colours, control-bar layout and releases. The
  default theme is mono (white on black).
- Action UUIDs never change after a release. Versions agree in `pyproject.toml`, `manifest.json` and the version module.
- Stack: Python 3.12, uv, websocket-client, Pillow, PyInstaller built per OS in CI; licence MIT.
- Supported: MiraBox Stream Dock 3.10.206 or later on Windows 11 with Docker Desktop. A platform not tried on hardware
  ships with `docs/testing-<platform>.md`.

## Development Workflow

- Spec Kit flow per feature: specify, clarify, feasibility (approved by the user before design or code), design, plan,
  tasks, analyze, implement, converge.
- English for code, comments, documents, UI strings and commit messages; Conventional Commits.
- Installing anything outside the project, tagging and publishing a release happen only with the user's consent.
- CI runs tests, lint and the per-OS builds on every pull request; GitHub Actions are pinned to commit SHAs.

## Governance

This constitution overrides other practices in this repository. Amendments go through `speckit-constitution` with a
version bump (MAJOR for removing or redefining a principle, MINOR for a new one, PATCH for wording) and a note in the
pull request. Every plan re-checks these principles; reviews check the write gate and the public-repository scan.

**Version**: 1.0.1 | **Ratified**: 2026-12-27 | **Last Amended**: 2026-12-27
