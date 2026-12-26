"""The engine's answers into the plugin's own data. Only the fields named in contracts/engine.md are read; commands,
mounts, networks and all other labels are dropped here."""

from __future__ import annotations

import re

from ...application.ports import EngineError
from ...domain.containers import DEV_FOLDER, Container, display_name
from ...domain.usage import Sample

_HEALTH = ("starting", "healthy", "unhealthy")
_STATUS_HEALTH = re.compile(r"\((?:health: )?(starting|healthy|unhealthy)\)")
_STATUS_EXIT = re.compile(r"Exited \((\d+)\)")


def _whole(value: object) -> int | None:
    return value if type(value) is int and value >= 0 else None


def _section(answer: dict, name: str) -> dict:
    value = answer.get(name)
    return value if isinstance(value, dict) else {}


def containers(answer: object) -> tuple[Container, ...]:
    if not isinstance(answer, list):
        raise EngineError("unexpected answer")
    return tuple(_container(entry) for entry in answer)


def _container(entry: object) -> Container:
    if not isinstance(entry, dict) or not isinstance(entry.get("Id"), str) or not isinstance(entry.get("State"), str):
        raise EngineError("unexpected answer")
    names = [n.removeprefix("/") for n in entry.get("Names") or [] if isinstance(n, str)]
    # A name with a slash inside is an old-style link to another container, not this one's name.
    name = next((n for n in names if n and "/" not in n), entry["Id"][:12])
    status = entry.get("Status") if isinstance(entry.get("Status"), str) else ""
    health = _section(entry, "Health").get("Status")  # recent engines; older ones only say it in the status text
    if health is None and (found := _STATUS_HEALTH.search(status)):
        health = found[1]
    code = _STATUS_EXIT.search(status)
    return Container(
        id=entry["Id"],
        name=name,
        label=display_name(name, {DEV_FOLDER: _section(entry, "Labels").get(DEV_FOLDER)}),
        state=entry["State"].lower(),
        health=health if health in _HEALTH else None,
        exit_code=int(code[1]) if code else None,
    )


def sample(answer: object) -> Sample:
    if not isinstance(answer, dict):
        raise EngineError("unexpected answer")
    cpu, memory = _section(answer, "cpu_stats"), _section(answer, "memory_stats")
    used, system = _whole(_section(cpu, "cpu_usage").get("total_usage")), _whole(cpu.get("system_cpu_usage"))
    if used is None or system is None:  # a container that just stopped answers without them
        raise EngineError("no counters")
    in_use, cache = _whole(memory.get("usage")), _section(memory, "stats")
    if in_use is not None:  # as `docker stats`: without the inactive file cache (cgroup v2, then v1)
        inactive = _whole(cache.get("inactive_file")) or _whole(cache.get("total_inactive_file")) or 0
        in_use = in_use - inactive if inactive < in_use else in_use
    return Sample(used, system, _whole(cpu.get("online_cpus")) or 1, in_use, _whole(memory.get("limit")) or None)
