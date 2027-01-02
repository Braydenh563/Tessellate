// browser-kept.js: Settings, Data, Clear and forget, "What this browser keeps": what this browser holds for the app
// besides the notebook, each with its size and its Clear. Recent searches, previews and the Guide's conversation are
// settings-data.js's own rows; the app's files are app-reset.js's. Loaded with the pane (`renderSettingsClear`).
(() => {
  //: The two stores this browser draws from, opened as their owners open them (undo-store.js, mermaid-draw.js), so
  //: looking first never leaves either one without its table.
  const DIAGRAMS = { db: "memorymap-mermaid", table: "svg" };
  const STEPS = { db: "memorymap-undo", table: "stacks" };

  //: How a page was left, by the key it is kept under. Listed by name: a key that is not here (the look, the shortcuts,
  //: an alarm, a draft, the sign-in) is never touched.
  const PLACES = ["activeTab", "notesSection", "notesRailWidth", "notes-rail", "chat-aside", "chat-aside-width", "timeline-aside", "timeline-aside-width", "libraryView", "library-sort", "library-media-view", "library-media-sort",
    "library-docs-sort", "library-docs-open", "library-skills-sort", "library-links-view", "library-boards-filter", "settingsFolds", "doc-view-mode",
    "doc-view-by-doc", "doc-positions", "docSidebarSection", "timeline-view", "timeline-group", "timeline-cal-span", "graph-minimap-size",
    "graph-minimap-collapsed", "graph-minimap-corner", "tessellate.ocr.view", "tessellate.ocr.places", "wb-sidebar", "wb-expanded-nodes", "wbLastBoardKind"];
  const DRAFTS = ["captureDraft", "boxDraft", "captureCardDraft", "quickNoteDraft", "note-edit-draft", "reminder-draft", "reminder-edits", "writingRoomDraft", "captureWindowDraft"];

  function openStore({ db, table }) {
    return new Promise((resolve) => {
      try {
        const request = indexedDB.open(db, 1);
        request.onupgradeneeded = () => request.result.createObjectStore(table);
        request.onsuccess = () => resolve(request.result);
        request.onerror = request.onblocked = () => resolve(null);
      } catch {
        resolve(null);
      }
    });
  }

  //: One act on a store, then closed: an open connection would hold up the lock's own delete.
  async function onStore(store, mode, act) {
    const db = await openStore(store);
    if (!db) return null;
    try {
      return await new Promise((resolve) => {
        const deal = db.transaction(store.table, mode);
        const request = act(deal.objectStore(store.table));
        deal.oncomplete = () => resolve(request?.result ?? null);
        deal.onerror = deal.onabort = () => resolve(null);
      });
    } catch {
      return null;
    } finally {
      db.close();
    }
  }

  const count = (store) => onStore(store, "readonly", (table) => table.count()).then((n) => n || 0);
  const heldPlaces = () => PLACES.filter((key) => prefs.has(key));

  function draftsHeld() {
    const written = DRAFTS.filter((key) => String(prefs.get(key, "") || "").trim()).length;
    //: A private one is sealed under its box's name (kept-words.js): `captureDraft|vault`.
    const sealed = Object.keys(prefs.json("sealedWords", {}) || {}).filter((slot) => DRAFTS.includes(slot.split("|")[0])).length;
    return written + sealed + Object.keys(prefs.json("doc-edit-drafts", {}) || {}).length;
  }

  function paint(id, words, any = true) {
    const what = $(`${id}-what`);
    if (what) what.textContent = words;
    const button = $(id);
    if (button) button.disabled = !any;
  }

  //: Board changes waiting for the app (whiteboard-instances.js); null when the browser won't say.
  const boardsHeld = async () => ((await ensureModule("heldFiles")) ? window.heldFilesKeep.rows.read("board").then((rows) => rows.length, () => null) : null);

  async function renderBrowserKept() {
    const [diagrams, steps] = await Promise.all([count(DIAGRAMS), count(STEPS)]);
    paint("clear-diagrams", diagrams ? `${nounCount(diagrams, "diagram")} kept so ${diagrams === 1 ? "it opens" : "they open"} at once. Drawn again when needed.` : "No diagram is kept here.", diagrams);
    paint("clear-steps", steps ? `The last steps on ${nounCount(steps, "board or document", "boards and documents")}, so Undo still works after a reload.` : "No undo steps are kept here.", steps);
    const places = heldPlaces().length;
    paint("clear-places", places ? "The open tab, sorting, widths and folded groups." : "Every page opens as it does the first time.", places);
    const drafts = draftsHeld();
    const boards = await boardsHeld();
    const waiting = (prefs.json("noteOutbox", []) || []).length + boards;
    const parts = [drafts && nounCount(drafts, "draft"), waiting && `${nounCount(waiting, "item")} waiting to be sent`].filter(Boolean);
    paint("kept-drafts", parts.length ? `${parts.join(" and ")}. Only saving or emptying them where you wrote them clears them.` : boards === null ? "Could not read what is kept for the boards. Reload to try again." : "Nothing unsaved is kept here.");
  }

  SURFACES.wire("clear-diagrams", "click", async () => {
    const had = await count(DIAGRAMS);
    await onStore(DIAGRAMS, "readwrite", (table) => table.clear());
    await renderBrowserKept();
    if (had) toast(`Cleared ${nounCount(had, "diagram")}. They are drawn again when needed.`);
  });

  SURFACES.wire("clear-steps", "click", async () => {
    const [keys, values] = await Promise.all([onStore(STEPS, "readonly", (table) => table.getAllKeys()), onStore(STEPS, "readonly", (table) => table.getAll())]);
    if (!keys?.length) return;
    const clear = async () => { await undoStoreClear(); await renderBrowserKept(); };
    await clear();
    const back = async () => {
      await onStore(STEPS, "readwrite", (table) => { keys.forEach((key, i) => table.put(values[i], key)); });
      await renderBrowserKept();
    };
    offerUndo("Cleared undo steps", "Undo steps cleared.", back, clear, { ms: 10000 });
  });

  SURFACES.wire("clear-places", "click", async () => {
    const held = heldPlaces().map((key) => [key, prefs.get(key)]);
    if (!held.length) return;
    const clear = async () => { held.forEach(([key]) => prefs.remove(key)); await renderBrowserKept(); };
    await clear();
    const back = async () => { held.forEach(([key, value]) => prefs.set(key, value)); await renderBrowserKept(); };
    offerUndo("Cleared page choices", "Cleared. Pages open as new after a reload.", back, clear, { ms: 10000 });
  });

  window.renderBrowserKept = renderBrowserKept;
})();
