"""Source text: the notes surface's small pointer targets take one hit-area mechanism, `--target-min` through a pseudo-element overlay (L-general-620).

The live half is `tests/_target_size_live.js` (Select mode and Manage categories at 1440 and 390 are visited there; run by `tests/test_target_size_lint_c559.py`).
"""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def _read(name):
    return (CSS / name).read_text(encoding="utf-8")


def test_the_count_button_takes_the_overlay_with_the_one_formula():
    text = _read("04-chat-dock-appearance.css")
    head = text.index("button.manage-cat-count::after")
    rule = text[head : head + 400]
    assert "max(var(--target-min), 1.5rem)" in rule and rule.count("calc((100% - max(var(--target-min), 1.5rem)) / 2)") == 2


def test_the_select_tick_takes_the_token_on_a_mouse_too():
    text = _read("07-whiteboard-misc.css")
    head = text.index("The Select tick's hit area on a mouse")
    rule = text[head : head + 700]
    assert 'input[type="checkbox"].select-check::before' in rule
    assert "inset: min(0px, calc((100% - var(--target-min)) / 2));" in rule


def test_no_listed_control_hard_codes_a_pixel_hit_size():
    for name, sel in (("04-chat-dock-appearance.css", "button.manage-cat-count"), ("04-chat-dock-appearance.css", "button.manage-cat-count::after")):
        for body in re.findall(re.escape(sel) + r"\s*\{([^}]*)\}", _read(name)):
            assert not re.search(r"(min-)?(width|height)\s*:\s*\d+px", body), (name, sel, body)
