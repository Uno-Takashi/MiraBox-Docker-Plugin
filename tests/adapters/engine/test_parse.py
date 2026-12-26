"""The engine's answers into containers and samples."""

import pytest

from docker_plugin.adapters.engine import parse
from docker_plugin.application.ports import EngineError

ID = "cd" * 32


def entry(**changes):
    return {"Id": ID, "Names": ["/web"], "State": "running", "Status": "Up 3 days"} | changes


def one(**changes):
    (found,) = parse.containers([entry(**changes)])
    return found


@pytest.mark.parametrize(
    ("status", "health", "expected"),
    [
        ("Up 3 days", None, None),
        ("Up 3 days", {"Status": "none"}, None),
        ("Up 3 days", {"Status": "unhealthy"}, "unhealthy"),
        ("Up 3 days (healthy)", None, "healthy"),
        ("Up 3 days (unhealthy)", None, "unhealthy"),
        ("Up 3 seconds (health: starting)", None, "starting"),
        ("Up 3 days (Paused)", None, None),
        (None, "x", None),
    ],
)
def test_health_from_the_field_or_the_status_text(status, health, expected):
    assert one(Status=status, Health=health).health == expected


@pytest.mark.parametrize(
    ("status", "code"), [("Exited (0) 2 days ago", 0), ("Exited (137) 5 weeks ago", 137), ("Created", None)]
)
def test_the_exit_code(status, code):
    assert one(State="exited", Status=status).exit_code == code


@pytest.mark.parametrize(
    ("names", "name"),
    [(["/web"], "web"), (["/other/alias", "/web"], "web"), ([], ID[:12]), (None, ID[:12]), ([5, "/"], ID[:12])],
)
def test_the_name(names, name):
    assert one(Names=names).name == name


def test_a_dev_container_shows_its_folder():
    labels = {"devcontainer.local_folder": "/work/sample-project", "other": "x"}
    found = one(Names=["/quiet_heron"], Labels=labels)
    assert (found.name, found.label) == ("quiet_heron", "sample-project")


def test_stats_without_counters_are_no_sample():
    for answer in ({}, {"cpu_stats": {"cpu_usage": {"total_usage": 0}}}, {"cpu_stats": None}, []):
        with pytest.raises(EngineError):
            parse.sample(answer)


@pytest.mark.parametrize(
    ("memory", "used", "limit"),
    [
        ({"usage": 100, "limit": 200, "stats": {"inactive_file": 30}}, 70, 200),
        ({"usage": 100, "limit": 200, "stats": {"total_inactive_file": 30, "inactive_file": 10}}, 70, 200),
        ({"usage": 100, "limit": 0, "stats": {"inactive_file": 100}}, 100, None),
        ({}, None, None),
        ({"usage": True, "limit": -1}, None, None),
    ],
)
def test_memory_without_the_inactive_cache(memory, used, limit):
    cpu = {"cpu_usage": {"total_usage": 1}, "system_cpu_usage": 2}
    sample = parse.sample({"cpu_stats": cpu, "memory_stats": memory})
    assert (sample.memory, sample.limit, sample.processors) == (used, limit, 1)
