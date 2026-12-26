"""Render the README's pictures (docs/images) from invented containers, exactly as the plugin draws them.

    uv run python scripts/screenshots.py            # write docs/images/*.png
    uv run python scripts/screenshots.py --check    # exit 1 when docs/images is not what the code draws now

Everything runs in this process: invented readings through the real presenter and renderer. CI
regenerates the pictures and fails when they differ from the committed ones.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PIL import Image  # noqa: E402

from docker_plugin.adapters.engine.simulator import INVENTED, LIMIT, MB, SimulatedEngine  # noqa: E402
from docker_plugin.adapters.render.pictures import render as draw  # noqa: E402
from docker_plugin.application import presenter  # noqa: E402
from docker_plugin.application.monitor import Snapshot  # noqa: E402
from docker_plugin.domain.containers import ordered  # noqa: E402
from docker_plugin.domain.controls import THEMES, Settings  # noqa: E402
from docker_plugin.domain.usage import Usage  # noqa: E402

OUT = ROOT / "docs" / "images"
GAP = 8
BACKGROUND = (32, 33, 36)

_USE = {e["name"]: Usage(e["cpu"], e["memory"] * MB, LIMIT) for e in INVENTED if "cpu" in e}
ALL = ordered(SimulatedEngine("1").containers())
READING = Snapshot("ok", ALL, {c.id: _USE[c.name] for c in ALL if c.name in _USE})
WELL = Snapshot("ok", tuple(c for c in ALL if c.name != "database"), READING.usage)
OFF, FAILED, EMPTY = Snapshot("off"), Snapshot("failed", ALL, READING.usage), Snapshot("ok")
CONTAINERS = ("web", "api-gateway", "database", "worker-2", "quiet_heron", "removed-one")


def overview(controller: str, snapshot: Snapshot, theme: str = "mono") -> Image.Image:
    return draw(presenter.overview(controller, Settings(theme=theme), snapshot))


def container(controller: str, name: str, theme: str = "mono", snapshot: Snapshot = READING) -> Image.Image:
    return draw(presenter.container(controller, Settings(name, theme=theme), snapshot))


def control(name: str, operation: str = "toggle", theme: str = "mono", busy=None, hold=None) -> Image.Image:
    return draw(presenter.control("Keypad", Settings(name, operation, theme), READING, busy, hold))


def controls(theme: str) -> list[Image.Image]:
    return [
        control("web", theme=theme),
        control("web", theme=theme, hold=60),
        control("web", theme=theme, busy="stop"),
        control("worker-2", theme=theme),
        control("web", "restart", theme),
        control("", theme=theme),
    ]


def sheet(images: list[Image.Image], columns: int) -> Image.Image:
    w, h = images[0].size
    rows = (len(images) + columns - 1) // columns
    out = Image.new("RGB", (columns * w + (columns + 1) * GAP, rows * h + (rows + 1) * GAP), BACKGROUND)
    for i, img in enumerate(images):
        out.paste(img, (GAP + (i % columns) * (w + GAP), GAP + (i // columns) * (h + GAP)))
    return out


def later() -> list[Image.Image]:
    """The pictures that were not on the design sheets the user chose from (design.md, Later additions)."""
    states = ("created", "paused", "restarting", "removing", "dead", "strange")
    changed = [Snapshot("ok", tuple(replace(c, state=s, health=None) for c in WELL.containers)) for s in states]
    return [
        *(container("Knob", "web", "status", s) for s in changed),
        overview("Knob", changed[2], "status"),
        container("Knob", "web", "status", FAILED),
        draw(presenter.overview("Knob", Settings(theme="status"), None)),
    ]


def later_keys() -> list[Image.Image]:
    settings = Settings("web", "toggle", "status")
    paused, restarting = (
        Snapshot("ok", tuple(replace(c, state=s, health=None) for c in WELL.containers))
        for s in ("paused", "restarting")
    )
    return [
        control("removed-one", theme="status"),
        *(draw(presenter.control("Keypad", settings, s, None, None)) for s in (paused, restarting, FAILED)),
    ]


def render() -> dict[str, Image.Image]:
    found = {}
    for kind, controller in (("knob", "Knob"), ("key", "Keypad")):
        views = [overview(controller, s, theme) for theme in THEMES for s in (WELL, READING, FAILED)]
        found[f"{kind}-overview.png"] = sheet(views, 3)
        views = [container(controller, name, theme) for theme in THEMES for name in CONTAINERS[:3]]
        found[f"{kind}-container.png"] = sheet(views, 3)
        views = [container(controller, name) for name in CONTAINERS[3:]]
        found[f"{kind}-states.png"] = sheet([*views, *(overview(controller, s) for s in (EMPTY, OFF, FAILED))], 3)
    found["key-control.png"] = sheet([picture for theme in ("mono", "green") for picture in controls(theme)], 6)
    found["knob-more-states.png"] = sheet(later(), 3)
    found["key-more-states.png"] = sheet(later_keys(), 4)
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare with docs/images instead of writing")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    images = render()
    if args.check:
        stale = []
        with tempfile.TemporaryDirectory() as tmp:
            for name, img in images.items():
                img.save(Path(tmp) / name, optimize=False)
                current = args.out / name
                if not current.is_file() or current.read_bytes() != (Path(tmp) / name).read_bytes():
                    stale.append(name)
        if stale:
            print(f"out of date in {args.out}: {', '.join(stale)} (run scripts/screenshots.py)", file=sys.stderr)
            return 1
        print("docs/images is up to date")
        return 0
    args.out.mkdir(parents=True, exist_ok=True)
    for name, img in images.items():
        img.save(args.out / name, optimize=False)
        print(f"wrote {args.out / name} {img.size[0]}x{img.size[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
