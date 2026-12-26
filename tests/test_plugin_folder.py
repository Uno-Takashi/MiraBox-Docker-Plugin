"""The plugin folder: every image the manifest names exists at its size, the actions match the code, and the
manifest says the plugin is unofficial (FR-010)."""

import json
import re
from dataclasses import fields
from pathlib import Path

from PIL import Image

from docker_plugin.domain.controls import ACTIONS, OPERATIONS, THEMES, Settings

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "com.unotakashi.docker.sdPlugin"
MANIFEST = json.loads((PLUGIN / "manifest.json").read_text(encoding="utf-8"))


def size(rel: str) -> tuple[int, int]:
    with Image.open(PLUGIN / rel) as img:
        return img.size


def test_manifest_images_have_their_sizes():
    assert size(MANIFEST["Icon"]) == (144, 144) and size(MANIFEST["CategoryIcon"]) == (56, 56)
    for action in MANIFEST["Actions"]:
        assert size(action["Icon"]) == (72, 72)
        for state in action["States"]:
            assert size(state["Image"]) == (144, 144)


def test_actions_match_the_code():
    suffixes = [a["UUID"].rsplit(".", 1)[1] for a in MANIFEST["Actions"]]
    assert suffixes == list(ACTIONS)
    assert all(a["UUID"].startswith("com.unotakashi.docker.") for a in MANIFEST["Actions"])
    placed = {a["UUID"].rsplit(".", 1)[1]: a["Controllers"] for a in MANIFEST["Actions"]}
    both = ["Keypad", "Knob"]
    assert placed == {"overview": both, "container": both, "control": ["Keypad"]}  # only a key can be held
    assert all(not a["SupportedInMultiActions"] for a in MANIFEST["Actions"])  # a multi action would press by itself
    assert all(not a["UserTitleEnabled"] for a in MANIFEST["Actions"])
    assert all((PLUGIN / a["PropertyInspectorPath"]).exists() for a in MANIFEST["Actions"])


def test_unofficial():
    assert "Not affiliated with Docker, Inc. or MiraBox" in MANIFEST["Description"]
    assert MANIFEST["CodePathWin"] == "docker-plugin.exe" and MANIFEST["CodePathMac"] == "docker-plugin"


def test_the_property_inspector_offers_the_code_s_settings():
    page = (PLUGIN / "propertyInspector" / "index.html").read_text(encoding="utf-8")
    for name, values in (("theme", THEMES), ("operation", OPERATIONS)):
        select = re.search(rf'<select id="{name}".*?</select>', page, re.S)[0]
        assert re.findall(r'<option value="(\w+)"', select) == list(values)
    for shown in re.findall(r'data-actions="([^"]+)"', page):
        assert set(shown.split()) <= set(ACTIONS)
    assert set(re.findall(r'data-setting="(\w+)"', page)) == {f.name for f in fields(Settings)}
    assert 'data-source="containers"' in page and 'src="pi.js"' in page
