// documents-find-panel.js: the editor's compact find and replace panel (the library's search panel under its own commands).
// Moved out of documents-cm-load.js (L624 size ratchet) and wrapped: only `docCmSearch` goes on `window`; nothing here runs at load.
(() => {
  //: How many matches the find panel's query has, said in the panel (audit
  //: 1028 U9): the library's panel finds without ever saying how many. Counted
  //: only while the panel is open and only when the text or the query changed,
  //: and stopped at 1,000 so a one-letter query in a long file stays cheap.
  const DOC_SEARCH_COUNT_CAP = 1000;
  function docSearchCountText(state, CM) {
    const query = CM.search.getSearchQuery(state);
    if (!query.search) return "";
    //: A pattern that does not parse says so (L-documents-141: "(alpha" with Regexp said nothing).
    if (!query.valid) return "Not a valid pattern";
    let n = 0;
    let at = 0;
    //: Which match the selection is on (L-documents-161), so the panel says "2 of 4" and not only "4 matches".
    const { from, to } = state.selection.main;
    for (const cursor = query.getCursor(state); n < DOC_SEARCH_COUNT_CAP && !cursor.next().done;) {
      n += 1;
      if (cursor.value.from === from && cursor.value.to === to) at = n;
    }
    if (!n) return "No matches";
    if (n >= DOC_SEARCH_COUNT_CAP) return "1,000+ matches";
    return at ? `${at} of ${n}` : `${n} match${n === 1 ? "" : "es"}`;
  }
  //: **The find panel is one compact widget** (owner, 2026-12-20: the library's panel wrapped to three rows, 270 px): a row of
  //: chevron, Find, count, Previous, Next, three option toggles, the scope menu and close; the chevron opens the Replace row. It is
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
  function docFindToggles(CM, view, commit) {
    const toggles = {};
    const make = (name, glyph, label) => {
      const button = docFindButton(name, label, [docFindEl("span", { className: `cm-search-glyph cm-search-glyph-${name}`, textContent: glyph })], "cm-button cm-search-toggle");
      button.setAttribute("aria-pressed", "false");
      button.addEventListener("click", () => {
        button.setAttribute("aria-pressed", String(button.getAttribute("aria-pressed") !== "true"));
        commit();
      });
      toggles[name] = button;
      return button;
    };
    return { toggles, buttons: [make("case", "Aa", "Match case"), make("word", "ab", "Whole word"), make("regexp", ".*", "Regular expression")] };
  }
  //: Find in every document, or replace in every document: the same words and options carry over (audit 1028 D33).
  function docFindScopeMenu(CM, view) {
    const asked = () => CM.search.getSearchQuery(view.state);
    return kebabMenu([
      { label: "ph:magnifying-glass Find in all documents", run: () => docFindInDocuments(asked().search) },
      { label: "ph:swap Replace in all documents", run: () => { const q = asked(); openDocReplace({ find: q.search, replace: q.replace, caseSensitive: q.caseSensitive, regexp: q.regexp, wholeWord: q.wholeWord }); } },
    ], "Search every document");
  }
  //: On a phone the three options and the scope menu fold into one menu whose rows say their state (L-documents-1346): the tools
  //: then fit one row of 44px targets. Both sets are in the panel; the stylesheet shows the one the width asks for.
  function docFindFolder(CM, view, toggles, commit, scopes) {
    let fold = null;
    return () => {
      const rows = [["case", "Match case"], ["word", "Whole word"], ["regexp", "Regular expression"]].map(([name, label]) => ({
        label: `${label}: ${toggles[name].getAttribute("aria-pressed") === "true" ? "on" : "off"}`,
        run: () => { toggles[name].setAttribute("aria-pressed", String(toggles[name].getAttribute("aria-pressed") !== "true")); commit(); },
      }));
      const asked = () => CM.search.getSearchQuery(view.state);
      if (scopes) rows.push(
        { label: "ph:magnifying-glass Find in all documents", run: () => docFindInDocuments(asked().search) },
        { label: "ph:swap Replace in all documents", run: () => { const q = asked(); openDocReplace({ find: q.search, replace: q.replace, caseSensitive: q.caseSensitive, regexp: q.regexp, wholeWord: q.wholeWord }); } },
      );
      const next = kebabMenu(rows, "Search options");
      next.classList.add("cm-search-fold");
      if (fold) fold.replaceWith(next);
      return (fold = next);
    };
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
      if (event.target === search) { event.preventDefault(); (event.shiftKey ? CM.search.findPrevious : CM.search.findNext)(view); }
      else if (event.target === replace) { event.preventDefault(); dom.docFindReplaceNext(); }
    });
  }
  //: The Replace row's buttons and what they do (Replace, Replace all, Keep case, In selection). `query` is read when pressed, since
  //: the panel replaces it as the user types; `mapScope` keeps the In selection range on its text through edits.
  function docFindReplaceRow(CM, view, query, count) {
    const one = docFindButton("replace-one", "Replace", [document.createTextNode("Replace")]);
    //: **Keep case** (L-documents-1354): "cat" found as "Cat" or "CAT" is written as "Dog" or "DOG", as Word and VS Code offer. Only with Match case and
    //: Regular expression off, where the found words differ in case; otherwise the library's own replace runs.
    const keep = docFindButton("keep-case", "Keep the case of what is replaced", [document.createTextNode("Keep case")], "cm-button cm-search-toggle cm-search-keep");
    keep.setAttribute("aria-pressed", "false");
    keep.addEventListener("click", () => keep.setAttribute("aria-pressed", String(keep.getAttribute("aria-pressed") !== "true")));
    //: **In selection** (L-documents-1544): Replace and Replace all work inside the text that was selected when this was pressed, as Word's
    //: "Selection" scope does. The range follows edits (`update`), so replacing does not leave it behind.
    const within = docFindButton("in-selection", "Replace only inside the text selected now", [document.createTextNode("In selection")], "cm-button cm-search-toggle cm-search-keep");
    within.setAttribute("aria-pressed", "false");
    let scope = null;
    within.addEventListener("click", () => {
      const { from, to } = view.state.selection.main;
      const was = scope;
      scope = was || from === to ? null : { from, to };
      within.setAttribute("aria-pressed", String(!!scope));
      if (!was && !scope) count.textContent = "Select text first";
    });
    const adapt = (found, text) => (found.length > 1 && found === found.toUpperCase() && found !== found.toLowerCase() ? text.toUpperCase()
      : /^\p{Lu}/u.test(found) && found.slice(1) === found.slice(1).toLowerCase() ? text.charAt(0).toUpperCase() + text.slice(1) : text);
    const replaceVia = (everything) => {
      const keepCase = keep.getAttribute("aria-pressed") === "true" && !query().caseSensitive && !query().regexp;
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
    const acts = docFindEl("span", { className: "cm-search-acts", id: "cm-search-replace-row" }, [one, all, keep, within]);
    return { acts, replaceVia, mapScope: (changes) => { if (scope) scope = { from: changes.mapPos(scope.from, -1), to: changes.mapPos(scope.to, 1) }; } };
  }
  function docFindPanel(view, CM, { scopes = false } = {}) {
    let query = CM.search.getSearchQuery(view.state);
    const field = (name, label, value) => docFindEl("input", { className: "cm-textfield", name, value, placeholder: label, attrs: { "aria-label": label, form: "" } });
    const search = field("search", "Find", query.search);
    search.setAttribute("main-field", "true");
    const replace = field("replace", "Replace with", query.replace);
    const count = docFindEl("span", { className: "cm-search-count muted text-sm", attrs: { role: "status" } });
    const { toggles, buttons } = docFindToggles(CM, view, () => commit());
    const refold = docFindFolder(CM, view, toggles, () => commit(), scopes);
    const fold = refold();
    const sync = () => {
      toggles.case.setAttribute("aria-pressed", String(query.caseSensitive));
      toggles.word.setAttribute("aria-pressed", String(query.wholeWord));
      toggles.regexp.setAttribute("aria-pressed", String(query.regexp));
      search.value = query.search;
      replace.value = query.replace;
    };
    const commit = () => {
      const next = new CM.search.SearchQuery({ search: search.value, replace: replace.value, caseSensitive: toggles.case.getAttribute("aria-pressed") === "true", wholeWord: toggles.word.getAttribute("aria-pressed") === "true", regexp: toggles.regexp.getAttribute("aria-pressed") === "true" });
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
    const tools = docFindEl("span", { className: "cm-search-tools" }, [count, step("prev", "Previous match", "caret-up", CM.search.findPrevious), step("next", "Next match", "caret-down", CM.search.findNext), ...buttons, ...(scopes ? [docFindScopeMenu(CM, view)] : []), fold, close]);
    const row = docFindReplaceRow(CM, view, () => query, count);
    const { acts, replaceVia } = row;
    //: The Replace row is hidden, not removed, so the chevron can open it and the field keeps what was typed.
    //: The text starts below the floating panel: its height, read when it opens, when Replace opens or closes and on each update.
    const clear = () => {
      const bar = acts.closest(".cm-panels");
      if (bar) view.dom.style.setProperty("--doc-find-clear", `${Math.ceil(bar.getBoundingClientRect().bottom - view.dom.getBoundingClientRect().top)}px`);
    };
    const showReplace = (open) => {
      replace.hidden = acts.hidden = !open;
      chevron.setAttribute("aria-expanded", String(open));
      chevron.title = chevron.ariaLabel = open ? "Hide replace" : "Show replace";
      chevron.firstChild.className = `ph ph-caret-${open ? "down" : "right"}`;
      clear();
    };
    chevron.addEventListener("click", () => showReplace(replace.hidden));
    showReplace(false);
    const dom = docFindEl("div", { className: "cm-search", attrs: { role: "search", "aria-label": "Find and replace" } }, [chevron, search, tools, replace, acts]);
    dom.docFindReplace = showReplace;
    dom.addEventListener("input", (event) => event.target.matches?.(".cm-textfield") && commit());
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
        //: The panel floats over the page, so the text starts below it: the document's first lines can then be scrolled clear of it.
        clear();
      },
      destroy: () => view.dom.style.removeProperty("--doc-find-clear"),
      update(update) {
        if (update.docChanged) row.mapScope(update.changes);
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
        clear();
        if (asked || update.docChanged || update.selectionSet) show(update.state, update);
      },
    };
  }
  //: The one search extension the document, its split view and a note's edit box share.
  function docCmSearch(CM, options) {
    return CM.search.search({ top: true, createPanel: (view) => docFindPanel(view, CM, options) });
  }
  Object.assign(window, { docCmSearch });
})();
