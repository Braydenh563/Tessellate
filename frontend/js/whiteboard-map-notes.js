(() => {
  // whiteboard-map-notes.js: map note topics, the note behind a topic and folding.
  // Moved out of whiteboard-map.js whole (L286) and wrapped: only what other files call goes on `window`; nothing here runs at load.
  //: A note node's text, read from the notebook (never the clipped list row) and put
  //: in the box; until it arrives the box is read-only so nothing typed is lost.
  wbMapOpenNote.load = async (state, box) => {
    box.readOnly = true;
    box.placeholder = "Loading the note…";
    try {
      const entry = await apiJson(`/entries/${state.entryId}`);
      if (wbMapNoteState !== state) return;
      if (entry.is_private) throw new Error("Private note: open it in Notes to read or edit it.");
      box.value = String(entry.content || "");
      state.before = box.value;
      state.loaded = true;
      box.readOnly = false;
      box.placeholder = "";
    } catch (err) {
      state.panel.remove();
      document.removeEventListener("pointerdown", state.outside, true);
      wbMapNoteState = null;
      toast(err.message || "That note could not be opened here.", true);
    }
  };

  //: The one save of a note's words from a board, over the text whose hash is `base`.
  function wbPutNoteText(id, content, base) {
    return apiJson(`/entries/${id}`, { method: "PUT", body: JSON.stringify({ content, base_hash: base }) });
  }

  //: A note's text written from a board goes only over the text it was read as (`wrote`), so
  //: a step or panel from before a link rename or another window's edit never puts old words
  //: back. `{ was, now }` as stored, or null when the note was left.
  async function wbWriteNoteText(entryId, content, wrote) {
    const current = await apiJson(`/entries/${entryId}`);
    if (wrote !== undefined && current.content !== wrote) {
      toastAction("That note has changed since, so it was left as it is.", "Replace it", () => wbPutNoteText(entryId, content).then(() => refreshEntries([entryId])));
      return null;
    }
    const saved = await wbPutNoteText(entryId, content, current.content_hash);
    return { was: current.content, now: saved.content };
  }
  wbMapOpenNote.write = wbWriteNoteText;

  //: A card's words saved over the text its editor opened on (`opened`, its note). A newer
  //: text asks: "mine" saves over it, "theirs" shows it, "Not now" keeps the typed words.
  //: `{ was, now }` when saved, `{ now }` for theirs, `{ held }` (the newer text) for Not now.
  async function wbSaveCardText(opened, id, text) {
    try {
      const saved = await wbPutNoteText(id, text, opened.content_hash);
      return { was: opened.content, now: saved.content };
    } catch (error) {
      if (!isEditConflict(error)) throw error;
      const { current } = error.detail;
      const answer = await editConflictPrompt({ noun: "note", mine: text, theirs: current.content || "" });
      if (answer === "mine") return wbSaveCardText(current, id, text);
      return answer === "theirs" ? { now: current.content } : { held: current.content };
    }
  }
  wbMapOpenNote.saveCard = wbSaveCardText;

  //: A board history step that puts a note's words back.
  wbMapOpenNote.unstep = async (entry, to) => {
    const done = await wbWriteNoteText(entry.entryId, entry.content, entry.wrote);
    if (done) to.push({ action: "note", entryId: entry.entryId, content: done.was, wrote: done.now });
    await refreshEntries([entry.entryId]);
  };

  //: Save a note node's text to the notebook: one Undo step on the notebook's
  //: history, the cards refreshed, and the map's labels re-read so the node
  //: carries the note's new first line.
  wbMapOpenNote.save = async (entryId, before, after) => {
    //: On the board's own history, where Ctrl+Z is read while a board is open.
    const write = async (content, wrote) => {
      const done = await wbWriteNoteText(entryId, content, wrote);
      if (!done) return null;
      await refreshEntries([entryId]);
      await wbRefreshMapState();
      renderWhiteboardNow();
      return done;
    };
    try {
      const done = await write(after, before);
      if (!done) return;
      wbPushCall("Edited a note from the map", () => write(done.was, done.now), () => write(done.now, done.was));
      wbAnnounce("Note saved.");
    } catch (err) {
      toast(err.message || "That note could not be saved.", true);
    }
  };

  function wbMapCloseNote({ restoreFocus = false } = {}) {
    const state = wbMapNoteState;
    if (!state) return;
    wbMapNoteState = null;
    document.removeEventListener("pointerdown", state.outside, true);
    const value = state.panel.querySelector("textarea")?.value ?? state.before;
    state.panel.remove();
    if (state.anchor.classList.contains("wb-map-note")) state.anchor.setAttribute("aria-expanded", "false");
    const node = (wbState.objects || []).find((o) => o.id === state.id);
    const next = value.trim();
    if (state.entryId != null) {
      //: A note's own text keeps its spacing; an emptied one is left (a note is not deleted from here).
      if (node && state.loaded && value !== state.before && value.trim()) wbMapOpenNote.save(state.entryId, state.before, value);
    } else if (node && next !== state.before.trim()) {
      wbMapSetNodeStyle(node, { note: next || null }).then(() => {
        renderWhiteboardNow();
        wbAnnounce(next ? "Note saved." : "Note removed.");
      });
    }
    if (restoreFocus) {
      const mark = wbInstances.query(`.wb-object[data-id="${state.id}"] .wb-map-note`);
      if (mark && !mark.hidden) mark.focus({ preventScroll: true });
      else wbInstances.container()?.focus({ preventScroll: true });
    }
  }

  //: Makes a topic a task, takes the box away (`null`), or ticks it. Through
  //: `wbMapSetNodeStyle` for its one undo step and its save, then a render,
  //: because the counts on every topic above this one change with it.
  async function wbMapSetTask(node, value) {
    if (!node) return;
    await wbMapSetNodeStyle(node, { task: value });
    renderWhiteboardNow();
    wbAnnounce(
      value === "done" ? "Done." : value === "open" ? "A task, not done yet." : "No longer a task."
    );
  }

  function wbMapToggleTaskDone(id) {
    const node = (wbState.objects || []).find((o) => o.id === id);
    const task = node?.data?.task;
    if (task !== "open" && task !== "done") return;
    wbMapSetTask(node, task === "done" ? "open" : "done");
  }

  //: What the node edit strip sets, drawn on the node (§12.1 item 2).
  //:
  //: Split out of `wbPaintMapNode` rather than inlined into it because the
  //: strip changes one node at a time and a full render is the wrong price for
  //: a bold toggle: `wbMapSetNodeStyle` calls this directly for the node it
  //: just changed, and the render calls it for every node, and both get the
  //: same result by construction rather than by two lists of properties being
  //: kept in step.
  //: The calm look's own paint (`[data-look="calm"]`): on each topic, so a copy of one (the drag layer, an export, a
  //: preview) carries it; `data-sized` is a box somebody drew, which its words fill.
  function wbPaintMapNodeLook(node, d) {
    if (wbMapLevelLooks.calm()) node.dataset.look = "calm";
    else delete node.dataset.look;
    node.toggleAttribute("data-sized", Boolean(d.data?.sized || d.data?.image));
  }

  function wbPaintMapNodeStyle(node, d) {
    //: The map's theme underneath the node's own choices (§13e): this is the
    //: one place a topic's look is turned into classes and attributes, so it is
    //: the one place the theme has to be resolved for a topic to inherit it.
    const data = wbMapThemedData(d);
    wbPaintMapNodeLook(node, d);
    node.classList.toggle("wb-map-bold", Boolean(data.bold));
    node.classList.toggle("wb-map-italic", Boolean(data.italic));
    //: A core idea (MINDMAP_PLAN.md item 177). A class rather than a data
    //: attribute because it is not one of a set of exclusive values the way the
    //: shape and the alignment are: it is on or it is off, and it composes with
    //: whichever shape the node is wearing.
    node.classList.toggle("wb-map-core", Boolean(data.core));
    //: The shape is a data attribute rather than four classes for the same
    //: reason `align` is: they are exclusive, and a class per value is a class
    //: somebody forgets to remove. The stylesheet holds the four looks; an
    //: unset shape is the rounded card this map has always drawn.
    //: The rounded pin is drawn as itself, unlike every other pin: a core
    //: topic with no shape is the ellipse (the stylesheet's
    //: `:not([data-shape])`), so "Rounded" chosen on one has to say so.
    const shape = wbMapDrawn(data, "shape") || (data.shape === WB_MAP_APP_DEFAULT_PINS.shape ? "rounded" : undefined);
    if (shape) node.dataset.shape = shape;
    else delete node.dataset.shape;
    //: The bar down the node's leading edge (MINDMAP_PLAN.md item 177), an
    //: attribute for the same reason the shape is: three exclusive values, and
    //: an unset one is the solid bar every map has always drawn.
    const spine = wbMapDrawn(data, "spine");
    if (spine) node.dataset.spine = spine;
    else delete node.dataset.spine;
    //: Its effect (MINDMAP_PLAN §14.4): its own, else its level's; `none` is
    //: one topic kept plain on a level that has one, drawn as no attribute.
    if (data.effect === "shadow" || data.effect === "glow") node.dataset.effect = data.effect;
    else delete node.dataset.effect;
    //: A downward tree's siblings sit in a row, so the far-zoom + hangs under
    //: the topic instead of on its left over the sibling (L360). A two-sided
    //: map's centre hangs its pair under too: beside it they lay over the
    //: left-hand branches' own (L-whiteboard-9600).
    const under = d.parent_id == null ? ["tree-down", "org", "tree-both"] : ["tree-down", "org"];
    const downward = under.includes(wbMapLayout());
    if (downward) node.dataset.flow = "down";
    else delete node.dataset.flow;
    const align = wbMapDrawn(data, "align");
    if (align) node.dataset.align = align;
    else delete node.dataset.align;
    //: A task (decision 15): its box, and a done task's label struck through.
    //: Read off the node's own data, never the theme's: a task is content.
    const task = d.data?.task === "open" || d.data?.task === "done" ? d.data.task : null;
    node.classList.toggle("wb-map-task-done", task === "done");
    const box = wbMapCache.part(node, "task", Boolean(task));
    if (box) {
      box.hidden = !task;
      if (task) {
        box.setAttribute("aria-checked", String(task === "done"));
        box.title = task === "done" ? "Done: press to mark it not done" : "Press to mark it done";
        box.setAttribute("aria-label", appendPlainText.taskName(task === "done", wbMapLabel(d)));
        const glyph = box.querySelector("i");
        if (glyph) glyph.className = task === "done" ? "ph ph-check-square" : "ph ph-square";
      }
    }
    //: Its markers (decision 34): content, read off the node's own data.
    const markers = wbMapCache.part(node, "markers", Boolean(wbMapMarkerWords(wbMapMarkerParts(d.data || {}))));
    if (markers) wbMapPaintMarkers(markers, d.data || {});
    // Px through CSSOM, which is what a text box's own `font_size` already
    // does (`renderWbObjects`): the value is per node and arbitrary, so it
    // cannot be a token, and the stylesheet's own `var(--text-md)` is the
    // default this replaces only when there is something to replace it with.
    if (data.font_size) node.style.fontSize = `${data.font_size}px`;
    else node.style.removeProperty("font-size");

    //: A hand-resized topic's height, as a floor (see `wbMapStartResizeDrag`).
    //: The width needs nothing here: `renderWbObjects` already writes every
    //: object's own `width`, and a map node is the one kind whose *height* it
    //: deliberately leaves to the text.
    if (data.sized && d.height) node.style.minHeight = `${d.height}px`;
    else node.style.removeProperty("min-height");

    {
      // A topic wears what it was given; a reference node falls back to the
      // icon for its kind, which is what says "this is a note, not a topic".
      //: **A star before the label on a core idea** (INBOX 201, the fourth of the
      //: four ways: shape, weight, size and a glyph). It is the icon element the
      //: node already has rather than a fifth child, so a core node that was
      //: given an icon of its own keeps that one: an explicit choice beats a
      //: mark, the same rule bold already follows against core's own weight.
      const core = Boolean(data.core) && !WB_MAP_REFERENCE_KINDS.has(d.kind);
      const chosen = data.icon || (core ? "star" : (WB_MAP_REFERENCE_KINDS.has(d.kind) ? null : ""));
      const name = chosen || (WB_MAP_REFERENCE_KINDS.has(d.kind)
        ? (WB_MAP_ICONS[d.kind] || WB_MAP_ICONS.topic).replace(/^ph-/, "")
        : "");
      const icon = wbMapCache.part(node, "icon", Boolean(name));
      if (icon) {
      icon.hidden = !name;
      //: **An emoji is drawn as text** (MINDMAP_PLAN.md decision 45): one slot,
      //: a Phosphor name or one emoji, told apart by the name's own pattern.
      if (name && !WB_MAP_ICON_NAME.test(name)) {
        icon.className = "wb-map-node-icon wb-map-node-emoji";
        if (icon.textContent !== name) icon.textContent = name;
      } else {
        if (icon.textContent) icon.textContent = "";
        icon.className = name ? `ph ph-${name} wb-map-node-icon` : "wb-map-node-icon";
      }
      }
    }

    //: The picture, and the node shape that goes with it (§12.1 item 2's
    //: fourth). `data-body` rather than a class for the same reason `shape` and
    //: `align` are attributes: it is one of a set of exclusive body layouts, and
    //: the absence of the attribute is the label-only node this map has always
    //: drawn. The stylesheet turns the body from a row into a column on it, so a
    //: picture node is a second node *shape*, not a label with a thumbnail
    //: wedged in beside it.
    const url = typeof data.image === "string" ? data.image : "";
    const picture = wbMapCache.part(node, "picture", Boolean(url));
    if (picture) {
      picture.hidden = !url;
      if (url) {
        // `mediaSrc`, never the raw url: media is served behind the unlock, so
        // the token has to ride on the query string exactly as it does for a
        // board image and a note's own attachment.
        const src = mediaSrc(url);
        if (picture.getAttribute("src") !== src) picture.setAttribute("src", src);
        node.dataset.body = "picture";
      } else {
        picture.removeAttribute("src");
        delete node.dataset.body;
      }
    }

    wbMapPaintExtras(node, d.data || {});
    wbMapLazy.paintAudio(node, d.data || {});
    wbMapLazy.paintGrammar(node, d);
    //: A note (decision 18): read off the topic's own data, never the theme's.
    const note = typeof d.data?.note === "string" ? d.data.note.trim() : "";
    const noteMark = wbMapCache.part(node, "note", Boolean(note));
    if (noteMark) {
      noteMark.hidden = !note;
      if (note) {
        noteMark.title = `Note: ${noteNamePlain(note, 80)}`;
        noteMark.setAttribute("aria-label", "Open the note behind this topic");
        noteMark.ariaLabel += `: ${wbMapLabel(d)}`;
      }
    }
    wbMapPaintLinkMark(node, data, d);
  }

  function wbMapPaintLinkMark(node, data, d) {
    const href = typeof data.link === "string" ? data.link : "";
    const link = wbMapCache.part(node, "link", Boolean(href));
    if (link) {
      link.hidden = !href;
      if (href) {
        const app = href.startsWith("#/");
        link.title = `Open ${app ? appAddressLabel(href) : href}`;
        link.setAttribute("aria-label", app ? "Open what this topic links to" : "Open the page this topic links to");
        link.ariaLabel += `: ${wbMapLabel(d)}`;
      }
    }
  }

  //: The three schemes a topic's link may have, checked again at the click.
  //:
  //: The schema validator (`_safe_link_scheme`) refuses anything else on the
  //: way in, so this is the second of two doors, and it is here because a value
  //: stored before that validator existed, or written by a tool that talks to
  //: the database another way, would otherwise reach `window.open` unexamined.
  //: CLAUDE.md's own rule for the map's delete policy says it plainly: a rule
  //: enforced at one of two doors is not a rule.
  const WB_MAP_LINK_SCHEMES = /^(https?:\/\/|mailto:)/i;

  function wbMapOpenLink(d) {
    const href = d.data?.link;
    if (href && routeEntry(href)) return wbItemLink.open(href);
    if (!href || !WB_MAP_LINK_SCHEMES.test(String(href).trim())) {
      toast("That topic's link is not a web address.", "info");
      return;
    }
    window.open(String(href).trim(), "_blank", "noopener,noreferrer");
  }

  //: How small a topic may be dragged. Narrower than this is a box too small to
  //: hold the grip that is resizing it, which is a node you cannot get back.
  const WB_MAP_NODE_MIN_W = 72;
  const WB_MAP_NODE_MIN_H = 40;
  //: The least height the server stores for an object (`WhiteboardObjectBase.height`
  //: is `ge=20`). Below the drag's own floor on purpose: a one-line topic in a
  //: small face is drawn shorter than 40, and the reset that records that height
  //: must not be refused for it (INBOX 716).
  const WB_MAP_HEIGHT_FLOOR = 20;

  //: **A topic's own resize**, from pointerdown to drop.
  //:
  //: **It writes width and height and never x or y.** The map's layout owns the
  //: positions (§12.0: auto-arrange is a command, so a hand-placed node stays
  //: put), so a resize that also moved the node would fight the thing that put
  //: it there. The siblings make room at the next tidy, not during the drag,
  //: which is the same bargain every other edit on a map makes.
  //:
  //: **The height is a floor, not a ceiling.** A map node is deliberately
  //: `height: auto` (`objectHeight`): its own text decides how tall it is, so a
  //: long topic can never be sliced by `overflow`. Writing the dragged height as
  //: `height` would take that guarantee away the first time somebody dragged a
  //: node shorter than its own words. `min-height` keeps both promises: the node
  //: is as tall as it was asked to be, or as tall as its text, whichever is
  //: more, and `wbMapNodeSize` reads the answer off the DOM either way.
  //:
  //: `data.sized` is what says a person chose these numbers. Every topic is
  //: created with a width and a height already (`WB_MAP_NODE_W`/`_H`), so the
  //: stored values cannot say by themselves whether anybody meant them, and a
  //: `min-height` applied to every node on every map would pin the whole map to
  //: a default that was only ever a starting guess.
  function wbMapStartResizeDrag(grip, event, d) {
    const node = grip.closest(".wb-object");
    if (!node) return;
    const container = wbInstances.container();
    const k = container ? d3.zoomTransform(container).k : 1;
    const startX = event.clientX;
    const startY = event.clientY;
    const startW = d.width || WB_MAP_NODE_W;
    // The *drawn* height, not the stored one: an unresized node's stored height
    // is the creation default and its real height is whatever its text needs,
    // so starting from the stored number would jump the node on the first pixel.
    const startH = node.offsetHeight || d.height || WB_MAP_NODE_H;
    const before = WB_KIND_INFO.object.payload(d);
    // Collected once, before the drag: the two ends of an edge move with the
    // box, so the lines have to be redrawn per frame or they detach from the
    // node being resized, which is INBOX 42's report in a different gesture.
    const edges = wbMapEdgesFor(d.id);
    let width = startW;
    let height = startH;
    //: **Shift scales the words with the box** (INBOX 610), by the width's
    //: ratio, inside the same bounds the four named sizes sit in. Read on every
    //: move, so pressing or letting go of Shift mid-drag does what it says.
    //: The size the words are *drawn* at, which is the topic's own, else its
    //: level's or the map theme's (the render pass writes it inline), else the
    //: stylesheet's. Starting from the default instead cleared the inline size
    //: on the first pixel of the drag, so a topic of 17px dropped to 13.6px
    //: while it was resized and snapped back on release (measured 2026-10-18).
    const startInline = node.style.fontSize;
    const startFont = d.data?.font_size || parseFloat(startInline) || parseFloat(getComputedStyle(node).fontSize) || WB_MAP_TEXT_DEFAULT;
    let font = startFont;
    grip.setPointerCapture?.(event.pointerId);
    const move = (moveEvent) => {
      width = Math.max(WB_MAP_NODE_MIN_W, startW + (moveEvent.clientX - startX) / k);
      //: A calm topic is one line of words, under the floor: the first pixel of a drag must not make it jump.
      height = Math.max(Math.min(WB_MAP_NODE_MIN_H, startH), startH + (moveEvent.clientY - startY) / k);
      width = Math.round(width);
      height = Math.round(height);
      font = moveEvent.shiftKey
        ? Math.round(Math.min(WB_MAP_TEXT_MAX, Math.max(WB_MAP_TEXT_MIN, startFont * (width / startW))))
        : startFont;
      node.style.fontSize = font === startFont ? startInline : `${font}px`;
      node.style.width = `${width}px`;
      node.style.minHeight = `${height}px`;
      d.width = width;
      d.height = height;
      //: This gesture is the one thing that changes a node's measured box
      //: without a render, so it drops that node's cached size itself; without
      //: this the edges would follow the size the node had when the grip was
      //: taken hold of. See `wbMapNodeSize`.
      wbForgetMapNodeSize(d.id);
      wbUpdateMapEdges(edges);
    };
    const done = async () => {
      grip.removeEventListener("pointermove", move);
      grip.removeEventListener("pointerup", done);
      grip.removeEventListener("pointercancel", done);
      if (width === startW && height === startH) return;
      // One write for both halves: `wbMapSetNodeStyle` saves the whole object,
      // and `width`/`height` are already on it.
      // `undo: false`: the size was already live on `d`, so the helper's own
      // snapshot would hold the new size; `before` below is the true one.
      await wbMapSetNodeStyle(d, font === startFont ? { sized: true } : { sized: true, font_size: font }, { undo: false });
      wbPushUndo({ action: "move", kind: "object", id: d.id, before });
      wbScheduleRender();
    };
    grip.addEventListener("pointermove", move);
    grip.addEventListener("pointerup", done);
    grip.addEventListener("pointercancel", done);
  }

  //: The file's surface: what other files call (L286).
  Object.assign(window, { wbMapCloseNote, wbMapSetTask, wbMapToggleTaskDone, wbPaintMapNodeStyle, WB_MAP_LINK_SCHEMES, wbMapOpenLink, WB_MAP_HEIGHT_FLOOR, wbMapStartResizeDrag });
})();

// Folded in whole from whiteboard-map-ribbons.js (L-general-111: the boards pack's request count); nothing below runs before this file loads.
(() => {
  // a map branch drawn as a filled ribbon, its weights and arrowheads, and the cubic
  // sampling under it. Split out of whiteboard-map-edges.js (LEDGER L624, the 800-line bar); loads right after it,
  // wrapped; nothing here runs at load.
  //: **A branch is a shape, not a line** (INBOX 180: "can you give the direction
  //: connectors a better and more modern professional look??", after 177 asked
  //: for Coggle's refined thick branches).
  //:
  //: Coggle's branches are not strokes: each one is a filled ribbon, wide where
  //: it leaves the parent and narrow where it reaches the child, which is what
  //: makes a map read as a tree growing outwards rather than as a diagram of
  //: boxes joined by wires. It also carries the direction the earlier report
  //: asked for without an arrowhead on every line: thick end to thin end says
  //: which way the branch runs, at every zoom, with nothing extra drawn.
  //:
  //: Sampled rather than solved: the offset curve of a cubic is not itself a
  //: cubic, so the honest way to draw one is to walk the curve, take the normal
  //: at each step, and push out by half the width wanted there. Twenty-four
  //: steps is smooth at every zoom this canvas allows (the curve is at most a
  //: few hundred units across and the error between samples is well under a
  //: pixel at 4x), and the whole ribbon is one closed path either way.
  //:
  //: Only the default curve is drawn this way. An edge explicitly set to
  //: straight, elbow or dashed through the link ring keeps its stroke: a dash
  //: is a property of a stroke and has no meaning on a fill, and a person who
  //: chose a plain line asked for a plain line.
  const WB_MAP_RIBBON_STEPS = 24;
  const WB_MAP_RIBBON_WIDE = 6.5;
  const WB_MAP_RIBBON_THIN = 2;
  //: The calm look's ends, trunk to twig (L-mindmap-8500): each level starts
  //: near the width the one above it ended at, so the whole branch is one taper.
  const WB_MAP_RIBBON_CALM = Object.freeze({ main: [9, 3.6], rest: [4.6, 1.9], twig: [2.8, 1.4] });

  //: **Per-branch thickness** (MINDMAP_PLAN.md item 177, "connection line
  //: styles: per-branch thickness, dash and arrowhead"). A multiplier rather
  //: than a width, because the same value has to scale two different drawings:
  //: the ribbon, whose two ends are 6.5 and 2 units apart, and the stroke the
  //: other three line shapes keep, which is 3px in the stylesheet. A number of
  //: pixels would have to be written twice and would drift.
  //:
  //: Three steps and not a slider: a map's lines are read against each other, so
  //: what matters is that one branch is heavier than its neighbour, and a
  //: continuum of widths nobody can tell apart is a control that only makes
  //: maps inconsistent. Medium is stored as nothing at all, like every other
  //: default this strip writes.
  const WB_MAP_EDGE_WEIGHTS = { thin: 0.55, thick: 1.7 };

  function wbMapEdgeWeight(child) {
    return WB_MAP_EDGE_WEIGHTS[wbMapThemedData(child).edge_width] || 1;
  }

  //: Whether *this* line ends in an arrowhead.
  //:
  //: The default differs by drawing, which is why this is a function and not a
  //: boolean field: a ribbon carries its direction in the taper and gets no
  //: head (a marker on a closed outline would be placed at the end of the
  //: outline, back at the parent), while a plain stroke has no taper and has
  //: had a head since the branch-direction report. `edge_arrow` overrides
  //: whichever default applies, so the strip's toggle can add a head to a
  //: ribbon and take one off a straight line.
  function wbMapEdgeHasArrow(child) {
    const themed = wbMapThemedData(child);
    if (themed.edge_arrow === "on") return true;
    if (themed.edge_arrow === "off") return false;
    //: A style somebody picked is drawn as its small drawing shows it: no head.
    return !themed.edge_line && !wbMapEdgeIsRibbon(child);
  }

  //: **Which of the six styles a line is drawn in** (L-mindmap-8501). Unsaid,
  //: the curve tapers and the elbow and straight lines are even, as every map
  //: made before the styles draws them; `edge_dashed` is those maps' own word.
  function wbMapEdgeLine(child) {
    const themed = wbMapThemedData(child);
    const own = child.data || {};
    if (own.edge_dashed && !own.edge_line) return "dashed";
    if (themed.edge_line) return themed.edge_line;
    if (themed.edge_dashed) return "dashed";
    return wbMapEdgeStyle(child) === "curve" ? "tapered" : "even";
  }

  //: A drawn line as points: the path strings `wbMapEdgePathD` writes, whose
  //: only letters are M, L, Q and C.
  function wbMapLinePoints(d) {
    const out = [];
    for (const [, letter, rest] of d.matchAll(/([MLQC])([^MLQC]*)/g)) {
      const n = rest.match(/-?[\d.]+(?:e-?\d+)?/g).map(Number);
      const last = out[out.length - 1];
      if (letter === "M" || letter === "L") {
        for (let i = 0; i + 1 < n.length; i += 2) out.push([n[i], n[i + 1]]);
        continue;
      }
      const [c0, c1, end] = letter === "C" ? [[n[0], n[1]], [n[2], n[3]], [n[4], n[5]]]
        : [[(last[0] + 2 * n[0]) / 3, (last[1] + 2 * n[1]) / 3], [(n[2] + 2 * n[0]) / 3, (n[3] + 2 * n[1]) / 3], [n[2], n[3]]];
      const at = ([x, y]) => ({ x, y });
      const steps = letter === "C" ? 24 : 6;
      for (let i = 1; i <= steps; i += 1) {
        const p = wbMapCubicAt(i / steps, at(last), at(c0), at(c1), at(end));
        out.push([p.x, p.y]);
      }
    }
    return out.filter((p, i) => !i || Math.hypot(p[0] - out[i - 1][0], p[1] - out[i - 1][1]) > 0.01);
  }

  //: The points pushed out by `half(t)`, t the share of the length walked. A
  //: corner is mitred, so the two sides of an elbow stay parallel round it.
  function wbMapLineOffset(points, half) {
    const lengths = [0];
    for (let i = 1; i < points.length; i += 1) {
      lengths.push(lengths[i - 1] + Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]));
    }
    const total = lengths[lengths.length - 1] || 1;
    const normal = (a, b) => {
      const length = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      return [-(b[1] - a[1]) / length, (b[0] - a[0]) / length];
    };
    return points.map((p, i) => {
      const n0 = normal(points[Math.max(0, i - 1)], points[Math.max(1, i)] || p);
      const n1 = i + 1 < points.length ? normal(p, points[i + 1]) : n0;
      const bend = Math.max(0.35, (1 + n0[0] * n1[0] + n0[1] * n1[1]) / 2);
      const by = half(lengths[i] / total) / bend / 2;
      return [p[0] + (n0[0] + n1[0]) * by, p[1] + (n0[1] + n1[1]) * by];
    });
  }

  const wbMapPoint = (p) => `${wbMapTenth(p[0])} ${wbMapTenth(p[1])}`;
  const wbMapPolyline = (points) => `M${points.map(wbMapPoint).join("L")}`;

  //: Two thin lines side by side, along whatever shape the line has.
  function wbMapDoubleD(d, weight) {
    const points = wbMapLinePoints(d);
    return [1, -1].map((side) => wbMapPolyline(wbMapLineOffset(points, () => side * 2.2 * weight))).join("");
  }

  //: A pen's line: two passes that wander a little off the true one and meet it
  //: at both ends. The wander comes from the topic's id, never from chance, so a
  //: line looks the same on every render, in every export and while dragged.
  function wbMapHandD(d, seed) {
    const points = wbMapLinePoints(d);
    const run = points.reduce((sum, p, i) => sum + (i ? Math.hypot(p[0] - points[i - 1][0], p[1] - points[i - 1][1]) : 0), 0);
    const waves = Math.max(2, Math.round(run / 34));
    const pass = (n) => {
      const noise = (i) => {
        const v = Math.sin((seed + 1) * 12.9898 + (i + n * 41) * 78.233) * 43758.5453;
        return (v - Math.floor(v)) * 2 - 1;
      };
      const wander = (t) => {
        const at = t * waves;
        const i = Math.floor(at);
        const f = at - i;
        const ease = f * f * (3 - 2 * f);
        return (noise(i) * (1 - ease) + noise(i + 1) * ease) * 2.4 * Math.min(1, t * 8, (1 - t) * 8);
      };
      const dense = [];
      points.forEach((p, i) => {
        const q = points[i - 1];
        const cuts = q ? Math.ceil(Math.hypot(p[0] - q[0], p[1] - q[1]) / 9) : 0;
        for (let k = 1; k < cuts; k += 1) dense.push([q[0] + (p[0] - q[0]) * k / cuts, q[1] + (p[1] - q[1]) * k / cuts]);
        dense.push(p);
      });
      const moved = wbMapLineOffset(dense, wander);
      return `M${wbMapPoint(moved[0])}${wbMapSmoothThrough(moved, wbMapPoint)}`;
    };
    return pass(0) + pass(1);
  }

  //: The visible path of one line: `line` is its centre, as `wbMapEdgePathD` gives it.
  function wbMapEdgeDrawnD(parent, child, layout, line) {
    const style = wbMapEdgeLine(child);
    if (style === "tapered") return wbMapRibbonD(parent, child, layout, line);
    if (style === "double") return wbMapDoubleD(line, wbMapEdgeWeight(child));
    return style === "hand" ? wbMapHandD(line, Number(child.id) || 0) : line;
  }

  //: Which step of the taper a line is: a main branch, what grows from it, or a twig.
  const wbMapEdgeStep = (child) => (child._cross ? "twig" : wbMapLevelOf(child) === 1 ? "main" : wbMapCache.twigs.has(child.id) ? "twig" : "rest");

  function wbMapCubicAt(t, p0, c0, c1, p1) {
    const u = 1 - t;
    const x = u * u * u * p0.x + 3 * u * u * t * c0.x + 3 * u * t * t * c1.x + t * t * t * p1.x;
    const y = u * u * u * p0.y + 3 * u * u * t * c0.y + 3 * u * t * t * c1.y + t * t * t * p1.y;
    //: The derivative, for the normal. Taken analytically because a difference
    //: between two samples is wrong at exactly the two places it matters most,
    //: the ends, where there is no sample on one side.
    const dx = 3 * u * u * (c0.x - p0.x) + 6 * u * t * (c1.x - c0.x) + 3 * t * t * (p1.x - c1.x);
    const dy = 3 * u * u * (c0.y - p0.y) + 6 * u * t * (c1.y - c0.y) + 3 * t * t * (p1.y - c1.y);
    return { x, y, dx, dy };
  }

  function wbMapRibbonD(parent, child, layout, line = "") {
    const a = wbMapEdgeAnchors(parent, child, layout);
    //: The same four points the stroked curve is drawn from, waypoint and all
    //: (`wbMapEdgeCubic`): a ribbon that ignored the bend would be the default
    //: line shape on this map quietly refusing the control, which is the one
    //: way a feature can be "built" and do nothing on most of a map.
    const { p0, c0, c1, p1 } = wbMapEdgeCubic(a, child);
    const weight = wbMapEdgeWeight(child);
    //: An arrowhead on a ribbon is part of the ribbon, not a marker: the shape
    //: is closed, so a `marker-end` would be placed at the end of the outline,
    //: which is back at the parent. The body therefore stops short and the last
    //: sixth of the run becomes a barb and a tip, which is also the only way the
    //: head can taper out of a shape whose width is already varying.
    const arrow = wbMapEdgeHasArrow(child);
    const bodyEnd = arrow ? 0.84 : 1;
    const left = [];
    const right = [];
    const [wideEnd, thinEnd] = !wbMapLevelLooks.calm() ? [WB_MAP_RIBBON_WIDE, WB_MAP_RIBBON_THIN]
      : WB_MAP_RIBBON_CALM[wbMapEdgeStep(child)];
    const halfAt = (t) => weight * (thinEnd + (wideEnd - thinEnd) * (1 - t) * Math.sqrt(1 - t)) / 2;
    if (wbMapEdgeStyle(child) !== "curve") {
      const points = wbMapLinePoints(line || wbMapEdgePathD(parent, child, layout));
      const back = wbMapLineOffset(points, (t) => -halfAt(t)).reverse();
      const end = points[points.length - 1];
      const from = points[points.length - 2] || end;
      const head = !arrow ? "" : wbMapArrowTip(from, end, Math.max(halfAt(1) * 2.4, 3.4 * weight));
      return `${wbMapPolyline(wbMapLineOffset(points, halfAt))}${head}L${back.map(wbMapPoint).join("L")}Z`;
    }
    //: More samples on a longer branch (INBOX 609): one per 40 units of chord
    //: past the 24 a short branch has always had, so the spline below is never
    //: asked to bridge a long stretch of a changing width on two points.
    const steps = Math.min(96, Math.max(WB_MAP_RIBBON_STEPS, Math.ceil(Math.hypot(p1.x - p0.x, p1.y - p0.y) / 40)));
    for (let i = 0; i <= steps; i += 1) {
      //: Eased rather than linear, so the branch keeps its weight for the first
      //: part of its run and tapers over the second, which is how a real branch
      //: (and Coggle's) looks; a straight ramp reads as a wedge.
      const t = (i / steps) * bodyEnd;
      const point = wbMapCubicAt(t, p0, c0, c1, p1);
      const length = Math.hypot(point.dx, point.dy) || 1;
      const nx = -point.dy / length;
      const ny = point.dx / length;
      const half = halfAt(t);
      left.push([point.x + nx * half, point.y + ny * half]);
      right.push([point.x - nx * half, point.y - ny * half]);
    }
    let tip = null;
    if (arrow) {
      const barb = wbMapCubicAt(bodyEnd, p0, c0, c1, p1);
      const length = Math.hypot(barb.dx, barb.dy) || 1;
      const nx = -barb.dy / length;
      const ny = barb.dx / length;
      // Wide enough to read as a head against the body it grew out of, and
      // scaled with the branch so a thin line does not get a fat point.
      const wide = Math.max(halfAt(bodyEnd) * 2.4, 3.4 * weight);
      left.push([barb.x + nx * wide, barb.y + ny * wide]);
      right.push([barb.x - nx * wide, barb.y - ny * wide]);
      const end = wbMapCubicAt(1, p0, c0, c1, p1);
      tip = [end.x, end.y];
    }
    const at = (pt) => `${wbMapTenth(pt[0])} ${wbMapTenth(pt[1])}`;
    const forward = `M${at(left[0])}${wbMapSmoothThrough(left, at)}`;
    const point = tip ? `L${at(tip)}` : "";
    right.reverse();
    const back = `L${at(right[0])}${wbMapSmoothThrough(right, at)}`;
    return `${forward}${point}${back}Z`;
  }

  //: The barbs and tip of a ribbon with corners, its head turned to its last run.
  function wbMapArrowTip(from, end, wide) {
    const length = Math.hypot(end[0] - from[0], end[1] - from[1]) || 1;
    const [ux, uy] = [(end[0] - from[0]) / length, (end[1] - from[1]) / length];
    const [bx, by] = [end[0] - ux * wide * 2, end[1] - uy * wide * 2];
    return [0, 1, 2].map((i) => `L${wbMapPoint(i === 1 ? end : [bx - uy * wide * (1 - i), by + ux * wide * (1 - i)])}`).join("");
  }

  //: **Each side of a ribbon is a curve, not a polyline** (INBOX 609: "on
  //: longer mind map links, I can actually see the hard bends in the line and
  //: it isnt a smooth curve"). The sides used to be the samples joined by `L`,
  //: which is smooth while a segment is a few pixels long and shows every
  //: corner once a branch runs a thousand units and the view zooms in: the
  //: sweep (`bm1005-curve.js`) measured 4.5 to 8 degrees of turn inside one
  //: unit of outline, at every sample, on four long branches.
  //:
  //: A Catmull-Rom spline through the same samples, written as one cubic per
  //: span: each span's two controls sit a sixth of the way along the chord
  //: between its neighbours, so the tangent is shared at every sample and the
  //: outline has no corner anywhere along a side (only the three it means to
  //: have: the parent end, the barb and the tip). The ends reflect their
  //: neighbour rather than repeat themselves, so the first and last spans keep
  //: their slope instead of flattening into the node.
  //: **A number to a tenth, as `${Math.round(v * 10) / 10}` writes it, from
  //: integers** (L-mindmap-25). A long ribbon is about 600 numbers, and
  //: printing the rounded double was half of `wbMapRibbonD`: the drop of a
  //: linked branch draws 300 cross-links and 150 lines through it. The two
  //: agree on every value, NaN and -0 included (`tests/test_map_ribbon_tenth.py`).
  function wbMapTenth(v) {
    const r = Math.round(v * 10);
    if (!(r % 10)) return String(r / 10);
    const a = r < 0 ? -r : r;
    return `${r < 0 ? "-" : ""}${(a - (a % 10)) / 10}.${a % 10}`;
  }

  //: The two controls are written into one pair each, not a new pair per span.
  function wbMapSmoothThrough(points, at) {
    const n = points.length;
    const c1 = [0, 0];
    const c2 = [0, 0];
    let d = "";
    for (let i = 0; i + 1 < n; i += 1) {
      const p1 = points[i];
      const p2 = points[i + 1];
      const p0 = i > 0 ? points[i - 1] : [2 * p1[0] - p2[0], 2 * p1[1] - p2[1]];
      const p3 = i + 2 < n ? points[i + 2] : [2 * p2[0] - p1[0], 2 * p2[1] - p1[1]];
      c1[0] = p1[0] + (p2[0] - p0[0]) / 6;
      c1[1] = p1[1] + (p2[1] - p0[1]) / 6;
      c2[0] = p2[0] - (p3[0] - p1[0]) / 6;
      c2[1] = p2[1] - (p3[1] - p1[1]) / 6;
      d += `C${at(c1)} ${at(c2)} ${at(p2)}`;
    }
    return d;
  }

  //: Which of the two drawings this edge gets. One place, because the render,
  //: the per-frame drag update and the class that styles it all have to agree:
  //: a ribbon painted with a stroke rule is a blob, and a stroke painted with a
  //: fill rule is invisible.
  function wbMapEdgeIsRibbon(child) {
    return wbMapEdgeLine(child) === "tapered";
  }
  wbMapRibbonD.drawn = wbMapEdgeDrawnD;
  wbMapRibbonD.line = wbMapEdgeLine;
  wbMapRibbonD.step = wbMapEdgeStep;
  Object.assign(window, { wbMapEdgeWeight, wbMapEdgeHasArrow, wbMapCubicAt, wbMapRibbonD, wbMapEdgeIsRibbon });
})();
