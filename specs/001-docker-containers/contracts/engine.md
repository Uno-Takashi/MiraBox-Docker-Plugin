# Contract: plugin -> Docker Engine API

Every request the plugin can send, and every field it reads. `tests/test_requests.py` compares the tables under Reads and
Writes with the client. Sources and measurements: [../research.md](../research.md).

## Connection

HTTP/1.1, one request per connection, over a local endpoint only. No credentials, no Docker configuration file, no
environment variable such as `DOCKER_HOST`, never TCP or SSH.

| System | Endpoint |
|---|---|
| Windows | the named pipe `\\.\pipe\docker_engine`, opened with the anonymous security level |
| macOS (unverified) | the socket `~/.docker/run/docker.sock`, then `/var/run/docker.sock` |
| others | none: the plugin does not look for an engine |

`<version>` is the engine's own API version from `/_ping`, at most 1.56 (the newest tried). It is asked again after a lost
connection or a status 400.

## Reads

| Request | Used for | Time limit (per connect, send or receive) |
|---|---|---|
| `GET /_ping` | the header `Api-Version` | 5 s |
| `GET /v<version>/containers/json?all=1` | the list | 5 s |
| `GET /v<version>/containers/<id>/stats?stream=false&one-shot=true` | the use of a running container that is shown | 5 s |

## Writes (the allow-list)

Built only as `domain/gate.py` `Write`, for a full 64-digit container id, after a held press.

| Request | Answers taken as success | Time limit (as above) |
|---|---|---|
| `POST /v<version>/containers/<id>/start` | 204, 304 (already so) | 120 s |
| `POST /v<version>/containers/<id>/stop` | 204, 304 | 120 s |
| `POST /v<version>/containers/<id>/restart` | 204, 304 | 120 s |

`stop` and `restart` leave the container's own grace period in force (10 s unless it sets another).

## Fields read

| Answer | Fields | Everything else |
|---|---|---|
| list | `Id`, `Names`, `State`, `Status` (exit code, health on older engines), `Health.Status`, `Labels["devcontainer.local_folder"]` (its last part) | dropped while parsing: commands, images, mounts, networks, ports, other labels |
| stats | `cpu_stats.cpu_usage.total_usage`, `cpu_stats.system_cpu_usage`, `cpu_stats.online_cpus`, `memory_stats.usage`, `memory_stats.limit`, `memory_stats.stats.inactive_file` (`total_inactive_file` with cgroup v1) | dropped |

## Errors

| Condition | What the plugin does |
|---|---|
| the pipe does not exist; the socket does not exist or refuses | the engine is off: every control says so; tried again every 2 s while a control is visible |
| no answer in time, a closed connection, another status, an unexpected answer | the read failed: last values dimmed, `READ ERR`; tried again |
| the use of one container cannot be read | that container's use is `--` |
| a write fails | the key alerts, then shows the state the engine reports. After a time-out the engine may still carry the write out, and the container can be acted on again |

Only the kind of an error or the status code is logged, never the engine's message: it can hold names.

## Never sent

`inspect` (environment variables), `logs`, `exec`, `attach`, `kill`, `pause`, `remove`, `prune`, `create`, `update`, `rename`,
image, volume, network, build, swarm and system requests, `/events`.
