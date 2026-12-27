// screensaver-mason.js: stone, built and broken, for the screensaver's drowned city (Atlantis). A mason draws one building
// into one picture as it stands in the round: x across, y up from the ground, z away from the eye, with the sky's light on
// what faces up and none on what faces down. Beside every picture it keeps a second one, half the size: green says how much
// of the net of light a place catches, red what wakes at night (windows, lamps, the lines carved in the stone).
(() => {
  const P = screensaverPaint;
  const { css, tone, mix, clamp, TAU } = P;
  const INSIDE = [26, 38, 44];
  const CATCH = (v) => `rgb(0,${Math.round(clamp(v) * 255)},0)`;
  const WAKE = (v) => `rgba(255,0,0,${clamp(v)})`;

  //: `eye` is how high over the ground the eye is, in this picture's units, `vx` where across it straight ahead is, `deep`
  //: how far away a thing is at half its size. `foot` is what the picture has below the ground's line.
  class Mason {
    constructor(ctx, roll, w, h, { foot = 24, eye = 200, vx = w / 2, deep = 1100, stone = [196, 194, 180], fine = 1 } = {}) {
      const mask = P.cloth(w, h, Math.max(0.05, (ctx.getTransform?.().a || 1) * 0.5));
      Object.assign(this, { ctx, m: mask.ctx, mask: mask.canvas, roll, w, h, foot, eye, vx, deep, stone, fine });
    }
    at(x, y, z = 0) {
      const { vx, eye, deep, h, foot } = this;
      const k = deep / (deep + z);
      return [vx + (x - vx) * k, h - foot - eye - (y - eye) * k];
    }
    size(z) { return this.deep / (this.deep + z); }
    trace(c, points) { c.beginPath(); for (const [x, y] of points) c.lineTo(x, y); c.closePath(); }
    //: One face: its paint, and how much light falls on it.
    face(points, fill, light = 0) {
      const { ctx, m } = this;
      this.trace(ctx, points);
      ctx.fillStyle = Array.isArray(fill) ? css(fill) : fill;
      ctx.fill();
      this.trace(m, points);
      m.fillStyle = CATCH(light);
      m.fill();
    }
    //: The same for a shape with curves in it, and for all that is done at a place and a turn.
    form(draw, fill, light = 0) {
      const { ctx, m } = this;
      for (const [c, paint] of [[ctx, Array.isArray(fill) ? css(fill) : fill], [m, CATCH(light)]]) { c.beginPath(); draw(c); c.fillStyle = paint; c.fill(); }
    }
    turned(x, y, turn, draw, big = 1) {
      for (const c of [this.ctx, this.m]) { c.save(); c.translate(x, y); c.rotate(turn); c.scale(big, big); }
      draw();
      for (const c of [this.ctx, this.m]) c.restore();
    }
    //: A line that wakes; `alpha` how brightly.
    lit(points, thick, alpha = 0.9) { P.line(this.m, points, thick, WAKE(alpha)); }
    down(y0, y1, stops) { const { ctx } = this; const g = ctx.createLinearGradient(0, y0, 0, y1);
      stops.forEach(([a, c]) => g.addColorStop(a, css(c))); return g; }
    across(x0, x1, stops) { const { ctx } = this; const g = ctx.createLinearGradient(x0, 0, x1, 0);
      stops.forEach(([a, c]) => g.addColorStop(a, css(c))); return g; }
    front(x0, x1, y0, y1, z = 0) { return [this.at(x0, y1, z), this.at(x1, y1, z), this.at(x1, y0, z), this.at(x0, y0, z)]; }
    level(x0, x1, y, z0, z1) { return [this.at(x0, y, z0), this.at(x1, y, z0), this.at(x1, y, z1), this.at(x0, y, z1)]; }
    //: What faces up is in the light, what faces down in none; which of the two is seen is the eye's height.
    lid(x0, x1, y, z0, z1, colour) {
      const { eye } = this;
      if (Math.abs(y - eye) < 2) return;
      this.face(this.level(x0, x1, y, z0, z1), y < eye ? tone(colour, 1.3) : tone(colour, 0.3), y < eye ? 1 : 0);
    }
    //: The side that is turned to the middle of the picture.
    flank(x0, x1, y0, y1, z0, z1, colour) {
      const { vx } = this;
      const x = x0 > vx ? x0 : x1 < vx ? x1 : null;
      if (x === null) return;
      const points = [this.at(x, y1, z0), this.at(x, y1, z1), this.at(x, y0, z1), this.at(x, y0, z0)];
      this.face(points, this.down(points[0][1], points[3][1], [[0, tone(colour, x0 > vx ? 0.72 : 0.6)], [1, tone(colour, 0.4)]]), 0.12);
    }
    pits(x0, x1, y0, y1, z, colour, many = 1) {
      const { ctx, roll, fine } = this;
      const n = (x1 - x0) * (y1 - y0) / 420 * many * fine;
      for (let i = 0; i < n; i += 1) { const [x, y] = this.at(roll.of(x0, x1), roll.of(y0, y1), z); P.disc(ctx, x, y, roll.of(0.5, 2.2),
        css(tone(colour, roll() < 0.6 ? 0.55 : 1.35), 0.3), roll.of(0.4, 1.2)); }
    }
    box(x0, x1, y0, y1, z0, z1, colour = this.stone) {
      const { ctx, eye, fine } = this;
      this.lid(x0, x1, y1 < eye ? y1 : y0, z0, z1, colour);
      this.flank(x0, x1, y0, y1, z0, z1, colour);
      const points = this.front(x0, x1, y0, y1, z0);
      this.face(points, this.down(points[0][1], points[3][1], [[0, tone(colour, 1.06)], [1, tone(colour, 0.74)]]), 0.3);
      P.line(ctx, [points[0], points[1]], 1.6, css(tone(colour, 1.45), 0.7));
      P.line(ctx, [points[3], points[2]], 1.4, css(tone(colour, 0.4), 0.6));
      if (fine > 0.4) this.pits(x0, x1, y0, y1, z0, colour);
    }

    //: A wall of hewn blocks up to `top(x)`: where one above is gone, the light falls on the one below it.
    wall(x0, x1, top, { y0 = 0, z = 0, thick = 60, course = 32, block = 78, colour = this.stone } = {}) {
      const { ctx, roll, vx, fine } = this;
      const stands = (x, y) => x > x0 && x < x1 && y + course * 0.55 < top(x);
      const all = [];
      let high = 0;
      for (let x = x0; x <= x1; x += 12) high = Math.max(high, top(x));
      for (let c = 0; y0 + c * course < high; c += 1) {
        const y = y0 + c * course;
        for (let x = x0 - (c % 2 ? block / 2 : 0); x < x1; x += block) {
          const [a, b] = [Math.max(x0, x), Math.min(x1, x + block)];
          if (b - a > 3 && stands((a + b) / 2, y)) all.push([a, b, y, stands((a + b) / 2, y + course)]);
        }
      }
      for (const [a, b, y, under] of all) if (!under) this.lid(a, b, y + course, z, z + thick, colour);
      for (const [a, b, y] of all) {
        if (a > vx && !stands(a - block / 2, y)) this.flank(a, b, y, y + course, z, z + thick, colour);
        if (b < vx && !stands(b + block / 2, y)) this.flank(a, b, y, y + course, z, z + thick, colour);
      }
      for (const [a, b, y, under] of all) {
        const c = tone(mix(colour, roll.pick([[176, 170, 150], [150, 172, 164], [206, 196, 176]]), roll.of(0, 0.22)), roll.of(0.86, 1.06)
          * mix(0.8, 1.04, clamp(y / (high || 1))));
        const p = this.front(a, b, y, y + course, z);
        this.face(p, css(c), under ? 0.22 : 0.5);
        P.line(ctx, [p[3], p[0], p[1]], 1.3, css(tone(c, 1.3), 0.5));
        P.line(ctx, [p[3], p[2], p[1]], 1.5, css(tone(c, 0.5), 0.65));
        if (fine > 0.4) this.pits(a, b, y, y + course, z, c, 0.8);
      }
    }

    //: A way through a wall, or into the dark behind it: round at the top or square; its own thickness is seen, and the
    //: ring of wedge stones around it.
    holed(c, { x, y, w: wide, h: high, round = true }, z) {
      const r = wide / 2;
      c.beginPath();
      c.moveTo(...this.at(x - r, y, z));
      if (round) { const [cx, cy] = this.at(x, y + high - r, z); c.arc(cx, cy, r * this.size(z), Math.PI, TAU); } else {
        c.lineTo(...this.at(x - r, y + high, z)); c.lineTo(...this.at(x + r, y + high, z)); }
      c.lineTo(...this.at(x + r, y, z));
      c.closePath();
    }
    ring({ x, y, w: wide, h: high }, z, colour) {
      const { ctx, roll } = this;
      const [cx, cy] = this.at(x, y + high - wide / 2, z);
      const [n, r] = [Math.max(7, Math.round(wide / 14) | 1), wide / 2 * this.size(z)];
      for (let i = 0; i < n; i += 1) {
        const [a, b, key] = [Math.PI + i / n * Math.PI, Math.PI + (i + 1) / n * Math.PI, i === (n - 1) / 2];
        const out = r * (key ? 1.36 : 1.24);
        const c = tone(colour, roll.of(0.94, 1.14) * (key ? 1.12 : 1));
        P.shape(ctx, css(c), () => { ctx.arc(cx, cy, out, a, b); ctx.arc(cx, cy, r, b, a, true); });
        P.line(ctx, [[cx + Math.cos(a) * r, cy + Math.sin(a) * r], [cx + Math.cos(a) * out, cy + Math.sin(a) * out]], 1.3, css(tone(colour, 0.45), 0.7));
      }
      ctx.beginPath(); ctx.arc(cx, cy, r * 1.24, Math.PI, TAU); ctx.lineWidth = 1.6; ctx.strokeStyle = css(tone(colour, 1.4), 0.6); ctx.stroke();
    }
    opening(hole, { z = 0, thick = 60, through = false, colour = this.stone, wake = 0, ringed = true, roofed = true } = {}) {
      const { ctx, m, w, h } = this;
      if (ringed && hole.round !== false) this.ring(hole, z, colour);
      const [, top] = this.at(hole.x, hole.y + hole.h, z);
      const [, sill] = this.at(hole.x, hole.y, z);
      if (through) for (const c of [ctx, m]) { this.holed(c, hole, z); c.globalCompositeOperation = "destination-out"; c.fillStyle = "#000"; c.fill();
        c.globalCompositeOperation = "source-over"; }
      else {
        this.holed(ctx, hole, z); ctx.fillStyle = this.down(top, sill, [[0, tone(INSIDE, 0.6)], [1, tone(INSIDE, 1.5)]]); ctx.fill();
        this.holed(m, hole, z); m.fillStyle = "#000"; m.fill();
      }
      if (!roofed) return;
      for (const c of [ctx, m]) {
        c.save();
        this.holed(c, hole, z);
        c.clip();
        const inner = new Path2D();
        const [r, zz] = [hole.w / 2, z + thick];
        inner.moveTo(...this.at(hole.x - r, hole.y, zz));
        if (hole.round === false) { inner.lineTo(...this.at(hole.x - r, hole.y + hole.h, zz)); inner.lineTo(...this.at(hole.x + r, hole.y + hole.h, zz)); }
        else { const [cx, cy] = this.at(hole.x, hole.y + hole.h - r, zz); inner.arc(cx, cy, r * this.size(zz), Math.PI, TAU); }
        inner.lineTo(...this.at(hole.x + r, hole.y, zz));
        inner.closePath();
        const whole = new Path2D();
        whole.rect(-9, -9, w + 18, h + 18);
        whole.addPath(inner);
        if (c === ctx) c.fillStyle = this.down(top, sill, [[0, tone(colour, 0.26)], [0.5, tone(colour, 0.46)], [1, tone(colour, 0.86)]]);
        else c.fillStyle = CATCH(0.12);
        c.fill(whole, "evenodd");
        if (wake && c === m) { const g = m.createLinearGradient(0, top, 0, sill); g.addColorStop(0, WAKE(wake * 0.55)); g.addColorStop(1, WAKE(wake));
          m.fillStyle = g; m.fill(inner); }
        c.restore();
      }
    }

    //: A column: a foot, a fluted shaft that narrows, what is on top of it. One that is `broken` ends where it broke.
    column(x, y0, y1, r, { z = 0, order = "leaf", broken = false, colour = this.stone, flutes = 9, plinth = true } = {}) {
      const { ctx, roll } = this;
      const k = this.size(z);
      const [cx, foot0] = this.at(x, y0, z);
      const [, top] = this.at(x, y1, z);
      const R = r * k;
      const base = plinth ? R * 0.5 : 0;
      const cap = broken ? 0 : R * (order === "leaf" ? 1.5 : order === "scroll" ? 0.8 : 0.62);
      const round = (rr) => this.across(cx - rr, cx + rr, [[0, tone(colour, 0.5)], [0.22, tone(colour, 0.96)], [0.4, tone(colour, 1.18)],
        [0.66, tone(colour, 0.86)], [1, tone(colour, 0.36)]]);
      const [yt, yb] = [top + cap, foot0 - base];
      const half = (y) => R * mix(0.84, 1, clamp((y - yt) / (yb - yt)) ** 0.7);
      const edge = [];
      if (broken) for (let i = 0; i <= 7; i += 1) edge.push([cx - half(yt) + half(yt) * 2 * i / 7, yt + roll.of(-0.3, 0.7) * R]);
      const shaft = [...(broken ? edge : [[cx - half(yt), yt], [cx + half(yt), yt]]), [cx + half(mix(yt, yb, 0.5)), mix(yt, yb, 0.5)], [cx + R, yb],
        [cx - R, yb], [cx - half(mix(yt, yb, 0.5)), mix(yt, yb, 0.5)]];
      this.face(shaft, round(R), 0.24);
      if (broken) this.face(edge.map(([ex, ey], i) => [ex, ey + (i === 0 || i === 7 ? 0 : R * 0.32)]).concat([[cx + half(yt), yt - 2],
        [cx - half(yt), yt - 2]]), tone(colour, 1.32), 1);
      for (let i = 1; i < flutes; i += 1) {
        const s = -Math.cos(i / flutes * Math.PI);
        const from = broken ? yt + R * 0.75 : yt + 3;
        P.line(ctx, [[cx + s * half(from), from], [cx + s * R, yb - 3]], Math.max(1, R * 0.075), css(tone(colour, 0.46), 0.6));
        P.line(ctx, [[cx + s * half(from) + R * 0.06, from], [cx + s * R + R * 0.06, yb - 3]], Math.max(0.8, R * 0.04),
          css(tone(colour, 1.4), s < 0.1 ? 0.55 : 0.16));
      }
      for (let y = yb - R * roll.of(2.2, 3); y > yt + R; y -= R * roll.of(2.2, 3)) { P.line(ctx, [[cx - half(y), y], [cx + half(y), y]], 1.5,
        css(tone(colour, 0.4), 0.75)); P.line(ctx, [[cx - half(y), y + 1.6], [cx + half(y), y + 1.6]], 1, css(tone(colour, 1.4), 0.4)); }
      if (plinth) {
        this.face([[cx - R * 1.36, foot0 - base * 0.4], [cx + R * 1.36, foot0 - base * 0.4], [cx + R * 1.36, foot0], [cx - R * 1.36, foot0]],
          round(R * 1.36), 0.3);
        for (const [ry, rr] of [[0.58, 1.26], [0.92, 1.12]]) { P.disc(ctx, cx, foot0 - base * ry, R * rr, round(R * rr), base * 0.24); }
      }
      if (cap) this.capital(cx, top, R, cap, order, colour, round);
    }
    capital(cx, top, R, cap, order, colour, round) {
      const { ctx } = this;
      const slab = cap * (order === "leaf" ? 0.16 : 0.34);
      const wide = R * (order === "plain" ? 1.4 : 1.5);
      if (order === "leaf") {
        this.face([[cx - R * 0.84, top + cap], [cx - R * 1.24, top + slab], [cx + R * 1.24, top + slab], [cx + R * 0.84, top + cap]], round(R * 1.2), 0.2);
        for (const [row, n] of [[0, 5], [1, 6]]) for (let i = 0; i < n; i += 1) {
          const s = -Math.cos((i + 0.5) / n * Math.PI);
          const [lx, ly, tall] = [cx + s * R * (row ? 1.02 : 0.86), top + cap - row * cap * 0.3, cap * 0.5];
          const c = tone(colour, 1.16 - Math.abs(s + 0.25) * 0.55);
          P.shape(ctx, css(c), () => { ctx.moveTo(lx - R * 0.2, ly); ctx.quadraticCurveTo(lx - R * 0.26, ly - tall * 0.7, lx + s * R * 0.24,
            ly - tall); ctx.quadraticCurveTo(lx + R * 0.26, ly - tall * 0.7, lx + R * 0.2, ly); });
          P.line(ctx, [[lx, ly], [lx + s * R * 0.12, ly - tall * 0.8]], 1.2, css(tone(c, 0.5), 0.7));
        }
      } else if (order === "scroll") {
        this.face([[cx - R * 1.1, top + slab], [cx + R * 1.1, top + slab], [cx + R * 0.86, top + cap], [cx - R * 0.86, top + cap]], round(R * 1.1), 0.2);
        for (const s of [-1, 1]) {
          const [vx0, vy] = [cx + s * R * 1.08, top + slab + cap * 0.36];
          P.disc(ctx, vx0, vy, R * 0.42, css(tone(colour, s < 0 ? 1.12 : 0.8)));
          ctx.beginPath();
          for (let i = 0; i <= 26; i += 1) { const [a, d] = [i / 26 * TAU * 1.9, R * 0.36 * (1 - i / 30)]; ctx.lineTo(vx0 + Math.cos(a) * d * s,
            vy + Math.sin(a) * d); }
          ctx.lineWidth = Math.max(1, R * 0.08); ctx.strokeStyle = css(tone(colour, 0.44), 0.85); ctx.stroke();
        }
      } else this.face([[cx - R * 1.3, top + slab], [cx + R * 1.3, top + slab], [cx + R * 0.86, top + cap], [cx - R * 0.86, top + cap]], round(R * 1.3), 0.2);
      this.face([[cx - wide, top], [cx + wide, top], [cx + wide, top + slab], [cx - wide, top + slab]],
        this.down(top, top + slab, [[0, tone(colour, 1.24)], [1, tone(colour, 0.76)]]), 0.45);
    }

    //: A line of carving: a running wave, a key, a chain of leaves; pale on its upper edge, and it wakes.
    carve(x0, x1, y, high, z, kind, colour = this.stone, wake = 0.9) {
      const { ctx, m } = this;
      const step = high * 1.5;
      const k = this.size(z);
      const draw = (c, dy) => {
        c.beginPath();
        for (let x = x0 + step * 0.5; x < x1 - step * 0.4; x += step) {
          const [px, py] = this.at(x, y + high / 2, z);
          const s = high * 0.36 * k;
          if (kind === "wave") { c.moveTo(px - step * k / 2, py + s + dy); c.quadraticCurveTo(px - s * 0.6, py + s + dy, px - s * 0.6, py + dy);
            c.arc(px, py + dy, s * 0.62, Math.PI, TAU * 0.98); c.arc(px + s * 0.12, py + s * 0.1 + dy, s * 0.36, 0, Math.PI * 1.1);
              c.moveTo(px + s * 0.6, py + s + dy); c.lineTo(px + step * k / 2, py + s + dy); }
          else if (kind === "key") { c.moveTo(px - step * k / 2, py + s + dy); for (const [a, b] of [[-0.7, 1], [-0.7, -1], [0.8, -1], [0.8, 0.3],
            [0, 0.3], [0, -0.3]]) c.lineTo(px + a * s * 1.2, py + b * s + dy); c.moveTo(px + s, py + s + dy); c.lineTo(px + step * k / 2, py + s + dy); }
          else { c.moveTo(px - step * k / 2, py + dy); c.quadraticCurveTo(px, py - s * 1.6 + dy, px + step * k / 2, py + dy);
            c.quadraticCurveTo(px, py + s * 1.6 + dy, px - step * k / 2, py + dy); }
        }
      };
      const thick = Math.max(1.1, high * 0.1 * k);
      ctx.lineWidth = thick;
      draw(ctx, thick * 0.8); ctx.strokeStyle = css(tone(colour, 1.45), 0.75); ctx.stroke();
      draw(ctx, 0); ctx.strokeStyle = css(tone(colour, 0.42), 0.9); ctx.stroke();
      draw(m, 0); m.lineWidth = thick * 1.3; m.strokeStyle = WAKE(wake); m.stroke();
    }

    //: What lies across columns: three bands, a carved one between two plain, teeth under the last. `from` and `to` are
    //: where it still is; an end that broke is broken.
    lintel(x0, x1, y, high, { z = 0, thick = 70, colour = this.stone, kind = "wave", jag = [false, false] } = {}) {
      const { ctx, m, roll, eye } = this;
      this.lid(x0 + (jag[0] ? 14 : 0), x1 - (jag[1] ? 14 : 0), y, z, z + thick, colour);
      const bite = (x, on, s) => Array.from({ length: 6 }, (_, i) => this.at(x + (on ? s * roll.of(0, 34) : 0), y + high * i / 5, z));
      const [l, r] = [bite(x0, jag[0], 1), bite(x1, jag[1], -1)];
      const outline = [...l, ...r.reverse()];
      this.face(outline, this.down(this.at(0, y + high, z)[1], this.at(0, y, z)[1], [[0, tone(colour, 1.12)], [0.3, tone(colour, 0.98)],
        [0.34, tone(colour, 0.8)], [0.62, tone(colour, 0.98)], [0.66, tone(colour, 0.76)], [1, tone(colour, 0.9)]]), 0.3);
      for (const c of [ctx, m]) { c.save(); this.trace(c, outline); c.clip(); }
      for (const t of [0.36, 0.68]) { P.line(ctx, [this.at(x0, y + high * t, z), this.at(x1, y + high * t, z)], 2, css(tone(colour, 0.5), 0.8));
        P.line(ctx, [this.at(x0, y + high * t - 2, z), this.at(x1, y + high * t - 2, z)], 1, css(tone(colour, 1.4), 0.6)); }
      this.carve(x0, x1, y + high * 0.37, high * 0.3, z, kind, colour);
      for (let x = x0 + 4; x < x1; x += 16) this.face(this.front(x, x + 9, y + high * 0.69, y + high * 0.78, z), tone(colour, 1.1), 0.3);
      for (let x = x0 + roll.of(80, 170); x < x1 - 60; x += roll.of(120, 220)) P.line(ctx,
        [this.at(x, y, z), this.at(x + roll.near(8), y + high * 0.36, z)], 1.4, css(tone(colour, 0.4), 0.8));
      this.pits(x0, x1, y, y + high, z, colour);
      for (const c of [ctx, m]) c.restore();
      this.face(this.level(x0 + (jag[0] ? 30 : -7), x1 + (jag[1] ? -30 : 7), y + high, z - 8, z), y + high < eye ? tone(colour, 1.3) : tone(colour,
        0.5), y + high < eye ? 1 : 0);
      this.face(this.front(x0 + (jag[0] ? 30 : -9), x1 + (jag[1] ? -30 : 9), y + high, y + high * 1.13, z - 8), tone(colour, 1.2), 0.7);
    }

    //: A gable with a sun and two waves in it; `kept` is how much of its width still stands, from the left.
    gable(x0, x1, y, rise, { z = 0, colour = this.stone, kept = 1 } = {}) {
      const { ctx, m, roll } = this;
      const mid = (x0 + x1) / 2;
      const top = (x) => y + rise * (1 - Math.abs(x - mid) / (x1 - x0) * 2);
      const end = x0 + (x1 - x0) * kept;
      const points = [this.at(x0, y, z)];
      for (let i = 0; i <= 24; i += 1) { const x = x0 + (end - x0) * i / 24; points.push(this.at(x, top(x), z)); }
      if (kept < 1) for (let i = 1; i < 6; i += 1) points.push(this.at(end + roll.near(26), top(end) + (y - top(end)) * i / 6, z));
      points.push(this.at(end, y, z));
      this.face(points, this.down(this.at(0, y + rise, z)[1], this.at(0, y, z)[1], [[0, tone(colour, 0.92)], [1, tone(colour, 0.62)]]), 0.2);
      for (const c of [ctx, m]) { c.save(); this.trace(c, points); c.clip(); }
      const [sx, sy] = this.at(mid, y + rise * 0.36, z);
      const r = rise * 0.2 * this.size(z);
      const relief = (c, style, dy, thick) => {
        c.strokeStyle = style; c.lineWidth = thick;
        c.beginPath(); c.arc(sx, sy + dy, r, 0, TAU); c.stroke();
        for (let i = 0; i < 16; i += 1) { const a = i / 16 * TAU; c.beginPath(); c.moveTo(sx + Math.cos(a) * r * 1.24, sy + dy + Math.sin(a) * r
          * 1.24); c.lineTo(sx + Math.cos(a) * r * (i % 2 ? 1.55 : 1.95), sy + dy + Math.sin(a) * r * (i % 2 ? 1.55 : 1.95)); c.stroke(); }
        for (const s of [-1, 1]) for (let n = 0; n < 3; n += 1) {
          c.beginPath(); for (let i = 0; i <= 30; i += 1) c.lineTo(sx + s * (r * 2.4 + i * r * 0.11), sy + dy + r * (0.95 - n * 0.42)
            + Math.sin(i * 0.62 + n) * r * 0.14 * (1 - i / 34)); c.stroke(); }
      };
      P.disc(ctx, sx, sy, r * 0.96, css(tone(colour, 1.04)));
      relief(ctx, css(tone(colour, 1.4), 0.8), 2, 3); relief(ctx, css(tone(colour, 0.4), 0.9), 0, 2.4); relief(m, WAKE(0.9), 0, 3);
      for (const c of [ctx, m]) c.restore();
      const rake = (from, to) => {
        if (to - from < 20) return;
        const [a, b] = [this.at(from, top(from), z), this.at(to, top(to), z)];
        for (const [dy, thick, by] of [[9, 7, 0.52], [3, 12, 1], [-3, 4, 1.32]]) P.line(ctx, [[a[0], a[1] + dy], [b[0], b[1] + dy]], thick,
          css(tone(colour, by)));
        P.line(m, [[a[0], a[1] - 2], [b[0], b[1] - 2]], 9, CATCH(0.9));
      };
      rake(x0 - 8, Math.min(mid, end)); rake(mid, Math.max(mid, end - (kept < 1 ? 14 : -8)));
    }

    //: Steps, the far ones first; worn at the edge where feet went.
    stair(x0, x1, n, rise, run, { z = 0, y0 = 0, colour = this.stone, line = 0 } = {}) {
      const { ctx, m, roll } = this;
      for (let i = n - 1; i >= 0; i -= 1) {
        const [y, zz, c] = [y0 + (i + 1) * rise, z + i * run, tone(colour, roll.of(0.94, 1.05))];
        this.lid(x0, x1, y, zz, zz + run + 2, c);
        const p = this.front(x0, x1, y - rise, y, zz);
        this.face(p, this.down(p[0][1], p[3][1], [[0, tone(c, 0.92)], [1, tone(c, 0.5)]]), 0.14);
        P.line(ctx, [p[0], p[1]], 1.8, css(tone(c, 1.5), 0.8));
        for (let k = 0; k < 5; k += 1) { const [bx, by] = this.at(roll.of(x0, x1), y - roll() * rise, zz); P.disc(ctx, bx, by, roll.of(1, 5),
          css(tone(c, 0.6), 0.45), roll.of(0.6, 2)); }
        if (line && i % line === 0) P.line(m, [this.at(x0 + 8, y - rise * 0.4, zz), this.at(x1 - 8, y - rise * 0.4, zz)], 2.2, WAKE(0.75));
      }
    }

    //: A round wall under a dome, or a tower: windows on it come closer together towards its two sides.
    drum(x, r, y0, y1, { z = 0, colour = this.stone, windows = 0, top = r, wake = 0.9, course = 26 } = {}) {
      const { ctx } = this;
      const [a, b, c, d] = [this.at(x - top, y1, z), this.at(x + top, y1, z), this.at(x + r, y0, z), this.at(x - r, y0, z)];
      this.face([a, b, c, d], this.across(d[0], c[0], [[0, tone(colour, 0.5)], [0.25, tone(colour, 1)], [0.42, tone(colour, 1.14)],
        [0.7, tone(colour, 0.8)], [1, tone(colour, 0.36)]]), 0.26);
      for (let y = y0 + course; y < y1; y += course) { const t = (y - y0) / (y1 - y0); const rr = mix(r, top, t);
        P.line(ctx, [this.at(x - rr, y, z), this.at(x + rr, y, z)], 1.1, css(tone(colour, 0.5), 0.4)); }
      const high = Math.min(r * 0.62, (y1 - y0) * 0.6);
      for (let i = 0; i < windows; i += 1) {
        const s = -Math.cos((i + 0.5) / windows * Math.PI);
        const wide = r * 1.9 / windows * Math.sqrt(1 - s * s) * 0.62;
        if (wide > 2.5) this.opening({ x: x + s * r * 0.96, y: y0 + (y1 - y0) * 0.2, w: wide, h: Math.max(high, wide) }, {
          z, thick: 24, colour, wake, ringed: wide > 14 });
      }
    }
    //: A dome with its ribs; `hole` is a part that fell in, with the ribs left over it.
    dome(x, y, r, { z = 0, colour = this.stone, ribs = 9, hole = 0, tall = 0.95, finial = [206, 168, 88] } = {}) {
      const { ctx, m, roll } = this;
      const [cx, cy] = this.at(x, y, z);
      const [R, H] = [r * this.size(z), r * this.size(z) * tall];
      const shell = (c) => { c.beginPath(); c.moveTo(cx - R, cy); c.bezierCurveTo(cx - R, cy - H * 0.72, cx - R * 0.42, cy - H, cx, cy - H * 1.04);
        c.bezierCurveTo(cx + R * 0.42, cy - H, cx + R, cy - H * 0.72, cx + R, cy); c.closePath(); };
      const g = ctx.createRadialGradient(cx - R * 0.3, cy - H * 0.86, R * 0.06, cx - R * 0.1, cy - H * 0.35, R * 1.22);
      for (const [a, by] of [[0, 1.34], [0.35, 1.06], [0.7, 0.72], [1, 0.36]]) g.addColorStop(a, css(tone(colour, by)));
      shell(ctx); ctx.fillStyle = g; ctx.fill();
      const net = m.createLinearGradient(0, cy - H, 0, cy);
      net.addColorStop(0, CATCH(1)); net.addColorStop(0.7, CATCH(0.25));
      shell(m); m.fillStyle = net; m.fill();
      ctx.save(); shell(ctx); ctx.clip();
      for (let i = 1; i < 7; i += 1) { const t = i / 7; const rr = Math.sqrt(1 - t * t); ctx.beginPath(); ctx.ellipse(cx, cy - H * t, R * rr,
        R * rr * 0.1, 0, 0, Math.PI); ctx.lineWidth = 1.2; ctx.strokeStyle = css(tone(colour, 0.5), 0.45); ctx.stroke(); }
      if (hole) {
        const [hx, hy] = [cx + R * roll.of(0.1, 0.42), cy - H * 0.56];
        const rim = Array.from({ length: 13 }, (_, i) => { const a = i / 13 * TAU; const d = R * hole * roll.of(0.72, 1.15);
          return [hx + Math.cos(a) * d, hy + Math.sin(a) * d * 0.9]; });
        this.trace(ctx, rim); ctx.fillStyle = css(tone(INSIDE, 1.2)); ctx.fill();
        this.trace(m, rim); m.fillStyle = "#000"; m.fill();
        const deep = m.createRadialGradient(hx, hy + R * hole * 0.7, 0, hx, hy + R * hole * 0.7, R * hole * 1.5);
        deep.addColorStop(0, WAKE(0.4)); deep.addColorStop(1, WAKE(0));
        this.trace(m, rim); m.fillStyle = deep; m.fill();
        this.trace(ctx, rim); ctx.lineWidth = 3; ctx.strokeStyle = css(tone(colour, 1.3), 0.7); ctx.stroke();
      }
      for (let i = 0; i <= ribs; i += 1) {
        const s = -Math.cos(i / ribs * Math.PI);
        for (const [dx, thick, by, alpha] of [[2.4, 2.4, 0.42, 0.7], [0, 4, 1.12 - Math.abs(s + 0.3) * 0.5, 0.95]]) {
          ctx.beginPath(); ctx.ellipse(cx + dx, cy, Math.abs(s) * R, H * 1.02, 0, s < 0 ? Math.PI : -Math.PI / 2, s < 0 ? -Math.PI / 2 : 0);
            ctx.lineWidth = Math.max(1, thick * R / 160); ctx.strokeStyle = css(tone(colour, by), alpha); ctx.stroke(); }
      }
      ctx.restore();
      if (finial) { P.line(ctx, [[cx, cy - H], [cx, cy - H - R * 0.3]], Math.max(1.5, R * 0.035), css(finial)); P.disc(ctx, cx, cy - H - R * 0.12,
        R * 0.07, css(tone(finial, 1.1))); P.disc(m, cx, cy - H - R * 0.3, R * 0.06, WAKE(1)); }
    }

    //: What the years have done to all of it: dark runs from the ledges, green on what is lit, moss at the foot.
    weather({ much = 1, moss = [104, 132, 104], dark = [58, 78, 76] } = {}) {
      const { ctx, roll, w, h, foot } = this;
      ctx.globalCompositeOperation = "source-atop";
      for (let i = 0; i < w * 0.12 * much; i += 1) {
        const [x, y, long] = [roll() * w, roll() * h * 0.8, roll.of(30, 170)];
        const g = ctx.createLinearGradient(0, y, 0, y + long);
        g.addColorStop(0, css(dark, roll.of(0.1, 0.3))); g.addColorStop(1, css(dark, 0));
        ctx.fillStyle = g; ctx.fillRect(x, y, roll.of(2, 11), long);
      }
      for (let i = 0; i < w * 0.05 * much; i += 1) P.glow(ctx, roll() * w, h * (0.25 + 0.75 * Math.sqrt(roll())), roll.of(18, 70),
        roll.pick([moss, dark, [150, 120, 104]]), 0.3);
      const g = ctx.createLinearGradient(0, h - foot - 150, 0, h);
      g.addColorStop(0, css(moss, 0)); g.addColorStop(1, css(tone(moss, 0.7), 0.6));
      ctx.fillStyle = g; ctx.fillRect(0, h - foot - 150, w, foot + 150);
      ctx.globalCompositeOperation = "source-over";
    }
    //: Weed on a ledge: a tuft that stands, or a beard that hangs from it.
    weed(x, y, z, colour, hangs = 0) {
      const { ctx, m, roll } = this;
      const [[px, py], k] = [this.at(x, y, z), this.size(z)];
      const [n, wide, tall] = [Math.round(roll.of(16, 30)), roll.of(14, 34) * k, roll.of(18, 40) * k * (hangs || 1)];
      P.glow(ctx, px, py + (hangs ? 5 : -4), wide * 1.1, tone(colour, 0.6), 0.5);
      for (let i = 0; i < n; i += 1) {
        const u = roll.near(1);
        const long = tall * (1 - 0.7 * u * u) * roll.of(0.6, 1.1) * (hangs ? 1 : -1);
        const [from, lean, thick] = [px + u * wide, (hangs ? roll.near(5) : u * 14 + roll.near(8)) * k, roll.of(1, 2.4) * k];
        const blade = (c) => { c.moveTo(from - thick, py); c.quadraticCurveTo(from - thick + lean * 0.3, py + long * 0.6, from + lean, py + long);
          c.quadraticCurveTo(from + thick + lean * 0.3, py + long * 0.6, from + thick, py); };
        P.shape(ctx, css(tone(colour, roll.of(0.6, 1.25)), 0.95), () => blade(ctx));
        P.shape(m, CATCH(0.2), () => blade(m));
      }
    }
    //: A small light that wakes: a lamp in its bowl, a line cut in the stone.
    lamp(x, y, z, r) { const { m } = this; const [px, py] = this.at(x, y, z); const g = m.createRadialGradient(px, py, 0, px, py, r);
      g.addColorStop(0, WAKE(1)); g.addColorStop(0.3, WAKE(0.5)); g.addColorStop(1, WAKE(0)); m.fillStyle = g; m.fillRect(px - r, py - r, r * 2, r * 2); }
  }
  P.mason = (...of) => new Mason(...of);
})();
