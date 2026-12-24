// avatars-place.js: placing, support, cover checks, the tick clock and the check
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NAME_MARK_BUDDY_NEVER_COVER, NMB_COVERS_MAX_MS, NMB_FEET, NMB_GRIP, NMB_H, NMB_SEAT, NMB_W, NMB_WORDS_PX, nameMarkBuddyChoose, nameMarkBuddyDrop, nameMarkBuddyHits, nameMarkBuddyIndexReset, nameMarkBuddyLedges, nameMarkBuddyMoveTo, nameMarkBuddyNear, nameMarkBuddyObstacles, nameMarkBuddyPerchShown, nameMarkBuddyShapeAt1, nameMarkBuddySpots, nameMarkBuddyStepAside, nameMarkBuddyTab, nameMarkBuddyWordsUnder, nameMarkBuddyYoursObstacles, nmb, nmbFollow } = K;
  //: Chooses where it belongs on this tab now and goes there: your spot on
  //: this tab while its panel is there, the place you pinned it on every
  //: page, else the tab's best perch (the nearest good one, with `near`).
  function placeNameMarkBuddy(buddy = document.getElementById("nm-buddy"), instant = false, near = null) {
    if (!buddy || buddy.classList.contains("nm-buddy-dragging")) return;
    const tab = nameMarkBuddyTab();
    nmb.tab = tab;
    nameMarkBuddyMoveTo(buddy, nameMarkBuddySpotAtOwnSize(tab, near), instant);
  }

  //: **A choice it makes on its own is made in pieces** (L-general-3600: one look was 140 to 190ms at 4x CPU, nearly all of it
  //: the search for a place, with a press or a key waiting). `nmb.spent` throws `nmb.piece` once `NMB_PIECE_MS` of new page reads
  //: are done; the choice is asked again after the next frame and takes what is already read (`cells`, `words`), so it goes
  //: through the same perches to the same pick. A page written or scrolled in between is read afresh; after `NMB_PIECES` the
  //: rest is done in one go, so a page that never holds still still gets its answer. What came up meanwhile (a menu, a
  //: drag, another move) has the say: the choice is dropped, and its own beat looks again.
  const NMB_PIECE_MS = 12;
  const NMB_PIECES = 10;
  function nameMarkBuddyInPieces(buddy, move, choice = { left: NMB_PIECES, at: -1, movedAt: nmb.movedAt }) {
    if (nmb.pageAt > choice.at || nmbFollow.scrollAt > choice.at) Object.assign(choice, { at: performance.now(), cells: new Map(), words: new Map() });
    choice.until = 0;
    choice.ms = NMB_PIECE_MS;
    nmb.choice = nmb.piece = choice;
    try {
      move();
    } catch (stopped) {
      if (stopped !== choice) throw stopped;
      choice.left -= 1;
      nameMarkBuddyNextPiece(buddy, move, choice);
    } finally {
      nmb.piece = null;
    }
  }
  function nameMarkBuddyNextPiece(buddy, move, choice = { left: NMB_PIECES, at: -1, movedAt: nmb.movedAt }) {
    nmb.choice = choice;
    nmb.afterClean(() => {
      if (nmb.choice !== choice || !buddy.isConnected) return;
      const taken = nmb.movedAt !== choice.movedAt || nmb.pinned || nmb.away || nmb.visit || nmb.outOfSight || nameMarkBuddyMenuOpen()
        || buddy.matches(".nm-buddy-dragging, .nmb-walking, .nmb-poofing, .nmb-sizing, .nmb-think") || nameMarkBuddyBehindCover();
      if (taken) nameMarkBuddyQueuePlace();
      else nameMarkBuddyInPieces(buddy, move, choice);
    });
  }

  //: **Chosen at its own size, whatever size it stands at** (L-ui-modernisation-2029): the chooser tries the smaller size only from a
  //: larger one, so a beat that came while it stood fitted (0.75) chose at 0.75, found no `fit` to hand over, and the move took the
  //: spot at the saved size: over 768 px of words at 1093x614, then fitted again at the next beat, every 3 s. Standing fitted, the
  //: choice is made as at the saved size, with that size's own walk of the page (kept and put back as the chooser's retry does).
  function nameMarkBuddySpotAtOwnSize(tab, near) {
    const own = K.nameMarkBuddyScaleSaved();
    if (nmb.fitting || nmb.canvas || (nmb.scale || 1) > K.NMB_FIT_SCALE + 0.05 || own <= K.NMB_FIT_SCALE + 0.05) return K.nameMarkBuddyNextSpot(tab, near);
    const was = { scale: nmb.scale, index: K.st.nameMarkBuddyIndex, covers: nmb.covers };
    try {
      nmb.scale = own;
      K.st.nameMarkBuddyIndex = null;
      nmb.covers = null;
      return K.nameMarkBuddyNextSpot(tab, near);
    } finally {
      nmb.scale = was.scale;
      K.st.nameMarkBuddyIndex = was.index;
      nmb.covers = was.covers;
    }
  }

  //: **Something under it** (INBOX 582, the owner: "bro's just perched on
  //: nothing in the mindmap. the companion keeps being left floating in
  //: places on various pages and sub tabs and tabs"). Its perch was chosen
  //: once and then only checked for controls coming up under it, so a perch
  //: that went (a sub-tab's dock hidden with its view, a card re-drawn, a
  //: board's content panned away) left it sitting on the air where the edge
  //: had been: measured (`scratchpad/ui-sweeps/smooth1005-perch.js`) on the
  //: Library's Skills, seated on a dock its view had hidden. Asked of the
  //: page itself, not of the perch it remembers: under the middle of its
  //: seat, soles or hands, is there a visible element whose top edge (bottom,
  //: hanging) is within 2px of that line? Floating, peeking over the bar,
  //: leaning on a side or pinned where you put it is not a perch to check;
  //: what is drawn on a board, a map or the graph is never one.
  const NMB_CANVAS = "#whiteboard-container, #graph-canvas, #graph-pane-canvas, canvas";
  function nameMarkBuddySupported() {
    if (nmb.pinned) return true;
    //: Peeking over a bar or leaning on a side holds on to its edge, which
    //: can still go (a status bar emptied on a phone is `visibility: hidden`):
    //: then it is in the air, as any other perch lost.
    if (nmb.legs === "peek" || nmb.spot?.side) {
      const held = nmb.spot?.edge?.el;
      return !held || Boolean(held.isConnected && nameMarkBuddyPerchShown(held));
    }
    if (!["sit", "stand", "hang"].includes(nmb.pose)) return true;
    const buddy = document.getElementById("nm-buddy");
    if (!buddy) return true;
    //: Where it is drawn: the host is not scaled (its face is, about this
    //: same line), and a ride or a translate is in its box.
    const at = buddy.getBoundingClientRect();
    const hang = nmb.pose === "hang";
    const line = at.top + (hang ? NMB_GRIP : nmb.pose === "sit" ? NMB_SEAT : NMB_FEET - 1);
    const mid = at.left + NMB_W / 2;
    //: The edge it chose, where it still is and still shows (a surface that
    //: takes no pointer is missed by a hit test).
    const el = nmb.spot?.edge?.el || nmb.spot?.anchor;
    const box = el?.isConnected && (!el.closest(NMB_CANVAS) || el.matches(".wb-object")) ? nameMarkBuddyPerchShown(el) : null;
    if (box && Math.abs((hang ? box.bottom : box.top) - line) <= 2 && box.left <= mid && box.right >= mid) return true;
    const band = document.getElementById("nm-buddy-band");
    //: A perch scrolled out of view is not a perch gone (INBOX 1673: five "its
    //: perch went" in 38s of wheel, each a poof): where nothing can be tested, it stands.
    let tested = false;
    for (const f of [0.3, 0.5, 0.7]) {
      const px = at.left + NMB_W * f;
      const py = hang ? line - 1 : line + 1;
      if (px < 0 || px >= innerWidth || py < 0 || py >= innerHeight) continue;
      tested = true;
      //: **The topmost hit and its ancestors first** (L-general-546: `elementsFromPoint` built the whole stack for each of
      //: three points after every Notes list redraw, 8.3ms at 4x CPU, and a perch that still holds is found on that chain).
      //: Only a chain with no match asks for the stack, so a perch that is gone is judged as before.
      const stands = (el) => {
        if (band?.contains(el)) return 0;
        if (el === document.documentElement || el === document.body || el.classList.contains("tab-page")) return 2;
        if (el.closest(NMB_CANVAS) && !el.matches("#whiteboard-container")) return 0;
        const r = el.getBoundingClientRect();
        return Math.abs((hang ? r.bottom : r.top) - line) <= 2 && !el.matches("#whiteboard-container") ? 1 : 0;
      };
      for (let el = nmb.under(px, py); el; el = el.parentElement) {
        const verdict = stands(el);
        if (verdict === 1) return true;
        if (verdict === 2) break;
      }
      for (const el of document.elementsFromPoint(px, py)) {
        const verdict = stands(el);
        if (verdict === 1) return true;
        if (verdict === 2) break;
      }
    }
    if (!tested) return true;
    return false;
  }

  //: Asked again whenever the page under it may have changed without a
  //: scroll: a pan or a zoom on a canvas (a wheel there scrolls nothing), a
  //: press that let go, and every 1.5s while it rests in view (three hit
  //: tests). Gone from under it, it chooses again, now: a walk, a glide or a
  //: float to the nearest good perch, or the window's bar.
  //: Its timer is `nmbFollow.support`, beside the follow loop's own.
  function nameMarkBuddySupportSoon() {
    clearTimeout(nmbFollow.support);
    nmbFollow.support = setTimeout(queueNameMarkBuddyCheck, 400);
  }
  document.addEventListener("wheel", nameMarkBuddySupportSoon, { passive: true, capture: true });
  document.addEventListener("pointerup", nameMarkBuddySupportSoon, { passive: true, capture: true });

  //: **A scroll over the companion scrolls what is under it** (INBOX 674, the
  //: owner: "when hovering over the companion, I cant two finger scroll on the
  //: trackpad"). It is `position: fixed`, so the browser's scroll chain from it
  //: ends at the document, which does not scroll in this app: the list under
  //: it never heard the wheel. The element beneath gets the same wheel (a
  //: board or map pans by its own handler), and when nothing there takes it,
  //: the nearest scroller under the pointer moves by the same amount.
  //: **On the companion, not the document** (L-general-160): a non-passive wheel listener on the document made the whole
  //: page a blocking wheel region, so every wheel tick on a list waited for the main thread; the figure only needs the
  //: wheels that land on it, and `nameMarkBuddyBuild` attaches this to it.
  function nameMarkBuddyWheel(event) {
    const buddy = event.currentTarget;
    if (event.ctrlKey || !buddy.contains(event.target)) return;
    //: **Never while it is carried or flying** (INBOX 1634: "when I try to throw the companion, the page scrolls"):
    //: a throw's wheel input is not a scroll, and the landing's pause queued it until it scrolled the list.
    if (nmb.grabbed || nmb.flight) return event.preventDefault();
    const under = document.elementsFromPoint(event.clientX, event.clientY).find((el) => !buddy.contains(el));
    if (!under) return;
    const passed = new WheelEvent("wheel", event);
    under.dispatchEvent(passed);
    if (passed.defaultPrevented) return event.preventDefault();
    const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? window.innerHeight : 1;
    for (let el = under; el && el !== document.documentElement; el = el.parentElement) {
      const style = getComputedStyle(el);
      const y = event.deltaY && /auto|scroll/.test(style.overflowY) && el.scrollHeight > el.clientHeight;
      const x = event.deltaX && /auto|scroll/.test(style.overflowX) && el.scrollWidth > el.clientWidth;
      if (!x && !y) continue;
      event.preventDefault();
      el.scrollBy({ left: x ? event.deltaX * unit : 0, top: y ? event.deltaY * unit : 0 });
      return;
    }
  }
  //: **Behind the lock it is not drawn at all**: the lock screen covers it,
  //: but its face's loops (a blink, a bounce) restyled the page under it
  //: 264 times a minute. Out of the layout while locked, its loops stop;
  //: back as it was when the lock lifts.
  function nameMarkBuddyLockSync() {
    const band = document.getElementById("nm-buddy-band");
    const lock = document.getElementById("lock-overlay");
    if (band) band.style.display = lock && !lock.classList.contains("hidden") && lock.dataset.mode !== "prompt" ? "none" : "";
  }
  //: `data-cover` (read by the CSS) moves it off a modal or the lock screen. A
  //: document-wide `:has()` did this and cost 4.7 of each 16.7 ms drag frame.
  const NMB_COVER_SEL = "dialog, .modal-overlay, .lock-overlay";
  function nameMarkBuddyCoverCheck() {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy) return;
    const lock = document.querySelector("#lock-overlay:not(.hidden)");
    //: A minimised panel (`data-panel-min`, panel-movable.js) is a pill in the tray, not a cover (the owner, 2026-11-04).
    //: Not while it visits the screensaver's home (screensaver.js): the script, not a `:not()` in the stylesheet, says the lock is no cover there.
    const cover = lock && !nmb.visit ? "lock" : document.querySelector("dialog[open]:modal:not([data-panel-min]), .modal-overlay:not(.hidden):not([data-panel-min]), .lock-overlay:not(.hidden)") ? "modal" : "";
    const was = buddy.dataset.cover;
    if (cover) buddy.dataset.cover = cover;
    else delete buddy.dataset.cover;
    //: The tail and lower-body loops rest while covered (`atlasCornerCovered`); the cover lifting starts them again.
    //: A drawn figure box means the Atlas files are loaded, so the wake is there.
    const box = !cover && was && buddy.querySelector(".atl-figure-box");
    if (box) atlasRigWake(box);
  }
  //: **Nothing is measured behind a modal** (INBOX 1587, the owner's lag log:
  //: `avatars.js TimerHandler:setTimeout 846ms (forced layout 810ms)` every one
  //: to two seconds with Settings open). Covered, it is drawn at opacity 0, yet
  //: the perch check went on walking every control in the open overlay (7,248
  //: boxes in 10 s, the first read settling the whole page: 821ms at 4x CPU).
  //: Every timer that looks at the page asks this first; the cover lifting
  //: queues a check (`nameMarkBuddyCoverWatch`), which looks again. Not in its
  //: large view (`nmb.visit`), which is the dialog.
  function nameMarkBuddyBehindCover() {
    return Boolean(document.getElementById("nm-buddy")?.dataset.cover) && !nmb.visit;
  }
  function nameMarkBuddyCoverWatch(records) {
    const hit = (n) => n.nodeType === 1 && (n.matches(NMB_COVER_SEL) || n.querySelector(NMB_COVER_SEL));
    const touched = records.some((m) => (m.type === "attributes" ? m.target.matches(NMB_COVER_SEL) : [...m.addedNodes, ...m.removedNodes].some(hit)));
    //: Read on the perch check's own frame (`queueNameMarkBuddyCheck`).
    if (touched) {
      nmb.coverDirty = true;
      queueNameMarkBuddyCheck();
    }
  }
  //: `typeof MutationObserver`: tests/test_atlas_shape.py loads this file in a node vm with a bare `document`.
  if (typeof MutationObserver === "function" && document.getElementById("lock-overlay")) {
    new MutationObserver(nameMarkBuddyLockSync).observe(document.getElementById("lock-overlay"), { attributes: true, attributeFilter: ["class", "data-mode"] });
  }
  //: **The perch check runs when something could have changed** (Brief 34 decision 7): within 1.5s of
  //: input, a resize or a toast, else once in 10s; never hidden or locked (it walked the controls 40 times a minute).
  const NMB_CHECK_IDLE_MS = 10000;
  const NMB_IDLE_LOOK_MS = 60000;
  //: Armed, not polled (battery, INBOX 1351): one timer that sleeps the full
  //: idle span and shortens only for input or a toast; none in a hidden window.
  const NMB_IDLE_MARK_MS = 120000;
  const nmbClock = { timer: 0, inputAt: Date.now() };
  //: UX3: 20 s without input and Atlas's endless loops hold still (`.is-calm`, 07-whiteboard-misc.css).
  //: **On each figure, not on `<html>`** (L-world-class-126, the at-rest long
  //: task): the class on the root restyled the whole page to pause 73 loops,
  //: 26 to 41 ms at 1x and 130 to 250 ms at 4x CPU, once every calm; on the
  //: figure it restyles the figure alone. The DOM is touched only when the
  //: state changes, so a pointermove that finds it awake costs a timer.
  //: **On the loops, a quarter a task** (L-world-class-390): the class on the
  //: figure paused all 95 in one frame, whose paint was 117 to 206 ms at 4x
  //: CPU; four tasks of a quarter each stay under 50. Web Animations' pause()
  //: costs nothing but takes the loops from CSS for good (atl-off and
  //: data-atlas-hidden would stop holding them), so it is not used.
  const NMB_CALM_LOOPS = '.atl-orbits *, .atl-lw-hair, .atl-lw-tail, .atl-lw-lower, .atl-lw-body, .atl-lw-breathe, .atl-lw-neb, .atl-lw-neb-front, .atl-lw-root, .atl-lw-drift-box, .atl-lw-wisps, .atl-lw-wisps-back, .atl-lw-glint-a, .atl-lw-glint-b, .atl-layer-front, .atl-layer-lower, .atl-layer-neb, .atl-layer-neb-front, .atl-lw-pose, .atl-lw-pose > svg, [class*="atl-lw-pose-"], [class*="atl-lw-pose-"] > svg';
  const nmbCalmLoops = (on) => {
    const run = (nmbClock.calmRun = (nmbClock.calmRun || 0) + 1);
    const loops = [];
    for (const box of document.querySelectorAll(".atl-figure-box")) loops.push(...box.querySelectorAll(NMB_CALM_LOOPS));
    const per = Math.ceil(loops.length / 4);
    const step = (from) => {
      if (run !== nmbClock.calmRun) return; // woken or calmed again: the newer run has them
      for (const loop of loops.slice(from, from + per)) loop.classList.toggle("atl-calm", on);
      if (from + per < loops.length) setTimeout(step, 20, from + per);
    };
    step(0);
  };
  nmbClock.setCalm = (on) => {
    clearTimeout(nmbClock.calm);
    if (on !== nmbClock.isCalm) {
      nmbClock.isCalm = on;
      nmbCalmLoops(on);
    }
    if (!on) nmbClock.calm = setTimeout(nmbClock.setCalm, 20000, true);
  };
  nmbClock.setCalm(false);
  function nmbTickArm(ms) {
    clearTimeout(nmbClock.timer);
    nmbClock.timer = document.hidden ? 0 : setTimeout(nmbTick, ms);
  }
  for (const type of ["pointerdown", "pointermove", "keydown", "wheel", "resize"]) {
    (type === "resize" ? window : document).addEventListener(type, () => {
      if (type === "pointermove") return nmbClock.setCalm(false);
      if (type !== "resize") {
        nmbClock.setCalm(false);
        nmbClock.inputAt = Date.now();
        //: Only when it is on (DX1): `remove` writes the attribute even when the
        //: class is absent, so every key woke each observer of `<html>` (the
        //: diagrams' theme redraw ran 13 times in 60 keys, a style read each).
        const root = document.documentElement;
        if (root.classList.contains("is-idle")) root.classList.remove("is-idle");
      }
      if (!nmb.checkDue) nmbTickArm(1500);
      nmb.checkDue = true;
    }, { passive: true, capture: true });
  }
  document.addEventListener("visibilitychange", () => nmbTickArm(1500));
  //: Resting, one look a minute (`nameMarkBuddyAtRest`).
  const nmbIdleMs = (now) => (K.nameMarkBuddyAtRest(now) ? NMB_IDLE_LOOK_MS : NMB_CHECK_IDLE_MS);
  function nmbTick() {
    const now = Date.now();
    //: Two minutes without input: the marks hold still (CSS `.is-idle`).
    document.documentElement.classList.toggle("is-idle", now - nmbClock.inputAt > NMB_IDLE_MARK_MS);
    const toasting = !!document.querySelector("#toast-box > :not(.hidden)");
    if (!(nmb.away || !document.getElementById("nm-buddy") || K.nameMarkBuddyCurtained())
        && (nmb.checkDue || toasting || now - (nmb.checkedAt || 0) >= nmbIdleMs(now))) {
      nmb.idleLook = nmb.checkDue || toasting ? 0 : performance.now();
      nmb.checkDue = false;
      nmb.checkedAt = now;
      queueNameMarkBuddyCheck();
    }
    nmbTickArm(nmb.checkDue || toasting ? 1500 : nmbIdleMs(now));
  }
  nmbTickArm(1500);

  //: **Layout churn is not a reason to move** (L-ui-modernisation-317, the owner: "the in-app companion kept moving
  //: constantly as I was flicking through multiple documents and views on the document editor"; 390x844, 10 documents
  //: and 20 view switches in 15 s: 15 moves, "its perch went" and "covering a control" for each view's toolbar). The two
  //: reasons a look moves it for what the layout did, its perch gone and a control under it, wait until it has held for
  //: `NMB_COVER_HOLD_MS` without a clear look in between (a view switch settles inside it), and happen once in
  //: `NMB_MOVE_GAP_MS` at most. The look asks again when the wait is up. A modal cover and a drag are not here.
  const NMB_COVER_HOLD_MS = 600;
  const NMB_MOVE_GAP_MS = 3000;
  //: **A page with no clear place is not searched for ever** (the owner's log, 2026-12-22: 205 to 328 ms every three seconds for
  //: two minutes on a Library left alone). Each move doubles the wait for the next, to 96 s; a scroll, content added or removed, another tab or
  //: window size, a place you gave it, or four quiet minutes starts again at three seconds.
  function nmbChurnClear(kind) {
    if (nmb.churn) nmb.churn[kind] = 0;
  }
  function nmbChurnGate(kind, tab) {
    const now = performance.now();
    const c = (nmb.churn = nmb.churn || { last: -Infinity, tries: 0 });
    const page = `${tab}|${innerWidth}x${innerHeight}|${nmb.perch === "yours" ? `${nmb.x},${nmb.y}` : ""}`;
    if (c.page !== page || nmb.grewAt > c.last || nmbFollow.scrollAt > c.last || now - c.last > 240000) Object.assign(c, { page, tries: 0 });
    if (!c[kind]) c[kind] = now;
    const wait = Math.max(NMB_COVER_HOLD_MS - (now - c[kind]), NMB_MOVE_GAP_MS * 2 ** Math.min(c.tries, 5) - (now - c.last));
    if (wait > 0) {
      clearTimeout(nmbFollow.recheck);
      nmbFollow.recheck = setTimeout(queueNameMarkBuddyCheck, wait + 30);
      return false;
    }
    c[kind] = 0;
    c.last = now;
    c.tries += 1;
    return true;
  }

  //: Where it is now still does: on screen, not lost, not held off its
  //: panel, not over a control, and on something.
  function nameMarkBuddyStillGood(obstacles) {
    if (!Number.isFinite(nmb.x) || nmb.perch === "errand" || nmb.outOfSight) return false;
    if (nmb.glue && (nmb.glue.lost || nmb.glue.held)) return false;
    if (!nameMarkBuddySupported()) return false;
    //: Riding a card half under a bar it is clipped with it, not off the window: the card is still there (as the look, `cut`).
    if (!nmb.ride && (nmb.x < 0 || nmb.y < 0 || nmb.x > innerWidth - NMB_W || nmb.y > innerHeight - NMB_H * Number(nmb.legs !== "peek"))) return false;
    const buddy = document.getElementById("nm-buddy");
    if (buddy && nameMarkBuddyFaceControls(buddy).length) return false;
    const seen = nmb.ride?.lo ? obstacles.filter((b) => b.bottom + 4 > nmb.ride.lo) : obstacles;
    return !nameMarkBuddyHits(nmb.x, nmb.y, nmb.pose, nmb.perch === "yours" ? nameMarkBuddyYoursObstacles(seen, nmb.spot) : seen, nmb.legs);
  }

  //: **The controls under its face, as drawn now** (L-world-class-900: the face covered the Graph's options
  //: gear at 1024x768, the chat's Plan button and a Library sub-tab). Five points of the face button, asked
  //: of the page (`nmb.under` skips the companion itself): a control found there is a box the step-aside
  //: must clear, whatever the kept boxes say (a control that moved since they were read, a transition).
  //: A point above `cut` (the ride's clip line, `nameMarkBuddyCheck`) is behind the shutter, not drawn: a card
  //: scrolled up under the bars found the top bar's tabs under the hidden face and stepped it off the card
  //: (companionsmooth: 4 of 4 runs, off the card in 1; companionreact: its night tick met that walk, 3 of 14).
  function nameMarkBuddyFaceControls(buddy, cut = nmb.ride?.lo ?? -Infinity) {
    const face = buddy.querySelector(".nm-buddy-face");
    const box = face?.getBoundingClientRect();
    if (!box || !box.width) return [];
    const found = new Set();
    //: **In its own box, not under its cover**: a card's title is laid over its whole card (`.card-open::after`), so the page
    //: answers "the title" anywhere on the card, a control no step aside could clear: it moved for nothing, and each move
    //: doubled the wait before the next (`nmbChurnGate`), so a title that did come under it stayed covered (perchall, CI 2026-12-23).
    const holds = (el, x, y) => {
      const b = el.getBoundingClientRect();
      return x >= b.left && x <= b.right && y >= b.top && y <= b.bottom;
    };
    //: **Peeking, the drawn part is the eyes strip** (L-general-117): the chooser and the tuck place a peek by `nameMarkBuddyShape`'s
    //: strip, and the head's air above it is click-transparent; the five points are taken inside that same strip, as fractions of
    //: the drawn box (so the size it is drawn at needs no second formula), not through the air over the head.
    const [strip] = buddy.dataset.legs === "peek" ? nameMarkBuddyShapeAt1(0, 0, "sit", "peek") : [{ left: 0, top: 0, right: NMB_W, bottom: NMB_H }];
    for (const [fx, fy] of [[0.5, 0.5], [0.3, 0.3], [0.7, 0.3], [0.3, 0.7], [0.7, 0.7]]) {
      const px = box.left + box.width * (strip.left + (strip.right - strip.left) * fx) / NMB_W;
      const py = box.top + box.height * (strip.top + (strip.bottom - strip.top) * fy) / NMB_H;
      if (px < 0 || py < 0 || py < cut || px >= innerWidth || py >= innerHeight) continue;
      const control = nmb.underFigure(px, py)?.closest(NAME_MARK_BUDDY_NEVER_COVER);
      if (control && !control.closest("#nm-buddy") && holds(control, px, py)) found.add(control);
    }
    //: A control under the face that the kept boxes did not stop is a sign they are stale: measured afresh.
    //: On a place you put it, what may lie behind it there may here too: a landing before a wide field was kept, then sent off (L-general-3762).
    //: Not what came up over the page since (a toast, a menu): it steps aside from those at any width.
    const under = [...found].map((el) => [el, el.getBoundingClientRect()]).filter(([el, box]) => nmb.perch !== "yours"
      || el.matches(".toast, .modal-card, .action-menu") || nameMarkBuddyYoursObstacles([box], nmb.spot).length);
    if (under.length) nameMarkBuddyIndexReset();
    return under.map(([, box]) => box);
  }

  //: **A scroll has put words under it** (L-ui-modernisation-1360): a perch is chosen clear and a list moves under it. Read once per
  //: scroll (the look comes from `scrollend`, queued and throttled already), and the chooser runs again; a place you chose stays.
  //: True when it has taken the look (moved, or held a moment and asked again).
  function nameMarkBuddyWordsMove(buddy) {
    if (nmb.wordsAt === nmbFollow.scrollAt) return false;
    nmb.wordsAt = nmbFollow.scrollAt;
    if (nmb.perch === "yours" || nameMarkBuddyWordsUnder(nmb.x, nmb.y, nmb.pose, nmb.legs) <= NMB_WORDS_PX) return false;
    //: Held a moment (`nmbChurnGate` queues the look again), so the scroll is not spent: the next look reads it afresh.
    if (!nmbChurnGate("words")) {
      nmb.wordsAt = -1;
      return true;
    }
    nameMarkBuddyIndexReset();
    nameMarkBuddyNextPiece(buddy, () => placeNameMarkBuddy(buddy, false, [nmb.x, nmb.y]));
    return true;
  }

  //: On a phone's Chat, with no clear place along its edge it tucks out of sight (L-ui-modernisation-3103: over Send).
  //: Chat only: elsewhere the page scrolls under it and it dodges; hidden there, its menu was lost. No `under` shows it.
  function nameMarkBuddyCrowd(buddy, under, tab) {
    let crowded = false;
    if (under?.length && tab === "chat" && innerWidth < 600) {
      const spot = { ...nmb.spot, x: nmb.x, y: nmb.y, pose: nmb.pose, legs: nmb.legs };
      const aside = nameMarkBuddyStepAside(spot, under);
      crowded = aside.x === spot.x && aside.y === spot.y;
    }
    buddy.toggleAttribute("data-crowded", crowded);
  }

  //: **A control under it by the kept boxes is measured again before it moves** (perchall, CI 2026-12-23: over a clear
  //: stretch of the bar it stepped 16px, onto a card's title). The boxes are kept up to 15 seconds, and cards that slid
  //: with no write to the page (a picture arriving, a transition) left them behind: forced, 10 looks in 12 moved it off
  //: nothing. Only the answer that would move it (`moves`) pays for the second read; the face's own scan already reads
  //: afresh (`nameMarkBuddyFaceControls`).
  function nameMarkBuddyAskAfresh(ask, moves) {
    const kept = nmb.covers;
    const said = ask();
    if (said !== moves || !kept || nmb.covers !== kept) return said;
    nmb.covers = null;
    return ask();
  }
  function nameMarkBuddyCoversOne(tab, yours) {
    return nameMarkBuddyAskAfresh(() => nameMarkBuddyHits(nmb.x, nmb.y, nmb.pose, yours(nameMarkBuddyNear(nmb.x, nmb.y, nmb.pose, nmb.legs, tab)), nmb.legs), true);
  }

  //: The cheap check (a placement's worth of rects, no sampling unless it
  //: has to move): a control has come up under it, and it steps aside along
  //: the same edge. Nothing else moves it from here: a panel that moved is
  //: followed (`nameMarkBuddyFollow`), and a new tab is looked at on its own
  //: next beat (`nameMarkBuddyQueuePlace`).
  //: Carried to another page asleep, or its perch gone as it slept: down to the floor.
  //: Held at the edge of the band, or floating with its panel gone, where it is is not a place yet: its next beat
  //: (panel gone) or its own mind (held, after a few minutes) chooses one.
  function nameMarkBuddyUnplaced(buddy) {
    if (buddy.classList.contains("nmb-sleep") && nameMarkBuddyToBed(buddy)) return true;
    return Boolean(nmb.glue && (nmb.glue.held || nmb.glue.lost));
  }

  function nameMarkBuddyCheck() {
    const buddy = document.getElementById("nm-buddy");
    //: Not under a board pan or zoom (`nameMarkBuddyCanvasZoom`): the sweep reads a box per control, a 500-topic map's
    //: worth, inside the gesture's frames (mapperf: 44ms of its worst pan step). It asks again once the board is still.
    if (buddy?.hasAttribute("data-board-moving")) {
      setTimeout(queueNameMarkBuddyCheck, 400);
      return;
    }
    //: Nor in flight (`nmb.flight`, a toss): the look found its perch gone while it flew and `nameMarkBuddyMoveTo` ends a
    //: flight where it is, so a toss ended mid-air with no landing and no kept spot (L-general-106: companioninteract, 2 of 3 runs).
    //: Its landing places it; the look runs again after.
    //: Not while the size grip is held either (`nmb-sizing`): stepping aside moves the figure out from under the pointer
    //: mid-pull, so the pull sized against a moving origin (L-general-106: companionlife read 1.24 against 1.3).
    //: **A look dropped on a walk is asked again** (perchall.js "content grew", 1 run in 3 on a slow runner: a list grew under
    //: the figure while it was still walking to its perch, the look was dropped here, and nothing asked again until the next
    //: beat, 5s on). The walk's end is not a hook every walker shares, so the look comes back on a timer, as the two gates
    //: below do; while it still walks, this line drops it again.
    //: **Nor on a poof** (L-general-113, the owner: "stuck moving a little left to right ... getting larger and then
    //: smaller"): the face is read where it is drawn, still over the Ask/Agent pill, and the shape where it is going, so
    //: each look stepped aside to where it was already going, the quarter-second beat moved it again and every move
    //: restarted the poof from where it stood (forced 0.75 peek over the pill at 1440: 6 moves in 1.5s, 281 ms/s).
    if ((buddy?.classList.contains("nmb-poofing") || buddy?.classList.contains("nmb-walking")) && !nmb.pinned && !nmb.away && !nmb.visit && !nameMarkBuddyBehindCover()) {
      clearTimeout(nmbFollow.recheck);
      nmbFollow.recheck = setTimeout(queueNameMarkBuddyCheck, 300);
      return;
    }
    if (!buddy || nmb.pinned || nmb.away || nmb.visit || nameMarkBuddyBehindCover() || buddy.classList.contains("nm-buddy-dragging") || buddy.classList.contains("nmb-walking") || buddy.classList.contains("nmb-sizing") || nmb.flight) return;
    //: Not while an answer is being written: its transcript dirties the layout
    //: every frame and the sweep reads every control (the lag log: 94 to 160ms).
    const thinking = buddy.classList.contains("nmb-think");
    if (nameMarkBuddyMenuOpen() || thinking) {
      clearTimeout(nmbFollow.recheck);
      nmbFollow.recheck = setTimeout(queueNameMarkBuddyCheck, thinking ? 1500 : 600);
      return;
    }
    const tab = nameMarkBuddyTab();
    //: Another page than its room's: it is hidden with that page and moves nothing (INBOX 1673).
    if (tab !== nmb.tab) return;
    if (nameMarkBuddyUnplaced(buddy)) return;
    //: Not while the page is moving under it: once it has been still a
    //: moment, looked at again. Whatever it is on: this was the glued case
    //: only, and hanging from the top bar every `scrollend` (one per wheel
    //: step) ran the whole obstacle sweep, 139ms over a 3s scroll.
    if (performance.now() - nmbFollow.scrollAt < 400) {
      clearTimeout(nmbFollow.recheck);
      nmbFollow.recheck = setTimeout(queueNameMarkBuddyCheck, 450);
      return;
    }
    //: Its perch gone from under it (INBOX 582): never left sitting on the
    //: air until its next beat. Not mid-move: where it is drawn then is on
    //: the way, not a perch.
    //: Once in three seconds at most, so a perch this cannot see from here is
    //: never a loop.
    const wait = 3000 - (Date.now() - (nmb.unheldAt || 0));
    if (![nmb.anim, nmb.hopAnim, nmb.glideAnim].some((a) => a?.playState === "running") && !nameMarkBuddySupported()) {
      //: Lost inside the three seconds: looked at again when they are up, not
      //: left in the air until the next idle look.
      if (wait > 0) {
        clearTimeout(nmbFollow.recheck);
        nmbFollow.recheck = setTimeout(queueNameMarkBuddyCheck, wait + 50);
        return;
      }
      //: Out of your sight it is not re-placed (a start nobody sees was a poof): owed, and looked at when it is seen again.
      if (nmb.outOfSight) {
        nmb.owed = "its perch went";
        return;
      }
      if (!nmbChurnGate("perch", tab)) return;
      nmb.unheldAt = Date.now();
      nmb.moves = (nmb.moves || 0) + 1;
      nmb.moveWhy = "its perch went";
      nameMarkBuddyIndexReset();
      nameMarkBuddyPerchGone(buddy, tab);
      return;
    }
    nmbChurnClear("perch");
    //: Near its shape first (`nameMarkBuddyNear`): the whole tab's controls
    //: only once one is under it, to find the nearest clear place.
    //: **A head its area has cut is not over what is under the cut** (INBOX 1598, the owner: "I scrolled down and up
    //: on the ask subtab and the companion got carried to be cut off and floating at the top of the screen"; reproduced
    //: at 1366x768 by a pixel diff of the top bar with it hidden and shown). Riding a perch scrolled back into view
    //: from under the bars, its head is behind the bars and the sub-tab strip, and the look that finds a control
    //: under the figure counted the top bar's tabs under that head, stepped aside, and the move set it down again
    //: whole, its head drawn over the bar (44px of it). Controls wholly above the clip line, the top of what is seen
    //: of the area it rides (under the top bar and the bars that stick in it, `nameMarkBuddyRideBox`), are not
    //: covered by what is drawn.
    const ride = nmb.ride;
    const clipOf = (r) => (r && Number.isFinite(r.lo) ? r.lo : -Infinity);
    const cut = clipOf(ride);
    const seen = (boxes) => (cut > -Infinity ? boxes.filter((box) => box.bottom + 4 > cut) : boxes);
    const yours = (boxes) => seen(nmb.perch === "yours" ? nameMarkBuddyYoursObstacles(boxes, nmb.spot) : boxes);
    //: **Clear a moment ago, and nothing has been written since** (the lag log: this look ran twice a
    //: tab press, 33 then 9ms at 4x on 320 notes, the second reading the same boxes): same place, same
    //: window, same body children, no write to a tab page and no scroll since it found nothing under it.
    const same = `${nmb.x}|${nmb.y}|${nmb.pose}|${nmb.legs}|${innerWidth}x${innerHeight}|${document.body.childElementCount}`;
    const clear = nmb.lastClear;
    //: **The timer's look at rest is not repeated over a page that did not change** (L-world-class-928: companionperf's idle
    //: window caught the ten-second look in about 1 run in 3, 17 to 34ms at 4x of face samples and obstacle reads, against a 0.2ms
    //: a frame budget): a look the timer alone asked for (`nmb.idleLook`, `nmbTick`; no input, no toast) takes the same guard for
    //: a minute, not 600ms, so it still looks once a minute for what changes with no write the page's observers see.
    const idle = nmb.idleLook && performance.now() - nmb.idleLook < 2000;
    nmb.idleLook = 0;
    if (clear && clear.same === same && performance.now() - clear.at < (idle ? NMB_IDLE_LOOK_MS : 600) && nmb.contentAt <= clear.at && nmbFollow.scrollAt <= clear.at) return;
    //: The boxes above are read once and kept; the face is asked of the page as it is drawn now (L-world-class-900).
    //: **A page being written is not scanned** (L-ui-modernisation-367: three scans in the half second after a Library press, 12 to 16
    //: hit tests, the first of each laid out a page still being drawn: 52 to 76ms of forced layout at 4x). Written to in the last 100ms
    //: and the last scan of this place, tab and window found nothing: it stands, and the look comes again 150ms on, so a control that
    //: comes up under the face is found once the page is still, never lost. Keyed by where it is put, not by a box read (the read is the layout).
    const scanned = `${tab}|${same}|${nmb.scale}|${cut}`;
    if (nmb.faceScan === scanned && nmb.pageAt > 0 && performance.now() - nmb.pageAt < 100) {
      clearTimeout(nmb.lookAgain);
      nmb.lookAgain = setTimeout(queueNameMarkBuddyCheck, 150);
      return;
    }
    const under = nameMarkBuddyFaceControls(buddy, cut);
    //: Kept for `nameMarkBuddyNextSpot`, so the beat does not put it back where this look just moved it from (L-general-113).
    if (under.length) nmb.faceBoxes = { tab, key: `${innerWidth}x${innerHeight}`, at: performance.now(), boxes: under };
    //: **Clear is written only by a look that found it clear** (perchall, CI and here 1 run in 3: hung under the top bar over
    //: the Timeline's view buttons, its legs on them, for a minute). Stamped before the scan, a look skipped above as "page being
    //: written" left a clear it never measured, the look 150ms on took it, and nothing asked again until the minute's look; and
    //: a face scan that found nothing while the legs hit a control was kept as a clear scan.
    if (!under.length && !nameMarkBuddyCoversOne(tab, yours)) {
      if (nameMarkBuddyWordsMove(buddy)) return;
      nmb.faceScan = scanned;
      nmb.lastClear = { same, at: performance.now() };
      nmbChurnClear("cover");
      nameMarkBuddyCrowd(buddy);
      return;
    }
    nmb.faceScan = "";
    nmb.lastClear = null;
    nameMarkBuddyCrowd(buddy, under, tab);
    if (!nmbChurnGate("cover", tab)) return;
    const obstacles = [...yours(nameMarkBuddyObstacles(tab)), ...under];
    const here = { ...(nmb.spot || {}), x: nmb.x, y: nmb.y, pose: nmb.pose, legs: nmb.legs };
    const aside = nameMarkBuddyStepAside(here, obstacles);
    nmb.moves = (nmb.moves || 0) + 1;
    nmb.moveWhy = "covering a control";
    //: Over a control with no clear place along its edge: the next beat is a quarter second away,
    //: not 1.2 to 2.5s (companion dive 1107: a hang on Graph covered Search and Options 2.3 to 3.1s).
    if (aside.x !== here.x || aside.y !== here.y) nameMarkBuddyMoveTo(buddy, aside);
    else {
      clearTimeout(nmb.placeTimer);
      nmb.placeTimer = setTimeout(nameMarkBuddyBeat, 250);
    }
  }

  //: **It sleeps lying on something** (the owner: "the companion is sleeping while floating?"): hanging by one hand,
  //: in open air, leaning on a side or with its perch gone, it goes down to the bottom bar first and sleeps there on a
  //: later tick. A spot you pinned is yours, and so is its large view. Once a minute at most. True when it has set off.
  function nameMarkBuddyToBed(buddy) {
    if (nmb.pinned || nmb.visit || !Number.isFinite(nmb.x)) return false;
    if (["sit", "stand"].includes(nmb.pose) && nameMarkBuddySupported()) return false;
    if (Date.now() - (nmb.bedAt || 0) < 60000) return false;
    const bar = nameMarkBuddyLedges().bottom;
    const spot = nameMarkBuddyDrop(nmb.x, bar ? bar.top - NMB_FEET + 1 : innerHeight - NMB_H + 8, 320);
    if (!spot || !["sit", "stand"].includes(spot.pose)) return false;
    nmb.bedAt = Date.now();
    nameMarkBuddyMoveTo(buddy, { ...spot, kind: "bar" });
    return true;
  }

  //: **Its perch went while you are looking** (INBOX 582, never left on the
  //: air; INBOX 1673, never a poof for a cat you can see). A perch under it
  //: within 160px: it falls (gravity, `spot.falls`); else along the same edge or
  //: to the nearest free perch within three of its widths, on foot; further, the
  //: way `nameMarkBuddyGo` takes a far move. It is seen at the start, so the
  //: route is never the poof of an unseen one.
  function nameMarkBuddyPerchGone(buddy, tab) {
    const dropped = nameMarkBuddyDrop(nmb.x, nmb.y, 48);
    if (dropped && dropped.y >= nmb.y && dropped.y - nmb.y <= 160) {
      nameMarkBuddyMoveTo(buddy, dropped);
      return;
    }
    nameMarkBuddyInPieces(buddy, () => nameMarkBuddyMoveTo(buddy, nameMarkBuddyChoose(tab, nameMarkBuddyObstacles(tab), [nmb.x, nmb.y], 3)));
  }

  //: A timer past the frame, not the frame callback: its sweep reads a box per
  //: control on the tab, and run inside the frame the first read settled the
  //: layout the frame was about to do anyway (the lag log: 94 to 160ms, 62 to
  //: 136 of it forced); one timer on, the layout is clean, if nothing wrote
  //: to the page since (`nmb.afterClean`).
  //:
  //: **A page still being written is not read** (INBOX 1667, the owner's 44-note log: `avatars.js
  //: TimerHandler:setTimeout 4551ms (forced layout 4445ms)` after a dashboard list opened the notes tab).
  //: `afterClean` gives up after six dirty tries and ran the sweep anyway: the notes tab keeps writing
  //: (the rail, image sizes, observers) for longer than that, so the sweep's first box read laid the whole
  //: page out. Dirty after the tries, it now waits for an idle frame (`later`) and asks again, three times
  //: at most; only a page that never goes quiet is read dirty, as before. `coverDirty` is kept, so the
  //: sweep owed is not lost by waiting.
  function queueNameMarkBuddyCheck(later = 3) {
    if (nmb.checkFrame || !document.getElementById("nm-buddy")) return;
    nmb.checkFrame = 1;
    const look = () => {
      nmb.checkFrame = 0;
      if (nmb.coverDirty) {
        nmb.coverDirty = false;
        nameMarkBuddyCoverCheck();
      }
      if (!nameMarkBuddyBehindCover()) nameMarkBuddyCheck();
    };
    const wait = () => {
      nmb.checkFrame = 0;
      if (later < 1) return look();
      const again = () => queueNameMarkBuddyCheck(later - 1);
      if (typeof requestIdleCallback === "function") requestIdleCallback(again, { timeout: 800 });
      else setTimeout(again, 400);
    };
    nmb.afterClean(look, 6, wait);
  }

  //: **On its own time** (INBOX 426 m, the owner: "atlas needs to move and
  //: work on its own time not based off how fast the user is switching tabs
  //: or scrolling"). A tab switch, or its panel going away, only asks for a
  //: look; the look comes on its own beat, one and a bit to two and a half
  //: seconds after the first ask and never within five seconds of its last
  //: move, and asks in between do not push it back. At the beat it stays
  //: where it is if that still does, goes to your spot for the tab if you
  //: gave it one, and otherwise walks to the nearest good perch. Pinned on
  //: every page, it never moves on its own (INBOX 426 l).
  function nameMarkBuddyQueuePlace() {
    if (nmb.placeTimer || nmb.pinned || nmb.visit || !document.getElementById("nm-buddy")) return;
    const since = Date.now() - (nmb.movedAt || 0);
    nmb.placeTimer = setTimeout(nameMarkBuddyBeat, Math.max(1200 + Math.random() * 1300, 5000 - since));
  }

  //: **Its menu holds it where it is** (INBOX 426 x, 84.png: the menu open
  //: in one corner and the companion in another). The menu is placed at it
  //: when it opens; nothing it does on its own (a behaviour, an errand,
  //: stepping aside, leaving an edge, its beat) moves it until the menu
  //: closes, so the menu is never left behind.
  function nameMarkBuddyMenuOpen() {
    return !!(nmb.menu && nmb.menu.isConnected && !nmb.menu.classList.contains("hidden"));
  }

  function nameMarkBuddyBeat() {
    nmb.placeTimer = 0;
    const buddy = document.getElementById("nm-buddy");
    //: **Which guard answered is kept** (L-general-1560: CI once left it floating on nothing for a whole visit, not reproduced):
    //: `nmb.beatLog` holds the last eight skips, `[ms, guard]`. A skip that leaves its perch lost (`nmb.glue.lost`) asks again
    //: in a few seconds, so no guard here can leave it floating until the next tab switch.
    const skip = (why, again = true) => {
      (nmb.beatLog ||= []).push([Math.round(performance.now()), why]);
      if (nmb.beatLog.length > 8) nmb.beatLog.shift();
      if (again && nmb.glue?.lost && !nmb.pinned && !nmb.placeTimer && buddy) nmb.placeTimer = setTimeout(nameMarkBuddyBeat, 3000);
    };
    if (!buddy) return;
    if (nmb.pinned) return skip("pinned", false);
    if (nmb.away || nmb.visit) return skip(nmb.away ? "away" : "visit");
    //: A board pan or zoom under it is busy too: a placement reads the page, inside the gesture's frames (mapperf); a poof (L-general-113). And while the size grip is held (`nmb-sizing`, as `nameMarkBuddyCheck` waits): a beat that stepped it aside mid-pull moved the figure out from under the pointer (companionlife "size drag": the whole companion went 486 to 863).
    const busy = buddy.matches(".nm-buddy-dragging, .nmb-walking, .nmb-poofing, .nmb-sizing") || buddy.hasAttribute("data-board-moving")
      || nameMarkBuddyMenuOpen() || buddy.classList.contains("nmb-think") || nameMarkBuddyBehindCover();
    if (busy || document.hidden) {
      skip(document.hidden ? "hidden" : "busy", false);
      nameMarkBuddyQueuePlace();
      return;
    }
    //: Not while it is out of your sight (INBOX 1673): owed, and looked at when it is seen.
    if (nmb.outOfSight) {
      nmb.owed = "beat";
      return skip("out of sight", false);
    }
    //: **Looked after a frame has drawn** (INBOX 1560, the owner's lag log:
    //: `nameMarkBuddyBeat` 156ms, 98 of it forced layout). A timer lands between
    //: the page's writes and its frame, so the first box read below settled the
    //: layout the frame was about to do anyway. One frame and a timer on (as
    //: `queueNameMarkBuddyCheck`), the layout is clean and every read is cheap;
    //: a page that stays hidden never draws one, so it does no look at all.
    if (!nmb.beatDue) {
      if (!nmb.beatFrame) {
        nmb.beatFrame = 1;
        nmb.afterClean(() => {
          nmb.beatFrame = 0;
          nmb.beatDue = true;
          try {
            nameMarkBuddyBeat();
          } finally {
            nmb.beatDue = false;
          }
        });
      }
      return;
    }
    const tab = nameMarkBuddyTab();
    const own = nameMarkBuddySpots()[tab];
    //: The page's measured spots (controls and surfaces) are kept across beats
    //: while nothing has changed them: scroll, resize and the views observer
    //: reset them, `NMB_COVERS_MAX_MS` bounds the rest (INBOX 1534: a beat on a
    //: still page re-measured every control, 224ms at 4x, 31ms of it forced).
    if (nmb.covers?.tab !== tab || performance.now() - nmb.covers.at >= NMB_COVERS_MAX_MS) nameMarkBuddyIndexReset();
    //: A new view in the tab (`nameMarkBuddyViewChanged`): a window bar was
    //: the last resort of the view it left, so it looks again, and by the
    //: tab's own preference rather than the nearest (a bar 15px away beat a
    //: card 400px away by 20 points).
    const fresh = nmb.fresh;
    nmb.fresh = false;
    const still = () => nameMarkBuddyStillGood(Number.isFinite(nmb.x) ? nameMarkBuddyNear(nmb.x, nmb.y, nmb.pose, nmb.legs, tab) : []);
    //: Read afresh before it goes: it neither leaves a place that is clear nor picks the next from where the controls were.
    if (!own && nameMarkBuddyAskAfresh(still, false)) {
      nmb.tab = tab;
      if (fresh) K.nameMarkBuddyGlanceAtPage();
      return;
    }
    nameMarkBuddyInPieces(buddy, () => {
      nmb.quiet = fresh;
      try {
        placeNameMarkBuddy(buddy, false, fresh ? null : [nmb.x, nmb.y]);
      } finally {
        nmb.quiet = false;
      }
    });
  }
  Object.assign(K, { nameMarkBuddyBeat, nameMarkBuddyBehindCover, nameMarkBuddyCheck, nameMarkBuddyCoverCheck, nameMarkBuddyCoverWatch, nameMarkBuddyLockSync, nameMarkBuddyMenuOpen, nameMarkBuddyWheel, nameMarkBuddyQueuePlace, nameMarkBuddyStillGood, nameMarkBuddySupported, nameMarkBuddyToBed, placeNameMarkBuddy, queueNameMarkBuddyCheck });
  Object.assign(window, { nameMarkBuddyBehindCover, nameMarkBuddyMenuOpen, nameMarkBuddyQueuePlace, nmbTickArm, placeNameMarkBuddy, queueNameMarkBuddyCheck });
})();
