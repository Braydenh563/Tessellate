// Tessellate: the graph canvas, selection and the node menu (graph-canvas.js and its siblings).
//
// The lasso, the selection dock and the right-click menu with Phase 11's hold.

(() => {
  const GC = window.GraphCanvasKit;
  const { gcDotR, gcCat, gcIsNote, gcNodeAtWorld, gcRequestDraw, gcTab, gcTogglePin, gcWorldPoint } = GC;

  // --- Phase 4: the lasso ----------------------------------------------------------
  function gcPointInPolygon(x, y, points) {
    let inside = false;
    for (let i = 0, j = points.length - 1; i < points.length; j = i++) {
      const [xi, yi] = points[i];
      const [xj, yj] = points[j];
      if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
    }
    return inside;
  }

  //: **The lasso on a phone** (Phase 11 item 4). Its desktop gesture is Shift
  //: and drag, and a finger has no Shift, so the hold `gcWireNodeMenu` wires
  //: arms it instead: hold on empty map, then drag a box. Called
  //: from there rather than wiring a second hold here, so there is one hold on
  //: this canvas and one place that decides what is under it.
  //:
  //: The hint is said once a session, because the first hold on empty map is
  //: the only one that needs telling: after that the box drawing under the
  //: finger says it.
  let gcLassoHintSaid = false;

  function gcArmTouchLasso(event, x, y, s = gcTab) {
    if (s.lasso || s.size !== "full") return;
    //: A box from the hold to the finger, as Shift and drag draws: a straight drag as a free shape holds nothing.
    s.lasso = { points: [[x, y]], box: true, from: [x, y] };
    try {
      s.canvas.setPointerCapture(event.pointerId);
    } catch {
      // A pointer already lifted cannot be captured; the lasso still draws.
    }
    gcRequestDraw(s);
    if (!gcLassoHintSaid && typeof toast === "function") {
      gcLassoHintSaid = true;
      toast("Drag to select notes");
    }
  }

  //: A rectangle's four corners from its start and the pointer (K10: Shift and
  //: drag is a box; a straight drag as a freehand loop encloses nothing).
  function gcBoxPoints(from, to) {
    return [from, [to[0], from[1]], to, [from[0], to[1]]];
  }

  function gcWireLasso(s = gcTab) {
    s.canvas.addEventListener("pointerdown", (event) => {
      if (!event.shiftKey || event.button) return;
      const [x, y] = gcWorldPoint(event, s);
      if (gcNodeAtWorld(x, y, s, true)) return;
      s.lasso = { points: [[x, y]], box: true, from: [x, y] };
      s.canvas.setPointerCapture(event.pointerId);
      event.preventDefault();
    });
    s.canvas.addEventListener("pointermove", (event) => {
      if (!s.lasso) return;
      if (s.lasso.box) s.lasso.points = gcBoxPoints(s.lasso.from, gcWorldPoint(event, s));
      else s.lasso.points.push(gcWorldPoint(event, s));
      //: Cheap: the outline changes nothing under it (L-graph-2602).
      gcRequestDraw(s, true);
    });
    const finish = (event) => {
      if (!s.lasso) return;
      const points = s.lasso.points;
      s.lasso = null;
      try {
        s.canvas.releasePointerCapture(event.pointerId);
      } catch {
      }
      if (points.length > 2) {
        const caught = s.nodes.filter((n) => !n.isGroup && gcPointInPolygon(n.x, n.y, points)).map((n) => n.id);
        // A second Shift-lasso adds to the first, so two sweeps build one selection.
        for (const id of caught) s.selected.add(id);
      }
      gcSelectionChanged(s);
      gcRequestDraw(s);
    };
    s.canvas.addEventListener("pointerup", finish);
    s.canvas.addEventListener("pointercancel", finish);
  }

  //: **The two ends of a trace wear their own rings** (the owner, 2026-11-30:
  //: the picked start had no mark while the end was being chosen). Outside the
  //: accent ring a note on the path wears, so an end is still readable on its
  //: route: the start in `--ok`, the end in `--ink`, each over a `--card` halo
  //: so neither disappears into a dark or a light map. Drawn from the pickers
  //: in graph.js, which hold the notes before there is a path at all.
  function gcDrawTraceEnds(ctx, k, s = gcTab) {
    if (s.size !== "full" || typeof traceFromNode === "undefined" || !s.byId) return;
    const ends = [[traceFromNode, gcTokens.ok], [traceToNode, gcTokens.ink]];
    ctx.save();
    ctx.globalAlpha = 1;
    ctx.setLineDash([]);
    for (const [picked, colour] of ends) {
      const node = picked && (s.byId.get(picked.id) || picked);
      if (!node || !Number.isFinite(node.x) || !Number.isFinite(node.y)) continue;
      ctx.beginPath();
      ctx.arc(node.x, node.y, gcDotR(node, s) + 9 / k, 0, Math.PI * 2);
      ctx.strokeStyle = gcTokens.card;
      ctx.lineWidth = 6 / k;
      ctx.stroke();
      ctx.strokeStyle = colour;
      ctx.lineWidth = 3 / k;
      ctx.stroke();
    }
    ctx.restore();
  }

  function gcDrawSelection(ctx, k, s = gcTab) {
    if (s.selected.size) {
      ctx.save();
      ctx.globalAlpha = 1;
      ctx.strokeStyle = GC.s.gcTokens.accent;
      ctx.lineWidth = 3 / k;
      ctx.setLineDash([4 / k, 3 / k]);
      for (const node of s.nodes) {
        if (!s.selected.has(node.id)) continue;
        const tile = gcTess.outline(s, node);
        if (tile) {
          ctx.stroke(tile);
          continue;
        }
        ctx.beginPath();
        ctx.arc(node.x, node.y, gcDotR(node, s) + 5 / k, 0, Math.PI * 2);
        ctx.stroke();
      }
      ctx.restore();
    }
  }

  //: The outline on a composed frame. The map's canvas now carries it, so it is not kept for the next one.
  function gcDrawLassoOver(s, t) {
    if (!s.lasso) return;
    s.baseKey = null;
    s.ctx.save();
    s.ctx.setTransform(s.dpr * t.k, 0, 0, s.dpr * t.k, s.dpr * t.x, s.dpr * t.y);
    gcDrawLasso(s.ctx, t.k, s);
    s.ctx.restore();
  }

  //: Apart from the rings: they belong in a scene layer, the outline never does.
  function gcDrawLasso(ctx, k, s = gcTab) {
    if (s.lasso && s.lasso.points.length > 1) {
      ctx.save();
      ctx.beginPath();
      s.lasso.points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
      ctx.closePath();
      ctx.fillStyle = GC.s.gcTokens.accent;
      ctx.globalAlpha = 0.08;
      ctx.fill();
      ctx.globalAlpha = 0.9;
      ctx.strokeStyle = GC.s.gcTokens.accent;
      ctx.lineWidth = 1.5 / k;
      ctx.setLineDash([6 / k, 4 / k]);
      ctx.stroke();
      ctx.restore();
    }
  }

  // --- Phase 4: the selection dock ---------------------------------------------------
  function gcSelectionChanged(s = gcTab) {
    const dock = document.getElementById("graph-selection-dock");
    const count = document.getElementById("graph-selection-count");
    if (!dock || !count) return;
    const live = [...s.selected].filter((id) => s.byId.has(id));
    s.selected = new Set(live);
    dock.classList.toggle("hidden", !live.length);
    dock.parentElement.classList.toggle("graph-selecting", live.length > 0);
    count.textContent = `${live.length} selected`;
    //: Pins hold in the force layout only: the others compute every position.
    const force = s.layoutKind === "force";
    for (const id of ["graph-selection-pin", "graph-selection-unpin"]) {
      const button = document.getElementById(id);
      if (!button) continue;
      button.disabled = !force;
      button.title = force
        ? (id.endsWith("unpin") ? "Let selected notes move again" : "Hold selected notes in place")
        : "Pins only hold in the Web layout";
    }
  }

  //: Pin or unpin every selected note in one step (K10): one undo, one write.
  //: The same bookkeeping as `gcTogglePin`, for a set.
  function gcPinSelection(s, pinned) {
    const changes = [];
    for (const node of gcSelectedNodes(s)) {
      if (node.isGroup || (node.fx != null) === pinned) continue;
      const before = node.graph_pin_x == null ? null : { x: node.graph_pin_x, y: node.graph_pin_y };
      node.fx = pinned ? node.x : null;
      node.fy = pinned ? node.y : null;
      GC.gcPost(pinned ? { type: "pin", id: node.id, x: node.x, y: node.y } : { type: "unpin", id: node.id }, s);
      node.graph_pin_x = pinned ? node.fx : null;
      node.graph_pin_y = pinned ? node.fy : null;
      changes.push({ id: node.id, before, after: pinned ? { x: node.x, y: node.y } : null });
    }
    gcRequestDraw(s);
    if (!changes.length) return toast(pinned ? "Those notes are already pinned." : "None of those notes are pinned.");
    const saved = changes.filter((c) => /^(document:)?\d+$/.test(String(c.id)));
    const write = pinned
      ? apiJson("/graph/pins", { method: "PUT", body: JSON.stringify({ pins: saved.map((c) => ({ id: c.id, x: c.after.x, y: c.after.y })) }) })
      : Promise.all(saved.map((c) => graphPinSave(c.id, null, null)));
    if (saved.length) write.then(() => toast.over("pins"), () => toast("The pins were not saved.", true, { about: "pins", action: ["Try again", () => gcPinSelection(s, pinned)] }));
    const words = nounCount(changes.length, "note");
    graphPinStep(pinned ? `Pinned ${words}` : `Unpinned ${words}`, changes);
    toast(pinned ? `Pinned ${words}.` : `Unpinned ${words}.`);
  }

  //: Lets a lasso's selection go (the dock's X and Escape on the map, L-graph-47); false when there was none.
  function gcClearSelection(s = gcTab) {
    if (!s.selected.size) return false;
    s.selected.clear();
    gcSelectionChanged(s);
    gcRequestDraw(s);
    announce("Selection cleared.");
    return true;
  }

  function gcSelectedNodes(s = gcTab) {
    return [...s.selected].map((id) => s.byId.get(id)).filter(Boolean);
  }

  //: One tag on the picked notes, as one step to undo; a try that saved nothing offers itself again.
  async function gcTagNodes(nodes, tag) {
    let done = 0;
    const changes = [];
    for (const node of nodes) {
      const tags = Array.from(new Set([...(node.tags || []), tag]));
      const wasTags = [...(node.tags || [])];
      // PUT: the entries route has no PATCH, and EntryUpdate leaves every
      // field it is not given alone.
      //: `base_tags`: the tags this node was drawn with. Another window's change since is a 409 with the note as it
      //: is; adding a tag commutes, so it is added to what is there and sent again, once.
      const put = (list, base) => apiJson(`/entries/${node.id}`, { method: "PUT", body: JSON.stringify({ tags: list, base_tags: base }) });
      const ok = await put(tags, wasTags).catch((error) => {
        if (!isEditConflict(error)) return null;
        const now = error.detail.current.tags || [];
        return put(Array.from(new Set([...now, tag])), now).catch(() => null);
      });
      if (ok) {
        node.tags = ok.tags || tags;
        done += 1;
        changes.push({ id: node.id, before: { tags: wasTags }, after: { tags } });
      }
    }
    if (changes.length) pushEntriesPutUndo(`Tagged ${nounCount(changes.length, "note")} #${tag}`, changes, () => renderGraph());
    const missed = nodes.length - done;
    if (done) toast(`Tagged ${nounCount(done, "note")} #${tag}.${missed ? ` ${nounCount(missed, "note")} couldn't be tagged.` : ""}`);
    else toast("Those notes could not be tagged.", true, { action: ["Try again", () => gcTagNodes(nodes, tag)] });
    renderGraph();
  }

  function gcWireSelectionDock(s = gcTab) {
    const on = (id, fn) => document.getElementById(id)?.addEventListener("click", fn);
    on("graph-selection-clear", () => gcClearSelection(s));
    on("graph-selection-pin", () => gcPinSelection(s, true));
    on("graph-selection-unpin", () => gcPinSelection(s, false));
    on("graph-selection-tag", async () => {
      const nodes = gcSelectedNodes(s);
      if (!nodes.length) return;
      const tag = (await promptDialog("Tag these notes", "", { confirmLabel: "Add tag" })).trim().replace(/^#/, "");
      if (!tag) return;
      await gcTagNodes(nodes, tag);
    });
    on("graph-selection-link", async () => {
      const nodes = gcSelectedNodes(s);
      if (nodes.length < 2) {
        toast("Select at least two notes to link them.");
        return;
      }
      // Pairwise up to six notes (fifteen links); past that a hub, every note
      // linked to the first, which keeps the map readable.
      const pairs = [];
      if (nodes.length <= 6) {
        for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) pairs.push([nodes[i], nodes[j]]);
      } else {
        for (let i = 1; i < nodes.length; i++) pairs.push([nodes[0], nodes[i]]);
      }
      //: **Undoable, like every other bulk change** (INBOX 690, the owner: "I
      //: highlighted a bunch of notes on the graph and pressed link together
      //: but now I cant undo it"). Each made link is kept by its id, so the
      //: undo removes exactly those and no link that was already there.
      const made = [];
      const fresh = pairs.filter(([a, b]) => !s.adj.get(a.id)?.has(b.id));
      if (!fresh.length) return toast("Those notes were already linked.");
      for (const [a, b] of fresh) {
        const ok = await apiJson(`/entries/${a.id}/links`, { method: "POST", body: JSON.stringify({ target_id: b.id }) }).catch(() => null);
        const linkId = ok?.links?.find((link) => link.entry_id === b.id)?.link_id;
        if (linkId != null) made.push({ from: a.id, to: b.id, linkId });
      }
      renderGraph();
      if (!made.length) return toast("Those notes could not be linked.", true, { action: ["Try again", () => document.getElementById("graph-selection-link")?.click()] });
      const words = nounCount(made.length, "pair");
      const missed = fresh.length - made.length;
      const short = missed ? ` ${nounCount(missed, "pair")} couldn't be linked.` : "";
      const action = pushUndo(`Linked ${words} on the graph`, () => gcUnlinkPairs(made), () => gcRelinkPairs(made));
      offerUndo.shown(action, `Linked ${words}.${short}`);
    });
    on("graph-selection-link-one", () => gcLinkSelectionToOne(s));
    //: The other half of Link together: every link between the selected
    //: notes goes, undoable (INBOX 690: links already made, before the undo
    //: above existed, can be taken back the same way they were made).
    on("graph-selection-unlink", async () => {
      const nodes = gcSelectedNodes(s).filter((node) => Number.isInteger(node.id));
      const ids = new Set(nodes.map((node) => node.id));
      const gone = [];
      for (const node of nodes) {
        const entry = await apiJson(`/entries/${node.id}`).catch(() => null);
        for (const link of entry?.links || []) {
          if (!ids.has(link.entry_id) || gone.some((g) => g.linkId === link.link_id)) continue;
          //: Which way it runs and what kind it is go with it, or its Undo brings back another link.
          const [from, to] = link.direction === "in" ? [link.entry_id, node.id] : [node.id, link.entry_id];
          gone.push({ from, to, linkId: link.link_id, reason: link.reason || null, linkType: link.link_type || null, props: link.props || null });
        }
      }
      if (!gone.length) return toast("None of the selected notes are linked to each other.");
      try {
        await gcUnlinkPairs(gone);
      } catch (error) {
        return toast(error.message, true);
      }
      const words = nounCount(gone.length, "link");
      const action = pushUndo(`Removed ${words} on the graph`, () => gcRelinkPairs(gone), () => gcUnlinkPairs(gone));
      offerUndo.shown(action, `Removed ${words}.`);
    });
    on("graph-selection-map", async () => {
      //: Notes only: a lens can put tags, categories and boards on the graph
      //: as nodes of their own, and none of those is a note a map can hold.
      const nodes = gcSelectedNodes(s).filter((node) => Number.isInteger(node.id));
      if (!nodes.length) return;
      const name = (await promptDialog("Name the mind map", "", { confirmLabel: "Create map" })).trim();
      if (!name) return;
      //: **Built from the graph, not listed under one topic** (INBOX 607, the
      //: owner: "surely there's a better and more dynamic way it can build the
      //: map based off the connections and links"). The links between the
      //: chosen notes go too, as the graph draws them, and the server builds
      //: the tree they describe: the picked or most connected note in the
      //: middle, linked notes under the note they link to, the rest by
      //: category, every link the tree cannot hold kept as a cross-link
      //: (`routes_map_from_notes.py`). It was one root with every note in a
      //: single column under it, and the links thrown away.
      const ids = new Set(nodes.map((node) => node.id));
      const edges = [];
      for (const id of ids) {
        for (const other of s.adj.get(id) || []) if (ids.has(other) && id < other) edges.push([id, other]);
      }
      const picked = [graphFocusModeId, GC.s.graphPaneShownId].find((id) => ids.has(id)) ?? null;
      const board = await apiJson("/whiteboard/maps/from-notes", {
        method: "POST",
        body: JSON.stringify({ name, note_ids: [...ids], edges, root_id: picked }),
      }).catch(() => null);
      if (!board?.id) {
        toast(voiceLine("failed", "create the map"));
        return;
      }
      pushBinPairUndo(`Made the mind map “${name}”`, `/entries/${board.id}`, `/entries/${board.id}/restore`, true, () => (typeof refreshBoardList === "function" ? refreshBoardList() : null));
      //: **The way to it, on the notice and in the bell** (INBOX 607: "the
      //: notification included no link to it"). Open lays the map out against
      //: its topics' real sizes as it opens, the step an import takes too.
      toastAction(
        `Mind map \u201c${name}\u201d made from ${nounCount(ids.size, "note")}.`,
        "Open",
        async () => {
          await openWhiteboardBoard(board.id);
          await wbMapTidyFresh();
        },
        { go: { open: "board", id: board.id } },
      );
    });
  }

  // --- Phase 4: the right-click menu, and Phase 11's hold ------------------------------
  function gcCloseNodeMenu() {
    closeActionMenus();
  }

  function gcWireNodeMenu(s = gcTab) {
    gcWireSelectKeys(document.getElementById("graph-box"), s);
    s.canvas.addEventListener("contextmenu", (event) => {
      const [x, y] = gcWorldPoint(event, s);
      const node = gcNodeAtWorld(x, y, s);
      const category = gcCat.of(node, x, y, s);
      if (category !== undefined) {
        event.preventDefault();
        gcCat.menu(category, event.clientX, event.clientY, s);
        return;
      }
      if (!node) {
        event.preventDefault();
        gcShowGroundMenu(event, s);
        return;
      }
      if (node.isGroup) return;
      event.preventDefault();
      gcShowNodeMenu(node, event.clientX, event.clientY, s);
    });
    //: **A finger has no second button** (UI_MODERNISATION_PLAN Phase 11 item
    //: 4: "long-press for the node menu (no right click), lasso by long-press
    //: then drag"). One hold, wired once, answering both: what is under the
    //: press decides which. A node gets the same menu a right-click opens; the
    //: empty map arms the lasso, which is the other thing this canvas has that
    //: a phone could not reach at all, because its desktop gesture is Shift
    //: and drag. `wireLongPress` (navigation.js) is the app's one hold: touch only,
    //: 500ms, cancelled by a move, so the app answers a hold at one speed
    //: everywhere. `tests/test_ui_recipes.py` counts this file's contextmenu
    //: listeners against its `wireLongPress` calls.
    //: Cleared at the start of every press and set by the hold below, so the
    //: two places a tap on a node is turned into an open (d3-drag's `end` in a
    //: force layout, the canvas `click` in the computed ones) can tell a hold
    //: from a slow tap without a timer of their own.
    s.canvas.addEventListener("pointerdown", () => {
      s.holdFired = false;
    });
    wireLongPress(s.canvas, (event, point) => {
      s.holdFired = true;
      const [x, y] = gcWorldPoint(event, s);
      const node = gcNodeAtWorld(x, y, s);
      const category = gcCat.of(node, x, y, s);
      if (category !== undefined) {
        gcCat.menu(category, point.x, point.y, s);
        return;
      }
      if (node && !node.isGroup) {
        gcShowNodeMenu(node, point.x, point.y, s);
        return;
      }
      gcArmTouchLasso(event, x, y, s);
    });
    //: On the canvas, not the window: a wheel over the map zooms it out from
    //: under the menu's node, which is the case this closes for. On the window
    //: it ran on every wheel tick on every tab (traced: 49ms over one scroll of
    //: Reminders), and closed the node menu when the wheel was over the menu
    //: itself.
    s.canvas.addEventListener("wheel", gcCloseNodeMenu, { passive: true });
  }

  //: **The keyboard has the right button and the Shift-click too** (audit 2026-12-22: neither had a key).
  //: The Menu key or Shift+F10 opens the note's menu at the note, Shift+Space puts the note in the selection
  //: or takes it out. On the way down, so the map's own Space (open the note) does not run as well.
  function gcWireSelectKeys(box, s = gcTab) {
    box.addEventListener("keydown", (event) => {
      if (event.target !== box) return;
      const menu = event.key === "ContextMenu" || (event.key === "F10" && event.shiftKey);
      if (!menu && !(event.key === " " && event.shiftKey)) return;
      const node = graphNodeById(graphKeyboardId);
      event.preventDefault();
      event.stopPropagation();
      const at = node && graphNodeScreenPoint(node);
      if (!menu) {
        if (!node || node.isGroup) return;
        GC.gcClickNode({ ...at, shiftKey: true }, node, s);
        announce(`${s.selected.has(node.id) ? "Selected" : "Not selected"}. ${nounCount(s.selected.size, "note")} selected.`);
      } else if (node && !node.isGroup) gcShowNodeMenu(node, at.clientX, at.clientY, s);
      else {
        const r = box.getBoundingClientRect();
        gcShowGroundMenu({ clientX: r.left + r.width / 2, clientY: r.top + r.height / 2 }, s);
      }
    }, true);
    //: Escape lets a selection go wherever the focus is not on something of its own: a drag leaves it on the page.
    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || event.defaultPrevented || document.body.dataset.tab !== "graph") return;
      if (event.target === document.body || event.target?.closest?.("#graph-selection-dock")) gcClearSelection(s);
    });
  }

  //: **The empty map has a menu of its own** (L-graph-63: right-click gave the
  //: browser's, and New note here, Fit, Select all and Paste were elsewhere).
  //: The same recipe as a note's, on the same one-pixel anchor.
  function gcShowGroundMenu(event, s = gcTab) {
    const notes = s.nodes.filter((n) => !n.isGroup && gcIsNote(n));
    const at = { clientX: event.clientX, clientY: event.clientY };
    const items = [
      window.graphPeople?.on
        ? { label: "ph:plus New contact", title: "Keep a new person", run: () => openContactEditor() }
        : { label: "ph:plus New note here", title: "Add a note on the map at this spot", run: () => openGraphNewNote(at) },
      {
        label: "ph:frame-corners Fit to screen",
        title: "Frame every note on the map",
        run: () => document.getElementById("graph-zoom-fit")?.click(),
      },
      {
        label: "ph:selection-all Select all",
        title: "Select every note on the map", description: "Select every note on the map: the selection bar then acts on all of them",
        run: () => {
          for (const n of notes) s.selected.add(n.id);
          gcSelectionChanged(s);
          gcRequestDraw(s);
        },
      },
      {
        label: "ph:clipboard-text Paste as a note",
        title: "What you copied, saved as a new note",
        run: () => pasteClipboardAsNote(),
      },
    ];
    if (!notes.length) items.splice(2, 1);
    openMenuAtPoint(items, "Map actions", event.clientX, event.clientY, document.getElementById("graph-box"));
    document.querySelector(".action-menu:not(.hidden)")?.classList.add("graph-node-menu");
  }

  //: **The menu at the pointer is the app's own recipe** (DESIGN.md, "A menu at
  //: the pointer"). This was a hand-built `.action-menu` with its own rows, its
  //: own clamp against the window and its own three closers, written before
  //: `openMenuAtPoint` existed. It is the same object: `kebabMenu`'s rows on a
  //: one-pixel anchor parked where the press was, which brings the clamp that
  //: measures and corrects, the arrow keys, Escape, the outside press, and the
  //: 44px row the touch band gives every menu in the app, none of which the
  //: hand-built one had. The `graph-node-menu` class stays on the opened menu:
  //: it carries the 13rem minimum width that keeps "Remove from selection" on
  //: one line, and `scratchpad/ui-sweeps/graph4.js` reads the menu by it.
  async function gcShowNodeMenu(node, clientX, clientY, s = gcTab) {
    GC.gcHoverCardDismiss(s);
    const selected = s.selected.has(node.id);
    //: **A note's right-click is its card's list** (L-general-4689): link, remind, favourite and the bin
    //: were reachable only through the card. The map-only rows follow.
    const entry = gcIsNote(node) ? await apiJson(`/entries/${node.id}`).catch(() => null) : null;
    const items = entry ? graphPopupActionList(entry).map((a) => ({
      label: `ph:${a.icon} ${a.word}`, title: a.title, description: a.description, run: () => a.run(null), danger: a.danger, group: a.group,
    })) : [];
    if (["attachment", "document", "goal", "reminder", "bookmark", "recording"].includes(node.type)) {
      items.push({
        label: "ph:arrow-square-out Open",
        title: `Open this ${node.type === "attachment" ? "file" : node.type}`,
        run: () => GC.gcOpenNodeTarget(node),
      });
    }
    if (node.type === "contact") {
      items.push({ label: "ph:address-book Open contact", title: "Open this person's page", run: () => openContact(node.contact_id) });
    }
    if (!entry) {
      items.push({
        label: node.fx != null ? "ph:push-pin-slash Unpin" : "ph:push-pin Pin in place",
        title: node.fx != null ? "Let the layout move this note again" : "Keep this note where it is",
        run: () => gcTogglePin(node, s),
      });
    }
    const placing = [];
    placing.push({
      group: "map",
      label: selected ? "ph:selection-slash Remove from selection" : "ph:selection-plus Add to selection",
      title: "Selection acts on all its notes", description: "The selection bar acts on every note in it at once",
      run: () => {
        if (s.selected.has(node.id)) s.selected.delete(node.id);
        else s.selected.add(node.id);
        gcSelectionChanged(s);
        gcRequestDraw(s);
      },
    });
    placing.push({
      group: "map",
      label: "ph:eye-slash Hide on this map",
      title: "Hide this note on the map", description: "Take this note off the map for this visit",
      run: () => {
        s.hiddenIds.add(node.id);
        s.selected.delete(node.id);
        gcSelectionChanged(s);
        renderGraph();
      },
    });
    //: The map's own rows stand with Focus and Pin; Remind, Favourites and the bin stay last.
    const keep = items.findIndex((item) => item.group === "keep");
    items.splice(keep < 0 ? items.length : keep, 0, ...placing);
    //: Kept so no hover card opens beside its own note's menu (`gcHoverCardFrame`).
    s.noteMenu = openMenuAtPoint(items, "Note actions", clientX, clientY, document.getElementById("graph-box"));
    s.noteMenu?.classList.add("graph-node-menu");
  }

  //: **Link the selection to one note** (L-graph-29): choose the note, say how
  //: they connect once (the dialog a drag uses), and every selected note gets
  //: that link to it. Undoable as one step, like Link together.
  async function gcLinkSelectionToOne(s) {
    const nodes = gcSelectedNodes(s).filter((node) => Number.isInteger(node.id));
    if (!nodes.length) return toast("Select the notes to link first.");
    const target = await pickEntryDialog(`Link ${nounCount(nodes.length, "selected note")} to which note?`, new Set(nodes.map((node) => node.id)));
    if (!target) return;
    const fresh = nodes.filter((node) => node.id !== target.id && !s.adj.get(node.id)?.has(target.id));
    if (!fresh.length) return toast("Those notes are already linked to it.");
    const there = graphLinkEnd(target);
    const details = await askLinkDetails({ preview: nounCount(fresh.length, "note") }, there);
    if (!details) return; // cancelled: nothing is written
    const made = [];
    for (const node of fresh) {
      const body = JSON.stringify({ target_id: target.id, reason: details.reason, link_type: details.link_type });
      let ok = null;
      try {
        ok = await apiJson(`/entries/${node.id}/links`, { method: "POST", body });
      } catch {
        // counted below: a link that was not made is named in the toast, not skipped quietly
      }
      const linkId = ok?.links?.find((link) => link.entry_id === target.id)?.link_id;
      if (linkId != null) made.push({ from: node.id, to: target.id, linkId, reason: details.reason, linkType: details.link_type });
    }
    renderGraph();
    if (!made.length) return toast("Those notes could not be linked.", true, { action: ["Try again", () => gcLinkSelectionToOne(s)] });
    const words = nounCount(made.length, "link");
    const missed = fresh.length - made.length;
    const short = missed ? ` ${nounCount(missed, "note")} couldn't be linked.` : "";
    const action = pushUndo(`Linked ${words} to “${there.preview}”`, () => gcUnlinkPairs(made), () => gcRelinkPairs(made));
    offerUndo.shown(action, `Linked ${words} to “${there.preview}”.${short}`);
  }

  //: Remove and remake a set of links by note pair (INBOX 690). A remade link
  //: gets a new id, written back so the next undo or redo finds it.
  //: One that fails does not stop the rest, and is thrown at the end: nothing half done is said to be done.
  async function gcEachPair(pairs, send) {
    const failed = [];
    for (const pair of pairs) await send(pair).catch((error) => failed.push(error));
    renderGraph();
    if (failed.length) throw new Error(`${nounCount(failed.length, "link")} of ${pairs.length} could not be changed. ${failed[0].message}`);
  }

  //: `linkId` is null while the link is away, so a second try after a failure sends only what is left to do.
  async function gcUnlinkPairs(pairs) {
    const there = pairs.filter((pair) => pair.linkId != null);
    await gcEachPair(there, (pair) => api(`/entries/${pair.from}/links/${pair.linkId}`, { method: "DELETE" })
      .catch((error) => { if (error.status !== 404) throw error; })
      .then(() => { pair.linkId = null; }));
  }

  async function gcRelinkPairs(pairs) {
    await gcEachPair(pairs.filter((pair) => pair.linkId == null), (pair) => {
      const body = JSON.stringify({ target_id: pair.to, reason: pair.reason || null, link_type: pair.linkType || undefined, props: pair.props || undefined });
      return apiJson(`/entries/${pair.from}/links`, { method: "POST", body })
        .then((made) => { pair.linkId = pushLinkCreateUndo.idOf(made, pair.to); });
    });
  }

  //: **A theme change fades the map instead of snapping it** (L-graph-28, the
  //: owner: label grounds and node outlines "flash", "fade smoothly"). The old
  //: frame is copied to a sibling canvas before the tokens change and fades out
  //: over the app's own slow motion time (`--ui-slow`, 0 under reduced motion),
  //: while the real canvas already holds the new theme beneath it: the first
  //: frame shown is the old one whole and no frame is a mix drawn in the wrong
  //: theme. The Web Animations API is used because the theme switch holds
  //: `transition: none` on everything for two frames.
  function gcThemeGhost(s, ms) {
    const c = s.canvas;
    if (!c || !c.width || !c.offsetWidth || !(ms > 0) || GC.gcStill()) return;
    if (s.themeGhost) s.themeGhost.remove();
    const g = document.createElement("canvas");
    g.width = c.width;
    g.height = c.height;
    g.getContext("2d").drawImage(c, 0, 0);
    g.className = "graph-theme-ghost";
    g.setAttribute("aria-hidden", "true");
    Object.assign(g.style, { left: `${c.offsetLeft}px`, top: `${c.offsetTop}px`, width: `${c.offsetWidth}px`, height: `${c.offsetHeight}px` });
    c.after(g);
    s.themeGhost = g;
    const done = () => {
      g.remove();
      if (s.themeGhost === g) s.themeGhost = null;
    };
    if (g.animate) g.animate([{ opacity: 1 }, { opacity: 0 }], { duration: ms, easing: uiTiming("exit").easing }).onfinish = done;
    else done();
  }

  Object.assign(GC, { gcClearSelection, gcThemeGhost, gcDrawSelection, gcDrawLasso, gcDrawLassoOver, gcDrawTraceEnds, gcSelectedNodes, gcSelectionChanged, gcWireLasso, gcWireNodeMenu, gcWireSelectionDock, gcShowNodeMenu, gcShowGroundMenu });
})();
