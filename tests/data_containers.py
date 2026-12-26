"""Invented containers for the tests."""

from docker_plugin.domain.containers import Container


def box(name="web", state="running", health=None, exit_code=None, label=None):
    digit = f"{sum(name.encode()) % 16:x}"
    return Container(digit * 63 + "0", name, label or name, state, health, exit_code)
