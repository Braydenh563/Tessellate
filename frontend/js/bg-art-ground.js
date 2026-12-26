// bg-art-ground.js: the two styles drawn on the ground (owner, 2026-12-26: more backgrounds, of a kind that was missing):
// Contour lines, a map of hills that slowly move, and Raked sand, a stone garden being raked.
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
      const groove = (gx, y0) => {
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
      };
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
        const canvas = document.createElement("canvas");
        canvas.width = Math.round(W); canvas.height = Math.round(H);
        const g = canvas.getContext("2d");
        const bed = g.createLinearGradient(0, 0, W * 0.5, H);
        bed.addColorStop(0, bgHsla(ctx.baseHue + 10, 24, ctx.dark ? 26 : 86, 0.42));
        bed.addColorStop(1, bgHsla(ctx.baseHue - 10, 26, ctx.dark ? 15 : 78, 0.42));
        g.fillStyle = bed;
        g.fillRect(0, 0, W, H);
        for (const s of stones) {
          bgStone(g, s, ctx, rand, [dark, lit]);
        }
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
  });
})();
