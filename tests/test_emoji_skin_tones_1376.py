"""Source text: the picker's skin tone rule and its control, run in node over the vendored table.

L-ui-modernisation-1376: the picker had no skin tone. A row's `tones` is 1 when
the tone goes after the first code point (replacing a variation selector), or
the five glyphs when it does not; `iconPickerState.toned` must give, for every
toned emoji, exactly the glyph Unicode lists (checked against the build
script's rule, which was checked against emojibase's own skins).
"""

import importlib.util
import shutil
from pathlib import Path

import pytest
from tests import _icon_picker_node as node

ROOT = Path(__file__).resolve().parents[1]
PICKER = node.JS
CSS = (ROOT / "frontend" / "css" / "icon-picker.css").read_text(encoding="utf-8")

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _build():
    spec = importlib.util.spec_from_file_location("build_emoji_data", ROOT / "scripts" / "build_emoji_data.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_toned_emoji_gets_unicodes_glyph_in_each_tone() -> None:
    rows = node.run(
        "iconPickerState.data.groups.flatMap((g) => g.items).filter((r) => r[4])"
        ".map((r) => [r[0], r[4], [0, 1, 2, 3, 4, 5].map((t) => iconPickerState.toned(r[0], r[4], t))])"
    )
    build = _build()
    assert len(rows) >= 300, len(rows)
    for glyph, tones, got in rows:
        want = [glyph] + (tones if isinstance(tones, list) else [build.toned(glyph, t) for t in build.TONES])
        assert got == want, (glyph, got, want)
    #: The thumbs up, a hand with a variation selector and two people holding hands all tone.
    assert any(r[0] == "\U0001F44D" for r in rows) and any(isinstance(r[1], list) for r in rows)


def test_a_tile_without_tones_is_left_alone() -> None:
    assert node.run("iconPickerState.toned('\\u{1F600}', null, 3)") == "\U0001F600"


def test_the_tone_is_a_remembered_radio_group_on_the_emoji_tab() -> None:
    assert 'tones.setAttribute("role", "radiogroup")' in PICKER and 'b.setAttribute("role", "radio")' in PICKER
    assert 'const ICON_PICKER_TONE_KEY = "icon-picker-tone";' in PICKER and "prefs.set(ICON_PICKER_TONE_KEY" in PICKER
    assert 'tones.hidden = current !== "emoji";' in PICKER
    #: A picked emoji carries the tone; a recent one is kept as picked.
    assert "value: iconPickerState.toned(choice.value, choice.tones, tone)" in PICKER
    assert ".icon-picker-tone[aria-checked=\"true\"]" in CSS and ".icon-picker-tones[hidden]" in CSS
