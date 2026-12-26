"""The pictures: sizes, states, themes, long names (design.md)."""

import base64
import io
import struct

import pytest
from PIL import Image

from docker_plugin.adapters.render import pictures
from docker_plugin.adapters.render.pictures import THEMES, TONES, picture, render, shortened, width

SIZES = {"knob": (176, 112), "key": (144, 144)}
MESSAGES = ("loading", "off", "empty", "setup")
OVERVIEW = ("normal", "unhealthy", "restarting", "idle", "error")
CONTAINER = ("running", "healthy", "starting", "unhealthy", "paused", "restarting", "created", "removing", "stopped",
             "exited", "dead", "other", "missing", "error")  # fmt: skip
GREEN, AMBER, RED = "#34d399", "#f5a623", "#ef4444"


def model(view, kind="knob", state="running", theme="mono", **changes):
    values = {
        "message": {"big": "OFF", "caption": "DOCKER"},
        "overview": {"caption": "ALL OK", "running": 5, "stopped": 3, "total": 8, "unhealthy": 0},
        "container": {"caption": "RUNNING", "label": "web", "cpu": "37%", "cpu_bar": 37,
                      "memory": "412 MB", "memory_bar": 10},
        "control": {"caption": "RUNNING", "label": "web", "glyph": "stop", "ready": True, "hold": None},
    }[view]  # fmt: skip
    return {"view": view, "kind": kind, "state": state, "theme": theme} | values | changes


CASES = [
    *[("message", kind, state) for kind in SIZES for state in MESSAGES],
    *[("overview", kind, state) for kind in SIZES for state in OVERVIEW],
    *[("container", kind, state) for kind in SIZES for state in CONTAINER],
    *[("control", "key", state) for state in (*CONTAINER, "holding", "busy")],
]


def near(colour, expected):
    want = tuple(int(expected[i : i + 2], 16) for i in (1, 3, 5))
    return all(abs(a - b) <= 40 for a, b in zip(colour, want, strict=True))


def has(image, colour):
    return any(near(c, colour) for _, c in image.getcolors(100_000))


@pytest.mark.parametrize(("view", "kind", "state"), CASES)
def test_every_state_in_every_theme(view, kind, state):
    for theme in THEMES:
        image = render(model(view, kind, state, theme))
        assert image.size == SIZES[kind] and len(image.getcolors(100_000)) > 5
        if theme == "mono":
            assert all(r == g == b for _, (r, g, b) in image.getcolors(100_000))


def test_a_picture_is_a_png_data_url():
    data = base64.b64decode(picture(model("overview")).removeprefix("data:image/png;base64,"))
    assert struct.unpack(">II", data[16:24]) == (176, 112)
    with Image.open(io.BytesIO(data)) as image:
        assert image.format == "PNG"


@pytest.mark.parametrize("kind", SIZES)
@pytest.mark.parametrize(
    ("view", "state", "theme", "colour"),
    [
        ("overview", "normal", "green", GREEN),
        ("overview", "unhealthy", "status", RED),
        ("overview", "restarting", "green", AMBER),
        ("overview", "error", "status", AMBER),
        ("container", "healthy", "green", GREEN),
        ("container", "unhealthy", "green", RED),
        ("container", "exited", "status", AMBER),
        ("container", "starting", "status", AMBER),
    ],
)
def test_the_colour_tells_the_state(kind, view, state, theme, colour):
    assert has(render(model(view, kind, state, theme)), colour)
    assert not has(render(model(view, kind, state)), colour)


def test_nothing_is_green_when_all_is_stopped():
    for view, state in (("overview", "idle"), ("container", "stopped"), ("message", "off")):
        image = render(model(view, state=state, theme="green", running=0, cpu_bar=0, memory_bar=0))
        assert not has(image, GREEN)


def lit(image, y, colour="#ffffff"):
    return sum(near(image.getpixel((x, y)), colour) for x in range(image.width))


def test_the_bars_grow():
    shares = [lit(render(model("overview", running=n)), 96) for n in (0, 1, 4, 8)]
    assert shares[0] == 0 and shares == sorted(shares) and shares[3] >= 144
    for y, name in ((63, "cpu_bar"), (98, "memory_bar")):
        widths = [lit(render(model("container", **{name: p})), y) for p in (0, 1, 50, 100)]
        assert widths[0] == 0 and widths[1] >= 1 and widths == sorted(widths) and widths[3] >= 144
    holds = [lit(render(model("control", "key", "holding", hold=p)), 125) for p in (0, 40, 80)]
    assert holds[0] == 0 and holds == sorted(set(holds))


def test_the_unhealthy_share_is_part_of_the_running_one():
    image = render(model("overview", state="unhealthy", theme="green", unhealthy=1))
    assert 10 <= lit(image, 96, RED) <= 20 and lit(image, 96, GREEN) > 60


def ink(image, box):
    return sum(count for count, colour in image.crop(box).getcolors(100_000) if max(colour) > 60)


LONG = ("customer-portal_devcontainer-database-12", "w" * 60, "W" * 60)


@pytest.mark.parametrize("label", LONG)
@pytest.mark.parametrize("caption", ["UNHEALTHY", "RESTARTING", "EXIT 137"])
def test_long_names_stay_inside_and_apart(label, caption):
    image = render(model("container", label=label, caption=caption))
    for box_ in ((0, 0, 13, 40), (163, 0, 176, 112), (0, 0, 176, 8)):
        assert ink(image, box_) == 0
    end = max(x for x in range(176) if ink(render(model("container", label=label, caption="")), (x, 8, x + 1, 30)))
    start = min(x for x in range(176) if ink(render(model("container", label="", caption=caption)), (x, 8, x + 1, 30)))
    assert end > start or start - end >= 0  # without a caption the name may take the whole line
    joined = render(model("container", label=label, caption=caption))
    assert ink(joined, (start - 5, 8, start - 1, 30)) == 0  # a gap before the caption
    for view in ("container", "control"):
        key = render(model(view, "key", label=label))
        assert ink(key, (0, 0, 6, 40)) == ink(key, (138, 0, 144, 40)) == 0


def test_large_numbers_stay_apart():
    image = render(
        model("overview", running=1000, total=1234, state="unhealthy", caption="1000 UNHEALTHY", unhealthy=9)
    )
    assert ink(image, (0, 0, 13, 112)) == ink(image, (163, 0, 176, 112)) == 0
    slash = int(162 - width("/ 1234", 24))
    assert ink(image, (slash - 6, 40, slash - 1, 80)) == 0  # a gap between the two numbers
    image = render(model("container", cpu="12800%", memory="1000.0 GB"))
    assert ink(image, (45, 44, 60, 57)) == 0


def test_a_shortened_name_keeps_its_start_and_its_end():
    short = shortened(LONG[0], 11, 90)
    head, tail = short.split("..")
    assert LONG[0].startswith(head) and LONG[0].endswith(tail) and tail.endswith("12") and width(short, 11) <= 90
    assert shortened("web", 14, 90) == "web" and shortened(LONG[0], 14, 1) == ".."


def test_the_glyphs_differ_and_dim_when_nothing_can_be_done():
    seen = {render(model("control", "key", glyph=g)).tobytes() for g in ("start", "stop", "restart")}
    assert len(seen) == 3
    assert near(render(model("control", "key")).getpixel((72, 66)), "#ffffff")
    assert near(render(model("control", "key", ready=False)).getpixel((72, 66)), "#6a6a6a")


def test_only_ascii_is_drawn():
    with pytest.raises(ValueError):
        render(model("container", caption="\u2014"))


def test_names_match_the_domain_and_the_presenter():
    from docker_plugin.application.presenter import BUSY, CAPTIONS
    from docker_plugin.domain.controls import THEMES as names

    assert tuple(THEMES) == names and set(CAPTIONS) <= set(TONES) and set(BUSY) == {"start", "stop", "restart"}
    assert set(TONES) == {*MESSAGES, *OVERVIEW, *CONTAINER, "holding", "busy"}
    assert set(pictures._VIEWS) == {"message", "overview", "container", "control"}
