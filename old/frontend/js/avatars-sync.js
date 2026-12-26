// avatars-sync.js: nudging, syncing to the page, resize and the hint
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NMB_EXPR_EVENTS, NMB_SLEEP_MS, characterFor, dropAnimations, nameMarkBuddyAppear, nameMarkBuddyBand, nameMarkBuddyBeat, nameMarkBuddyBellErrand, nameMarkBuddyBuild, nameMarkBuddyChatErrand, nameMarkBuddyCheck, nameMarkBuddyChoose, nameMarkBuddyCovers, nameMarkBuddyDrift, nameMarkBuddyEase, nameMarkBuddyEdges, nameMarkBuddyErrand, nameMarkBuddyGone, nameMarkBuddyHeadAt, nameMarkBuddyHits, nameMarkBuddyIndexReset, nameMarkBuddyKeepSpots, nameMarkBuddyKeepUp, nameMarkBuddyMotionApply, nameMarkBuddyMoveTo, nameMarkBuddyObstacles, nameMarkBuddyOrigin, nameMarkBuddyPerches, nameMarkBuddyPet, nameMarkBuddyPrewarm, nameMarkBuddyReact, nameMarkBuddyRefit, nameMarkBuddyRideBox, nameMarkBuddySchedule, nameMarkBuddyScroller, nameMarkBuddySeed, nameMarkBuddySeen, nameMarkBuddyShape, nameMarkBuddySpotFor, nameMarkBuddySpots, nameMarkBuddyStillGood, nameMarkBuddySupported, nameMarkBuddyTab, nameMarkBuddyTick, nameMarkBuddyWander, nameMarkBuddyWordsUnder, nameMarkBuddyYoursObstacles, nameMarkWarmOwn, nameMood, nmb, nmbTempo, queueNameMarkBuddyCheck } = K;
  const NMB_NUDGE = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

  function nameMarkBuddyNudge(buddy, dx, dy) {
    if (!Number.isFinite(nmb.x)) return;
    const spot = { x: nmb.x + dx, y: nmb.y + dy, pose: nmb.pose, legs: nmb.legs };
    nmb.placedAt = Date.now();
    nameMarkBuddyMoveTo(buddy, spot);
    const spots = nameMarkBuddySpots();
    delete spots["*"];
    spots[nameMarkBuddyTab()] = nameMarkBuddySpotFor(spot);
    nameMarkBuddyKeepSpots(spots);
  }

  function syncNameMarkBuddy() {
    const seed = nameMarkBuddySeed();
    let buddy = document.getElementById("nm-buddy");
    if (!seed) {
      dropAnimations(buddy);
      buddy?.remove();
      nameMarkBuddyGone();
      return;
    }
    const fresh = !buddy;
    nameMarkBuddyMotionApply();
    if (fresh) buddy = nameMarkBuddyBuild();
    if (buddy.dataset.seed !== seed) {
      buddy.dataset.seed = seed;
      //: Its mood and species lean its choices (`nameMarkBuddyDecide`).
      nmb.reading = nameMood(seed);
      buddy.dataset.feel = nmb.reading?.mood || "";
      const char = buddy.querySelector(".nm-buddy-char");
      const old = char.querySelector(".nm-figure");
      dropAnimations(old);
      old?.remove();
      char.prepend(characterFor(seed).figure());
      //: The companion's CSS asks "is this the layered Atlas figure, and which look" of this one
      //: attribute, not of `:has(.atl-figure)`: a :has() on #nm-buddy re-matched its 790 elements on
      //: every insert or remove under it (18 ms a time at 4x; INBOX 1778 d).
      const figureLook = char.querySelector(".atl-figure-box")?.dataset.atlasLook;
      if (figureLook) buddy.dataset.atlasFigure = figureLook;
      else delete buddy.dataset.atlasFigure;
      //: A new face starts from its own look.
      nmb.expr = "";
      nmb.exprHold = "";
      clearTimeout(nmb.exprTimer);
      nmb.exprTimer = 0;
      nameMarkBuddyPrewarm(seed);
      //: A new drawing has new animations: looked for again at once.
      nmbTempo.seen = 0;
      if (!nmbTempo.timer) nmb.tempoNow();
      //: **A new figure looks at once whether it covers a control** (L-general-47): Atlas's shape over the spot "me" chose
      //: covered the status bar's Navigation history and was found only at the next idle look, 7.7 s on, its walk off
      //: (+340 ms/s of main thread) landing in companionperf's idle window in 3 of 4 fresh runs.
      if (!fresh) queueNameMarkBuddyCheck();
      buddy.querySelector(".nm-buddy-face").setAttribute(
        "aria-label",
        `${seed}, your companion. Click to say hello, double-click to enlarge, drag to move, right-click or Shift+F10 for its menu.`,
      );
    }
    //: **Never drawn before it has a place** (the owner, 2026-09-27: it
    //: "appeared for a split second at the top right ... then it smoothly
    //: appeared, but then ... pretty suddenly slightly adjusted its position
    //: to perch"). It was placed the moment it was built, while the page was
    //: still filling in: measured at 1093x614, drawn at a card's corner at
    //: y=202, then carried 142px and 18px more in two single-frame jumps as
    //: the dashboard's content arrived above that card. Now it is built hidden
    //: (`nmb-away`, which starts with no transition) and comes in as it does
    //: to a tab (`nameMarkBuddyAppear`): once the page has stopped moving
    //: under the perch it chose (`nameMarkBuddySettle`).
    if (fresh) {
      nmb.x = nmb.y = NaN;
      nmb.tab = "";
      nmb.away = true;
      nmb.absent = false;
      buddy.classList.add("nmb-away");
      clearTimeout(nmb.appearTimer);
      nmb.appearTimer = 0;
      nameMarkBuddyAppear(buddy);
    }
    nameMarkBuddySchedule();
  }

  //: Re-checked when the body's classes change (the back-to-top button
  //: toggles `scroll-top-visible`), when a toast comes or goes, when a scroll
  //: settles (a card it stands on may have moved), and on resize, where it
  //: chooses again.
  if (typeof MutationObserver === "function") {
    const toasts = document.getElementById("toast-box");
    if (toasts) {
      new MutationObserver((records) => {
        queueNameMarkBuddyCheck();
        //: Something new on screen: it looks at it (rate-limited with the
        //: other things it notices, `nameMarkBuddyReact`).
        const added = records.flatMap((r) => [...r.addedNodes]).find((n) => n instanceof Element);
        if (added) requestAnimationFrame(() => nameMarkBuddyReact("toast", added));
      }).observe(toasts, { childList: true });
    }
  }
  document.addEventListener("scrollend", () => queueNameMarkBuddyCheck(), { passive: true, capture: true });
  //: A surface that puts controls where it may be standing says so (`mm:controls-changed`, the capture
  //: card's `settle`): the measured boxes are dropped and it looks once, so it is not left over them
  //: until its next beat (INBOX 1592). An event, not a call, because this file is a lazy bundle.
  document.addEventListener("mm:controls-changed", () => {
    nameMarkBuddyIndexReset();
    queueNameMarkBuddyCheck();
  });
  document.addEventListener("transitionend", (event) => {
    if (event.target?.closest?.("#scroll-top, .chat-jump-latest")) queueNameMarkBuddyCheck();
  });
  let nameMarkBuddyResize = 0;
  onViewportResize({
    write: () => {
      nameMarkBuddyKeepUp();
      clearTimeout(nameMarkBuddyResize);
      //: Read after layout (L-general-439: in the timer its controls read laid out the resized page, 94.6ms forced at 4x).
      nameMarkBuddyResize = setTimeout(() => nmb.afterLayout(nameMarkBuddyRefit), 150);
    },
  });

  // --- being found ------------------------------------------------------------------
  //: **A one-time nudge** (the owner: "the companion should be advertised or
  //: made more learnable that it is a feature in some places"). Besides its
  //: catalogue row, its Help line and its tour card: once, after three days
  //: of use or the first time Appearance is opened, a toast asks whether you
  //: want one, with Turn on; its own x is "not now". Either way it is never
  //: shown again, and never while the companion is already on or the app is
  //: locked.
  const NMB_HINT_AFTER_MS = 3 * 24 * 60 * 60 * 1000;
  function nameMarkBuddyHint(fromAppearance = false) {
    let since = 0;
    try {
      if (prefs.get("nm-buddy-hint", null) === "done") return;
      since = Number(prefs.get("nm-buddy-first-seen", null)) || 0;
      if (!since) {
        since = Date.now();
        prefs.set("nm-buddy-first-seen", String(since));
      }
    } catch (e) {
      return;
    }
    if (!fromAppearance && Date.now() - since < NMB_HINT_AFTER_MS) return;
    if (nameMarkBuddySeed() || typeof toastAction !== "function") return;
    const lock = document.getElementById("lock-overlay");
    if (lock && !lock.classList.contains("hidden")) return;
    //: Not during the welcome or the tour (first-run sweep, 2026-10-11): the
    //: tour's Appearance step opens that pane, and the offer drew over Settings
    //: and beside the tour's card, a second voice in the middle of the first.
    //: Left unmarked, so it is offered the next time instead.
    for (const id of ["tour-card", "onboarding-overlay"]) {
      const surface = document.getElementById(id);
      if (surface && !surface.classList.contains("hidden")) return;
    }
    try {
      prefs.set("nm-buddy-hint", "done");
    } catch (e) {
      // Shown this once at least.
    }
    //: Two lines beside its button, not three (measured 72px of message at
    //: 384px wide before; INBOX 743 "poorly shown").
    toastAction("Want a companion on screen? It reacts to what you do.", "Turn on", () => {
      try {
        prefs.set("avatar-buddy", "me");
      } catch (e) {
        // On for this visit.
      }
      const select = document.getElementById("avatar-buddy");
      if (select) select.value = "me";
      syncNameMarkBuddy();
    });
  }
  //: Checked once a little after start, and again a minute later in case the
  //: app was still locked.
  setTimeout(() => nameMarkBuddyHint(), 20000);
  setTimeout(() => nameMarkBuddyHint(), 80000);
  //: **A pull from the drawing is a grab** (INBOX 1696 bb, the owner: "the screen
  //: scrolls again when I throw the in-app companion (sometimes)"). Sitting or
  //: standing, its handle ends at the seat or the soles so a button under the
  //: legs stays usable, but the drawing reaches 19px left, 26 right and 47 below
  //: the handle (buddyhit1696.js): a pull that began there was the page's, a text
  //: selection that autoscrolls. A press on the drawing outside the handle that
  //: becomes a pull (4px) is now taken as a grab of the companion: the page's
  //: selection never starts and the face gets the press (its own pull code runs).
  //: A plain click is untouched and goes through to what is under it.
  // pull-grab:begin
  (() => {
    let arm = null;
    let swallow = false;
    const drawn = (buddy, x, y) => [...buddy.querySelectorAll(".nm-buddy-char svg, .nm-buddy-char img, .nm-buddy-char canvas")].some((el) => {
      const r = el.getBoundingClientRect();
      return x >= r.left && x <= r.right && y >= r.top && y <= r.bottom;
    });
    //: **A press far from it asks no box** (the owner's lag log, `input 408ms pointerdown`: this listener read every part's
    //: box on every press anywhere, a layout flush of whatever the page had just written): from where it stands (`nmb`),
    //: a press beyond the drawing's reach (19px left, 26 right, 47 below its handle, rounded up) is not on it. Walking,
    //: riding or unplaced, `nmb` is not where it is drawn, and the boxes are read as before.
    const far = (x, y) => {
      if (!Number.isFinite(nmb.x) || !Number.isFinite(nmb.y) || nmb.ride || [nmb.anim, nmb.hopAnim, nmb.glideAnim].some((a) => a && a.playState !== "idle" && a.playState !== "finished")) return false;
      const sc = nmb.scale || 1;
      return x < nmb.x - 40 || y < nmb.y - 40 || x > nmb.x + K.NMB_W * sc + 40 || y > nmb.y + K.NMB_H * sc + 70;
    };
    document.addEventListener("pointerdown", (event) => {
      arm = null;
      swallow = false;
      const buddy = document.getElementById("nm-buddy");
      if (!buddy || event.button !== 0 || event.target?.closest?.("#nm-buddy") || far(event.clientX, event.clientY) || !drawn(buddy, event.clientX, event.clientY)) return;
      arm = { id: event.pointerId, x: event.clientX, y: event.clientY };
    }, true);
    document.addEventListener("pointermove", (event) => {
      if (!arm || event.pointerId !== arm.id || Math.hypot(event.clientX - arm.x, event.clientY - arm.y) < 4) return;
      //: What is under it has the press already: a panel dragged by its title stopped after 15px and the companion
      //: standing there was picked up instead. (A touch is always held by what it landed on, so it says nothing there.)
      if (event.pointerType !== "touch" && event.target.hasPointerCapture?.(event.pointerId)) return void (arm = null);
      const face = document.getElementById("nm-buddy")?.querySelector(".nm-buddy-face");
      const from = arm;
      arm = null;
      if (!face) return;
      swallow = true;
      getSelection()?.removeAllRanges();
      face.dispatchEvent(new PointerEvent("pointerdown", { button: 0, clientX: from.x, clientY: from.y, pointerId: from.id, bubbles: true }));
    }, true);
    //: A selection that has not begun never does while the press is armed (a wobble included).
    document.addEventListener("selectstart", (event) => { if (arm || swallow) event.preventDefault(); }, true);
    //: The click a grab ends in is the companion's, not the page's.
    document.addEventListener("click", (event) => {
      if (!swallow) return;
      swallow = false;
      event.stopPropagation();
      event.preventDefault();
    }, true);
    for (const type of ["pointerup", "pointercancel"]) document.addEventListener(type, () => { arm = null; }, true);
  })();
  // pull-grab:end

  //: The sweeps' hands on its mind (scratchpad/ui-sweeps: companionlife, wander, perchwords and the
  //: others that read it): its own names, keyed as named, on the object already shared, so the
  //: shared scope does not grow (test_global_scope_ratchet). Nothing in the app reads it.
  nmb.sweep = { NMB_EXPR_EVENTS, NMB_SLEEP_MS, nameMarkBuddyBand, nameMarkBuddyBeat, nameMarkBuddyBellErrand, nameMarkBuddyChatErrand, nameMarkBuddyCheck, nameMarkBuddyChoose, nameMarkBuddyCovers, nameMarkBuddyDrift, nameMarkBuddyEase, nameMarkBuddyEdges, nameMarkBuddyErrand, nameMarkBuddyHeadAt, nameMarkBuddyHits, nameMarkBuddyIndexReset, nameMarkBuddyKeepUp, nameMarkBuddyObstacles, nameMarkBuddyOrigin, nameMarkBuddyPerches, nameMarkBuddyPet, nameMarkBuddyRideBox, nameMarkBuddyScroller, nameMarkBuddySeen, nameMarkBuddyShape, nameMarkBuddyStillGood, nameMarkBuddySupported, nameMarkBuddyTick, nameMarkBuddyWander, nameMarkBuddyWordsUnder, nameMarkBuddyYoursObstacles };
  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  if (window.requestIdleCallback) requestIdleCallback(nameMarkWarmOwn, { timeout: 4000 });
  else setTimeout(nameMarkWarmOwn, 2000);
  Object.assign(K, { NMB_NUDGE, nameMarkBuddyNudge });
  Object.assign(window, { nameMarkBuddyHint, syncNameMarkBuddy });
})();
