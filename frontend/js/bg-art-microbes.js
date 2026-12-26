// bg-art-microbes.js: the microbes style and its blob, dot and organelle drawing, out of bg-art.js (L-world-class-914 size cap).
// Classic script, wrapped; loads right after bg-art.js, sharing the `window.BgArtKit` kit.

(() => {
  const kit = window.BgArtKit;
  const { BG_ALPHAS, BG_ALPHA_STEPS, BG_ART_BUILDERS, bgAlpha, bgArtFrameRate, bgArtGenome, bgArtSeedOf, bgArtSpeciesName, bgArtStrainCount, bgArtStrains, bgClamp, bgFlowFill, bgGlowSprite, bgGrid, bgHsla, bgSprite } = kit;

  // A rod with round ends, the microbes' bacillus outline, rotated by hand (`c`, `s`: the heading's cosine and sine).
  function bgBacillusPath(g, x, y, c, s, r) {
    const len = r * 1.4, wid = r * 0.62, th = Math.atan2(s, c);
    const ax = x + c * len, ay = y + s * len, bx = x - c * len, by = y - s * len;
    g.moveTo(bx + s * wid, by - c * wid);
    g.lineTo(ax + s * wid, ay - c * wid);
    g.arc(ax, ay, wid, th - Math.PI / 2, th + Math.PI / 2);
    g.lineTo(bx - s * wid, by + c * wid);
    g.arc(bx, by, wid, th + Math.PI / 2, th + Math.PI * 1.5);
    g.closePath();
  }

  const BG_MICROBE_BLOB = new Float32Array(16); // the amoeba's outline, reused
  // The microbes' bodies, drawn as vector paths batched per species: every
  // organism of a species adds its outline to one path, which is filled
  // and stroked once, then its organelles to a second and its flagella to
  // a third. Each point is rotated by hand (`c`, `s`: the heading's cosine
  // and sine) instead of through a canvas transform, because a transform
  // per organism means a path per organism. Measured, sixty bodies: a
  // rotated image each cost 3.5ms to raster (rotated bitmaps are the slow
  // path in a software canvas), vector outlines batched like this 0.8ms.
  // `ph` is the organism's animation phase: the flagellum's beat, the
  // amoeba's wobble.
  function bgMicrobeOutline(g, sp, x, y, c, s, r, ph) {
    switch (sp.form) {
      case "bacillus":
        bgBacillusPath(g, x, y, c, s, r);
        break;
      case "vibrio": {
        const th = Math.atan2(s, c);
        const cx = x - s * r * 0.5, cy = y + c * r * 0.5;
        const a0 = Math.PI * 1.15 + th, a1 = Math.PI * 1.85 + th;
        g.moveTo(cx + Math.cos(a0) * r * 1.2, cy + Math.sin(a0) * r * 1.2);
        g.arc(cx, cy, r * 1.2, a0, a1);
        g.arc(cx, cy, r * 0.55, a1, a0, true);
        g.closePath();
        break;
      }
      case "diatom": {
        const m = sp.sides, th = Math.atan2(s, c);
        for (let ring = 0; ring < 2; ring++) {
          const rr = ring ? r * 0.62 : r * 1.2, off = ring ? Math.PI / m : 0;
          for (let k = 0; k <= m; k++) {
            const q = (k / m) * Math.PI * 2 + off + th;
            const px = x + Math.cos(q) * rr, py = y + Math.sin(q) * rr;
            if (k === 0) g.moveTo(px, py);
            else g.lineTo(px, py);
          }
        }
        break;
      }
      case "amoeba": {
        const m = 8, th = Math.atan2(s, c);
        for (let k = 0; k < m; k++) {
          const q = (k / m) * Math.PI * 2 + th;
          const rr = r * (1 + 0.24 * Math.sin(ph + k * 1.9));
          BG_MICROBE_BLOB[k * 2] = x + Math.cos(q) * rr;
          BG_MICROBE_BLOB[k * 2 + 1] = y + Math.sin(q) * rr;
        }
        g.moveTo((BG_MICROBE_BLOB[0] + BG_MICROBE_BLOB[2]) / 2, (BG_MICROBE_BLOB[1] + BG_MICROBE_BLOB[3]) / 2);
        for (let k = 1; k <= m; k++) {
          const a = (k % m) * 2, b = ((k + 1) % m) * 2;
          g.quadraticCurveTo(BG_MICROBE_BLOB[a], BG_MICROBE_BLOB[a + 1], (BG_MICROBE_BLOB[a] + BG_MICROBE_BLOB[b]) / 2, (BG_MICROBE_BLOB[a + 1] + BG_MICROBE_BLOB[b + 1]) / 2);
        }
        g.closePath();
        break;
      }
      case "flagellate": {
        g.moveTo(x + c * r * 1.25, y + s * r * 1.25);
        g.ellipse(x, y, r * 1.25, r * 0.85, Math.atan2(s, c), 0, Math.PI * 2);
        break;
      }
      default: { // coccus
        g.moveTo(x + r, y);
        g.arc(x, y, r, 0, Math.PI * 2);
      }
    }
  }
  // A point at (lx, ly) in the body's own frame, rotated and placed.
  function bgMicrobeDot(g, x, y, c, s, lx, ly, rad) {
    const px = x + c * lx - s * ly, py = y + s * lx + c * ly;
    g.moveTo(px + rad, py);
    g.arc(px, py, rad, 0, Math.PI * 2);
  }
  function bgMicrobeOrganelles(g, sp, x, y, c, s, r) {
    switch (sp.form) {
      case "bacillus": {
        const len = r * 1.4, wid = r * 0.62;
        bgMicrobeDot(g, x, y, c, s, -len * 0.45, 0, wid * 0.32);
        bgMicrobeDot(g, x, y, c, s, len * 0.45, 0, wid * 0.32);
        break;
      }
      case "diatom": bgMicrobeDot(g, x, y, c, s, 0, 0, r * 0.18); break;
      case "amoeba": bgMicrobeDot(g, x, y, c, s, r * 0.2, -r * 0.1, r * 0.3); break;
      case "flagellate": bgMicrobeDot(g, x, y, c, s, r * 0.35, 0, r * 0.3); break;
      case "vibrio": break;
      default: bgMicrobeDot(g, x, y, c, s, r * 0.25, -r * 0.2, r * 0.34);
    }
  }

  Object.assign(BG_ART_BUILDERS, {

    // An ecosystem grown from a name (the helixlabs idea, see bgArtGenome).
    // Three to five species, each a strain of the display name, and every
    // trait of a species read from its strain's letters: its body (round,
    // rod, comma, diatom, amoeba, flagellate), how it moves (wandering,
    // schooling with its own kind, orbiting, tracing a Lissajous figure,
    // clustering as a colony), its hue around the accent, its size, speed,
    // glow and wake, and how often it divides. Organisms swim, divide in two
    // when there is room, and fade out with age, so the population holds
    // steady while its members turn over. Every organism is a slot in a set
    // of typed arrays; division takes the next free slot and a death swaps
    // the last slot into its place, so nothing is allocated per frame.
    microbes(p, ctx) {
      const FORMS = ["coccus", "bacillus", "vibrio", "diatom", "amoeba", "flagellate"];
      const MOVES = ["drift", "flock", "orbit", "lissajous", "colony"];
      const GLOWS = ["none", "steady", "pulse"];
      const TRAILS = ["none", "dots", "wake"];
      const HL = 7; // wake points kept per organism
      const CELL = 80;
      let W = 0, H = 0, cap = 0, n = 0, frameNo = 0, owe = 0;
      const species = [];
      let X, Y, VX, VY, ANG, SPIN, AGE, NEXT, LIFE, DIV, BORN, DYING, SEED, OFF, ORBR, ORBD, SP, HOX, HOY;
      let HX, HY, HN, HH, AQ, FIELDS, grid;
      const AQN = new Int32Array(5 * 5); // bodies per species per opacity quarter
      let nMotes = 0, mx, my, mz, ms, moteFill = "";
      let FH, FA, FB, MFX, MFY, SPS, SCX, SCY; // the frame's flow values, filled by bgFlowFill
      const ink = ctx.dark ? 74 : 40;
      const fillL = ctx.dark ? 58 : 60;

      const place = (i, s, x, y) => {
        const sp = species[s];
        SP[i] = s; X[i] = x; Y[i] = y;
        VX[i] = p.random(-1, 1) * sp.speed; VY[i] = p.random(-1, 1) * sp.speed;
        ANG[i] = p.random(Math.PI * 2); SPIN[i] = p.random(-0.01, 0.01);
        AGE[i] = 0; NEXT[i] = sp.divideAfter * p.random(0.6, 1.4); LIFE[i] = p.random(1800, 3600);
        DIV[i] = -1; BORN[i] = 0; DYING[i] = 0;
        SEED[i] = p.random(1000); OFF[i] = p.random(Math.PI * 2);
        ORBR[i] = p.random(50, 150); ORBD[i] = p.random() < 0.5 ? -1 : 1;
        HN[i] = 0; HH[i] = 0;
        settleAt(i, x, y);
      };
      // **Every body has a home of its own** (owner, 2026-12-25: "congregate around the middle"). A species used to
      // circle one point read from `bgFlowFill`, the mean of two noises, which is near a half most of the time: so
      // near the middle of the page. A home is where the body started; `sp.cx` only sways the species about it.
      const settleAt = (i, x, y) => {
        HOX[i] = bgClamp(x, W * 0.04, W * 0.96);
        HOY[i] = bgClamp(y, H * 0.06, H * 0.94);
      };
      const copySlot = (dst, src) => {
        for (let f = 0; f < FIELDS.length; f++) FIELDS[f][dst] = FIELDS[f][src];
        HX.copyWithin(dst * HL, src * HL, src * HL + HL);
        HY.copyWithin(dst * HL, src * HL, src * HL + HL);
      };

      const PHASE_RATE = { vibrio: 0.3, flagellate: 0.22, amoeba: 0.05 };
      // The flagella of the bodies of species `si` whose opacity rounds to `q` quarters, added to the current path
      // in the quarter-pixel space (`p.quarter`, set by the frame): whole numbers, so no coordinate is boxed, and
      // the body is named by its index, so no fractional argument is passed. Two flagella while it divides.
      const lash = (g, sp, i, side) => {
        const c = Math.cos(ANG[i]), s = Math.sin(ANG[i]);
        const ph = frameNo * (PHASE_RATE[sp.form] || 0) + OFF[i];
        let x = X[i], y = Y[i], r = sp.size;
        if (side) {
          // Dividing: the daughters pull apart along the body's axis, each a little smaller until they separate.
          const d = DIV[i] * sp.size * 1.1 * side;
          x += c * d; y += s * d;
          r = sp.size * (1 - 0.18 * Math.sin(DIV[i] * Math.PI));
        }
        if (sp.form === "vibrio") {
          let lx = -r * 1.1;
          g.moveTo(((x + c * lx) * 4) | 0, ((y + s * lx) * 4) | 0);
          for (let k = 1; k <= 6; k++) {
            lx = -r * 1.1 - k * r * 0.45;
            const ly = Math.sin(ph + k * 1.1) * r * 0.25;
            g.lineTo(((x + c * lx - s * ly) * 4) | 0, ((y + s * lx + c * ly) * 4) | 0);
          }
        } else if (sp.form === "flagellate") {
          const w = Math.sin(ph);
          const l1 = -r * 1.2, l2x = -r * 2.2, l2y = w * r * 1.1, l3x = -r * 3, l3y = -w * r * 1.1;
          const l4x = -r * 4, l4y = Math.sin(ph + 1) * r * 0.5;
          g.moveTo(((x + c * l1) * 4) | 0, ((y + s * l1) * 4) | 0);
          g.bezierCurveTo(
            ((x + c * l2x - s * l2y) * 4) | 0, ((y + s * l2x + c * l2y) * 4) | 0,
            ((x + c * l3x - s * l3y) * 4) | 0, ((y + s * l3x + c * l3y) * 4) | 0,
            ((x + c * l4x - s * l4y) * 4) | 0, ((y + s * l4x + c * l4y) * 4) | 0,
          );
        }
      };
      const flagella = (g, si, q) => {
        const sp = species[si];
        for (let i = 0; i < n; i++) {
          if (SP[i] !== si || AQ[i] !== q) continue;
          if (DIV[i] >= 0) {
            lash(g, sp, i, -1);
            lash(g, sp, i, 1);
          } else {
            lash(g, sp, i, 0);
          }
        }
      };

      // **The bodies are pre-rendered.** Each species' outline, fill and
      // organelles are painted once into an atlas: one cell per heading (48
      // for a body that points where it swims, 16 for one that only turns, 8
      // for a round one) and, for the amoeba, per step of its wobble. A frame
      // copies one cell per organism, upright, the cheap kind of image draw,
      // where it used to build, fill and stroke every outline: 0.9ms of the
      // frame, measured, for sixty bodies. The flagella still draw as lines,
      // since their beat changes every frame and they are thin.
      const atlasOf = (sp) => {
        const r = sp.size;
        const cell = Math.ceil(r * 4.4 + 4);
        const angles = sp.form === "coccus" ? 8 : sp.turns ? 16 : 48;
        const phases = sp.form === "amoeba" ? 8 : 1;
        const img = bgSprite(cell * angles, cell * phases, (g) => {
          g.lineWidth = 1;
          g.lineJoin = "round";
          for (let ph = 0; ph < phases; ph++) {
            for (let a = 0; a < angles; a++) {
              const th = (a / angles) * Math.PI * 2;
              const c = Math.cos(th), sn = Math.sin(th);
              const x = a * cell + cell / 2, y = ph * cell + cell / 2;
              const phase = (ph / phases) * Math.PI * 2;
              g.beginPath();
              bgMicrobeOutline(g, sp, x, y, c, sn, r, phase);
              g.fillStyle = sp.cFill;
              g.strokeStyle = sp.cStroke;
              g.fill();
              g.stroke();
              if (sp.form !== "vibrio") {
                g.beginPath();
                bgMicrobeOrganelles(g, sp, x, y, c, sn, r);
                g.fillStyle = sp.cCore;
                g.fill();
              }
            }
          }
        });
        return { img, cell, half: cell / 2, angles, phases };
      };

      const step = () => {
        frameNo++;
        bgFlowFill(SCX, SPS, 0, frameNo * 0.0015, species.length);
        bgFlowFill(SCY, SPS, 91, frameNo * 0.0015, species.length);
        for (let si = 0; si < species.length; si++) {
          const sp = species[si];
          sp.cx = W * 0.3 * (SCX[si] - 0.5);
          sp.cy = H * 0.3 * (SCY[si] - 0.5);
        }
        bgFlowFill(FH, SEED, 0, frameNo * 0.004, n);
        bgFlowFill(FA, SEED, 0, frameNo * 0.01, n);
        bgFlowFill(FB, SEED, 7, frameNo * 0.01, n);
        grid.build(X, Y, 0, n);
        const cols = grid.cols, st = grid.start, items = grid.items;
        const count = n;
        for (let i = 0; i < count; i++) {
          const sp = species[SP[i]];
          const x = X[i], y = Y[i];
          let dx = 0, dy = 0;
          const hx = bgClamp(HOX[i] + sp.cx, 0, W), hy = bgClamp(HOY[i] + sp.cy, 0, H);
          let sepX = 0, sepY = 0, aliX = 0, aliY = 0, cohX = 0, cohY = 0, mates = 0;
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
                const o = items[k];
                if (o === i) continue;
                const ex = x - X[o], ey = y - Y[o];
                const d2 = ex * ex + ey * ey;
                const room = (sp.size + species[SP[o]].size) * 2.2;
                if (d2 > 0 && d2 < room * room) {
                  const d = Math.sqrt(d2);
                  sepX += (ex / d) * (room - d) / room;
                  sepY += (ey / d) * (room - d) / room;
                }
                if (SP[o] === SP[i] && d2 < 5625) {
                  aliX += VX[o]; aliY += VY[o]; cohX += X[o]; cohY += Y[o]; mates++;
                }
              }
            }
          }
          switch (sp.move) {
            case "flock": {
              if (mates) {
                dx = (aliX / mates) * 0.6 + (cohX / mates - x) * 0.01;
                dy = (aliY / mates) * 0.6 + (cohY / mates - y) * 0.01;
              }
              dx += VX[i] * 0.5 + (hx - x) * 0.0004;
              dy += VY[i] * 0.5 + (hy - y) * 0.0004;
              break;
            }
            case "orbit": {
              OFF[i] += sp.speed * 0.006 * ORBD[i];
              dx = (hx + Math.cos(OFF[i]) * ORBR[i] - x) * 0.03;
              dy = (hy + Math.sin(OFF[i]) * ORBR[i] - y) * 0.03;
              break;
            }
            case "lissajous": {
              const tau = frameNo * 0.004 * sp.speed + OFF[i];
              dx = (hx + Math.sin(sp.lisA * tau + sp.lisPhase) * W * 0.18 - x) * 0.02;
              dy = (hy + Math.sin(sp.lisB * tau) * H * 0.18 - y) * 0.02;
              break;
            }
            case "colony": {
              dx = (hx + Math.cos(OFF[i]) * ORBR[i] * 0.5 - x) * 0.004;
              dy = (hy + Math.sin(OFF[i]) * ORBR[i] * 0.5 - y) * 0.004;
              dx += (FA[i] - 0.5) * sp.speed;
              dy += (FB[i] - 0.5) * sp.speed;
              break;
            }
            default: { // drift
              const head = FH[i] * Math.PI * 4;
              dx = Math.cos(head) * sp.speed;
              dy = Math.sin(head) * sp.speed;
            }
          }
          dx += sepX * 0.9;
          dy += sepY * 0.9;
          const mag = Math.sqrt(dx * dx + dy * dy);
          const lim = sp.speed * 1.4;
          if (mag > lim) { dx = (dx / mag) * lim; dy = (dy / mag) * lim; }
          VX[i] += (dx - VX[i]) * 0.06;
          VY[i] += (dy - VY[i]) * 0.06;
          let nx = x + VX[i], ny = y + VY[i];
          const wx = nx < -30 ? W + 60 : nx > W + 30 ? -W - 60 : 0;
          const wy = ny < -30 ? H + 60 : ny > H + 30 ? -H - 60 : 0;
          if (wx !== 0 || wy !== 0) {
            nx += wx; ny += wy;
            HN[i] = 0; // a wake kept across the jump drew a line over the whole page (owner, 2026-12-25)
          }
          X[i] = nx; Y[i] = ny;
          // A rod or a flagellate points where it swims; a round or radial body turns slowly on its own.
          if (sp.turns) {
            ANG[i] += SPIN[i];
          } else if (VX[i] * VX[i] + VY[i] * VY[i] > 0.0025) {
            let d = Math.atan2(VY[i], VX[i]) - ANG[i];
            d = Math.atan2(Math.sin(d), Math.cos(d));
            ANG[i] += d * 0.08;
          }
          if (sp.trail !== "none" && frameNo % 5 === 0) {
            const h = i * HL + HH[i];
            HX[h] = nx; HY[h] = ny;
            HH[i] = (HH[i] + 1) % HL;
            if (HN[i] < HL) HN[i]++;
          }
          AGE[i]++;
          if (BORN[i] < 1) BORN[i] = Math.min(1, BORN[i] + 0.02);
          if (DYING[i] > 0) DYING[i] += 0.012;
          else if (AGE[i] > LIFE[i] && n >= cap * 0.8) DYING[i] = 0.012;
          if (DIV[i] >= 0) {
            DIV[i] += 1 / 75;
            if (DIV[i] >= 1) {
              DIV[i] = -1;
              AGE[i] = 0;
              NEXT[i] = sp.divideAfter * p.random(0.7, 1.3);
              if (n < cap) {
                const ax = Math.cos(ANG[i]) * sp.size * 1.1, ay = Math.sin(ANG[i]) * sp.size * 1.1;
                const kid = n++;
                place(kid, SP[i], X[i] + ax, Y[i] + ay);
                // A daughter moves out: homes that stayed together would gather the page into one crowd.
                settleAt(kid, HOX[i] + p.random(-W, W) * 0.3, HOY[i] + p.random(-H, H) * 0.3);
                ANG[kid] = ANG[i]; BORN[kid] = 1; VX[kid] = VX[i]; VY[kid] = VY[i];
                X[i] -= ax; Y[i] -= ay;
              }
            }
          } else if (DYING[i] === 0 && AGE[i] > NEXT[i] && n < cap) {
            DIV[i] = 0;
          }
        }
        // The dead leave by swapping the last slot into theirs.
        for (let i = n - 1; i >= 0; i--) {
          if (DYING[i] >= 1) {
            n--;
            if (i !== n) copySlot(i, n);
          }
        }
        stepMotes();
      };
      const stepMotes = () => {
        bgFlowFill(MFX, ms, 0, frameNo * 0.003, nMotes);
        bgFlowFill(MFY, ms, 5, frameNo * 0.003, nMotes);
        for (let i = 0; i < nMotes; i++) {
          mx[i] += (MFX[i] - 0.5) * 0.5 * mz[i];
          my[i] += (MFY[i] - 0.5) * 0.5 * mz[i] - 0.05;
          if (my[i] < -3) my[i] = H + 3;
          if (mx[i] < -3) mx[i] = W + 3; else if (mx[i] > W + 3) mx[i] = -3;
        }
      };

      return {
        background: "clear",
        seeded: true,
        init() {
          W = p.width; H = p.height;
          const seed = bgArtSeedOf(ctx.seedText);
          const strains = bgArtStrains(seed, bgArtStrainCount(seed));
          const used = new Set();
          strains.forEach((strain, i) => {
            const gene = bgArtGenome(strain);
            let lisA = gene.int(37, 4, 1), lisB = gene.int(41, 4, 1);
            if (lisA === lisB) lisB = (lisB % 4) + 1;
            // Every species in one ecosystem has its own body: a form already taken passes to the next in the list.
            let form = gene.pick(FORMS, 7, 31);
            while (used.has(form)) form = FORMS[(FORMS.indexOf(form) + 1) % FORMS.length];
            used.add(form);
            const hue = ctx.baseHue + gene.span(5, 61, -60, 60);
            species.push({
              strain,
              name: bgArtSpeciesName(strain),
              form,
              turns: form === "coccus" || form === "diatom" || form === "amoeba",
              move: gene.pick(MOVES, 7),
              glow: gene.pick(GLOWS, 17),
              trail: gene.pick(TRAILS, 13, 53),
              hue,
              speed: gene.span(19, 101, 0.3, 0.85),
              size: gene.span(29, 97, 6, 12),
              sides: gene.int(23, 4, 5),
              divideAfter: gene.span(31, 83, 600, 1500),
              lisA, lisB, lisPhase: gene.span(43, 50, 0, Math.PI * 2),
              seed: 100 + i * 37 + (gene.sum % 50),
              cx: 0, cy: 0,
              cFill: bgHsla(hue, 62, fillL, 0.28),
              cStroke: bgHsla(hue, 70, ink, 0.8),
              cCore: bgHsla(hue + 12, 72, ink, 0.75),
              glowSprite: null,
              glowHalf: 0,
              cWake: bgHsla(hue, 60, ink, 0.18),
              cDots: bgHsla(hue, 60, ink, 0.3),
            });
            // The glow, painted at the size it is drawn (five body radii).
            const sp = species[species.length - 1];
            const gs = Math.round(sp.size * 5);
            sp.glowSprite = bgGlowSprite(hue, 70, ctx.dark ? 66 : 55, ctx.dark ? 0.55 : 0.3, gs);
            sp.glowHalf = gs / 2;
            sp.atlas = atlasOf(sp);
          });
          SPS = Float32Array.from(species, (sp) => sp.seed);
          SCX = new Float32Array(species.length); SCY = new Float32Array(species.length);
          cap = bgClamp(Math.round((W * H) / 22000 * ctx.density), 14, 80);
          const f = () => new Float32Array(cap);
          X = f(); Y = f(); VX = f(); VY = f(); ANG = f(); SPIN = f(); AGE = f(); NEXT = f();
          LIFE = f(); DIV = f(); BORN = f(); DYING = f(); SEED = f(); OFF = f(); ORBR = f();
          FH = f(); FA = f(); FB = f(); HOX = f(); HOY = f();
          ORBD = new Float32Array(cap); SP = new Uint8Array(cap);
          HN = new Uint8Array(cap); HH = new Uint8Array(cap); AQ = new Uint8Array(cap);
          HX = new Float32Array(cap * HL); HY = new Float32Array(cap * HL);
          FIELDS = [X, Y, VX, VY, ANG, SPIN, AGE, NEXT, LIFE, DIV, BORN, DYING, SEED, OFF, ORBR, ORBD, SP, HN, HH, HOX, HOY];
          grid = bgGrid(W, H, CELL, cap);
          n = Math.round(cap * 0.7);
          for (let i = 0; i < n; i++) {
            place(i, i % species.length, p.random(W), p.random(H));
            BORN[i] = 1;
            AGE[i] = p.random(NEXT[i]);
          }
          nMotes = Math.round(40 * ctx.density);
          MFX = new Float32Array(nMotes); MFY = new Float32Array(nMotes);
          mx = new Float32Array(nMotes); my = new Float32Array(nMotes);
          mz = new Float32Array(nMotes); ms = new Float32Array(nMotes);
          for (let i = 0; i < nMotes; i++) {
            mx[i] = p.random(W); my[i] = p.random(H); mz[i] = p.random(0.3, 1); ms[i] = p.random(1000);
          }
          moteFill = bgHsla(ctx.baseHue, 30, ctx.dark ? 70 : 50, 0.3);
        },
        // A still frame shows the ecosystem after it has settled, not the scatter it starts from.
        settle() {
          for (let i = 0; i < 90; i++) step();
        },
        // As many physics steps as old frames per draw, so only drawing halves (L-ui-modernisation-20); `owe` carries the fraction.
        fps: 15,
        frame() {
          owe += Math.min(30, bgArtFrameRate()) / Math.min(15, bgArtFrameRate());
          for (; owe >= 1; owe--) step();
          const g = p.drawingContext;
          // Motes in three strengths, one path each.
          g.fillStyle = moteFill;
          p.quarter(true);
          for (let band = 0; band < 3; band++) {
            g.globalAlpha = BG_ALPHAS[14 + band * 8];
            g.beginPath();
            for (let i = band; i < nMotes; i += 3) {
              const sz = ((1.4 * mz[i] + 0.4) * 4) | 0;
              g.rect((mx[i] * 4) | 0, (my[i] * 4) | 0, sz, sz);
            }
            g.fill();
          }
          g.globalAlpha = BG_ALPHAS[BG_ALPHA_STEPS];
          // Wakes under the bodies: one path per species, one stroke or fill.
          g.lineCap = "round";
          for (let si = 0; si < species.length; si++) {
            const sp = species[si];
            if (sp.trail === "none") continue;
            const wake = sp.trail === "wake";
            g.beginPath();
            for (let i = 0; i < n; i++) {
              const hn = HN[i];
              if (SP[i] !== si || hn < 2) continue;
              const first = (HH[i] - hn + HL) % HL;
              for (let k = 0; k < hn; k++) {
                const h = i * HL + ((first + k) % HL);
                if (wake) {
                  if (k === 0) g.moveTo((HX[h] * 4) | 0, (HY[h] * 4) | 0);
                  else g.lineTo((HX[h] * 4) | 0, (HY[h] * 4) | 0);
                } else {
                  const sz = (0.6 + (k / HL) * sp.size * 0.7) * 4;
                  g.rect((HX[h] * 4 - sz / 2) | 0, (HY[h] * 4 - sz / 2) | 0, sz | 0, sz | 0);
                }
              }
              if (wake) g.lineTo((X[i] * 4) | 0, (Y[i] * 4) | 0);
            }
            if (wake) {
              g.strokeStyle = sp.cWake;
              // Thin: a wide stroke was the single most expensive thing in
              // this style to raster (1.4ms of strokes a frame, measured with
              // the strokes switched off).
              g.lineWidth = 4;
              g.stroke();
            } else {
              g.fillStyle = sp.cDots;
              g.fill();
            }
          }
          p.quarter(false);
          // Glows: upright sprites (a glow looks the same at any heading, and
          // an upright image is the cheap kind), each at its organism's own
          // strength, pulsing for a pulsing species.
          AQN.fill(0);
          for (let i = 0; i < n; i++) {
            const a = BORN[i] * (1 - Math.min(1, DYING[i]));
            // Opacity in quarters, for batching the bodies below.
            AQ[i] = Math.ceil(a * 4);
            AQN[SP[i] * 5 + AQ[i]]++;
            const sp = species[SP[i]];
            if (sp.glow === "none" || a <= 0.01) continue;
            const pulse = sp.glow === "pulse" ? 0.55 + 0.45 * Math.sin(frameNo * 0.06 + OFF[i]) : 0.8;
            g.globalAlpha = bgAlpha(pulse * a);
            if (ctx.dark) g.globalCompositeOperation = "lighter";
            // At its own size and on whole pixels, the plain copy: no
            // resampling and no boxed coordinates.
            g.drawImage(sp.glowSprite, (X[i] - sp.glowHalf) | 0, (Y[i] - sp.glowHalf) | 0);
          }
          g.globalCompositeOperation = "source-over";
          // Bodies: one atlas cell each, at the organism's own strength; a
          // dividing organism is two, a little smaller, pulling apart. On
          // whole pixels: at a fractional place every copy is resampled, which
          // measured twice the cost (1.3ms against 0.6ms for sixty bodies in a
          // CPU canvas), and a body crawling under a pixel a frame shows no
          // step.
          const TAU = Math.PI * 2;
          for (let i = 0; i < n; i++) {
            const sp = species[SP[i]];
            const at = sp.atlas;
            const a = BORN[i] * (1 - Math.min(1, DYING[i]));
            if (a <= 0.01) continue;
            g.globalAlpha = bgAlpha(a);
            let turn = ANG[i] % TAU;
            if (turn < 0) turn += TAU;
            const col = Math.round((turn / TAU) * at.angles) % at.angles;
            let row = 0;
            if (at.phases > 1) {
              let ph = (frameNo * (PHASE_RATE[sp.form] || 0) + OFF[i]) % TAU;
              if (ph < 0) ph += TAU;
              row = Math.floor((ph / TAU) * at.phases) % at.phases;
            }
            const sx = (col * at.cell) | 0, sy = (row * at.cell) | 0, cell = at.cell;
            if (DIV[i] >= 0) {
              const c = Math.cos(ANG[i]), sn = Math.sin(ANG[i]);
              const d = DIV[i] * sp.size * 1.1;
              const k = 1 - 0.18 * Math.sin(DIV[i] * Math.PI);
              const w = cell * k, hw = w / 2;
              g.drawImage(at.img, sx, sy, cell, cell, X[i] - c * d - hw, Y[i] - sn * d - hw, w, w);
              g.drawImage(at.img, sx, sy, cell, cell, X[i] + c * d - hw, Y[i] + sn * d - hw, w, w);
            } else {
              g.drawImage(at.img, sx, sy, cell, cell, (X[i] - at.half) | 0, (Y[i] - at.half) | 0, cell, cell);
            }
          }
          // Flagella: per species and per quarter of opacity, one path each.
          g.lineWidth = 4;
          p.quarter(true);
          for (let si = 0; si < species.length; si++) {
            const sp = species[si];
            if (sp.form !== "vibrio" && sp.form !== "flagellate") continue;
            g.strokeStyle = sp.cStroke;
            for (let q = 1; q <= 4; q++) {
              if (!AQN[si * 5 + q]) continue;
              g.globalAlpha = BG_ALPHAS[q * 8];
              g.beginPath();
              flagella(g, si, q);
              g.stroke();
            }
          }
          p.quarter(false);
          g.globalAlpha = BG_ALPHAS[BG_ALPHA_STEPS];
        },
      };
    },
  });
})();
