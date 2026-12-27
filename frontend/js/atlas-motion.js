//: **One blink of a layered figure** (INBOX 540): the lid a third down, two thirds down, then shut, held, and back up
//: through the same frames: 120ms down, 40 held, 160 up, or a drowsy 380, 520 and 520 (`slow`). Each frame is a root of its
//: own (`lidf-1`, `lidf-2`, the lids), drawn whole, so only their opacity changes, by a CSS animation the class
//: `atl-blinking` starts (`atl-blink-f1` and the rest, the CSS): the compositor runs it, and nothing is laid out or painted
//: for a blink. A later frame lies over an earlier one and its skin covers the earlier lid's edge, so the frames stack as
//: the lid comes down. Strokes never
//: change width.
(() => {
  function atlasBlink(box, slow = false, waited = 0) {
    const roots = box.querySelectorAll(".atl-layer-lids");
    if (!roots.length) return;
    //: Unseen, the lids take each new place at once (their transitions off, the CSS, L-ui-modernisation-201), so a blink
    //: first waits out the face's own move under them (a turn of the head, under 300ms), at most three times.
    //: A page still arriving (`uiSettlingUntil`) is waited out first: the read below would restyle all of it.
    const arriving = waited < 3 ? (globalThis.uiSettlingUntil || 0) - performance.now() : 0;
    if (arriving > 0) return void setTimeout(() => atlasBlinkMay(box) && atlasBlink(box, slow, waited + 1), arriving + 16);
    const wait = waited < 3 ? atlasBlink.settling(box) : 0;
    if (wait) {
      setTimeout(() => atlasBlinkMay(box) && atlasBlink(box, slow, waited + 1), wait);
      return;
    }
    const cls = slow ? "atl-blinking-slow" : "atl-blinking";
    for (const el of roots) el.classList.add(cls);
    const end = () => {
      for (const el of roots) el.classList.remove(cls);
      if (box.atlasBlinkEnd === end) box.atlasBlinkEnd = null;
    };
    box.atlasBlinkEnd = end;
    setTimeout(end, slow ? 1460 : 360);
  }
  //: The ms until no transition moves the face's eyes and not its lids (a box round both moves the two alike), and a frame.
  atlasBlink.settling = (box) => {
    const eye = box.querySelector(".atl-layer-head .atl-eye");
    const lids = box.querySelector(".atl-layer-lids");
    if (!eye || !lids || typeof CSSTransition !== "function") return 0;
    //: A resting companion's face is held, so nothing is asked (L-general-3388); this file loads without the companion too.
    if (typeof nmb !== "undefined" && nmb.parked?.() && box.closest("#nm-buddy")) return 0;
    //: Nothing over the eyes is in transition: nothing to ask (`getAnimations` settles the page's style, 36 to 53ms at 4x).
    if (atlasBlink.still?.(box, eye, lids)) return 0;
    let left = 0;
    for (const a of box.getAnimations({ subtree: true })) {
      const t = a.effect?.target;
      if (!(a instanceof CSSTransition) || a.playState !== "running" || !t?.contains(eye) || t.contains(lids)) continue;
      const c = a.effect.getComputedTiming();
      left = Math.max(left, c.endTime - c.localTime);
    }
    return left > 0 ? Math.ceil(left) + 16 : 0;
  };

  //: Whether no transition that moves the eyes and not the lids is running, from the box's own transition events: the
  //: first look at a box only starts listening, and answers no (ask the animations themselves).
  atlasBlink.still = (box, eye, lids) => {
    if (box.atlasTurns) return box.atlasTurns.size === 0;
    if (!box.addEventListener) return false;
    const turns = (box.atlasTurns = new Map());
    box.addEventListener("transitionrun", (e) => {
      if (!e.target.contains(eye) || e.target.contains(lids)) return;
      turns.set(e.target, (turns.get(e.target) || new Set()).add(e.propertyName));
    });
    const done = (e) => {
      const props = turns.get(e.target);
      props?.delete(e.propertyName);
      if (props && !props.size) turns.delete(e.target);
    };
    box.addEventListener("transitionend", done);
    box.addEventListener("transitioncancel", done);
    return false;
  };

  //: **When the figures blink.** One clock for every layered figure on the
  //: page: every 3.4 to 7.6 seconds each one that is on screen, has its eyes
  //: open and may move blinks once, now and then twice; a drowsy or groggy companion
  //: blinks slowly and stays shut a moment. Avatar animation Off, the app's
  //: Reduced motion or the system's (unless the companion is set to Always)
  //: and a hidden tab hold the eyes still: no idle loop runs there.
  //: `atlasState` (the blink's timer, the rig's trace, the act's ease) is
  //: atlas.js's: the boot's `setAtlasMood` writes it before this file loads.
  const atlasBlinkOpen = new Map();
  function atlasBlinkMay(box) {
    const root = document.documentElement;
    if (!box.isConnected || box.classList.contains("atl-off") || root.hasAttribute("data-atlas-hidden")) return false;
    //: The same motion settings every Atlas loop answers to (`atlasMotionOK`).
    if (!atlasMotionOK(box)) return false;
    const lids = box.querySelector(".atl-layer-lids:not(.atl-layer-lidf)");
    const buddy = box.closest("#nm-buddy");
    if (!lids || box.querySelector(".atl-blinking, .atl-blinking-slow") || box.hasAttribute("data-atl-moving") || buddy?.classList.contains("nmb-act-hide")) return false;
    //: Not while the page scrolls under the companion (`atlasRigFrame.held`): the lids are SVG layers, a blink is main-thread frames.
    if (buddy && atlasRigFrame.held) return false;
    //: Not behind a modal (INBOX 1587): unseen, and the read below settled the
    //: open overlay (237ms at 4x CPU with Settings open).
    if (buddy && nameMarkBuddyBehindCover()) return false;
    //: A closed-eye mood, or an act that moves the head, sets the layer's
    //: scale to 0 (the CSS): nothing to blink. Read once per mood and set
    //: of classes, not every blink (each read makes the page restyle).
    const key = `${box.dataset.atlasLook}|${box.dataset.atlasMood}|${buddy?.className || ""}`;
    if (!atlasBlinkOpen.has(key)) atlasBlinkOpen.set(key, getComputedStyle(lids).scale !== "0");
    return atlasBlinkOpen.get(key);
  }
  //: **No blink while a key is going down** (L-ui-modernisation-397: a keypress in the Ask box took 328ms at 4x, 204 of it one
  //: style recalc that `atlasBlinkMay`'s `getComputedStyle` read paid for early, inside the blink's timer, on the page the key
  //: had just dirtied). A blink a moment late is not seen; the next tick finds the page drawn.
  //: **Parked while hidden or typing** (L-general-1103): a hidden page runs no blink (a listener below restarts it), a blink asked for mid-typing waits once for the quiet.
  const ATLAS_BLINK_TYPING_MS = 2500;
  atlasBlink.typing = () => typeof nmb === "object" && Date.now() - (nmb.keyAt || 0) < ATLAS_BLINK_TYPING_MS; // keys going down; a property (name cap)
  function atlasBlinkTick() {
    atlasState.blinkTimer = 0;
    if (document.hidden) return;
    if (atlasBlink.typing()) return void (atlasState.blinkTimer = setTimeout(atlasBlinkTick, ATLAS_BLINK_TYPING_MS - (Date.now() - nmb.keyAt) + 16));
    //: **Nor while a page is arriving** (L-general-1110: `atlasBlink.settling`'s `getAnimations` and `atlasBlinkMay`'s style read paid
    //: a flipped tab's or Settings' restyle inside this timer, 12.8ms median and 23 max at 4x): the next tick finds it drawn.
    const arriving = (globalThis.uiSettlingUntil || 0) - performance.now();
    if (arriving > 0) return void (atlasState.blinkTimer = setTimeout(atlasBlinkTick, arriving + 16));
    const boxes = [...document.querySelectorAll(".atl-figure-box")];
    for (const box of boxes) {
      if (!atlasBlinkMay(box)) continue;
      if (box.closest(".nmb-drowsy, .nmb-groggy")) atlasBlink(box, true);
      else {
        atlasBlink(box);
        if (Math.random() < 0.15) setTimeout(() => atlasBlinkMay(box) && atlasBlink(box), 420);
      }
    }
    //: The gap's spread is the mood's and the tiredness's (`atlasBlink.vitals`): sleepy, more often; curious or startled, a held gaze.
    const box = boxes[0];
    const gap = box ? atlasBlink.vitals(box.closest(".nmb-drowsy, .nmb-groggy") ? "sleepy" : box.dataset.atlasMood).gap : 1;
    //: The desk window at rest blinks a third as often (L744: three blinks in 10 s were most of its idle cost, 1.7% of a core).
    const rest = typeof atlasTailCalm === "function" && document.body.classList.contains("desk-page") && performance.now() - atlasTailCalm.rest.at > atlasTailCalm.rest.after ? 3 : 1;
    if (boxes.length) atlasState.blinkTimer = setTimeout(atlasBlinkTick, 3400 * rest + Math.random() * rest * 4200 * gap);
  }
  //: **The body's rhythms, one table for both companions** (INBOX 1719 b): `vitals` in companion-catalogue.json, which
  //: the desk reads too (`src/tessellate/core/overlay/vitals.py`). For a mood (the figure's, mapped to the catalogue's),
  //: a tiredness 0 to 1 and the ms since it last exerted itself: the blink's gap and length scales and the breath's period
  //: scale (under 1 quicker). The table comes with the catalogue (`nmb.cat`); until then every scale is 1.
  atlasBlink.vitals = (mood, tired = 0, since = Infinity) => {
    const v = typeof nmb !== "undefined" ? nmb.cat?.state.doc?.vitals : null;
    const m = atlasBlink.moods[mood] || mood || "content";
    const b = v?.blink;
    let [gap, len] = b?.mood?.[m] || [1, 1];
    const k = b?.tired ? Math.max(0, Math.min(1, (tired - b.tired_from) / (1 - b.tired_from))) : 0;
    if (k) [gap, len] = [gap * (1 + (b.tired[0] - 1) * k), len * (1 + (b.tired[1] - 1) * k)];
    const br = v?.breath;
    const out = br ? br.exert * 0.5 ** (Math.max(0, since) / 1000 / br.half_s) : 0;
    return { gap, len, breath: br ? (br.mood?.[m] ?? 1) / (1 + out) : 1 };
  };
  atlasBlink.moods = {
    calm: "content", delighted: "happy", laughing: "happy", love: "happy", smirk: "happy", thinking: "focus", determined: "focus",
    confused: "curious", surprised: "startled", worried: "startled", miffed: "startled", sad: "bored", shy: "content",
    focused: "focus", grateful: "content", awed: "startled", cosy: "content", playful: "happy",
  };
  //: **Eyes are never quite still in a held gaze** (INBOX 1719 b): while the companion attends to a point, every 0.6 to 1.8 s
  //: the irises take one small step off the held look (`ATLAS_SACCADE` of a look unit across, less up and down; the CSS
  //: eases it) and the next aim writes the look back. Armed by `nameMarkBuddyAim`, it re-arms itself only while the look
  //: is held (`nmb-attend`), so at rest no timer runs. A function property: the shared scope has a cap on names.
  atlasBlink.saccade = () => {
    const s = atlasBlink.saccade;
    if (s.timer) return;
    s.timer = setTimeout(() => {
      s.timer = 0;
      if (s.step()) s();
    }, 600 + Math.random() * 1200);
  };
  //: One step; true while the look is still held. `r` is the two random draws (a fixed pair in a test).
  atlasBlink.saccade.step = (r = [Math.random(), Math.random()]) => {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy?.classList.contains("nmb-attend")) return false;
    //: And not at rest: the held look is kept, the irises stop stepping until the next input (`atlasTailCalm.rest`).
    if (globalThis.atlasTailCalm?.rest.on) return false;
    const box = buddy.querySelector(".atl-figure-box");
    //: Nor behind a dialog: drawn at opacity 0, its eyes stepped 3 times a second there (AT, L675).
    //: Held while the page scrolls (`atlasRigFrame.held`): the gaze keeps its look, the next step comes after.
    if (document.hidden || atlasBlink.typing()) return false;
    if (!box || !atlasMotionOK(box) || buddy.classList.contains("nm-buddy-dragging") || nameMarkBuddyBehindCover() || atlasRigFrame.held) return true;
    const ex = (nmb.ex || 0) + (r[0] - 0.5) * 0.5;
    const ey = (nmb.ey || 0) + (r[1] - 0.5) * 0.36;
    const irises = buddy.querySelectorAll(".nm-atlas .atl-iris");
    for (const iris of irises) {
      iris.style.setProperty("--nmb-ex", ex.toFixed(2));
      iris.style.setProperty("--nmb-ey", ey.toFixed(2));
    }
    //: Its transitions are found after the frame's layout (`nmb.afterLayout`, L-ui-modernisation-367): asked here, right
    //: after the writes above, `getAnimations` settled them and the page's pending layout (6 ms forced at 4x on a move).
    const later = typeof nmb === "object" && nmb.afterLayout;
    later ? later(() => atlasBlink.saccade.hold(irises)) : atlasBlink.saccade.hold(irises);
    return true;
  };
  //: **On the companion the step is eased with the dress's tick** (L-ui-modernisation-201): the iris is an SVG group, so
  //: its 180 ms `translate` transition ran on the main thread at 60 fps, about 11 frames a second of a held gaze (traced).
  //: While the morph ticks (`atlasRigLower.morph.run`, 100 ms, a frame of its own anyway: `pace(true)`) the step's
  //: transition is held as it starts and set to its own time on each tick, so it lands on time and adds one frame, not
  //: eleven; when the morph stops (`pace(false)`) a held one runs on from its own start. The step is under a pixel on screen.
  atlasBlink.saccade.held = [];
  atlasBlink.saccade.paced = false;
  atlasBlink.saccade.hold = (irises) => {
    const s = atlasBlink.saccade;
    if (!s.paced) return;
    const t0 = document.timeline.currentTime;
    for (const iris of irises) {
      for (const a of iris.getAnimations()) {
        if (a.transitionProperty !== "translate" || a.playState !== "running") continue;
        a.pause();
        s.held.push([a, t0]);
      }
    }
  };
  //: The held ones are asked after the frame's layout too: `playState` and the timing of a CSS transition settle
  //: the page's style first, and the morph's frame had just written (14 ms forced at 4x, L-ui-modernisation-367).
  atlasBlink.saccade.pace = (on) => {
    const s = atlasBlink.saccade;
    s.paced = on;
    if (!s.held.length) return;
    const run = () => {
      const now = document.timeline.currentTime;
      //: One replaced by a newer look is idle and dropped; a finished one has ended (its `transitionend` fires).
      s.held = s.held.filter(([a, t0]) => {
        if (a.playState !== "paused") return false;
        if (!on) {
          a.startTime = t0;
          return false;
        }
        if (now - t0 >= a.effect.getComputedTiming().endTime) {
          a.finish();
          return false;
        }
        a.currentTime = now - t0;
        return true;
      });
    };
    const later = typeof nmb === "object" && nmb.afterLayout;
    later ? later(run) : run();
  };
  function atlasBlinkStart() {
    if (!atlasState.blinkTimer) atlasState.blinkTimer = setTimeout(atlasBlinkTick, 1800);
    //: The small behaviours are a file of their own (atlas-micro.js), fetched once.
    if (typeof atlasMicroStart === "function") atlasMicroStart();
    else if (!atlasState.microLoad) atlasState.microLoad = lazyScript("/js/atlas-micro.js").then((ok) => ok && atlasMicroStart());
  }//: **The rig: limbs that move like limbs** (INBOX 554, 564; the owner: "fix
  //: how the arms connect to the atlas bodies and how they are used in
  //: transitions between places and positions ... animate everything to be
  //: smooth and boilogically lifelike", "dynamic and organic movement ...
  //: like an azur lane character"). Each arm of a layered figure is a chain:
  //: shoulder (its group's turn), elbow and wrist (`atlasArmPath`). Where an
  //: arm should be is still the CSS's, every pose, act and mood rule and
  //: every gesture as written, read off the arm's probe (`atl-arm-probe`);
  //: the rig gets it there:
  //: - each joint follows its target on a damped spring whose time is the
  //:   move's size, 250ms for a nudge to 500ms for a half turn, so a move
  //:   eases in and out and a target that moves mid-way is joined smoothly,
  //:   never a jump; a move of over 40 degrees first draws back a little
  //:   (anticipation) and settles past its mark (follow-through);
  //: - the body leads and the limbs follow: the shoulder answers 30ms after
  //:   the pose changes, the elbow 80ms, the wrist 130ms, and the hand
  //:   trails a fast swing (overlapping action);
  //: - gestures are joint targets: a wave lifts the forearm, pointing and
  //:   reaching straighten the arm, an arm brought across the body folds at
  //:   the elbow, a lifted arm bends a little; the elbow keeps to 0 to 135
  //:   degrees, the wrist to 35 either way;
  //: - while it travels the arms swing in counter-phase, the elbows easing
  //:   on the back swing;
  //: - the head steadies itself through a change of pose: it lags the body
  //:   by a spring and catches up (`atl-head-lag`).
  //: It runs only while something is moving (a pose or mood change, a
  //: gesture, a walk) and stops when every joint has settled, so a figure at
  //: rest costs nothing. With motion off or reduced it sets each pose at
  //: once, in one frame.
  const ATLAS_RIG_DELAY = { sh: 30, el: 80, wr: 130 };
  const ATLAS_RIG_ZETA = { sh: 0.8, el: 0.74, wr: 0.62, sy: 0.9 };
  function atlasLowerState(buddy, box) {
    const has = (c) => !!buddy && buddy.classList.contains(c);
    const pose = buddy?.dataset.pose || "";
    const mood = box.dataset.atlasMood || "calm";
    if (has("nmb-act-startle") || mood === "surprised") return "startle";
    if (/^(lie|curl)/.test(pose) || has("nmb-sleep") || has("nmb-act-nap") || has("nmb-act-lie") || has("nmb-act-blanket")) return "lie";
    if (has("nmb-falling")) return "fall";
    //: Held up by a hand it hangs from the grip, not a walk's lean into its travel (L-ui-modernisation-170: the walk's rows
    //: shear the lower body 6 degrees off the torso, past the join's 4, and the desk's held frame baked it).
    if (has("nm-buddy-dragging")) return "hang";
    if (has("nmb-walking") || buddy?.dataset.travel) return "walk";
    const posed = atlasLowerState.acts.find((act) => has(`nmb-act-${act}`)) || (pose === "hang" ? "hang" : "");
    if (posed) return posed;
    if (pose === "lean") return "lean";
    if (pose === "sit" || has("nmb-act-chair") || has("nmb-act-beanbag") || has("nmb-act-meditate")) return "sit";
    if (["wave", "map", "shrug", "bell", "lantern", "carry", "juggle", "scratch", "facepalm", "cheer"].some((a) => has(`nmb-act-${a}`))) return "gesture";
    if (has("nmb-think") || mood === "thinking" || mood === "determined") return "think";
    if (["happy", "delighted", "laughing", "love", "proud"].includes(mood)) return "happy";
    if (["sad", "sleepy", "worried"].includes(mood) || has("nmb-drowsy")) return "sad";
    //: A float (L173) is its own lower body: a longer, narrower trail than the standing idle, after every mood and act.
    return pose === "float" ? "float" : "idle";
  }
  //: The acts that pose the lower body of their own (INBOX 1681, avatars.js, after `NMB_ATLAS_ACTS`); a hang does too, climbing or not (a property, not a global: `tests/test_global_scope_ratchet.py`).
  atlasLowerState.acts = ["crouch", "lounge", "glide", "drift", "dangle", "kick", "swing", "sloth"];
  //: **Away is off** (audit AI1, 2026-10-31: the companion faded out on every
  //: tab but the one it lives on kept about 65 animations running, 540 ms of
  //: main thread per 5 s at 4x CPU): a companion that is away (`nmb-away`,
  //: opacity 0 and hidden) is not drawn, so nothing of it may move. Every loop
  //: that asks this question rests; the class change wakes the rig and the
  //: tail (`atlasRigWake`), so they resume the frame it comes back.
  function atlasMotionOK(box) {
    const root = document.documentElement;
    if (root.dataset.avatarMotion === "off" || box.dataset.still) return false; // `data-still`: a picture of it (screensaver.js)
    if (box.closest("#nm-buddy")?.classList.contains("nmb-away")) return false;
    //: One dataset read per frame of the tail loop; a query made anew each frame was 43ms of 1.3s of Atlas idle script.
    const reduced = root.dataset.motion === "reduced";
    return !reduced || (root.dataset.buddyMotion === "full" && !!box.closest("#nm-buddy"));
  }
  function atlasRigAttach(box) {
    const spec = ATLAS_LOOKS[box.dataset.atlasLook];
    const body = box.querySelector(".atl-layer-body");
    if (!spec?.armRig || !body || box.atlasRig) return;
    const joint = () => ({ x: 0, v: 0, w: 14, t: null });
    const rig = { box, body, look: box.dataset.atlasLook, arms: [], raf: 0, at: 0, still: 0, host: null, observer: null, pose: body.querySelector(".atl-pose"), heads: [...box.querySelectorAll(".atl-head-lag")], lag: { x: 0, v: 0, w: 9, t: null }, fresh: true };
    for (const side of ["l", "r"]) {
      const groups = [...body.querySelectorAll(`.nmb-arm-${side}:not(.atl-arm-probe)`)];
      for (const g of groups) {
        g.classList.add("atl-rigged");
        g.style.setProperty("rotate", "none", "important");
      }
      rig.arms.push({
        side,
        //: Inward (toward the body) is clockwise on screen for the right arm.
        sgn: side === "r" ? 1 : -1,
        probe: body.querySelector(`.atl-arm-probe.nmb-arm-${side}`),
        hold: body.querySelector(`.nmb-hold-${side}`),
        groups,
        paths: [...body.querySelectorAll(`.nmb-arm-${side}.atl-rigged > path`)],
        hand: body.querySelector(`.nmb-arm-${side}.atl-rigged > .atl-hand`),
        geo: spec.armRig[side],
        //: A mood's own arm shape (`atlasPoseArms`), or null; `on` is the one drawn.
        pose: atlasPoseGeo(spec.armRig[side], box.dataset.atlasMood, side),
        on: spec.armRig[side],
        //: The acts whose arms are a shape, not a turn: hands at the hips, clasped, to the heart, to the ear, at the middle.
        acts: Object.fromEntries(Object.entries(atlasRigFrame.actShapes).map(([act, like]) => [act, atlasPoseGeo(spec.armRig[side], like, side)])),
        //: The acts whose hand has to arrive somewhere, each side's own end of the reach, and how far along it is.
        ends: Object.fromEntries(Object.entries(atlasRigFrame.reaches).map(([act, [like]]) => [act, atlasPoseGeo(spec.armRig[side], like, side)])),
        j: { sh: joint(), el: joint(), wr: joint(), sy: { x: 1, v: 0, w: 14, t: null } },
        hist: [],
        drawn: [0, 0],
        shown: "",
        antic: null,
        cloneHands: [],
        //: What animates on the probe, kept by its events (`atlasProbeWatch`).
        running: new Set(),
      });
      atlasProbeWatch(rig.arms[rig.arms.length - 1]);
    }
    box.atlasRig = rig;
    atlasRigWake(box);
  }
  //: **Whether the probe animates, from its events, not a scan** (audit HR1,
  //: 2026-10-31: `getAnimations()` per arm per frame was 25 to 190 ms in a
  //: 5 s agent turn, each call settling style for a page running 65
  //: animations). The probe's gestures are CSS animations, so their names come
  //: and go with `animationstart`, `animationend` and `animationcancel`; the
  //: list is read once at the rig's first look, to seed the set.
  function atlasProbeWatch(arm) {
    if (!arm.probe) return;
    const mark = (add) => (e) => {
      if (e.target === arm.probe) arm.running[add ? "add" : "delete"](e.animationName);
    };
    arm.probe.addEventListener("animationstart", mark(true));
    for (const type of ["animationend", "animationcancel"]) arm.probe.addEventListener(type, mark(false));
  }
  //: The list is read once, at the rig's first look (`atlasRigFrame`), not when it attaches (INBOX 1741, `atlas-motion.js
  //: after 13ms`): `getAnimations()` settles the page's style first, and the attach ran in the task that had just appended
  //: the figure (17ms of it at 4x CPU, for each figure). The first look comes after a frame has drawn, from a clean style.
  atlasProbeWatch.seed = (arm) => {
    if (arm.probe) for (const a of arm.probe.getAnimations()) if (a.animationName) arm.running.add(a.animationName);
  };
  //: Where the CSS has the arm: the probe's turn (its transform's and any
  //: gesture's `rotate`) and its vertical scale (a meditating arm's).
  function atlasRigRead(arm) {
    const cs = getComputedStyle(arm.probe);
    let ang = 0;
    let sy = 1;
    const m = /matrix\(([^)]+)\)/.exec(cs.transform);
    if (m) {
      const [a, b, c, d] = m[1].split(",").map(Number);
      ang = (Math.atan2(b, a) * 180) / Math.PI;
      sy = (a * d - b * c) / (Math.hypot(a, b) || 1);
    }
    const r = parseFloat(cs.rotate);
    if (Number.isFinite(r)) ang += r;
    //: The raised arms of a hang, a carry or a cheer are their own drawing
    //: (`nmb-hold`), crossfaded with these; as this arm fades out it rises
    //: toward the held one's line, so the swap reads as one arm lifting.
    if (+cs.opacity < 0.5 && arm.hold && +getComputedStyle(arm.hold).opacity > 0.5) ang = -158 * arm.sgn;
    return { ang, sy };
  }
  //: **A raised forearm lifts, it never droops** (the owner, 2026-10-11:
  //: clicked, "its arms ... just start rising ... and it stays bent
  //: downwards, then falls again"). The bend is a turn about the elbow, and
  //: with the upper arm out level the old inward turn (the same way as a
  //: hanging arm's) pointed the forearm at the floor: clickarm.js measured
  //: a wave's hand 7 to 15 units below the shoulder at its height. Raised
  //: out, the forearm now turns up towards the head (a negative bend, down
  //: to `ATLAS_EL_UP`), most for a wave, a little for any lifted arm.
  const ATLAS_EL_UP = -70;
  //: **The bend reads the arm as it is drawn** (INBOX 1402, the owner: "arm
  //: positioning" like "a grumpy gangster"). The shoulder's target is
  //: unwound (`atlasRigFrame`, so a turn past 180 never spins the long way),
  //: and after a few big moves hers sat a whole turn round, -360 to -435
  //: degrees for an arm hanging at 0 to -75; read raw here, that raise
  //: folded the elbow its full 80 degrees, so her left forearm lay across
  //: her body in 14 of 15 moods (atlasrest1402.js, moods). The raise is
  //: taken in -180 to 180 first (180 itself kept: an arm straight up).
  function atlasRigGesture(arm, raise, buddy) {
    raise = 180 - ((((180 - raise) % 360) + 360) % 360);
    const has = (c) => !!buddy && buddy.classList.contains(c);
    //: The turn of the bend goes over from in to up between 20 and 70
    //: degrees of raise, smoothly, so no target jumps on the way up.
    const up = 1 - 2 * Math.max(0, Math.min(1, (raise - 20) / 50));
    let el = raise < -8 ? Math.min(80, 0.9 * (-raise - 8)) : 14 * up * Math.sin((Math.min(raise, 180) * Math.PI) / 180);
    let wr = 0;
    //: A wave holds the forearm about upright whatever the upper arm does
    //: (his swings to 102 degrees, hers to 146), never over the head.
    if (arm.side === "r" && has("nmb-act-wave")) [el, wr] = [-Math.max(10, Math.min(60, 175 - raise)), -12];
    else if (arm.side === "r" && (has("nmb-act-bell") || has("nmb-act-lantern") || has("nmb-act-carry"))) [el, wr] = [-8, 0];
    return [Math.max(ATLAS_EL_UP, Math.min(135, el)), wr];
  }
  //: A damped spring toward `target`; a jump in the target sets its time.
  //: **No joint turns faster than `ATLAS_RIG_MAX_SPEED`** (INBOX 669, the
  //: owner: "atlas's arm movements are jerky and not smooth"). The spring's
  //: time is a quarter to half a second whatever the move's size, so a
  //: hundred-degree raise peaked at 9 degrees a frame and a wave's turn
  //: back at 20 (atlas669-clicks.js), which at the large view's 2.2 times
  //: reads as a jump, not a swing. Capped at 200 degrees a second, under 4
  //: a frame at 60 a second: a small move keeps its spring, a big one
  //: cruises and settles, and a wave's swings (about 150 at their fastest)
  //: are untouched.
  const ATLAS_RIG_MAX_SPEED = 200;
  //: **A big move leaves rest on a ramp, not at the cap** (companionblend.js, the stretch cut: an arm held at 158
  //: degrees went from still to the 200 a second cap in one 4ms step, 2px of the drawn arm in one frame against 0.7
  //: while the act ran). A jump over 40 degrees lifts the cap from the speed the joint already had to
  //: `ATLAS_RIG_MAX_SPEED` over `ATLAS_RIG_RAMP` seconds; a joint already moving fast (a wave's swing) keeps its speed.
  const ATLAS_RIG_RAMP = 0.3;
  function atlasRigSpring(j, target, dt, zeta) {
    if (j.t === null) j.t = target;
    const jump = Math.abs(target - j.t);
    if (jump > 3) j.w = 5 / Math.min(0.5, 0.25 + (0.25 * jump) / 120);
    if (jump > 40) [j.lim0, j.age] = [Math.abs(j.v), 0];
    j.t = target;
    const n = Math.max(1, Math.ceil(dt / 0.004));
    const h = dt / n;
    for (let i = 0; i < n; i += 1) {
      j.v += (j.w * j.w * (target - j.x) - 2 * zeta * j.w * j.v) * h;
      j.age = (j.age ?? ATLAS_RIG_RAMP) + h;
      const lim = j.age >= ATLAS_RIG_RAMP ? ATLAS_RIG_MAX_SPEED : Math.max(j.lim0, (ATLAS_RIG_MAX_SPEED * j.age) / ATLAS_RIG_RAMP);
      j.v = Math.max(-lim, Math.min(lim, j.v));
      j.x += j.v * h;
    }
  }
  //: **A wake reads the page one frame later** (the lag log, a tab click:
  //: `atlasRigWake 33ms (forced layout 32ms)`, 108ms at 4x CPU). A wake lands
  //: in the click or the observer's microtask, with the arriving page's class
  //: flips still unsettled; the frame it asked for runs before that frame's
  //: style pass, so its first read of the arm, the lids or a prop's opacity
  //: settled the whole page, forced. The next frame's callback follows the
  //: frame that settled it: the same read, a clean style. One frame (16ms) late.
  function atlasRigWake(host) {
    const box = host?.classList?.contains("atl-figure-box") ? host : host?.querySelector?.(".atl-figure-box");
    const rig = box?.atlasRig;
    //: The tail (`atlasTailFrame`) wakes with it: back on screen, a new
    //: state, a figure just put on the page.
    atlasTailWake(box);
    //: A figure waiting for its companion to show (`atlasWhenShown`) looks again.
    if (box?.atlasShow) atlasRigWake.after(box.atlasShow, 3);
    //: A wake is a change of what the CSS has the figure do (a class, a pose,
    //: a mood, a gesture): the rig and the props read the page's style again
    //: (`atlasRigFrame`, `atlasPropsFrame`) and hold what they read otherwise.
    if (box) box.atlasDirtyAt = performance.now();
    if (!rig) return;
    rig.dirty = true;
    //: The hold's quarter second counts from this wake: a change can land on the probe frames later (a stretch's
    //: held arms crossfade in over 0.18s), and a hold carried from the last rest stopped at the first look.
    rig.heldAt = 0;
    if (!rig.observer && typeof MutationObserver === "function" && box.isConnected) {
      rig.host = box.closest("#nm-buddy") || box;
      //: A class record whose value is what it was (a `classList.add` of a class already
      //: there) changed nothing the CSS can show, so it does not wake the rig (DX1).
      //: One observer per figure, shared: the flat picture (atlas-life.js `atlasTailCalm.flat`) adds the companion's
      //: subtree and the root to it while it watches (`atlasRigWake.share`), so the rig reads only its own records.
      rig.observer = new MutationObserver((rig.onRecords = (all) => {
        globalThis.atlasTailCalm?.flat?.take(all);
        const records = rig.shared ? all.filter((r) => r.type === "attributes" && rig.targets.has(r.target) && attributes.attributeFilter.includes(r.attributeName)) : all;
        //: A blink's class (`atl-blinking`, on the lids' layers) and the mood's easing class (`atl-easing`) move no arm: it does not wake the rig either (a read each time, 6ms at 4x).
        const plain = (v) => String(v || "").replace(/\batl-(?:blinking|easing)\b/g, "").replace(/\s+/g, " ").trim();
        //: A mood alone moves no arm but one: a seated feminine figure's right forearm leans when sleepy (07-whiteboard-misc.css). Every
        //: other mood write wakes the lower body only (`atlasTailWake`), not the arm frame loop: an idle expression every 12 s woke
        //: that loop for 10 to 20 frames and doubled the style recalcs (L-ui-modernisation-217, idle 100 to 275 ms/s against 63 to 101 without).
        const armsFollowMood = rig.host?.dataset?.pose === "sit" && box.dataset.atlasLook === "feminine";
        const moves = (r) => (r.attributeName === "data-atlas-mood" ? armsFollowMood : r.attributeName !== "class" || plain(r.oldValue) !== plain(r.target.getAttribute("class")));
        if (records.some(moves)) atlasRigWake(box);
        else if (records.some((r) => r.attributeName === "data-atlas-mood")) atlasTailWake(box);
      }));
      const attributes = { attributes: true, attributeOldValue: true, attributeFilter: ["class", "data-pose", "data-atlas-variant", "data-atlas-mood", "data-travel", "data-side"] };
      rig.attrs = attributes;
      rig.targets = new Set([rig.host, box, rig.body]);
      for (const el of rig.targets) rig.observer.observe(el, attributes);
    }
    rig.still = 0;
    //: **The first look is taken after a frame has drawn** (INBOX 1741, the owner's log: `atlas-motion.js after
    //: 13ms`, a 227ms frame; 96ms with 92 forced at 4x): with nothing read yet (`rig.reads`) the frame
    //: callback reads every arm's box before the frame's own style pass, and the figure's first
    //: paint had left that to this read. A timer after the frame finds the page clean.
    if (!rig.raf) rig.raf = (rig.reads ? atlasRigWake.after : atlasRigWake.afterPaint)((now) => atlasRigFrame(rig, now), 2);
    //: The look follows the frame that settled the page (`atlasRigLook`), never in the wake's own task.
    if (!rig.looking && rig.reads) {
      rig.looking = true;
      atlasRigWake.afterPaint(() => atlasRigWake.look(rig), 2);
    }
  }
  //: The only place a skipped or settled frame is asked for: `callback` after `frames` frames (2: after the one that draws the page).
  atlasRigWake.after = (callback, frames) => requestAnimationFrame((t) => (frames > 1 ? atlasRigWake.after(callback, frames - 1) : callback(t)));
  //: `callback` in the task after the `frames`th frame has drawn: its reads find the style settled.
  //: Returns 1, a truthy token like a frame id (`rig.raf` is only ever tested and zeroed).
  atlasRigWake.afterPaint = (callback, frames) => {
    //: After that frame's own layout where the companion's hook is (`nmb.afterLayout`, L-ui-modernisation-367): a timer
    //: after the frame read whatever the page had written since, and laid it out. The desk page has a timer.
    const later = (typeof nmb === "object" && nmb.afterLayout) || setTimeout;
    atlasRigWake.after(() => later(function atlasRigWakeFirstLook() { callback(performance.now()); }, 0), frames);
    return 1;
  };
  //: **Where the CSS has the figure, read in a task after a drawn frame** (INBOX 1766; it was the top of
  //: `atlasRigFrame`). Every read of the probes and the pose is taken here, all before any write, and
  //: only when it may have changed: what they show changes with a class, a pose or a mood, which wakes
  //: the rig (`rig.dirty`), or while an animation runs on an arm; once both arms and the turn have held
  //: a quarter second with none running, the rig works from what it read until the next wake (B87a: a
  //: carried Atlas at 4x CPU was 254 forced restyles and layouts in 1.3 s). The task runs on a clean
  //: page, so a read is a lookup, and it asks for the next look itself (33ms) while the rig is dirty.
  //: **Not the first to read a page that has just flipped** (INBOX 1560, a30v): inside `uiSettlingUntil`
  //: (a tab, a dialog arriving) a read paid the whole arriving page's restyle, 71 to 262ms at 4x. It
  //: works from what it read until the page has settled. Nor behind a dialog (INBOX 1667): the corner
  //: figure is drawn at opacity 0 under it, and its read paid for the open dialog's restyles. Nor hidden
  //: or off screen: the wake that brings it back reads again.
  atlasRigWake.look = function atlasRigLook(rig, inFrame = false) {
    rig.looking = false;
    const { box } = rig;
    if (!box.isConnected || document.hidden || box.classList.contains("atl-off")) return;
    const now = performance.now();
    const buddy = rig.host && rig.host.id === "nm-buddy" ? rig.host : null;
    if (rig.reads && (now < globalThis.uiSettlingUntil || (!!buddy && nameMarkBuddyBehindCover()))) {
      if (rig.dirty) atlasRigWake.look.soon(rig, Math.max(100, (globalThis.uiSettlingUntil || 0) - now)); //: at the settling's end, not every 100ms (L-chat-1643)
      return;
    }
    const live = atlasMotionOK(box);
    if (!rig.reads) for (const arm of rig.arms) atlasProbeWatch.seed(arm);
    const reads = rig.arms.map((arm) => ({ ...atlasRigRead(arm), anim: live && arm.running.size > 0 }));
    const turnMatrix = rig.pose && rig.heads.length ? /matrix\(([^)]+)\)/.exec(getComputedStyle(rig.pose).transform) : null;
    const was = rig.reads;
    const held = !!was && (turnMatrix?.[1] || "") === (rig.turnMatrix?.[1] || "") && reads.every((r, i) => !r.anim && Math.abs(r.ang - was[i].ang) < 0.01 && Math.abs(r.sy - was[i].sy) < 0.001);
    rig.heldAt = held ? rig.heldAt || now : 0;
    if (held && now - rig.heldAt >= 250) rig.dirty = false;
    rig.reads = reads;
    rig.turnMatrix = turnMatrix;
    //: Something to draw: the frame loop is asleep or waiting, and starts again.
    if (!held && !inFrame) {
      rig.still = 0;
      if (!rig.raf && live) rig.raf = atlasRigWake.after((t) => atlasRigFrame(rig, t), 1);
    }
    if (rig.dirty) atlasRigWake.look.soon(rig, 33);
  };
  //: The next look in `ms`, one at a time.
  atlasRigWake.look.soon = (rig, ms) => {
    if (rig.looking) return;
    rig.looking = true;
    //: Then the task after the next drawn frame: a bare timer could land after any task that dirtied the
    //: page since the draw (owner log 2026-11-30: atlasRigLook 22ms, 21 of it forced layout, after a
    //: pointerout on the dashboard's dock), and its reads paid for that task's restyle.
    setTimeout(() => atlasRigWake.afterPaint(() => atlasRigWake.look(rig), 1), ms);
  };
  //: A mood's or an act's arm shape holds only while nothing else has the arm: a turned pose, a gesture or a toss draws the rest shape.
  atlasRigFrame.shape = (arm, buddy, taken) => {
    const act = buddy && Object.keys(arm.acts || {}).find((a) => buddy.classList.contains(`nmb-act-${a}`));
    const shape = act ? arm.acts[act] : arm.pose;
    return shape && !taken && !arm.running.size ? shape : arm.geo;
  };
  atlasRigFrame.actShapes = { hips: "proud", clasp: "shy", bow: "grateful", listen: "listen", bask: "cosy" };
  //: **A hand that has to arrive** (L-general-8500, the owner: "body movements and positions"): Atlas's arm turned about its
  //: shoulder never got a cup to the mouth, a hand to the nose or a finger to the crown; it held them out beside the head.
  //: Act: [the reach's end (`ATLAS_MOOD_ARMS`), the turn at which it has arrived, whether the hand passes over the face, the left arm's own turn].
  //: The act's own keyframes stay its clock: their turn says how far along the reach is, and the drawn arm is a mix of the
  //: resting stem and the arrived one, so a sip, four bites or a scratch keep their timing and nothing jumps.
  atlasRigFrame.reaches = {
    tea: ["sip", 106, true], snack: ["sip", 108, true], scratch: ["puzzle", 118, true],
    facepalm: ["palm", 118, true], sneeze: ["achoo", 70, true], hug: ["hold", -62, false],
    rubeyes: ["rub", 90, true], dinner: ["spoon", 104, true, 40], bubbles: ["blow", 98, true], knit: ["knit", 42, false],
  };
  atlasRigFrame.reaching = (buddy) => (buddy ? Object.keys(atlasRigFrame.reaches).find((a) => buddy.classList.contains(`nmb-act-${a}`)) : null);
  atlasRigFrame.reach = (arm, buddy, dt, live) => {
    const r = (arm.reach ||= { act: null, k: 0, geo: null, at: -1 });
    const act = atlasRigFrame.reaching(buddy);
    const end = act && arm.ends?.[act];
    if (end) r.act = act;
    r.on = !!end;
    const [, full, , left = full] = atlasRigFrame.reaches[act] || [];
    const turned = end ? (-arm.j.sh.x * arm.sgn) / (arm.side === "l" ? left : full) : 0;
    const to = Math.max(0, Math.min(1, (turned - 0.15) / 0.8));
    //: Another act taking the arm lets the hand go over a fifth of a second, wherever it had got to.
    const step = live ? dt / 0.2 : 1;
    r.k += Math.max(-step, Math.min(step, to - r.k));
    r.moving = live && Math.abs(to - r.k) > 0.002;
    if (r.k && r.at !== r.k + r.act) [r.geo, r.at] = [atlasPoseGeo.mix(arm.geo, arm.ends[r.act], r.k), r.k + r.act];
    return r.k;
  };
  //: Where the joints leave the arm once its reach has had its share: the turn, the two bends and the stem to draw.
  //: What a reaching hand holds is kept level: its own turn (the CSS's) answers the act's keyframes, which run ahead of
  //: the springy arm, so a spoon swung out sideways on its way up. The hand's group makes up exactly that difference.
  atlasRigFrame.settle = (arm, buddy, { dt, live, toss, ang, turned }) => {
    const k = atlasRigFrame.reach(arm, toss ? null : buddy, dt, live);
    const [sh, bend, wrist] = [arm.j.sh.x * (1 - k), arm.j.el.x * arm.sgn * (1 - k), arm.j.wr.x * arm.sgn * (1 - k)];
    arm.reach.spin = arm.reach.on ? ang - sh - bend - wrist : 0;
    return { sh, bend, wrist, geo: k ? arm.reach.geo : atlasRigFrame.shape(arm, buddy, toss || turned), moving: arm.reach.moving };
  };
  //: The arms drawn again over the face: both to hide the eyes, the reaching one while it is over it.
  atlasRigFrame.inFront = (rig, buddy) => {
    if (!buddy) return "";
    if (buddy.classList.contains("nmb-act-hide")) return "lr";
    const act = atlasRigFrame.reaching(buddy);
    return (act && atlasRigFrame.reaches[act][2]) || rig.arms.some((a) => a.reach?.k && atlasRigFrame.reaches[a.reach.act][2]) ? "r" : "";
  };
  //: The line round an arm in front of the face comes with the hand's arrival: on the way up the arm is
  //: foreshortened, and a full line made a loose stub of it. Not reaching (hiding its eyes), the sheet's own strength.
  atlasRigFrame.lineOf = (reach) => (reach?.on || reach?.k ? (Math.max(0, (reach.k - 0.6) / 0.4) * 0.7).toFixed(2) : "");
  //: The arm's outline and what its hand holds, written only when the bend, the wrist or the mood's shape moved.
  atlasRigFrame.outline = (arm, geo, bend, wrist, moving, live) => {
    const [was, turned, spun = 0] = arm.drawn;
    const spin = arm.reach?.spin || 0;
    if (geo === arm.on && Math.abs(spin - spun) < 0.3
      && !(Math.abs(bend - was) > 0.1 || Math.abs(wrist - turned) > 0.1 || (!moving && (bend !== was || wrist !== turned)))) return;
    const d = atlasArmPath(geo, bend, wrist);
    const line = atlasRigFrame.lineOf(arm.reach);
    for (const p of arm.lined || []) p.style.strokeOpacity = line;
    for (const p of arm.paths) {
      //: A change of shape is eased on the outline itself (browsers without an animatable `d` just show the new one).
      if (geo !== arm.on && live && !geo.mid && !arm.on?.mid) p.animate?.([{ d: `path("${p.getAttribute("d")}")` }, { d: `path("${d}")` }], { duration: 320, easing: NMB_CURVE.out });
      p.setAttribute("d", d);
    }
    arm.on = geo;
    const handT = atlasArmHand(geo, bend, wrist, arm.geo, spin);
    arm.hand?.setAttribute("transform", handT);
    for (const h of arm.cloneHands || []) h.setAttribute("transform", handT);
    arm.drawn = [bend, wrist, spin];
  };

  //: The walk's arm swing, [shoulder, elbow] offsets in degrees (L82): 1.3 strides a second, 9 masculine, 6 feminine, arms half a stride apart.
  atlasRigFrame.walkSwing = function (side, look, now) {
    const ph = (now / 1000) * 2 * Math.PI * 1.3 + (side === "r" ? 0 : Math.PI);
    const amp = look === "masculine" ? 9 : 6;
    return [amp * Math.sin(ph), amp * 0.6 * (1 + Math.sin(ph - 0.8)) * 0.5];
  };

  //: Covering its eyes (L175): the arms sit under the head's layer, so for the hide act a copy of each arm is drawn on the front layer.
  atlasRigFrame.hideHands = function (rig, on) {
    if (on === (rig.hideSides || "")) return;
    rig.hideSides = on;
    const host = rig.box.querySelector(".atl-layer-front .atl-rig");
    for (const c of rig.hideCopies || []) c.remove();
    rig.hideCopies = on && host ? [] : null;
    for (const arm of rig.arms) {
      arm.groups = arm.groups.filter((g) => g.isConnected);
      arm.paths = arm.paths.filter((q) => q.isConnected);
      for (const g of arm.groups) g.style.visibility = "";
      arm.cloneHands = [];
      arm.lined = [];
      arm.shown = "";
      arm.drawn = [1e9, 1e9];
      if (!rig.hideCopies || !on.includes(arm.side)) continue;
      for (const g of [...arm.groups]) {
        const c = g.cloneNode(true);
        for (const q of c.querySelectorAll(":scope > .atl-skin")) {
          q.setAttribute("pathLength", "100");
          arm.lined.push(q);
        }
        //: The arm under it steps aside: its held thing runs its own loop, begun earlier, and showed as a second spoon.
        g.style.visibility = "hidden";
        host.appendChild(c);
        arm.groups.push(c);
        arm.paths.push(...c.querySelectorAll(":scope > path"));
        arm.cloneHands.push(...c.querySelectorAll(":scope > .atl-hand"));
        rig.hideCopies.push(c);
      }
    }
  };

  //: The head steadies itself: the body's turn (its pose group's), lagged by a spring, less the turn itself,
  //: is how far the head is left behind. True while it is still moving.
  function atlasRigHead(rig, turnMatrix, live, now, dt) {
    let busy = false;
    if (rig.pose && rig.heads.length) {
      const m = turnMatrix;
      const turn = m ? (Math.atan2(+m[1].split(",")[1], +m[1].split(",")[0]) * 180) / Math.PI : 0;
      if (live) atlasRigSpring(rig.lag, turn, dt, 0.9);
      else Object.assign(rig.lag, { x: turn, v: 0, t: turn });
      const off = Math.max(-10, Math.min(10, rig.lag.x - turn));
      //: The hair's layer swings a third further, its follow-through.
      for (const el of rig.heads) {
        const k = el.closest(".atl-layer-hair") ? 1.3 : 1;
        const rot = Math.abs(off) > 0.05 ? `${atlasFix(off * k)}deg` : "";
        if (el.style.rotate !== rot) el.style.rotate = rot;
      }
      busy = Math.abs(off) > 0.05 || Math.abs(rig.lag.v) > 1;
      //: The lids' layer is not turned by the lag, so a blink running when the spring starts would leave the lids off the
      //: eyes (up to 7px, L-ui-modernisation-393): that blink ends where it is, the eyes open.
      if (busy) rig.box.atlasBlinkEnd?.();
      if (atlasState.rigTrace) atlasState.rigTrace.push([now, rig.look, "head", +off.toFixed(2), +turn.toFixed(2), 0]);
    }
    return busy;
  }

  //: **The figure's observer, lent** (L-ui-modernisation-251): `targets` is a list of [element, options] observed on
  //: the rig's own observer, which hands every record to the flat picture first (`rig.onRecords`). It returns the
  //: observer lent, or null when the figure has none yet. `unshare` puts the rig's own options back, so a moving
  //: figure stops feeding records once the picture no longer watches; records still queued are read first.
  atlasRigWake.share = (box, targets) => {
    const rig = box?.atlasRig;
    if (!rig?.observer) return null;
    for (const [el, options] of targets) rig.observer.observe(el, options);
    rig.shared = true;
    return rig.observer;
  };
  atlasRigWake.unshare = (box) => {
    const rig = box?.atlasRig;
    if (!rig?.shared || !rig.observer) return;
    rig.shared = false;
    const pending = rig.observer.takeRecords();
    rig.observer.disconnect();
    for (const el of rig.targets) rig.observer.observe(el, rig.attrs);
    if (pending.length) rig.onRecords(pending);
  };

  function atlasRigFrame(rig, now) {
    rig.raf = 0;
    const { box } = rig;
    if (!box.isConnected) {
      rig.observer?.disconnect();
      rig.observer = null;
      return;
    }
    //: **Nothing runs in a hidden window** (INBOX 1766): the loop stops where it stands, `dirty` for the look
    //: the return takes (`atlasHiddenSync` wakes the figure).
    if (document.hidden) {
      rig.at = 0;
      rig.dirty = true;
      return;
    }
    //: Nor while the page scrolls under the companion (`atlasTailCalm.scroll`, atlas-life.js, sets `held` and its end wakes it).
    if (atlasRigFrame.held && rig.host?.id === "nm-buddy") {
      rig.at = 0;
      rig.dirty = true;
      return;
    }
    const live = atlasMotionOK(box) && !box.classList.contains("atl-off") && !rig.fresh;
    rig.fresh = false;
    const buddy = rig.host && rig.host.id === "nm-buddy" ? rig.host : null;
    //: **The corner companion's rig runs at 30 a second, not at the screen's rate** (lag log: `atlasRigFrame 60 calls/s,
    //: 3.7ms each` on the library): each call restyles the 64 by 92 body layer, where a half-rate step is not seen. A frame
    //: under `atlasRigFrame.gapMs` from the last waits; the springs take the longer step (`dt`, capped). Carried, it follows
    //: the hand every frame; the large view too; and a fast shoulder (`rig.fast`: at 30 a second an arm lowering at 200
    //: degrees a second stepped 6.7 at a time, atlas669-clicks, L-general-89). Under a board gesture (`boardHeld`) it waits.
    if (live && buddy && ((rig.at && now - rig.at < atlasRigFrame.gapMs && !rig.fast && !buddy.classList.contains("nm-buddy-dragging")) || atlasRigFrame.boardHeld(buddy))) {
      atlasRigFrame.again(rig);
      return;
    }
    const dt = rig.at ? Math.min(0.05, (now - rig.at) / 1000) : 1 / 60;
    rig.at = now;
    atlasRigFrame.hideHands(rig, atlasRigFrame.inFront(rig, buddy));
    const walking = live && !!buddy && buddy.classList.contains("nmb-walking");
    let busy = walking;
    //: **The frame reads nothing** (INBOX 1766, the owner's lag log on a documents page with a diagram open:
    //: `atlasRigFrame 138-205ms (forced layout 136-203ms)`, 6 to 27 calls a second, 23ms growing to 130ms). A style
    //: read here landed in a frame callback, after every writer that had run since the last draw, and paid for
    //: all of it: the read of a `transform` resolves against layout. The reads live in `atlasRigLook`, a task
    //: that follows a drawn frame (clean style, so a read is a lookup); the frame works from what it took.
    //: Only the very first look, at attach, is taken here, and the wake has already put that after a paint.
    if (!rig.reads) atlasRigWake.look(rig, true);
    //: **A look that took nothing leaves nothing to draw** (INBOX 1111, `Cannot read properties of undefined (reading '0')`):
    //: the look returns unread for a figure below the fold (`atl-off`, set by the viewport observer before the first
    //: frame), and `reads[0]` threw. The class change that brings it back wakes the rig (`atlasRigWake`'s observer).
    if (!rig.reads) {
      rig.at = 0;
      rig.dirty = true;
      return;
    }
    const { reads, turnMatrix } = rig;
    const toss = atlasRigFrame.toss.state(rig, now, live, buddy);
    let fast = false;
    for (const [i, arm] of rig.arms.entries()) {
      const got = { ...reads[i] };
      //: Unwrap the angle against the last target so a turn past 180
      //: degrees does not spin the long way round.
      const prev = arm.hist.length ? arm.hist[arm.hist.length - 1][1] : got.ang;
      while (got.ang - prev > 180) got.ang -= 360;
      while (got.ang - prev < -180) got.ang += 360;
      //: Anticipation: a big new target first draws the arm back a little.
      if (live && Math.abs(got.ang - prev) > 40) arm.antic = { until: now + 90, to: arm.j.sh.x - 0.08 * (got.ang - prev) };
      arm.hist.push([now, got.ang, got.sy]);
      while (arm.hist.length > 2 && arm.hist[1][0] <= now - 200) arm.hist.shift();
      const at = (ms) => {
        for (let i = arm.hist.length - 1; i >= 0; i -= 1) if (arm.hist[i][0] <= now - ms) return arm.hist[i];
        return arm.hist[0];
      };
      const [, shT, syT] = live ? at(ATLAS_RIG_DELAY.sh) : arm.hist[arm.hist.length - 1];
      const raise = -shT * arm.sgn;
      let [elT] = atlasRigGesture(arm, live ? -at(ATLAS_RIG_DELAY.el)[1] * arm.sgn : raise, buddy);
      let [, wrT] = atlasRigGesture(arm, raise, buddy);
      let sh = shT;
      if (walking && Math.abs(((((raise + 180) % 360) + 360) % 360) - 180) < 35) {
        //: Counter-phase: the right arm forward while the left is back.
        const swing = atlasRigFrame.walkSwing(arm.side, rig.look, now);
        sh += swing[0];
        elT += swing[1];
      }
      if (toss?.hold?.[arm.side]) {
        sh = -toss.hold[arm.side] * arm.sgn;
        [elT] = atlasRigGesture(arm, toss.hold[arm.side], buddy);
      }
      if (toss?.lift) {
        sh -= toss.lift[arm.side] * arm.sgn;
        elT -= 0.5 * toss.lift[arm.side];
      }
      if (arm.antic && now < arm.antic.until) sh = arm.antic.to;
      //: The hand trails a fast swing of the arm.
      wrT = Math.max(-35, Math.min(35, wrT - 0.03 * arm.j.sh.v));
      const j = arm.j;
      if (!live) {
        for (const [k, v] of [["sh", sh], ["el", elT], ["wr", wrT], ["sy", syT]]) Object.assign(j[k], { x: v, v: 0, t: v });
      } else {
        const was = [j.sh.x, j.el.x];
        atlasRigSpring(j.sh, sh, dt, ATLAS_RIG_ZETA.sh);
        atlasRigSpring(j.el, elT, dt, ATLAS_RIG_ZETA.el);
        if (buddy && atlasRigFrame.halfStep(j.sh, was[0], dt) + atlasRigFrame.halfStep(j.el, was[1], dt)) fast = true;
        atlasRigSpring(j.wr, wrT, dt, ATLAS_RIG_ZETA.wr);
        atlasRigSpring(j.sy, syT, dt, ATLAS_RIG_ZETA.sy);
        j.el.x = Math.max(ATLAS_EL_UP, Math.min(135, j.el.x));
        j.wr.x = Math.max(-35, Math.min(35, j.wr.x));
      }
      //: Within 0.15 degrees and slower than 3 a second, a joint has
      //: arrived: it is set on its mark (a step no eye sees at this size)
      //: rather than drawn for another half second of spring tail.
      let moving = false;
      for (const k of ["sh", "el", "wr"]) if (Math.abs(j[k].x - j[k].t) > 0.15 || Math.abs(j[k].v) > 3) moving = true;
      if (!moving && live) for (const k of ["sh", "el", "wr", "sy"]) Object.assign(j[k], { x: j[k].t, v: 0 });
      if (moving) busy = true;
      if (live && (atlasRigFrame.stepBig(j.sh, ATLAS_RIG_ZETA.sh) || atlasRigFrame.stepBig(j.el, ATLAS_RIG_ZETA.el))) fast = true;
      if (live && (got.anim || (arm.antic && now < arm.antic.until))) busy = true;
      const pose = atlasRigFrame.settle(arm, buddy, { dt, live, toss, ang: got.ang, turned: Math.abs(shT) >= 8 });
      busy ||= pose.moving;
      const t = `rotate(${atlasFix(pose.sh)}deg)${Math.abs(j.sy.x - 1) > 0.002 ? ` scale(1, ${j.sy.x.toFixed(3)})` : ""}`;
      if (t !== arm.shown) {
        for (const g of arm.groups) g.style.setProperty("transform", t, "important");
        arm.shown = t;
      }
      atlasRigFrame.outline(arm, pose.geo, pose.bend, pose.wrist, moving, live);
      if (atlasState.rigTrace) atlasState.rigTrace.push([now, rig.look, arm.side, +j.sh.x.toFixed(2), +j.el.x.toFixed(2), +j.wr.x.toFixed(2)]);
    }
    rig.fast = fast;
    if (atlasRigHead(rig, turnMatrix, live, now, dt)) busy = true;
    //: The lower body's pose for the state, once atlas-life.js has given the
    //: rig its lower body (`atlasRigLowerAttach`).
    if (rig.lower) atlasRigLower(rig, now, live, buddy);
    atlasRigFrame.toss.fade(rig, !live && !!buddy && !box.classList.contains("atl-off") && document.documentElement.dataset.avatarMotion !== "off" && (buddy.classList.contains("nmb-act-juggle") || buddy.classList.contains("nmb-act-toss")));
    if (toss) {
      atlasRigFrame.toss.draw(rig, toss);
      if (toss.mode) busy = true;
    }
    box.toggleAttribute("data-atl-moving", busy);
    //: Six quiet frames in a row and it sleeps until the next change.
    rig.still = busy ? 0 : rig.still + 1;
    if (live && rig.still < 6) rig.raf = requestAnimationFrame((t) => atlasRigFrame(rig, t));
    else rig.at = 0;
  }
  atlasRigFrame.held = false;
  //: The rig's read of one arm, for the desk frame renderer (scripts/render_desk_frames.js): a property, not a global.
  atlasRigFrame.read = atlasRigRead;
  //: The shortest gap between two drawn frames of the corner companion's rig (a property, not a global: `tests/test_global_scope_ratchet.py`).
  //: **Under a board gesture it holds** (`data-board-moving`), a walk aside: a fast shoulder drew every frame of a 500-topic
  //: zoom (mapperf step 0: 44 to 60ms with Atlas, 22 to 25 without). The springs take the capped step once it stops.
  atlasRigFrame.boardHeld = (buddy) => buddy.hasAttribute?.("data-board-moving") && !buddy.classList.contains("nmb-walking");
  atlasRigFrame.gapMs = 24;
  //: **The corner rig draws every frame when its next half-rate step would be big** (L-world-class-925,
  //: atlas669-clicks acts-float-f/m: the shoulder's own turn stepped 4.7 to 6.1 degrees a drawn frame). The check
  //: was the shoulder's speed (over 120 a second), read after the step: a joint speeding up from rest crossed it
  //: inside one 33ms step, so that step was already two frames' worth (6.1 at 184 a second). It is now the next
  //: step itself, run on a copy of the spring for `gapMs * 1.4` (a skipped frame's 33ms): past `fastDeg` (degrees,
  //: under the one-frame cap's 3.3) the gap is not waited for. Shoulder and elbow, both of which move the hand.
  atlasRigFrame.fastDeg = 3;
  //: The prediction runs on the target as it stands, and the targets move (a probe's animation, the joint delays): a
  //: step it passed still came to 4.2 to 4.7 degrees. So a half-rate step (one over `gapMs`) is also held to one
  //: frame's travel at the cap, 3.3 degrees, the speed kept, and the rig draws every frame from the next one on.
  atlasRigFrame.halfStep = (j, was, dt) => {
    const most = ATLAS_RIG_MAX_SPEED / 60;
    if (dt * 1000 < atlasRigFrame.gapMs || Math.abs(j.x - was) <= most) return 0;
    j.x = was + Math.sign(j.x - was) * most;
    return 1;
  };
  atlasRigFrame.stepBig = (j, zeta) => {
    if (j.t === null) return false;
    const c = { ...j };
    atlasRigSpring(c, c.t, (atlasRigFrame.gapMs * 1.4) / 1000, zeta);
    return Math.abs(c.x - j.x) > atlasRigFrame.fastDeg;
  };
  //: The same loop's next frame, for a frame skipped under the gap (the frame's end asks for the next one itself).
  //: Under a board gesture a fifth of a second on, not every frame (L-mindmap-35: a 200-topic pan at 4x spent 42 ms asking).
  atlasRigFrame.again = (rig) => {
    rig.raf = rig.host && atlasRigFrame.boardHeld(rig.host) ? setTimeout(() => atlasRigFrame(rig, performance.now()), 200) : atlasRigWake.after((t) => atlasRigFrame(rig, t), 1);
  };
  Object.assign(window, { atlasBlink, atlasBlinkStart, atlasLowerState, atlasMotionOK, atlasRigAttach, atlasRigFrame, atlasRigWake });
})();
