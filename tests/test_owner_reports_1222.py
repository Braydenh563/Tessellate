"""Source text: every one of these was measured in a browser when it was fixed (CHANGELOG has the numbers).

The owner's reports of 2026-12-22; what is held here is the line that caused each.
"""

import re
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "frontend" / "css"


def _css(name: str) -> str:
    return re.sub(r"/\*.*?\*/", "", (CSS / name).read_text(encoding="utf-8"), flags=re.S)


def _rules(text: str):
    return [(s.strip(), b) for s, b in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", text)]


def test_the_suggestions_grip_holds_its_own_hit_area():
    """"I cant edit the document while the suggestions panel is open and it just stays with my cursor": the
    grip's hit area is an absolute `::after`, and the grip was static, so it covered the whole editor."""
    for path in CSS.glob("*.css"):
        for selector, body in _rules(_css(path.name)):
            if re.search(r"(sidebar-resize|doc-prose-resize)(?![\w-])(?!.*::)", selector):
                assert not re.search(r"position:\s*static", body), (path.name, selector)


def test_a_stacked_suggestion_row_outranks_the_wide_one():
    """"words going onto new lines and looking squished": the narrow layout was in a sheet that loads first."""
    css = _css("library-lazy.css")
    assert css.index("@container doc-prose (max-width: 34rem)") > 0
    assert ".doc-finding-line.doc-finding-line-row {" in css
    assert "@container doc-prose (max-width: 34rem)" not in _css("05-sidebars-themes.css")


def test_the_block_bar_stops_above_back_to_top():
    """"in read mode on documents, sometimes these buttons can clash"."""
    show = frontend_text("documents-callouts.js").split("function docBlockBarShow", 1)[1]
    assert 'document.querySelector("#scroll-top.visible")' in show and "floor - bar.offsetHeight" in show


def test_a_board_card_never_eases_its_transform():
    """"they do this like 360 flip": -1 to 359 degrees eased is a full turn the long way round."""
    for path in CSS.glob("*.css"):
        for selector, body in _rules(_css(path.name)):
            if re.search(r"\.wb-card(?![\w-])", selector):
                for value in re.findall(r"transition(?:-property)?:\s*([^;]+)", body):
                    assert not re.search(r"\b(transform|rotate|all)\b", value), (path.name, selector)


def test_a_clicked_outline_topic_does_not_look_like_a_text_field():
    """"it looks like im editing them each time I press on them in the sidebar"."""
    rules = dict(_rules(_css("library-lazy.css")))
    resting = next(b for s, b in rules.items() if s.endswith("#wb-outline-tree .wb-outline-text:read-only"))
    assert "caret-color: transparent" in resting and "user-select: none" in resting
    assert "outline: none" in rules["#wb-outline-tree.by-pointer .wb-outline-text:read-only:focus"]
    js = frontend_text("whiteboard-map.js")
    # the ring comes back at the first key
    assert 'classList.add("by-pointer")' in js and 'classList.remove("by-pointer")' in js


def test_a_topic_change_that_moves_its_edge_redraws_the_links():
    """"on some mind map node shapes, the links dont match up": the shape menu drew the node and not its links."""
    more = frontend_text("whiteboard-pan-more.js")
    assert not re.search(r"wbMapSetNodeStyle\(node, \{ (shape|icon|font_size|core)", more)
    assert "wbMapSetNodeStyle.look = async" in frontend_text("whiteboard-map-strip.js")


def test_a_contact_forms_buttons_stand_under_its_scroller():
    """"starts at a height which has a scrollbar and cuts off the buttons"."""
    js = frontend_text("contacts.js")
    assert js.count("card.append(body, contactFormActions(") == 2
    assert "max-height: 92dvh" in dict(_rules(_css("popup-anatomy-lazy.css")))[
        ".sheet-card.inbox-card:has(> .space-dialog-actions)"]


def test_the_top_edge_of_a_panel_is_easier_to_catch():
    """"it is hard to adjust panel heights from the top edge on all panels"."""
    js = frontend_text("panel-movable.js")
    over = js.split("panelAdopt.rimOver = (rim, panel, target) => {", 1)[1].split("};", 1)[0]
    assert "? 8 : 0" in over and "? 6 : 12" in over
    assert "t < (r.head || 6)" in js and "< -(r.out || 0)" in js


def test_the_t_chord_works_from_a_box_that_took_the_typing():
    """"on some pages where typing focuses on the text box, 't' navigation doesnt work"."""
    js = frontend_text("type-focus.js")
    for box in ("chat-input", "question"):
        assert f'chatTypeTarget.chord.wire("{box}")' in js
    assert "typingBurst.jump(" in js
    assert "typingBurst.jump = (key) => {" in frontend_text("settings-wiring.js")


def test_the_logo_never_shows_with_a_piece_missing():
    """"the animated logo's top hexagon is gone until it comes from the top right"."""
    css = _css("03-dashboard-widgets.css")
    arrive = css.split("@keyframes emblem-arrive", 1)[1].split("@keyframes", 1)[0]
    assert "opacity" not in arrive.split("\n}\n", 1)[0]
    # and it lands once per place, though a new chat builds its holder again
    assert "emblemState.places[holder.id] ??= {}" in frontend_text("phone-shell.js")


def test_expand_all_does_not_choose_the_jump_rows_tab():
    """"the quick nav selection goes to the last section on what you use even though it is still scrolled to
    the top": an opening section no longer marks its own tab, the scroll place does."""
    js = frontend_text("settings-controls-panes.js")
    follow = js.split("function paneTabsFollow(", 1)[1].split("\n  }\n", 1)[0]
    #: Asked on the document, because the sections leave the pane for the panel and come back.
    assert 'document.addEventListener("toggle", (event) => { if (home().contains(event.target)) later();' in " ".join(follow.split())
    assert "event.target.open) mark(" not in js


def test_ctrl_r_and_f5_reload_the_desktop_window():
    """"no ctrl r to refresh??": pywebview turns the web view's own keys off. Only there (a browser does it
    itself), and last, so a board's Turn 90 degrees and the debugger's F5 keep the key."""
    js = frontend_text("settings-wiring.js")
    body = js.split('window.addEventListener("keydown", (e) => {', 1)[1].split("\n});", 1)[0]
    assert "!window.pywebview || e.defaultPrevented" in body and "location.reload()" in body
    assert 'e.key !== "F5"' in body and 'e.key.toLowerCase() !== "r"' in body
    #: Both lists of fixed keys are drawn from this one table (tests/test_shortcut_words.py).
    assert '["Ctrl R / F5", "Reload the app"]' in frontend_text("shortcut-fixed.js")


def test_the_logs_live_badge_is_a_button_that_pauses():
    """"that live button badge seems clickable for a small popup with a button but it isnt"."""
    html = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    menu = html.split('id="log-live-menu"', 1)[1].split("</details>", 1)[0]
    assert '<summary class="doc-dock-menu-btn log-live-btn"' in menu
    assert 'id="log-live" class="log-live" role="status"' in menu and 'id="log-live-toggle"' in menu
    log = frontend_text("settings-log.js")
    states = set(re.findall(r'setLogLive\("(\w+)"', log))
    table = log.split("const LOG_LIVE_MENU = {", 1)[1].split("};", 1)[0]
    assert states == set(re.findall(r"^\s+(\w+): \[", table, flags=re.M))
    # paused is paused: the browser's own records wait too
    assert 'dataset.state === "paused") return;' in frontend_text("settings-controls-appearance.js")
