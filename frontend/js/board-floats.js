// board-floats.js: what floats over an open board, kept off what is on it, and the offer to join a map's loose
// cards (L-whiteboard-8500). Fetched by the first render that needs it (`renderWhiteboard.parts.wbSyncFloats`).
(() => {
  const $ = (id) => document.getElementById(id);
  const GAP = 8;
  let bar = null;
  let timer = 0;
  let busy = null; // the join under way, `stop` once the board is about to change under it

  // --- Where a card may stand ----------------------------------------------------------------------------------

  const rectOf = (el) => el.getBoundingClientRect();
  const shown = (el) => { const r = rectOf(el); return r.width > 0 && r.height > 0 ? r : null; };
  const overlap = (a, b) => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left))
    * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));

  //: Everything a floating card must not cover: what is on the board, then the board's own bars.
  function inTheWay(but) {
    const items = [
      ...wbInstances.queryAll("#wb-html-layer > *"),
      ...wbInstances.queryAll(".sketch-group .sketch-path"),
    ].filter((el) => !/"type"\s*:\s*"link-/.test(el.__data__?.data || ""));
    const chrome = document.querySelectorAll("#library-view-whiteboard [data-panel-id], #wb-context, #wb-sidebar, "
      + ".wb-map-strip, .wb-map-legend, .wb-map-focus, .wb-map-brainstorm, .wb-map-proposal, #wb-navigator");
    return [...items, ...chrome].filter((el) => el !== but && !but.contains(el)).map(shown).filter(Boolean);
  }

  //: Down the window in eighths, from the bottom or from the middle.
  const FROM_BELOW = [1, 0, 0.875, 0.75, 0.625, 0.5, 0.375, 0.25, 0.125];
  const FROM_MIDDLE = [0.5, 1, 0, 0.75, 0.25, 0.875, 0.625, 0.375, 0.125];
  const ACROSS = { middle: 0.5, left: 0, right: 1 };
  //: The first free place in the order asked for; with none free, the one that covers least. A card already
  //: clear stays where it is, so a pan does not send it hopping.
  function stand(el, rows) {
    const size = shown(el);
    const host = el.offsetParent?.getBoundingClientRect();
    if (!size || !host) return;
    const free = wbVisibleCanvasRect();
    const w = size.width, h = size.height;
    const room = { x: free.right - free.left - w - GAP * 2, y: free.bottom - free.top - h - GAP * 2 };
    const ways = inTheWay(el);
    const at = (left, top) => ({ left, top, right: left + w, bottom: top + h });
    const under = (box, all) => all.reduce((sum, r) => sum + overlap(box, r), 0);
    //: A notice is up for a moment: it costs a place only when another is as good.
    const notices = [...document.querySelectorAll(".toast")].map(shown).filter(Boolean);
    const covers = (box) => under(box, ways) + under(box, notices) / 100;
    const places = [];
    for (const row of rows) {
      for (const across of Object.values(ACROSS)) {
        places.push(at(free.left + GAP + Math.max(0, room.x) * across, free.top + GAP + Math.max(0, room.y) * row));
      }
    }
    const now = el.dataset.stands ? places.find((p) => Math.abs(p.left - size.left) < 2 && Math.abs(p.top - size.top) < 2) : null;
    let best = null;
    for (const box of now ? [now, ...places] : places) {
      const cost = covers(box);
      if (!best || cost < best.cost) best = { box, cost };
      if (!cost) break;
    }
    el.dataset.stands = "1";
    el.style.left = `${Math.round(best.box.left - host.left)}px`;
    el.style.top = `${Math.round(best.box.top - host.top)}px`;
  }

  // --- Loose cards ---------------------------------------------------------------------------------------------

  const settled = (item) => !wbInstances.outbox.pending(item) && !item._creating && !(item.id < 0);
  const byPlace = (a, b) => a.y - b.y || a.x - b.x;

  //: The cards and lone topics nothing holds, in the order they are read. A loose topic with branches of its own
  //: is a second trunk, which a map may have; one put aside with the bar's ✕, or cut free by hand, is left alone.
  //: A card with a line to it is joined already, and a topic has no place for a card's comments or its lock.
  function loose() {
    const index = wbMapIndex();
    const alone = leftAlone();
    const lined = linked();
    const plain = (c) => !c.locked && !c.hidden && !c.comments?.length && !lined.has(c.id);
    const cards = (wbState.nodes || []).filter((c) => settled(c) && plain(c) && !alone.has(`card:${c.id}`)).sort(byPlace);
    const topics = lone(index).filter((t) => !alone.has(`topic:${t.id}`)).sort(byPlace);
    return { index, root: index.roots[0] || null, cards, topics };
  }

  //: The cards a line starts or ends at.
  function linked() {
    const ids = new Set();
    for (const sketch of wbState.sketches || []) {
      if (!/"type"\s*:\s*"link-/.test(sketch.data || "")) continue;
      const data = JSON.parse(sketch.data);
      if ((data.sourceKind || "node") === "node") ids.add(data.sourceId);
      if ((data.targetKind || "node") === "node") ids.add(data.targetId);
    }
    return ids;
  }

  const lone = (index) => index.roots.slice(1).filter((o) => settled(o) && !o.locked && !o.hidden && !index.childrenOf.has(o.id));
  const keysOf = (found) => [...found.cards.map((c) => `card:${c.id}`), ...found.topics.map((t) => `topic:${t.id}`)];
  const leftAlone = () => wbMapLeaveLoose.left(window.currentBoardId);

  const short = (words) => (words.length > 28 ? `${words.slice(0, 27).trimEnd()}…` : words);
  const nameOf = (found) => (found.root ? wbMapLabel(found.root) : wbBoardTitleForExport()) || "Untitled map";

  function saying({ cards, topics }) {
    const one = cards.length + topics.length === 1;
    if (!topics.length) return one ? "This card is not joined yet." : "These cards are not joined yet.";
    if (!cards.length) return one ? "This topic is not joined yet." : "These topics are not joined yet.";
    return "These cards and topics are not joined yet.";
  }

  // --- The bar -------------------------------------------------------------------------------------------------

  function build() {
    bar = document.createElement("div");
    bar.id = "wb-map-loose";
    bar.className = "wb-map-loose card glass";
    bar.setAttribute("role", "group");
    bar.setAttribute("aria-label", "Join what is loose");
    bar.hidden = true;
    const say = document.createElement("span");
    say.className = "wb-map-loose-say";
    const join = smallButton("Make them branches", "", () => joinAll(), false);
    join.id = "wb-map-loose-join";
    const add = smallButton("ph:plus Add a topic", "Add a topic. With a topic selected, Tab adds one under it.", addTopic);
    add.id = "wb-map-loose-add";
    add.setAttribute("aria-label", "Add a topic");
    const close = smallButton("ph:x", "Leave them as they are", dismiss);
    close.id = "wb-map-loose-close";
    bar.append(say, join, add, close);
    $("wb-map-templates").after(bar);
  }

  async function addTopic() {
    const { root } = loose();
    await wbMapAddChild(root ? root.id : null);
  }

  function dismiss() {
    const keys = keysOf(loose());
    wbMapLeaveLoose(window.currentBoardId, keys.length ? keys : ["bare"]);
    bar.hidden = true;
    if (keys.length) toast("Left as they are. “Make loose cards branches” in the command palette asks again.", "info");
    wbInstances.container()?.focus({ preventScroll: true });
  }

  //: Asked for by name: what was put aside is offered again, and the bar has the focus.
  function offer() {
    wbMapLeaveLoose.none(window.currentBoardId);
    syncBar();
    if (!bar || bar.hidden) return toast("Everything on this map is joined.", "info");
    return $("wb-map-loose-join").focus();
  }

  //: Every loose card and topic under the centre topic, one Undo for all of it. A note's card becomes the note's
  //: own topic: the note is untouched. With no topic yet, the map's name is the centre.
  async function joinAll() {
    const found = loose();
    if (busy || !(found.cards.length + found.topics.length)) return;
    let over = null;
    busy = { stop: false, done: new Promise((resolve) => { over = resolve; }) };
    const button = $("wb-map-loose-join");
    setBusy(button, true, "Joining");
    const name = nameOf(found);
    try {
      const count = await wbRecordGesture(() => join(found, name));
      if (!count) return;
      const what = nounCount(count, found.topics.length ? "topic" : "card");
      toastAction(`Joined ${what} to “${short(name)}”.`, "Undo", () => wbUndo());
    } catch (err) {
      toast(err.message || voiceLine("failed", "join those"), true);
    } finally {
      busy = null;
      over();
      setBusy(button, false);
      renderWhiteboardNow();
      syncBar();
    }
  }

  //: A free map is never tidied, so the new branches get their one place here: a column beside the centre, level
  //: with its middle, or under the branches it has. The gaps are the tidy's own.
  async function column(centre, topics) {
    const index = wbMapIndex();
    const fresh = new Set(topics.map((t) => t.id));
    const had = (index.childrenOf.get(centre.id) || []).filter((t) => !fresh.has(t.id));
    const size = wbMapNodeSize;
    const gap = wbMapGapBreadth();
    const tall = topics.reduce((sum, t) => sum + size(t).h + gap, -gap);
    const under = had.flatMap((t) => wbMapSubtree(index, t.id)).map((t) => t.y + size(t).h);
    const x = had.length ? Math.min(...had.map((t) => t.x)) : centre.x + size(centre).w + wbMapGapDepth();
    let y = had.length ? Math.max(...under) + gap : centre.y + size(centre).h / 2 - tall / 2;
    const moves = new Map();
    for (const topic of topics) {
      moves.set(wbMultiKey("object", topic.id), { kind: "object", id: topic.id, item: topic, x, y });
      y += size(topic).h + gap;
    }
    wbApplyBulkMove(moves, 0, 0);
    await wbSaveBulkMove(moves);
  }

  async function join({ root, cards, topics }, name) {
    const boardId = window.currentBoardId;
    const nodes = `/whiteboard/boards/${boardId}/nodes`;
    const send = (path, method, body) => apiJson(path, { method, body: JSON.stringify(body) });
    const free = wbMapLayout() === "free";
    let centre = root;
    if (!centre) {
      const boxes = cards.map((card) => wbItemBBox("node", card)).filter(Boolean);
      const middle = (low, high) => (Math.min(...boxes.map((b) => b[low])) + Math.max(...boxes.map((b) => b[high]))) / 2;
      const at = boxes.length ? { x: Math.round(middle("minX", "maxX") - WB_CARD_DEFAULT_SIZE.w), y: Math.round(middle("minY", "maxY")) } : {};
      centre = await send(nodes, "POST", { kind: "topic", text: name, ...at });
      wbState.objects.push(centre);
    }
    if (centre.data?.collapsed) {
      centre.data = { ...centre.data, collapsed: false };
      await wbSaveObject(centre);
    }
    if (topics.length) {
      const moves = topics.map((t) => ({ id: t.id, reparent: true, parent_id: centre.id }));
      for (let i = 0; i < moves.length; i += 400) await send(`${nodes}/move-many`, "PUT", { moves: moves.slice(i, i + 400) });
      for (const topic of topics) {
        topic.parent_id = centre.id;
        if (!topic.data?.pinned) continue;
        topic.data = { ...topic.data, pinned: false };
        await wbSaveObject(topic);
      }
    }
    const made = [];
    for (const card of cards) {
      if (busy.stop) break;
      const topic = await send(nodes, "POST", { kind: "note", ref_id: card.entry_id, parent_id: centre.id });
      wbState.objects.push(topic);
      await wbDeleteNode(card);
      if (wbState.nodes.includes(card)) {
        await wbDeleteObject(topic); // the card would not go (its own notice says so): not two of one note
        break;
      }
      made.push(topic);
    }
    await wbRefreshMapState(); // the notes' own names
    renderWhiteboardNow(); // and the topics' drawn sizes, which the layout reads
    if (free) await column(centre, [...topics, ...made]);
    else await wbMapTidyBranch(centre.id);
    renderWhiteboardNow();
    wbInstances.container()?.focus({ preventScroll: true });
    const view = wbVisibleCanvasRect();
    const out = [...wbInstances.queryAll("#wb-html-layer .wb-object")].map(shown).filter(Boolean)
      .some((r) => r.left < view.left || r.top < view.top || r.right > view.right || r.bottom > view.bottom);
    //: Selected so Tab goes on from it; not after a fit, which the selection's own buttons would pan off centre.
    if (out) wbZoomToFit();
    else selectWbItem("object", centre.id);
    return topics.length + made.length;
  }

  //: Before another board opens: the join stops after the card it is on, and what it did is one step on this board's Undo.
  function settle() {
    if (busy) busy.stop = true;
    return busy?.done;
  }

  function drawBar() {
    const host = $("library-view-whiteboard");
    const quiet = !wbIsMap() || host?.classList.contains("wb-viewing") || wbPresent || wbMapFocusState;
    const found = quiet ? null : loose();
    const any = Boolean(found) && found.cards.length + found.topics.length > 0;
    //: Lines or pictures and not one topic: the centred invitation would lie over them, so the bar has its button.
    const bare = Boolean(found) && !found.root && !wbState.nodes.length && wbBoardHolds() > 0 && !leftAlone().has("bare");
    if (!any && !bare) {
      if (bar && !busy) bar.hidden = true;
      return;
    }
    if (!bar) build();
    const [say, join, add] = bar.children;
    say.textContent = bare ? "This map has no topics yet." : saying(found);
    const one = !bare && found.cards.length + found.topics.length === 1;
    const name = nameOf(found);
    setLabel(join, `ph:tree-structure ${one ? "Make it a branch of" : "Make them branches of"} “${short(name)}”`);
    join.title = found.root || bare ? "" : `Adds “${name}” as the centre topic`;
    join.hidden = bare;
    add.classList.toggle("ghost", !bare);
    setLabel(add, bare ? "ph:plus Add the first topic" : "ph:plus Add a topic");
    add.setAttribute("aria-label", bare ? "Add the first topic" : "Add a topic");
    add.classList.toggle("wb-map-loose-small", !bare);
    bar.hidden = false;
  }

  const wbBoardHolds = () => (wbState.nodes?.length || 0) + (wbState.sketches?.length || 0) + (wbState.objects?.length || 0);

  //: The two cards that were drawn in one fixed place, and the bar. Bottom first for the bar, over the tools it goes with.
  function place() {
    if (bar && !bar.hidden) stand(bar, FROM_BELOW);
    const offer = $("wb-map-templates");
    if (offer && !offer.hidden) stand(offer, [0, ...FROM_BELOW]);
    const card = document.querySelector("#wb-empty-hint .wb-empty-hint-inner");
    const beside = Boolean(card) && wbBoardHolds() > 0;
    card?.classList.toggle("wb-hint-beside", beside);
    if (!card) return;
    card.querySelector(".empty-title").textContent = beside ? "First steps" : "An empty board";
    if (beside && shown(card)) stand(card, FROM_MIDDLE);
    else if (!beside) {
      delete card.dataset.stands;
      card.style.removeProperty("left");
      card.style.removeProperty("top");
    }
  }

  function syncBar() {
    clearTimeout(timer);
    if (busy || $("library-view-whiteboard")?.offsetParent === null) return;
    wbZoom.on("end.floats", soon); // a pan or a zoom brings other things under it; asked again, it is the same listener
    drawBar();
    place();
  }

  //: A render comes several times in one gesture; the bar answers once it is over.
  function soon() {
    clearTimeout(timer);
    timer = setTimeout(syncBar, 120);
  }

  onViewportResize({ write: soon }); // the one resize phase (prefs.js)
  window.wbFloats = { offer, settle, soon };
})();
