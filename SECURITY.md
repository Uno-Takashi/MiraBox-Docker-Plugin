# Security policy

Please report a security problem privately through
[GitHub's private vulnerability reporting](https://github.com/Uno-Takashi/MiraBox-Docker-Plugin/security/advisories/new)
instead of a public issue. Expect a first answer within a week.

The plugin runs locally as the signed-in user and opens no network ports. It connects to MiraBox Stream Dock's local
WebSocket and to the local Docker engine (Windows: the named pipe `docker_engine`, opened so that its server cannot act as the
user; macOS: Docker's Unix socket). It makes no internet requests, reads no Docker configuration and holds no credentials.

Access to a Docker engine is powerful, so the plugin limits itself: it can read the container list and the use of a container,
and start, stop or restart one container by its full id. `src/docker_plugin/domain/gate.py` is the only way to build such a
change, `specs/001-docker-containers/contracts/engine.md` lists every request, and `tests/test_requests.py` compares them.
Environment variables are never requested; commands, mounts and labels that come with the list are dropped, except the folder
label of a dev container. Logs hold counts, error kinds and the times of key presses, never names. Stream Dock's settings hold the name of a chosen
container.

Release builds are made by GitHub Actions from tagged commits; each release lists the SHA-256 of its files and
carries build provenance attestations.
