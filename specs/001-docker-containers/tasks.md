# Tasks: Docker containers on Stream Dock

**Input**: the documents in `specs/001-docker-containers/`

**Tests**: required (constitution III, FR-009): each phase lists its tests first.

`[P]`: can run in parallel. `[US1]` the overview, `[US2]` one container, `[US3]` the control key.

## Phase 1: Setup - skill step 6

- [x] T001 Create `pyproject.toml` (version 0.1.0, coverage gate 90 % branch, ruff line length 120), `uv.lock`, `.python-version`
- [x] T002 [P] Create the package skeleton `src/docker_plugin/`, `src/docker_plugin/_version.py`, `main.py`, `tests/conftest.py` (real endpoints out of reach)
- [x] T003 [P] Write `com.unotakashi.docker.sdPlugin/manifest.json` per `contracts/streamdock.md` Manifest
- [x] T004 Copy the chosen icons into `design/final/`, export them with `svg-tools.mjs export`, run `check-plugin.mjs` until clean
- [x] T005 [P] `tests/test_versions.py`, `tests/test_architecture.py`, `scripts/scan_public.py`, `tests/test_public_repo.py`
- [x] T006 [P] Add `.github/` (dependabot, issue and pull request templates) and `.devcontainer/`

## Phase 2: Foundation - skill steps 7, 8, 13

### Tests

- [x] T007 [P] `tests/domain/test_containers.py`, `tests/domain/test_usage.py`: `data-model.md Container.label`, `Container.state`, order, counts, `Usage.cpu`
- [x] T008 [P] `tests/domain/test_gate.py`: `data-model.md` Write, every operation, id and state
- [x] T009 [P] `tests/adapters/engine/test_parse.py`: `data-model.md Container.name`, `Container.health`, `Container.exit_code`, `Sample`
- [x] T010 [P] `tests/adapters/engine/test_client.py` against `fake_engine.py`: versions, answers, refusals, limits
- [x] T011 [P] `tests/adapters/engine/test_pipe.py` (Windows), `tests/adapters/engine/test_unix_socket.py` (elsewhere), `tests/adapters/engine/test_simulator.py`
- [x] T012 [P] `tests/test_requests.py`: the requests sent equal the tables in `contracts/engine.md`
- [x] T013 [P] `tests/application/test_monitor.py`: `data-model.md Snapshot.status`, one read for all, no reads without controls
- [x] T014 [P] `tests/adapters/streamdock/test_runtime.py`: registration, dispatch, commands

### Implementation

- [x] T015 [P] `src/docker_plugin/domain/containers.py`, `usage.py`, `gate.py`
- [x] T016 `src/docker_plugin/application/ports.py` and `monitor.py`
- [x] T017 [P] `src/docker_plugin/adapters/engine/transport.py`, `client.py`, `parse.py`, `simulator.py`, `unsupported.py`
- [x] T018 `src/docker_plugin/adapters/streamdock/runtime.py` and the composition root `src/docker_plugin/main.py`

## Phase 3: User Story 1 - the overview (P1) - skill steps 9 to 12

- [x] T019 [P] [US1] `tests/application/test_presenter.py`, `tests/adapters/render/test_pictures.py`, `tests/adapters/streamdock/test_actions.py` for the overview, every state and theme (`data-model.md Settings.theme`)
- [x] T020 [US1] `src/docker_plugin/application/presenter.py`, `adapters/render/pictures.py`, `adapters/streamdock/actions.py`: the overview

## Phase 4: User Story 2 - one container (P2) - skill steps 9 to 12

- [x] T021 [P] [US2] `tests/domain/test_controls.py`: `data-model.md Settings.container`, the choice, the turn; the container's tests in the files of T019
- [x] T022 [US2] `src/docker_plugin/domain/controls.py`; the container's view, picture and action; the property inspector's list

## Phase 5: User Story 3 - the control key (P3) - skill step 9

- [x] T023 [P] [US3] `tests/application/test_commands.py`; the hold in `tests/adapters/streamdock/test_actions.py`: full, short, repeated, cancelled, changed, busy, refused (`data-model.md Settings.operation`, The hold)
- [x] T024 [US3] `src/docker_plugin/application/commands.py`; the control's view, picture and action

## Phase 6: Polish - skill steps 13 to 18

- [x] T025 `tests/e2e/test_e2e.py` (SC-001, SC-002, SC-006) and `tests/e2e/scenario.json`
- [x] T026 [P] `main.spec`, `scripts/exe_smoke.py`, `scripts/package.py`, `scripts/licenses.py`, `.github/workflows/`, with tests
- [x] T027 [P] `scripts/screenshots.py`, `README.md`, `docs/development.md`, `docs/testing-macos.md`, `AGENTS.md`, `CLAUDE.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `THIRD_PARTY_NOTICES.md`
- [x] T028 [P] `.claude/skills/maintenance/SKILL.md` and `.claude/skills/release/SKILL.md`
- [x] T029 `speckit-analyze` and `speckit-converge`; bring the documents in line with the code
- [x] T030 Build on Windows, install into Stream Dock, check quickstart scenario 5, steps 1 to 4, with the user (SC-001, SC-003, SC-005); record the results in `research.md`
- [x] T031 Review recursively until no problem remains, scan, create the public GitHub repository, push, pull request, CI green, merge
- [x] T032 Final report to the user
- [x] T033 With the user: quickstart scenario 5, step 5 (writes on a throwaway container, SC-002)
- [x] T034 Log when a control key goes down and up, without names (`adapters/streamdock/actions.py`)
- [ ] T035 With the user, when it suits: quickstart scenario 5, step 6 (Docker off), and an hour with controls visible (SC-004)

## Dependencies

- Phase 1, then 2, then 3, 4, 5, then 6. T030, T033 and T035 need the user. A release is not part of these tasks.

## Requirement coverage

| Requirement | Tasks |
|---|---|
| FR-001 | T007, T019, T020 |
| FR-002 | T007, T009, T021, T022, T030 |
| FR-003 | T011, T013, T019 |
| FR-004, FR-005 | T008, T010, T012, T023, T024 |
| FR-006 | T009, T010, T013, T025 |
| FR-007 | T021, T022 |
| FR-008 | T019 |
| FR-009 | T002, T007 to T014 |
| FR-010 | T027 |
| SC-001 | T025, T030 |
| SC-002 | T025, T033 |
| SC-006 | T025 |
| SC-003 | T030 |
| SC-004 | T035 |
| SC-005 | the user's picks in `design.md`; T030 |
