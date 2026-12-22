"""Owner reports, 2026-10-27: the popup agent's Send button, the graph fold
chevron touching its "?"."""

from __future__ import annotations

from tests._app_js import frontend_text
import re
from pathlib import Path
from tests import _js_scope

ROOT = Path(__file__).resolve().parent.parent


def test_the_popup_agent_has_a_send_button_that_takes_enters_path():
    html = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
    bar = html[html.index('class="command-palette-bar"'):]
    bar = bar[: bar.index("</div>")]
    assert re.search(r'<button[^>]*id="command-palette-send"[^>]*aria-label="Send"', bar)
    js = (ROOT / "frontend/js/palette.js").read_text(encoding="utf-8")
    assert '$("command-palette-send").addEventListener("click", cmdPaletteSend)' in js
    keydown = js[js.index('cmdPaletteInput.addEventListener("keydown"'):]
    assert "cmdPaletteSend();" in keydown[: keydown.index("});")]


def test_the_graph_fold_chevron_stops_a_gap_short_of_the_help_button():
    css = (ROOT / "frontend/css/graph-lazy.css").read_text(encoding="utf-8")
    #: L-ui-modernisation-460 moved the '?' from the summary's end to a slot right after its label, so the
    #: chevron at the end no longer meets it; the gap is now the slot holding the button's full width.
    rule = css[css.index("#graph-options .graph-fold-wrap .fold-help-slot {"):]
    rule = rule[: rule.index("}")]
    assert "width: max(var(--control-h), var(--target-min));" in rule


def test_the_first_answer_ticks_get_started_even_after_leaving_for_the_dashboard():
    """E2E first-run, 2026-10-27: the answer took 2.4 s in CI, the dashboard
    was opened at 0.8 s and drew "1 of 3 done" for good. The badge refresh
    that follows every saved answer redraws the steps on the first one."""
    js = (ROOT / "frontend/js/capture-ask-more.js").read_text(encoding="utf-8")
    #: The function now takes a cache window (`cacheMs`); the tick it must keep is unchanged.
    body = js[js.index("async function loadAskHistoryBadge("):]
    body = body[: body.index("\n}\n")]
    assert "if (stats.total === 1) renderFirstStepsLazy();" in body


def test_words_typed_before_the_palette_loaded_still_ask_for_their_notes():
    """E2E shell, 2026-10-27: Ctrl+K takes keys while app-palette.js loads,
    and the input listener that asks /search for matching notes is attached
    by that file, so the typed words got only the Search everything row."""
    js = _js_scope.unwrapped((ROOT / "frontend/js/app-palette.js").read_text(encoding="utf-8"))
    body = js[js.index("async function openPalette("):]
    body = body[: body.index("\n}\n")]
    assert body.index('paletteAskNotes($("palette-input").value);') > body.index('renderPalette($("palette-input").value);')


def test_a_lasting_toast_steps_aside_for_the_buttons_of_the_section_in_use():
    """E2E first-run, 2026-10-27: at 1280 by 720 the search-by-meaning
    question (kept up until answered) covered the composer's Save, and the
    click landed on the toast for 90 s. A toast without a timer fades for
    the buttons of the focused control's form or section, and the check
    runs again when a toast arrives over a control already focused.
    E2E import, 2026-11-01: an open dialog counts as the section in use (the
    same question covered the import preview's Import press)."""
    js = (ROOT / "frontend/js/status.js").read_text(encoding="utf-8")
    body = js[js.index("function toastYield(target = document.activeElement) {"):]
    body = body[: body.index("\n}\n")]
    #: 2026-12-22: the dialog first, so a section inside one (the Guide's topics) no longer hides the rest of it.
    assert 'const area = ["[role=dialog]", "form, section"].map((s) => target.closest(s)).find(Boolean);' in body
    # INBOX 1548: not the resize grip; bt-compcomp-1109 item 24: nor Settings' own buttons (the toast faded behind them)
    assert 'area?.querySelectorAll("button:not(.panel-grip, #settings-modal *)")' in body
    assert '(area?.role == "dialog" || !el.toastTimer) && work.some(' in body
    #: E2E import, 2026-11-02: the sheet's card re-centred after focus landed, so the
    #: check measured the old place of Import; openSheet runs it again once focus has settled.
    sheet = (ROOT / "frontend/js/phone-shell.js").read_text(encoding="utf-8")
    opener = sheet[sheet.index("function openSheet(") :]
    opener = opener[: opener.index("\n}\n")]
    assert "if (target && document.activeElement === target) break;\n      }\n    }\n" in opener and "    toastYield();\n  }), 1);" in opener
    stack = js[js.index("function toastStack(box, change) {"):]
    assert 'if (box.id === "toast-box") toastYield();' in stack[: stack.index("\n}\n")]


def test_with_nothing_focused_an_open_sheet_is_the_section_in_use():
    """E2E import, 2026-11-02 (both tries, three heads): on CI the focus never
    reached the import preview, so every check met the body and returned
    before measuring; the box had no class at all and the search-by-meaning
    question took the Import press for 90 s. With the body focused, the open
    sheet is the area whose buttons a toast steps aside for (a drive with the
    focus blurred: no class and the press blocked before, is-yielding and the
    press landing after)."""
    js = (ROOT / "frontend/js/status.js").read_text(encoding="utf-8")
    body = js[js.index("function toastYield(target = document.activeElement) {"):]
    body = body[: body.index("\n}\n")]
    fallback = 'if (!target || target === document.body) target = [...document.querySelectorAll("[data-sheet][role=dialog]")].pop() || target;'
    assert fallback in body
    assert body.index(fallback) < body.index("return box?.classList.remove(")


def test_a_connector_drag_never_leaves_the_delete_target_up():
    """INBOX 1405, the owner 2026-10-27: dragging a connector drawn between
    two cards brought up "Drop here to delete" and it stayed until another
    object was clicked. Measured (scratchpad wbtrash.js): before, the target
    and the move gesture were still live after release; after, both clear,
    and a card dropped on the target is still deleted."""
    js = frontend_text("whiteboard.js")
    assert 'd._gesture = d._dragOriginalD == null ? null : wbBeginGesture(() => wbRestoreMove("sketch", d), true);' in js
    net = js[js.index('window.addEventListener("pointerup", () => setTimeout(() => {'):][:160]
    assert "if (wbGesture?.move) wbGesture = null;" in net and "wbTrashHide();" in net


def test_board_thumbnails_are_not_faded_by_the_minimap_card_fill():
    """The owner, 2026-10-27: board and map thumbnails looked paled out on
    the light theme. A stored thumbnail is an element carrying the size class
    `board-minimap-card`, and the minimap's card fill (opacity 0.55) matched
    the whole picture. Measured: thumbnail opacity 0.55 before, 1 after."""
    css = (ROOT / "frontend/css/07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert "rect.board-minimap-card,\n.board-minimap-object {" in css
    assert not re.search(r"(^|[\s,])\.board-minimap-card\s*[{,:]", css, re.M)


def test_the_image_tile_menu_chip_outranks_the_bare_icon_reset():
    """The owner, 2026-10-27: the image tiles' ⋯ could not be seen on the
    light theme. The chip rule of 2026-10-26 lost to the bare-icon reset
    (0,6,1) and drew transparent with a grey glyph. Measured after: panel at
    80% with blur, ink glyph, in both themes; glass off drops the blur."""
    css = (ROOT / "frontend/css/library-lazy.css").read_text(encoding="utf-8")
    sel = '.library-image-tile .library-image-actions > .menu-wrap > button.ghost.icon-only:not(.active):not([aria-pressed="true"]):not([aria-expanded="true"]):not(:hover):not(:focus-visible) {'
    body = css[css.index(sel):]
    body = body[: body.index("}")]
    assert "color: var(--ink);" in body and "background: var(--modal-bg);" in body
    assert "backdrop-filter" not in body
    #: Glass only while the glass look is on (the owner, 2026-10-27).
    glass = css[css.index(':root:not([data-glass="off"]) ' + sel):]
    assert "backdrop-filter: var(--glass-filter-clear);" in glass[: glass.index("}")]
    off = (ROOT / "frontend/css/03-dashboard-widgets.css").read_text(encoding="utf-8")
    assert ':root[data-glass="off"] .library-image-tile .library-image-actions > .menu-wrap > button.ghost,' in off


def test_the_image_tile_menu_chip_keeps_a_solid_fill_and_an_edge_in_every_lit_state():
    """The owner, 2026-10-27, dark theme: on a white picture the chip's open
    state drew a pale lavender square with the light glyph lost in it, because
    the generic kebab tint (accent at 16%, translucent) let the picture show
    through. Measured with a white and a black PNG: glyph to fill 1.05 (dark,
    white picture) and 1.16 (light, black picture); the light chip's hover was
    white on white (1.0). Hover, focus, open and pressed now take an opaque
    panel fill, the ink glyph and a two-tone edge (ink border, panel ring)."""
    css = (ROOT / "frontend/css/library-lazy.css").read_text(encoding="utf-8")
    head = ".library-image-tile .library-image-actions > .menu-wrap > button.ghost.icon-only"
    start = css.index(f"{head}:hover,")
    block = css[start : css.index("}", start)]
    for state in (":hover", ":focus-visible", '[aria-expanded="true"]', ".active", '[aria-pressed="true"]'):
        assert f"{head}{state}" in block, state
    assert "background: var(--modal-bg-opaque);" in block
    assert "color: var(--ink);" in block and "border-color: var(--ink);" in block
    assert "box-shadow: 0 0 0 1px var(--modal-bg-opaque);" in block
    assert "rgba(" not in block and "#" not in block
    #: Open or pressed is still opaque: the accent mixes into the opaque panel.
    tint = css[css.rindex(f'{head}[aria-expanded="true"],\n{head}.active,\n{head}[aria-pressed="true"] {{\n'):]
    assert "color-mix(in srgb, var(--accent) 22%, var(--modal-bg-opaque))" in tint[: tint.index("}")]
    #: The rest rules step aside for the lit states instead of outranking them.
    assert css.count(":not(:hover):not(:focus-visible) {") >= 2


def test_the_guide_leads_with_how_to_change_not_what_changed():
    """The owner, 2026-10-27: "How do I change the widgets?" answered with the
    Dashboard's 134-word inventory, which says "what changed" and "edited",
    over the sentence that says how. A past form of the doing asked
    describes; it does not instruct."""
    from tessellate.ai import composer, help_chat

    q = "How do I change the widgets?"
    line, _ = composer.help_line(q, help_chat.topics_for(q, "dashboard"))
    assert line.startswith("Customise, beside the search box, has Edit layout and Widgets")


def test_opening_the_guide_never_closes_it():
    """The owner, 2026-10-27: a starter chip pressed inside the open Guide
    ("How do I change the widgets?") shut the panel, since `openHelpChat`
    had become a toggle and the chip opens before it asks. Measured
    (scratchpad guidechip.js): after, the panel stays with the answer, and
    the status button still opens and closes it."""
    js = (ROOT / "frontend/js/help-chat.js").read_text(encoding="utf-8")
    body = js[js.index("function openHelpChat() {"):]
    body = body[: body.index("helpChatHome = {")]
    assert "if (document.querySelector('[data-sheet=\"guide\"]')) return null;" in body
    assert "helpChatSheetClose" not in body
    toggle = js[js.index("function toggleHelpChat() {"):]
    assert "helpChatSheetClose?.();" in toggle[: toggle.index("\n}\n")]
    wiring = (ROOT / "frontend/js/wiring.js").read_text(encoding="utf-8")
    assert '$("status-guide")?.addEventListener("click", () => {\n  toggleHelpChat();' in wiring


def test_the_guide_never_leads_with_a_whole_long_sentence():
    """INBOX 1406: "how do I see what changed" led with the Dashboard's
    134-word inventory. A lead is short: the Dashboard's first sentence is
    split, and any other sentence over 40 words leads with its best clause
    (the `;` clauses outside brackets), capitalised and ended."""
    from tessellate.ai import composer, help_chat

    for q, tab in (
        ("How do I see what changed?", "dashboard"),
        ("how do I see my streak", "dashboard"),
        ("how do I see the week digest", "dashboard"),
    ):
        line, topic = composer.help_line(q, help_chat.topics_for(q, tab))
        assert topic == "dashboard" and len(line.split()) <= 40, (q, line)
    q = "how do I see what changed"
    line, _ = composer.help_line(q, help_chat.topics_for(q, "dashboard"))
    assert "what changed since yesterday" in line
    #: Other questions that drew a long sentence: the voice topic's 45-word
    #: opener, and the slash commands, a 213-word list ended on "/".
    q = "how do I use voice"
    line, topic = composer.help_line(q, help_chat.topics_for(q, "notes"))
    assert topic == "voice" and len(line.split()) <= 40, line
    q = "how do I list my pinned notes with a slash command"
    line, topic = composer.help_line(q, help_chat.topics_for(q, "notes"))
    assert topic == "slash-commands" and line.startswith("/pinned"), line


def test_a_long_sentence_leads_with_the_clause_that_answers():
    from tessellate.ai import composer

    long = (
        "The panel has a tidy lead about layout and colour and other things that nobody asked about, "
        "with a great many words in it to run past the budget of forty words in all, and then some more; "
        "press Ctrl+K to open the palette from anywhere in the app; "
        "the rest of the sentence rambles on about unrelated features of the panel for a good while longer."
    )
    line, _ = composer.help_line("how do I open the palette", [{"id": "panel", "body": long}])
    assert line == "Press Ctrl+K to open the palette from anywhere in the app."
    short = "Press Ctrl+K to open the palette; Esc closes it again."
    line, _ = composer.help_line("how do I open the palette", [{"id": "panel", "body": short}])
    assert line == short


def test_a_clause_split_ignores_semicolons_in_brackets():
    from tessellate.ai import composer_help

    text = (
        "Pick a subject (a topic you keep writing about; a busy week; anything else you like to see) "
        "and the list narrows to it, which is useful when a great many notes pile up over the months and years; "
        "clear the filter to see every note again, whatever the subject was, in the order you wrote them."
    )
    clauses = composer_help._clauses(text)
    assert len(clauses) == 2 and clauses[0].count(";") == 2


def test_a_sheet_focused_by_itself_still_measures_the_toasts():
    """E2E import, 2026-11-02 (fifth head, new evidence): the first press met the
    import card itself ("intercepts pointer events"), then the search-by-meaning
    toast: the card moved after the focusin check. With focus already inside,
    openSheet returned before its settled re-measure, so nothing measured Import
    where it ended up. The re-measure runs whichever way the focus arrived."""
    js = (ROOT / "frontend/js/phone-shell.js").read_text(encoding="utf-8")
    tail = js[js.index("afterFrames(() => setTimeout(() => {\n    if (!card.isConnected"):]
    tail = tail[: tail.index("}), 1);")]
    assert "card.contains(document.activeElement)) return" not in tail
    assert tail.rstrip().endswith("toastYield();")


def test_a_sheet_re_measures_the_toasts_when_its_card_changes_size():
    """E2E import, 2026-11-02 (CI probe 5325529): a toastYield call just before
    the press yielded correctly on CI, yet without it the box had no class. The
    preview fills in after the sheet opens and moves Import after every earlier
    check, so the card's size changes re-measure."""
    js = (ROOT / "frontend/js/phone-shell.js").read_text(encoding="utf-8")
    opener = js[js.index("function openSheet(") :]
    opener = opener[: opener.index("\n}\n")]
    assert "new ResizeObserver(" in opener
    assert "afterFrames(() => toastYield())" in opener
    assert "toastRefit.observe(card);" in opener
