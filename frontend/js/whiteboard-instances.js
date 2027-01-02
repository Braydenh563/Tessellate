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
  //: "Retrying". Now a create (a sketch, a card, a topic, a text box or other board object, a picture) is drawn at once
  //: under a `pending-` id and sent with a `client_key` the server dedupes (a resend whose answer was lost gets the first
  //: row, not a second); a move keeps where it was dropped and is saved again. Each keeps the space it was made in and
  //: is sent there. Sent when the server answers again (`noteServerUp`), the notebook is unlocked, or the browser says
  //: it is online. What may land later is held (`api.later`, and a shut private space); any other refusal is said.
  //:
  //: **On this device, not on this tab** (L-whiteboard-10100): a change waiting is a sealed row in the store the staged
  //: files rest in (held-files.js `rows`), a picture it names another, so a closed window, a crash and a restart of the
  //: computer keep them, and the next window opened sends them, on whatever page it is. One window owns each row: it is
  //: taken over once that window is gone, by one other (`adopt`).
  const jobs = [];
  const sent = { pending: null, landed: 0, again: 0, wait: 0 }; // the send under way, how many have landed in it, the next try
  const AGAIN_MS = 15000, AGAIN_MOST_MS = 300000; // the next try by time alone, twice as long after each that got nowhere
  const PASSES_MOST = 4; // one after another: where each failure brings a sign of its own, time takes over
  const FAULTS_MOST = 8; // how often one change may meet a fault of the server's before it is said and left alone
  //: A picture kept here: its object URL to `{ file, id, space, row }`, `row` once its bytes are stored.
  const files = new Map();
  const newKey = () => `wb-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
  const plural = (n, one) => `${n} ${one}${n === 1 ? "" : /[sx]$/.test(one) ? "es" : "s"}`;
  const OBJECT_NOUNS = { text: "text box", image: "picture", frame: "frame", table: "table", diagram: "diagram", topic: "topic" };
  //: A held change that names a picture still kept here is a "picture change"; a card made with its note a "new note card".
  const noun = ({ create, kind, item }) => (!create ? (holds(item) ? "picture change" : "move") : kind === "sketch" ? (wbIsLinkSketch(item) ? "link" : "drawing")
    : kind === "node" ? (item.note ? "new note card" : "card") : OBJECT_NOUNS[item.kind] || "board item");
  const urlsIn = (body) => (files.size ? [...files.keys()].filter((url) => JSON.stringify(body ?? null).includes(url)) : []);
  //: True when what is about to be sent names a picture whose bytes are still only here.
  const urlsOf = ({ item, gone }) => (gone ? [] : urlsIn(item)); // a change's own: none once it is deleted
  const holds = (body) => urlsIn(body).length > 0;
  const live = () => jobs.filter((j) => !j.dropped);
  function hush() {
    for (const t of document.querySelectorAll("#toast-box .toast")) if (t.wbOutbox) dismissToast(t);
  }
  //: "2 drawings, 1 card and 1 move": each noun once, in the order first kept, moves last.
  function say() {
    const counts = new Map();
    for (const job of live().filter((j) => !j.refused).sort((a, b) => !a.create - !b.create)) counts.set(noun(job), (counts.get(noun(job)) || 0) + 1);
    const parts = [...counts].map(([one, n]) => plural(n, one));
    hush();
    if (!parts.length) return;
    const what = parts.length > 1 ? `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}` : parts[0];
    const only = alone ? " Some of it is in this window only: don't close or reload yet." : "";
    toast(`Tessellate can't save right now. Kept on this device until it's back: ${what}.${only}`, "info");
    const box = document.getElementById("toast-box");
    if (box?.lastElementChild) box.lastElementChild.wbOutbox = true;
  }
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
  //: A create of `kind` (sketch, node, object), with its one Undo step: offline, drawn now under a pending id and
  //: sent with its key (the Undo comes when it lands, `sendOne`). Answers the row for the caller to put on the board.
  //: `note`, for a card that makes its note first (a note card's clone, a branch; L-whiteboard-118), is that note's
  //: body: made first under its own key; offline the two wait as one job, the card reading the note's words.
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
      const words = note && body.entry_id == null ? { note } : {};
      const item = { ...body, workspace_id: space, id: `pending-${key}`, created_at: new Date().toISOString(), ...words };
      add({ create: true, kind, key, item, boardId: body.board_id ?? null, space, tried: triedOf(kind, item) });
      return item;
    }
  }
  //: A note a card is made for, under its card's key plus `-note`: a resend is the note the first one made.
  async function makeNote(note, key, space) {
    const entry = await apiJson("/entries", { method: "POST", body: JSON.stringify({ ...note, defer_filing: true, client_key: `${key}-note` }), headers: inSpace(space) });
    wbPushUndo({ action: "noteMade", entryId: entry.id });
    return entry;
  }
  //: A map's new topic whose create found no server (whiteboard-map-record.js): it was taken off the canvas with the
  //: words typed into it. `key` is the one its first send carried, if it `went` out: deleted now, what that may have
  //: made goes too. Its Undo step is on the stack already.
  function keepTopic(row, key, went = false) {
    row.id = `pending-${key}`;
    const boardId = row.board_id ?? null;
    add({ create: true, topic: true, kind: "object", key, item: row, boardId, space: spaceOf(row, boardId), tried: went ? triedOf("object", row) : undefined });
    return row.id;
  }
  //: A picture whose upload found no server: its bytes kept here, named by an object URL the board can draw.
  function keepFile(file) {
    const url = URL.createObjectURL(file);
    files.set(url, { file, id: newKey(), space: spaceOf(null, window.currentBoardId ?? null), row: false });
    keepCopy();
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
    if (holds(body) || live().some((job) => job.create && words.includes(job.item.id))) throw new TypeError("what it names is still kept here");
  }
  const send = (file, space) => {
    const form = new FormData();
    form.append("file", file);
    form.append("board", "true"); // board-only until Save to Library, as a picture placed online (K18)
    return apiJson("/media/upload", { method: "POST", headers: { ...authHeaders(), ...inSpace(space) }, body: form });
  };
  const store = async (file, space = spaceOf(null, window.currentBoardId ?? null)) =>
    (await heldFilesKeep("uploads", file, () => send(file, space), lockFor(space))).url;
  //: One value of an item with `from` made `to`: inside a sketch's words or an object's data, or the value itself.
  function swapped(value, from, to) {
    if (value === from) return to;
    const [one, other] = [JSON.stringify(from), JSON.stringify(to)];
    if (typeof value === "string") return value.split(one).join(other).split(from).join(to);
    return value && typeof value === "object" ? JSON.parse(JSON.stringify(value).split(one).join(other).split(from).join(to)) : value;
  }
  function swap(item, from, to) {
    for (const key of Object.keys(item)) {
      if (key !== "id" && key[0] !== "_" && JSON.stringify(item[key] ?? null).includes(from)) item[key] = swapped(item[key], from, to);
    }
  }
  //: The pictures an item names that are still kept here go up first; the item then names the stored copies.
  async function sendFiles(item, space) {
    for (const url of urlsIn(item)) {
      const stored = (await send(files.get(url).file, space)).url;
      for (const job of jobs) swap(job.item, url, stored);
      swap(item, url, stored);
      letFile(url);
    }
  }
  function letFile(url) {
    spent.set(`board-file:${files.get(url).id}`, false);
    window.heldFilesKeep?.letGo?.(files.get(url).file);
    files.delete(url);
    URL.revokeObjectURL(url);
  }
  const inSpace = (space) => ({ "X-Workspace-ID": space });
  let count = 0; // the order within one millisecond
  //: Held: `at` is when, for the server to refuse a resend over a newer change (`X-Held-For`).
  function add(job) {
    jobs.push({ at: Date.now(), order: ++count, ...job });
    unsaid = true;
    keepCopy();
    if (!sent.again) again();
  }
  //: A save that failed for want of the server: kept (one per item, the latest state wins). True when held.
  function hold(err, kind, item, space = activeSpaceId()) {
    if (!(api.later(err) || err?.status === 423) || !item) return false;
    const job = jobs.find((j) => j.item === item || (!j.create && !j.refused && j.kind === kind && j.item.id === item.id));
    if (job) {
      job.item = item;
      keepCopy();
    } else {
      const boardId = item.board_id ?? window.currentBoardId ?? null;
      add({ kind, key: newKey(), item, boardId, space: spaceOf(item, boardId, space) });
    }
    return true;
  }
  //: A pending item saves nothing itself: its create carries what it holds when it is sent.
  const pending = (item) => typeof item?.id === "string" && item.id.startsWith("pending-");
  //: `pending`, asked where a change to such an item is not saved: the kept copy takes the change.
  //: One that landed while it was still being typed into (`became`) passes the change on to the row it is now.
  function waiting(item) {
    if (!pending(item)) return false;
    const { job, res } = became.get(item) || {};
    if (res) {
      Object.assign(res, WB_KIND_INFO[job.kind].payload(item));
      if (!jobs.some((one) => one.item === res)) jobs.push(after(job, job.kind, res));
      flush();
    }
    keepCopy();
    return true;
  }
  //: A board read again while writes wait keeps them: the pending items drawn and the held moves where dropped.
  function keep(state, boardId) {
    //: The default board is each space's own: one space's waiting items are not drawn on another's.
    const here = activeSpaceId();
    for (const job of live()) {
      if (job.boardId !== (boardId ?? null)) continue;
      //: All spaces leaves a private space's out of its own board, as its notes list does.
      if (here !== "all" ? job.space !== here : job.boardId === null && lockFor(job.space) === "space") continue;
      if (job.gone) continue;
      const list = WB_KIND_INFO[job.kind].list;
      const rows = state[list] || (state[list] = []);
      if (job.create) {
        if (!rows.includes(job.item)) rows.push(job.item);
        continue;
      }
      const fresh = rows.find((r) => r.id === job.item.id);
      if (fresh && fresh !== job.item && !job.refused) {
        Object.assign(fresh, WB_KIND_INFO[job.kind].payload(job.item));
        job.item = fresh;
      }
    }
  }
  //: Off the list, and its row with it. `owner`: thrown away by the person, so gone whatever else is still to be written.
  function done(job, owner = false) {
    const at = jobs.indexOf(job);
    if (at >= 0) jobs.splice(at, 1);
    spent.set(`board:${job.key}`, owner);
    keepCopy();
  }
  //: A pending item deleted before it was sent is taken off this device and never sent. True when it was one.
  function drop(item) {
    const job = jobs.find((j) => j.create && j.item === item);
    if (!job) return false;
    job.gone = true;
    urlsIn(item).filter((url) => !live().some((j) => urlsOf(j).includes(url))).forEach(letFile);
    const list = WB_KIND_INFO[job.kind].list;
    if (wbState?.[list]) wbState[list] = wbState[list].filter((r) => r !== item);
    unsaid = true;
    //: Sent once, its answer out or lost: the server may have it, so the delete waits in its place, with no word of it.
    if (job.out || job.tried) {
      Object.assign(job, { refused: undefined, stopped: undefined, faults: 0 });
      keepCopy();
      flush();
    } else done(job, true);
    wbScheduleRender();
    return true;
  }
  //: Deleted on the server by its owner: a move of it still waiting would find nothing and make it again.
  function forget(kind, ids) {
    for (const job of jobs.filter((j) => !j.create && j.kind === kind && ids.includes(j.item.id))) done(job, true);
  }
  const became = new WeakMap(); // a pending item to the row it landed as
  const triedOf = (kind, item) => JSON.stringify(WB_KIND_INFO[kind].payload(item));
  //: A create landed: the new row takes the pending one's place, and what named the pending id names the new one.
  //: True when it is on the board open here, which then takes its Undo step.
  function landed(job, res) {
    const { kind, item } = job;
    became.set(item, { job, res });
    //: What still waits and names this one (a link, a topic under it) names the new row, also with no board open.
    for (const other of jobs) if (other !== job) swap(other.item, item.id, res.id);
    //: Changed while its create was out, its board open or not; or a create whose answer was lost made the row, and it was
    //: changed since. The row as that create made it is this change's own work; anything else there is somebody else's (`at`).
    const { payload } = WB_KIND_INFO[kind], mine = payload(item), there = payload(res);
    const older = !job.topic && job.tried !== job.sent && !covers(JSON.parse(job.sent), there);
    if (older || JSON.stringify(mine) !== job.sent) {
      const theirs = older && !covers(JSON.parse(job.tried), there);
      jobs.push({ ...after(job, kind, Object.assign(res, mine)), ...(theirs ? { at: job.at } : {}) });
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
      swap(link, item.id, res.id);
      if (!pending(link) && !jobs.some((j) => j.item === link)) jobs.push(after(job, "sketch", link));
    }
    for (const child of wbState.objects || []) if (child.parent_id === item.id) child.parent_id = res.id;
    return true;
  }
  //: A save that follows a create: of the same board and space, held from now. Not one of the person's own to count.
  const after = ({ boardId, space }, kind, item) => ({ kind, key: newKey(), item, boardId, space, at: Date.now(), order: ++count, follows: true });
  //: Of a held create, what the server is sent: a map's topic has a door of its own.
  function createOf({ topic, item, boardId, kind }) {
    const info = WB_KIND_INFO[kind];
    if (!topic) return [info.base, { ...info.payload(item), board_id: boardId }];
    const { parent_id = null, x, y, width, height } = item;
    return [`/whiteboard/boards/${boardId}/nodes`, {
      kind: item.kind, parent_id, text: item.data?.content || "", x, y, width: width || undefined, height: height || undefined,
    }];
  }
  //: Refused as changed since, and what is there now is what this change's own last send wrote, its answer lost: nobody else's.
  function ownAnswer(err, before, went, info) {
    const now = err.status === 409 && err.body?.code === "changed_since" && err.detail.current;
    return Boolean(now && before && before !== went && same(JSON.parse(before), info.payload(now)));
  }
  //: True when it is settled; false when the item was changed while it was out, and is to be sent again.
  async function sendOne(job) {
    //: Every resend says it is one: a 404 for one is never "gone" while a private space is shut (app_guards.py).
    const headers = { ...inSpace(job.space), "X-Held-For": String(Math.max(0, Date.now() - job.at)) };
    const { kind, item } = job, info = WB_KIND_INFO[kind];
    //: Deleted here with its create's answer lost: what that key made goes, if it made anything.
    if (job.gone) return (await apiJson(`/whiteboard/made/${kind}/${job.key}`, { method: "DELETE", headers }).catch(goneAlready)), true;
    await sendFiles(item, job.space);
    if (job.gone) return !job.tried; // deleted while its pictures went up
    //: A card made with its note: the note first, under its own key, and the card then names it.
    if (job.create && item.note && item.entry_id == null) {
      item.entry_id = job.noteId = (await apiJson("/entries", {
        method: "POST", headers, body: JSON.stringify({ ...item.note, defer_filing: true, client_key: `${job.key}-note` }),
      })).id;
    }
    const went = triedOf(kind, item), before = job.tried;
    if (job.create) {
      job.sent = went;
      job.tried ||= went; // kept should the answer be lost: what the server may have made of it
      const [path, body] = createOf(job);
      const res = await apiJson(path, { method: "POST", body: JSON.stringify({ ...body, client_key: job.key }), headers });
      const step = await madeOf(job, res, headers);
      if (step) wbPushUndo(step);
      return true;
    }
    job.tried = went;
    let saved;
    try {
      saved = await apiJson(`${info.base}/${item.id}`, { method: "PUT", body: went, headers });
    } catch (err) {
      if (ownAnswer(err, before, went, info)) return (job.at = Date.now()), false;
      throw err;
    }
    //: Another held change of the same item follows this one, not somebody else's.
    for (const other of jobs) if (other !== job && other.kind === kind && other.item.id === item.id) other.at = Date.now();
    if (triedOf(kind, job.item) !== went) return (job.at = Date.now()), false;
    Object.assign(job.item, saved);
    return true;
  }
  const goneAlready = (err) => {
    if (err.status !== 404) throw err;
  };
  //: A create is on the server: taken back off it when it was deleted meanwhile, else the board's row. Its Undo step, if it is on the board shown.
  async function madeOf(job, res, headers) {
    if (job.gone) return void (await apiJson(`${WB_KIND_INFO[job.kind].base}/${res.id}`, { method: "DELETE", headers }));
    if (job.topic) job.sent = ""; // its create carries its words and place alone: the rest is a save of its own
    if (job.noteId) await refreshEntries([job.noteId]).catch(() => {}); // the card reads its words from the note list
    const step = { action: "create", kind: job.kind, id: res.id };
    if (!landed(job, res)) return null;
    return job.noteId ? { action: "batch", entries: [step, { action: "noteMade", entryId: job.noteId }] } : step;
  }
  const wordsOf = (item) => item.note?.content || (typeof item.data === "object" && item.data?.content) || "";
  const keysOf = (a, b) => [...new Set([...Object.keys(a), ...Object.keys(b)])];
  //: The server's copy of a value and this one's: a field left empty is one left out.
  const same = (a, b) => (a && b && typeof a === "object" ? keysOf(a, b).every((key) => same(a[key], b[key])) : (a ?? null) === (b ?? null));
  //: Everything `a` says is so in `b`, which may say more: a create's answer carries what the server filled in.
  const covers = (a, b) => (a && b && typeof a === "object" ? Object.keys(a).every((key) => covers(a[key], b[key])) : (a ?? null) === (b ?? null));
  //: A held text box's words, beside what is there now: a new box, sent as a create.
  function beside({ kind, item, boardId, space }, mine, list, gone) {
    const key = newKey();
    const copy = { ...mine, id: `pending-${key}`, board_id: boardId, x: (item.x || 0) + 24, y: (item.y || 0) + 24 };
    jobs.push({ create: true, kind, key, item: copy, boardId, space, at: Date.now(), order: ++count });
    if (list && (window.currentBoardId ?? null) === boardId) list.push(copy);
    toast(`A text box was ${gone ? "deleted" : "changed since"} while Tessellate was out of reach: your words are beside it, in a new one.`, "info");
  }
  //: **Refused, and kept** until it is sent or the owner says: a text box whose item was changed or deleted
  //: meanwhile goes beside what is there now, a change the server already has is let go, and the rest stays, not
  //: resent by itself, with its words to copy and a way to discard it. True when nothing is left to keep.
  function refused(job, err) {
    const { kind, item, create: isNew } = job;
    const info = WB_KIND_INFO[job.kind];
    const list = wbState?.[info.list];
    console.warn(`[Whiteboard] a change kept while offline was refused: ${err.message}`);
    const changed = !isNew && err.status === 409 && err.body?.code === "changed_since";
    const now = changed && err.detail.current;
    const mine = info.payload(item);
    if (now && Object.keys(mine).every((key) => !(key in now) || same(mine[key], now[key]))) return true;
    const gone = !isNew && err.status === 404;
    const words = wordsOf(item);
    const shown = list?.find((row) => row.id === item.id);
    if (!isNew) job.item = { ...item, ...mine }; // its own copy: the row on the board takes what is there now
    if (now && shown) Object.assign(shown, now);
    if (kind === "object" && words && (gone || (now && wordsOf(now) !== words))) {
      return beside(job, mine, list, gone), true;
    }
    job.refused = changed ? "that item was changed since" : err.message;
    return false;
  }
  const discard = (job) => drop(job.item) || done(job, true);
  //: What was refused, said once a reason: several refused alike are one toast. One the server only failed at
  //: (`stopped`) can be tried again.
  function askAbout(some) {
    const why = (job) => job.refused || job.stopped;
    for (const reason of new Set(some.map(why))) {
      const those = some.filter((job) => why(job) === reason);
      const one = those.length === 1, it = one ? "it" : "them";
      const wordsNow = () => those.filter((job) => jobs.includes(job)).map((job) => wordsOf(job.item)).filter(Boolean).join("\n\n");
      const words = wordsNow();
      const about = `board-words-${those.some((job) => lockFor(job.space) === "space") ? "space" : "vault"}`;
      const what = one ? "a change made while offline" : plural(those.length, "board change");
      const text = `${voiceLine("failed", `save ${what}`, reason)} ${one ? "It is" : "They are"} kept ${alone ? "in this window" : "on this device"}.`;
      const bin = [`Discard ${it}`, () => those.forEach(discard)];
      const offer = () => toast(`Discard ${one ? "the change" : "the changes"} kept on this device?`, false, { exempt: true, action: bin });
      const again = ["Try again", () => { for (const job of those) job.stopped = job.faults = undefined; flush(); }];
      const copy = [`Copy ${one ? "its" : "their"} words`, () => (wordsNow() && copyToClipboard(wordsNow()), offer())];
      toast(text, false, { exempt: true, about, action: those[0].refused ? (words ? copy : bin) : again });
    }
  }
  //: The creates it names that are not on the server yet.
  const names = (job) => (JSON.stringify(job.item).match(/pending-wb-[\w-]+/g) || []).filter((id) => id !== job.item.id);
  const blocked = (job) => names(job).some((id) => jobs.some((j) => j !== job && j.item.id === id) || unopened.some((row) => id === `pending-${row.key}`));
  const ready = (job) => !job.refused && !job.stopped && !blocked(job);
  const answers = () => apiJson("/health", { silent: true }).then(() => true, () => false);
  //: Each in turn, once. One the server cannot take now (its private space shut, a fault on that row) waits and the rest
  //: go, with what names a create still waiting; no answer at all, or the password asked for, stops the lot.
  //: True when this one change has to wait while the others go on: its space is shut, or the server fails on it. Failed
  //: on `FAULTS_MOST` times by the server itself, it is stopped and the person asked; a dropped connection is not counted.
  async function waits(job, err) {
    if (err.status === 423 || err.status === 429) return true;
    if (!(err.status >= 500 || (!err.status && (await answers())))) return false;
    if (err.status && ![503, 507].includes(err.status)) job.faults = (job.faults || 0) + 1;
    if (job.faults >= FAULTS_MOST) job.stopped = err.message;
    return true;
  }
  //: One that waits stays; one that failed too often is asked about, or given up when all it had left was to go.
  function stopped(job, asks) {
    if (job.stopped && job.gone) done(job, true);
    else if (job.stopped) asks.push(job);
    keepCopy();
  }
  //: Refused is an answer: a create made nothing, and nothing is left of a delete.
  function settledBy(job, err) {
    if (job.create && err.status) job.tried = undefined;
    return job.gone || refused(job, err);
  }
  async function sendAll() {
    const tried = new Set(), asks = [];
    for (;;) {
      const job = jobs.find((one) => !tried.has(one) && ready(one));
      if (!job || window.heldFilesKeep?.locked?.()) break;
      tried.add(job);
      if (await takenElsewhere(job)) continue;
      try {
        if (!job.gone && names(job).length) throw Object.assign(new Error("what it joins is gone"), { status: 404 }); // discarded, or lost with its window
        job.out = true;
        if (!(await sendOne(job))) {
          tried.delete(job);
          continue;
        }
        if (!job.gone && !job.follows) sent.landed++;
        done(job);
      } catch (err) {
        if (await waits(job, err)) {
          stopped(job, asks);
          continue;
        }
        if (api.later(err)) break;
        if (settledBy(job, err)) done(job);
        else {
          asks.push(job);
          keepCopy();
        }
      } finally {
        job.out = false;
      }
    }
    if (jobs.some((job) => job.shut)) leaveShut();
    await keepCopy();
    if (!jobs.some((job) => !job.refused && !job.stopped)) {
      if (sent.landed) toast(`Saved ${plural(sent.landed, "board change")} made while Tessellate was out of reach.`, "info");
      hush();
      sent.landed = 0;
      wbScheduleRender();
    } else if (jobs.some(ready)) again(); // the next sign of the app sends the rest, and so does time
    if (asks.length) askAbout(asks);
  }
  function again() {
    clearTimeout(sent.again); // each pass that left something asks
    sent.again = setTimeout(() => flush("timed"), sent.wait || AGAIN_MS);
    sent.wait = Math.min((sent.wait || AGAIN_MS) * 2, AGAIN_MOST_MS);
  }
  //: Asked for during a pass that may have failed already (the network came back in the middle of it): one more follows.
  async function passes(left) {
    sent.more = false;
    await sendAll();
    if (sent.more && left > 1) await passes(left - 1);
  }
  function flush(why) {
    clearTimeout(sent.again);
    sent.again = 0;
    if (why !== "timed") sent.wait = 0;
    if (!jobs.length) return Promise.resolve();
    if (sent.pending) sent.more = true;
    else sent.pending = passes(PASSES_MOST).finally(() => { sent.pending = null; sent.more = false; });
    return sent.pending;
  }
  window.addEventListener("online", flush);

  //: **What rests on this device is sealed, always**: written as each change is held, under the lock of its own space (a
  //: private space's own key for a private board), never readable. What cannot be sealed or stored stays in this page's
  //: memory alone, and is said (`alone`; `settled` keeps Lock from loading the page afresh over it).
  let unopened = []; // rows whose key is not here yet: they stay as they are
  const spent = new Map(); // rows to take out, by id: true when the person threw them away
  const asked = new Set(); // windows whose rows this one takes when they are gone
  let alone = 0;
  let unsaid = false;
  let writing = 0;
  let turn = Promise.resolve();
  const inTurn = (work) => (turn = turn.then(work, work).catch((error) => console.warn(error.message)));
  function keepCopy() {
    writing++;
    return inTurn(writeCopy).finally(() => writing--);
  }
  //: The one key a space's words may rest under. A space the list cannot name is taken for private while any may
  //: be: no key for it is no copy, said on screen, never another space's key.
  function lockFor(space) {
    const one = spacesCache.find((row) => row.id === space);
    if (one) return one.is_private ? "space" : "vault";
    return space === "default" || (spacesCache.length && !spacesCache.some((row) => row.is_private)) ? "vault" : "space";
  }
  //: One change as it is kept: what this page hangs on an item (`_creating`) is its own.
  function wordsFor({ create: isNew, topic, kind, key, item, boardId, space, at, order, refused: no, tried, follows, gone }) {
    const bare = gone ? { id: item.id } : Object.fromEntries(Object.entries(item).filter(([name]) => name[0] !== "_"));
    if (gone) tried = "1"; // that it went out, not what it said
    const pictures = Object.fromEntries(urlsOf({ item, gone }).map((url) => [url, files.get(url).id]));
    return JSON.stringify({ create: isNew, topic, kind, key, item: bare, boardId, space, at, order, refused: no, tried, follows, gone, pictures });
  }
  //: Sealed as its space asks now: not so once that was made private, or sign-in turned on, after it was written.
  const sealedRight = ({ row, space }) => (row.sealed.scope ? row.sealed.scope === lockFor(space) : !window.heldFilesKeep?.rows.needed());
  const pictureRight = (kept) => Boolean(kept.row) && sealedRight(kept);
  const resting = (job) => Boolean(job.row) && sealedRight(job) && job.words === wordsFor(job) && urlsOf(job).every((url) => pictureRight(files.get(url)));
  async function writeCopy() {
    //: Taken before the first wait: a lock takes the keys out of memory right after it asks (`typed-words-keep`).
    const now = {};
    for (const lock of ["space", "vault"]) now[lock] = window.heldFilesKeep?.sealer?.(lock);
    if ((live().length || spent.size || files.size) && (await ensureModule("heldFiles"))) await writeRows(now);
    const only = live().filter((job) => !resting(job)).length;
    if (only === alone && !unsaid) return;
    alone = only;
    unsaid = false;
    say();
  }
  async function writeRows(now) {
    const { rows } = heldFilesKeep;
    let puts = []; // [the row, what is so once it is stored, whether it is still wanted]
    for (const kept of files.values()) {
      const packed = pictureRight(kept) ? null : await heldFilesKeep.pack({ files: [kept.file] }, lockFor(kept.space)).catch(() => null);
      if (!packed) continue;
      const row = {
        id: `board-file:${kept.id}`, slot: "board-file", key: kept.id, by: rows.by, when: Date.now(), order: 0,
        notebook: rows.notebook(), ...packed.files[0].held,
      };
      puts.push([row, () => {
        kept.row = { sealed: { scope: row.scope } };
        heldFilesKeep.letGo(kept.file); // its own row now, no longer an upload to offer again
      }, () => [...files.values()].includes(kept)]);
    }
    let unsealed = 0;
    for (const job of live()) {
      const words = wordsFor(job);
      const lock = lockFor(job.space);
      if (job.words === words && job.row && sealedRight(job)) continue;
      const sealed = await (now[lock] || ((text) => heldFilesKeep.seal(text, lock)))(words).catch(() => null);
      if (!sealed) {
        unsealed++;
        continue;
      }
      const row = { id: `board:${job.key}`, slot: "board", key: job.key, by: rows.by, when: job.at, order: job.order, notebook: rows.notebook(), sealed };
      puts.push([row, () => Object.assign(job, { row, words }), () => live().includes(job)]);
    }
    puts = puts.filter(([, , wanted]) => wanted()); // one sent or thrown away while the others were sealed is not put back
    //: Together or not at all: a create that landed leaves in the same breath as what named it is written with its new
    //: id. While something could not be sealed the landed row stays: sent again, the server answers with the same item.
    const thrown = [...spent.keys()].filter((id) => spent.get(id)), landedIds = [...spent.keys()].filter((id) => !spent.get(id));
    const out = async (put, gone) => {
      await rows.write(put.map(([row]) => row), gone);
      for (const [, stored] of put) stored();
      for (const id of gone) spent.delete(id);
    };
    if (!puts.length && !spent.size) return;
    try {
      await out(puts, unsealed ? thrown : [...thrown, ...landedIds]);
    } catch {
      //: No room for all of it: what was thrown away makes some, then as many as go in.
      let left = unsealed;
      await out([], thrown).catch(() => {});
      for (const put of puts) await out([put], []).catch(() => left++);
      if (!left) await out([], landedIds).catch(() => {});
    }
  }
  //: Over plain http from another device a browser has no locks: two windows may both have taken a row, and the one
  //: that sent it has removed it.
  async function takenElsewhere(job) {
    if (!job.row || window.heldFilesKeep.rows.locks) return false;
    const there = await heldFilesKeep.rows.read("board").catch(() => null);
    if (!there || there.some((row) => row.id === job.row.id)) return false;
    job.dropped = true;
    done(job, true);
    return true;
  }
  //: A window that is gone leaves its rows to one other.
  async function adopt(name) {
    const { rows } = heldFilesKeep;
    const left = [...(await rows.read("board")), ...(await rows.read("board-file"))].filter((row) => row.by === name);
    if (!left.length) return;
    await rows.write(left.map((row) => ({ ...row, by: rows.by })));
    await readCopy();
  }
  //: A page from before the changes rested on this device kept them on its tab, sealed the same way.
  async function fromTab(rows) {
    try {
      const old = JSON.parse(sessionStorage.getItem("wb-outbox") || "[]");
      if (!old.length) return;
      await rows.write(old.map(({ key, sealed }, order) => ({
        id: `board:${key}`, slot: "board", key, by: rows.by, when: 0, order, notebook: rows.notebook(), sealed,
      })));
      sessionStorage.removeItem("wb-outbox");
    } catch {
      /* no storage here, or no room: it stays on the tab */
    }
  }
  //: The pictures a change names, back from their rows under addresses of this page. One that is not there is said.
  async function picturesBack(job, stored) {
    for (const [url, id] of Object.entries(job.pictures || {})) {
      const row = stored.find((one) => one.key === id);
      let here = [...files].find(([, kept]) => kept.id === id)?.[0];
      const file = here || !row ? null : (await heldFilesKeep.unpack({ files: [{ held: row }] }).catch(() => null))?.files[0];
      if (file) files.set((here = URL.createObjectURL(file)), { file, id, space: job.space, row: { sealed: { scope: row.scope } } });
      if (here) swap(job.item, url, here);
      else job.refused ||= "its picture could not be kept";
    }
    delete job.pictures;
  }
  //: A picture kept for a change that never came to be (the window went in between): offered for the Library, as an
  //: upload that did not finish is.
  async function strays(stored, rows) {
    const free = stored.filter((row) => !spent.has(row.id) && ![...files.values()].some((kept) => kept.id === row.key));
    if (!free.length || unopened.length) return;
    await rows.write(free.map((row) => ({ ...row, id: `uploads:${row.key}`, slot: "uploads" })), free.map((row) => row.id));
    heldFilesKeep.waiting();
    heldFilesKeep.restore();
  }
  let foreignSaid = 0, shutSaid = 0; // how many rows were last said to be another notebook's, or to wait for the private spaces
  //: Another window's rows, once it is gone.
  function askFor(all, rows) {
    for (const name of new Set(all.map((row) => row.by))) {
      if (name === rows.by || asked.has(name)) continue;
      asked.add(name);
      rows.freed(name, () => inTurn(() => adopt(name))).catch(() => {}).finally(() => asked.delete(name));
    }
  }
  //: One row's change; else whether it can never be opened here, or only waits for its key.
  async function openRow(row, rows) {
    const { scope } = row.sealed;
    const here = rows.notebook();
    const elsewhere = !scope && row.notebook && here && row.notebook !== here;
    if (elsewhere || (!scope && !here)) return { never: elsewhere };
    const words = await heldFilesKeep.unseal(row.sealed).catch(() => null);
    return words ? { job: { ...JSON.parse(words), row, words } } : { never: scope && rows.has(scope) };
  }
  //: What this window owns and has not opened yet, as its keys are to be had: at load, after an unlock, on a change of
  //: space, and when the app answers again. Another window's are asked for, and come when it is gone.
  async function readCopy() {
    if (!(await ensureModule("heldFiles"))) return;
    const { rows } = heldFilesKeep;
    await heldFilesKeep.scope().catch(() => {}); // the keys in hand before the app can go away
    await fromTab(rows);
    const [all, pictures] = await Promise.all(["board", "board-file"].map((kind) => rows.read(kind).catch(() => null)));
    if (!all || !pictures) return; // the browser gives its storage to nobody now: asked again at the next sign
    askFor([...all, ...pictures], rows);
    const mine = (list) => list.filter((row) => row.by === rows.by);
    const foreign = [], opened = [];
    unopened = [];
    for (const row of mine(all).sort((a, b) => a.when - b.when || a.order - b.order)) {
      if (spent.has(row.id) || jobs.some((job) => job.key === row.key)) continue;
      const { job, never } = await openRow(row, rows);
      if (job) opened.push(job);
      else (never ? foreign : unopened).push(row);
    }
    for (const job of opened) await picturesBack(job, mine(pictures));
    jobs.push(...opened);
    jobs.sort((a, b) => a.at - b.at || (a.order || 0) - (b.order || 0));
    if (!foreign.length) await strays(mine(pictures), rows);
    sayShut(unopened.filter((row) => row.sealed.scope === "space").length);
    sayForeign(foreign);
    if (!opened.length) return;
    const no = opened.filter((job) => job.refused);
    if (no.length) askAbout(no);
    if (wbState) {
      keep(wbState, window.currentBoardId);
      wbScheduleRender();
    }
    unsaid = true;
    keepCopy();
    flush();
  }
  function sayShut(n) {
    if (n && n !== shutSaid) toast(`${plural(n, "board change")} kept on this device ${n === 1 ? "waits" : "wait"} for your private spaces to be unlocked.`, "info");
    shutSaid = n;
  }
  //: **Never sent**: a key is here and does not open them, or they were kept by a notebook that had this address before.
  function sayForeign(foreign) {
    const n = foreign.length;
    if (n && n !== foreignSaid) {
      const from = "from another notebook, or from before the password was reset";
      const text = `${plural(n, "board change")} kept on this device ${n === 1 ? "is" : "are"} ${from}, and can't be sent here.`;
      const bin = () => {
        for (const row of foreign) spent.set(row.id, true);
        keepCopy();
      };
      toast(text, "info", { exempt: true, action: [n === 1 ? "Discard it" : "Discard them", bin] });
    }
    foreignSaid = n;
  }
  const carriedBack = () => inTurn(readCopy);
  //: A lock takes the offers to copy its words with it.
  const offersEnd = (...locks) => locks.forEach((lock) => toast.over?.(`board-words-${lock}`));
  document.addEventListener("lockscreen", () => window.heldFilesKeep?.locked?.() && offersEnd("space", "vault"));
  document.addEventListener("space-private", () => {
    unsaid ||= live().some((job) => job.row && !sealedRight(job));
    keepCopy(); // what waits for one made private, here or in another window, goes under its lock now
  });
  document.addEventListener("private-spaces-open", () => {
    for (const job of jobs) job.shut = false;
    inTurn(async () => {}).then(flush);
  });
  //: Shut again: a private space's changes leave this page's memory too, for the sealed rows that hold them. One that is
  //: on its way then leaves when its answer is in (`sendAll`).
  function leaveShut() {
    for (const job of live()) if (job.shut && !job.out && resting(job)) jobs.splice(jobs.indexOf(job), 1);
  }
  document.addEventListener("private-spaces-closed", () => {
    offersEnd("space");
    for (const job of live()) job.shut = lockFor(job.space) === "space";
    leaveShut();
    unsaid = true;
    keepCopy();
    carriedBack();
  });
  for (const name of ["typed-words-keep", "pagehide"]) (name === "pagehide" ? window : document).addEventListener(name, keepCopy);
  for (const name of ["tab-words-changed", "private-spaces-open", "spacechange", "server-back"]) document.addEventListener(name, carriedBack);
  //: Signed in again: a restarted app asks for the password before it takes what waited here.
  document.addEventListener("lockscreen", () => document.getElementById("lock-overlay")?.classList.contains("hidden") && (carriedBack(), flush()));
  //: Whether every change held is in the copy too: a lock loads the page afresh only then.
  const settled = () => keepCopy().then(() => !alone);
  //: Everything was deleted, and what waited here with it (held-files.js `erase` empties the rows).
  function empty() {
    for (const job of jobs.splice(0)) spent.set(`board:${job.key}`, true);
    [...files.keys()].forEach(letFile);
    unopened = [];
    unsaid = true;
    hush();
    return keepCopy();
  }
  const createSketch = (body) => create("sketch", body);
  const outbox = { create, createSketch, keepFile, keepTopic, newKey, upload, check, hold, pending, waiting, drop, forget, keep, flush, settled, empty,
    get size() { return live().length; },
    //: Something is in this window's memory alone: closing it loses that, and the browser is to ask first.
    get unsafe() { return live().length > 0 && (alone > 0 || writing > 0); } };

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
