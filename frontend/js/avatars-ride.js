// avatars-ride.js: dropping, riding a scroller, the band and the glue
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NMB_FEET, NMB_GRIP, NMB_H, NMB_SEAT, NMB_W, nameMarkBuddyChoose, nameMarkBuddyEdges, nameMarkBuddyHits, nameMarkBuddyLedges, nameMarkBuddyObstacles, nameMarkBuddySelector, nameMarkBuddyStances, nameMarkBuddyStepAside, nameMarkBuddyTab, nameMarkBuddyYoursObstacles, nmb } = K;
  function nameMarkBuddyDrop(x, y, reach = 48, bounded = false) {
    //: Put somewhere by you: no wander to come back from.
    nmb.home = null;
    const tab = nameMarkBuddyTab();
    const obstacles = nameMarkBuddyObstacles(tab);
    const edges = nameMarkBuddyEdges(tab);
    const cx = x + NMB_W / 2;
    //: Never into the bottom bar (INBOX 1402): a seat on its top edge left the
    //: 92px box 20px into it, over its buttons, so on the bar it stands.
    const bar = nameMarkBuddyLedges().bottom;
    const lowest = bar ? bar.top - NMB_FEET + 1 : innerHeight - NMB_H + 8;
    const fits = (spot) => spot.x >= 0 && spot.x <= innerWidth - NMB_W && spot.y >= 0 && spot.y <= lowest
      && !nameMarkBuddyHits(spot.x, spot.y, spot.pose, nameMarkBuddyYoursObstacles(obstacles, spot), spot.legs);
    const touch = { sit: NMB_SEAT, stand: NMB_FEET, hang: NMB_GRIP };
    let best = null;
    const consider = (spot, d) => {
      if (d > 80 || (best && d >= best.d)) return;
      const free = fits(spot) ? spot : nameMarkBuddyStepAside({ ...spot }, nameMarkBuddyYoursObstacles(obstacles, spot), Math.max(320, reach));
      if (fits(free) && Math.abs(free.x - spot.x) <= reach) best = { ...free, d: d + Math.abs(free.x - spot.x) / 4 };
    };
    for (const edge of edges) {
      if (edge.type === "side") {
        const middle = y + 46;
        if (middle < edge.top || middle > edge.bottom) continue;
        const ly = Math.min(Math.max(y, edge.top), edge.bottom - NMB_H);
        consider({ kind: "yours", pose: "lean", side: "left", legs: "", x: edge.left - NMB_W + 6, y: ly, edge }, Math.abs(x + NMB_W - 6 - edge.left) + 12);
        consider({ kind: "yours", pose: "lean", side: "right", legs: "", x: edge.right - 6, y: ly, edge }, Math.abs(x + 6 - edge.right) + 12);
        continue;
      }
      //: Along the edge: where it is, held inside the edge's own length.
      const along = Math.min(Math.max(cx, edge.left + NMB_W / 2 - 8), edge.right - NMB_W / 2 + 8);
      const dx = Math.abs(along - cx);
      for (const stance of nameMarkBuddyStances(edge, along - NMB_W / 2)) {
        if (stance.legs === "peek") continue;
        const dy = Math.abs(y + touch[stance.pose] - edge.y);
        consider({ kind: "yours", ...stance, edge }, Math.hypot(dx, dy) + (stance.alt || 0) * 10);
      }
    }
    if (best) return best;
    let fall = null;
    for (const edge of edges) {
      if (edge.type !== "top" || cx < edge.left || cx > edge.right) continue;
      const sx = Math.min(Math.max(x, edge.left - 16), edge.right - NMB_W + 16);
      for (const stance of nameMarkBuddyStances(edge, sx)) {
        if (stance.y < y || stance.legs === "peek") continue;
        const d = stance.y - y + (stance.alt || 0) * 10;
        //: A little along the edge is still "below": the nearest free place
        //: within 96px of where it was let go.
        const spot = fits(stance) ? stance : nameMarkBuddyStepAside({ ...stance, edge }, nameMarkBuddyYoursObstacles(obstacles, { ...stance, edge }));
        if (Math.abs(spot.x - sx) > 96 || !fits(spot)) continue;
        if (!fall || d < fall.d) fall = { kind: "yours", ...spot, edge, d, falls: true };
      }
    }
    if (fall) return fall;
    //: **It always ends on a perch** (INBOX 1640, the owner: "it now just
    //: floats on my screen when on the app and doesnt actually perch"; measured
    //: throwsettle1402.js: 4 of 7 throws ended in open air, over a widget's
    //: words or 8px above the bar). Nothing under it to fall to, or the bar's
    //: buttons in the way of a stance: the nearest perch to where it was let
    //: go (the chooser, a toss's weight of 4, never over words). Only a tab
    //: with no perch at all (the chooser has none) leaves it in open air, as
    //: before: stepped aside from a control, or just above the bar's buttons.
    //: `bounded` (a thrown landing, INBOX 1402 again: the chooser took it 245 to
    //: 594px across the screen): no tab-wide search, null for the caller to
    //: widen on its own terms (`nameMarkBuddyThrowSpot`).
    if (bounded) return null;
    const near = nameMarkBuddyChoose(tab, obstacles, [x, y], 4, true);
    if (near) return near;
    const at = { kind: "yours", pose: "float", legs: "", x, y: Math.min(y, lowest) };
    if (!nameMarkBuddyHits(at.x, at.y, "float", obstacles)) return at;
    const onBar = bar && nameMarkBuddyHits(at.x, at.y, "float", obstacles.filter((b) => b.top >= bar.top));
    for (let up = 8; onBar && up <= 120 && at.y - up >= 0; up += 8) {
      if (!nameMarkBuddyHits(at.x, at.y - up, "float", obstacles)) return { ...at, y: at.y - up };
    }
    return nameMarkBuddyStepAside(at, obstacles);
  }

  //: **Where it is drawn: one `transform` on the host.** Its `left` and
  //: `top` stay 0, so following a panel every frame is a compositor change and
  //: never a layout; a walk, a hop and a drag ride on top through `translate`,
  //: which adds to it.
  //: `x` and `y` are always where it is in the window, which is what every
  //: choice here reasons in; riding a scroll area, it is drawn at that point
  //: in the area's own content, which the browser then scrolls.
  function nameMarkBuddyPut(buddy, x, y) {
    nmb.x = x;
    nmb.y = y;
    const r = nmb.ride;
    nmb.lx = r ? x - r.left : x;
    nmb.ly = r ? y - r.top + nmb.place.client(r.el).st : y;
    buddy.style.transform = `translate(${nmb.lx}px, ${nmb.ly}px)`;
    if (nmb.menuPlace && nameMarkBuddyMenuOpen()) nmb.menuPlace();
    //: Read at call time: avatars-notice.js, which owns the pointer watch, loads after this file.
    K.nameMarkBuddyPointer?.mark();
  }

  //: The lean of a carried or flying companion, against the pull: the body by
  //: 0.4 deg a unit and each leg by 1 deg, 0 clearing it. Written to the
  //: elements that wear it, not as a custom property on #nm-buddy: an inherited
  //: property set every frame restyled the whole drawing, and a thrown Atlas ran
  //: at 29 frames in 1.6 s against 92 without it (test_companion_motion.py).
  function nameMarkBuddySway(buddy, sway) {
    const lean = Math.round(sway * 10) / 10;
    for (const el of buddy.querySelectorAll(".nm-figure:not(.nmb-fig-leaving), .nmb-leg")) {
      el.style.rotate = lean ? `${el.classList.contains("nmb-leg") ? lean : lean * 0.4}deg` : "";
    }
  }

  //: **Leaves with its panel, like the page does** (INBOX 426 x, the owner:
  //: "if I scroll really fast the companion will just float in the corner
  //: ... then it will disappear"). On a panel inside a scroll area it rides
  //: in that area: the band is moved into the area's own content (absolute
  //: at its corner, the area made its containing block by `.nmb-ridden`),
  //: so the browser scrolls it with the panel in the same frame, however fast, with no script and no timeline in the way, and the
  //: area clips it as it clips the panel. It goes out of sight with its
  //: panel and is still there when the panel comes back. It moves to a new
  //: perch only on its own beat (`nameMarkBuddySeen`).
  //: It was a `ScrollTimeline` on a band under `<html>` (L-general-173): on
  //: Chrome 159 the rider swung a frame against its card at a gesture's start
  //: and turn (3 to 13 off frames a companionsmooth run, red on about 40% of
  //: CI runs) with every surface of the page hidden, and in the area it was
  //: 0 in 7 runs at the same cost.
  function nameMarkBuddyRide(scroller, x = nmb.x, y = nmb.y) {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || !nmb.band || nmb.visit) return;
    const want = scroller || null;
    if ((nmb.ride?.el || null) !== want) {
      nmb.ride = want ? { el: want } : null;
      if (!want) nameMarkBuddyLodge();
    }
    if (nmb.ride) nameMarkBuddyRideBox(true);
    if (Number.isFinite(x) && Number.isFinite(y)) nameMarkBuddyPut(buddy, x, y);
    if (!nmb.ride) return;
    nmb.ride.s0 = nmb.place.client(nmb.ride.el).st;
    nameMarkBuddyRest();
  }

  //: **Whole where it rests** (L-general-173): the area clips what it holds,
  //: and a figure put near its edge reached past it before the ride, its head
  //: over a bar above the area, its feet over the empty strip to the bar
  //: below (L-ui-modernisation-253). So at the scroll it was put at, a figure
  //: the area would cut waits under `<html>`, uncut; the area's next scroll
  //: takes it back in (avatars-travel.js), to be cut with its panel as it
  //: goes, and the scroll's end back at that place takes it out again.
  function nameMarkBuddyRestsWhole() {
    const r = nmb.ride;
    if (!r || nmb.aloft || r.left === undefined || !r.el.isConnected) return false;
    const st = nmb.place.client(r.el).st;
    if (!(Math.abs(st - r.s0) < 1)) return false;
    const over = nameMarkBuddyOverhang();
    const x = r.left + nmb.lx;
    const y = r.top + nmb.ly - st;
    return y - over.top < Math.max(r.lo, r.top) || y + NMB_H + over.bottom > r.top + r.ch || x - over.left < r.left || x + NMB_W + over.right > r.left + r.cw;
  }
  function nameMarkBuddyRest() {
    const whole = nameMarkBuddyRestsWhole();
    if (whole === Boolean(nmb.whole)) return;
    nmb.whole = whole;
    nameMarkBuddyLodge();
  }

  //: **Where the band is: in the area it rides, or under `<html>`.** Both put
  //: its corner at the same point (the area's content corner, scrolled), so
  //: `nameMarkBuddyPut`'s transform is right either way. Under `<html>` it is
  //: fixed there by script: out of a ride (at the window's corner), and while a
  //: move plays (`nameMarkBuddyAloft`: a move is whole in the air, and the area
  //: would clip it). Into the area it goes once the task's writes are done (a
  //: microtask), so a move that lifts it in the same task never moves it twice:
  //: every node moved under `<body>` re-asks the page's `:has()` subjects
  //: (INBOX 1726). Out of it, at once. `moveBefore` keeps the figure's own
  //: animations running across the move; a browser without it restarts them.
  function nameMarkBuddyLodge() {
    const band = nmb.band;
    const r = nmb.ride;
    if (!band) return;
    if (!r) {
      nameMarkBuddyRidden(null);
      nmb.whole = false;
    }
    const area = r && !nmb.aloft && !nmb.whole && r.el.isConnected ? r.el : null;
    if (band.parentNode === area) return;
    if (band.parentNode !== document.documentElement) nameMarkBuddyMoveBand(band, document.documentElement);
    band.classList.remove("nmb-riding");
    band.style.height = "";
    const top = r ? r.top - nmb.place.client(r.el).st : 0;
    band.style.left = r ? `${r.left}px` : "";
    band.style.top = r ? `${top}px` : "";
    if (r) band.style.clipPath = nmb.aloft === "cut" ? K.nameMarkBuddyAloft.cut(r, top) : "";
    if (!area || nmb.lodgeQueued) return;
    nmb.lodgeQueued = true;
    queueMicrotask(() => {
      nmb.lodgeQueued = false;
      const now = nmb.ride;
      if (!now || nmb.aloft || nmb.whole || !now.el.isConnected || band.parentNode === now.el || !band.isConnected) return;
      nameMarkBuddyRidden(now.el);
      nameMarkBuddyMoveBand(band, now.el);
      band.classList.add("nmb-riding");
      band.style.left = band.style.top = band.style.clipPath = "";
      band.style.height = `${now.sh}px`;
    });
  }
  //: The area it rides is the band's containing block (`.nmb-ridden`, a `position: relative` of no weight):
  //: kept while the band is lifted out for a move, so the area is not laid out again for every move.
  function nameMarkBuddyRidden(el) {
    if (nmb.ridden === el) return;
    nmb.ridden?.classList.remove("nmb-ridden");
    el?.classList.add("nmb-ridden");
    nmb.ridden = el || null;
  }
  //: The page's watch of `<body>` (`nameMarkBuddyBuild`), riding: an area emptied whole (a new chat's
  //: `replaceChildren`) takes the band along, so it is back under `<html>` before the frame, off the ride (its
  //: perch went with it and the follow places it again); and its own drawing's changes are not covers.
  function nameMarkBuddyBodyRecords(records) {
    const band = nmb.band;
    if (!band || band.parentNode === document.documentElement) return records;
    if (!band.isConnected) {
      nmb.ride = null;
      document.documentElement.appendChild(band);
      nameMarkBuddyLodge();
      return records;
    }
    return records.filter((r) => !band.contains(r.target));
  }
  function nameMarkBuddyMoveBand(band, parent) {
    try {
      if (typeof parent.moveBefore === "function" && band.isConnected && parent.isConnected) return parent.moveBefore(band, null);
    } catch {
      //: Refused (a browser that cannot move it here): appended, its figure's loops start over.
    }
    parent.appendChild(band);
  }

  //: The area's content corner in the window, and the band's height in it
  //: (the area's whole scroll height, so the band clips nothing of the
  //: area's content and a figure low on the last panel never lengthens the
  //: scroll). `fresh` measures again the lines the look and the aloft cut
  //: use: the top of what is seen of the area (under the top bar and any bar
  //: that sticks in it, `nameMarkBuddyBand`) and the bars' own edges, whole
  //: px (a cut on a fraction left a row of figure over the bar's last pixel).
  //: Otherwise only the area's own box is read.
  function nameMarkBuddyRideBox(fresh = false) {
    const r = nmb.ride;
    const band = nmb.band;
    if (!r || !band) return;
    const inside = band.parentNode === r.el;
    //: Its own height is part of the area's scroll height: none for the read, or a page made shorter
    //: (a filter, a note deleted) would keep its old length to scroll through.
    if (inside) band.style.height = "0px";
    const box = nmb.place.rect(r.el);
    const own = nmb.place.client(r.el);
    if (inside) band.style.height = `${own.sh}px`;
    //: A class list written whole (`className =`) takes the area's containing block with it: put back.
    if (inside && !r.el.classList.contains("nmb-ridden")) r.el.classList.add("nmb-ridden");
    if (fresh || r.lo === undefined) {
      const { lo, hi } = nameMarkBuddyBand(r.el, nmb.glue?.el);
      const bars = nameMarkBuddyLedges();
      r.barLo = bars.top ? Math.ceil(bars.top.bottom) : 0;
      r.barHi = bars.bottom ? Math.floor(bars.bottom.top) : innerHeight;
      r.lo = lo;
      r.hi = hi;
    }
    const left = box.left + own.cl;
    const top = box.top + own.ct;
    if (left === r.left && top === r.top && own.sh === r.sh && own.ch === r.ch && own.cw === r.cw) return;
    Object.assign(r, { left, top, sh: own.sh, ch: own.ch, cw: own.cw });
    if (!inside) nameMarkBuddyLodge();
  }

  //: How far the drawing reaches past its 64 by 92 box, per side, in px.
  //: The box is not the drawing: at the Large size the figure is scaled up
  //: about the point it touches its perch, and Atlas's rings and tail reach
  //: past the box as drawn (the owner, with the README's companion shot: "the
  //: atlas avatar gets cut off at the top"; measured, the figure's top at y=55
  //: against a band cut at 77).
  //: Worked out from the size and the pose's pivot (the same origins as the
  //: CSS in characters-lazy.css, `.nm-buddy-face`), not measured: a placement
  //: often lands while the figure is mid-way through its appear, and a rect
  //: read then is the small one. `ART_REACH` is the drawing's own reach past
  //: its box at size 1, rings and glow included.
  function nameMarkBuddyOverhang(poseNow = undefined) {
    const buddy = document.getElementById("nm-buddy");
    const ART_REACH = 10;
    const s = Math.max(0.7, nmb.scale || 1);
    const pose = poseNow ?? buddy?.dataset.pose;
    //: The JS value is the one the CSS gives `--nmb-edge` for the pose (MoveTo); asking the style for it restyled the drawing.
    const edge = buddy ? nmb.edgeLine : NaN;
    const oy = pose === "hang" ? 5 : pose === "float" ? NMB_H / 2 : Number.isFinite(edge) ? edge : NMB_H - 20;
    const reach = ART_REACH * s;
    const grow = (n) => Math.ceil(Math.max(0, n) + reach);
    return { top: grow(oy * (s - 1)), bottom: grow((NMB_H - oy) * (s - 1)), left: grow((NMB_W / 2) * (s - 1)), right: grow((NMB_W / 2) * (s - 1)) };
  }

  //: **Out of sight with its panel, it is simply not drawn** (INBOX 1673; it
  //: used to ask for a new place 1.6s after, and a scroll out and back moved it
  //: five times in 38s, every one a poof from a start nobody could see). It
  //: stays where its panel is; the time out of your view is its loneliness
  //: (`nmb.lonelyTouch`), and its own mind brings it over after a few
  //: minutes (`nameMarkBuddyMind`). A perch that went while it was out of sight
  //: is looked at when it is seen again.
  function nameMarkBuddySeen(seen) {
    nmb.outOfSight = !seen;
    if (nmb.away) return;
    nmb.lonelyTouch(!seen);
    if (seen && nmb.owed) {
      nmb.owed = "";
      nameMarkBuddyQueuePlace();
    }
  }

  //: The box a panel scrolls in: its nearest ancestor that scrolls, or the
  //: window.
  //: `known` (a Map one sweep keeps): what each ancestor led to, so a page of words asks each ancestor's style once.
  function nameMarkBuddyScroller(el, known = null) {
    //: Found by the placement's read, before its writes (`nmb.place.read`): walked again after
    //: them, each ancestor's overflow and scroll height was a forced restyle (owner log
    //: 2026-11-30: release 87ms, 77 of it layout; 96 to 209ms of 919 elements at 4x).
    if (nmb.place.areas?.has(el)) return nmb.place.areas.get(el);
    const passed = [];
    let found = null;
    for (let node = el?.parentElement; node && node !== document.body && node !== document.documentElement; node = node.parentElement) {
      if (known?.has(node)) {
        found = known.get(node);
        break;
      }
      passed.push(node);
      const cs = getComputedStyle(node);
      if (/(auto|scroll|overlay)/.test(cs.overflowY) && node.scrollHeight > node.clientHeight + 1) {
        found = node;
        break;
      }
    }
    if (known) for (const node of passed) known.set(node, found);
    return found;
  }

  //: The band a perch can be seen in: between the top bar and the bottom
  //: bar, inside the panel's own scroll box, and under any bar that sticks
  //: at the top of it (the Notes sub-tabs, the chat's toolbar), measured
  //: where that bar sticks. Only the panel's own ancestors' earlier siblings
  //: are looked at, so this stays a few dozen reads, once per perch.
  //: Widest empty strip above the bottom bar treated as part of it: more than
  //: Timeline's measured 45px, less than a composer or dock.
  const NMB_STRIP_PX = 48;
  function nameMarkBuddyBand(scroller, el = null) {
    //: Worked out in the placement's read, before its writes (`nmb.place.read`): the sticky bars'
    //: styles below, read after them, were the release's forced restyle (377ms at 4x, 2026-11-30).
    const kept = el && nmb.place.bands?.get(el);
    if (kept && kept.scroller === scroller) return { lo: kept.lo, hi: kept.hi };
    const { top, bottom } = nameMarkBuddyLedges();
    let lo = top ? top.bottom : 0;
    let hi = bottom ? bottom.top : innerHeight;
    const box = scroller ? nmb.place.rect(scroller) : undefined;
    if (box && box.height) {
      lo = Math.max(lo, box.top);
      hi = Math.min(hi, box.bottom);
      //: An empty strip between the area and the bottom bar (Timeline 45px,
      //: Notes and Library 15px at 1280x800) hides nothing, so the cut is the
      //: bar's top: cut at the area, the owner saw a dark band above the bar
      //: hide the companion's lower half (L-ui-modernisation-253).
      if (bottom && bottom.top - box.bottom >= 0 && bottom.top - box.bottom <= NMB_STRIP_PX) hi = bottom.top;
    }
    const mine = el ? nmb.place.rect(el) : undefined;
    for (let node = el; mine && node && node !== scroller && node !== document.body; node = node.parentElement) {
      for (let sib = node.previousElementSibling, n = 0; sib && n < 12; sib = sib.previousElementSibling, n += 1) {
        const cs = getComputedStyle(sib);
        if (cs.position !== "sticky" || cs.top === "auto") continue;
        const r = sib.getBoundingClientRect();
        if (r.height > 160 || r.right <= mine.left || r.left >= mine.right) continue;
        lo = Math.max(lo, (box ? box.top : 0) + parseFloat(cs.top) + r.height);
      }
    }
    return { lo, hi };
  }

  //: **A placement reads its panel's boxes before it writes** (INBOX 1620: `avatars.js` setTimeout
  //: 2249ms, 2167 of it forced layout). `nameMarkBuddyMoveTo` set the figure's size, put it and
  //: toggled the band, and only then did `nameMarkBuddyGlue` and `nameMarkBuddyRideBox` read the
  //: panel's and its scroller's rects, so each paid for a whole page layout the writes had dirtied
  //: (two of 130 to 150ms at 4x CPU a placement). `nmb.place.read` takes them first, and
  //: the readers below answer from it until the placement's stack unwinds (the panel itself does
  //: not move in a placement: only the figure and its band do).
  nmb.place = {
    boxes: null,
    sizes: null,
    areas: null,
    bands: null,
    rect(el) {
      return this.boxes?.get(el) || el.getBoundingClientRect();
    },
    //: A scroller's client box and scroll, read with its rect (INBOX 1634: the band's and `Put`'s
    //: reads of them came after the ride's writes, two more whole-page layouts on a landing).
    client(el) {
      return this.sizes?.get(el) || { cl: el.clientLeft, ct: el.clientTop, st: el.scrollTop, sh: el.scrollHeight, ch: el.clientHeight, cw: el.clientWidth };
    },
    //: A microtask's end of a stack's boxes leaves a held set alone; `free(true)` is the holder letting go.
    free(holder = false) {
      if (this.held && !holder) return;
      this.held = false;
      this.boxes = this.sizes = this.areas = this.bands = null;
    },
    glueEl(spot) {
      return spot.kind === "pinned" ? null : spot.anchor || (spot.edge && !["bar", "hang"].includes(spot.edge.kind) ? spot.edge.el : null);
    },
    //: Taken once in a stack: a caller that read first (a release, before its writes) keeps its boxes, and
    //: the placement it calls adds only what is missing (INBOX 1698-lag: the ledges' rects read after the
    //: release's writes were 76 to 161ms of forced layout at 4x, every drop).
    //: `hold`: kept until `free()` instead of for this stack. A throw's landing reads them in idle time during the flight and
    //: lands on them (L-general-1005: the landing's own read came after the flight's per-frame writes, 86 to 107ms at 4x).
    read(spot, hold = false) {
      //: A held set a flight never landed on (a catch in the air) is stale after the longest flight.
      if (this.held && performance.now() - this.heldAt > 6000) this.free(true);
      if (!this.boxes) {
        this.boxes = new Map();
        this.sizes = new Map();
        this.areas = new Map();
        this.bands = new Map();
        if (hold) {
          this.held = true;
          this.heldAt = performance.now();
        }
        else queueMicrotask(() => this.free());
      }
      //: The two ledges the band is cut by (`nameMarkBuddyLedges`).
      for (const id of ["top-bar", "phone-tab-dock", "status-bar"]) {
        const bar = document.getElementById(id);
        if (bar && !this.boxes.has(bar)) this.boxes.set(bar, bar.getBoundingClientRect());
      }
      const el = this.glueEl(spot);
      if (!el?.isConnected || this.boxes.has(el)) return;
      this.boxes.set(el, el.getBoundingClientRect());
      const scroller = nameMarkBuddyScroller(el);
      this.areas.set(el, scroller);
      if (scroller && !this.boxes.has(scroller)) {
        this.boxes.set(scroller, scroller.getBoundingClientRect());
        this.sizes.set(scroller, { cl: scroller.clientLeft, ct: scroller.clientTop, st: scroller.scrollTop, sh: scroller.scrollHeight, ch: scroller.clientHeight, cw: scroller.clientWidth });
      }
      this.bands.set(el, { scroller, ...nameMarkBuddyBand(scroller, el) });
    },
  };

  //: **Held to its perch** (INBOX 426 g, m, n, o; the owner: "if it is
  //: sitting on a pannel and I scroll or that panel moves it might fall or
  //: move with the panel. it needs to be smooth, unintrusive"). A perch on a
  //: panel (a card, a dock, a widget, your spot on one) keeps the companion's
  //: offset from that panel's corner and the line it touches (its seat, its
  //: soles, its hands), and `nameMarkBuddyFollow` puts it back at that offset
  //: whenever the panel moves: in the same frame as a scroll, and every frame
  //: while anything on the page is moving. The two bars and open air hold
  //: nothing: they do not move.
  function nameMarkBuddyGlue(spot, x, y) {
    //: A drop carries its edge rather than an anchor; the bars hold nothing.
    const el = nmb.place.glueEl(spot);
    const box = el?.isConnected ? nmb.place.rect(el) : null;
    if (!box || (!box.width && !box.height)) {
      nmb.glue = null;
      nameMarkBuddyRide(null, x, y);
      nameMarkBuddyWatch();
      return;
    }
    const scroller = nameMarkBuddyScroller(el);
    nmb.glue = {
      el, sel: nameMarkBuddySelector(el), w: box.width, cls: el.className, dx: x - box.left, dy: y - box.top,
      scroller, band: null, pose: spot.pose, legs: spot.legs || "", lost: false, held: false,
      //: On a board's object it keeps its share of the object's width, not a
      //: pixel offset: a zoom out shrinks the object under a fixed offset and
      //: leaves it standing in the air beside it (INBOX 1629).
      fx: el.matches(".wb-object") && box.width ? (x + NMB_W / 2 - box.left) / box.width : undefined,
    };
    //: A plain topic is stood on at its words, a few px below its box: that offset scales with the
    //: zoom too (INBOX 1686), or a zoom out leaves the seat that much above the words.
    const words = nmb.glue.fx !== undefined && el.matches('[data-shape="none"], [data-shape="underline"]') ? el.querySelector(".wb-map-text, .wb-text-content") : null;
    if (words) {
      nmb.glue.ty = words.getBoundingClientRect().top - box.top;
      nmb.glue.dy0 = nmb.glue.dy - nmb.glue.ty;
      nmb.glue.w0 = box.width;
    }
    nameMarkBuddyGlueBand(nmb.glue, y);
    nameMarkBuddyRide(nameMarkBuddyScrollsWith(el, scroller) ? scroller : null, x, y);
    nameMarkBuddyWatch();
  }

  //: Whether a panel really moves with its area's scroll: not a bar that
  //: sticks in it (the Notes sub-tabs, a chat toolbar) or anything inside
  //: one, and nothing fixed. Riding one of those, the companion was carried
  //: off by a scroll its panel ignored (measured: 120px off its sticking
  //: panel for two frames).
  function nameMarkBuddyScrollsWith(el, scroller) {
    if (!scroller) return false;
    for (let node = el; node && node !== scroller; node = node.parentElement) {
      const pos = getComputedStyle(node).position;
      if (pos === "sticky" || pos === "fixed") return false;
    }
    return true;
  }

  //: The band its whole figure may be carried through, widened to take in
  //: where it was put: a perch chosen with its head a little over a sticking
  //: bar is not "out of sight" the moment it is taken.
  function nameMarkBuddyGlueBand(g, y) {
    const band = nameMarkBuddyBand(g.scroller, g.el);
    g.band = { lo: Math.min(band.lo, y), hi: Math.max(band.hi, y + NMB_H) };
    return g.band;
  }
  Object.assign(K, { nameMarkBuddyBand, nameMarkBuddyBodyRecords, nameMarkBuddyDrop, nameMarkBuddyGlue, nameMarkBuddyGlueBand, nameMarkBuddyOverhang, nameMarkBuddyPut, nameMarkBuddyLodge, nameMarkBuddyRest, nameMarkBuddyRestsWhole, nameMarkBuddyRide, nameMarkBuddyRideBox, nameMarkBuddyScroller, nameMarkBuddyScrollsWith, nameMarkBuddySeen, nameMarkBuddySway });
  Object.assign(window, { nameMarkBuddyDrop, nameMarkBuddyPut, nameMarkBuddyRide, nameMarkBuddySway });
})();
