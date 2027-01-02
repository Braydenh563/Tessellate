// graph-3d.js: the Galaxy and the Brain (L-graph-2803), two of the map's layouts, in three dimensions. Fetched when one is
// chosen (`graphLayout.solid`, the `graph3d` bundle). The places are graph-3d-shape.js's and the paint graph-3d-paint.js's;
// here are the camera, the pointer, the names and what the map's own parts read. Each frame writes where every note
// stands on the screen into `node.x`, `node.y` and `node.r` with the map's own zoom at rest, so the hover card, a click,
// the note menu, the lasso, the search, the arrow keys and the picture export work here as they do on every other layout.
(() => {
  const S = window.Graph3d;
  const GC = window.GraphCanvasKit;
  const { gcTab: s, gcStill, gcRequestDraw } = GC;
  //: Each view's own numbers: `far` how much the back fades, `hold` the angles it may be tipped to, `bend` how far its links
  //: bow (up from the ground, or in towards the middle), `reach` how far behind the middle a note is still named,
  //: `dots` the share of the view its dots cover, `haze` how much of their strength the links keep when they are hundreds.
  const LOOK = {
    galaxy: { dots: 0.05, far: 0.5, reach: 0.9, stars: 700, dust: 1900 },
    brain: { dots: 0.034, far: 0.72, reach: 0.05, bend: -0.55, cloud: 7000 },
    islands: { dots: 0.04, far: 0.4, reach: 0.9, bend: 0.32, hold: [0.16, 1.4] },
    city: { dots: 0.05, haze: 0.5, far: 0.45, reach: 0.9, bend: 0.3, hold: [0.14, 1.4] },
    spiral: { dots: 0.034, haze: 0.45, far: 0.62, reach: 0.2, bend: -0.5, hold: [-0.9, 1.2] },
    ocean: { dots: 0.038, haze: 0.8, far: 0.4, reach: 0.9, hold: [-0.25, 1.2] },
  };
  const NEAREST = 0.45; // how close the camera comes to the middle, in the scene's own units (it is 2 across)
  const LEAVE = 1.8; // and how many times further off than the whole scene needs
  const TURN = 0.0055; // radians a pixel dragged
  const GLIDE_MS = 420;
  const HIDDEN = -99999; // a note behind the camera is off the view for everything that reads its place
  const NAME = { size: 12, high: 18, pad: 5, dot: 12 };
  const FLAT = { x: 0, y: 0, k: 1 }; // the map's own zoom, at rest while a scene is up
  const FRESH_MS = 7 * 86400000; // a note changed within a week glows wider
  const SIGNAL_MS = 2600; // how long lights run along the links of a note newly pointed at
  const cams = {}; // where each view was left, for as long as the page is open
  let paint = null; // one painter for the two views; `free` lets it go
  const dark = () => { const ink = d3.rgb(GC.s.gcTokens.ink); return ink.r + ink.g + ink.b > 384; };
  const mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
  const parts = (colour) => { const c = d3.rgb(colour); return [c.r / 255, c.g / 255, c.b / 255]; };
  const smooth = (v) => { const t = S.clamp((v + 0.35) / 0.9, 0, 1); return t * t * (3 - 2 * t); };
  const boxEl = () => document.getElementById("graph-box");

  class Solid {
    constructor(kind, notes, info, cam = null) {
      this.kind = kind;
      this.by = prefs.get("graph-orbits", null) === "age" ? "age" : "links";
      const told = notes.map((n) => ({
        id: String(n.id), category: n.category || "", links: info?.degree?.get(n.id) || 0, at: Date.parse(n.created_at || "") || 0,
        at2: Date.parse(n.edited_at || n.updated_at || n.created_at || "") || 0, words: n.words || 0,
      }));
      const spots = new Map(notes.map((n, i) => [n.id, i]));
      const pairs = notes.flatMap((n, i) => [...(info?.near?.get(n.id) || [])].map((id) => [i, spots.get(id)]).filter(([, j]) => j > i));
      Object.assign(this, kind === "galaxy" ? S.galaxy(told, this.by) : S[kind](told, pairs));
      this.look3d = LOOK[kind];
      this.told = told;
      this.fresh = !cam && !cams[kind];
      this.cam = cam || (cams[kind] ||= { ...S.camera(kind), ox: 0, oy: 0, fit: 3 });
      this.recent = told.map((n) => Date.now() - n.at2 < FRESH_MS);
      this.lit = new Float32Array(notes.length).fill(1);
      this.depth = new Float32Array(notes.length);
      this.names = new Map();
      this.widths = new Map();
      this.best = told.map((_, i) => i).sort((a, b) => told[b].links - told[a].links || told[b].at - told[a].at);
    }

    // --- the camera -----------------------------------------------------------
    lens(cam = this.cam) {
      const { w, h } = s.dims;
      return S.lens(cam, { w, h, cx: w / 2 + cam.ox, cy: h / 2 + cam.oy });
    }
    limits() {
      return [NEAREST, Math.max(3, this.cam.fit * LEAVE)];
    }
    //: Moves the camera to `to` (any of its numbers), the short way round; at once with less motion.
    go(to, ms = GLIDE_MS) {
      this.spin = null;
      if (to.yaw !== undefined) to.yaw = S.nearTurn(this.cam.yaw, to.yaw);
      if (gcStill() || ms <= 0) {
        Object.assign(this.cam, to);
        this.move = null;
      } else this.move = { from: { ...this.cam }, to, at: performance.now(), ms };
      this.limitsShown();
      gcRequestDraw(s, true);
    }
    //: The camera a frame on; whether it is still on its way.
    step(now) {
      if (this.move) {
        const { from, to, at, ms } = this.move;
        const t = S.clamp((now - at) / ms, 0, 1);
        const e = t < 0.5 ? 4 * t * t * t : 1 - (2 - 2 * t) ** 3 / 2;
        for (const key of Object.keys(to)) this.cam[key] = from[key] + (to[key] - from[key]) * e;
        if (t < 1) return true;
        this.move = null;
        this.limitsShown();
      }
      if (this.spin) {
        const dt = Math.min(64, now - this.spin.at);
        const { yaw, pitch } = this.spin;
        this.turn(yaw * dt, pitch * dt);
        const slow = Math.exp(-dt / 240);
        this.spin = Math.hypot(yaw, pitch) * slow > 0.00004 ? { yaw: yaw * slow, pitch: pitch * slow, at: now } : null;
        return Boolean(this.spin);
      }
      return false;
    }
    turn(yaw, pitch) {
      this.cam.yaw += yaw;
      this.cam.pitch = this.tip(this.cam.pitch + pitch);
    }
    //: A pitch this view may stand at: ground seen from below is no picture.
    tip(pitch) {
      return S.clamp(pitch, ...(this.look3d.hold || [-1.45, 1.45]));
    }
    //: Turned to a note, a view that is read from above stays above.
    level(turn) {
      if (this.kind === "galaxy") turn.pitch = S.clamp(this.cam.pitch, 0.45, 1.1);
      else if (this.look3d.hold) turn.pitch = this.kind === "spiral" ? this.tip(turn.pitch) : this.tip(this.cam.pitch);
      return turn;
    }
    //: The whole view (or some of its notes) in the room the bars and panels leave, as `frameTree` does for a flat one.
    //: The next fit brings back the height the scene is looked at from: tipped to its edge, a scene is a line.
    upright() {
      this.righted = S.camera(this.kind).pitch;
    }
    frame(instant = false, some = null) {
      if (!s.nodes.length || !s.dims.w) return;
      const ins = GC.gcFitInsets(s, false);
      const { w, h } = s.dims;
      const edge = Math.min(46, w * 0.06);
      const room = { left: ins.left + edge, top: Math.max(ins.top, S.key.under()) + 26, right: w - ins.right - edge, bottom: h - ins.bottom - 26 };
      const pitch = this.righted ?? this.move?.to.pitch ?? this.cam.pitch;
      this.righted = null;
      //: Fitted at the angle the camera lands on: a fit during the opening turn measured the one it was passing, and the
      //: Galaxy came to rest 33 px into the legend.
      const turned = this.move?.to.yaw;
      const angle = { yaw: turned ?? this.cam.yaw, pitch };
      const whole = S.fit({ ...this.cam, ...angle }, { w, h, cx: w / 2, cy: h / 2 }, this.outline(), room);
      whole.cx += this.aside(whole, room.right, angle);
      const to = { ...(turned !== undefined && { yaw: turned }), pitch, dist: whole.dist, x: 0, y: 0, z: 0, ox: whole.cx - w / 2, oy: whole.cy - h / 2 };
      this.cam.fit = whole.dist;
      if (some && some.length < s.nodes.length) Object.assign(to, this.near(some));
      else s.userZoomed = false;
      const first = s.canvas.style.opacity === "0" || !s.fittedOnce;
      s.fittedOnce = true;
      s.fitCheck = 0;
      GC.gcSetAutoFitDone(s, true);
      if (this.fresh && !instant && !gcStill()) {
        //: The first look at a view comes in from a little further round.
        this.fresh = false;
        const { yaw } = this.cam;
        Object.assign(this.cam, to, { yaw: yaw - 0.7, dist: whole.dist * 1.35 });
        this.go({ ...to, yaw }, 900);
      } else this.go(to, instant || first ? 0 : GLIDE_MS);
      GC.gcReveal(s);
    }
    //: How far right a fitted scene moves so that none of its notes is under the key in the corner, as far as there is room.
    aside(whole, right, angle) {
      const key = S.key.box();
      if (!key) return 0;
      const eye = S.lens({ ...this.cam, ...angle, x: 0, y: 0, z: 0, dist: whole.dist }, { ...s.dims, cx: whole.cx, cy: whole.cy });
      const out = [0, 0, 0];
      const all = this.outline();
      let [by, end] = [0, 0];
      for (let i = 0; i < all.length; i += 3) if (eye.see(all[i], all[i + 1], all[i + 2], out)) {
        end = Math.max(end, out[0]);
        if (i < this.at.length && out[1] < key.bottom + 14) by = Math.max(by, key.right + 14 - out[0]);
      }
      return S.clamp(by, 0, Math.max(0, right - end));
    }
    //: What a fit has to hold: the notes, and for the Brain the whole of its shape.
    outline() {
      if (this.kind === "galaxy") return this.at;
      this.hull ||= this.kind === "brain" ? Float32Array.of(...this.at, ...S.brainCloud(900).pos) : this.solidHull();
      return this.hull;
    }
    //: The corners a solid scene reaches: its faces' own points, thinned, and its notes.
    solidHull() {
      const pos = this.faces?.pos || [];
      const out = [...this.at];
      //: Never every third point: that is the same corner of each face, and a round floor would be all middle.
      let step = Math.max(1, Math.ceil(pos.length / 3 / 1500));
      if (step % 3 === 0) step += 1;
      const skip = step * 3;
      for (const { from } of [...(this.lines || []), ...(this.signs || []).map((sign) => ({ from: sign.at }))]) out.push(...from);
      for (let i = 0; i < pos.length; i += skip) out.push(pos[i], pos[i + 1], pos[i + 2]);
      //: And the furthest corner each way, which a thinned run can miss: a city's floor has four.
      for (let k = 0; k < 8; k += 1) {
        const [a, b] = [Math.cos((k / 8) * S.TAU), Math.sin((k / 8) * S.TAU)];
        let far = 0;
        for (let i = 3; i < pos.length; i += 3) if (pos[i] * a + pos[i + 2] * b > pos[far] * a + pos[far + 2] * b) far = i;
        out.push(...pos.slice(far, far + 3));
      }
      return Float32Array.from(out);
    }
    //: Where to stand to look at some notes: over their middle, near enough to read them.
    near(notes) {
      const mid = [0, 0, 0];
      for (const node of notes) for (let k = 0; k < 3; k += 1) mid[k] += (this.at[node._i3 * 3 + k] || 0) / notes.length;
      let wide = 0;
      for (const node of notes) wide = Math.max(wide, Math.hypot(...mid.map((v, k) => (this.at[node._i3 * 3 + k] || 0) - v)));
      const turn = this.level(S.facing(...mid));
      return { ...turn, x: mid[0] * 0.7, y: mid[1] * 0.7, z: mid[2] * 0.7, dist: S.clamp(wide * 3 + 0.5, 0.9, this.cam.fit) };
    }
    //: Turns to a note that is round the back or off the view, and leaves the camera be when the note can be seen.
    look(node, always = false) {
      const i = node?._i3;
      if (i === undefined) return false;
      const p = [this.at[i * 3], this.at[i * 3 + 1], this.at[i * 3 + 2]];
      const [out, m] = [[0, 0, 0], 48];
      const seen = this.lens().see(...p, out) && out[0] > m && out[1] > m && out[0] < s.dims.w - m && out[1] < s.dims.h - m;
      if (!always && seen && out[2] < this.cam.dist + 0.1) return true;
      s.userZoomed = true;
      //: By how near it will be: from the whole scene in one go, the deepest note ended under the legend.
      const dist = always ? Math.min(this.cam.dist, always) : this.cam.dist;
      const near = dist < this.cam.fit * 0.8 ? 0.8 : 0;
      const turn = this.level(S.facing(...p));
      this.go({ ...turn, ox: 0, oy: 0, x: p[0] * near, y: p[1] * near, z: p[2] * near, dist });
      return true;
    }
    //: Nearer or further by `factor`, keeping what is under `at` (the pointer) where it is.
    zoomBy(factor, at = null, glide = true) {
      const cam = this.cam;
      const [lo, hi] = this.limits();
      const from = this.move?.to.dist ?? cam.dist;
      const dist = S.clamp(from / factor, lo, hi);
      s.userZoomed = true;
      if (dist === from) return this.limitsShown();
      const to = { dist };
      if (at) {
        const { focal, view, turn: t } = this.lens();
        const [across, up] = [((at[0] - view.cx) / focal) * (from - dist), ((view.cy - at[1]) / focal) * (from - dist)];
        [to.x, to.y, to.z] = [cam.x + t[0] * across + t[3] * up, cam.y + t[1] * across + t[4] * up, cam.z + t[2] * across + t[5] * up];
      }
      //: Going out, the middle of the scene comes back to the middle of the view.
      const keep = dist > from ? S.clamp((cam.fit - dist) / Math.max(0.01, cam.fit - from), 0, 1) : 1;
      for (const key of ["x", "y", "z"]) to[key] = S.clamp((to[key] ?? cam[key]) * keep, -1.1, 1.1);
      this.go(to, glide ? 200 : 0);
    }
    pan(dx, dy) {
      const { focal, turn: t } = this.lens();
      const [across, up] = [(-dx * this.cam.dist) / focal, (dy * this.cam.dist) / focal];
      ["x", "y", "z"].forEach((key, i) => { this.cam[key] = S.clamp(this.cam[key] + t[i] * across + t[i + 3] * up, -1.1, 1.1); });
    }
    //: The map's own moves (`graphGlide`), as this view makes them.
    glide(method, [first, second]) {
      if (method === "scaleBy") return this.zoomBy(first);
      if (method === "translateBy") {
        s.userZoomed = true;
        return this.go({ yaw: this.cam.yaw - first * TURN, pitch: this.tip(this.cam.pitch + second * TURN) }, 150);
      }
      const [x, y] = method === "translateTo" ? [first, second] : first.invert([s.dims.w / 2, s.dims.h / 2]);
      const node = s.nodes.find((n) => Math.hypot(n.x - x, n.y - y) < 1);
      if (node) this.look(node);
    }
    limitsShown() {
      const [lo, hi] = this.limits();
      const dist = this.move?.to.dist ?? this.cam.dist;
      GC.gcZoomLimits(dist <= lo * 1.001 ? Infinity : dist >= hi * 0.999 ? 0 : 1, 0.5);
    }

    // --- what the painter holds ----------------------------------------------
    //: The scene's points and links as the painter wants them, made again only when what they show has changed.
    load(edges) {
      const tokens = GC.s.gcTokens;
      const key = [s.epoch, s.timeCutoff ?? "", gcStill()].join("|");
      if (this.key === key && this.tokens === tokens && this.painter === paint) return;
      if (!this.still && this.key) S.key.changed();
      Object.assign(this, { key, tokens, painter: paint, litFor: undefined });
      const night = dark();
      this.night = night;
      this.inks = s.nodes.map((node) => parts(GC.gcLodInk(s, node.colour)));
      const ink = parts(tokens.ink);
      const less = gcStill() ? 0.4 : 1;
      const scenery = { galaxy: () => this.sky(ink, night, less), brain: () => this.cloud(ink, night, less) }[this.kind];
      const points = scenery ? scenery() : [this.lights(ink, night)];
      const crowd = S.clamp((edges.length - 100) / 400, 0, 1);
      const thin = (this.faces ? 0.7 : 1) * (1 - crowd * (1 - (this.look3d.haze || 1)));
      const strong = thin * S.clamp(9 / Math.sqrt(edges.length || 1), 0.16, 0.62) * (night ? 1 : 1.15);
      const lines = edges.filter((e) => this.shows(e.source) && this.shows(e.target)).flatMap((e) => this.line(e, strong, edges.length));
      paint.load({ points, lines: [...this.orbits(ink, night), ...this.rails(ink, night), ...lines], faces: this.ground3d(ink, night) });
      this.ringTold = null;
      if (!this.still) S.tour.settle(this);
    }
    shows(node) {
      return node?._i3 !== undefined && GC.gcVisibleAtTime(node, s);
    }
    //: The points a link runs through: straight, or bowed over the ground or in towards the middle (`bend`). A notebook of
    //: many links has fewer pieces to each.
    way(source, target, many = s.edges.length) {
      const [a, b] = [source, target].map(({ _i3: i }) => this.at.subarray(i * 3, i * 3 + 3));
      const { bend } = this.look3d;
      const pieces = bend ? (many > 1200 ? 3 : many > 300 ? 5 : 9) : 1;
      if (pieces === 1) return [a, b];
      const far = Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
      const mid = [0, 1, 2].map((k) => (a[k] + b[k]) / 2);
      if (bend > 0) mid[1] = Math.max(a[1], b[1]) + far * bend;
      else [mid[0], mid[1], mid[2]] = mid.map((v, k) => (this.kind === "spiral" && k === 1 ? v : v * (1 + bend)));
      return Array.from({ length: pieces + 1 }, (_, n) => {
        const t = n / pieces;
        return [0, 1, 2].map((k) => (1 - t) ** 2 * a[k] + 2 * t * (1 - t) * mid[k] + t * t * b[k]);
      });
    }
    line({ source, target }, alpha, many) {
      const points = this.way(source, target, many);
      const [from, to] = [this.inks[source._i3], this.inks[target._i3]];
      const ink = (n) => [...mix(from, to, n / (points.length - 1)), alpha];
      return points.slice(1).map((p, n) => ({ from: points[n], to: p, inks: [ink(n), ink(n + 1)] }));
    }
    //: The thin lines a scene draws itself: the ocean's depths, the edge of the stair.
    rails(ink, night) {
      return (this.lines || []).map(({ from, to, alpha }) => ({ from, to, inks: Array(2).fill([...ink, alpha * (night ? 0.7 : 0.6)]) }));
    }
    //: The colours of the parts that are no note's, from the page's own: ground, water, floor and lamplight.
    tones(ink, night) {
      const page = this.page();
      const accent = parts(GC.s.gcTokens.accent);
      const water = mix(page, mix(accent, [0.1, 0.55, 0.8], 0.8), night ? 0.34 : 0.42);
      return {
        [S.TONE.land]: this.kind === "spiral" ? mix(page, ink, 0.1) : mix(page, [0.86, 0.74, 0.52], night ? 0.55 : 0.8),
        [S.TONE.water]: water,
        [S.TONE.floor]: this.kind === "ocean" ? mix(water, [0.86, 0.78, 0.6], night ? 0.22 : 0.65) : mix(page, ink, night ? 0.1 : 0.14),
        [S.TONE.light]: this.kind === "city" ? (night ? [1, 0.88, 0.58] : [1, 0.97, 0.82]) : mix(water, [1, 1, 1], night ? 0.55 : 0.75),
      };
    }
    page() {
      GC.gcLodInk(s, GC.s.gcTokens.ink); // reads the page's own ground
      return (GC.s.gcTokens.ground || [18, 20, 28]).map((v) => v / 255);
    }
    //: A scene's parts without those of a note the time slider has not reached: a building goes with its note.
    present(parts3, corners) {
      if (s.timeCutoff == null || !parts3.whose) return parts3;
      const kept = [];
      parts3.whose.forEach((i, k) => { if (i < 0 || GC.gcVisibleAtTime(s.nodes[i], s)) kept.push(k); });
      const run = corners * 3;
      const out = { pos: new Float32Array(kept.length * run) };
      kept.forEach((k, n) => out.pos.set(parts3.pos.subarray(k * run, (k + 1) * run), n * run));
      for (const [name, all] of Object.entries(parts3)) {
        if (name === "pos" || !all.length) out[name] ??= all;
        else if (all.length === parts3.whose.length) out[name] = all.constructor.from(kept, (k) => all[k]);
        else out[name] = Float32Array.from(kept.flatMap((k) => [...all.subarray(k * corners, (k + 1) * corners)]));
      }
      return out;
    }
    lights(ink, night) {
      const { pos, tint, size, alpha } = this.present(this.points, 1);
      const tones = this.tones(ink, night);
      const rgba = new Float32Array(size.length * 4);
      for (let i = 0; i < size.length; i += 1) {
        const own = tint[i] === S.TONE.water ? mix(tones[S.TONE.water], tones[S.TONE.light], 0.5) : tint[i] < 0 ? tones[tint[i]] : this.inks[tint[i]];
        rgba.set([...own, alpha[i]], i * 4);
      }
      return { pos, rgba, size };
    }
    //: The solid parts, each in its note's own colour or a tone of the page, already lit.
    ground3d(ink, night) {
      if (!this.faces) return null;
      const { pos, tint, light, shade, closed } = this.present(this.faces, 3);
      const [page, tones] = [this.page(), this.tones(ink, night)];
      const soft = { islands: 0.62, city: night ? 0.5 : 0.78, spiral: 0.45, ocean: 0.5 }[this.kind];
      const rgb = new Float32Array(light.length * 9); // a colour a corner
      const known = new Map();
      for (let i = 0; i < light.length; i += 1) {
        const key = tint[i];
        if (!known.has(key)) known.set(key, key < 0 ? tones[key] : mix(page, this.inks[key], soft));
        const own = known.get(key);
        for (let k = 0; k < 9; k += 1) rgb[i * 9 + k] = S.clamp(own[k % 3] * (light[i] + shade[i * 3 + Math.floor(k / 3)]), 0, 1);
      }
      return { pos, rgb, closed };
    }
    //: Each orbit as a thin line, so a note is seen to stand on one.
    orbits(ink, night) {
      const around = 72;
      const own = [...ink, night ? 0.2 : 0.24];
      const spot = (r, k) => [Math.cos((k / around) * S.TAU) * r, 0, Math.sin((k / around) * S.TAU) * r];
      return this.rings.filter((ring) => ring.r > 0.05).flatMap(({ r }) => Array.from({ length: around }, (_, k) => ({ from: spot(r, k), to: spot(r, k + 1), inks: [own, own] })));
    }
    sky(ink, night, less) {
      const roll = S.dice(3);
      const { dust, stars } = LOOK.galaxy;
      const count = Math.round(S.clamp(dust + this.told.length * 2.4, dust, 5200) * less);
      const cloud = S.dust(this.at, this.rings, count);
      const paints = (n, tone, size) => {
        const [rgba, sizes] = [new Float32Array(n * 4), new Float32Array(n)];
        for (let i = 0; i < n; i += 1) {
          rgba.set(tone(i, roll()), i * 4);
          sizes[i] = size(roll());
        }
        return { rgba, size: sizes };
      };
      const soft = mix(ink, parts(GC.s.gcTokens.accent), 0.45);
      const far = S.stars(Math.round(stars * less));
      return [
        this.haze(night),
        { pos: far, ...paints(far.length / 3, (i, t) => [...mix(ink, soft, t), (night ? 0.35 : 0.14) + t * t * (night ? 0.65 : 0.3)], (t) => 0.03 + 0.07 * t ** 6) },
        { pos: cloud.pos, ...paints(count, (i, t) => [...(cloud.tint[i] >= 0 ? this.inks[cloud.tint[i]] : soft), (night ? 0.3 : 0.26) + 0.4 * t * t], (t) => 0.006 + 0.012 * t ** 3) },
      ];
    }
    //: The glow behind the Galaxy's notes, in their own colours: a category's arm is seen before a dot of it is.
    haze(night) {
      const seen = this.told.map((_, i) => i).filter((i) => GC.gcVisibleAtTime(s.nodes[i], s));
      const many = Math.min(seen.length, 12);
      const pick = Array.from({ length: many }, (_, k) => seen[Math.floor((k * seen.length) / many)]);
      const rgba = Float32Array.from(pick.flatMap((i) => [...this.inks[i], night ? 0.16 : 0.13]));
      return { pos: Float32Array.from(pick.flatMap((i) => [...this.at.subarray(i * 3, i * 3 + 3)])), rgba, size: new Float32Array(many).fill(0.34) };
    }
    //: The brain's own points, each with a little of the colour of the notes nearest it, so a category's part is seen.
    cloud(ink, night, less) {
      const { pos, shade } = S.brainCloud(Math.round(LOOK.brain.cloud * less));
      const n = this.told.length;
      const some = Array.from({ length: Math.min(n, 260) }, (_, i) => Math.floor((i * n) / Math.min(n, 260)));
      const rgba = new Float32Array(shade.length * 4);
      const size = new Float32Array(shade.length);
      const muted = parts(GC.s.gcTokens.muted);
      for (let i = 0; i < shade.length; i += 1) {
        let [near, best] = [-1, 0.09];
        for (const j of some) {
          const d = (pos[i * 3] - this.at[j * 3]) ** 2 + (pos[i * 3 + 1] - this.at[j * 3 + 1]) ** 2 + (pos[i * 3 + 2] - this.at[j * 3 + 2]) ** 2;
          if (d < best) [near, best] = [j, d];
        }
        const own = mix(muted, ink, shade[i] * 0.4);
        rgba.set([...(near < 0 ? own : mix(own, this.inks[near], 0.5)), (night ? 0.12 : 0.16) + 0.42 * shade[i]], i * 4);
        size[i] = 0.007 + 0.006 * shade[i];
      }
      return [{ pos, rgba, size }];
    }

    // --- a frame ----------------------------------------------------------------
    //: Where every note is on the screen and how big, written on the notes themselves for the rest of the map to read.
    project(eye) {
      const { w, h } = s.dims;
      if (!this.base) {
        s.nodes.forEach((node, i) => { node._i3 = i; });
        this.base = Float32Array.from(s.nodes, (node) => node.r);
        let area = 0;
        for (const r of this.base) area += Math.PI * r * r;
        this.crowd = area;
      }
      //: Dots over a share of the view (`dots`), whatever their count, when the whole scene is in it.
      const scale = S.clamp(Math.sqrt((w * h * this.look3d.dots) / this.crowd), 0.2, 1) * this.cam.fit;
      const out = [0, 0, 0];
      for (let i = 0; i < s.nodes.length; i += 1) {
        const node = s.nodes[i];
        const seen = eye.see(this.at[i * 3], this.at[i * 3 + 1], this.at[i * 3 + 2], out);
        [node.x, node.y] = seen ? out : [HIDDEN - i * 9, HIDDEN];
        node.r = seen ? S.clamp((this.base[i] * scale) / out[2], 1.8, 30) : 1;
        //: A building's light is no wider than its roof.
        if (this.foot && seen) node.r = S.clamp((this.half * 0.62 * eye.focal) / out[2], 1.8, node.r);
        node._grow = 0;
        this.depth[i] = out[2];
      }
      s.dotScale = 1;
      s.quadtreeDirty = true;
    }
    //: Every note's own fade toward lit or dimmed, and the notes far first, as the painter's run of numbers.
    notes(hl, dt) {
      const rate = gcStill() || !GC.s.gcTokens.fadeMs ? 1 : S.clamp(dt / GC.s.gcTokens.fadeMs, 0, 1);
      const { far } = this.look3d;
      const order = [];
      let easing = false;
      s.nodes.forEach((node, i) => {
        node._dim = !(hl.searchOk(node) && hl.hoverOk(node.id));
        const want = node._dim ? 0 : 1;
        const gap = want - this.lit[i];
        this.lit[i] = Math.abs(gap) <= rate ? want : this.lit[i] + Math.sign(gap) * rate;
        node._lit = this.lit[i];
        if (this.lit[i] !== want) easing = true;
        const off = node.x < -60 || node.y < -60 || node.x > s.dims.w + 60 || node.y > s.dims.h + 60;
        if (!off && GC.gcVisibleAtTime(node, s)) order.push(i);
      });
      order.sort((a, b) => this.depth[b] - this.depth[a]);
      const run = new Float32Array(order.length * S.NOTE);
      order.forEach((i, k) => {
        const node = s.nodes[i];
        const behind = 1 - (node._dim ? 1 : 0.8) * far * smooth(this.depth[i] - this.cam.dist);
        const alpha = (0.16 + 0.84 * this.lit[i]) * (node.type === "unresolved" ? 0.5 : 1) * behind;
        run.set([node.x, node.y, node.r, ...this.inks[i], alpha, this.lit[i] > 0.5 && node.r > 2.6 && !this.foot ? (this.recent[i] ? 2 : 1) : 0], k * 8);
      });
      return { run, order, easing };
    }
    //: The links of the note pointed at (or the keyboard's, or the open card's), lit over the rest.
    light(id) {
      const line = s.hoverEdge && this.shows(s.hoverEdge.source) ? s.hoverEdge : null;
      const key = `${id ?? ""}|${line ? `${line.source.id}>${line.target.id}` : ""}|${this.key}`;
      if (this.litFor === key) return;
      this.litFor = key;
      const own = id == null ? (line ? [line] : []) : s.edges.filter((e) => (e.source.id === id || e.target.id === id) && this.shows(e.source) && this.shows(e.target));
      this.lively = id == null || gcStill() ? null : { own: own.slice(0, 40), id, at: performance.now() };
      paint.light(own.flatMap((e) => this.line(e, 0.95, 1)));
    }
    //: Lights running out along the links of the note pointed at, twice, and then the view is at rest again.
    signals(ctx, eye, now) {
      const { lively } = this;
      //: A frame starts before the pointer event it draws: its clock may be a little behind `at`.
      const t = lively ? Math.max(0, now - lively.at) / SIGNAL_MS : 1;
      if (t >= 1) return false;
      const out = [0, 0, 0];
      ctx.fillStyle = GC.s.gcTokens.ink;
      ctx.globalAlpha = Math.min(1, (1 - t) * 4);
      for (const { source, target } of lively.own) {
        const way = this.way(source, target, 1);
        const run = source.id === lively.id ? (t * 2) % 1 : 1 - ((t * 2) % 1);
        const k = Math.min(way.length - 2, Math.floor(run * (way.length - 1)));
        const f = run * (way.length - 1) - k;
        if (!eye.see(...mix([...way[k]], way[k + 1], f), out)) continue;
        ctx.beginPath();
        ctx.arc(out[0], out[1], 2.2, 0, S.TAU);
        ctx.fill();
      }
      ctx.globalAlpha = 1;
      return true;
    }
    ground(ctx) {
      const { w, h } = s.dims;
      ctx.clearRect(0, 0, w, h);
      if (!this.night || this.kind !== "galaxy") return;
      const page = this.page().map((v) => v * 255);
      const sky = ctx.createRadialGradient(w / 2 + this.cam.ox, h / 2 + this.cam.oy, 0, w / 2, h / 2, Math.hypot(w, h) * 0.6);
      const glow = parts(GC.s.gcTokens.accent).map((v) => v * 255);
      sky.addColorStop(0, d3.rgb(...mix(page, glow, 0.13)).toString());
      sky.addColorStop(0.45, d3.rgb(...mix(page.map((v) => v * 0.7), glow, 0.05)).toString());
      sky.addColorStop(1, d3.rgb(...mix(page.map((v) => v * 0.4), glow, 0.03)).toString());
      ctx.fillStyle = sky;
      ctx.fillRect(0, 0, w, h);
    }
    paint(ctx, eye, run, dim, sharp = s.dpr) {
      const { w, h } = s.dims;
      //: The live picture at up to two pixels a point; an export asks for its own (`gcExportPng`).
      const dpr = Math.min(sharp, ctx.canvas === s.canvas ? (gcStill() ? 1.5 : 2) : 4);
      paint.size(w, h, dpr);
      const calls = paint.draw(eye, {
        notes: run, dpr, dim, far: this.look3d.far, fog: this.page(), wide: s.nodes.length > 300 ? 1 : 1.4,
        rim: parts(GC.s.gcTokens.card), halo: GC.look ? -1 : this.night ? 0.5 : 0.28,
      });
      ctx.drawImage(paint.canvas, 0, 0, w, h);
      return calls;
    }
    draw() {
      const started = performance.now();
      const ctx = s.ctx;
      GC.gcHoverLayerHide(s);
      s.bubbles = null;
      s.lightDrawn = true;
      this.take();
      const moving = this.step(started);
      const deep = Boolean(this.faces);
      if (paint && (paint.lost() || paint.deep !== deep)) this.free(true);
      paint ||= S.painter({ plain: S.plain, deep });
      const eye = this.lens();
      this.project(eye);
      this.load(s.edges);
      const hl = GC.gcHighlight(s);
      const { run, order, easing } = this.notes(hl, Math.min(80, started - (this.drawnAt || 0)));
      this.drawnAt = started;
      const open = typeof graphPopupId === "undefined" ? null : graphPopupId;
      this.light(s.hoveredId ?? GC.gcKeyboardId(s) ?? open ?? this.guest);
      ctx.setTransform(s.dpr, 0, 0, s.dpr, 0, 0);
      this.ground(ctx);
      const calls = this.paint(ctx, eye, run, hl.hovering || hl.active ? 0.28 : 1);
      const running = this.signals(ctx, eye, started);
      const marks = this.marks(ctx, hl, order, open);
      const fading = this.said(ctx, eye, hl, order, marks, started);
      this.end(started, calls, moving || easing || fading || running);
    }
    //: This view's frame is the map's: its zoom at rest, its pointer wired, its words said.
    take() {
      if (s.transform?.k !== 1 || s.transform.x || s.transform.y) s.svg.interrupt();
      s.transform = s.canvas.__zoom = d3.zoomIdentity;
      if (s.solid === this) return;
      s.solid = this;
      wire();
      this.limitsShown();
    }
    end(started, calls, busy) {
      GC.gcHoverCardFrame(s);
      if (graphPopupId !== null) placeGraphPopup();
      const ms = performance.now() - started;
      Object.assign(s.timing, { lastFrame: ms, frames: s.timing.frames + 1, calls, painter: paint.kind });
      if (!s.timing.firstFrame && s.timing.dataAt) s.timing.firstFrame = performance.now() - s.timing.dataAt;
      s.sceneStale = false;
      if (busy && s.ctx.canvas === s.canvas) gcRequestDraw(s, true);
    }
    //: The rings the flat map draws (the lasso, the selection, a trace, a match, the note in hand), by the same code.
    marks(ctx, hl, order, open) {
      GC.gcDrawTrace(ctx, 1, s);
      const keyboard = GC.gcKeyboardId(s);
      const ringed = [];
      const marked = [];
      for (const i of order) {
        const node = s.nodes[i];
        const focused = node.id === keyboard || node.id === open || node.id === hl.current || node.id === graphFocusModeId || node.id === this.guest;
        const matched = hl.active && hl.searchOk(node);
        const onPath = Boolean(hl.onPath?.has(node.id));
        node._marked = focused;
        if (focused || matched) marked.push(i);
        if (focused || matched || onPath || (node.r >= 5 && (node.pinned || !GC.gcIsNote(node)))) ringed.push({ node, focused, ringFade: 1, matched, onPath, dim: node._dim });
      }
      GC.gcDrawRings({ s, ctx, k: 1, over: false, litAlpha: (lit) => 0.2 + 0.8 * (lit ?? 1) }, ringed);
      const pointed = s.hoveredId == null ? null : s.byId.get(s.hoveredId);
      if (pointed && pointed.x > HIDDEN) GC.gcHoverMark.draw(ctx, pointed, 1, 1, s.dpr);
      ctx.globalAlpha = 1;
      return marked;
    }

    // --- the names ----------------------------------------------------------------
    //: The dots whose names are wanted, most wanted first: the one pointed at and the marked, its links, the last frame's.
    wanted(on, pointed, marked, most) {
      const wants = [pointed, ...marked.sort((a, b) => this.depth[a] - this.depth[b])];
      if (!on) return wants;
      if (pointed !== undefined) wants.push(...[...(s.adj.get(s.hoveredId) || new Map()).keys()].map((id) => s.byId.get(id)?._i3));
      wants.push(...this.names.keys(), ...this.best.slice(0, most * 12));
      return wants;
    }
    //: What each of them asks a seat for: its words, their room, and whether it must be said.
    asking(ctx, shown, wants, pointed, most) {
      const [list, asked] = [[], new Set()];
      //: The same dots are kept clear in every frame, and the last frame's names go first: what has a seat keeps it.
      const top = new Set(this.best.slice(0, most));
      const { reach } = this.look3d;
      for (const i of wants) {
        if (i === undefined || asked.has(i) || !shown.has(i)) continue;
        asked.add(i);
        const node = s.nodes[i];
        const must = i === pointed || node._marked;
        if (!must && (node._dim || this.depth[i] > this.cam.dist + reach)) continue;
        const text = GC.gcLabelText(node, s);
        list.push({ i, x: node.x, y: node.y, r: node.r, w: this.wide(ctx, text), text, must, hold: must || top.has(i) });
      }
      return list;
    }

    //: The names there is room for, most wanted first. Each stands on a plate of the card's colour, so it reads over
    //: whatever turns behind it, and none covers another (`seat`).
    said(ctx, eye, hl, order, marked, now) {
      const view = eye.view;
      const on = document.getElementById("graph-labels")?.checked ?? true;
      const pointed = s.hoveredId == null ? undefined : s.byId.get(s.hoveredId)?._i3;
      const most = S.nameRoom(view);
      ctx.font = `600 ${NAME.size}px ${GC.s.gcTokens.font}`;
      ctx.textBaseline = "middle";
      const list = this.asking(ctx, new Set(order), this.wanted(on, pointed, marked, most), pointed, most);
      if (on && pointed === undefined && !hl.active) list.splice(list.findLastIndex((one) => one.must) + 1, 0, ...this.captions(ctx, eye));
      const seats = S.seat(list, view, Math.max(most, list.filter((one) => one.part || one.must).length), NAME.high, GC.gcOverlayBoxes(s, FLAT));
      let fading = false;
      const said = new Map();
      for (const { of, x, y, w, h } of seats) {
        const since = this.names.get(of.i) ?? now;
        const still = of.i === undefined || gcStill() || !GC.s.gcTokens.fadeMs || of.must;
        const a = still ? 1 : S.clamp((now - since) / GC.s.gcTokens.fadeMs, 0, 1);
        if (a < 1) fading = true;
        if (of.i !== undefined) said.set(of.i, since);
        this.plate(ctx, of, x, y, w, h, a);
      }
      this.names = said;
      this.seats = seats;
      ctx.globalAlpha = 1;
      return fading;
    }
    wide(ctx, text) {
      let w = this.widths.get(text);
      if (w === undefined) this.widths.set(text, (w = Math.ceil(ctx.measureText(text).width) + NAME.pad * 2));
      return w;
    }
    plate(ctx, { text, i, tint }, x, y, w, h, alpha) {
      const { card, ink } = GC.s.gcTokens;
      ctx.globalAlpha = 0.86 * alpha;
      ctx.fillStyle = card;
      ctx.beginPath();
      ctx.roundRect(x, y, w, h, 5);
      ctx.fill();
      ctx.globalAlpha = alpha;
      ctx.fillStyle = ink;
      ctx.font = `${i === undefined ? 500 : 600} ${NAME.size}px ${i === undefined ? GC.s.gcTokens.font : GC.s.gcTokens.names}`;
      ctx.fillText(text, x + NAME.pad + (tint ? NAME.dot : 0), y + h / 2 + 0.5);
      if (!tint) return;
      //: A category's name wears its colour: a dot before it and an edge round it, so it is not taken for a note's.
      ctx.fillStyle = ctx.strokeStyle = d3.rgb(...tint.map((v) => v * 255)).toString();
      ctx.lineWidth = 1;
      if (!GC.look) ctx.stroke();
      ctx.beginPath();
      GC.gcDot(ctx, x + NAME.pad + 4, y + h / 2, GC.look ? 4.5 : 3.5);
      ctx.fill();
    }
    //: What an orbit holds, said once on its near side: "12 to 30 links", "Back to 3 Dec 2026".
    captions(ctx, eye) {
      return [...this.places(ctx, eye), ...this.ringNames(ctx, eye)];
    }
    //: The words that stand in the scene itself: a category's name over its part, a depth, a month.
    places(ctx, eye) {
      this.signs ||= this.regions();
      const out = [0, 0, 0];
      return this.signs.flatMap(({ at, text, rim, list }) => {
        if (list && !list.some((i) => this.shows(s.nodes[i]))) return [];
        const [x, y, z] = rim ? [Math.sin(this.cam.yaw - 0.75) * rim, at[1], Math.cos(this.cam.yaw - 0.75) * rim] : at;
        if (!text || !eye.see(x, y, z, out) || (this.look3d.reach < 0.5 && out[2] > this.cam.dist + 0.25)) return [];
        const tint = list && this.inks[list[0]];
        return [{ x: out[0], y: out[1], r: 0, w: this.wide(ctx, text) + (tint ? NAME.dot : 0), text, tint, part: true }];
      });
    }
    //: The Galaxy's and the Brain's categories, named where their notes are: outside the arm, off the brain's surface.
    regions() {
      const own = new Map();
      this.told.forEach((node, i) => own.set(node.category, [...(own.get(node.category) || []), i]));
      const all = [...own].filter(([name]) => name).sort((a, b) => b[1].length - a[1].length).slice(0, 12);
      return all.map(([text, list]) => {
        const mid = [0, 1, 2].map((k) => list.reduce((sum, i) => sum + this.at[i * 3 + k], 0) / list.length);
        const far = Math.hypot(...mid) || 1;
        if (this.kind === "brain") return { at: mid.map((v) => (v / far) * Math.max(far, 0.75) * 1.12), text, list };
        const flat = Math.hypot(mid[0], mid[2]) || 1;
        return { at: [(mid[0] / flat) * 1.08, 0.03, (mid[2] / flat) * 1.08], text, list };
      });
    }
    ringNames(ctx, eye) {
      this.ringTold ||= this.rings.map((ring, k) => {
        const [first, last] = [ring.first, ring.last];
        const range = first.links === last.links ? nounCount(first.links, "link") : `${last.links} to ${nounCount(first.links, "link")}`;
        const day = new Date(last.at).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
        const text = this.by === "age" ? `Back to ${day}` : range;
        const before = this.rings[k - 1];
        const same = before && (this.by === "age" ? new Date(before.last.at).toDateString() === new Date(last.at).toDateString() : before.last.links === last.links && before.first.links === first.links);
        return ring.r && !same ? { r: ring.r, text } : null;
      }).filter(Boolean).filter((_, k, all) => k % Math.ceil(all.length / 4) === 0);
      const out = [0, 0, 0];
      return this.ringTold.flatMap(({ r, text }) => {
        const a = this.cam.yaw + 0.35;
        return eye.see(Math.sin(a) * r, 0, Math.cos(a) * r, out) ? [{ x: out[0], y: out[1], r: 0, w: this.wide(ctx, text), text }] : [];
      });
    }

    // --- what the pointer asks --------------------------------------------------------
    noteAt(x, y) {
      let [best, near] = [null, Infinity];
      const tall = this.foot && this.lens();
      for (const node of s.nodes) {
        const gap = Math.min(Math.hypot(node.x - x, node.y - y) - node.r, tall ? this.bodyGap(tall, node, x, y) : Infinity);
        if (gap > GC.GC_SLOP_PX || !GC.gcVisibleAtTime(node, s)) continue;
        //: Over two notes the nearer to the eye answers; beside them, the one the pointer is closest to.
        const rank = gap <= 0 ? this.depth[node._i3] - 100 : gap;
        if (rank < near) [best, near] = [node, rank];
      }
      return best;
    }
    //: How far a point is off a note's body, from its foot to its top: a building answers all the way down.
    bodyGap(eye, node, x, y) {
      const i = node._i3 * 3;
      const out = [0, 0, 0];
      if (node.x <= HIDDEN || !eye.see(this.foot[i], this.foot[i + 1], this.foot[i + 2], out)) return Infinity;
      const [dx, dy] = [node.x - out[0], node.y - out[1]];
      const t = S.clamp(((x - out[0]) * dx + (y - out[1]) * dy) / (dx * dx + dy * dy || 1), 0, 1);
      return Math.hypot(out[0] + dx * t - x, out[1] + dy * t - y) - (this.half * 1.15 * eye.focal) / out[2];
    }
    //: The line under the pointer, on the near half of the view.
    edgeAt(x, y) {
      let [best, near] = [null, 5];
      const eye = this.lens();
      for (const edge of s.edges) {
        const { source: a, target: b } = edge;
        if (!this.shows(a) || !this.shows(b) || a.x <= HIDDEN || b.x <= HIDDEN) continue;
        if (Math.min(a.x, b.x) - 200 > x || Math.max(a.x, b.x) + 200 < x || Math.min(a.y, b.y) - 300 > y || Math.max(a.y, b.y) + 300 < y) continue;
        const gap = this.wayGap(eye, this.way(a, b), x, y);
        if (gap < near) [best, near] = [edge, gap];
      }
      return best;
    }
    //: How far a point is off a link as it is drawn, its far half left out.
    wayGap(eye, way, x, y) {
      let [near, before] = [Infinity, null];
      for (const p of way) {
        const at = [0, 0, 0];
        const here = eye.see(...p, at) ? at : null;
        if (here && before) {
          const [dx, dy] = [here[0] - before[0], here[1] - before[1]];
          const t = S.clamp(((x - before[0]) * dx + (y - before[1]) * dy) / (dx * dx + dy * dy || 1), 0, 1);
          if (before[2] * (1 - t) + here[2] * t < this.cam.dist + 0.1) near = Math.min(near, Math.hypot(before[0] + dx * t - x, before[1] + dy * t - y));
        }
        before = here;
      }
      return near;
    }
    //: Lets the graphics memory go: another layout was drawn, or the tab was left. The next frame makes it again.
    free(moving = false) {
      paint?.free();
      paint = null;
      this.painter = null;
      if (!moving) this.move = this.spin = null;
    }
    leave() {
      this.free();
      s.solid = null;
      S.tour.leave();
    }
  }

  // --- the pointer --------------------------------------------------------------------
  //: Drag to turn, two fingers or the wheel to come nearer, the wheel pressed or two fingers to move across. Shift and a
  //: drag stays the lasso's, and a hold is the note menu's or the lasso's, as on the flat map.
  function wire() {
    const canvas = s.canvas;
    if (canvas.dataset.solidWired) return;
    canvas.dataset.solidWired = "1";
    const held = new Map();
    let [drag, dragged] = [null, false];
    const live = () => s.tree?.solid || null;
    const point = (event) => { const box = canvas.getBoundingClientRect(); return [event.clientX - box.left, event.clientY - box.top]; };
    const middle = () => { const all = [...held.values()]; return [0, 1].map((k) => all.reduce((sum, p) => sum + p[k], 0) / all.length); };
    const apart = () => { const [a, b] = [...held.values()]; return Math.max(1, Math.hypot(a[0] - b[0], a[1] - b[1])); };
    const begin = () => { drag = { from: middle(), at: middle(), gap: held.size > 1 ? apart() : 0, pan: drag?.pan, trail: [] }; };
    const start = (solid) => {
      dragged = s.panning = true;
      S.key.turned();
      solid.move = solid.spin = null;
      s.userZoomed = true;
      GC.gcSetHovered(s, null);
      canvas.classList.add("graph-turning");
    };
    const stop = () => {
      held.clear();
      drag = null;
      s.panning = false;
      canvas.classList.remove("graph-turning");
    };
    canvas.addEventListener("pointerdown", (event) => {
      const solid = live();
      if (!solid) return;
      if (!held.size) dragged = false;
      if (event.button > 1 || (event.shiftKey && !event.button)) return;
      held.set(event.pointerId, point(event));
      solid.spin = null;
      drag = { ...drag, pan: event.button === 1 };
      begin();
      canvas.setPointerCapture(event.pointerId);
    });
    canvas.addEventListener("pointermove", (event) => {
      const solid = live();
      if (!drag || !solid || !held.has(event.pointerId)) return;
      if (s.lasso) return stop();
      held.set(event.pointerId, point(event));
      const at = middle();
      if (!s.panning) {
        if (held.size < 2 && Math.hypot(at[0] - drag.from[0], at[1] - drag.from[1]) < GC.GC_DRAG_THRESHOLD_PX) return;
        start(solid);
      }
      const [dx, dy] = [at[0] - drag.at[0], at[1] - drag.at[1]];
      drag.at = at;
      if (held.size > 1) {
        const gap = apart();
        solid.zoomBy(gap / drag.gap, at, false);
        solid.pan(dx, dy);
        drag.gap = gap;
      } else if (drag.pan) solid.pan(dx, dy);
      else {
        const by = TURN * Math.min(1, solid.cam.dist / 2.2);
        solid.turn(-dx * by, dy * by);
        drag.trail.push([performance.now(), -dx * by, dy * by]);
        if (drag.trail.length > 8) drag.trail.shift();
      }
      gcRequestDraw(s, true);
    });
    const lift = (event) => {
      if (!held.delete(event.pointerId)) return;
      const solid = live();
      if (held.size) return begin();
      const trail = (drag?.trail || []).filter(([t]) => performance.now() - t < 90);
      const span = trail.length > 1 ? performance.now() - trail[0][0] : 0;
      stop();
      if (solid && span > 0 && !gcStill() && event.type === "pointerup") {
        const sum = (k) => trail.slice(1).reduce((t, step) => t + step[k], 0) / span;
        solid.spin = { yaw: S.clamp(sum(1), -0.006, 0.006), pitch: S.clamp(sum(2), -0.006, 0.006), at: performance.now() };
      }
      gcRequestDraw(s, true);
    };
    canvas.addEventListener("pointerup", lift);
    canvas.addEventListener("pointercancel", lift);
    //: The press that ends a drag opens nothing.
    canvas.addEventListener("click", (event) => {
      if (live() && dragged) event.stopImmediatePropagation();
      dragged = false;
    }, true);
  }

  //: `fill`: a fit asks the view itself, as it does a layout laid out for its room (`gcFrameFilled`).
  const layout = (kind) => (nodes, width, height, info) => {
    for (const node of nodes) [node.x, node.y] = [width / 2, height / 2];
    return { nodes, links: [], useLinks: true, fill: true, solid: new Solid(kind, nodes, info) };
  };
  //: What each view says of itself: on its key, under the map and in the list (graph-3d-key.js, graph-3d-tour.js). What a
  //: place or a height means comes first, since nothing else on the picture says it.
  const SAID = {
    galaxy: (view) => (view.tree?.solid?.by === "age" ? "the newest notes are at the centre; the further out, the older." : "the best linked notes are at the centre; the further out, the fewer links."),
    brain: () => "each part is a category, its best linked notes in the middle of it.",
    islands: () => "each island is a category. The higher a note stands, the more links it has; one on the water has none.",
    city: () => "each building is a note, as tall as the note is long. Lit windows mean you changed it lately.",
    spiral: (view) => spiralSaid(view.tree?.solid),
    ocean: () => "notes you changed lately float; the longer one is left alone, the deeper it sinks.",
  };
  function spiralSaid(solid) {
    if (solid?.stair === "order") return "each step is a note, in the order you wrote them, the oldest at the foot.";
    return `time climbs the stair, one turn a ${solid?.stair || "year"}, the oldest at the foot. A wide step is a busy time.`;
  }
  for (const [kind, line] of Object.entries(SAID)) window.gcLayouts[kind] = { layout: layout(kind), line };
  S.Solid = Solid;
  S.said = SAID;

  //: A small finished picture of this notebook in one scene, for the layout picker (graph-scene-menu.js). It is drawn by
  //: the scene's own code over copies of the notes; the map's own notes, size and painter are back before it returns.
  let small = null;
  S.picture = (kind, w, h) => {
    if (!s.nodes?.length || !LOOK[kind] || !GC.s.gcTokens) return null;
    const held = { nodes: s.nodes, edges: s.edges, dims: s.dims, solid: s.solid, dotScale: s.dotScale, paint };
    const base = held.solid?.base;
    const fine = held.nodes.length > 200 ? 0.5 : 0.75; // a picture this small has less room for a dot
    const copies = new Map(held.nodes.map((n, i) => [n.id, { ...n, r: (base?.[i] ?? n.r ?? 5) * fine }]));
    const edges = held.edges.map((e) => ({ source: copies.get(e.source.id ?? e.source), target: copies.get(e.target.id ?? e.target) })).filter((e) => e.source && e.target);
    const near = new Map([...s.adj].map(([id, links]) => [id, new Set(links.keys())]));
    const info = { near, degree: new Map([...near].map(([id, set]) => [id, set.size])) };
    try {
      Object.assign(s, { nodes: [...copies.values()], edges, dims: { ...held.dims, w, h } });
      if (small?.lost()) S.pictureDone();
      paint = small ||= S.painter({ plain: S.plain, deep: true });
      const one = new Solid(kind, s.nodes, info, { ...S.camera(kind), ox: 0, oy: 0, fit: 3 });
      one.still = true;
      const room = { left: w * 0.04, top: h * 0.05, right: w * 0.96, bottom: h * 0.95 };
      const whole = S.fit(one.cam, { w, h, cx: w / 2, cy: h / 2 }, one.outline(), room);
      Object.assign(one.cam, { dist: whole.dist, fit: whole.dist, ox: whole.cx - w / 2, oy: whole.cy - h / 2 });
      const canvas = Object.assign(document.createElement("canvas"), { width: w * 2, height: h * 2 });
      const ctx = canvas.getContext("2d");
      const eye = one.lens();
      one.project(eye);
      one.load(edges);
      ctx.scale(2, 2);
      one.ground(ctx);
      one.paint(ctx, eye, one.notes({ searchOk: () => true, hoverOk: () => true }, 1e6).run, 1, 2);
      return canvas;
    } finally {
      paint = held.paint;
      Object.assign(s, { nodes: held.nodes, edges: held.edges, dims: held.dims, dotScale: held.dotScale });
    }
  };
  S.pictureDone = () => { small?.free(); small = null; };
})();
