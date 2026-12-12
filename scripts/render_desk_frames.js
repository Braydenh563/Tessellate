// Captures the desktop companion's overlay frames (BACKLOG 16, O2) from the live
// Atlas figure: one transparent PNG per frame and look, at device scale 2.
// `scripts/render_desk_frames.py` runs this, then crops and writes the shipped files.
//
//   BASE=http://127.0.0.1:8828 node scripts/render_desk_frames.js <out dir>
//
// The figure is cloned out of the page's own `#nm-buddy` into a bare body (the
// original lives on its own timers), every other element is hidden and the
// page background cleared, so `omitBackground` yields real alpha. Poses and
// acts are the app's own classes (frontend/js/avatars.js "What the companion
// sets on its #nm-buddy"); a running animation is frozen at a chosen moment.
const fs = require("fs");
const path = require("path");
const { boot } = require("../scratchpad/ui-sweeps/lib.js");

//: name -> { pose, classes, at } where `at` is the animation moment: seconds
//: into each running animation, or `phase` of its cycle (a walk).
const FRAMES = [
  { name: "stand", pose: "stand", classes: [] },
  { name: "blink", pose: "stand", classes: ["nmb-act-blink"], at: 0.12 },
  { name: "look", pose: "stand", classes: ["nmb-act-look"], at: 1.1 },
  //: Atlas has a wisp for a lower body: its "walk" is a float cycle, not steps.
  //: The app's own glide (`atl-glide`, 2px) and wisp sway are too small at this
  //: size, so each frame sets exaggerated transforms inline (see `floatFrame`):
  //: the body bobs 6px and leans into its travel, the tail swings about its
  //: root and the lower wisp skews, in a wave that travels down it (each part
  //: a little behind the one above). No `nmb-walking` class: its animations
  //: would otherwise be paused mid-way and fight the inline values.
  ...Array.from({ length: 12 }, (_, i) => ({ name: `walk${i}`, pose: "stand", classes: [], float: i / 12 })),
  { name: "sit", pose: "sit", classes: [] },
  { name: "sleep", pose: "sit", classes: ["nmb-sleep"], at: 1.0 },
  { name: "wave", pose: "stand", classes: ["nmb-desk-wave"], at: 0.45 },
  //: The wave's arm swing (INBOX 1696, the owner: one raised arm held still "looks liek a nazi salute"): six
  //: frames out and back about the raised arm, drawn in turn by the engine (`engine.WAVE_FPS`).
  ...[100, 112, 128, 140, 128, 112].map((deg, i) => ({ name: `wave${i}`, pose: "stand", classes: ["nmb-desk-wave"], at: 0.45, wave: deg })),
  { name: "held", pose: "stand", classes: ["nm-buddy-dragging"] },
  { name: "fall", pose: "stand", classes: ["nmb-act-startle"], at: 0.25 },
  { name: "land", pose: "stand", classes: ["nmb-act-land"], at: 0.1 },
  { name: "hop", pose: "stand", classes: ["nmb-act-hop"], at: 0.3 },
  //: The rig's own hanging pose: both arms raised to an edge above it.
  { name: "hang", pose: "hang", classes: [] },
  //: A throw's mid-spin: the startled pose turned about its middle (the rig has
  //: no tumble of its own, so this one is a transform of an existing pose).
  { name: "tumble", pose: "stand", classes: ["nmb-act-startle"], at: 0.25, spin: 115 },
  //: INBOX 1710 (W31 E2), the app's three acts the desk had no picture of: the lower wisp let down over an
  //: edge and swung (`act.dangle`, `kick0` and `kick1` for `act.kick_legs`: the hem thrown forward and back,
  //: the app's `atl-lower-flick`), and the hang with one hand let go (`act.hang_one_hand`, `nmb-act-onehand`:
  //: the far arm released and waving). `lower` is [skewX deg, scaleY, scaleX] about the hips.
  { name: "dangle", pose: "sit", classes: ["nmb-act-dangle"], at: 0.75, lower: [-8, 1.3, 0.9] },
  { name: "kick0", pose: "sit", classes: ["nmb-act-dangle"], at: 0.75, lower: [-18, 1.15, 0.88] },
  { name: "kick1", pose: "sit", classes: ["nmb-act-dangle"], at: 0.75, lower: [16, 1.15, 0.88] },
  { name: "hang_one", pose: "hang", classes: ["nmb-act-onehand"], at: 0.35, upright: true },
  //: W31 E1: the long sit with the eyes shut and the hands on the knees (`nmb-act-meditate`). Lounge and rest head
  //: stay the keyed `sit` (the rig draws them as a 2 to 7 degree lean of it: no picture of their own is worth its bytes).
  { name: "meditate", pose: "sit", classes: ["nmb-act-meditate"], at: 1.0 },
  //: L-ui-modernisation-10: the app's two other hanging tricks. `hang_sloth` is the sleeping hang (`nmb-sleep` on the hang
  //: pose: one hand let go, the lids shut, the head lolled); `hang_feet` is the flip (`nmb-act-feet` frozen at 0.5 of its
  //: 7 s, the figure turned 176 degrees about the hips so the lower body is at the edge and the head hangs).
  { name: "hang_sloth", pose: "hang", classes: ["nmb-sleep"], at: 0.5, upright: true },
  { name: "hang_feet", pose: "hang", classes: ["nmb-act-feet"], at: 0.5 },
  //: L-ui-modernisation-41: the app's side lean (`pos.lean`: the pose a figure takes against a side edge, the near arm up on it and
  //: the lower body tilted into it) is the desk's side peek; `back_float` is the third drift variant (`nmb-act-drift`, `data-variant` 2:
  //: the legs crossed, the hands behind the head) laid on its back in the air.
  { name: "lean", pose: "lean", classes: [], data: { side: "left" } },
  { name: "back_float", pose: "float", classes: ["nmb-act-drift"], data: { variant: "2" }, spin: -72 },
  //: A throw's mid-spin: the startled pose turned about its middle (the rig has no tumble of its own). The
  //: squash into #216 dropped this entry and kept its handler, so the renderer could not finish.
  { name: "tumble", pose: "stand", classes: ["nmb-act-startle"], at: 0.25, spin: 115 },
];
//: The idle cycle (`idle0` to `idle23`, engine.IDLE_FRAMES): the rig's own standing
//: motion sampled at fixed times, one full beat of the tail (`atlasTailBend` with
//: the sway act's own numbers, `atlas-life.js`) and one breath (`atlasBreathFrame`'s
//: raised cosine on the torso, plus a small rise of the whole figure so the
//: breath shows at this size), so the loop closes on itself.
const IDLE_N = 24;
FRAMES.push(...Array.from({ length: IDLE_N }, (_, i) => ({ name: `idle${i}`, pose: "stand", classes: [], idle: i / IDLE_N })));
const LOOKS = (process.env.LOOKS || "masculine,feminine").split(",");
//: The capture box around the figure, in CSS pixels: roomy, cropped later. INBOX 1663: at
//: 220 wide the feminine look's hang, hop, land, tumble and idle frames (the figure sits
//: further right in them) were cut by the clip itself and shipped with a straight edge;
//: `render_desk_frames.py` now refuses a capture that touches the clip's edge.
const BOX = { width: 400, height: 300, left: 120, top: 60 };

//: A fingerprint of the arms' drawing; the same three times running, 120 ms apart, is settled.
async function settleArms(page) {
  const sig = () => page.evaluate(() => [...document.querySelectorAll("#nm-buddy .nmb-arm-left, #nm-buddy .nmb-arm-right")].map((e) => e.outerHTML).join("|"));
  let last = await sig(), same = 0;
  for (let i = 0; i < 40 && same < 3; i++) {
    await page.waitForTimeout(120);
    const now = await sig();
    same = now === last ? same + 1 : 0;
    last = now;
  }
}

//: A screenshot that two takes agree on. The page is frozen, so a take that differs from the next
//: was caught half painted (seen: a third of a look's idle frames with half the figure missing).
async function steadyShot(page, clip) {
  let last = await page.screenshot({ omitBackground: true, clip });
  for (let i = 0; i < 8; i++) {
    await page.waitForTimeout(100);
    const now = await page.screenshot({ omitBackground: true, clip });
    //: Equal, or within 1.5% in size (a ring still turning on the page): a half-painted take is far off that.
    if (now.equals(last) || Math.abs(now.length - last.length) <= 0.015 * Math.max(now.length, last.length)) return now;
    last = now;
  }
  throw new Error("a frame never held still");
}

(async () => {
  const out = process.argv[2];
  if (!out) throw new Error("usage: node render_desk_frames.js <out dir>");
  const { browser, page } = await boot({ viewport: { width: Number(process.env.VW) || 700, height: Number(process.env.VH) || 500 }, scale: 2 });
  const report = {};
  for (const look of LOOKS) {
    await page.evaluate((l) => {
      prefs.set("avatar-buddy", "atlas");
      prefs.set("atlas-look", l);
      // "fades": the companion's own behaviours stand still (no roaming, naps or acts) while the CSS poses still run.
      prefs.set("avatar-buddy-motion", "fades");
    }, look);
    //: A reload, not a re-sync: the figure keeps the look it was drawn with.
    await page.reload({ waitUntil: "domcontentloaded" });
    await page.waitForTimeout(2500);
    await page.evaluate(() => syncNameMarkBuddy());
    await page.waitForTimeout(1500);
    const got = await page.evaluate(async (box) => {
      const real = document.getElementById("nm-buddy");
      if (!real) return { error: "no #nm-buddy" };
      const clone = real; // the live element, not a copy: its eyes and rig are driven by the page
      //: CSSOM, not a <style> element: the page's CSP refuses inline style text.
      const put = (el, props) => { for (const [k, v] of Object.entries(props)) el.style.setProperty(k, v, "important"); };
      //: Glass off (Performance mode's root attribute, docs/DESIGN.md "Turning it
      //: off"): over a desktop there is nothing to blur, so the body takes its
      //: solid fallbacks instead of translucent fills that read as a ghost.
      document.documentElement.setAttribute("data-glass", "off");
      document.documentElement.classList.add("nm-no-neb");
      //: Over a wallpaper the figure's atmosphere has nothing to sit on and reads
      //: as a pale ghost: the big aura ellipse, the orbit rings and the ground
      //: shadow are left out, and the layers that are the character itself (body,
      //: tail, face, front) are drawn at full opacity. The nebula stream (INBOX
      //: 1660, "the desktop companion is also missing the nebular stream") is
      //: captured as a second pass of each frame (`<name>.neb.png`, the class
      //: `nm-no-neb` off); `render_desk_frames.py` lifts it into the shipped frame,
      //: soft but visible, apart from the solid body.
      //: insertRule, not a <style> element: the page's CSP refuses inline style text.
      const sheet = document.styleSheets[0];
      for (const rule of [
        "html.nm-no-neb #nm-buddy :is(.atl-lw-neb, .atl-lw-neb-front, .atl-layer-neb, .atl-layer-neb-fr) { display: none !important; }",
        "#nm-buddy :is(.atl-aura, .atl-orbits, .atl-rings, .atl-ring-frame, .nmp-bubble) { display: none !important; }",
        "#nm-buddy::before, #nm-buddy::after, #nm-buddy .nm-buddy-face::before, #nm-buddy .nm-buddy-face::after { display: none !important; }",
        "#nm-buddy :is(.atl-layer-back, .atl-layer-front, .atl-layer-body, .atl-layer-tail) { opacity: 1 !important; }",
        //: The app fits its figure to the room round it (`nmb-fitting`, avatars.js) and eased it to 0.75 in about half the
        //: takes of a run (the figure box 48 by 69 for 64 by 92, the head 37 by 48 for 51 by 65): a frame shot then was a
        //: smaller figure than the rest and an idle cycle seamed on it (L150). The desk set is always the full size.
        "#nm-buddy .nm-buddy-face { scale: 1 !important; transition: none !important; }",
      ]) sheet.insertRule(rule, sheet.cssRules.length);
      put(document.documentElement, { background: "transparent" });
      put(document.body, { background: "transparent" });
      for (const el of document.body.children) put(el, { visibility: "hidden" });
      //: A mask's or clip path's content inherits `visibility` from where it is
      //: defined, not from the figure that uses it. Hiding the page left every
      //: mask and clip painting nothing (no torso below the head, the irises
      //: clipped away to blank white eyes), so they are made visible themselves.
      for (const el of document.querySelectorAll("mask, clipPath")) put(el, { visibility: "visible" });
      window.__pin = "translate(" + (box.left + 78) + "px, " + (box.top + 80) + "px)";
      put(clone, { transform: window.__pin, visibility: "visible" });
      //: Then nothing else may move it: the page's own timers write the figure's transform
      //: (home corner walks, drift) at any moment, even between the pin and the screenshot.
      const realSet = CSSStyleDeclaration.prototype.setProperty;
      window.__setProp = (el, k, v, pr) => realSet.call(el.style, k, v, pr);
      Object.defineProperty(clone.style, "transform", { get: () => window.__pin, set: () => {}, configurable: true });
      //: And its size: the page shrinks it to fit a tight perch (`spot.fit`, `--nmb-scale` 0.75), so a capture came out at
      //: 0.75 or 1 by where the page last perched it (masculine stand 139 to 192 px tall over four runs, L-ui-modernisation-57).
      realSet.call(clone.style, "--nmb-scale", "1", "important");
      clone.style.setProperty = function (k, v, pr) { if (k !== "transform" && k !== "--nmb-scale") realSet.call(this, k, v, pr); };
      clone.style.removeProperty = function (k) { return k === "transform" ? "" : CSSStyleDeclaration.prototype.removeProperty.call(this, k); };
      //: The companion in the app may be tucked behind a bar (`data-legs="peek"`
      //: clips it): keep only the gait, and set the pose per frame.
      for (const name of clone.getAttributeNames()) if (name.startsWith("data-") && !["data-gait", "data-atlas-variant"].includes(name)) clone.removeAttribute(name);
      //: The page's own placement (it re-perches the figure on a bar, sitting, legs peeking) rewrote
      //: the pose between a frame being set and shot: a third of a look's idle frames came out as a
      //: half-hidden sit (INBOX 1670: the "blinking" at 8 a second). Anything but the frame's pose is put back at once.
      window.__want = "stand";
      //: And its eyes (L-ui-modernisation-151): the pointer's aim and the saccades write the eyes' and head's offsets at any
      //: moment (one capture of a hang had the irises 0.9 px right of the other's). Both stop here; each frame clears them.
      if (typeof nameMarkBuddyAim === "function") nameMarkBuddyAim.set = () => {};
      if (typeof atlasBlink === "function" && atlasBlink.saccade) atlasBlink.saccade.step = () => false;
      //: The figure's own Web Animations (no CSS name: the micro expressions, the props' loops, a tail's settle) froze at any
      //: moment (the body 0.19 px over in one capture): each is cancelled at the freeze, and no micro expression starts.
      window.atlasMicroPlay = () => {};
      window.atlasMicroMay = () => false;
      window.__ownWaapi = (a) => !a.animationName && !a.transitionProperty && !!a.effect?.target?.closest?.("#nm-buddy");
      //: The frame's moment of an act's animation (`at` seconds in, or a share of its cycle), after its own delay.
      //: The page's own random draws from one seeded stream, started afresh in every take (L-ui-modernisation-151): two runs
      //: that agreed take to take still drew seven to eleven idle and walk frames one of two ways (4,687 to 6,301 px apart).
      window.__seed = (n) => {
        let s = n >>> 0;
        Math.random = () => {
          s = (s + 0x6d2b79f5) >>> 0;
          let t = Math.imul(s ^ (s >>> 15), s | 1);
          t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
          return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
        };
      };
      window.__seed(151);
      //: The full figure in every frame: the page's frame budget (`atlasFrameBudget`, a 3 s sample once a minute) set the lite
      //: set part-way through a run when the shots slowed it, and the frames after it drew the streams another way.
      const root = document.documentElement;
      root.removeAttribute("data-atlas-lite");
      new MutationObserver(() => root.hasAttribute("data-atlas-lite") && root.removeAttribute("data-atlas-lite")).observe(root, { attributes: true, attributeFilter: ["data-atlas-lite"] });
      //: And the pacer's beat (`nmbTempo`, avatars.js): it steps every paused act on its own clock at the manner's rate, so
      //: a feminine look's head read 1062 ms against the 1100 set and the frame took two arrangements (row 151). It holds
      //: no animations while the desk captures.
      if (typeof nmbTempo === "object") { clearTimeout(nmbTempo.timer); Object.defineProperty(nmbTempo, "anims", { get: () => [], set: () => {} }); }
      window.__actAt = (a, frame) => {
        const t = a.effect.getComputedTiming();
        const cycle = (t.duration || 0) * (String(t.direction).startsWith("alternate") ? 2 : 1);
        const start = Math.max(0, t.delay || 0);
        return frame.phase !== undefined ? cycle * frame.phase + start : frame.at * 1000 + start;
      };
      //: And its face: a page expression (hearts, a blush) came and went over four idle frames in a row.
      if (typeof setAtlasMood === "function") { setAtlasMood("calm", 0); window.setAtlasMood = () => {}; }
      //: Every other way in too (L-ui-modernisation-151: one feminine run went sleepy part-way, its whole set another pose):
      //: a mood written to the figure is written as calm, and each frame writes calm again.
      if (typeof atlasApply === "function") { const apply = atlasApply; window.__calm = () => { for (const svg of clone.querySelectorAll(".nm-atlas")) apply(svg, "calm"); }; window.atlasApply = (svg) => apply(svg, "calm"); window.__calm(); }
      //: The lower body, wisps, tail, hair and nebula take their pose's own arrangement, the same every run (L-ui-modernisation-57,
      //: UI_MODERNISATION_PLAN.md decision 7): the rig runs its still path (reduced motion's: the state's first authored row, no
      //: drift path). Live it picked a variant at random per capture and froze its drift at any moment (3,900 to 7,800 px apart
      //: below the waist between two captures of one frame). The variation inside a pose is the desk's own (`behaviour.Flow`).
      //: The arms' and the head's own loop stays shut from the pin to the shot (`__rigOpen`, L-ui-modernisation-151): a live
      //: frame after the pin, woken by the rig's next look, eased hang_one's waving arm and the look's head on in real time
      //: (five takes, five places, 348 to 706 px apart, with every read the same).
      if (typeof atlasRigFrame === "function") {
        const frameReal = atlasRigFrame;
        window.__rigOpen = true;
        window.atlasRigFrame = Object.assign((rig, now) => { if (window.__rigOpen) return frameReal(rig, now); rig.raf = 0; }, frameReal);
      }
      if (typeof atlasRigLower === "function") {
        const real = atlasRigLower;
        window.atlasRigLower = Object.assign((rig, now, live, buddy) => real(rig, now, false, buddy), real);
        const rig = [...clone.querySelectorAll("*")].map((el) => el.atlasRig).find((r) => r && r.lower);
        if (rig) { rig.lower.state = ""; rig.lower.last = {}; }
        //: And the spell's clock (`atlasRigLower.spell.of`): an idle held 24 to 32 s ripples and a sit held 40 s pools, so a
        //: run's later frames took another arrangement (idle10, 13 and 14 and walk5 to walk11 apart run to run, row 151, and the
        //: idle wrap 16 against a median step of 2). Each frame takes its state as it is entered.
        if (real.spell && real.spell.of) { const of = real.spell.of; real.spell.of = (base, _held, mood, buddy) => of(base, 0, mood, buddy); }
        //: The streams' own redraw (`atlasRigLower.morph`, INBOX 1709) bends every path from a clock that starts at random: held at
        //: the drawn shapes, or two captures of one frame differ by 1,800 to 4,400 px below the waist. The desk bends them itself.
        const m = rig && rig.lower.morph;
        if (m) { clearTimeout(m.timer); m.timer = 0; if (typeof atlasTailCalm === "function" && atlasTailCalm.rest) atlasTailCalm.rest.wake.delete(m.wake); real.morph.rest(rig.lower); }
      }
      new MutationObserver(() => {
        for (const n of ["data-perch", "data-legs", "data-side"]) if (clone.hasAttribute(n) && !(n === "data-side" && window.__keepSide)) clone.removeAttribute(n);
        if (clone.dataset.pose !== window.__want) clone.dataset.pose = window.__want;
        if (clone.dataset.atlasVariant !== "0") clone.dataset.atlasVariant = "0";
      }).observe(clone, { attributes: true, attributeFilter: ["data-pose", "data-perch", "data-legs", "data-side", "data-atlas-variant"] });
      //: The arms' hold for the mood (`data-atlas-variant`, one of three picked at random as a mood begins) is the first, every
      //: run (L-ui-modernisation-151: two captures of stand had the right arm at 16 and 52 deg).
      clone.dataset.atlasVariant = "0";
      return { look: atlasLook(), rect: JSON.stringify(clone.getBoundingClientRect()) };
    }, BOX);
    report[look] = got;
    if (got.error) throw new Error(got.error);
    fs.mkdirSync(path.join(out, look), { recursive: true });
    const shoot = async (f) => {
      await page.evaluate((frame) => {
        const b = document.getElementById("nm-buddy");
        //: Every frame from the same neutral start: the page's idle timer would
        //: otherwise make it drowsy (`data-feel`, a nightcap) part-way through.
        for (const name of b.getAttributeNames()) if (name.startsWith("data-") && !["data-gait", "data-seed", "data-atlas-variant"].includes(name)) b.removeAttribute(name);
        //: The page's blink clock closes the eyes at any moment, and the freeze below then holds that blink:
        //: a masculine `stand` shipped with shut eyes (INBOX 1696). No blink in any frame but the engine's own lids.
        if (typeof atlasState !== "undefined") { clearTimeout(atlasState.blinkTimer); atlasState.blinkTimer = 0; }
        for (const el of [b, ...b.querySelectorAll("*")]) for (const k of ["--nmb-ex", "--nmb-ey", "--nmb-hx"]) el.style.removeProperty(k);
        for (const el of b.querySelectorAll(".atl-blinking, .atl-blinking-slow")) el.classList.remove("atl-blinking", "atl-blinking-slow");
        for (const el of b.querySelectorAll(".nm-buddy-char, .atl-lw-tail, .atl-lw-lower, .nm-atlas.atl-layer-lower")) { el.style.removeProperty("transform"); el.style.removeProperty("transform-origin"); }
        //: The page's own timers write `style.transform` (a plain write replaces the important
        //: one) and walk the figure to its home corner part-way through the run: every frame
        //: pins it again, or the later poses land elsewhere and the clip cuts or misses them
        //: (INBOX 1663: the feminine hang, hop, land, tumble and idle frames shipped half drawn).
        window.__setProp(b, "transform", window.__pin, "important");
        //: The act's classes come off and back on, so its animations start afresh in every take: the same class set again
        //: kept the last take's (a look's head turned left, right and ahead in five takes, 2,195 to 3,699 px apart).
        b.className = "";
        void getComputedStyle(b).animationName;
        for (const el of b.querySelectorAll("*")) void getComputedStyle(el).animationName;
        b.className = frame.classes.join(" ");
        window.__want = frame.pose;
        window.__keepSide = Boolean(frame.data && frame.data.side);
        b.dataset.pose = frame.pose;
        //: Extra `data-` attributes the pose reads (the lean's side, a drift's variant).
        for (const [k, v] of Object.entries(frame.data || {})) b.dataset[k] = v;
        window.__seed(151);
        window.__rigOpen = true;
        b.dataset.feel = "calm";
        if (window.__calm) window.__calm();
        //: An ear's flick before the capture began (atlas-micro.js) left its pivot moved for good (`fill-box`, 50% 90%), so a
        //: sleeping frame's ear turned about another point (35 to 47 px apart): each ear is put back on its drawn pivot.
        if (typeof ATLAS_GEO !== "undefined") for (const ear of b.querySelectorAll(".atl-ear")) {
          const [x, y] = ATLAS_GEO.ear[ear.classList.contains("atl-ear-l") ? 0 : 1];
          ear.style.removeProperty("transform-box");
          ear.style.transformOrigin = `${x}px ${y}px`;
        }
        //: The act's own animations are held at the frame's moment from the start: the wait for the arms below took 0.4 to
        //: 4.8 s, and a 2.4 s look had ended before the freeze in some captures (the head 1 px over, 1,379 px, row 151).
        if (frame.phase !== undefined || frame.at !== undefined) {
          for (const a of b.getAnimations({ subtree: true })) if (a.animationName && /^nmb-/.test(a.animationName)) { a.pause(); a.currentTime = window.__actAt(a, frame); }
        }
      }, f);
      await page.waitForTimeout(60);
      //: The arms are eased toward their pose by the page's own loop, so the frame after a
      //: hang or a wave was caught with the arms still coming down (INBOX 1670: a third of the
      //: idle frames of a look had them up, a flicker at 8 a second). Wait until they stop moving.
      await settleArms(page);
      await page.evaluate((frame) => {
        //: Only the CSS animations the frame's class started are moved to the
        //: frame's moment; the page's own (WAAPI eyes, drift) are frozen where
        //: they are, not rewound, so the eyes stay as they were.
        for (const a of document.getAnimations()) {
          //: A CSS transition (the iris's opacity, a part's pose change) is
          //: paused at its START by the freeze below, which left the irises and
          //: the torso at the old value: white blank eyes and a missing body.
          //: A transition is finished instead, so the frame shows where it went.
          if (a.transitionProperty) { a.finish(); continue; }
          if (window.__ownWaapi(a)) { a.cancel(); continue; }
          a.pause();
          if (a.animationName && /neb|wisp|glint/.test(a.animationName)) { a.currentTime = 0; continue; } // the same moment in every frame and in the stream pass
          //: The rig's own sways (`atl-lw-sway-*`, `atl-sway-body`) sit at one moment in every frame: `at` is the
          //: act's moment (a blink, a look), and it also moved these, so stand, blink, look, wave and land came
          //: out with a lower body 5 to 7 px apart (INBOX 1696 w, "framey"); stand's ran on at its live time.
          //: A sway is held at the middle of its swing (no lean), so the walk frames' own swing (inline) is the only one.
          if (a.animationName && /^atl-(lw-)?sway/.test(a.animationName)) {
            //: Half a swing from where its own (negative) delay starts it, the delay left alone: two captures had the lower
            //: body at 0 and 2.6 deg at one held time, the rewritten delay kept in one and back at -3.2 s in the other (row 151).
            const t = a.effect.getComputedTiming();
            let at = 0.5 * (t.duration || 0) + (t.delay || 0);
            while (at < 0) at += t.duration || 1;
            a.currentTime = at;
            continue;
          }
          if (a.animationName && !/^nmb-/.test(a.animationName)) { a.currentTime = 0; continue; }
          //: The rings' own turns (WAAPI, no animation name) sit at their start in every frame: left where the page's clock had
          //: them, the ring and what rode it were at another angle in each idle frame (L150, the seam at the wrap).
          if (!a.animationName && a.effect?.target?.closest?.(".atl-orbits")) { a.currentTime = 0; continue; }
          if (!a.animationName || (frame.phase === undefined && frame.at === undefined)) continue;
          a.currentTime = window.__actAt(a, frame);
        }
      }, f);
      await page.evaluate((frame) => {
        const b = document.getElementById("nm-buddy");
        const put = (el, t, origin) => { el.style.setProperty("transform", t, "important"); if (origin) el.style.setProperty("transform-origin", origin, "important"); };
        const char = b.querySelector(".nm-buddy-char");
        if (frame.spin) put(char, `rotate(${frame.spin}deg)`, "50% 45%");
        //: The desk's own hang pendulum swings the picture (`engine._hang_drag`): the rig's swing of the char is left out.
        if (frame.upright) char.style.setProperty("rotate", "0deg", "important");
        else char.style.removeProperty("rotate");
        if (frame.wave !== undefined) b.style.setProperty("--desk-wave", `${frame.wave}deg`);
        else b.style.removeProperty("--desk-wave");
        //: Every frame's tail sits at one moment (the loop's start for a non-idle frame): the live
        //: loop otherwise captured it anywhere, so stand's lowest row moved 17 px from idle's.
        {
          const w = (frame.idle || 0) * 2 * Math.PI;
          const box = [...b.querySelectorAll("*")].find((el) => el.atlasTail);
          //: atlas-life.js keeps its tail drawing in its closure: the figure's own hook draws the sample and holds the loop
          //: (L-ui-modernisation-151). The page's loop otherwise redrew the tail between the sample and the shot (INBOX 1683 e),
          //: and with the old window binding gone the idle cycle went unsampled (24 copies of the stand, run to run noise apart).
          if (!box || typeof atlasTailFrame !== "function" || !atlasTailFrame.hold) throw new Error("no tail hold to sample");
          box.atlasTail.svg.style.removeProperty("transform");
          const swell = atlasTailFrame.hold(box.atlasTail, w);
          //: The breath and the lower wisp too: stand sat 5 px below idle with only the tail pinned.
          const k = (1 - Math.cos(w)) / 2;
          for (const el of box.querySelectorAll(".atl-layer-body .nmb-torso")) el.style.setProperty("scale", `${(1 + swell[0] * k).toFixed(4)} ${(1 + swell[1] * k).toFixed(4)}`);
          const lower = b.querySelectorAll(".nm-atlas.atl-layer-lower").length ? ".nm-atlas.atl-layer-lower" : ".atl-lw-lower";
          for (const low of b.querySelectorAll(lower)) put(low, `skewX(${(3 * Math.sin(w - 1.5)).toFixed(2)}deg)`, "50% 55%");
        }
        //: The arms on their mark (L-ui-modernisation-151): settleArms waits for them to stop, not for their pose, so two
        //: captures had the left arm at 8 and 87.5 deg. Every animation is held now; the rig takes one still frame from the
        //: held probe (not live: each joint is set on its target, and no next frame is asked for).
        //: The streams' redraw held at their drawn shapes for every frame, not only at the start: its timer came back in a
        //: run (two runs agreed take to take and still had seven idle and walk frames 4,687 to 6,256 px apart below the waist).
        for (const r of new Set([...b.querySelectorAll("*")].map((el) => el.atlasRig).filter((r) => r && r.lower && r.lower.morph))) {
          clearTimeout(r.lower.morph.timer);
          r.lower.morph.timer = 0;
          atlasRigLower.morph.rest(r.lower);
        }
        const rigBox = b.querySelector(".atl-figure-box");
        const rig = rigBox && rigBox.atlasRig;
        if (rig) {
          cancelAnimationFrame(rig.raf);
          rig.raf = 0;
          rig.fresh = true;
          rig.at = 0;
          //: The wrist trails the shoulder's speed, the arm its past targets: hands 0.3 to 0.8 deg apart run to run.
          for (const arm of rig.arms) { arm.antic = null; arm.hist = []; for (const j of Object.values(arm.j)) j.v = 0; }
          //: Read here, not by the rig's own look: that one waits while the page is settling or the figure is behind cover.
          rig.reads = rig.arms.map((arm) => ({ ...atlasRigFrame.read(arm), anim: false }));
          rig.turnMatrix = rig.pose && rig.heads.length ? /matrix\(([^)]+)\)/.exec(getComputedStyle(rig.pose).transform) : null;
          atlasRigFrame(rig, performance.now());
          window.__rigOpen = false;
          rig.raf = 0;
        }
        if (frame.lower) {
          const lower = b.querySelectorAll(".nm-atlas.atl-layer-lower").length ? ".nm-atlas.atl-layer-lower" : ".atl-lw-lower";
          for (const low of b.querySelectorAll(lower)) put(low, `skewX(${frame.lower[0]}deg) scale(${frame.lower[2]}, ${frame.lower[1]})`, "50% 20%");
        }
        if (frame.float !== undefined) {
          const w = frame.float * 2 * Math.PI;
          //: No translateY: the engine's slow bob (BOB_HZ) is the only vertical motion. This one
          //: baked 9.7 px at 1.33 Hz into the drift frames (INBOX 1670: "bobbing really fast").
          put(char, "rotate(4deg)", "50% 90%");
          for (const tail of b.querySelectorAll(".atl-lw-tail")) put(tail, `rotate(${(-7 + 2.5 * Math.sin(w - 1.0)).toFixed(2)}deg)`, "40% 35%");
          const lower = b.querySelectorAll(".nm-atlas.atl-layer-lower").length ? ".nm-atlas.atl-layer-lower" : ".atl-lw-lower";
          for (const low of b.querySelectorAll(lower)) put(low, `skewX(${(6 * Math.sin(w - 2.0)).toFixed(2)}deg)`, "50% 55%");
        }
        //: The writes above (the rig's pinned joints, the lower boxes) start transitions of their own after the freeze, and
        //: a moving arm passed the shot's 1.5% (hang_one 144 to 261 px apart over two captures, row 151): finished here.
        for (const a of document.getAnimations()) {
          if (a.transitionProperty) a.finish();
          else if (window.__ownWaapi(a)) a.cancel();
        }
      }, f);
      await page.waitForTimeout(40);
      //: The act once more at its moment, just before the shot: one look take in three had the head back at 0 to 1 deg
      //: of its 9 with every animation paused on the frame's moment at the pin (row 151).
      const at = await page.evaluate((frame) => {
        const b = document.getElementById("nm-buddy");
        if (frame.phase !== undefined || frame.at !== undefined) {
          for (const a of b.getAnimations({ subtree: true })) if (a.animationName && /^nmb-/.test(a.animationName)) { a.pause(); a.currentTime = window.__actAt(a, frame); }
        }
        const q = b.getBoundingClientRect();
        return [Math.round(q.x), Math.round(q.y)];
      }, f);
      if (at[0] !== BOX.left + 78 || at[1] !== BOX.top + 80) throw new Error(`${look}/${f.name}: the figure moved to ${at} while it was captured`);
      const clip = { x: BOX.left, y: BOX.top, width: BOX.width, height: BOX.height };
      const body = await steadyShot(page, clip);
      //: The same frame with the nebula stream drawn, its animations held where they start.
      await page.evaluate(() => {
        document.documentElement.classList.remove("nm-no-neb");
      });
      await page.waitForTimeout(60);
      //: The stream's own animations start when it is un-hidden, 60 ms or more ago: pinned to
      //: the start of their cycle so every frame has the same stream (INBOX 1670: "blinking").
      await page.evaluate(() => {
        for (const a of document.getAnimations()) {
          if (a.transitionProperty) { a.finish(); continue; }
          if (window.__ownWaapi(a)) { a.cancel(); continue; }
          a.pause();
          //: And every other animation the stream's layers started as they were shown (row 151: two passes of one frame were
          //: up to 611 px of the veil apart where they were paused 60 ms or more after the show).
          if (a.animationName && (/neb|wisp|glint/.test(a.animationName) || a.effect?.target?.closest?.(".atl-lw-neb, .atl-lw-neb-front, .atl-layer-neb, .atl-layer-neb-fr"))) a.currentTime = 0;
        }
      });
      const neb = await steadyShot(page, clip);
      await page.evaluate(() => document.documentElement.classList.add("nm-no-neb"));
      return [body, neb];
    };
    //: A frame ships when two takes agree, each from its neutral start (L-ui-modernisation-151): with every part pinned, two
    //: captures of 126 frames still differed in two or three, a different one each run (a lean with the stand's arms, 11,468 px).
    for (const f of FRAMES.filter((fr) => !process.env.ONLY || process.env.ONLY.split(",").includes(fr.name))) {
      const takes = [];
      let pick = null;
      for (let i = 0; i < 8 && !pick; i++) {
        const t = await shoot(f);
        pick = takes.find((o) => o[0].equals(t[0])) || null;
        takes.push(t);
      }
      if (!pick) throw new Error(`${look}/${f.name}: no two takes agree`);
      fs.writeFileSync(path.join(out, look, `${f.name}.png`), pick[0]);
      fs.writeFileSync(path.join(out, look, `${f.name}.neb.png`), pick[1]);
    }
  }
  console.log(JSON.stringify(report));
  await browser.close();
})();
