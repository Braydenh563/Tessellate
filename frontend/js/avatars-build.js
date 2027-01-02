// avatars-build.js: shyness, going, and building the companion's element
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NMB_FEET, NMB_GRUMPY_MS, NMB_HEAD, NMB_NOTICE_MS, NMB_PET_MS, NMB_POUT_MS, NMB_RESTING_ACTS, NMB_SLEEP_MS, NMB_TOSS_SPEED, NMB_VISIT_SETTLE_MS, NMB_W, nameMarkBuddyAct, nameMarkBuddyActOff, nameMarkBuddyAfterWarm, nameMarkBuddyAim, nameMarkBuddyAloft, nameMarkBuddyClickReaction, nameMarkBuddyContext, nameMarkBuddyCoverCheck, nameMarkBuddyCoverWatch, nameMarkBuddyDrop, nameMarkBuddyEase, nameMarkBuddyExpress, nameMarkBuddyFeel, nameMarkBuddyFlip, nameMarkBuddyHalt, nameMarkBuddyHover, nameMarkBuddyIndexReset, nameMarkBuddyKeepSpots, nameMarkBuddyLandNear, nameMarkBuddyLedges, nameMarkBuddyLockSync, nameMarkBuddyMeasureOnce, nameMarkBuddyMoveTo, nameMarkBuddyNameProps, nameMarkBuddyOrigin, nameMarkBuddyPet, nameMarkBuddyPout, nameMarkBuddyPut, nameMarkBuddyRelease, nameMarkBuddyReleaseVelocity, nameMarkBuddyResetSize, nameMarkBuddyRide, nameMarkBuddyRubbed, nameMarkBuddyScaleSaved, nameMarkBuddySchedule, nameMarkBuddySeen, nameMarkBuddySetSize, nameMarkBuddySpotFor, nameMarkBuddySpots, nameMarkBuddyStill, nameMarkBuddyStrokes, nameMarkBuddySway, nameMarkBuddyTab, nameMarkBuddyToggles, nameMarkBuddyWake, nameMarkBuddyWatch, nameMarkBuddyWheel, nameMarkBuddyWorld, nameMarkLine, nameMarkReact, nameMarkSay, nmb, nmbTempo, placeNameMarkBuddy, queueNameMarkBuddyCheck } = K;
  //: **Shy, with hysteresis** (the owner: "the peeking companion flashes in
  //: and out?? and disappears when I try to move my mouse to it??"). While it
  //: peeks, a pointer that comes within 120px and keeps approaching for 300ms
  //: makes it sink to its eyes (never out of sight); it only comes back up
  //: once the pointer is past 200px for a second; it changes its mind at most
  //: once every three seconds. A pointer that arrives and stays is someone
  //: reaching for it: after a second and a half curiosity wins, and it comes
  //: out, looks at the pointer and can be picked up. One timer re-checks while
  //: the pointer is still.
  function nameMarkBuddyShy(now) {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || (nmb.act !== "peek" && nmb.legs !== "peek") || !nmb.pointer) return;
    const [px, py] = nmb.pointer;
    const dist = Math.hypot(px - (nmb.x + NMB_W / 2), py - (nmb.y + nmb.edgeLine - 16));
    const shy = buddy.classList.contains("nmb-duck");
    const settled = now - (nmb.shyChangedAt || 0) >= 3000;
    clearTimeout(nmb.shyTimer);
    nmb.shyTimer = 0;
    const again = (ms) => {
      nmb.shyTimer = setTimeout(() => {
        nmb.shyTimer = 0;
        nameMarkBuddyShy(Date.now());
      }, ms);
    };
    if (dist < 120) {
      nmb.farSince = 0;
      if (!nmb.nearSince) nmb.nearSince = now;
      const near = now - nmb.nearSince;
      if (near >= 1500 && nmb.act === "peek") {
        nmb.nearSince = 0;
        buddy.classList.remove("nmb-duck");
        nmb.shyChangedAt = now;
        nameMarkBuddyAct("emerge");
        nameMarkBuddyAim([px, py]);
        return;
      }
      if (!shy && near >= 300 && settled) {
        buddy.classList.add("nmb-duck");
        nmb.shyChangedAt = now;
      }
      again(near < 300 ? 300 - near : 1500 - near > 0 ? 1500 - near : 3000);
      return;
    }
    nmb.nearSince = 0;
    if (dist > 200 && shy) {
      if (!nmb.farSince) nmb.farSince = now;
      const far = now - nmb.farSince;
      const wait = Math.max(1000 - far, 3000 - (now - (nmb.shyChangedAt || 0)));
      if (wait <= 0) {
        buddy.classList.remove("nmb-duck");
        nmb.shyChangedAt = now;
        nmb.farSince = 0;
      } else {
        again(wait);
      }
    }
  }

  //: Typing near it: it watches the field, for as long as the typing goes on
  //: and a moment after. At most one measurement every 400ms.
  document.addEventListener("keydown", (event) => {
    const buddy = document.getElementById("nm-buddy");
    const field = event.target;
    if (!buddy || nameMarkBuddyStill() || !(field instanceof Element)) return;
    if (!field.matches("input, textarea, [contenteditable='true'], [contenteditable=''], .cm-content")) return;
    //: At rest it does not watch the typing: its look, nod and watch classes would each start a loop the sleeping pacer
    //: does not hold (B54: typing with it on was 3.4 times the layouts of typing with it off). A pointer move wakes it.
    if (globalThis.atlasTailCalm?.rest.on && event.key !== "Enter") return;
    const now = Date.now();
    if (now - nmb.watchAt > 400) {
      nmb.watchAt = now;
      //: The box is re-read after 2s or in another field, not per aim (INBOX 1726: a layout read in the key's first listener).
      if (nmb.watchField !== field || now - nmb.watchBoxAt > 2000) {
        nmb.watchField = field;
        nmb.watchBoxAt = now;
        nmb.watchBox = field.getBoundingClientRect();
      }
      const box = nmb.watchBox;
      const px = Math.min(Math.max(nmb.x + NMB_W / 2, box.left), box.right);
      const py = Math.min(Math.max(nmb.y + NMB_HEAD / 2, box.top), box.bottom);
      if (Math.hypot(px - (nmb.x + NMB_W / 2), py - (nmb.y + NMB_HEAD / 2)) > 420) return;
      nameMarkBuddyAim([px, py]);
    }
    //: Typing fast (keys under 180ms apart, five in a row), it nods along.
    nmb.keyRun = now - nmb.keyAt < 180 ? nmb.keyRun + 1 : 0;
    nmb.keyAt = now;
    //: Only on a change (audit 1102 DX1): `add` of a class already there still
    //: rewrites the attribute, which woke the rig's observer on every key.
    if (!buddy.classList.contains("nmb-watch")) buddy.classList.add("nmb-watch");
    const nod = nmb.keyRun >= 5;
    if (nod !== buddy.classList.contains("nmb-nod")) buddy.classList.toggle("nmb-nod", nod);
    clearTimeout(nmb.watchTimer);
    nmb.watchTimer = setTimeout(() => buddy.classList.remove("nmb-watch", "nmb-nod"), 1800);
  }, { passive: true, capture: true });

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      clearTimeout(nmb.timer);
      nmb.timer = 0;
    } else {
      //: Hiding cleared the timer that ends an act (`nmb.timer`), so an act
      //: caught by it would hold its pose until the next beat: it ends now.
      if (nmb.act && !NMB_RESTING_ACTS.has(nmb.act)) nameMarkBuddyAct("");
      //: Back after a long absence, it is found asleep, and the next input
      //: wakes it.
      if (Date.now() - nmb.lastInput > NMB_SLEEP_MS) document.getElementById("nm-buddy")?.classList.add("nmb-sleep");
      nameMarkBuddyContext();
      nameMarkBuddySchedule();
    }
  });

  // --- building it ----------------------------------------------------------------

  //: **A removed figure's Web Animations stop first** (audit 1101, idle restyles).
  //: An infinite animation on a node that has left the page does not end with
  //: it while anything still points at it (the pacer's list, a figure's loop
  //: array, a pending promise): it keeps ticking, and every tick schedules a
  //: style recalc on the document. Measured with the companion switched from
  //: Atlas to Off on the chat tab: 28 running animations on detached targets,
  //: 60 style recalcs a second for as long as the page stayed open; cancelled,
  //: 2. Read the list before the node goes (a detached node reports none).
  function dropAnimations(root) {
    if (!root || typeof root.getAnimations !== "function") return;
    for (const anim of root.getAnimations({ subtree: true })) anim.cancel();
  }

  //: Hidden from its menu: off in Appearance, gone from the page, and a toast
  //: that says where it comes back from.
  //: Off the page: every timer it had stops and nothing is followed.
  function nameMarkBuddyGone() {
    nmbTempo.anims = [];
    clearTimeout(nmb.timer);
    nmb.timer = 0;
    clearTimeout(nmb.placeTimer);
    clearTimeout(nmb.appearTimer);
    nmb.away = false;
    nmb.absent = false;
    nmb.afield = null;
    //: Hidden while it visits its large view: no visit to come home from.
    nmb.visit = null;
    nmb.ghost?.remove();
    nmb.ghost = null;
    nmb.timer = nmb.placeTimer = 0;
    nmb.glue = null;
    nmb.pinned = false;
    nmb.ride = null;
    nmb.aloft = "";
    nmb.ridden?.classList.remove("nmb-ridden");
    nmb.ridden = null;
    nmb.seenObserver?.disconnect();
    nmb.seenObserver = null;
    nmb.band?.remove();
    nmb.band = null;
    nameMarkBuddyWatch();
    nmb.x = nmb.y = NaN;
    //: What it was in the middle of goes with it: a companion shown again
    //: (or another one chosen) is not born mid-nap, mid-pout or mid-frame.
    //: With `nmb.act` left at "lie", the new one counted as asleep
    //: (`nameMarkBuddyAsleep`) and was carried in by the sleeping fade.
    for (const t of nmb.poseSteps || []) clearTimeout(t);
    nmb.poseSteps = [];
    for (const t of nmb.wakeSteps || []) clearTimeout(t);
    nmb.wakeSteps = [];
    clearTimeout(nmb.easeTimer);
    clearTimeout(nmb.poutTimer);
    clearTimeout(nmb.fitTimer);
    clearTimeout(nmb.cueTimer);
    nmb.act = "";
    nmb.wokeAt = 0;
    nmb.easeUntil = 0;
  }

  //: Whether it is out (chosen in Appearance, or still on the page): `nameMarkBuddyShowing`, lazy-entries.js.

  //: **Its little emotes** (the owner: "should there be more emotes like
  //: zzzz coming off it for sleeping"): a question mark, a sparkle, a sweat
  //: drop by its head, each played once by `nameMarkBuddyEmote`.
  function nameMarkBuddyEmoteBox() {
    const emote = document.createElement("span");
    emote.className = "nmb-emote";
    emote.setAttribute("aria-hidden", "true");
    return emote;
  }
  //: Each sign: its outline and its colour (a letter for the question). Drawn when it is played and gone after: seven
  //: hidden pictures on a still figure would be seven more things for every restyle to visit.
  const NMB_EMOTES = {
    q: "?",
    spark: ["M6 0 L7.3 4.7 L12 6 L7.3 7.3 L6 12 L4.7 7.3 L0 6 L4.7 4.7 Z", "#ffd84a"],
    sweat: ["M6 0 C8 4 10 6 10 8 A4 4 0 0 1 2 8 C2 6 4 4 6 0 Z", "#7cc4ff"],
    tear: ["M3.4 1 C5 4.2 6.4 5.8 6.4 7.6 A3 3 0 0 1 0.4 7.6 C0.4 5.8 1.8 4.2 3.4 1 Z M9 5 C10 7 11 8 11 9.2 A2 2 0 0 1 7 9.2 C7 8 8 7 9 5 Z", "#7cc4ff"],
    heart: ["M6 11 C2.4 8.4 0.4 6.4 0.4 3.9 A2.9 2.9 0 0 1 6 3 A2.9 2.9 0 0 1 11.6 3.9 C11.6 6.4 9.6 8.4 6 11 Z", "#ff5c8a"],
    tick: ["M1 6.4 L3 4.4 L5 6.6 L9.4 1.4 L11.4 3.2 L5.2 10.6 Z", "#3fbf7f"],
    bulb: ["M6 0.4 A3.9 3.9 0 0 1 8.2 7.5 V8.8 H3.8 V7.5 A3.9 3.9 0 0 1 6 0.4 Z M4.2 9.6 H7.8 V10.4 A1.8 1.4 0 0 1 4.2 10.4 Z", "#ffc93d"],
    bang: ["M4.6 0.4 H7.8 L7.2 7.4 H5.2 Z M6.2 8.6 A1.6 1.6 0 1 1 6.19 8.6 Z", "#ff8a3d"],
    puff: ["M2.6 9.6 A2.5 2.5 0 0 1 2.4 4.7 A3.3 3.3 0 0 1 8.4 3.8 A3 3 0 0 1 9.4 9.6 Z", "#b9c0d0"],
    swirl: ["M6 1 A5 5 0 1 1 1 6 H2.6 A3.4 3.4 0 1 0 6 2.6 Z M6 4 A2 2 0 1 1 4 6 H5.2 A0.8 0.8 0 1 0 6 5.2 Z", "#b08cff"],
  };
  function nameMarkBuddyEmoteDraw(kind) {
    const sign = NMB_EMOTES[kind];
    if (typeof sign === "string") {
      const letter = document.createElement("b");
      letter.className = `nmb-emote-${kind}`;
      letter.textContent = sign;
      return letter;
    }
    if (!sign) return null;
    const el = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    for (const [k, v] of Object.entries({ class: `nmb-emote-${kind}`, viewBox: "-1 -1 14 14", width: 14, height: 14 })) el.setAttribute(k, v);
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", sign[0]);
    path.setAttribute("fill", sign[1]);
    el.appendChild(path);
    return el;
  }
  //: A long press opens the menu under the finger, and the click that comes with the lift would land on its first row
  //: (run, then closed). That one click is swallowed, for a moment after the lift (`nameMarkBuddyBuild`).
  function nmbSwallowMenuClick(event) {
    if (nmb.menu?.contains(event.target)) {
      event.stopPropagation();
      event.preventDefault();
    }
  }

  //: What a move throws off (the poof's stars, puffs, rings) goes in a holder of its own, in the band before any of it is: put
  //: straight in the band, each took the figure's place as its last child, and that alone restyled its whole drawing,
  //: 931 parts each time one came or went (L-general-3601); in here, 7.
  function nameMarkBuddyFxHolder() {
    const fx = document.createElement("span");
    fx.className = "nmb-fx";
    fx.setAttribute("aria-hidden", "true");
    return fx;
  }

  function nameMarkBuddyBuild() {
    const buddy = document.createElement("div");
    buddy.id = "nm-buddy";
    buddy.addEventListener("wheel", nameMarkBuddyWheel, { passive: false });
    //: Hidden from its first style on (its size is measured below): a class added after faded it out from the window's corner.
    buddy.classList.add("nmb-away");
    const face = document.createElement("button");
    face.type = "button";
    face.className = "nm-buddy-face";
    face.setAttribute("aria-haspopup", "menu");
    const char = document.createElement("span");
    char.className = "nm-buddy-char";
    const think = document.createElement("span");
    think.className = "nm-buddy-think";
    think.setAttribute("aria-hidden", "true");
    for (let i = 0; i < 3; i += 1) think.appendChild(document.createElement("i"));
    const sleep = document.createElement("span");
    sleep.className = "nm-buddy-z";
    sleep.setAttribute("aria-hidden", "true");
    //: Three z's that drift up one after another (the CSS delays each).
    for (let i = 0; i < 3; i += 1) {
      const z = document.createElement("i");
      z.textContent = "z";
      sleep.appendChild(z);
    }
    //: The figure itself (`characterFor(seed).figure()`) goes in first, when `syncNameMarkBuddy` knows whose it is.
    char.append(think, sleep);
    face.appendChild(char);
    face.appendChild(nameMarkBuddyEmoteBox());
    //: No x on it (the owner: "the x button being on the companion the whole
    //: time is kinda annoying. keep it in the right click or hold popup
    //: menu"): Hide is in its menu, which the keyboard reaches too.
    //: The size handle: at its corner, shown on hover, dragged away from or
    //: towards the point it stands on to make it bigger or smaller. A mouse
    //: thing; the menu and Appearance size it from the keyboard or a touch.
    const grip = document.createElement("span");
    grip.className = "nmb-size-grip";
    grip.setAttribute("aria-hidden", "true");
    grip.title = "Drag to resize, double-click to reset";
    face.appendChild(grip);
    grip.addEventListener("click", (event) => event.stopPropagation());
    //: **A double-click or a double tap puts it back to its own size** (INBOX 601, the owner: "I want to be able to
    //: double tab the drag to resize circle on the companion to reset it to default size"): Medium, eased there
    //: (`nmb-fitting`). The second press is read here, not from `dblclick`: the press's `preventDefault` and pointer
    //: capture keep a touch's taps from making one, and a drag is not half of a double. Its own `dblclick` stops here.
    grip.addEventListener("dblclick", (event) => event.stopPropagation());
    let lastPress = null;
    grip.addEventListener("pointerdown", (event) => {
      if (event.button !== 0) return;
      event.stopPropagation();
      event.preventDefault();
      const at = performance.now();
      if (lastPress && at - lastPress.at < 400 && Math.hypot(event.clientX - lastPress.x, event.clientY - lastPress.y) < 12 && !lastPress.moved) {
        lastPress = null;
        nameMarkBuddyResetSize(buddy);
        return;
      }
      const press = { at, x: event.clientX, y: event.clientY, moved: false };
      lastPress = press;
      const [ox, oy] = nameMarkBuddyOrigin(nmb.x, nmb.y, nmb.pose);
      const from = Math.max(8, Math.hypot(event.clientX - ox, event.clientY - oy));
      const was = nmb.scale || 1;
      grip.setPointerCapture(event.pointerId);
      buddy.classList.add("nmb-sizing");
      const move = (e) => {
        if (!press.moved && Math.hypot(e.clientX - press.x, e.clientY - press.y) < 4) return;
        press.moved = true;
        //: A pull sizes at one rate in every pose (INBOX 1624): the hang point
        //: is 29px from the handle, so a plain ratio moved it 6 times faster.
        nameMarkBuddySetSize(was * (1 + (Math.hypot(e.clientX - ox, e.clientY - oy) - from) / Math.max(from, 100)), false);
      };
      const end = () => {
        grip.removeEventListener("pointermove", move);
        grip.removeEventListener("pointerup", end);
        grip.removeEventListener("pointercancel", end);
        buddy.classList.remove("nmb-sizing");
        //: A press that never pulled leaves the size as it was (it may be the first of a double).
        if (press.moved) nameMarkBuddySetSize(nmb.scale, true);
      };
      grip.addEventListener("pointermove", move);
      grip.addEventListener("pointerup", end);
      grip.addEventListener("pointercancel", end);
    });
    buddy.append(face);
    //: **A band** (INBOX 426 x, `nameMarkBuddyRide`): a point it is drawn
    //: from. Off a ride it sits under `<html>`, not in the body (INBOX 1726): a
    //: node added under `<body>` re-asks every `:has()` subject (124 to 213ms on
    //: the Library Images tab at 4x), under `<html>` it is 1 to 9ms; the text it
    //: took from body is restated in 05-sidebars-themes.css. Riding, it is in
    //: the area's own content (`nameMarkBuddyLodge`).
    const band = document.createElement("div");
    band.id = "nm-buddy-band";
    band.appendChild(buddy);
    band.appendChild(nameMarkBuddyFxHolder());
    document.documentElement.appendChild(band);
    nmb.band = band;
    nameMarkBuddyLockSync();
    nameMarkBuddySetSize(nameMarkBuddyScaleSaved(), false);
    nameMarkBuddyToggles(buddy);
    if (typeof MutationObserver === "function") {
      bodyNodesAdded.watch = bodyNodesAdded.watch.filter((f) => f !== nmb.coverWatch);
      //: The body's one watch (status-bar.js `bodyNodesAdded.watch`): the body's own class (the back-to-top button) asks for a
      //: perch check, and a dialog or overlay anywhere sets `data-cover`.
      nmb.coverWatch = (records) => {
        if (records.some((r) => r.type === "attributes" && r.target === document.body)) queueNameMarkBuddyCheck();
        nameMarkBuddyCoverWatch(K.nameMarkBuddyBodyRecords(records));
      };
      bodyNodesAdded.watch.push(nmb.coverWatch);
    }
    nameMarkBuddyCoverCheck();
    if (typeof IntersectionObserver === "function") {
      nmb.seenObserver?.disconnect();
      nmb.seenObserver = new IntersectionObserver((entries) => nameMarkBuddySeen(entries[entries.length - 1].isIntersecting), { threshold: 0 });
      nmb.seenObserver.observe(buddy);
    }

    //: **A smooth drag** (the owner: "dragging the corner companion is jerky and kinda like a grid snap"): a
    //: `translate` applied once a frame from the latest pointer, held by its hands with its legs kicking, and the place
    //: written back once, on release, where it lands.
    let drag = null;
    let dragFrame = 0;
    const follow = () => {
      dragFrame = 0;
      if (!drag?.moved) return;
      const dx = Math.min(Math.max(-drag.box.left, drag.x - drag.sx), innerWidth - drag.box.right);
      const dy = Math.min(Math.max(-drag.box.top, drag.y - drag.sy), innerHeight - drag.box.bottom);
      buddy.style.translate = `${dx}px ${dy}px`;
      drag.dx = dx;
      drag.dy = dy;
      //: Carried, it swings with the pull: its legs and body lean against
      //: the way it is moved, by how fast, and settle when the pull stops.
      const vx = drag.x - (drag.lastX ?? drag.x);
      drag.lastX = drag.x;
      const sway = Math.max(-28, Math.min(28, -vx * 1.4));
      nameMarkBuddySway(buddy, sway);
      //: Only on a change: a same-value attribute write still dirties its style.
      const turn = vx < 0 ? "l" : "r";
      if (Math.abs(vx) > 1 && buddy.dataset.turn !== turn) buddy.dataset.turn = turn;
      clearTimeout(drag.settle);
      drag.settle = setTimeout(() => nameMarkBuddySway(buddy, 0), 120);
    };
    face.addEventListener("pointerdown", (event) => {
      if (event.button !== 0 || nmb.visit) return;
      //: **Movable at all times** (the owner: "it needs to be movable at all
      //: times"): mid-walk, mid-hop, peeking, hanging or asleep, it is taken
      //: from where it is drawn and everything it was doing stops, once the
      //: press becomes a pull (below). A press that is a click stops nothing:
      //: halting on the press woke it before its click could see it asleep,
      //: so a sleeping companion answered a click as if awake, at once
      //: (companionfeel.js: "wave" 200ms after clicking it asleep).
      drag = { box: null, sx: event.clientX, sy: event.clientY, x: event.clientX, y: event.clientY, moved: false };
      //: A press that lands on a flight is a catch in the air: the next landing answers it (`caught`, I21).
      nmb.caughtMid = nmb.flight ? performance.now() : 0;
      nmb.grabbed = true;
      face.setPointerCapture(event.pointerId);
      //: The grabbing cursor of a press, from here and not from `:active` (characters-lazy.css): the browser's `:active` flip at a
      //: pointerup restyled the whole rig under the release's first read. It is cleared after the release's reads (`release`).
      face.style.cursor = "grabbing";
    });
    face.addEventListener("pointermove", (event) => {
      if (!drag) return;
      drag.x = event.clientX;
      drag.y = event.clientY;
      //: The pull's last moves, for the speed it is let go at. The input's own time, not when this ran: on a busy main
      //: thread the handler runs late, and a late stamp read the pull as having stopped (a throw let go at speed came
      //: down as a plain drop at 4x CPU).
      const t = event.timeStamp;
      (drag.samples ||= []).push([event.clientX, event.clientY, t]);
      while (drag.samples.length > 2 && t - drag.samples[0][2] > 160) drag.samples.shift();
      //: A click wobbles a pixel or two; only a real pull is a drag.
      if (!drag.moved && Math.hypot(drag.x - drag.sx, drag.y - drag.sy) < 4) return;
      if (!drag.moved) {
        drag.moved = true;
        drag.at = event.timeStamp;
        ensureModule("companionThrow");
        nmb.flight?.stop();
        const box = buddy.getBoundingClientRect();
        nmb.anim?.cancel();
        nmb.hopAnim?.cancel();
        nmb.glideAnim?.cancel();
        nameMarkBuddyHalt(buddy);
        buddy.style.translate = "";
        nameMarkBuddyPut(buddy, Math.round(box.left), Math.round(box.top));
        //: Its box is where it was read a moment ago (no second read after the writes above).
        drag.box = { left: box.left, top: box.top, right: box.left + box.width, bottom: box.top + box.height, width: box.width, height: box.height };
        drag.sx = drag.x;
        drag.sy = drag.y;
        //: Carried in the window, not in a scroll area: where it lands decides what it rides next.
        nameMarkBuddyRide(null);
        nameMarkBuddyAloft.rest(false);
        nameMarkBuddyAct("");
        buddy.classList.remove("nmb-sleep", "nmb-drowsy");
        nameMarkBuddyRelease();
        nmb.mood.energy = Math.min(1, nmb.mood.energy + 0.15);
        nmb.mood.sociability = Math.max(0, nmb.mood.sociability - 0.05);
        buddy.classList.add("nm-buddy-dragging");
        drag.pickedAt = performance.now();
        nmb.warmCovers();
      }
      //: Shaken up and down while carried, it turns over (`nameMarkBuddyFlip`).
      (drag.shake ||= []).push([event.clientX, event.clientY, t]);
      while (drag.shake.length > 2 && t - drag.shake[0][2] > 900) drag.shake.shift();
      if (!drag.flipped && nameMarkBuddyStrokes(drag.shake, 1, 14, 900) >= 3 && !nameMarkBuddyActOff("flip")) {
        drag.flipped = true;
        nameMarkBuddyFlip(buddy, true);
      }
      if (!dragFrame) dragFrame = requestAnimationFrame(follow);
    });
    const release = (event) => {
      nmb.grabbed = false;
      queueMicrotask(() => { face.style.cursor = ""; });
      const held = drag;
      nmb.place.free(true);
      if (drag?.moved && nameMarkBuddyAfterWarm(() => drag === held && release(event))) return;
      const flipped = drag?.flipped;
      if (drag?.moved) {
        cancelAnimationFrame(dragFrame);
        dragFrame = 0;
        //: The last pull, worked out but not drawn: the translate is cleared below anyway, and a write here
        //: made the world read under it a forced layout (the owner's log, 2026-11-05: release 62 ms, 51 of them layout).
        drag.dx = Math.min(Math.max(-drag.box.left, drag.x - drag.sx), innerWidth - drag.box.right);
        drag.dy = Math.min(Math.max(-drag.box.top, drag.y - drag.sy), innerHeight - drag.box.bottom);
        //: Where it is let go is where it was picked up plus the pull: no read of the page.
        const b = drag.box;
        const box = { left: b.left + (drag.dx || 0), top: b.top + (drag.dy || 0), right: b.right + (drag.dx || 0), bottom: b.bottom + (drag.dy || 0), width: b.width, height: b.height };
        //: Reads first, then writes: one restyle of the rig, not three (Atlas at 4x).
        const v = nameMarkBuddyReleaseVelocity(drag.samples || [], event?.timeStamp ?? performance.now());
        const thrown = !!v && Math.hypot(v[0], v[1]) > NMB_TOSS_SPEED && typeof nameMarkBuddyThrow === "function";
        //: The world read while it was carried, when nothing under it has changed: the release then reads nothing.
        let world = thrown && nmb.worldKept(nameMarkBuddyTab(), drag.pickedAt);
        if (thrown && !world) {
          //: The tab's control boxes read since the pick-up (`nmb.warmCovers`) are kept: the observers drop them on any change.
          const kept = nmb.covers?.at >= drag.pickedAt ? nmb.covers : null;
          nameMarkBuddyIndexReset();
          nmb.covers = kept;
          world = nameMarkBuddyWorld(nameMarkBuddyTab());
        }
        //: The whole flight and where it comes down, before any write (companion-throw.js).
        const plan = thrown && companionThrowPlan(Math.round(box.left), Math.round(box.top), v[0], v[1], world);
        //: Let go too slowly to fly, it comes down the same way: near, or straight down.
        const landed = !thrown && nameMarkBuddyMeasureOnce(() => nameMarkBuddyLandNear(box.left, box.top, nameMarkBuddyDrop(Math.round(box.left), Math.round(box.top))));
        //: The ledges and the perch's panel are read here, before the writes below (`nmb.place.read`).
        if (landed) nmb.place.read(landed);
        buddy.style.translate = "";
        if (flipped) nameMarkBuddyFlip(buddy, false);
        buddy.classList.remove("nm-buddy-dragging");
        clearTimeout(drag.settle);
        nameMarkBuddySway(buddy, 0);
        delete buddy.dataset.turn;
        nameMarkBuddyPut(buddy, Math.round(box.left), Math.round(box.top));
        //: **Thrown** (INBOX 882): let go while still moving fast, it flies
        //: (`nameMarkBuddyThrow`).
        if (thrown) {
          nameMarkBuddyThrow(buddy, v[0], v[1], world, plan);
          face.dataset.dragged = "1";
          drag = null;
          return;
        }
        //: **Settling** (the owner: "how it acts and settles down when I move
        //: it"): it drops onto the surface under gravity's curve, lands with
        //: a squash and a small overshoot, looks around once, and then stays:
        //: nothing re-perches it for thirty seconds unless a control comes up
        //: under it.
        if (landed.y >= nmb.y - 2) landed.falls = true;
        nmb.placedAt = Date.now();
        nmb.afterLand = true;
        nameMarkBuddyMoveTo(buddy, landed);
        if (!nmb.anim || nmb.anim.playState === "finished" || nmb.anim.playState === "idle") nameMarkBuddyAct("land");
        //: How long it was held: the landing's end reads it (`nameMarkBuddyAct`).
        nmb.carriedMs = (event?.timeStamp ?? performance.now()) - drag.at;
        const spots = nameMarkBuddySpots();
        delete spots["*"];
        spots[nameMarkBuddyTab()] = nameMarkBuddySpotFor(landed);
        nameMarkBuddyKeepSpots(spots);
        face.dataset.dragged = "1";
      } else if (flipped) nameMarkBuddyFlip(buddy, false);
      drag = null;
    };
    face.addEventListener("pointerup", release);
    face.addEventListener("pointercancel", release);
    //: A press that loses its capture another way never pins the board still.
    face.addEventListener("lostpointercapture", release);
    //: **A double-click is not two pokes** (INBOX 443 c, the owner: a
    //: double-click to enlarge it should find it "still doing that action").
    //: Its first click used to poke it there and then, and the poke ended
    //: whatever it was doing before the large view opened. So a click on the
    //: page waits 280ms for a second one: a second one cancels it, and the
    //: double-click opens the large view with nothing interrupted. In the
    //: large view a click is a poke at once.
    let pokeTimer = 0;
    face.addEventListener("click", (event) => {
      if (face.dataset.dragged) {
        delete face.dataset.dragged;
        return;
      }
      //: Tucked behind the bar (the menu's "Tuck behind the bar"): a click
      //: stands it up where it is, on the bar's top edge, by a small step
      //: rather than a trip elsewhere (the owner: "it shouldn't instantly
      //: appear somewhere else when untucked manually"). If it then covers a
      //: control, the usual check steps it aside; otherwise it stays, settled
      //: as after a drop. A drag also untucks (`nameMarkBuddyMoveTo` clears the pin).
      if (nmb.tucked) {
        const { bottom } = nameMarkBuddyLedges();
        nmb.tucked = false;
        nmb.pinned = false;
        nmb.placedAt = Date.now();
        if (bottom) {
          nameMarkBuddyMoveTo(buddy, { kind: "bar", pose: "stand", legs: "", x: nmb.x, y: bottom.top - NMB_FEET, edge: { el: document.getElementById("status-bar"), type: "top", kind: "bar", y: bottom.top } });
          setTimeout(queueNameMarkBuddyCheck, 1200);
        } else {
          placeNameMarkBuddy(buddy, false, [nmb.x, nmb.y]);
        }
        return;
      }
      clearTimeout(pokeTimer);
      pokeTimer = 0;
      if (!nmb.visit && event.detail >= 2) return;
      //: A real pointer's click, where it landed (a keyboard's has no place): on the nose it is a boop.
      const nose = event.detail >= 1 && nmb.touch.onNose(face.getBoundingClientRect(), event.clientX, event.clientY);
      const poke = () => {
        pokeTimer = 0;
        const now = Date.now();
        const wasAsleep = buddy.classList.contains("nmb-sleep") || nmb.act === "nap" || nmb.act === "lie";
        const sinceLast = now - (nmb.lastPoke || 0);
        nmb.lastPoke = now;
        nmb.pokes = [...nmb.pokes.filter((at) => now - at < 20000), now];
        //: A boop adds to the click, never replaces it (review 1108): the reaction below plays whole (a wake,
        //: a pout, a spin) and the boop's face and sneeze go on top, still once per `BOOP.coolMs`.
        const react = () => {
          const groggy = now - (nmb.wokeAt || 0) < 10000;
          //: What it did last counts only inside the same run of taps.
          const lastHow = sinceLast < 20000 ? nmb.lastHow || "" : "";
          const how = nameMarkBuddyClickReaction(wasAsleep, wasAsleep ? 1 : nmb.pokes.length, sinceLast, groggy, lastHow);
          nmb.lastHow = how;
          const mark = face.querySelector(".name-mark");
          //: A spin is Atlas's own turn (atlas.js); another face's react is
          //: already a hop and a spin.
          if (how === "spin" && mark?.classList.contains("nm-atlas")) atlasPlay("spin", 900);
          else nameMarkReact(mark);
          if (how === "wake") {
            //: The poke that woke it starts the count of pokes that annoy it.
            nmb.pokes = [now];
            if (nmb.act === "lie") nameMarkBuddyAct("");
            nameMarkBuddyWake(true);
            return;
          }
          if (how === "pout") {
            nameMarkBuddyFeel(-0.15);
            nmb.groggyUntil = Math.max(nmb.groggyUntil || 0, now + 4000);
            nameMarkBuddyPout(buddy, NMB_POUT_MS);
            return;
          }
          //: **Poked too often** (four times in twenty seconds): grumpy, briefly.
          //: It turns away, says so, and will not look at you. It was half a
          //: minute and a pout after it, 35s of a scowl (INBOX 1402, the owner:
          //: "a bored or grumpy gangster ... half the time"): now `NMB_GRUMPY_MS`
          //: and a short pout on the way back.
          if (how === "grumpy") {
            nameMarkBuddyFeel(-0.4);
            nmb.grumpyUntil = now + NMB_GRUMPY_MS;
            nmb.mood.sociability = Math.max(0, nmb.mood.sociability - 0.25);
            nameMarkBuddyRelease();
            buddy.classList.remove("nmb-pout");
            nameMarkBuddyEase(buddy, 2400);
            buddy.classList.add("nmb-grumpy");
            nameMarkBuddyExpress("unimpressed", NMB_GRUMPY_MS);
            buddy.dataset.turn = nmb.pointer && nmb.pointer[0] > nmb.x + NMB_W / 2 ? "l" : "r";
            setTimeout(() => {
              //: And it comes down through a pout, not straight back (unless it
              //: has gone meanwhile: the pout would land on its successor, or a
              //: rub has made up already).
              if (!buddy.isConnected || (nmb.rubbedAt || 0) > now) return;
              buddy.classList.remove("nmb-grumpy");
              nameMarkBuddyPout(buddy, 2000);
              if (buddy.dataset.turn && !buddy.classList.contains("nmb-walking")) delete buddy.dataset.turn;
            }, NMB_GRUMPY_MS);
            nameMarkSay(buddy, ["Hmph.", "Okay, that's enough.", "I'm not talking to you."][Math.floor(Math.random() * 3)]);
            return;
          }
          nmb.mood.sociability = Math.min(1, nmb.mood.sociability + 0.05);
          nmb.mood.curiosity = Math.min(1, nmb.mood.curiosity + 0.05);
          nameMarkBuddyFeel(how === "playful" || how === "laugh" ? 0.08 : 0.12);
          //: The face holds a few seconds and comes down through a smaller one
          //: (`NMB_EXPR_SOFTEN`), never straight back. Each answer has its own:
          //: curious looks round with wide eyes, a spin is bright, a laugh holds
          //: longest.
          const answerFace = { playful: "laughing", laugh: "laughing", curious: "surprised", spin: "excited" };
          nameMarkBuddyExpress(answerFace[how] || "happy", how === "laugh" ? 3800 : how === "curious" ? 2600 : 3200);
          //: The acts are the gentle ones (a look, a wave, a wiggle): none is a
          //: whole-body hop, so the large view keeps INBOX 669's limits.
          const move = { pleased: "wave", wave: "wave", playful: "wiggle", laugh: "wiggle", curious: "look", spin: "" }[how];
          if (!nameMarkBuddyStill() && move !== "") nameMarkBuddyAct(nmb.pose === "hang" ? "swing" : move);
          nameMarkBuddyRemark(buddy);
        };
        react();
        if (nose && !wasAsleep) nmb.touch.boop(buddy);
      };
      if (nmb.visit) poke();
      else pokeTimer = setTimeout(poke, 280);
    });
    //: Enlarged, it is itself, still doing what it was doing (INBOX 443 c).
    face.addEventListener("dblclick", () => {
      clearTimeout(pokeTimer);
      pokeTimer = 0;
      openNameMarkViewer(buddy.dataset.seed || "", { visit: true });
    });
    //: **Petted** (round 5): the pointer resting on it for a second, not
    //: pressing, gets a happy wiggle; not more than once in fifteen seconds.
    let pet = 0;
    let notice = 0, noticed = null; // the brighten's wait (`NMB_NOTICE_MS`), and the brighten it holds
    const unpet = () => [pet, notice].forEach(clearTimeout) || (pet = notice = 0);
    face.addEventListener("pointerenter", (event) => {
      nameMarkBuddyNameProps(buddy, face);
      if (event.pointerType !== "mouse" || drag) return;
      //: Carried into its large view under a pointer that has not moved: the
      //: figure arrived, the pointer did not come to it, so it is not a pet
      //: and does not wake it (viewersleep.js: asleep, it yawned awake 1.8s
      //: after the view opened and its Zs went with it).
      if (nmb.visit && Date.now() - nmb.visit.at < NMB_VISIT_SETTLE_MS) return;
      unpet();
      const brighten = () => nmb.afterClean(() => { if (face.matches(":hover")) nameMarkBuddyHover(0); });
      notice = setTimeout(brighten, NMB_NOTICE_MS); noticed = brighten;
      pet = setTimeout(() => {
        pet = 0;
        if (!face.matches(":hover")) return;
        nameMarkBuddyPet();
        //: Still there: a dozing companion wakes for you.
        pet = setTimeout(() => {
          pet = 0;
          if (face.matches(":hover")) nameMarkBuddyHover(1800);
        }, 1800 - NMB_PET_MS);
      }, NMB_PET_MS);
    });
    face.addEventListener("pointerleave", unpet);
    //: A press is no pass: hello now (companionlife, #222). Read the wait before `unpet` clears it; with no
    //: wait it is 0, and `0?.()` throws (the owner's log, 2026-12-07: "[(notice && noticed),unpet(...)][0] is not a function").
    face.addEventListener("pointerdown", () => {
      const hello = notice ? noticed : null;
      unpet();
      hello?.();
    });
    //: **Rubbed**: the pointer back and forth over it, not pressing
    //: (`nameMarkBuddyRubbed`); in the large view too.
    //: The strokes are judged once a frame, not on every move (INBOX 1698-lag, the owner's log: a
    //: `getBoundingClientRect` of the figure at each hover move, 63 to 283ms at 4x on the first after a
    //: landing, the page's layout paid inside an input event; lagrel probe). After the layout: `nmb.afterLayout`, L-ui-modernisation-367.
    let rub = [];
    let rubJudge = 0;
    const judgeRub = () => {
      rubJudge = 0;
      if (!rub.length || drag) return;
      const box = face.getBoundingClientRect();
      if (nmb.touch.swiped(rub, box)) {
        rub = [];
        nmb.touch.twirl(buddy);
      } else if (nmb.touch.patted(rub, box)) {
        rub = [];
        nmb.touch.pat(buddy);
      } else if (nmb.touch.tickled(rub, box)) {
        rub = [];
        nmb.touch.tickle(buddy);
      } else if (rub.length >= 6 && nameMarkBuddyStrokes(rub, 0, 5, 1600) >= 4) {
        rub = [];
        nameMarkBuddyRubbed(buddy);
      }
    };
    face.addEventListener("pointermove", (event) => {
      if (drag || event.buttons || event.pointerType === "touch") return;
      const t = performance.now();
      rub.push([event.clientX, event.clientY, t]);
      while (rub.length > 2 && t - rub[0][2] > 1600) rub.shift();
      if (!rubJudge) rubJudge = nmb.afterLayout(judgeRub) || 1;
    });
    face.addEventListener("pointerleave", () => {
      rub = [];
    });
    //: **Its own menu**, on right-click, a long press, or from the keyboard
    //: (the Menu key or Shift+F10 while it has focus).
    //: Wherever it is opened from, it opens at the companion
    //: (`nameMarkBuddyMenu`).
    //: A right-click opens it at the pointer: only when a real pointer
    //: pressed the second button just now (a keyboard's context-menu event
    //: carries a made-up point), and then from that press's own place.
    let rightDown = null;
    face.addEventListener("pointerdown", (event) => {
      if (event.button === 2) rightDown = { x: event.clientX, y: event.clientY, at: performance.now() };
    });
    face.addEventListener("contextmenu", (event) => {
      event.preventDefault();
      //: In the enlarged view too (the owner, 2026-10-10: "I cant right click
      //: to view the menu to change the companion in the expanded popup
      //: view"); there the menu keeps only who it is (`nameMarkBuddyMenu`).
      const fresh = rightDown && performance.now() - rightDown.at < 1500;
      nameMarkBuddyMenu(buddy, fresh ? [event.clientX || rightDown.x, event.clientY || rightDown.y] : null);
      rightDown = null;
    });
    face.addEventListener("keydown", (event) => {
      if (event.key === "ContextMenu" || (event.key === "F10" && event.shiftKey)) {
        event.preventDefault();
        nameMarkBuddyMenu(buddy);
      }
      //: The drag has a keyboard twin (WCAG 2.5.7): an arrow moves it 16px,
      //: with Shift 64, and the place is kept like a drop's (AI17).
      const step = K.NMB_NUDGE[event.key];
      //: The keys that scroll the page never do from the figure (INBOX 1634), a visit included.
      if (!step && /^(Page(Up|Down)|Home|End)$/.test(event.key)) event.preventDefault();
      const plain = !event.altKey && !event.ctrlKey && !event.metaKey;
      if (step && plain) event.preventDefault();
      if (step && plain && !nmb.visit) {
        const far = event.shiftKey ? 64 : 16;
        K.nameMarkBuddyNudge(buddy, step[0] * far, step[1] * far);
      }
    });
    let hold = 0;
    face.addEventListener("pointerdown", (event) => {
      if (event.pointerType === "mouse" || nmb.visit) return;
      clearTimeout(hold);
      const at = [event.clientX, event.clientY];
      hold = setTimeout(() => {
        drag = null;
        face.dataset.dragged = "1";
        nameMarkBuddyMenu(buddy, at);
        held = true;
      }, 550);
    });
    let held = false;
    for (const type of ["pointerup", "pointercancel", "pointermove"]) {
      face.addEventListener(type, () => {
        if (type !== "pointermove" || (drag && drag.moved)) clearTimeout(hold);
        if (type === "pointerup" && held) {
          held = false;
          document.addEventListener("click", nmbSwallowMenuClick, { capture: true, once: true });
          setTimeout(() => document.removeEventListener("click", nmbSwallowMenuClick, true), 600);
        }
      });
    }
    //: The one-place and four-corner choices this replaces: a place kept for
    //: every page is the annoyance the perches exist to end.
    try {
      prefs.remove("nm-buddy-pos");
      prefs.remove("nm-buddy-corner");
    } catch (e) {
      // Nothing to tidy.
    }
    return buddy;
  }
  Object.assign(K, { dropAnimations, nameMarkBuddyBuild, nameMarkBuddyEmoteDraw, nameMarkBuddyGone, nameMarkBuddyShy });
  Object.assign(window, { dropAnimations, nameMarkBuddyGone });
})();
