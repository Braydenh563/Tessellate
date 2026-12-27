// Tessellate: the graph canvas, the hover card and clicks (graph-canvas.js and its siblings).
//
// The hover card and its tooltip, what a click on a node does, and the drop target.

(() => {
  const GC = window.GraphCanvasKit;
  const { gcDotR, gcCat, gcEl, gcIsNote, gcKeyboardId, gcLabelText, gcRequestDraw, gcSelectionChanged, gcTab } = GC;

  //: The word "entity" explains nothing on its own, and it is the label on a
  //: switch, a legend entry and a node. INBOX 183, the owner: "idk what entities
  //: are". One sentence, written once here, given in all three places.
  const GC_ENTITY_CATEGORY = "Entity";

  const GC_ENTITY_HELP =
    "An entity is a person, place or thing Atlas found named across your notes, " +
    "joined to every note that mentions it. Click it for its page";

  //: **A note's hover card** (INBOX 1300 C11, the owner: "I wanna be able to
  //: hover over and click graph nodes and see their values and dates etc").
  //: What the card says, worked out apart from the DOM so it is tested in
  //: node: the title, the category, the facts (dates, links, views, length),
  //: the note's properties and its tags. `day` and `ago` format a date, so a
  //: test passes its own clock. A node that is not a note says what it is.
  function gcHoverCardFacts(node, entry, day, ago) {
    const card = { title: node.title || node.preview || "Untitled", sub: node.category || "", facts: [], props: [], tags: "", note: "" };
    const kinds = {
      entity: GC_ENTITY_HELP,
      document: "A document your notes are attached to",
      map: "A mind map, joined to the notes on it",
      tag: "A tag, joined to the notes that carry it",
      attachment: "A file on the note it is joined to",
      goal: "A goal, joined to what it points to",
      reminder: "A reminder, joined to what it is about",
      bookmark: "A bookmark, joined to what uses it",
      recording: "A recording, joined to what holds it",
      unresolved: "No note has this name yet. Click to write it",
      board: "A whiteboard, joined to the notes on it",
      whiteboard: "A whiteboard, joined to the notes on it",
    };
    if (node.type === "contact" || node.type === "trait") return graphPeople.card(node, card);
    if (kinds[node.type]) {
      card.note = kinds[node.type];
      return card;
    }
    if (node.created_at) card.facts.push(["Created", day(node.created_at)]);
    //: A person's last edit (`edited_at`), never `updated_at`, which the
    //: app's own writes (filing, a view count) also move.
    if (node.edited_at) card.facts.push(["Edited", ago(node.edited_at)]);
    const links = node._links || 0;
    card.facts.push(["Links", links ? String(links) : "None"]);
    card.facts.push(["Views", node.access_count ? String(node.access_count) : "Not opened yet"]);
    if (node.words) card.facts.push(["Words", String(node.words)]);
    if (entry?.holds) card.facts.push(["Holds", entry.holds]);
    for (const [key, values] of Object.entries((entry && entry.properties) || {}).slice(0, 5)) {
      const shown = (values || []).filter(Boolean).map(wikiLinks.name);
      if (shown.length) card.props.push([key, shown.join(", ")]);
    }
    card.tags = (node.tags || []).slice(0, 6);
    return card;
  }

  //: **Show details on hover** (the owner: "toggle on and off and/or close the
  //: mini details panels"): the Display switch `graph-hovercard`, on by default;
  //: off, neither the pointer's card nor the keyboard's shows.
  function gcHoverCardOn(s) {
    const box = s.size === "full" ? gcEl("graph-card-on") : null;
    return box ? box.checked : prefs.get("graph-card-on", null) !== "0";
  }

  //: **The hover bridge** (the owner, 2026-12-13: "I keep trying to move my
  //: mouse over the popup ... it keeps dissappearing, I think my mouse hover
  //: still registers things behind it"). The card takes the pointer, so the map
  //: under it is not hit-tested; the pointer on it keeps it. Off the note and
  //: off the card, it lingers this long and then hides, so leaving both closes it.
  const GC_CARD_LINGER_MS = 200;

  //: How long a note crossed on the way from the card's note to the card (the
  //: safe triangle, `gcCardWedge`) may sit under a pointer that has stopped
  //: before it takes the card: a pass over it keeps the card, a rest on it wins.
  const GC_CARD_GRACE_MS = 200;

  //: Whether `(px, py)` lies between the dot's centre `(ax, ay)` and the card's
  //: box `c` (left, top, right, bottom), in the hull of the two: the ray from
  //: the dot through the point meets the box, and the point is not past it.
  function gcCardWedge(ax, ay, px, py, c) {
    const d = [px - ax, py - ay];
    const lo = [c.left - ax, c.top - ay];
    const hi = [c.right - ax, c.bottom - ay];
    let near = -Infinity;
    let far = Infinity;
    for (let i = 0; i < 2; i++) {
      if (Math.abs(d[i]) < 1e-9) {
        if (lo[i] > 0 || hi[i] < 0) return false;
        continue;
      }
      const a = lo[i] / d[i];
      const b = hi[i] / d[i];
      near = Math.max(near, Math.min(a, b));
      far = Math.min(far, Math.max(a, b));
    }
    return near <= far && far >= 1;
  }

  //: Whether the shown card stays though the pointer is not on its note: the
  //: pointer is on the card; or over empty map inside the box of dot and card
  //: (`gcCardBridge`), at any pace; or over another note on the way to the card
  //: (`gcCardWedge`) and still moving. The keyboard's note takes over otherwise.
  function gcCardHold(s, card, now) {
    if (card._over) return true;
    if (s.hoveredId == null) return gcKeyboardId(s) == null && gcCardBridge(s, card);
    const node = s.byId && s.byId.get(card._for);
    const p = s._ptr;
    if (!node || !p || card._ax == null || now - (s._ptrAt || 0) >= GC_CARD_GRACE_MS) return false;
    const t = s.transform;
    const rect = s.canvas.getBoundingClientRect();
    const box = { left: card._ax, top: card._ay, right: card._ax + (card._w || 0), bottom: card._ay + (card._h || 0) };
    if (!gcCardWedge(node.x * t.k + t.x, node.y * t.k + t.y, p[0] - rect.left, p[1] - rect.top, box)) return false;
    //: One frame when the grace runs out, so a pointer that stopped on the
    //: crossed note gets that note's card.
    clearTimeout(s._holdTimer);
    s._holdTimer = setTimeout(() => gcRequestDraw.own(s), GC_CARD_GRACE_MS - (now - s._ptrAt) + 1);
    return true;
  }

  //: A tag on the card is a press that lights the notes carrying it on the map,
  //: as a property value in the note's popup does. Never focusable: the card is
  //: a tooltip, and the keyboard reaches the same tags in the popup.
  function gcCardTagChip(tag, s) {
    const tagChip = chip(`#${tag}`, "graph-hovercard-tag", (event) => {
      event.stopPropagation();
      const want = String(tag).toLowerCase();
      graphHighlightIds = new Set((s.nodes || []).filter((n) => (n.tags || []).some((t) => String(t).toLowerCase() === want)).map((n) => n.id));
      applyGraphHighlight();
      toast(`${nounCount(graphHighlightIds.size, "note")} tagged #${tag}, lit on the map.`, "info");
    });
    tagChip.tabIndex = -1;
    tagChip.title = `Light the notes tagged #${tag}`;
    return tagChip;
  }

  //: Whether the pointer is inside the one box that holds the shown card's dot
  //: and the card (screen pixels over the map), so it can walk across the gap.
  function gcCardBridge(s, card) {
    const p = s._ptr;
    const node = s.byId && s.byId.get(card._for);
    if (!p || !node || card._ax == null) return false;
    const t = s.transform;
    const r = gcDotR(node, s) * t.k;
    const sx = node.x * t.k + t.x;
    const sy = node.y * t.k + t.y;
    const rect = s.canvas.getBoundingClientRect();
    const x = p[0] - rect.left;
    const y = p[1] - rect.top;
    const w = card._w || 0;
    const h = card._h || 0;
    return x >= Math.min(sx - r, card._ax) && x <= Math.max(sx + r, card._ax + w) && y >= Math.min(sy - r, card._ay) && y <= Math.max(sy + r, card._ay + h);
  }

  //: Hide the shown card for its note (the X, or Escape on the map) until the
  //: pointer leaves that note and a note is pointed at again. True when a card
  //: was showing, so Escape does nothing else then.
  function gcHoverCardDismiss(s = gcTab) {
    const card = s && s._hoverCard;
    if (!card || card.hidden) return false;
    s._cardOff = card._for;
    card._over = false;
    gcRequestDraw(s, true);
    return true;
  }

  //: The card's element, built once into the map's box: `role="tooltip"`, the
  //: canvas `aria-describedby` it while it shows, never focusable (the arrow
  //: keys move the note it describes, Enter opens the note). It takes the
  //: pointer: the map under it answers nothing while the pointer is on it.
  function gcHoverCardEl(s) {
    if (s._hoverCard && s._hoverCard.isConnected) return s._hoverCard;
    const box = s.canvas && s.canvas.parentElement;
    if (!box) return null;
    const card = document.createElement("div");
    card.id = "graph-hovercard";
    card.className = "graph-hovercard";
    card.setAttribute("role", "tooltip");
    card.hidden = true;
    box.appendChild(card);
    s._hoverCard = card;
    //: Where the pointer is while a card shows, for `gcCardBridge`; a move
    //: redraws only then, and leaving the map forgets it.
    box.addEventListener("pointermove", (event) => {
      if (card.hidden) return;
      //: A move that did not move (a resting mouse's reports, a move synthesised after a layout) is
      //: no new place for the bridge and no "still moving" for the wedge (L-graph-88).
      if (s._ptr && event.clientX === s._ptr[0] && event.clientY === s._ptr[1]) return;
      s._ptr = [event.clientX, event.clientY];
      s._ptrAt = performance.now();
      gcRequestDraw(s, true);
    });
    card.addEventListener("pointerenter", () => { card._over = true; });
    card.addEventListener("pointerleave", () => {
      card._over = false;
      gcRequestDraw(s, true);
    });
    //: A wheel over the card zooms the map under it, as it would without the card.
    card.addEventListener("wheel", (event) => {
      event.preventDefault();
      s.canvas.dispatchEvent(new WheelEvent("wheel", event));
    }, { passive: false });
    box.addEventListener("pointerleave", () => {
      s._ptr = null;
      if (!card.hidden) gcRequestDraw(s, true);
    });
    //: Escape on the map hides a shown card and does nothing else then: this
    //: listens first (capture) on the map's box, ahead of graph.js's own keys.
    box.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || !gcHoverCardDismiss(s)) return;
      event.preventDefault();
      event.stopImmediatePropagation();
    }, true);
    //: Called after layout and before paint whenever the card's size changes,
    //: so it is placed by its new size in the same frame.
    card._sizer = new ResizeObserver(() => {
      card._w = card.offsetWidth;
      card._h = card.offsetHeight;
      card._at = null;
      if (!card.hidden) gcHoverCardFrame(s);
    });
    card._sizer.observe(card);
    return card;
  }

  //: How long the pointer must stay on one note before its card fills. The
  //: owner, 2026-12-20: "the graph hover popup stops me from being able to
  //: quickly hover over nodes behind where it appears. can it like appear
  //: after a longer delay": a tooltip's half second, so skimming the dots
  //: (each highlights at once) raises no card over the ones behind it.
  const GC_CARD_REST_MS = 500;

  //: Whether the card for `id` may fill at time `now` (a parameter, so a test
  //: passes its own clock). The keyboard (`pointer` false) is never made to
  //: wait. Not yet: one redraw is asked for when the rest is due.
  function gcCardRested(s, id, pointer, now) {
    if (!pointer) return true;
    if (s._restId !== id) {
      s._restId = id;
      s._restAt = now;
      s._restTimer = null;
    }
    const left = GC_CARD_REST_MS - (now - s._restAt);
    if (left <= 0) return true;
    if (!s._restTimer) s._restTimer = setTimeout(() => { s._restTimer = null; gcRequestDraw.own(s); }, left + 1);
    return false;
  }

  function gcHoverCardFill(card, node, s) {
    const entry = typeof allEntries !== "undefined" ? allEntries.find((e) => e.id === node.id) : null;
    const facts = gcHoverCardFacts(
      node,
      entry,
      (iso) => {
        const at = parseServerTime(iso);
        return at ? at.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "";
      },
      relativeTime
    );
    const head = document.createElement("div");
    head.className = "graph-hovercard-head";
    const dot = document.createElement("span");
    dot.className = "legend-dot";
    dot.style.background = node.colour || GC.s.gcTokens.muted;
    dot.setAttribute("aria-hidden", "true");
    const title = document.createElement("strong");
    title.textContent = facts.title;
    //: Never focusable: Escape on the map is the keyboard's way.
    const close = smallButton("ph:x", "Hide this card", () => gcHoverCardDismiss(s));
    close.classList.add("icon-only", "graph-hovercard-close");
    close.tabIndex = -1;
    head.append(dot, title, close);
    const parts = [head];
    const line = (text, cls) => {
      const p = document.createElement("p");
      p.className = cls;
      p.textContent = text;
      parts.push(p);
      return p;
    };
    if (facts.sub) paintCategoryDot(line(facts.sub, "graph-hovercard-sub"), facts.sub);
    if (facts.note) line(facts.note, "graph-hovercard-sub");
    const grid = (rows, cls) => {
      if (!rows.length) return;
      const dl = document.createElement("dl");
      dl.className = cls;
      for (const [key, value] of rows) {
        const dt = document.createElement("dt");
        dt.textContent = key;
        const dd = document.createElement("dd");
        dd.textContent = value;
        dl.append(dt, dd);
      }
      parts.push(dl);
    };
    grid(facts.facts, "graph-hovercard-facts");
    grid(facts.props, "graph-hovercard-facts graph-hovercard-props");
    if (facts.tags.length) {
      const tags = document.createElement("p");
      tags.className = "graph-hovercard-sub graph-hovercard-tags";
      tags.append(...facts.tags.map((tag) => gcCardTagChip(tag, s)));
      parts.push(tags);
    }
    const matches = gcTooltipMatches(node, s);
    if (matches) line(matches.trim().split("\n").slice(0, 4).join("\n"), "graph-hovercard-sub graph-hovercard-matches");
    if (gcIsNote(node)) line("Click for details, double-click to pin", "graph-hovercard-hint");
    card.replaceChildren(...parts);
  }

  //: **Inside what can be seen** (INBOX 1630, "the graph popup gets covered by
  //: the top bar"): the map's box can start under the app's top bar, and the
  //: graph's dock lies over its top, so the card's floor is the lower of their
  //: feet (`graphPanelRoom`, the node popup's floor too), not the box's top.
  //: Read once per 120 ms, as the pointer's box is (`gcWorldPoint`): after the fill it was a
  //: forced layout every hover frame (L-graph-37, 13 ms of the 2,000-note profile at 4x).
  function gcCardRoom(s, now, gap) {
    if (s._cardSeen === undefined || now - s._cardSeenAt > 120) {
      const { box, floor: under } = graphPanelRoom();
      const top = s.canvas.getBoundingClientRect().top;
      s._cardSeen = under + box.top - top;
      //: And its foot is the legend's top: at 1440 the card's last line stood behind it.
      const key = document.querySelector(".graph-legend-row:not(.legend-open)")?.getBoundingClientRect();
      s._cardFoot = key?.height && key.top - top > s.dims.h / 2 ? key.top - top : s.dims.h;
      s._cardSeenAt = now;
    }
    return { floor: Math.max(gap, s._cardSeen + gap), foot: s._cardFoot };
  }

  //: No card while the map is being moved, nor beside a note's own right-click menu: its rows are what is being read.
  function gcCardWaits(s) {
    return Boolean(s.tree?.pairing?.()) || Boolean(s.dragNode || s.panning || s.intro) || Boolean(s.noteMenu?.isConnected && !s.noteMenu.classList.contains("hidden"));
  }

  //: The boxes a hover lights, on the canvas: each neighbour's dot with the name under it.
  function gcLitBoxes(s, node, t) {
    const out = [];
    for (const id of s.adj?.get(node.id)?.keys() || []) {
      const other = s.byId.get(id);
      if (!other || other === node) continue;
      const x = other.x * t.k + t.x, y = other.y * t.k + t.y, r = gcDotR(other, s) * t.k;
      out.push({ left: x - Math.max(r, 48), right: x + Math.max(r, 48), top: y - r, bottom: y + r + 22 });
    }
    return out;
  }

  //: **The card stands where it covers the fewest of the notes it lights** (L-graph-2754: at 1280 it hid three of a
  //: note's neighbours, whose names the same hover had just drawn). Right of the dot first, as ever, then the other
  //: sides and the corners; one that would leave the canvas is pushed back inside and judged there. `side` keeps the
  //: place it has while the same note is shown, so a zoom does not make it hop.
  function gcCardPlace({ sx, sy, r, w, h, gap, floor, foot, dims, names = null }, side, boxes, card = {}) {
    const right = sx + r + gap, left = sx - r - gap - w, under = sy + r + gap, over = sy - r - gap - h;
    const spots = {
      right: [right, sy - h / 2], left: [left, sy - h / 2], under: [sx - w / 2, under], over: [sx - w / 2, over],
      rightUnder: [right, sy - r], leftUnder: [left, sy - r], rightOver: [right, sy + r - h], leftOver: [left, sy + r - h],
    };
    //: A Matrix's card stands in the grid, never over the names down its side and along its top (`names`), while there is room.
    const least = names ? { left: Math.max(gap, Math.min(names.L + gap, dims.w - w - gap)), top: Math.max(floor, Math.min(names.T + gap, foot - h - gap)) } : { left: gap, top: floor };
    const inside = ([x, y]) => ({ left: Math.max(least.left, Math.min(x, dims.w - w - gap)), top: Math.max(least.top, Math.min(y, foot - h - gap)) });
    const hides = (at, box) => at.left < box.right && at.left + w > box.left && at.top < box.bottom && at.top + h > box.top;
    const own = { left: sx - r, right: sx + r, top: sy - r, bottom: sy + r };
    if (side && !hides(inside(spots[side]), own)) return inside(spots[side]);
    const lit = boxes();
    let best = null;
    for (const side of Object.keys(spots)) {
      const at = inside(spots[side]);
      const cost = (hides(at, own) ? 1000 : 0) + lit.filter((box) => hides(at, box)).length;
      if (!best || cost < best.cost) best = { side, at, cost };
    }
    card._side = best.side;
    return best.at;
  }

  //: A closed note gives the arrow keys its place on the map (`graphKeyboardId`); its card is for a hand on the keys, so a
  //: press hides it until a key goes down. On a phone it lay over the next note, and every third tap hit it instead.
  let pressed = false;
  //: Escape closes what a press opened: it is no hand on the arrow keys.
  const hand = (event) => { pressed = event.type === "pointerdown" || (pressed && event.key === "Escape"); };
  const byKeys = (id) => (pressed ? null : id);
  for (const kind of ["pointerdown", "keydown"]) document.addEventListener(kind, hand, true);

  //: Once a frame (`gcDraw`): which note the card is about, the pointer's or
  //: else the keyboard's, and where it stands, beside the dot and inside the
  //: map. Hidden while a drag or a pan moves the map, while the note's popup
  //: is open, and on a pane (which keeps the native tooltip).
  function gcHoverCardFrame(s) {
    if (s.size !== "full") return;
    const keyed = byKeys(gcKeyboardId(s));
    let id = s.hoveredId != null ? s.hoveredId : keyed;
    const shown = s._hoverCard && !s._hoverCard.hidden && s._hoverCard._for != null ? s._hoverCard : null;
    //: Off its note, the shown card stays while `gcCardHold` says so, and over
    //: empty map a moment after, to be reached.
    const now = performance.now();
    if (shown && id !== shown._for && gcCardHold(s, shown, now)) {
      id = shown._for;
      shown._lingerAt = null;
    } else if (id == null && shown) {
      if (shown._lingerAt == null) shown._lingerAt = now;
      if (now - shown._lingerAt < GC_CARD_LINGER_MS) {
        id = shown._for;
        if (!s._lingerTimer) s._lingerTimer = setTimeout(() => { s._lingerTimer = null; gcRequestDraw.own(s); }, GC_CARD_LINGER_MS + 1);
      }
    }
    if (shown && (id !== shown._for || s.hoveredId != null || keyed != null)) shown._lingerAt = null;
    //: A closed card stays closed until another note is pointed at: empty map between does not
    //: bring it back (L-graph-132, owner 2026-12-20).
    if (s._cardOff != null && id != null && s._cardOff !== id) s._cardOff = null;
    const node = id != null && s.byId ? s.byId.get(id) : null;
    const popup = document.getElementById("graph-popup");
    const show = node && !node.isGroup && !gcCardWaits(s) && (!popup || popup.classList.contains("hidden")) && gcHoverCardOn(s) && s._cardOff == null;
    const card = show ? gcHoverCardEl(s) : s._hoverCard;
    if (!card) return;
    if (!show) {
      if (!card.hidden) {
        card.hidden = true;
        s.canvas.removeAttribute("aria-describedby");
      }
      card._for = null;
      s._restId = null;
      return;
    }
    //: **A pointer's card waits for the pointer to rest** (GRAPH_PLAN, hover
    //: decision): the refill is ~17 ms of a 50 ms hover at 500 notes and 4x, and
    //: a sweep across a cluster refilled it for every note it crossed. The dot's
    //: highlight stays instant; the card is hidden meanwhile, never left showing
    //: the last note, and the keyboard's card is not delayed.
    if (!gcCardRested(s, node.id, s.hoveredId != null, now)) {
      if (!card.hidden) {
        card.hidden = true;
        s.canvas.removeAttribute("aria-describedby");
      }
      card._for = null;
      return;
    }
    const fill = card._for !== node.id || card._epoch !== s.epoch;
    if (fill) {
      gcHoverCardFill(card, node, s);
      card._for = node.id;
      card._epoch = s.epoch;
    }
    if (card.hidden) {
      card.hidden = false;
      s.canvas.setAttribute("aria-describedby", card.id);
    }
    //: The size comes from the card's ResizeObserver (`gcHoverCardEl`), after
    //: the browser's own layout: a size read here, after the fill, forced a
    //: layout on every hover change (audit 1029 G5).
    if (fill && !card._sizer) {
      card._w = card.offsetWidth;
      card._h = card.offsetHeight;
    }
    const t = s.transform;
    const sx = node.x * t.k + t.x;
    const sy = node.y * t.k + t.y;
    const r = gcDotR(node, s) * t.k;
    const w = card._w || 0;
    const h = card._h || 0;
    const gap = 12;
    const { floor, foot } = gcCardRoom(s, now, gap);
    const { left, top } = gcCardPlace({ sx, sy, r, w, h, gap, floor, foot, dims: s.dims, names: s.tree?.matrix?.head }, fill || card._w !== card._placedW ? null : card._side, () => gcLitBoxes(s, node, t), card);
    card._placedW = w;
    card._ax = left;
    card._ay = top;
    const at = `${Math.round(left)},${Math.round(top)}`;
    if (card._at === at) return;
    card._at = at;
    //: Moved on its own layer (`will-change`, graph-lazy.css): a move is a
    //: composite, not a repaint of the card and its shadow every hover.
    card.style.transform = `translate(${Math.round(left)}px, ${Math.round(top)}px)`;
    //: It grows from its dot (graph-lazy.css, the hover card's motion).
    card.style.transformOrigin = `${Math.round(sx - left)}px ${Math.round(sy - top)}px`;
  }

  //: The kinds kept beside notes (L-general-5406); a click opens one.
  const GC_KEPT = ["goal", "reminder", "bookmark", "recording"];

  function gcTooltip(node, s = gcTab) {
    const links = (s.adj && s.adj.get(node.id) ? s.adj.get(node.id).size : 0) || 0;
    //: A node that is not a note says what it is, because none of the three
    //: kinds can be opened and a tooltip is the only thing they answer to. An
    //: entity gets the sentence; a document and a board get their own word,
    //: which is at least one somebody has met before.
    if (node.type === "entity") return `${node.preview}\n${GC_ENTITY_HELP}`;
    if (node.type === "document") return `${node.preview}\nA document your notes are attached to`;
    if (node.type === "map") return `${node.preview}\nA mind map, joined to the notes on it`;
    if (node.type === "tag") return `${node.preview}\nA tag, joined to the notes that carry it`;
    if (node.type === "attachment") return `${node.preview}\nA file on the note it is joined to`;
    if (GC_KEPT.includes(node.type)) return `${node.preview}\n${gcHoverCardFacts(node).note}`;
    if (node.type === "unresolved") return `${node.preview}\nNo note has this name yet. Click to write it`;
    if (node.type === "private") return `${node.preview}\nIn a locked private space`;
    if (node.type === "board" || node.type === "whiteboard") {
      return `${node.preview}\nA whiteboard, joined to the notes on it`;
    }
    return (
      `${node.preview}\n[${node.category}] · ${nounCount(links, "connection")}` +
      `${node.access_count ? ` · used ${node.access_count}×` : ""}` +
      gcTooltipMatches(node, s)
    );
  }

  //: The note's similarity lines as a list, strongest first (INBOX 412): the
  //: one place every score fits whatever the zoom, which is what lets the pills
  //: on the canvas leave one out rather than stack it.
  function gcTooltipMatches(node, s = gcTab) {
    const matches = [];
    for (const edge of s.edges || []) {
      if (edge.kind !== "similar" || typeof edge.score !== "number") continue;
      const other = edge.source === node ? edge.target : edge.target === node ? edge.source : null;
      if (other) matches.push({ other, score: edge.score });
    }
    if (!matches.length) return "";
    matches.sort((p, q) => q.score - p.score);
    const lines = matches.map((m) => `${Math.round(m.score * 100)}%  ${gcLabelText(m.other, s)}`);
    return `\nClosest in meaning:\n${lines.join("\n")}`;
  }

  //: A click on a node, with the same three modes the SVG renderer had: trace
  //: mode picks an end, an in-flight "Link" picks the other note, otherwise the
  //: note opens in the popup.
  //: The note a dragged one would link to, or null. `graphNodeUnder` aims at
  //: `graphNodesRef`, which is the tab's map, so drag-to-link is a Graph-tab
  //: gesture; a pane drags to place only. Never while carrying a group:
  //: dropping a selection on a note is not "link these two", and guessing which
  //: of the carried notes was meant would be. And only with Alt held at the
  //: start of the drag (`_dragAlt`): a plain drag places the note, so a drop
  //: that was only a move never opens the link dialog.
  function gcDropTargetFor(s, node, point) {
    //: Alt-drag makes a link between notes; a person is not one.
    if (s.size !== "full" || s.dragGroup.length || s.dragTopic || !node._dragAlt || !gcIsNote(node)) return null;
    return graphNodeUnder(node, point);
  }

  //: Shift picks a note. A finger has none: once notes are picked, its tap picks the next one or lets one go.
  function gcClickPicks(event, s) {
    if (!event || event.shiftKey) return Boolean(event);
    if (!s.selected.size || s.size !== "full" || traceModeActive || linkSource !== null) return false;
    return matchMedia("(pointer: coarse)").matches;
  }

  function gcClickNode(event, node, s = gcTab) {
    //: A surface can say what a click means on it. The pane opens the note in
    //: the tab it is sitting beside rather than in the Graph tab's popup, which
    //: is anchored to a canvas the reader is not looking at.
    if (s.onNodeClick) {
      s.onNodeClick(node, event);
      return;
    }
    if (gcClickPicks(event, s) && !node.isGroup) {
      if (s.selected.has(node.id)) s.selected.delete(node.id);
      else s.selected.add(node.id);
      gcSelectionChanged(s);
      gcRequestDraw(s);
      return;
    }
    if (node.type === "unresolved") {
      gcWriteUnresolved(node);
      return;
    }
    if (node.type === "contact" || node.type === "trait") {
      graphPeople.open(node, s);
      return;
    }
    //: While Trace is on, a document or entity is a stop like a note
    //: (L-graph-14, owner 2026-11-12), so the click picks an end instead of
    //: opening the page; `runTrace` sends the layer flags that name it.
    if (traceModeActive && (node.type === "entity" || node.type === "document")) {
      pickTraceEnd(node);
      return;
    }
    //: KG5: an entity opens its page (entity-page.js).
    if (node.type === "entity") {
      openEntityPage(String(node.id).slice("entity:".length));
      return;
    }
    //: **A file or a document on the map opens what it stands for** (B73: "Cant
    //: select on separate attachment nodes in the graph??"). Both fell to the
    //: line below and a click did nothing at all.
    if (gcOpenNodeTarget(node)) return;
    if (node.isGroup && node.id !== "root") {
      gcCat.select(node.category, s, Boolean(event && event.shiftKey));
      return;
    }
    if (!gcIsNote(node)) return;
    if (traceModeActive) {
      pickTraceEnd(node);
      return;
    }
    if (typeof linkSource !== "undefined" && linkSource !== null) {
      gcCompleteClickLink(node);
      return;
    }
    if (graphPopupShows(node)) {
      closeGraphPopup();
      return;
    }
    openGraphPopup(event || { clientX: 0, clientY: 0, stopPropagation() {} }, node);
  }

  //: **The second click of Link** (L-graph-29): it asks how the two notes connect,
  //: in the dialog a drag and "Link to..." use (`askLinkDetails`), and writes
  //: nothing on Cancel. It was a flat, unexplained link with only an Undo.
  //: The Guide's "Start a link" (`"pick"`) and a private note stay with
  //: `beginOrCompleteLink`, which says what they need.
  async function gcCompleteClickLink(node) {
    const sourceId = linkSource;
    if (sourceId === "pick" || node.is_private || sourceId === node.id) {
      beginOrCompleteLink(node);
      return;
    }
    await linkCancel();
    const drawn = gcTab.byId.get(sourceId);
    const entry = typeof allEntries !== "undefined" ? allEntries.find((e) => e.id === sourceId) : null;
    const from = drawn ? { id: sourceId, preview: drawn.preview } : entry ? graphLinkEnd(entry) : { id: sourceId, preview: "that note" };
    await linkByDrop(from, { id: node.id, preview: node.preview });
  }

  //: What a file node or a document node opens: the file in the lightbox every
  //: attachment opens in, the document in the editor. False for any other node,
  //: so a caller falls through to its own meaning of a click.
  function gcOpenNodeTarget(node) {
    const id = String(node.id).replace(/^[a-z]+:/, "");
    if (node.type === "attachment" && /^\d+$/.test(id)) {
      openLightbox([{ filename: node.preview, getUrl: () => mediaSrc(`/files/${id}`) }], 0);
      return true;
    }
    if (node.type === "document" && /^\d+$/.test(id)) {
      openDocumentFromNote(Number(id));
      return true;
    }
    if (GC_KEPT.includes(node.type) && /^\d+$/.test(id)) {
      openThing(node.type, Number(id));
      return true;
    }
    return false;
  }

  //: GRAPH_PLAN 514 (3): a click on an unwritten [[name]] writes the note, with
  //: the name as its heading; the server links every note that named it.
  async function gcWriteUnresolved(node) {
    try {
      const created = await apiJson("/entries", {
        method: "POST",
        body: JSON.stringify({ content: `# ${node.preview}`, defer_filing: true }),
      });
      if (created.filing_state === "pending" && typeof watchFiling === "function") watchFiling(created);
      pushEntryCreateUndo(created, `Wrote the note “${node.preview}”`);
      toastAction(`Wrote “${node.preview}”.`, "Open it", () => flashEntry(created.id), { go: { open: "entry", id: created.id } });
      await renderGraph();
    } catch (error) {
      toast(error.message || voiceLine("failed", "write that note"), true);
    }
  }

  //: **Tab passes what an open card covers** (WCAG 2.4.11, L-graph-2800): from a note's card it stopped on Zoom out and the
  //: key's buttons, drawn under the card. A control whose middle is a card's is `inert` while the browser picks the next
  //: stop and is itself again straight after, so nothing is left dead when the card moves or closes. A strip with one
  //: stop (`graphZoomRoving`) lends it to the first button that shows.
  function gcTabPastCovered(event) {
    const cards = event.key === "Tab" ? [$("graph-popup"), $("graph-new")].filter((card) => card?.checkVisibility()) : [];
    if (!cards.length) return;
    const under = (el) => {
      const r = el.getBoundingClientRect();
      const top = r.width && document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return Boolean(top) && cards.some((card) => card.contains(top) && !card.contains(el) && !el.contains(card));
    };
    const undo = [];
    for (const el of $("graph-card").querySelectorAll('button, a[href], input, summary, [tabindex="0"]')) {
      if (el.tabIndex < 0 || el === document.activeElement || el.closest("[inert]") || !under(el)) continue;
      const lent = el.closest('[role="toolbar"]') && [...el.parentElement.children].find((other) => other.tabIndex === -1 && other.checkVisibility() && !under(other));
      el.inert = true;
      if (lent) lent.tabIndex = 0;
      undo.push(() => {
        el.inert = false;
        if (lent && lent !== document.activeElement) lent.tabIndex = -1;
      });
    }
    if (undo.length) setTimeout(() => undo.forEach((back) => back()));
  }
  document.addEventListener("keydown", gcTabPastCovered, true);

  Object.assign(GC, { GC_ENTITY_CATEGORY, GC_ENTITY_HELP, gcClickNode, gcDropTargetFor, gcHoverCardDismiss, gcHoverCardFrame, gcOpenNodeTarget, gcTooltip });
})();
