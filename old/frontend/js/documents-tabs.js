// documents-tabs.js: the editor's open documents as a tab strip (audit 1028 D52).
//
// The smallest multi-file workspace: every document you open, of any kind
// (writing, plain text, CSV, a diagram, code; the owner 2026-12-13), is remembered
// (up to eight, this browser only, ids and nothing else) and, once two are
// open, a strip of them sits above the editor. A tab is a plain
// `openDocument(id)`, so saving the one you leave, the conflict check and the
// restored caret are the editor's own; nothing here touches a document's text.
// Split panes stay the editor's own Ctrl+\ split.
//
// Loaded in the Library bundle right after documents.js, which announces
// a `doc-shown` event when a document opens (detail: the document) and when
// the page goes back to the list (detail: null). One closure and no exports.
(() => {
  const KEY = "doc-tabs";
  const MAX = 8;

  const read = () => prefs.json(KEY, []).filter((id) => Number.isInteger(id)).slice(0, MAX);
  const write = (ids) => prefs.set(KEY, JSON.stringify(ids.slice(0, MAX)));
  //: The empty page you write in makes no record until you do (decided, dog1-1025
  //: 16), so its tab is drawn from the page itself: no id, no storage, and the
  //: real tab replaces it when `doc-made` arrives.
  let blankOpen = false;

  //: The title a tab carries: the open document's own box while it is the open
  //: one (a rename shows at once), else the list row.
  function labelOf(id) {
    if (!id || (currentDoc && currentDoc.id === id)) return $("doc-title").value.trim() || "Untitled";
    return (docs.find((d) => d.id === id)?.title || "").trim() || "Untitled";
  }

  //: A document you open joins the strip; the oldest tab that is not the open
  //: one falls off past eight. Called from `openDocument` with the document
  //: now on screen, and with null from `showNoDocument`.
  function docTabsNote(doc) {
    blankOpen = !doc;
    if (doc) {
      //: A tab keeps its place when it is chosen again; only a new file is added, at the end.
      const ids = read();
      if (!ids.includes(doc.id)) {
        ids.push(doc.id);
        while (ids.length > MAX) ids.shift();
        write(ids);
      }
    }
    docTabsRender();
  }

  //: The strip as it stands. Hidden for a blank page and
  //: fewer than two tabs; a tab whose document is gone from the list (deleted,
  //: or in the bin) is dropped here rather than offered.
  function docTabsRender() {
    const row = $("doc-tabs-row");
    const strip = $("doc-tabs");
    if (!row || !strip) return;
    let ids = read();
    if (docs.length) {
      const kept = ids.filter((id) => (currentDoc && currentDoc.id === id) || docs.some((d) => d.id === id));
      if (kept.length !== ids.length) write((ids = kept));
    }
    const blank = blankOpen && !currentDoc && ids.length > 0;
    const show = blank || (Boolean(currentDoc) && ids.length > 1 && ids.includes(currentDoc.id));
    row.classList.toggle("hidden", !show);
    //: The arrows open the tab they land on, and that redraws the strip: the focus goes to the open tab's new button, or the next arrow went nowhere.
    const held = strip.contains(document.activeElement);
    strip.replaceChildren();
    if (!show) return;
    const shown = blank ? [...ids, 0] : ids;
    //: Two documents named alike (two t.js) read the same on a tab, to the eye and to a reader: the repeats are numbered.
    const labels = shown.map(labelOf);
    for (const id of shown) {
      const tab = document.createElement("button");
      const active = blank ? id === 0 : currentDoc.id === id;
      tab.type = "button";
      tab.className = "doc-tab";
      tab.dataset.docId = String(id);
      if (!id) tab.dataset.blank = "true";
      tab.setAttribute("role", "tab");
      tab.setAttribute("aria-selected", active ? "true" : "false");
      tab.setAttribute("aria-keyshortcuts", "Delete");
      tab.tabIndex = active ? 0 : -1;
      const name = document.createElement("span");
      name.className = "doc-tab-name";
      //: Each tab closes itself: the x is the pointer's way, Delete on the
      //: focused tab the keyboard's (a button here would be one control
      //: inside another, or a child the tablist may not own).
      const x = document.createElement("span");
      x.className = "doc-tab-x";
      x.setAttribute("aria-hidden", "true");
      const glyph = document.createElement("i");
      glyph.className = "ph ph-x";
      x.appendChild(glyph);
      tab.append(name, x);
      nameTab(tab, labelOf(id));
      const same = labels.filter((l) => l === labelOf(id));
      if (same.length > 1) {
        const numbered = `${labelOf(id)} (${labels.slice(0, shown.indexOf(id) + 1).filter((l) => l === labelOf(id)).length} of ${same.length})`;
        tab.title = numbered;
        tab.setAttribute("aria-label", numbered);
      }
      strip.appendChild(tab);
      if (held && active) tab.focus();
    }
    openTabInView.write(openTabInView.read());
  }

  //: The open document's tab is on screen: opened from the list with a row of tabs already there, or the window narrowed,
  //: it stood past the strip's edge, and the strip named every document but the one being written. The strip's own
  //: scrollLeft, never `scrollIntoView`, which walks every scrolling box above it.
  const openTabInView = {
    read() {
      const box = $("doc-tabs");
      const tab = box?.querySelector('.doc-tab[aria-selected="true"]');
      if (!tab) return 0;
      const [edge, own] = [box.getBoundingClientRect(), tab.getBoundingClientRect()];
      return Math.min(0, own.left - edge.left) || Math.max(0, own.right - edge.right);
    },
    write(by) {
      if (by) $("doc-tabs").scrollLeft += by;
    },
  };

  function nameTab(tab, label) {
    tab.querySelector(".doc-tab-name").textContent = label;
    tab.title = label;
    tab.removeAttribute("aria-label");
    tab.querySelector(".doc-tab-x").title = `Close ${label}`;
  }

  //: Closing the open tab goes to its right neighbour (the one to the left when
  //: it was the last), whose `openDocument` saves the one you leave first;
  //: closing another just drops it, and the open file stays. The empty page's
  //: tab has no record: closing it opens the last tab. The last tab left is
  //: not closable here: the strip hides at one, and the dock's Documents
  //: button is the way back. Focus stays in the strip, on the open tab.
  function docTabsClose(id) {
    const ids = read();
    const hadFocus = $("doc-tabs").contains(document.activeElement);
    const refocus = (done) => {
      if (hadFocus) Promise.resolve(done).then(() => $("doc-tabs").querySelector('.doc-tab[aria-selected="true"]')).then((tab) => (tab?.getBoundingClientRect().height ? tab : docCmView)?.focus());
    };
    if (!id) return ids.length ? refocus(openDocument(ids[ids.length - 1])) : undefined;
    const at = ids.indexOf(id);
    if (at < 0 || (ids.length < 2 && !blankOpen)) return;
    ids.splice(at, 1);
    write(ids);
    refocus(currentDoc && currentDoc.id === id ? openDocument(ids[Math.min(at, ids.length - 1)]) : docTabsRender());
  }

  function onStripClick(event) {
    const tab = event.target.closest?.(".doc-tab");
    if (!tab) return;
    const id = Number(tab.dataset.docId);
    if (event.target.closest?.(".doc-tab-x")) return docTabsClose(id);
    if (id && currentDoc && currentDoc.id !== id) openDocument(id);
    else if (id && !currentDoc) openDocument(id);
  }

  //: Arrow keys move along the strip and open the tab they land on, the
  //: tablist pattern the other strips follow; Delete closes the focused tab.
  function onStripKey(event) {
    const focused = event.target.closest?.(".doc-tab");
    if (event.key === "Delete" && focused) {
      event.preventDefault();
      return docTabsClose(Number(focused.dataset.docId));
    }
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!step) return;
    const tabs = [...$("doc-tabs").querySelectorAll(".doc-tab")];
    const here = tabs.findIndex((t) => t === document.activeElement);
    const next = tabs[here + step];
    if (here < 0 || !next) return;
    event.preventDefault();
    next.focus();
    next.click();
  }

  //: Middle-click closes, as in every editor with tabs.
  function onStripAux(event) {
    if (event.button !== 1) return;
    const tab = event.target.closest?.(".doc-tab");
    if (!tab) return;
    event.preventDefault();
    docTabsClose(Number(tab.dataset.docId));
  }

  const strip = $("doc-tabs");
  if (strip) {
    strip.addEventListener("click", onStripClick);
    strip.addEventListener("keydown", onStripKey);
    strip.addEventListener("auxclick", onStripAux);
    observeSize(strip, openTabInView);
    //: A rename shows on its tab as it is typed.
    $("doc-title")?.addEventListener("input", () => {
      const tab = strip.querySelector(`.doc-tab[aria-selected="true"]`);
      if (tab) nameTab(tab, labelOf(currentDoc ? currentDoc.id : 0));
    });
  }

  //: documents.js announces `doc-shown` (the document now on screen, or null
  //: on the blank page); nothing here is a global, so the shared scope does not grow.
  document.addEventListener("doc-shown", (event) => docTabsNote(event.detail));
  //: The list was drawn again: a document renamed or binned elsewhere (its row's menu, the Library, Undo) kept its old
  //: tab until the next open. Drawn only when a tab is wrong, so a save never swaps a tab out from under a press.
  document.addEventListener("docs-listed", () => {
    if (!docs.length) return;
    const stale = (tab) => {
      const id = Number(tab.dataset.docId);
      return tab.querySelector(".doc-tab-name").textContent !== labelOf(id) || (id > 0 && id !== currentDoc?.id && !docs.some((d) => d.id === id));
    };
    if ([...$("doc-tabs").children].some(stale)) docTabsRender();
  });
  //: The record a blank page becomes on its first keystroke.
  document.addEventListener("doc-made", (event) => docTabsNote(event.detail));
})();
