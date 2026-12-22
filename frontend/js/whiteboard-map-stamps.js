// whiteboard-map-stamps.js: what a board item carries beside its words, out of
// whiteboard-map-more.js (the 800-line bar, L624): stamps, linked stickers, the
// affinity sort and a boundary round a lasso'd set.
//
// Loaded after whiteboard-map-more.js (`LAZY_MODULES.boards`); joins its
// `wbMapLazy` table, so callers keep one name.

(() => {
  // --- Stamps on board items ----------------------------------------------
  //
  //: The topic's reaction stamps (`WB_MAP_STAMPS`, `wbMapStampPatch`,
  //: whiteboard-map.js) on any other item the vote dots take: the same
  //: toggle per person, the same data (`stamps`, `stamped`), a row of chips
  //: under the item's bottom edge. A press on a chip is one Undo step.
  async function wbStampSet(entries, name, how) {
    const said = [];
    await wbRecordGesture(async () => {
      for (const e of entries) {
        const patch = wbMapStampPatch(e.item.data, name, how);
        if (!patch) continue;
        const data = { ...e.item.data };
        for (const key of ["stamps", "stamped"]) {
          if (patch[key]) data[key] = patch[key];
          else delete data[key];
        }
        e.item.data = data;
        said.push(patch.said);
      }
      if (said.length) await wbSaveMany(entries.map((e) => ({ kind: "object", item: e.item })));
    });
    wbScheduleRender();
    if (said.length) wbAnnounce(said[0]);
  }

  async function wbStampPress(id, name, how) {
    const item = (wbState.objects || []).find((o) => o.id === id);
    if (item && !wbIsLocked("object", item)) await wbStampSet([{ kind: "object", item }], name, how);
  }

  function wbStampPaint(el, d) {
    const held = WB_MAP_STAMPS.filter(([name]) => d.data?.stamps?.[name] > 0);
    let row = el.querySelector(":scope > .wb-stamps");
    if (!held.length) {
      row?.remove();
      return;
    }
    const mine = Array.isArray(d.data.stamped) ? d.data.stamped : [];
    const key = held.map(([name]) => `${name}${d.data.stamps[name]}${mine.includes(name) ? "m" : ""}`).join(",");
    if (!row) {
      row = document.createElement("div");
      row.className = "wb-stamps";
      //: A chip is a button on a draggable item: its presses stay its own.
      for (const type of ["pointerdown", "dblclick", "contextmenu"]) row.addEventListener(type, (event) => event.stopPropagation());
      el.appendChild(row);
    }
    if (row.dataset.key === key) return;
    row.dataset.key = key;
    row.replaceChildren(...held.map(([name, glyph, said]) => {
      const yours = mine.includes(name);
      const wrap = document.createElement("span");
      wrap.className = "wb-map-stamp-wrap";
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "wb-map-stamp";
      chip.dataset.stamp = name;
      chip.setAttribute("aria-pressed", String(yours));
      chip.title = `${said}: ${yours ? "press to take yours back" : "press to add yours"}`;
      chip.setAttribute("aria-label", `${said}, ${d.data.stamps[name]}${yours ? ", yours included" : ""}. ${yours ? "Press to take yours back." : "Press to add yours."}`);
      const icon = document.createElement("i");
      icon.className = `ph ph-${glyph}`;
      icon.setAttribute("aria-hidden", "true");
      chip.append(icon, String(d.data.stamps[name]));
      chip.addEventListener("click", () => wbStampPress(d.id, name, "toggle"));
      wrap.append(chip, kebabMenu([
        { label: "Remove one", title: "Takes one off the count", run: () => wbStampPress(d.id, name, "one") },
        { label: "Clear all", title: "Clear every count of this stamp", description: `Every count of this stamp; ${keysOr("undo", "Undo")} brings them back`, danger: true, run: () => wbStampPress(d.id, name, "all") },
      ], `${said} stamp options`));
      return wrap;
    }));
  }

  //: "React with a stamp": a menu of the six, applied to the whole selection.
  function wbStampMenu() {
    const targets = wbVoteTargets();
    if (!targets.length) return toast("Select a note, text box, picture or frame to react to.");
    const box = (wbInstances.query("#wb-html-layer .wb-object.wb-selected") || document.body).getBoundingClientRect();
    openMenuAtPoint(WB_MAP_STAMPS.map(([name, , said]) => makeMenuItem(said, `Add or take back your ${said.toLowerCase()} stamp`,
      () => wbStampSet(targets, name, "toggle"))), "Reaction stamps", box.left, box.bottom);
  }

  async function wbStampClear() {
    const held = (wbState.objects || []).filter((o) => !WB_MAP_KINDS.has(o.kind) && o.data?.stamps && !wbIsLocked("object", o));
    if (!held.length) return toast("No item on this board has a stamp.");
    await wbRecordGesture(async () => {
      for (const item of held) {
        const data = { ...item.data };
        delete data.stamps;
        delete data.stamped;
        item.data = data;
      }
      await wbSaveMany(held.map((item) => ({ kind: "object", item })));
    });
    wbScheduleRender();
    wbAnnounce(`Stamps cleared from ${nounCount(held.length, "item")}.`);
  }

  //: The chips in an SVG export: a small pill per stamp under the item (the
  //: live chip's glyph is a font, which an export lacks, so the words stand in).
  function wbStampSvg(obj) {
    let x = 0;
    return WB_MAP_STAMPS.filter(([name]) => obj.data?.stamps?.[name] > 0).map(([name, , said]) => {
      const text = `${said} ${obj.data.stamps[name]}`;
      const w = 12 + text.length * 6.5;
      const out = `<rect x="${x}" y="${obj.height + 4}" width="${w}" height="16" rx="8" fill="#eef1fb" stroke="#2f5bd3" />` +
        `<text x="${x + w / 2}" y="${obj.height + 12}" font-size="10" font-weight="600" text-anchor="middle" dominant-baseline="central" fill="#1d2433">${wbSvgEscape(text)}</text>`;
      x += w + 4;
      return out;
    }).join("");
  }


  // --- Linked stickers ------------------------------------------------------
  //
  //: MINDMAP_PLAN 14.4 (WHITEBOARD_PLAN decision 25 no longer holds for stickers):
  //: a placed icon follows by its `library_ref` (`icons/<name>`, which is also
  //: its `data.icon`) and an emoji by its glyph, since a duplicate drops the
  //: ref. An edit to the selected one is carried to every copy in one Undo step.
  function wbStickerKey(kind, item) {
    if (kind === "sketch") return wbSketchData(item)?.icon ? `icon:${wbSketchData(item).icon}` : null;
    if (kind === "object" && item?.kind === "text" && item.data?.sticker) return `emoji:${item.data.content}`;
    return null;
  }

  function wbStickerCopiesOf(key, state) {
    if (!key) return [];
    const out = [];
    for (const item of state.sketches || []) if (wbStickerKey("sketch", item) === key) out.push({ kind: "sketch", item });
    for (const item of state.objects || []) if (wbStickerKey("object", item) === key) out.push({ kind: "object", item });
    return out;
  }

  //: The selected sticker and every copy of it (itself included), or [].
  function wbStickerCopies() {
    if (wbMultiSelection.size > 1 || !wbSelectedItem) return [];
    const item = wbFindItem(wbSelectedItem.kind, wbSelectedItem.id);
    return wbStickerCopiesOf(wbStickerKey(wbSelectedItem.kind, item), wbState);
  }

  //: Make every copy look like the selected one: an icon's colour and opacity, an emoji's
  //: size and turn (kept about each copy's own centre).
  async function wbStickerMatch() {
    const copies = wbStickerCopies();
    const from = copies.find((e) => e.item.id === wbSelectedItem?.id && e.kind === wbSelectedItem?.kind);
    if (copies.length < 2 || !from) return toast("Select a placed icon or emoji that has copies first.");
    const others = copies.filter((e) => e !== from);
    await wbRecordGesture(async () => {
      for (const e of others) {
        if (e.kind === "sketch") {
          const data = wbSketchData(e.item) || {};
          const source = wbSketchData(from.item) || {};
          for (const key of ["fill", "color", "fillOpacity", "opacity"]) {
            if (source[key] === undefined) delete data[key];
            else data[key] = source[key];
          }
          e.item.data = JSON.stringify(data);
        } else {
          const cx = e.item.x + e.item.width / 2;
          const cy = e.item.y + e.item.height / 2;
          e.item.width = from.item.width;
          e.item.height = from.item.height;
          e.item.x = cx - from.item.width / 2;
          e.item.y = cy - from.item.height / 2;
          e.item.rotation = from.item.rotation ?? null;
        }
      }
      await wbSaveMany(others.map((e) => ({ kind: e.kind, item: e.item })));
    });
    wbScheduleRender();
    wbAnnounce(`${nounCount(others.length, "copy", "copies")} matched.`);
  }

  //: Swap a sticker for another everywhere it is placed. An emoji is a glyph; an
  //: icon is a path scaled to each copy, so the chosen icon's path is fitted into
  //: each copy's own box (centred, uniform) and keeps its colour and opacity.
  async function wbStickerSwap() {
    const copies = wbStickerCopies();
    if (!copies.length) return toast("Select a placed icon or emoji that has copies first.");
    const icons = copies[0].kind === "sketch";
    //: The picker resolves once it is open (`{close, panel}`), never with a choice: the pick comes
    //: through `onPick` (L-ui-modernisation-1377, Swap returned at once). One tab, the kind swapped.
    const choice = await new Promise((resolve) => {
      pickIconOrEmoji({
        anchor: document.querySelector('[aria-controls="wb-insert-menu"]'),
        title: icons ? "Swap this icon everywhere" : "Swap this emoji everywhere",
        modes: [icons ? "icon" : "emoji"],
        onPick: resolve,
      });
    });
    if (!choice?.value || (choice.kind === "icon") !== icons) return;
    let fresh = null;
    if (icons) {
      const d = (await wbLoadIcons())[choice.value];
      const to = d && wbPathBBox(d);
      if (!to || !(to.maxX > to.minX) || !(to.maxY > to.minY)) return toast("That icon is not in the library's set.", "info");
      fresh = { d, to };
    }
    await wbRecordGesture(async () => {
      for (const e of copies) {
        if (!icons) {
          e.item.data = { ...e.item.data, content: choice.value };
          continue;
        }
        const data = wbSketchData(e.item) || {};
        const from = wbPathBBox(data.d || "");
        if (!from) continue;
        const k = Math.min((from.maxX - from.minX) / (fresh.to.maxX - fresh.to.minX), (from.maxY - from.minY) / (fresh.to.maxY - fresh.to.minY));
        const cx = (from.minX + from.maxX) / 2;
        const cy = (from.minY + from.maxY) / 2;
        const nx = (fresh.to.minX + fresh.to.maxX) / 2;
        const ny = (fresh.to.minY + fresh.to.maxY) / 2;
        data.d = wbTransformPathD(fresh.d, { sx: k, sy: k, anchorX: nx, anchorY: ny, dx: cx - nx, dy: cy - ny });
        data.icon = choice.value;
        if (data.library_ref) data.library_ref = `icons/${choice.value}`;
        e.item.data = JSON.stringify(data);
      }
      await wbSaveMany(copies.map((e) => ({ kind: e.kind, item: e.item })));
    });
    wbScheduleRender();
    wbAnnounce(`${nounCount(copies.length, "copy", "copies")} swapped.`);
  }


  // --- The affinity sort ----------------------------------------------------
  //
  //: MINDMAP_PLAN Phase G: the selected stickies, grouped by theme by
  //: `/affinity` (a model's groups, else the words they share), each sticky
  //: shown with the notes that back its place. The person ticks the groups to
  //: keep (and may rename them); each ticked one becomes a frame with its
  //: stickies laid out inside it, all in one `wbRecordGesture`, so one Undo
  //: takes the lot back. Frames go to the right of the selection, which stays
  //: where it was for the groups left unticked.
  const WB_AFFINITY_GAP = 16;
  const WB_AFFINITY_HEAD = 44;

  function wbAffinityStickies() {
    const out = [];
    for (const key of wbMultiSelection) {
      const [kind, id] = key.split(":");
      const item = kind === "object" ? wbFindItem("object", Number(id)) : null;
      if (item && item.kind === "text" && wbIsSticky(item) && String(item.data?.content || "").trim()) out.push(item);
    }
    return out;
  }

  function wbAffinityDialog(got) {
    return new Promise((resolve) => {
      const overlay = document.createElement("div");
      overlay.className = "modal-overlay confirm-overlay";
      overlay.setAttribute("role", "dialog");
      overlay.setAttribute("aria-modal", "true");
      overlay.setAttribute("aria-label", "Group these stickies by theme");
      const card = document.createElement("div");
      card.className = "card modal-card confirm-card wb-affinity-card";
      const about = document.createElement("p");
      about.className = "confirm-text";
      about.textContent = got.source === "model"
        ? `${nounCount(got.count, "sticky", "stickies")} in ${nounCount(got.groups.length, "theme")}. Tick the ones to make into frames.`
        : `${nounCount(got.count, "sticky", "stickies")} grouped by the words they share${got.reason === "offline" ? " (no model is running)" : ""}. Tick the ones to make into frames.`;
      const list = document.createElement("div");
      list.className = "wb-affinity-list";
      const picks = got.groups.map((group) => {
        const box = document.createElement("section");
        box.className = "wb-affinity-group";
        const head = document.createElement("label");
        head.className = "setting-check wb-affinity-head";
        const tick = document.createElement("input");
        tick.type = "checkbox";
        tick.checked = group.name !== "Other";
        const name = document.createElement("input");
        name.type = "text";
        name.value = group.name;
        name.maxLength = 120;
        name.setAttribute("aria-label", `Frame name for ${group.name}`);
        const count = document.createElement("span");
        count.className = "wb-affinity-count";
        count.textContent = nounCount(group.items.length, "sticky", "stickies");
        head.append(tick, name, count);
        const items = document.createElement("ul");
        items.className = "wb-affinity-items";
        for (const item of group.items) {
          const li = document.createElement("li");
          const text = document.createElement("span");
          text.textContent = item.text;
          const backed = document.createElement("span");
          backed.className = "wb-affinity-backed";
          backed.textContent = item.notes.length ? `Backed by ${item.notes.map((n) => `"${n.title}"`).join(", ")}` : "No note backs this";
          li.append(text, backed);
          items.append(li);
        }
        box.append(head, items);
        list.append(box);
        return { group, tick, name };
      });
      const close = (chosen) => {
        document.removeEventListener("keydown", onKey, true);
        overlay.remove();
        resolve(chosen);
      };
      const onKey = (event) => {
        if (event.key === "Escape") {
          event.preventDefault();
          event.stopPropagation();
          close(null);
        }
      };
      const go = smallButton("Make frames", "Make a frame for each ticked theme", () => {
        const chosen = picks.filter((p) => p.tick.checked).map((p) => ({ name: p.name.value.trim() || p.group.name, items: p.group.items }));
        close(chosen.length ? chosen : null);
      }, false);
      const row = document.createElement("div");
      row.className = "row confirm-actions";
      row.append(smallButton("Cancel", "Cancel", () => close(null)), go);
      card.append(dialogHead("Group by theme", () => close(null)), about, list, row);
      overlay.append(card);
      wireBackdropClose(overlay, () => close(null));
      document.addEventListener("keydown", onKey, true);
      document.body.append(overlay);
      go.focus();
    });
  }

  async function wbAffinityRun() {
    const boardId = window.currentBoardId;
    const stickies = wbAffinityStickies();
    if (!boardId || stickies.length < 2) return toast("Select two or more stickies with words on them first.");
    wbAnnounce("Grouping the stickies by theme.");
    let got = null;
    try {
      got = await apiJson(`/whiteboard/boards/${boardId}/affinity`, { method: "POST", body: JSON.stringify({ ids: stickies.map((s) => s.id).slice(0, 60) }) });
    } catch (err) {
      return toast(err.message || "These stickies could not be grouped.", true);
    }
    const chosen = await wbAffinityDialog(got);
    if (!chosen || window.currentBoardId !== boardId) return;
    const byId = new Map(stickies.map((s) => [s.id, s]));
    const box = stickies.reduce((b, s) => ({ x: Math.max(b.x, s.x + s.width), y: Math.min(b.y, s.y) }), { x: -Infinity, y: Infinity });
    let left = box.x + 80;
    const frames = [];
    await wbRecordGesture(async () => {
      for (const group of chosen) {
        const members = group.items.map((i) => byId.get(i.id)).filter(Boolean);
        const cell = { w: Math.max(...members.map((m) => m.width)), h: Math.max(...members.map((m) => m.height)) };
        const cols = Math.min(4, Math.ceil(Math.sqrt(members.length)));
        const rows = Math.ceil(members.length / cols);
        const width = cols * (cell.w + WB_AFFINITY_GAP) + WB_AFFINITY_GAP;
        const height = WB_AFFINITY_HEAD + rows * (cell.h + WB_AFFINITY_GAP) + WB_AFFINITY_GAP;
        const frame = await wbCreateObject("frame", { content: group.name.slice(0, 120) }, Math.round(left), Math.round(box.y), width, height);
        if (!frame) continue;
        members.forEach((m, i) => {
          m.x = left + WB_AFFINITY_GAP + (i % cols) * (cell.w + WB_AFFINITY_GAP);
          m.y = box.y + WB_AFFINITY_HEAD + WB_AFFINITY_GAP + Math.floor(i / cols) * (cell.h + WB_AFFINITY_GAP);
        });
        await wbSaveMany(members.map((item) => ({ kind: "object", item })));
        left += width + 40;
        frames.push(frame);
      }
    });
    wbScheduleRender();
    //: They start right of the last sticky, which on a full screen is out of sight.
    if (frames.length) wbZoomToFit({ bounds: wbAffinityBounds(frames), refit: false });
    wbAnnounce(`${nounCount(frames.length, "frame")} made. ${keysOr("undo", "Undo")} takes them back.`);
  }

  function wbAffinityBounds(frames) {
    const minX = Math.min(...frames.map((f) => f.x)), minY = Math.min(...frames.map((f) => f.y));
    const maxX = Math.max(...frames.map((f) => f.x + f.width)), maxY = Math.max(...frames.map((f) => f.y + f.height));
    return { minX, minY, maxX, maxY, width: maxX - minX, height: maxY - minY };
  }


  // --- AI board actions (L-whiteboard-154) ----------------------------------
  //
  //: Three acts on what is selected. Two are a question put to the chat as a
  //: draft the person reads and sends (the way Translate does), so the text
  //: leaves the board only when they press Enter: summarise a frame, explain a
  //: link. The third, stickies to a mind map, is the affinity sort's groups
  //: written as an outline and built by `/whiteboard/maps/from-text`, so it
  //: needs no model of its own.
  const WB_AI_CHARS = 6000;

  function wbAiItemText(kind, item) {
    if (kind === "object") return String(item.data?.content || "").trim();
    if (kind === "node") return (typeof allEntries !== "undefined" ? allEntries : []).find((e) => e.id === item.entry_id && !e.is_private)?.content?.trim().slice(0, 300) || "";
    const parsed = wbSketchParsedData(item);
    return typeof parsed?.label === "string" ? parsed.label.trim() : "";
  }

  function wbAiFrame() {
    if (wbMultiSelection.size || wbSelectedItem?.kind !== "object") return null;
    const item = wbFindItem("object", wbSelectedItem.id);
    return item?.kind === "frame" ? item : null;
  }

  async function wbAiDraft(words) {
    if (!$("chat-input")) return toast("The chat isn't available right now.", "info");
    await switchTab("chat");
    setTimeout(() => {
      const box = $("chat-input");
      box.value = words;
      box.dispatchEvent(new Event("input", { bubbles: true }));
      box.focus();
    }, 80);
  }

  function wbAiSummariseFrame() {
    const frame = wbAiFrame();
    if (!frame) return toast("Select one frame first.", "info");
    const lines = wbFrameContents(frame, { withLocked: true }).map((key) => {
      const [kind, id] = key.split(":");
      return wbAiItemText(kind, wbFindItem(kind, Number(id)) || {});
    }).filter(Boolean);
    if (!lines.length) return toast("Nothing with words on it is inside this frame.", "info");
    const title = String(frame.data?.content || "").trim() || "this frame";
    const body = lines.map((l) => `- ${l.replace(/\s+/g, " ")}`).join("\n").slice(0, WB_AI_CHARS);
    return wbAiDraft(`Summarise what is in the frame "${title}" on my board in a few lines:\n\n${body}`);
  }

  function wbAiLinkTarget() {
    if (wbMultiSelection.size || !wbSelectedItem) return "";
    return wbItemLink(wbSelectedItem.kind, wbFindItem(wbSelectedItem.kind, wbSelectedItem.id) || {});
  }

  function wbAiExplainLink() {
    const link = wbAiLinkTarget();
    if (!link) return toast("Select one item with a link first.", "info");
    if (/^https?:\/\//i.test(link)) return askAboutPage(link, "");
    const entry = routeEntry(link);
    if (!entry) return toast("That link is to a page of this board, so there is nothing to explain.", "info");
    const words = String(entry.content || "").trim().slice(0, WB_AI_CHARS);
    return wbAiDraft(`Explain this note and why a board would link to it:\n\n${words}`);
  }

  //: The outline `/maps/from-text` reads: the board's name, a heading per theme, a bullet per sticky.
  function wbAiOutline(name, groups) {
    const out = [`# ${name}`];
    for (const g of groups) out.push("", `## ${g.name}`, ...g.items.map((i) => `- ${String(i.text).replace(/\s+/g, " ")}`));
    return out.join("\n");
  }

  async function wbAiStickiesToMap() {
    const boardId = window.currentBoardId;
    const stickies = wbAffinityStickies();
    if (!boardId || stickies.length < 2) return toast("Select two or more stickies with words on them first.");
    wbAnnounce("Making a mind map from the stickies.");
    try {
      const got = await apiJson(`/whiteboard/boards/${boardId}/affinity`, { method: "POST", body: JSON.stringify({ ids: stickies.map((s) => s.id).slice(0, 60) }) });
      const title = document.getElementById("wb-board-select")?.selectedOptions?.[0]?.dataset.title || "Board";
      const name = `${title} ideas`.slice(0, 100);
      const map = await apiJson("/whiteboard/maps/from-text", { method: "POST", body: JSON.stringify({ name, text: wbAiOutline(name, got.groups) }) });
      await openWhiteboardBoard(map.id);
      toast(voiceLine("done", `Made \u201c${map.title}\u201d`));
    } catch (err) {
      toast(err.message || voiceLine("failed", "make a mind map from those stickies"), true);
    }
  }


  // --- A boundary round a lasso'd set ---------------------------------------
  //
  //: MINDMAP_PLAN 12.2 item 1 (decision 19 extended): `boundary_set` on the
  //: first selected topic lists the ids; the shape is the union of those that
  //: are showing, so it follows them as they move or fold, and a deleted
  //: member just drops out. The same `boundary`, label, styles and removal.
  function wbBoundarySetBox(index, hidden, ids) {
    let box = null;
    for (const id of ids) {
      const node = index.byId.get(id);
      if (!node || hidden.has(id)) continue;
      const size = wbMapNodeSize(node);
      const r = { minX: node.x, minY: node.y, maxX: node.x + size.w, maxY: node.y + size.h };
      box = box
        ? { minX: Math.min(box.minX, r.minX), minY: Math.min(box.minY, r.minY), maxX: Math.max(box.maxX, r.maxX), maxY: Math.max(box.maxY, r.maxY) }
        : r;
    }
    return box;
  }

  //: The selected topics, lowest id first (the lead keeps the boundary).
  function wbBoundaryTargets() {
    if (!wbIsMap()) return [];
    const out = [];
    for (const key of wbMultiSelection) {
      const [kind, id] = key.split(":");
      const item = kind === "object" ? wbFindItem("object", Number(id)) : null;
      if (item && item.kind === "topic") out.push(item);
    }
    return out.sort((a, b) => a.id - b.id);
  }

  async function wbBoundaryDraw() {
    const topics = wbBoundaryTargets();
    if (topics.length < 2) return toast("Select two or more topics first.");
    await wbMapSetStructure(topics[0], { boundary: "rounded", boundary_set: topics.map((t) => t.id) },
      `Boundary drawn round ${nounCount(topics.length, "topic")}.`);
  }

  //: The file's whole surface, one object, so the shared scope gains one name rather than one per entry point.

  Object.assign(window.wbMapLazy, {
    boundaryTargets: wbBoundaryTargets,
    boundaryDraw: wbBoundaryDraw,
    stickerCopies: wbStickerCopies,
    stickerMatch: wbStickerMatch,
    stickerSwap: wbStickerSwap,
    affinitySort: wbAffinityRun,
    affinityTargets: wbAffinityStickies,
    aiSummariseFrame: wbAiSummariseFrame,
    aiExplainLink: wbAiExplainLink,
    aiLinkTarget: wbAiLinkTarget,
    aiFrame: wbAiFrame,
    aiStickiesToMap: wbAiStickiesToMap,
    paintStamps: wbStampPaint,
    stampMenu: wbStampMenu,
    clearStamps: wbStampClear,
    svgStamps: wbStampSvg,
    setBox: wbBoundarySetBox,
  });
})();

// Folded in whole from whiteboard-map-crosslink.js (L-general-111: the boards pack's request count); nothing below runs before this file loads.
(() => {
  // the recorded cross-link commands: turn one around, make it a branch, cut it.
  // Split out of whiteboard-map-record.js (LEDGER L624, the 800-line bar); loads right after it, wrapped, each command
  // bound once through `wbRecorded` (whiteboard-map.js); nothing here runs at load.
  //: Turn a cross-link around. The row's two ends swap, which is the whole of
  //: it: a cross-link is not stored on either topic, so nothing in the tree
  //: moves and nothing has to be tidied. The anchors swap with them, or a line
  //: turned around would leave from the edge its far end used to arrive at.
  //: One Undo step on the board's history (INBOX 898): the rows and the map's
  //: settings are compared before and after, whatever the act wrote.
  const wbMapReverseCrossLink = wbRecorded("wbMapReverseCrossLink",
  function wbMapReverseCrossLink(...args) {
    return wbMapReverseCrossLinkNow(...args);
  });

  async function wbMapReverseCrossLinkNow(sketchId) {
    const info = wbMapCrossLinkInfo(sketchId);
    if (!info) return;
    const data = {
      ...info.data,
      sourceId: info.data.targetId,
      targetId: info.data.sourceId,
      sourceKind: info.data.targetKind,
      targetKind: info.data.sourceKind,
      sourceAnchor: info.data.targetAnchor,
      targetAnchor: info.data.sourceAnchor,
    };
    const sketch = info.sketch;
    try {
      //: The whole row, not the one field: `PUT /sketches/{id}` takes a
      //: `WhiteboardSketchBase`, so a body of `{data}` alone is a 422 rather
      //: than a partial update.
      const saved = await apiJson(`/whiteboard/sketches/${sketchId}`, {
        method: "PUT",
        body: JSON.stringify({
          data: JSON.stringify(data), board_id: sketch.board_id,
          x: sketch.x, y: sketch.y, z: sketch.z, group_id: sketch.group_id ?? null,
        }),
      });
      Object.assign(info.sketch, saved);
    } catch (err) {
      toast(err.message || voiceLine("failed", "turn that cross-link around"), true);
      return;
    }
    renderWhiteboardNow();
    toast(voiceLine("done", "Turned the cross-link around"));
  }

  //: **A cross-link promoted to a branch** (§13c). The one action that teaches
  //: the difference between the map's two kinds of connection by undoing a
  //: choice the gesture made for you: `wbMapJoinByLink` decides between the two
  //: from whether the far end is already in the tree, which is invisible, so
  //: this is the way back for the case it guessed wrong. The far end moves
  //: under the near one, its own branch comes with it, and the cross-link row
  //: goes: keeping it would draw a dashed line over the branch it just became.
  //: One Undo step on the board's history (INBOX 898): the rows and the map's
  //: settings are compared before and after, whatever the act wrote.
  const wbMapCrossLinkToBranch = wbRecorded("wbMapCrossLinkToBranch",
  function wbMapCrossLinkToBranch(...args) {
    return wbMapCrossLinkToBranchNow(...args);
  });

  async function wbMapCrossLinkToBranchNow(sketchId) {
    const info = wbMapCrossLinkInfo(sketchId);
    if (!info) return;
    const { source, target, index } = info;
    const descendants = new Set(wbMapSubtree(index, target.id).map((o) => o.id));
    if (descendants.has(source.id)) {
      toast(`"${wbMapLabel(source)}" is already under "${wbMapLabel(target)}": turn the cross-link around first.`, "info");
      return;
    }
    if (!(await wbMapTransplant(target, source.id, false, { via: "link" }))) return;
    try {
      await apiJson(`/whiteboard/sketches/${sketchId}`, { method: "DELETE" });
      wbState.sketches = (wbState.sketches || []).filter((x) => x.id !== sketchId);
    } catch (err) {
      toast(err.message || "The branch was made, but the cross-link is still there.", true);
    }
    await wbRefreshMapState();
    renderWhiteboardNow();
  }

  //: Cut a cross-link: the row goes and neither topic is touched, which is the
  //: difference between this and cutting a branch (that one re-parents).
  //: One Undo step on the board's history (INBOX 898): the rows and the map's
  //: settings are compared before and after, whatever the act wrote.
  const wbMapCutCrossLink = wbRecorded("wbMapCutCrossLink",
  function wbMapCutCrossLink(...args) {
    return wbMapCutCrossLinkNow(...args);
  });

  async function wbMapCutCrossLinkNow(sketchId) {
    const info = wbMapCrossLinkInfo(sketchId);
    if (!info) return;
    try {
      await apiJson(`/whiteboard/sketches/${sketchId}`, { method: "DELETE" });
    } catch (err) {
      toast(err.message || voiceLine("failed", "cut that cross-link"), true);
      return;
    }
    wbState.sketches = (wbState.sketches || []).filter((x) => x.id !== sketchId);
    await wbRefreshMapState();
    renderWhiteboardNow();
    toast(voiceLine("done", "Cut the cross-link. Both topics kept their branches"));
  }
  Object.assign(window, { wbMapReverseCrossLink, wbMapCrossLinkToBranch, wbMapCutCrossLink });
})();

// Folded in whole from whiteboard-map-grammar.js (L-general-111: the boards pack's request count); nothing below runs before this file loads.
(() => {
  // grammar on a map topic's label (VC12), joined to `wbMapLazy`.
  // Split out of whiteboard-map-more.js (LEDGER L624, the 800-line bar); loads right after it.
  // --- Grammar on labels (VC12) --------------------------------------------
  //
  //: The documents' Harper worker (`docGrammarAsk`, documents-prose.js) takes
  //: any string, so a topic's label is asked once per distinct text and the
  //: answer is kept by text (a bounded map). Only agreement lints are kept: a
  //: label is a fragment, and Harper's capital-letter and sentence rules would
  //: flag nearly every one. The ask is made after a quiet pause and never
  //: while a pointer is down, so a drag, which repaints every frame, costs no
  //: lint call; the paint itself only reads the kept answers. A flagged label
  //: wears a double line and the topic menu offers each suggestion, applied
  //: through `wbMapSetNodeStyle` as one Undo step.
  const WB_GRAMMAR_QUIET_MS = 900;
  const WB_GRAMMAR_KEPT = 400;
  const WB_GRAMMAR_PER_PASS = 24;
  const wbGrammar = { found: new Map(), queue: new Set(), timer: 0, down: false, asks: 0 };
  //: A pan or zoom in progress (`wbMarkMoving`'s class, 180ms past the last step): a wheel zoom holds no pointer down,
  //: and each answer landing in it repainted labels (36ms of a 20-step zoom at 250 topics, 4x).
  wbGrammar.moving = () => Boolean(document.getElementById("wb-canvas-view")?.classList.contains("wb-moving"));
  document.addEventListener("pointerdown", () => { wbGrammar.down = true; }, true);
  document.addEventListener("pointerup", () => { wbGrammar.down = false; }, true);
  document.addEventListener("pointercancel", () => { wbGrammar.down = false; }, true);

  function wbGrammarAvailable() {
    //: documents-prose.js is in the `library` files this bundle starts with, so no guard.
    return docGrammarEnabled();
  }

  async function wbGrammarRun() {
    wbGrammar.timer = 0;
    if (wbGrammar.down) return wbGrammarSoon();
    if (wbGrammar.moving()) return wbGrammarSoon();
    if (!wbGrammarAvailable()) return wbGrammar.queue.clear();
    const texts = [...wbGrammar.queue].slice(0, WB_GRAMMAR_PER_PASS);
    for (const text of texts) wbGrammar.queue.delete(text);
    if (wbGrammar.found.size > WB_GRAMMAR_KEPT) wbGrammar.found.clear();
    for (const text of texts) {
      //: The board began to move mid-pass: the labels not yet asked go back and wait for it to rest (L-whiteboard-144).
      if (wbGrammar.moving()) {
        for (const later of texts.splice(texts.indexOf(text))) wbGrammar.queue.add(later);
        break;
      }
      wbGrammar.asks += 1;
      //: Harper's answer is kept at once and repainted; LanguageTool's replaces it when it joins.
      const keep = (lints) => {
        const hits = docGrammarFindings(lints, text).filter((f) => f.harperKind === "Agreement" && f.alternatives.length);
        wbGrammar.found.set(text, hits[0] || null);
      };
      const lints = await docGrammarAsk(text, (first) => { keep(first); wbGrammarRepaint(new Set([text])); }).catch(() => null);
      //: No answer (the worker is off or failed): leave the text unasked so the next check asks again.
      if (lints === null) continue;
      keep(lints);
    }
    wbGrammarRepaint(new Set(texts));
    if (wbGrammar.queue.size) wbGrammarSoon();
  }

  function wbGrammarSoon() {
    clearTimeout(wbGrammar.timer);
    wbGrammar.timer = setTimeout(wbGrammarRun, WB_GRAMMAR_QUIET_MS);
  }

  //: Wear (or drop) the mark on one drawn label from the kept answer; a text
  //: with no answer yet is queued, and nothing else is done here.
  //:
  //: **A label with no finding and no mark is not read** (L-mindmap-27). Each
  //: Harper answer repaints every drawn topic, and the label's lookup and its
  //: `isContentEditable` (a style read) cost the first pan frame of a
  //: 500-topic map 40 to 46ms. `_wbGrammarMark` says this node's label wears
  //: one; a node drawn afresh starts without it, and so does its label.
  function wbGrammarPaint(node, datum) {
    if (datum.kind !== "topic") return;
    const text = String(datum.data?.content || "").trim();
    const kept = text.length > 3 ? wbGrammar.found.get(text) : null;
    const el = kept || node._wbGrammarMark ? node.querySelector(".wb-map-text") : null;
    const hit = el && !el.isContentEditable ? wbGrammar.found.get(text) : null;
    if (hit) {
      el.dataset.grammar = hit.message;
      node._wbGrammarMark = true;
      return;
    }
    if (el?.dataset.grammar) delete el.dataset.grammar;
    node._wbGrammarMark = false;
    if (text.length > 3 && !wbGrammar.found.has(text) && wbGrammarAvailable()) {
      wbGrammar.queue.add(text);
      if (!wbGrammar.timer) wbGrammarSoon();
    }
  }

  //: `texts`: the labels just answered, so one answer repaints the topics that
  //: wear it, not all 500 (mapcpu: a 60ms zoom task at 4x). The objects are
  //: indexed once a pass; a `find` per label was 250,000 compares at 500.
  function wbGrammarRepaint(texts) {
    const byId = new Map((wbState.objects || []).map((o) => [String(o.id), o]));
    for (const el of wbInstances.queryAll(".wb-map-node")) {
      const datum = byId.get(el.dataset.id);
      if (!datum || (texts && !texts.has(String(datum.data?.content || "").trim()))) continue;
      wbGrammarPaint(el, datum);
    }
  }

  //: The menu rows for one topic: a suggestion each, "Use “has”" style.
  function wbGrammarFixes(node) {
    const text = String(node?.data?.content || "").trim();
    const hit = node?.kind === "topic" ? wbGrammar.found.get(text) : null;
    if (!hit) return [];
    return hit.alternatives.slice(0, 3).map((option) => ({
      label: option === "" ? `Remove “${hit.text}”` : `Use “${text.slice(0, hit.start) + option + text.slice(hit.end)}”`,
      title: hit.message,
      run: () => wbGrammarApply(node, hit, option),
    }));
  }

  async function wbGrammarApply(node, hit, option) {
    const live = (wbState.objects || []).find((o) => o.id === node.id) || node;
    const text = String(live.data?.content || "").trim();
    if (text.slice(hit.start, hit.end) !== hit.text) return toast("That label has changed since it was checked.", "info");
    await wbMapSetNodeStyle(live, { content: text.slice(0, hit.start) + option + text.slice(hit.end) });
    renderWhiteboardNow();
    wbAnnounce("Label corrected.");
  }
  Object.assign(wbMapLazy, { paintGrammar: wbGrammarPaint, grammarFixes: wbGrammarFixes, grammarState: wbGrammar });
})();
