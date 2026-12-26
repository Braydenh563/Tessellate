"""Source text: the documents deep audit of 2026-12-12 (L-documents-185..205); each fix is
browser behaviour (a lock timer, a purge, an export pass) driven by hand in a Playwright
sweep, and these hold the wiring that sweep depends on so it cannot quietly come apart.
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._guide import guide

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _js(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_private_spaces_closing_closes_the_open_private_document():
    """L-documents-185: the lock was learned only on the next input, and only notes were re-read."""
    lazy = _js("private-spaces.js")
    # A timeout asks the status once the idle minutes run out, with nobody at the keyboard.
    assert "function arm(" in lazy and 'await status();' in lazy.split("function arm(")[1].split("\n  }\n")[0]
    assert 'document.dispatchEvent(new CustomEvent("private-spaces-closed"));' in lazy
    surface = _js("documents-save.js")
    assert 'document.addEventListener("private-spaces-closed", docPrivateSpacesClosed);' in surface
    body = surface.split("function docPrivateSpacesClosed()")[1].split("\n  }\n")[0]
    assert "showNoDocument();" in body and "loadDocuments();" in body
    assert 'undoStoreClear.purged("document", id)' in body
    # A save refused with 423 is the same moment, not a kept copy of private words.
    assert 'error?.status === 423 && currentDoc?.is_private) return privateSpaces("closed")' in _js("documents-save.js")



def test_a_private_documents_undo_history_never_reaches_indexeddb():
    """L-documents-186: `memorymap-undo` held a private document's text while its space was locked."""
    persist = _js("documents-cm-load.js").split("function docHistoryPersist()")[1].split("\n  }\n")[0]
    assert "if (currentDoc?.is_private) return;" in persist
    assert persist.index("currentDoc?.is_private") < persist.index("undoStorePut(")


def test_a_failed_document_save_is_tried_again():
    """L-documents-187: "Retrying" was said and nothing retried until the next keystroke."""
    save = _js("documents-save.js")
    failure = save.split("function docSaveOnce(")[1].split("\n  }\n")[0]
    assert "docRetrySave(error);" in failure
    retry = save.split("function docRetrySave(")[1].split("\n  }\n")[0]
    assert "error.status < 500" in retry and "setTimeout(docRetryNow" in retry
    assert 'document.addEventListener("server-back", docRetryNow);' in save
    assert 'window.addEventListener("online", docRetryNow);' in save
    up = _js("status-banners.js").split("function noteServerUp()")[1].split("\n}\n")[0]
    assert 'document.dispatchEvent(new Event("server-back"));' in up


def test_a_hidden_comment_says_what_exports_do_and_word_footnotes_it():
    """L-documents-189: the row promised "never shown" while every export carried it, and .docx as raw `%%…%%`."""
    editor = _js("editor.js")
    row = next(line for line in editor.splitlines() if 'id: "comment"' in line)
    assert "never shown" not in row and "a footnote in exports" in row
    export = _js("documents-word.js").split("async function docWordExport(setup = null)")[1].split("\n  }\n")[0]
    assert "docCommentFootnotes(" in export


def test_a_page_break_is_a_page_break_in_word():
    """L-documents-190: `\\newpage` reached the .docx as the paragraph "Page break" (0 `w:br w:type="page"`)."""
    blocks = _js("documents-word.js").split("function docWordBlocks(")[1]
    assert 'el.classList.contains("md-page-break")' in blocks and "new D.PageBreak()" in blocks


def _css(name: str) -> str:
    return re.sub(r"/\*.*?\*/", "", (ROOT / "frontend" / "css" / name).read_text(encoding="utf-8"), flags=re.S)


def test_a_phone_gives_the_title_its_own_row_and_drops_status_facts():
    """L-documents-191: at 390 the title was 55px (four letters) and every status item ended in an ellipsis.
    Measured after: title 221px at 390; the strip reads "6 words", the flag and "1 suggestion" whole."""
    phone = _css("07-whiteboard-misc.css").split("@media (max-width: 599.98px) {")
    assert any(
        "#tab-documents .doc-dock > .doc-dock-identity {\n    flex: 1 0 100%;" in block.split("\n}\n")[0]  # every kind, a diagram too (hub-base merge)
        for block in phone[1:]
    )
    counts = _js("documents-scroll-status.js").split("function renderDocCounts()")[1].split("\n  }\n")[0]
    assert 'fact("chars"' in counts and 'fact("words"' in counts and 'fact("more"' in counts
    lazy = _css("library-lazy.css")
    #: f3521c9b2 split the :is() list into one selector per line to stay under the CSS bucket caps; the rule is the same.
    #: Below 820 now, not 600 (the design pass, 2026-12-22): a tablet's strip was cut the same way.
    assert "@media (max-width: 819.98px) {\n  #doc-counts > .doc-count-chars,\n  #doc-counts > .doc-count-more {" in lazy
    #: An unset goal leaves the strip altogether, at every width (w-dsgn-editor-1222): More's Word goal sets one.
    assert '#doc-word-goal[aria-pressed="false"] {\n  display: none;' in lazy


def test_a_phone_has_a_touch_route_to_find_in_the_document():
    """L-documents-192: at 390 `#doc-find-toggle` was display:none with the formatting bar, and the dock menu
    offered only Replace in every document; Ctrl+F or the palette were the only ways in."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    menu = html.split('id="doc-dock-menu"')[1].split("</details>")[0]
    assert 'class="menu-item doc-dock-menu-item doc-phone-only" type="button" data-click-proxy="doc-find-toggle"' in menu
    assert "Find and replace in the ⋯ menu" in guide("documents-replace")  # the Guide names the route (order 13)
    # A phone opens a document in Read, where the editor and so its panel are hidden.
    find = _js("documents.js").split("function toggleDocFindBar(")[1].split("\n}\n")[0]
    assert 'if (open_ && docView === "rendered") setDocView("live", { persist: false });' in find


def test_the_find_panel_fields_and_buttons_are_whole_targets():
    """L-documents-193: at 390 Next, Previous, All, Replace, Replace all and All documents were 32px high, under 44."""
    lazy = _css("library-lazy.css")
    for selector in (".cm-search .cm-button {", ".cm-search .cm-textfield {"):
        body = lazy.split(f":is(.doc-editor, .note-surface) {selector}")[1].split("}")[0]
        assert "min-block-size: var(--target-min);" in body, selector


def test_exported_html_has_no_app_aria_level_and_one_opening_h1():
    """L-documents-194: the exported file kept the preview's `aria-level="3"` on every `<h1>`, and the app's
    title line stood as a second `<h1>` above a body that opens on its own."""
    clean = _js("documents-export-ops.js").split("docExportClean.rest = (root) => {")[1].split("\n  };\n")[0]
    assert 'if (attribute.name === "aria-level") node.removeAttribute("aria-level");' in clean
    run = _js("documents-export.js").split("async function docExportHtmlRun(")[1].split("\n  }\n")[0]
    assert '!slides && titleLine?.nextElementSibling?.tagName === "H1"' in run


def test_a_menu_pick_that_hides_its_row_puts_focus_somewhere():
    """L-documents-195: focus fell to `<body>` after Delete, Print, Copy app link and opening Extract notes."""
    kind = _js("documents-file-kind.js")
    assert 'document.addEventListener("doc-menu-done", docMenuDone);' in kind and "setTimeout(docMenuDone);" in kind
    ops = _js("documents-export-ops.js")
    for name in ("async function deleteCurrentDocument()", "async function exportDocumentPdf()"):
        assert 'document.dispatchEvent(new Event("doc-menu-done"));' in ops.split(name)[1].split("\n  }\n")[0], name
    opener = _js("chat-attach.js").split("async function openExtractPreview(")[1].split("\n}\n")[0]
    assert '$("extract-close").focus();' in opener


def test_the_slash_code_block_never_leaves_an_open_fence_on_undo():
    """L-documents-197: the / menu wrote "```" and the language step wrote the closing fence, so the first undo
    left an open fence that turned the rest of the page into code. Measured after: undo leaves a closed block."""
    editor = _js("editor.js")
    row = next(line for line in editor.splitlines() if 'id: "codeblock"' in line)
    assert 'editorBlock(t, "```", "", "\\n\\n```", { caretInside: true })' in row
    finish = _js("editor-selection-bar.js").split("function editorFinishFence(")[1].split("\n}\n")[0]
    assert "closed ? word :" in finish


def test_selection_commands_templates_and_table_land_where_typing_starts():
    """L-documents-198: "Comment on this" with nothing selected inserted an empty `%%%%` silently, a / menu
    template left the caret at its end rather than its first blank ("Dear ,"), and Table added a blank
    line above on a line that already had one."""
    annotate = _js("documents-comments.js").split("function docAnnotateSelection(")[1].split("\n  }\n")[0]
    assert 'if (!selected) return toast("Select some text first.", "info");' in annotate
    assert ': "%%%%"' not in annotate
    editor = _js("editor.js")
    templates = editor.split('if (context === "document" && typeof DOC_TEMPLATES !== "undefined") {')[1].split("\n  }\n")[0]
    # A space straight before a comma or a line end is a blank left to fill.
    assert "/ (?=[,\\n])/" in templates and "filled.length, to: filled.length" not in templates
    table = _js("documents-md-actions.js").split('if (action.custom === "table") {')[1].split("return;")[0]
    assert 'value.slice(0, start).endsWith("\\n\\n")' in table


def test_the_document_title_field_holds_what_the_server_keeps():
    """L-documents-200: the audit read a 600-character fill as accepted and the stored 200 as a silent cut. Measured
    on this head (probe r16.js): the field's maxlength is 200, so typing 250 or filling 600 leaves 200 in it, the
    same cap both document routes keep. This holds the two numbers together."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    field = re.search(r'<input id="doc-title"[^>]*>', html, re.S).group(0)
    routes = (ROOT / "src" / "tessellate" / "api" / "routes_documents.py").read_text(encoding="utf-8")
    body = routes.split("class DocumentBody(bounds.NulFree):")[1].split("\n\n")[0]
    patch = routes.split("class DocumentPatch(bounds.NulFree):")[1].split("\n\n")[0]
    cap = re.search(r"title: str = Field\([^)]*max_length=(\d+)\)", body).group(1)
    assert f'maxlength="{cap}"' in field
    assert f"title: bounds.name_of({cap})" in patch


def test_an_empty_slash_menu_clears_the_preview_it_hid():
    """L-documents-199: "No command matches" sat beside the hidden preview of the last row, still in the DOM."""
    preview = _js("editor.js").split("function editorRenderPreview(item) {")[1].split("\n}\n")[0]
    assert "if (!show) return void (pane.replaceChildren(), delete pane.dataset.for);" in preview


def test_a_failed_save_and_a_stopped_voice_are_said_in_whole_sentences():
    """L-documents-202: offline, the save toast read "Can't reach Tessellate. Retrying…. The text is kept on this
    device." beside the banner saying the same; read aloud said "Reading stopped: synthesis-failed."."""
    save = _js("documents-save.js")
    failed = save.split("if (!docSaveFailedSaid) {")[1].split("\n      }\n")[0]
    # The banner is the one message while the server is away; the status bar says the text is kept.
    assert "if (serverUnreachable) {" in save.split("if (!docSaveFailedSaid) {")[0][-500:]
    assert '.replace(/[.…]+$/, "")' in failed and '.replace(/\\.$/, "")' not in failed
    speak = _js("documents-prose-suggest.js").split("function docReadAloudNext() {")[1].split("\n}\n")[0]
    assert "`Reading stopped: ${event.error" not in speak
    assert '"synthesis-failed"' not in speak  # the fallback line covers it; no raw code reaches the toast
    assert "Reading stopped: the voice did not answer." in speak


def test_a_contraction_finding_offers_its_change_and_vim_keys_leave_a_touch_screen():
    """L-documents-203: "Its a shame" came back from Harper as "It's" or "It has" and the row offered only Ignore;
    the Vim keys row was offered on a phone with no keyboard."""
    check = _js("documents-prose-check.js")
    one = check.split("function docProseOneAnswer(")[1].split("\n  }\n")[0]
    # The contraction carries every reading the longer options spell out ("It's" is "It is" and "It has").
    assert "every((other) => other.startsWith(`${stem} `))" in one
    assert "docProseOneAnswer(finding.alternatives)" in check
    lazy = _css("library-lazy.css")
    rule = lazy.split("@media (pointer: coarse) and (hover: none) {\n  #doc-vim-row:not(:has(#doc-vim:checked)) {")[1].split("}")[0]
    assert "display: none;" in rule
    help_text = (ROOT / "src" / "tessellate" / "ai" / "help_topics_core_mid.py").read_text(encoding="utf-8")
    assert "not on a touch screen" in help_text


def test_replace_all_says_how_many_and_the_count_follows_any_input():
    """L-documents-201: after Replace all the count read "No matches" with no number of what changed, and a
    pasted or dropped search (no key event) left the count on the old words."""
    count = _js("documents-find-panel.js").split("function docFindPanel(")[1].split("\n  }\n")[0]
    assert 'tr.isUserEvent("input.replace.all")' in count
    assert "`Replaced ${n} match${n === 1 ? \"\" : \"es\"}`" in count
    # The panel commits its query on input and change, so a paste or a drop (no key event) is read too.
    assert 'dom.addEventListener("input", (event) => event.target.matches?.(".cm-textfield") && (grow(), commit()));' in count
