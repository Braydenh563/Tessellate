//: **Atlas's throwing stars** (B88b), carved out of atlas-motion.js (L624, the file-size bar): the juggle and the
//: toss, the spill when the figure is thrown, and the fade under reduced motion. It is one scope with the rig's
//: frame (`atlasRigFrame.toss`, set below), loaded with atlas-motion.js wherever that loads.
(() => {
  //: **Throwing stars** (B88b, the owner, 2026-10-17: "the throwing stars
  //: action for atlas isnt animated"). The juggle turned each star on a CSS
  //: circle about one point over the head while both arms held still. The rig
  //: throws them now, in its own frame: a shower, each star thrown from the
  //: right hand high over the head to the left, held a moment, thrown back
  //: low, three a third of a cycle apart, each hand dipping as it catches and
  //: flicking up as it throws. Thrown across the screen, Atlas loses them: they
  //: fly out of its hands, fall and fade, once a flight. Reduced motion is not
  //: `live`, so the drawn stars stay where they are drawn.
  const ATLAS_TOSS_SPOTS = [[10, 17], [31, 4], [52, 17]];
  const ATLAS_TOSS_FLING = [[-28, -70], [18, -85], [40, -60]];
  function atlasTossAt(p) {
    if (p < 0.42) {
      const u = p / 0.42;
      return [52 - 42 * u, 17 - 56 * u * (1 - u)];
    }
    if (p < 0.5) return [10, 17 + 1.5 * Math.sin((Math.PI * (p - 0.42)) / 0.08)];
    if (p < 0.92) {
      const u = (p - 0.5) / 0.42;
      return [10 + 42 * u, 17 - 40 * u * (1 - u)];
    }
    return [52, 17 + 1.5 * Math.sin((Math.PI * (p - 0.92)) / 0.08)];
  }
  //: A hand's lift in degrees, `d` cycles from its throw: down as it carries
  //: the caught star, up as it lets go.
  function atlasTossBob(d) {
    const w = d - Math.round(d);
    if (w >= -0.08 && w < 0) return -6 * Math.sin((Math.PI * (w + 0.08)) / 0.08);
    if (w >= 0 && w < 0.1) return 12 * Math.sin((Math.PI * w) / 0.1);
    return 0;
  }
  //: What the stars do this frame: `juggle`, `spill` (thrown), `back` (the act
  //: over, eased home) or nothing; null when there is nothing to draw or clear.
  function atlasTossState(rig, now, live, buddy) {
    const t = rig.toss || (rig.toss = { mode: "", at: 0, from: null, off: ATLAS_TOSS_SPOTS.map(() => [0, 0]), spillOf: null });
    const game = typeof nmb === "object" ? nmb : null;
    const has = (c) => !!buddy && buddy.classList.contains(c);
    const start = (mode) => Object.assign(t, { mode, at: now, from: t.off.map((o) => [...o]) });
    if (live && game?.flight && t.spillOf !== game.flight && has("nm-buddy-dragging") && !nameMarkBuddyActOff("juggle")) {
      t.spillOf = game.flight;
      start("spill");
    } else if (live && t.mode !== "spill" && (has("nmb-act-juggle") || has("nmb-act-toss"))) {
      const mode = has("nmb-act-juggle") ? "juggle" : "toss";
      if (t.mode !== mode) start(mode);
      t.kind = mode;
    } else if (live && (t.mode === "juggle" || t.mode === "toss")) start("back");
    const e = now - t.at;
    const ease = (x) => 1 - (1 - Math.min(1, x)) ** 3;
    if (!live || (t.mode === "spill" && e >= 1000) || (t.mode === "back" && e >= 250)) t.mode = "";
    if (!t.mode) {
      if (!t.from) return null;
      t.from = null;
      t.off = t.off.map(() => [0, 0]);
      return { mode: "", off: null, op: "", lift: null };
    }
    let op = "";
    const lift = { l: 0, r: 0 };
    //: One star tossed from the right hand and caught (`nmb-act-toss`, an act
    //: of companion-menu.js's mind): the arm up as for a juggle, the others
    //: away. Over (`back`), it fades in the hand rather than flying home.
    if (t.kind === "toss" && (t.mode === "toss" || t.mode === "back")) {
      const b = ease(e / 300);
      const p = (e / 1100) % 1;
      const u = Math.min(1, p / 0.8);
      const [x, y] = p < 0.8 ? [52 - 3 * Math.sin(Math.PI * u), 17 - 60 * u * (1 - u)] : [52, 17 + 1.2 * Math.sin((Math.PI * (p - 0.8)) / 0.2)];
      if (t.mode === "toss") t.off = t.off.map((o, k) => (k === 1 ? [t.from[1][0] + (x - 31 - t.from[1][0]) * b, t.from[1][1] + (y - 4 - t.from[1][1]) * b] : [0, 0]));
      lift.r = t.mode === "toss" ? b * atlasTossBob(p) : 0;
      return { mode: t.mode, off: t.off, op: ["0", "", "0"], lift, hold: t.mode === "toss" ? { r: 64 } : null, shown: t.mode === "toss" };
    }
    if (t.mode === "spill") {
      const s = e / 1000;
      t.off = t.from.map(([x, y], k) => [x + ATLAS_TOSS_FLING[k][0] * s, y + ATLAS_TOSS_FLING[k][1] * s + 100 * s * s]);
      op = (s < 0.45 ? 1 : Math.max(0, 1 - (s - 0.45) / 0.55)).toFixed(2);
    } else if (t.mode === "back") {
      const b = ease(e / 250);
      t.off = t.from.map(([x, y]) => [x * (1 - b), y * (1 - b)]);
    } else {
      const b = ease(e / 300);
      t.off = ATLAS_TOSS_SPOTS.map((spot, k) => {
        const p = (e / 1800 + (2 - k) / 3) % 1;
        lift.r += b * atlasTossBob(p);
        lift.l += b * atlasTossBob(p - 0.5);
        const [x, y] = atlasTossAt(p);
        return [t.from[k][0] + (x - spot[0] - t.from[k][0]) * b, t.from[k][1] + (y - spot[1] - t.from[k][1]) * b];
      });
    }
    return { mode: t.mode, off: t.off, op, lift };
  }
  function atlasTossDraw(rig, toss) {
    const { box } = rig;
    const els = rig.tossEls || (rig.tossEls = {
      root: box.querySelector(".atl-layer .nmp-stars"),
      arc: box.querySelector(".atl-layer .nmp-stars .atl-juggle-arc"),
      stars: [...box.querySelectorAll(".atl-layer .nmp-stars > .atl-juggle")],
    });
    const set = (el, k, v) => {
      if (el && el.style[k] !== v) el.style[k] = v;
    };
    //: Spilled in a flight, the stars are drawn every other frame (30 a
    //: second, as a walk's swing is): each move restyles its star's drawing
    //: on top of the flight's own (`atlasinval.js`, one throw: 2,277 style
    //: invalidations with no spill, 3,348 with it drawn every frame, 2,986 to
    //: 3,074 every other).
    const skip = toss.mode === "spill" && rig.tick % 2 === 1;
    for (const [k, star] of skip ? [] : els.stars.entries()) {
      const o = toss.off?.[k];
      set(star, "transform", o ? `translate(${atlasFix(o[0])}px, ${atlasFix(o[1])}px)` : "");
      set(star, "opacity", Array.isArray(toss.op) ? toss.op[k] : toss.op);
    }
    //: Spilled, the prop shows whatever the act (the CSS shows it only for the
    //: juggle) and the thread it runs on does not.
    set(els.root, "opacity", toss.mode === "spill" || toss.shown ? "1" : "");
    set(els.arc, "opacity", toss.mode === "spill" || Array.isArray(toss.op) ? "0" : "");
  }
  //: **Reduced motion keeps the juggle visible** (INBOX 1322b, "the juggling
  //: stars dont animate at all": the one case that reproduced, 0 px of travel
  //: in 2 s, was the system asking for less motion with the act asked for from
  //: the large view). Nothing travels there, but a fade is allowed: each star
  //: pulses its opacity, a third of a cycle apart, for as long as the act lasts.
  function atlasStarsFade(rig, on) {
    if (!on) {
      if (rig.fades) for (const a of rig.fades) a.cancel();
      rig.fades = null;
      return;
    }
    if (rig.fades) return;
    const stars = rig.tossEls?.stars || [...rig.box.querySelectorAll(".atl-layer .nmp-stars > .atl-juggle")];
    rig.fades = stars.map((star, k) => star.animate?.([{ opacity: 1 }, { opacity: 0.35 }, { opacity: 1 }], { duration: 1500, delay: -k * 500, iterations: Infinity, easing: NMB_CURVE.inOut })).filter(Boolean);
  }
  //: **A loop that starts while the rest holds is held at once** (L-world-class-1034): a mood taken at rest draws loops of its own
  //: (the sparkles' twinkle, the sad drop's fall) and nothing held them, so they ran at frame rate for the mood's length (81 paints
  //: and 23 layouts a second, atlasmoodfx.js). The browser says when one starts (`animationstart`), so the rest polls nothing
  //: (`test_lag_spell_rests_438` pins that `rest.sync` asks for animations only when an act changes).
  function atlasRestHold(event) {
    const r = globalThis.atlasTailCalm?.rest;
    const name = event.animationName || "";
    if (!r?.held || /^atl-(ds|blink)-/.test(name) || !event.target?.closest?.("#nm-buddy, #desk-pet")) return;
    //: Ended loops leave the list (about seven were added per mood change and none went, L-world-class-1561); in place, the rest's other code holds this array.
    for (let i = r.held.length - 1; i >= 0; i--) if (r.held[i].playState === "idle" || r.held[i].playState === "finished") r.held.splice(i, 1);
    for (const a of event.target.getAnimations()) {
      if (a.animationName !== name || a.playState !== "running" || a.effect?.getComputedTiming().iterations !== Infinity || r.held.includes(a)) continue;
      a.pause();
      r.held.push(a);
    }
  }
  if (typeof document.addEventListener === "function") document.addEventListener("animationstart", atlasRestHold, true);
  atlasRigFrame.toss = { state: atlasTossState, draw: atlasTossDraw, fade: atlasStarsFade };
})();
