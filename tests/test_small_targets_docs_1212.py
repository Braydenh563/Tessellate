"""Source text: the document editor leftovers and the small targets of 2026-12-12 (L-documents-233..236,
L-chat-523, L-chat-545); each is layout or an editor transaction measured in a Playwright sweep
(numbers in the ledger rows), and these hold the rules that sweep depends on.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
CSS = ROOT / "frontend" / "css"


def _js(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _css(name: str) -> str:
    return (CSS / name).read_text(encoding="utf-8")


def _rule(css: str, selector: str) -> str:
    return css.split(selector + " {")[1].split("}")[0]


def test_the_language_pick_takes_the_block_back_so_one_undo_removes_both():
    """L-documents-233: the pick after Code block was its own undo step (three Ctrl+Z to clear it)."""
    editor = _js("editor.js")
    row = next(line for line in editor.splitlines() if 'id: "codeblock"' in line)
    assert "t.codeBlockStart = {" in row
    finish = _js("editor-selection-bar.js").split("function editorFinishFence(")[1].split("\n}\n")[0]
    assert "editorFinishFence.takeBack(textarea)" in finish
    assert 'editorBlock(textarea, `\\`\\`\\`${word}\\n`, "", "\\n```", { caretInside: true })' in finish
    take = _js("editor-selection-bar.js").split("editorFinishFence.takeBack = ")[1].split("\n};\n")[0]
    assert "CM.commands.undo(textarea.view)" in take and "CM.commands.redo(textarea.view)" in take


def test_find_puts_focus_in_its_field():
    """L-documents-234: opening Find left the focus on the page; the field takes it when the panel is up."""
    toggle = _js("documents.js").split("function toggleDocFindBar(")[1].split("\n}\n")[0]
    assert 'querySelector(".cm-search input[name=search]")' in toggle and ".focus()" in toggle


def test_the_find_panel_wraps_as_a_unit_on_a_phone():
    """L-documents-235: 348 of the editor's 443 px at 390 with the library's panel. The compact panel (owner, 2026-12-20) has
    no Options fold: its tools wrap under the field as one unit, and it floats over the editor instead of taking its height."""
    load = _js("documents-cm-load.js")
    assert 'name: "more"' not in load and "cm-search-folded" not in load
    css = _css("library-lazy.css")
    media = css.split("@media (max-width: 599.98px) {\n  /* Close sits in the field row's corner")[1].split("\n}\n")[0]
    assert "grid-column: 1 / -1;" in media and "flex-wrap: wrap;" in media


def test_a_typed_fence_opens_the_language_menu_but_a_closing_fence_or_a_paste_does_not():
    """L-documents-236: three backticks at a line start never opened the menu (only the / command did)."""
    editor = _js("editor.js")
    #: fenceOpens moved beside editorHandleInput in the lazy editor.js (a boot file setting it threw on load); intent unchanged.
    opens = _js("editor.js").split("editorHandleInput.fenceOpens = ")[1].split("\n};\n")[0]
    assert "typed && editorTokenAt(textarea, \"```\")" in opens and "% 2 === 0" in opens
    handle = editor.split("function editorHandleInput(")[1].split("\n}\n")[0]
    assert 'editorHandleInput.fenceOpens(textarea, typed)) return editorOpenMenu(textarea, "```")' in handle
    assert 'isUserEvent("input.type")' in _js("documents-view.js").split("editorHandleInput(docSurface()")[1].split(";")[0]
    #: Typed, composed and replaced text count; a paste's own input type is not among them.
    assert '/^insert(?:Text|CompositionText|ReplacementText)$/.test(event.inputType)' in _js("editor-boot.js")


def test_small_targets_come_from_the_target_token():
    """L-chat-523 and L-chat-545: persona faces, the licence link, Ask history buttons and web result titles."""
    forms = _css("01-forms-settings.css")
    assert "faces[0]" not in _js("personas-pane.js") and "holder.offsetWidth" in _js("personas-pane.js")
    assert "min-block-size: var(--target-min);" in _rule(_css("settings-controls-lazy.css"), ".model-card-facts a")
    assert "--control-h: max(var(--control-h-lg), var(--target-min));" in _rule(forms, ".ask-history-toolbar")
    assert "max(var(--control-h-dense), var(--target-min))" in _rule(forms, ".icon-btn")
    assert "min-height: var(--target-min);" in _rule(_css("03-dashboard-widgets.css"), ".web-result-title")


def test_the_learned_switches_hold_their_own_bleed():
    """L-chat-523: the rows bleed 9 px each side; the box takes it as padding, so it no longer scrolls sideways."""
    rule = _rule(_css("settings-controls-lazy.css"), "#learned-switches,\n#learned-switches .learned-switch-stack")
    assert "margin-inline: calc(-1 * var(--space-3) - 1px);" in rule
    assert "padding-inline: calc(var(--space-3) + 1px);" in rule
