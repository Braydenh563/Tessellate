// avatars-shape.js: the companion's size, hit shape, covers and the page's surface index
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const kst = K.st;
  const { NAME_MARK_BUDDY_ORDER, NMB_DROP, NMB_FEET, NMB_GRIP, NMB_GUTTER, NMB_H, NMB_HEAD, NMB_SEAT, NMB_W, nameMarkBuddyLedges, nameMarkBuddyPerchShown, nameMarkBuddyShown, nmb } = K;
  //: The parts of the character that are actually drawn, as boxes: the head
  //: and the body (down to its seat when its legs are tucked), and the hands
  //: above the head when it hangs.
  //: **Its size** (INBOX 426 x: "size options"): small, medium or large
  //: from its menu or Appearance, or any size between 0.7 and 1.6 from the
  //: handle at its corner, kept on this computer. The figure is scaled about
  //: the point it touches its perch (its hands hanging, its seat sitting, its
  //: soles standing), so every perch stays where it was; its shape and the
  //: points sampled for what it covers are scaled the same way, so a large
  //: companion is kept off controls as a medium one is.
  const NMB_SIZES = { small: 0.8, medium: 1, large: 1.3 };
  function nameMarkBuddyScaleSaved() {
    let v = 1;
    try {
      v = Number(prefs.get("avatar-buddy-size", null)) || 1;
    } catch (e) {
      // Medium.
    }
    return Math.min(1.6, Math.max(0.7, v));
  }
  function nameMarkBuddySetSize(scale, keep = true) {
    const size = Math.round(Math.min(1.6, Math.max(keep ? 0.7 : 0.4, Number(scale) || 1)) * 100) / 100;
    nmb.scale = size;
    document.getElementById("nm-buddy")?.style.setProperty("--nmb-scale", String(size));
    if (!keep) return;
    try {
      prefs.set("avatar-buddy-size", String(size));
    } catch (e) {
      // This session only.
    }
    nameMarkBuddySizeSelect();
    queueNameMarkBuddyCheck();
  }
  //: Back to its own size (Medium) from the handle (INBOX 601: a double-click
  //: or double tap on it), eased as a fitted size is, and kept.
  function nameMarkBuddyResetSize(buddy = document.getElementById("nm-buddy")) {
    if (!buddy) return;
    buddy.classList.add("nmb-fitting");
    clearTimeout(nmb.fitTimer);
    nmb.fitTimer = setTimeout(() => buddy.classList.remove("nmb-fitting"), 900);
    nameMarkBuddySetSize(NMB_SIZES.medium, true);
  }
  //: Appearance's select: the three sizes, and "As you sized it" for a size
  //: the handle gave it.
  function nameMarkBuddySizeSelect() {
    const select = document.getElementById("avatar-buddy-size");
    if (!select) return;
    const size = nameMarkBuddyScaleSaved();
    let own = select.querySelector("option[data-own]");
    const preset = Object.values(NMB_SIZES).includes(size);
    if (!preset) {
      if (!own) {
        own = document.createElement("option");
        own.dataset.own = "1";
        select.appendChild(own);
      }
      own.value = String(size);
      own.textContent = `As you sized it (${Math.round(size * 100)}%)`;
    } else {
      own?.remove();
    }
    select.value = String(size);
    const off = (document.getElementById("avatar-buddy")?.value || "off") === "off";
    document.getElementById("avatar-buddy-size-row")?.classList.toggle("hidden", off);
  }
  function nameMarkBuddyOrigin(x, y, pose) {
    const line = pose === "hang" ? NMB_GRIP : pose === "float" ? NMB_H / 2 : pose === "sit" ? NMB_SEAT : NMB_FEET - 1;
    return [x + NMB_W / 2, y + line];
  }
  function nameMarkBuddyScaled(boxes, x, y, pose) {
    const size = nmb.scale || 1;
    if (size === 1) return boxes;
    const [ox, oy] = nameMarkBuddyOrigin(x, y, pose);
    return boxes.map((b) => ({ left: ox + (b.left - ox) * size, right: ox + (b.right - ox) * size, top: oy + (b.top - oy) * size, bottom: oy + (b.bottom - oy) * size }));
  }

  function nameMarkBuddyShape(x, y, pose, legs = "") {
    return nameMarkBuddyScaled(nameMarkBuddyShapeAt1(x, y, pose, legs).concat(nmb.wide?.boxes(x, y, pose, legs) || []), x, y, pose);
  }
  //: **What it wears and holds counts too** (L-general-8500: its hat stood over the Dashboard's date, and an umbrella was cut off
  //: at a phone's edge). A figure draws past its 64 by 92 box: ears and hats to 25px over it, a held thing to 24px beside it.
  //: Read once for each figure, from its drawing (what stands on the page is pictures of it); Atlas's tail has its own box below.
  nmb.wide = {
    of: null, left: 0, top: 0, right: 0,
    read() {
      const seed = document.getElementById("nm-buddy")?.dataset.seed;
      if (!seed || document.querySelector("#nm-buddy .atl-figure-box")) return null;
      const of = `${seed}|${JSON.stringify(nameMarkOwnFor(seed) || {})}`;
      if (this.of === of) return this;
      const svg = K.drawCharacter(seed, NMB_W, "figure");
      Object.assign(svg.style, { position: "fixed", visibility: "hidden" });
      document.documentElement.append(svg);
      const ink = svg.getBBox();
      const { x, y, width } = svg.viewBox.baseVal;
      svg.remove();
      const px = NMB_W / width;
      const past = (by) => Math.max(0, by * px);
      return Object.assign(this, { of, left: past(x - ink.x), top: past(y - ink.y), right: past(ink.x + ink.width - x - width) });
    },
    boxes(x, y, pose, legs) {
      if (legs === "peek" || !this.read()) return [];
      const head = y + (pose === "hang" ? NMB_DROP : 0);
      const out = [];
      if (this.top > 10) out.push({ left: x + 14, top: head - this.top + 4, right: x + 50, bottom: head });
      if (this.left > 6) out.push({ left: x - this.left, top: head + 14, right: x, bottom: head + 60 });
      if (this.right > 10) out.push({ left: x + NMB_W, top: head + 14, right: x + NMB_W + this.right, bottom: head + 60 });
      return out;
    },
    //: Where its box may stand with all of it in the window.
    within(x) {
      const wide = this.read();
      const past = (side) => Math.max(0, (NMB_W / 2 + side) * (nmb.scale || 1) - NMB_W / 2);
      return Math.min(Math.max(wide ? past(wide.left) : 0, x), innerWidth - NMB_W - (wide ? past(wide.right) : 0));
    },
  };
  function nameMarkBuddyShapeAt1(x, y, pose, legs = "") {
    if (legs === "peek") return [{ left: x + 8, top: y + NMB_SEAT - 36 + (nmb.sink || 0), right: x + 56, bottom: y + NMB_SEAT }];
    const drop = pose === "hang" ? NMB_DROP : 0;
    let bottom = y + drop + NMB_FEET;
    //: Standing or sitting tucked, it touches the edge it is on and nothing
    //: under it: a control can be its floor (a tile, a toolbar), never
    //: something it covers.
    if (pose === "stand") bottom -= 8;
    if (pose === "sit" && legs === "tuck") bottom = y + NMB_SEAT - 5;
    const shape = [
      { left: x + 5, top: y + drop, right: x + 59, bottom: y + drop + NMB_HEAD },
      { left: x + 8, top: y + drop + 43, right: x + 56, bottom },
    ];
    //: The arms that hold on, from just under the ledge.
    if (pose === "hang") shape.push({ left: x - 4, top: y + NMB_GRIP + 1, right: x + 68, bottom: y + drop + 30 });
    //: Atlas's tail curls out past the box to the lower right, to x + 80
    //: sitting (atlasreach.js); with panels preferred on every tab (round 7)
    //: it sat on the chat's composer row with its tail over Send. **Tucked
    //: too** (INBOX 443): a tucked Atlas has no legs to fold, and its tail
    //: still hangs 22px below its seat, from x + 32 to x + 78
    //: (companionchat.js): sitting tucked on the chat's dock it covered the
    //: input by 13px, and reading along an answer it covered Stop by 29.
    //: Standing, the tail is tested down to the soles and no further: it
    //: curls 6px under them (companionchat.js) onto the floor it stands on,
    //: and counted, that floor's own controls were hit (the status bar's
    //: buttons start 4.9px under it: 19 of 31 stands along the bar "hit"). Short of the soles by the
    //: hit test's 4px gap (L-ui-modernisation-98): the buttons now start 3.9px under them, and every stand
    //: over the bar's right-hand buttons "hit", so a toss there came down on a seat 250 to 320px back.
    if (document.querySelector("#nm-buddy .atl-figure-box")) shape.push({ left: x + 30, top: y + drop + 50, right: x + 82, bottom: y + drop + NMB_FEET + (pose === "stand" ? -4 : 4) });
    return shape;
  }

  function nameMarkBuddyHits(x, y, pose, obstacles, legs = "") {
    const gap = 4;
    //: Peeking over the bottom bar, the bar's own buttons are behind it, not
    //: covered (INBOX 521): counted, every peek "hit" and none was ever
    //: checked, so one stayed under a button floating over the bar.
    const bar = legs === "peek" ? y + NMB_SEAT - 2 : Infinity;
    for (const part of nameMarkBuddyShape(x, y, pose, legs)) {
      for (const box of obstacles) {
        if (box.top >= bar) continue;
        if (part.right > box.left - gap && part.left < box.right + gap && part.bottom > box.top - gap && part.top < box.bottom + gap) return true;
      }
    }
    return false;
  }

  //: The share of the character that would sit over words or pictures,
  //: sampled at a dozen points of its shape: a perch over an empty stretch
  //: of card beats one over a paragraph.
  function nameMarkBuddyCovers(x, y, pose, legs = "") {
    //: The share is a ranking among perches that all sit over words, the last resort; three covered
    //: points say it is one of those, and the other sixteen hit tests (the cost of a placement, INBOX
    //: 1575) are not asked. A perch with fewer is counted in full.
    const drop = pose === "hang" ? NMB_DROP : 0;
    const points = [];
    for (const fx of [10, 24, 40, 54]) for (const fy of [8, 22, 36, 48]) points.push([x + fx, y + drop + fy]);
    points.push([x + 32, y + drop + 58], [x + 24, y + drop + 72], [x + 40, y + drop + 72]);
    if (legs !== "tuck") points.push([x + 32, y + drop + 84]);
    //: Tucked behind the bar only its eyes show.
    if (legs === "peek") {
      points.length = 0;
      for (const fx of [10, 24, 40, 54]) for (const fy of [NMB_SEAT - 30, NMB_SEAT - 14]) points.push([x + fx, y + fy]);
    }
    let covered = 0;
    const size = nmb.scale || 1;
    const [ox, oy] = nameMarkBuddyOrigin(x, y, pose);
    for (const [qx, qy] of points) {
      const px = size === 1 ? qx : ox + (qx - ox) * size;
      const py = size === 1 ? qy : oy + (qy - oy) * size;
      if (px < 0 || py < 0 || px >= innerWidth || py >= innerHeight) continue;
      //: One hit test per point per choice: perches along an edge share
      //: most of their points (`nmbCoverCache`, emptied by each choice).
      const key = `${Math.round(px)},${Math.round(py)}`;
      const known = kst.nmbCoverCache?.get(key);
      if (known !== undefined) {
        covered += known;
        if (covered >= nmb.budget.coverStop) break;
        continue;
      }
      const hit = nameMarkBuddyCoverPoint(px, py);
      kst.nmbCoverCache?.set(key, hit);
      covered += hit;
      if (covered >= nmb.budget.coverStop) break;
    }
    return covered / points.length;
  }

  //: Whether one point of the figure would be over something to read: 1 or 0.
  function nameMarkBuddyCoverPoint(px, py) {
    nmb.budget.left -= 1;
    const el = nmb.underCell(px, py);
    if (!el || el === document.body || el === document.documentElement) return 0;
    //: A picture counts; a canvas or a drawing the size of a pane (the
    //: graph, a board) is a ground, not a picture, or every perch over it
    //: would lose to one over the chrome.
    if (el.matches("img, picture, video")) return 1;
    if (el.matches("svg, canvas")) {
      const box = el.getBoundingClientRect();
      return box.width < 200 && box.height < 200 ? 1 : 0;
    }
    //: Words, measured as the boxes their lines actually take: a heading is
    //: a block the width of its card, and only its first few hundred pixels
    //: have anything in them.
    return nameMarkBuddyTextBoxes(el).some((box) => px >= box.left - 3 && px <= box.right + 3 && py >= box.top - 3 && py <= box.bottom + 3) ? 1 : 0;
  }

  //: The line boxes of an element's own words, kept for one placement (the
  //: map is dropped with each `nameMarkBuddyObstacles` call).
  function nameMarkBuddyTextBoxes(el) {
    let boxes = kst.nameMarkBuddyTextCache.get(el);
    if (boxes) return boxes;
    boxes = [];
    const range = document.createRange();
    for (const node of el.childNodes) {
      if (node.nodeType !== 3 || !node.textContent.trim()) continue;
      range.selectNodeContents(node);
      boxes.push(...range.getClientRects());
    }
    kst.nameMarkBuddyTextCache.set(el, boxes);
    return boxes;
  }

  //: **Surfaces and their edges** (the owner: "sit on panels and dangle their
  //: legs", then "why can atlas only be on some panels or hang from some
  //: areas and not on other areas of the page or other panels??"). Every
  //: visible surface on the tab is a candidate: cards, panels, widgets, docks
  //: and toolbars, sidebars, headers, groups of rows, rows of chips and tabs.
  //: Each gives a top edge to sit or stand on, an underside to hang from and
  //: two sides to lean on. The list is one pass of getBoundingClientRect over
  //: a bounded set of selectors, kept until the tab changes, the window
  //: resizes or scrolls, or the tab page changes size (a ResizeObserver).
  const NAME_MARK_BUDDY_SURFACES = [
    ".card", ".dock", ".dash-hero", ".dash-widget", ".widget", ".panel", ".settings-group", "aside", "header", "nav",
    "section", "form", "[role='toolbar']:not(.msg-actions)", "[role='tablist']", ".toolbar", ".sidebar", ".chip-row", ".chips",
    ".entry-list", ".msg", ".chat-composer", ".library-card", ".note-card", ".empty-state",
    //: The chat's own (INBOX 443): its dock's top edge, the ledge under
    //: the conversation and over everything you are about to send.
    ".chat-dock",
  ].join(", ");
  const NMB_SURFACE_CAP = 80;
  let nameMarkBuddyIndexObserver = null;
  let nameMarkBuddyIndexSize = null;

  function nameMarkBuddyIndexReset() {
    kst.nameMarkBuddyIndex = null;
    nmb.fitIndex = null;
    nmb.covers = null;
  }
  //: **Dropped when the tab changes size, not when it is first watched** (INBOX 1696 l, the owner's log:
  //: `spotNow` 7500ms, 6905 of it forced layout). A ResizeObserver reports once as it starts observing, so
  //: the walk was dropped a frame after it was made, every time: a throw's landing walked the page again
  //: after the release's writes, 149 to 299 box reads behind one whole-page layout (spotreads1696.js).
  //: **The window's bars are read too, so they are watched too** (L-general-44): the status bar's
  //: Agent and Guide buttons are 0 by 0 until status.js fills them, and a sweep kept from before the
  //: fill let the companion perch over them (perchall, 3 of 6 runs). A size change, not a mutation:
  //: a status word rewritten at the same width needs no new sweep. Every element in a bar, not only
  //: its controls: a control keeps its size when a word beside it grows and only moves (perchall,
  //: #status-nav-history, 1 of 6 with the controls alone). On the index's own observer, re-armed
  //: with it (no new wake source); a size seen before is no change, so a re-arm drops nothing.
  const nmbBarSizes = new WeakMap();
  function nameMarkBuddyWatchBars() {
    for (const id of ["top-bar", "status-bar", "phone-tab-dock"]) {
      const bar = document.getElementById(id);
      if (!bar) continue;
      nameMarkBuddyIndexObserver.observe(bar);
      for (const el of bar.querySelectorAll("*")) nameMarkBuddyIndexObserver.observe(el);
    }
  }
  function nameMarkBuddyIndexResized(entries) {
    let box = null;
    for (const e of entries) {
      if (!e.target?.closest?.("#top-bar, #status-bar, #phone-tab-dock")) { box = e.contentRect; continue; }
      //: A window bar's element (`nameMarkBuddyWatchBars`): a new size drops the kept boxes only.
      const key = `${Math.round(e.contentRect.width)}x${Math.round(e.contentRect.height)}`;
      if (nmbBarSizes.has(e.target) && nmbBarSizes.get(e.target) !== key) nmb.covers = null;
      nmbBarSizes.set(e.target, key);
    }
    const size = box ? `${Math.round(box.width)}x${Math.round(box.height)}` : "";
    const was = nameMarkBuddyIndexSize;
    nameMarkBuddyIndexSize = size;
    if (was !== null && was !== size) nameMarkBuddyIndexReset();
  }

  //: The tab's surfaces, found by walking it rather than by naming them all:
  //: every element on screen at least 96 by 24 that draws a surface of its
  //: own (a background, a border or a shadow), is one of the named kinds
  //: above, or is a wide control (a tile, a big button: it can be stood on,
  //: never covered). Bounded: eight levels deep, 600 elements looked at.
  function nameMarkBuddySurfaceWalk(page) {
    const found = [];
    if (!page) return found;
    let looked = 0;
    const minW = Math.round(NMB_W * Math.max(0.7, nmb.scale || 1));
    const walk = (el, depth) => {
      for (const child of el.children) {
        if (looked >= 600 || found.length >= NMB_SURFACE_CAP) return;
        looked += 1;
        //: Nor anything in a folded sidebar (`nameMarkBuddyPerchShown`).
        if (child.id === "nm-buddy" || child.classList.contains("sidebar-collapsed")) continue;
        const box = child.getBoundingClientRect();
        //: As wide as the companion is enough to stand on (a toolbar button,
        //: a chip row, a tile): it was 96px, which left most buttons out.
        //: A box with no size of its own is looked inside (INBOX 521): an open
        //: board's view is 0px tall round its absolutely placed toolbars, so a
        //: board or map offered no surface but the window's bars.
        if (box.width < minW || box.height < 24 || box.bottom < 0 || box.top > innerHeight || box.right < 0 || box.left > innerWidth) {
          if ((!box.width || !box.height) && depth < 8 && (typeof child.checkVisibility !== "function" || child.checkVisibility())) walk(child, depth + 1);
          continue;
        }
        //: A closed menu keeps its box while faded out (the timeline's
        //: Options list, `visibility: hidden` at opacity 0): with panels
        //: preferred on every tab (round 7) it was chosen, and the companion
        //: hung in mid-air over a row from a menu nobody could see.
        if (typeof child.checkVisibility === "function" && !child.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
        //: Nor a field you type into: sitting on a document's editor its
        //: tail hung over the first line of what you were writing.
        if (child.matches("textarea, input, select, [contenteditable='true'], .cm-editor")) continue;
        //: Never a thing inside a run of words (the owner: "atlas companion
        //: just perched in the middle of the weekly digest"): a highlighted
        //: phrase, a code span or a link inside a paragraph has a surface of
        //: its own but is text, and standing on it put the figure over the
        //: words around it.
        if (child.closest("p, blockquote, pre, h1, h2, h3, h4, h5, h6") && !child.matches("button, [role='button']")) continue;
        //: **Only what is drawn** (INBOX 521, the owner's screenshot: standing
        //: in empty space under a card). A named kind (a `section`, a `form`,
        //: a list) counted whether or not it drew anything, so its top edge
        //: was a line in the air; now all but a wide control must paint.
        let surface = child.matches("button, a[href], [role='button']") && box.width >= minW;
        if (!surface) {
          const cs = getComputedStyle(child);
          surface = (child.matches(NAME_MARK_BUDDY_SURFACES) || !cs.display.startsWith("inline")) && nameMarkBuddyPainted(cs);
        }
        if (surface) found.push([child, box]);
        //: Nor into what is drawn on a canvas (INBOX 521): a board's notes and
        //: a map's topics are the person's work, panned and redrawn under it;
        //: it sat on one and stayed in the air when the next board opened.
        if (depth < 8 && !child.matches("button, a[href], [role='button'], svg, canvas") && !nameMarkBuddyOverCanvas(child, true)) walk(child, depth + 1);
      }
    };
    walk(page, 0);
    return found;
  }

  //: Draws a surface: a fill, a shadow, or a top border that shows.
  function nameMarkBuddyPainted(cs) {
    const seen = (c) => !!c && c !== "transparent" && !/^rgba\(.*,\s*0\)$/.test(c);
    return seen(cs.backgroundColor) || cs.backgroundImage !== "none" || cs.boxShadow !== "none"
      || (cs.borderTopStyle !== "none" && parseFloat(cs.borderTopWidth) > 0 && seen(cs.borderTopColor));
  }

  function nameMarkBuddyEdges(tab) {
    if (kst.nameMarkBuddyIndex && kst.nameMarkBuddyIndex.tab === tab) return kst.nameMarkBuddyIndex.edges;
    const { top, bottom } = nameMarkBuddyLedges();
    const floor = top ? top.bottom : 0;
    const ceiling = bottom ? bottom.top : innerHeight;
    const edges = [];
    if (top) edges.push({ el: document.getElementById("top-bar"), type: "under", kind: "hang", y: top.bottom, left: top.left, right: top.right, top: top.top, bottom: top.bottom });
    if (bottom) {
      const dock = document.getElementById("phone-tab-dock");
      const el = nameMarkBuddyShown(dock) ? dock : document.getElementById("status-bar");
      edges.push({ el, type: "top", kind: "bar", y: bottom.top, left: bottom.left, right: bottom.right, top: bottom.top, bottom: bottom.bottom });
    }
    const page = document.getElementById(`tab-${tab}`);
    //: Two surfaces whose edges fall on the same line (a card and the list
    //: inside it) are one edge to stand on.
    const same = (type, y, left, right) => edges.some((e) => e.type === type && Math.abs(e.y - y) < 4 && Math.min(e.right, right) - Math.max(e.left, left) > (right - left) * 0.7);
    let count = 0;
    for (const [el, box] of nameMarkBuddySurfaceWalk(page)) {
      //: The chat's dock is its toolbar's kind (INBOX 443): as a card it came
      //: after the sidebar's eight saved chats and the head's controls, past
      //: the dozen of each kind looked at, and was never considered at all.
      const kind = el.matches(".dock, [role='toolbar'], [role='tablist'], .toolbar, nav, header, .dash-toolbar, .chat-dock, .wb-topbar") ? "dock" : "card";
      const span = { el, left: box.left, right: box.right, top: box.top, bottom: box.bottom };
      //: **Top edges only, and a card's own** (the owner, 2026-09-27, again:
      //: Atlas sat over the Weekly digest, "just under the title, over
      //: 'Academics and Tech...'"; wanted: "valid perches are top edges only,
      //: and never within a card's content box below its heading"). A surface
      //: inside a content card (one smaller than most of the window: a whole
      //: tab's panel is not one) whose top is below the card's own is a row
      //: of what the card says, not a ledge; and a panel's underside is gone
      //: as a place to hang (it hung over the lines under a card's heading).
      //: The top bar's underside stays (`hang`, above).
      if (nameMarkBuddyInsideCard(el, box)) continue;
      if (box.top > floor + 20 && box.top < ceiling - 20 && !same("top", box.top, box.left, box.right)) edges.push({ ...span, type: "top", kind, y: box.top });
      //: A toolbar over a canvas (a board's, a map's, the graph's) is the one
      //: panel it may hang from (INBOX 521): there is no room above it under
      //: the top bar, and under it is ground, not a card's lines.
      if (kind === "dock" && box.height < 80 && box.bottom < ceiling - NMB_H && nameMarkBuddyOverCanvas(el)) edges.push({ ...span, type: "under", kind: "dock", y: box.bottom });
      if (box.height >= 80) edges.push({ ...span, type: "side", kind: "side" });
      count += 1;
      if (count >= NMB_SURFACE_CAP) break;
    }
    if (K.nameMarkBuddyOnBoard()) edges.push(...nmb.boardEdges(floor, ceiling));
    kst.nameMarkBuddyIndex = { tab, edges };
    if (page && typeof ResizeObserver === "function") {
      if (!nameMarkBuddyIndexObserver) nameMarkBuddyIndexObserver = new ResizeObserver(nameMarkBuddyIndexResized);
      nameMarkBuddyIndexObserver.disconnect();
      nameMarkBuddyIndexSize = null;
      nameMarkBuddyIndexObserver.observe(page);
      nameMarkBuddyWatchBars();
    }
    return edges;
  }
  //: **A board's object or a map's node is a perch** (INBOX 1629, the owner:
  //: "atlas cant properly sit on mindmap nodes as it can on the whiteboard
  //: diagram"): one `top` edge at its drawn top, of a kind the tab's order does
  //: not list, so a drop or a kept spot can use it and the chooser never walks
  //: there on its own. The span is the crown, not the box: where the outline
  //: has fallen 3px (`ry`, `rx` from the radius: an ellipse's is half the box, a
  //: pill's the full height), so an oval or a pill is stood on near its middle
  //: and a clip-path shape (hexagon, diamond, cloud) only at its centre. The glue
  //: (`nameMarkBuddyGlue`) holds it through a pan, a zoom and a relayout, and
  //: `nameMarkBuddySupported` lets go when the object folds away or is deleted.
  nmb.boardEdges = (floor, ceiling) => {
    const board = document.getElementById("whiteboard-container");
    const view = nameMarkBuddyShown(board);
    if (!view) return [];
    const out = [];
    for (const el of board.querySelectorAll(".wb-object")) {
      if (out.length >= 60) break;
      const b = nameMarkBuddyPerchShown(el);
      if (!b || b.height < 20) continue;
      //: A plain topic (the Outline look's branches: `shape: none`) and an underlined one draw no
      //: box, only their words (INBOX 1686, the owner: "the companion cant sit on any other mindmap
      //: nodes other than the central one"; every branch was plain and skipped): its seat is the
      //: top of the words, as wide as they are, so a short label is still a perch.
      const bare = el.dataset.shape === "none" || el.dataset.shape === "underline";
      const words = bare ? el.querySelector(".wb-map-text, .wb-text-content") : null;
      const w = words ? nameMarkBuddyShown(words) : null;
      if (bare && w) {
        if (w.width < 24 || w.top <= Math.max(floor, view.top) + 20 || w.top >= Math.min(ceiling, view.bottom) - 20 || w.right <= view.left || w.left >= view.right) continue;
        out.push({ el, type: "top", kind: "node", y: w.top, left: w.left, right: w.right, top: w.top, bottom: w.bottom });
        continue;
      }
      if (b.width < 44 || el.dataset.shape === "none") continue;
      if (b.top <= Math.max(floor, view.top) + 20 || b.top >= Math.min(ceiling, view.bottom) - 20 || b.right <= view.left || b.left >= view.right) continue;
      const cs = getComputedStyle(el);
      const [ax, ay = ax] = cs.borderTopLeftRadius.split(" ");
      const radius = (v, size) => Math.min(size / 2, /%$/.test(v) ? (size * parseFloat(v)) / 100 : parseFloat(v) || 0);
      const rx = radius(ax, b.width);
      const ry = radius(ay, b.height);
      let inset = ry > 0 ? rx * (1 - Math.sqrt(1 - (1 - Math.min(1, 3 / ry)) ** 2)) : 0;
      if (cs.clipPath !== "none") inset = b.width * 0.4;
      const mid = (b.left + b.right) / 2;
      const half = Math.max(12, b.width / 2 - inset);
      out.push({ el, type: "top", kind: "node", y: b.top, left: mid - half, right: mid + half, top: b.top, bottom: b.bottom });
    }
    return out;
  };
  onViewportResize({ write: nameMarkBuddyIndexReset });
  document.addEventListener("scroll", nameMarkBuddyIndexReset, { passive: true, capture: true });

  //: A canvas or drawing as big as a pane beside `el` (or, `host`, in it).
  function nameMarkBuddyOverCanvas(el, host = false) {
    const root = host ? el : el.parentElement;
    for (const c of root?.querySelectorAll(host ? ":scope > canvas, :scope > svg" : ":scope > canvas, :scope > svg, :scope > * > canvas, :scope > * > svg") || []) {
      const b = c.getBoundingClientRect();
      if (b.width >= 400 && b.height >= 300) return true;
    }
    return false;
  }

  //: Inside a content card, below its top: see `nameMarkBuddyEdges`.
  const NMB_CARDS = ".card, .dash-widget, .widget, .note-card, .library-card, .msg, li, .empty-state";
  function nameMarkBuddyInsideCard(el, box) {
    const card = el.parentElement?.closest(NMB_CARDS);
    if (!card || card.id?.startsWith("tab-")) return false;
    //: A panel with its own toolbar holds cards; it is not one (INBOX 521: a
    //: Library sub-tab with a few files, its panel short of 60% of the window,
    //: hid every card in it and left only the window's bars).
    //: Its own cards and toolbars only: a list's rows stay lines of what it
    //: says (perchwords.js: on the Notes list's rows, over their words).
    if (el.matches(".dock, [role='toolbar'], .card, .library-card, .note-card, article") && card.querySelector(":scope > .dock, :scope > [role='toolbar']")) return false;
    const cb = card.getBoundingClientRect();
    if (cb.height > innerHeight * 0.6) return false;
    return box.top > cb.top + 6;
  }

  //: **Words under it, measured, not sampled** (the owner: "every settle
  //: validated against text rects"). The sampled share (`nameMarkBuddyCovers`)
  //: looks at nineteen points and missed a heading's line between two rows of
  //: them (measured, perchwords.js: 289 square px of "Start something" under
  //: a perch it scored clean). This takes the blocks under the figure (from
  //: five points of each part of its shape) and adds up where the line boxes
  //: of their words, as far as their scroll box shows them, fall inside the
  //: shape, in square px. At most 400 text nodes a call; only a perch about
  //: to be chosen is measured.
  function nameMarkBuddyWordsUnder(x, y, pose, legs = "") {
    nmb.budget.left -= 20;
    const parts = nameMarkBuddyShape(x, y, pose, legs).map((p) => ({ left: p.left + 2, top: p.top + 2, right: p.right - 2, bottom: p.bottom - 2 }));
    const roots = new Set();
    for (const p of parts) {
      for (const [fx, fy] of [[0.2, 0.2], [0.8, 0.2], [0.5, 0.5], [0.2, 0.8], [0.8, 0.8]]) {
        const px = p.left + (p.right - p.left) * fx;
        const py = p.top + (p.bottom - p.top) * fy;
        if (px < 0 || py < 0 || px >= innerWidth || py >= innerHeight) continue;
        const el = nmb.underCell(px, py);
        if (!el || el === document.body || el === document.documentElement || el.closest("#top-bar, #status-bar")) continue;
        const root = el.closest(NMB_CARDS) || el.parentElement || el;
        if (!root.id?.startsWith("tab-")) roots.add(root);
        else roots.add(el);
      }
    }
    let area = 0;
    for (const root of roots) {
      for (const r of nmb.rootWords(root)) {
        for (const p of parts) {
          const w = Math.min(r.right, p.right) - Math.max(r.left, p.left);
          const h = Math.min(r.bottom, p.bottom) - Math.max(r.top, p.top);
          if (w > 0 && h > 0) area += w * h;
        }
      }
    }
    return area;
  }

  //: **Every line of the page under the figure, not five samples** (L-ui-modernisation-2029): the sampled count above
  //: reads the block under a point, so words under a fade overlay or beside the sampled card read as 0 (dashboard
  //: footer, Library bar: 24 to 303 square px chosen as clean). Asked only of a resting cat's final choice, once the
  //: candidates are few; the page's line boxes are read once a placement (`nmb.wordsCache`).
  function nameMarkBuddyDenseWords(tab, x, y, pose, legs = "") {
    const page = document.getElementById(`tab-${tab}`);
    if (!page) return 0;
    const parts = nameMarkBuddyShape(x, y, pose, legs);
    let lines = nmb.wordsCache?.get(page);
    if (!lines) {
      lines = [];
      nmb.wordsCache?.set(page, lines);
      const range = document.createRange();
      const walker = nmb.drawnWords(page);
      const areas = new Map();
      for (let n = walker.nextNode(); n; n = walker.nextNode()) {
        const el = n.parentElement;
        if (n.nodeType !== 3 || !n.textContent.trim() || el.closest("#nm-buddy")) continue;
        const box = el.getBoundingClientRect();
        if (box.width <= 2 || box.height <= 2 || box.top >= innerHeight) continue;
        if (typeof el.checkVisibility === "function" && !el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
        const scroller = K.nameMarkBuddyScroller(el, areas);
        const clip = scroller ? scroller.getBoundingClientRect() : { left: 0, top: 0, right: innerWidth, bottom: innerHeight };
        range.selectNodeContents(n);
        for (const raw of range.getClientRects()) {
          const r = { left: Math.max(raw.left, clip.left, 0), right: Math.min(raw.right, clip.right, innerWidth), top: Math.max(raw.top, clip.top, 0), bottom: Math.min(raw.bottom, clip.bottom, innerHeight) };
          if (r.right > r.left && r.bottom > r.top) lines.push(r);
        }
      }
      nmb.spent();
    }
    let area = 0;
    for (const r of lines) {
      for (const p of parts) {
        const w = Math.min(r.right, p.right) - Math.max(r.left, p.left);
        const h = Math.min(r.bottom, p.bottom) - Math.max(r.top, p.top);
        if (w > 0 && h > 0) area += w * h;
      }
    }
    return area;
  }

  const NMB_WORDS_PX = 12;
  const NMB_TUCK_SHARE = 0.15;
  const NMB_FIT_SCALE = 0.75;

  //: What it can do at a place on an edge: on a top edge sit with its legs
  //: over (the owner's "dangle their legs"), sit with them tucked where they
  //: would cover something, or stand; under one, hang.
  function nameMarkBuddyStances(edge, x) {
    if (edge.type === "under") return [{ pose: "hang", legs: "", x, y: edge.y - NMB_GRIP }];
    if (edge.type !== "top") return [];
    return [
      { pose: "sit", legs: "", x, y: edge.y - NMB_SEAT },
      { pose: "sit", legs: "tuck", x, y: edge.y - NMB_SEAT, alt: 0.2 },
      { pose: "stand", legs: "", x, y: edge.y - NMB_FEET + 1, alt: 0.4 },
      //: The last resort on the bottom bar, for a small window with nowhere
      //: free: tucked behind the bar with only its eyes over the edge
      //: (`legs: "peek"`), ducking when the pointer comes near.
      ...(edge.kind === "bar" ? [{ pose: "sit", legs: "peek", x, y: edge.y - NMB_SEAT, alt: 7 }] : []),
    ];
  }

  //: The tab's candidate perches, in its own order of preference: each edge
  //: kind at a few places along it from the right-hand end, every stance.
  //: `focus`, an x: the places along each edge nearest it instead of from its
  //: right-hand end (a toss comes down somewhere in particular).
  function nameMarkBuddyPerches(tab, focus = null, visit = false) {
    const { top } = nameMarkBuddyLedges();
    const floor = top ? top.bottom : 0;
    const lo = NMB_GUTTER;
    const hi = innerWidth - NMB_GUTTER - NMB_W;
    const along = (from, to, step, limit) => {
      const xs = [];
      if (focus !== null) {
        const all = [];
        for (let x = to; x >= from; x -= step) all.push(Math.round(x));
        return all.sort((a, b) => Math.abs(a - focus) - Math.abs(b - focus)).slice(0, limit);
      }
      for (let x = to; x >= from && xs.length < limit; x -= step) xs.push(Math.round(x));
      return xs;
    };
    const edges = nameMarkBuddyEdges(tab);
    const own = NAME_MARK_BUDDY_ORDER[tab] || ["bar", "hang", "dock", "card", "under"];
    const order = visit ? own : nmb.restOrder(own, nmb.temper?.whim);
    const out = [];
    order.forEach((kind, rank) => {
      let i = 0;
      let used = 0;
      //: Panels before the controls standing in them (INBOX 521: a Library
      //: panel's sub-tab buttons and filter chips took all twelve, and the
      //: cards under them were never looked at).
      const ctl = (e) => (e.el?.matches?.("button, a[href], [role='button'], [role='tab']") ? 1 : 0);
      for (const edge of edges.filter((e) => e.kind === kind).sort((a, b) => ctl(a) - ctl(b))) {
        //: The first dozen of each kind, top of the page first: enough to
        //: choose from, and a placement stays a few milliseconds.
        used += 1;
        if (used > 12) break;
        const wide = kind === "bar" || kind === "hang";
        //: Along the whole of a long edge, not its right-hand 240px: a dock
        //: the window's width is free only in its middle (INBOX 521).
        const xs = along(Math.max(lo, edge.left + (wide ? 0 : 8)), Math.min(hi, edge.right - (wide ? 0 : 8) - NMB_W), wide ? 40 : 48, wide ? 40 : kind === "dock" ? Math.min(30, Math.max(5, Math.ceil((edge.right - edge.left) / 48))) : 5);
        for (const x of xs) {
          for (const stance of nameMarkBuddyStances(edge, x)) {
            //: Nothing but the top bar's own underside may put it over the
            //: top bar.
            if (stance.y < floor + 2 && !(kind === "hang")) continue;
            out.push({ ...stance, kind, edge, anchor: kind === "bar" || kind === "hang" ? null : edge.el, rank, i });
            i += 1;
          }
        }
      }
    });
    return out;
  }
  Object.assign(K, { NMB_FIT_SCALE, NMB_TUCK_SHARE, NMB_WORDS_PX, nameMarkBuddyCovers, nameMarkBuddyDenseWords, nameMarkBuddyEdges, nameMarkBuddyHits, nameMarkBuddyIndexReset, nameMarkBuddyOrigin, nameMarkBuddyPerches, nameMarkBuddyResetSize, nameMarkBuddyScaleSaved, nameMarkBuddySetSize, nameMarkBuddyShape, nameMarkBuddyShapeAt1, nameMarkBuddyStances, nameMarkBuddyWordsUnder });
  //: The placement's own measures, read-only, for `scratchpad/ui-sweeps/perchall.js` (what a perch covers, what is
  //: free). On `nmb` and not in the list below: this closure's global names are a ratchet (test_global_scope_ratchet).
  Object.assign(nmb.measure ||= {}, { shape: nameMarkBuddyShape, perches: nameMarkBuddyPerches, hits: nameMarkBuddyHits, covers: nameMarkBuddyCovers, wordsUnder: nameMarkBuddyWordsUnder });
  Object.assign(window, { NMB_SIZES, nameMarkBuddyIndexReset, nameMarkBuddyScaleSaved, nameMarkBuddySetSize, nameMarkBuddySizeSelect });
})();
