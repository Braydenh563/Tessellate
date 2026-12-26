// bg-art-nature.js: the quieter backgrounds (dusk, ripples, fireflies, rain, wander, drift), out of bg-art.js.
// Each is a place or a material drawn for cost first: a small backing store, a low frame rate, every colour and sprite
// built in `init`, positions in typed arrays. Their measured frame costs are in bg-art.js's table, beside the others.
// Classic script, wrapped; loads right after bg-art-webs.js, sharing the `window.BgArtKit` kit.

(() => {
  const kit = window.BgArtKit;
  const { BG_ART_BUILDERS, bgArtFrameRate, bgArtGrain, bgClamp, bgFbmRow, bgFlow, bgGlowSprite, bgHslToRgb, bgHsla, bgLattice, bgRandom, bgSprite, bgTurnBack } = kit;

  //: A colour from `bgHslToRgb` as one pixel of an ImageData's 32-bit view.
  const bgPixel = (c, a) => ((a << 24) | (c[2] << 16) | (c[1] << 8) | c[0]) >>> 0;

  //: One ridge of Dusk's country, as wide as the window: a skyline of four sines, solid at its edge and lost in haze lower
  //: down; the nearest carries a line of firs. In backing pixels, so a frame copies it one to one.
  function bgRidge(w, h, rand, tone, firs) {
    return bgSprite(w, h, (g) => {
      const at = [rand() * 7, rand() * 7, rand() * 7, rand() * 7];
      const line = (x) => h * (0.3 + 0.13 * Math.sin(x / w * 5 + at[0]) + 0.07 * Math.sin(x / w * 13 + at[1]) + 0.025 * Math.sin(x / w * 37 + at[2]) + 0.01 * Math.sin(x / w * 90 + at[3]));
      const haze = g.createLinearGradient(0, h * 0.1, 0, h);
      haze.addColorStop(0, tone(1));
      haze.addColorStop(firs ? 1 : 0.95, tone(firs ? 1 : 0.15));
      g.fillStyle = haze;
      g.beginPath();
      g.moveTo(0, h);
      for (let x = 0; x <= w + 2; x += 2) g.lineTo(x, line(x));
      g.lineTo(w, h);
      g.fill();
      if (!firs) return;
      for (let x = rand() * 9; x < w; x += 3 + rand() * rand() * 46) {
        const tall = h * (0.07 + 0.13 * rand()), y = line(x) + 2;
        g.beginPath();
        for (let k = 0; k < 4; k++) {
          const top = y - tall * (1 - k * 0.22), wide = tall * (0.09 + k * 0.055);
          g.moveTo(x, top);
          g.lineTo(x + wide, top + tall * 0.34);
          g.lineTo(x - wide, top + tall * 0.34);
        }
        g.fill();
      }
    });
  }

  //: Lit windows and lamps a long way off through wet glass: discs, larger and paler the nearer they are, in the accent and
  //: a warm light, over the glow of the street.
  function bgTown(w, h, rand, { baseHue, dark }) {
    return bgSprite(w, h, (g) => {
      const street = g.createLinearGradient(0, h * 0.1, 0, h);
      street.addColorStop(0, bgHsla(baseHue + 14, 50, dark ? 22 : 80, 0));
      street.addColorStop(1, bgHsla(baseHue + 14, 50, dark ? 22 : 80, 0.42));
      g.fillStyle = street;
      g.fillRect(0, 0, w, h);
      const many = Math.round(12 + w / 24);
      for (let i = 0; i < many; i++) {
        const near = i / many, r = Math.min(h, w * 0.8) * (0.022 + near * near * 0.075) * (0.8 + rand() * 0.5);
        const x = rand() * w, y = h * (0.66 + (rand() - 0.5) * (0.3 + near * 0.5));
        const hue = rand() < 0.4 ? 34 + rand() * 14 : baseHue + (rand() - 0.5) * 70;
        const disc = g.createRadialGradient(x, y, 0, x, y, r), a = 0.62 - near * 0.36;
        disc.addColorStop(0, bgHsla(hue, 72, dark ? 58 : 66, a * 0.75));
        disc.addColorStop(0.78, bgHsla(hue, 72, dark ? 58 : 66, a));
        disc.addColorStop(1, bgHsla(hue, 72, dark ? 58 : 66, 0));
        g.fillStyle = disc;
        g.fillRect(x - r, y - r, r * 2, r * 2);
      }
    });
  }

  //: A bead of water on a pane: what is behind it is upside down in it, so it is dark at its top and bright at its foot.
  function bgBead(hue, dark) {
    return bgSprite(24, 24, (g) => {
      const body = g.createLinearGradient(0, 2, 0, 22);
      body.addColorStop(0, bgHsla(hue, 45, dark ? 30 : 42, 0.85));
      body.addColorStop(0.55, bgHsla(hue, 45, dark ? 45 : 72, 0.28));
      body.addColorStop(1, bgHsla(hue, 55, dark ? 78 : 97, 0.85));
      g.fillStyle = body;
      g.beginPath();
      g.arc(12, 12, 10.5, 0, Math.PI * 2);
      g.fill();
      g.fillStyle = bgHsla(hue, 30, dark ? 92 : 100, 0.95);
      g.beginPath();
      g.ellipse(8.5, 7, 2.6, 1.7, -0.6, 0, Math.PI * 2);
      g.fill();
    });
  }

  Object.assign(BG_ART_BUILDERS, {
    // Dusk: hill country after the sun has gone. Four ridges, each paler than the one in front, the last light breathing
    // behind them, banks of mist sliding between, and now and then a skein of birds going home. The ridges, the sky and
    // the mist are sprites in the canvas's own pixels, copied and never scaled; the sky, the light and the far ridge, which
    // change over a minute, are put together once every four seconds.
    dusk(p, ctx) {
      const RIDGES = 4, BIRDS = 9;
      const ridges = [];
      let edge = 0, sky = null, glow = null, far = null, mist = null, W = 0, H = 0, secs = 0, k = 2, ink = "", lead = 0, height = 0, stale = 0;
      return {
        background: "keep",
        pixelDensity: 0.4,
        fps: 10,
        darkCap: 0.05,
        lightFloor: 0.55,
        init() {
          W = p.width; H = p.height; stale = 0;
          const bw = p.canvas.width, bh = p.canvas.height, h = ctx.baseHue, rand = bgRandom(bgArtGrain(ctx, 5, 41));
          k = W / bw;
          edge = Math.ceil(kit.parallax.reach / k) + 1; // the near ridges are that much wider at each end, to lean
          lead = rand() * 20; height = 0.2 + rand() * 0.15;
          sky = bgSprite(bw, bh, (g) => {
            const grad = g.createLinearGradient(0, 0, 0, bh * 0.8);
            grad.addColorStop(0, bgHsla(h + 14, ctx.dark ? 45 : 50, ctx.dark ? 8 : 90, 1));
            grad.addColorStop(0.55, bgHsla(h, ctx.dark ? 40 : 55, ctx.dark ? 15 : 93, 1));
            grad.addColorStop(1, bgHsla(h - 34, ctx.dark ? 50 : 70, ctx.dark ? 27 : 90, 1));
            g.fillStyle = grad;
            g.fillRect(0, 0, bw, bh);
            if (!ctx.dark) return;
            for (let i = 0; i < 90; i++) {
              const y = rand() ** 1.6 * bh * 0.55, s = rand() < 0.12 ? 1.6 : 1;
              g.fillStyle = bgHsla(h + 20, 25, 88, (0.25 + 0.6 * rand()) * (1 - y / bh * 1.6));
              g.fillRect(rand() * bw, y, s, s);
            }
          });
          glow = bgGlowSprite(h - 44, 80, ctx.dark ? 46 : 74, ctx.dark ? 0.75 : 0.85, 192, 0.3);
          ridges.length = 0;
          for (let i = 0; i < RIDGES; i++) {
            const near = i / (RIDGES - 1);
            const tone = (a) => bgHsla(h - 26 + near * 34, ctx.dark ? 42 : 48 - near * 6, ctx.dark ? 21 - near * 15 : 84 - near * 20, a);
            ridges.push(bgRidge(bw + (i ? 2 * edge : 0), Math.round(bh * (0.34 + near * 0.06)), rand, tone, i === RIDGES - 1));
          }
          far = bgSprite(bw, bh, () => {});
          mist = bgSprite(bw, Math.round(bh * 0.16), (g, w, hh) => {
            for (let i = 0; i < 16; i++) {
              const r = hh * (0.3 + rand() * 0.2), x = rand() * w;
              for (const at of [x - w, x, x + w]) {
                g.setTransform(5, 0, 0, 1, at, hh / 2);
                const puff = g.createRadialGradient(0, 0, 0, 0, 0, r);
                puff.addColorStop(0, bgHsla(h - 20, 40, ctx.dark ? 34 : 96, ctx.dark ? 0.2 : 0.3));
                puff.addColorStop(1, bgHsla(h - 20, 40, ctx.dark ? 34 : 96, 0));
                g.fillStyle = puff;
                g.fillRect(-r, -r, r * 2, r * 2);
              }
            }
          });
          ink = bgHsla(h, 35, ctx.dark ? 4 : 42, 0.8);
        },
        // The skein: a leader and two arms behind it, each beating its wings on its own count.
        birds(g) {
          const t = (secs + lead) % 70 - 6;
          if (t < 0 || t > 40) return;
          g.strokeStyle = ink;
          g.lineWidth = 1.6;
          g.beginPath();
          for (let i = 0; i < BIRDS; i++) {
            const back = (i + 1) >> 1, side = i % 2 ? -1 : 1;
            const x = t / 36 * (W + 240) - 60 - back * 17 + Math.sin(secs * 0.7 + i) * 2;
            const y = H * height - t * 2 + back * 8 * side + back * 3 + Math.sin(secs * 0.9 + i * 2) * 2;
            const beat = Math.sin(secs * 9 + i * 1.7) * 4;
            g.moveTo(x - 6, y - beat);
            g.quadraticCurveTo(x - 2, y - 1, x, y);
            g.quadraticCurveTo(x + 2, y - 1, x + 6, y - beat);
          }
          g.stroke();
        },
        distance(bw, bh) {
          const g = far.getContext("2d");
          const r = Math.max(bw * 0.3, bh * 0.42) * (0.94 + 0.06 * Math.sin(secs * 0.23)) * (0.75 + 0.25 * ctx.density);
          g.drawImage(sky, 0, 0);
          g.drawImage(glow, bw * (0.5 + 0.22 * Math.sin(secs * 0.013 + lead)) - r * 1.4, bh * 0.64 - r * 0.6, r * 2.8, r * 1.2);
          g.drawImage(ridges[0], 0, Math.round(bh * 0.52));
        },
        frame() {
          const g = p.drawingContext, bw = sky.width, bh = sky.height;
          if (--stale < 0) { stale = 40; this.distance(bw, bh); }
          secs += 1 / Math.min(10, bgArtFrameRate());
          g.save();
          g.setTransform(1, 0, 0, 1, 0, 0);
          g.imageSmoothingEnabled = false;
          g.drawImage(far, 0, 0);
          for (let i = 1; i < RIDGES; i++) {
            const slide = Math.round(secs * (0.5 + i * 2.5) / k) % bw, y = Math.round(bh * (0.56 + i * 0.1));
            g.globalAlpha = 0.7 + 0.3 * Math.sin(secs * 0.11 + i * 2);
            if (slide) g.drawImage(mist, bw - slide, 0, slide, mist.height, 0, y, slide, mist.height);
            g.drawImage(mist, 0, 0, bw - slide, mist.height, slide, y, bw - slide, mist.height);
            g.globalAlpha = 1;
            g.drawImage(ridges[i], Math.round(kit.parallax.x * kit.parallax.reach * i / (RIDGES - 1) / k) - edge, Math.round(bh * (0.52 + i * 0.105)));
          }
          g.restore();
          this.birds(g);
        },
      };
    },

    // Ripples: still water with a real surface. The height of the water is a grid a fifth of the window a side, moved by
    // the wave equation, so rings widen, cross, and pass through each other; a frame shades each cell by its slope, as light
    // from one side does. Rain falls on it now and then, and a strider darts across and leaves its wake. Under it the light
    // lies on the bottom in slow threads (`bed`), painted once as a slope that is always there.
    ripples(p, ctx) {
      const SLOPES = new Uint32Array(512);
      const FPS = 20;
      let img = null, px = null, now = null, was = null, bed = null, bw = 0, bh = 0, rand = Math.random;
      let next = 0, tick = 0, sx = 0, sy = 0, dx = 0, dy = 0, dart = 0, gap = 30;
      return {
        background: "keep",
        pixelDensity: 0.2,
        fps: FPS,
        darkCap: 0.13,
        lightFloor: 0.42,
        init() {
          const g = p.drawingContext;
          bw = p.canvas.width; bh = p.canvas.height;
          img = g.createImageData(bw, bh);
          px = new Uint32Array(img.data.buffer);
          now = new Float32Array(bw * bh); was = new Float32Array(bw * bh);
          rand = bgRandom(bgArtGrain(ctx, 7, 11));
          sx = bw * 0.3; sy = bh * 0.6;
          bed = this.threads();
          gap = Math.round(34 - 20 * ctx.density);
          const h = ctx.baseHue;
          const still = bgHslToRgb(h, ctx.dark ? 45 : 50, ctx.dark ? 11 : 92);
          const lit = bgHslToRgb(h - 24, ctx.dark ? 60 : 30, ctx.dark ? 62 : 100);
          const shade = bgHslToRgb(h + 12, ctx.dark ? 50 : 58, ctx.dark ? 2 : 62);
          for (let i = 0; i < 512; i++) {
            const s = (i - 256) / 256, a = Math.min(1, Math.abs(s)) ** 0.8, to = s > 0 ? lit : shade;
            SLOPES[i] = bgPixel(still.map((c, n) => Math.round(c + (to[n] - c) * a)), Math.round(255 * (0.5 + 0.5 * a)));
          }
          if (!ctx.still) this.settle(); // begun before anybody looks: an empty pond filled up for half a minute
        },
        settle() {
          for (let i = 0; i < 70; i++) this.step();
        },
        // Where the noise crosses its middle is a thread of light; between them it is a little darker.
        threads() {
          const lat = bgLattice(bgArtGrain(ctx, 13, 5)), row = new Uint8Array(bw), bend = new Uint8Array(bw), out = new Int16Array(bw * bh);
          for (let y = 0; y < bh; y++) {
            bgFbmRow(lat, row, bw, 0, 0.034, y * 0.05);
            bgFbmRow(lat, bend, bw, 90, 0.011, y * 0.016);
            for (let x = 0; x < bw; x++) {
              const off = Math.abs(row[x] - 128) / 26;
              out[y * bw + x] = 256 - 10 + 62 * Math.exp(-off * off) * bgClamp((bend[x] - 80) / 90, 0, 1);
            }
          }
          return out;
        },
        // A dent with a soft edge: a hard one sets the grid itself ringing.
        press(x, y, r, deep) {
          const x0 = Math.max(1, (x - r) | 0), x1 = Math.min(bw - 2, (x + r) | 0), y1 = Math.min(bh - 2, (y + r) | 0);
          for (let j = Math.max(1, (y - r) | 0); j <= y1; j++) for (let i = x0; i <= x1; i++) {
            const d = ((i - x) ** 2 + (j - y) ** 2) / (r * r);
            if (d < 1) now[j * bw + i] -= deep * (1 - d) ** 2;
          }
        },
        step() {
          if (--next < 0) {
            next = gap * (0.3 + rand() * 1.7);
            const big = rand();
            this.press(rand() * bw, rand() * bh, 3.6 + big * 3.6, 0.8 + big * 0.6);
          }
          tick++;
          if (tick % 90 === 0) {
            const a = rand() * 6.28;
            dart = 26; dx = Math.cos(a) * 1.5; dy = Math.sin(a) * 1.5;
          }
          if (dart > 0) {
            dart--;
            const ease = dart / 26;
            dx = bgTurnBack(sx, dx, 8, bw - 8); dy = bgTurnBack(sy, dy, 8, bh - 8);
            sx += dx * ease; sy += dy * ease;
            this.press(sx, sy, 2.8, 0.22 * ease);
          }
          for (let y = 1; y < bh - 1; y++) {
            for (let i = y * bw + 1, end = i + bw - 2; i < end; i++) {
              const c = now[i];
              was[i] = (c + c - was[i] + 0.3 * (now[i - 1] + now[i + 1] + now[i - bw] + now[i + bw] - 4 * c)) * 0.991;
            }
            // The edge takes what its neighbour was, so a ring leaves the window and does not bounce off it.
            was[y * bw] = now[y * bw + 1]; was[y * bw + bw - 1] = now[y * bw + bw - 2];
          }
          for (let x = 0; x < bw; x++) { was[x] = now[x + bw]; was[(bh - 1) * bw + x] = now[(bh - 2) * bw + x]; }
          const t = now; now = was; was = t;
        },
        frame() {
          this.step();
          for (let y = 0; y < bh - 1; y++) {
            for (let i = y * bw, end = i + bw - 1; i < end; i++) {
              const s = (bed[i] + (now[i + 1] - now[i] + now[i + bw] - now[i]) * 900) | 0;
              px[i] = SLOPES[s < 0 ? 0 : s > 511 ? 511 : s];
            }
            px[y * bw + bw - 1] = px[y * bw + bw - 2];
          }
          px.copyWithin((bh - 1) * bw, (bh - 2) * bw, (bh - 1) * bw);
          p.drawingContext.putImageData(img, 0, 0);
        },
      };
    },

    // Fireflies: a meadow after dark. Grass stands along the foot of the window in two rows and leans with the wind; the
    // lights fly between the rows (each row a sprite, drawn anew on every other frame, for the wind is slow), each flashing as one does (up in a blink, down slowly, climbing as it burns), and a wave
    // of flashes crosses the field from time to time as they answer each other.
    fireflies(p, ctx) {
      const MAX = 48, BLADES = 100;
      const fx = new Float32Array(MAX), fy = new Float32Array(MAX), fp = new Float32Array(MAX), fs = new Float32Array(MAX);
      const gx = new Float32Array(BLADES), gh = new Float32Array(BLADES), gl = new Float32Array(BLADES), gw = new Float32Array(BLADES);
      const inks = [], rows = [];
      let halo = null, spark = null, W = 0, H = 0, n = 0, secs = 0, turn = 0;
      return {
        background: "clear",
        pixelDensity: 0.5,
        // A light moves 0.5 to 1.1 pixels a frame at 20 (INBOX 1436): 15 a
        // second, each draw carrying a third more motion.
        fps: 15,
        darkCap: 0.16,
        lightFloor: 0.34,
        init() {
          W = p.width; H = p.height;
          const rand = bgRandom(bgArtGrain(ctx, 13, 5));
          n = Math.round(14 + 24 * ctx.density);
          for (let i = 0; i < n; i++) {
            fx[i] = rand() * W; fy[i] = H * (0.28 + 0.68 * Math.sqrt(rand())); fp[i] = rand() * 6.28; fs[i] = 0.5 + rand() * 0.9;
          }
          const tall = Math.min(190, H * 0.24);
          for (let i = 0; i < BLADES; i++) {
            const front = i % 2;
            gx[i] = (i + rand() * 1.6) / BLADES * W;
            gh[i] = tall * (front ? 0.35 + 0.5 * rand() * rand() : 0.55 + 0.45 * rand());
            gl[i] = (rand() - 0.5) * 34; gw[i] = front ? 3.5 + rand() * 3 : 2.5 + rand() * 1.8;
          }
          const hue = ctx.baseHue + 40;
          halo = bgGlowSprite(hue, 90, ctx.dark ? 58 : 60, ctx.dark ? 1 : 0.8, 64, 0.3);
          spark = bgGlowSprite(hue + 8, 95, ctx.dark ? 86 : 42, 1, 16, 0.55);
          rows.length = inks.length = turn = 0;
          for (let i = 0; i < 2; i++) rows.push(bgSprite(p.canvas.width, Math.round((tall + 24) * p.canvas.width / W), () => {}));
          inks.push(bgHsla(ctx.baseHue, 34, ctx.dark ? 30 : 78, 0.8), bgHsla(ctx.baseHue + 8, 38, ctx.dark ? 17 : 66, 1));
        },
        settle() {
          secs = 3.4;
        },
        grass(front) {
          const row = rows[front], g = row.getContext("2d");
          g.setTransform(1, 0, 0, 1, 0, 0);
          g.clearRect(0, 0, row.width, row.height);
          g.setTransform(p.canvas.width / W, 0, 0, p.canvas.width / W, 0, row.height - H * p.canvas.width / W);
          g.fillStyle = inks[front];
          g.beginPath();
          for (let i = front; i < BLADES; i += 2) {
            const x = gx[i] + kit.parallax.x * kit.parallax.reach * (front ? 1.1 : 0.45), y = H + 4 - gh[i];
            const lean = gl[i] + (bgFlow(x * 0.0022 - secs * 0.22, 3) - 0.5) * gh[i] * 0.75 + Math.sin(secs * 1.7 + i) * 1.5;
            g.moveTo(x - gw[i], H + 4);
            g.quadraticCurveTo(x - gw[i] * 0.4, H - gh[i] * 0.5, x + lean, y);
            g.quadraticCurveTo(x + gw[i] * 0.9, H - gh[i] * 0.45, x + gw[i], H + 4);
          }
          g.fill();
        },
        lay(g, front) {
          g.save();
          g.setTransform(1, 0, 0, 1, 0, 0);
          g.drawImage(rows[front], 0, p.canvas.height - rows[front].height);
          g.restore();
        },
        frame() {
          const g = p.drawingContext;
          if (!turn) this.grass(1);
          this.grass(turn++ & 1);
          secs += 1 / Math.min(15, bgArtFrameRate());
          const k = Math.min(20, bgArtFrameRate()) / Math.min(15, bgArtFrameRate());
          this.lay(g, 0);
          for (let i = 0; i < n; i++) {
            const a = bgFlow(i * 0.37, secs * 0.05) * 12.56;
            // Its own count, pulled toward the wave crossing the field.
            const count = (secs * (0.16 + fs[i] * 0.05) + fp[i] * 0.35 + (fx[i] / W) * 0.9) % 1;
            const lit = count < 0.03 ? count / 0.03 : Math.max(0, 1 - (count - 0.03) / 0.5) ** 1.4;
            fx[i] += Math.cos(a) * fs[i] * 0.8 * k + kit.parallax.dx * kit.parallax.reach * fs[i];
            fy[i] += (Math.sin(a) * fs[i] * 0.5 + (H * 0.68 - fy[i]) * 0.0006 - lit * 0.9) * k;
            if (fx[i] < -20) fx[i] += W + 40; else if (fx[i] > W + 20) fx[i] -= W + 40;
            const s = (20 + fs[i] * 30) * (0.6 + 0.4 * lit), c = 2.4 + fs[i] * 3;
            if (lit > 0.05) {
              g.globalAlpha = lit * 0.85;
              g.drawImage(halo, fx[i] - s, fy[i] - s, s * 2, s * 2);
            }
            g.globalAlpha = 0.22 + 0.78 * lit;
            g.drawImage(spark, fx[i] - c, fy[i] - c, c * 2, c * 2);
          }
          g.globalAlpha = 1;
          this.lay(g, 1);
        },
      };
    },

    // Rain, seen through a window: streaks at three depths leaning with a gust that comes and goes, and on the pane beads
    // that sit until one is heavy enough to run, taking the beads in its way and leaving small ones behind it.
    // Beyond it a town at night, out of focus: painted once, small, as the canvas's own CSS background (the nebula of the
    // constellation is the same), so it costs a frame nothing. The streaks of a depth are one path; a bead is a copy of one sprite.
    rain(p, ctx) {
      const MAX = 220, BEADS = 90, RUNS = 5;
      const dx = new Float32Array(MAX), dy = new Float32Array(MAX), dv = new Float32Array(MAX);
      const bx = new Float32Array(BEADS), by = new Float32Array(BEADS), br = new Float32Array(BEADS);
      const rx = new Float32Array(RUNS), ry = new Float32Array(RUNS), rr = new Float32Array(RUNS), rv = new Float32Array(RUNS), rw = new Float32Array(RUNS);
      const inks = [], WIDE = [1.2, 1.6, 2.2], LONG = [2.6, 3.8, 5.4];
      let W = 0, H = 0, n = 0, beads = 0, spare = 0, secs = 0, bead = null, town = null, rand = Math.random;
      const start = (i, y) => { rx[i] = rand() * W; ry[i] = y; rr[i] = 5.5 + rand() * 3.5; rv[i] = 0; rw[i] = rand() * 9; };
      const settleBead = (i, x, y, r) => { bx[i] = x; by[i] = y; br[i] = r; };
      return {
        background: "clear",
        pixelDensity: 0.5,
        fps: 30,
        darkCap: 0.075,
        lightFloor: 0.4,
        init() {
          W = p.width; H = p.height;
          rand = bgRandom(bgArtGrain(ctx, 17, 3));
          n = Math.round(80 + 140 * ctx.density);
          for (let i = 0; i < n; i++) {
            const depth = i % 3;
            dx[i] = rand() * W; dy[i] = rand() * H; dv[i] = 5 + depth * 4 + rand() * 3;
          }
          beads = Math.round(BEADS * (0.5 + 0.5 * ctx.density));
          for (let i = 0; i < beads; i++) settleBead(i, rand() * W, rand() * H, 1.6 + rand() ** 3 * 8);
          for (let i = 0; i < RUNS; i++) start(i, rand() * H * 0.8);
          inks.length = 0;
          for (const [light, dark, a] of [[60, 46, 0.42], [52, 58, 0.55], [46, 70, 0.62]]) inks.push(bgHsla(ctx.baseHue, 42, ctx.dark ? dark : light, a));
          bead = bgBead(ctx.baseHue, ctx.dark);
          //: A scene has its own view through its own window.
          town = ctx.bare ? null : bgTown(W / 3, H / 3, rand, ctx);
          if (town && !ctx.still) {
            p.canvas.style.backgroundImage = `url("${town.toDataURL()}")`;
            p.canvas.style.backgroundSize = "100% 100%";
          }
        },
        // The runners: a stick and a slip, a wander to the side, and whatever stands in the way drunk up.
        run(g, step) {
          for (let i = 0; i < RUNS; i++) {
            rw[i] -= step / 30;
            if (rw[i] < 0) rw[i] = 0.4 + rand() * 2.6;
            const going = rw[i] < 1.5 || rr[i] > 9.5;
            rv[i] += ((going ? 1.2 + rr[i] * 0.42 : 0) - rv[i]) * 0.12 * step;
            ry[i] += rv[i] * step;
            rx[i] += (bgFlow(ry[i] * 0.03, i * 7) - 0.5) * rv[i] * 0.55 * step;
            for (let b = 0; b < beads; b++) {
              const ox = bx[b] - rx[i], oy = by[b] - ry[i];
              if (ox * ox + oy * oy > (rr[i] + br[b]) ** 2 || br[b] < 1.5) continue;
              rr[i] = Math.min(12, rr[i] + br[b] * 0.12);
              settleBead(b, rand() * W, rand() * H, 0);
            }
            if (rv[i] > 1 && rand() < 0.16 * step) {
              settleBead(spare = (spare + 1) % beads, rx[i] + (rand() - 0.5) * 2, ry[i] - rr[i] * 1.6, 1.4 + rand() * 1.8);
              rr[i] -= 0.12;
            }
            if (ry[i] > H + 20 || rr[i] < 2.5) start(i, -10 - rand() * 80);
            const tall = rr[i] * (1 + Math.min(0.5, rv[i] * 0.1));
            g.drawImage(bead, rx[i] - rr[i], ry[i] - tall * 1.2, rr[i] * 2, tall * 2.2);
          }
        },
        frame() {
          const g = p.drawingContext;
          if (ctx.still && town) g.drawImage(town, 0, 0, W, H);
          const step = 30 / Math.min(30, bgArtFrameRate());
          secs += step / 30;
          const lean = 0.08 + bgFlow(secs * 0.13, 9) * 0.34;
          for (let depth = 0; depth < 3; depth++) {
            g.strokeStyle = inks[depth];
            g.lineWidth = WIDE[depth];
            g.beginPath();
            for (let i = depth; i < n; i += 3) {
              dy[i] += dv[i] * step;
              dx[i] += dv[i] * step * lean + kit.parallax.dx * kit.parallax.reach * (0.3 + depth * 0.6);
              if (dy[i] > H + 40) { dy[i] = -20; dx[i] = (dx[i] * 7.31) % W; }
              if (dx[i] > W) dx[i] -= W; else if (dx[i] < 0) dx[i] += W;
              const len = dv[i] * LONG[depth];
              g.moveTo(dx[i], dy[i]);
              g.lineTo(dx[i] - len * lean, dy[i] - len);
            }
            g.stroke();
          }
          for (let b = 0; b < beads; b++) {
            // A bead gathers: the damp pane feeds each one a little.
            if (br[b] < 9) br[b] += 0.0035 * step;
            g.drawImage(bead, bx[b] - br[b], by[b] - br[b], br[b] * 2, br[b] * 2.15);
          }
          this.run(g, step);
        },
      };
    },

    // Wander: a broad nib that walks. Each stroke follows a slow turn of its own, and the nib is held at one angle, so the
    // line swells and thins as the heading turns, as lettering does; it comes to a point, lifts, and another begins. The
    // canvas is never cleared: old marks go by a faint clear (`destination-out`), a scattered eighth of the sheet at a time, and a
    // frame is one small filled shape a stroke. Still: a finished sheet (`settle` writes ahead).
    wander(p, ctx) {
      const MAX = 5, STEPS = 5, NIB = 0.7, BEGUN = 420;
      const px = new Float32Array(MAX), py = new Float32Array(MAX), ph = new Float32Array(MAX), turn = new Float32Array(MAX);
      const vx = new Float32Array(MAX), vy = new Float32Array(MAX), age = new Float32Array(MAX), life = new Float32Array(MAX), wide = new Float32Array(MAX);
      const EDGE = new Float32Array(4 * (STEPS + 2));
      const inks = [], ox = Math.cos(NIB), oy = -Math.sin(NIB);
      let W = 0, H = 0, n = 0, rand = Math.random, fadeEvery = 4, clock = 0, veils = null;
      const respawn = (i, wait) => {
        px[i] = W * (0.12 + 0.76 * rand()); py[i] = H * (0.15 + 0.7 * rand());
        ph[i] = rand() * 6.28; turn[i] = rand() * 200; age[i] = -wait;
        life[i] = 150 + rand() * 170; wide[i] = 5 + rand() * 9;
      };
      // One frame of one stroke: the nib's two ends down one side and back up the other, filled once.
      const stroke = (g, i) => {
        const at = (s) => {
          const u = Math.max(0, Math.min(1, (age[i] + s / STEPS) / life[i]));
          const half = wide[i] * Math.min(1, u * 9) ** 0.7 * Math.min(1, (1 - u) * 5) ** 1.3 + 0.35;
          EDGE[s * 4] = px[i] + ox * half; EDGE[s * 4 + 1] = py[i] + oy * half;
          EDGE[s * 4 + 2] = px[i] - ox * half; EDGE[s * 4 + 3] = py[i] - oy * half;
        };
        at(0);
        for (let s = 1; s <= STEPS; s++) {
          const bend = bgFlow(turn[i], clock * 0.004) - 0.5;
          ph[i] += bend * 0.17;
          // Near an edge the hand comes round toward the middle; the turn back below is for one that is already there.
          const near = Math.max(Math.abs(px[i] / W - 0.5), Math.abs(py[i] / H - 0.5)) - 0.33;
          if (near > 0) ph[i] += Math.sign(Math.cos(ph[i]) * (H / 2 - py[i]) - Math.sin(ph[i]) * (W / 2 - px[i])) * near * 0.4;
          turn[i] += 0.012;
          vx[i] = bgTurnBack(px[i], Math.cos(ph[i]) * 2.2, 20, W - 20);
          vy[i] = bgTurnBack(py[i], Math.sin(ph[i]) * 2.2, 20, H - 20);
          ph[i] = Math.atan2(vy[i], vx[i]);
          px[i] += vx[i]; py[i] += vy[i];
          at(s);
        }
        g.beginPath();
        g.moveTo(EDGE[0] - vx[i] * 0.3, EDGE[1] - vy[i] * 0.3);
        for (let s = 1; s <= STEPS; s++) g.lineTo(EDGE[s * 4], EDGE[s * 4 + 1]);
        for (let s = STEPS; s > 0; s--) g.lineTo(EDGE[s * 4 + 2], EDGE[s * 4 + 3]);
        g.lineTo(EDGE[2] - vx[i] * 0.3, EDGE[3] - vy[i] * 0.3);
        g.fill();
      };
      const walk = (g) => {
        clock++;
        for (let i = 0; i < n; i++) {
          if (age[i] >= 0) {
            g.fillStyle = inks[i % inks.length];
            stroke(g, i);
          }
          if (++age[i] > life[i]) respawn(i, 20 + rand() * 80);
        }
      };
      // Old marks lose a little of their ink. The whole sheet at once was a step in the light the eye caught every
      // second and a half (the owner, 2026-12-25), and a clear small enough not to show is rounded away in eight bits:
      // so the same clear goes over an eighth of the pixels at a time, scattered, a different eighth each time.
      const PARTS = 8, TILE = 64;
      const parts = (g) => {
        const of = new Uint8Array(TILE * TILE);
        for (let at = 0; at < of.length; at += PARTS) {
          const left = [0, 1, 2, 3, 4, 5, 6, 7];
          for (let k = 0; k < PARTS; k++) of[at + k] = left.splice(Math.floor(rand() * left.length), 1)[0];
        }
        return Array.from({ length: PARTS }, (_, part) => {
          const tile = document.createElement("canvas");
          tile.width = tile.height = TILE;
          const ink = tile.getContext("2d"), dots = ink.createImageData(TILE, TILE);
          for (let i = 0; i < of.length; i++) dots.data[i * 4 + 3] = of[i] === part ? 255 : 0;
          ink.putImageData(dots, 0, 0);
          return g.createPattern(tile, "repeat");
        });
      };
      const fade = (g, part) => {
        g.save();
        g.globalCompositeOperation = "destination-out";
        g.globalAlpha = 0.09;
        if (part === undefined) g.fillRect(0, 0, W, H);
        else {
          veils ||= parts(g);
          g.setTransform(1, 0, 0, 1, 0, 0); // a dot of the pattern is a pixel of the sheet
          g.fillStyle = veils[part % PARTS];
          g.fillRect(0, 0, g.canvas.width, g.canvas.height);
        }
        g.restore();
      };
      return {
        background: "keep",
        pixelDensity: 0.5,
        fps: 20,
        darkCap: 0.14,
        lightFloor: 0.3,
        init() {
          W = p.width; H = p.height;
          rand = bgRandom(bgArtGrain(ctx, 19, 23));
          n = Math.max(2, Math.round(MAX * (0.4 + 0.6 * ctx.density)));
          inks.length = 0;
          for (const off of [0, 34, -34]) inks.push(bgHsla(ctx.baseHue + off, ctx.dark ? 60 : 52, ctx.dark ? 60 : 46, 1));
          for (let i = 0; i < n; i++) respawn(i, i * 24);
          fadeEvery = Math.max(1, Math.round((Math.min(20, bgArtFrameRate()) * 1.6) / PARTS));
          // A sheet somebody has begun, not an empty one, already losing its oldest ink: it grew fainter for its first half minute.
          for (let i = 1; i <= BEGUN; i++) {
            walk(p.drawingContext);
            if (i % 32 === 0) fade(p.drawingContext);
          }
        },
        settle() {
          const g = p.drawingContext;
          for (let i = 0; i < 420; i++) {
            walk(g);
            if (i % 32 === 31) fade(g);
          }
        },
        frame() {
          const g = p.drawingContext;
          walk(g);
          if (p.frameCount % fadeEvery === 0) fade(g, p.frameCount / fadeEvery);
        },
      };
    },

    // Drift: a length of silk moving in slow air. Three octaves of hashed-lattice noise (`bgFbmRow`) are the lie of the
    // cloth; a sine of that height folds it, and each fold is lit from one side by how fast it falls away. Written into
    // one reused ImageData at an eighth of the window a side, and put on a canvas the compositor stretches (never copied
    // up). A third of the rows are recomputed a frame, at twelve frames a second.
    drift(p, ctx) {
      const LUT = new Uint32Array(256), FOLD = new Float32Array(1024);
      let img = null, px = null, row = null, lat = null, bw = 0, bh = 0, ox = 0, oy = 0, phase = 0;
      return {
        background: "keep",
        pixelDensity: 0.125,
        fps: 12,
        darkCap: 0.06,
        lightFloor: 0.6,
        init() {
          const g = p.drawingContext;
          bw = p.canvas.width; bh = p.canvas.height;
          img = g.createImageData(bw, bh);
          px = new Uint32Array(img.data.buffer);
          const seed = bgArtGrain(ctx, 31, 7);
          lat = bgLattice(seed);
          row = new Uint8Array(bw + 8);
          ox = (seed % 97) * 0.7; oy = (seed % 53) * 0.9;
          for (let i = 0; i < 1024; i++) FOLD[i] = Math.sin(i / 1023 * Math.PI * 11) * 50;
          // Deep in the folds, the accent on the cloth, a neighbour's hue along the lit edges; the runtime caps all three.
          const stops = [[ctx.baseHue + 24, 52, 6, 74], [ctx.baseHue, 56, 17, 87], [ctx.baseHue - 36, 62, 40, 97]].map(([h, s, dark, light]) => bgHslToRgb(h, s, ctx.dark ? dark : light));
          for (let i = 0; i < 256; i++) {
            const at = i / 255 * 2, a = stops[at < 1 ? 0 : 1], b = stops[at < 1 ? 1 : 2], k = at < 1 ? at : at - 1;
            LUT[i] = bgPixel(a.map((c, m) => Math.round(c + (b[m] - c) * k)), 255);
          }
        },
        settle() {
          for (phase = 0; phase < 3; phase++) this.rows();
        },
        // Rows `phase`, `phase + 3`, ... at the field's present offset; wider than tall, as cloth hangs.
        rows() {
          const scale = 1.7 / bw;
          for (let y = phase; y < bh; y += 3) {
            bgFbmRow(lat, row, bw + 8, ox + y * scale * 0.7, scale, y * scale * 1.5 + oy);
            const at = y * bw;
            for (let x = 0; x < bw; x++) {
              // The height is the mean of four neighbours: a byte's own steps showed as grain in the cloth.
              const v = row[x] + row[x + 1] + row[x + 2] + row[x + 3], next = row[x + 4] + row[x + 5] + row[x + 6] + row[x + 7];
              const lit = 112 + FOLD[v] + (FOLD[v] - FOLD[next]) * 1.1;
              px[at + x] = LUT[lit < 0 ? 0 : lit > 255 ? 255 : lit | 0];
            }
          }
        },
        frame() {
          ox += 0.002; oy += 0.0009; // a fifth of a cell a draw: more, and the rows drawn a turn apart showed as a comb
          phase = (phase + 1) % 3;
          this.rows();
          p.drawingContext.putImageData(img, 0, 0);
        },
      };
    },
  });
})();
