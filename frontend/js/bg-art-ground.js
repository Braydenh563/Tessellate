// bg-art-ground.js: the styles that lie flat (owner, 2026-12-26: more backgrounds, of a kind that was missing):
// Contour lines, a map of hills that slowly move; Raked sand, a stone garden being raked; and Marbled paper, inks on water.
// Classic script, wrapped; loads after bg-art-nature.js, sharing the `window.BgArtKit` kit.

(() => {
  const kit = window.BgArtKit;
  const { BG_ART_BUILDERS, bgArtGrain, bgClamp, bgFbmRow, bgHsla, bgLattice, bgRandom } = kit;

  // Where the grooves run past one stone: the streamline of slow water round a post of radius `r`, `d` from its middle far
  // away and `dx` along, passing it on `side`. The curve solves y - r²y/(dx² + y²) = d, and four steps of Newton's from the crest are within a pixel.
  function bgRound(dx, d, side, r) {
    const rr = r * r, xx = dx * dx, far = Math.max(0, d * side);
    let y = (far + Math.sqrt(far * far + 4 * rr)) / 2;
    for (let i = 0; i < 4; i++) {
      const q = xx + y * y;
      const slope = 1 - rr * (xx - y * y) / (q * q);
      y -= (y - rr * y / q - far) / Math.max(0.35, slope);
      if (y < far) y = far;
    }
    //: Nose on, the curve leaves the axis at the ring itself.
    if (xx < rr) y = Math.max(y, Math.sqrt(rr - xx));
    return side * y;
  }

  // One line of the map: marching squares, a cell's crossing pair at a time.
  function bgTrace(g, high, cols, rows, CELL, h) {
    for (let r = 0; r < rows - 1; r++) {
      for (let c = 0; c < cols - 1; c++) {
        const at = r * cols + c;
        const a = high[at] - h, b = high[at + 1] - h, d = high[at + cols] - h, e = high[at + cols + 1] - h;
        const which = (a > 0 ? 1 : 0) | (b > 0 ? 2 : 0) | (e > 0 ? 4 : 0) | (d > 0 ? 8 : 0);
        if (!which || which === 15) continue;
        const x = c * CELL, y = r * CELL;
        const top = x + CELL * a / (a - b), foot = x + CELL * d / (d - e), left = y + CELL * a / (a - d), right = y + CELL * b / (b - e);
        switch (which) {
          case 1: case 14: g.moveTo(x, left); g.lineTo(top, y); break;
          case 2: case 13: g.moveTo(top, y); g.lineTo(x + CELL, right); break;
          case 3: case 12: g.moveTo(x, left); g.lineTo(x + CELL, right); break;
          case 4: case 11: g.moveTo(x + CELL, right); g.lineTo(foot, y + CELL); break;
          case 6: case 9: g.moveTo(top, y); g.lineTo(foot, y + CELL); break;
          case 7: case 8: g.moveTo(x, left); g.lineTo(foot, y + CELL); break;
          default: g.moveTo(x, left); g.lineTo(which === 5 ? foot : top, which === 5 ? y + CELL : y); g.moveTo(which === 5 ? top : foot, which === 5 ? y : y + CELL); g.lineTo(x + CELL, right);
        }
      }
    }
  }

  //: A groove is a dark line and a light one under it: which ink, how far down, how thick. Rings about a stone are RING apart.
  const INKS = [[0, 0, 2.4], [1, 2.1, 1.3]], RING = 10;
  //: How far down a groove that sets out at `y0` is at `gx`, past every stone; `next` is the swell this raking has.
  function bgGroove(stones, next, gx, y0) {
    const swell = (at) => y0 + next[0] * Math.sin(at * next[1] + next[2]);
    let y = swell(gx);
    for (const s of stones) {
      //: How far off the stone the groove would pass it, straight on: of its own line and not of one that another stone
      //: has bent, or the grooves between two stones ran together on the one's axis. So it has one side all the way.
      const dx = gx - s.x, d = swell(s.x) - s.y;
      const off = 1 - (dx * dx + d * d) / (s.reach * s.reach * 60); // a stone's push is gone eight stones away
      if (off > 0) y += (bgRound(dx, d, d < 0 ? -1 : 1, s.reach) - d) * off * off;
    }
    //: A second stone's push can put a groove back over the first one's rings: it goes round them, on its own side.
    for (const s of stones) {
      const dx = gx - s.x, rim = s.reach * s.reach - dx * dx, side = swell(s.x) < s.y ? -1 : 1;
      if (rim > 0) y = s.y + side * Math.max(side * (y - s.y), Math.sqrt(rim));
    }
    return y;
  }
  //: One stone and its three rings.
  function bgStone(g, s, ctx, rand, inks) {
    for (let k = 0; k < 3; k++) for (const [ink, by, thick] of INKS) {
      g.strokeStyle = inks[ink];
      g.lineWidth = thick;
      g.beginPath();
      g.arc(s.x, s.y + by, s.r + 9 + k * RING, 0, 6.283);
      g.stroke();
    }
    //: A stone from above: an uneven round, its shade on the sand, light from the upper left, moss about its foot.
    const outline = (grow, dx, dy) => {
      g.beginPath();
      for (let a = 0; a <= 40; a++) {
        const t = a / 40 * 6.2832, q = s.r * grow * (0.94 + 0.07 * Math.sin(t * 2 + s.turn) + 0.04 * Math.sin(t * 3 + s.turn * 5));
        g.lineTo(s.x + dx + Math.cos(t) * q * 1.04, s.y + dy + Math.sin(t) * q * 0.9);
      }
      g.closePath();
    };
    outline(1.06, 4, 6); g.fillStyle = bgHsla(ctx.baseHue, 30, ctx.dark ? 4 : 44, ctx.dark ? 0.6 : 0.3); g.fill();
    outline(1.07, 0, 0); g.fillStyle = bgHsla(ctx.baseHue + 32, 34, ctx.dark ? 25 : 62, 0.95); g.fill();
    const light = g.createRadialGradient(s.x - s.r * 0.4, s.y - s.r * 0.45, s.r * 0.1, s.x, s.y, s.r * 1.15);
    light.addColorStop(0, bgHsla(ctx.baseHue, 14, ctx.dark ? 46 : 80, 1));
    light.addColorStop(0.55, bgHsla(ctx.baseHue, 16, ctx.dark ? 32 : 68, 1));
    light.addColorStop(1, bgHsla(ctx.baseHue, 20, ctx.dark ? 18 : 54, 1));
    outline(0.97, 0, 0); g.fillStyle = light; g.fill();
    g.save(); g.clip();
    for (let k = 0; k < s.r * 3; k++) {
      g.fillStyle = bgHsla(ctx.baseHue, 12, ctx.dark ? (k % 2 ? 52 : 12) : (k % 2 ? 90 : 42), 0.16);
      const [a, q] = [rand() * 6.28, Math.sqrt(rand()) * s.r];
      g.fillRect(s.x + Math.cos(a) * q, s.y + Math.sin(a) * q, 1 + rand() * 2, 1 + rand() * 1.5);
    }
    g.restore();
  }

  function bgGarden(W, H, stones, ctx, rand, inks) {
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(W); canvas.height = Math.round(H);
    const g = canvas.getContext("2d");
    const bed = g.createLinearGradient(0, 0, W * 0.5, H);
    bed.addColorStop(0, bgHsla(ctx.baseHue + 10, 24, ctx.dark ? 26 : 86, 0.42));
    bed.addColorStop(1, bgHsla(ctx.baseHue - 10, 26, ctx.dark ? 15 : 78, 0.42));
    g.fillStyle = bed;
    g.fillRect(0, 0, W, H);
    for (const s of stones) bgStone(g, s, ctx, rand, inks);
    return canvas;
  }

  //: Where the stones lie and how big each is; `reach` is how far off the grooves begin to turn.
  function bgStones(W, H, rand) {
    const small = Math.min(W, H), many = 2 + Math.floor(rand() * 2) + (W > 1000 ? 1 : 0) + (W > 2000 ? 2 : 0);
    const stones = [];
    for (let tries = 0; stones.length < many && tries < 200; tries++) {
      const r = bgClamp(small * (0.03 + rand() * 0.05), 14, 62);
      const one = { x: W * (0.08 + 0.84 * rand()), y: H * (0.12 + 0.76 * rand()), r, turn: rand() * 3, reach: r + RING * 3.4 };
      //: Never one over another, nor so near that the grooves between them are pinched to nothing.
      if (stones.every((s) => Math.hypot(s.x - one.x, s.y - one.y) > (s.reach + one.reach) * 1.35)) stones.push(one);
    }
    return stones;
  }

  //: Marbling is a few exact moves of the whole surface (Jaffer's mathematical marbling): a drop pushes all the ink there is
  //: outwards and keeps its area, a stylus or a comb draws it along, a stirring turns it. `m` is the move and `k` how much
  //: of it is done; the points of one outline go from `src` to `dst`.
  const MARBLING = {
    drop(m, k, src, dst, from, to) {
      const rr = m.r * m.r * k;
      for (let i = from; i < to; i += 2) {
        const dx = src[i] - m.x, dy = src[i + 1] - m.y;
        const q = Math.sqrt(1 + rr / (dx * dx + dy * dy + 0.01));
        dst[i] = m.x + dx * q; dst[i + 1] = m.y + dy * q;
      }
    },
    //: The stylus is on its way: what it has not come to yet has not moved, and the ink just ahead of it is pressed
    //: together till it has gone by.
    draw(m, k, src, dst, from, to) {
      const tip = -m.long + k * (m.long * 2 + m.soft);
      for (let i = from; i < to; i += 2) {
        const dx = src[i] - m.x, dy = src[i + 1] - m.y;
        const off = dy * m.cos - dx * m.sin, past = bgClamp((tip - dx * m.cos - dy * m.sin) / m.soft, 0, 1);
        const wave = 0.5 + 0.5 * Math.cos(off * m.teeth);
        const pull = m.teeth ? wave * wave * (m.both ? Math.cos(off * m.teeth / 2) : 1) : m.wide / (off * off + m.wide);
        const by = m.r * pull * past * past * (3 - 2 * past);
        dst[i] = src[i] + m.cos * by; dst[i + 1] = src[i + 1] + m.sin * by;
      }
    },
    stir(m, k, src, dst, from, to) {
      for (let i = from; i < to; i += 2) {
        const dx = src[i] - m.x, dy = src[i + 1] - m.y;
        const a = m.turn * k * Math.exp(-(dx * dx + dy * dy) / m.wide), c = Math.cos(a), s = Math.sin(a);
        dst[i] = m.x + dx * c - dy * s; dst[i + 1] = m.y + dx * s + dy * c;
      }
    },
  };
  //: An outline with a point put in wherever two have been drawn far apart: on the curve through their neighbours, not on the
  //: straight line between them. One that has come to lie on the last is left out. Returns how many points there are now.
  function bgFiner(line, at, n, spare, most, far) {
    let out = 0;
    for (let i = 0; i < n; i++) {
      const [b, c] = [at + i * 2, at + (i + 1) % n * 2];
      if (out && out + n - i > 12 && Math.abs(line[b] - spare[out * 2 - 2]) + Math.abs(line[b + 1] - spare[out * 2 - 1]) < far * 0.3) continue;
      spare[out * 2] = line[b]; spare[out * 2 + 1] = line[b + 1]; out++;
      const dx = line[c] - line[b], dy = line[c + 1] - line[b + 1];
      if (dx * dx + dy * dy < far * far || out + n - i >= most) continue;
      const [a, d] = [at + (i + n - 1) % n * 2, at + (i + 2) % n * 2];
      for (let q = 0; q < 2; q++) spare[out * 2 + q] = (9 * (line[b + q] + line[c + q]) - line[a + q] - line[d + q]) / 16;
      out++;
    }
    for (let i = 0; i < out * 2; i++) line[at + i] = spare[i];
    return out;
  }

  //: The tray the inks lie on, and what is done to it. Every outline is kept (`base`) and shown a part of the way through
  //: what is being done (`now`); all of it is set aside once, so a frame asks for no memory.
  const DROPS = 64, LINE_MOST = 480, LINE_SPAN = LINE_MOST * 2, LINE_FAR = 17;
  function bgTray(W, H, rand) {
    const base = new Float32Array(DROPS * LINE_SPAN), now = new Float32Array(DROPS * LINE_SPAN), spare = new Float32Array(LINE_SPAN + 8);
    const count = new Int16Array(DROPS), inkOf = new Uint8Array(DROPS), order = new Uint8Array(DROPS), size = Math.sqrt(W * H);
    const m = { kind: "drop", x: 0, y: 0, r: 0, cos: 1, sin: 0, teeth: 0, both: false, wide: 1, turn: 0, long: Math.hypot(W, H), soft: size * 1.2, secs: 1 };
    const share = (from, to) => from + rand() * (to - from);
    const ink = () => { const at = rand(); return at < 0.28 ? 0 : at < 0.52 ? 1 : at < 0.72 ? 2 : at < 0.94 ? 3 : 4; };
    //: Where it is dropped: places over the whole tray, each in its own part of it.
    const across = Math.max(2, Math.round(3.6 * Math.sqrt(W / H))), down = Math.max(2, Math.round(3.6 * Math.sqrt(H / W)));
    const pools = Array.from({ length: across * down }, (_, i) => ({ x: W * (i % across + share(0.15, 0.85)) / across, y: H * (Math.floor(i / across) + share(0.15, 0.85)) / down }));
    const T = {
      m, now, count, inkOf, order, held: 0, fresh: -1,
      //: A drop is made ready, `r` wide, in a place of its own among the outlines.
      drop(pool, r) {
        m.kind = "drop"; m.r = r; m.secs = 6 + r / size * 100;
        m.x = pool.x + share(-0.035, 0.035) * size; m.y = pool.y + share(-0.035, 0.035) * size;
        //: No room for another: the oldest, which the rest have pushed the furthest out, is the one that goes.
        if (T.held === DROPS) { T.fresh = order[0]; for (let i = 1; i < DROPS; i++) order[i - 1] = order[i]; T.held--; } else T.fresh = T.held;
        const at = T.fresh * LINE_SPAN, under = T.held ? inkOf[order[T.held - 1]] : 9;
        count[T.fresh] = 28;
        for (let i = 0; i < 28; i++) { base[at + i * 2] = m.x + Math.cos(i * 0.2244) * r; base[at + i * 2 + 1] = m.y + Math.sin(i * 0.2244) * r; }
        do inkOf[T.fresh] = ink(); while (inkOf[T.fresh] === under);
      },
      //: The next thing done: a drop, a stylus drawn through, a stirring, or a comb, which goes up, down or across.
      plan(kind) {
        if (kind === "drop") { T.drop(pools[Math.floor(rand() * pools.length)], size * share(0.014, 0.04)); return; }
        T.finer(LINE_FAR / 2); // these draw two points far apart
        const comb = kind === "comb", a = comb ? Math.floor(rand() * 4) * 1.5708 + share(-0.06, 0.06) : rand() * 6.2832;
        T.fresh = -1;
        m.kind = comb ? "draw" : kind;
        m.x = W * share(0.1, 0.9); m.y = H * share(0.1, 0.9);
        m.cos = Math.cos(a); m.sin = Math.sin(a);
        m.teeth = comb ? 6.2832 / (size * share(0.1, 0.2)) : 0;
        m.both = rand() < 0.4;
        m.turn = (rand() < 0.5 ? -1 : 1) * share(1.2, 3);
        m.wide = (size * (kind === "stir" ? share(0.2, 0.36) : share(0.05, 0.1))) ** 2;
        m.r = (rand() < 0.5 ? -1 : 1) * size * (comb ? share(0.06, 0.13) : share(0.12, 0.26));
        m.secs = share(14, 21);
      },
      move(k) { for (let i = 0; i < T.held; i++) { const s = order[i]; MARBLING[m.kind](m, k, base, now, s * LINE_SPAN, s * LINE_SPAN + count[s] * 2); } },
      finer(far) { for (let i = 0; i < T.held; i++) { const s = order[i]; count[s] = bgFiner(base, s * LINE_SPAN, count[s], spare, LINE_MOST, far); } },
      //: Done: what it came to is what the next thing is done to.
      keep() {
        T.move(1);
        for (let i = 0; i < T.held; i++) {
          const s = order[i], at = s * LINE_SPAN;
          for (let j = at; j < at + count[s] * 2; j++) base[j] = now[j];
        }
        T.finer(LINE_FAR);
        if (T.fresh >= 0) order[T.held++] = T.fresh;
        T.fresh = -1;
      },
      //: How this sheet was made, before anybody looks. One ring in another at every place until the inks together cover about
      //: as much as the water (a drop keeps its area, whatever is done to it); then worked, a little at a time, the points
      //: between found again after each. The small drops go on before the last comb: left whole on top of a finished sheet,
      //: they were stickers on it, and a sheet with no comb through it was cut paper.
      begin() {
        const one = size * Math.sqrt(1.15 / (3.1416 * (DROPS - 10)));
        for (let i = 0; i < DROPS - 10; i++) { T.drop(pools[i % pools.length], one * share(0.6, 1.35)); T.keep(); }
        for (const kind of MARBLED[Math.floor(rand() * MARBLED.length)]) {
          if (kind === "drops") { for (let i = 0; i < 6; i++) { T.plan("drop"); T.keep(); } continue; }
          T.plan(kind);
          m.r /= 6; m.turn /= 6;
          for (let i = 0; i < 6; i++) T.keep();
        }
      },
    };
    return T;
  }
  const MARBLED = [["stir", "comb", "drops", "comb"], ["comb", "comb", "drops", "stir"], ["comb", "drops", "comb", "comb"], ["stir", "draw", "drops", "comb"], ["draw", "comb", "drops", "comb"]];
  //: One ink's outline, through the middles of its points. In quarter pixels, whole ones: a fraction handed to the canvas
  //: is a thing on the heap each time, and there are thousands of them here.
  function bgInk(g, line, at, end) {
    let x = line[end - 2], y = line[end - 1];
    g.beginPath();
    g.moveTo((x + line[at]) * 2 | 0, (y + line[at + 1]) * 2 | 0);
    for (let i = at; i < end; i += 2) {
      x = line[i]; y = line[i + 1];
      const j = i + 2 < end ? i + 2 : at;
      g.quadraticCurveTo(x * 4 | 0, y * 4 | 0, (x + line[j]) * 2 | 0, (y + line[j + 1]) * 2 | 0);
    }
    g.fill();
  }

  Object.assign(BG_ART_BUILDERS, {

    // A walker's map: lines of equal height over hills that wander, every fourth one bold, their hue climbing with them.
    // A hill is a bell, which is one number along times one down, so fifteen of them over seven thousand crossings
    // are worked out from two short tables; the land under them is noise drawn once. A whole map is 8ms of line, so it is
    // drawn a few heights a frame on the sheet that is not showing (the runtime's `twin`), and the two change places when it
    // is done: three maps a second, over hills that move three pixels in one.
    contours(p, ctx) {
      const CELL = 16, LEVELS = 15, FRAMES = 6, LOW = 0.16, STEP = 0.105;
      const tone = (k) => bgHsla(ctx.baseHue - 26 + 58 * k, ctx.dark ? 52 : 46, ctx.dark ? 54 + 22 * k : 48 - 14 * k, ctx.dark ? 0.66 : 0.66);
      let W = 0, H = 0, cols = 0, rows = 0, many = 0, clock = 0;
      let turn = 0, sheets = [], land, high, hx, hy, across, down, seat;
      const inks = [];
      const survey = () => {
        for (let i = 0; i < many; i++) {
          const o = i * 6;
          const x = W * (seat[o] + 0.07 * Math.sin(clock * seat[o + 2] + seat[o + 3]));
          const y = H * (seat[o + 1] + 0.09 * Math.cos(clock * seat[o + 2] * 0.8 + seat[o + 4]));
          const wide = seat[o + 5];
          for (let c = 0; c < cols; c++) { const u = (c * CELL - x) / (hx * wide); across[i * cols + c] = Math.exp(-u * u); }
          for (let r = 0; r < rows; r++) { const u = (r * CELL - y) / (hy / wide); down[i * rows + r] = Math.exp(-u * u); }
        }
        for (let r = 0; r < rows; r++) {
          const row = r * cols;
          for (let c = 0; c < cols; c++) high[row + c] = land[row + c];
          for (let i = 0; i < many; i++) {
            const k = down[i * rows + r] * (i % 4 === 3 ? -0.5 : 0.85), at = i * cols;
            if (k < 0.004 && k > -0.004) continue;
            for (let c = 0; c < cols; c++) high[row + c] += k * across[at + c];
          }
        }
      };
      return {
        background: "keep",
        twin: true,
        fps: 15,
        darkCap: 0.2,
        lightFloor: 0.24,
        init() {
          W = p.width; H = p.height; turn = 0;
          sheets = [{ canvas: p.canvas, g: p.drawingContext, clear: () => p.clear() }];
          if (p.twin) sheets.push(p.twin);
          cols = Math.ceil(W / CELL) + 2; rows = Math.ceil(H / CELL) + 2;
          const rand = bgRandom(bgArtGrain(ctx, 11, 41));
          many = Math.round(bgClamp(W * H / 62000, 7, 34) * (0.5 + 0.5 * ctx.density));
          //: A hill is a hill's size on any window: more of them on a wide one, not bigger ones.
          hx = hy = bgClamp(Math.sqrt(W * H / many) * 0.62, 90, 260);
          land = new Float32Array(cols * rows); high = new Float32Array(cols * rows);
          across = new Float32Array(many * cols); down = new Float32Array(many * rows);
          seat = Float32Array.from({ length: many * 6 }, (_, i) => [rand() * 1.1 - 0.05, rand() * 1.1 - 0.05, 0.008 + rand() * 0.012, rand() * 6.28, rand() * 6.28, 0.75 + rand() * 0.6][i % 6]);
          const lattice = bgLattice(bgArtGrain(ctx, 11, 41)), line = new Uint8Array(cols);
          for (let r = 0; r < rows; r++) {
            bgFbmRow(lattice, line, cols, 0, CELL / 240, r * CELL / 240);
            for (let c = 0; c < cols; c++) land[r * cols + c] = line[c] / 255 * 0.9;
          }
          inks.length = 0;
          for (let i = 0; i < LEVELS; i++) inks.push(tone(i / (LEVELS - 1)));
          if (!ctx.still) this.settle();
        },
        settle() {
          clock = 0;
          survey();
          p.clear();
          this.lines(p.drawingContext, 0, LEVELS);
          if (p.twin) p.twin.canvas.style.opacity = "0";
        },
        frame() {
          if (!p.twin) return; // one sheet, a still picture: the settled map is it
          const back = sheets[1];
          if (turn === 0) { clock++; survey(); back.clear(); }
          else this.lines(back.g, (turn - 1) * LEVELS / (FRAMES - 1), turn * LEVELS / (FRAMES - 1));
          if (++turn < FRAMES) return;
          turn = 0;
          back.canvas.style.opacity = "";
          sheets[0].canvas.style.opacity = "0";
          sheets.reverse();
        },
        lines(g, from, to) {
          for (let i = from; i < to; i++) {
            g.strokeStyle = inks[i];
            g.lineWidth = i % 4 === 1 ? 1.9 : 0.9;
            g.beginPath();
            bgTrace(g, high, cols, rows, CELL, LOW + i * STEP);
            g.stroke();
          }
        },
      };
    },

    // A stone garden: grooves drawn past a few stones the way slow water would go, rings about each stone, and a rake that
    // is always on its way over it, one band at a time, first this way and then back. Only the rake's own few pixels are
    // drawn a frame; the sheet is kept.
    sand(p, ctx) {
      const GAP = 11, TEETH = 7, STEP = 6;
      const BAND = GAP * TEETH;
      let W = 0, H = 0, rand = Math.random, stones = [], bands = 0, band = 0, x = 0, way = 1, dark = "", lit = "", next = [0, 0, 0], under = null;
      const edge = new Float32Array(4), tooth = new Float32Array(TEETH * 2);
      const groove = (gx, y0) => bgGroove(stones, next, gx, y0);
      //: A whole band at once, before anybody looks: a line a tooth, where the rake's own steps are a stroke each.
      const swath = (g) => {
        const top = band * BAND - GAP / 2, last = W + STEP;
        const along = (y0, back) => { for (let at = 0; at <= last; at += STEP) { const x0 = back ? last - at : at - STEP; g.lineTo(x0, groove(x0, y0)); } };
        g.globalCompositeOperation = "destination-out";
        g.fillStyle = "#000";
        g.beginPath();
        along(top, false); along(top + BAND, true);
        g.fill();
        g.globalCompositeOperation = "source-over";
        g.beginPath();
        for (let i = 0; i < TEETH; i++) { const y0 = top + (i + 0.5) * GAP; g.moveTo(-STEP, groove(-STEP, y0)); along(y0, false); }
        for (const [ink, by, thick] of INKS) {
          g.strokeStyle = ink === 0 ? dark : lit;
          g.lineWidth = thick;
          g.save(); g.translate(0, by); g.stroke(); g.restore();
        }
      };
      //: The rake's next step: the old grooves under it smoothed away, then its teeth's own.
      const rake = (g, from, to) => {
        const top = band * BAND - GAP / 2;
        edge[0] = groove(from, top); edge[1] = groove(to, top); edge[2] = groove(from, top + BAND); edge[3] = groove(to, top + BAND);
        for (let i = 0; i < TEETH; i++) { const y0 = top + (i + 0.5) * GAP; tooth[i * 2] = groove(from, y0); tooth[i * 2 + 1] = groove(to, y0); }
        g.globalCompositeOperation = "destination-out";
        g.fillStyle = "#000";
        g.beginPath();
        g.moveTo(from - way, edge[0]); g.lineTo(to, edge[1]); g.lineTo(to, edge[3]); g.lineTo(from - way, edge[2]);
        g.fill();
        g.globalCompositeOperation = "source-over";
        for (const [ink, by, thick] of INKS) {
          g.strokeStyle = ink === 0 ? dark : lit;
          g.lineWidth = thick;
          g.beginPath();
          for (let i = 0; i < TEETH; i++) {
            g.moveTo(from, tooth[i * 2] + by); g.lineTo(to, tooth[i * 2 + 1] + by);
          }
          g.stroke();
        }
      };
      const pass = () => {
        band++;
        way = -way;
        if (band >= bands) { band = 0; next = [rand() < 0.4 ? 0 : 5 + rand() * 12, 6.28 / (300 + rand() * 500), rand() * 6.28]; }
        x = way > 0 ? -STEP : W + STEP;
      };
      //: The stones and their rings never change: one picture under the sheet, which costs a frame nothing.
      const setting = () => {
        const canvas = bgGarden(W, H, stones, ctx, rand, [dark, lit]);
        if (ctx.still) under = canvas; // `settle` lays it under the grooves: the rake would take it off
        else p.canvas.style.backgroundImage = `url(${canvas.toDataURL()})`;
      };
      return {
        background: "keep",
        fps: 20,
        darkCap: 0.16,
        lightFloor: 0.36,
        init() {
          W = p.width; H = p.height;
          rand = bgRandom(bgArtGrain(ctx, 23, 67));
          dark = bgHsla(ctx.baseHue, ctx.dark ? 34 : 32, ctx.dark ? 9 : 66, ctx.dark ? 0.8 : 0.5);
          lit = bgHsla(ctx.baseHue + 12, ctx.dark ? 36 : 40, ctx.dark ? 54 : 94, ctx.dark ? 0.55 : 0.75);
          stones = bgStones(W, H, rand);
          setting();
          bands = Math.ceil((H + GAP) / BAND);
          band = 0; way = 1; x = -STEP;
          if (!ctx.still) this.settle(); // begun before anybody looks
        },
        //: The whole garden is raked before anybody looks, and the rake is already a third of the way down again.
        settle() {
          const g = p.drawingContext, first = Math.round(bands / 3);
          for (let i = 0; i < bands + (ctx.still ? 0 : first); i++) {
            swath(g);
            pass();
          }
          if (!under) return;
          g.globalCompositeOperation = "destination-over";
          g.drawImage(under, 0, 0, W, H);
          g.globalCompositeOperation = "source-over";
          under = null;
        },
        frame() {
          rake(p.drawingContext, x, x + way * 2);
          x += way * 2;
          if (way > 0 ? x > W : x < 0) pass();
        },
      };
    },

    // Marbled paper: inks dropped on water, combed and stirred, and still being worked on. Every outline is moved exactly by
    // what is done to it (`MARBLING`), so colours never mix, as they do not on the tray. One thing is done at a time, slowly;
    // between two of them nothing is drawn at all. A whole sheet is drawn a few outlines a frame on the one that is not
    // showing (the runtime's `twin`), five sheets a second. How it was made (stirred, combed, combed twice) is the start's own.
    marble(p, ctx) {
      const REST = 12, FRAMES = 4, FPS = 20;
      let W = 0, H = 0, rand = Math.random, tray = null, done = 0, turn = 0, part = 0, inks = [], sheets = [];
      //: Some of the outlines, from the oldest to the newest: `from` and `to` are shares of them.
      const show = (g, from, to) => {
        const { m, now, count, inkOf, order, held, fresh } = tray;
        if (!from) { g.fillStyle = inks[5]; g.fillRect(0, 0, W, H); }
        g.save();
        g.scale(0.25, 0.25);
        for (let i = Math.round(held * from); i < Math.round(held * to); i++) {
          const s = order[i];
          g.fillStyle = inks[inkOf[s]];
          bgInk(g, now, s * LINE_SPAN, s * LINE_SPAN + count[s] * 2);
        }
        g.restore();
        if (to < 1 || fresh < 0 || part <= 0) return;
        //: The drop itself, as wide as what it has pushed aside.
        g.fillStyle = inks[inkOf[fresh]];
        g.beginPath(); g.arc(m.x, m.y, m.r * Math.sqrt(part), 0, 6.2832); g.fill();
      };
      const next = () => {
        const at = rand(), { m } = tray;
        tray.plan(at < 0.56 ? "drop" : at < 0.72 ? "draw" : at < 0.88 ? "stir" : "comb");
        done = 0;
        if (m.kind === "drop") return;
        //: In view it is done with a slow hand: a third as far, in twice the time.
        m.r *= 0.36; m.turn *= 0.36; m.secs *= 2;
      };
      //: A step on. False when there is nothing new to see.
      const on = () => {
        const { m } = tray, was = done;
        done += (was < 1 ? FRAMES : 1) / (FPS * m.secs); // a sheet is FRAMES frames, a rest one at a time
        if (done >= 1 + REST / m.secs) { tray.keep(); next(); return false; }
        if (was >= 1) return false; // looked at, before the next thing is done
        const t = Math.min(1, done);
        tray.move(part = m.kind === "draw" ? t : t * t * (3 - 2 * t));
        return true;
      };
      return {
        background: "keep",
        twin: true,
        fps: FPS,
        pixelDensity: 0.7,
        darkCap: 0.13,
        lightFloor: 0.42,
        init() {
          W = p.width; H = p.height; turn = 0;
          sheets = [{ canvas: p.canvas, g: p.drawingContext }];
          if (p.twin) sheets.push(p.twin);
          rand = bgRandom(bgArtGrain(ctx, 31, 59));
          const wide = 16 + rand() * 34, side = rand() < 0.5 ? -1 : 1;
          const calm = ctx.bare ? 1 : 0.62; // behind words the inks lie nearer each other than on a sheet looked at alone
          inks = (ctx.dark
            ? [[0, 40, 27], [wide * side, 40, 21], [-wide * side, 34, 34], [wide * 0.5, 22, 12], [-72 * side, 30, 36], [0, 30, 16]]
            : [[0, 46, 80], [wide * side, 48, 72], [-wide * side, 42, 87], [wide * 0.5, 20, 95], [-72 * side, 40, 72], [0, 30, 91]]
          ).map(([h, s, l], i, all) => bgHsla(ctx.baseHue + h, s * calm, all[5][2] + (l - all[5][2]) * calm, 1));
          tray = bgTray(W, H, rand);
          tray.begin();
          next();
          tray.move(part = 0);
          show(p.drawingContext, 0, 1);
          if (p.twin) p.twin.canvas.style.opacity = "0";
        },
        frame() {
          if (ctx.still || (turn === 0 && !on())) return;
          const back = sheets[1] || sheets[0];
          //: One sheet only (a scene's): all of it at once, or it would be seen being drawn.
          if (sheets[1] || turn === FRAMES - 1) show(back.g, sheets[1] ? turn / FRAMES : 0, (turn + 1) / FRAMES);
          if (++turn < FRAMES) return;
          turn = 0;
          if (!sheets[1]) return;
          back.canvas.style.opacity = "";
          sheets[0].canvas.style.opacity = "0";
          sheets.reverse();
        },
      };
    },
  });
})();
