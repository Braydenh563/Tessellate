// bg-art-webs.js: the constellation and mycelium styles and the link segments they draw, out of bg-art.js (L-world-class-914 size cap).
// Classic script, wrapped; loads right after bg-art-microbes.js, sharing the `window.BgArtKit` kit.

(() => {
  const kit = window.BgArtKit;
  const { BG_ART_BUILDERS, bgAlpha, bgArtFrameRate, bgArtGenome, bgArtSeedOf, bgArtStrainCount, bgArtStrains, bgClamp, bgFbmRow, bgFlow, bgGlowSprite, bgGrid, bgHslToRgb, bgHsla, bgLattice, bgMyceliumColony, bgSprite } = kit;

  //: **Constellation links** (the star web): every pair of points `from..to` within `link` pixels, found through
  //: the grid `build` filled, each written once (j > i) into `seg` (quarter-pixel ends) with its strength bucket in
  //: `segB`; returns how many it wrote. Lifted out of the style's frame so that stays under the size cap.
  function bgLinkSegments(grid, sx, sy, from, to, link, BUCKETS, seg, segB, segMax) {
    const cols = grid.cols, st = grid.start, items = grid.items;
    const reach2 = link * link;
    let ns = 0;
    for (let i = from; i < to && ns < segMax; i++) {
      const c = grid.cell[i];
      const cx = c % cols, cy = (c - cx) / cols;
      for (let oy = -1; oy <= 1; oy++) {
        const ry = cy + oy;
        if (ry < 0 || ry >= grid.rows) continue;
        for (let ox = -1; ox <= 1; ox++) {
          const rx = cx + ox;
          if (rx < 0 || rx >= cols) continue;
          const cell = ry * cols + rx;
          for (let k = st[cell]; k < st[cell + 1]; k++) {
            const j = items[k];
            if (j <= i) continue;
            const dx = sx[j] - sx[i], dy = sy[j] - sy[i];
            const d2 = dx * dx + dy * dy;
            if (d2 >= reach2 || ns >= segMax) continue;
            const o = ns * 4;
            seg[o] = (sx[i] * 4) | 0; seg[o + 1] = (sy[i] * 4) | 0; seg[o + 2] = (sx[j] * 4) | 0; seg[o + 3] = (sy[j] * 4) | 0;
            segB[ns] = Math.min(BUCKETS - 1, Math.floor((1 - Math.sqrt(d2) / link) * BUCKETS));
            ns++;
          }
        }
      }
    }
    return ns;
  }

  // A river of dust across the window on a slant: noise, thickest along the middle, thinner in broad patches, cooler at one
  // end than at the other. The lanes were the lines where the noise crosses its middle, which close: a dark sky read as
  // cracked glass. Three round glows were here, and read as three lamps behind a sheet.
  function bgRiver(p, ctx, g, w, h) {
    const img = g.createImageData(w, h), out = new Uint32Array(img.data.buffer);
    const lat = bgLattice(Math.floor(p.random(1e6))), dust = new Uint8Array(w), lane = new Uint8Array(w);
    const slant = p.random(0.35, 0.8) * (p.random() < 0.5 ? -1 : 1), across = Math.cos(slant), along = Math.sin(slant), span = Math.min(w, h);
    const inks = Array.from({ length: 65 }, (_, i) => bgHslToRgb(ctx.baseHue - 46 + i * 1.6, ctx.dark ? 58 : 62, ctx.dark ? 46 : 64));
    const soft = (v) => v * v * (3 - 2 * v);
    for (let y = 0; y < h; y++) {
      bgFbmRow(lat, dust, w, 0, 0.032, y * 0.032);
      bgFbmRow(lat, lane, w, 70, 0.05, y * 0.05 + 40);
      for (let x = 0; x < w; x++) {
        const off = ((x - w / 2) * -along + (y - h / 2) * across) / span, run = ((x - w / 2) * across + (y - h / 2) * along) / w;
        const thick = Math.exp(-((off + (dust[x] - 128) / 700) ** 2) * 16);
        const cloud = soft(bgClamp((dust[x] - 40) / 150, 0, 1)), dark = 1 - 0.5 * soft(bgClamp((lane[x] - 104) / 84, 0, 1)) * thick;
        const [r, b, c] = inks[bgClamp(Math.round(32 + run * 44 + (lane[x] - 128) / 5), 0, 64)];
        const a = (0.1 + 0.9 * thick) * cloud * dark * (ctx.dark ? 0.6 : 0.5);
        out[y * w + x] = ((a * 255) << 24 | c << 16 | b << 8 | r) >>> 0;
      }
    }
    g.putImageData(img, 0, 0);
  }

  //: How much thread lies in each small square of the page. A thread that comes to a full one ends there, as a real one
  //: does where the ground is used up: branches that all turned the same way wound themselves into a ball.
  function bgGround(W, H) {
    const PLOT = 20, FULL = 62;
    const across = Math.ceil((W + 20) / PLOT) + 1;
    const laid = new Float32Array(across * (Math.ceil((H + 20) / PLOT) + 1));
    return {
      //: What a thread has left to grow after a step to x, y.
      left(life, x, y, step) {
        const at = (((y + 10) / PLOT) | 0) * across + (((x + 10) / PLOT) | 0);
        return (laid[at] += step) > FULL ? 0 : life - 1;
      },
    };
  }

  Object.assign(BG_ART_BUILDERS, {

    // Stars at three depths drifting past at speeds to match, so the field
    // reads as space with distance in it rather than a flat sheet of dots.
    // Stars link to neighbours in their own layer only, which keeps the near
    // layer's web bold and the far layer's a faint lace. They twinkle, the
    // brightest carry a halo, a river of dust with clouds in it lies behind them, and now and
    // then a meteor crosses. The old version searched every pair (3,486 pairs
    // at 84 stars) and built a colour string per line and per star each
    // frame: 140MB of allocations in ten seconds, measured.
    constellation(p, ctx) {
      const LAYERS = [
        { z: 0.35, link: 95, width: 0.6, alpha: ctx.dark ? 0.2 : 0.24, light: ctx.dark ? 72 : 55, size: 1.3, share: 0.45 },
        { z: 0.65, link: 130, width: 0.8, alpha: ctx.dark ? 0.32 : 0.36, light: ctx.dark ? 78 : 46, size: ctx.dark ? 2.7 : 2.2, base: ctx.dark ? 0.9 : 0.825, share: 0.35 },
        { z: 1, link: 165, width: 1, alpha: ctx.dark ? 0.48 : 0.5, light: ctx.dark ? 86 : 38, size: ctx.dark ? 4.5 : 3.6, base: 1, share: 0.2 },
      ];
      const BUCKETS = 4;
      const HUES = [-24, -10, 0, 12, 26];
      const STAR_SIZES = [0.85, 1.15];
      // The far layer's four twinkle steps: the sprites' 0.62 + 0.38 sin at
      // the middle of each quarter of the swing, times the layer's base
      // strength (0.5 + 0.5z), times 0.8 because a hard square of a given
      // alpha reads brighter than a soft dot of the same.
      const FAR_ALPHA = [0.335, 0.525, 0.715, 0.905].map((a) => a * 0.675 * (ctx.dark ? 1.1 : 0.8));
      let farFill = "", farStep = null;
      let W = 0, H = 0, n = 0;
      let sx, sy, sjx, sjy, ssize, sph, stw, shue;
      const lFrom = [], lTo = [], grids = [], strokes = [], dots = [];
      let seg, segB, segMax = 0, halo = null, nebula = null, tail = null;
      let driftX = 0, driftY = 0;
      const meteor = { on: false, x: 0, y: 0, vx: 0, vy: 0, life: 0 };
      let nextMeteor = 0;
      return {
        background: "clear",
        darkCap: 0.12,
        // The stars move 0.05 to 0.3 pixels a frame: 15 frames a second show
        // the same drift (INBOX 1436). `k` is how many of the old frames one
        // draw stands for, so drift, twinkle and the meteor keep their speed.
        fps: 15,
        init() {
          W = p.width; H = p.height;
          // One star per 8000 square pixels (162 at 1440x900): at 6000 the dark
          // frame measured 2.02ms of CPU, over the 2ms every style keeps under.
          n = bgClamp(Math.round((W * H) / 8000 * ctx.density), 64, 260);
          sx = new Float32Array(n); sy = new Float32Array(n);
          sjx = new Float32Array(n); sjy = new Float32Array(n);
          ssize = new Uint8Array(n); sph = new Float32Array(n);
          stw = new Float32Array(n); shue = new Uint8Array(n);
          const heading = p.random(Math.PI * 2);
          driftX = Math.cos(heading); driftY = Math.sin(heading);
          // Each layer is one contiguous run of the arrays, far to near, so a
          // layer's grid and draw loop are a range, not a filter.
          let at = 0;
          for (let li = 0; li < LAYERS.length; li++) {
            const L = LAYERS[li];
            const count = li === LAYERS.length - 1 ? n - at : Math.round(n * L.share);
            lFrom.push(at); lTo.push(at + count);
            for (let i = at; i < at + count; i++) {
              sx[i] = p.random(W); sy[i] = p.random(H);
              sjx[i] = p.random(-0.05, 0.05); sjy[i] = p.random(-0.05, 0.05);
              // Which of the two painted sizes (see the sprites below).
              ssize[i] = p.random() < 0.5 ? 0 : 1;
              sph[i] = p.random(Math.PI * 2); stw[i] = p.random(0.5, 1.5);
              shue[i] = Math.floor(p.random(HUES.length));
            }
            at += count;
            grids.push(bgGrid(W, H, L.link, n));
            // In the dark theme the stars may be brighter than the darkCap
            // (the nebula's): a star is a point that passes behind a word for
            // a moment, the nebula is a wash that sits there. The lines are
            // between the two.
            const cap = kit.state.bgLumCap;
            if (cap) kit.state.bgLumCap = 0.2;
            const row = [];
            for (let k = 0; k < BUCKETS; k++) row.push(bgHsla(ctx.baseHue, 55, L.light, L.alpha * ((k + 1) / BUCKETS)));
            strokes.push(row);
            //: The stars themselves: as bright as the words over them allow (`bgHolds`). At 0.4 they were grey specks on the dust.
            if (cap) kit.state.bgLumCap = 0.9;
            // Two sizes per hue, each painted at the size it is drawn (three
            // star radii), so a frame copies it unscaled: 216 scaled copies a
            // frame were a third of this style's cost.
            const drow = [];
            for (const off of HUES) {
              for (const k of STAR_SIZES) {
                drow.push(bgGlowSprite(ctx.baseHue + off, ctx.dark ? 60 : 72, L.light + (ctx.dark ? 6 : -4), 1,
                  Math.max(3, Math.round(L.size * k * 3)), 0.6));
              }
            }
            dots.push(drow);
            if (li === 0) farFill = bgHsla(ctx.baseHue, ctx.dark ? 60 : 72, L.light + (ctx.dark ? 6 : -4), 1);
            kit.state.bgLumCap = cap;
          }
          farStep = new Uint8Array(n);
          segMax = n * 10;
          seg = new Int32Array(segMax * 4);
          segB = new Uint8Array(segMax);
          if (kit.state.bgLumCap) kit.state.bgLumCap = 0.4;
          halo = bgGlowSprite(ctx.baseHue, 70, ctx.dark ? 80 : 55, ctx.dark ? 0.5 : 0.28,
            Math.round(LAYERS[2].size * STAR_SIZES[1] * 9));
          if (kit.state.bgLumCap) kit.state.bgLumCap = 0.12;
          // The nebula: painted once, small, and set as the
          // canvas element's own CSS background, so the compositor scales it
          // and the frame never draws it. Copied into the canvas every frame
          // it cost 0.7ms at one to one and 5ms scaled; a still frame, which
          // is captured from the canvas alone, draws it once.
          nebula = bgSprite(W / 6, H / 6, (g, w, h) => bgRiver(p, ctx, g, w, h));
          if (!ctx.still) {
            p.canvas.style.backgroundImage = `url("${nebula.toDataURL()}")`;
            p.canvas.style.backgroundSize = "100% 100%";
          }
          // The meteor's tail, drawn rotated rather than a gradient a frame;
          // as bright as a star, and gone as quickly.
          if (kit.state.bgLumCap) kit.state.bgLumCap = 0.4;
          tail = bgSprite(256, 6, (g, w, h) => {
            const grad = g.createLinearGradient(0, 0, w, 0);
            grad.addColorStop(0, bgHsla(ctx.baseHue, 60, ctx.dark ? 85 : 45, 0));
            grad.addColorStop(1, bgHsla(ctx.baseHue, 60, ctx.dark ? 92 : 38, 0.8));
            g.fillStyle = grad;
            g.fillRect(0, h / 2 - 1, w, 2);
          });
          nextMeteor = 240 + Math.floor(p.random(360));
        },
        frame(t) {
          const g = p.drawingContext;
          const k = Math.min(30, bgArtFrameRate()) / Math.min(15, bgArtFrameRate());
          const tk = t * k;
          if (ctx.still) g.drawImage(nebula, 0, 0, W, H);
          g.lineCap = "butt";
          for (let li = 0; li < LAYERS.length; li++) {
            const L = LAYERS[li];
            const from = lFrom[li], to = lTo[li];
            const near = kit.parallax.reach * L.z * L.z;
            const vx = driftX * 0.22 * L.z * k + kit.parallax.dx * near, vy = driftY * 0.22 * L.z * k + kit.parallax.dy * near * 0.6;
            for (let i = from; i < to; i++) {
              let x = sx[i] + vx + sjx[i] * k, y = sy[i] + vy + sjy[i] * k;
              if (x < -10) x += W + 20; else if (x > W + 10) x -= W + 20;
              if (y < -10) y += H + 20; else if (y > H + 10) y -= H + 20;
              sx[i] = x; sy[i] = y;
            }
            // Links: every pair within reach, found through the grid, each
            // written once (j > i) into the segment buffer with its strength.
            const grid = grids[li];
            grid.build(sx, sy, from, to);
            const ns = bgLinkSegments(grid, sx, sy, from, to, L.link, BUCKETS, seg, segB, segMax);
            g.lineWidth = L.width * 4;
            p.quarter(true);
            for (let b = 0; b < BUCKETS; b++) {
              g.beginPath();
              let any = false;
              for (let s = 0; s < ns; s++) {
                if (segB[s] !== b) continue;
                const o = s * 4;
                g.moveTo(seg[o], seg[o + 1]);
                g.lineTo(seg[o + 2], seg[o + 3]);
                any = true;
              }
              if (!any) continue;
              g.strokeStyle = strokes[li][b];
              g.stroke();
            }
            p.quarter(false);
          }
          // Stars, far to near. The far layer, the most numerous and each
          // under two pixels across, is squares in one path per twinkle step
          // (four fills, not a hundred image copies); the nearer two are soft
          // dot sprites, with halos on the near layer.
          g.fillStyle = farFill;
          for (let i = lFrom[0]; i < lTo[0]; i++) {
            const tw = Math.sin(tk * 9 * stw[i] + sph[i]);
            farStep[i] = tw > 0.5 ? 3 : tw > 0 ? 2 : tw > -0.5 ? 1 : 0;
          }
          for (let k = 0; k < 4; k++) {
            g.globalAlpha = FAR_ALPHA[k];
            g.beginPath();
            for (let i = lFrom[0]; i < lTo[0]; i++) {
              if (farStep[i] === k) g.rect((sx[i] - 1) | 0, (sy[i] - 1) | 0, 2, 2);
            }
            g.fill();
          }
          for (let li = 1; li < LAYERS.length; li++) {
            const L = LAYERS[li];
            const base = L.base;
            const sprites = dots[li];
            const hh = halo.width / 2;
            for (let i = lFrom[li]; i < lTo[li]; i++) {
              const tw = 0.62 + 0.38 * Math.sin(tk * 9 * stw[i] + sph[i]);
              const big = ssize[i];
              // Whole pixels, like the microbes: a copy at a fractional place
              // is resampled, and a star drifting a fifth of a pixel a frame
              // shows no step.
              if (li === 2 && big) {
                g.globalAlpha = bgAlpha(tw * 0.8);
                g.drawImage(halo, (sx[i] - hh) | 0, (sy[i] - hh) | 0);
              }
              g.globalAlpha = bgAlpha(base * tw);
              const spr = sprites[shue[i] * 2 + big];
              g.drawImage(spr, (sx[i] - spr.width / 2) | 0, (sy[i] - spr.width / 2) | 0);
            }
          }
          g.globalAlpha = 1;
          // A meteor every twenty seconds or so, faint and quick.
          if (!meteor.on && (nextMeteor -= k) <= 0) {
            const ang = p.random(0.35, 0.75);
            const left = p.random() < 0.5;
            meteor.on = true; meteor.life = 0;
            meteor.x = left ? p.random(W * 0.05, W * 0.45) : p.random(W * 0.55, W * 0.95);
            meteor.y = p.random(H * 0.05, H * 0.35);
            meteor.vx = Math.cos(ang) * 14 * (left ? 1 : -1);
            meteor.vy = Math.sin(ang) * 14;
            nextMeteor = 450 + Math.floor(p.random(450));
          }
          if (meteor.on) {
            meteor.life += k;
            meteor.x += meteor.vx * k; meteor.y += meteor.vy * k;
            g.globalAlpha = Math.sin(Math.min(1, meteor.life / 34) * Math.PI);
            g.save();
            g.translate(meteor.x, meteor.y);
            g.rotate(Math.atan2(meteor.vy, meteor.vx));
            g.drawImage(tail, -110, -3, 110, 6);
            g.restore();
            g.globalAlpha = 1;
            if (meteor.life > 34) meteor.on = false;
          }
        },
      };
    },

    // A mycelium grown from a name, the second helixlabs-style ecosystem:
    // each colony is a strain of the display name, and its hue, how often it
    // branches, how wide the branches split, how much the threads curl, how
    // fast they grow, how thick they are and whether it sets nodes where it
    // forks are all read from the strain's letters. Growth is drawn once and
    // kept (only the new segment of each thread is drawn a frame), so a frame
    // costs the growing tips and nothing else. Tips live in typed arrays, and
    // each frame's new segments go into preallocated buffers, one per colony
    // and thickness, stroked as one path each.
    //
    // **Where it starts and how it ends** (the owner: "the start points need
    // to be more organic and also the transition between them disappearing
    // and reappearing needs to be smoother and maybe faded"). A colony's
    // spores are scattered with a minimum distance between them (never a grid,
    // never a ring), each sends out two to five threads at uneven angles from
    // a few pixels apart, and each thread waits its own moment to start, so a
    // colony wakes up rather than bursting out of a point. A generation's
    // first strokes are laid down faint and strengthen over two seconds, so
    // every thread fades in from its spore. And a generation does not vanish:
    // the next one germinates on a second canvas (`twin`, from the runtime)
    // while the old canvas fades out over about two seconds by its own
    // opacity, which the compositor does for free; the old one is cleared only
    // once it is invisible. The fade used to be `destination-out` over the
    // whole window for 75 frames, then a hard clear and every colony at once.
    mycelium(p, ctx) {
      const FORMS = ["hyphae", "rhizome", "lace"];
      const WIDTHS = [0.55, 1, 1.7];
      const BEGUN = 200;
      const FADE_IN = 60; // frames over which a generation's strokes reach full strength
      const FADE_OUT = 56; // frames over which the old generation's canvas fades
      let W = 0, H = 0, maxTips = 0, n = 0;
      let TX, TY, TA, TW, TL, TG, TC, TD;
      let SEG, SEGN, NODE, NODEC, nNodes = 0, ground = null;
      const colonies = [];
      let phase = "grow", phaseFrame = 0, growFrame = 0, owe = 0;
      let tipFill = "";
      const ink = ctx.dark ? 68 : 40;
      // The two canvases a moving mycelium alternates between, and the
      // opacity strings a fade steps through (built once: a fade is a string
      // assignment a frame, not a string built a frame).
      let layers = null, cur = 0, fading = -1, fadeFrame = 0;
      const FADE_STEPS = 24;
      const fadeOpacity = [];
      for (let k = 0; k <= FADE_STEPS; k++) {
        fadeOpacity.push(`calc(var(--bg-art-opacity, 0.9) * ${(k / FADE_STEPS).toFixed(3)})`);
      }
      // The spores placed this generation, x and y (a buffer made once).
      let spores = null;

      const germinate = () => {
        n = growFrame = 0;
        ground = bgGround(W, H);
        let ns = 0;
        const gap = Math.min(W, H) * 0.2;
        for (let ci = 0; ci < colonies.length; ci++) {
          const col = colonies[ci];
          const count = 1 + (p.random() < 0.6 ? 1 : 0) + (p.random() < 0.2 ? 1 : 0);
          for (let s = 0; s < count && ns < spores.length / 2; s++) {
            // The first place far enough from every spore so far, from a
            // dozen tries; the last try stands if none is (a crowded window
            // still gets its colonies).
            let x = 0, y = 0;
            for (let tries = 0; tries < 12; tries++) {
              x = p.random(W * 0.05, W * 0.95);
              y = p.random(H * 0.07, H * 0.93);
              let clear = true;
              for (let k = 0; k < ns; k++) {
                const dx = spores[k * 2] - x, dy = spores[k * 2 + 1] - y;
                if (dx * dx + dy * dy < gap * gap) { clear = false; break; }
              }
              if (clear) break;
            }
            spores[ns * 2] = x; spores[ns * 2 + 1] = y; ns++;
            const threads = 2 + Math.floor(p.random(4));
            const turn = p.random(Math.PI * 2);
            for (let k = 0; k < threads && n < maxTips; k++) {
              TX[n] = x + p.random(-7, 7); TY[n] = y + p.random(-7, 7);
              TA[n] = turn + ((k + p.random(-0.38, 0.38)) / threads) * Math.PI * 2;
              TW[n] = col.weight * p.random(0.75, 1.1);
              TL[n] = p.random(220, 440); TG[n] = 0; TC[n] = ci;
              // Each thread starts in its own time, the first at once.
              TD[n] = k === 0 ? 0 : Math.floor(p.random(8, 90));
              n++;
            }
          }
        }
        phase = "grow";
        phaseFrame = 0;
      };

      const addNode = (ci, x, y, r) => {
        if (nNodes >= maxTips * 2) return;
        NODE[nNodes * 3] = x; NODE[nNodes * 3 + 1] = y; NODE[nNodes * 3 + 2] = r;
        NODEC[nNodes++] = ci;
      };

      const grow = (g) => {
        SEGN.fill(0);
        nNodes = 0;
        growFrame++;
        const count = n;
        for (let i = 0; i < count; i++) {
          if (TD[i] > 0) { TD[i]--; continue; }
          const ci = TC[i], col = colonies[ci];
          TA[i] += (bgFlow(TX[i] * 0.008 + col.seed, TY[i] * 0.008) - 0.5) * col.curl * 2.2;
          const nx = TX[i] + Math.cos(TA[i]) * col.step;
          const ny = TY[i] + Math.sin(TA[i]) * col.step;
          const cls = TW[i] > 1.4 ? 2 : TW[i] > 0.8 ? 1 : 0;
          const b = ci * 3 + cls;
          const o = (b * maxTips + SEGN[b]) * 4;
          SEG[o] = TX[i]; SEG[o + 1] = TY[i]; SEG[o + 2] = nx; SEG[o + 3] = ny;
          SEGN[b]++;
          TX[i] = nx; TY[i] = ny;
          TL[i] = ground.left(TL[i], nx, ny, col.step);
          TW[i] *= 0.9985;
          const out = nx < -10 || nx > W + 10 || ny < -10 || ny > H + 10;
          if (TL[i] <= 0 || out) {
            if (!out && col.form !== "rhizome") addNode(ci, nx, ny, TW[i] * 1.3);
            TL[i] = -1; // marked; removed below
            continue;
          }
          if (n < maxTips && TG[i] < 7 && p.random() < col.branch) {
            const side = p.random() < 0.5 ? -1 : 1;
            TX[n] = nx; TY[n] = ny; TA[n] = TA[i] + side * col.angle * p.random(0.7, 1.3);
            TW[n] = TW[i] * 0.78; TL[n] = TL[i] * p.random(0.55, 0.85);
            TG[n] = TG[i] + 1; TC[n] = ci; TD[n] = 0;
            n++;
            if (col.form === "lace") addNode(ci, nx, ny, TW[i] * 1.6);
          }
        }
        for (let i = n - 1; i >= 0; i--) {
          if (TL[i] >= 0) continue;
          n--;
          if (i !== n) {
            TX[i] = TX[n]; TY[i] = TY[n]; TA[i] = TA[n]; TW[i] = TW[n];
            TL[i] = TL[n]; TG[i] = TG[n]; TC[i] = TC[n]; TD[i] = TD[n];
          }
        }
        // The fade in: a generation's first strokes are faint and the later
        // ones full, so each thread strengthens away from its spore.
        g.globalAlpha = growFrame < FADE_IN ? 0.15 + 0.85 * (growFrame / FADE_IN) : 1;
        g.lineCap = "round";
        for (let ci = 0; ci < colonies.length; ci++) {
          const col = colonies[ci];
          for (let cls = 0; cls < 3; cls++) {
            const b = ci * 3 + cls;
            const segs = SEGN[b];
            if (!segs) continue;
            g.strokeStyle = col.stroke;
            g.lineWidth = WIDTHS[cls] * col.weight;
            g.beginPath();
            for (let k = 0; k < segs; k++) {
              const o = (b * maxTips + k) * 4;
              g.moveTo(SEG[o], SEG[o + 1]);
              g.lineTo(SEG[o + 2], SEG[o + 3]);
            }
            g.stroke();
          }
        }
        for (let k = 0; k < nNodes; k++) {
          g.fillStyle = colonies[NODEC[k]].node;
          g.beginPath();
          g.arc(NODE[k * 3], NODE[k * 3 + 1], Math.max(1.2, NODE[k * 3 + 2]), 0, Math.PI * 2);
          g.fill();
        }
        g.globalAlpha = 1;
      };

      return {
        background: "keep",
        seeded: true,
        twin: true,
        darkCap: 0.1,
        lightFloor: 0.3,
        init() {
          W = p.width; H = p.height;
          const seed = bgArtSeedOf(ctx.seedText);
          const strains = bgArtStrains(seed, bgArtStrainCount(seed));
          strains.forEach((strain, i) => colonies.push(bgMyceliumColony(strain, i, ctx, ink, FORMS)));
          tipFill = bgHsla(ctx.baseHue, 70, ctx.dark ? 80 : 45, 0.35);
          maxTips = bgClamp(Math.round(180 * ctx.density), 70, 240);
          TX = new Float32Array(maxTips); TY = new Float32Array(maxTips);
          TA = new Float32Array(maxTips); TW = new Float32Array(maxTips);
          TL = new Float32Array(maxTips); TG = new Uint8Array(maxTips); TC = new Uint8Array(maxTips);
          TD = new Uint8Array(maxTips);
          SEG = new Float32Array(colonies.length * 3 * maxTips * 4);
          SEGN = new Int32Array(colonies.length * 3);
          NODE = new Float32Array(maxTips * 2 * 3);
          NODEC = new Uint8Array(maxTips * 2);
          spores = new Float32Array(colonies.length * 3 * 2);
          layers = [{ canvas: p.canvas, g: p.drawingContext, clear: () => p.clear() }];
          if (p.twin) layers.push(p.twin);
          p.clear();
          germinate();
          for (let i = 0; i < BEGUN && n; i++) grow(p.drawingContext); // up already, not an empty page for its first minute
        },
        settle() {
          const g = p.drawingContext;
          for (let i = 0; i < 420 && n; i++) grow(g);
        },
        // The growth runs as many steps as the old frames one draw stands
        // for, onto the canvas it keeps, so a colony grows the same; the
        // canvas is uploaded half as often (L-ui-modernisation-20).
        fps: 15,
        frame() {
          owe += Math.min(30, bgArtFrameRate()) / Math.min(15, bgArtFrameRate());
          for (; owe >= 1; owe--) this.tick();
        },
        tick() {
          const layer = layers[cur];
          const g = layer.g;
          phaseFrame++;
          if (fading >= 0) {
            // The old generation fades by its canvas's opacity, then is
            // cleared and put back to full strength, empty, for next time.
            fadeFrame++;
            const old = layers[fading];
            const k = Math.max(0, FADE_STEPS - Math.round((fadeFrame / FADE_OUT) * FADE_STEPS));
            old.canvas.style.opacity = fadeOpacity[k];
            if (fadeFrame >= FADE_OUT) {
              old.clear();
              old.canvas.style.opacity = "";
              fading = -1;
            }
          }
          if (phase === "grow") {
            grow(g);
            // Growing tips glow faintly: the living front of the colony.
            g.fillStyle = tipFill;
            // Whole pixels: every fractional argument to a canvas call is
            // boxed, an allocation each, and a tip needs no finer place.
            for (let i = 0; i < n; i++) if (!TD[i]) g.fillRect((TX[i] - 1) | 0, (TY[i] - 1) | 0, 2, 2);
            if (!n || phaseFrame > 1500) { phase = "rest"; phaseFrame = 0; }
          } else if (phase === "rest" && phaseFrame > 240 && fading < 0) {
            if (layers.length > 1) {
              // Hand over: this generation fades while the next grows on the
              // other canvas.
              fading = cur;
              fadeFrame = 0;
              cur = 1 - cur;
              germinate();
            } else {
              // No second canvas (a moving mycelium always has one): clear
              // and start again.
              layer.clear();
              germinate();
            }
          }
        },
      };
    },
  });
})();
