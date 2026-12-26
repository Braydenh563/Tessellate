"""Source text: the page code under test (script or stylesheet) runs only in a browser and there is no DOM here, so this asserts on its source.

Atlas's aura sits on the masculine figure (L-world-class-413, atlasaura.js).

At the default `auraAt` [31, 46] the aura's centre sat 9px left of the standing
masculine figure's middle in the large view (4.5 to 5.1% of its width, past the
sweep's 4%) and 6.5px left of the hanging one. At [33.5, 46], as the feminine
look's, the standing case read 0.6 to 2.5% over three runs.
"""

import re
from tests._app_js import with_pieces

SRC = with_pieces("atlas.js")


def _look(name: str) -> str:
    start = SRC.index("const ATLAS_LOOKS = {")
    m = re.search(rf"\n  {name}: \{{(.*?)\n  \}},?\n", SRC[start:], re.S)
    assert m, f"the {name} look moved"
    return m.group(1)


def test_both_looks_centre_the_aura_at_the_same_point():
    for look in ("masculine", "feminine"):
        assert re.search(r"\n    auraAt: \[33\.5, 46\],", _look(look)), look


def test_asleep_the_aura_droops_with_the_figure_1039() -> None:
    # L-world-class-1039 (atlasaura): the sleepy hang case sat 4.4 to 5.5% off the figure against a 4% limit in 5 of 5
    # runs; with the 4px droop it passed 4 of 4.
    from pathlib import Path

    css = (Path(__file__).resolve().parents[1] / "frontend/css/characters-lazy.css").read_text()
    assert '[data-atlas-mood="sleepy"] .nm-atlas .atl-aura { translate: 0 4px; }' in css


def test_an_atlas_head_outside_the_companion_tilts_to_the_pointer_731() -> None:
    # L-general-731: the follow rule turned `.nm-eyes` and `.nm-body`; an Atlas mark has no `.nm-body`, so its head never
    # tilted (measured: --nm-lx 1.00 and rotate none). Now the mark turns 6deg at the edge of its reach.
    from pathlib import Path

    css = (Path(__file__).resolve().parents[1] / "frontend/css/characters-lazy.css").read_text()
    assert '.name-mark.nm-atlas:not(#nm-buddy .name-mark) {\n    rotate: calc(var(--nm-lx) * 6deg);' in css
