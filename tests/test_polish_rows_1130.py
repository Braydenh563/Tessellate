"""Source text: layout facts are pixels in a browser, which the sweeps measure, so these pin the CSS and markup that holds them. Pins for the 2026-11-30 polish rows (L-world-class-876, 877, 879; L-general-90, L-world-class-875): each is a measured layout fact kept in CSS or markup."""
from pathlib import Path

from tests._css_paths import FORMER_08, sheets

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "frontend" / "css"


def _css(name: str) -> str:
    return (CSS / name).read_text(encoding="utf-8")


def test_the_voice_hint_and_its_question_mark_share_one_hint_row() -> None:
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    at = html.index('data-help-for="composer-voice-help"')
    # The words moved from the muted hint line to the setting's own label (Settings redesign, 2026-12-21).
    assert 'class="setting-hint-row"' in html[at - 400 : at], "the ? sat on a line of its own at 960x540 at 2x"


def test_the_question_mark_centres_on_the_labels_last_line() -> None:
    css = _css("01-forms-settings.css")
    rule = css[css.index(".setting-hint-row > .graph-help-toggle {") :][:200]
    assert "align-self: flex-end" in rule and "1lh" in rule


def test_the_settings_nav_keeps_a_step_more_than_the_ring_under_its_last_button() -> None:
    css = sheets(*FORMER_08)  # 08-consistency.css was dissolved (UI plan 13b)
    rule = css[css.index(".modal-nav {\n  padding-block") :][:120]
    assert "var(--ring-room) var(--space-2)" in rule, "scroll end rounds down: a ring-sized pad left the focus ring 0.3 to 0.6px short"


def test_over_phone_settings_a_toast_passes_presses_through_except_on_its_own_buttons() -> None:
    css = _css("01-forms-settings.css")
    at = css.index(":root.modal-open #toast-box > .toast {")
    assert "pointer-events: none" in css[at : at + 120]
    assert "#toast-box:not(.is-yielding) > .toast a {\n    pointer-events: auto;" in css


def test_a_nested_menu_level_carries_the_ring_room_up_through_its_group() -> None:
    """Source text: the sweep measures it in a browser (768 dark, no overflow); this pins the rule so a CSS edit cannot drop it."""
    css = _css("02-chat-graph.css")
    at = css.index("@media (max-width: 819.98px), (hover: none) {\n  .action-menu.submenu {")
    block = css[at : at + 1800]
    assert "margin: 0 calc(-1 * var(--ring-room));" in block and "padding: 0 var(--ring-room);" in block
    group = block[block.index(".menu-nested > .menu-group-open"):][:260]
    assert ".wb-menu-section.menu-nested" in group and "margin-inline: calc(-1 * var(--ring-room));" in group, (
        "the group and the section take the ring room in, or the submenu's 4px reads as scrollable overflow"
    )


def test_the_diagram_ask_form_is_a_floor_so_a_44px_send_does_not_leave_it() -> None:
    """Source text: a layout fact only a browser measures (wrapzoom-docs, 768); this pins the floor against a fixed height."""
    css = _css("diagram-lazy.css")
    rule = css[css.index(".search-field.dgm-ai-form {") :][:120]
    assert "min-height: var(--control-h);" in rule and "\n  height: var(--control-h)" not in rule


def test_the_phone_streak_is_a_flame_and_a_number_in_the_one_row_head() -> None:
    """Source text: the head's one-row fit (330px, content at the 40% line) is a measurement; this pins its parts."""
    css = _css("06-timeline-dialogs.css")
    phone = css[css.index("Owner decided 2026-11-30, L-world-class-874.") :][:900]
    assert "display: inline-flex" in phone and "clip-path: inset(50%)" in phone, "the words stay for a reader"
    assert "flex-basis: 100%" not in css[css.index(".timeline-streak {") :][:900], "no line of its own"
    js = (ROOT / "frontend" / "js" / "timeline.js").read_text(encoding="utf-8")
    assert "timeline-streak-icon" in js and "timeline-streak-words" in js
