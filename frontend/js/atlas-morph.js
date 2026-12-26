// atlas-morph.js: the lower body's drawn flow, split from atlas-life.js (LEDGER
// L624, the 800-line bar): the streams, the dress and the glints redrawn from
// their own points (`atlasRigLower.morph`). `atlasRigLower` (atlas-life.js,
// exported) calls `atlasRigLower.morph.run`; this file attaches it, loaded right
// after atlas-life.js in `LAZY_MODULES.atlasLife`. It adds no global name.

(() => {
  //: **The streams bend, not just drift** (INBOX 1709, the owner: "the in-app companion atlas's nebular flow as well as its lower
  //: body arent animated and have no organic life or feel to them, they are just the same static frame"). The boxes above
  //: move as rigid pieces a pixel or two; the drawings inside them never changed shape. Now the wisps' ribbons, the nebula
  //: band, the dress and the glints are redrawn 10 times a second from their own points, each displaced by a travelling wave
  //: of three octaves (11, 6.7 and 4.8 s, the desk companion's `Flow` periods and weights), so a ribbon sways root to tip with
  //: the tip leading (`ribbon`), the band flows as one stream (`field`) and the hem swings and breathes (`hem`: a taper that
  //: widens and narrows as it sways, still at the waist where the torso joins). A state scales the reach and the speed
  //: (`flowByState`), eased, so walking streams harder and sleep barely moves. Paths are parsed once; a tick is sines and a
  //: string per path, on a 100 ms timer (a path animation would take the figure off the compositor: test_atlas_composite_1101).
  //: Reduced motion, a hidden tab, off screen, dragged and the lite set draw nothing and leave each drawn shape in place.
  atlasRigLower.morph = {
    tick: 100,
    tickRest: 200,
    settle: 6000,
    periods: [11, 6.7, 4.8],
    weights: [0.4, 0.6, 1],
    tip: 3.2,
    stream: 1,
    sway: 1.7,
    breath: 0.03,
    px: 0.5,
    //: Most targets one step draws (L-ui-modernisation-405). After a pause (the cover lifting, `rest`) every target is due at once
    //: (`dc` null): 37 paths in one step was 5 to 15 ms at 4x, and the owner's trace had that step at 128 ms with the page's own work
    //: beside it. The most overdue go first; the rest stay due and draw on the next 100 ms ticks, so none waits more than a few.
    maxDraw: 12,
    cmd: /([MCLQZA])|(-?\d*\.?\d+(?:e-?\d+)?)/gi,
  };
  //: **The join** (L-world-class-873): the dress's top is drawn again in the body's layer (`.atl-lower-band`, atlas.js) and
  //: takes the torso's transform on the browser's own timeline; this morph moves the hem alone, from the join down.
  //: **Quiet halves the tick** (L-ui-modernisation-217, the owner 2026-11-29: "(b)"): after `settle` ms with no input and no change
  //: of state the drawn paths step every `tickRest` ms, not `tick`; the dress is half as busy at idle, which cut about 90 ms/s of
  //: script and restyles by a third in the idle budget. Any input or a new state is back to `tick` (`m.wake`, below).
  atlasRigLower.morph.tickFor = (idleMs, stateMs) => (Math.min(idleMs, stateMs) > atlasRigLower.morph.settle ? atlasRigLower.morph.tickRest : atlasRigLower.morph.tick);
  //: The wave's steepest slope (`at` per clock second): pi times the sum of each octave's weight over its period.
  atlasRigLower.morph.slope = Math.PI * atlasRigLower.morph.weights.reduce((a, w, h) => a + w / atlasRigLower.morph.periods[h], 0);
  //: A path's points and the letters between them, or null for a path with relative steps. An arc (`A`, a ribbon's round end)
  //: keeps its radii and flags (`pre`) and moves its end point.
  atlasRigLower.morph.parse = (d) => {
    if (!d || /[^MCLQZA\d.\s,e+-]/.test(d)) return null;
    const lead = [];
    const pre = [];
    const pts = [];
    let cmd = "";
    let pending = "";
    let hold = [];
    let tail = "";
    for (const m of d.matchAll(atlasRigLower.morph.cmd)) {
      if (m[1]) {
        if (m[1].toUpperCase() === "Z") tail += "Z";
        else {
          cmd = m[1].toUpperCase();
          pending = m[1];
        }
        continue;
      }
      hold.push(Number(m[2]));
      if (cmd === "A" ? hold.length === 7 : hold.length === 2) {
        pre.push(cmd === "A" ? hold.slice(0, 5).join(" ") + " " : "");
        pts.push(hold[hold.length - 2], hold[hold.length - 1]);
        lead.push(pending);
        pending = "";
        hold = [];
      }
    }
    return !hold.length && pts.length >= 4 ? { lead, pre, pts, tail } : null;
  };
  //: The wave at a place (`prep` kept its delay along the strand as a cosine and sine per octave) for the octaves' angles now
  //: (`angles`, a cosine and sine each): sin(a - s) = sin a cos s - cos a sin s, so a point costs no trigonometry. -1 to 1.
  atlasRigLower.morph.at = (ang, ks, i) => {
    const w = atlasRigLower.morph.weights;
    return 0.5 * (w[0] * (ang[1] * ks[i] - ang[0] * ks[i + 1]) + w[1] * (ang[3] * ks[i + 2] - ang[2] * ks[i + 3]) + w[2] * (ang[5] * ks[i + 4] - ang[4] * ks[i + 5]));
  };
  atlasRigLower.morph.angles = (t, phase, out) => {
    const M = atlasRigLower.morph;
    for (let h = 0; h < 3; h += 1) {
      const a = (2 * Math.PI * t) / M.periods[h] + phase * (h + 1);
      out[h * 2] = Math.cos(a);
      out[h * 2 + 1] = Math.sin(a);
    }
    return out;
  };
  //: The delays a wave has at a point, for `at`: six numbers a point (the octaves' cosine and sine of `s`, `1 + 0.35 h` times it).
  atlasRigLower.morph.delays = (list) => {
    const ks = new Float32Array(list.length * 6);
    list.forEach((s, n) => {
      for (let h = 0; h < 3; h += 1) {
        ks[n * 6 + h * 2] = Math.cos(s * (1 + h * 0.35));
        ks[n * 6 + h * 2 + 1] = Math.sin(s * (1 + h * 0.35));
      }
    });
    return ks;
  };
  //: One target: a path and how a point of it moves. `put` writes the moved path.
  atlasRigLower.morph.target = (el, kind, group, phase) => {
    const p = atlasRigLower.morph.parse(el.getAttribute("d"));
    if (!p) return null;
    return { el, kind, group, phase, d0: el.getAttribute("d"), ...p, out: new Array(p.pts.length) };
  };
  //: The ribbons of an astral layer, a glow, core and edge to each, share the core's root and reach.
  atlasRigLower.morph.build = (low) => {
    const M = atlasRigLower.morph;
    const targets = [];
    let phase = 0;
    const bounds = (list) => {
      const b = { x0: 1e9, y0: 1e9, x1: -1e9, y1: -1e9 };
      for (const t of list) for (let i = 0; i < t.pts.length; i += 2) {
        b.x0 = Math.min(b.x0, t.pts[i]); b.x1 = Math.max(b.x1, t.pts[i]);
        b.y0 = Math.min(b.y0, t.pts[i + 1]); b.y1 = Math.max(b.y1, t.pts[i + 1]);
      }
      return b;
    };
    for (const el of low.wisps) {
      const paths = [...el.querySelectorAll("path.atl-astral-glow, path.atl-astral-core, path.atl-astral-edge")];
      for (let i = 0; i < paths.length; i += 3) {
        const trio = paths.slice(i, i + 3).map((e) => M.target(e, "ribbon", null, 0)).filter(Boolean);
        if (!trio.length) continue;
        const core = trio[Math.min(1, trio.length - 1)];
        const g = { rx: core.pts[0], ry: core.pts[1], far: 1 };
        for (const t of trio) for (let k = 0; k < t.pts.length; k += 2) g.far = Math.max(g.far, Math.hypot(t.pts[k] - g.rx, t.pts[k + 1] - g.ry));
        phase += 1.9;
        for (const t of trio) Object.assign(t, { group: g, phase });
        targets.push(...trio);
      }
      for (const e of el.querySelectorAll("path.atl-wisp-glint")) {
        const t = M.target(e, "field", null, (phase += 0.7));
        if (t) targets.push(t);
      }
    }
    for (const el of low.neb) {
      const own = [...el.querySelectorAll("path")].map((e) => M.target(e, "field", null, 0.4)).filter(Boolean);
      own.forEach((t, i) => (t.phase = 0.4 + i * 0.05));
      targets.push(...own);
      for (const e of el.querySelectorAll("ellipse.atl-band-cloud")) {
        const t = { el, cloud: e, kind: "cloud", cx: Number(e.getAttribute("cx")), cy: Number(e.getAttribute("cy")), phase: (phase += 0.9) };
        if (Number.isFinite(t.cx) && Number.isFinite(t.cy)) targets.push(t);
      }
    }
    for (const el of low.boxes) {
      const own = [...el.querySelectorAll("path")].map((e) => M.target(e, "hem", null, 0)).filter(Boolean);
      const b = bounds(own);
      //: Nothing moves at or above the join (`atlasRigLower.join`): weighed from the box's top, the hem's sway slid
      //: the torso's rows 54 to 56 by up to 4.7 units (L-world-class-873, atlas615-join.js idle 10.8 px).
      for (const t of own) Object.assign(t, { group: { ...b, y0: Math.max(b.y0, atlasRigLower.join[1]), cx: (b.x0 + b.x1) / 2 } });
      targets.push(...own);
    }
    for (const t of targets) M.prep(t);
    return targets;
  };
  //: A target's delays, from where each point sits: a ribbon one (down its length), the band two, the dress three. And
  //: `reach`, the furthest a point can be from where it was drawn per unit of gain (each `at` is within 1), for `due`.
  atlasRigLower.morph.prep = (t) => {
    const M = atlasRigLower.morph;
    const g = t.group;
    t.dc = null;
    if (t.kind === "cloud") {
      t.ks = [M.delays([0.2 * t.cy]), M.delays([0.2 * t.cx])];
      t.w = [];
      t.reach = M.stream * Math.SQRT2;
      return;
    }
    const p = t.pts;
    const n = p.length / 2;
    const at = (f) => Array.from({ length: n }, (_, i) => f(p[i * 2], p[i * 2 + 1]));
    if (t.kind === "ribbon") {
      const dist = at((x, y) => Math.hypot(x - g.rx, y - g.ry) || 1);
      t.ks = [M.delays(dist.map((d) => 3.2 * (d / g.far)))];
      t.perp = Float32Array.from(dist.flatMap((d, i) => [(-(p[i * 2 + 1] - g.ry) / d), (p[i * 2] - g.rx) / d]));
      t.w = Float32Array.from(dist.map((d) => Math.pow(Math.min(1, d / g.far), 1.4)));
      t.reach = M.tip * Math.max(...t.w);
    } else if (t.kind === "field") {
      t.ks = [M.delays(at((x, y) => 0.16 * y + 0.1 * x)), M.delays(at((x, y) => 0.16 * x - 0.1 * y))];
      t.reach = M.stream * Math.hypot(1, 0.7);
    } else {
      t.ks = [M.delays(at((x, y) => 0.12 * y)), M.delays(at((x, y) => 0.05 * y)), M.delays(at((x, y) => 0.1 * x))];
      t.w = Float32Array.from(at((x, y) => Math.pow(Math.min(1, Math.max(0, (y - g.y0) / Math.max(1, g.y1 - g.y0))), 1.5)));
      t.reach = Math.max(...at((x, y) => Math.hypot(M.sway + Math.abs(x - g.cx) * M.breath, 0.3)).map((r, i) => r * t.w[i]));
    }
  };
  //: **How far a target can have moved since it was drawn** (L-ui-modernisation-201: the tick was 3.6 ms of script, 34 ms
  //: a second traced): at most `slope` times its reach a clock second at the gain, plus its reach times the gain's own
  //: change. Infinite before its first draw.
  atlasRigLower.morph.due = (t, m) => (t.dc === null ? Infinity : m.gain * t.reach * atlasRigLower.morph.slope * Math.abs(m.clock - t.dc) + t.reach * Math.abs(m.gain - t.dg));
  //: **A tick draws only what can have moved half a device pixel** (`px`; `limit` is that in the drawing's units): a
  //: target held back is never further than that from the shape a draw on every tick would show. Fixed-clock captures
  //: against that shape (5 clocks): 2 to 24 levels of 255 at most, none over 32, as the old rule's alternate ticks (6
  //: to 19); a whole pixel was 19 to 49. A slow band waits a few ticks. Returns how many it drew.
  atlasRigLower.morph.pass = (m, limit) => {
    const M = atlasRigLower.morph;
    let due = [];
    for (const t of m.targets) {
      const by = M.due(t, m);
      if (by >= limit) due.push([t, by]);
    }
    //: Over the cap, the most overdue (never drawn: Infinity) first; the others keep their `dc` and are due again next tick.
    //: Compared with `<`, never a subtraction: Infinity minus Infinity is NaN, and a sort with a NaN answer orders nothing.
    if (due.length > M.maxDraw) due = due.sort((a, b) => (a[1] < b[1] ? 1 : a[1] > b[1] ? -1 : 0)).slice(0, M.maxDraw);
    for (const [t] of due) {
      M.draw(t, m.clock, m.gain, m.ang);
      t.dc = m.clock;
      t.dg = m.gain;
    }
    return due.length;
  };
  //: Device pixels per unit of the drawing (its screen matrix and the screen's ratio), read once in five seconds; the
  //: large view is larger, so it draws more often. The matrix is read after the frame's layout (`nmb.afterLayout`), the
  //: tick keeps the last value: read in the tick it laid out what the app wrote before it (L-ui-modernisation-367).
  atlasRigLower.morph.scale = (box, m, now) => {
    if (m.scaleAt && now - m.scaleAt < 5000) return m.scale;
    m.scaleAt = now;
    const read = () => {
      const c = box.querySelector("svg")?.getScreenCTM?.();
      m.scale = Math.max(0.25, (c ? Math.hypot(c.a, c.b) : 1) * (globalThis.devicePixelRatio || 1));
    };
    const later = typeof nmb === "object" && nmb.afterLayout;
    later ? later(read) : read();
    return m.scale;
  };
  //: **A point's text from a table** (L-ui-modernisation-201): a full draw prints about 6,000 numbers (69 paths), 3 of its
  //: 8 ms of script. The strings of every hundredth from -50 to 150, made once, are `String(atlasFix(v))` to the digit,
  //: so the drawn paths are the same; a point outside them is printed as before.
  atlasRigLower.morph.num = (v) => {
    const M = atlasRigLower.morph;
    if (!M.texts) M.texts = Array.from({ length: 20001 }, (_, i) => String((i - 5000) / 100));
    const n = Math.round(v * 100);
    return n >= -5000 && n <= 15000 ? M.texts[n + 5000] : String(n / 100);
  };
  atlasRigLower.morph.draw = (t, clock, gain, ang) => {
    const M = atlasRigLower.morph;
    const p = t.pts;
    const o = t.out;
    const f = atlasFix;
    const num = M.num;
    const A = (phase, k) => M.angles(clock, phase, ang[k]);
    //: A write restyles the element even when its text is the same, and about a quarter of them were (L-ui-modernisation-201).
    if (t.kind === "cloud") {
      const at = `${f(t.cx + M.stream * gain * M.at(A(t.phase, 0), t.ks[0], 0))} ${f(t.cy + M.stream * gain * M.at(A(t.phase + 1.3, 1), t.ks[1], 0))}`;
      if (at === t.dl) return;
      const [cx, cy] = (t.dl = at).split(" ");
      t.cloud.setAttribute("cx", cx);
      t.cloud.setAttribute("cy", cy);
      return;
    }
    const g = t.group;
    const a0 = A(t.kind === "hem" ? 0.3 : t.phase, 0);
    const a1 = t.kind === "ribbon" ? a0 : A(t.kind === "hem" ? 2.4 : t.phase + 2.1, 1);
    const a2 = t.kind === "hem" ? A(1.1, 2) : a0;
    for (let i = 0, n = 0; i < p.length; i += 2, n += 6) {
      const x = p[i];
      const y = p[i + 1];
      let dx;
      let dy;
      if (t.kind === "ribbon") {
        const amp = M.tip * gain * t.w[i / 2] * M.at(a0, t.ks[0], n);
        dx = t.perp[i] * amp;
        dy = t.perp[i + 1] * amp;
      } else if (t.kind === "field") {
        dx = M.stream * gain * M.at(a0, t.ks[0], n);
        dy = 0.7 * M.stream * gain * M.at(a1, t.ks[1], n);
      } else {
        const w = t.w[i / 2];
        dx = w * (M.sway * gain * M.at(a0, t.ks[0], n) + (x - g.cx) * M.breath * gain * M.at(a1, t.ks[1], n));
        dy = w * 0.3 * gain * M.at(a2, t.ks[2], n);
      }
      o[i] = num(x + dx);
      o[i + 1] = num(y + dy);
    }
    let d = "";
    for (let i = 0, n = 0; i < o.length; i += 2, n += 1) d += `${t.lead[n] || " "}${t.pre[n]}${o[i]} ${o[i + 1]}`;
    const next = d.trim() + t.tail;
    if (next !== t.dl) t.el.setAttribute("d", (t.dl = next));
  };
  //: Put every moved path back to the shape it was drawn in (motion off, the lite set).
  atlasRigLower.morph.rest = (low) => {
    for (const t of low.morph?.targets || []) {
      if (t.kind === "cloud") {
        t.cloud.setAttribute("cx", t.cx);
        t.cloud.setAttribute("cy", t.cy);
      } else t.el.setAttribute("d", t.d0);
      t.dc = t.dl = null;
    }
    if (low.morph) low.morph.moved = false;
  };
  //: The timer: 100 ms while the figure is live, a second otherwise. It is the rig's, started by `atlasRigLowerAttach`.
  atlasRigLower.morph.run = (rig, buddy) => {
    const M = atlasRigLower.morph;
    const low = rig.lower;
    const m = (low.morph ||= { ang: [[0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0]], targets: null, clock: Math.random() * 40, gain: 1, speed: 1, at: 0, moved: false, timer: 0, scale: 1, scaleAt: 0 });
    //: Hidden: parked (L-general-1103; a waker, `atlasTailCalm.rest.stir`, restarts it). Typing: draws once a second and
    //: takes up where it was when the keys stop. True when `step` should end here (its next turn is set).
    const parked = (live) => {
      const hold = buddy && live && atlasBlink.typing();
      if (live && !hold) return false;
      if (!hold && m.moved) M.rest(low);
      if (buddy && !hold) atlasBlink.saccade.pace(false);
      m.at = 0;
      m.timer = document.hidden ? 0 : setTimeout(step, 1000);
      return true;
    };
    //: Whether the shapes hold this turn: at rest, or dozing (L-general-3500), where the irises go on.
    const still = () => {
      const resting = atlasTailCalm.rest.sync(rig.box, low.state);
      const dozing = !resting && !!rig.box.atlasDozing;
      if (buddy && (resting || dozing)) atlasBlink.saccade.pace(dozing && !rig.box.closest(".nm-viewer-figure"));
      return resting || dozing;
    };
    //: **A rest begins or ends just after a drawn frame** (L-general-6360): asked in the task that changed the page (a dialog
    //: closed, a window restored), `rest.sync` paid for the whole page's restyle, 78 to 261 ms at 4x CPU. True when `run`
    //: waits for that frame; a wake asked for meanwhile is run in the step's place, as it does the step too.
    const waits = (run) => {
      if (m.clean || atlasBlink.typing?.() || !atlasTailCalm.rest.asks(rig.box, low.state)) return false;
      const asked = m.waiting;
      if (asked !== m.wake) m.waiting = run;
      if (!asked) {
        atlasRigWake.afterPaint(() => {
          const go = m.waiting;
          m.waiting = null;
          m.clean = true;
          try {
            go();
          } finally {
            m.clean = false;
          }
        }, 1);
      }
      return true;
    };
    const inView = (box, root) =>
      atlasMotionOK(box) && !box.classList.contains("atl-off") && !document.hidden && !root.hasAttribute("data-atlas-hidden")
      && !box.closest("#nm-buddy.nm-buddy-dragging") && !atlasTailFrame.covered(box);
    const step = () => {
      clearTimeout(m.timer);
      const box = rig.box;
      if (!box.isConnected) return void atlasTailCalm.rest.wake.delete(m.wake);
      //: **Not while a page is arriving** (L-general-1106; `uiSettlingUntil`, as `atlasRigWake.look`): `rest.sync` below asks
      //: `getAnimations`, which restyles the whole page, and the first step after Settings closed paid that (105ms at 4x).
      const arriving = (globalThis.uiSettlingUntil || 0) - performance.now();
      if (arriving > 0) {
        m.at = 0;
        m.timer = setTimeout(step, arriving + 16);
        return;
      }
      const root = document.documentElement;
      const shown = inView(box, root);
      const lite = root.hasAttribute("data-atlas-lite");
      const live = shown && !lite;
      if (shown && waits(step)) return;
      //: **The lite set still says whether it rests** (L-ui-modernisation-389: under "still" the blink, saccade, mood drift and
      //: tempo timers ran on at rest, all gated on `rest.on`, which only this step sets and which lite skipped, so it stayed false).
      if (shown && lite) atlasTailCalm.rest.sync(box, low.state);
      if (parked(live)) return;
      const now = performance.now();
      //: At rest the paths keep the shape they have; the first input starts them again (`atlasTailCalm.rest`).
      if (still()) {
        m.at = 0;
        m.g = m.gain;
        m.timer = setTimeout(step, 1000);
        return;
      }
      //: While the page scrolls the shapes hold (`atlasTailCalm.scroll`); the clock stops with them, so they take up where they were.
      if (atlasTailCalm.scroll.on) {
        m.at = 0;
        m.timer = setTimeout(step, M.tick);
        return;
      }
      //: The desk window's dress holds its shape awake too (L744, the owner 2026-11-29); the chest still swells (its own animation).
      if (document.body.classList.contains("desk-page")) {
        m.timer = setTimeout(step, M.tick);
        return;
      }
      m.targets ||= M.build(low);
      //: The calm tail's beat first, in this task (`atlasTailFrame.ride`): its reads come before the paths' writes.
      box.atlasMorphAt = now;
      const ride = box.atlasRide;
      box.atlasRide = null;
      ride?.();
      const dt = m.at ? Math.min(0.25, (now - m.at) / 1000) : 0;
      m.at = now;
      const [reach, rate] = atlasRigLower.flowByState[low.state] || [1, 1];
      const ease = 1 - Math.exp(-dt / 0.8);
      m.gain += (reach ** 0.6 - m.gain) * ease;
      m.speed += (1 / rate - m.speed) * ease;
      m.clock += dt * m.speed;
      //: Only the targets that can have moved half a device pixel since their last draw (`pass`).
      M.pass(m, M.px / M.scale(box, m, now));
      //: And the irises' step (`atlasBlink.saccade.pace`), the companion's only.
      if (buddy) atlasBlink.saccade.pace(!box.closest(".nm-viewer-figure"));
      m.moved = true;
      if (m.state !== low.state) {
        m.state = low.state;
        m.stateAt = now;
      }
      const tick = M.tickFor(now - atlasTailCalm.rest.at, now - (m.stateAt || 0));
      m.slow = tick > M.tick;
      m.timer = setTimeout(step, tick);
    };
    clearTimeout(m.timer);
    m.timer = setTimeout(step, 1500);
    atlasTailCalm.rest.wake.delete(m.wake);
    m.wake = () => {
      //: A figure that is gone takes its waker with it: kept, every figure ever drawn stayed in memory with its thousand nodes.
      if (!rig.box.isConnected) return void atlasTailCalm.rest.wake.delete(m.wake);
      //: An input's wake in the window waits it out, as the step does (it syncs the rest by the same `getAnimations`).
      const arriving = (globalThis.uiSettlingUntil || 0) - performance.now();
      if (arriving > 0) {
        clearTimeout(m.wakeLater);
        m.wakeLater = setTimeout(m.wake, arriving + 16);
        return;
      }
      if (waits(m.wake)) return;
      atlasTailCalm.rest.sync(rig.box, low.state);
      //: The pacer (avatars.js) sleeps a second at a time while it rests; input starts its next beat now.
      atlasTailCalm.rest.pacer?.();
      if ((m.at === 0 || m.slow) && m.targets) step();
    };
    m.wake.box = rig.box;
    atlasTailCalm.rest.wake.add(m.wake);
  };
})();
