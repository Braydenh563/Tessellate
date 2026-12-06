"""L-ui-modernisation-322: no pink patch over the companion's mouth.

The erased calm mouth was filled from the skin either side of it, where the art's blush sits, so a feminine
face with a smile drew a pink band behind the line (15 of 72 pixels in the mouth box at 192 px). It is
filled from the skin above and below now (0 of 72).
"""

from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

from tessellate.core.overlay import faces
from tessellate.core.overlay.sprites import SpriteSet


@pytest.mark.parametrize("look", ["masculine", "feminine"])
@pytest.mark.parametrize("kind", ["smile", "content", "worried", "shy"])
def test_the_mouth_box_has_no_blush_colour(look: str, kind: str) -> None:
    s = SpriteSet(look)
    base = s.frame("stand", 192, False)
    cx, cy, k = faces.head_point(s, "stand", base, False, None)
    mx, my = cx, cy + faces.MOUTH_DOWN * k
    fr = faces.draw(s, "stand", base, False, None, (kind, 3), base)
    a = np.array(Image.frombytes("RGBA", (fr.width, fr.height), fr.bgra, "raw", "BGRa")).astype(int)
    z = a[int(my - 3 * k): int(my + 3 * k), int(mx - 6 * k): int(mx + 6 * k)]
    pink = (z[..., 3] > 150) & (z[..., 0] > z[..., 2] - 12)
    assert int(pink.sum()) == 0
