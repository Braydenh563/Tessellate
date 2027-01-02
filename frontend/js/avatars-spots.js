// avatars-spots.js: choosing where it stands: spots, restore and step aside
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const kst = K.st;
  const { NMB_FEET, NMB_FIT_SCALE, NMB_GRIP, NMB_GUTTER, NMB_H, NMB_SEAT, NMB_TUCK_SHARE, NMB_W, NMB_WORDS_PX, nameMarkBuddyCovers, nameMarkBuddyDenseWords, nameMarkBuddyHits, nameMarkBuddyLedges, nameMarkBuddyPerchShown, nameMarkBuddyPerches, nameMarkBuddyShape, nameMarkBuddyShown, nameMarkBuddyWordsUnder, nmb } = K;
  //: Dropped when the choosing call's stack unwinds, however it returns: the page can move after.
  //: A choice made in pieces (`nameMarkBuddyInPieces`) goes on from what its last piece read.
  nmb.freshCaches = () => {
    kst.nmbCoverCache = new Map();
    nmb.wordsCache = nmb.piece?.words || new Map();
    nmb.cells = nmb.piece?.cells || new Map();
    queueMicrotask(() => {
      nmb.wordsCache = null;
      nmb.cells = null;
    });
  };
  //: The best free perch: never over a control, then the least text hidden,
  //: then the tab's preference, then the right-hand end. The perch it is on
  //: already wins a close call, so a page that shifts a little does not send
  //: it pacing.
  //: **A placement has a budget** (INBOX 1575): 36 perches (120 on a tab change) at up to twenty hit
  //: tests each took 2 to 7 s of a Library, Timeline or Dashboard switch at 4x CPU, in the lag log
  //: `avatars.js go 540ms` and `setTimeout 749ms`. Perches come in the tab's own order of preference,
  //: so the search stops at the budget with the best found so far: 180 hit tests (the same on any
  //: machine, so the choice does not change with the load) or, for a machine where each is slow, 100ms.
  //: The retry at the smaller size gets its own, smaller, budget.
  //: (`nmb.budget`: the numbers, and what is left of them.)
  function nameMarkBuddyChoose(tab, obstacles, near = null, per = 12, visit = false) {
    let best = null;
    let soiled = null;
    let smallSoiled = null;
    let scored = 0;
    //: The retry at the smaller size (below) sets its own; every other entry starts a new budget.
    if (!nmb.fitting) {
      nmb.budget.until = performance.now() + nmb.budget.ms;
      nmb.budget.left = nmb.budget.hits;
    }
    nmb.freshCaches();
    for (const perch of nameMarkBuddyPerches(tab, near && per < 12 ? near[0] : null, visit)) {
      if (scored > 0 && (nmb.budget.left <= 0 || performance.now() > nmb.budget.until)) break;
      if (perch.x < 0 || perch.y < 0 || perch.y + NMB_H > innerHeight + 2) continue;
      if (perch.legs === "peek" && nmb.rectHits(perch.x, perch.y, obstacles)) continue;
      const here = perch.kind === nmb.perch && perch.pose === nmb.pose && Math.abs(perch.x - nmb.x) < 24 && Math.abs(perch.y - nmb.y) < 24;
      //: Near (a panel scrolled away, a new tab): every 12px of the way costs
      //: a point, so a perch a screen away has to be much better to be chosen.
      //: A toss asks for 4: where it comes down matters three times as much
      //: as the tab's preferred kind of perch.
      const way = near ? Math.hypot(perch.x - near[0], perch.y - near[1]) / per : 0;
      const ceiling = 100 - perch.rank * 9 - perch.i * 0.2 - (perch.alt || 0) * 3 + (here ? 4 : 0) - way;
      //: Its best score is with nothing under it; when even that cannot beat
      //: the best so far, it is not sampled at all (INBOX 426 x: the sampling
      //: is a hit test a point, and a choice with `near` took 176ms).
      if (best && ceiling <= best.score) {
        scored += 1;
        if (scored >= (near ? 120 : 36)) break;
        continue;
      }
      if (nameMarkBuddyHits(perch.x, perch.y, perch.pose, obstacles, perch.legs)) continue;
      const covers = nameMarkBuddyCovers(perch.x, perch.y, perch.pose, perch.legs);
      //: Any words under it at all cost more than a step along the ledge:
      //: sampling is sparse, and one hit is usually a word half hidden. A
      //: perch over words is kept only as the last resort: any clean one wins.
      perch.score = ceiling - (covers ? 25 + covers * 120 : 0);
      if (covers) {
        //: Marked, so the smaller-size retry and the per-tab pick do not take it for a clean one (L-ui-modernisation-1360).
        perch.words = covers;
        if (!soiled || perch.score > soiled.score) soiled = perch;
        scored += 1;
        if (scored >= (near ? 120 : 36)) break;
        continue;
      }
      scored += 1;
      if (!best || perch.score > best.score) {
        //: Clean by the samples; measured before it may win.
        const words = Math.max(nameMarkBuddyWordsUnder(perch.x, perch.y, perch.pose, perch.legs), nameMarkBuddyDenseWords(tab, perch.x, perch.y, perch.pose, perch.legs));
        if (words > NMB_WORDS_PX) {
          perch.score = ceiling - 25 - Math.min(120, words / 20);
          perch.words = words;
          if (!soiled || perch.score > soiled.score) soiled = perch;
          if (scored >= (near ? 120 : 36)) break;
          continue;
        }
        best = perch;
      }
      if ((!near && perch.rank === 0) || scored >= (near ? 120 : 36)) break;
    }
    kst.nmbCoverCache = null;
    //: **A resting cat does not settle on a tab's own dock or card** (INBOX 1674, the reviewer's rapid run: a
    //: Library or Timeline page left the window's perches over words or controls, the clean card won, and
    //: every tab change after it cut the cat). Below, it takes the window's own tuck behind the bottom bar
    //: (eyes over the page, on every tab, clear of controls) or the hang/bar at the smaller size, and keeps
    //: the tab's perch only when neither is clear. A visit (`visit`) is the one thing that goes to the tab's own.
    const settling = !!best && !visit && !nmb.fitting && ["dock", "card", "under"].includes(best.kind);
    if (best && !settling) return best;
    //: **Smaller where space is small** (the owner, 2026-09-27: "size and
    //: proportion depend on the perch; it scales down where space is small
    //: and never overlaps text"). Nothing clean at its own size: the same
    //: search at `NMB_FIT_SCALE`, and a clean edge found so is taken with
    //: that size (`spot.fit`, applied by `nameMarkBuddyMoveTo`, eased).
    if (!settling && !nmb.fitting && (nmb.scale || 1) > NMB_FIT_SCALE + 0.05) {
      //: Each size's walk is kept and put back (B57: a throw's landing walked 600 elements three times in flight); its own function so this one stays small.
      const small = (() => {
        const saved = nmb.scale || 1;
        nmb.fitting = true;
        nmb.scale = NMB_FIT_SCALE;
        const full = { index: kst.nameMarkBuddyIndex, covers: nmb.covers };
        const fit = nmb.fitIndex?.tab === tab ? nmb.fitIndex : null;
        try {
          kst.nameMarkBuddyIndex = fit ? fit.index : null;
          nmb.covers = fit ? fit.covers : null;
          nmb.budget.until = performance.now() + nmb.budget.fitMs;
          nmb.budget.left = nmb.budget.fitHits;
          return nameMarkBuddyChoose(tab, obstacles, near, per, visit);
        } finally {
          nmb.scale = saved;
          nmb.fitting = false;
          nmb.fitIndex = kst.nameMarkBuddyIndex ? { tab, index: kst.nameMarkBuddyIndex, covers: nmb.covers } : null;
          kst.nameMarkBuddyIndex = full.index;
          nmb.covers = full.covers;
        }
      })();
      //: The small size's own last resort competes below, measured at that size.
      if (small && !small.words && !["corner"].includes(small.kind) && small.legs !== "peek") return { ...small, fit: NMB_FIT_SCALE };
      //: Anything else it found is a last resort at that size, and competes below on its words.
      if (small) smallSoiled = { ...small, fit: NMB_FIT_SCALE };
    }
    //: **Never over words when it can help it**: nothing clean on any edge
    //: (a small window, a page of text), it tucks behind the bottom bar with
    //: only its eyes over it, at the free end, or stands in the corner; a
    //: perch over words is the last of all, and the one with the fewest.
    const { bottom } = nameMarkBuddyLedges();
    const fallbacks = [];
    if (bottom) {
      for (let x = innerWidth - NMB_GUTTER - NMB_W; x >= NMB_GUTTER; x -= 96) fallbacks.push({ kind: "bar", pose: "sit", legs: "peek", x, y: bottom.top - NMB_SEAT, edge: { el: bottom.el, type: "top", kind: "bar", y: bottom.top } });
    }
    if (settling) return nameMarkBuddyRestSpot(tab, obstacles, near, fallbacks, best);
    //: With no bar at the foot of the page it stands on the window's own edge, not a gutter over it.
    const corner = { kind: "corner", pose: "stand", legs: "", x: innerWidth - NMB_GUTTER - NMB_W, y: bottom ? bottom.top - NMB_FEET - NMB_GUTTER : innerHeight - NMB_FEET };
    fallbacks.push(corner);
    //: A peek is checked too now (`nameMarkBuddyHits`): its eyes were over
    //: New note on the phone (INBOX 521, perchall.js).
    const over = bottom ? obstacles.filter((box) => box.top < bottom.top - 2) : obstacles;
    const clear = (spot) => !nameMarkBuddyHits(spot.x, spot.y, spot.pose, obstacles, spot.legs);
    for (const spot of [...fallbacks.filter((f) => !nmb.rectHits(f.x, f.y, obstacles)), ...fallbacks]) {
      if (!clear(spot)) continue;
      if (nameMarkBuddyWordsUnder(spot.x, spot.y, spot.pose, spot.legs) <= NMB_WORDS_PX && nameMarkBuddyDenseWords(tab, spot.x, spot.y, spot.pose, spot.legs) <= NMB_WORDS_PX) return spot;
    }
    //: **Never the corner over a control** (INBOX 443): on the phone's Chat,
    //: with an answer filling the pane down to the dock, there was no clean
    //: edge and the corner was taken anyway, over Send by 32px
    //: (companionchat.js, 390). Tucked behind the bottom bar, only its eyes
    //: show, over words at worst and never over a control.
    //: **Nothing clean: the fewest words** (the owner's rule, L-ui-modernisation-1360): the covered perch, the clear peeks and the
    //: corner compete on the words under them, not on the order they were found in.
    const rest = [...(soiled ? [soiled] : []), ...(smallSoiled ? [smallSoiled] : []), ...fallbacks.filter((spot) => spot.legs === "peek" && clear(spot)), ...(clear(corner) ? [corner] : [])];
    const under = (spot, boxes) => nameMarkBuddyShape(spot.x, spot.y, spot.pose, spot.legs).reduce((sum, p) => sum + boxes.reduce((s, b) => s + Math.max(0, Math.min(p.right, b.right) - Math.max(p.left, b.left)) * Math.max(0, Math.min(p.bottom, b.bottom) - Math.max(p.top, b.top)) / Math.max(1, (b.right - b.left) * (b.bottom - b.top)), 0), 0);
    if (soiled || smallSoiled) return nameMarkBuddyOverWords(tab, obstacles, rest, fallbacks, (spot) => under(spot, over));
    //: None clear: never under a button floating over the page (the list
    //: scrolls out from under it, New note does not), then the least share
    //: of any control hidden.
    const floating = [...document.querySelectorAll(".dock-fab, #scroll-top.visible, .chat-jump-latest:not(.hidden)")].map((el) => nameMarkBuddyShown(el)).filter(Boolean);
    const harm = (spot) => (under(spot, floating) > 0 ? 100 : 0) + under(spot, over);
    const lowest = Math.min(...fallbacks.filter((spot) => spot.legs === "peek").map(harm));
    const tucked = nameMarkBuddyFewest(tab, fallbacks.filter((spot) => spot.legs === "peek" && harm(spot) <= lowest + 0.05));
    return nameMarkBuddyFewest(tab, [tucked, ...(smallSoiled ? [smallSoiled] : []), ...(clear(corner) ? [corner] : [])].filter(Boolean)) || corner;
  }

  //: A peek over the bar with no words under it, hiding at most `NMB_TUCK_SHARE` of any control.
  function nameMarkBuddyBarTuck(tab, fallbacks, share) {
    return fallbacks.find((spot) => spot.legs === "peek" && share(spot) <= NMB_TUCK_SHARE && nameMarkBuddyWordsAt(tab, spot) <= NMB_WORDS_PX);
  }

  //: Every perch has words under it. On a phone first a tuck over the bottom tabs that covers none, though it hides a
  //: little of a full-width row's blank end (L-general-9801: 390px, no clean perch in 79, and it hung over the greeting).
  function nameMarkBuddyOverWords(tab, obstacles, rest, fallbacks, share) {
    const low = document.getElementById("phone-tab-dock")?.checkVisibility() && nameMarkBuddyBarTuck(tab, fallbacks, share);
    if (low) return low;
    const fewest = nameMarkBuddyFewest(tab, rest);
    //: **A clean place the budget never reached beats the fewest words** (L-ui-modernisation-2029, Library at 1093x614:
    //: the 180 hit tests ended on the bar, and clean card perches stood unread further down the list): over words, it
    //: reads on, hit-free perches only, for the first one with none under it by every line of the page.
    return nameMarkBuddyWordsAt(tab, fewest) > NMB_WORDS_PX ? nameMarkBuddyCleanAnywhere(tab, obstacles) || fewest : fewest;
  }

  //: A resting cat's choice when the best free perch is the tab's own dock or card (INBOX 1674: it does not settle there):
  //: the tuck behind the bottom bar, the window's small perch, then that card, each only when no words are under it by
  //: every line of the page (L-ui-modernisation-2029: five samples read a block under a point and missed 24 to 303
  //: square px); with none clean, the one over the fewest.
  function nameMarkBuddyRestSpot(tab, obstacles, near, fallbacks, best) {
    kst.nmbCoverCache = new Map();
    const pool = near ? [...fallbacks].sort((a, b) => Math.abs(a.x - near[0]) - Math.abs(b.x - near[0])) : fallbacks;
    //: A tuck over a control is never one of the choices, the last included: a card's title under its head at 1152px
    //: was taken for having the fewest words (CI, 2026-12-23). `best` is off every control already.
    const tucks = pool.filter((spot) => spot.legs === "peek" && !nameMarkBuddyHits(spot.x, spot.y, spot.pose, obstacles, spot.legs));
    const fits = (spot) => nameMarkBuddyWordsAt(tab, spot) <= NMB_WORDS_PX;
    const tuck = tucks.find((spot) => !nmb.rectHits(spot.x, spot.y, obstacles) && fits(spot)) || tucks.find(fits);
    const clean = tuck || nmb.windowFit(tab, obstacles) || (nameMarkBuddyWordsAt(tab, best) <= NMB_WORDS_PX ? best : null);
    const pick = clean || nameMarkBuddyFewest(tab, [...tucks, best]) || best;
    kst.nmbCoverCache = null;
    return pick;
  }

  //: Every line of the page under a spot at the size it would take (`spot.fit`).
  function nameMarkBuddyWordsAt(tab, spot) {
    const own = nmb.scale;
    if (spot.fit) nmb.scale = spot.fit;
    try {
      return Math.max(nameMarkBuddyWordsUnder(spot.x, spot.y, spot.pose, spot.legs), nameMarkBuddyDenseWords(tab, spot.x, spot.y, spot.pose, spot.legs));
    } finally {
      nmb.scale = own;
    }
  }

  //: The first perch in the tab's own order that is clear of controls and has no words under it by the dense count, at
  //: its own size and then the small one; no budget (the page's lines are read once), 300 perches at most for each size.
  function nameMarkBuddyCleanAnywhere(tab, obstacles) {
    const saved = nmb.scale || 1;
    try {
      for (const scale of saved > NMB_FIT_SCALE + 0.05 ? [saved, NMB_FIT_SCALE] : [saved]) {
        nmb.scale = scale;
        let seen = 0;
        for (const perch of nameMarkBuddyPerches(tab, null, true)) {
          if (perch.x < 0 || perch.y < 0 || perch.y + NMB_H > innerHeight + 2) continue;
          if (++seen > 300) break;
          if (perch.legs === "peek" && nmb.rectHits(perch.x, perch.y, obstacles)) continue;
          if (nameMarkBuddyHits(perch.x, perch.y, perch.pose, obstacles, perch.legs)) continue;
          if (nameMarkBuddyDenseWords(tab, perch.x, perch.y, perch.pose, perch.legs) <= NMB_WORDS_PX) return scale === saved ? perch : { ...perch, fit: NMB_FIT_SCALE };
        }
      }
    } finally {
      nmb.scale = saved;
    }
    return null;
  }

  //: The spot with the fewest words under it, each measured at the size it would take (`spot.fit`, a small perch).
  function nameMarkBuddyFewest(tab, list) {
    const words = (spot) => {
      const own = nmb.scale;
      if (spot.fit) nmb.scale = spot.fit;
      try {
        return Math.max(nameMarkBuddyWordsUnder(spot.x, spot.y, spot.pose, spot.legs), nameMarkBuddyDenseWords(tab, spot.x, spot.y, spot.pose, spot.legs));
      } finally {
        nmb.scale = own;
      }
    };
    return list.map((spot) => [spot, words(spot)]).sort((a, b) => a[1] - b[1])[0]?.[0];
  }

  function nameMarkBuddySpots() {
    try {
      const spots = prefs.json("nm-buddy-spots", {});
      return spots && typeof spots === "object" ? spots : {};
    } catch (e) {
      return {};
    }
  }

  function nameMarkBuddyKeepSpots(spots) {
    try {
      prefs.set("nm-buddy-spots", JSON.stringify(spots));
    } catch (e) {
      // Remembered for this visit only; the companion stays where it is.
    }
  }

  //: A path back to a panel from the nearest ancestor with an id, so a spot
  //: kept on it finds the same panel after a reload.
  function nameMarkBuddySelector(el) {
    if (!el) return "";
    const parts = [];
    for (let node = el; node && node !== document.body; node = node.parentElement) {
      if (node.id) {
        parts.unshift(`#${CSS.escape(node.id)}`);
        break;
      }
      let nth = 1;
      for (let sib = node.previousElementSibling; sib; sib = sib.previousElementSibling) {
        if (sib.tagName === node.tagName) nth += 1;
      }
      parts.unshift(`${node.tagName.toLowerCase()}:nth-of-type(${nth})`);
    }
    return parts.join(" > ");
  }

  //: **What is kept of a spot you chose: the surface, not the pixels.** The
  //: panel's selector, which of its edges, and how far along it from the
  //: nearer end, so it stays on that panel when the layout moves or the
  //: window resizes; a spot in open air keeps its place held to the nearer
  //: window edges.
  function nameMarkBuddySpotFor(spot) {
    const edge = spot.edge;
    if (edge?.el && ["top", "under", "side"].includes(edge.type)) {
      const fromRight = spot.x + NMB_W / 2 > (edge.left + edge.right) / 2;
      return {
        sel: nameMarkBuddySelector(edge.el), type: edge.type, side: spot.side || "", pose: spot.pose, legs: spot.legs || "",
        fromRight, along: Math.round(fromRight ? edge.right - spot.x : spot.x - edge.left), dy: Math.round(spot.y - edge.top),
      };
    }
    return { x: Math.round(spot.x), y: Math.round(spot.y), pose: spot.pose, legs: spot.legs || "", w: innerWidth, h: innerHeight };
  }

  //: A kept spot, for the page as it is now; null when its panel is gone,
  //: and the tab's own best perch is used instead.
  const NMB_EDGE_NEAR = 160;
  function nameMarkBuddyRestore(spot) {
    const clampX = (x) => Math.min(Math.max(0, x), innerWidth - NMB_W);
    const clampY = (y) => Math.min(Math.max(0, y), innerHeight - NMB_H);
    if (spot.sel) {
      let el = null;
      try {
        el = document.querySelector(spot.sel);
      } catch (e) {
        el = null;
      }
      const box = el && nameMarkBuddyPerchShown(el);
      if (!box) return null;
      const edge = { el, type: spot.type, left: box.left, right: box.right, top: box.top, bottom: box.bottom, y: spot.type === "under" ? box.bottom : box.top };
      let x = spot.fromRight ? box.right - Number(spot.along) : box.left + Number(spot.along);
      let y = box.top + Number(spot.dy);
      if (spot.type === "under") y = box.bottom - NMB_GRIP;
      else if (spot.type === "top") y = box.top - (spot.pose === "sit" ? NMB_SEAT : NMB_FEET - 1);
      else x = spot.side === "left" ? box.left - NMB_W + 6 : box.right - 6;
      return { kind: "yours", pose: spot.pose, legs: spot.legs || "", side: spot.side || "", x: clampX(x), y: clampY(y), edge, anchor: el };
    }
    //: **A place on the window stays where it is** (INBOX 426 l, the owner:
    //: "when I press the option to stay in the same spot across pages ... it
    //: still moves sometimes"). It used to keep its distance from whichever
    //: half of the window it was in, so one pinned near the middle jumped by
    //: the whole change in size whenever the window was resized or the app
    //: opened at another size (measured: 200px for a 900 to 700px window).
    //: Now it keeps its place, and only a place close to the right or bottom
    //: edge (on the bottom bar, in a corner, within 160px) keeps its distance
    //: from that edge, so it stays on the bar. Inside the window either way.
    const w = Number(spot.w) || innerWidth;
    const h = Number(spot.h) || innerHeight;
    const sx = Number(spot.x);
    const sy = Number(spot.y);
    const toRight = w - sx - NMB_W;
    const toBottom = h - sy - NMB_H;
    const x = toRight < NMB_EDGE_NEAR && toRight < sx ? innerWidth - (w - sx) : sx;
    const y = toBottom < NMB_EDGE_NEAR && toBottom < sy ? innerHeight - (h - sy) : sy;
    if (!Number.isFinite(x) || !Number.isFinite(y)) return null;
    //: A place pinned on every page keeps its pose; a spot in open air comes
    //: back as a float for `nameMarkBuddyNextSpot` to drop onto a perch.
    return spot.keep
      ? { kind: "yours", pose: spot.pose || "float", legs: spot.legs || "", side: spot.side || "", x: clampX(x), y: clampY(y) }
      : { kind: "yours", pose: "float", legs: "", x: clampX(x), y: clampY(y) };
  }

  //: Your spot, unless something has come up under it since (the back-to-top
  //: button, a toast): then the nearest free place along the same line, for
  //: as long as it is there. The spot itself is kept.
  function nameMarkBuddyStepAside(spot, obstacles, far = 320) {
    if (!nameMarkBuddyHits(spot.x, spot.y, spot.pose, obstacles, spot.legs)) return spot;
    //: **A lean on a side steps along the side, up or down** (L-general-1004, the owner: "floating regardless of scroll and
    //: not perched"): the edge runs vertically, so the old step along x carried it 128px into the panel's words, still
    //: posed as leaning on nothing. Its x stays; y moves within the edge's own length.
    if (spot.edge?.type === "side") {
      const top = Math.max(0, spot.edge.top);
      const bottom = Math.min(innerHeight, spot.edge.bottom) - NMB_H;
      for (let d = 16; d <= far; d += 16) {
        for (const y of [spot.y + d, spot.y - d]) {
          if (y < top || y > bottom) continue;
          if (!nameMarkBuddyHits(spot.x, y, spot.pose, obstacles, spot.legs)) return { ...spot, y };
        }
      }
      return spot;
    }
    //: Along its own edge, not off the end of it into the air (K25: Atlas
    //: stepped 96px aside off the board's dock and was then carried away).
    const along = spot.edge?.type === "top" || spot.edge?.type === "under" ? spot.edge : null;
    const lo = Math.max(0, along?.left ?? 0);
    const hi = Math.min(innerWidth, along?.right ?? innerWidth) - NMB_W;
    for (let d = 16; d <= far; d += 16) {
      for (const x of [spot.x - d, spot.x + d]) {
        if (x < lo || x > hi) continue;
        if (!nameMarkBuddyHits(x, spot.y, spot.pose, obstacles, spot.legs)) return { ...spot, x };
      }
    }
    return spot;
  }

  //: **Where it lands when you let go** (the owner: "the surfaces I can drag
  //: atlas onto are either at the top or bottom and nowhere else"): the
  //: nearest surface edge within 80px of where it was let go, in any
  //: direction, that it can take without covering a control: sitting or
  //: standing on a top edge, hanging from an underside, leaning on a side.
  //: Measured from the part of it that would touch the edge (its seat, its
  //: soles, its hands, its side). With nothing that close it falls to the
  //: first top edge under it; with nothing under it at all, the chooser's
  //: nearest perch (INBOX 1640: it never rests in open air).
  //: **Where you put it, it may rest** (the owner: "atlas or the companion
  //: wont let me rest it on the start something buttons on the dashboard").
  //: Measured (perchbuttons.js): let go above a Start something tile it fell
  //: 172 to 238px to another edge, for two reasons: the dashboard's find
  //: field runs the whole width 42px above the tiles, so no figure standing
  //: on a tile could miss it, and Atlas's tail reaches 5px into the tile it
  //: stands on. For a place you chose, what it stands on is its floor, not
  //: something it covers, and a control much wider than it (a find field, a
  //: long bar) is still usable round it, so neither stops it there; a control
  //: its own size (a button, a chip) still does. The tile it sits on keeps its
  //: click (measured at its middle and its top).
  function nameMarkBuddyYoursObstacles(obstacles, spot) {
    //: Its floor only when nothing of it hangs over the front: sitting with
    //: its legs over the edge they would cover the button (measured on a 75px
    //: toolbar button: sat on, it took the button's click).
    const overFront = spot?.pose === "sit" && spot?.legs !== "tuck";
    const floor = overFront ? null : spot?.anchor?.isConnected ? spot.anchor.getBoundingClientRect() : spot?.edge ? spot.edge : null;
    const wide = NMB_W * Math.max(0.7, nmb.scale || 1) * 4;
    return obstacles.filter((b) => b.right - b.left < wide
      && !(floor && Math.abs(b.left - floor.left) < 2 && Math.abs(b.top - floor.top) < 2 && Math.abs(b.right - floor.right) < 2));
  }
  Object.assign(K, { nameMarkBuddyChoose, nameMarkBuddyKeepSpots, nameMarkBuddyRestore, nameMarkBuddySelector, nameMarkBuddySpotFor, nameMarkBuddySpots, nameMarkBuddyStepAside, nameMarkBuddyYoursObstacles });
  Object.assign(window, { nameMarkBuddyKeepSpots, nameMarkBuddySpotFor, nameMarkBuddySpots });
})();
