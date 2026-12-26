"""Processor use from two samples, as `docker stats` counts it."""

import pytest

from docker_plugin.domain.usage import Sample, usage


def sample(cpu, system, processors=4):
    return Sample(cpu, system, processors, 100, 1000)


def test_one_sample_has_memory_but_no_processor_use():
    result = usage(None, sample(5, 10))
    assert result.cpu is None and (result.memory, result.limit) == (100, 1000)


@pytest.mark.parametrize(
    ("before", "now", "percent"),
    [
        (sample(0, 0), sample(100, 400), 100.0),  # one core of four
        (sample(0, 0), sample(400, 400), 400.0),
        (sample(50, 100), sample(50, 500), 0.0),
        (sample(100, 100), sample(50, 500), None),  # restarted in between
        (sample(0, 400), sample(100, 400), None),  # no time passed
    ],
)
def test_processor_use(before, now, percent):
    assert usage(before, now).cpu == percent
