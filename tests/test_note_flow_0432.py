"""The note flow as a person drives it (INBOX 432).

Each test pins one defect measured in Chromium on 2026-10-03:

* Ctrl+Enter in the capture box saved nothing once the editor view was
  mounted over the textarea (the textarea's own listener stopped hearing
  keys), and the edit form had no chord at all.
* After a save the focus stayed on the Save button, so "keep writing" typed
  into nothing.
* A note nothing could file said "Filed under Uncategorised (0% sure)", read
  twice (the composer's line and a toast), with no way to pick a category.
* A single note's category could only be changed by dragging its chip or
  opening the whole edit form; the card's menu had no Move.
"""

import re
import time
from pathlib import Path
from tests._js_scope import unwrapped

from tessellate.entry import filing_background
from tests._app_js import documents_text, with_pieces
from tests import _js_scope
from tests._app_js import frontend_text
from tests._css_paths import sheets
from tests._js_run import function, run
from tests._wait import Patience

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"


def _read(name: str) -> str:
    text = (FRONTEND / ("js/" + name if name.endswith(".js") else name)).read_text(encoding="utf-8")
    #: Only the files wrapped for L-world-class-921 are read as they were before the wrap.
    return _js_scope.unwrapped(text) if name in {"entry-card.js", "tag-manager.js", "notes-rail-spy.js", "note-edit-panels.js", "note-edit-kept.js"} else text


def _function(source: str, name: str) -> str:
    start = re.search(rf"^(?:async )?function {name}\(", source, re.M)
    assert start, f"{name} not found"
    rest = source[start.end():]
    end = re.search(r"^}", rest, re.M)
    return rest[: end.start()]


def _wait_settled(client, entry_id, timeout=10.0):
    patience = Patience(timeout)
    while patience.left():
        status = client.get(f"/entries/{entry_id}/filing").json()
        if status["filing_state"] != "pending":
            return status
        time.sleep(0.05)
    return status


def test_a_note_nothing_could_file_says_so(client, monkeypatch):
    monkeypatch.setattr(filing_background, "_file_entry_now", lambda *a, **k: ("Uncategorised", 0, "none"))
    created = client.post("/entries", json={"content": "buy milk", "defer_filing": True}).json()
    status = _wait_settled(client, created["id"])
    assert status["filed_by"] == "none"
    assert status["category"] == "Uncategorised"


def test_a_note_the_model_filed_says_ai(client, monkeypatch):
    monkeypatch.setattr(filing_background, "_file_entry_now", lambda *a, **k: ("Groceries", 82, "llm"))
    created = client.post("/entries", json={"content": "buy milk", "defer_filing": True}).json()
    status = _wait_settled(client, created["id"])
    assert status["filed_by"] == "ai"
    assert status["category"] == "Groceries"


def test_a_note_filed_by_the_person_says_user(client):
    created = client.post("/entries", json={"content": "buy milk", "category": "Errands"}).json()
    assert client.get(f"/entries/{created['id']}/filing").json()["filed_by"] == "user"


#: A page whose unknown names answer to any read or call, and elements that keep their listeners.
PAGE_STANDS = r"""
const anything = new Proxy(function () {}, {
  get: (_, key) => (key === Symbol.toPrimitive ? () => ""
    : key === Symbol.iterator ? () => [][Symbol.iterator]() : key === "then" ? undefined : anything),
  apply: () => anything, construct: () => anything,
});
const element = () => {
  const on = {};
  const own = {
    addEventListener: (type, fn) => (on[type] ||= []).push(fn),
    dispatchEvent: (event) => (on[event.type] || []).forEach((fn) => fn(event)),
    [Symbol.toPrimitive]: () => "",
  };
  return new Proxy(own, { get: (t, key) => (key in t ? t[key] : anything), set: (t, key, value) => ((t[key] = value), true) });
};
const own = {};
const scope = new Proxy(own, {
  has: () => true,
  get: (_, key) => (key === Symbol.unscopables ? undefined : key in own ? own[key] : key in globalThis ? globalThis[key] : anything),
});
own.KeyboardEvent = class {
  constructor(type, init) { Object.assign(this, { type, defaultPrevented: false }, init); }
  preventDefault() { this.defaultPrevented = true; }
};
"""


def test_ctrl_enter_reaches_the_box_under_the_editor():
    #: The editor's own keymap forwards the chord to the box under it, where the real wiring hears it: the capture
    #: form's fields, and the textarea of an edit form drawn by `renderEditForm`. All in node.
    wiring = (FRONTEND / "js" / "settings-wiring.js").read_text(encoding="utf-8")
    source = "\n".join([wiring, function("documents-wiring.js", "noteSurfaceKeymap"), function("note-edit-panels.js", "renderEditForm")])
    #: What `renderEditForm` keeps on itself, outside its body.
    kept = "once: (fn) => fn, current: () => {}, categorySelect: () => element(), chipsHost: () => element()"
    kept += ", margin: () => ({ marginBtn: element(), marginHost: element() })"
    loaded = f"Object.assign(renderEditForm, {{ {kept} }}); globalThis.page = {{ noteSurfaceKeymap, renderEditForm }};"
    seen = run(f"with (scope) {{\n{source}\n{loaded} }}", PAGE_STANDS + r"""
    const ids = {}, made = [], saved = [];
    own.$ = (id) => (ids[id] ||= Object.assign(element(), { value: "" }));
    own.document = element();
    own.document.createElement = () => (made.push(element()), made.at(-1));
    own.onSurface = (_, wire) => wire();
    own.HTMLElement = class {};
    own.localStorage = { getItem: () => null, setItem: () => {}, removeItem: () => {} };
    own.saveEntry = () => saved.push("capture");
    own.smallButton = (label) => Object.assign(element(), { click: () => saved.push(label) });
    own.restoreKeptNoteEdit = () => null;
    own.noteFormParts = (content) => ({ title: "", body: content });
    """, """
    const chord = (host, platform) => {
      own.navigator = { platform };
      saved.length = 0;
      const taken = page.noteSurfaceKeymap(host).find((k) => k.key === "Mod-Enter").run();
      return [taken, [...saved]];
    };
    const plain = (host) => { saved.length = 0; host.dispatchEvent(new own.KeyboardEvent("keydown", { key: "Enter" })); return [...saved]; };
    const capture = ["entry-title", "entry-content", "entry-tags"].map((id) => chord(own.$(id), "Linux x86_64"));
    const mac = chord(own.$("entry-content"), "MacIntel");
    page.renderEditForm(element(), { id: 1, content: "Body", tags: [] });
    const edit = made.find((el) => el.id === "entry-edit-content");
    return { capture, mac, edit: chord(edit, "Linux x86_64"), editMac: chord(edit, "MacIntel"), plain: [plain(own.$("entry-content")), plain(edit)] };
    """)
    captured, edited = [True, ["capture"]], [True, ["Save changes"]]
    assert seen == {"capture": [captured] * 3, "mac": captured, "edit": edited, "editMac": edited, "plain": [[], []]}


def test_the_filing_outcome_is_said_once_and_never_as_zero_percent():
    capture = _read("capture-save.js")
    watch = _function(capture, "watchFiling")
    assert "settleCaptureStatus(status)" in watch and "!shown" in watch
    outcome = _function(capture, "filingOutcomeText")
    assert 'filed_by === "none"' in outcome
    # Intent moved (the owner, 2026-12-22, L-general-3201): no confidence is quoted at all; an unsure filing says to check it.
    assert "ai_confidence" not in outcome and "status.filing_check" in capture
    # Unfiled offers a category, not a jump.
    assert "chooseNoteCategory" in watch and "chooseNoteCategory" in _function(capture, "settleCaptureStatus")
    # The line knows which note it is about.
    assert "status.dataset.entryId" in _function(capture, "saveEntry")


def test_one_note_moves_from_its_chip_and_its_menu():
    # In the lazy categories piece, reached from boot code through app.js's
    # LAZY_ENTRY_POINTS.
    assert "function chooseNoteCategory(" in _js_scope.unwrapped(_read("categories-panel.js"))
    assert '"chooseNoteCategory"' in _read("app.js")
    cards = (_read("note-cards.js") + _read("entry-card.js"))
    chip_block = cards[cards.index('const categoryEl = chip("", "category")'):][:3200]
    # INBOX 447 (5): the chip opens a menu (chip-menus.js), whose second row is the move.
    assert "openCategoryChipMenu(categoryEl, entry)" in chip_block
    assert "chooseNoteCategory([entry.id], name)" in _read("chip-menus.js")
    assert 'setAttribute("role", "button")' in chip_block
    assert "Move to category" in unwrapped(_read("entry-menu.js"))


def test_the_batch_move_lists_empty_categories():
    batch = _function(_read("skills.js"), "fillBatchCategories")
    assert "categoryMeta.keys()" in batch


# --- the list and the sidebar (the second audit, 2026-10-03) ---------------


def test_an_open_edit_keeps_its_text_through_a_redraw():
    form = _function(_read("note-edit-panels.js"), "renderEditForm")
    #: The kept-draft read moved into its own helper with the stored edit (L-general-461, b52b4bed6); the same-note check rides along.
    assert "restoreKeptNoteEdit(entry, closeNoteForm)" in form
    assert "noteFormDraft.id === entry.id" in _function(_read("note-edit-kept.js"), "restoreKeptNoteEdit")
    assert "draft ? draft.content :" in form and "draft ? draft.title :" in form
    # The title is its own field and goes back on as the leading heading.
    #: Under the note's property block, held aside while editing (meetings-644).
    assert "const typed = textarea.value.trim();" in form
    assert "parts.block : \"\") + withTitle(typed, titleInput.value)" in form
    # Cleared only on purpose: Save and Cancel (closeNoteForm).
    assert "renderEditForm.saved(entry.id, answer)" in form
    assert "noteFormDraft = null" in _function(_read("note-edit-panels.js"), "closeNoteForm")


def test_leaving_a_changed_form_asks_and_an_empty_one_is_refused():
    form = _function(_read("note-edit-panels.js"), "renderEditForm")
    assert 'event.key !== "Escape"' in form and "noteFormMayClose()" in form
    assert "A note needs some text" in form
    assert "noteFormMayClose(" in _function(frontend_text("notes-lazy.js"), "openNoteEditor")
    # Every edit entry point goes through the guard.
    for name in ("entry-card.js", "entry-menu.js", "answer-tools.js"):
        source = _read(name)
        assert "openNoteEditor(" in source, name
        assert not re.search(r"editingId = (entry|item|copy)\.id;\s*\n\s*renderEntries\(\)", source), name


def test_a_selection_is_of_what_is_on_screen():
    render = _function(frontend_text("notes-list.js"), "renderEntries")
    assert "selectedIds.delete(id)" in render
    assert 'prefs.get("activeTab", null) === "notes"' in render


def test_batch_tag_splits_on_commas_and_can_be_undone():
    #: INBOX 447 (4): the bar's Tags button opens the bulk dialog, whose one action is one `POST /tags/bulk` with one
    #: Undo. The bar's action, the dialog's submit and both ways back run in node; the route is test_tag_manager_routes.
    source = "\n".join(
        [function("skills.js", "batchTag")]
        + [function("tag-manager.js", name) for name in ("openBulkTags", "tagChangeSheet", "runTagEdit")]
    )
    stands = r"""
    const made = [], posted = [], undos = [], settled = [];
    let toastUndo, closed = 0;
    const node = (tag) => ({
      tag, value: "", checked: false, dataset: {}, on: {}, append() {}, appendChild() {},
      addEventListener(type, fn) { this.on[type] = fn; },
    });
    const document = { createElement: (tag) => (made.push(node(tag)), made.at(-1)) };
    const openSheet = ({ build }) => build(node("card"), () => closed++);
    const smallButton = () => node("button"), setBusy = () => {}, setTimeout = () => 0, selectMode = false, exitSelectMode = () => {};
    const batchSelection = () => [4, 7], allEntries = [{ id: 4, tags: ["old"] }, { id: 7, tags: [] }];
    const compareCategoryNames = (a, b) => a.localeCompare(b), tagNotesWord = (n) => `${n} notes`, nounCount = tagNotesWord;
    const tagNamesWords = (tags) => tags.join(" and ");
    const answer = { changed: 2, before: ["as it was"], library: ["files"] };
    const apiJson = async (path, options) => (posted.push([path, JSON.parse(options.body)]), answer);
    const lazyScript = async () => {}, savedWords = { line: () => "", read: async () => {} };
    const refreshAfterTagEdit = async () => {}, retargetTagFilter = () => {};
    const pushUndo = (label, undo, redo) => { undos.push({ label, undo, redo }); return label; };
    const toast = () => {}, toastAction = (words, label, press) => (toastUndo = { words, label, press }), settleUndoFromToast = (a) => settled.push(a);
    """
    seen = run(source, stands, """
    batchTag();
    made.find((el) => el.type === "text").value = " work, #home ,work, ";
    made.find((el) => el.type === "checkbox").checked = true;
    await made.find((el) => el.tag === "form").on.submit({ preventDefault() {} });
    const sent = posted.splice(0);
    await undos[0].undo();
    const fromKeys = posted.splice(0);
    await toastUndo.press();
    return { sent, undos: undos.map((u) => u.label), toast: [toastUndo.words, toastUndo.label], fromKeys, fromToast: posted, settled, closed };
    """)
    restore = [["/tags/restore", {"notes": ["as it was"], "library": ["files"]}]]
    said = "Added work and home; removed old"
    assert seen == {
        "sent": [["/tags/bulk", {"ids": [4, 7], "add": ["work", "home"], "remove": ["old"]}]],
        "undos": [said], "toast": [f"{said} (2 notes).", "Undo"], "fromKeys": restore, "fromToast": restore, "settled": [said], "closed": 1,
    }


def test_a_to_z_sorts_by_the_name_a_card_shows():
    notes = frontend_text("notes-list.js")
    assert "noteSortName(a).localeCompare(noteSortName(b), undefined, { numeric: true" in _function(notes, "sortEntries")
    wiring = _read("settings-wiring.js")
    assert 'prefs.set("notes-sort", noteSort)' in wiring


def test_the_sidebar_lights_one_row_lists_every_category_and_takes_the_keyboard():
    notes = _read("notes-list.js") + _read("notes-list-view.js") + _read("notes-list-load.js") + _read("notes-sidebar.js")
    side = _function(notes, "drawSidebar")
    assert "!draftsOnly && !favouritesOnly" in side
    assert "categoryMeta.keys()" in side
    assert "compareCategoryNames" in side and "].sort()" not in side
    #: The row builders (`addRow` here, `filterRow` and `sheetRow` split out as `drawSidebar.*`) each wire the keys.
    assert _read("notes-sidebar.js").count("wireSidebarRowKeys(") >= 3
    assert 'setAttribute("aria-current", "true")' in _function(notes, "markSidebarRowCurrent")
    assert "categoryMeta.keys()" in _function(notes, "fillCategoryOptions")
    # The bigger of two same-named categories (two spaces) is the one kept.
    assert "if (!categoryMeta.has(row.name))" in _function(notes, "loadCategories")


def test_tags_filter_from_a_chip_and_from_the_box():
    notes = frontend_text("notes-list.js")
    parse = _function(notes, "parseNoteQuery")
    assert 'lower.startsWith("#")' in parse and "before|after" in parse and 'startsWith("title:")' in parse
    match = _function(notes, "matchesSearch")
    assert 'tag === t || tag.startsWith(`${t}/`)' in match
    assert 'flag === "draft"' in match
    cards = (_read("note-cards.js") + _read("entry-card.js"))
    assert "filterNotesByTag(tag)" in cards
    assert "filterNotesByTag(tag)" in frontend_text("dashboard.js")


def test_the_rail_follows_the_note_being_read():
    """INBOX 432 kept the rail shut until a note was opened; INBOX 571 (the
    owner: "what constitutes opening a note if I can see a whole note in the
    notes section") replaced that: a card chosen by hand is the subject, and
    otherwise the card in view as the list scrolls (notes-rail-spy.js)."""
    notes = frontend_text("notes-list.js") + _read("notes-wire.js")
    focus = notes[notes.index('list.addEventListener("focusin", (event) =>'):]
    focus = focus[: focus.index("\n  });\n")]
    assert "if (notesRailId == null) return;" not in focus
    assert 'ensureModule("notesRail")' in notes
    spy = _read("notes-rail-spy.js")
    assert "new IntersectionObserver(" in spy and "NOTES_SPY_SETTLE_MS = 150" in spy
    assert "notesSpyPin" in spy and "window.innerHeight" in spy, "a hand-picked card holds until a viewport out of sight"
    assert 'classList.add("rail-subject")' in spy
    toggle = notes[notes.index("function syncNotesRailToggle("):]
    assert "Connections beside the note you're reading" in toggle[: toggle.index("\n}\n")]
    assert "when you open one" not in notes, "546's toast goes: there is always a subject"


def test_category_rename_and_merge_can_be_undone_and_redraw_the_panel():
    panel = _js_scope.unwrapped(_read("categories-panel.js"))
    rename = _function(panel, "renameCategory")
    assert "offerCategoryUndo(" in rename and "refreshAfterCategoryChange()" in rename
    assert 'confirmLabel: "Merge"' in rename
    chooser = _function(panel, "chooseCategorySheet")
    assert 'metas.push({ name: "Uncategorised"' in chooser
    assert ".sheet-close" in _function(panel, "showCategoryNotes")


def test_archive_and_duplicate_behave():
    menus = unwrapped(_read("entry-menu.js"))
    archive = menus[menus.index('label: "ph:archive Archive"'):][:1200]
    assert "pushUndo(" in archive
    # One Duplicate for the Notes card and the Library row (L-general-1897): the menu item calls it.
    assert "fillEntryMenu.duplicate(" in menus[menus.index('label: "ph:copy Duplicate"'):][:1500]
    duplicate = menus[menus.index("fillEntryMenu.duplicate = "):][:1500]
    assert "(copy)" in duplicate and "title:" not in duplicate.split("body: JSON.stringify(")[1][:400]


def test_recently_edited_sort_copy_link_and_list_keys():
    notes = frontend_text("notes-list.js") + _read("notes-wire.js")
    assert "edited: (a, b) => noteEditedTime(b) - noteEditedTime(a)" in _function(notes, "sortEntries")
    assert '<option value="edited">Recently edited</option>' in (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    keys = _function(notes, "initEntryListKeyboardNav")
    for key in ('"Home"', '"End"', '"Delete"', '"F2"'):
        assert key in keys, key
    assert "binNoteWithUndo(entry)" in keys
    assert "Copy wiki link" in unwrapped(_read("entry-menu.js")) and "appLinkMenuItem(\"note\"" in unwrapped(_read("entry-menu.js"))


def test_the_notes_chrome_says_less():
    # The space chip only when the notes in view span spaces.
    cards = (_read("note-cards.js") + _read("entry-card.js"))
    assert "spacesCache.length > 1 && notesSpanSpaces()" in cards
    # Housekeeping does not open the activity panel or toast its finish.
    status = frontend_text("status.js")
    assert 'const QUIET_TASK_KINDS = new Set([\n  "job-warm-filing", "job-file-entry", "filing-late",' in status
    # Start-up upkeep too: the search model's load opened the panel on every
    # login (INBOX 653).
    for kind in ("embeddings", "embedding-model", "reindex", "job-caption"):
        assert f'"{kind}"' in status.split("const QUIET_TASK_KINDS", 1)[1].split("]);", 1)[0], kind
    # No background job opens it any more, quiet or not: the status bar names a running one.
    assert "openPanelForRun" not in _read("status-tasks.js")
    assert 'if (run.kind === "job") return false;' in _read("agent-activity.js")
    # The sidebar fold is remembered and its peek icon is a pin.
    sheets = frontend_text("sheets-selects.js")
    assert "sidebarCollapsed:${aside.id}" in sheets and "ph-push-pin icon-peek" in sheets
    css = (ROOT / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
    #: C43 moved the scroller: the list no longer scrolls inside the sidebar's
    #: own scroller (two bars, cut mid-row); the sidebar does, head sticky.
    assert "#sidebar #category-list {\n    max-height:" not in css
    assert "#sidebar > .sidebar-head {\n    position: sticky;" in css


def test_a_row_is_one_line_with_the_time_at_its_end():
    """Rows were 74px (the date on a line of its own above the chips); 47px
    after, measured at 1440 in Chromium, thirteen to a screen against nine."""
    css = sheets("01-forms-settings.css", "07-whiteboard-misc.css")
    assert "padding-top: 1.4em;" not in css
    # No width held back for the hover strip (INBOX 719): it overlays the end.
    assert "padding-inline-end: 6.5rem" not in css
    assert ":not(:has(> .entry-title)) > .entry-content {\n  grid-column: 1 / 3;" in css


def test_the_selection_bar_does_what_one_notes_menu_does():
    skills = _read("skills.js")
    for name in ("batchFavourite", "batchArchive", "batchPublish"):
        assert f"function {name}(" in _read("batch-more.js"), name
    assert "pushUndo(label, undo, redo)" in _function(skills, "batchMany")
    #: A refusal partway keeps the Undo for the notes already changed.
    assert "done.push(id)" in _function(skills, "batchEach") and "could not be changed" in _function(skills, "batchMany")
    assert "fillBatchMore();" in _function(skills, "enterSelectMode")
    assert 'id="batch-more-host"' in (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")


def test_note_boxes_are_live_with_a_source_switch_not_a_preview():
    """INBOX 430, the owner: "note forms use the live view with a source
    toggle, no Preview". Measured: Live hides `**` and `[[`, Source shows the
    markdown as typed, the same text and caret either way."""
    docs = documents_text()
    ext = _function(docs, "noteSurfaceExtensions")
    #: INBOX 447: the Source choice only applies where the toggle is.
    assert "host.noteLiveSlot.of(noteSourceWanted() && NOTE_SOURCE_HOSTS.has(host.id) ? [] : live)" in ext
    assert "noteLiveSlot.reconfigure" in _function(docs, "setNoteSurfaceSource")
    wiring = _read("wiring.js")
    assert "function setNoteSource(on)" in wiring and "paintEntryPreview" not in wiring
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert 'id="entry-preview"' not in html and "<span class=\"toolbar-word\">Source</span>" in html
    assert "setNoteSource(!noteSourceOn())" in _function(_read("note-edit-panels.js"), "renderEditForm")
    css = (ROOT / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
    assert ":not(#entry-preview-toggle):not([data-note-preview])" in css


def test_tags_have_a_place_in_the_notes_sidebar():
    side = _function(_read("notes-sidebar.js"), "drawSidebar")
    # The Tags row is built by notes-list.js's `sheetRow` helper since the Groups row joined it (L-world-class-172).
    # A press opens the row to the most used tags, and its last row is the manager: Tags sits among the places, and
    # opened a tool (L-general-4620).
    assert 'sheetRow("ph:hash Tags"' in side and 'foldSide("tags")' in side
    assert "openTagsSheet()" in _function(_js_scope.unwrapped(_read("sidebar-more.js")), "tagRows")
    panel = _read("tag-manager.js")
    for name in ("openTagsSheet", "renameTagEverywhere", "removeTagsEverywhere", "mergeTagsInto"):
        assert f"function {name}(" in panel, name
    assert "pushUndo(" in _function(panel, "runTagEdit")
    assert '"openTagsSheet"' in _read("app.js")


def test_a_filter_still_being_typed_narrows_nothing():
    """`tag:` with nothing after it pushed an empty tag, and every tagged
    note failed it: the list went blank while the filter was being typed."""
    import json
    import shutil
    import subprocess

    import pytest

    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    notes = frontend_text("notes-list.js")
    regex = ""
    for name in ("const TAG_COUNT_RE", "const LIVE_QUERY_RE", "const ENGINE_QUERY_RE"):
        line = notes[notes.index(name):]
        regex += line[: line.index("\n") + 1]
    parse = "function parseNoteQuery(" + _function(notes, "parseNoteQuery") + "}\n"
    parse += "function foldText(" + _function(notes, "foldText") + "}\n"
    script = regex + parse + (
        "const out = {};"
        "for (const q of ['tag:', 'tag:#', '#', 'in:', 'title:', 'is:', 'tag:trip in:home'])"
        " out[q] = parseNoteQuery(q);"
        "console.log(JSON.stringify(out));"
    )
    result = json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True).stdout)
    for partial in ("tag:", "tag:#", "#", "in:", "title:", "is:"):
        q = result[partial]
        assert not (q["tags"] or q["categories"] or q["titles"] or q["flags"] or q["words"]), partial
    assert result["tag:trip in:home"]["tags"] == ["trip"]
    assert result["tag:trip in:home"]["categories"] == ["home"]


def test_saving_before_the_preferences_arrive_still_saves():
    # Scan 2026-10-11: with `prefsCache` still null (the preferences request
    # refused or slow at boot) Save threw "Cannot read properties of null
    # (reading 'background_filing')" and nothing was saved, with no message.
    save = with_pieces("capture-ask.js")
    assert "prefsCache?.background_filing ?? true" in save
    assert "prefsCache.background_filing" not in save


def test_every_note_the_page_creates_is_filed_in_the_background():
    # Scan 2026-10-11: a note created without `defer_filing` is filed before
    # the request returns, so it waits for the model. Against a model that
    # answers in 4 s, a mind map's Tab (a new topic) took 4.7 s and a draft
    # save 4.8 s, against 0.6 s run after the reply; against one that never answers the
    # request held a database connection until the 180 s wait ended. Capture
    # and the selection popup already ran it after the reply; the rest did not. A create
    # that names its category or parent has nothing to wait for either.
    missing = []
    for path in sorted((FRONTEND / "js").glob("*.js")):
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r'apiJson\(\s*"/entries"\s*,\s*\{', text):
            call = text[match.start() : match.start() + 700]
            call = call[: call.find("});")] if "});" in call else call[:500]
            if "POST" not in call:
                continue
            if any(word in call for word in ("defer_filing", "category", "parent_id", "payload")):
                continue
            missing.append(f"{path.name}:{text[: match.start()].count(chr(10)) + 1}")
    assert not missing, f"POST /entries without defer_filing: {missing}"


def test_the_new_note_box_has_live_source_read_with_live_by_default():
    """L-documents-53: the capture strip's three-way switch; Read is not remembered; the edit box keeps Source only."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    # The capture text now sits above the bar (L-ui-modernisation-39), so the switch
    # is read up to its own closing tag rather than up to the textarea.
    start = html.index('id="entry-view-seg"')
    seg = html[start : html.index("</div>", start)]
    assert [seg.count(f'data-note-view="{v}"') for v in ("live", "source", "read")] == [1, 1, 1]
    assert 'data-note-view="live" aria-label="Live" aria-pressed="true"' in seg, "Live is the default"
    assert 'id="entry-read"' in html
    wiring = _read("wiring.js")
    body = _function(wiring, "setNoteSource")
    assert 'on === "read"' in body and 'renderMarkdown(pane, $("entry-content").value)' in body and "renderNoteText" not in body
    assert 'prefs.set("note-source-view"' in body and body.index("if (!reading) try") < body.index("prefs.set")
    clone = _function(_read("note-edit-panels.js"), "noteEditToolbar")
    assert 'viewSeg?.replaceWith(viewSeg.querySelector("#entry-preview-toggle"))' in clone
    css = (ROOT / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
    assert ".note-composer.is-reading :is(.note-surface, #entry-content)" in css and ":not(#entry-view-seg)" in css
    #: L-general-437: the read pane's own focus ring (2px outline plus 2px offset) ran 4px past the card's edge on both sides; the composer takes the ring, as it does for the title and the note box.
    ring = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert re.search(r"\.note-composer > \.entry-read:focus-visible\s*\{\s*outline: none;", ring)
    assert ".note-composer:has(" in ring and "> .entry-read:focus-visible" in ring.split(".note-composer:has(", 1)[1].split("{", 1)[0]


def test_the_category_menu_leads_with_why_the_note_is_there() -> None:
    """L-general-615: the filing reason was a hover title only; the menu's first row now says it and offers the move."""
    src = _read("chip-menus.js")
    start = src.index("function categoryWhyHere(entry) {")
    helper = src[start : src.index("\n  function openCategoryChipMenu", start)]
    code = helper + """
const t = (e) => categoryWhyHere(e);
process.stdout.write(JSON.stringify([t({ user_filed: true, ai_confidence: 80 }), t({ ai_confidence: 59, filing_state: "words" }),
  t({ ai_confidence: 70 }), t({ category: "Uncategorised", ai_confidence: 0 }), t({ category: "Work" }), t({ category: "Uncategorised", filing_state: "pending" })]));
"""
    import json
    import subprocess

    out = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-800:]
    assert json.loads(out.stdout) == ["You filed it here", "Filed from your words, 59% sure", "Filed by Atlas, 70% sure", "Nothing could file it yet", "Filed without a score", "Waiting for a category"]
    #: A note with no category is not offered "another" one, nor asked whether it is right (a tester).
    assert 'name === "Uncategorised" ? "ph:folder-open Move to a category…"' in src and '"Choose one" : "Not right? Move it"' in src
    assert re.search(r"\[\n\s+\{ label: `ph:info \$\{categoryWhyHere\(entry\)\}`", src), "the why row leads the menu"


def test_a_held_note_card_says_it_needs_a_category() -> None:
    """L-general-615 remainder: a held note's card showed only "Uncategorised". The category chip itself says it waits on a
    pick (design pass, 2026-12-22: "Uncategorised" and "Needs a category" side by side was one fact twice)."""
    from tests._app_js import app_js_text

    src = app_js_text()
    start = src.index("function heldCategoryMark(entry, categoryChip)")
    body = src[start : src.index("\n  }\n", start)]
    guard = body[: body.index("return;")]
    for need in ('entry.category === "Uncategorised"', 'entry.filing_state !== "pending"', "!entry.user_filed", "categoryChip"):
        assert need in guard, need
    assert 'categoryChip.classList.add("review", "held-mark")' in body
    assert '.textContent = "Needs a category"' in body
    assert "chip(" not in body, "the category chip says it; no second chip beside it"
    assert "heldCategoryMark(entry, categoryChip);" in src


def test_the_selection_bar_sends_the_one_request():
    from tests._app_js import app_js_text

    js = app_js_text()
    assert js.count('batchMark("archived", ') == 2 and js.count('batchMark("favourite", ') == 2
