// documents-file-kind.js: what kind of file a document is (code, markdown, diagram), the file-type menu and its load-time wiring.
// Moved out of documents.js whole (L-documents-117) and wrapped: only what other files call goes on `window`.
(() => {
  // --- what kind of file this document is ----------------------------------------
  //
  // A document used to be markdown and only markdown. Asked for directly: the
  // editor should handle code too, line numbers, language detection, Ctrl+/
  // commenting, indent and dedent, the type should be changeable, and a new
  // document should be creatable "of any filetype though it should default to
  // md".
  //
  // The table comes from `GET /documents/file-types` rather than being written
  // out here, and that is not tidiness. Indenting and comment-toggling happen
  // inside a keydown handler and cannot wait for a round trip, so the frontend
  // genuinely needs the whole table, which means either fetching it or keeping
  // a second copy. A second copy is a second thing to update, and the failure
  // mode of the two disagreeing is Ctrl+/ inserting the wrong comment marker
  // into someone's file. So: fetched once, cached here.

  //: The served file-type table, `docFileTypes`, lives in library.js with its
  //: loader: the Library's list names a code file's lines and kind before the
  //: editors load (1031 CE8).
  //: The picker's state: `pending` is the type a blank page was started as (New's
  //: caret, or the foot's button before anything is typed; null means markdown,
  //: cleared when a document is shown); `menu` and `opener` are the foot's own.
  const docTypeState = { pending: null, menu: null, opener: null };

  //: Markdown's own entry, used before the fetch lands. Everything that reads a
  //: file type has to work on the very first paint, and a null here would mean
  //: a guard at every call site instead of one honest default in one place.
  const DEFAULT_FILE_TYPE = {
    ext: "md",
    label: "Markdown",
    line_comment: "",
    block_comment: ["<!-- ", " -->"],
    indent: "  ",
    previewable: true,
  };

  // Called from loadDocuments (i.e. whenever the Documents tab is opened) rather
  // than once at load, and a no-op once the table is in hand.
  //
  // It *was* called once at the bottom of this file, and a browser found what
  // reading it could not: at that point the app has not been unlocked, so the
  // fetch 401s, `docFileTypes` is set to [], and nothing ever asks again. The
  // picker stayed an empty <select> for the whole session, every option gone,
  // no error anywhere, and the code reads as correct at every line. Same shape as
  // the app.js comment about a stale token firing "a dozen requests before the
  // user has unlocked anything"; this was the same mistake in a new file.
  // Hanging it off the tab load means the first request is always authenticated,
  // and a failed one is retried the next time you open the tab instead of
  // poisoning the cache for good.
  async function loadDocFileTypes() {
    //: The prose pass only when the table has just landed (an open document was read as markdown until then): with it
    //: in hand already, every open ran the pass itself (`renderDocTools`), so a tab visit ran it twice (L-world-class-40).
    const had = docFileTypes.length > 0;
    await loadDocTypeTable();
    if (!docFileTypes.length) return;
    docTypeMount();
    syncDocFileType({ prose: !had });
  }

  //: The open document's type, never null. Falls back to markdown for a
  //: document saved before file types existed, for an unknown extension, and
  //: for the window between load and the fetch above landing.
  function docFileType() {
    //: A blank page (no `currentDoc` yet) takes the type picked for it, so the
    //: first keystroke creates a file of that type (`docTypeState.pending`).
    const ext = (currentDoc ? currentDoc.file_type : docTypeState.pending) || "md";
    return docFileTypes.find((t) => t.ext === ext) || DEFAULT_FILE_TYPE;
  }

  //: How long a document may be, by what it is (L-documents-291): prose 500,000, a code file 2,000,000.
  //: The server's pair is `filetypes.MAX_PROSE_CHARS` and `MAX_CODE_CHARS` (tests/test_document_limits_291.py keeps them equal).
  const DOC_MAX_CHARS = { prose: 500000, code: 2000000 };
  function docMaxChars(type = docFileType()) {
    return type.previewable || type.ext === "mmd" ? DOC_MAX_CHARS.prose : DOC_MAX_CHARS.code;
  }

  //: What the foot's button does: on an open document the type changes and is
  //: saved at once (a mode that has visibly switched but not persisted is one
  //: reload away from silently reverting); on a blank page it is the type the
  //: first keystroke will create.
  async function docTypeChoose(ext, quiet = false) {
    if (!currentDoc) {
      docTypeState.pending = ext === "md" ? null : ext;
      docSetPlaceholder(docBlankPlaceholder());
      syncDocFileType({ prose: false });
      return;
    }
    const before = currentDoc.file_type || "md";
    if (before === ext) return;
    currentDoc = { ...currentDoc, file_type: ext };
    //: A file nobody has named takes its new kind's name.
    if (docNextName.unnamed($("doc-title").value)) $("doc-title").value = docNextName(ext);
    syncDocFileType();
    await saveDocument({ silent: true });
    //: A type change swaps the editor, the toolbar and the run panel, so it says so and can be taken back (L-documents-163).
    if (!quiet) offerUndo(`Changed the file type to .${ext}`, `Now a .${ext} file.`, () => docTypeChoose(before, true), () => docTypeChoose(ext, true));
  }

  docTypeState.choose = docTypeChoose;

  function docBlankPlaceholder() {
    return docTypeState.pending
      ? `Start typing and a new .${docTypeState.pending} file is created for you.`
      : "Start typing and a new document is created for you.\n\nType / for headings, lists and tables. Markdown works too.";
  }

  //: Both pickers are built once the table has arrived (`loadDocFileTypes`).
  function docTypeMount() {
    const foot = $("doc-type-slot");
    if (foot && !foot.firstChild) {
      const { wrap, opener, menu } = docTypeMenu(docTypeChoose, "File type of this document");
      docTypeState.menu = menu;
      docTypeState.choose = docTypeChoose; //: what a row does, for a sweep that skips the menu (`docopen.js`).
      docTypeState.opener = opener;
      opener.id = "doc-type-button";
      opener.classList.remove("icon-only", "kebab-opener", "ghost", "small");
      opener.classList.add("doc-statusbar-item", "doc-statusbar-button", "doc-type-button");
      foot.replaceChildren(wrap);
    }
    const head = $("doc-new-type-slot");
    if (head && !head.firstChild) {
      const { wrap, opener } = docTypeMenu((ext) => startBlankDocument(ext), "Start a document of another type");
      opener.id = "doc-new-type";
      opener.classList.remove("icon-only");
      opener.classList.add("split-button-caret");
      setLabel(opener, "ph:caret-down");
      opener.title = "New document of another type";
      head.replaceChildren(wrap);
    }
    //: Under 16rem the head's help, template and diagram buttons fold into this ⋯ (CSS `.doc-head-more`); it presses the real buttons.
    const tools = document.querySelector("#doc-sidebar-list .doc-head-tools");
    if (tools && !tools.querySelector(".doc-head-more")) {
      const press = (selector) => () => document.querySelector(selector)?.click();
      const more = kebabMenu(
        [
          { label: "ph:question About this list", run: press("#doc-sidebar-list .doc-head-tools .graph-help-toggle") },
          { label: "ph:layout New from a template", run: press("#doc-new-template") },
          { label: "ph:flow-arrow New diagram", run: press("#doc-new-diagram") },
        ],
        "More about the document list",
      );
      more.querySelector("button").id = "doc-head-more-button";
      more.classList.add("doc-head-more");
      tools.append(more);
    }
  }

  //: **Every way to run, behind Run's own caret** (the owner, 2026-12-22): tests and Debug were rows two levels down in More,
  //: and running some lines or one cell had a key and no control. A row's icon, key and act are the command's own.
  function docRunMenuRow(id, label, group) {
    const command = DOC_COMMANDS.find((row) => row.id === id);
    return { label: `${command.icon} ${label}`, keys: command.keys === "none" ? "" : command.keys, group, run: command.run };
  }

  //: documents-code-data.js, on its first use.
  async function docRunDataLoad(then) {
    if (await lazyScript("/js/documents-code-data.js")) return then(window.docRunData);
    toast("Notebook data did not load. Try again.", "info");
  }

  //: A name a run or the console did not find: the console's own line goes with it, so it can be asked again.
  function docRunNameHint(text, log) {
    const typed = log === docRun.consoleLog ? DOC_PANEL.history[docConsoleLang()].at(-1) || "" : "";
    setTimeout(() => docRunDataLoad((data) => data.hint(text, log, typed)));
  }

  function docRunMenuRows() {
    const { ext } = docFileType();
    const cells = /^\s*(?:#|\/\/|--)\s*%%/m.test(docCmView ? docStr(docCmView.state.doc) : "");
    const way = docRunWay(ext);
    const page = Boolean(way.preview) || ext === "html";
    //: Tests and Debug are always listed: where a type has none, the row is muted and says why.
    const offered = (id, label, cannot) => {
      const muted = cannot && { disabled: true, description: cannot, keys: "", run: () => toast(cannot, "info") };
      return { ...docRunMenuRow(id, label, "run"), ...muted };
    };
    const input = { label: "ph:keyboard Input lines", title: `The lines ${docRunReads()} reads`, group: "with" };
    input.run = () => {
      if (!docRun) docPanelToggle("output");
      docRunShowStdin(docRun?.stdinWrap.classList.contains("hidden"));
    };
    return [
      //: Shift+Enter with nothing selected is a new line, so that row shows no keys.
      !page && (docCmView?.state.selection.main.empty ? { ...docRunMenuRow("run-selection", "Run this statement", "run"), keys: "" } : docRunMenuRow("run-selection", "Run selected lines", "run")),
      cells && docRunMenuRow("run-cell", "Run this cell", "run"),
      offered("run-tests", "Run tests", way.no_tests),
      offered("debug", "Debug", way.no_debug),
      docRunReads() && input,
      way.debug && docRunMenuRow("run-data", "Notebook data", "with"),
      !page && docRunMenuRow("run-timeout", `Time limit, ${DOC_RUN_TIMEOUT_MS / 1000} seconds`, "with"),
      docRunMenuRow("panel", `${docRun ? "Hide" : "Show"} the panel`, "panel"),
    ].filter(Boolean);
  }

  function docRunMenuMount() {
    const slot = $("doc-run-more-slot");
    if (!slot || slot.firstChild) return;
    const wrap = kebabMenu([], "More ways to run");
    const opener = wrap.firstElementChild;
    const menu = opener.nextElementSibling;
    opener.id = "doc-run-more";
    opener.classList.remove("icon-only", "ghost", "kebab-opener");
    opener.classList.add("split-button-caret");
    setLabel(opener, "ph:caret-down");
    //: Read at the press: the file's kind, its cells, the limit and the panel all change under the menu.
    opener.addEventListener("click", () => {
      menu.replaceChildren();
      kebabMenu.rows(menu, docRunMenuRows());
    }, true);
    slot.replaceChildren(wrap);
  }

  //: **How many problems, with the panel closed** (VS Code's own corner): the status bar's count, which opens the list.
  function docProblemsChip(count, errors, unchecked) {
    let chip = $("doc-problems-chip");
    if (!chip) {
      chip = Object.assign(document.createElement("button"), { id: "doc-problems-chip", type: "button", className: "doc-statusbar-item doc-statusbar-button" });
      chip.title = `Problems (${DOC_PANEL_TABS.find((tab) => tab.id === "problems").keys})`;
      chip.hidden = true;
      chip.setAttribute("aria-expanded", "false");
      chip.addEventListener("click", () => docPanelToggle("problems"));
      $("doc-py-chip")?.before(chip);
    }
    chip.classList.toggle("is-clear", !count);
    chip.dataset.tone = !count ? "" : errors ? "error" : "warn";
    setLabel(chip, unchecked ? "ph:minus-circle Not checked" : count ? `ph:${errors ? "x-circle" : "warning"} ${nounCount(count, "problem")}` : "ph:check-circle No problems");
    return chip;
  }
  docProblemsChip.type = (type) => {
    docProblemsChip(0).hidden = type.previewable || ["txt", "csv", "mmd"].includes(type.ext);
    docProblemsRender();
  };

  //: The foot's button names the type and its row wears the check. Only when the
  //: type changed: opening one more document of the same type writes nothing.
  function docTypeSync(type) {
    const opener = docTypeState.opener;
    if (!opener || opener.dataset.ext === type.ext) return;
    if (opener.dataset.ext) document.dispatchEvent(new Event("doc-typed")); //: a split editor carries its language (documents-ide.js)
    opener.dataset.ext = type.ext;
    setLabel(opener, `ph:${type.icon || "file-code"} ${type.label}`);
    opener.title = `File type: ${type.label} (.${type.ext}). Press to change it`;
    //: The name starts with the words drawn on the button (DC5, label-content-name-mismatch).
    opener.setAttribute("aria-label", `${type.label}, file type`);
    //: The menu itself, not `nextElementSibling`: an open menu is moved to `<body>`.
    const menu = docTypeState.menu;
    menu?.querySelector('[aria-current="true"]')?.removeAttribute("aria-current");
    menu?.querySelector(".doc-type-check")?.remove();
    const row = menu?.querySelector(`[data-doc-type="${type.ext}"]`);
    if (!row) return;
    row.setAttribute("aria-current", "true");
    const check = document.createElement("i");
    check.className = "ph ph-check ph-trail doc-type-check";
    check.setAttribute("aria-hidden", "true");
    row.append(check);
  }

  // Everything about the editor that depends on the type, applied in one place
  // so a type change and opening a document of that type cannot diverge.
  //: `prose: false` from `openDocument`, whose queued `renderDocTools` runs
  //: the same check a frame later (DOCUMENTS 25 row 7).
  //: The prose-only rows of the ⋯ menu: the image bundle, the Word file (`docCodeExportRefused`) and the heading map, which
  //: read `#` lines. Print stays: a code file prints its own listing (documents-print.js). A slide deck is made from headings,
  //: so plain text and CSV have none; the image bundle is markdown's alone, the server answers 400 to any other type (L-documents-2128).
  function docSyncExportRows(type) {
    for (const id of ["doc-export-word", "doc-map-headings", "doc-styles-row"]) $(id)?.classList.toggle("hidden", docIsCodeFile());
    $("doc-export-slides")?.classList.toggle("hidden", docIsCodeFile() || ["txt", "csv"].includes(type.ext));
    $("doc-export-zip")?.classList.toggle("hidden", type.ext !== "md");
    $("doc-export-txt")?.classList.toggle("hidden", type.ext !== "md");
  }
  function syncDocFileType({ prose = true } = {}) {
    const type = docFileType();
    docTypeSync(type);
    window.docViewSize?.applyPage?.();
    docSetPlaceholder(docPlaceholderFor(type));

    // A code file has no rendered form. Offering Live and Split for one is
    // offering to show a wall of escaped source, so those two options are
    // disabled rather than hidden (hidden controls that come and go make a
    // toolbar feel unstable), and a document already in one of them is moved
    // back to Source rather than left looking at nothing.
    if (type.ext === "mmd") syncDocFileType.diagramSeg($("doc-diagram-seg"));
    for (const button of document.querySelectorAll("#doc-view-seg [data-doc-view], #doc-diagram-seg [data-doc-view], #doc-view-menu [data-doc-view]")) {
      // The Edit group button is never disabled: setDocView maps it to Source
      // for a file with no rendered form, which is the mode it must reach.
      if (button.dataset.docViewGroup) continue;
      //: Plain is offered for a code file as readily as Source: "use the
      //: documents tab as a plain text editor" is exactly the thing you would
      //: want on a `.csv` or a `.php` the bundle has no mode for.
      button.disabled = !docViewState.allows(type, button.dataset.docView);
      //: A phone's "Edit as" row for a view this file cannot take is not drawn: it did nothing (L-documents-211).
      for (const row of document.querySelectorAll(`[data-click-proxy="#doc-view-menu [data-doc-view=${button.dataset.docView}]"]`)) row.classList.toggle("hidden", button.disabled);
      //: The sentence is the description; the title stays a short name (the comma runs the attribute first).
      const why = type.ext === "mmd" ? "A diagram has Picture, List, Split and Source." : `A .${type.ext} file has no formatted view. This is for markdown.`;
      button.title = button.disabled
        ? (button.setAttribute("aria-description", why), "Not for this file")
        : (button.setAttribute("aria-description", button.dataset.docDesc), button.dataset.docTitle || button.title);
    }
    //: A diagram's seg is Picture, List and Source (R7; Canvas and Blocks until INBOX 1661 i): the Edit and Read well gives way to it.
    if ($("doc-diagram-seg")) ($("doc-diagram-seg").hidden = type.ext !== "mmd", $("doc-view-seg").hidden = type.ext === "mmd" || !docViewState.allows(type, "rendered"));
    //: A file with no rendered form has one view, so Edit and Read are not drawn (a phone gave its name 10 px, L-documents-210).
    docViewState.syncCluster(type.ext);
    //: A diagram opens in Blocks the first time its type is synced after another type.
    const toDiagram = type.ext === "mmd" && docViewState.type !== "mmd";
    docViewState.type = type.ext;
    if (!docViewState.allows(type, docView) || toDiagram) setDocView(type.ext === "mmd" ? "canvas" : "source");
    //: And back: a markdown type again, and Source was only the code file's.
    else if (type.previewable && docViewState.held) setDocView(docDefaultView());
    //: The engine's own language and wrapping, where it is mounted.
    docCmSyncFileType();
    docCmApplySpellcheck();

    // The formatting toolbar is markdown syntax. In a .py file every button on
    // it inserts something wrong.
    $("doc-toolbar")?.classList.toggle("hidden", !type.previewable);
    docSyncFormatShow();
    //: And the other way round: Format lays out code, and has nothing to say
    //: to prose, plain text or a CSV. The pair swap in one place, so a
    //: document never shows both or neither.
    $("doc-code-format")?.classList.toggle("hidden", type.previewable || ["txt", "csv"].includes(type.ext));
    docSyncExportRows(type);
    //: Grid is the csv and tsv document's (documents-csvgrid.js); a grid still showing another file closes.
    for (const grid of document.querySelectorAll("#doc-csv-grid, [data-click-proxy=doc-csv-grid]")) grid.classList.toggle("hidden", type.ext !== "csv");
    if (docViewState.csvGrid?.isOpen() && (type.ext !== "csv" || docViewState.csvGrid.forDoc() !== (currentDoc?.id ?? null))) docViewState.csvGrid.close();
    $("doc-run-split")?.classList.toggle("hidden", !type.run);
    docRunMenuMount();
    docProblemsChip.type(type);
    docRunSyncAvailability(type);
    //: Wrapping and whitespace are about a file that does not wrap by itself:
    //: every type but prose, plain text and CSV included (INBOX 402).
    for (const id of ["doc-code-wrap-row", "doc-whitespace-row", "doc-minimap-row"]) $(id)?.classList.toggle("hidden", type.previewable);
    //: Text size, line spacing and the formatting toolbar act on prose only (a code file's gutter is measured from its font, and the toolbar
    //: is markdown): hidden, not left to do nothing (L-documents-280).
    for (const id of ["doc-text-size", "doc-line-spacing", "doc-toolbar-mode"]) $(id)?.classList.toggle("hidden", !type.previewable);

    // Line numbers, and the monospace/tab behaviour that goes with them.
    //: On the fallback textarea only. CodeMirror owns its own `class` and
    //: rewrites it on every focus change, so a class toggled onto the view's
    //: DOM is gone at the first focus; the engine's `doc-content-code` is
    //: declared through `editorAttributes` (documents-ide.js, `docIdeSlot`),
    //: mounted with the code tools on exactly the types this is true for.
    const code = !type.previewable;
    docBoxEl()?.classList.toggle("doc-content-code", code);
    $("tab-documents")?.classList.toggle("doc-is-code", code);
    //: A diagram's page is its own (INBOX 1679): the prose editor's Format, Assistant, Snippets, How to edit and Focus go (library-lazy.css), and the
    //: preview, which holds the builder, is no tab stop of its own, so Tab runs title, the seg, About, More, Add box, first block.
    $("tab-documents")?.classList.toggle("doc-is-diagram", type.ext === "mmd");
    //: The help popover is moved to <body> while it is open, out from under #tab-documents, so it carries the kind itself (L-documents-1546).
    $("doc-dock-help").classList.toggle("doc-is-code", code);
    $("doc-dock-help").classList.toggle("doc-is-diagram", type.ext === "mmd");
    if ($("doc-preview")) $("doc-preview").tabIndex = type.ext === "mmd" ? -1 : 0;
    //: The code panel (INBOX 788) comes back with a code file if it was open,
    //: and the sections tab with a prose document (INBOX 904 B18); its words
    //: and way in follow the type either way.
    const opener = $("doc-code-snippets-open");
    if (opener) {
      opener.title = code
        ? "Snippets: insert or save one"
        : "Sections: insert or save one";
      opener.setAttribute("aria-label", code ? "Snippets" : "Sections");
    }
    //: Two prefs, because a code file left with its panel open must not open
    //: a column beside every prose document the person opens next.
    const sidePref = prefs.get(code ? "docCodeSide" : "docSectionsSide", "");
    if (sidePref) docCodeSideFrom(sidePref, true);
    else if (typeof docKit !== "undefined" && docKit.tab) docCodeSideClose();
    applyDocGutter();
    //: The status bar names the type and counts the text, so it follows every type sync (a new page, a switch): it kept the last file's "9 lines · JavaScript".
    renderDocCounts();

    // A menu row, so it can say the whole thing rather than "⬇ .py".
    // `setLabel` because `textContent` here would wipe the icon element the
    // markup puts in front of the words.
    setLabel($("doc-export-md"), `ph:download-simple Download as .${type.ext}`);
    $("doc-export-md").title = `Download as a .${type.ext} file`;
    for (const id of ["doc-export-svg", "doc-export-picture", "doc-copy-picture"]) $(id)?.classList.toggle("hidden", type.ext !== "mmd");
    document.querySelector(".doc-diagram-export")?.classList.toggle("hidden", type.ext !== "mmd");
    //: A diagram's head menu keeps what is a verb on a diagram (Download first, Connections, History, Delete): the editor and writing
    //: switches, Read aloud and Extract notes mean nothing for a picture (OPEN W18, Q26: hide the file chrome).
    for (const el of [...(syncDocFileType.groups || []), $("doc-read-aloud"), $("doc-extract")]) el?.classList.toggle("hidden", type.ext === "mmd");
    //: Rows that read or reshape prose mean nothing in a code file (L-documents-211); `hidden`, since the group flyout leaves `#tab-documents`.
    for (const id of ["doc-extract", "doc-read-aloud", "doc-dim-others", "doc-serif", "doc-margin-reader", "doc-autocorrect-row", "doc-autocorrect-here-row", "doc-goal-row"]) $(id)?.classList.toggle("hidden", code || type.ext === "mmd");

    //: **The prose check depends on the type, so a type change has to re-run
    //: it.** `openDocument` gets this through `renderDocTools`; changing the
    //: type of a document already open never did, and that was invisible while
    //: the findings only ever appeared in a panel nobody had open. They are
    //: drawn *on the document* now, so switching a markdown file to `.py` left
    //: squiggles under words in code until this ran: `renderDocProse` empties
    //: the findings for a code file, and the decorations go with them.
    if (prose) renderDocProse();
  }

  //: A diagram's Picture, List and Source (R7) are made the first time a diagram opens, not shipped in
  //: the page (the boot element cap), on syncDocFileType, its one caller, not the shared scope; the stashed title and the click are what the page-load loop gives the others.
  syncDocFileType.diagramSeg = function (seg) {
    if (!seg || seg.firstElementChild) return;
    for (const [mode, icon, label, title] of [
      ["canvas", "graph", "Picture", "Picture first: the drawing is wide, with a narrow list of its blocks beside it"],
      ["blocks", "list-bullets", "List", "List first: the blocks list is wide, with the drawing beside it"],
      ["source", "code", "Source", "The diagram as text, with its picture"],
    ]) {
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.docView = mode;
      button.title = title;
      button.dataset.docTitle = title;
      const glyph = document.createElement("i");
      glyph.className = `ph ph-${icon} ph-lead`;
      glyph.setAttribute("aria-hidden", "true");
      button.append(glyph, ` ${label}`);
      //: A phone has no wide list column: List opens the Blocks sheet the toolbar's list button opens,
      //: and focus comes back here (L-documents-127: List was pressed and nothing changed).
      button.addEventListener("click", () => {
        const sheet = mode === "blocks" && document.querySelector(".dgm-phonelist .dgm-listbtn");
        if (!sheet?.checkVisibility()) return setDocView(mode);
        sheet.returnTo = button;
        sheet.click();
        sheet.returnTo = null;
      });
      seg.append(button);
    }
    seg.addEventListener("keydown", (event) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
      const all = [...seg.children];
      const next = step && all[all.indexOf(document.activeElement) + step];
      if (!next) return;
      event.preventDefault();
      next.focus();
      next.click();
    });
  };

  // The dock's kebab closes when you pick something from it, and when you click
  // away: `<details>` gives everything else (open on click and on Enter/Space,
  // close on Escape, the ARIA) and neither of those two.
  //: **A pick hides its own row**, so focus fell to `<body>` after Copy app link, Print and Delete
  //: (L-documents-195): it goes back to the menu's button unless the action put it somewhere.
  //: Delete and Print settle after their dialogs, so they say when with `doc-menu-done`.
  const docMenuDone = () => {
    const at = document.activeElement;
    if (!at || at === document.body || !at.checkVisibility() || at.closest("#doc-history-dialog")) document.querySelector("#doc-dock-menu > summary")?.focus();
  };
  document.addEventListener("doc-menu-done", docMenuDone);
  //: A dialog a row opened gives the focus back to the menu's button: its own row is hidden again.
  //: Heard on the way down (`close` does not bubble), while the history sheet still
  //: holds the focus it is about to drop.
  document.addEventListener("close", (event) => ["doc-history-dialog", "doc-word-goal-dialog"].includes(event.target.id) && docMenuDone(), true);
  document.getElementById("doc-dock-menu")?.addEventListener("click", (event) => {
    //: Except the switches. Every other row here does one thing and is finished,
    //: so closing is right; a switch has a state, and a menu that shuts on the
    //: click hides the only feedback the switch gives you.
    if (event.target.closest(".doc-dock-menu-check")) return;
    if (event.target.closest(".doc-dock-menu-item")) {
      document.getElementById("doc-dock-menu").open = false;
      setTimeout(docMenuDone);
    }
    //: A phone's row for a button the dock drops there (`data-click-proxy`, index.html) presses it,
    //: a task later: pressed inside this click, the page's outside-click close shut the help it opened.
    docMenuProxy(event);
  });
  const docMenuProxy = (event) => {
    const proxy = event.target.closest("[data-click-proxy]")?.dataset.clickProxy;
    if (proxy) setTimeout(() => (document.getElementById(proxy) || document.querySelector(proxy))?.click());
  };
  //: The card's `.card:has(details.dock-menu[open])`, as a class (07-whiteboard-misc.css says why).
  //: Both of the dock's menus (View, More): one opening as the other closes leaves the class on.
  for (const dockMenu of [document.getElementById("doc-view-menu"), document.getElementById("doc-dock-menu")]) {
    dockMenu?.addEventListener("toggle", () => {
      const card = dockMenu.closest(".card");
      card?.classList.toggle("doc-view-menu-open", Boolean(card.querySelector("details.dock-menu[open]")));
    });
  }
  document.addEventListener("click", (event) => {
    const menu = document.getElementById("doc-dock-menu");
    if (!menu?.open) return;
    //: The group flyouts are reparented to `<body>` while open (see
    //: `buildMenuGroupButton`), so a click inside one is not inside `menu` and
    //: the plain "clicked away" reading below would shut the whole thing before
    //: the row's own handler had run.
    const submenu = event.target.closest?.(".action-menu.submenu");
    if (submenu) {
      //: **And it is where a flyout row's close has to live**, for the same
      //: reason: nothing on the group or on `#doc-dock-menu` sees this click.
      //: The rules are the list's own, restated for rows that have moved into a
      //: flyout. A switch keeps the menu open, because a switch has a state you
      //: have to be able to see move and a menu that shuts on the click hides
      //: the only feedback it gives. A nested group opener is not a row. A row
      //: from one of *this* menu's flyouts closes it; one from some other
      //: menu's flyout is none of our business.
      if (!submenu.dataset.docDockSubmenu) return;
      if (event.target.closest(".doc-dock-menu-check")) return;
      if (!event.target.closest(".menu-item") || event.target.closest(".has-submenu")) return;
      menu.open = false;
      docMenuProxy(event);
      //: The flyout is on `<body>`, so closing the details left it drawn over the dialog the row opened (L-documents-1353).
      closeActionMenus();
      return;
    }
    if (menu.contains(event.target)) return;
    menu.open = false;
  });

  //: The formatting strip's menus (Highlight, Insert, the note strips' copies)
  //: shut on a press anywhere outside them, the editor included: `<details>`
  //: has no outside-press of its own and the click rule above is for the dock's
  //: kebab, so a menu opened over the page stayed open while you typed
  //: ("the highlight dropdown does not close on an outside press"). Capture,
  //: because the editor's own mousedown handling stops the event bubbling. The
  //: colour sheets are lists on `<body>`; a press in one is not outside.
  //: The slash menu, pressed away from: a bare "/" that opened it is not text
  //: the writer meant, so it comes back out. Capture, because the menu's own
  //: outside-press (editor.js) closes it and forgets the box before this runs.
  //: One with a word after it stays.
  document.addEventListener(
    "mousedown",
    (event) => {
      const { open, textarea, trigger } = editorMenuState;
      if (!open || trigger !== "/" || !textarea || $("editor-menu")?.contains(event.target)) return;
      const bare = editorTokenAt(textarea, "/");
      if (bare && !bare.fragment) setTimeout(() => editorSplice(textarea, bare.start, bare.start + 1, ""), 0);
    },
    true
  );
  document.addEventListener(
    "pointerdown",
    (event) => {
      const open = document.querySelectorAll("details.doc-toolbar-menu[open]");
      if (!open.length || event.target.closest?.(".select-menu, .action-menu")) return;
      for (const menu of open) if (!menu.contains(event.target)) menu.open = false;
    },
    true
  );

  //: **Five download rows into one** (INBOX 262, the owner: "I want to combine
  //: the "download as" options in it into a sub menu in that dropdown ... like
  //: the ones in the meatball dropdowns in the your notes page").
  //:
  //: Measured before: the menu is 706px tall in a 900px window at 1440px wide,
  //: 45 focusable rows, and on a taller, narrower window it runs to the bottom
  //: edge with a scrollbar of its own, which is what the report's screenshot
  //: shows. Four of those rows are the same verb.
  //:
  //: **The buttons are moved, not rebuilt.** They carry ids that this file
  //: binds handlers to and that `test_frontend_ids` and
  //: `test_frontend_handlers` both watch, so `buildMenuGroupButton` takes them
  //: as elements. Everything else is the notes kebab's own group recipe: hover
  //: or click to open, a flyout beside the row, an accordion at phone width,
  //: clamped to the window on both axes.
  //:
  //: Built once, at load, rather than per open: these rows are static markup
  //: and the groups are not rebuilt by anything.
  //: A row by its own id, or by the button it presses.
  const docMenuRow = (key) => (key instanceof HTMLElement ? key : document.getElementById(key) || document.querySelector(`#doc-dock-menu [data-click-proxy="${key}"]`));

  function foldDocMenuGroup(label, ids) {
    const list = document.querySelector("#doc-dock-menu .doc-dock-menu-list");
    if (!list) return;
    const rows = ids.map(docMenuRow).filter(Boolean);
    if (rows.length < 2 || typeof buildMenuGroupButton !== "function") return;
    //: Already folded: this is called once at load, but a second call would
    //: otherwise wrap a group inside a group.
    if (rows[0].closest(".menu-group")) return;
    //: **A marker, because the group takes the rows with it.**
    //: `buildMenuGroupButton` appends each element into the flyout, so by the
    //: time it returns, `rows[0]` is no longer a child of this list and
    //: `insertBefore(group, rows[0])` throws `NotFoundError`. That throw is
    //: not local: this runs at the top level of documents.js, so it took the
    //: rest of the file's initialisation with it (`storageInfo`,
    //: `DOC_VIEWS_UNRENDERED` and `docCmView` all failed to initialise, and
    //: the editor would not open). A comment node holds the place instead.
    const marker = document.createComment("menu group");
    list.insertBefore(marker, rows[0]);
    const group = buildMenuGroupButton(label, rows);
    list.insertBefore(group, marker);
    marker.remove();
    //: **Marked, so the document-level handler below can recognise its own
    //: flyouts.** A listener on `group` is never called once the flyout is
    //: open, and that is not a subtlety worth rediscovering: `buildMenuGroupButton`
    //: reparents the panel to `<body>` so it can escape a clipping ancestor, so
    //: a click inside it does not bubble through the group at all. The first
    //: version of this bound the close to `group` and looked right; measured,
    //: clicking "Dim all but this paragraph" inside its flyout left the menu
    //: open, and so did every download row.
    const panel = group.querySelector(".action-menu.submenu");
    if (panel) panel.dataset.docDockSubmenu = "1";
    //: **The flyout's keys (audit D48).** These rows are the dock's own buttons and
    //: switches, which carry no `role`, so the group's Right and Arrow keys (menus.js,
    //: `[role="menuitem"]` rows) found none and the focus never left the group row.
    //: The switch rows are `<label>`s, so the walk takes a button or a shown label's
    //: input; the code-only labels stay `.hidden` on a prose document.
    const trigger = group.firstElementChild;
    const rowsOf = () => [...panel.querySelectorAll("button, label:not(.hidden) > input")].filter((row) => row.getClientRects().length);
    trigger.addEventListener("keydown", (event) => {
      if (["ArrowRight", "Enter", " "].includes(event.key)) rowsOf()[0]?.focus();
    });
    panel.addEventListener("keydown", (event) => {
      const down = event.key === "ArrowDown";
      if (!down && event.key !== "ArrowUp") return;
      const rows = rowsOf();
      rows[(rows.indexOf(document.activeElement) + (down ? 1 : rows.length - 1)) % rows.length]?.focus();
    });
    return group;
  }

  //: The dock menu's Escape and Tab, ahead of the capture handler in navigation.js
  //: (a `window` capture listener runs before a `document` one). A group's flyout is
  //: drawn at `<body>`, so the first Escape in one closed the whole menu under it and
  //: left the flyout drawn; Tab walked off the end of the page. Both now close the
  //: flyout (`closeActionMenus` puts the focus back on its group row), Escape from
  //: inside one stops there, and Tab goes on from the group row.
  window.addEventListener(
    "keydown",
    (event) => {
      if ((event.key !== "Escape" && event.key !== "Tab") || !$("doc-dock-menu")?.open) return;
      const inside = event.target.closest?.(".action-menu.submenu[data-doc-dock-submenu]");
      closeActionMenus();
      if (inside && event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
      }
    },
    true
  );

  //: The diagram's two document controls are made here, not in index.html (CI: the boot document is capped at a
  //: fixed element count and slice 8's button and row, with their icons, were four over). Same ids, classes, labels and
  //: places as the markup had: New diagram right after New from a template, Download as .svg right before .png.
  (() => {
    const add = (anchor, where, el) => anchor?.[where](el);
    if (!$("doc-new-diagram")) {
      const b = document.createElement("button");
      b.id = "doc-new-diagram";
      b.className = "ghost small icon-only";
      b.type = "button";
      b.title = "New diagram";
      b.setAttribute("aria-label", "New diagram");
      //: Wired here, where it is made: documents-templates.js loads first (app.js's list), so its own lookup found no button.
      b.addEventListener("click", () => diagramModel.door({ doc: true }));
      const i = document.createElement("i");
      i.className = "ph ph-flow-arrow";
      i.setAttribute("aria-hidden", "true");
      b.append(i);
      add($("doc-new-template"), "after", b);
    }
    if (!$("doc-export-svg")) {
      const row = document.createElement("button");
      row.id = "doc-export-svg";
      row.className = "menu-item doc-dock-menu-item hidden";
      row.type = "button";
      row.title = "Download the diagram as an SVG picture";
      setLabel(row, "ph:file-svg Download as .svg");
      add($("doc-export-picture"), "before", row);
    }
  })();

  //: A code file's phone rows (L-documents-211): Go to line and Go to symbol have a key and no button, so a
  //: phone with no keyboard could not reach them. Made here for the boot document's element cap; shown by `.doc-code-only`.
  const DOC_CODE_PHONE_ROWS = [
    ["ph:arrow-line-down", "Go to line", () => window.CM6?.search.gotoLine(docCmView)],
    ["ph:tree-structure", "Go to symbol", () => docOpenSymbols()],
    ["ph:list-magnifying-glass", "Find uses", () => docShowReferences()],
    ["ph:pencil-simple", "Rename this name", () => docShowReferences.rename()],
  ];
  //: After Assistant, before Find: Snippets, Format and Assistant are the menu's first code rows (L-documents-2081), these follow them.
  const anchor = document.querySelector('[data-click-proxy="doc-find-toggle"]');
  const docCodeRows = [];
  for (const [icon, label, act] of DOC_CODE_PHONE_ROWS) {
    const row = document.createElement("button");
    row.className = "menu-item doc-dock-menu-item doc-code-only doc-phone-only";
    row.type = "button";
    setLabel(row, `${icon} ${label}`);
    row.addEventListener("click", () => setTimeout(act));
    anchor?.before(row);
    docCodeRows.push(row);
  }

  //: **Three groups, because fourteen rows do not fit on a laptop.** Reported
  //: twice: first that the menu "goes off the page", and after the downloads
  //: were folded, that it "is still almost off the bottom of the screen".
  //: Measured with the second report: the list is 562px of a 900px window at
  //: 1440 wide, and at 1024x720 it runs 32px past the bottom edge.
  //:
  //: The groups are the ones the markup already argued for in its own comments,
  //: not a fresh carve-up by row count. "What should be in front of you while
  //: you write" is what the dim/typewriter/serif trio was built as, and the two
  //: writing switches were put beside them for the same reason; they are one
  //: group. What is left of the view rows is what the *editor* shows rather
  //: than what the document is, so they are the other.
  //:
  //: `Connections`, `History`, `Extract notes` and `Delete document` stay in
  //: the list: each is a verb on this document, none is a preference, and
  //: hiding a one-off action behind a flyout costs a click every time to save a
  //: row once.
  //: **First in the list** (audit 1028 U32): taking a document out was the
  //: ninth row, behind the layout switches. The rows keep their markup order;
  //: the group is moved, so ids and handlers are untouched.
  const docDownloadGroup = foldDocMenuGroup("ph:download-simple Download or print", [
    "doc-export-md", "doc-export-word", "doc-export-txt", "doc-export-svg", "doc-export-picture", "doc-copy-picture", "doc-export-slides", "doc-export-zip", "doc-export-pdf",
  ]);
  docDownloadGroup?.parentElement?.prepend(docDownloadGroup);
  //: The goal's one door: the status bar shows a goal only while one is set (library-lazy.css).
  const docGoalRow = Object.assign(document.createElement("button"), { type: "button", className: "menu-item doc-dock-menu-item", title: "Set a word goal for this document" });
  docGoalRow.id = "doc-goal-row";
  docGoalRow.dataset.clickProxy = "doc-word-goal";
  setLabel(docGoalRow, "ph:flag Word goal");
  document.getElementById("doc-delete").before(docGoalRow);
  syncDocFileType.groups = [foldDocMenuGroup("ph:layout Page and toolbar", [
    "doc-width-menu", "doc-page-view-menu", "doc-text-size", "doc-line-spacing", "doc-serif", "doc-line-numbers-row", "doc-code-wrap-row", "doc-whitespace-row",
    "doc-minimap-row", "doc-format-toggle", "doc-toolbar-mode",
  ]), foldDocMenuGroup("ph:pencil-simple While you write", [
    docGoalRow, "doc-dim-others", "doc-typewriter", "doc-margin-reader", "doc-autocorrect-row", "doc-autocorrect-here-row", "doc-complete-row",
    "doc-vim-row", "doc-paste-special",
  ])];
  const docStylesRow = Object.assign(document.createElement("button"), { type: "button", className: "menu-item doc-dock-menu-item", title: "Fonts, sizes and colours of titles, headings, body and quotes" });
  docStylesRow.id = "doc-styles-row";
  setLabel(docStylesRow, "ph:paint-brush Styles");
  docStylesRow.addEventListener("click", () => docStyles.open());
  document.getElementById("doc-delete").before(docStylesRow);
  //: What is made from, or done across, the words themselves. The model row is last: it is Atlas's, for all of these.
  const docTextGroup = foldDocMenuGroup("ph:text-t Text tools", [docStylesRow, "doc-extract", "doc-map-headings", "doc-read-aloud", "doc-replace-everywhere", "doc-ai-model"]);
  //: **The open page's own copy of the document's one list** (`documents-actions.js`, L-general-4608); Download, the app
  //: link, the tags and the bin keep the rows the dock already has. By the words of the row: the list said "Copy app
  //: link" and this looked for "Copy link", so the menu had it twice.
  const docObjectRows = libraryNewDocument.actions({ id: 0, title: "" })
    .filter((item) => !/Download|Copy app link|Move to bin|Tags, category/.test(item.label))
    .map(({ label, title }) => {
      const row = Object.assign(document.createElement("button"), { type: "button", className: "menu-item doc-dock-menu-item", title });
      setLabel(row, label);
      row.addEventListener("click", () => {
        if (!currentDoc) return toast("Write something first, and the page becomes a document.", "info");
        libraryNewDocument.actions(currentDoc, () => loadDocuments(currentDoc?.id)).find((item) => item.label === label).run();
      });
      document.getElementById("doc-delete").before(row);
      return row;
    });
  const docObjectGroup = foldDocMenuGroup("ph:folder-open Organise", ["doc-filed-menu", "doc-connections", ...docObjectRows]);
  //: How to edit, where the dock has no chevron for it: a phone, and a file with one view.
  const docViewsGroup = foldDocMenuGroup("ph:eye Editing view", ["live", "source", "split", "plain"].map((view) => `#doc-view-menu [data-doc-view=${view}]`));
  docViewsGroup?.classList.add("doc-edit-views");

  //: **Ten rows on a desktop, from seventeen that scrolled at 1024x720** (DOCUMENTS_PLAN 29): the tools a phone's bar
  //: leaves out and the versions, the file itself, how it is worked on (three flyouts), and the bin on its own. The rows
  //: are moved, never rebuilt.
  (() => {
    const list = docDownloadGroup?.parentElement;
    if (!list) return;
    const [layout, writing] = syncDocFileType.groups;
    const groups = [
      ["doc-ai", "doc-find-toggle", "doc-code-format", "doc-code-assist-open", ...docCodeRows, "doc-csv-grid", "doc-focus-toggle"],
      ["doc-code-snippets-open", "doc-history", "doc-suggest-row", "doc-suggest-next", "doc-suggest-accept-all", "doc-suggest-reject-all"],
      [docDownloadGroup, "doc-copy-link", docObjectGroup],
      [docViewsGroup, layout, writing, docTextGroup, "#tab-documents .doc-actions > [data-help-for=doc-dock-help]"],
      ["doc-delete"],
    ];
    groups.forEach((keys, index) => {
      if (index) {
        const rule = document.createElement("div");
        rule.className = `menu-sep${index === 1 ? " doc-phone-only" : ""}`;
        rule.setAttribute("role", "separator");
        list.append(rule);
      }
      //: `doc-ai` and its like name the dock's button; here the row that presses it is meant.
      for (const key of keys) {
        const row = typeof key === "string" ? list.querySelector(`[data-click-proxy="${key}"]`) || document.getElementById(key) : key;
        if (row) list.append(row);
      }
    });
  })();

  //: The file's surface: what other files call (L-documents-117).
  //: **The file's own indent** (L-documents-281): a tab when more lines open with one than with spaces, else the step
  //: most often seen between one indented line and the next (2, 3, 4 or 8 spaces); the type's unit when the file has no
  //: indented lines to read, so Enter in a 4-space file inserts 4.
  function docDetectIndent(text, fallback) {
    let tabs = 0;
    let spaces = 0;
    let before = 0;
    const steps = {};
    for (const line of String(text || "").split("\n", 3000)) {
      if (!line.trim()) continue;
      if (line[0] === "\t") {
        tabs += 1;
        continue;
      }
      const width = line.length - line.trimStart().length;
      if (width > 0) spaces += 1;
      const step = Math.abs(width - before);
      if (step >= 2 && step <= 8) steps[step] = (steps[step] || 0) + 1;
      before = width;
    }
    if (tabs > spaces) return "\t";
    const best = Object.entries(steps).sort((a, b) => b[1] - a[1] || a[0] - b[0])[0];
    return best ? " ".repeat(Number(best[0])) : fallback;
  }

  Object.assign(window, { docRunBits: { problems: docProblemsChip, nameHint: docRunNameHint, data: docRunDataLoad }, docDetectIndent, docTypeState, loadDocFileTypes, docFileType, docMaxChars, docBlankPlaceholder, syncDocFileType });
})();

//: --- Offered as Python, once (L-documents-8501) ---
//:
//: Pasted or typed code lands in a Markdown document, where it has no colours,
//: no checks and no Run. The offer is two buttons in the status bar's empty
//: room, so the page does not move for it (L-documents-1545 took a banner out of
//: there): Treat as Python is the file type menu's own change, with its Undo, and
//: Run's output then docks under the code. Either answer is remembered for that
//: document, so it is asked once.
(() => {
  const OFFER_KEY = "doc-python-asked";

  // DOC-PYTHON-PURE-START
  //: Lines only Python writes. Prose has "import tax" and "for a while", so each is whole-line.
  const PY_SURE = [
    /^\s*(?:async\s+)?def \w+\(.*\)?.*[:,(]$/,
    /^\s*class \w+(?:\(.*\))?:$/,
    /^import [\w.]+(?: as \w+)?(?:, ?[\w.]+(?: as \w+)?)*$/,
    /^from [\w.]+ import (?:\(|\*|\w+(?: as \w+)?(?:, ?\w+(?: as \w+)?)*,?)$/,
    /^\s*(?:for \w+(?:, ?\w+)* in .+|while .+|(?:el)?if .+|else|try|except(?: .+)?|finally|with .+ as \w+):$/,
    /^\s*print\(.*\)$/,
  ];
  //: Lines Python shares with other languages: they count towards the whole, and prove nothing alone.
  const PY_FITS = [
    /^\s*#/, /^\s*@\w[\w.]*(?:\(.*\))?$/, /^\s*(?:return|yield|raise|assert|pass|break|continue|del|global|await)\b[^.]*(?:\.\w[^.]*)*$/,
    /^\s*[\w.[\]"', ]+\s*(?::\s*[\w.[\], |]+)?\s*(?:[-+*/%]|\*\*|\/\/)?=\s*\S/, /^\s*[\w.]+\(.*\)?,?$/, /^\s*[)\]}]+[,:)\]}.\w()]*$/, /^\s+[^\s].*[,([{]$/, /^\s+["'\w].*["')\]}]$/,
  ];
  const PY_NOT = [/^\s*(?:const|let|var|function|public|private|#include|package|fn|func)\b/, /[;{]\s*$/, /^\s*(?:```|~~~|\||>|[-*+] )/];

  //: Whether the whole text is a Python file: two lines or more, one that only Python writes, and nine lines in
  //: ten that fit. A page of prose with one fenced block is prose, and so is a list. The first 200 lines answer.
  function docHoldsPython(text) {
    const code = String(text || "").slice(0, 20000).replace(/("""|''')[\s\S]*?(?:\1|$)/g, '""');
    const lines = code.split("\n").map((line) => line.replace(/(?<=\S)\s+#\s.*$/, "").trimEnd()).filter((line) => line.trim()).slice(0, 200);
    if (lines.length < 2) return false;
    let sure = 0;
    let fits = 0;
    for (const line of lines) {
      if (PY_NOT.some((re) => re.test(line))) continue;
      if (PY_SURE.some((re) => re.test(line))) sure += 1;
      else if (line.trim() !== '""' && !PY_FITS.some((re) => re.test(line))) continue;
      fits += 1;
    }
    return sure > 0 && fits / lines.length >= 0.9;
  }
  // DOC-PYTHON-PURE-END

  const asked = () => prefs.json(OFFER_KEY, []);

  function answered(id) {
    prefs.setJSON(OFFER_KEY, [...asked().filter((one) => one !== id), id].slice(-200));
    place(false);
  }

  function offer() {
    const host = Object.assign(document.createElement("span"), { id: "doc-python-offer", className: "doc-python-offer" });
    host.setAttribute("role", "group");
    host.setAttribute("aria-label", "This reads as Python");
    const yes = smallButton("ph:file-py Treat as Python", "Colours, checks and Run, with the output under the code", async () => {
      answered(currentDoc.id);
      await docTypeState.choose("py");
      docCmView?.focus();
    });
    yes.classList.add("doc-statusbar-item", "doc-statusbar-button");
    const no = smallButton("ph:x", "Keep it as it is", () => {
      answered(currentDoc.id);
      docCmView?.focus();
    });
    host.append(yes, no);
    return host;
  }

  function place(show) {
    const there = $("doc-python-offer");
    $("doc-statusbar")?.classList.toggle("is-offering", show);
    if (!show) there?.remove();
    else if (!there) $("doc-statusbar")?.querySelector(".doc-statusbar-spacer")?.before(offer());
  }

  function look() {
    const doc = currentDoc;
    if (!doc || !["md", "txt"].includes(docFileType().ext) || asked().includes(doc.id)) return place(false);
    place(/\.py$/i.test($("doc-title").value.trim()) || docHoldsPython(docText()));
  }

  document.addEventListener("doc-shown", look);
  document.addEventListener("doc-saved", look);
})();
