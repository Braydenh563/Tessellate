// avatars-act.js: quiet entrances, acts, scenes, poses and the schedule
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NAME_MARK_BUDDY_ACTS, NMB_CURVE, NMB_FACELESS_ACTS, NMB_FEET, NMB_GLIDE_PX, NMB_GRIP, NMB_H, NMB_LOUD_ACTS, NMB_RESTING_ACTS, NMB_SEAT, NMB_SPELLS, NMB_TIP_ACTS, NMB_W, isAtlasSeed, nameMarkBuddyActOff, nameMarkBuddyAloft, nameMarkBuddyFollow, nameMarkBuddyGo, nameMarkBuddyHits, nameMarkBuddyIndexReset, nameMarkBuddyLedges, nameMarkBuddyLimbs, nameMarkBuddyMenuOpen, nameMarkBuddyNear, nameMarkBuddyNoTravel, nameMarkBuddyObstacles, nameMarkBuddyPut, nameMarkBuddyQueuePlace, nameMarkBuddySpellMs, nameMarkBuddyStill, nameMarkBuddyTab, nameMarkBuddyWay, nameMarkIdleQuiet, nmb, placeNameMarkBuddy } = K;
  //: **In quietly** (INBOX 1463, the owner: "when atlas or the companion
  //: comes tumbling from side screen across the screen or falls from the
  //: ceiling across my screen when I am on a new page it is really
  //: distracting ... a non intrusive companion"). The way in on a new page,
  //: unless Settings > Companion > Showy entrances is on: a fade under 200ms
  //: where it rests, or, standing within a short reach of the side of the
  //: window, a few steps in from that side, inside its own corner, faded up
  //: over the first 180ms. Never twice a walk running.
  const NMB_QUIET_FADE_MS = 180;
  const NMB_QUIET_STEP_PX = 28;
  function nameMarkBuddyShowy() {
    try {
      return prefs.get("avatar-buddy-entrances", null) === "showy";
    } catch (e) {
      return false;
    }
  }
  function nameMarkBuddyQuietWay(pose, reach, last, roll) {
    if (pose !== "stand" || reach > 220 || last === "step") return "fade";
    return roll < 0.5 ? "step" : "fade";
  }
  function nameMarkBuddyQuietEnter(buddy, pose, fromLeft, reach) {
    const how = nameMarkBuddyQuietWay(pose, reach, nmb.lastEnter, Math.random());
    nmb.lastEnter = how;
    buddy.dataset.route = `enter-${how}`;
    nmb.hopAnim = null;
    setTimeout(nameMarkBuddyGlanceAtPage, NMB_QUIET_FADE_MS + 120);
    if (how === "fade") {
      nmb.anim = buddy.animate([{ opacity: 0 }, { opacity: 1 }], { duration: NMB_QUIET_FADE_MS, easing: NMB_CURVE.out });
      return how;
    }
    //: Faded up within the same 180ms as the fade, over 600ms of steps.
    nameMarkBuddyWalkIn(buddy, fromLeft ? -NMB_QUIET_STEP_PX : NMB_QUIET_STEP_PX, NMB_QUIET_FADE_MS / 0.3, 0.3);
    return how;
  }

  //: A walk in from `dx` to where it stands, faded up by `shown` of the way,
  //: its stride's tempo started now and its legs at rest when it arrives.
  function nameMarkBuddyWalkIn(buddy, dx, duration, shown) {
    nameMarkBuddyWay(buddy, dx > 0 ? "-1" : "1");
    buddy.dataset.turn = dx > 0 ? "l" : "r";
    nameMarkBuddyBlend(buddy, () => buddy.classList.add("nmb-walking"), NMB_CURVE.blend);
    nmb.tempoNow();
    const walk = buddy.animate([{ translate: `${dx}px 0px`, opacity: 0 }, { opacity: 1, offset: shown }, { translate: "0px 0px", opacity: 1 }], { duration, easing: NMB_CURVE.arrive });
    nmb.anim = walk;
    const done = () => {
      if (nmb.anim !== walk) return;
      nameMarkBuddyBlend(buddy, () => buddy.classList.remove("nmb-walking"));
      delete buddy.dataset.turn;
    };
    walk.onfinish = done;
    walk.oncancel = done;
  }

  //: The window changed size: held panels are followed at once, a pinned
  //: place is worked out again for the new size, a place on a bar keeps to
  //: the bar, and anything left off screen is brought back inside at once.
  //: Whether a better perch exists waits for its own beat.
  function nameMarkBuddyRefit() {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || !Number.isFinite(nmb.x) || nmb.visit || buddy.classList.contains("nm-buddy-dragging")) return;
    nameMarkBuddyIndexReset();
    if (nmb.glue) {
      if (!nmb.glue.held) nmb.glue.band = null;
      nameMarkBuddyFollow();
      nameMarkBuddyRefitClear(buddy);
      return;
    }
    if (nmb.pinned) {
      placeNameMarkBuddy(buddy, true);
      return;
    }
    let y = nmb.y;
    const { top, bottom } = nameMarkBuddyLedges();
    if (nmb.perch === "bar" && bottom) y = bottom.top - (nmb.pose === "sit" ? NMB_SEAT : NMB_FEET - 1);
    if (nmb.perch === "hang" && top) y = top.bottom - NMB_GRIP;
    const x = Math.round(Math.min(Math.max(0, nmb.x), innerWidth - NMB_W));
    y = Math.round(Math.min(Math.max(0, y), innerHeight - NMB_H));
    //: **Whether its new place is over a control is read before it moves** (L-general-439): the move's classes
    //: (`nameMarkBuddyGo`) restyle the figure's 950 elements, and the controls read after them paid for that,
    //: 59 to 94ms forced at 4x on a resized Dashboard.
    const over = nameMarkBuddyRefitClear(null, [x, y]);
    //: **Over a control, it is placed before it is put** (L-general-544: the clamp's write came first, and the placement's own
    //: reads of the controls (`nameMarkBuddyObstacles`) laid that write out inside the observer's callback: 275ms of forced
    //: style over eight resizes at 4x). The placement chooses where it goes from the clamped spot, as it did, and the clamp is
    //: written only if that left it outside the window.
    if (over) {
      placeNameMarkBuddy(buddy, false, [x, y]);
      const px = Math.round(Math.min(Math.max(0, nmb.x), innerWidth - NMB_W));
      const py = Math.round(Math.min(Math.max(0, nmb.y), innerHeight - NMB_H));
      if (px !== nmb.x || py !== nmb.y) nameMarkBuddyPut(buddy, px, py);
      return;
    }
    if (x !== nmb.x || y !== nmb.y) {
      const dx = nmb.x - x;
      const dy = nmb.y - y;
      nameMarkBuddyPut(buddy, x, y);
      //: Kept to its bar or inside the window by the way it moves, not moved
      //: under itself (unless far: a poof, as anywhere).
      if (Math.hypot(dx, dy) > NMB_GLIDE_PX && typeof buddy.animate === "function" && !(nmb.anim && nmb.anim.playState === "running")) nameMarkBuddyGo(buddy, dx, dy, nmb.spot || {}, false);
    }
    nameMarkBuddyQueuePlace();
  }

  //: **Reflowed over a control, it moves now** (INBOX 521, perchall.js: the
  //: window made narrower, the Library's dock reflowed and it sat on over New
  //: document for 1.5s, until its beat). A resize is not a reason to choose
  //: again; a control under it is, and nothing along the same edge was free.
  //: With no `buddy` it only asks, at `[x, y]`.
  function nameMarkBuddyRefitClear(buddy, [x, y] = [nmb.x, nmb.y]) {
    if (nmb.perch === "yours" || (nmb.glue && (nmb.glue.held || nmb.glue.lost)) || nameMarkBuddyMenuOpen()) return false;
    if (!nameMarkBuddyHits(x, y, nmb.pose, nameMarkBuddyNear(x, y, nmb.pose, nmb.legs), nmb.legs)) return false;
    if (buddy) placeNameMarkBuddy(buddy, false, [nmb.x, nmb.y]);
    return true;
  }

  // --- its behaviours -----------------------------------------------------------

  //: Leaving a peek asks for the act that undoes it (peek down to peek back, a peek out to emerge) unless
  //: another act was asked or the companion is held still; the caller keeps what this returns.
  function nameMarkBuddyPeekExit(was, act, from, back) {
    if (from.includes(was) && act !== back && !nameMarkBuddyStill()) return act || back;
    return act;
  }
  const NMB_RECENT_ACTS = 5;
  //: **Never the same twice running** (the owner: "also state variations,
  //: not the exact same animation or mood animation each time"). An act
  //: with variants plays one it did not play last time (`data-variant`, the
  //: CSS's), and every act's own animations run a little faster or slower
  //: this time (`nameMarkBuddyVary`, below). Returns the variant as a string, "" for none.
  function nameMarkBuddyNextVariant(act) {
    const variants = NMB_VARIANTS[act] || 0;
    let variant = "";
    if (variants) {
      const v = nameMarkBuddyPickVariant(variants, nmb.variant?.[act] ?? -1);
      nmb.variant = { ...(nmb.variant || {}), [act]: v };
      variant = String(v);
    }
    return variant;
  }
  //: The small show that goes with an act, or follows one that ended quietly (`ended`, null when it was cut short): a generated one's own trick when asked, and
  //: now and then after a cheer, pleased with itself.
  function nameMarkBuddyFlourish(buddy, act, ended) {
    if (act === "trick" || (ended === "cheer" && Math.random() < 0.4)) nmb.micro?.trick(buddy);
    //: A startle ends in a breath let out 1 to 3 s later (INBOX 1719 b; the desktop's `EXHALE_AFTER`).
    if (ended === "startle") setTimeout(() => window.atlasMicroDo?.exhale?.(buddy.querySelector(".atl-figure-box")), 1000 + Math.random() * 2000);
  }
  //: Which way a turn or a glance goes: a glance to the pointer's side, a turn to either.
  function nameMarkBuddyTurnSide(buddy, act) {
    const lx = act === "glance" && nmb.pointer ? nmb.pointer[0] - K.nameMarkBuddyHeadAt()[0] : Math.random() - 0.5;
    buddy.dataset.turn = lx < 0 ? "l" : "r";
  }
  function nameMarkBuddyAct(act, ms) {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy) return;
    const was = nmb.act;
    //: **Back the way it came** (the owner, 2026-09-27: emotes and acts on
    //: a click "must ease back to the prior state, never cut back after a
    //: few seconds"): an act that put a face on (a cheer's grin, a yawn, a
    //: startle, a lie-down's closed eyes) lets it go over 1.8s
    //: (`nmb-easing`), not in the frame its class comes off. The small ones
    //: (a blink, a look) have no face of their own.
    //: **Written inside the hand-over, not before it** (the ease below and `data-variant` further on): the
    //: hand-over's first read settles whatever is dirty, so a class or an attribute written ahead of it
    //: made a restyle of its own before the change's (a wave's `data-variant` 11ms, the ease class 19ms at 4x
    //: CPU on Documents with 30k nodes), and the change's restyle covers the same elements again. Written in
    //: `leave` and `into` they settle once, after the parts have been read where they are.
    const easeOut = !!was && was !== act && !NMB_FACELESS_ACTS.includes(was);
    //: `nmb-arms` marks an act that moves the arms (any but the faceless ones),
    //: so the mood's chin hand gives way to it (INBOX 1589: it was a cheer's
    //: third arm). Kept while another such act's class is on, whichever of the
    //: two blends lands first.
    //: **One hand-over for the leave and the enter** (INBOX 1634): two blends were two reads
    //: of every part before and one after each (6 layouts for a wave to a hop at 4x); the leave
    //: now waits and is written inside the enter's change. The same act twice, and a land
    //: after a throw (no enter blend), keep their own.
    const leave = () => {
      if (easeOut) K.nameMarkBuddyEase(buddy, 1800);
      //: The slow way out, on in the same style pass as the act's class goes: a pass later the parts had already set off
      //: on their resting spring (13% of the way in the first frame), and a running transition keeps its timing. The
      //: unwind out of a scene act lasts 1.3s (inlined to keep the shared scope at its cap, 1587).
      if (nameMarkBuddyHasProps(was)) {
        buddy.classList.add("nmb-unwind");
        clearTimeout(nmb.unwindTimer);
        nmb.unwindTimer = setTimeout(() => buddy.classList.remove("nmb-unwind"), 1300);
      }
      buddy.classList.remove(`nmb-act-${was}`);
      if (![...buddy.classList].some((c) => c.startsWith("nmb-act-") && !NMB_FACELESS_ACTS.includes(c.slice(8)))) buddy.classList.remove("nmb-arms");
    };
    //: Known before the hand-over is planned: the leave and the peek back are one change, not two (below).
    act = nameMarkBuddyPeekExit(was, act, ["peekdown"], "peekback");
    let joined = !!was && !!act && act !== was;
    //: **A blink, a glance or a turn is not handed over** (L-ui-modernisation-62, buddylag.js: the act hand-over after
    //: a tab switch forced 24 to 46ms at 4x with Atlas on). Their classes move only the lids (a plain `scale: 0`, or
    //: the lids' own `scaleY` loop) and `data-turn` is written outside the hand-over, so between them and rest it
    //: eased nothing in every run (a per-act probe: 0 eases) and read every part twice, 10 to 370ms at 4x on Atlas.
    const lidsOnly = [was, act].every((a) => !a || ["blink", "glance", "turn"].includes(a));
    if (was && !joined) {
      if (lidsOnly) leave();
      else nameMarkBuddyBlend(buddy, leave);
    }
    if (was === "lie" && act !== "lie" && !buddy.classList.contains("nmb-sleep")) nameMarkBuddyGetUp(buddy);
    if (act !== "emerge") buddy.classList.remove("nmb-duck");
    if (was === "turn" || was === "glance") delete buddy.dataset.turn;
    nmb.act = "";
    clearTimeout(nmb.timer);
    clearTimeout(nmb.shyTimer);
    nmb.timer = 0;
    //: Out from behind the panel before anything else.
    act = nameMarkBuddyPeekExit(was, act, ["peek", "peekside"], "emerge");
    //: Her stars are her left arm's own (INBOX 1576, 1589): a wave or a cheer
    //: casts them as it ends, and an act that takes the arms stops a cast.
    const quiet = !act || NMB_FACELESS_ACTS.includes(act);
    nameMarkBuddyFlourish(buddy, act, quiet ? was : null);
    if (quiet && (was === "wave" || was === "cheer")) window.atlasMicroCast?.();
    else if (!quiet) window.atlasMicroCast?.stop();
    if (!act) {
      nameMarkBuddySchedule();
      return;
    }
    //: **Asleep, lying down if there is room** (the owner: "when it sleeps
    //: can it lay down??"): a nap on a flat place wide enough to lie on is a
    //: lie-down (`lie`, with its pillow and its slow way down and up);
    //: anywhere else it dozes where it is.
    //: A lie-down asked for where there is no room for one is a doze.
    const lieSide = act === "lie" || (act === "nap" && !nameMarkBuddyActOff("lie")) ? nameMarkBuddyLieRoom() : "";
    if (act === "nap" || act === "lie") act = lieSide ? "lie" : "nap";
    const spec = NAME_MARK_BUDDY_ACTS[act];
    if (!ms && NMB_SPELLS[act]) ms = nameMarkBuddySpellMs(act);
    if (act === "glance") nameMarkBuddyAim(nmb.pointer);
    if (act === "look" || act === "nap") nameMarkBuddyRelease();
    if (act === "turn" || act === "glance") nameMarkBuddyTurnSide(buddy, act);
    //: A class removed and added in one frame does not restart its animation,
    //: so the same act twice in a row (a second cheer) forces one style pass;
    //: any other act does not, since each style pass here is measurable.
    if (act === was) {
      if (joined) nameMarkBuddyBlend(buddy, leave);
      joined = false;
      void buddy.offsetWidth;
    }
    nameMarkBuddyProps(buddy, act);
    if (act === "lie") nameMarkBuddyLieDown(buddy, lieSide);
    const variant = nameMarkBuddyNextVariant(act);
    if (act === "tilt") nameMarkBuddyTilt(Math.random() < 0.5 ? -0.7 : 0.7, (ms || spec.ms) - 400);
    //: **Into an act eased** (INBOX 619): parts mid-swing are handed over from
    //: where they were. Down from a throw nothing swings (its loops restart
    //: with the flight's end), so the land skips the 8 to 40ms read.
    const into = () => {
      if (variant) buddy.dataset.variant = variant;
      else delete buddy.dataset.variant;
      buddy.classList.add(`nmb-act-${act}`, ...(NMB_FACELESS_ACTS.includes(act) ? [] : ["nmb-arms"]));
    };
    if (act === "land" && nmb.afterLand) {
      if (joined) nameMarkBuddyBlend(buddy, leave);
      into();
    } else {
      const change = joined ? () => (leave(), into()) : into;
      //: **Peek down into peek back is one keyframe run** (L-world-class-1039): peekback's first frame is peekdown's last (translate 14px,
      //: rotate 180deg), and the hand-over ease between them turned it 180 to 0 over the pull up, then snapped back (33 px a frame at the edge).
      if (lidsOnly || (was === "peekdown" && act === "peekback")) change();
      else nameMarkBuddyBlend(buddy, change, NMB_CURVE.blend);
    }
    //: A new act starts with its arms (INBOX 469): a small lift and back.
    if (act !== was && !NMB_FACELESS_ACTS.includes(act) && !NMB_RESTING_ACTS.has(act) && !nameMarkBuddyStill()) nameMarkBuddyLimbs(buddy, "cue", 420);
    nmb.mind?.start(buddy, act, ms || spec?.ms || 1200);
    nmb.act = act;
    nmb.lastAct = act;
    nameMarkBuddyState(buddy);
    //: The idle pool's memory (Brief 34 step 5, ledger 678 and 679): the last
    //: five acts, so `nameMarkBuddyDecide` does not reach for one of them.
    nmb.recentActs = [act, ...(nmb.recentActs || []).filter((a) => a !== act)].slice(0, NMB_RECENT_ACTS);
    if (NMB_LOUD_ACTS.includes(act)) K.nameMarkBuddyLoud();
    if (!NMB_RESTING_ACTS.has(act)) nameMarkBuddyVary(buddy, act, ms || spec?.ms || 1200);
    //: A shrug is a smirk on Atlas, as on the desk; a made figure yawned with its mouth shut, smiling (his own yawn is in the rig).
    const face = { lie: "sleepy", facepalm: "unimpressed", ...(isAtlasSeed(buddy.dataset.seed || "") ? { shrug: "sly" } : { yawn: "sleepy" }) }[act];
    if (face) nameMarkBuddyExpress(face, spec?.ms || 2000);
    if (spec?.cool) nmb.cool[act] = Date.now() + spec.cool;
    nmb.cat.arm(act, ms || spec?.ms || 1200);
    //: **The next act starts on a page a frame has drawn** (INBOX 1667: `avatars.js:7792` up to 84ms of forced
    //: layout at 4x): ending an act hands its parts over (`nameMarkBuddyBlend` reads them), and the timer lands
    //: between the page's writes and its frame. Still the same act a frame on, or it was already replaced.
    //: A restart, a halt or a hide clears or replaces `nmb.timer` but not a chain already queued, so the chain
    //: ends the act only while its own timer is still the current one (the same act twice ended twice).
    const own = (nmb.timer = setTimeout(() => nmb.afterClean(() => {
      if (nmb.act !== act || nmb.timer !== own) return;
      const next = act === "land" && nmb.afterLand ? "look" : nmb.mind?.after(buddy, act) || "";
      if (act === "land") nmb.afterLand = false;
      nameMarkBuddyAct(next);
      //: Held a while, it shakes itself off once it has landed (INBOX 1581).
      if (act === "land" && nmb.carriedMs >= 2500) setTimeout(() => nameMarkBuddyReact("carried"), 250);
      if (act === "land" && nmb.caughtMid && performance.now() - nmb.caughtMid < 15000) setTimeout(() => nameMarkBuddyReact("caught"), 250);
      if (act === "land") nmb.caughtMid = 0;
      if (act === "land") nmb.carriedMs = 0;
    }), (ms || spec?.ms || 1200) * (act === "land" ? 1 : 1 + Math.random() * 0.3)));
  }

  //: Room to lie down: standing (not tucked, not peeking) on a flat place,
  //: with nothing it must not cover where it would lie, over its lower half.
  //: Lying, it reaches past its box on one side (`NMB_LIE_SPAN`, px from its
  //: left at size 1, measured: the cap to the soles), and the whole of that
  //: must be on its perch (K25, the owner: "it is hanging off the ui element
  //: it is perched on"; it lay with only its legs on the board's dock). The
  //: side that fits, or either but last time's when both do; "" for none.
  //: One obstacle sweep, at the moment it would lie down.
  const NMB_LIE_SPAN = { left: [-42, 70], right: [-6, 106] };
  function nameMarkBuddyLieRoom() {
    //: A screensaver's place has ground of its own to lie on, and says so.
    if (nmb.visit?.room) return nmb.pose === "stand" ? (nmb.lieSide === "left" ? "right" : "left") : "";
    if (nmb.pose !== "stand" || nmb.legs || nmb.visit || !Number.isFinite(nmb.x)) return "";
    const s = Math.max(0.7, nmb.scale || 1);
    const edge = nmb.spot?.edge;
    const lo = Math.max(0, edge?.left ?? 0);
    const hi = Math.min(innerWidth, edge?.right ?? innerWidth);
    const top = nmb.y + NMB_FEET - 36 * s;
    const bottom = nmb.y + NMB_FEET - 2;
    const obstacles = nameMarkBuddyObstacles(nameMarkBuddyTab());
    const sides = Object.keys(NMB_LIE_SPAN).filter((side) => {
      const [a, b] = NMB_LIE_SPAN[side];
      const left = nmb.x + 32 + (a - 32) * s;
      const right = nmb.x + 32 + (b - 32) * s;
      return left >= lo && right <= hi && !obstacles.some((o) => o.right > left && o.left < right && o.bottom > top && o.top < bottom);
    });
    return sides.find((side) => side !== nmb.lieSide) || sides[0] || "";
  }

  //: How many ways each act can go, and the pick: any but the last one.
  const NMB_VARIANTS = { wave: 3, hop: 3, stretch: 2, nap: 3, lie: 3, crouch: 3, lounge: 3, rest: 3, glide: 3, drift: 3, climb: 3, shrug: 2, facepalm: 2, tilt: 2, read: 2, wiggle: 2, cheer: 2 };
  function nameMarkBuddyPickVariant(n, last, roll = Math.random()) {
    if (n <= 1) return 0;
    let i = Math.floor(roll * (n - 1));
    if (last >= 0 && i >= last) i += 1;
    return Math.min(n - 1, i);
  }
  //: **Three ways to do anything, never the last** (Brief 88 d, the owner:
  //: "more atlas variations for each gesture, movement, position, emotion").
  //: Over an act's drawn variants (`NMB_VARIANTS`), each play has a manner,
  //: any of three but the one this act had last (`data-manner`): brisk (a
  //: touch quicker), easy (slower, its weight shifted onto one foot) or
  //: full (its own pace, a give at the knees as it starts and a lift
  //: after). The shift and the give are added over whatever the act moves
  //: (`composite: "add"`) and run from nothing to nothing, so neither can
  //: jolt. Both are a `translate`: a `rotate` animation cancels the body's
  //: lean (`--nmb-tilt`, eased by a transition), which then went in one
  //: frame (jolts.js: 3.2 degrees, the head 5px). Only standing in the
  //: open, since a shift would slide a peek out from behind its panel or
  //: a seat off its chair. One read of the act's animations as it starts
  //: (a style pass, no layout), nothing after.
  const NMB_MANNERS = [{ rate: [1.06, 1.16] }, { rate: [0.86, 0.94], shift: 2 }, { rate: [0.96, 1.04], give: 2 }];
  function nameMarkBuddyVary(buddy, act = "", ms = 1200) {
    if (typeof buddy.getAnimations !== "function") return;
    const pick = nameMarkBuddyPickVariant(NMB_MANNERS.length, nmb.manner?.[act] ?? -1);
    nmb.manner = { ...(nmb.manner || {}), [act]: pick };
    buddy.dataset.manner = String(pick);
    const manner = NMB_MANNERS[pick];
    const rate = manner.rate[0] + Math.random() * (manner.rate[1] - manner.rate[0]);
    for (const anim of buddy.getAnimations({ subtree: true })) {
      if (typeof CSSAnimation === "function" && anim instanceof CSSAnimation && (anim.currentTime || 0) < 60) anim.playbackRate = rate;
    }
    const char = buddy.querySelector(".nm-buddy-char");
    if (!char || typeof char.animate !== "function" || nameMarkIdleQuiet() || nmb.pose !== "stand" || nmb.legs || NMB_MANNER_STILL.has(act)) return;
    const options = { duration: Math.max(600, ms / rate), easing: NMB_CURVE.inOut, composite: "add", id: "nmb-manner" };
    if (manner.shift) {
      const x = (Math.random() < 0.5 ? -1 : 1) * manner.shift;
      char.animate([{ translate: "0px 0px" }, { translate: `${x}px 0.5px`, offset: 0.3 }, { translate: `${x}px 0.5px`, offset: 0.75 }, { translate: "0px 0px" }], options);
    }
    if (manner.give) char.animate([{ translate: "0px 0px" }, { translate: `0px ${manner.give}px`, offset: 0.12 }, { translate: "0px -1px", offset: 0.3 }, { translate: "0px 0px", offset: 0.5 }, { translate: "0px 0px" }], options);
  }

  function nameMarkBuddyProps(buddy, act) {
    if (NMB_SCENE_ACTS.includes(act)) nameMarkBuddyScene(buddy);
    //: A generated companion's doings bring their own (avatars-doings.js, once loaded).
    nmb.doings?.show(buddy, act);
  }
  const nameMarkBuddyHasProps = (act) => NMB_SCENE_ACTS.includes(act) || !!nmb.doings?.has(act);

  //: The acts that bring something of their own, and how long getting up
  //: out of one takes (the CSS's slow transition, plus the prop's delay).
  const NMB_SCENE_ACTS = ["lie", "read", "beanbag", "chair", "facepalm", "shrug"];
  //: Where a manner's lean or give would show wrong (see `nameMarkBuddyVary`).
  const NMB_MANNER_STILL = new Set(["peek", "peekside", "peekdown", "peekback", "emerge", "hide", "dangle", "onehand", "swing", "sloth", "meditate", ...NMB_SCENE_ACTS]);
  //: Its props: a still drawing behind it (the beanbag, the chair, the
  //: pillow) and one in front (the book), in its 64 by 92 box and scaled
  //: with it, made the first time one is needed and kept. Nothing on them
  //: animates at rest: they are shown and hidden by opacity and moved in by
  //: `translate`, the compositor's.
  function nameMarkBuddyScene(buddy) {
    const face = buddy.querySelector(".nm-buddy-face");
    const char = buddy.querySelector(".nm-buddy-char");
    //: Atlas draws its own seats (atlas.js, `atlasCoilProp.seats`, INBOX 1589).
    if (!face || !char || face.querySelector(".nmb-scene, .atl-figure-box")) return;
    const ns = "http://www.w3.org/2000/svg";
    const make = (tag, attrs, parent) => {
      const el = document.createElementNS(ns, tag);
      for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
      parent?.appendChild(el);
      return el;
    };
    const layer = (where) => {
      const svg = make("svg", { class: `nmb-scene nmb-scene-${where}`, viewBox: "0 0 64 92", width: 64, height: 92, "aria-hidden": "true", focusable: "false" });
      return svg;
    };
    const back = layer("back");
    const bag = make("g", { class: "nms nms-beanbag" }, back);
    make("path", { d: "M6 90 C2 74 14 62 32 62 C50 62 62 74 58 90 Z", fill: "#6c7fb0" }, bag);
    make("path", { d: "M14 72 C20 66 30 65 38 66", fill: "none", stroke: "#8fa0cc", "stroke-width": 2, "stroke-linecap": "round" }, bag);
    const chair = make("g", { class: "nms nms-chair" }, back);
    for (const [x, y, w, h] of [[45, 34, 4, 38], [12, 66, 38, 5], [14, 71, 3, 19], [44, 71, 3, 19]]) {
      make("rect", { x, y, width: w, height: h, rx: 1.5, fill: "#9a6b43" }, chair);
    }
    const pillow = make("g", { class: "nms nms-pillow" }, back);
    make("ellipse", { cx: -8, cy: 86, rx: 18, ry: 5, fill: "#e6e0f2" }, pillow);
    const front = layer("front");
    const book = make("g", { class: "nms nms-book" }, front);
    //: At its hands, turned in to hold it (the CSS), in front of its belly,
    //: not under its chin (K14).
    make("path", { d: "M17 55 L32 58 L47 55 L47 67 L32 70 L17 67 Z", fill: "#b5473a" }, book);
    make("path", { d: "M19 56 L32 59 L45 56 L45 65 L32 68 L19 65 Z", fill: "#fbf6ea" }, book);
    make("path", { d: "M32 59 L32 68", stroke: "#c9bfa6", "stroke-width": 1 }, book);
    face.insertBefore(back, char);
    char.after(front);
  }

  //: **Looks at a place: a saccade, then the head.** The eyes jump there at
  //: once; the head follows 150 to 300ms later on a spring curve, and only as
  //: far as a head turns (a dead zone below 0.15, so a small jitter moves
  //: nothing). Everything is three custom properties on `#nm-buddy`
  //: (`--nmb-ex`, `--nmb-ey` for the eyes, `--nmb-hx` for the head), read by
  //: the CSS while `nmb-attend` is on; no frame loop.
  function nameMarkBuddyAim(point, near = false) {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy) return;
    let lx = 0;
    let ly = 0;
    if (point) {
      const [cx, cy, size] = K.nameMarkBuddyHeadAt();
      const dx = point[0] - cx;
      const dy = point[1] - cy;
      const reach = Math.max(160 * size, Math.hypot(dx, dy));
      lx = (dx / reach) * 1.6;
      ly = (dy / reach) * 1.6;
      //: Inside the unit circle, not the square (INBOX 497): clamped on each
      //: axis, a pointer up and to the right put the look at (1, -1), 1.41
      //: times as far as any single direction, and the pupils left the eyes.
      const len = Math.hypot(lx, ly);
      if (len > 1) {
        lx /= len;
        ly /= len;
      }
    }
    //: **Close by, it keeps its eyes on you** (the owner: "atlas doesnt
    //: follow my mouse pointer when it is close. should it??"). Near, the
    //: dead zone is a twentieth, not a sixth, so a pointer moving a little
    //: beside it is still followed, and the head goes with the eyes at once
    //: rather than after a pause: the head's wait restarted with every move,
    //: so while the pointer kept moving it never came. Each change is eased by
    //: the CSS's own transitions, so ten a second reads as one smooth look.
    const dead = near ? 0.05 : 0.15;
    //: A figure drawn since the last look (a new expression, a redraw) has none of it written yet.
    const char = buddy.querySelector(".nm-buddy-char");
    const drawn = char === nmb.aimChar;
    if (drawn && Math.abs(lx - nmb.ex) < dead && Math.abs(ly - nmb.ey) < dead) return;
    nmb.aimChar = char;
    nmb.ex = lx;
    nmb.ey = ly;
    nameMarkBuddyAim.set(buddy, "--nmb-ex", lx.toFixed(2));
    nameMarkBuddyAim.set(buddy, "--nmb-ey", ly.toFixed(2));
    buddy.classList.add("nmb-attend");
    if (typeof atlasBlink === "function") atlasBlink.saccade?.();
    clearTimeout(nmb.headTimer);
    if (near && Date.now() >= nmb.groggyUntil) {
      nameMarkBuddyAim.set(buddy, "--nmb-hx", (lx * 0.8).toFixed(2));
      return;
    }
    const groggy = Date.now() < nmb.groggyUntil;
    nmb.headTimer = setTimeout(() => {
      nameMarkBuddyAim.set(buddy, "--nmb-hx", (lx * 0.8).toFixed(2));
    }, (groggy ? 450 : 150) + Math.random() * 150);
  }
  //: **The look is written on what reads it, not on the companion** (the lag log: `input 384ms
  //: pointerout on div.modal-overlay.nm-viewer`; a30p-1103.md, 113ms a write at 4x CPU). The three
  //: properties were inherited, so each write on `#nm-buddy` restyled all 647 of its descendants
  //: for the four elements that read them. They are registered `inherits: false` now
  //: (07-whiteboard-misc.css) and set on those four kinds directly: 0.6ms a write. Properties of the function, not globals
  //: (`tests/test_global_scope_ratchet.py`).
  nameMarkBuddyAim.readers = ".name-mark .nm-eyes, .nm-char .nm-buddy-head, .nm-atlas .atl-iris";
  //: **Each property only on the parts that read it** (L-ui-modernisation-367): all three went on all seven of Atlas's readers,
  //: 21 writes a look where 7 are read (its `.nm-eyes` move is `none`, and its lids no longer read the head turn), and the
  //: writes were the pass's largest script (64 ms over three passes at 4x).
  nameMarkBuddyAim.reads = {
    "--nmb-ex": ".name-mark .nm-eyes:not(.nm-atlas *), .nm-atlas .atl-iris",
    "--nmb-ey": ".name-mark .nm-eyes:not(.nm-atlas *), .nm-char .nm-buddy-head, .nm-atlas .atl-iris",
    "--nmb-hx": ".nm-char .nm-buddy-head",
  };
  nameMarkBuddyAim.set = (buddy, name, value) => {
    //: Only on change: an unchanged write still restyles the figure's 80 animated parts (L-ui-modernisation-367).
    for (const el of buddy.querySelectorAll(nameMarkBuddyAim.reads[name] || nameMarkBuddyAim.readers)) if (el.style.getPropertyValue(name) !== value) el.style.setProperty(name, value);
  };

  //: Leans its body `side` (-1 left, 1 right, 0 upright), a few degrees about
  //: its feet, for `ms` (0: until told otherwise). One custom property, eased
  //: by the CSS; nothing runs between.
  function nameMarkBuddyTilt(side, ms = 0) {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy) return;
    const value = Math.max(-1, Math.min(1, side));
    if (Math.abs(value - (nmb.tilt || 0)) < 0.1 && !ms) return;
    nmb.tilt = value;
    buddy.style.setProperty("--nmb-tilt", value.toFixed(2));
    clearTimeout(nmb.tiltTimer);
    if (ms) nmb.tiltTimer = setTimeout(() => nameMarkBuddyTilt(0), ms);
  }

  //: **Atlas lies down on its nebula and curls up in it** (atlas.js's pose
  //: hooks, characters-lazy.css: `data-pose` lie-1, lie-2, lie, curl-1,
  //: curl). Its own drawing has these as frames that ease into each other,
  //: so a lie-down is played through them, 450ms apart, and getting up plays
  //: them back to the pose it had (`nmb.pose`, which stays "stand" or "sit"
  //: for every placement rule: only the drawing's attribute changes). Asleep
  //: sitting with no room to lie, it curls up. Generated faces keep the
  //: prop act's own lie-down (the rotated body and the pillow). With less
  //: motion the last frame is set at once.
  const NMB_POSE_FRAME_MS = 450;
  function nameMarkBuddyHasAtlas(buddy) {
    return !!buddy?.querySelector(".atl-figure-box");
  }
  function nameMarkBuddyFrames(buddy, frames) {
    for (const t of nmb.poseSteps || []) clearTimeout(t);
    nmb.poseSteps = [];
    if (nameMarkBuddyNoTravel()) {
      buddy.dataset.pose = frames[frames.length - 1];
      return;
    }
    frames.forEach((pose, i) => {
      const set = () => {
        if (buddy.isConnected) buddy.dataset.pose = pose;
      };
      if (!i) set();
      else nmb.poseSteps.push(setTimeout(set, i * NMB_POSE_FRAME_MS));
    });
  }
  //: Head to the left or the right: the side its perch has room for
  //: (`nameMarkBuddyLieRoom`). Atlas's variant 1 reaches left of its box,
  //: 0 right; a drawn face lies head left, or head right with `data-lie`.
  function nameMarkBuddyLieDown(buddy, side = "left") {
    nmb.lieSide = side;
    if (!nameMarkBuddyHasAtlas(buddy)) {
      if (side === "right") buddy.dataset.lie = "r";
      else delete buddy.dataset.lie;
      return;
    }
    buddy.dataset.atlasVariant = side === "left" ? "1" : "0";
    nameMarkBuddyFrames(buddy, ["lie-1", "lie-2", "lie"]);
  }
  function nameMarkBuddyCurlUp(buddy) {
    if (!nameMarkBuddyHasAtlas(buddy) || nmb.pose !== "sit" || nmb.legs === "peek") return;
    nameMarkBuddyFrames(buddy, ["curl-1", "curl"]);
  }
  function nameMarkBuddyGetUp(buddy) {
    const now = buddy.dataset.pose || "";
    if (!/^(lie|curl)/.test(now)) return;
    nameMarkBuddyFrames(buddy, now.startsWith("curl") ? ["curl-1", nmb.pose] : now === "lie-1" ? [nmb.pose] : ["lie-2", "lie-1", nmb.pose].slice(now === "lie-2" ? 1 : 0));
  }
  //: Its drawing's pose again after a placement set it to `nmb.pose`:
  //: carried asleep, it arrives lying or curled, not sitting up.
  function nameMarkBuddyKeepFrame(buddy) {
    for (const t of nmb.poseSteps || []) clearTimeout(t);
    nmb.poseSteps = [];
    if (!nameMarkBuddyHasAtlas(buddy)) return;
    if (nmb.act === "lie") buddy.dataset.pose = "lie";
    else if (buddy.classList.contains("nmb-sleep") && nmb.pose === "sit" && nmb.legs !== "peek") buddy.dataset.pose = "curl";
  }

  //: Stops whatever it is doing, at once and without a follow-on: grabbed.
  function nameMarkBuddyHalt(buddy) {
    if (NMB_TIP_ACTS.includes(nmb.act)) {
      nmb.tipAct = nmb.act;
      nmb.tipAt = Date.now();
    }
    if (nmb.act) buddy.classList.remove(`nmb-act-${nmb.act}`);
    nmb.act = "";
    nmb.afterLand = false;
    clearTimeout(nmb.timer);
    clearTimeout(nmb.shyTimer);
    nmb.timer = nmb.shyTimer = 0;
    buddy.classList.remove("nmb-walking", "nmb-poofing", "nmb-sleep", "nmb-drowsy", "nmb-duck", "nmb-stir");
    //: Picked up lying or curled: upright at once in the hand.
    for (const t of nmb.poseSteps || []) clearTimeout(t);
    nmb.poseSteps = [];
    if (/^(lie|curl)/.test(buddy.dataset.pose || "")) buddy.dataset.pose = nmb.pose;
    //: Taken off a ledge it was hanging from, it hangs no more: arms down in the hand and through
    //: the throw. The hang pose rode the whole flight, and a landing that was not a perch left it
    //: in the arms-up pose in mid-air (INBOX 1670: "I threw it down and now it is stuck like this").
    if (buddy.dataset.pose === "hang") {
      buddy.dataset.pose = nmb.pose = "float";
      buddy.dataset.legs = nmb.legs = "";
      buddy.classList.remove("nmb-climb", "nmb-slip");
    }
    delete buddy.dataset.turn;
    if (buddy.dataset.legs === "peek") buddy.dataset.legs = nmb.legs = "";
  }

  //: Lets its attention go: eyes and head drift back to rest.
  function nameMarkBuddyRelease() {
    const buddy = document.getElementById("nm-buddy");
    clearTimeout(nmb.releaseTimer);
    nmb.releaseTimer = 0;
    //: Not under a board pan or zoom: letting go restyles the whole figure (the class and its `--nmb-*`), and its
    //: timer landed in a pan's first frame at random (mapperf, Atlas on). It lets go once the board is still.
    if (buddy?.hasAttribute("data-board-moving")) {
      nmb.releaseTimer = setTimeout(nameMarkBuddyRelease, 300);
      return;
    }
    nmb.target = null;
    nmb.ex = nmb.ey = 0;
    nmb.leanSide = "";
    if (!buddy) return;
    buddy.classList.remove("nmb-attend");
    nameMarkBuddyAim.set(buddy, "--nmb-ex", "0");
    nameMarkBuddyAim.set(buddy, "--nmb-ey", "0");
    nameMarkBuddyAim.set(buddy, "--nmb-hx", "0");
    nmb.leanState = 0;
    nmb.leanSmooth = 0;
    if (!nmb.act || nmb.act !== "tilt") nameMarkBuddyTilt(0);
    if (!buddy.classList.contains("nmb-walking") && nmb.act !== "turn") delete buddy.dataset.turn;
  }

  //: **An act in flight keeps its own end** (L-general-46): `nmb.timer` is then the act's end, and a re-sync (choosing
  //: the companion in Settings while its greeting wave played) cleared it, so the wave held for the 20 to 60 s to the
  //: next tick and the pacer ran every loop in the drawing at full rate meanwhile (Atlas +564ms/s of main thread idle).
  function nameMarkBuddySchedule() {
    const acting = !!nmb.act && !!nmb.timer;
    if (!acting) {
      clearTimeout(nmb.timer);
      nmb.timer = 0;
    }
    nmb.cat.load();
    //: **Its mind and its far ways are here before the first far move** (L-general-1766: the first tab change moved it 735px
    //: before the first tick had asked for `companionMenu`; with no plan or travel player it walked, and the file's run
    //: stalled the page 70 to 150 ms mid-walk, which drew as a 30 to 50px jump). Fetched once, on an idle moment.
    if (!nmb.mind && !nmb.menuAsked) {
      nmb.menuAsked = true;
      const ask = () => ensureModule("companionMenu");
      if (window.requestIdleCallback) requestIdleCallback(ask, { timeout: 3000 });
      else setTimeout(ask, 400);
    }
    const buddy = document.getElementById("nm-buddy");
    nameMarkBuddyState(buddy);
    if (acting || !buddy || nmb.visit?.staged || document.hidden || (nameMarkBuddyStill() && !nmb.fadeComes()) || (buddy.classList.contains("nmb-sleep") && !nmb.absent)) return;
    //: Calm (the owner: "fewer, longer, calmer behaviours at rest"):
    //: something every 20 to 60 seconds; between them it breathes and blinks
    //: on the compositor and nothing runs here. **In its large view, every 2.5
    //: to 6 seconds** (INBOX 443, the owner: "needs more life and not just a
    //: statue"): it is being watched, and that is the place for it to play.
    //: Its mind (companion-menu.js, `NMB_MIND.nextIn`) places the wait in that range; Calm waits three times as long.
    nmb.timer = setTimeout(K.nameMarkBuddyTick, nmb.visit ? 2500 + Math.random() * 3500 : (nameMarkBuddyActions() === "calm" ? 3 : 1) * (nmb.mind?.nextIn() || 20000 + Math.random() * 40000));
  }

  //: **One mind, a character each** (INBOX 1463, the owner: "one model for
  //: Atlas and the companions"). Every companion runs the same decisions
  //: (`nameMarkBuddyDecide`, `NMB_MIND`, the state below); what differs is a
  //: few traits: how near the pointer may come over a control before it makes
  //: room (`room`, px), how often it wanders when bored (`wander`, a factor on
  //: the odds) and how much it goes for the big gestures (`loud`, a factor on
  //: their weights). Atlas floats and watches, calm and a little reserved;
  //: the shy creatures give way early and keep still; the bold ones play.
  const NMB_TRAITS = {
    atlas: { room: 56, wander: 0.7, loud: 0.8 },
    shy: { room: 72, wander: 0.8, loud: 0.6 },
    bold: { room: 32, wander: 1.3, loud: 1.2 },
    "": { room: 44, wander: 1, loud: 1 },
  };
  const NMB_TRAIT_OF = { hedgehog: "shy", mouse: "shy", ghost: "shy", owl: "shy", cat: "shy", sloth: "shy", koala: "shy", monkey: "bold", bunny: "bold", frog: "bold", dog: "bold", fox: "bold",
    turtle: "shy", redpanda: "shy", mushroom: "shy", forestspirit: "shy", moonrabbit: "shy", golem: "shy", cactus: "shy", jellyfish: "shy", fennec: "shy", kitsune: "shy",
    otter: "bold", seal: "bold", squirrel: "bold", parrot: "bold", voltling: "bold", emberling: "bold", tideling: "bold", oni: "bold", jackalope: "bold", faun: "bold", dragon: "bold", griffin: "bold", slime: "bold" };
  function nameMarkBuddyTraits() {
    if (isAtlasSeed(document.getElementById("nm-buddy")?.dataset.seed || "")) return NMB_TRAITS.atlas;
    return NMB_TRAITS[NMB_TRAIT_OF[nmb.reading?.animal] || ""];
  }

  //: **One state at a time** (INBOX 1463, the owner: "decision making ai,
  //: behaviour, patterns, methods of moving or switching positions"). What it
  //: is doing, named: `sleeping`; `moving` (a move, a walk, a flight, carried);
  //: `reacting` (to you or the app: thinking along with an answer, a poke or a
  //: cue in the last `NMB_REACT_HOLD_MS`); `idling` (an act of its own); and
  //: `resting`. Worked out from what it already keeps, written on the host as
  //: `data-state` only when it changes, with the time (`nmb.stateAt`): the
  //: tick decides nothing while it moves or reacts, and the CSS and the
  //: settle (`nameMarkBuddySettleIn`) ease the change between two.
  const NMB_STATES = ["resting", "idling", "moving", "reacting", "sleeping"];
  const NMB_REACT_HOLD_MS = 3000;
  function nameMarkBuddyStateOf(buddy, now = Date.now()) {
    if (buddy.classList.contains("nmb-sleep")) return "sleeping";
    if (nmb.flight || buddy.classList.contains("nm-buddy-dragging") || buddy.classList.contains("nmb-walking")) return "moving";
    if ([nmb.anim, nmb.glideAnim].some((a) => a?.playState === "running")) return "moving";
    if (buddy.classList.contains("nmb-think") || now - Math.max(nmb.reactAt || 0, nmb.lastPoke || 0) < NMB_REACT_HOLD_MS) return "reacting";
    return nmb.act && !NMB_RESTING_ACTS.has(nmb.act) ? "idling" : "resting";
  }
  function nameMarkBuddyState(buddy = document.getElementById("nm-buddy")) {
    if (!buddy) return "";
    const state = nameMarkBuddyStateOf(buddy);
    const was = buddy.dataset.state || "";
    //: Resting or acting on a bar perch, the clip that keeps it off the bar (`nameMarkBuddyAloft.rest`); not in a carried or thrown move or a glide in the air, which have their own.
    if (!nmb.flight && !buddy.classList.contains("nm-buddy-dragging") && nmb.anim?.playState !== "running") nameMarkBuddyAloft.rest();
    if (was !== state) {
      buddy.dataset.state = state;
      nmb.stateAt = Date.now();
      nameMarkBuddySettleIn(buddy, was, state);
    }
    //: A reaction ends by the clock, not by an event: looked at again when
    //: its hold is up (stateprobe.js: it read "reacting" ten seconds on).
    clearTimeout(nmb.stateTimer);
    if (state === "reacting") nmb.stateTimer = setTimeout(() => nameMarkBuddyState(), NMB_REACT_HOLD_MS + 100);
    return state;
  }

  //: **Between two states, a beat** (INBOX 1463, the owner: "I want every
  //: micro detail animated and accounted for"). Each change of state that has
  //: a body to it gets a small move of the body, added to whatever the pose
  //: is doing (`composite: "add"`, the compositor's, never a layout), from
  //: two ways each so it is not the same twice running (`nmb.settleLast`):
  //:   arriving (moving to resting or idling)  a give at the knees, or a sway to a stop
  //:   coming to (sleeping to anything)        a rise and a small shake of the head's weight
  //:   done reacting (reacting to resting)     a breath out, or a small nod
  //: Into sleep is the long ease it already has (`nameMarkBuddyEase`), and into
  //: an act is the act's own cue (`nameMarkBuddyLimbs(buddy, "cue")`). With
  //: less motion asked for (`nameMarkBuddyStill`), none: it only fades.
  const NMB_SETTLES = {
    arrive: [
      [[0, 0, 0], [0.35, 1.6, 0], [0.7, -0.4, 0], [1, 0, 0]],
      [[0, 0, 0], [0.4, 0, 1.6], [0.75, 0, -0.6], [1, 0, 0]],
    ],
    wake: [
      [[0, 0, 0], [0.4, -1.4, 0], [1, 0, 0]],
      [[0, 0, 0], [0.3, -1, -1.2], [0.65, 0, 0.8], [1, 0, 0]],
    ],
    calm: [
      [[0, 0, 0], [0.3, -1, 0], [0.7, 0.6, 0], [1, 0, 0]],
      [[0, 0, 0], [0.35, 1.2, 0], [1, 0, 0]],
    ],
  };
  const NMB_BEAT_MS = { arrive: 380, wake: 700, calm: 600 };
  function nameMarkBuddySettleKind(from, to) {
    if (to === "sleeping" || to === "moving") return "";
    if (from === "moving") return "arrive";
    if (from === "sleeping") return "wake";
    return from === "reacting" && to === "resting" ? "calm" : "";
  }
  function nameMarkBuddySettleIn(buddy, from, to) {
    const kind = nameMarkBuddySettleKind(from, to);
    const char = buddy.querySelector(".nm-buddy-char");
    if (!kind || !char || typeof char.animate !== "function" || nameMarkBuddyStill()) return;
    const ways = NMB_SETTLES[kind];
    const pick = nameMarkBuddyPickVariant(ways.length, nmb.settleLast?.[kind] ?? -1);
    nmb.settleLast = { ...nmb.settleLast, [kind]: pick };
    const side = buddy.dataset.turn === "l" ? -1 : 1;
    const frames = ways[pick].map(([offset, y, r]) => ({ offset, translate: `0 ${y}px`, rotate: `${r * side}deg` }));
    char.animate(frames, { duration: NMB_BEAT_MS[kind], easing: NMB_CURVE.inOut, composite: "add" });
  }

  //: **It looks at a new page rather than crossing it** (INBOX 1463): come
  //: in quietly, or staying put while the view under it changes, its eyes and
  //: head turn to the middle of the page for a moment and come back.
  function nameMarkBuddyGlanceAtPage() {
    if (nameMarkBuddyStill() || document.getElementById("nm-buddy")?.classList.contains("nmb-sleep")) return;
    nameMarkBuddyAim([innerWidth / 2, innerHeight * 0.45]);
    clearTimeout(nmb.releaseTimer);
    nmb.releaseTimer = setTimeout(nameMarkBuddyRelease, 1300);
  }
  Object.assign(K, { NMB_VARIANTS, nameMarkBuddyAct, nameMarkBuddyAim, nameMarkBuddyCurlUp, nameMarkBuddyGetUp, nameMarkBuddyGlanceAtPage, nameMarkBuddyHalt, nameMarkBuddyHasAtlas, nameMarkBuddyKeepFrame, nameMarkBuddyLieDown, nameMarkBuddyLieRoom, nameMarkBuddyPickVariant, nameMarkBuddyQuietEnter, nameMarkBuddyRefit, nameMarkBuddyRelease, nameMarkBuddySchedule, nameMarkBuddyState, nameMarkBuddyTilt, nameMarkBuddyTraits, nameMarkBuddyWalkIn });
  Object.assign(window, { nameMarkBuddyAct, nameMarkBuddyAim, nameMarkBuddyHasAtlas, nameMarkBuddyLieRoom, nameMarkBuddyRelease, nameMarkBuddySchedule, nameMarkBuddyShowy, nameMarkBuddyTilt });
})();
