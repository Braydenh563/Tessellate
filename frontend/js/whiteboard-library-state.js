// whiteboard-library-state.js: what a board reads of its sidebar, layers and shape picker before they are fetched
// (L-whiteboard-2500). The three files are the `boardSide` bundle (lazy-entries.js), whose stand-ins open the doors;
// what is read at once, or bound before a first use, is here, and they take it from `window.WbLibraryKit`.

(() => {
  window.WbLibraryKit = window.WbLibraryKit || { state: {} };
  const kit = window.WbLibraryKit;
  const wbLibSets = new Map();
  const WB_ICON_PAGE = 120;
  //: Which sidebar tab is showing, and whether the panel is open, per device.
  const WB_SIDE_KEY = "wb-sidebar";
  //: The library and sidebar's state, one name in the shared scope.
  //: `libDragging` is the entry a tile drag carries, for the canvas's drop, and
  //: `libGrab` where in its picture the tile was held (INBOX 664);
  //: `libPress` where a tile was pressed, before the drag began;
  //: `libLastClick` is where the last click placed, for the next one to step
  //: off it.
  const wbLibState = { libQuery: "", lib: null, libIcons: null, libIconShown: WB_ICON_PAGE, libLastClick: null, libDragging: null, libGrab: null, libPress: null, layersDrag: null, pagesDrag: null, sideRefreshTimer: 0,
    //: **Shape libraries the person turned off, per device** ("Shape libraries" dialog, library-more.js): an off set is not
    //: fetched, listed or searched. The two template sets feed the new-board galleries, so they have no switch.
    isOff: (key) => !["templates", "maps"].includes(key) && prefs.json("wb-lib-sets-off", []).includes(key) };
  function wbSideState() {
    const saved = prefs.json(WB_SIDE_KEY, {});
    return { open: saved.open === true, tab: saved.tab || "library" };
  }
  function wbSaveSideState(state) {
    try {
      prefs.set(WB_SIDE_KEY, JSON.stringify(state));
    } catch {
      // Private mode: the panel opens closed next time.
    }
  }
  function wbCloseSidebar() {
    document.getElementById("wb-sidebar-panel")?.classList.add("hidden");
    document.getElementById("wb-sidebar")?.classList.remove("is-open");
    wbCloseSidebar.button(false);
    for (const button of document.querySelectorAll("#wb-sidebar [data-side-tab]")) {
      button.setAttribute("aria-selected", "false");
    }
    const state = wbSideState();
    wbSaveSideState({ ...state, open: false });
  }
  //: The top bar's Sidebar button says whether it is open, in its look and to a screen reader (as Format's does).
  wbCloseSidebar.button = (on) => {
    const button = document.getElementById("wb-add-note");
    button?.classList.toggle("is-on", on);
    button?.setAttribute("aria-pressed", String(on));
  };
  //: Closed by hand: the focus goes to the rail button that opened it, or to the canvas on a phone, which has no rail.
  wbCloseSidebar.back = () => {
    const tab = document.querySelector('#wb-sidebar [data-side-tab][aria-selected="true"]');
    wbCloseSidebar();
    (tab?.checkVisibility() ? tab : wbInstances.container())?.focus({ preventScroll: true });
  };
  //: Nothing took the focus of an open (Notes, or an empty list, on a phone with no rail): the panel has it, so its keys work.
  wbCloseSidebar.hold = (focus, tab) => {
    const side = document.getElementById("wb-sidebar");
    if (focus && tab !== "library" && !side.contains(document.activeElement)) document.getElementById("wb-sidebar-close").focus({ preventScroll: true });
  };
  //: An Escape no field, menu or search has used closes the open sidebar, as the Format panel's does, from its rail as from its panel.
  wbCloseSidebar.onKey = (e) => {
    if (e.key !== "Escape" || e.defaultPrevented || !e.currentTarget.classList.contains("is-open")) return;
    e.preventDefault();
    e.stopPropagation();
    wbCloseSidebar.back();
  };
  //: Which tabs a board of this kind shows: a map's library is its branches
  //: and templates, and only a map has an outline.
  //: **A map's rail is the map's** (INBOX 596, the owner: half of it "is empty
  //: when on the mind map as it isnt applicable like with layers"): This map
  //: and Outline in place of Notes, Layers and Pages.
  const WB_SIDE_TABS_BY_KIND = { map: ["library", "map", "outline"], board: ["library", "notes", "layers", "pages"] };
  function wbSyncSidebarKind() {
    const map = wbIsMap();
    const shown = WB_SIDE_TABS_BY_KIND[map ? "map" : "board"];
    for (const tab of document.querySelectorAll("#wb-sidebar [data-side-tab]")) tab.hidden = !shown.includes(tab.dataset.sideTab);
    const state = wbSideState();
    const open = !document.getElementById("wb-sidebar-panel")?.classList.contains("hidden");
    if (!shown.includes(state.tab)) {
      wbSaveSideState({ ...state, tab: "library" });
      //: The panel itself too: it went on showing the last map's outline beside the board.
      if (open) return window.wbOpenSidebar?.("library", { focus: false });
    }
    if (open) {
      const tab = wbSideState().tab;
      if (tab === "library") window.wbRenderLibrary?.();
      else if (tab === "layers") kit.wbRenderLayers?.();
      else if (tab === "pages") kit.wbRenderPages?.();
      else if (tab === "outline") wbOutlineSync(true);
      else if (tab === "map") kit.wbRenderSideMap?.();
    }
  }
  function wbLibInk() {
    const value = document.getElementById("wb-rail-ink")?.value || window.currentStrokeColor || "#3355ff";
    return /^#[0-9a-f]{6}$/i.test(value) ? value : "#3355ff";
  }
  function wbLibRefBody(ref) {
    return ref.startsWith("item:") ? { item_id: Number(ref.slice(5)) } : { builtin: ref.slice(8) };
  }

  //: **The current layer** (draw.io's; canvasdepth2): new things land on it,
  //: set by the server on every create (`_on_current_layer`). An item brought
  //: back by Undo says `layer: ""` when it had none, so it comes back where it
  //: was rather than onto whichever layer is current now.
  function wbKeepOwnLayer(kind, payload) {
    if (kind === "object" && payload?.data && !payload.data.layer) return { ...payload, data: { ...payload.data, layer: "" } };
    if (kind === "sketch" && typeof payload?.data === "string") {
      try {
        const data = JSON.parse(payload.data);
        if (data && typeof data === "object" && !data.layer) return { ...payload, data: JSON.stringify({ ...data, layer: "" }) };
      } catch {
        return payload;
      }
    }
    return payload;
  }

  function wbNamedLayerOf(kind, item) {
    if (kind === "sketch") return wbSketchData(item)?.layer || null;
    return kind === "object" ? item.data?.layer || null : null;
  }

  function wbNamedLayerItems(id) {
    const out = [];
    for (const kind of ["object", "sketch"]) {
      for (const item of wbState[WB_LIST_BY_KIND[kind]] || []) if (wbNamedLayerOf(kind, item) === id) out.push([kind, item]);
    }
    return out;
  }

  //: Whether the last press on a copy arrow became a drag (then its click copies nothing).
  const grip = { dragged: false };
  //: A press on a copy arrow: if the pointer then travels away and lets go in empty space, the picker opens there. A
  //: plain click is left to the arrow (it copies one step along, as before).
  function wbLibGripPress(event, dir) {
    grip.dragged = false;
    const start = { x: event.clientX, y: event.clientY };
    const move = (e) => {
      if (Math.hypot(e.clientX - start.x, e.clientY - start.y) > 16) grip.dragged = true;
    };
    const stop = () => {
      window.removeEventListener("pointermove", move, true);
      window.removeEventListener("pointerup", up, true);
      window.removeEventListener("pointercancel", stop, true);
    };
    const up = (e) => {
      stop();
      if (!grip.dragged) return;
      const source = wbCloneSource();
      const at = wbClientToBoard(e.clientX, e.clientY);
      const box = source?.bbox;
      const inside = box && at[0] >= box.minX && at[0] <= box.maxX && at[1] >= box.minY && at[1] <= box.maxY;
      if (!source || inside) return;
      ensureModule("boardSide").then(() => wbFmtState.libraryMore?.open({ mode: "connect", at, client: { x: e.clientX, y: e.clientY }, dir, from: { kind: source.kind, id: source.id } }));
    };
    window.addEventListener("pointermove", move, true);
    window.addEventListener("pointerup", up, true);
    window.addEventListener("pointercancel", stop, true);
  }

  //: A board holding a copy from the library brings the picker's file: a linked one is brought up to date, and the
  //: menu rows for copies need it to know what is selected.
  function wbLibCopiesWarm() {
    const has = (item) => String(typeof item.data === "string" ? item.data : JSON.stringify(item.data)).includes("library_ref");
    if (!wbFmtState.libraryMore && ![...(wbState?.sketches || []), ...(wbState?.objects || [])].some(has)) return;
    ensureModule("boardSide").then(() => wbFmtState.libraryMore?.copies.refresh());
  }

  //: library.js replaces this once it is in: with no sidebar there is no open tab to redraw.
  function wbSideRefreshSoon() {}

  //: **On a map, the topic a branch or an icon will join is lit while it is
  //: over it**, the same cue a dragged topic gives (`wbMapShowDropTarget`):
  //: the drop goes under that topic rather than where the pointer is, and
  //: nothing said so until it had happened.
  const showJoin = (e, carries) => {
    if (typeof wbMapShowDropTarget !== "function" || !wbIsMap()) return;
    const joins = carries === "icon" || wbLibState.libDragging?.kind === "branch";
    const id = joins ? Number(e.target.closest?.(".wb-object[data-id]")?.dataset.id) || null : null;
    const topic = id != null ? wbFindItem("object", id) : null;
    wbMapShowDropTarget(topic && WB_MAP_KINDS.has(topic.kind) ? id : null);
  };

  onSurface("board", () => {
    const side = document.getElementById("wb-sidebar");
    if (!side) return;
    for (const button of side.querySelectorAll("[data-side-tab]")) {
      button.addEventListener("click", () => wbOpenSidebar(button.dataset.sideTab, { toggle: true }));
    }
    //: The rail is one tab stop; Up and Down walk it (a vertical tablist).
    side.querySelector(".wb-sidebar-rail")?.addEventListener("keydown", (e) => {
      if (!["ArrowUp", "ArrowDown", "Home", "End"].includes(e.key)) return;
      const tabs = [...side.querySelectorAll("[data-side-tab]")].filter((t) => !t.hidden);
      const at = tabs.indexOf(document.activeElement);
      const next = e.key === "Home" ? 0 : e.key === "End" ? tabs.length - 1 : (at + (e.key === "ArrowDown" ? 1 : -1) + tabs.length) % tabs.length;
      e.preventDefault();
      for (const t of tabs) t.tabIndex = -1;
      tabs[next].tabIndex = 0;
      tabs[next].focus();
    });
    document.getElementById("wb-sidebar-close")?.addEventListener("click", () => wbCloseSidebar.back());
    document.getElementById("wb-sidebar")?.addEventListener("keydown", wbCloseSidebar.onKey);
    const canvas = document.getElementById("whiteboard-container"); // page wiring, at load (L-whiteboard-53)
    //: **An icon or an emoji dragged from the picker** (MINDMAP_PLAN.md
    //: decision 44): onto a map topic it is that topic's icon, anywhere else a
    //: sticker under the pointer. Capture, as the library's own drop above is,
    //: so the note drop's handler never sees it.
    canvas?.addEventListener("dragover", (e) => {
      if (e.dataTransfer?.types?.includes("application/x-memorymap-icon")) {
        e.preventDefault();
        e.dataTransfer.dropEffect = "copy";
        showJoin(e, "icon");
      }
    }, true);
    canvas?.addEventListener("drop", (e) => {
      if (!e.dataTransfer?.types?.includes("application/x-memorymap-icon")) return;
      e.preventDefault();
      e.stopPropagation();
      let choice = null;
      try {
        choice = JSON.parse(e.dataTransfer.getData("application/x-memorymap-icon"));
      } catch {
        choice = window.iconPickerDragging;
      }
      window.iconPickerDragging = null;
      wbMapClearDropTarget();
      if (!choice || (choice.kind !== "emoji" && choice.kind !== "icon") || typeof choice.value !== "string") return;
      const onto = Number(e.target.closest?.(".wb-object[data-id]")?.dataset.id) || null;
      const topic = onto != null ? wbFindItem("object", onto) : null;
      if (topic && WB_MAP_KINDS.has(topic.kind)) {
        wbMapSetTopicIcon(topic, choice.value);
        return;
      }
      wbPlaceSticker(choice, wbClientToBoard(e.clientX, e.clientY));
    }, true);
    //: The top bar's Sidebar button opens the sidebar where it was left.
    const state = wbSideState();
    if (state.open && !window.matchMedia("(max-width: 600px)").matches) wbOpenSidebar(state.tab, { focus: false });
  });

  Object.assign(kit, { wbLibState, wbShowJoin: showJoin, WB_ICON_PAGE });
  Object.assign(window, { wbSaveSideState, wbLibSets, wbLibState, wbSideState, wbCloseSidebar, wbSyncSidebarKind, wbSideRefreshSoon, wbLibInk, wbLibRefBody, wbKeepOwnLayer, wbNamedLayerOf, wbNamedLayerItems, wbLibCopiesWarm, wbLibDragged: () => grip.dragged, wbLibGripPress });

  //: The bundle's doors, here and not in lazy-entries.js: only an open board calls them, so they stay out of the boot
  //: scripts' size. All are async, and no caller reads a value at once.
  installStandIns({
    boardSide: ["wbOpenSidebar", "wbLoadLibrary", "wbLoadIcons", "wbOpenStickerPicker", "wbPlaceSticker", "wbLibPlace", "wbLibCreate", "wbSaveSelectionToLibrary", "wbSaveShapeToLibrary", "wbSaveStyleToLibrary", "wbSavePaletteToLibrary", "wbSavePresetToLibrary", "wbSaveBranchToLibrary", "wbSaveBoardAsTemplate", "wbLibImportFile", "wbPageGo", "wbSaveNamedLayers", "wbMoveSelectionToLayer"],
  });
})();
