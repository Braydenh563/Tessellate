// -----------------------------------------------------------------------------
// The code editor's VS Code pieces, Brief 42 (DOCUMENTS_PLAN 21 and 25)
// -----------------------------------------------------------------------------
//
// The owner, 2026-10-10: "it leaves a lot to be desired and just sucks
// compared to vs code and other IDEs. make sure to make full use of the
// vendored repositories and libraries". Measured first (scratchpad/ui-sweeps/
// docs42.js): no minimap, no fold all or problems panel in the palette, no
// comparison with a saved version in the editor, the active line's number
// drawn at weight 400 with no border. This file is those pieces, on the
// packages the bundle gained for them (`CM6.merge`, `CM6.showMinimap`).
//
// Its own file, loaded after documents.js in the Library bundle, so the
// editor's size ratchets do not move. documents-code.js mounts the one
// compartment below from `docCompletionExtras`, a call made at open time,
// never at load, so the order of the files is not load-bearing.

//: One compartment for everything here, reused across documents: the
//: minimap when the preference is on, the merge view while comparing.
//: `compare` is `{ docId, label, text }` for the version being compared.
//: `split` is the second editor while the split is on, `sync` the annotation
//: its edits carry, `chordAt` when Ctrl+K was pressed in the editor and `chordTimer` its wait.
(() => {
  const docIde = { slot: null, vimOnly: false, vimLoad: null, vimSeen: new WeakSet(), compare: null, split: null, splitDoc: null, parts: [], sync: null, chordAt: 0, chordTimer: 0, keysReturn: null };

  //: `vimOnly` is the prose and plain callers (docCodeTools): they take the Vim keymap and nothing else here.
  function docIdeExtensions(CM, type, vimOnly) {
    docIde.vimOnly = Boolean(vimOnly);
    if (!docIde.slot) docIde.slot = new CM.state.Compartment();
    //: A comparison belongs to the document it was opened on; opening
    //: another one ends it rather than diffing the new text against it.
    if (docIde.compare && docIde.compare.docId !== (currentDoc && currentDoc.id)) docIde.compare = null;
    return docIde.slot.of(docIdeSlot(CM, type));
  }

  //: The opt-in Vim keymap (L-documents-41). Off, it costs nothing: not a byte of vim.min.js is fetched. On, the file
  //: is fetched once (it extends the editor bundle's own `CM6`), the slot is rebuilt when it lands, and the dock's
  //: mode chip follows `vim-mode-change`. The keymap is only ever in the list while the preference is on.
  const DOC_VIM_FILE = "/vendor/codemirror/vim.min.js";
  const DOC_VIM_MODES = { normal: "NORMAL", insert: "INSERT", visual: "VISUAL", replace: "REPLACE" };

  function docIdeVimChip(mode, sub) {
    const chip = $("doc-vim-mode");
    if (!chip) return;
    chip.classList.toggle("hidden", !mode);
    chip.textContent = !mode ? "" : sub === "linewise" ? "VISUAL LINE" : sub === "blockwise" ? "VISUAL BLOCK" : DOC_VIM_MODES[mode] || String(mode).toUpperCase();
  }

  function docIdeVim(CM) {
    if (!docToolPref("vimKeys", false)) {
      docIdeVimChip("");
      return [];
    }
    if (!CM.vim) {
      docIde.vimLoad ??= new Promise((resolve) => {
        const script = Object.assign(document.createElement("script"), { src: DOC_VIM_FILE, async: true });
        script.addEventListener("load", resolve);
        script.addEventListener("error", () => {
          docIde.vimLoad = null;
          docIdeVimChip("");
          resolve();
        });
        document.head.appendChild(script);
      }).then(() => CM.vim && docIdeReconfigure());
      return [];
    }
    return [
      CM.vim(),
      CM.view.EditorView.updateListener.of((update) => {
        const cm = CM.getCM(update.view);
        if (!cm) return;
        if (!docIde.vimSeen.has(cm)) {
          docIde.vimSeen.add(cm);
          cm.on("vim-mode-change", (event) => docIdeVimChip(event.mode, event.subMode));
          const vimState = cm.state.vim;
          docIdeVimChip(vimState && vimState.insertMode ? "insert" : "normal");
        }
      }),
    ];
  }

  function docIdeSlot(CM, type) {
    if (docIde.vimOnly) return docIdeVim(CM);
    const out = [
      //: CodeMirror owns the editor's `class` attribute and rewrites it on
      //: every focus change, so `syncDocFileType`'s `classList.toggle` was
      //: gone the first time the editor took focus (measured: the class
      //: present at open, absent once focused). Declared here it is kept.
      CM.view.EditorView.editorAttributes.of({ class: "doc-content-code" }),
      //: The panel's chords (Ctrl+J, Ctrl+Shift+M Problems, Ctrl+Shift+Y the
      //: Console), the palette, the split: before the keymaps, and stopped
      //: here, because the app's registry gives Ctrl+Shift+P and Ctrl+Shift+Y
      //: to other things and would answer them too (`docIdeKeydown`).
      CM.state.Prec.highest(CM.view.EditorView.domEventHandlers({ keydown: (event) => docIdeKeydown(event) })),
      //: The split's other half follows this one's edits (`docIdeToggleSplit`).
      CM.view.EditorView.updateListener.of((update) => docIdeSplitFollow(update)),
      CM.view.EditorView.updateListener.of((update) => docIdeGutterNames(update)),
    ];
    if (docToolPref("codeMinimap", false)) {
      out.push(
        CM.showMinimap.compute(["doc"], () => ({
          create: () => {
            const dom = document.createElement("div");
            dom.className = "doc-minimap";
            return { dom };
          },
          //: Blocks, not characters: a block per word is legible at this
          //: scale and costs a tenth of the paint (the package's own advice).
          displayText: "blocks",
          showOverlay: "always",
        }))
      );
    }
    if (docIde.compare) {
      out.push(
        CM.merge.unifiedMergeView({
          original: docIde.compare.text,
          mergeControls: true,
          gutter: true,
          highlightChanges: true,
          syntaxHighlightDeletions: true,
        })
      );
    }
    out.push(...docIdeVim(CM));
    return out;
  }

  function docIdeReconfigure() {
    const CM = window.CM6;
    if (!docCmView || !CM || !docIde.slot) return;
    docCmView.dispatch({ effects: docIde.slot.reconfigure(docIdeSlot(CM, docFileType())) });
  }

  //: The hunks between a saved version and the editor, as the merge view
  //: draws them. Pure, so `tests/test_code_ide_b42.py` runs it in node.
  function docIdeChunks(CM, original, state) {
    return CM.merge.Chunk.build(CM.state.Text.of(original.split("\n")), state.doc);
  }

  //: The transaction that puts one hunk back the way the version had it,
  //: and nothing else: the merge view's own Reject, reachable from the
  //: palette for the hunk at the caret. Its line-break rule is the
  //: package's: a hunk ends on the line after its last changed line.
  function docIdeRevertSpec(CM, original, state, chunk) {
    const orig = CM.state.Text.of(original.split("\n"));
    let insert = orig.sliceString(chunk.fromA, Math.max(chunk.fromA, chunk.toA - 1));
    if (chunk.fromA !== chunk.toA && chunk.toB <= state.doc.length) insert += state.lineBreak;
    return { changes: { from: chunk.fromB, to: Math.min(state.doc.length, chunk.toB), insert } };
  }

  function docIdeCodeView() {
    return docCmView && currentDoc && !docFileType().previewable ? docCmView : null;
  }

  function docIdeFoldAll(unfold) {
    const view = docIdeCodeView();
    const CM = window.CM6;
    if (!view || !CM) return false;
    if (unfold === "toggle") return CM.language.toggleFold(view);
    return unfold ? CM.language.unfoldAll(view) : CM.language.foldAll(view);
  }

  //: CodeMirror's own list of problems, in a panel under the editor: the same
  //: diagnostics as the Problems tab, for a reader who wants them beside the code.
  function docIdeProblemsInline() {
    const view = docIdeCodeView();
    const CM = window.CM6;
    return Boolean(view && CM && CM.lint.openLintPanel(view));
  }

  function docIdeToggleMinimap(on) {
    if (docFileType().previewable) return false;
    const next = on === undefined ? !docToolPref("codeMinimap", false) : Boolean(on);
    docSaveToolPref("codeMinimap", next);
    const box = $("doc-minimap");
    if (box) box.checked = next;
    docIdeReconfigure();
    return true;
  }

  //: Compare with a saved version: the history's list, newest first, as a
  //: menu at the caret; picking one opens the merge view against it.
  async function docIdeCompareMenu() {
    const view = docIdeCodeView();
    if (!view) return false;
    let entries = [];
    try {
      entries = await apiJson(`/documents/${currentDoc.id}/revisions`);
    } catch (error) {
      toast(voiceLine("failed", "read this document's history", error.message), true);
      return false;
    }
    const other = { label: "ph:files Another document…", title: "Compare with another document", description: "Compare this file with one of your other documents", run: () => docIdeCompareOther() };
    const items = entries.length
      ? [other, ...entries.slice(0, 30).map((entry) => ({
        label: `ph:clock-counter-clockwise ${formatDocHistoryWhen(entry.created_at)}`,
        title: `${nounCount(entry.words, "word")} changed`,
        run: () => docIdeCompareWith(entry.id, formatDocHistoryWhen(entry.created_at)),
      }))]
      : [other, { label: "ph:info No saved versions yet", disabled: true, run: () => {} }];
    const at = view.coordsAtPos(view.state.selection.main.head) || view.contentDOM.getBoundingClientRect();
    openMenuAtPoint(items, "Compare with a saved version or another document", at.left, at.bottom);
    return true;
  }

  function formatDocHistoryWhen(iso) {
    const when = new Date(iso);
    return Number.isNaN(when.getTime()) ? String(iso) : whenText(when);
  }

  async function docIdeCompareWith(revisionId, label) {
    if (!docIdeCodeView()) return false;
    const docId = currentDoc.id;
    const full = await apiJson(`/documents/${docId}/revisions/${revisionId}`);
    if (!currentDoc || currentDoc.id !== docId) return false;
    docIde.compare = { docId, label, text: String(full.content ?? "") };
    docIdeReconfigure();
    toast(`Comparing with the version from ${label}. Reject puts a hunk back; Stop comparing ends it.`);
    return true;
  }

  //: L-documents-3: another document's text stands where a saved version's does, so the hunks, Reject and Stop comparing are the same.
  async function docIdeCompareOther() {
    const view = docIdeCodeView();
    if (!view) return false;
    const mine = currentDoc.id;
    let docs = [];
    try {
      docs = (await apiJson("/documents?limit=30")).filter((d) => d.id !== mine);
    } catch (error) {
      toast(voiceLine("failed", "list your documents", error.message), true);
      return false;
    }
    const items = docs.length
      ? docs.map((d) => ({
        label: `ph:file-text ${d.title || "Untitled"}`,
        run: async () => {
          const full = await apiJson(`/documents/${d.id}`);
          if (!currentDoc || currentDoc.id !== mine) return;
          docIde.compare = { docId: mine, label: `\u201c${d.title || "Untitled"}\u201d`, text: String(full.content ?? "") };
          docIdeReconfigure();
          toast(`Comparing with \u201c${d.title || "Untitled"}\u201d. Reject puts a hunk back; Stop comparing ends it.`);
        },
      }))
      : [{ label: "ph:info No other documents yet", disabled: true, run: () => {} }];
    const at = view.coordsAtPos(view.state.selection.main.head) || view.contentDOM.getBoundingClientRect();
    openMenuAtPoint(items, "Compare with another document", at.left, at.bottom);
    return true;
  }

  function docIdeStopCompare() {
    if (!docIde.compare) return false;
    docIde.compare = null;
    docIdeReconfigure();
    return true;
  }

  //: The hunk at the caret, put back as the compared version had it.
  function docIdeRevertAtCaret() {
    const view = docIdeCodeView();
    const CM = window.CM6;
    if (!view || !CM || !docIde.compare) return false;
    const head = view.state.selection.main.head;
    const chunk = docIdeChunks(CM, docIde.compare.text, view.state)
      .find((c) => head >= c.fromB && head <= Math.max(c.fromB, c.toB));
    if (!chunk) {
      toast("The caret is not in a changed hunk.");
      return false;
    }
    view.dispatch(docIdeRevertSpec(CM, docIde.compare.text, view.state, chunk));
    return true;
  }

  $("doc-minimap")?.addEventListener("change", (event) => docIdeToggleMinimap(event.target.checked));
  $("doc-vim")?.addEventListener("change", (event) => {
    docSaveToolPref("vimKeys", event.target.checked);
    docIdeReconfigure();
  });

  // --- INBOX 736: the output panel's height ------------------------------------------
  //
  // The owner, 2026-10-06: "I cant adjust the height of this output bottom
  // panel". The sidebars' grip (`.sidebar-resize`: the role, the keys, the
  // double click) laid along the panel's top edge, the height kept per
  // document because a file that prints three lines and one that renders a
  // page want different panels.

  const DOC_RUN_HEIGHT_KEY = "doc-run-heights";
  const DOC_RUN_HEIGHT_MIN = 96;

  function docIdeRunHeights() {
    try {
      return prefs.json(DOC_RUN_HEIGHT_KEY, null) || {};
    } catch {
      return {};
    }
  }

  //: One height per tab (D8): Output's per document, as before (a file that
  //: prints three lines and one that renders a page want different panels);
  //: Problems, Tests and the Console one each, for every document.
  function docIdeRunSaveHeight(px, tab = docRun?.tab) {
    if (!currentDoc) return;
    const key = tab && tab !== "output" ? `panel:${tab}` : currentDoc.id;
    const all = docIdeRunHeights();
    if (px === null) delete all[key];
    else all[key] = Math.round(px);
    prefs.setJSON(DOC_RUN_HEIGHT_KEY, all);
  }

  function docIdeRunSavedHeight(tab) {
    if (!currentDoc) return undefined;
    return docIdeRunHeights()[tab && tab !== "output" ? `panel:${tab}` : currentDoc.id];
  }

  function docIdeRunApply(dom, px, save = true) {
    const max = Math.max(DOC_RUN_HEIGHT_MIN, Math.round(window.innerHeight * 0.8));
    if (px === null) {
      dom.style.height = "";
      if (save) docIdeRunSaveHeight(null);
      return;
    }
    const next = Math.min(Math.max(Math.round(px), DOC_RUN_HEIGHT_MIN), max);
    dom.style.height = `${next}px`;
    if (save) docIdeRunSaveHeight(next);
  }

  function docIdeRunGrip(dom, view) {
    const handle = document.createElement("div");
    handle.className = "sidebar-resize doc-run-resize";
    handle.setAttribute("role", "separator");
    handle.setAttribute("aria-orientation", "horizontal");
    handle.setAttribute("tabindex", "0");
    handle.setAttribute("aria-label", "Resize the output: arrow keys, or drag");
    handle.title = "Drag to resize, double-click to reset";
    //: The value it says (WCAG 4.1.2) is the height: the helper's height axis.
    trackSeparatorValue(handle, dom, DOC_RUN_HEIGHT_MIN, Math.round(window.innerHeight * 0.8), "height");
    handle.addEventListener("pointerdown", (event) => {
      event.preventDefault();
      const startY = event.clientY;
      const start = dom.getBoundingClientRect().height;
      //: Dragging up (a negative delta) makes it taller: the panel grows away
      //: from its bottom edge, which stays put.
      trackSeparatorValue.drag((e) => docIdeRunApply(dom, start - (e.clientY - startY)), () => view.requestMeasure(), event);
    });
    handle.addEventListener("keydown", (event) => {
      const step = event.shiftKey ? 64 : 16;
      const now = dom.getBoundingClientRect().height;
      if (event.key === "ArrowUp") docIdeRunApply(dom, now + step);
      else if (event.key === "ArrowDown") docIdeRunApply(dom, now - step);
      else if (event.key === "Home") docIdeRunApply(dom, null);
      else return;
      event.preventDefault();
      view.requestMeasure();
    });
    handle.addEventListener("dblclick", () => {
      docIdeRunApply(dom, null);
      view.requestMeasure();
    });
    dom.prepend(handle);
    //: Each tab its own height, set as the tab shows (`docRunShowTab`).
    dom.addEventListener("mm-panel-tab", (event) => {
      const saved = docIdeRunSavedHeight(event.detail);
      docIdeRunApply(dom, Number.isFinite(saved) ? saved : null, false);
    });
  }

  // -----------------------------------------------------------------------------
  // The IDE shell (DOCUMENTS_PLAN 23, I3, Brief 71): the editor's own keys, its
  // palette, the split and the keybindings sheet. The panel's tabs, Problems
  // and the consoles are documents-code.js's (`docRunPanel`).
  // -----------------------------------------------------------------------------

  //: The editor's chords beyond the panel's, VS Code's each. The command
  //: table (documents.js) carries the same keys for the palette and the sheet.
  const DOC_IDE_KEYS = [
    { keys: "Ctrl+Shift+P", run: () => docIdeOpenPalette() },
    { keys: "F1", run: () => docIdeOpenPalette() },
    { keys: "Ctrl+\\", run: () => docIdeToggleSplit() },
    //: One owner per chord (L-documents-207): the editor's default keymap deletes the line on
    //: Ctrl+Shift+K and the app's registry opens the sketch pad on it, so both answered. The editor
    //: owns it here, and the event stops before the registry.
    { keys: "Ctrl+Shift+K", run: () => window.CM6?.commands.deleteLine(docIde.split?.hasFocus ? docIde.split : docCmView) },
  ];

  //: A key in the code editor: the panel's chords, then the table above.
  //: Handled ones stop here, so the app's registry (Ctrl+Shift+P clips a note,
  //: Ctrl+Shift+Y the companion) does not answer them as well. Ctrl+K waits
  //: for its second chord (`docIdeChordStart`), as VS Code does.
  function docIdeKeydown(event) {
    let done = matchesShortcut(event, "Ctrl+K") && docIdeChordStart();
    if (!done) done = docPanelChord(event);
    if (!done) {
      const row = DOC_IDE_KEYS.find((r) => matchesShortcut(event, r.keys));
      if (row) {
        row.run();
        done = true;
      }
    }
    if (!done) return false;
    event.preventDefault();
    event.stopPropagation();
    return true;
  }

  //: Ctrl+K Ctrl+S, VS Code's keybindings chord (OPEN 1067). Ctrl+K in a code
  //: file is still the app's palette and it opens at once (L-documents-285:
  //: a 400 ms wait before it showed read as lag). The chord stays open for the
  //: wait: Ctrl+S in it closes the palette and opens the sheet; any other key
  //: is the palette's own (typing, arrows, Escape), so it just ends the chord.
  const DOC_IDE_CHORD_WAIT_MS = 400;

  function docIdeChordStart() {
    clearTimeout(docIde.chordTimer);
    docIde.chordAt = Date.now();
    docIde.chordTimer = setTimeout(() => docIdeChordEnd(), DOC_IDE_CHORD_WAIT_MS);
    openPalette();
    return true;
  }

  function docIdeChordEnd() {
    clearTimeout(docIde.chordTimer);
    docIde.chordAt = 0;
  }

  SURFACES.on("documents", window, "keydown", (event) => {
    if (!docIde.chordAt) return;
    if (["Control", "Meta", "Shift", "Alt"].includes(event.key) || matchesShortcut(event, "Ctrl+K")) return;
    if (matchesShortcut(event, "Ctrl+S")) {
      docIdeChordEnd();
      event.preventDefault();
      event.stopImmediatePropagation();
      window.closePalette?.();
      docIdeOpenKeys();
      return;
    }
    docIdeChordEnd();
  }, true);

  //: The editor's palette (Ctrl+Shift+P, F1): the app's palette (the rich
  //: picker, its keys and its preview), opened on ">", which narrows it to
  //: this document's commands matched fuzzily (`paletteMatches`). One list,
  //: not a second one.
  async function docIdeOpenPalette() {
    await openPalette();
    const input = $("palette-input");
    if (!input) return false;
    input.value = "> ";
    input.dispatchEvent(new Event("input", { bubbles: true }));
    return true;
  }

  //: The second half's code tools (OPEN row 1066): the completion list, the
  //: lint and its gutter, the snippets and the pairs and indent, as the first
  //: half has them. Not the run panel or the breakpoint lane: a document has
  //: one of each, the first half's, as VS Code's one panel serves both groups.
  function docIdeSplitTools(CM) {
    const type = docFileType();
    if (type.previewable || ["txt", "csv"].includes(type.ext)) return [];
    //: Words that start with what is typed, not every name that holds its letters in order (`tot` offered TimeoutError).
    const config = { activateOnTyping: true, maxRenderedOptions: 60, filterStrict: true };
    if (type.ext === "css") config.override = docCssSources(CM);
    const native = ["js", "ts", "py", "css", "html"].includes(type.ext);
    return [
      CM.lint.linter(docCodeLintSource(CM), DOC_LINT_CONFIG),
      CM.lint.lintGutter(),
      docCompleteEnterKeys(CM),
      CM.autocomplete.autocompletion(config),
      docNativeSnippets(CM, type.ext),
      native ? [] : docCodeCompletionData(CM),
      docCodeEditing(CM, type),
    ];
  }

  //: Split (Ctrl+\): a second editor on the same document beside the first,
  //: its own caret and scroll (scroll sync off, VS Code's default). Each
  //: half's edits reach the other through one annotation; the history is the
  //: first half's, so Ctrl+Z in either undoes the last edit made in either.
  function docIdeToggleSplit(focus = true) {
    if (docIde.split) return docIdeCloseSplit();
    const CM = window.CM6;
    const main = docCmView;
    const host = $("doc-editor");
    if (!CM || !main || !host || docFileType().previewable) return false;
    if (!docIde.sync) docIde.sync = CM.state.Annotation.define();
    //: In the first half's own compartments, so Alt+Z, the theme and a grammar that lands late reach both (`docIdeSplitFollow`).
    docIde.parts = [docCmParts.language, docCmParts.theme, docCmParts.gutter, docCmParts.wrap].filter(Boolean);
    const undo = (redo) => () => (redo ? CM.commands.redo(main) : CM.commands.undo(main));
    const state = CM.state.EditorState.create({
      doc: main.state.doc,
      extensions: [
        ...docIde.parts.map((part) => part.of(part.get(main.state) || [])),
        docCmHighlight(CM),
        ...docIdeSplitTools(CM),
        CM.view.lineNumbers(),
        CM.view.highlightActiveLine(),
        CM.view.highlightActiveLineGutter(),
        //: The native caret unless several ranges or an unfocused selection (L342).
        ...docCmParts.drawSelectionWhenNeeded(CM, new CM.state.Compartment()),
        CM.language.bracketMatching(),
        CM.language.syntaxHighlighting(CM.language.defaultHighlightStyle, { fallback: true }),
        CM.state.EditorState.tabSize.of(main.state.tabSize),
        CM.state.Prec.high(docLineClipboardExtension(CM)),
        ...docCmHands(CM),
        CM.view.EditorView.updateListener.of((update) => (update.selectionSet || update.focusChanged) && renderDocCaret()), //: the bar says the half being typed in
        CM.view.EditorView.editorAttributes.of({ class: "doc-split-view doc-content-code" }),
        CM.view.EditorView.contentAttributes.of({ "aria-label": "The same file, second view" }),
        //: Find belongs to the half the caret is in (L-documents-160): the app's Ctrl+F opens it in the first half only.
        docCmSearch(CM, { scopes: true }),
        CM.search.highlightSelectionMatches(),
        CM.state.Prec.highest(CM.view.EditorView.domEventHandlers({ keydown: (event) => docIdeKeydown(event) })),
        CM.view.keymap.of([
          { key: "Mod-z", run: undo(false) },
          { key: "Mod-y", run: undo(true) },
          { key: "Mod-Shift-z", run: undo(true) },
          ...CM.search.searchKeymap,
          ...docCmKeymap(CM, () => cmSurface(docIde.split)), //: Tab left the editor, and the next keys went to the app
          ...CM.language.foldKeymap,
          ...CM.commands.defaultKeymap,
        ]),
      ],
    });
    const view = new CM.view.EditorView({
      state,
      dispatchTransactions: (trs, self) => {
        self.update(trs);
        for (const tr of trs) {
          if (tr.changes.empty || tr.annotation(docIde.sync)) continue;
          main.dispatch({ changes: tr.changes, annotations: [docIde.sync.of(true), CM.state.Transaction.userEvent.of(tr.annotation(CM.state.Transaction.userEvent) || "input")] });
        }
      },
    });
    docIde.split = view;
    docIde.splitDoc = currentDoc?.id ?? null;
    host.classList.add("doc-split-on");
    host.appendChild(view.dom);
    view.dispatch({ selection: { anchor: Math.min(main.state.selection.main.head, view.state.doc.length) }, scrollIntoView: true });
    if (focus) view.focus();
    return true;
  }

  function docIdeCloseSplit({ focus = true } = {}) {
    const view = docIde.split;
    if (!view) return false;
    focus ||= view.hasFocus;
    docIde.split = null;
    docIde.splitDoc = null;
    view.destroy();
    view.dom.remove();
    $("doc-editor")?.classList.remove("doc-split-on");
    if (focus) docCmView?.focus();
    return true;
  }

  //: The first half was built again (another document, a blank page, this one as another type), which tells no update listener:
  //: the second kept the last file and typed into the new one. The same file, still code, is split again (new compartments).
  function docIdeSplitCheck() {
    if (!docIde.split) return;
    const stays = docIde.splitDoc === (currentDoc?.id ?? null) && !docFileType().previewable, held = docIde.split.hasFocus;
    docIdeCloseSplit({ focus: false });
    if (stays) queueMicrotask(() => docIde.split || docIdeToggleSplit(held));
  }
  document.addEventListener("doc-shown", docIdeSplitCheck);
  document.addEventListener("doc-typed", docIdeSplitCheck);
  //: A blank page's first words make its document: the same page, so its split stays (it shut, and the caret went to the start).
  document.addEventListener("doc-made", (event) => (docIde.splitDoc ??= docIde.split ? event.detail.id : null));

  //: The gutters' names for a screen reader (L-documents-221): a problem mark says so, and the two gutters that are only
  //: a picture (breakpoint cells, the minimap strip) are left out of the tree; F9 and Ctrl+Shift+M are the keyboard ways.
  function docIdeGutterNames(update) {
    if (!update.docChanged && !update.viewportChanged && !update.geometryChanged) return;
    const root = update.view.dom;
    for (const mark of root.querySelectorAll(".cm-lint-marker:not([aria-label])")) {
      mark.setAttribute("role", "img");
      mark.setAttribute("aria-label", mark.classList.contains("cm-lint-marker-error") ? "Error on this line" : "Problem on this line");
    }
    //: The run panel is a named region, so a screen reader can land on the output and leave it.
    for (const panel of root.querySelectorAll(".cm-run-panel:not([role])")) {
      panel.setAttribute("role", "region");
      panel.setAttribute("aria-label", "Run output");
    }
    for (const gutter of root.querySelectorAll(".cm-debug-gutter:not([aria-hidden]), .cm-minimap-gutter:not([aria-hidden])")) gutter.setAttribute("aria-hidden", "true");
  }

  //: The first half's edits, into the second, which takes the whole text again when it has drifted (a replace by another way).
  function docIdeSplitFollow(update) {
    const view = docIde.split;
    if (!view) return;
    if (docIde.splitDoc !== (currentDoc?.id ?? null) || update.view !== docCmView) {
      if (update.view === docCmView) docIdeCloseSplit();
      return;
    }
    const drawn = update.transactions.flatMap((tr) => tr.effects).filter((effect) => docIde.parts.includes(effect.value?.compartment));
    if (drawn.length) view.dispatch({ effects: drawn });
    if (!update.docChanged) return;
    for (const tr of update.transactions) {
      if (tr.changes.empty || tr.annotation(docIde.sync)) continue;
      view.dispatch({ changes: tr.changes, annotations: docIde.sync.of(true) });
    }
    if (view.state.doc.length !== update.state.doc.length) {
      view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: docStr(update.state.doc) }, annotations: docIde.sync.of(true) });
    }
  }

  //: The keybindings sheet (DOCUMENTS_PLAN 25 row 6), Ctrl+K Ctrl+S: every row
  //: of the command table with its key or "No key", searchable. DESIGN.md's
  //: sheet of keys (the board's "?"): the dialog recipe, a search field, and
  //: sections of `li.wb-help-row`. Built on first use.
  function docIdeKeysOverlay() {
    let overlay = $("doc-keys-overlay");
    if (overlay) return overlay;
    overlay = document.createElement("div");
    overlay.id = "doc-keys-overlay";
    overlay.className = "modal-overlay hidden";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-labelledby", "doc-keys-title");
    const card = document.createElement("div");
    card.className = "card modal-card wb-help-card doc-keys-card";
    const head = document.createElement("div");
    head.className = "dialog-head";
    const title = document.createElement("h2");
    title.className = "dialog-head-title";
    title.id = "doc-keys-title";
    const titleIcon = document.createElement("i");
    titleIcon.className = "ph ph-keyboard ph-lead";
    titleIcon.setAttribute("aria-hidden", "true");
    title.append(titleIcon, " Editor keys");
    const headActions = document.createElement("span");
    headActions.className = "dialog-head-actions";
    const close = document.createElement("button");
    close.type = "button";
    close.className = "icon-only ghost small dialog-head-btn";
    close.title = "Close (Esc)";
    close.setAttribute("aria-label", "Close");
    const closeIcon = document.createElement("i");
    closeIcon.className = "ph ph-x";
    closeIcon.setAttribute("aria-hidden", "true");
    close.appendChild(closeIcon);
    close.addEventListener("click", () => docIdeCloseKeys());
    headActions.appendChild(close);
    head.append(title, headActions);
    const intro = document.createElement("p");
    intro.className = "muted wb-help-intro";
    intro.textContent = "Every command the document editor has, and its key. Ctrl+Shift+P runs any of them by name.";
    const field = document.createElement("div");
    field.className = "search-field wb-help-search";
    const fieldIcon = document.createElement("i");
    fieldIcon.className = "ph ph-magnifying-glass search-field-icon";
    fieldIcon.setAttribute("aria-hidden", "true");
    const search = document.createElement("input");
    search.type = "search";
    search.id = "doc-keys-search";
    search.className = "search-field-input";
    search.placeholder = "Find a key or a command";
    search.setAttribute("aria-label", "Find a key or a command");
    search.autocomplete = "off";
    search.spellcheck = false;
    search.addEventListener("input", () => docIdeRenderKeys(search.value));
    field.append(fieldIcon, search);
    const sections = document.createElement("div");
    sections.className = "wb-help-sections";
    sections.id = "doc-keys-sections";
    const none = document.createElement("p");
    none.className = "muted wb-help-none hidden empty-line";
    none.id = "doc-keys-none";
    none.setAttribute("role", "status");
    none.textContent = "Nothing matches. Try a word like run, fold or bold.";
    card.append(head, intro, field, sections, none);
    overlay.appendChild(card);
    overlay.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      docIdeCloseKeys();
    });
    wireBackdropClose(overlay, docIdeCloseKeys);
    document.body.appendChild(overlay);
    return overlay;
  }

  //: The stepping commands, which have keys only while a debug session is on.
  const DOC_IDE_STEP_IDS = ["debug-in", "debug-out", "debug-stop"];

  //: Where the sheet was opened: a code file or a prose document, and whether a
  //: debug session is on (F11 is Step into then, Focus mode otherwise).
  function docIdeKeysContext() {
    const code = Boolean(docIdeCodeView());
    //: A code view means documents-code.js has run, so `docDebugOn` exists.
    return { code, debugging: code && docDebugOn() };
  }

  //: The key a row shows in that context: Focus mode gives F11 up while a
  //: session is paused, and Step into shows plain F11 then.
  function docIdeKeysFor(command, context) {
    if (command.id === "focus" && context.debugging) return "None while debugging";
    if (command.id === "debug-in" && context.debugging) return "F11";
    return command.keys;
  }

  //: The sheet's sections: the code editor's commands, then the ones every
  //: document has, in the table's order; a row's keys are split into caps,
  //: a two-chord sequence ("Ctrl+K Ctrl+S") into its two chords.
  function docIdeRenderKeys(query = "") {
    const host = $("doc-keys-sections");
    if (!host) return 0;
    const words = String(query).toLowerCase().split(/\s+/).filter(Boolean);
    //: Context (L302): the sheet shows the keys that work where it was opened.
    //: From a prose document there is no code section at all; in a code file the
    //: stepping keys are their own section, and F11 says which command it is now.
    const context = docIdeKeysContext();
    const stepping = (c) => DOC_IDE_STEP_IDS.includes(c.id);
    const sections = [
      { title: "Code files", rows: context.code ? DOC_COMMANDS.filter((c) => c.code && !stepping(c)) : [] },
      { title: context.debugging ? "Debugging now (F11 steps in)" : "While debugging", rows: context.code ? DOC_COMMANDS.filter(stepping) : [] },
      { title: "Every document", rows: DOC_COMMANDS.filter((c) => !c.code && !(context.code && c.prose)) },
    ];
    host.replaceChildren();
    let shown = 0;
    for (const section of sections) {
      const rows = section.rows.filter((c) => {
        const text = `${c.label} ${c.keys === "none" ? "no key" : c.keys}`.toLowerCase();
        return words.every((w) => text.includes(w));
      });
      if (!rows.length) continue;
      const box = document.createElement("section");
      box.className = "wb-help-section";
      const head = document.createElement("h3");
      head.className = "wb-help-section-head";
      head.textContent = section.title;
      const list = document.createElement("ul");
      list.className = "wb-help-list";
      list.setAttribute("aria-label", section.title);
      for (const command of rows) {
        const li = document.createElement("li");
        li.className = "wb-help-row";
        li.dataset.command = command.id;
        const icon = document.createElement("i");
        icon.className = `ph ${command.icon.replace(/^ph:/, "ph-")} wb-help-row-icon`;
        icon.setAttribute("aria-hidden", "true");
        const label = document.createElement("span");
        label.className = "wb-help-row-label";
        label.textContent = command.label;
        const keys = document.createElement("span");
        keys.className = "wb-help-row-keys";
        if (!command.keys || command.keys === "none") {
          keys.classList.add("muted");
          keys.textContent = "No key";
        } else {
          for (const chord of docIdeKeysFor(command, context).split(" / ")) {
            const kbd = document.createElement("kbd");
            kbd.textContent = chord;
            keys.append(kbd);
          }
        }
        li.append(icon, label, keys);
        list.append(li);
        shown += 1;
      }
      box.append(head, list);
      host.append(box);
    }
    $("doc-keys-none")?.classList.toggle("hidden", shown > 0);
    return shown;
  }

  function docIdeOpenKeys() {
    const overlay = docIdeKeysOverlay();
    docIde.keysReturn = document.activeElement;
    const search = $("doc-keys-search");
    if (search) search.value = "";
    docIdeRenderKeys("");
    overlay.classList.remove("hidden");
    $("doc-keys-sections")?.scrollTo?.(0, 0);
    search?.focus();
    return true;
  }

  function docIdeCloseKeys() {
    const overlay = $("doc-keys-overlay");
    if (!overlay || overlay.classList.contains("hidden")) return false;
    overlay.classList.add("hidden");
    const back = docIde.keysReturn;
    docIde.keysReturn = null;
    if (back && back.isConnected && typeof back.focus === "function") back.focus();
    return true;
  }

  //: The panel's chords reach an open code file from anywhere in the window, before the app's table (audit a3): after
  //: Run, Ctrl+Shift+D was "new document". A key typed in the editor keeps its own path (`docIdeKeydown`).
  //: The key first, then the boxes: asked on every key, the editor's box laid out a page still changing (the owner's log, 2026-12-22: 134 to 320 ms a key on the dashboard).
  document.addEventListener("keydown", (event) => {
    if (!docCmView || !["Ctrl+J", ...DOC_PANEL_TABS.map((tab) => tab.keys)].some((keys) => keys !== "none" && matchesShortcut(event, keys))) return;
    if (!docCmView.dom.getClientRects().length || docCmView.dom.contains(event.target) || [...document.querySelectorAll(".modal-overlay:not(.hidden), dialog[open]")].some((m) => m.getClientRects().length)) return;
    if (docPanelChord(event)) { event.preventDefault(); event.stopImmediatePropagation(); }
  }, true);

  //: Sweeps read the split view here (scratchpad/ui-sweeps/ide-split.js); the state itself stays in this closure.
  docIdeToggleSplit.sweep = { get split() { return docIde.split; } }; //: `asSurface` too
  Object.assign(window, { docIdeCompareMenu, docIdeCompareWith, docIdeExtensions: Object.assign(docIdeExtensions, { reconfigure: docIdeReconfigure }), docIdeFoldAll, docIdeOpenKeys, docIdeProblemsInline, docIdeOpenPalette, docIdeRevertAtCaret, docIdeRunGrip, docIdeStopCompare, docIdeToggleMinimap, docIdeToggleSplit });
})();
