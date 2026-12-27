// The document editor's CodeMirror view glue, carved out of documents.js (OPEN W28 D21):
// the key chords and keymap, the extension list, the findings plugin, the editor mount,
// the code-draw and language syncs, the gutter and the line clipboard. Loaded right before
// documents.js (app.js): its top level only declares, and documents.js calls into it at load
// (setDocView -> docCmSyncLanguage, the toolbar -> docCmSyncGutter); it reads documents.js's
// globals only inside functions.

//: **Ctrl+Shift+Z is redo, whatever the key reports.** Shift+Z arrives as
//: `key: "z"` with Caps Lock on, and the keymap then matched Mod-z (undo):
//: dogfood item 1. A binding cannot see the event, so a DOM handler.
//:
//: **The list chords read the physical key too** (L882). Ctrl+Shift+7/8/9 are Google Docs' numbered,
//: bulleted and task lists. Where Shift+7 types "/" (German, Spanish, Italian, the Nordic layouts)
//: CodeMirror sees a character, drops Shift for it and runs Mod-/ (toggle comment) first, so the
//: line was wrapped in an HTML comment. `event.code` names the key whatever it types.
//: State that moved here from documents.js (L-documents-118).
//: The CodeMirror view once it exists, null before the bundle has loaded and
//: null for good if it fails to. Read by `docSurface()` on every call, so the
//: hand-over is one assignment rather than a re-wiring pass.
let docCmView = null;
//: How the prose findings tell the view to repaint. A `StateEffect` rather
//: than a bare `dispatch({})`, so the plugin can rebuild for exactly this and
//: ignore every other transaction that does not move the document or the
//: viewport. Created with the first view, because it needs `CM.state`.
let docFindingsEffect = null;

// --- which of the four views is showing ----------------------------------------
//
// "source" (the plain textarea), "live" (render-as-you-write), "split" (source
// beside a rendered pane) or "rendered" (the finished document alone, no
// editor). Per-device workspace state rather than a preference on the document:
// which way you like to look at your writing does not belong in a backup, and
// is the same kind of thing as `graph-layout`.
//
// "rendered" is deliberately a peer of "split" rather than a sub-state of it.
// Asked for as a "full toggle switch between editor mode and rendered mode *or*
// the split view", i.e. reading the finished page at full width is its own
// thing, not split-with-one-pane-collapsed.
const DOC_VIEW_KEY = "doc-view-mode";
//: `plain` is the owner's ask of 2026-09-09: "I want to be able to use the
//: documents tab as a plain text editor like before as a view option (not the
//: defaul though)". It is Source with the language compartment empty, so it
//: has no grammar and therefore no highlighting; see `docCmViewLanguage`.
const DOC_VIEWS = ["source", "live", "split", "rendered", "plain"];
//: The two ways of editing that need no rendered form, so the two a `.py`
//: file may be in. Named once, because three separate places used to spell it
//: out as `!== "source"` and Plain would have been refused by all three.
const DOC_VIEWS_UNRENDERED = ["source", "plain"];
//: True while Source is on screen only because the open file is code (INBOX
//: 904 B21/B22: a code file's forced Source was written to the stored view,
//: so every markdown document after it opened in Source, and a document
//: switched back from `.py` to `.md` stayed there). Nothing stored, nothing
//: remembered as the last editing view; the file type coming back to a
//: markdown one restores the view the person actually chose.
//: `allows(type, mode)`: a markdown document may be in any view, a code file in the two that
//: need no rendered form, and a diagram (the `mmd` type, 1546 D5) also in Blocks (the Read
//: button's mode) and Split, where the block pane is the preview. `type` is the last file type
//: synced, so a diagram opens in Blocks.
const docViewState = {
  //: The Edit and Read well's chevron goes with it: on its own it was an arrow with nothing to say what it opened, and the
  //: More menu's Editing view has its rows.
  //: A CSV file's page is its own too (`doc-is-data`).
  syncCluster(ext) {
    $("tab-documents")?.classList.toggle("doc-is-data", ext === "csv");
    const seg = $("doc-view-seg");
    seg?.parentElement.classList.toggle("hidden", seg.hidden && $("doc-diagram-seg")?.hidden !== false);
  },
  //: That menu marks the view in use too.
  markRows(mode) {
    for (const row of document.querySelectorAll('[data-click-proxy^="#doc-view-menu [data-doc-view="]')) {
      row.classList.toggle("active", row.dataset.clickProxy.includes(`=${mode}]`));
    }
  },
  //: The slash menu and the selection bar belong to the page being left: opened from the palette or a list row by key,
  //: neither saw a press outside it, and the menu stayed over the next document, code files included.
  //: So does the history sheet, once the page is another one: it stayed open over the next document with the last one's
  //: versions in it, each with a Restore.
  closeOverlays(id) {
    if (currentDoc && currentDoc.id !== id && $("doc-history-dialog")?.open) $("doc-history-dialog").close();
    if ($("doc-dock-menu")?.open) $("doc-dock-menu").open = false;
    if (editorMenuState.open) editorCloseMenu();
    if (selectionBarState.textarea) selectionBarHide();
  },
  held: false,
  //: A diagram's rendered view has two layouts, Canvas (the default) and Blocks (R7, 1621 D6).
  layout: "canvas",
  tableGrips: null,
  blockHandle: null,
  type: "md",
  allows: (type, mode) => type.previewable || DOC_VIEWS_UNRENDERED.includes(mode) || (type.ext === "mmd" && ["split", "rendered", "canvas", "blocks"].includes(mode)),
};

//: **The filter row and the formula letters** (DOCUMENTS_PLAN gap row 12). A
//: filter is a view of the table, never an edit: it lives in `docViewState`
//: under the header's text (a table has no id in markdown, and the header is
//: what a person calls it), hides body rows in Live only, and is gone with the
//: page. `docViewState.tableFilter.set` repaints by re-sending the selection, which the
//: table decoration always rebuilds on.
docViewState.tableFilter = {
  key: (table) => table.rows[0].cells.map((cell) => cell.trim()).join("|"),
  of(table) {
    const filter = docViewState.tableFilters && docViewState.tableFilters[this.key(table)];
    return filter && filter.needle ? filter : null;
  },
  set(view, table, filter) {
    docViewState.tableFilters = docViewState.tableFilters || {};
    const key = this.key(table);
    if (filter && filter.needle) docViewState.tableFilters[key] = filter;
    else delete docViewState.tableFilters[key];
    if (view) view.dispatch({ selection: view.state.selection });
  },
  letters(col) {
    let letters = "";
    for (let n = col + 1; n > 0; n = Math.floor((n - 1) / 26)) letters = String.fromCharCode(65 + ((n - 1) % 26)) + letters;
    return letters;
  },
  async ask(context) {
    const column = (context.table.rows[0].cells[context.cell.col] || "").trim() || `column ${this.letters(context.cell.col)}`;
    const was = this.of(context.table);
    const needle = await promptDialog(`Show rows where ${column} contains`, was ? was.needle : "", { confirmLabel: "Filter", leave: null });
    if (needle !== null && needle !== undefined) {
      this.set(context.surface.view, context.table, { col: context.cell.col, needle: needle.trim() });
    }
    context.surface.focus();
  },
};

//: One-time reset (owner, 2026-10-25: Live should be the default, but their
//: browser held "source" from before). A view stored before this version key
//: existed is dropped once, so Live shows; every choice made afterwards is
//: kept, because the key is written in the same breath.

function docRedoChord(CM) {
  //: Ctrl+Z in the editor walks the one timeline the status bar's pair does: a version restored or a rename newer than the
  //: last typing goes first. The chord used to reach the editor's own history only, so "Ctrl+Z takes it back" did nothing.
  const step = (dir) => {
    if (appStackIsNewer(dir)) return dir === "undo" ? performUndo() : performRedo();
    return dir === "undo" ? docUndo() : docRedo();
  };
  const listKinds = { Digit7: "ol", Digit8: "ul", Digit9: "task" };
  return CM.state.Prec.highest(CM.view.EditorView.domEventHandlers({
    keydown: (event, view) => {
      const listKind = listKinds[event.code];
      if (listKind && (event.ctrlKey || event.metaKey) && event.shiftKey && !event.altKey && typeof docCmView !== "undefined" && view === docCmView && docFileType().previewable) {
        event.preventDefault();
        applyMarkdown(listKind);
        return true;
      }
      if (!(event.ctrlKey || event.metaKey) || event.altKey) return false;
      const key = event.key.toLowerCase();
      //: C32 (gsweep): the keyboard's undo and redo in the document gave no notice while the
      //: status bar's did; the document's own view goes through `docUndo`/`docRedo`, which say so
      //: ("info" shows even with notifications muted). A note's box keeps CodeMirror's own.
      const mine = typeof docCmView !== "undefined" && view === docCmView;
      if (key === "z" && event.shiftKey) {
        event.preventDefault();
        if (mine) step("redo");
        else CM.commands.redo(view);
        return true;
      }
      if (mine && !event.shiftKey && (key === "z" || key === "y")) {
        event.preventDefault();
        step(key === "z" ? "undo" : "redo");
        return true;
      }
      return false;
    },
  }));
}

//: The chords the fallback textarea's own `keydown` handler carries, as a
//: keymap instead. They cannot simply be re-attached to CodeMirror's DOM: it
//: is a contenteditable with its own key handling and its own IME support, so
//: a listener bolted onto it would fight the editor rather than extend it.
//: Same behaviour and the same order (the shifted S before the plain one, for
//: the reason that handler's own comment gives).
function docProseChord(run) {
  if (!docFileType().previewable) return false;
  run();
  return true;
}

//: **The insert panels' chords** (INBOX 1544), one list for the document and
//: every note box: Ctrl+; emoji, Ctrl+Shift+; icons, Ctrl+' symbols and
//: Ctrl+Shift+' the calculator (Alt+= is the equation, `lazy-entries.js`). The
//: base key is read, as for the list chords. Each is a row of `DOC_COMMANDS`, so
//: the shortcut sheet lists it; `apply(kind)` says how the caller runs a kind.
docCmKeymap.insert = (apply) => [["Mod-;", "emoji"], ["Mod-Shift-;", "icon"], ["Mod-'", "symbol"], ["Mod-Shift-'", "calculator"]].map(([key, kind]) => ({ key, run: () => apply(kind) }));

//: **Ctrl+K with a selection makes a link** (INBOX 1559). True when it did;
//: false (no selection, or a code file, which keeps its own Ctrl+K chord)
//: hands the key on to the command palette.
docCmKeymap.link = (box) => !!box && docFileType().previewable && box.selectionStart !== box.selectionEnd && (applyMarkdown("link"), true);

//: Ctrl+Home in Live goes to the first line shown, not onto the hidden properties; again from there, to the file's own start.
docCmKeymap.home = {
  key: "Mod-Home",
  mac: "Cmd-ArrowUp",
  run: (view) => {
    const at = docView === "live" ? docFrontmatterParse.bodyStart(view.state.doc.sliceString(0)) : 0;
    if (!at || view.state.selection.main.head <= at) return false;
    view.dispatch({ selection: { anchor: at }, scrollIntoView: true, userEvent: "select" });
    return true;
  },
};

//: How the hands work in the editor, the same in both halves of a split code file: several cursors,
//: a line that dedents as its bracket closes, and Escape then Tab as the way out.
function docCmHands(CM) {
  return [
    CM.state.EditorState.allowMultipleSelections.of(true),
    CM.language.indentOnInput(),
    //: Alt+click adds a cursor, as VS Code's does (L-documents-2043); a column of them is Shift+Alt and a drag, so the crosshair
    //: shows while both are held. Ctrl or Cmd+click adds one too, the library's own.
    CM.view.EditorView.clickAddsSelectionRange.of((event) => event.altKey || event.ctrlKey || event.metaKey),
    CM.view.rectangularSelection({ eventFilter: (event) => event.altKey && event.shiftKey && event.button === 0 }),
    CM.view.crosshairCursor({ key: "Shift" }),
    //: The disarming half of Escape-then-Tab: any other key, or a press, means the writer went back to
    //: writing, and a flag still armed would send the next Tab to the toolbar. Highest precedence, because
    //: a key the keymap handles ends the event before a default-precedence handler is asked, which left
    //: the flag armed after "Escape, arrow, Tab" (DX4, audit 1102). Never handles the event.
    docCmHands.disarm(CM),
    //: Described (W26): Tab indents here, so the way out is said where a screen reader finds it.
    CM.view.EditorView.contentAttributes.of({ "aria-description": "Tab indents. To leave the editor, press Escape, then Tab." }),
  ];
}

//: Its own piece, because a note box takes it too (documents-wiring.js).
docCmHands.disarm = (CM) =>
  CM.state.Prec.highest(CM.view.EditorView.domEventHandlers({
    keydown: (event) => {
      if (!["Tab", "Shift", "Escape"].includes(event.key)) docTabEscapes = false;
      //: Ctrl+Shift+V: the paste that follows is plain text (FEAT-04).
      docPastePlain = (event.ctrlKey || event.metaKey) && event.shiftKey && event.key.toLowerCase() === "v";
      return false;
    },
    mousedown: () => (docTabEscapes = false),
  }));

//: Arms the Tab escape hatch (see `docTabEscapes`); the search panel's own keymap closes itself on
//: Escape, so this never consumes it. Not when this Escape is about to close a menu or a tooltip: it was
//: spent on that, and arming then threw the next Tab out of the editor minutes later (DX4, audit 1102).
docCmKeymap.arm = () => {
  docTabEscapes = ![...document.querySelectorAll('[role="menu"], .cm-tooltip')].some((el) => el.getClientRects().length > 0);
  return false;
};

//: `surface` is where the keys write: a split code file's second half passes its own (documents-ide.js).
function docCmKeymap(CM, surface = docSurface) {
  return [
    //: A Live table's own Enter and arrows, first so they are asked before
    //: anything that would treat a row as a line of text; each declines
    //: (returns false) everywhere that is not a Live table cell.
    { key: "Enter", run: (view) => docTableKeyMove(view, "Enter") },
    //: And a fresh remark's Enter steps past its closing marker (DX24).
    { key: "Enter", run: (view) => docAnnotateSelection.end(view) },
    { key: "Mod-Enter", run: (view) => docTableCtrlEnter(view) },
    ...docTableKeyMove.cell.keys,
    //: A markdown document moves a block, not a line (`docBlockMoveEdit`); a
    //: code file declines and the default line move answers.
    { key: "Alt-ArrowUp", run: (view) => docBlockMoveRun(view, -1) },
    { key: "Alt-ArrowDown", run: (view) => docBlockMoveRun(view, 1) },
    { key: "Escape", run: docCmKeymap.arm },
    //: Escape inside a remark leaves it, past the closing marker (DX24).
    { key: "Escape", run: (view) => docAnnotateSelection.end(view, true) },
    //: Tab indents, in prose as well as code, with Escape-then-Tab as the way
    //: out. `docTabEscapes` above carries the whole reason.
    {
      key: "Tab",
      run: () => {
        if (docTakeTabEscape()) return false;
        indentDocSelection(surface(), false);
        return true;
      },
    },
    {
      key: "Shift-Tab",
      run: () => {
        if (docTakeTabEscape()) return false;
        //: A code file keeps Shift+Tab with nothing to outdent, as Tab keeps
        //: its press (1031 CE5: it left for the dock mid-edit); Escape, then
        //: Tab or Shift+Tab, is the way out. Prose still falls through.
        if (!docCanOutdent(surface())) return !docFileType().previewable;
        indentDocSelection(surface(), true);
        return true;
      },
    },
    { key: "Mod-/", run: () => { toggleDocComment(surface()); return true; } },
    //: The chords below write markdown syntax. In a code file they decline
    //: (`docProseChord`), so Ctrl+B does not wrap a Python line in `**` and
    //: the engine's own binding for the key answers instead.
    { key: "Mod-Shift-s", run: () => docProseChord(() => { wrapDocSelection("~~", "struck through"); }) },
    //: Stops here: the box's own key listener answered the press too, two PUTs and two toasts (audit b3).
    { key: "Mod-s", stopPropagation: true, run: () => { saveDocument(); return true; } },
    { key: "Mod-b", run: () => docProseChord(() => { wrapDocSelection("**", "bold text"); }) },
    { key: "Mod-i", run: () => docProseChord(() => { wrapDocSelection("*", "italic text"); }) },
    //: Underline, the one chord every word processor shares. CodeMirror binds
    //: Mod-u to "undo selection", which on a prose page just collapses the
    //: selection and reads as the key being dead.
    { key: "Mod-u", run: () => docProseChord(() => { applyMarkdown("underline"); }) },
    { key: "Mod-e", run: () => docProseChord(() => { wrapDocSelection("`"); }) },
    { key: "Mod-1", run: () => docProseChord(() => { applyMarkdown("h1"); }) },
    { key: "Mod-2", run: () => docProseChord(() => { applyMarkdown("h2"); }) },
    { key: "Mod-3", run: () => docProseChord(() => { applyMarkdown("h3"); }) },
    //: Ctrl+Alt+1 to 6 (INBOX 1559): the browser keeps Ctrl+1 to 3 for its tabs.
    //: Ctrl+K on selected text makes a link; with none it declines, and the
    //: app's palette answers.
    ...[1, 2, 3, 4, 5, 6].map((n) => ({ key: `Mod-Alt-${n}`, run: () => docProseChord(() => { applyMarkdown(`h${n}`); }) })),
    //: L-documents-251: Ctrl+Alt+F is Replace's (below), so the footnote takes Word's endnote chord.
    { key: "Mod-Alt-e", run: () => docProseChord(() => { applyMarkdown("footnote"); }) },
    { key: "Mod-k", run: () => docCmKeymap.link(docSurface()) },
    //: Google Docs' list chords; the base key is read, so Shift's `*` is 8.
    { key: "Mod-Shift-8", run: () => docProseChord(() => { applyMarkdown("ul"); }) },
    { key: "Mod-Shift-7", run: () => docProseChord(() => { applyMarkdown("ol"); }) },
    { key: "Mod-Shift-9", run: () => docProseChord(() => { applyMarkdown("task"); }) },
    ...docCmKeymap.insert((kind) => (kind === "calculator" ? (applyMarkdown(kind), true) : docProseChord(() => { applyMarkdown(kind); }))),
    //: One gesture, one entry point: `toggleDocFindBar` opens the engine's
    //: panel here and the app's own bar on the fallback, so this binding does
    //: not have to know which is on screen.
    { key: "Mod-f", run: () => { toggleDocFindBar(true); return true; } },
    //: VS Code's Go to line. A code file only; CodeMirror's own binding for
    //: the key (find next) stays for prose and on F3.
    { key: "Mod-g", run: (view) => (docFileType().previewable ? false : CM.search.gotoLine(view)) },
    //: Prose and plain text get it on Ctrl+Alt+G (L4): Ctrl+G stays find next there.
    { key: "Mod-Alt-g", run: (view) => CM.search.gotoLine(view) },
    //: Ctrl+H is Replace in every word processor and editor; the panel is the
    //: same, with the cursor in its Replace field. Cmd+H hides the app on a
    //: Mac, so Cmd+Option+F, VS Code's Mac chord, does the same (audit 1028 D31).
    { key: "Mod-h", run: () => docOpenReplace() },
    { key: "Mod-Alt-f", run: () => docOpenReplace() },
    //: Find in every document (INBOX 404), VS Code's search across files.
    { key: "Mod-Shift-f", run: () => docFindInDocuments() },
    //: The formatting toolbar, shown or hidden (INBOX 574).
    { key: "Mod-Shift-x", run: () => { toggleDocToolbar(); return true; } },
  ];
}

//: Everything the view is built from. Split out so the mount and a later
//: rebuild (`docResetDocument`) cannot drift.
// -----------------------------------------------------------------------------
// The code side (diagnostics, completions, Emmet, hover, symbols, sticky
// scroll, go to definition, Run, format, quick fixes) is in documents-code.js,
// which the Library bundle loads before this file. See its header.
// -----------------------------------------------------------------------------


//: The code editor's minimap, merge view, palette rows and output grip
//: (documents-ide.js, Brief 42), fetched as this file runs rather than listed
//: in app.js's bundle table, whose gzipped size is ratcheted. A code file
//: opened before it lands gets its tools again once it has.
//: The palette rows and the history menu reach documents-ide.js through here, so
//: one pressed before the file has landed waits for it instead of throwing.
function docIdeCall(name, ...args) {
  return lazyScript("/js/documents-ide.js").then((ok) => ok && window[name](...args));
}

//: Fetched once the whole library bundle has run (`ensureModule.when`: run by a visit, never started here, L-general-109), not documents.js alone (it called `setDocView` from documents-surface.js, which had not landed: "setDocView is not defined") and not as this file runs: the idle warm-up puts the bundle on the page one file at a time, so a fetch started here ran documents-ide.js before documents.js had defined `docToolPref` and `docCmView` (two ReferenceErrors, and the IDE's setup stopped at its first line). `typeof` because the bundle may have failed to load.
ensureModule.when("library").then(() => lazyScript("/js/documents-ide.js")).then(() => {
  const CM = window.CM6;
  //: Here, not at the IDE script's top level: that script can run before documents.js has declared `docToolPref` (page error "docToolPref is not defined").
  if (typeof docToolPref === "function") {
    if ($("doc-minimap")) $("doc-minimap").checked = docToolPref("codeMinimap", false);
    if ($("doc-vim")) $("doc-vim").checked = docToolPref("vimKeys", false);
  }
  if (typeof docCmView !== "undefined" && docCmView && CM && docCmParts.code) {
    docCmView.dispatch({ effects: docCmParts.code.reconfigure(docCodeTools(CM)) });
  }
});

//: **A caret in view stays in view when the editor gets shorter** (a phone's keyboard, a smaller window, a docked panel):
//: the engine keeps the top of the page, so the line being typed slid under the edge. One scrolled away from is left.
docCmExtensions.keepCaret = (CM) => CM.view.ViewPlugin.define((view) => {
  const box = view.scrollDOM;
  let height = 0;
  let seen = false;
  const note = {
    key: "docKeepCaret",
    read: () => {
      const line = view.lineBlockAt(view.state.selection.main.head);
      seen = line.bottom > box.scrollTop && line.top < box.scrollTop + height;
    },
  };
  const job = {
    read: () => box.clientHeight,
    write: (now) => {
      const hold = height && seen && view.hasFocus;
      height = now;
      if (hold) view.dispatch({ effects: CM.view.EditorView.scrollIntoView(view.state.selection.main.head, { y: "nearest", yMargin: 6 }) });
      else view.requestMeasure(note);
    },
  };
  const scrolled = () => view.requestMeasure(note);
  box.addEventListener("scroll", scrolled, { passive: true });
  observeSize(box, job);
  return {
    update: (update) => { if (update.selectionSet || update.docChanged) scrolled(); },
    destroy: () => { box.removeEventListener("scroll", scrolled); observeSize.stop(box, job); },
  };
});

function docCmExtensions(CM) {
  const type = docFileType();
  docCmParts.language = new CM.state.Compartment();
  docCmParts.theme = new CM.state.Compartment();
  docCmParts.gutter = new CM.state.Compartment();
  docCmParts.wrap = new CM.state.Compartment();
  docCmParts.live = new CM.state.Compartment();
  docCmParts.spell = new CM.state.Compartment();
  docCmParts.reading = new CM.state.Compartment();
  docCmParts.code = new CM.state.Compartment();
  docCmParts.placeholder = new CM.state.Compartment();
  docCmParts.select = new CM.state.Compartment();
  if (!docFindingsEffect) docFindingsEffect = CM.state.StateEffect.define();
  return [
    //: First, so its gutter is the leftmost: the error mark sits outside the
    //: line numbers, where every code editor the owner compares this with
    //: puts it.
    docCmParts.code.of(docCodeTools(CM)),
    docMeasureNextFrame.plugin(CM), docCmExtensions.keepCaret(CM),
    CM.view.keymap.of([docCmKeymap.home]),
    //: Live's decorations, off until `setDocView` turns them on. Findings are
    //: a separate plugin because they are drawn in *every* view: an underline
    //: under a misspelling is not a rendering of the markdown, it is the
    //: checker saying something, and switching to Source to see the raw text
    //: is not a reason to stop being told.
    docCmParts.live.of(docView === "live" ? [docLiveExtensions.properties(CM), docLiveExtensions(CM)] : []),
    CM.state.Prec.high(docFindingsPlugin(CM)),
    //: Whole-line copy and cut with an empty selection (INBOX 652).
    CM.state.Prec.high(docLineClipboardExtension(CM)),
    //: Suggestion mode and read aloud (PROSE-TOOLS), inert until asked for.
    docTableKeyMove.cell.typed(CM),
    docProseToolExtensions(CM),
    //: The dimming is a compartment because it is a preference that changes
    //: while the view is live; the typewriter listener is not, because it is
    //: inert until its flag is on and reconfiguring an extension to say
    //: "return early" buys nothing.
    docCmParts.reading.of(docReadingModes.dimOthers ? docReadingPlugin(CM) : []),
    docTypewriterExtension(CM),
    docCmParts.gutter.of(docCmGutter(CM)),
    //: Folding, wherever the gutter is: a heading section, a fenced block and
    //: a `[!note]-` callout all fold with or without the line numbers on.
    CM.language.codeFolding(),
    CM.view.keymap.of(CM.language.foldKeymap),
    docHeadingFold(CM),
    docCalloutFold(CM),
    CM.view.highlightSpecialChars(), window.DocsCmKit.lineDirections(CM),
    CM.commands.history(),
    ...docCmParts.drawSelectionWhenNeeded(CM, docCmParts.select),
    CM.view.dropCursor(),
    CM.language.syntaxHighlighting(CM.language.defaultHighlightStyle, { fallback: true }),
    CM.language.bracketMatching(),
    CM.search.highlightSelectionMatches(),
    //: The panel at the top, where the app's own find bar already sits, so
    //: the control does not move when the engine takes over from the
    //: fallback. Its chrome is restyled in 09-editor.css onto this app's
    //: field and button recipe.
    docCmSearch(CM, { scopes: true }),
    ...docCmHands(CM),
    docCmParts.wrap.of(docCmDrawFor(CM, type)),
    docCmParts.language.of(docCmViewLanguage(CM)),
    docCmParts.theme.of(docCmThemeKept(CM)),
    docCmHighlight(CM),
    docCmParts.placeholder.of(docCmPlaceholder(CM, docPlaceholderText || "")),
    //: This app's chords first, then CodeMirror's own defaults, so a binding
    //: the editor already had wins over the library's.
    docRedoChord(CM),
    CM.view.keymap.of([
      ...docCmKeymap(CM),
      ...CM.search.searchKeymap,
      ...CM.commands.historyKeymap,
      ...CM.commands.defaultKeymap,
    ]),
    CM.view.EditorView.domEventHandlers({
      mousedown: (event, view) => docTableCellClick(event, view),
    }),
    //: Ahead of the markdown language's own paste-a-URL-as-a-link, which would
    //: take a web address over selected words first and leave no paste chip.
    CM.state.Prec.high(CM.view.EditorView.domEventHandlers({
      paste: (event, view) => docTablePasteEvent(event, view) || docSmartPasteEvent(event, view) || docRichPasteEvent(event, view),
    })),
    CM.view.EditorView.updateListener.of(docCmUpdate),
    //: **The browser's own spellcheck, and the one condition it stays on
    //: under.** CodeMirror turns it off by default, and for a code editor
    //: that is right: a red squiggle under every identifier is noise. This is
    //: a writing surface, so while this app's own checker knew 42 typos the
    //: browser's dictionary was by far the better of the two and it was left
    //: on. That is what the owner was clicking: "no edit suggestions popup
    //: panel appears when I click on underlined words" is a native squiggle
    //: the app cannot see, under a word the app has no finding for.
    //:
    //: Now that there is a real word list the app draws its own underline
    //: under the same words, and its underline opens a menu. Two marks under
    //: one word, only one of which answers a click, is worse than either
    //: alone, so the browser's goes off the moment the list is ready and
    //: comes back if it never loads.
    docCmParts.spell.of(docCmSpellcheck(CM)),
    //: Named (WCAG 4.1.2, INBOX 433: axe, aria-input-field-name): the
    //: editable had a role of textbox and no name at all.
  ];
}

//: The browser's checker is the fallback, not the default: it is on exactly
//: while this app has no dictionary of its own to check against.
//: The editor's name rides with it: a code file says it is code and which language (L-documents-288).
function docCmEditorName() {
  const type = docFileType();
  return type.previewable ? "Document text" : `Code editor, ${type.label}`;
}

function docCmSpellcheck(CM) {
  return CM.view.EditorView.contentAttributes.of({
    "aria-label": docCmEditorName(),
    //: A code file never takes the browser's squiggles (`docCodeSpellFindings`).
    spellcheck: docWordlistReady() || !docFileType().previewable ? "false" : "true",
  });
}

//: Called when the word list lands, which is the one moment the answer above
//: changes. A compartment rather than a rebuild: rebuilding the editor's
//: extensions would throw away the undo history and the scroll position for
//: the sake of one attribute.
function docCmApplySpellcheck() {
  const CM = window.CM6;
  if (!docCmView || !CM || !docCmParts.spell) return;
  if (!docCmChanged("spell", `${docWordlistReady() || !docFileType().previewable}|${docCmEditorName()}`)) return;
  docCmView.dispatch({ effects: docCmParts.spell.reconfigure(docCmSpellcheck(CM)) });
}

//: **The one place a CodeMirror change becomes an app change.** The library
//: raises a native `input` on its contenteditable *and* calls this, while a
//: scripted transaction raises only this: so the delegated `input` listeners
//: skip anything from inside the view (`docEventFromCm`) and this drives the
//: pipeline for typed and scripted edits alike.
function docCmUpdate(update) {
  if (update.docChanged) {
    docProse.paintLang();
    docHistoryStamp(update);
    runDocFacts.outlineSame = runDocFacts.outlineSame !== false && outlineNeutral();
    docSurfaceChanged();
    docHistoryPersist();
    //: **Autocorrect, which never ran once under the engine.** The delegated
    //: `input` listener that calls it returns early for anything inside the
    //: view (`docEventFromCm`), because the engine reports its changes here
    //: instead and running both would do every pass twice. That listener was
    //: also the only caller of `docAutocorrectAt`, so switching the surface
    //: to CodeMirror silently turned the feature off: measured 2026-09-12,
    //: typing "teh " with autocorrect switched on left "teh ".
    //:
    //: Postponed by a microtask rather than called here, because this runs
    //: *during* the view's own update and dispatching a transaction into an
    //: update in progress is the one thing CodeMirror will not have. A
    //: microtask still runs before the frame is painted, so the correction is
    //: never visible as two states.
    //:
    //: Only a typed insertion: `isUserEvent("input.type")` is false for the
    //: correction's own transaction, which is what keeps this from looking at
    //: its own work, and false for every scripted rewrite (the AI panel, a
    //: template, a paste is "input.paste"), none of which a writer typed.
    //: Not while an input method is composing (L883): the preedit is its text, not the writer's.
    if (!update.view.composing && update.transactions.some((tr) => tr.isUserEvent("input.type"))) {
      const surface = docSurface();
      queueMicrotask(() => docAutocorrectAt(surface));
    }
    docToolsOnInput(docSurface());
    //: editor.js hangs the "/" and `[[` triggers off a DOM `input` event,
    //: which the engine never raises for a typed character: it applies the
    //: change itself. Called rather than dispatched, so there is no synthetic
    //: event on a contenteditable and no second pass through this pipeline.
    if (typeof editorHandleInput === "function") editorHandleInput(docSurface(), update.transactions.some((tr) => tr.isUserEvent("input.type")));
    if (!$("doc-suggest-menu")?.classList.contains("hidden")) closeDocSuggest();
  } else if (!$("doc-suggest-menu")?.classList.contains("hidden")) {
    //: **The word moved without a scroll.** Putting the caret on a line, or
    //: taking the focus off the editor, makes the Live view reveal or hide
    //: that line's markup, and the words after it slide sideways under an
    //: open menu (measured: 16px, the menu left pointing at the gap before
    //: the word). No scroll or resize event is raised for that, so the
    //: engine's own update is the signal, answered once per frame.
    docScheduleSuggestFollow();
  }
  if (update.selectionSet) {
    //: An edit drew it already (`docToolsOnInput`).
    if (!update.docChanged) renderDocCaret();
    //: The outline follows the caret too, on the same beat the breadcrumb
    //: does: an arrow key raises no scroll and no `input`, so without this the
    //: two rows that both answer "where am I" would disagree until the view
    //: moved. Scheduled, not marked, because a held-down arrow key fires far
    //: faster than a class swap needs to be painted. Only when the caret's
    //: line moved (DX1): a key typed on a line cannot move the outline's mark.
    const line = update.state.doc.lineAt(update.state.selection.main.head).number;
    if (line !== docCmUpdate.spyLine) {
      docCmUpdate.spyLine = line;
      scheduleDocOutlineSpy();
    }
  }

  //: **Could this edit change the outline?** (DX1) The rows are drawn from
  //: the heading lines (ATX, and a setext underline with the line above it),
  //: the fences that hide headings, the task boxes that are counted and the
  //: line numbers, so an edit inside one line touching none of those leaves
  //: every row as it was. Measured before: the outline was rebuilt on every
  //: pause in the typing, 93 ms per 22 keys at 1x in a 3,120-line document.
  //: A code file's rows are its symbols (L-timeline-21: 49 ms of a 74 ms pass
  //: at 4x in a 456,000-character file), and a symbol's name sits on its own
  //: line beside a keyword or a bracket, so a one-line edit with neither, on
  //: either side, and the same indent keeps them all. A quote or a block
  //: comment mark can retokenise the rest of the file, and `const f =` can
  //: name an arrow on the next line, so those count too; CSS selectors span
  //: lines, so every CSS edit counts.
  //: Nested, not a global: the shared scope is at its cap.
  function outlineNeutral() {
    const type = docFileType();
    const code = !type.previewable;
    if (code && !DOC_SYMBOL_EXTS.has(type.ext)) return true;
    if (type.ext === "css") return false;
    const mark = code
      ? /[{}()[\]"'`\\]|\/\*|\*\/|=>|=\s*$|\b(?:function|class|interface|type|enum|def)\b/
      : /^\s{0,3}#|^\s*(?:```|~~~)|\[[ xX]\]|^\s*(?:=+|-+)\s*$/;
    const indent = (text) => /^\s*/.exec(text)[0];
    const before = update.startState.doc;
    const after = update.state.doc;
    let neutral = true;
    update.changes.iterChanges((fromA, toA, fromB, toB, inserted) => {
      if (!neutral) return;
      const line = after.lineAt(fromB);
      const was = before.lineAt(fromA).text;
      const joined = inserted.lines > 1 || before.sliceString(fromA, toA).includes("\n");
      if (joined || mark.test(was) || mark.test(line.text)) neutral = false;
      else if (code) neutral = indent(was) === indent(line.text);
      else if (line.number < after.lines && /^\s*(?:=+|-+)\s*$/.test(after.line(line.number + 1).text)) neutral = false;
    });
    return neutral;
  }
}

//: **The prose findings, as decorations** (DOCUMENTS_PLAN Phase 2 decision 5).
//:
//: Phase 0 drew these on a `<div>` behind a transparent-ink textarea, because
//: a textarea's value is a string and there is nothing in it to underline.
//: That layer had to copy twenty-six computed properties to keep its glyphs on
//: top of the real ones, and the comment on `DOC_BACKDROP_PROPS` records what
//: happens when one of them is missed: the underline is right at the top of
//: the file and a word out at the bottom. A decoration has no geometry to keep
//: in step, because it *is* the text.
//:
//: Only the findings that still describe the text as it is now, and only the
//: ones on screen: the prose pass is debounced, so between a keystroke and the
//: next pass every offset after the caret is stale, and painting a stale
//: offset draws a squiggle under the wrong word, which is the one thing a
//: checker must never do.
let docFindingsPluginCache = null;

function docFindingsPlugin(CM) {
  if (docFindingsPluginCache) return docFindingsPluginCache;
  const { Decoration, ViewPlugin } = CM.view;

  function build(view) {
    const doc = view.state.doc;
    const ranges = [];
    //: On screen first, then the text read: the read was most of a rebuild on every key (L-documents-131).
    docProseFound.forEach((finding, index) => {
      if (DOC_FINDING_SKIP.has(finding.rule)) return;
      const visible = view.visibleRanges.some(
        (range) => finding.start < range.to && finding.end > range.from
      );
      if (!visible) return;
      if (doc.sliceString(finding.start, finding.end) !== finding.text) return;
      ranges.push(
        Decoration.mark({
          class: `cm-finding cm-finding-${docFindingKind(finding)}`,
          //: The *index*, not the finding: a decoration's DOM is rebuilt on
          //: every repaint, so anything hung on the element would be gone by
          //: the time a click needed it. `docFindingMarks` resolves it back.
          attributes: { "data-doc-finding": String(index), title: finding.message },
        }).range(finding.start, finding.end)
      );
    });
    docProse.painted = docProseFound;
    return Decoration.set(ranges, true);
  }

  docFindingsPluginCache = ViewPlugin.fromClass(
    class {
      constructor(view) {
        this.decorations = build(view);
      }
      update(update) {
        const told =
          docFindingsEffect &&
          update.transactions.some((tr) =>
            tr.effects.some((effect) => effect.is(docFindingsEffect))
          );
        if (update.docChanged) docProse.remap(update.changes);
        if (update.docChanged || update.viewportChanged || told) {
          this.decorations = build(update.view);
        }
      }
    },
    { decorations: (plugin) => plugin.decorations }
  );
  return docFindingsPluginCache;
}

//: `renderDocProse` calls this whenever the list changes. The rebuild walks
//: `docProseFound`, which is rarely past a few dozen entries, and draws only
//: what is on screen. **It sends nothing when the marks would be the ones
//: already drawn** (INBOX 1526): the plugin moves them with every edit, so the
//: pass that follows a key mostly finds them where they are, and a grammar or
//: link answer that changed nothing was a dispatch, a layout and 9 ms (4x) for
//: no mark. Answers (`soon`) share a 16 ms beat (a timer, not a new frame loop:
//: the wake-source census counts those): two that land together paint once.
function docCmRepaintFindings(soon = false) {
  if (!docCmView || !docFindingsEffect) return;
  const send = () => {
    docProse.frame = 0;
    if (!docCmView || !docFindingsEffect) return;
    const was = docProse.painted;
    const same = was === docProseFound || (Array.isArray(was) && docProse.sig(was) === docProse.sig());
    docProse.painted = docProseFound;
    if (same) return;
    docCmView.dispatch({ effects: docFindingsEffect.of(null) });
  };
  if (soon === true && !document.hidden) {
    if (!docProse.frame) docProse.frame = setTimeout(send, 16);
    return;
  }
  clearTimeout(docProse.frame);
  send();
}

//: Build the view, hand the document over to it, and take the textarea out of
//: the layout. Seeded from the fallback's own value rather than from
//: `currentDoc`, so whatever is on screen at that moment is what the engine
//: starts with, including an unsaved edit.
function mountDocEditor(CM) {
  const host = $("doc-editor");
  const box = docBoxEl();
  if (!host || !box || docCmView) return docCmView;
  const state = CM.state.EditorState.create({
    doc: box.value,
    extensions: docCmExtensions(CM),
  });
  docCmView = new CM.view.EditorView({ state, parent: host });
  docCmView.scrollDOM.addEventListener("scroll", docProseScrolled, { passive: true });
  //: The document-level pipeline, re-registered on the surface that exists
  //: now: the fallback's own `input` listener is on an element the engine has
  //: just taken out of the layout.
  cmSurface(docCmView).onChange(docSurfaceInput);
  host.classList.remove("hidden");
  $("doc-source-wrap")?.classList.add("has-cm");
  //: The column beside the textarea is not the editor's gutter any more
  //: (decision 7), so it is taken down rather than left numbering a box
  //: nobody can see.
  applyDocGutter();
  docProse.paintLang();
  wireDocSurfaceScroll(docSurface());
  docWatchAppearance();
  docGuardGlobalShortcuts(host);
  docFoldMarkedCallouts();
  return docCmView;
}

//: Called before a document is put on screen. Resolves to the view, or to
//: null when the bundle is unavailable, in which case everything carries on
//: against the textarea.
async function ensureDocEditor() {
  if (docCmView) return docCmView;
  if (docCmBroken) return null;
  const CM = await loadCodeMirror();
  if (!CM) return null;
  //: Reading the library's code, building the editor and filling it are a frame each, or the first document opens in one long
  //: one. A timer, not `scheduler.yield`, which goes on ahead of the frame; the page shows the same empty sheet throughout.
  const frame = () => new Promise((resolve) => setTimeout(resolve, 0));
  await frame();
  try {
    const view = docCmView || mountDocEditor(CM);
    await frame();
    return view;
  } catch (error) {
    docCmBroken = true;
    console.warn(
      `Tessellate: the editor could not start (${error.message}). The plain editor is still available.`
    );
    return null;
  }
}

//: **The app's bare shortcuts must not eat what you are typing.**
//:
//: app.js decides "is the user typing?" with
//: `["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)`,
//: which was exactly right while every editing surface in this app was a
//: textarea. CodeMirror's editable is a `contenteditable` div, so that check
//: says no, and every unchorded shortcut fires while you write: measured, a
//: literal "/" in a document focused the global search box and swallowed the
//: rest of the word, and the `g`-then-letter tab jumps did the same thing
//: mid-sentence. The "/" menu and the `[[` picker simply never opened,
//: because their trigger character never reached the document.
//:
//: Stopped here rather than fixed there, and the phase matters. app.js's
//: handler is on `document` in the bubble phase and was registered first, so
//: nothing on `document` can get in front of it; a capture-phase listener
//: would run before the event reached CodeMirror at all and break the
//: editor's own key handling. A bubble listener on the host is between the
//: two: the engine has already had the keystroke, the global table never
//: sees it.
//:
//: Only single printable characters with no Ctrl, Alt or Meta, which is
//: exactly the set app.js's bare-shortcut loop can match. Chorded shortcuts
//: (Ctrl+K for the palette) still work from inside the editor, deliberately,
//: and so does every key this file's own delegated handlers listen for: F8,
//: Escape, Tab and the arrows are all longer than one character.
function docGuardGlobalShortcuts(host) {
  if (!host || host.dataset.shortcutGuard === "1") return;
  host.dataset.shortcutGuard = "1";
  host.addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.key.length !== 1) return;
    typingBurst.at = performance.now();
    event.stopPropagation();
  });
}

//: **Light and dark, without a hook into settings.js.** The appearance code
//: writes the resolved mode onto `<html data-mode>`; watching that attribute
//: is one observer here rather than a call added over there, and it catches
//: every route into a mode change (the toggle, the settings radio, the OS
//: following "System") because all of them go through that one write.
let docAppearanceWatcher = null;

function docWatchAppearance() {
  if (docAppearanceWatcher || typeof MutationObserver !== "function") return;
  docAppearanceWatcher = new MutationObserver(() => {
    if (!docCmView || !window.CM6 || !docCmParts.theme) return;
    docCmView.dispatch({ effects: docCmParts.theme.reconfigure(docCmThemeKept(window.CM6)) });
  });
  docAppearanceWatcher.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-mode", "data-theme"],
  });
}

//: **How a file's text is drawn, in the wrap compartment** (INBOX 402):
//: prose wraps always; any other type wraps when Alt+Z (or the menu's row)
//: says so, and shows its spaces and tabs when "Show whitespace" does. Both
//: are per-viewer preferences, remembered like the other writing switches.
function docCmDrawFor(CM, type) {
  const parts = [];
  if (type.previewable || docToolPref("codeWrap", false)) parts.push(CM.view.EditorView.lineWrapping);
  if (!type.previewable && docToolPref("whitespace", false)) parts.push(CM.view.highlightWhitespace());
  return parts;
}

//: Flip one of the two, or set it: the preference, the view, the menu's
//: checkbox, in that order. Refused for prose, which has no such switch.
function docToggleCodeDraw(name, on) {
  const type = docFileType();
  if (type.previewable) return false;
  const next = on === undefined ? !docToolPref(name, false) : Boolean(on);
  docSaveToolPref(name, next);
  const CM = window.CM6;
  if (docCmView && CM && docCmParts.wrap) {
    docCmView.dispatch({ effects: docCmParts.wrap.reconfigure(docCmDrawFor(CM, type)) });
  }
  const box = $(name === "codeWrap" ? "doc-code-wrap" : "doc-whitespace");
  if (box) box.checked = next;
  return true;
}

$("doc-line-numbers")?.addEventListener("change", () => docToggleLineNumbers());
$("doc-code-wrap")?.addEventListener("change", (event) => docToggleCodeDraw("codeWrap", event.target.checked));
$("doc-whitespace")?.addEventListener("change", (event) => docToggleCodeDraw("whitespace", event.target.checked));

//: The file type changed while the document was open: the language and the
//: wrapping follow it. Reconfigured rather than rebuilt, so the caret, the
//: scroll position and the undo history survive.
//:
//: The view is read here as well as the type, because Plain is defined as
//: "no language at all" and a file-type change while Plain is on must not
//: quietly turn the highlighting back on.
function docCmSyncFileType() {
  const CM = window.CM6;
  if (!docCmView || !CM || !docCmParts.language) return;
  const type = docFileType();
  const effects = docCmLanguageEffects(CM);
  const typeChanged = docCmChanged("type", `${type.ext}|${docView === "plain"}`);
  if (typeChanged) {
    effects.push(docCmParts.wrap.reconfigure(docCmDrawFor(CM, type)));
    if (docCmParts.code) effects.push(docCmParts.code.reconfigure(docCodeTools(CM)));
  }
  if (effects.length) docCmView.dispatch({ effects });
  //: After, not in the same transaction: a nested compartment keeps its content when its parent is reconfigured, so the slot still held the previous type's pass (L-documents-278).
  if (typeChanged) window.docIdeExtensions?.reconfigure();
}

//: **What Plain means, in one function.** The owner: "I want to be able to
//: use the documents tab as a plain text editor like before as a view option
//: (not the defaul though)."
//:
//: "Like before" is the textarea: characters, a caret, and nothing colouring
//: or hiding any of them. Live already answers "render as I write" and Source
//: answers "show me the markdown", but Source still runs the markdown grammar,
//: so a heading is bold and a fence is tinted, which is not what "plain" is
//: asking for. Plain is the same editor with the language compartment empty:
//: no grammar, so no highlighting, no folding by syntax and no bracket
//: matching, and every other thing the editor does (undo, find, the findings,
//: the line numbers, autosave) is untouched. That is the smallest honest
//: definition, and it is one compartment rather than a fourth surface.
//: `docCmLanguageKey.grammarLate`: a long document's state is built without its grammar, which comes a task later (`docResetDocument`, L-documents-1340).
function docCmViewLanguage(CM) {
  if (docView === "plain" || docCmLanguageKey.grammarLate) return [];
  const ext = docFileType().ext;
  if (ext === "php" && !CM.php) docCmParts.loadPhp();
  return docCmLanguageFor(CM, ext);
}

//: The view changed, so what the editor is allowed to highlight may have. One
//: effect, not a rebuild: the caret, the scroll position and the undo history
//: all survive a hop into Plain and back.
function docCmSyncLanguage() {
  const CM = window.CM6;
  if (!docCmView || !CM || !docCmParts.language) return;
  const effects = docCmLanguageEffects(CM);
  if (!effects.length) return;
  docCmView.dispatch({ effects });
  docCmSyncCodeTools();
  window.docIdeExtensions?.reconfigure();
}

//: **A setting the view already has is not sent again** (lagfix-1031:
//: `syncDocFileType` cost 26 to 364 ms on an open, and a CPU profile of twelve
//: opens put 213 of its 367 ms in `docCmSyncFileType`, in CodeMirror reading the
//: DOM selection after the dispatch). Every reconfigure is a transaction, so
//: `setDocView`, `docCmSyncFileType` and `docCmApplySpellcheck` each sent
//: theirs on every open, and opening a second Markdown file paid for changes
//: that changed nothing. Each is a pure function of the view and a small key
//: (extension and Plain, or the spellcheck answer), so that pair is the memo:
//: a new view (the engine remounted) never matches the old one.
const docCmApplied = new Map();
function docCmChanged(name, key) {
  const last = docCmApplied.get(name);
  if (last && last.view === docCmView && last.key === key) return false;
  docCmApplied.set(name, { view: docCmView, key });
  return true;
}

//: What the language compartment holds: Plain's nothing, a long file's grammar still to come, or the type's grammar.
function docCmLanguageKey() {
  if (docView === "plain") return "plain";
  return docCmLanguageKey.grammarLate ? "deferred" : docFileType().ext;
}
docCmLanguageKey.grammarLate = false;

function docCmLanguageEffects(CM) {
  if (!docCmChanged("language", docCmLanguageKey())) return [];
  return [docCmParts.language.reconfigure(docCmViewLanguage(CM))];
}

//: The line-number preference, applied to the engine. `applyDocGutter` still
//: owns the *decision* (and the two note editors' own columns); this is only
//: how it reaches the view.
//: The one reading of the line-number preference that both the gutter itself
//: and the decorations that have to dodge it go through, so the two cannot
//: disagree about whether there are numbers on screen.
function docFenceGutterOn() {
  return docGutterWanted(!docFileType().previewable);
}

function docCmSyncGutter() {
  const CM = window.CM6;
  if (!docCmView || !CM || !docCmParts.gutter) return;
  if (docCmPartIs(docCmParts.gutter, docFenceGutterOn())) return;
  docCmView.dispatch({ effects: docCmParts.gutter.reconfigure(docCmGutter(CM)) });
}

//: **The gutter: numbers and folding, together, because they share a lane.**
//:
//: Decision 7 puts folding behind the same preference the line numbers are
//: behind, and that is not an arbitrary pairing: a fold arrow needs a column
//: to live in, and a column of arrows beside prose that has no numbers in it
//: is a strip of chevrons with nothing to anchor them. One choice, one lane,
//: `applyDocGutter` still owns the decision.
function docCmGutter(CM) {
  if (!docFenceGutterOn()) return [];
  //: **Only the gutter is in the gutter.** Folding itself moved into the base
  //: extensions when callouts became foldable (Phase 3 item 2): every fold
  //: this editor offers lived in here, so a markdown document, which opens
  //: with the line numbers off, had no folding at all and a callout's toggle
  //: would have been a chevron that did nothing. The arrow in the margin is a
  //: gutter control and stays; what it operates is not.
  //: **The arrow is an icon, not a character** (the owner, 2026-09-21: "make
  //: these dropdown arrows actually aligned and proper icons"). CodeMirror's
  //: `foldGutter` draws a text triangle by default, which rendered as a typed
  //: "v" in this app's font: the exact shape `tests/test_no_glyph_icons.py`
  //: exists to keep out, sitting beside a column of numbers it could not line
  //: up with because a glyph's box is its font's business, not the line's.
  //: `markerDOM` hands it the app's own caret instead, and the rule for
  //: `.cm-foldGutter` below gives the lane a box the size of a line so the
  //: arrow sits on the text it folds rather than near it.
  const markerDOM = (open) => {
    const icon = document.createElement("i");
    icon.className = `ph ph-caret-${open ? "down" : "right"} cm-fold-caret`;
    //: A name, not a hidden icon: the press target is the gutter cell, which holds only this (L-documents-2047).
    icon.setAttribute("role", "img");
    icon.setAttribute("aria-label", open ? "Fold" : "Unfold");
    icon.title = open ? "Fold" : "Unfold";
    return icon;
  };
  return [CM.view.lineNumbers(), CM.view.highlightActiveLineGutter(), CM.view.highlightActiveLine(), CM.language.foldGutter({ markerDOM })];
}

//: **A note box's numbers are the view's own** (INBOX 590). The capture box
//: and the note edit form used to number the editor from outside, with the
//: `.doc-gutter` column beside it copying the *hidden* textarea's metrics: a
//: 16px "1" beside 14.72px text, one number per hard line however many rows a
//: wrapped line took. `lineNumbers()` inside the view draws one number per
//: line at that line's own height, wrapped or not, the same column the
//: documents editor has; the outside column stays for the textarea before
//: the editor mounts (`.gutter-wrap:has(.cm-editor)` hides it after).
function noteSurfaceGutter(CM, host) {
  if (!host.closest?.(".gutter-wrap") || docGutterPref() !== "1") return [];
  return [CM.view.lineNumbers(), CM.view.highlightActiveLineGutter(), CM.view.highlightActiveLine()];
}
