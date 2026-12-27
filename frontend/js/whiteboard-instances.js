(() => {
  // whiteboard-instances.js: board state per instance (L-whiteboard-53, for L-documents-104).
  // Wrapped: two names on `window`, `wbInstances` (the board side) and `wbInstance` (the mount API documents
  // builds to, L-documents-104); nothing here runs at load but the page instance's creation and the event router.
  //
  //: **The board's globals keep meaning "the active board".** `wbState`,
  //: `currentBoardId`, `wbSelectedItem`, `wbMultiSelection`, `wbUndoStack`,
  //: `wbRedoStack` and `wbZoom` are read at about nine hundred sites; renaming
  //: each to an instance field was the riskier change. An instance holds its own
  //: copy of them while another board is active, and `activate` swaps the live
  //: globals out to the outgoing instance and in from the incoming one, so the
  //: full-page board is just the default instance and nothing it does changed.
  //: The container and its layers are found through the active instance
  //: (`container()`, `layer(id)`): the page board resolves them by id as before,
  //: a mounted one inside its own element by `data-wb-layer`, since an id can
  //: appear once on a page.
  const PAGE_CONTAINER = "whiteboard-container";
  //: The page behaviour's settings an embed's copy takes over
  //: (tests/test_wb_instances.py checks whiteboard.js's chain uses no other).
  const ZOOM_SETTINGS = ["scaleExtent", "wheelDelta", "filter", "clickDistance", "tapDistance", "duration"];
  const ZOOM_EVENTS = ["zoom", "start.companion", "start.companionstill", "end.shield"];
  const list = [];
  let active = null;
  let made = 0;

  function newInstance(container, boardId) {
    return {
      container, boardId: boardId ?? null, state: { nodes: [], sketches: [], objects: [] },
      selectedItem: null, multiSelection: new Set(), undoStack: [], redoStack: [], zoom: null,
      mapState: null, renderPending: false, changeFns: new Set(), editable: true, listeners: [],
      //: `stale`: a save failed while this board was not live, so it reads itself again when it is
      //: (the page board); `reload`: an embed's own read, which needs no live globals.
      stale: false, reload: null,
      invZoom: "1", invTimer: 0, key: ++made,
      //: The tool in hand on this board (L-whiteboard-61): a new one starts on the page board's first tool.
      tool: "pan",
      //: `wbHistoryBoard`, the board whose stacks `wbHistoryFor` holds live: an
      //: instance's own, so its first read keeps the stacks it has.
      historyBoard: String(boardId ?? "default"),
    };
  }

  //: **One zoom behaviour per container**, built from the page's own, so its
  //: transform lives on its own element (d3 keeps it there) and its listeners
  //: run the board's one handler with that instance live: a pan in a document
  //: never moves the page board.
  function instanceZoom(inst) {
    const zoom = d3.zoom();
    const base = wbInstances.page.zoom;
    for (const key of ZOOM_SETTINGS) zoom[key](base[key]());
    //: A read-only board has no tool, so any plain drag pans it (L-whiteboard-54);
    //: the wheel keeps the page's rule.
    if (!inst.editable) {
      const wheel = base.filter();
      zoom.filter(function (event) {
        return event.type === "wheel" ? wheel.call(this, event) : !event.ctrlKey && !(event.button > 1);
      });
    }
    for (const name of ZOOM_EVENTS) {
      const handler = base.on(name);
      if (handler) zoom.on(name, function (event) {
        if (active !== inst) activateInstance(inst);
        return handler.call(this, event);
      });
    }
    return zoom;
  }

  function stashGlobals(inst) {
    inst.state = wbState;
    inst.boardId = window.currentBoardId ?? null;
    inst.selectedItem = wbSelectedItem;
    inst.multiSelection = new Set(wbMultiSelection);
    inst.undoStack = wbStacks.undo;
    inst.redoStack = wbStacks.redo;
    inst.zoom = wbZoom;
    inst.mapState = window.wbMapState ?? null;
    inst.historyBoard = wbStacks.historyBoard;
    inst.tool = window.currentTool;
    inst.optsView = wbFmtState.opts?.view();
  }

  function restoreGlobals(inst) {
    wbState = inst.state;
    window.currentBoardId = inst.boardId;
    wbSelectedItem = inst.selectedItem;
    //: A const Set other code holds by reference: refilled, never replaced.
    wbMultiSelection.clear();
    for (const key of inst.multiSelection) wbMultiSelection.add(key);
    wbStacks.undo = inst.undoStack;
    wbStacks.redo = inst.redoStack;
    wbZoom = inst.zoom;
    window.wbMapState = inst.mapState;
    wbStacks.historyBoard = inst.historyBoard;
    window.currentTool = inst.tool;
    //: A board never shown starts on pixels and no page frames (L-whiteboard-67).
    wbFmtState.opts?.view(inst.optsView || { unit: "px", pagesKey: "" });
  }

  //: The same caches openWhiteboardBoard drops on a board switch: each answers
  //: for elements of the board that was live, and the next one has others.
  function dropBoardCaches() {
    wbItemElCache.clear();
    wbItemElIndex.count = -1;
    wbClearMapNodeSizeCache();
    Object.assign(wbBoardBgCache, { sig: "", pass: false });
    wbNavState.stale = true;
    wbLinkParseCache.clear();
    //: The canvas's screen box: a key or a paste routed to another board has no press to drop it first.
    wbClearCanvasRectCache();
  }

  //: Returns the outgoing board's nudge save (wbCancelBoardTimers), called while
  //: its globals are still live; nothing when `inst` is already active.
  function activateInstance(inst) {
    if (!inst || inst === active) return undefined;
    //: A render queued for the outgoing board is called off with its timers and
    //: queued again when that board is active once more.
    const pending = wbRenderQueued || Boolean(wbRenderFrame);
    const flushed = wbCancelBoardTimers();
    stashGlobals(active);
    active.renderPending = pending;
    active = inst;
    restoreGlobals(inst);
    dropBoardCaches();
    wbUpdateUndoRedoButtons();
    //: The toolbar and the incoming container's cursor show its own tool.
    wbSelectToolRef?.swap(inst.tool);
    //: The read counts only if it replaced `wbState` while `inst` was still live. The fetch
    //: toasts its own failure and drops an answer for another board, so either leaves
    //: `inst` stale and its next activation reads again (L-whiteboard-74).
    if (inst.stale) {
      inst.stale = false;
      const before = wbState;
      fetchWhiteboardState().then(() => {
        if (active === inst && wbState !== before) wbScheduleRender();
        else inst.stale = true;
      });
    }
    if (inst.renderPending) {
      inst.renderPending = false;
      wbScheduleRender();
    }
    return flushed;
  }

  //: A board inside `container`, on `boardId`, with its own state and zoom.
  //: Not activated: the first gesture on it, or the caller, does that.
  function mountInstance(container, boardId, editable = true) {
    const inst = newInstance(container, boardId);
    inst.editable = editable;
    inst.zoom = instanceZoom(inst);
    d3.select(container).call(inst.zoom).on("dblclick.zoom", null);
    list.push(inst);
    for (const entry of handlers) bindOne(inst, entry);
    return inst;
  }

  //: **The board's own listeners, on every instance's container** (L-whiteboard-54).
  //: initWhiteboard binds its pointer, key, wheel and drop handlers through `on` (`bindBoard` here),
  //: once; each instance, the page's and every embed's, gets its own copy, which
  //: makes that instance live before the handler runs, so a handler reads the
  //: board the event happened on. A read-only embed gets only the `view` ones
  //: (pan and zoom).
  const handlers = [];
  function bindOne(inst, entry) {
    if (!inst.editable && !entry.view) return;
    const el = inst.container || document.getElementById(PAGE_CONTAINER);
    if (!el) return;
    const fn = function (event) {
      if (active !== inst) activateInstance(inst);
      return entry.fn.call(this, event);
    };
    el.addEventListener(entry.type, fn, entry.opts);
    inst.listeners.push([el, entry.type, fn, entry.opts]);
  }
  function bindBoard(type, fn, opts, view = false) {
    const entry = { type, fn, opts, view };
    handlers.push(entry);
    for (const inst of list) bindOne(inst, entry);
  }
  function unbindInstance(inst) {
    for (const [el, type, fn, opts] of inst.listeners) el.removeEventListener(type, fn, opts);
    inst.listeners = [];
  }

  //: The embed an event's target is inside, or null: document-wide handlers
  //: (keys, paste) ask it to know whose board a keystroke is for.
  function embedFor(target) {
    if (!target) return null;
    return list.find((inst) => inst.container && inst.container.contains?.(target)) || null;
  }

  function unmountInstance(inst) {
    if (inst === wbInstances.page) throw new Error("the page board is never unmounted");
    if (active === inst) activateInstance(wbInstances.page);
    d3.select(inst.container).on(".zoom", null);
    unbindInstance(inst);
    clearTimeout(inst.invTimer);
    const at = list.indexOf(inst);
    if (at >= 0) list.splice(at, 1);
  }

  function activeContainer() {
    return active.container || document.getElementById(PAGE_CONTAINER);
  }

  function activeLayer(id) {
    return active.container ? active.container.querySelector(`[data-wb-layer="${id}"]`) : document.getElementById(id);
  }

  //: **A board selector, inside the active board** (L-whiteboard-55): searched in
  //: its container, the layer ids it names read as an embed's `data-wb-layer`.
  //: The page board's selector is unchanged and searched in the page container,
  //: so an embed's cards (same ids, same classes) are never found for the page.
  const LAYER_IDS = /#(wb-(?:svg-layer|zoom-group|shapes-group|lines-group|strokes-group|html-layer|overlay-layer|overlay-zoom-group))(?![\w-])/g;
  const scoped = (selector) => (active.container ? selector.replace(LAYER_IDS, '[data-wb-layer="$1"]') : selector);
  function queryOne(selector) {
    return activeContainer()?.querySelector(scoped(selector)) ?? null;
  }
  function queryEvery(selector) {
    return activeContainer()?.querySelectorAll(scoped(selector)) ?? [];
  }

  //: After each recorded edit (wbPushUndo): the active board's `onChange` listeners.
  function notifyChanged() {
    for (const fn of [...active.changeFns]) {
      try {
        fn();
      } catch (err) {
        console.warn("board onChange listener failed", err);
      }
    }
  }

  //: **An embed's own DOM**: the page board's three layers, found by
  //: `data-wb-layer` inside its container instead of by id.
  function embedSkeleton(box) {
    const svg = (layerId, cls) => {
      const el = document.createElementNS("http://www.w3.org/2000/svg", cls ? "svg" : "g");
      if (cls) el.setAttribute("class", cls);
      el.setAttribute("data-wb-layer", layerId);
      return el;
    };
    const base = svg("wb-svg-layer", "wb-svg-layer");
    const zoomGroup = svg("wb-zoom-group");
    zoomGroup.append(svg("wb-shapes-group"), svg("wb-lines-group"), svg("wb-strokes-group"));
    base.append(zoomGroup);
    const html = document.createElement("div");
    html.className = "wb-html-layer";
    html.setAttribute("data-wb-layer", "wb-html-layer");
    const overlay = svg("wb-overlay-layer", "wb-svg-layer");
    overlay.append(svg("wb-overlay-zoom-group"));
    box.append(base, html, overlay);
  }

  //: **Every board event finds its own board first** (L-whiteboard-62). Window and document
  //: listeners (keys, paste, the drags' window halves, the menus' outside clicks) read the
  //: live globals, so the board an event starts on is made live before any of them runs: one
  //: window capture listener, registered at load ahead of every board file after this one,
  //: activates the embed the target is in, or the page board for its own view and toolbar.
  //: Only the events that start something: a move or a lift during a drag stays with the
  //: board the drag began on, and so does a wheel turned while a button is held.
  const ROUTED = ["pointerdown", "mousedown", "touchstart", "contextmenu", "dblclick", "wheel", "keydown", "focusin", "paste", "drop"];
  function routeToBoard(event) {
    //: Only the page board: nothing to route, so every key and wheel in the app costs one compare (L-whiteboard-76).
    if (list.length === 1) return;
    if (event.type === "wheel" && event.buttons) return;
    const target = event.target;
    const onPageView = document.getElementById(PAGE_CONTAINER)?.contains?.(target) || target?.closest?.("#library-view-whiteboard");
    const inst = embedFor(target) || (onPageView ? page : null);
    if (inst) activateInstance(inst);
  }
  for (const type of ROUTED) window.addEventListener(type, routeToBoard, { capture: true, passive: true });

  //: Draws `inst` with its globals live, then gives them back. The render's
  //: page-wide chrome (the empty hint, the count, the navigator, the outline) is
  //: written for the page board only, so the page needs no redraw after it.
  function drawEmbed(inst) {
    const was = active;
    activateInstance(inst);
    try {
      renderWhiteboardNow();
    } finally {
      activateInstance(was);
    }
  }

  //: **The mount API** (L-documents-104): a board inside `host`, an empty element
  //: the caller owns. Resolves once the board is read and drawn.
  //: One run of initWhiteboard for every embed made before the page board was
  //: ever opened: it binds the board's handlers through `on`, so an embed made
  //: without waiting for it would be a board that cannot be edited (L-whiteboard-63).
  let embedBoardInit = null;
  let embedHints = 0;
  //: A board's title for an embed's accessible name: the boards list, shared by embeds made together and read again when a board is missing from it.
  let embedTitles = null;
  async function embedTitle(boardId) {
    if (boardId == null) return "";
    embedTitles ??= apiPagedList("/whiteboard/boards", 200, { silent: true }).catch(() => (embedTitles = null));
    const rows = await embedTitles;
    const found = rows?.find((row) => row.id === boardId);
    if (!found) embedTitles = null; //: A board made or renamed since the read: ask again next time.
    return found?.title?.trim() || "";
  }
  async function createEmbed(host, boardId, opts = {}) {
    const editable = opts.editable === true;
    //: Only a real promise is kept, and a failed one is dropped, so the next embed tries again (L-whiteboard-75).
    if (!embedBoardInit) {
      const run = window.initWhiteboard?.();
      if (run && typeof run.then === "function") embedBoardInit = run.catch((err) => { embedBoardInit = null; throw err; });
    }
    await embedBoardInit;
    const box = document.createElement("div");
    box.className = editable ? "whiteboard-container wb-embed" : "whiteboard-container wb-embed wb-embed-readonly";
    box.tabIndex = 0;
    //: **An embed is named and roled by what it can do** (L-whiteboard-72): a read-only one is a group
    //: (pan and zoom only), an editable one an application that points at a hidden keyboard hint.
    box.setAttribute("role", editable ? "application" : "group");
    box.setAttribute("aria-roledescription", "canvas");
    box.setAttribute("aria-label", opts.title || "Board");
    embedSkeleton(box);
    host.append(box);
    //: The hint sits beside the box in the host, not inside it: the box's children are the board's layers only.
    let hint = null;
    if (editable) {
      hint = document.createElement("span");
      hint.className = "visually-hidden";
      hint.id = `wb-embed-hint-${++embedHints}`;
      hint.textContent = "Tab moves through the items, the arrow keys move what is selected, and a letter picks a tool.";
      host.append(hint);
      box.setAttribute("aria-describedby", hint.id);
    }
    const inst = mountInstance(box, boardId, editable);
    box.setAttribute("data-wb-embed", String(inst.key));
    inst.destroyed = false;
    //: The title is looked up after the mount, so a slow list never holds the board back; "Board" stays until it lands.
    if (!opts.title) embedTitle(boardId).then((title) => { if (title && !inst.destroyed) box.setAttribute("aria-label", title); });
    //: `opts.historyKey` names this embed to its host, so its undo history is kept under its own key (L-whiteboard-70).
    if (opts.historyKey != null) wbEmbedHistoryRestore(inst, opts.historyKey);

    async function reloadEmbed() {
      const url = boardId ? `/whiteboard/?board_id=${boardId}` : "/whiteboard/";
      const [state, mapState] = await Promise.all([apiJson(url), wbRefreshMapState(boardId ?? null)]);
      if (inst.destroyed) return;
      if (active === inst) {
        wbState = state;
        window.wbMapState = mapState;
      } else {
        inst.state = state;
        inst.mapState = mapState;
      }
      drawEmbed(inst);
    }

    function destroyEmbed() {
      if (inst.destroyed) return;
      inst.destroyed = true;
      unmountInstance(inst);
      inst.changeFns.clear();
      box.remove();
      hint?.remove();
    }

    inst.reload = reloadEmbed;
    try {
      await reloadEmbed();
    } catch (err) {
      destroyEmbed();
      throw err;
    }
    return {
      instance: inst,
      destroy: destroyEmbed,
      reload: reloadEmbed,
      focus: () => box.focus(),
      onChange(fn) {
        inst.changeFns.add(fn);
        return () => inst.changeFns.delete(fn);
      },
    };
  }

  const page = newInstance(null, null);
  page.zoom = wbZoom;
  list.push(page);
  active = page;

  //: **Board writes made while the server cannot be reached are kept, then sent** (L-whiteboard-109, the owner's
  //: call). A stroke or shape drawn offline was thrown away and a drag went back, under a toast that said
  //: "Retrying". Now a create (a sketch, a card, a text box or other board object, a picture) is drawn at once under
  //: a `pending-` id and sent with a `client_key` the server dedupes (a resend whose answer was lost gets the first
  //: row, not a second); a move keeps where it was dropped and is saved again. A picture's bytes stay on this tab
  //: (`keepFile`) and are uploaded with its create. Each keeps the space it was made in and is sent there. Kept for
  //: this tab's life, through a reload and a lock (`keepCopy`; every restart of the app is a lock, and the lock loads
  //: the page afresh), but for a picture: held-files.js keeps its bytes, and the next page offers it for the Library.
  //: Sent when the server answers again (`noteServerUp`), the notebook is unlocked, or the browser says it is online.
  //: What may land later is held (`api.later`, and a shut private space); any other refusal is said.
  const jobs = [];
  const sent = { pending: null, landed: 0, again: 0 }; // the send under way, how many have landed in it, the next try
  const files = new Map(); // a picture kept on this tab: its object URL to its bytes
  const newKey = () => `wb-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
  const plural = (n, one) => `${n} ${one}${n === 1 ? "" : /[sx]$/.test(one) ? "es" : "s"}`;
  const OBJECT_NOUNS = { text: "text box", image: "picture", frame: "frame", table: "table", diagram: "diagram" };
  //: A held change that names a picture still on this tab is a "picture change"; a card made with its note a "new note card".
  const noun = ({ create, kind, item }) => (!create ? (holds(item) ? "picture change" : "move") : kind === "sketch" ? (wbIsLinkSketch(item) ? "link" : "drawing")
    : kind === "node" ? (item.note ? "new note card" : "card") : OBJECT_NOUNS[item.kind] || "board item");
  //: True when what is about to be sent names a picture whose bytes are still only on this tab.
  const holds = (body) => files.size > 0 && [...files.keys()].some((url) => JSON.stringify(body ?? null).includes(url));
  const live = () => jobs.filter((j) => !j.dropped);
  //: "2 drawings, 1 card and 1 move": each noun once, in the order first kept, moves last.
  function say() {
    const counts = new Map();
    for (const job of live().filter((j) => !j.refused).sort((a, b) => !a.create - !b.create)) counts.set(noun(job), (counts.get(noun(job)) || 0) + 1);
    const parts = [...counts].map(([one, n]) => plural(n, one));
    for (const t of document.querySelectorAll("#toast-box .toast")) if (t.wbOutbox) dismissToast(t);
    if (!parts.length) return;
    const what = parts.length > 1 ? `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}` : parts[0];
    const only = alone ? " Some of it is in this window only: don't close or reload yet." : "";
    toast(`Tessellate can't save right now. Kept on this tab until it's back: ${what}.${only}`, "info");
    const box = document.getElementById("toast-box");
    if (box?.lastElementChild) box.lastElementChild.wbOutbox = true;
  }
  //: A create of `kind` (sketch, node, object), with its one Undo step: offline, drawn now under a pending id and
  //: sent with its key (the Undo comes when it lands, `sendOne`). Answers the row for the caller to put on the board.
  //: `note`, for a card that makes its note first (a note card's clone, a branch; L-whiteboard-118), is that note's
  //: body: made first under its own key; offline the two wait as one job, the card reading the note's words.
  //: **A held change keeps its own space, never "all"** (the security read of 2026-12-27): sent under "all" with the
  //: private spaces shut, a private item read as deleted and its words went into the default space, readable. The
  //: item's own; else the one on screen; else its board's (the scratch board All draws on is the default's).
  const spaceOf = (item, boardId, on = activeSpaceId()) => {
    if (item?.workspace_id) return item.workspace_id;
    if (on !== "all") return on;
    if (boardId == null) return "default";
    const rows = ["objects", "nodes", "sketches"].flatMap((list) => wbState?.[list] || []);
    return (window.currentBoardId === boardId && wbState?.space) || rows.find((r) => r.board_id === boardId && r.workspace_id)?.workspace_id || "default";
  };
  async function create(kind, body, note = null) {
    const key = newKey(), space = spaceOf(null, body.board_id ?? null);
    try {
      check(body);
      if (note) body = { ...body, entry_id: (await makeNote(note, key, space)).id };
      const res = await apiJson(WB_KIND_INFO[kind].base, { method: "POST", body: JSON.stringify({ ...body, client_key: key }) });
      wbPushUndo({ action: "create", kind, id: res.id });
      return res;
    } catch (err) {
      if (!api.later(err)) throw err;
      const item = { ...body, workspace_id: space, id: `pending-${key}`, created_at: new Date().toISOString(), ...(note && body.entry_id == null ? { note } : {}) };
      add({ create: true, kind, key, item, boardId: body.board_id ?? null, space });
      return item;
    }
  }
  //: A note a card is made for, under its card's key plus `-note`: a resend is the note the first one made.
  async function makeNote(note, key, space) {
    const entry = await apiJson("/entries", { method: "POST", body: JSON.stringify({ ...note, defer_filing: true, client_key: `${key}-note` }), headers: inSpace(space) });
    wbPushUndo({ action: "noteMade", entryId: entry.id });
    return entry;
  }
  //: A picture whose upload found no server: its bytes kept for this tab, named by an object URL the board can draw.
  function keepFile(file) {
    const url = URL.createObjectURL(file);
    files.set(url, file);
    const lock = lockFor(spaceOf(null, window.currentBoardId ?? null));
    ensureModule("heldFiles").then((ok) => ok && files.has(url) && heldFilesKeep.hold(file, lock)); // a reload offers it back (L-general-3340)
    return url;
  }
  //: A picture for a board item's address (a replaced picture, a fill, a topic's picture): its stored address, or
  //: with no server its bytes kept here (`keepFile`) and uploaded when the item's save is sent (L-whiteboard-118).
  async function upload(file) {
    try {
      return await store(file);
    } catch (err) {
      if (!api.later(err)) throw err;
      return keepFile(file);
    }
  }
  //: A save that names what still waits here, a picture or the item a link goes to, waits for it: thrown as a lost
  //: server is, so `hold` keeps it.
  function check(body) {
    const words = JSON.stringify(body ?? null);
    if (holds(body) || live().some((job) => job.create && words.includes(job.item.id))) throw new TypeError("what it names is still on this tab");
  }
  async function store(file, space = spaceOf(null, window.currentBoardId ?? null)) {
    const form = new FormData();
    form.append("file", file);
    form.append("board", "true"); // board-only until Save to Library, as a picture placed online (K18)
    return (await heldFilesKeep("uploads", file, () => apiJson("/media/upload", { method: "POST", headers: { ...authHeaders(), ...inSpace(space) }, body: form }), lockFor(space))).url;
  }
  //: The pictures an item names that are still on this tab go up first; the item then names the stored copies.
  async function sendFiles(item, space) {
    for (const [url, file] of files) {
      if (!JSON.stringify(item.data ?? null).includes(url)) continue;
      const stored = await store(file, space);
      URL.revokeObjectURL(url);
      files.delete(url);
      item.data = typeof item.data === "string" ? item.data.split(url).join(stored) : JSON.parse(JSON.stringify(item.data).split(url).join(stored));
    }
  }
  const inSpace = (space) => ({ "X-Workspace-ID": space });
  //: Held: `at` is when, for the server to refuse a resend over a newer change (`X-Held-For`).
  function add(job) {
    jobs.push({ at: Date.now(), ...job });
    say();
    keepCopy();
  }
  //: A save that failed for want of the server: kept (one per item, the latest state wins). True when held.
  function hold(err, kind, item, space = activeSpaceId()) {
    if (!(api.later(err) || err?.status === 423) || !item) return false;
    if (jobs.some((j) => j.item === item)) keepCopy();
    else {
      const boardId = item.board_id ?? window.currentBoardId ?? null;
      add({ kind, key: newKey(), item, boardId, space: spaceOf(item, boardId, space) });
    }
    return true;
  }
  //: A pending item saves nothing itself: its create carries what it holds when it is sent.
  const pending = (item) => typeof item?.id === "string" && item.id.startsWith("pending-");
  //: `pending`, asked where a change to such an item is not saved: the copy a reload reads takes the change.
  const waiting = (item) => pending(item) && (keepCopy(), true);
  //: A board read again while writes wait keeps them: the pending items drawn and the held moves where dropped.
  function keep(state, boardId) {
    //: The default board is each space's own: one space's waiting items are not drawn on another's.
    const here = activeSpaceId();
    for (const job of jobs) {
      if (job.boardId !== (boardId ?? null)) continue;
      if (here !== "all" && job.space !== here) continue;
      const list = WB_KIND_INFO[job.kind].list;
      const rows = state[list] || (state[list] = []);
      if (job.create) {
        if (!job.dropped && !rows.includes(job.item)) rows.push(job.item);
        continue;
      }
      const fresh = rows.find((r) => r.id === job.item.id);
      if (fresh && fresh !== job.item) {
        Object.assign(fresh, WB_KIND_INFO[job.kind].payload(job.item));
        job.item = fresh;
      }
    }
  }
  //: A pending item deleted before it was sent is taken off this tab and never sent. True when it was one.
  function drop(item) {
    const job = jobs.find((j) => j.create && j.item === item);
    if (!job) return false;
    job.dropped = true;
    heldFilesKeep.letGo?.(files.get(item.data?.url));
    if (files.delete(item.data?.url)) URL.revokeObjectURL(item.data.url);
    const list = WB_KIND_INFO[job.kind].list;
    if (wbState?.[list]) wbState[list] = wbState[list].filter((r) => r !== item);
    say();
    keepCopy();
    wbScheduleRender();
    return true;
  }
  //: A create landed: the new row takes the pending one's place, and what named the pending id names the new one.
  //: True when it is on the board open here, which then takes its Undo step.
  function landed(job, res) {
    const { kind, item } = job;
    //: A link still waiting that names this one names the new row, also with no board open.
    for (const { create: made, item: link } of jobs) {
      if (made && link !== item && typeof link.data === "string") link.data = link.data.split(JSON.stringify(item.id)).join(JSON.stringify(res.id));
    }
    //: Changed while its create was out: the change is saved after it, its board open or not.
    if (JSON.stringify(WB_KIND_INFO[kind].payload(item)) !== job.sent) {
      Object.assign(res, WB_KIND_INFO[kind].payload(item));
      jobs.push(after(job, kind, res));
    }
    const rows = wbState?.[WB_KIND_INFO[kind].list] || [];
    const at = rows.indexOf(item);
    if (at < 0) return false;
    //: A new object, not the pending one renamed: the render keys groups by id, so the pending group leaves.
    rows[at] = res;
    if ((window.currentBoardId ?? null) !== job.boardId) return false;
    const ids = { sketch: new Map(), node: new Map(), object: new Map() };
    ids[kind].set(item.id, res.id);
    wbRemapUndoIds(ids.object, ids.sketch, ids.node); // a step taken on it while it waited names it now
    for (const link of wbState.sketches || []) {
      if (typeof link.data !== "string" || !link.data.includes(item.id)) continue;
      link.data = link.data.split(JSON.stringify(item.id)).join(JSON.stringify(res.id));
      if (!pending(link) && !jobs.some((j) => j.item === link)) jobs.push(after(job, "sketch", link));
    }
    return true;
  }
  //: A save that follows a create: of the same board and space, held from now.
  const after = ({ boardId, space }, kind, item) => ({ kind, key: newKey(), item, boardId, space, at: Date.now() });
  async function sendOne(job) {
    if (job.dropped) return;
    //: Every resend says it is one: a 404 for one is never "gone" while a private space is shut (app_guards.py).
    const headers = { ...inSpace(job.space), "X-Held-For": String(Math.max(0, Date.now() - job.at)) };
    await sendFiles(job.item, job.space);
    if (job.create) {
      const { kind, item } = job;
      //: A card made with its note: the note first, under its own key, and the card then names it.
      if (item.note && item.entry_id == null) {
        item.entry_id = job.noteId = (await apiJson("/entries", {
          method: "POST", headers, body: JSON.stringify({ ...item.note, defer_filing: true, client_key: `${job.key}-note` }),
        })).id;
      }
      const body = { ...WB_KIND_INFO[kind].payload(item), board_id: job.boardId, client_key: job.key };
      job.sent = JSON.stringify(WB_KIND_INFO[kind].payload(item));
      const res = await apiJson(WB_KIND_INFO[kind].base, { method: "POST", body: JSON.stringify(body), headers });
      //: Deleted while its create was out: it is taken back off the server too.
      if (job.dropped) return void (await apiJson(`${WB_KIND_INFO[kind].base}/${res.id}`, { method: "DELETE", headers }));
      if (job.noteId) await refreshEntries([job.noteId]).catch(() => {}); // the card reads its words from the note list
      const step = { action: "create", kind, id: res.id };
      if (landed(job, res)) wbPushUndo(job.noteId ? { action: "batch", entries: [step, { action: "noteMade", entryId: job.noteId }] } : step);
      return;
    }
    const info = WB_KIND_INFO[job.kind];
    const saved = await apiJson(`${info.base}/${job.item.id}`, { method: "PUT", body: JSON.stringify(info.payload(job.item)), headers });
    Object.assign(job.item, saved);
  }
  const wordsOf = (item) => item.note?.content || (typeof item.data === "object" && item.data?.content) || "";
  const keysOf = (a, b) => [...new Set([...Object.keys(a), ...Object.keys(b)])];
  //: The server's copy of a value and this one's: a field left empty is one left out.
  const same = (a, b) => (a && b && typeof a === "object" ? keysOf(a, b).every((key) => same(a[key], b[key])) : (a ?? null) === (b ?? null));
  //: A held text box's words, beside what is there now: a new box, sent as a create.
  function beside({ kind, item, boardId, space }, mine, list, gone) {
    const key = newKey();
    const copy = { ...mine, id: `pending-${key}`, board_id: boardId, x: (item.x || 0) + 24, y: (item.y || 0) + 24 };
    jobs.push({ create: true, kind, key, item: copy, boardId, space, at: Date.now() });
    if (list && (window.currentBoardId ?? null) === boardId) list.push(copy);
    toast(`A text box was ${gone ? "deleted" : "changed since"} while Tessellate was out of reach: your words are beside it, in a new one.`, "info");
  }
  //: **Refused, and kept** until it is sent or the owner says: a text box whose item was changed or deleted
  //: meanwhile goes beside what is there now, a change the server already has is let go, and the rest stays, not
  //: resent by itself, with its words to copy and a way to discard it. True when nothing is left to keep.
  function refused(job, err) {
    const { kind, item, create: made } = job;
    const info = WB_KIND_INFO[job.kind];
    const list = wbState?.[info.list];
    console.warn(`[Whiteboard] a change kept while offline was refused: ${err.message}`);
    const changed = !made && err.status === 409 && err.body?.code === "changed_since";
    const now = changed && err.detail.current;
    const mine = info.payload(item);
    if (now && Object.keys(mine).every((key) => !(key in now) || same(mine[key], now[key]))) return true;
    const gone = !made && err.status === 404;
    const words = wordsOf(item);
    const shown = list?.find((row) => row.id === item.id);
    if (now && shown) Object.assign(shown, now);
    if (kind === "object" && words && (gone || (now && wordsOf(now) !== words))) {
      beside(job, mine, list, gone);
      return true;
    }
    job.refused = changed ? "that item was changed since" : err.message;
    askAbout(job);
    return false;
  }
  function discard(job) {
    if (drop(job.item)) return;
    jobs.splice(jobs.indexOf(job), 1);
    keepCopy();
  }
  function askAbout(job) {
    const words = wordsOf(job.item);
    const text = `${voiceLine("failed", "save a change made while offline", job.refused)} It is kept on this tab.`;
    const offer = () => toast("Discard the change kept on this tab?", false, { exempt: true, action: ["Discard it", () => discard(job)] });
    toast(text, false, { exempt: true, action: words ? ["Copy its words", () => (copyToClipboard(words), offer())] : ["Discard it", () => discard(job)] });
  }
  //: Each in turn. One the server cannot take now (its private space shut, a fault on that row) waits and the rest
  //: go, with what names a create still waiting; no answer at all, or the password asked for, stops the lot.
  async function sendAll() {
    const stuck = [];
    for (let at = 0; at < jobs.length; ) {
      const job = jobs[at];
      if (job.refused || (!job.dropped && stuck.some((id) => JSON.stringify(job.item).includes(id)))) {
        at++;
        continue;
      }
      try {
        await sendOne(job);
        if (!job.dropped) sent.landed++;
      } catch (err) {
        if (err.status === 423 || err.status === 429 || err.status >= 500) {
          if (job.create) stuck.push(job.item.id);
          at++;
          continue;
        }
        if (api.later(err)) break;
        if (!refused(job, err)) {
          if (job.create) stuck.push(job.item.id);
          keepCopy();
          at++;
          continue;
        }
      }
      jobs.splice(at, 1);
      keepCopy();
    }
    if (jobs.some((job) => !job.refused)) {
      clearTimeout(sent.again); // the next sign of the app sends the rest, and so does time
      sent.again = setTimeout(flush, 15000);
      return;
    }
    if (sent.landed) toast(`Saved ${plural(sent.landed, "board change")} made while Tessellate was out of reach.`, "info");
    for (const t of document.querySelectorAll("#toast-box .toast")) if (t.wbOutbox) dismissToast(t);
    sent.landed = 0;
    wbScheduleRender();
  }
  function flush() {
    if (!jobs.length) return Promise.resolve();
    sent.pending = sent.pending || sendAll().finally(() => { sent.pending = null; });
    return sent.pending;
  }
  window.addEventListener("online", flush);
  //: **The copy a reload or a lock reads is sealed, always** (vault-unlock.js `TAB_KEEPS` leaves it): written as each
  //: change is held, under the lock of its own space, never readable. What cannot be sealed or stored stays in this
  //: page's memory alone, and is said (`alone`; `settled` keeps Lock from loading the page afresh over it).
  const CARRIED = "wb-outbox";
  let unopened = []; // rows of the last page whose key is not here yet: written back as they are
  let alone = 0;
  let turn = Promise.resolve();
  const inTurn = (work) => (turn = turn.then(work, work).catch((error) => console.warn(error.message)));
  const keepCopy = () => inTurn(writeCopy);
  function tabCopy(work) {
    try {
      return work(sessionStorage);
    } catch {
      return null; // blocked or full
    }
  }
  //: The one key a space's words may rest under. A space the list cannot name is taken for private while any may
  //: be: no key for it is no copy, said on screen, never another space's key.
  function lockFor(space) {
    const one = spacesCache.find((row) => row.id === space);
    if (one) return one.is_private ? "space" : "vault";
    return space === "default" || (spacesCache.length && !spacesCache.some((row) => row.is_private)) ? "vault" : "space";
  }
  let shutSaid = 0; // how many rows were last said to wait for the private spaces
  async function writeCopy() {
    //: Taken before the first wait: a lock takes the keys out of memory right after it asks (`typed-words-keep`).
    const now = {};
    for (const lock of ["space", "vault"]) now[lock] = window.heldFilesKeep?.sealer?.(lock);
    const ready = !live().length || (await ensureModule("heldFiles"));
    for (const job of live()) {
      const { create: made, kind, key, item, boardId, space, at, refused: no } = job;
      if (holds(item)) {
        job.row = null; // names a picture whose bytes are in this window alone
        continue;
      }
      const words = JSON.stringify({ create: made, kind, key, item, boardId, space, at, refused: no });
      if (job.row && job.words === words) continue;
      const lock = lockFor(space);
      const sealed = ready ? await (now[lock] || ((text) => heldFilesKeep.seal(text, lock)))(words).catch(() => null) : null;
      job.words = words;
      job.row = sealed ? { key, sealed } : null;
    }
    const rows = [...unopened, ...live().flatMap((job) => job.row || [])];
    const written = tabCopy((store) => (rows.length ? store.setItem(CARRIED, JSON.stringify(rows)) : store.removeItem(CARRIED), true));
    const only = live().filter((job) => !written || !job.row).length;
    if (only === alone) return;
    alone = only;
    say();
  }
  //: The last page's, opened as its keys are to be had: at load, after an unlock, on a change of space, and when the
  //: app answers again.
  async function readCopy() {
    const found = JSON.parse(tabCopy((store) => store.getItem(CARRIED)) || "[]");
    unopened = found.filter((row) => !jobs.some((job) => job.key === row.key));
    if (!(await ensureModule("heldFiles"))) return;
    heldFilesKeep.scope().catch(() => {}); // the keys in hand before the app can go away
    let back = 0;
    for (const row of [...unopened]) {
      const words = await heldFilesKeep.unseal(row.sealed).catch(() => null);
      if (!words) continue;
      unopened = unopened.filter((one) => one !== row);
      const job = { ...JSON.parse(words), row, words };
      jobs.push(job);
      if (job.refused) askAbout(job);
      back++;
    }
    const shut = unopened.filter((row) => row.sealed.scope === "space").length;
    if (shut && shut !== shutSaid) toast(`${plural(shut, "board change")} kept on this tab ${shut === 1 ? "waits" : "wait"} for your private spaces to be unlocked.`, "info");
    shutSaid = shut;
    if (!back) return;
    if (wbState) {
      keep(wbState, window.currentBoardId);
      wbScheduleRender();
    }
    say();
    flush();
  }
  const carriedBack = () => inTurn(readCopy);
  document.addEventListener("private-spaces-open", () => inTurn(async () => {}).then(flush));
  for (const name of ["typed-words-keep", "pagehide"]) (name === "pagehide" ? window : document).addEventListener(name, keepCopy);
  for (const name of ["tab-words-changed", "private-spaces-open", "spacechange", "server-back"]) document.addEventListener(name, carriedBack);
  //: Signed in again: a restarted app asks for the password before it takes what waited here.
  document.addEventListener("lockscreen", () => document.getElementById("lock-overlay")?.classList.contains("hidden") && (carriedBack(), flush()));
  //: Whether every change held is in the copy too: a lock loads the page afresh only then.
  const settled = () => keepCopy().then(() => !alone);
  const createSketch = (body) => create("sketch", body);
  const outbox = { create, createSketch, keepFile, upload, check, hold, pending, waiting, drop, keep, flush, settled, get size() { return live().length; } };

  const wbInstances = {
    outbox, page, list, mount: mountInstance, unmount: unmountInstance, activate: activateInstance, container: activeContainer, layer: activeLayer, query: queryOne, queryAll: queryEvery, changed: notifyChanged, on: bindBoard, embedFor,
    get active() { return active; },
    //: The page board is live: its view's own chrome (the rulers, the map rings) is drawn for it only (L-whiteboard-60).
    get onPage() { return active === page; },
  };

  //: The file's surface: what other files call.
  Object.assign(window, { wbInstances, wbInstance: { create: createEmbed } });
  setTimeout(carriedBack); // once the board's other files are in
})();
