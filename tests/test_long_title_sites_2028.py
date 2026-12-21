"""Source text: the sites are titles in code no test drives. L-ui-modernisation-2028: titles the ratchet's patterns (test_ui_recipes) cannot see, shortened one by one."""
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def _text(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_the_ocr_box_toggle_keeps_its_reason_off_the_title():
    text = _text("library-ocr-regions.js")
    assert '["Draw a box around each block", ""]' in text and '["This reading has no page positions",' in text
    assert "boxToggle.dataset.why" in text
    assert "button.dataset.why" in _text("library-ocr-edit.js")


def test_the_describe_button_title_is_a_name():
    text = _text("library-ocr-pages.js")
    for words in ("Describe with the vision model", "Describe figures, charts and diagrams"):
        assert f'"{words}"' in text and len(words) <= 40


def test_the_filing_menu_names_the_category_in_its_description():
    text = _text("entry-card.js")
    assert 'title: "Stop filing; keep its category", description: `It stays in “${entry.category}”`' in text
