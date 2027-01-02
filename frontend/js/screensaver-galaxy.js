// screensaver-galaxy.js: Galaxy and brain (L-graph-2803), the graph's two 3D views with no words in sight. The notes
// turn on their orbits, the best linked in the middle; after a while they leave them, one by one, and settle on a brain,
// and later go back. It reads the numbers kept for the Notebook constellation (screensaver-control.js), which hold no
// word or name, and stands on the graph's own shapes (graph-3d-shape.js).
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, ease, clamp, mix } = P;
  const G = window.Graph3d;
  const MOST = 420; // notes: the best linked of a big notebook
  const LINES = 260;
  const DUST = 1500;
  const HOLD = 80; // seconds as one shape
  const TURNS = 16; // seconds from one to the other
  const HUES = [28, 205, 140, 350, 52, 180, 265];

  const DEEP_FS = `in vec2 uv; out vec4 o; uniform sampler2D noise; uniform float drift; uniform vec3 a, b;
void main(){ vec2 q = vec2(uv.x * 1.5 + drift, uv.y); vec2 bend = vec2(texture(noise, q * 0.12).r, texture(noise, q * 0.12 + 0.5).g) - 0.5;
  float n = texture(noise, q * 0.17 + bend * 0.4).r * 0.65 + texture(noise, q * 0.41 + bend * 0.5).g * 0.35;
  float mid = exp(-dot((uv - 0.5) * vec2(1.7, 2.1), (uv - 0.5) * vec2(1.7, 2.1)));
  vec3 c = mix(vec3(0.014, 0.02, 0.05), vec3(0.045, 0.055, 0.12), mid);
  c += smoothstep(0.42, 0.74, n) * mix(a, b, bend.x + 0.5) * 0.15 * (0.35 + mid); o = vec4(c, 1.0); }`;

  //: A category's colour as light: `pale` near white, else its glow.
  function colour(hue, pale = 0.74, deep = 0.7) {
    const room = deep * Math.min(pale, 1 - pale);
    const f = (n) => pale - room * Math.max(-1, Math.min(((n + hue / 30) % 12) - 3, 9 - ((n + hue / 30) % 12), 1));
    return [f(0), f(8), f(4)];
  }
  //: No notebook to read yet (the lock screen before the first look): a made-up one.
  function madeUp(roll) {
    const tied = (i) => L.list(roll() < 0.12 ? 7 : 1, () => Math.floor(roll() * Math.max(1, i)));
    return { hues: HUES, stars: L.list(220, (i) => [Math.floor(roll() ** 1.5 * HUES.length), 0, tied(i)]) };
  }
  //: The notes as the graph's shapes want them, and the lines between them.
  function notebook(roll) {
    const kept = prefs.json("screensaver-sky", {});
    const { hues, stars } = kept.stars?.length > 11 ? kept : madeUp(roll);
    const links = new Array(stars.length).fill(0);
    const pairs = new Map();
    stars.forEach(([, , to], i) => to.forEach((j) => {
      const key = i < j ? `${i} ${j}` : `${j} ${i}`;
      if (i === j || links[j] === undefined || pairs.has(key)) return;
      pairs.set(key, [i, j]);
      links[i] += 1;
      links[j] += 1;
    }));
    const best = stars.map((_, i) => i).sort((a, b) => links[b] - links[a] || a - b).slice(0, MOST);
    const spot = new Map(best.map((id, i) => [id, i]));
    const nodes = best.map((id) => ({ id, category: String(stars[id][0]), links: links[id], at: 0 }));
    const lines = [...pairs.values()].map((pair) => pair.map((id) => spot.get(id))).filter((pair) => !pair.includes(undefined)).slice(0, LINES);
    return { nodes, lines, inks: nodes.map(({ category }) => colour(hues[category] ?? 210)) };
  }

  //: What kind of galaxy it is this time. Each keeps how far out a point is, so the best linked notes stay in the middle,
  //: and says where around: `r` out, `a` around, `roll` the run's own. The brain is the same brain from all of them.
  const swirl = (arms, twist, loose) => (r, a, roll) => {
    const at = Math.floor(roll() * arms) * G.TAU / arms + r * twist + roll.near(loose) * (0.35 + r) + (roll() < 0.16 ? roll() * G.TAU : 0);
    return [Math.cos(at) * r, roll.near(0.04 + 0.16 * Math.exp(-r * r * 14)), Math.sin(at) * r];
  };
  const KINDS = {
    orbits: null,
    spiral: (roll) => swirl(roll.pick([2, 2, 3, 4]), roll.pick([-1, 1]) * roll.of(3.2, 5.4), 1.05),
    barred: (roll) => { const arms = swirl(2, roll.pick([-1, 1]) * 2.8, 0.95); return (r, a, own) => (r < 0.42 ? [own.near(0.46), own.near(0.06), own.near(0.08)] : arms(r, a, own)); },
    ring: () => (r, a, roll) => { const out = r < 0.34 ? r * 0.7 : 0.84 + roll.near(0.2); return [Math.cos(a) * out, roll.near(r < 0.34 ? 0.12 : 0.03), Math.sin(a) * out]; },
    cluster: () => (r, a, roll) => { const [up, out] = [roll.near(1), 0.9 * r ** 1.4 + 0.02]; const flat = Math.sqrt(1 - up * up) * out; return [Math.cos(a) * flat, up * out, Math.sin(a) * flat]; },
    //: Two of them meeting: the small one leans, and a thin bridge of stars runs between.
    pair: (roll) => {
      const [big, small, side] = [swirl(2, 4, 1), swirl(2, -4.6, 1.2), roll.pick([-1, 1])];
      return (r, a, own) => {
        const which = own();
        if (which < 0.06) { const u = own(); return [side * (0.15 + 0.6 * u), 0.27 * u * u + own.near(0.03), -0.1 - 0.35 * u + own.near(0.05)]; }
        if (which < 0.7) return big(r * 0.68, a, own).map((v, k) => v - (k ? 0 : side * 0.26));
        const [x, y, z] = small(r * 0.38, a, own);
        return [side * 0.76 + x * 0.8, 0.3 + y + x * 0.6 * side, -0.42 + z];
      };
    },
  };
  function settle(at, place, roll) {
    if (!place) return;
    for (let i = 0; i < at.length; i += 3) {
      const [x, y, z] = place(Math.abs(Math.hypot(at[i], at[i + 2]) + roll.near(0.13)), Math.atan2(at[i + 2], at[i]), roll);
      [at[i], at[i + 1], at[i + 2]] = [x, y, z];
    }
  }

  //: Every point twice, where it stands in the galaxy and on the brain, and when it sets out (`wait`, 0 to 1).
  function state(kit) {
    const { roll } = kit;
    const { nodes, lines, inks } = notebook(roll);
    const wheel = G.galaxy(nodes);
    const cloud = G.brainCloud(DUST);
    const many = cloud.shade.length;
    const dust = G.dust(wheel.at, wheel.rings, many);
    const kind = roll.pick(Object.keys(KINDS));
    const place = KINDS[kind]?.(roll);
    settle(wheel.at, place, roll);
    settle(dust.pos, place, roll);
    const most = Math.max(1, ...nodes.map((one) => one.links));
    return {
      kind, lean: roll.of(0.34, 0.82), lines, inks, haze: [colour(roll.pick(HUES), 0.5), colour(roll.pick(HUES), 0.5)],
      far: L.stars(kit, 300, { line: 1100, turn: 0.0006 }),
      meteors: L.meteors(kit, { gap: [18, 80], line: 430 }),
      notes: {
        from: wheel.at, to: G.brain(nodes).at, wait: nodes.map(() => roll()),
        seen: nodes.map(() => [0, 0, 9]), big: nodes.map((one) => 0.5 + Math.sqrt(one.links / most)),
      },
      dust: { from: dust.pos, to: cloud.pos, wait: L.list(many, () => roll()), shade: cloud.shade, tint: dust.tint },
      yaw: roll() * G.TAU, at: kit.run.quiet || roll() < 0.5 ? 0 : HOLD + TURNS,
    };
  }
  //: How much of a brain it is `t` seconds in: a galaxy, on the way, a brain, on the way back.
  function shapeAt(t) {
    const all = 2 * (HOLD + TURNS);
    const at = t % all;
    return at < HOLD + TURNS ? clamp((at - HOLD) / TURNS) : 1 - clamp((at - 2 * HOLD - TURNS) / TURNS);
  }

  screensaverPlaces.galaxy = (kit) => {
    const S = state(kit);
    const p = [0, 0, 0];
    //: Point `i` of `all`, `part` of the way from the wheel to the brain; it swings out a little as it goes.
    function see(eye, all, i, part) {
      const go = ease(0, 1, clamp(part * 1.7 - all.wait[i] * 0.7));
      const out = 1 + 0.35 * Math.sin(go * Math.PI);
      const v = (k) => (all.from[i * 3 + k] * (1 - go) + all.to[i * 3 + k] * go) * out;
      return eye.see(v(0), v(1), v(2), p);
    }
    return {
      world: false, line: 900, S, wide: 0,
      camera: () => {},
      light: () => ({ amb: [0.4, 0.4, 0.5], key: [0, 0, 0], air: [0.02, 0.03, 0.07], rim: [0, 1, 0], rimC: [0, 0, 0], season: [0, 0, 0, 0] }),
      paint: () => [],
      frame(k, t) {
        k.pace.gap = Math.max(k.pace.gap, 30);
        const { back: stage, sheet, cells, size: [w] } = k;
        const part = shapeAt(t + S.at);
        const whole = ease(0, 1, part);
        stage.low("deep", [420, 260], () => stage.draw("deep", DEEP_FS, { drift: S.yaw + t * 0.0004, a: S.haze[0], b: S.haze[1] }, undefined, {}, (ctx) => {
          const g = ctx.createRadialGradient(w / 2, 500, 0, w / 2, 500, Math.max(w, 1000) * 0.6);
          g.addColorStop(0, css([14, 18, 38]));
          g.addColorStop(1, css([4, 6, 14]));
          ctx.fillStyle = g;
          ctx.fillRect(0, 0, w, 1000);
        }));
        S.far(stage, 0.7);
        S.meteors(stage);
        //: Left of the middle on a wide screen, where the time is on the right; further off on a narrow one, to be seen whole.
        const [mx, my] = [w > 1100 ? w * 0.43 : w / 2, 575];
        const cam = {
          yaw: S.yaw + t * 0.045 + (kit.lean?.x || 0) * 0.22, pitch: S.lean + 0.1 * Math.sin(t * 0.05) - (S.lean - 0.2) * whole,
          dist: (w < 700 ? 3.3 : 2.7) + 0.12 * Math.sin(t * 0.031), x: 0, y: -0.06 * whole, z: 0,
        };
        const eye = G.lens(cam, { w: Math.min(w, 1500), h: 1000, cx: mx, cy: my });
        stage.sprite(sheet, cells.glow, mx, my, Math.min(900, w), 560, 0, S.haze[0], 0.26 * (1 - whole), 1);
        const { dust, notes } = S;
        //: Less of a glow to each where there are many or the wheel is small, or they add up to one white patch.
        const room = clamp(Math.sqrt(90 / notes.wait.length) * Math.min(w, 1500) / 1000, 0.36, 1);
        for (let i = 0; i < dust.wait.length; i += 1) {
          if (!see(eye, dust, i, part)) continue;
          const near = clamp((cam.dist + 1.1 - p[2]) / 2.2);
          const own = dust.tint[i] < 0 ? [0.72, 0.78, 0.95] : S.inks[dust.tint[i]];
          const s = (3 + 5 * near) * (0.5 + 0.5 * room);
          const lit = (0.16 + 0.5 * near) * (0.4 + 0.6 * room) * (1 - whole * (1 - dust.shade[i]) * 0.7);
          stage.sprite(sheet, cells.glow, p[0], p[1], s, s, 0, mix(own, [0.72, 0.78, 0.95], whole * 0.6), lit, 1);
        }
        notes.seen.forEach((at, i) => { at[2] = see(eye, notes, i, part) ? p[2] : -1; [at[0], at[1]] = p; });
        //: A light runs over the lines, one after another.
        S.lines.forEach(([a, b], i) => {
          const [from, to] = [notes.seen[a], notes.seen[b]];
          if (from[2] < 0 || to[2] < 0) return;
          const [dx, dy] = [to[0] - from[0], to[1] - from[1]];
          const lit = Math.max(0, Math.sin(t * 0.21 + i * 2.4)) ** 14;
          const strong = (0.07 + 0.4 * lit) * (0.4 + 0.6 * room);
          stage.sprite(sheet, cells.disc, from[0] + dx / 2, from[1] + dy / 2, Math.hypot(dx, dy), 2.4, Math.atan2(dy, dx), S.inks[a], strong, 1);
        });
        notes.seen.forEach(([x, y, off], i) => {
          if (off < 0) return;
          const near = clamp((cam.dist + 1.1 - off) / 2.2);
          const s = (9 + 15 * notes.big[i]) * (0.55 + 0.75 * near) * room;
          stage.sprite(sheet, cells.glow, x, y, s * 2, s * 2, 0, S.inks[i], (0.3 + 0.5 * near) * (0.4 + 0.6 * room), 1);
          stage.sprite(sheet, cells.glow, x, y, s * 0.7, s * 0.7, 0, [1, 1, 1], 0.35 + 0.6 * near, 1);
        });
      },
    };
  };
})();
