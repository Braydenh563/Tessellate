// whiteboard-library-layers.js: the Layers panel: named layers, the stack rows and their menus, out of whiteboard-library.js (L-world-class-914 size cap).
// Classic script, wrapped; loads right after whiteboard-library.js, sharing the `window.WbLibraryKit` kit.

(() => {
  const kit = window.WbLibraryKit;
  const { wbLibState } = kit;

  // --- Layers (WHITEBOARD_PLAN decision 27; INBOX 557b) ------------------------
  //
  // The board as a tree in paint order, front first: cards, text, stickies,
  // pictures, shapes, lines, ink and connectors in one list (they stack
  // together, decision 43), then the frames under them. A group is a row with
  // its members under it. Each
  // row: the eye (hide, show), the lock (decision 15's flag) and its name; a
  // press selects the item and brings it on screen; a drag, or Alt+Up and
  // Alt+Down, restacks it within its layer; F2 renames; Delete deletes.
  // `role="tree"` with `aria-level`, so every item on the board is reachable
  // and named without a pointer.


  function wbLayerName(kind, item) {
    const own = kind === "sketch" ? wbSketchData(item)?.name : kind === "object" ? item.data?.name : null;
    return own || wbItemSpokenName(kind, item);
  }

  //: What a row shows: its icon already says the kind, so the words are the thing's own name and
  //: a narrow panel cuts less of it. The row is still read out in full.
  const WB_LAYER_KIND_WORDS = /^(?:Connector from |(?:Note card|Sticky note|Text box|Picture|Frame|Topic|Linked note|Document|File|Link): )(?=\S)/;
  const wbLayerShown = (name) => name.replace(WB_LAYER_KIND_WORDS, "");

  //: The frames whose rows are folded shut in the Layers tab (kept for the
  //: session, not saved: it is a view of the list, not of the board).
  const wbLayerFoldedFrames = new Set();

  function wbLayerEntryByKey(key) {
    const [kind, id] = String(key).split(":");
    const item = wbFindItem(kind, Number(id));
    return item ? { kind, item } : null;
  }

  function wbLayerRows() {
    const rows = [];
    const layer = (title, entries, held = null) => {
      //: Top first, in the board's one stack order (`wbStackCompare`).
      entries.sort((a, b) => wbStackCompare(b, a));
      const groups = new Map();
      const top = [];
      for (const e of entries) {
        //: One row per outermost group: a group inside it moves with it.
        const g = wbTopGroup(e.item);
        if (g) {
          if (!groups.has(g)) {
            const head = { group: g, members: [] };
            groups.set(g, head);
            top.push(head);
          }
          groups.get(g).members.push(e);
        } else {
          top.push(e);
        }
      }
      rows.push({ head: title, count: entries.length });
      for (const t of top) {
        if (t.group && t.members.length > 1) {
          rows.push({ group: t.group, level: 2, name: `Group of ${t.members.length}` });
          for (const m of t.members) rows.push({ ...m, level: 3, name: wbLayerName(m.kind, m.item) });
        } else {
          const m = t.group ? t.members[0] : t;
          const inside = held?.get(m.item.id) || [];
          rows.push({ ...m, level: 2, name: wbLayerName(m.kind, m.item), holds: inside.length });
          if (inside.length && !wbLayerFoldedFrames.has(m.item.id)) {
            const members = inside.map((key) => wbLayerEntryByKey(key)).filter(Boolean)
              .sort((a, b) => wbStackCompare(b, a));
            for (const h of members) rows.push({ ...h, level: 3, name: wbLayerName(h.kind, h.item), held: true });
          }
        }
      }
    };
    const cards = [
      ...(wbState.nodes || []).map((item) => ({ kind: "node", item })),
      ...(wbState.objects || []).filter((o) => o.kind !== "frame").map((item) => ({ kind: "object", item })),
    ];
    const frames = (wbState.objects || []).filter((o) => o.kind === "frame").map((item) => ({ kind: "object", item }));
    const drawings = (wbState.sketches || []).filter((s) => wbSketchIsDrawable(s)).map((item) => ({ kind: "sketch", item }));
    //: **What a frame holds is nested under it** (INBOX 824, the owner asking
    //: whether the tint on a row meant "in the frame"): an item lying wholly
    //: inside a frame (`wbFrameContents`, the same rule a drag of the frame
    //: uses) is listed once, under the first frame that holds it, indented and
    //: collapsible, and not again in its kind's own list.
    const held = new Map();
    const claimed = new Set();
    for (const frame of frames) {
      const keys = wbFrameContents(frame.item, { withLocked: true }).filter((k) => !claimed.has(k));
      for (const k of keys) claimed.add(k);
      held.set(frame.item.id, keys);
    }
    const unclaimed = (list) => list.filter((e) => !claimed.has(wbMultiKey(e.kind, e.item.id)));
    //: One list for cards and drawings, top first: they stack together
    //: (decision 43), and frames are under both.
    layer("Cards and drawings", unclaimed([...cards, ...drawings]));
    if (frames.length) layer("Frames", frames, held);
    return rows;
  }

  function wbLayerButton(className, icon, title) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `ghost small icon-only ${className}`;
    button.tabIndex = -1;
    button.setAttribute("aria-hidden", "true");
    button.title = title;
    //: A name for a script or a tool that walks the row: the row's own label speaks it, the button is not a tab stop.
    button.setAttribute("aria-label", title);
    const glyph = document.createElement("i");
    glyph.className = `ph ${icon}`;
    button.append(glyph);
    return button;
  }

  // --- Named layers (canvasdepth, INBOX 797; WHITEBOARD_PLAN section 6) ------
  //
  // draw.io's layers: a named set of items that hides, shows and locks
  // together. The board keeps the list (`layers` in its settings), an item
  // names its layer in `data.layer`, and `wbItemHidden` and `wbIsLocked` read
  // the layer's flags, so every place that skips a hidden or locked item
  // skips these too. Above the paint-order tree, one row per layer: the eye,
  // the lock, the name with its count, and a menu.

  function wbNamedLayerOf(kind, item) {
    if (kind === "sketch") return wbSketchData(item)?.layer || null;
    return kind === "object" ? item.data?.layer || null : null;
  }

  //: **The layer wins** over an item's own eye or lock. An item on a hidden or
  //: locked named layer is hidden or locked whatever its own flag says
  //: (`wbItemHidden`, `wbIsLocked`), so its eye changed nothing visible. Rather
  //: than a second per-item override to explain, the row says whose state it is
  //: and the toggle points at the layer. Returns that layer or null.
  function wbLayerOwning(kind, item, flag) {
    const id = wbNamedLayerOf(kind, item);
    return (id && (wbState.layers || []).find((l) => l.id === id && l[flag])) || null;
  }

  function wbLayerSaysOwner(text) {
    toast(text);
    wbAnnounce(text);
  }

  async function wbSaveNamedLayers(layers, { undo = true, said = "" } = {}) {
    const id = window.currentBoardId;
    if (!id) {
      toast("The default board has no layers. Make a board of your own to use them.", "info");
      return false;
    }
    const before = (wbState.layers || []).map((x) => ({ ...x }));
    try {
      const out = await apiJson(`/whiteboard/boards/${id}`, { method: "PUT", body: JSON.stringify({ layers }) });
      if (String(window.currentBoardId ?? "") !== String(id)) return false;
      wbState.layers = out.layers || [];
    } catch (err) {
      toast(err.message || voiceLine("failed", "change the layers"), true);
      return false;
    }
    if (undo) wbPushUndo({ action: "layers", before });
    wbScheduleRender();
    wbRenderLayers();
    if (said) wbAnnounce(said);
    return true;
  }

  //: Puts the selection on a layer (null: off every layer), one undo step.
  async function wbMoveSelectionToLayer(layerId) {
    const entries = wbSelectionEntries().map((e) => [e.kind, e.item]);
    if (wbSelectedItem) {
      const item = wbFindItem(wbSelectedItem.kind, wbSelectedItem.id);
      if (item && !entries.some(([k, i]) => k === wbSelectedItem.kind && i === item)) entries.push([wbSelectedItem.kind, item]);
    }
    const movable = entries.filter(([kind]) => kind !== "node");
    if (!movable.length) {
      toast(entries.length ? "Cards stay off layers; select shapes, text or drawings." : "Select something to put on the layer first.", "info");
      return 0;
    }
    const undo = [];
    const rows = [];
    for (const [kind, item] of movable) {
      if (wbNamedLayerOf(kind, item) === layerId) continue;
      undo.push({ action: "move", kind, id: item.id, before: WB_KIND_INFO[kind].payload(item) });
      if (kind === "object") {
        const data = { ...item.data };
        if (layerId) data.layer = layerId;
        else delete data.layer;
        item.data = data;
      } else if (!wbSketchSetProps(item, { layer: layerId || undefined })) {
        undo.pop();
        continue;
      }
      rows.push({ kind, item });
    }
    await wbCommitMoves(rows, undo);
    wbScheduleRender();
    wbRenderLayers();
    const name = (wbState.layers || []).find((x) => x.id === layerId)?.name;
    wbAnnounce(`${nounCount(undo.length, "item")} ${name ? `moved to ${name}` : "taken off their layer"}.`);
    return undo.length;
  }

  async function wbNewNamedLayer() {
    const layers = wbState.layers || [];
    const name = await promptDialog("Name the new layer", `Layer ${layers.length + 1}`, { confirmLabel: "Add layer" });
    if (!name || !name.trim()) return;
    const layer = { id: `l${Date.now().toString(36)}`, name: name.trim().slice(0, 60), hidden: false, locked: false };
    if (await wbSaveNamedLayers([...layers, layer], { said: `Layer ${layer.name} added.` }) && (wbMultiSelection.size || wbSelectedItem)) {
      await wbMoveSelectionToLayer(layer.id);
    }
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

  //: Make a layer the current one, or none (`null`), one Undo step.
  function wbSetCurrentLayer(id) {
    const name = (wbState.layers || []).find((x) => x.id === id)?.name;
    return wbSaveNamedLayers((wbState.layers || []).map((x) => ({ ...x, current: x.id === id })),
      { said: name ? `New things go on ${name}.` : "New things go on no layer." });
  }

  function wbNamedLayerSet(id, patch, said) {
    return wbSaveNamedLayers((wbState.layers || []).map((x) => (x.id === id ? { ...x, ...patch } : x)), { said });
  }

  function wbNamedLayerItems(id) {
    const out = [];
    for (const kind of ["object", "sketch"]) {
      for (const item of wbState[WB_LIST_BY_KIND[kind]] || []) if (wbNamedLayerOf(kind, item) === id) out.push([kind, item]);
    }
    return out;
  }

  function wbNamedLayerMenu(layer) {
    return kebabMenu([
      { label: "ph:arrow-square-in Move the selection here", run: () => wbMoveSelectionToLayer(layer.id) },
      layer.current
        ? { label: "ph:pencil-slash Stop drawing on it", title: "New things go on no layer", run: () => wbSetCurrentLayer(null) }
        : { label: "ph:pencil-simple-line Draw on this layer", title: "New things go on it: its name is pressed", run: () => wbSetCurrentLayer(layer.id) },
      { label: "ph:selection-all Select what is on it", run: () => {
        clearWbSelection();
        for (const [kind, item] of wbNamedLayerItems(layer.id)) wbMultiSelection.add(wbMultiKey(kind, item.id));
        wbApplySelectionHighlight();
        wbUpdateSelectionBar();
      } },
      ...wbFmtState.layersMore.rows(layer),
      { label: "ph:pencil-simple Rename", run: async () => {
        const name = await promptDialog("Rename the layer", layer.name, { confirmLabel: "Rename", required: true });
        if (name && name.trim()) wbNamedLayerSet(layer.id, { name: name.trim().slice(0, 60) }, "Layer renamed.");
      } },
      { label: "ph:trash Delete the layer", title: "Its items stay on the board, on no layer", group: "delete", run: async () => {
        const items = wbNamedLayerItems(layer.id);
        if (items.length) {
          clearWbSelection();
          for (const [kind, item] of items) wbMultiSelection.add(wbMultiKey(kind, item.id));
          await wbMoveSelectionToLayer(null);
          clearWbSelection();
        }
        wbSaveNamedLayers((wbState.layers || []).filter((x) => x.id !== layer.id), { said: `Layer ${layer.name} deleted; its items stay.` });
      } },
    ], `More for the layer ${layer.name}`);
  }

  function wbRenderNamedLayers(tree) {
    let box = document.getElementById("wb-named-layers");
    if (!box) {
      box = document.createElement("div");
      box.id = "wb-named-layers";
      box.className = "wb-named-layers";
      tree.before(box);
    }
    box.replaceChildren();
    box.hidden = wbIsMap();
    if (box.hidden) return;
    const head = document.createElement("div");
    head.className = "wb-named-layers-head";
    const title = document.createElement("span");
    title.className = "wb-layer-head";
    title.textContent = "Named layers";
    const add = smallButton("ph:plus New layer", "New layer, with the selection on it", () => wbNewNamedLayer());
    add.classList.add("wb-named-layer-add");
    head.append(title, add);
    box.append(head);
    const list = document.createElement("ul");
    list.className = "wb-named-layer-list";
    list.setAttribute("aria-label", "Named layers");
    for (const layer of wbState.layers || []) {
      const li = document.createElement("li");
      li.className = "wb-named-layer";
      li.dataset.layer = layer.id;
      li.classList.toggle("is-hidden", layer.hidden);
      li.classList.toggle("is-locked", layer.locked);
      const eye = smallButton(layer.hidden ? "ph:eye-slash" : "ph:eye", `${layer.hidden ? "Show" : "Hide"} the layer ${layer.name}`,
        () => wbNamedLayerSet(layer.id, { hidden: !layer.hidden }, `${layer.name} ${layer.hidden ? "shown" : "hidden"}.`));
      eye.setAttribute("aria-pressed", String(layer.hidden));
      const lock = smallButton(layer.locked ? "ph:lock-simple" : "ph:lock-simple-open", `${layer.locked ? "Unlock" : "Lock"} the layer ${layer.name}`,
        () => wbNamedLayerSet(layer.id, { locked: !layer.locked }, `${layer.name} ${layer.locked ? "unlocked" : "locked"}.`));
      lock.setAttribute("aria-pressed", String(layer.locked));
      //: The name is the layer's "draw here" switch, draw.io's current layer.
      const name = document.createElement("button");
      name.type = "button";
      name.className = "wb-layer-name wb-named-layer-current";
      name.textContent = layer.name;
      name.setAttribute("aria-pressed", String(Boolean(layer.current)));
      name.title = layer.current ? `Drawing on ${layer.name}; press for none` : `Draw on ${layer.name}`;
      name.addEventListener("click", () => wbSetCurrentLayer(layer.current ? null : layer.id));
      if (layer.current) li.setAttribute("aria-current", "true");
      const count = document.createElement("span");
      count.className = "muted wb-lib-count";
      count.textContent = String(wbNamedLayerItems(layer.id).length);
      li.append(eye, lock, name, count, wbNamedLayerMenu(layer));
      list.append(li);
    }
    if (!(wbState.layers || []).length) {
      const none = document.createElement("li");
      none.className = "muted wb-lib-note";
      none.textContent = "Hide, show or lock several things together.";
      list.append(none);
    }
    box.append(list);
  }

  const WB_LAYERS_CHUNK = 80;
  let wbLayersLimit = WB_LAYERS_CHUNK;
  let wbLayersBoard = null;

  //: How many item rows must exist so the last selected row, or the keyboard-focused one, is built.
  function wbLayersNeeded(rows, selected, activeKey) {
    let count = 0;
    let need = 0;
    for (const row of rows) {
      if (row.head) continue;
      count += 1;
      const key = row.group ? `group:${row.group}` : wbMultiKey(row.kind, row.item.id);
      if (selected.has(key) || key === activeKey) need = count;
    }
    return need;
  }

  function wbLayersMoreSentinel(tree) {
    const more = document.createElement("li");
    more.className = "muted wb-lib-note wb-layers-more";
    more.setAttribute("role", "none");
    more.textContent = "More layers below";
    tree.append(more);
    const watch = new IntersectionObserver((hits) => {
      if (!hits.some((h) => h.isIntersecting)) return;
      watch.disconnect();
      wbLayersLimit += WB_LAYERS_CHUNK * 2;
      wbRenderLayers();
    }, { root: tree.closest(".wb-sidebar-body, .wb-lib-panel") || null });
    watch.observe(more);
  }

  //: One item row's content: state classes, eye and lock, fold button, label.
  function wbFillItemRow(li, icon, name, row, selected) {
    const key = wbMultiKey(row.kind, row.item.id);
    li.dataset.key = key;
    li.dataset.kind = row.kind;
    li.dataset.id = String(row.item.id);
    //: Out of sight only because a folded frame holds it (L-whiteboard-26): the row says folded, not hidden, and the eye
    //: points at the frame, since showing the item would change nothing while the frame is folded.
    const hidden = wbItemHidden(row.kind, row.item, { ignoreFold: true });
    const foldFrame = hidden ? null : wbFmtState.structure?.foldFrame(row.kind, row.item);
    const locked = wbIsLocked(row.kind, row.item);
    li.draggable = true;
    li.setAttribute("aria-selected", selected.has(key) ? "true" : "false");
    icon.className = `ph ${wbLayerIcon(row.kind, row.item)} wb-layer-icon`;
    const hideLayer = wbLayerOwning(row.kind, row.item, "hidden");
    const lockLayer = wbLayerOwning(row.kind, row.item, "locked");
    const eye = wbLayerButton("wb-layer-eye", hidden ? "ph-eye-slash" : "ph-eye",
      hideLayer ? `Hidden by its layer, ${hideLayer.name}. Show the layer to see it.`
        : foldFrame ? `Folded inside ${wbLayerName("object", foldFrame)}. Expand the frame to see it.` : hidden ? "Show it (H)" : "Hide it (H)");
    const lock = wbLayerButton("wb-layer-lock", locked ? "ph-lock-simple" : "ph-lock-simple-open",
      lockLayer ? `Locked by its layer, ${lockLayer.name}. Unlock the layer to edit it.` : locked ? "Unlock it (L)" : "Lock it (L)");
    eye.classList.toggle("is-by-layer", Boolean(hideLayer || foldFrame));
    li.classList.toggle("is-folded", Boolean(foldFrame));
    lock.classList.toggle("is-by-layer", Boolean(lockLayer));
    li.classList.toggle("is-hidden", hidden);
    li.classList.toggle("is-locked", locked);
    if (row.holds) {
      //: A frame that holds items folds them (INBOX 824).
      const folded = wbLayerFoldedFrames.has(row.item.id);
      li.setAttribute("aria-expanded", folded ? "false" : "true");
      li.classList.add("has-held");
      const fold = wbLayerButton("wb-layer-fold", folded ? "ph-caret-right" : "ph-caret-down",
        `${folded ? "Show" : "Hide"} the ${nounCount(row.holds, "item")} in this frame`);
      fold.removeAttribute("aria-hidden");
      fold.setAttribute("aria-label", fold.title);
      name.textContent = `${wbLayerShown(row.name)} \u00b7 ${row.holds}`;
      li.append(fold, icon, name, eye, lock);
    } else {
      li.append(icon, name, eye, lock);
    }
    li.classList.toggle("is-held", Boolean(row.held));
    li.setAttribute("aria-label", `${row.name}${row.holds ? `, holds ${row.holds}` : ""}${hidden ? ", hidden" : ""}${foldFrame ? ", folded in a frame" : ""}${locked ? ", locked" : ""}`);
  }

  function wbRenderLayers() {
    const tree = document.getElementById("wb-layers-tree");
    if (!tree || tree.closest("[hidden]")) return;
    wbRenderNamedLayers(tree);
    if (wbLayersBoard !== window.currentBoardId) {
      wbLayersBoard = window.currentBoardId;
      wbLayersLimit = WB_LAYERS_CHUNK;
    }
    const map = wbIsMap();
    const activeKey = tree.querySelector("[tabindex='0']")?.dataset.key;
    tree.replaceChildren();
    if (map) {
      const p = document.createElement("li");
      p.className = "muted wb-lib-note";
      p.setAttribute("role", "none");
      p.textContent = "A mind map's order is its outline.";
      tree.append(p);
      return;
    }
    const selected = new Set(wbMultiSelection);
    if (wbSelectedItem) selected.add(wbMultiKey(wbSelectedItem.kind, wbSelectedItem.id));
    wbLayersSelectedHead(selected.size);
    //: Only the rows near the top are built; the rest follow as the list is scrolled to its foot (L-whiteboard-97: 500 rows
    //: cost 110 to 154 ms per redraw). A selected row or the one holding focus is always built, so it can be seen and walked to.
    const allRows = wbLayerRows();
    let built = Math.max(wbLayersLimit, wbLayersNeeded(allRows, selected, activeKey));
    for (const row of allRows) {
      if (!row.head && built-- <= 0) {
        wbLayersMoreSentinel(tree);
        break;
      }
      const li = document.createElement("li");
      if (row.head) {
        li.className = "wb-layer-head";
        li.setAttribute("role", "none");
        li.textContent = row.count ? row.head : `${row.head}: none`;
        tree.append(li);
        continue;
      }
      li.setAttribute("role", "treeitem");
      li.setAttribute("aria-level", String(row.level));
      li.className = `wb-layer-row wb-layer-depth-${row.level - 2}`;
      li.tabIndex = -1;
      const icon = document.createElement("i");
      icon.setAttribute("aria-hidden", "true");
      const name = document.createElement("span");
      name.className = "wb-layer-name";
      name.textContent = row.group ? row.name : wbLayerShown(row.name);
      name.title = row.name;
      if (row.group) {
        li.dataset.group = row.group;
        li.dataset.key = `group:${row.group}`;
        li.setAttribute("aria-expanded", "true");
        li.classList.add("is-group");
        icon.className = "ph ph-link wb-layer-icon";
        li.append(icon, name);
        li.setAttribute("aria-label", row.name);
        tree.append(li);
        continue;
      }
      wbFillItemRow(li, icon, name, row, selected);
      tree.append(li);
    }
    const items = [...tree.querySelectorAll("[role='treeitem']")];
    const keep = items.find((r) => r.dataset.key === activeKey) || items.find((r) => r.getAttribute("aria-selected") === "true") || items[0];
    if (keep) keep.tabIndex = 0;
  }

  //: **The head says what the tint means** (INBOX 824: the owner asked whether
  //: a tinted row meant "in the frame"). A tinted row is selected on the board;
  //: the count is that, and Clear is the way out of it.
  function wbLayersSelectedHead(count) {
    const label = document.getElementById("wb-layers-selected-count");
    if (label) label.textContent = count ? `${count} selected on the board` : "Nothing selected";
    label?.parentElement.classList.toggle("hidden", !count);
    const clear = document.getElementById("wb-layers-clear");
    if (clear) clear.disabled = !count;
  }

  function wbLayerIcon(kind, item) {
    if (kind === "node") return "ph-note";
    if (kind === "sketch") {
      const parsed = wbSketchParsedData(item);
      if (!parsed) return "ph-flow-arrow";
      if (parsed.icon) return "ph-smiley";
      return WB_FILLABLE_SHAPES.has(parsed.shape) ? "ph-shapes" : "ph-scribble";
    }
    if (WB_MAP_REFERENCE_KINDS.has(item.kind)) return WB_MAP_ICONS[item.kind];
    return { image: "ph-image", frame: "ph-frame-corners", text: item.data?.bg ? "ph-note-blank" : "ph-text-t" }[item.kind] || "ph-square";
  }

  function wbLayerEntry(li) {
    const kind = li?.dataset.kind;
    const item = kind ? wbFindItem(kind, Number(li.dataset.id)) : null;
    return item ? [kind, item] : null;
  }

  function wbLayerFocus(key) {
    const row = document.querySelector(`#wb-layers-tree [data-key="${key}"]`);
    if (!row) return;
    for (const r of document.querySelectorAll("#wb-layers-tree [tabindex='0']")) r.tabIndex = -1;
    row.tabIndex = 0;
    row.focus({ preventScroll: true });
  }

  function wbLayerSelect(li, { zoom = true } = {}) {
    if (li?.dataset.group) {
      clearWbSelection();
      for (const kind of ["node", "object", "sketch"]) {
        for (const item of wbState[WB_LIST_BY_KIND[kind]] || []) {
          if (wbTopGroup(item) === li.dataset.group && !wbIsLocked(kind, item) && !wbItemHidden(kind, item)) wbMultiSelection.add(wbMultiKey(kind, item.id));
        }
      }
      wbApplySelectionHighlight();
      wbUpdateSelectionBar();
      wbRenderLayers();
      wbLayerFocus(li.dataset.key);
      return;
    }
    const entry = wbLayerEntry(li);
    if (!entry) return;
    const [kind, item] = entry;
    if (wbIsLocked(kind, item) || wbItemHidden(kind, item)) {
      wbAnnounce(`${wbLayerName(kind, item)} is ${wbIsLocked(kind, item) ? "locked: L unlocks it" : "hidden: H shows it"}.`);
      return;
    }
    selectWbItem(kind, item.id);
    if (zoom) {
      const box = wbItemBBox(kind, item);
      if (box) wbCenterOn(box, { animate: true });
    }
    wbAnnounce(wbLayerName(kind, item));
    wbRenderLayers();
    wbLayerFocus(wbMultiKey(kind, item.id));
  }

  async function wbLayerToggleHidden(li) {
    const entry = wbLayerEntry(li);
    if (!entry) return;
    const [kind, item] = entry;
    const hideLayer = wbLayerOwning(kind, item, "hidden");
    if (hideLayer) return wbLayerSaysOwner(`${wbLayerName(kind, item)} is hidden by its layer, ${hideLayer.name}. Show the layer to see it.`);
    const foldFrame = !wbItemHidden(kind, item, { ignoreFold: true }) && wbFmtState.structure?.foldFrame(kind, item);
    if (foldFrame) return wbLayerSaysOwner(`${wbLayerName(kind, item)} is folded inside ${wbLayerName("object", foldFrame)}. Expand the frame to see it.`);
    const on = !wbItemHidden(kind, item);
    if (on && wbSelectedItem?.kind === kind && wbSelectedItem.id === item.id) clearWbSelection();
    await wbSetHidden([[kind, item]], on);
    wbScheduleRender();
    wbAnnounce(`${wbLayerName(kind, item)} ${on ? "hidden" : "shown"}.`);
    wbRenderLayers();
    wbLayerFocus(li.dataset.key);
  }

  async function wbLayerToggleLock(li) {
    const entry = wbLayerEntry(li);
    if (!entry) return;
    const [kind, item] = entry;
    const lockLayer = wbLayerOwning(kind, item, "locked");
    if (lockLayer) return wbLayerSaysOwner(`${wbLayerName(kind, item)} is locked by its layer, ${lockLayer.name}. Unlock the layer to edit it.`);
    const on = !wbIsLocked(kind, item);
    if (on && wbSelectedItem?.kind === kind && wbSelectedItem.id === item.id) clearWbSelection();
    await wbSetLocked([[kind, item]], on);
    wbScheduleRender();
    wbAnnounce(`${wbLayerName(kind, item)} ${on ? "locked" : "unlocked"}.`);
    wbRenderLayers();
    wbLayerFocus(li.dataset.key);
  }

  async function wbLayerRename(li) {
    const entry = wbLayerEntry(li);
    if (!entry) return;
    const [kind, item] = entry;
    if (kind === "node") {
      toast("A card is named by its note: rename the note.");
      return;
    }
    const name = await promptDialog("Name it in the layers", wbLayerName(kind, item), { confirmLabel: "Rename", required: true });
    if (name === null || name === undefined) return;
    const clean = String(name).trim().slice(0, 80);
    await wbRecordGesture(async () => {
      if (kind === "sketch") await wbSaveSketchProps(item, { name: clean || undefined });
      else {
        const data = { ...item.data };
        if (clean) data.name = clean;
        else delete data.name;
        item.data = data;
        await wbSaveObject(item);
      }
    });
    wbRenderLayers();
    wbLayerFocus(li.dataset.key);
  }

  //: Restacks `li`'s item to just in front of (`above`) or behind the row
  //: `target`, within the same layer, through the order commands' z writes,
  //: one undo step.
  async function wbLayerRestack(li, target, above) {
    const a = wbLayerEntry(li);
    const b = wbLayerEntry(target);
    if (!a || !b || a[1] === b[1]) return;
    const [kind, item] = a;
    if (wbStackBand(kind, item) !== wbStackBand(b[0], b[1])) {
      toast("Frames stay under everything else: a frame restacks among the frames.");
      return;
    }
    //: Already in the board's stack order, bottom first.
    const peers = wbZOrderStepPeers(kind, item);
    const order = peers.map((p) => p.row).filter((r) => r !== item);
    const at = order.indexOf(b[1]);
    if (at < 0) return;
    order.splice(above ? at + 1 : at, 0, item);
    const kindOf = new Map(peers.map((p) => [p.row, p.kind]));
    const entries = [];
    const rows = [];
    let z = Math.min(...order.map((r) => r.z || 0));
    for (const row of order) {
      const entry = wbWriteZ(kindOf.get(row), row, z, rows);
      if (entry) entries.push(entry);
      z += 1;
    }
    await wbCommitMoves(rows, entries);
    wbAnnounce(`${wbLayerName(kind, item)} moved ${above ? "in front of" : "behind"} ${wbLayerName(b[0], b[1])}.`);
    wbRenderLayers();
    wbLayerFocus(li.dataset.key);
  }

  onSurface("board", () => {
    const tree = document.getElementById("wb-layers-tree");
    if (!tree) return;
    tree.addEventListener("click", (e) => {
      const li = e.target.closest("[role='treeitem']");
      if (!li) return;
      if (e.target.closest(".wb-layer-eye")) return wbLayerToggleHidden(li);
      if (e.target.closest(".wb-layer-lock")) return wbLayerToggleLock(li);
      wbLayerSelect(li);
    });
    tree.addEventListener("dblclick", (e) => {
      const li = e.target.closest("[role='treeitem']");
      if (li && !e.target.closest("button")) wbLayerRename(li);
    });
    const foldFrame = (li, fold) => {
      const id = Number(li?.dataset.id);
      if (!id || !li.classList.contains("has-held")) return false;
      const folded = wbLayerFoldedFrames.has(id);
      if (fold === folded) return true;
      if (fold) wbLayerFoldedFrames.add(id);
      else wbLayerFoldedFrames.delete(id);
      wbRenderLayers();
      wbLayerFocus(li.dataset.key);
      return true;
    };
    tree.addEventListener("click", (e) => {
      const fold = e.target.closest(".wb-layer-fold");
      if (!fold) return;
      e.stopPropagation();
      const li = fold.closest("[role='treeitem']");
      foldFrame(li, !wbLayerFoldedFrames.has(Number(li.dataset.id)));
    }, true);
    document.getElementById("wb-layers-clear")?.addEventListener("click", () => {
      clearWbSelection();
      wbRenderLayers();
    });
    tree.addEventListener("keydown", (e) => {
      const li = e.target.closest("[role='treeitem']");
      if (!li) return;
      if (e.key === "ArrowLeft" && foldFrame(li, true)) return e.preventDefault();
      if (e.key === "ArrowRight" && foldFrame(li, false)) return e.preventDefault();
      const rows = [...tree.querySelectorAll("[role='treeitem']")];
      const at = rows.indexOf(li);
      const go = (i) => {
        const next = rows[Math.max(0, Math.min(rows.length - 1, i))];
        if (next) wbLayerFocus(next.dataset.key);
      };
      const plain = !e.ctrlKey && !e.metaKey && !e.altKey;
      if (e.altKey && (e.key === "ArrowUp" || e.key === "ArrowDown")) {
        let i = at + (e.key === "ArrowUp" ? -1 : 1);
        while (rows[i]?.dataset.group) i += e.key === "ArrowUp" ? -1 : 1;
        if (rows[i]) wbLayerRestack(li, rows[i], e.key === "ArrowUp");
      } else if (e.key === "ArrowDown") go(at + 1);
      else if (e.key === "ArrowUp") go(at - 1);
      else if (e.key === "Home") go(0);
      else if (e.key === "End") go(rows.length - 1);
      else if (e.key === "Enter" || e.key === " ") wbLayerSelect(li);
      else if (plain && e.key.toLowerCase() === "h") wbLayerToggleHidden(li);
      else if (plain && e.key.toLowerCase() === "l") wbLayerToggleLock(li);
      else if (e.key === "F2") wbLayerRename(li);
      else if (e.key === "Delete") {
        wbLayerSelect(li, { zoom: false });
        if (wbSelectedItem || wbMultiSelection.size) deleteWbSelection();
        setTimeout(() => wbRenderLayers(), 400);
      } else return;
      e.preventDefault();
    });
    tree.addEventListener("dragstart", (e) => {
      const li = e.target.closest("[role='treeitem']");
      if (!li || li.dataset.group) return;
      wbLibState.layersDrag = li;
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setData("text/x-memorymap-layer", li.dataset.key);
      //: Let go on the delete target and that object goes, as one Undo step (the same path as dragging it there on the board).
      const key = li.dataset.key;
      wbTrash.dndBegin(() => wbTrashDelete([key]).then(() => wbRenderLayers()));
    });
    const clearMarks = () => {
      for (const x of tree.querySelectorAll(".drop-above, .drop-below")) x.classList.remove("drop-above", "drop-below");
    };
    tree.addEventListener("dragover", (e) => {
      if (!wbLibState.layersDrag) return;
      const over = e.target.closest("[role='treeitem']");
      if (!over || over === wbLibState.layersDrag || over.dataset.group) return;
      e.preventDefault();
      const r = over.getBoundingClientRect();
      clearMarks();
      over.classList.add(e.clientY < r.top + r.height / 2 ? "drop-above" : "drop-below");
    });
    tree.addEventListener("drop", (e) => {
      if (!wbLibState.layersDrag) return;
      e.preventDefault();
      const over = e.target.closest("[role='treeitem']");
      const above = over?.classList.contains("drop-above");
      clearMarks();
      if (over && over !== wbLibState.layersDrag && !over.dataset.group) wbLayerRestack(wbLibState.layersDrag, over, above);
      wbLibState.layersDrag = null;
    });
    tree.addEventListener("dragend", () => {
      wbTrash.dndEnd();
      wbLibState.layersDrag = null;
      clearMarks();
    });
  });
  Object.assign(kit, { wbLayerButton, wbRenderLayers });
  Object.assign(window, { wbSaveNamedLayers, wbMoveSelectionToLayer, wbKeepOwnLayer, wbNamedLayerItems });
})();
