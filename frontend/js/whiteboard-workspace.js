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
    wbAnnounce(`Workspace ${name}.`);
    mountWorkspaces();
    return true;
  }

  async function saveWorkspace(name) {
    const clean = String(name ?? (await promptDialog("Name this workspace", current || "", { confirmLabel: "Save" })) ?? "").trim().slice(0, 40);
    if (!clean) return false;
    const list = saved().filter((w) => w.name !== clean);
    if (list.length >= MAX) {
      toast(`Keep at most ${MAX} workspaces; delete one first.`, "info");
      return false;
    }
    list.push({ name: clean, panels: panelSnapshot() });
    store(list);
    current = clean;
    wbAnnounce(`Workspace ${clean} saved.`);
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
      ...list.map((w) => ({ label: `ph:layout ${w.name}`, title: "Open the panels this workspace was saved with", current: w.name === current, run: () => useWorkspace(w.name) })),
      { label: "ph:floppy-disk Save the open panels as a workspace…", group: "manage", run: () => saveWorkspace() },
      ...list.map((w) => ({ label: `ph:trash Delete ${w.name}`, group: "manage", danger: true, run: () => removeWorkspace(w.name) })),
    ];
  }

  //: The View menu's Workspaces row holds a ⋯ menu (the shared kebab recipe), built again when the list changes.
  function mountWorkspaces() {
    const slot = document.getElementById("wb-workspaces");
    if (!slot || typeof kebabMenu !== "function") return;
    slot.querySelector(".menu-wrap")?.remove();
    slot.append(kebabMenu(workspaceRows(), "Workspaces"));
  }

  onSurface("board", mountWorkspaces);

  wbFmtState.isolate = { outside, depth: () => prefix.length, enter: enterGroup, leave: leaveGroup, paint: paintIsolation, enterSelection, active: () => prefix.length > 0, onKey: onGroupKey };
  wbFmtState.workspaces = { snapshot: panelSnapshot, apply: applyPanels, save: saveWorkspace, use: useWorkspace, remove: removeWorkspace, rows: workspaceRows, saved };
})();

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
      { label: "ph:arrow-line-up Bring the layer to the front", title: "All of its items over everything else, in their own order", run: () => sendLayer(layer, true) },
      { label: "ph:arrow-line-down Send the layer to the back", title: "All of its items under everything else, in their own order", run: () => sendLayer(layer, false) },
      { label: "ph:copy Duplicate the layer", title: "A copy of what is on it, on a new layer", run: () => duplicateLayer(layer) },
    ];
  }

  wbFmtState.layersMore = { rows, sendLayer, duplicateLayer, inStackOrder };
})();

(() => {
  // whiteboard-toolbar.js: the tool rail is a few tab stops, not forty (L269, DESIGN.md "A toolbar of many tools").
  // Each labelled section of `#wb-tool-group` (Select and move, Draw, Shapes, Add, Connect, Edit, Ink) is one stop: Tab
  // lands on the section's current tool (the one last focused, else the one in hand, else the first), the arrows walk the
  // tools of that section, Home and End jump to its first and last, and Tab leaves for the next section. Only buttons
  // rove; a colour field, slider or select in a section keeps its own tab stop and its own arrow keys. The shapes list
  // (`.wb-shape-menu`) is a menu with its own keys and is left alone.
  const GROUP = "wb-tool-group";

  //: Pure: which of `count` tools a key lands on, or -1 for a key that is not ours. `from` is the focused index. Left
  //: and Right always walk (the rail is a row); Up and Down walk only in a column (the side dock), and wrap round.
  function step(count, from, key, vertical) {
    if (count < 1 || from < 0) return -1;
    if (key === "Home") return 0;
    if (key === "End") return count - 1;
    const next = key === "ArrowRight" || (vertical && key === "ArrowDown");
    const back = key === "ArrowLeft" || (vertical && key === "ArrowUp");
    if (next) return (from + 1) % count;
    if (back) return (from - 1 + count) % count;
    return -1;
  }

  //: The roving tools of one section: its buttons that are on screen, outside the shapes list.
  const toolsOf = (section) => [...section.querySelectorAll("button")].filter((b) => !b.closest(".wb-shape-menu") && b.getClientRects().length > 0);

  //: Which tool of the section holds the tab stop: the last one focused, else the one in hand, else the first.
  function currentOf(section, tools) {
    return tools.find((b) => b === section._rovingLast) || tools.find((b) => b.classList.contains("active")) || tools[0];
  }

  function sync(group) {
    for (const section of group.querySelectorAll(".wb-tool-section")) {
      const tools = toolsOf(section);
      const keep = currentOf(section, tools);
      for (const button of section.querySelectorAll("button")) button.tabIndex = button === keep ? 0 : -1;
    }
  }

  function wire() {
    const group = document.getElementById(GROUP);
    if (!group || group._rovingWired) return;
    group._rovingWired = true;
    let queued = false;
    const later = () => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(() => { queued = false; sync(group); });
    };
    //: A tool coming or going (the Map and Layout sections follow the board's kind) and the tool in hand changing both
    //: show up as class, hidden or style changes; tabindex is not watched, so the sync does not wake itself.
    new MutationObserver(later).observe(group, { subtree: true, childList: true, attributes: true, attributeFilter: ["class", "hidden", "style"] });
    group.addEventListener("focusin", (e) => {
      const section = e.target.closest?.(".wb-tool-section");
      if (!section || !(e.target instanceof HTMLButtonElement) || e.target.closest(".wb-shape-menu")) return;
      section._rovingLast = e.target;
      sync(group);
    });
    group.addEventListener("keydown", (e) => {
      if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
      const button = e.target.closest?.("button");
      const section = button?.closest(".wb-tool-section");
      if (!section || button.closest(".wb-shape-menu")) return;
      const vertical = document.getElementById("wb-tools-panel")?.dataset.dock === "side";
      const tools = toolsOf(section);
      const to = step(tools.length, tools.indexOf(button), e.key, vertical);
      if (to < 0) return;
      e.preventDefault();
      e.stopPropagation();
      tools[to].focus();
    });
    sync(group);
  }
  onSurface("board", wire);

  wbFmtState.toolbar = { step, toolsOf, currentOf, sync };
})();
