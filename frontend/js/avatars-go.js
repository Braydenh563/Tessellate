// avatars-go.js: the move itself: stride, squash, throw, pet, rub, flip and poof
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NAME_MARK_BUDDY_ACTS, NMB_CURVE, NMB_FACELESS_ACTS, NMB_FAR_SIZES, NMB_FEET, NMB_GAIT_PACE, NMB_GRIP, NMB_H, NMB_SEAT, NMB_W, isAtlasSeed, nameMarkBuddyActOff, nameMarkBuddyCrossfade, nameMarkBuddyDrop, nameMarkBuddyEdges, nameMarkBuddyFlies, nameMarkBuddyHits, nameMarkBuddyLedges, nameMarkBuddyLimbs, nameMarkBuddyNoTravel, nameMarkBuddyObstacles, nameMarkBuddyRoute, nameMarkBuddyStill, nameMarkBuddyTab, nameMarkBuddyTravel, nameMarkBuddyWay, nameMarkSay, nmb, nameMarkBuddyYoursObstacles } = K;
  //: The go has just written the limbs, travel and lean: ending the act then reads those parts to ease the
  //: hand-over, a forced restyle of the rig inside the shared observer (77ms at 4x, L-chat-1642), and the figure
  //: is about to move anyway. So the act ends without the ease.
  function nameMarkBuddyEndAct() {
    nmb.goWrote = true;
    try {
      nameMarkBuddyAct("");
    } finally {
      nmb.goWrote = false;
    }
  }
  function nameMarkBuddyGo(buddy, dx, dy, spot = {}, poseChanged = false, was = { x: nmb.x + dx, y: nmb.y + dy }, underway = false) {
    nmb.ghost?.remove();
    nmb.hopAnim?.cancel();
    nameMarkBuddyLimbs(buddy, "");
    nameMarkBuddyTravel(buddy, "");
    //: It leans the way it is about to go, and straightens as it arrives.
    if (Math.abs(dx) > 6 && !nameMarkBuddyNoTravel()) nameMarkBuddyTilt(dx > 0 ? -0.8 : 0.8, Math.min(900, 300 + Math.abs(dx) * 2));
    nmb.movedAt = Date.now();
    const distance = Math.hypot(dx, dy);
    const size = NMB_W * Math.max(0.7, nmb.scale || 1);
    //: **Carried asleep** (the owner, 2026-09-27: "the companion was sleeping
    //: but then when I clicked a different tab, for a split second I saw it
    //: shoot back up look alive suddenly and look surprised"). Asleep, it is
    //: not woken to walk: it fades out where it was and in where it is going,
    //: still asleep, lying down again if the act allows the new pose, dozing
    //: where it is if not.
    if (nameMarkBuddyAsleep(buddy)) {
      const lying = NAME_MARK_BUDDY_ACTS[nmb.act];
      if (nmb.act && lying && !lying.poses.includes(nmb.pose)) nameMarkBuddyAct("");
      nameMarkBuddyCrossfade(buddy, dx, dy, 900);
      return;
    }
    nameMarkBuddyEndAct();
    const char = buddy.querySelector(".nm-buddy-char");
    //: **Always the way there, never a vanish** (INBOX 426 n). Reduced motion
    //: alone gets a short crossfade in place of the travel. **And a new view
    //: is no reason to cross the page** (INBOX 1463, the owner: it "comes
    //: tumbling from side screen across the screen ... when I am on a new
    //: page"): a far move a sub-view asked for (`nmb.quiet`) crossfades too.
    if (nameMarkBuddyNoTravel() || (nmb.quiet && distance > size * NMB_FAR_SIZES)) {
      //: A new view's far move is a sparkle blink (INBOX 1692), not a bare fade; reduced motion keeps the fade.
      if (!nameMarkBuddyNoTravel() && nmb.travelPlay?.(buddy, dx, dy, size, false, was, "blink")) return;
      nameMarkBuddyCrossfade(buddy, dx, dy, 420);
      return;
    }
    //: **Interruptible, at speed** (apple-design: a gesture that takes over a
    //: moving thing keeps its momentum). A new place chosen while it is on its
    //: way starts from where it is drawn (`nameMarkBuddyMoveTo`) with no
    //: crouch and no wait, on a curve whose first slope carries on at about
    //: the speed it had (`nmb.moveSpeed`, the last move's mean, half again
    //: mid-way), then eases in. Measured (companionroutes.js, a leap taken
    //: over at 300ms): a 35px frame at the hand-over before, 15 after.
    const setOff = underway ? 0 : NMB_SET_OFF_MS;
    const carried = underway ? (nmb.moveSpeed || 0) * 1.4 : 0;
    nmb.moveSpeed = 0;
    const leave = (easing, ms) => {
      nmb.moveSpeed = distance / ms;
      if (!underway) return easing;
      const slope = Math.min(4.5, Math.max(0.6, (carried * ms) / Math.max(1, distance)));
      return `cubic-bezier(0.2, ${(0.2 * slope).toFixed(3)}, 0.3, 1)`;
    };
    const way = dx > 0 ? -1 : 1;
    const seenFrom = !nmb.outOfSight && was.x > -NMB_W && was.y > -NMB_H && was.x < innerWidth && was.y < innerHeight;
    const flies = nameMarkBuddyFlies(buddy);
    let route = spot.falls ? "fall" : nameMarkBuddyRoute(dx, dy, size, flies, poseChanged, Math.random());
    //: **A far move is a path, never a vanish** (INBOX 1305, the owner:
    //: "companion movement for both small and large distances needs a lot of
    //: improvement"): `companionPathPlan` (companion-menu.js, lazy) draws a run,
    //: an arc or a drop paced by its length with no frame over 40px; until it
    //: is here a far move walks. Only a start out of sight is a poof.
    //: Taking hold of an edge from its feet (`trans.upright>hang`, the desk's `_leap_to_hang`): a leap up with the
    //: arms out and then the grab (`nmb.leapGrab`, companion-travel.js), whatever the way would have been; far, it
    //: still travels as it chose and takes hold at the end.
    const grabs = spot.pose === "hang" && poseChanged && nmb.poseWas === "stand" && route !== "fall";
    if (grabs && route !== "far") route = "leap";
    const far = route === "far";
    let plan = route === "far" && typeof companionPathPlan === "function" ? companionPathPlan(dx, dy, size, flies) : null;
    if (route === "far") route = !plan ? "walk" : flies ? "glide" : plan.kind === "arc" ? "leap" : "walk";
    if (route !== "fall" && !seenFrom) {
      buddy.dataset.route = "poof";
      nameMarkBuddyPoof(buddy, dx, dy, seenFrom);
      return;
    }
    //: **A far move is one of the calm ones** (INBOX 1429, the owner: it "always
    //: chooses to jump across the screen and it is very visually distracting"):
    //: a portal, a puff of smoke, off one edge of the window and in at another,
    //: behind one bar and down from the other (`companionTravelChoose`,
    //: companion-travel.js, lazy), or on foot, where a change of level is
    //: climbed, never arced over.
    if (far && !spot.falls) {
      if (nmb.travelPlay?.(buddy, dx, dy, size, flies, was)) return;
      if (!nmb.travelPlay) ensureModule("companionMenu");
      if (route === "leap") {
        route = "climb";
        plan = null;
      }
    }
    buddy.dataset.route = route;
    nameMarkBuddyWay(buddy, dx > 0 ? "-1" : "1");
    if (route === "glide") {
      //: A flyer's far way (the plan's run or arc), leaning into the way it
      //: goes, arms out.
      const duration = plan.ms;
      nmb.anim = buddy.animate(plan.frames, { duration, delay: setOff, fill: "backwards", easing: NMB_CURVE.linear });
      const lean = way * 12;
      nmb.hopAnim = char?.animate([
        { rotate: "0deg", translate: "0px 0px" }, { rotate: `${lean}deg`, translate: "0px -3px", offset: 0.3 },
        { rotate: `${lean}deg`, translate: "0px -3px", offset: 0.7 }, { rotate: `${-lean * 0.3}deg`, translate: "0px 0px", offset: 0.9 }, { rotate: "0deg" },
      ], { duration, delay: setOff, fill: "backwards", easing: NMB_CURVE.inOut }) || null;
      nameMarkBuddySquash(char, duration + setOff, underway);
      nameMarkBuddyLimbs(buddy, "glide", duration, setOff, way);
      return;
    }
    //: Let go over open space, it falls: gravity's curve, straight down,
    //: and a squash where it lands.
    if (route === "fall") {
      const duration = Math.round(Math.min(700, 180 + Math.sqrt(Math.abs(dy)) * 30));
      nmb.anim = buddy.animate([{ translate: `${dx}px ${dy}px` }, { translate: "0px 0px" }], { duration, easing: NMB_CURVE.fall });
      nmb.anim.onfinish = () => nameMarkBuddyAct("land");
      nameMarkBuddyLimbs(buddy, "glide", duration);
      return;
    }
    //: A float: no steps, a lift and a drift on a shallow arc, leaning a
    //: little into the way it goes, and a settle as it arrives.
    if (route === "float") {
      //: Its look sets its float too: heavier, slower and lower; lighter,
      //: quicker, higher and leaning more into the way it goes.
      const gait = buddy.dataset.gait || "";
      //: A float has its stride too: a slower one drifts higher, a quicker
      //: one skims.
      const beat = nameMarkBuddyStride();
      const duration = Math.round((Math.min(1300, 560 + distance * 0.9) * (NMB_GAIT_PACE[gait] || 1)) / beat);
      nmb.anim = buddy.animate([{ translate: `${dx}px ${dy}px` }, { translate: "0px 0px" }], { duration, easing: leave("cubic-bezier(0.45, 0, 0.25, 1)", duration) });
      const lift = (Math.min(28, 8 + distance * 0.06) * (gait === "masculine" ? 0.8 : gait === "feminine" ? 1.15 : 1)) / beat;
      const lean = Math.max(-8, Math.min(8, -dx * 0.04)) * (gait === "feminine" ? 1.4 : 1);
      nmb.hopAnim = char?.animate([
        { translate: "0px 0px", rotate: "0deg", easing: NMB_CURVE.inOut },
        { translate: `0px ${-lift}px`, rotate: `${lean}deg`, offset: 0.45, easing: NMB_CURVE.inOut },
        { translate: "0px 2px", rotate: `${-lean * 0.3}deg`, offset: 0.88, easing: NMB_CURVE.inOut },
        { translate: "0px 0px", rotate: "0deg" },
      ], { duration: duration + 120 }) || null;
      nameMarkBuddyLimbs(buddy, "float", duration + 120, 0, way);
      return;
    }
    //: **Not always a hop** (the owner at release: "vary the small movement
    //: transition choices"): a small step is a hop, a shuffle (a rock from
    //: foot to foot) or a scoot (a lean into the way it goes and back).
    if (route === "shuffle" || route === "scoot") {
      const slide = Math.round((300 + distance * 2.5) * 1.25);
      nmb.anim = buddy.animate([{ translate: `${dx}px ${dy}px` }, { translate: "0px 0px" }], { duration: slide, delay: setOff, fill: "backwards", easing: leave("ease-in-out", slide) });
      nmb.hopAnim = char?.animate(route === "shuffle" ? [
        { rotate: "0deg", translate: "0px 0px" }, { rotate: "-5deg", translate: "0px -2px", offset: 0.25 },
        { rotate: "5deg", translate: "0px -2px", offset: 0.6 }, { rotate: "0deg", translate: "0px 0px" },
      ] : [
        { rotate: "0deg" }, { rotate: `${-way * 7}deg`, offset: 0.35 }, { rotate: `${way * 2}deg`, offset: 0.8 }, { rotate: "0deg" },
      ], { duration: slide, delay: setOff, fill: "backwards", easing: NMB_CURVE.inOut }) || null;
      nameMarkBuddyLimbs(buddy, "cue", slide, setOff);
      return;
    }
    //: A hop, or a leap between ledges: gathered, over an arc (higher the
    //: more it climbs, its top late when going up so it clears the ledge),
    //: arms out for balance, legs reaching for the landing, and a squash.
    if (route === "hop" || route === "leap") {
      const leap = route === "leap";
      const duration = plan ? plan.ms : Math.round(leap ? Math.min(1000, 420 + distance * 1.4) : 300 + distance * 2.5);
      nmb.anim = buddy.animate(plan ? plan.frames : [{ translate: `${dx}px ${dy}px` }, { translate: "0px 0px" }], { duration, delay: setOff, fill: "backwards", easing: plan ? "linear" : leave("cubic-bezier(0.45, 0, 0.2, 1)", duration) });
      //: The plan's own path is the arc; the body adds only its small bob.
      const arc = plan ? 4 : leap ? Math.min(90, 18 + Math.abs(dy) * 0.35 + Math.abs(dx) * 0.05) : Math.min(22, 8 + distance * 0.35);
      const top = leap && dy > 0 ? 0.55 : 0.45;
      nmb.hopAnim = char?.animate([
        { translate: "0px 0px", easing: NMB_CURVE.launch },
        { translate: `0px ${-arc}px`, offset: top, easing: NMB_CURVE.apex },
        { translate: "0px 0px" },
      ], { duration, delay: setOff, fill: "backwards" }) || null;
      nameMarkBuddySquash(char, duration + setOff, underway);
      nameMarkBuddyLimbs(buddy, "leap", duration + setOff, 0, way);
      if (grabs) nmb.leapGrab?.(buddy, char, duration + setOff);
      return;
    }
    //: A walking pace, not a dash: 160px was 520ms (measured 17px a frame
    //: at its fastest), now 800ms, about 8. A climb walks along its ledge and
    //: goes up the edge at the end of it hand over hand, a little slower than
    //: it walks (or down the edge first, then along): one path with a corner,
    //: its speed easing to nothing at the corner as it takes hold.
    const pace = NMB_GAIT_PACE[buddy.dataset.gait] || 1;
    const climb = route === "climb";
    const along = Math.abs(dx) * 2.2;
    const up = Math.abs(dy) * 3.2;
    //: **And a stride of its own** (Brief 88 d): a stroll, its pace or a
    //: hurry, any of the three but the last, the travel and the legs' beat
    //: changed together so its feet keep up with the ground.
    const beat = plan ? plan.beat : nameMarkBuddyStride();
    const duration = plan ? plan.ms : Math.round(((climb ? Math.min(2200, 380 + along + up) : Math.min(1600, 450 + distance * 2.2)) * pace) / beat);
    buddy.dataset.turn = dx > 0 ? "l" : "r";
    if (nmb.feetDown()) nameMarkBuddyBlend(buddy, () => buddy.classList.add("nmb-walking"), NMB_CURVE.blend);
    //: The walk's own animations are paced from its first step, not when
    //: the pacer next looks (a second later, longer than most walks).
    nmb.tempoNow();
    for (const anim of buddy.getAnimations({ subtree: true })) if (typeof CSSAnimation === "function" && anim instanceof CSSAnimation && NMB_STRIDE_LOOPS.test(anim.animationName)) anim.playbackRate = beat;
    //: **A body that sets off and arrives** (round 7, INBOX 430): it gathers
    //: itself first (a crouch, `NMB_SET_OFF_MS`, the travel held back that
    //: long), springs up out of it, and on arriving squashes into the landing
    //: and rebounds once: anticipation and follow-through, on the
    //: character's own `scale` about its feet, the compositor's.
    let frames = plan ? plan.frames : [{ translate: `${dx}px ${dy}px` }, { translate: "0px 0px" }];
    if (climb) {
      const goingUp = dy > 0;
      const corner = Math.abs(dx) < 8 ? (goingUp ? 0 : 1) : (goingUp ? along : up) / (along + up);
      const bend = "cubic-bezier(0.45, 0, 0.55, 1)";
      frames = [
        { translate: `${dx}px ${dy}px`, easing: bend },
        { translate: goingUp ? `0px ${dy}px` : `${dx}px 0px`, offset: corner, easing: bend },
        { translate: "0px 0px" },
      ];
      const at = Math.round(setOff + duration * corner);
      nmb.moveSpeed = (Math.abs(dx) + Math.abs(dy)) / duration;
      if (goingUp) nameMarkBuddyTravel(buddy, "", at, "climb");
      else nameMarkBuddyTravel(buddy, "climb", at, "");
    }
    nmb.anim = buddy.animate(frames, { duration, delay: setOff, fill: "backwards", easing: climb || plan ? "linear" : leave("cubic-bezier(0.45, 0, 0.2, 1)", duration) });
    nameMarkBuddySquash(char, duration + setOff, underway);
    //: This walk's own end only (see `nameMarkBuddyPoof`): a walk cut short
    //: by the next reports its `cancel` after the next has begun.
    const walk = nmb.anim;
    const done = () => {
      if (nmb.anim !== walk) return;
      nameMarkBuddyBlend(buddy, () => buddy.classList.remove("nmb-walking"));
      delete buddy.dataset.turn;
      nameMarkBuddyTravel(buddy, "");
    };
    walk.onfinish = done;
    walk.oncancel = done;
  }

  const NMB_SET_OFF_MS = 90;
  const NMB_STRIDES = [0.88, 1, 1.14];
  function nameMarkBuddyStride() {
    nmb.stride = K.nameMarkBuddyPickVariant(NMB_STRIDES.length, nmb.stride ?? -1);
    return NMB_STRIDES[nmb.stride];
  }
  //: The walk's own loops (the CSS's, under `.nmb-walking`).
  const NMB_STRIDE_LOOPS = /^(nmb-bob|nmb-step|nmb-arm-swing|atl-glide|atl-lower-)/;
  const NMB_SETTLE_MS = 260;

  //: The crouch before a move and the landing after it, over `travel` ms of
  //: setting off and going plus `NMB_SETTLE_MS` of settling. The easing is
  //: each keyframe's own: given to the whole animation it eased the whole
  //: second, and the crouch came 140ms late, after it had set off
  //: (companionmotion.js). `underway`, taking over a move: no crouch, only
  //: the landing.
  function nameMarkBuddySquash(char, travel, underway = false) {
    //: A move cut short in its landing squash goes on from that squash, not
    //: from upright (jolts.js: the body 3.8px in the frame the next began).
    const was = nmb.squashAnim && char ? getComputedStyle(char).scale : "none";
    nmb.squashAnim?.cancel();
    nmb.squashAnim = null;
    if (!char || typeof char.animate !== "function") return;
    const total = travel + NMB_SETTLE_MS;
    const at = (ms) => Math.min(1, Math.max(0, ms / total));
    nmb.squashAnim = char.animate([
      { scale: was === "none" ? "1 1" : was },
      ...(underway ? [] : [{ scale: "1.06 0.92", offset: at(NMB_SET_OFF_MS) }, { scale: "0.97 1.04", offset: at(NMB_SET_OFF_MS + 140) }]),
      { scale: "1 1", offset: at(Math.max(underway ? 0 : NMB_SET_OFF_MS + 200, travel - 110)) },
      { scale: "1.07 0.91", offset: at(travel + 50) },
      { scale: "0.98 1.02", offset: at(travel + 160) },
      { scale: "1 1" },
    ].map((frame) => ({ ...frame, easing: NMB_CURVE.inOut })), { duration: total });
  }
  //: **Thrown** (INBOX 882, the owner: "I try throwing the companion across
  //: the screen and it just goes back to the same side, the companion physics
  //: just isnt there"). It used to slide on for a quarter of a second and then
  //: take the tab's best perch near there, so a hard throw and a soft one
  //: came down in much the same place, and a let-go a frame late was a drop.
  //: Now it flies: let go at the pointer's speed over its last 80ms
  //: (`nameMarkBuddyReleaseVelocity`), it carries on under gravity and air
  //: drag, bounces off the top bar, the floor and the window's sides at
  //: `bounce` of its speed (off a side never faster than `wall`: at 0.4 a hard
  //: throw came back off the far side 600px, the very "goes back"), leans into the way it flies, comes down on the first ledge or the
  //: floor under its path with a squash, slides to a stop, and then takes the
  //: nearest place to where it stopped (`nameMarkBuddyThrowLand`). px and ms.
  const NMB_TOSS_SPEED = 0.6;
  //: `max` is the fastest it is ever drawn: 2.3 px/ms is 38px a 60 Hz frame, under the 40 that reads as a jump (INBOX 1305; it was 4.5, 75px).
  const NMB_THROW = { max: 2.3, g: 0.0032, air: 0.0011, ground: 0.006, bounce: 0.4, wall: 0.12, stick: 0.35, tilt: 14, ms: 1200, tip: 2400 };
  const NMB_PET_MS = 1100;
  //: **A pointer that rests on it, not one passing over** (L-ui-modernisation-367): the hover's brighten (`avatars-build.js`)
  //: swaps the mood on every layer, a restyle of the whole figure and the swap back 1.8s later; a sweep across it paid
  //: both (companionlag pass at 4x CPU: +88ms over off, +48 with the swap stubbed). It waits this long on the face.
  const NMB_NOTICE_MS = 350;

  //: The speed it is let go at, px per ms, from `samples` ([x, y, ms], oldest
  //: first): over the pointer's last 80ms only, so a slow start to a quick
  //: flick does not slow the flick, and clamped to `k.max`. Null when the
  //: pointer had stopped 100ms before `now`, or there is nothing to measure.
  function nameMarkBuddyReleaseVelocity(samples, now, k = NMB_THROW) {
    const last = samples[samples.length - 1];
    if (!last || now - last[2] > 100) return null;
    let i = samples.length - 1;
    while (i > 0 && last[2] - samples[i - 1][2] <= 80) i -= 1;
    //: One move inside the window (a slow machine's input): the one before it.
    if (i === samples.length - 1 && i > 0 && last[2] - samples[i - 1][2] <= 160) i -= 1;
    const first = samples[i];
    const dt = last[2] - first[2];
    if (dt < 8) return null;
    const vx = (last[0] - first[0]) / dt;
    const vy = (last[1] - first[1]) / dt;
    const cut = Math.min(1, k.max / Math.max(1e-9, Math.hypot(vx, vy)));
    return [vx * cut, vy * cut];
  }

  //: The room a throw flies in, for its corner: the window's sides, the top
  //: bar's underside, the bottom bar (or the window's foot) as the floor, and
  //: the top of every panel on the tab at least its width wide as a ledge.
  const NMB_LEDGE_STEP = 8;
  function nameMarkBuddyLedgeRuns(e, all) {
    const y = e.y - NMB_FEET + 1;
    const near = nameMarkBuddyYoursObstacles(all, { pose: "stand", edge: e }).filter((b) => b.bottom > y - NMB_H && b.top < e.y + 8);
    const runs = [];
    let run = null;
    for (let x = e.left - NMB_W / 2; x <= e.right - NMB_W / 2; x += NMB_LEDGE_STEP) {
      //: Standing, or sitting tucked: the two a drop on to it can take.
      if (nameMarkBuddyHits(x, y, "stand", near) && nameMarkBuddyHits(x, e.y - NMB_SEAT, "sit", near, "tuck")) run = null;
      else if (run) run.right = x;
      else runs.push((run = { left: x, right: x, y }));
    }
    return runs;
  }
  function nameMarkBuddyWorld(tab) {
    const { top, bottom } = nameMarkBuddyLedges();
    const roof = top ? top.bottom : 0;
    const base = bottom ? bottom.top : innerHeight;
    const all = nameMarkBuddyObstacles(tab);
    //: Each ledge is the stretches of its edge it can stand on (L-general-92: on the 1440x900 dashboard a
    //: card's top edge under its header's buttons was a ledge the flight came to rest on, and with nowhere
    //: there to stand the landing fell 229px to the floor). Sampled every `NMB_LEDGE_STEP` px, once, at the release.
    const ledges = nameMarkBuddyEdges(tab)
      .filter((e) => e.type === "top" && e.kind !== "bar" && e.right - e.left >= NMB_W && e.y > roof + NMB_FEET && e.y < base)
      .flatMap((e) => nameMarkBuddyLedgeRuns(e, all));
    //: Room to hang under the bar at each end, for a throw into the corner (L-general-92: at 1280x720 the
    //: top bar's buttons fill its right end, so the wedge there had nowhere to hang and the landing fell
    //: 555px to the floor; without room it slides down the side instead).
    const hang = top ? roof - NMB_GRIP : null;
    const obstacles = hang === null ? [] : nameMarkBuddyYoursObstacles(all, { pose: "hang" });
    const room = (x) => hang !== null && !nameMarkBuddyHits(x, hang, "hang", obstacles);
    //: `of`: whose outline a turned body's lowest point is read from (`companionThrowLand.reach`).
    const of = nameMarkBuddyHasAtlas(document.getElementById("nm-buddy")) ? "atlas" : "me";
    return { of, left: 0, right: innerWidth - NMB_W, top: roof, floor: base - NMB_FEET + 1, ledges, wedge: { l: room(0), r: room(innerWidth - NMB_W) } };
  }

  //: **It settles where it lands** (INBOX 1402, the owner: "ill trow the
  //: companions sometimes but then it tll fly back to some position
  //: someitmes across the screen"). Measured (throwsettle1402.js, 1280x720):
  //: come down on the window's foot over the bottom bar's buttons, it went
  //: 224 to 256px along the bar to the first place a line search reached,
  //: and from x 938 it went 256px. Where the drop's own choice is further
  //: than `NMB_LAND_NEAR` and is not straight down (a fall is the way it was
  //: going), it takes the nearest open air instead, searched in rings out
  //: from where it landed, up first: just above the bar's buttons, a few px
  //: away. Nothing nearer, the drop's choice stands. Pure geometry: a few
  //: thousand box tests at most, once, on landing.
  //: **Regression, 2026-11-30** (throwsettle1402.js, 1280x720: 594, 529, 491,
  //: 561 and 158px, after INBOX 1640's tab-wide fallback): the landing first
  //: looks for a perch along the surface it came down on, up to `NMB_LAND_REACH`
  //: (the bar's gap between two buttons is 124px wide), and only then the
  //: tab-wide chooser, which 1640 keeps so it never rests in open air.
  const NMB_LAND_NEAR = 96;
  const NMB_LAND_REACH = 120;
  const NMB_LAND_STEP = 8;
  function nameMarkBuddyLandNear(x, y, spot) {
    const far = spot ? Math.hypot(spot.x - x, spot.y - y) : NMB_LAND_REACH;
    if (spot && (far <= NMB_LAND_NEAR || (spot.y > y && Math.abs(spot.x - x) <= NMB_LAND_NEAR))) return spot;
    const obstacles = nameMarkBuddyObstacles(nameMarkBuddyTab());
    const { top, bottom } = nameMarkBuddyLedges();
    const lo = top ? top.bottom : 0;
    const hi = (bottom ? bottom.top : innerHeight) - NMB_FEET;
    for (let r = NMB_LAND_STEP; r < far; r += NMB_LAND_STEP) {
      const n = Math.max(8, Math.ceil((2 * Math.PI * r) / 12));
      //: From straight up, then either side of it in turn, round to down.
      for (let k = 0; k < n; k += 1) {
        const a = -Math.PI / 2 + (k % 2 ? 1 : -1) * Math.ceil(k / 2) * ((2 * Math.PI) / n);
        const px = Math.round(x + r * Math.cos(a));
        const py = Math.round(y + r * Math.sin(a));
        if (px < 0 || px > innerWidth - NMB_W || py < lo || py > hi) continue;
        if (nameMarkBuddyHits(px, py, "float", obstacles)) continue;
        //: Open air there is only where to look: the perch under or beside it (INBOX 1640).
        const perch = nameMarkBuddyDrop(px, py, 48, true);
        return perch && perch.pose !== "float" && Math.hypot(perch.x - x, perch.y - y) < far ? perch : spot;
      }
    }
    return spot;
  }

  //: The pointer on it (`dwellMs` how long): awake, a look, a small lean, a
  //: blink and a brighter face at once; asleep, a stir, and a wake if you stay.
  function nameMarkBuddyHover(dwellMs) {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || nameMarkBuddyStill() || document.hidden || buddy.classList.contains("nm-buddy-dragging")) return;
    const asleep = buddy.classList.contains("nmb-sleep") || nmb.act === "nap" || nmb.act === "lie";
    const how = K.nameMarkBuddyHoverReaction(asleep, dwellMs, K.nameMarkBuddyWarmthAt(nmb.feel, Date.now()), Date.now() < nmb.grumpyUntil);
    if (how === "stir") {
      buddy.classList.add("nmb-stir", "nmb-groggy");
      setTimeout(() => buddy.classList.remove("nmb-stir"), 700);
      setTimeout(() => buddy.classList.remove("nmb-groggy"), 2400);
    } else if (how === "wake") {
      if (nmb.act === "lie") nameMarkBuddyAct("");
      nameMarkBuddyWake(true);
    } else if (how === "brighten") {
      if (nmb.pointer) nameMarkBuddyAim(nmb.pointer, true);
      //: Not inside the pointer event (INBOX 1667: `BUTTON.onpointerenter` 99ms of forced layout, 150ms at 4x):
      //: the :hover the pointer just set dirtied the figure's style, and the blink's hand-over reads it. The
      //: blink starts once a frame has drawn that (`nmb.afterClean`), still only if nothing else began.
      if (!nmb.act) nmb.afterClean(() => { if (!nmb.act && !nmb.away) nameMarkBuddyAct("blink"); });
      if (!nmb.expr || nmb.expr === "calm") nameMarkBuddyExpress("happy", 1800);
    }
  }

  function nameMarkBuddyPet() {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || nameMarkBuddyStill() || document.hidden || nameMarkBuddyMenuOpen()) return;
    if (buddy.classList.contains("nmb-sleep") || buddy.classList.contains("nm-buddy-dragging") || buddy.classList.contains("nmb-walking")) return;
    const now = Date.now();
    if (now - (nmb.pettedAt || 0) < 15000 || now < nmb.grumpyUntil) return;
    nmb.pettedAt = now;
    K.nameMarkBuddyFeel(0.15);
    nmb.mood.sociability = Math.min(1, nmb.mood.sociability + 0.05);
    nameMarkBuddyExpress("happy", 1800);
    //: A pat does not end what it is doing (INBOX 443 c: "keep doing that
    //: action unless poked"): it is pleased, and wiggles only when idle.
    if (!nmb.act || NMB_FACELESS_ACTS.includes(nmb.act)) nameMarkBuddyAct("wiggle");
  }
  //: How often the pointer turned back along `axis` (0 is x, 1 is y) in the
  //: last `windowMs` of `samples` ([x, y, t]), a turn counted only after a
  //: leg of `travel` px or more: a rub over it, or a shake while it is
  //: carried (INBOX 743). A pass across it, or a hand's tremor, is none.
  function nameMarkBuddyStrokes(samples, axis, travel, windowMs) {
    const last = samples[samples.length - 1];
    if (!last) return 0;
    let turns = 0;
    let dir = 0;
    let anchor = null;
    for (const sample of samples) {
      if (last[2] - sample[2] > windowMs) continue;
      if (anchor === null) {
        anchor = sample[axis];
        continue;
      }
      const leg = sample[axis] - anchor;
      if (Math.abs(leg) < travel) continue;
      if (dir && Math.sign(leg) !== dir) turns += 1;
      dir = Math.sign(leg);
      anchor = sample[axis];
    }
    return turns;
  }
  //: **Rubbed** (INBOX 743, the owner: "more mouse interaction with the
  //: companion like rubbing its head"): the pointer back and forth over it,
  //: not pressing. It leans into the hand; awake, a fond face (Atlas fond or
  //: bashful) and now and then a word, and a sulk ends, since a rub is the
  //: apology a poke is not; asleep, it nuzzles and sleeps on. One transform
  //: on the face's box, at most once in six seconds.
  //: **A face act turns about its own pivot, written into its transform.** The
  //: face's `scale` (`--nmb-scale`, 2.2 in the large view) turns about the
  //: face's transform-origin too, so keyframes that set the origin to the act's
  //: pivot (50% 100%) moved a floating figure 55px in one frame and back at the
  //: act's end (atlas669-clicks, L-general-89). The origin is left as it rests;
  //: an origin that cannot be read keeps the act's own pivot.
  function nameMarkBuddyPivot(face, frames, pivot) {
    const [ox, oy] = String(getComputedStyle(face).transformOrigin).split(" ").map(parseFloat);
    if (!Number.isFinite(ox) || !Number.isFinite(oy)) return frames.map((frame) => ({ ...frame, transformOrigin: pivot }));
    const at = (v, size) => (v.endsWith("%") ? (parseFloat(v) / 100) * size : parseFloat(v));
    const [px, py] = pivot.split(" ");
    const dx = +(at(px, face.offsetWidth) - ox).toFixed(2);
    const dy = +(at(py, face.offsetHeight) - oy).toFixed(2);
    if (!dx && !dy) return frames;
    return frames.map((frame) => ({ ...frame, transform: `translate(${dx}px, ${dy}px) ${frame.transform} translate(${-dx}px, ${-dy}px)` }));
  }
  const NMB_RUB_LINES = ["Mm, that's nice.", "Hehe, that tickles.", "Right there.", "Again?"];
  function nameMarkBuddyRubbed(buddy) {
    if (!buddy || nameMarkBuddyStill() || document.hidden || nameMarkBuddyMenuOpen() || buddy.classList.contains("nm-buddy-dragging") || nameMarkBuddyActOff("rub")) return;
    const now = Date.now();
    if (now - (nmb.rubbedAt || 0) < 6000) return;
    nmb.rubbedAt = now;
    nmb.pettedAt = now;
    K.nameMarkBuddyFeel(0.2);
    nmb.mood.sociability = Math.min(1, nmb.mood.sociability + 0.1);
    const face = buddy.querySelector(":scope > .nm-buddy-face");
    if (face && typeof face.animate === "function") {
      face.animate(nameMarkBuddyPivot(face, [
        { transform: "rotate(0deg)" }, { transform: "rotate(-6deg)", offset: 0.25 }, { transform: "rotate(4deg)", offset: 0.55 },
        { transform: "rotate(-2deg)", offset: 0.8 }, { transform: "rotate(0deg)" },
      ], "50% 100%"), { duration: 1400, easing: NMB_CURVE.inOut });
    }
    if (nameMarkBuddyAsleep(buddy)) return;
    if (now < nmb.grumpyUntil) {
      nmb.grumpyUntil = 0;
      buddy.classList.remove("nmb-grumpy", "nmb-pout");
      if (!buddy.classList.contains("nmb-walking")) delete buddy.dataset.turn;
    }
    if (isAtlasSeed(buddy.dataset.seed || "")) {
      setAtlasMood(Math.random() < 0.6 ? "love" : "shy", 3200, { quiet: true, backEaseMs: 1200 });
    } else {
      nameMarkBuddyExpress("love", 3200);
    }
    if (Math.random() < 0.4) nameMarkSay(buddy, NMB_RUB_LINES[Math.floor(Math.random() * NMB_RUB_LINES.length)]);
  }
  //: **Tickled** and **booped** (the companion catalogue, `int.tickle` and
  //: `int.boop_nose`; the desk figure has both). One scope, one name
  //: (`nmb.touch`), so the shared scope does not grow by seven.
  //: Tickled: a fast small rub on the body below the head, not the long slow
  //: stroke of a rub. `TICKLE.turns` turns of `travel` px or more inside
  //: `windowMs`, no more than `span` px across and flatter than `flat` (a
  //: hand's tremor turns as often but as far up as across). `tickled` is pure,
  //: for the tests (`rect` is the figure's box). It squirms and giggles, at
  //: most once in eight seconds, and not asleep.
  //: Booped: a click on the nose, the middle of the face's box between
  //: `noseTop` and the head's lower edge. It rears back, scrunches and sneezes.
  nmb.touch = (() => {
    const TICKLE = { travel: 5, turns: 5, windowMs: 1200, span: 18, flat: 0.6, minSamples: 8, headShare: 0.42, coolMs: 8000 };
    const BOOP = { half: 0.2, noseTop: 0.18, noseBottom: 0.42, coolMs: 3000 };
    const LINES = ["Hehe, that tickles.", "Stop, hehe.", "Not there."];
    function tickled(samples, rect) {
      const last = samples[samples.length - 1];
      if (!last || !rect) return false;
      const recent = samples.filter((sample) => last[2] - sample[2] <= TICKLE.windowMs);
      if (recent.length < TICKLE.minSamples) return false;
      const xs = recent.map((sample) => sample[0]);
      const ys = recent.map((sample) => sample[1]);
      const across = Math.max(...xs) - Math.min(...xs);
      const up = Math.max(...ys) - Math.min(...ys);
      if (across > TICKLE.span || up > TICKLE.flat * across) return false;
      if (Math.min(...ys) <= rect.top + TICKLE.headShare * rect.height) return false;
      return nameMarkBuddyStrokes(recent, 0, TICKLE.travel, TICKLE.windowMs) >= TICKLE.turns;
    }
    function tickle(buddy) {
      if (!buddy || nameMarkBuddyStill() || document.hidden || nameMarkBuddyMenuOpen() || buddy.classList.contains("nm-buddy-dragging") || nameMarkBuddyActOff("tickle")) return;
      const now = Date.now();
      if (now - (nmb.tickledAt || 0) < TICKLE.coolMs || nameMarkBuddyAsleep(buddy)) return;
      nmb.tickledAt = nmb.pettedAt = now;
      K.nameMarkBuddyFeel(0.15);
      const face = buddy.querySelector(":scope > .nm-buddy-face");
      if (face && typeof face.animate === "function") {
        const wiggle = [0, -5, 5, -5, 5, -4, 4, -2, 0].map((deg, i, all) => ({ transform: `rotate(${deg}deg) translateY(${i % 2 ? -2 : 0}px)`, offset: i / (all.length - 1) }));
        face.animate(nameMarkBuddyPivot(face, wiggle, "50% 100%"), { duration: 1500, easing: NMB_CURVE.inOut });
      }
      if (isAtlasSeed(buddy.dataset.seed || "")) setAtlasMood("laughing", 2400, { quiet: true, backEaseMs: 1000 });
      else nameMarkBuddyExpress("laughing", 2400);
      if (Math.random() < 0.5) nameMarkSay(buddy, LINES[Math.floor(Math.random() * LINES.length)]);
    }
    function onNose(rect, x, y) {
      if (!rect || !rect.width || !rect.height) return false;
      return Math.abs(x - (rect.left + rect.width / 2)) <= BOOP.half * rect.width
        && y >= rect.top + BOOP.noseTop * rect.height && y <= rect.top + BOOP.noseBottom * rect.height;
    }
    function boop(buddy) {
      if (!buddy || nameMarkBuddyStill() || document.hidden || nameMarkBuddyActOff("boop")) return false;
      const now = Date.now();
      if (now - (nmb.boopedAt || 0) < BOOP.coolMs) return false;
      nmb.boopedAt = now;
      K.nameMarkBuddyFeel(0.05);
      const face = buddy.querySelector(":scope > .nm-buddy-face");
      if (face && typeof face.animate === "function") {
        face.animate(nameMarkBuddyPivot(face, [
          { transform: "translateY(0) scale(1)" }, { transform: "translateY(-3px) scale(1.03, 1.05)", offset: 0.3 },
          { transform: "translateY(1px) scale(1.04, 0.92)", offset: 0.55 }, { transform: "translateY(0) scale(1)" },
        ], "50% 100%"), { duration: 800, easing: NMB_CURVE.out });
      }
      if (isAtlasSeed(buddy.dataset.seed || "")) setAtlasMood("surprised", 1100, { quiet: true, backEaseMs: 600 });
      else nameMarkBuddyExpress("surprised", 1100);
      if (Math.random() < 0.5) nameMarkSay(buddy, "Achoo.");
      return true;
    }
    //: Patted (`int.pat`, the desk's `pat`): slow dabs down and up on the head, not the long side to side of a
    //: rub: `PAT.turns` turns on the y axis of `travel` (a share of the figure's height) or more inside `windowMs`,
    //: all on the head's top `headShare`, no wider than the figure and slow (a mean speed under `slow` px/ms, so a
    //: flick is not one). Swiped (`int.swipe_twirl`): a fast pass straight across it, `across` of its width in one
    //: direction inside `windowMs` at `fast` px/ms or more, flat. Both pure, for the tests; once in five seconds.
    const PAT = { turns: 2, travel: 0.07, windowMs: 1400, minSamples: 4, slow: 0.5, headShare: 0.42, coolMs: 5000 };
    const SWIPE = { across: 0.6, windowMs: 250, fast: 1.2, flat: 0.5, minSamples: 2, coolMs: 5000 };
    function patted(samples, rect) {
      const last = samples[samples.length - 1];
      if (!last || !rect) return false;
      const recent = samples.filter((sample) => last[2] - sample[2] <= PAT.windowMs);
      const head = recent.filter((sample) => sample[1] <= rect.top + PAT.headShare * rect.height);
      if (head.length < PAT.minSamples) return false;
      const xs = head.map((sample) => sample[0]);
      if (Math.max(...xs) - Math.min(...xs) > rect.width) return false;
      //: The speed is the whole path over its whole time, so a dab that leaves the head and comes back is as fast as it was.
      let path = 0;
      for (let i = 1; i < recent.length; i += 1) path += Math.hypot(recent[i][0] - recent[i - 1][0], recent[i][1] - recent[i - 1][1]);
      if (path / Math.max(1, last[2] - recent[0][2]) > PAT.slow) return false;
      return nameMarkBuddyStrokes(head, 1, Math.max(5, PAT.travel * rect.height), PAT.windowMs) >= PAT.turns;
    }
    function swiped(samples, rect) {
      const last = samples[samples.length - 1];
      if (!last || !rect) return false;
      const quick = samples.filter((sample) => last[2] - sample[2] <= SWIPE.windowMs);
      if (quick.length < SWIPE.minSamples) return false;
      const dt = quick[quick.length - 1][2] - quick[0][2];
      const run = quick[quick.length - 1][0] - quick[0][0];
      const ys = quick.map((sample) => sample[1]);
      if (dt <= 0 || Math.abs(run) < SWIPE.across * rect.width || Math.abs(run) / dt < SWIPE.fast) return false;
      if (quick.some((sample, i) => i && (sample[0] - quick[i - 1][0]) * run < 0)) return false;
      return Math.max(...ys) - Math.min(...ys) <= SWIPE.flat * rect.height;
    }
    //: The shared start of both: not still, not hidden, not carried, not asleep, not switched off, once per cool-down.
    function ready(buddy, act, key, coolMs) {
      if (!buddy || nameMarkBuddyStill() || document.hidden || nameMarkBuddyMenuOpen() || buddy.classList.contains("nm-buddy-dragging") || nameMarkBuddyActOff(act)) return false;
      const now = Date.now();
      if (now - (nmb[key] || 0) < coolMs || nameMarkBuddyAsleep(buddy)) return false;
      nmb[key] = now;
      return true;
    }
    function pat(buddy) {
      if (!ready(buddy, "pat", "patAt", PAT.coolMs)) return;
      nmb.pettedAt = Date.now();
      K.nameMarkBuddyFeel(0.15);
      const face = buddy.querySelector(":scope > .nm-buddy-face");
      if (face && typeof face.animate === "function") {
        const dab = [0, 3, 0, 3, 0, 2, 0].map((px, i, all) => ({ transform: `translateY(${px}px) scale(1, ${1 - px * 0.012})`, offset: i / (all.length - 1) }));
        face.animate(nameMarkBuddyPivot(face, dab, "50% 100%"), { duration: 1800, easing: NMB_CURVE.inOut });
      }
      if (isAtlasSeed(buddy.dataset.seed || "")) setAtlasMood("happy", 3000, { quiet: true, backEaseMs: 1000 });
      else nameMarkBuddyExpress("happy", 3000);
    }
    function twirl(buddy) {
      if (!ready(buddy, "twirl", "twirlAt", SWIPE.coolMs)) return;
      nmb.pettedAt = Date.now();
      const face = buddy.querySelector(":scope > .nm-buddy-face");
      if (face && typeof face.animate === "function") {
        face.animate(nameMarkBuddyPivot(face, [
          { transform: "rotate(0deg) translateY(0)" }, { transform: "rotate(180deg) translateY(-8px)", offset: 0.45 }, { transform: "rotate(360deg) translateY(0)" },
        ], "50% 60%"), { duration: 1300, easing: NMB_CURVE.inOut });
      }
      if (isAtlasSeed(buddy.dataset.seed || "")) setAtlasMood("delighted", 1800, { quiet: true, backEaseMs: 800 });
      else nameMarkBuddyExpress("happy", 1800);
    }
    return { tickled, tickle, onNose, boop, patted, pat, swiped, twirl };
  })();
  //: **Flipped** (INBOX 743, the owner: "flipping it upside down??"): shaken
  //: up and down while carried, it turns over and hangs upside down from your
  //: hold, startled; let go, it turns the rest of the way round as it falls
  //: and lands dizzy for a moment. A transform on the face's box (the
  //: compositor's), nothing laid out; under Still motion it stays upright.
  function nameMarkBuddyFlip(buddy, on) {
    const face = buddy?.querySelector(":scope > .nm-buddy-face");
    nmb.flipAnim?.cancel();
    nmb.flipAnim = null;
    if (!face || typeof face.animate !== "function" || nameMarkBuddyStill()) return;
    const frames = on
      ? [{ transform: "rotate(0deg)" }, { transform: "rotate(200deg)", offset: 0.7 }, { transform: "rotate(180deg)" }]
      : [{ transform: "rotate(180deg)" }, { transform: "rotate(372deg)", offset: 0.75 }, { transform: "rotate(360deg)" }];
    const anim = face.animate(nameMarkBuddyPivot(face, frames, "50% 50%"), { duration: on ? 420 : 560, easing: NMB_CURVE.out, fill: on ? "forwards" : "none" });
    const atlas = isAtlasSeed(buddy.dataset.seed || "");
    buddy.classList.toggle("nmb-flipped", on);
    if (on) {
      nmb.flipAnim = anim;
      if (atlas) setAtlasMood("surprised", 1500, { quiet: true });
      else nameMarkBuddyExpress("surprised", 8000);
      return;
    }
    K.nameMarkBuddyFeel(-0.05);
    if (atlas) setAtlasMood("confused", 2600, { quiet: true, backEaseMs: 1200 });
    else nameMarkBuddyExpress("dizzy", 2600);
    nameMarkSay(buddy, ["Whoa.", "Everything is spinning.", "The room is upside down."][Math.floor(Math.random() * 3)]);
  }
  const NMB_POOF_OUT_MS = 180;
  const NMB_POOF_IN_MS = 300;
  function nameMarkBuddyPoof(buddy, dx, dy, fromSeen) {
    const out = fromSeen ? NMB_POOF_OUT_MS : 0;
    const total = out + NMB_POOF_IN_MS;
    const at = out / total;
    buddy.classList.add("nmb-poofing");
    //: The shrink is the character's, not the host's: an individual `scale`
    //: on the host is applied before its `transform`, so it scaled the
    //: translate that places it and swept it across the page.
    //: **Out and in as two gestures** (the owner, 2026-09-27: "the
    //: disappearing and reappearing animation needs to be improved again,
    //: even if it is adjusting its position"). It was one ease over both,
    //: 150ms out and 220ms in, a shrink to 0.55 and back: read as a blink.
    //: Now the way out eases in (it gathers, lifts a little and is gone) and
    //: the way in eases out from a small drop, overshooting its size a touch
    //: before it settles, as the materialise does (`nameMarkBuddyEnter`).
    const soft = "cubic-bezier(0.2, 0.8, 0.2, 1)";
    const cut = Math.min(1, at + 0.001);
    nmb.anim = buddy.animate(fromSeen ? [
      { translate: `${dx}px ${dy}px`, opacity: 1, easing: NMB_CURVE.in },
      { translate: `${dx}px ${dy}px`, opacity: 0, offset: at },
      { translate: "0px 0px", opacity: 0, offset: cut, easing: soft },
      { translate: "0px 0px", opacity: 1 },
    ] : [
      { opacity: 0, easing: soft },
      { opacity: 1 },
    ], { duration: total });
    const char = buddy.querySelector(".nm-buddy-char");
    const arrive = (from) => [
      { scale: "0.6", translate: "0px -8px", offset: from, easing: NMB_CURVE.out },
      { scale: "1.04", translate: "0px 1px", offset: from + (1 - from) * 0.7, easing: NMB_CURVE.inOut },
      { scale: "1", translate: "0px 0px" },
    ];
    nmb.hopAnim = char?.animate(fromSeen ? [
      { scale: "1", translate: "0px 0px", easing: NMB_CURVE.in },
      { scale: "0.6", translate: "0px -6px", offset: at },
      ...arrive(cut),
    ] : arrive(0), { duration: total }) || null;
    //: Only this poof's own end takes the class off: a cancelled earlier
    //: move reports its `cancel` a moment later, after this one began.
    const anim = nmb.anim;
    const done = () => {
      if (nmb.anim === anim) buddy.classList.remove("nmb-poofing");
    };
    anim.onfinish = done;
    anim.oncancel = done;
    if (fromSeen) nameMarkBuddyBurst(buddy, dx, dy, 0);
    nameMarkBuddyBurst(buddy, 0, 0, out);
  }

  //: The stars: beside the figure in its band, not inside it, so they are
  //: not faded with it; eight of them flung out on transforms, gone with
  //: their element 240ms after they start.
  //: Where they go: the holder is the band's (`nameMarkBuddyBuild`); a companion visiting a card has none there and uses the card.
  nmb.fxHost = (buddy) => buddy.parentElement?.querySelector(":scope > .nmb-fx") || buddy.parentElement;
  function nameMarkBuddyBurst(buddy, dx, dy, delay) {
    const host = nmb.fxHost(buddy);
    if (!host) return;
    const burst = document.createElement("span");
    burst.className = "nmb-burst";
    burst.setAttribute("aria-hidden", "true");
    burst.style.transform = `translate(${nmb.lx + dx}px, ${nmb.ly + dy}px)`;
    burst.style.setProperty("--nmb-burst-delay", `${delay}ms`);
    for (let i = 0; i < 8; i += 1) {
      const star = document.createElement("i");
      star.style.setProperty("--nmb-burst-a", `${i * 45 + Math.round(Math.random() * 20 - 10)}deg`);
      star.style.setProperty("--nmb-burst-r", `${26 + Math.round(Math.random() * 12)}px`);
      burst.appendChild(star);
    }
    host.appendChild(burst);
    setTimeout(() => burst.remove(), delay + 260);
  }
  Object.assign(K, { NMB_NOTICE_MS, NMB_PET_MS, NMB_TOSS_SPEED, nameMarkBuddyBurst, nameMarkBuddyFlip, nameMarkBuddyGo, nameMarkBuddyHover, nameMarkBuddyLandNear, nameMarkBuddyPet, nameMarkBuddyReleaseVelocity, nameMarkBuddyRubbed, nameMarkBuddyStrokes, nameMarkBuddyWorld });
  Object.assign(window, { NMB_LAND_REACH, NMB_THROW, nameMarkBuddyBurst, nameMarkBuddyLandNear, nameMarkBuddyWorld });
})();
