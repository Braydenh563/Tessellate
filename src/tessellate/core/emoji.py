"""What counts as one emoji, and as an icon a person picked.

Shared by the map's icons (`core/board_model.py`), a category's icon
(`api/routes_categories.py`) and the folder import, so a value one accepts the
others accept too.
"""

from __future__ import annotations

import re

#: The joiners and selectors an emoji sequence is made of beside its
#: pictographs: the zero-width joiner, the variation selectors and the keycap.
_EMOJI_JOINERS = {0x200D, 0xFE0E, 0xFE0F, 0x20E3}


def is_one_emoji(value: str) -> bool:
    """Whether `value` is one emoji (pictographs and what joins them), not text.

    Short (16 code points covers the longest family or flag sequence), with no ASCII (but a keycap's
    digit, # or *, L-ui-modernisation-1375) and no control, format or private character but the joiners
    an emoji uses: so a label, markup or an invisible run cannot ride in as an "icon". The glyph is drawn
    with `textContent`, so this guards meaning rather than being the only thing between a value and the page."""
    keycap = len(value) == 3 and value[0] in "#*0123456789" and value[1:] == "\ufe0f\u20e3"
    if keycap or not value or len(value) > 16:
        return keycap
    for char in value:
        point = ord(char)
        if point in _EMOJI_JOINERS or 0x1F3FB <= point <= 0x1F3FF or 0xE0020 <= point <= 0xE007F:
            continue
        pictograph = 0x2100 <= point <= 0x2BFF or 0x1F000 <= point <= 0x1FAFF or point in (0xA9, 0xAE, 0x203C, 0x2049, 0x3030, 0x303D, 0x3297, 0x3299)
        #: No control, format or private character lives in these blocks. Python's own table is not asked: it knows
        #: only the emoji of its year, so on 3.11 a face from the app's own picker was refused.
        if not pictograph:
            return False
    return True


#: `ph-` and a Phosphor name: the name becomes a class, so nothing else passes.
_PH_ICON = re.compile(r"ph-[a-z0-9-]{1,36}")


def icon_or_none(value: str) -> str | None:
    """`value` when it is `ph-` and a Phosphor name or one emoji, else None."""
    return value if _PH_ICON.fullmatch(value) or is_one_emoji(value) else None
