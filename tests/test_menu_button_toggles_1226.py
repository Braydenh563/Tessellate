"""Source text: presses measured in the app. The owner, 2026-12-26: "clicking this meatball button again doesnt close the menu"."""

from pathlib import Path

MARKDOWN = (Path(__file__).parents[1] / "frontend/js/markdown.js").read_text(encoding="utf-8")


def test_a_menu_opened_by_a_button_remembers_its_button():
    opener = MARKDOWN[MARKDOWN.index("function openMenuAtPoint") :]
    opener = opener[: opener.index("\n}\n")]
    assert "pointerMenu.menu = menu" in opener and "pointerMenu.by = pointerMenu.pressed" in opener


def test_a_second_press_of_that_button_is_seen_before_its_own_handler():
    for kind in ("pointerdown", "click"):
        assert f'document.addEventListener("{kind}"' in MARKDOWN[MARKDOWN.index("const pointerMenu") :]
