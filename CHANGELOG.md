# Changelog

All notable changes to this project are documented in this file. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-27

The first version.

### Added

- Containers overview, on knobs (the control bar) and keys: running containers, all (knob) or stopped ones (key), and unhealthy
  ones, with pictures for Docker
  off, no containers and read error.
- One container, on knobs and keys: state, health, exit code, processor and memory use; a turn chooses the container.
- A key that starts, stops or restarts one container when held for a second. A short press changes nothing.
  The log says when the key went down and up, without names.
- Themes White (default), Colour for problems only, and Green.

### Tested

- On the device: Stream Dock on Windows 11 with an N4 Pro and Docker Desktop 4.95.0 (engine 29.8.2). The user reported no problem
  with the displays and the settings page; on a throwaway container a held key stopped, started and restarted it, and a short
  press sent nothing.
- Not yet tried: Docker switched off, a container with a health check, an hour with controls visible. macOS: built and
  smoke-tested by CI only.

[Unreleased]: https://github.com/Uno-Takashi/MiraBox-Docker-Plugin/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Uno-Takashi/MiraBox-Docker-Plugin/releases/tag/v0.1.0
