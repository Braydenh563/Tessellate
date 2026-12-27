// documents-find-panel.js: the editor's compact find and replace panel (the library's search panel under its own commands).
// Moved out of documents-cm-load.js (L624 size ratchet) and wrapped: only `docCmSearch` goes on `window`; nothing here runs at load.
(() => {
  //: How many matches the find panel's query has, said in the panel (audit
  //: 1028 U9): the library's panel finds without ever saying how many. Counted
  //: only while the panel is open and only when the text or the query changed,
  //: and stopped at 1,000 so a one-letter query in a long file stays cheap.
  const DOC_SEARCH_COUNT_CAP = 1000;
  //: Under this width of editor the panel is a row across its top instead of a box at its right: the box would leave no text beside it.
  const DOC_FIND_NARROW = 560;
  //: What is left between the panel and a match given room below it.
  const DOC_FIND_GAP = 4;
  //: The matches of one query in one text: asked for again at every key, and once more as the selection moves to the match.
  let docFindSpots = { of: [], query: null, doc: null };
  function docFindSpotsOf(state, query) {
    if (docFindSpots.doc === state.doc && docFindSpots.query.eq(query)) return docFindSpots.of;
    const of = [];
    for (const cursor = query.getCursor(state); of.length < DOC_SEARCH_COUNT_CAP && !cursor.next().done;) of.push([cursor.value.from, cursor.value.to]);
    docFindSpots = { of, query, doc: state.doc };
    return of;
  }
  function docSearchCountText(state, CM) {
    const query = CM.search.getSearchQuery(state);
    if (!query.search) return "";
    //: A pattern that does not parse says so (L-documents-141: "(alpha" with Regexp said nothing).
    if (!query.valid) return "Not a valid pattern";
    const spots = docFindSpotsOf(state, query);
    const n = spots.length;
    if (!n) return "No matches";
    if (n >= DOC_SEARCH_COUNT_CAP) return "1,000+ matches";
    //: Which match the selection is on (L-documents-161), so the panel says "2 of 4" and not only "4 matches".
    const { from, to } = state.selection.main;
    const at = spots.findIndex((spot) => spot[0] === from && spot[1] === to) + 1;
    return at ? `${at} of ${n}` : `${n} match${n === 1 ? "" : "es"}`;
  }
  //: **The find panel is one compact widget** (owner, 2026-12-20: the library's panel wrapped to three rows, 270 px): a row of
  //: chevron, Find, count, Previous, Next, the options and close; the chevron opens the Replace row. It is
  //: the library's search panel under the library's commands, so Ctrl+F, F3, Escape and the highlighting are the library's own.
  const docFindEl = (tag, props = {}, kids = []) => {
    const { attrs = {}, ...rest } = props;
    const el = Object.assign(document.createElement(tag), rest);
    for (const [name, value] of Object.entries(attrs)) el.setAttribute(name, value);
    el.append(...kids);
    return el;
  };
  const docFindButton = (name, label, kids, className = "cm-button") => docFindEl("button", { type: "button", className, name, title: label, attrs: { "aria-label": label } }, kids);
  const docFindIcon = (name) => docFindEl("i", { className: `ph ph-${name}`, attrs: { "aria-hidden": "true" } });
  //: How far down a match must go to clear the panel: 0 when it already is, beside it or under it. `start` and `end` are the
  //: match's caret boxes and `box` the panel's; a match that wraps runs across the column, so it is beside no panel.
  const docFindUnder = (start, end, box) => {
    const across = start.top !== end.top || (end.right > box.left && start.left < box.right);
    const under = Math.ceil(box.bottom - start.top);
    return across && under > 0 && start.bottom > box.top ? under + DOC_FIND_GAP : 0;
  };
  //: **One options button** (the owner, 2026-12-22: the panel was 640px over a 640px column of text): Match case, Whole word and
  //: Regular expression, the Replace row's Keep case and In selection, and the two that search every document, as rows that say
  //: their state. `on` holds the state; the button is filled while any of them is on. Rebuilt after each press, so a row never lies.
  const DOC_FIND_OPTIONS = [["case", "Match case"], ["word", "Whole word"], ["regexp", "Regular expression"]];
  function docFindOptions(CM, view, on, { commit, scopes, replacing, within }) {
    let menu = null;
    return () => {
      const row = (name, label, press) => ({ label: `${label}: ${on[name] ? "on" : "off"}`, run: press || (() => { on[name] = !on[name]; commit(); }) });
      const rows = DOC_FIND_OPTIONS.map(([name, label]) => row(name, label));
      if (replacing()) rows.push(row("keep-case", "Keep case"), row("in-selection", "In selection", within));
      const asked = () => CM.search.getSearchQuery(view.state);
      //: Find in every document, or replace in every document: the same words and options carry over (audit 1028 D33).
      if (scopes) rows.push(
        { label: "ph:magnifying-glass Find in all documents", run: () => docFindInDocuments(asked().search) },
        { label: "ph:swap Replace in all documents", run: () => { const q = asked(); openDocReplace({ find: q.search, replace: q.replace, caseSensitive: q.caseSensitive, regexp: q.regexp, wholeWord: q.wholeWord }); } },
      );
      const next = kebabMenu(rows, "Find options");
      next.classList.add("cm-search-options");
      next.firstElementChild.classList.toggle("cm-search-on", Object.values(on).some(Boolean));
      if (menu) menu.replaceWith(next);
      return (menu = next);
    };
  }
  //: **Both fields hold lines** (the owner, 2026-12-23: "can the find and replace in the document editor handle multi-line??"; a
  //: one-line field dropped a pasted line break without a word). Enter finds, so a line break is Ctrl+Enter or a paste, and the field
  //: grows with its lines. The words are taken as typed: `\n` means a line break only with Regular expression on, so a path like
  //: C:\new is found as it is written.
  const DOC_FIND_LINES = 5;
  const docFindRows = (box) => {
    const rows = Math.min(DOC_FIND_LINES, box.value.split("\n").length);
    const grew = box.rows !== rows;
    box.rows = rows;
    return grew;
  };
  //: True when the press was the one that writes a line break.
  function docFindLine(event) {
    if (event.key !== "Enter" || !(event.ctrlKey || event.metaKey) || event.target.tagName !== "TEXTAREA") return false;
    event.preventDefault();
    event.target.setRangeText("\n", event.target.selectionStart, event.target.selectionEnd, "end");
    event.target.dispatchEvent(new Event("input", { bubbles: true }));
    return true;
  }
  function docFindKeys(CM, view, dom, search, replace) {
    dom.addEventListener("keydown", (event) => {
      //: Only an open menu keeps its own Escape; its opener is in `.menu-wrap` too, and returning for it kept the panel open (L-documents-1347).
      if (event.target.closest?.(".action-menu")) return;
      if (CM.view.runScopeHandlers(view, event, "search-panel")) return void event.preventDefault();
      //: Ctrl+H inside the Find field opens Replace and moves into it (L-documents-2051); the editor's own chord does not reach the panel.
      if ((event.ctrlKey || event.metaKey) && !event.shiftKey && !event.altKey && event.key.toLowerCase() === "h") {
        event.preventDefault();
        dom.docFindReplace?.(true);
        replace.focus();
        return;
      }
      if (event.key !== "Enter" || event.isComposing) return;
      if (docFindLine(event)) return;
      if (event.target === search) { event.preventDefault(); (event.shiftKey ? CM.search.findPrevious : CM.search.findNext)(view); }
      else if (event.target === replace) { event.preventDefault(); dom.docFindReplaceNext(); }
    });
  }
  //: The Replace row's buttons and what they do. `query` is read when pressed, since the panel replaces it as the user types;
  //: `mapScope` keeps the In selection range on its text through edits.
  //: **Keep case** (L-documents-1354): "cat" found as "Cat" or "CAT" is written as "Dog" or "DOG", as Word and VS Code offer. Only with Match case and
  //: Regular expression off, where the found words differ in case; otherwise the library's own replace runs.
  //: **In selection** (L-documents-1544): Replace and Replace all work inside the text that was selected when this was pressed, as Word's
  //: "Selection" scope does. The range follows edits (`update`), so replacing does not leave it behind.
  function docFindReplaceRow(CM, view, query, count, on) {
    const one = docFindButton("replace-one", "Replace", [document.createTextNode("Replace")]);
    let scope = null;
    const within = () => {
      const { from, to } = view.state.selection.main;
      const was = scope;
      scope = was || from === to ? null : { from, to };
      on["in-selection"] = !!scope;
      if (!was && !scope) count.textContent = "Select text first";
    };
    const adapt = (found, text) => (found.length > 1 && found === found.toUpperCase() && found !== found.toLowerCase() ? text.toUpperCase()
      : /^\p{Lu}/u.test(found) && found.slice(1) === found.slice(1).toLowerCase() ? text.charAt(0).toUpperCase() + text.slice(1) : text);
    const replaceVia = (everything) => {
      const keepCase = on["keep-case"] && !query().caseSensitive && !query().regexp;
      if (!everything && query().valid && query().search) {
        //: The caret is not on a match yet: Replace used to only select the next one and say nothing (L-documents-1552), so it is selected and replaced in one press.
        const at = view.state.selection.main;
        let onMatch = false;
        for (const cursor = query().getCursor(view.state, at.from, at.to); !cursor.next().done;) onMatch = cursor.value.from === at.from && cursor.value.to === at.to;
        if (!onMatch) CM.search.findNext(view);
      }
      if (!(keepCase || scope) || !query().valid || !query().search) return (everything ? CM.search.replaceAll : CM.search.replaceNext)(view);
      const { from, to } = view.state.selection.main;
      const changes = [];
      for (const cursor = query().getCursor(view.state, scope?.from, scope?.to); !cursor.next().done;) {
        const hit = cursor.value;
        if (!everything && !(hit.from === from && hit.to === to)) continue;
        changes.push({ from: hit.from, to: hit.to, insert: keepCase ? adapt(view.state.sliceDoc(hit.from, hit.to), query().replace) : query().create().getReplacement(hit) });
        if (!everything) break;
      }
      if (changes.length) view.dispatch({ changes, userEvent: everything ? "input.replace.all" : "input.replace" });
      if (!everything) CM.search.findNext(view);
    };
    one.addEventListener("click", () => replaceVia(false));
    const all = docFindButton("replace-all", "Replace all", [document.createTextNode("Replace all")]);
    all.addEventListener("click", () => replaceVia(true));
    const acts = docFindEl("span", { className: "cm-search-acts", id: "cm-search-replace-row" }, [one, all]);
    return { acts, replaceVia, within, mapScope: (changes) => { if (scope) scope = { from: changes.mapPos(scope.from, -1), to: changes.mapPos(scope.to, 1) }; } };
  }
  //: **In a wide pane opening Find moves nothing** (the owner, 2026-12-26: "find and replace forces a new line on the documents"):
  //: the panel floats over the text, the editor's scroll margins step a match clear of it, and only a match on the first lines,
  //: which cannot scroll clear, is given room (`reveal`). A narrow pane gives the panel its whole width, so there the text starts
  //: below it from the opening, at its full height, Replace row included, so that opening the row moves nothing either.
  function docFindRoom(view, { replace, acts, panel }) {
    const pad = () => parseFloat(getComputedStyle(view.contentDOM).paddingTop) || 0;
    const narrow = () => view.dom.clientWidth < DOC_FIND_NARROW;
    let given = 0;
    let width = 0;
    const roomFor = (room) => {
      given = room;
      if (room) view.dom.style.setProperty("--doc-find-clear", `${room}px`);
      else view.dom.style.removeProperty("--doc-find-clear");
      view.dom.toggleAttribute("data-find-room", !!room);
    };
    //: What the panel's own opening and closing change is given back to a page that was scrolled.
    const hold = (before) => {
      const moved = pad() - before;
      if (moved && view.scrollDOM.scrollTop > 0) view.scrollDOM.scrollTop += moved;
    };
    const clear = () => {
      const bar = panel().closest(".cm-panels");
      if (!bar) return;
      const before = pad();
      const was = [replace.hidden, acts.hidden, bar.classList.contains("cm-panels-narrow")];
      const tight = narrow();
      width = view.dom.clientWidth;
      bar.classList.toggle("cm-panels-narrow", tight);
      //: Wide again: the narrow pane's room goes. A wide pane's own room, a first line's match, stays while the panel does.
      if (!tight) {
        if (was[2]) (roomFor(0), hold(before));
        return;
      }
      replace.hidden = acts.hidden = false;
      const room = Math.ceil(bar.getBoundingClientRect().bottom - view.dom.getBoundingClientRect().top);
      [replace.hidden, acts.hidden] = was;
      if (room !== given) (roomFor(room), hold(before));
    };
    //: The match just stepped to, measured where it would sit with the editor scrolled to the top, so the editor's own scroll to it
    //: need not have happened. Not drawn yet (a step from far below): asked again in the measure that follows, three times at most.
    const reveal = (tries = 0) => view.requestMeasure({
      key: "docFindReveal",
      read: () => {
        const bar = panel().closest(".cm-panels");
        if (!bar || narrow()) return 0;
        const { from, to } = view.state.selection.main;
        const start = view.coordsAtPos(from, 1);
        const end = view.coordsAtPos(to, -1);
        if (!start || !end) return -1;
        const down = view.scrollDOM.scrollTop;
        const at = { left: start.left, top: start.top + down, bottom: start.bottom + down };
        return docFindUnder(at, { right: end.right, top: end.top + down }, bar.getBoundingClientRect());
      },
      write: (under) => {
        if (under > 0) roomFor(pad() + under);
        else if (under < 0 && tries < 3) reveal(tries + 1);
      },
    });
    return {
      clear,
      reveal,
      resized: () => view.dom.clientWidth !== width,
      shut: () => {
        const before = pad();
        roomFor(0);
        panel().remove();
        hold(before);
      },
    };
  }
  function docFindPanel(view, CM, { scopes = false } = {}) {
    let query = CM.search.getSearchQuery(view.state);
    const field = (name, label, value) => docFindEl("textarea", { className: "cm-textfield", name, value, rows: 1, wrap: "off", spellcheck: false, placeholder: label, title: `${label} (Ctrl+Enter for a new line)`, attrs: { "aria-label": label, form: "" } });
    const search = field("search", "Find", query.search);
    search.setAttribute("main-field", "true");
    const replace = field("replace", "Replace with", query.replace);
    const count = docFindEl("span", { className: "cm-search-count muted text-sm", attrs: { role: "status" } });
    const on = { case: false, word: false, regexp: false, "keep-case": false, "in-selection": false };
    const row = docFindReplaceRow(CM, view, () => query, count, on);
    const { acts, replaceVia } = row;
    const refold = docFindOptions(CM, view, on, {
      scopes,
      replacing: () => !replace.hidden,
      commit: () => { commit(); refold(); },
      within: () => { row.within(); refold(); },
    });
    const fold = refold();
    const sync = () => {
      Object.assign(on, { case: query.caseSensitive, word: query.wholeWord, regexp: query.regexp });
      search.value = query.search;
      replace.value = query.replace;
      grow();
    };
    //: A field that gained or lost a line changes the panel's height, so the text below it is given the new room.
    const grow = () => [search, replace].map(docFindRows).some(Boolean) && clear();
    const commit = () => {
      const next = new CM.search.SearchQuery({ search: search.value, replace: replace.value, caseSensitive: on.case, wholeWord: on.word, regexp: on.regexp, literal: !on.regexp });
      if (next.eq(query)) return;
      query = next;
      view.dispatch({ effects: CM.search.setSearchQuery.of(next) });
    };
    const step = (name, label, icon, run) => {
      const button = docFindButton(name, label, [docFindIcon(icon)], "cm-button cm-search-step");
      button.addEventListener("click", () => run(view));
      return button;
    };
    const chevron = docFindButton("replace-toggle", "Show replace", [docFindIcon("caret-right")], "cm-button cm-search-chevron");
    chevron.setAttribute("aria-expanded", "false");
    chevron.setAttribute("aria-controls", "cm-search-replace-row");
    const close = docFindButton("close", "Close find", [docFindIcon("x")], "cm-search-close");
    close.addEventListener("click", () => CM.search.closeSearchPanel(view));
    const tools = docFindEl("span", { className: "cm-search-tools" }, [count, step("prev", "Previous match", "caret-up", CM.search.findPrevious), step("next", "Next match", "caret-down", CM.search.findNext), fold, close]);
    //: The Replace row is hidden, not removed, so the chevron can open it and the field keeps what was typed.
    const { clear, reveal, resized, shut } = docFindRoom(view, { replace, acts, panel: () => dom });
    const showReplace = (open) => {
      replace.hidden = acts.hidden = !open;
      chevron.setAttribute("aria-expanded", String(open));
      chevron.title = chevron.ariaLabel = open ? "Hide replace" : "Show replace";
      chevron.firstChild.className = `ph ph-caret-${open ? "down" : "right"}`;
      refold();
    };
    chevron.addEventListener("click", () => showReplace(replace.hidden));
    showReplace(false);
    const dom = docFindEl("div", { className: "cm-search", attrs: { role: "search", "aria-label": "Find and replace" } }, [chevron, search, tools, replace, acts]);
    dom.docFindReplace = showReplace;
    dom.addEventListener("input", (event) => event.target.matches?.(".cm-textfield") && (grow(), commit()));
    dom.addEventListener("change", commit);
    dom.docFindReplaceNext = () => replaceVia(false);
    docFindKeys(CM, view, dom, search, replace);
    const show = (state, update) => {
      count.textContent = docSearchCountText(state, CM);
      const replaced = update?.transactions.find((tr) => tr.isUserEvent("input.replace.all"));
      let n = 0;
      replaced?.changes.iterChanges(() => { n += 1; });
      //: Replace all says what it did; the count alone read "No matches" (audit 1212).
      if (replaced) count.textContent = `Replaced ${n} match${n === 1 ? "" : "es"}`;
      if (query.search && !query.valid) search.setAttribute("aria-invalid", "true");
      else search.removeAttribute("aria-invalid");
    };
    show(view.state);
    return {
      dom,
      top: true,
      mount: () => {
        search.select();
        //: In the editor's own measuring, before the frame is drawn: here each read laid the page out in the press.
        view.requestMeasure({ key: "docFindClear", read: () => null, write: () => { [search, replace].forEach(docFindRows); clear(); } });
      },
      destroy: shut,
      update(update) {
        if (update.docChanged) row.mapScope(update.changes);
        //: A pane made wider or narrower (the editor's own measuring says so): the panel's shape and the room it needs again.
        if (update.geometryChanged && resized()) view.requestMeasure({ key: "docFindClear", read: () => null, write: clear });
        let changed = false;
        let asked = false;
        for (const tr of update.transactions) {
          for (const e of tr.effects) {
            if (!e.is(CM.search.setSearchQuery)) continue;
            asked = true;
            if (!e.value.eq(query)) { query = e.value; changed = true; }
          }
        }
        if (changed) sync();
        if (asked) refold();
        if (update.transactions.some((tr) => tr.isUserEvent("select.search") || tr.isUserEvent("input.replace"))) reveal();
        if (asked || update.docChanged || update.selectionSet) show(update.state, update);
      },
    };
  }
  //: The one search extension the document, its split view and a note's edit box share.
  function docCmSearch(CM, options) {
    return CM.search.search({ top: true, literal: true, createPanel: (view) => docFindPanel(view, CM, options) });
  }
  Object.assign(window, { docCmSearch: Object.assign(docCmSearch, { rows: docFindRows, line: docFindLine }) });
})();
