"""Source text: the gaps are a margin and a stylesheet's home, read here and measured in a browser.

The owner, 2026-12-21, "no vertical gap", on Reminders. Measured at 1440 dark, before to after:
the chips row under the sentence box 4px to 8px (`.qa-chips`), the open More options form under
its summary 0px to 8px (`.reminder-more[open] > .reminder-form`). The autocorrect underline lived
in library-lazy.css, so on Reminders (that bundle never loads there) it was an unstyled button in
the page's flow at y 884, not over the word at y 118 inside the box (110.6 to 146.6)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / "frontend" / "css"


def rule(sheet: str, selector: str) -> str:
    text = (CSS / sheet).read_text(encoding="utf-8")
    at = text.index(selector + " {")
    return text[at : text.index("}", at)]


def test_the_chips_row_keeps_the_form_row_gap_off_its_field() -> None:
    assert "margin-top: var(--space-3);" in rule("quickadd-lazy.css", ".qa-chips")


def test_an_open_more_options_form_keeps_the_row_gap_off_its_summary() -> None:
    assert "margin-top: var(--space-3);" in rule("03-dashboard-widgets.css", ".reminder-more[open] > .reminder-form")


def test_the_autocorrect_underline_is_styled_wherever_autocorrect_runs() -> None:
    # In an eager sheet (index.html links it), so every page that autocorrects has the rule.
    assert "position: fixed;" in rule("01-forms-settings.css", ".autocorrect-mark")
    assert ".autocorrect-mark" not in (CSS / "library-lazy.css").read_text(encoding="utf-8")
    assert 'href="/css/01-forms-settings.css' in (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
