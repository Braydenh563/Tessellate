// avatars-travel.js: watching, moving to a spot, aloft, gait, route and limbs
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NMB_COVERS_MAX_MS, NMB_CURVE, NMB_FEET, NMB_H, NMB_PLACES, NMB_SEAT, NMB_W, isAtlasSeed, nameMarkBuddyFollow, nameMarkBuddyGlue, nameMarkBuddyGlueBand, nameMarkBuddyKeepUp, nameMarkBuddyMovesNothing, nameMarkBuddyLedges, nameMarkBuddyLodge, nameMarkBuddyPut, nameMarkBuddyRest, nameMarkBuddyRide, nameMarkBuddyScaleSaved, nameMarkBuddyScroller, nameMarkBuddyScrollsWith, nameMarkBuddySetSize, nameMarkBuddyShown, nameMarkBuddyTab, nmb, nmbFollow } = K;
  //: The one size observer (`nameMarkBuddyWatch`), and the companion's read hook on it.
  //: **`nmb.afterLayout(fn)`: a read on a page just laid out** (L-ui-modernisation-367): a size observer's
  //: callback runs in the frame's own update, after its layout and before its paint, so a box read there
  //: is a lookup. A timer after the frame (`nmb.afterClean`'s old hop) was not: whatever the app wrote
  //: between the paint and the timer (a fetched list drawn, a tab's classes) was laid out inside the
  //: companion's read, its forced layout at 4x CPU. Observing the root again asks for its first report.
  function nameMarkBuddyObserver() {
    if (!nmbFollow.observer) {
      nmbFollow.observer = new ResizeObserver((entries) => {
        const root = document.documentElement;
        const body = document.body;
        //: Two passes: the root's report comes in the update's first pass, with the other observers' callbacks,
        //: which may write (a list's own resize); the body is deeper, so its report comes in a later pass, which
        //: the browser lays out first. The read is made there. One read a frame: a look writes (a class, a pose),
        //: and the next look's read in the same callback laid that out; the rest ask for the next frame.
        if (entries.some((e) => e.target === root)) {
          nmbFollow.observer.unobserve(root);
          nmbFollow.observer.observe(body);
        } else if (entries.some((e) => e.target === body)) {
          nmbFollow.observer.unobserve(body);
          const fn = nmbFollow.laid.shift();
          if (nmbFollow.laid.length) nmbFollow.observer.observe(root);
          nmb.laidAt = performance.now();
          fn?.();
        }
        let moved = !nmb.glue;
        let any = false;
        for (const e of entries) {
          if (e.target === root || e.target === body) continue;
          any = true;
          const r = e.contentRect;
          const key = `${r.width}x${r.height}`;
          if (nmbFollow.sizes.get(e.target) !== key) moved = true;
          nmbFollow.sizes.set(e.target, key);
        }
        if (any && moved) nmb.glue ? nameMarkBuddyKeepUp(1500, false) : queueNameMarkBuddyCheck();
      });
    }
    return nmbFollow.observer;
  }
  nmb.afterLayout = (fn) => {
    if (typeof ResizeObserver !== "function") return setTimeout(fn);
    nmbFollow.laid.push(fn);
    if (nmbFollow.laid.length === 1) nameMarkBuddyObserver().observe(document.documentElement);
  };
  function nameMarkBuddyWatch() {
    const g = nmb.glue;
    if (typeof ResizeObserver === "function") {
      //: One observer. Following a panel it keeps the follow loop up; on a bar,
      //: which holds nothing to follow, its going (hidden, emptied, folded away,
      //: with no scroll, resize or class change to say so) is a look at the
      //: perch now. A resize observer costs nothing while it rests.
      //: **An unchanged size renews nothing** (INBOX 1741): the first report of each box and a
      //: report of the size it already had (an observer re-armed by `nameMarkBuddyWatch`, a box
      //: resized to the same pixels) are not a move, and each kept the loop up another second and a half.
      nameMarkBuddyObserver().disconnect();
      if (nmbFollow.laid.length) nmbFollow.observer.observe(document.documentElement);
      const bar = !g && ["bar", "hang"].includes(nmb.spot?.edge?.kind) ? nmb.spot.edge.el : null;
      if (bar) nmbFollow.observer.observe(bar);
      if (g) {
        nmbFollow.observer.observe(g.el);
        const page = g.el.closest(".tab-page") || document.getElementById(`tab-${nameMarkBuddyTab()}`);
        if (page) nmbFollow.observer.observe(page);
        //: And what holds it, up to the page: content growing above its panel
        //: grows one of them, and the page itself keeps its size (INBOX 521:
        //: 140px in the air until the slow look, perchall.js).
        for (let node = g.el.parentElement; node && node !== page && node !== document.body; node = node.parentElement) nmbFollow.observer.observe(node);
      }
    }
    clearInterval(nmbFollow.poll);
    //: **The slow look reads a clean page, and only when the page was written to** (INBOX 1667, the
    //: owner's log: `avatars.js setInterval 207ms of forced layout`; probe at 4x CPU, 1.4 looks a
    //: second, max 85 to 209ms forced, each a box and a visibility read on whatever the figure's own
    //: paced steps had dirtied). A look is taken after a frame has drawn (`nmb.afterClean`), skipped
    //: while a page is arriving, and, when no tab page has been written to since the last look
    //: (`nmb.pageAt`), only every fourth time (2.8s): what moves a panel with nothing announcing it
    //: is nearly always a write to the page.
    nmbFollow.poll = g ? setInterval(() => {
      if (document.hidden || nmbFollow.frame || nmbFollow.pollWait || performance.now() < (window.uiSettlingUntil || 0)) return;
      nmbFollow.pollSkip = (nmbFollow.pollSkip || 0) + 1;
      if (nmb.contentAt <= nmbFollow.pollAt && nmbFollow.pollSkip % 4) return;
      nmbFollow.pollWait = 1;
      nmb.afterClean(() => {
        nmbFollow.pollWait = 0;
        if (!nmb.glue || document.hidden || nmbFollow.frame) return;
        nmbFollow.pollAt = performance.now();
        const was = `${nmb.x},${nmb.y}`;
        nameMarkBuddyFollow(true);
        //: Carried somewhere new by content moving its panel: under a bar or a
        //: control now, it looks again (INBOX 521: on the phone, a card pushed
        //: under the tab dock took it along, head showing over the tabs).
        if (`${nmb.x},${nmb.y}` !== was) queueNameMarkBuddyCheck();
      });
    }, 700) : 0;
  }
  //: **An area that only began to scroll after the perch** (B29's neighbour,
  //: INBOX 904 B35: "doesn't scroll with what it is perched on if the thing it
  //: is perched on is scrollable sometimes on the dashboard"). The area is
  //: chosen once, when the companion lands (`nameMarkBuddyGlue`), and the
  //: dashboard fills in after first paint: a perch made while it had nothing
  //: to scroll chose none, so the companion was carried by script, 71px off its
  //: panel mid-scroll and 2037px off once settled (companion1017-dash3.js).
  //: The first scroll of the area that is now the panel's nearest one adopts it
  //: and rides from where the panel is this frame.
  function nameMarkBuddyAdoptScroller(g, target) {
    if (!(target instanceof Element) || nmb.ride?.el === target || nmb.visit) return false;
    if (nameMarkBuddyScroller(g.el) !== target || !nameMarkBuddyScrollsWith(g.el, target)) return false;
    const box = g.el.getBoundingClientRect();
    const x = Math.round(box.left + g.dx);
    const y = Math.round(box.top + g.dy);
    g.scroller = target;
    nameMarkBuddyGlueBand(g, y);
    nameMarkBuddyRide(target, x, y);
    return Boolean(nmb.ride);
  }
  document.addEventListener("scroll", (event) => {
    //: Any scroll, glued or not: the checks and its idle motion wait for the
    //: page to be still (`nameMarkBuddyCheck`, `nameMarkBuddyTempo`).
    nmbFollow.scrollAt = performance.now();
    const g = nmb.glue;
    if (!g) return;
    const target = event.target;
    if (target !== document && !(target instanceof Node && target.contains(g.el))) return;
    //: Riding this very area: the browser has already moved it; only where
    //: it now is in the window is written down, with no read of any box.
    if (nmb.ride && target === nmb.ride.el) {
      const st = target.scrollTop;
      nmb.x = nmb.ride.left + nmb.lx;
      nmb.y = nmb.ride.top + nmb.ly - st;
      //: Lifted out of the area for a move (`nameMarkBuddyLodge`), the band is held at the area's scrolled corner here.
      const band = nmb.band;
      if (band && band.parentNode !== target) {
        const top = nmb.ride.top - st;
        band.style.top = `${top}px`;
        if (nmb.aloft === "cut") band.style.clipPath = nameMarkBuddyAloft.cut(nmb.ride, top);
      }
      //: Waiting whole where it rests (`nameMarkBuddyRest`): back in the area for the scroll, before the frame.
      if (nmb.whole) {
        nmb.whole = false;
        nameMarkBuddyLodge();
      }
      return;
    }
    if (nameMarkBuddyAdoptScroller(g, target)) return;
    //: In the scroll's own frame, so it rides with the panel rather than a
    //: frame behind it.
    nmbFollow.scrollAt = performance.now();
    nameMarkBuddyFollow();
    nameMarkBuddyKeepUp(400);
  }, { passive: true, capture: true });
  //: A scroll of the area it rides that stops where it was put: whole again (`nameMarkBuddyRest`).
  document.addEventListener("scrollend", (event) => {
    if (nmb.ride && event.target === nmb.ride.el && !nmb.aloft) nameMarkBuddyRest();
  }, { passive: true, capture: true });
  //: `transitionrun` rather than `transitionstart`, so a transition with a
  //: delay is caught when it is set going; `transitionend`,
  //: `transitioncancel` and `animationend` put it at its panel's resting
  //: place in that frame.
  for (const type of ["pointerdown", "pointerup", "keydown", "transitionrun", "animationstart", "transitionend", "transitioncancel", "animationend"]) {
    document.addEventListener(type, (event) => {
      const el = nmb.glue?.el;
      //: **A transition names what it changes** (INBOX 1591, the Focus timer's ring: a `stroke-dashoffset`
      //: transition every second kept the loop up for ever, and each look settled the page's style, 157
      //: forced settles in 30s at 4x CPU): one that places no box announces nothing.
      if (type.startsWith("transition") && event.propertyName && !NMB_PLACES.test(event.propertyName)) return;
      if (nameMarkBuddyMovesNothing(event, el)) return;
      if (!el || event.target?.closest?.("#nm-buddy")) return;
      //: Not the companion's own (its drawing starts animations all day): only a page's can move its panel.
      if (type === "transitionrun" || type === "animationstart") nmbFollow.animAt = performance.now();
      //: A transition or animation elsewhere (a typing dot, a fading line)
      //: moves nothing it perches on: it keeps the loop up without waking it.
      const near = !/^(?:transition|animation)/.test(type) || !(event.target instanceof Node) || event.target.contains(el) || el.contains(event.target);
      //: One set going on or around its panel is looked for on the next frame, not up to 120ms on (L-ui-modernisation-94):
      //: an ease-in-out slide moves under half a pixel a frame at first, so three still looks put the loop to a nap
      //: of 300ms and the companion was left 6px behind before it found the move.
      if (near && (type === "transitionrun" || type === "animationstart")) nmbFollow.movingAt = 0;
      nameMarkBuddyKeepUp(1500, near);
    }, { passive: true, capture: true });
  }

  //: Moves it, walking when it has somewhere to go: the move is a
  //: `translate` animated on the compositor from where it was, with a jump
  //: arc on the character when it changes level, and legs that step. Reduce
  //: motion and Avatar animation Off skip straight to the end.
  //: **Over a board, in the board** (INBOX 1300 C19, C20, the owner: "if it
  //: is perched on them then it should be on the same layer"; "its size
  //: should be in proportion to the zoom"). Put over the canvas itself, not
  //: on a panel or the chrome, it is drawn under the board's panels (the
  //: band's `nmb-canvas`) and sized to the board's zoom, never above its own.
  function nameMarkBuddyCanvasAt(spot, x, y) {
    const board = document.getElementById("whiteboard-container");
    if (spot.edge?.el && !board?.contains(spot.edge.el)) return null;
    //: A class check first: off its tab, the box below was a forced layout for
    //: nothing (20 to 30ms in a landing, behind the flight's own writes).
    if (!board || board.closest(".hidden")) return null;
    const r = nameMarkBuddyShown(board);
    const cx = x + NMB_W / 2;
    const cy = y + NMB_H / 2;
    return r && board.checkVisibility?.() !== false && cx > r.left && cx < r.right && cy > r.top && cy < r.bottom ? board : null;
  }
  const NMB_BOARD_WANDER = 0.1;
  //: One bored tick in this many wanders (it was 0.35: INBOX 1429, "a companion,
  //: not something that distracts"); the quiet acts fill the time instead.
  const NMB_WANDER_ODDS = 0.12;
  const NMB_WANDER_FAR_IDLE_MS = 60000;
  function nameMarkBuddyOnBoard() {
    return !!document.getElementById("wb-canvas-view")?.checkVisibility?.();
  }
  function nameMarkBuddyCanvasScale(k) {
    return Math.min(1, Math.max(0.4, Number(k) || 1));
  }
  //: **Its face holds still while the board moves** (L-mindmap-24), from the press that starts a pan or zoom (d3's
  //: `start`, whiteboard.js) and through every frame of it, until a quarter second after the last. Its idle animations
  //: restyled every frame of a 500-topic pan (worst step 35 to 42ms off, 94 to 103ms on); the carried rule holds them.
  //: Atlas's loops are held and played by script at rest (atlas-life.js, `atlasTailCalm.rest`), which outranks the
  //: CSS hold: the gesture counts as rest there, and its start and end run the rest's wakers (mapperf, 500 topics).
  //: **Held to the gesture's end** (L-mindmap-35): d3's `end` (`wbEndPanShield`) passes `true`; until it comes the mark
  //: stays 4 s past the last frame, not 250 ms. At 4x a press's first move came 380 ms after it, the mark lapsed between,
  //: and a queued perch check read every control on the board (mapperf 200 topics, Atlas on: 90 ms at the press).
  function nameMarkBuddyBoardMoves(end) {
    if (end === true && !nameMarkBuddyBoardMoves.on) return;
    nameMarkBuddyBoardMoves.on = end !== true;
    const buddy = document.getElementById("nm-buddy");
    //: An attribute no rule keys on, not a class: a class on #nm-buddy restyled the whole figure (15 to 28ms a toggle).
    if (end !== true && buddy && !buddy.hasAttribute("data-board-moving")) {
      buddy.setAttribute("data-board-moving", "");
      //: The CSS hold on a name mark's loops keys on the mark itself, so the restyle is its few parts (08-consistency.css);
      //: not Atlas's face, whose loops its rest holds (the class restyled the whole face for nothing).
      buddy.querySelector(".name-mark:not(.atl-face)")?.classList.add("nm-board-held");
      window.atlasTailCalm?.rest.stir();
    }
    clearTimeout(nameMarkBuddyBoardMoves.timer);
    nameMarkBuddyBoardMoves.timer = setTimeout(() => {
      buddy?.removeAttribute("data-board-moving");
      buddy?.querySelector(".name-mark:not(.atl-face)")?.classList.remove("nm-board-held");
      window.atlasTailCalm?.rest.soon();
    }, nameMarkBuddyBoardMoves.on ? 4000 : 250);
  }
  //: From the board's zoom (whiteboard.js, `wbZoomFrameWork`).
  function nameMarkBuddyCanvasZoom(k) {
    //: A pan or zoom moves what it sits on with no scroll, click or
    //: transition to announce it (a gesture's own events end before the
    //: transform eases): the follow loop is kept up through it (INBOX 1629).
    nameMarkBuddyKeepUp(900);
    nameMarkBuddyBoardMoves();
    if (nmb.canvas) nameMarkBuddySetSize(nameMarkBuddyScaleSaved() * nameMarkBuddyCanvasScale(k), false);
  }

  //: A peek tucks in on arrival, never on the way (INBOX 1300 C01).
  //: A peek's sink is a transition on `translate`, and none starts while an animation moves that property
  //: (the settle-in's added bob at arrival): it went 38px in one frame (companionentry). Then it is played here,
  //: from the top to the tuck over the transition's own 240ms ease-out, replacing (the bob is held under it for
  //: those 240ms): an added animation is never composited and takes the whole figure off the compositor.
  function nameMarkBuddyTuck(buddy, char, legs) {
    buddy.dataset.legs = legs;
    if (legs !== "peek" || !char?.getAnimations) return;
    const moving = char.getAnimations().some((a) => !(typeof CSSTransition === "function" && a instanceof CSSTransition) && a.effect?.getKeyframes?.().some((k) => "translate" in k));
    if (moving) char.animate([{ translate: "0px 0px" }, { translate: `0px ${nmb.edgeLine - 34}px` }], { duration: 240, easing: NMB_CURVE.launch });
  }

  function nameMarkBuddyShowMoved(buddy, x, y) {
    if (x !== nmb.x || y !== nmb.y) buddy.removeAttribute("data-crowded");
  }

  //: Whether a move starts from where it is drawn: one is under way, or it is sunk behind the bar. The hop out of a
  //: peek moves the same `translate` as the sink, so the sink's own way back never ran and it came up 38px in one
  //: frame on every leave (companionentry).
  function nameMarkBuddyOffRest(buddy, underway) {
    return underway || (buddy.dataset.legs === "peek" && !nameMarkBuddyNoTravel());
  }

  function nameMarkBuddyLegsNow(spot, travels) {
    const legs = spot?.legs || "";
    return travels && legs === "peek" ? "" : legs;
  }

  //: **Lower behind the bar rather than on a button** (L-general-8510: on the phone's Chat its head
  //: was over Send by 7px, with nowhere clear to go). A peek sinks by what it covers, never past
  //: `NMB_SINK_MAX`, so its eyes stay over the edge.
  const NMB_SINK_MAX = 20;
  function nameMarkBuddySink(buddy, spot) {
    if (spot.legs !== "peek") return;
    nmb.sink = 0;
    const [head] = K.nameMarkBuddyShape(spot.x, spot.y, spot.pose, spot.legs);
    const ledge = spot.y + NMB_SEAT;
    const hidden = K.nameMarkBuddyObstacles(nameMarkBuddyTab()).filter((b) => b.top < ledge - 2 && b.right > head.left && b.left < head.right && b.bottom > head.top);
    nmb.sink = Math.min(NMB_SINK_MAX, Math.ceil(Math.max(0, ...hidden.map((b) => b.bottom - head.top))));
    //: On the drawing's own element, not inherited (characters-lazy.css): no restyle of what is under it.
    buddy.querySelector(".nm-buddy-char")?.style.setProperty("--nmb-sink", `${nmb.sink}px`);
  }

  //: **In the window, at its size** (L-general-8510: at the largest size, dropped in a corner, 22px
  //: of its head was past the edge). A scaled figure grows round its own origin, past its box.
  //: A tuck behind the bottom bar is chosen below the box's own limit (its body is behind the bar, `bottom.top - NMB_SEAT`); clamped to the box it sat 14px higher than the chooser measured, head over the words it had cleared (L-ui-modernisation-2029: 42 px of words chosen, 561 settled at 1093x614).
  function nameMarkBuddyInWindow(spot) {
    const grow = Math.max(0, (spot.fit || nameMarkBuddyScaleSaved()) - 1);
    const side = grow && Math.ceil((NMB_W / 2) * grow) + 4;
    const head = spot.pose === "hang" || spot.legs === "peek" ? 0 : Math.ceil(NMB_SEAT * grow);
    const x = Math.min(Math.max(side, spot.x), innerWidth - NMB_W - side);
    const y = Math.min(Math.max(head, spot.y), innerHeight - NMB_H * Number(spot.legs !== "peek"));
    return [Math.round(x), Math.round(y)];
  }

  function nameMarkBuddyMoveTo(buddy, spot, instant = false) {
    //: Visiting its large view (`nameMarkBuddyVisit`): it is where you are
    //: looking at it, and goes nowhere until it is sent home.
    if (nmb.visit) return;
    //: Any other move ends a flight where it is (`nameMarkBuddyThrow`).
    nmb.flight?.stop();
    const fromKind = nmb.perch;
    const [x, y] = nameMarkBuddyInWindow({ ...spot, x: nmb.wide.within(spot.x) });
    nameMarkBuddyShowMoved(buddy, x, y);
    //: **Never a teleport** (the owner: "let the companions appear smoothly
    //: not just appear suddenly in different locations"): a move that starts
    //: while another is under way starts from where it is drawn now, not from
    //: where the last one was going.
    let was = { x: nmb.x, y: nmb.y };
    const underway = (nmb.anim && nmb.anim.playState === "running") || (nmb.glideAnim && nmb.glideAnim.playState === "running");
    const char = buddy.querySelector(".nm-buddy-char");
    let lift = 0;
    if (nameMarkBuddyOffRest(buddy, underway)) {
      const box = buddy.getBoundingClientRect();
      was = { x: box.left, y: box.top };
      lift = Number.parseFloat(String(char ? getComputedStyle(char).translate : "").split(" ")[1]) || 0;
    }
    //: And the lean it was in: a float leans into its way and a shuffle
    //: rocks, on the body's own turn, which went upright in the frame the
    //: move was cut short (jolts.js: the figure 3.7px). Read before and
    //: after the whole change of move, and what differs eased off with the
    //: lift below, whatever moved it.
    const leaning = char && nmb.hopAnim?.playState === "running" ? Number.parseFloat(getComputedStyle(char).rotate) || 0 : null;
    //: The board's box is a layout read: before the writes below, not after
    //: them, where it paid for the restyle they caused (a landing, 20 to 30ms).
    const board = nameMarkBuddyCanvasAt(spot, x, y);
    nmb.place.read(spot);
    nmb.liftAnim?.cancel();
    nmb.glideAnim?.cancel();
    nmb.glideAnim = null;
    nameMarkBuddyPut(buddy, x, y);
    //: Its size for this perch: smaller where it had to fit, its own
    //: elsewhere, eased either way (`nmb-fitting`).
    nmb.canvas = !!board;
    document.getElementById("nm-buddy-band")?.classList.toggle("nmb-canvas", nmb.canvas);
    const size = board ? nameMarkBuddyScaleSaved() * nameMarkBuddyCanvasScale(board.__zoom?.k) : spot.fit || nameMarkBuddyScaleSaved();
    //: **Its size is written after the placement's reads** (INBOX 1620): `--nmb-scale` restyles the
    //: whole drawing, and the glue and the band below read the page, so written first it was a 110
    //: to 150ms restyle inside their reads (4x CPU). `nmb.scale` is what they read, so it is set now.
    let resize = null;
    if (Math.abs(size - (nmb.scale || 1)) > 0.01) {
      nmb.scale = size;
      resize = () => {
        buddy.classList.add("nmb-fitting");
        clearTimeout(nmb.fitTimer);
        nmb.fitTimer = setTimeout(() => buddy.classList.remove("nmb-fitting"), 900);
        nameMarkBuddySetSize(size, false);
      };
    }
    //: A new place: nothing to be bored of yet (a wander sets its own).
    if (spot.kind !== nmb.perch || Math.abs(was.x - x) > 8 || Math.abs(was.y - y) > 8) {
      nmb.perchAt = Date.now();
      //: A new place, a new way to hold its arms (atlas.js's variants for
      //: each mood, `data-atlas-variant`), eased by the limbs' transition.
      if (nmb.act !== "lie" && nameMarkBuddyHasAtlas(buddy)) buddy.dataset.atlasVariant = String(K.nameMarkBuddyPickVariant(3, Number(buddy.dataset.atlasVariant ?? -1)));
    }
    nmb.perch = spot.kind || "";
    nmb.spot = spot;
    nmb.pinned = spot.kind === "pinned";
    if (!nmb.pinned) nmb.tucked = false;
    //: A move of any kind starts its settle floor (`NMB_MIND.move`) and ends any wait for company.
    nmb.settledAt = Date.now();
    nameMarkBuddyGlue(spot, x, y);
    nmb.edgeType = spot.edge?.type || "";
    //: Where it is put, the bar clip of this perch (none off a bar); a move that travels lifts it below (`nameMarkBuddyAloft`) until it lands.
    nameMarkBuddyAloft.rest();
    //: Where its panel's top edge crosses it, for peeking from behind it.
    nmb.edgeLine = spot.pose === "sit" ? NMB_SEAT : NMB_FEET - 1;
    const poseChanged = buddy.dataset.pose !== spot.pose;
    //: `--nmb-edge` follows `data-pose` in the CSS (characters-lazy.css, L-ui-modernisation-388): an inline write restyled the whole drawing.
    buddy.dataset.perch = nmb.perch;
    nameMarkBuddyGait(buddy);
    nmb.poseWas = buddy.dataset.pose || "";
    buddy.dataset.pose = spot.pose;
    const dx = was.x - x;
    const dy = was.y - y;
    const travels = !instant && typeof buddy.animate === "function" && Number.isFinite(dx) && Number.isFinite(dy) && (Math.abs(dx) >= 1 || Math.abs(dy) >= 1);
    clearTimeout(nmb.legsTimer);
    buddy.dataset.legs = nameMarkBuddyLegsNow(spot, travels);
    buddy.dataset.side = spot.side || "";
    nmb.pose = spot.pose;
    nmb.legs = spot.legs || "";
    nameMarkBuddySink(buddy, spot);
    K.nameMarkBuddyKeepFrame(buddy);
    resize?.();
    if (!Number.isFinite(dx) || !Number.isFinite(dy) || (Math.abs(dx) < 1 && Math.abs(dy) < 1)) return;
    nmb.anim?.cancel();
    nmb.hopAnim?.cancel();
    //: A move cut short leaves nothing of itself behind (its own end no
    //: longer takes these off: see `nameMarkBuddyPoof`), eased from where
    //: its stride had it (jolts.js: the body 5.1px in a frame).
    const stop = () => buddy.classList.remove("nmb-poofing", "nmb-walking");
    if (instant || typeof buddy.animate !== "function") {
      stop();
      return;
    }
    //: Nothing to hand over when it was neither walking nor poofing (a landing
    //: from a throw): the blend's reads are two restyles of the rig.
    if (buddy.classList.contains("nmb-poofing") || buddy.classList.contains("nmb-walking")) nameMarkBuddyBlend(buddy, stop);
    K.nameMarkBuddyGo(buddy, dx, dy, spot, poseChanged, was, underway);
    //: **A move puts it back in the hit test at once** (L-general-798, companionmenu "right-click mid-poof", CI on PR 391).
    //: `data-nmb-far` is written on the mouse's own moves, so a figure that arrives under a still mouse stayed
    //: click-through until the next move, and a right-click made that frame went to the page behind it. It is now
    //: moving, and `away` says no while it is.
    K.nameMarkBuddyPointer?.mark();
    const overBars = ["bar", "hang", "dock", "corner", "pinned"];
    nameMarkBuddyAloft(!overBars.includes(spot.kind) && !overBars.includes(fromKind));
    K.nameMarkBuddyState(buddy);
    const moving = nmb.anim;
    //: L-general-799: the move's end looks at the pointer again, so a mouse that stayed far and still while it
    //: walked puts it back out of the hit test (`away` answers no until every animation has finished).
    moving?.finished.then(() => nmb.anim === moving && K.nameMarkBuddyState(buddy), () => {});
    moving?.finished.then(() => {
      K.nameMarkBuddyPointer?.mark();
    }, () => {});
    if (buddy.dataset.legs !== (spot.legs || "")) {
      //: The tuck waits for the body's own move too: set while a lean on the char holds `translate`, the sink's
      //: transition never starts and it drops 38px in one frame when the lean ends (companionentry, 1 in 5).
      const moves = [nmb.anim, nmb.hopAnim].filter(Boolean);
      const tuck = () => nmb.spot === spot && nameMarkBuddyTuck(buddy, char, spot.legs || "");
      const end = Math.max(0, ...moves.map((a) => Number(a.effect?.getComputedTiming?.().endTime) || 0));
      nmb.legsTimer = setTimeout(() => Promise.allSettled(moves.map((a) => a.finished)).then(tuck), end || 900);
    }
    //: Cut off in mid-air (a hop's arc, a float's lift), the figure comes
    //: down from where it was drawn, added to the new way, not snapped to it.
    const turn = leaning === null ? 0 : leaning - (Number.parseFloat(getComputedStyle(char).rotate) || 0);
    if ((lift || Math.abs(turn) > 0.2) && char && typeof char.animate === "function") nmb.liftAnim = char.animate([{ translate: `0px ${lift}px`, rotate: `${turn}deg` }, { translate: "0px 0px", rotate: "0deg" }], { duration: 240, easing: NMB_CURVE.out, composite: "add" });
  }

  //: **Whole in the air** (INBOX 1463, 1432: "cut in half at like 3 points as
  //: it fell"). Riding a panel, the band and its shutter clip it to that panel's
  //: box under its sticky bar, which is right at rest and wrong in flight: a
  //: move is glued to where it lands before it plays, so a drop from the
  //: Library's sub-tabs onto a card was cut at the list's top edge for 528ms
  //: (tests/test_companion_fall_split_1463.py). Lifted while a move plays, back
  //: when it lands, unless a newer move is flying by then.
  //: **But not over the top or bottom bar on the way between two perches in a panel**
  //: (INBOX 1111, 390 wide: a glide to a new perch after a scroll drew 15px of Atlas's tail over
  //: the top bar for 264ms; the lift let a figure the shutter had cut at rest show whole over the bar).
  //: `cut` keeps the lift but clips the band at the bars' edges. An entrance from above the window,
  //: a move from or to a bar and a flight stay whole.
  function nameMarkBuddyAloft(cut = false) {
    const band = nmb.band;
    const anim = nmb.anim;
    if (!band || anim?.playState !== "running") return;
    //: Between two perches of the area it rides it stays in the area, which clips the move inside the bars
    //: and scrolls it with the page; lifting it would move the band twice a move (`nameMarkBuddyLodge`).
    if (cut && nmb.ride && band.parentNode === nmb.ride.el) return;
    nmb.aloft = cut && nmb.ride ? "cut" : "whole";
    if (nmb.ride) nameMarkBuddyLodge();
    else band.style.clipPath = "";
    const land = () => {
      if (nmb.anim !== anim && nmb.anim?.playState === "running") return;
      nmb.aloft = "";
      nmb.whole = K.nameMarkBuddyRestsWhole();
      nameMarkBuddyLodge();
      nameMarkBuddyAloft.rest();
    };
    anim.addEventListener("finish", land, { once: true });
    anim.addEventListener("cancel", land, { once: true });
  }
  //: The lifted band's clip for a move in the air: from the top bar's bottom edge to the bottom bar's top edge,
  //: as distances from the band's corner (`t`, a point at the area's scrolled corner), open at the sides.
  nameMarkBuddyAloft.cut = (r, t) => `inset(${r.barLo - t}px -9999px ${t - r.barHi}px -9999px)`;
  //: **At rest on a bar it is clear of the bar** (INBOX 1111, the owner: no overlap anywhere). Hanging from the top bar its ring,
  //: head and wisps reached 10 to 18px up into it (27 at 390 wide, 150%), over the lower edge of the "Reminders" tab at 1280; sitting or
  //: standing on the dock or status bar its tail and legs reached 19 to 24px down into it (pixel diff of the bar, companion hidden vs
  //: shown). The band has no box off a ride (0 by 0 at the window's corner), so an inset with the bar's edge, whole px, as a distance
  //: from that corner and the rest open keeps only what is under the top bar's edge (hanging) or over the bottom bar's (a bar perch). `on`
  //: false lifts it (a pull or a throw takes the figure over the bars whole); a move in the air has its own lift above.
  nameMarkBuddyAloft.rest = (on = true) => {
    const band = document.getElementById("nm-buddy-band");
    if (!band) return;
    const kind = nmb.ride ? "" : nmb.perch;
    const want = on && (kind === "hang" || kind === "bar");
    //: **The bars are read once per perch and window** (L-ui-modernisation-62): every act's state write calls this
    //: after the act's class went on, and the bars' box read was the task's first layout read, settling the figure's
    //: restyle and the page's layout (660ms of it over 30 acts at 4x on Atlas, a CPU profile). The bars' edges move
    //: with the window; the clip is kept while the perch, the window and the written clip are as they were, 15s at most.
    const key = want ? `${kind}|${innerWidth}x${innerHeight}` : "";
    const kept = nameMarkBuddyAloft.kept;
    if (kept && kept.key === key && kept.clip === band.style.clipPath && performance.now() - kept.at < NMB_COVERS_MAX_MS) return;
    const { top, bottom } = want ? nameMarkBuddyLedges() : {};
    band.style.clipPath = kind === "hang" && top ? `inset(${Math.ceil(top.bottom)}px -9999px -9999px -9999px)` : kind === "bar" && bottom ? `inset(-9999px -9999px -${Math.floor(bottom.top)}px -9999px)` : "";
    nameMarkBuddyAloft.kept = { key, clip: band.style.clipPath, at: performance.now() };
  };

  //: **How it gets there: by the way its body moves, never a slide** (the
  //: owner, 2026-09-27: "instead the slight position displacements, the
  //: companion instead walks or jumps, fly, to the new position ... if it is
  //: close, if it is further away then it will teleport ... It is a
  //: companion, not a fake soulless construct"). It is already at its new
  //: place (`nameMarkBuddyPut`); this plays the way from `dx`, `dy` back to
  //: it. Distances are in its own size (`NMB_W` times its scale), so a large
  //: companion takes a longer step before it needs a walk:
  //: Reduced motion is a crossfade; thrown or let go, the flight or the fall;
  //: from out of sight or very far, a poof; otherwise the way the geometry
  //: chooses (`nameMarkBuddyRoute`). Every one eases from rest to rest, or
  //: from the speed it already had, so its speed never jumps.
  const NMB_HOP_SIZES = 0.7;
  const NMB_FAR_SIZES = 3;
  //: A climb up an edge only within this many of itself; further is a path.
  const NMB_FAR_POOF_SIZES = 5;
  const NMB_FLYERS = ["bat", "bird", "owl", "ghost", "bee", "butterfly", "fairy", "angel", "dragon", "phoenix"];
  //: **A way of moving by look** (the owner: "masculine and feminine ways to
  //: stand and move the body"): Atlas's look (its drawing says which) or,
  //: for a face drawn from a name, Appearance's Face look. Heavier is slower,
  //: with a deeper bob and a wider step; lighter is quicker and softer, with
  //: a sway. `data-gait` for the CSS; `NMB_GAIT_PACE` for the travel's time.
  const NMB_GAIT_PACE = { masculine: 1.12, feminine: 0.94 };
  function nameMarkBuddyGait(buddy) {
    const atlas = buddy.querySelector("svg.atl-layer")?.dataset.atlasLook || "";
    const face = typeof appearancePref === "function" ? appearancePref("face-look", "mixed") : "mixed";
    const gait = atlas || (face === "masculine" || face === "feminine" ? face : "");
    if ((buddy.dataset.gait || "") !== gait) {
      if (gait) buddy.dataset.gait = gait;
      else delete buddy.dataset.gait;
    }
    nmb.step?.(buddy);
    return gait;
  }
  function nameMarkBuddyFlies(buddy) {
    const seed = buddy.dataset.seed || "";
    return isAtlasSeed(seed) || NMB_FLYERS.includes(nmb.reading?.animal) || nmb.pose === "float";
  }
  //: **A crossfade, never a blink out and back** (INBOX 443, the owner: "I
  //: also want companion transitions to be better even with reduced motion
  //: on"). Without travel (reduced motion, Companion movement's Fades) or
  //: carried asleep, it used to fade out where it was, be gone for a moment,
  //: then fade in where it went: at the middle there was no companion at all.
  //: Now a still copy stays where it was and fades out while it fades in where
  //: it is, over the same time, so at every moment the two make one. Only
  //: opacity moves, on the compositor; the copy is the element's own drawing
  //: at that moment, never sent a pointer or read by a screen reader, and is
  //: gone when the fade ends or the next move starts. It keeps the id for one
  //: reason: every rule that draws the companion is written on `#nm-buddy`,
  //: and it is put after the companion, so `getElementById` and every
  //: `querySelector` find the companion first.
  function nameMarkBuddyCrossfade(buddy, dx, dy, ms) {
    nmb.ghost?.remove();
    nmb.ghost = null;
    const ease = { duration: ms, easing: NMB_CURVE.inOut };
    if (buddy.parentNode && Number.isFinite(nmb.lx) && Number.isFinite(nmb.ly)) {
      const ghost = buddy.cloneNode(true);
      ghost.setAttribute("aria-hidden", "true");
      ghost.inert = true;
      ghost.classList.add("nmb-ghost");
      ghost.style.transform = `translate(${nmb.lx + dx}px, ${nmb.ly + dy}px)`;
      buddy.after(ghost);
      nmb.ghost = ghost;
      const gone = () => {
        ghost.remove();
        if (nmb.ghost === ghost) nmb.ghost = null;
      };
      ghost.animate([{ opacity: 1 }, { opacity: 0 }], { ...ease, fill: "forwards" }).finished.then(gone, gone);
    }
    nmb.anim = buddy.animate([{ opacity: 0 }, { opacity: 1 }], ease);
  }
  //: **The way there, by the shape of the move** (INBOX 455 (2), the owner:
  //: "more and better transitions between positions"). Pure, so a test runs
  //: it: `dx`, `dy` from where it is going back to where it was, `size` its
  //: width, `roll` a draw in [0, 1).
  //:   a flyer          a hop or a float for a step, a leap or a float across
  //:                    a change of level, a float, and the far ways when far
  //:   a small step     a hop, a shuffle or a scoot, one in three each
  //:   mostly up or down, within `NMB_FAR_POOF_SIZES`  climb: along its
  //:                    ledge, then up the edge hand over hand (down it first,
  //:                    then along, going down)
  //:   a change of level within `NMB_FAR_SIZES`  leap: a crouch, an arc over
  //:                    the gap with its arms out, a landing
  //:   further          "far": `companionPathPlan` (companion-menu.js) draws a run,
  //:                    an arc or a drop, paced by its length, never a vanish
  //:   anything else    walk, along the ledge it is on
  function nameMarkBuddyRoute(dx, dy, size, flies, poseChanged, roll) {
    const d = Math.hypot(dx, dy);
    const ax = Math.abs(dx);
    const ay = Math.abs(dy);
    //: A flyer (Atlas among them) only ever floated, or glided when far (the
    //: owner, 2026-10-10: "the companion doesn't really have any variation in
    //: how it moves around at various distances"): now a little bob of a hop
    //: or a float for a step, a swooping leap across a change of level one
    //: time in two, and far, the far ways (a glide, a walk on the level, a poof).
    if (flies) {
      if (d > size * NMB_FAR_SIZES) return "far";
      if (d < size * NMB_HOP_SIZES && !poseChanged) return roll < 0.5 ? "hop" : "float";
      return ay > 36 && roll < 0.5 ? "leap" : "float";
    }
    if (d < size * NMB_HOP_SIZES && !poseChanged) return ["hop", "shuffle", "scoot"][Math.floor(roll * 3)];
    if (ay > 48 && ay > ax * 0.8 && d < size * NMB_FAR_POOF_SIZES) return "climb";
    if (ay > 36 && d < size * NMB_FAR_SIZES) return "leap";
    return d > size * NMB_FAR_SIZES ? "far" : "walk";
  }

  //: **Limbs in motion** (INBOX 469, the owner: "have the arms and legs be
  //: used a bit for various position, action etc changes and transitions").
  //: One gesture per way of going, paced to the move: a leap crouches with
  //: its arms back, then holds them out for balance and reaches its legs for
  //: the landing; a glide spreads them like wings; a float is a stroke of the
  //: arms with the hem trailing; a new act starts with a small lift of the
  //: arms. Frames are `[offset, degrees, scaleY]` for the left side; the right
  //: is the mirror, and the hem (Atlas's lower layer) leans against the way
  //: it goes. On `rotate` and `scale`, the individual properties, with no end
  //: frames: each adds to the pose's own `transform` and comes back to it, and
  //: a cancelled one leaves the pose as it was. The walk's arm swing and the
  //: climb's reach are the CSS's (`.nmb-walking`, `data-travel`), looped.
  //: **Never a T** (INBOX 1589, the owner: arms "going in like opposite
  //: directions but like fully extended"): a glide's wings open the arms to
  //: about 55 degrees from the floating pose's 28, not 94 (straight out).
  const NMB_LIMB_MOVES = {
    leap: { arm: [[0.14, -16], [0.5, 52], [0.84, 16]], leg: [[0.14, 0, 0.84], [0.5, 16, 0.76], [0.86, -4, 1.05]], lower: [[0.2, -4], [0.55, 10], [0.86, -3]] },
    glide: { arm: [[0.22, 28], [0.76, 24]], leg: [[0.25, -5, 0.86], [0.75, -5, 0.86]], lower: [[0.25, 12], [0.75, 9]] },
    float: { arm: [[0.25, -12], [0.6, 30], [0.86, 8]], lower: [[0.3, 10], [0.72, 6], [0.9, -3]] },
    cue: { arm: [[0.4, 20]] },
  };
  //: No generic arm turns faster than the Atlas rig's cap (L83): 200 a second at the fastest is 129 mean (ease-in-out peaks at 1.55x).
  //: A gesture's `[offset, degrees]` frames give up angle, not time: each step and the return are cut to what the cap allows.
  const NMB_ARM_MEAN_SPEED = 129;
  function nmbArmKeys(frames, ms) {
    const room = (from, to) => (NMB_ARM_MEAN_SPEED * (to - from) * ms) / 1000;
    const out = [];
    let at = 0;
    let off = 0;
    for (const [o, deg] of frames) {
      at = Math.max(at - room(off, o), Math.min(at + room(off, o), deg));
      out.push([o, at]);
      off = o;
    }
    for (let i = out.length; i--; ) {
      const next = out[i + 1];
      out[i][1] = Math.sign(out[i][1]) * Math.min(Math.abs(out[i][1]), room(out[i][0], next ? next[0] : 1) + (next ? Math.abs(next[1]) : 0));
    }
    return out.map(([o, d]) => [o, Math.round(d * 10) / 10]);
  }
  function nameMarkBuddyLimbs(buddy, kind, ms = 0, delay = 0, way = 1) {
    for (const anim of nmb.limbAnims || []) anim.cancel();
    nmb.limbAnims = [];
    const move = NMB_LIMB_MOVES[kind];
    if (!move || !ms || typeof buddy.animate !== "function") return;
    const timing = { duration: ms, delay, easing: NMB_CURVE.inOut, id: "nmb-limb" };
    const part = (sel, list, side) => {
      for (const el of list ? buddy.querySelectorAll(sel) : []) {
        const m = side(el);
        nmb.limbAnims.push(el.animate(list.map(([offset, deg, sy]) => (sy ? { offset, rotate: `${deg * m}deg`, scale: `1 ${sy}` } : { offset, rotate: `${deg * m}deg` })), timing));
      }
    };
    part(".nmb-arm", move.arm && nmbArmKeys(move.arm, ms), (el) => (el.classList.contains("nmb-arm-r") ? -1 : 1));
    //: Atlas's legs are two `<svg>` roots (`nmb-leg atl-layer`), on which
    //: `rotate` and `scale` are never composited: its boxes (`.atl-lw-leg-*`,
    //: atlas.js) take the gesture and the roots are left to the pose.
    part(".nmb-leg:not(.atl-layer), .atl-lw-leg-l, .atl-lw-leg-r", move.leg, (el) => (el.matches(".nmb-leg-r, .atl-lw-leg-r") ? -1 : 1));
    part(".atl-lw-lower", move.lower, () => way);
    //: Atlas's arms follow a gesture through its rig (atlas.js, `atlasRig`),
    //: which reads it off each arm's probe: wake the rig for it.
    atlasRigWake(buddy);
    //: Atlas's arms are inside its body layer's drawing, where a moving part
    //: lays out and repaints the layer each frame (companionroutes.js: 80
    //: layouts over a float), so they are paced as the walk's steps are
    //: (`nameMarkBuddyTempo`), from now rather than its next look.
    if (buddy.querySelector("svg.atl-layer .nmb-arm")) {
      nmb.tempoNow();
    }
  }

  //: The way it is about to go, -1 or 1 (`--nmb-lean`): the walk's bob and
  //: glide lean into it (`.nm-buddy-char`) and so does the skirt's trail (its
  //: own root). The property does not inherit (the CSS says why: written on
  //: the buddy it restyled all 528 descendants), so the buddy carries it for
  //: the first and the skirt's root is written to directly.
  function nameMarkBuddyWay(buddy, way) {
    buddy.style.setProperty("--nmb-lean", way);
    for (const el of buddy.querySelectorAll(".atl-lw-root-lower")) el.style.setProperty("--nmb-lean", way);
  }

  //: **A body hanging by its hands has no stride** (INBOX 1698, the owner: it "flew across the top of my screen but
  //: with the walking legs animation"): a move that sets off from a hang slides along its bar without `nmb-walking`.
  //: Nor one going to hang (B61: the stride loops ran through a stand to hang slide); `nmb.pose` is the pose it moves into.
  nmb.feetDown = () => nmb.poseWas !== "hang" && nmb.pose !== "hang";

  //: Which way of going its limbs are in (the CSS's `data-travel`), and for
  //: a move in two parts (a climb: along, then up), the part after `at` ms.
  function nameMarkBuddyTravel(buddy, kind, at = 0, then = "") {
    clearTimeout(nmb.travelTimer);
    const set = (k) => {
      if (k) buddy.dataset.travel = k;
      else delete buddy.dataset.travel;
    };
    set(kind);
    if (at) nmb.travelTimer = setTimeout(() => set(then), at);
  }
  Object.assign(K, { NMB_BOARD_WANDER, NMB_FAR_SIZES, NMB_GAIT_PACE, NMB_WANDER_FAR_IDLE_MS, NMB_WANDER_ODDS, nameMarkBuddyAloft, nameMarkBuddyCrossfade, nameMarkBuddyFlies, nameMarkBuddyLimbs, nameMarkBuddyMoveTo, nameMarkBuddyOnBoard, nameMarkBuddyRoute, nameMarkBuddyTravel, nameMarkBuddyWatch, nameMarkBuddyWay });
  Object.assign(window, { NMB_LIMB_MOVES, nameMarkBuddyAloft, nameMarkBuddyBoardMoves, nameMarkBuddyCanvasZoom, nameMarkBuddyLimbs, nameMarkBuddyMoveTo, nameMarkBuddyTravel, nameMarkBuddyWatch, nameMarkBuddyWay });
})();
