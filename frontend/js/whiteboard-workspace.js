(() => {
  // whiteboard-workspace.js: Edit inside a group (L-whiteboard-7) and board workspace presets (L-whiteboard-8,
  // WHITEBOARD_PLAN). Both change what the board shows rather than what it holds, so neither writes to the
  // board: the group is a mode kept in memory, the workspaces are named lists of open panels kept on this device.

  // --- Edit inside a group ---------------------------------------------------------------------------------
  //: The chain of group ids that is open ([] for none). Items whose chain does not start with it are dimmed
  //: (`.wb-dimmed`, out of reach of the pointer) and `isolate.outside` (called from whiteboard.js) keeps them out of Select
  //: all, a sweep and the Tab walk. Nothing is saved: a reload, or another board, leaves the group.
  let prefix = [];
  let painted = false;

  const inside = (item) => {
    const chain = wbGroupChain(item);
    return prefix.every((seg, i) => chain[i] === seg);
  };
  //: A connector joining two members of the open group belongs to the edit too (L-whiteboard-19): it has no group of its
  //: own, so it is judged by its two ends, both of which must be attached and inside. One with a free end stands back.
  const joinsMembers = (sketch) => {
    if (!wbIsLinkSketch(sketch)) return false;
    const data = wbSketchData(sketch) || {};
    return ["source", "target"].every((end) => {
      const id = data[`${end}Id`];
      const ends = id == null ? null : wbFindItem(data[`${end}Kind`] || "node", id);
      return Boolean(ends) && inside(ends);
    });
  };
  const outside = (kind, item) => prefix.length > 0 && !inside(item) && !(kind === "sketch" && joinsMembers(item));

  function paintIsolation() {
    //: A group whose members are gone (ungrouped, deleted, another board) is left rather than kept open on nothing.
    if (prefix.length && !wbItemsWithGroupPrefix(prefix).length) prefix = [];
    if (!prefix.length && !painted) return;
    document.getElementById("library-view-whiteboard")?.classList.toggle("wb-isolating", prefix.length > 0);
    for (const [kind, list] of Object.entries(WB_LIST_BY_KIND)) {
      for (const item of wbState[list] || []) {
        document.querySelector(WB_SELECTOR_BY_KIND[kind](item.id))?.classList.toggle("wb-dimmed", outside(kind, item));
      }
    }
    painted = prefix.length > 0;
  }

  function enterGroup(chain) {
    if (!chain?.length || (chain.length === prefix.length && chain.every((s, i) => s === prefix[i]))) return false;
    prefix = [...chain];
    paintIsolation();
    wbAnnounce("Editing inside the group. Escape leaves it.");
    return true;
  }

  function leaveGroup() {
    if (!prefix.length) return false;
    prefix = [];
    paintIsolation();
    wbAnnounce("Left the group.");
    return true;
  }

  //: The group the selection sits in: the ids every selected item shares, deeper than the one already open.
  function selectionChain() {
    const items = wbFmtEntries().map((e) => e.item);
    return items.length ? wbCommonGroupPrefix(items) : [];
  }

  //: The command: opens the innermost group the whole selection shares.
  function enterSelection() {
    const chain = selectionChain();
    if (chain.length <= prefix.length) {
      toast("Select a grouped item first.", "info");
      return false;
    }
    return enterGroup(chain);
  }

  function onGroupKey(e) {
    if (e.key !== "Escape" || !prefix.length || e.defaultPrevented) return;
    const active = document.activeElement;
    const tag = (active?.tagName || "").toLowerCase();
    //: Escape in a field or a menu is that field's or menu's.
    if (active && (tag === "input" || tag === "textarea" || tag === "select" || active.isContentEditable)) return;
    if (e.target?.closest?.("[role=menu], [role=dialog], dialog")) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    leaveGroup();
  }
  window.addEventListener("keydown", onGroupKey, true);

  // --- Workspaces ------------------------------------------------------------------------------------------
  const KEY = "wb-workspaces";
  const MAX = 8;
  let current = "";

  const open = (id) => {
    const el = document.getElementById(id);
    return Boolean(el) && !el.classList.contains("hidden");
  };

  //: Which panels are open now: the context bar, the overview, the search bar, the Format panel, and the sidebar
  //: with the tab it shows (Library, Layers, Pages, Notes or Outline), "" when it is closed.
  function panelSnapshot() {
    return {
      props: !document.getElementById("library-view-whiteboard")?.classList.contains("wb-hide-context"),
      overview: open("wb-navigator"),
      search: open("wb-search-bar"),
      format: open("wb-format"),
      side: open("wb-sidebar-panel") ? wbSideState().tab || "library" : "",
    };
  }

  //: Puts the panels as a snapshot has them, pressing only the ones that differ.
  function applyPanels(snap) {
    const box = document.getElementById("wb-panel-props");
    if (box && snap.props !== undefined && box.checked !== Boolean(snap.props)) {
      box.checked = Boolean(snap.props);
      box.dispatchEvent(new Event("change"));
    }
    if (Boolean(snap.overview) !== open("wb-navigator")) wbToggleNavigator();
    if (Boolean(snap.search) !== open("wb-search-bar")) (open("wb-search-bar") ? wbCloseBoardSearch() : wbOpenBoardSearch());
    if (Boolean(snap.format) !== open("wb-format")) wbFormatToggle();
    if (snap.side) wbOpenSidebar(snap.side, { focus: false });
    else if (open("wb-sidebar-panel")) wbCloseSidebar();
  }

  const saved = () => prefs.json(KEY, []).filter((w) => w && typeof w.name === "string" && w.panels);
  const store = (list) => prefs.set(KEY, JSON.stringify(list));

  function useWorkspace(name) {
    const found = saved().find((w) => w.name === name);
    if (!found) return false;
    applyPanels(found.panels);
    current = name;
    wbAnnounce(`Panel layout ${name}.`);
    mountWorkspaces();
    return true;
  }

  async function saveWorkspace(name) {
    const clean = String(name ?? (await promptDialog("Name this layout", current || "", { confirmLabel: "Save" })) ?? "").trim().slice(0, 40);
    if (!clean) return false;
    const list = saved().filter((w) => w.name !== clean);
    if (list.length >= MAX) {
      toast(`Keep at most ${MAX} layouts; delete one first.`, "info");
      return false;
    }
    list.push({ name: clean, panels: panelSnapshot() });
    store(list);
    current = clean;
    wbAnnounce(`Panel layout ${clean} saved.`);
    mountWorkspaces();
    return true;
  }

  function removeWorkspace(name) {
    store(saved().filter((w) => w.name !== name));
    if (current === name) current = "";
    mountWorkspaces();
  }

  //: The menu's rows: one to switch to each workspace, one to save the panels now, one to delete each.
  function workspaceRows() {
    const list = saved();
    return [
      ...list.map((w) => ({ label: `ph:layout ${w.name}`, title: "Open this layout's panels", description: "Open the panels this layout was saved with", radio: true, current: w.name === current, run: () => useWorkspace(w.name) })),
      { label: "ph:floppy-disk Save the open panels as a layout…", group: "manage", run: () => saveWorkspace() },
      ...list.map((w) => ({ label: `ph:trash Delete ${w.name}`, group: "manage", danger: true, run: () => removeWorkspace(w.name) })),
    ];
  }

  //: The View menu's Panel layouts row is one button the row's width that opens beside it (the menus' own group recipe;
  //: L-whiteboard-2506: it was words with a small ⋯ at the far end), built again when the list changes.
  function mountWorkspaces() {
    const slot = document.getElementById("wb-workspaces");
    if (!slot || typeof buildMenuGroupButton !== "function") return;
    const group = buildMenuGroupButton("ph:layout Panel layouts", workspaceRows(), "Save or switch panel layouts");
    group.querySelector(".submenu").classList.add("wb-board-menu");
    //: A row pressed closes the View menu too (whiteboard-menus.js), not only its own list.
    for (const row of group.querySelectorAll(".submenu .menu-item")) row.dataset.wbCloses = "";
    slot.replaceChildren(group);
  }

  onSurface("board", mountWorkspaces);

  wbFmtState.isolate = { outside, depth: () => prefix.length, enter: enterGroup, leave: leaveGroup, paint: paintIsolation, enterSelection, active: () => prefix.length > 0, onKey: onGroupKey };
  wbFmtState.workspaces = { snapshot: panelSnapshot, apply: applyPanels, save: saveWorkspace, use: useWorkspace, remove: removeWorkspace, rows: workspaceRows, saved };
  //: Folded in from whiteboard-layers-more.js (the boards pack is one request per file); its own closure.
  (() => {
    // whiteboard-layers-more.js: the last of draw.io's layer rows (WHITEBOARD_PLAN section 10, "Layer order" and
    // "Named layers: duplicate"). A layer's menu gains Bring the layer to the front, Send the layer to the back and
    // Duplicate the layer. Show, hide, lock, current layer, move the selection here and select what is on it were
    // built before (whiteboard-library.js, `wbNamedLayerMenu`); this adds three rows to the same menu and nothing else.

    //: The layer's items, bottom first, as `{ kind, item }`, by the board's one stacking order.
    function inStackOrder(layerId) {
      return wbNamedLayerItems(layerId)
        .map(([kind, item]) => ({ kind, item }))
        .sort(wbStackCompare);
    }

    //: The whole layer to the front or back of the stack, its own order kept: to the front the lowest goes first
    //: (each lands on top of the last), to the back the highest goes first. One Undo step, one save.
    async function sendLayer(layer, toFront) {
      const items = inStackOrder(layer.id);
      if (!items.length) {
        toast(`${layer.name} has nothing on it.`, "info");
        return 0;
      }
      const entries = [];
      const rows = [];
      for (const { kind, item } of toFront ? items : items.reverse()) {
        const entry = wbSetZOrder(kind, item, toFront, rows);
        if (entry) entries.push(entry);
      }
      await wbCommitMoves(rows, entries);
      const said = `${layer.name} ${toFront ? "brought to the front" : "sent to the back"}.`;
      wbAnnounce(said);
      toast(said);
      return items.length;
    }

    //: A copy of the layer and what is on it, drawn a grid step across and down and put on a layer of its own named
    //: "<name> copy": the items are copied by the board's own Duplicate, which selects the copies.
    async function duplicateLayer(layer) {
      const items = wbNamedLayerItems(layer.id);
      if (!items.length) {
        toast(`${layer.name} has nothing on it to copy.`, "info");
        return 0;
      }
      //: The copy, the layer and the move are three Undo entries as the board makes them; they are bundled into the
      //: one step the person took (a batch replays them back to front).
      const mark = wbStacks.undo.length;
      clearWbSelection();
      for (const [kind, item] of items) wbMultiSelection.add(wbMultiKey(kind, item.id));
      await wbDuplicateSelection();
      let moved = 0;
      if (wbMultiSelection.size || wbSelectedItem) {
        const copy = { id: `l${Date.now().toString(36)}`, name: `${layer.name} copy`.slice(0, 60), hidden: false, locked: false };
        if (await wbSaveNamedLayers([...(wbState.layers || []), copy], { said: `Layer ${copy.name} added.` })) moved = await wbMoveSelectionToLayer(copy.id);
      }
      const steps = wbStacks.undo.splice(mark);
      if (steps.length) wbPushUndo(steps.length === 1 ? steps[0] : { action: "batch", entries: steps });
      return moved;
    }

    //: The menu rows, spread into `wbNamedLayerMenu`'s list after Select what is on it.
    function rows(layer) {
      return [
        { label: "ph:arrow-line-up Bring the layer to the front", title: "Its items over everything else", run: () => sendLayer(layer, true) },
        { label: "ph:arrow-line-down Send the layer to the back", title: "Its items under everything else", run: () => sendLayer(layer, false) },
        { label: "ph:copy Duplicate the layer", title: "A copy of what is on it, on a new layer", run: () => duplicateLayer(layer) },
      ];
    }

    wbFmtState.layersMore = { rows, sendLayer, duplicateLayer, inStackOrder };
  })();
})();
