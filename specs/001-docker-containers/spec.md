# Feature Specification: Docker containers on Stream Dock

**Feature Branch**: `feat/initial` (feature folder `specs/001-docker-containers`)

**Created**: 2026-12-27

**Status**: Scope confirmed by the user on 2026-12-27: overview, one container, a control key with a held press; no Compose
projects

**Input**: User description: "Make a plugin for Docker too."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Overview of all containers (Priority: P1)

The user glances at the control bar and sees how many containers run, out of how many, and whether any is unhealthy.

- **Shows (knob 176x112, key 144x144)**: the running count with the count of all (knob) or of stopped ones (key), and how
  many are unhealthy; or that Docker is off.
- **Press**: reads again at once. **Turn**: nothing.

**Why this priority**: it answers "is everything up?" without a window.

**Independent Test**: start the plugin with a fake Stream Dock and the simulated engine and check the picture of each state.

**Acceptance Scenarios**:

1. **Given** 5 running and 3 stopped containers, **When** the control appears, **Then** it shows 5 of 8 (knob) or 5
   running and 3 stopped (key).
2. **Given** a running container becomes unhealthy, **When** the engine reports it, **Then** the control shows 1 unhealthy.
3. **Given** the engine is not running, **When** the control is visible, **Then** it says that Docker is off, not 0 running.
4. **Given** the engine starts, **When** it answers, **Then** the counts return without a press.

---

### User Story 2 - One container (Priority: P2)

The user turns a knob to a container and sees its state, processor and memory use.

- **Shows (knob, key)**: the container's name, its state, CPU and memory.
- **Turn**: steps through the containers, running ones first, stopping at the ends; the choice is kept.
- **Press**: reads again at once.

**Why this priority**: it is the detail behind the overview.

**Independent Test**: as story 1, turning the knob through the simulated containers.

**Acceptance Scenarios**:

1. **Given** a running container is chosen, **Then** its name, state, CPU and memory are shown and follow the engine.
2. **Given** a chosen container stops, **Then** its state says so, with the exit code when it is not 0, and CPU and memory
   show `--`.
3. **Given** a chosen container was removed, **Then** the control says it is not found and does not jump to another one;
   when a container of that name exists again, the control follows it.
4. **Given** the last container is shown, **When** the knob turns further, **Then** nothing changes.
5. **Given** nothing was chosen yet, **Then** the first running container is shown, or the first one when none runs.

---

### User Story 3 - A key that starts, stops or restarts one container (Priority: P3)

The user holds a key for about a second to act on the one container set for it.

- **Shows (key only)**: the container's name and state and what holding the key will do.
- **Hold (about 1 s)**: runs the action once. **Short press**: does nothing but show the hint to hold.
- **Settings**: the container; the action: start / stop (whichever applies) or restart.

**Why this priority**: useful, and the only part that can interrupt work, so it comes last and is guarded.

**Independent Test**: as story 1, with a fake engine that records every request.

**Acceptance Scenarios**:

1. **Given** a running container and start / stop, **When** the key is held, **Then** exactly one stop is sent, the key shows
   that it is stopping, and then the state the engine reports.
2. **Given** a stopped container and start / stop, **When** the key is held, **Then** exactly one start is sent.
3. **Given** any container, **When** the key is released early, **Then** nothing is sent.
4. **Given** no container is set, or it does not exist, or Docker is off, **When** the key is held, **Then** nothing is
   sent and the key alerts.
5. **Given** the engine refuses, **Then** the key alerts and shows the state the engine reports.
6. **Given** the container changed state after the picture was drawn, **When** the hold ends, **Then** nothing is sent
   and the new state is shown.
7. **Given** an action is still running, **When** the key, or another key for the same container, is held again,
   **Then** nothing more is sent, even if the first action ends during that hold.

### Edge Cases

- Docker off, starting, or not answering: said so on every control; the plugin keeps trying.
- A failed read while the engine answers otherwise: the last values stay, dimmed and marked.
- No containers at all: a "no containers" picture, not an error.
- Paused, restarting, created and dead containers have their own words; in the overview, everything not running counts as
  stopped, except that paused and restarting ones are counted as running.
- A container without a health check has no health; it is never counted as unhealthy.
- Dev containers with a random name: shown by their project folder's name, unless another container is shown by that name.
- Long names are shortened, keeping their end, where numbered names differ.
- Several controls visible: the engine is asked once for all of them. None visible: it is no longer asked.
- The control disappears during a hold (page change): nothing is sent.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The plugin MUST show the number of running containers, of all (knob) or stopped ones (key), and of
  unhealthy ones.
- **FR-002**: It MUST show one container's name, state, CPU and memory, with CPU counted as `docker stats` counts it (100 %
  is one processor core).
- **FR-003**: It MUST tell "Docker is off" apart from "no containers" and from "the read failed".
- **FR-004**: It MUST start, stop or restart a container only after a held press on a control key set to that container.
- **FR-005**: It MUST NOT offer or send anything that removes, kills, creates or changes containers, images, volumes or
  networks, or that starts or stops Docker itself.
- **FR-006**: It MUST NOT log container names, and MUST NOT read or keep environment variables, commands or mounts.
- **FR-007**: The chosen container MUST survive restarts of Stream Dock and re-creation of the container under its name.
- **FR-008**: Mono MUST be the default theme, with colour themes as a setting.
- **FR-009**: Tests MUST NOT touch a real engine and MUST be written before the code.
- **FR-010**: The README MUST say the plugin is unofficial.

### Key Entities

- **Container**: id, name, display name, state, health, exit code.
- **Usage**: CPU and memory of a running container.
- **Control**: one placed key or knob: its action, container, operation and theme.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The counts appear within 2 seconds after the control is placed, with Docker running.
- **SC-002**: A container's start or stop shows within 5 seconds after Docker finished it (stopping can take the
  container's own grace period, 10 s by default).
- **SC-003**: Counts, states, CPU and memory agree with `docker ps -a` and `docker stats` (CPU within the change between two
  readings).
- **SC-004**: With controls visible for an hour the plugin's log has no errors.
- **SC-005**: Every state has a picture the user approved.
- **SC-006**: No test and no short press ever changes a container.

## Assumptions

- Windows 11, Docker Desktop with Linux containers, an N4 Pro and Stream Dock 3.10.206 or later.
- Keys that only show things act on release, knobs on release of a press and on each turn step.

### Out of Scope

- Compose projects as a unit (offered on 2026-12-27, not chosen for this version).
- Removing, pruning, logs, exec, images, volumes, networks, and starting Docker Desktop.
- Remote engines (TCP, SSH) and an engine inside WSL without Docker Desktop.
