"""Pictures for keys (144x144) and knob segments (176x112) from plain view models (design.md).

The models are dictionaries built by the presenter; this module imports neither the domain nor the application.
Everything is drawn at several times the size with Pillow's built-in font and scaled down; text is ASCII only. The
shipping container is the one of design/icons/container/filled-1-plugin.svg.
"""

from __future__ import annotations

import base64
import io
from collections.abc import Mapping
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

S = 4  # supersampling factor
SMALLEST = 11  # the smallest size of a name before it is shortened

_BASE = {
    "bg": "#000000", "fg": "#ffffff", "dim": "#3c3c3c", "off": "#8a8a8a", "faded": "#6a6a6a",
    "ok": "#ffffff", "warn": "#ffffff", "bad": "#ffffff", "bar": "#ffffff",
}  # fmt: skip
_PROBLEMS = {"warn": "#f5a623", "bad": "#ef4444"}
THEMES: dict[str, dict[str, str]] = {
    "mono": _BASE,
    "status": _BASE | _PROBLEMS,
    "green": _BASE | _PROBLEMS | {"ok": "#34d399", "bar": "#34d399"},
}

# state -> theme colours of (the caption, the values)
TONES = {
    # overview
    "normal": ("ok", "fg"),
    "idle": ("off", "faded"),
    # one container
    "running": ("ok", "fg"),
    "healthy": ("ok", "fg"),
    "starting": ("warn", "fg"),
    "unhealthy": ("bad", "fg"),
    "restarting": ("warn", "fg"),
    "paused": ("off", "faded"),
    "created": ("off", "faded"),
    "removing": ("off", "faded"),
    "stopped": ("off", "faded"),
    "exited": ("warn", "faded"),
    "dead": ("warn", "faded"),
    "other": ("off", "faded"),
    "missing": ("off", "faded"),
    # control
    "holding": ("fg", "fg"),
    "busy": ("warn", "faded"),
    # everywhere
    "error": ("warn", "faded"),
    "loading": ("off", "faded"),
    "off": ("off", "faded"),
    "empty": ("off", "faded"),
    "setup": ("off", "faded"),
}

_ANCHORS = {"start": "ls", "middle": "ms", "end": "rs"}


@lru_cache(maxsize=64)
def _font(size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size=size * S)


def width(text: str, size: float) -> float:
    return _font(size).getlength(text) / S


def fitted(text: str, size: float, room: float, smallest: float) -> float:
    """The largest size, from `size` down to `smallest`, at which the text fits the room."""
    while size > smallest and width(text, size) > room:
        size -= 1
    return size


def shortened(text: str, size: float, room: float) -> str:
    """The text, or its start and end around "..": numbered names differ at the end."""
    if width(text, size) <= room:
        return text
    for kept in range(len(text) - 1, 1, -1):
        tail = kept // 2
        short = f"{text[: kept - tail]}..{text[-tail:]}"
        if width(short, size) <= room:
            return short
    return ".."


class _Canvas:
    def __init__(self, w: int, h: int, colours: Mapping[str, str]):
        self.w, self.h, self.c = w, h, colours
        self.image = Image.new("RGB", (w * S, h * S), colours["bg"])
        self.draw = ImageDraw.Draw(self.image)

    def text(self, x: float, y: float, text: str, size: float, colour: str, anchor: str = "start") -> None:
        if not text.isascii():
            raise ValueError("pictures draw ASCII text only (Pillow's built-in font)")
        self.draw.text((x * S, y * S), text, font=_font(size), fill=self.c[colour], anchor=_ANCHORS[anchor])

    def name(self, x: float, y: float, text: str, size: float, room: float, anchor: str = "start") -> None:
        size = fitted(text, size, room, SMALLEST)
        self.text(x, y, shortened(text, size, room), size, "fg", anchor)

    def bar(self, x: float, y: float, w: float, h: float, percent: float, colour: str) -> None:
        self._pill(x, y, w, h, "dim")
        self.fill(x, y, w, h, percent, colour)

    def fill(self, x: float, y: float, w: float, h: float, percent: float, colour: str) -> None:
        if percent > 0:
            self._pill(x, y, max(3.0, w * min(percent, 100) / 100), h, colour)

    def _pill(self, x: float, y: float, w: float, h: float, colour: str) -> None:
        box = (x * S, y * S, (x + w) * S - 1, (y + h) * S - 1)
        self.draw.rounded_rectangle(box, min(w, h) / 2 * S, fill=self.c[colour])

    def box(self, x: float, y: float, scale: float, colour: str) -> None:
        """The shipping container: a solid box with four ribs cut out, in a 144x144 frame at x, y."""

        def at(x0: float, y0: float, x1: float, y1: float) -> tuple[float, float, float, float]:
            return ((x + x0 * scale) * S, (y + y0 * scale) * S, (x + x1 * scale) * S - 1, (y + y1 * scale) * S - 1)

        self.draw.rounded_rectangle(at(14, 36, 130, 108), 5 * scale * S, fill=self.c[colour])
        for rib in range(1, 5):
            middle = 14 + 116 * rib / 5
            self.draw.rectangle(at(middle - 3, 53.28, middle + 3, 90.72), fill=self.c["bg"])

    def glyph(self, name: str, colour: str) -> None:
        """Stop, start or restart, in the middle of a key."""
        fill = self.c[colour]
        if name == "stop":
            self.draw.rounded_rectangle((52 * S, 46 * S, 92 * S - 1, 86 * S - 1), 5 * S, fill=fill)
        elif name == "start":
            self.draw.polygon([(55 * S, 42 * S), (95 * S, 66 * S), (55 * S, 90 * S)], fill=fill)
        else:
            ring = (46 * S, 40 * S, 98 * S, 92 * S)
            self.draw.arc(ring, 5, 318, fill=fill, width=7 * S)
            self.draw.polygon([(98 * S, 38 * S), (98 * S, 60 * S), (76 * S, 60 * S)], fill=fill)

    def done(self) -> Image.Image:
        return self.image.resize((self.w, self.h), Image.Resampling.LANCZOS)


def _message(cv: _Canvas, m: Mapping) -> None:
    caption, value = TONES[m["state"]]
    x, big, small = (88, 78, 99) if m["kind"] == "knob" else (72, 94, 120)
    cv.box(x - 36, -2 if m["kind"] == "knob" else 6, 0.5, value)
    cv.text(x, big, m["big"], 26 if m["kind"] == "knob" else 28, value, "middle")
    cv.text(x, small, m["caption"], 13, caption, "middle")


def _overview(cv: _Canvas, m: Mapping) -> None:
    caption, value = TONES[m["state"]]
    running, total = str(m["running"]), str(m["total"])
    if m["kind"] == "key":
        cv.box(43, -4, 0.4, value)
        cv.text(72, 86, running, fitted(running, 40, 110, 20), value, "middle")
        cv.text(72, 103, "RUNNING", 12, "fg", "middle")
        cv.text(72, 119, f"{m['stopped']} STOPPED", 12, "off", "middle")
        cv.text(72, 135, m["caption"], fitted(m["caption"], 12, 124, 9), caption, "middle")
        return
    cv.text(14, 24, "DOCKER", 13, "fg")
    room = 148 - width("DOCKER", 13) - 8
    cv.text(162, 24, m["caption"], fitted(m["caption"], 13, room, 9), caption, "end")
    of = f"/ {total}"
    cv.text(162, 72, of, 24, "off", "end")
    cv.text(14, 72, running, fitted(running, 44, 148 - width(of, 24) - 8, 24), value)
    bar = "faded" if m["state"] == "error" else "bar"
    cv.bar(14, 92, 148, 8, 100 * m["running"] / m["total"], bar)
    if m["state"] == "unhealthy":
        cv.fill(14, 92, 148, 8, 100 * m["unhealthy"] / m["total"], caption)


def _container(cv: _Canvas, m: Mapping) -> None:
    caption, value = TONES[m["state"]]
    bar = "bar" if value == "fg" else "faded"
    if m["kind"] == "key":
        cv.name(72, 26, m["label"], 15, 128, "middle")
        cv.text(72, 46, m["caption"], 12, caption, "middle")
        cv.text(72, 86, m["cpu"], 30, value, "middle")
        cv.bar(20, 97, 104, 5, m["cpu_bar"], bar)
        cv.text(72, 127, m["memory"], 17, value, "middle")
        return
    cv.name(14, 24, m["label"], 14, 148 - width(m["caption"], 12) - 8)
    cv.text(162, 24, m["caption"], 12, caption, "end")
    for y, name in ((54, "cpu"), (89, "memory")):
        cv.text(14, y, "CPU" if name == "cpu" else "MEM", 12, "off")
        cv.text(162, y, m[name], 18, value, "end")
        cv.bar(14, y + 6, 148, 6, m[f"{name}_bar"], bar)


def _control(cv: _Canvas, m: Mapping) -> None:
    caption, _ = TONES[m["state"]]
    cv.name(72, 26, m["label"], 15, 128, "middle")
    cv.glyph(m["glyph"], "fg" if m["ready"] else "faded")
    cv.text(72, 111, m["caption"], fitted(m["caption"], 12, 128, 9), caption, "middle")
    cv.bar(20, 122, 104, 7, m["hold"] or 0, "bar")


_VIEWS = {"message": _message, "overview": _overview, "container": _container, "control": _control}


def render(m: Mapping) -> Image.Image:
    canvas = _Canvas(*((176, 112) if m["kind"] == "knob" else (144, 144)), THEMES[m["theme"]])
    _VIEWS[m["view"]](canvas, m)
    return canvas.done()


def picture(m: Mapping) -> str:
    """The picture as a PNG data URL, as setImage takes it."""
    out = io.BytesIO()
    render(m).save(out, "PNG")
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode("ascii")
