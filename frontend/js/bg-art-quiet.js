// bg-art-quiet.js: the battery savers as animated backgrounds (the owner, 2026-12-23: "integrate new screensavers as
// animated backgrounds"). The same drawings as screensaver-quiet.js, on the page instead of on black: one clear canvas,
// pale ink on a dark page and dark ink on a light one, with no time beside them and nothing moved about. Each is drawn
// again once a minute at the most; between two drawings the page has nothing to do. Loads before bg-art-scenes.js, which
// mounts what stands here in `BgArtKit.quiet`.
(() => {
  const MINUTE = 60000;
  const INK = { dark: [190, 190, 196], light: [52, 58, 74] };
  const DAY = {
    back: [208, 215, 226], front: [184, 194, 209], quay: [166, 176, 192], off: [[158, 169, 187], [190, 199, 213]],
    lit: (one) => (one.back ? [236, 228, 208] : [250, 236, 204]),
  };
  const art = () => screensaverPaint.quietArt;
  //: The colours of the night, deep enough to be seen on paper.
  const shadeFor = (dark) => (dark ? (colour) => colour : (colour) => screensaverPaint.tone(colour, 0.5));
  const at = (ctx, x, y, draw) => { ctx.save(); ctx.translate(x, y); draw(); ctx.restore(); };
  //: Where a thing `n` across stands: anywhere it is whole, not in the very middle, where the words are.
  const stand = (roll, w, h, n) => [(w - n) * (roll() < 0.5 ? roll.of(0.04, 0.34) : roll.of(0.66, 0.96)), Math.max(0, h - n) * roll.of(0.15, 0.7)];

  //: Each: what this start chose, then the picture for one moment of the day.
  const MADE = {
    turning({ dark, ink, shade, roll }) {
      const [x, y] = [roll.of(0.3, 0.7), roll.of(0.3, 0.62)];
      return (ctx, w, h, now) => {
        const { heavens, sky, FIGURES } = art();
        heavens(ctx, sky(w, h, screensaverPaint.quietSums.starHour(now), [w * x, h * y]), Object.keys(FIGURES), ink, 1.9, shade);
      };
    },
    moon({ dark, roll }) {
      const [side, high, far] = [roll() < 0.5, roll.of(0.08, 0.3), roll.of(0.06, 0.2)];
      return (ctx, w, h, now) => {
        const n = Math.min(h * 0.56, w * 0.7);
        const r = n / 2.4;
        const [x, y] = [side ? w * (1 - far) - n : w * far, h * high];
        const { disc, glow, moon } = screensaverPaint;
        if (dark) glow(ctx, x + n / 2, y + n / 2, r * 2.1, [150, 166, 204], 0.16);
        disc(ctx, x + n / 2, y + n / 2, r, dark ? "rgb(40 44 56)" : "rgb(226 230 238)");
        const face = moon(screensaverPaint.quietSums.moonAge(now.getTime()), r);
        if (dark) return void ctx.drawImage(face, x, y, n, n);
        //: By day it is the pale blue of the sky around it: the same face, its light parts darker than the page.
        const deep = Object.assign(document.createElement("canvas"), { width: face.width, height: face.height });
        const on = deep.getContext("2d");
        on.drawImage(face, 0, 0);
        on.globalCompositeOperation = "source-atop";
        on.fillStyle = "rgb(112 130 166 / 0.4)";
        on.fillRect(0, 0, deep.width, deep.height);
        ctx.drawImage(deep, x, y, n, n);
      };
    },
    faces({ dark, ink, how, roll }) {
      const { FACES } = art();
      const face = FACES[how.face] ? how.face : roll.pick(Object.keys(FACES));
      const lean = dice2(roll);
      return (ctx, w, h, now) => {
        const n = Math.min(h * 0.72, w * 0.86);
        at(ctx, ...stand(lean(), w, h, n), () => FACES[face](ctx, n, now, ink, dark ? [44, 46, 54] : [212, 216, 224]));
      };
    },
    year({ ink, shade, roll }) {
      const lean = dice2(roll);
      return (ctx, w, h, now) => {
        const n = Math.min(h * 0.96, w * 0.96);
        at(ctx, ...stand(lean(), w, h, n), () => art().yearRing(ctx, n, now, ink, shade));
      };
    },
    windows({ dark, roll }) {
      const look = dark ? undefined : DAY;
      let [town, size] = [null, ""];
      const draw = (ctx, w, h) => {
        const { city, lights, paintCity, pane, upNow } = art();
        //: Painted again at the same size, it is the same town with the same windows lit.
        if (size !== `${w}x${h}`) lights((town = city(roll, w, h)), roll, dark ? Math.max(0.16, upNow()) : 0.1);
        size = `${w}x${h}`;
        paintCity(ctx, town, w, h, look);
        for (const one of town.panes) pane(ctx, town, one, h, look);
      };
      draw.once = true; // the town stays; only a window goes on or off
      draw.step = (ctx, h) => {
        const one = roll.pick(town.panes);
        one.on = !one.on && roll() < 0.4;
        art().pane(ctx, town, one, h, look);
      };
      return draw;
    },
  };
  //: The same place each time it is asked for, so a picture drawn again each minute stands where it stood.
  function dice2(roll) {
    const seed = Math.floor(roll() * 1e9);
    return () => screensaverPaint.dice(seed);
  }

  //: The accent, as pale or as deep as the ink it stands in for.
  function inkOf(dark, colours) {
    const ink = INK[dark ? "dark" : "light"];
    if (colours !== "theme") return ink;
    const { ctx } = screensaverPaint.cloth(1, 1);
    ctx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() || "#888";
    ctx.fillRect(0, 0, 1, 1);
    return screensaverPaint.mix(ink, [...ctx.getImageData(0, 0, 1, 1).data].slice(0, 3), 0.75);
  }
  const made = (id, { dark, how = {} }, seed) => MADE[id]({ dark, how, ink: inkOf(dark, how.colours), shade: shadeFor(dark), roll: screensaverPaint.dice(seed) });

  //: Timers by name, dropped while nobody is looking and taken up again after.
  function timers() {
    const due = new Map();
    const later = (name, ms, fn) => { clearTimeout(due.get(name)?.id); due.set(name, { fn, id: setTimeout(fn, ms) }); };
    return {
      later,
      rest(keep) { for (const [name, one] of due) if (name !== keep) clearTimeout(one.id); },
      again() { for (const [name, one] of [...due]) later(name, 400, one.fn); },
    };
  }

  // --- drawn once a minute ----------------------------------------------------------
  const STEP_MS = [2600, 6400];
  function drawn(id, view, ctx, { quiet, clock, cost, tone }) {
    const el = Object.assign(document.createElement("canvas"), { className: "screensaver-back" });
    view.append(el);
    const draw = made(id, ctx, Math.floor(Math.random() * 1e9));
    let [on, size, filter] = [null, "", "none"];
    const paint = cost((fresh) => {
      const [w, h] = [view.clientWidth || 1, view.clientHeight || 1];
      if (draw.once && !fresh && size === `${w}x${h}`) return;
      size = `${w}x${h}`;
      on = art().sized(el, w, h);
      draw(on, w, h, new Date());
      filter = tone([el]);
    });
    const minute = () => {
      if (!document.hidden) paint();
      clock.later("minute", MINUTE - (Date.now() % MINUTE) + 20, minute);
    };
    const step = cost(() => {
      on.filter = filter; // one window more, in the colours of the rest
      draw.step(on, view.clientHeight || 1);
      on.filter = "none";
    });
    const next = () => { step(); clock.later("step", screensaverPaint.dice(Date.now()).of(...STEP_MS), next); };
    minute();
    if (draw.step && !quiet) clock.later("step", STEP_MS[1], next);
    const again = () => paint(true);
    return { again, retone: again, minute };
  }

  // --- leaves, or petals, or snow ---------------------------------------------------
  const LIE = 9;
  const NEXT_MS = [16000, 34000];
  function leaves(view, ctx, { quiet, clock, cost, tone }) {
    const roll = screensaverPaint.dice(Math.floor(Math.random() * 1e9));
    const shade = shadeFor(ctx.dark);
    const all = [];
    //: Each lies in a place of its own along the foot, no wider than that place, and the next to fall takes the place of
    //: the one that goes: by chance alone nine were one heap. A small one lies further off, so higher up.
    const room = Math.min(LIE, Math.max(3, Math.round((view.clientWidth || 1) / (view.clientHeight || 1) * 6)));
    const many = Math.max(2, Math.round(room * Math.min(1, ctx.density || 1)));
    const places = Array.from({ length: many }, (_, i) => [i, roll()]).sort((a, b) => a[1] - b[1]).map(([i]) => i);
    const one = () => {
      const [w, h, month] = [view.clientWidth || 1, view.clientHeight || 1, new Date().getMonth()];
      const wide = w * 0.92 / many;
      const big = roll.of(0.45, 1);
      const size = Math.min(art().leafSize(roll, h, month) * 1.9, wide * 0.92) * big;
      const at = places.shift();
      places.push(at);
      const seed = Math.floor(roll() * 1e9);
      const draw = () => art().picture(Math.round(size), screensaverPaint.dice(seed), month, shade);
      const el = draw();
      tone([el]);
      view.append(el);
      all.push(el);
      //: The same leaf, painted again where it lies.
      el.again = () => {
        const on = el.getContext("2d");
        on.setTransform(1, 0, 0, 1, 0, 0);
        on.globalCompositeOperation = "copy";
        on.drawImage(draw(), 0, 0);
        on.globalCompositeOperation = "source-over";
        tone([el]);
      };
      return { el, ...art().fall(roll, w, h * (1 - 0.2 * (1 - big)), size, w * 0.04 + wide * at + roll() * (wide - size)) };
    };
    //: Where some of them are when the page opens: here and there in the air for a still picture, else at the foot.
    const scatter = cost(() => {
      for (let i = 0; i < many; i += 1) {
        const { el, frames } = one();
        const part = quiet ? (i + roll.of(0.3, 0.9)) / many : 1;
        el.style.transform = frames[Math.min(frames.length - 1, Math.round(part * (frames.length - 1)))].transform;
      }
    });
    const drop = cost(() => {
      const { el, frames, takes } = one();
      el.style.transform = frames.at(-1).transform;
      el.animate(frames, { duration: takes, easing: "linear" });
      if (all.length > many) { const old = all.shift(); old.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 4000, fill: "forwards" }).finished.then(() => old.remove(), () => {}); }
      clock.later("leaf", takes + roll.of(...NEXT_MS), drop);
    });
    scatter();
    if (!quiet) clock.later("leaf", 1500, drop);
    return { again: () => { all.splice(0).forEach((el) => el.remove()); scatter(); }, retone: () => all.forEach((el) => el.again()), minute() {}, moving: (go) => all.forEach((el) => el.getAnimations().forEach((a) => (go ? a.play() : a.pause()))) };
  }

  //: Into `layer`: `tone` is given the canvases just painted, and says the filter they went through. What comes back is stopped, or woken.
  function mount(id, layer, ctx, quiet, tone) {
    const view = Object.assign(document.createElement("div"), { className: "screensaver-view" });
    layer.append(view);
    layer.dataset.kind = id;
    const pace = { frames: 0, ms: 0 };
    const cost = (fn) => (...given) => { const began = performance.now(); fn(...given); pace.frames += 1; pace.ms += performance.now() - began; };
    const clock = timers();
    const it = (id === "leaf" ? (v, c, o) => leaves(v, c, o) : (v, c, o) => drawn(id, v, c, o))(view, ctx, { quiet, clock, cost, tone });
    layer.dataset.ready = "1";
    let [settle, was] = [0, `${view.clientWidth}x${view.clientHeight}`];
    const leave = onViewportResize({ write() {
      clearTimeout(settle);
      settle = setTimeout(() => {
        const now = `${view.clientWidth}x${view.clientHeight}`;
        if (now !== was) { was = now; it.again(); }
      }, 250);
    } });
    return {
      pace,
      retone: it.retone,
      //: Not looked at, nothing moves; a clock goes on telling the time, once a minute, while it may still be seen.
      wake(on) {
        it.moving?.(on);
        if (on) { it.minute(); clock.again(); } else clock.rest(document.hidden ? "" : "minute");
      },
      stop() { clearTimeout(settle); leave(); clock.rest(); it.moving?.(false); },
    };
  }

  //: The card's small picture: the same drawing in a window two and a half times the card's size.
  function preview(id, target, o) {
    const [w, h] = [target.width * 2.5, target.height * 2.5];
    const el = Object.assign(document.createElement("canvas"), { width: w, height: h });
    const ctx = el.getContext("2d");
    if (id === "leaf") {
      const roll = screensaverPaint.dice(8);
      for (let i = 0; i < 4; i += 1) { const n = h * 0.34; at(ctx, w * (0.04 + i * 0.25), h * roll.of(0.08, 0.6), () => ctx.drawImage(art().picture(Math.round(n), roll, new Date().getMonth(), shadeFor(o.dark)), 0, 0, n, n)); }
    } else made(id, o, 20261223)(ctx, w, h, new Date());
    const on = target.getContext("2d");
    on.clearRect(0, 0, target.width, target.height);
    on.drawImage(el, 0, 0, target.width, target.height);
  }

  window.BgArtKit.quiet = { has: (id) => id === "leaf" || id in MADE, mount, preview };
})();
