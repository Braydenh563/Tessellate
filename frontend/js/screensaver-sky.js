// screensaver-sky.js: Notebook constellation (L-general-4650; the still one was L-documents-264). It is meant to feel
// like drifting through everything you have written with no words in sight: a folded paper boat on a sea of cloud, and
// each category a cluster of stars that comes near, joins its own lines, and goes by. Shapes only: the numbers kept for
// it (screensaver-control.js) are how long a note is, what it links to and a category's colour, never a word or a name.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, clamp, ease, mix } = P;
  const [NEAR, FAR] = [260, 5200];
  const PACE = 46; // how much nearer a second
  const EYE = 900;

  const NEBULA_FS = `in vec2 uv; out vec4 o; uniform sampler2D noise; uniform float time, drift; uniform vec3 a, b;
void main(){ vec2 q = vec2(uv.x * 1.6 + drift, uv.y);
  vec2 bend = vec2(texture(noise, q * 0.13 + time * 0.0007).r, texture(noise, q * 0.13 + 0.5 - time * 0.0006).g) - 0.5;
  float n = texture(noise, q * 0.16 + bend * 0.34).r * 0.6 + texture(noise, q * 0.37 + bend * 0.5).g * 0.28 + texture(noise, q * 0.8 + bend).r * 0.12;
  float dust = smoothstep(0.42, 0.72, n); float lane = smoothstep(0.38, 0.62, texture(noise, q * 0.21 + bend * 0.7 + 0.3).g);
  vec3 c = mix(vec3(0.018, 0.026, 0.066), vec3(0.075, 0.085, 0.16), smoothstep(0.1, 1.0, uv.y));
  c += dust * mix(a, b, lane) * (0.35 + 0.65 * lane) * 0.32;
  c += vec3(0.24, 0.13, 0.1) * exp(-pow((uv.y - 0.8) / 0.13, 2.0)) * 0.55;
  o = vec4(c, 1.0); }`;

  //: A category's colour as a star's: pale, warm or cool, never a sign.
  function starColour(hue, pale = 0.76, deep = 0.55) {
    const f = (n) => { const k = (n + hue / 30) % 12; return pale - deep * Math.min(pale, 1 - pale) * Math.max(-1, Math.min(k - 3, 9 - k, 1)); };
    return [f(0), f(8), f(4)];
  }
  //: While there is no notebook to read (the lock screen, before the first look): a made-up one.
  function madeUp(roll) {
    const hues = [28, 205, 140, 350, 52, 180];
    const stars = L.list(90, (i) => [Math.floor(roll() * hues.length), roll.of(80, 2400), roll() < 0.7 ? [Math.floor(roll() * 90)] : [i ? i - 1 : 1]]);
    return { hues, stars };
  }
  //: The clusters: a category's notes about a few cores, the long ones bright; a big category is several.
  function clusters(roll) {
    const kept = prefs.json("screensaver-sky", {});
    const { hues, stars } = kept.stars?.length > 11 ? kept : madeUp(roll);
    const out = [];
    hues.forEach((hue, cat) => {
      const own = stars.map((one, i) => [i, one]).filter(([, one]) => one[0] === cat);
      for (let from = 0; from < own.length && out.length < 26; from += 26) {
        const some = own.slice(from, from + 26);
        const spot = new Map();
        const arms = 2 + Math.floor(roll() * 2);
        const dots = some.map(([id, [, length]], k) => {
          spot.set(id, k);
          const far = 40 + 330 * Math.sqrt((k + 0.4) / some.length) * roll.of(0.75, 1.2);
          const a = (k % arms) / arms * P.TAU + far * 0.0062 + roll.near(0.35);
          return { x: Math.cos(a) * far, y: Math.sin(a) * far * 0.62, z: roll.near(190), s: 7 + clamp(Math.log10(1 + length) - 1.2, 0, 2.4) * 8, p: roll() * 40, w: roll.of(0.5, 1.8) };
        });
        const lines = [];
        some.forEach(([, [, , links]], k) => links.forEach((id) => { const to = spot.get(id); if (to !== undefined && to !== k && !lines.some(([a, b]) => (a === to && b === k) || (a === k && b === to)) && lines.length < 30) lines.push([k, to]); }));
        out.push({ hue: starColour(hue), haze: starColour(hue, 0.5, 0.5), dots, lines });
      }
    });
    return out;
  }

  // --- what is painted ----------------------------------------------------------
  //: A bank of cloud whose ends meet: soft heaps lit from above, darker and fuller towards its foot.
  //: A few heaps a step: each is a soft gradient, and a bank of them painted whole was seconds in one frame.
  function* clouds(ctx, roll, w, h, light, dark) {
    const top = (x) => h * 0.34 + 24 * Math.sin(x / w * P.TAU * 2 + 1) + 15 * Math.sin(x / w * P.TAU * 5);
    const heap = (x, y, r, colour, alpha) => { for (const by of [-w, 0, w]) if (x + by > -r && x + by < w + r) P.glow(ctx, x + by, y, r, colour, alpha, 0.18); };
    for (let row = 0; row < 7; row += 1) {
      const deep = row / 6;
      for (let i = 0; i < w / 15; i += 1) {
        const x = roll() * w;
        const r = roll.of(34, 96) * (0.8 + deep * 0.5);
        const y = top(x + row * 170) + deep * h * 0.5 - roll() ** 3 * 34 * (1 - deep);
        heap(x, y + r * 0.42, r, mix(dark, light, 0.12), 0.5);
        heap(x - r * 0.12, y - r * 0.06, r * 0.72, mix(light, dark, deep * 0.7), 0.42);
        if (i % 40 === 39) yield P.raster(ctx);
      }
    }
    const g = ctx.createLinearGradient(0, h * 0.6, 0, h);
    g.addColorStop(0, css(dark, 0));
    g.addColorStop(1, css(dark, 1));
    ctx.fillStyle = g;
    ctx.fillRect(0, h * 0.6, w, h);
  }
  //: The boat as a sheet of paper folds into one: `near` is the half before the companion.
  const boat = (near) => (ctx, roll) => {
    const paper = [238, 232, 218];
    const face = (points, shade) => P.shape(ctx, css(tone(paper, shade)), () => points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))));
    if (!near) {
      face([[250, 210], [312, 20], [312, 214]], 0.94);
      face([[312, 20], [376, 210], [312, 214]], 0.78);
      face([[14, 128], [250, 176], [620, 118], [520, 214], [120, 214]], 0.7);
      P.line(ctx, [[540, 150], [566, 44]], 3.4, css([120, 96, 74]));
      P.line(ctx, [[566, 44], [584, 48]], 2.6, css([120, 96, 74]));
      return;
    }
    face([[14, 128], [140, 262], [502, 262], [620, 118], [516, 190], [312, 206], [118, 194]], 1);
    face([[312, 206], [140, 262], [502, 262]], 0.9);
    face([[14, 128], [140, 262], [118, 194]], 0.84);
    face([[620, 118], [502, 262], [516, 190]], 0.88);
    for (const line of [[[118, 194], [312, 206], [516, 190]], [[312, 206], [312, 262]], [[118, 194], [140, 262]], [[516, 190], [502, 262]]]) P.line(ctx, line, 1.3, css([170, 160, 146], 0.8));
    ctx.globalCompositeOperation = "source-atop";
    for (let i = 0; i < 1500; i += 1) P.disc(ctx, roll() * 634, 110 + roll() * 160, roll.of(0.5, 1.4), roll() < 0.5 ? "rgba(255,255,255,0.28)" : "rgba(120,106,90,0.12)");
  };
  function lantern(ctx) {
    P.line(ctx, [[20, 0], [20, 8]], 2, css([110, 90, 70]));
    P.shape(ctx, css([240, 206, 150]), () => ctx.roundRect(6, 9, 28, 34, 9));
    for (const y of [17, 26, 35]) P.line(ctx, [[7, y], [33, y]], 1, css([196, 150, 96], 0.8));
    for (const y of [8, 41]) P.boards(ctx, 11, y, 18, 4, { colour: [110, 84, 62], roll: P.dice(3), wide: 9 });
  }
  const crane = (up) => (ctx) => {
    const c = [226, 226, 232];
    const face = (points, shade) => P.shape(ctx, css(tone(c, shade)), () => points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))));
    face([[10, 60], [54, 50], [60, 66]], 0.7);
    face([[52, 66], [92, 52], [116, 30], [84, 70]], 0.9);
    face([[116, 30], [128, 38], [112, 36]], 0.78);
    face([[44, 58], [up ? 40 : 34, up ? 4 : 104], [84, 60]], 0.82);
    face([[52, 60], [up ? 66 : 62, up ? 0 : 108], [88, 58]], 1);
  };
  function island(ctx, roll) {
    P.shape(ctx, css([92, 82, 78]), () => { ctx.moveTo(18, 172); for (const [x, y] of [[44, 214], [92, 250], [120, 306], [150, 262], [204, 232], [262, 172]]) ctx.lineTo(x, y); });
    for (let i = 0; i < 80; i += 1) { const [x, y] = [roll.of(30, 250), roll.of(178, 280)]; P.line(ctx, [[x, y], [x + roll.near(7), y + roll.of(8, 26)]], roll.of(1, 5), css(tone([92, 82, 78], roll.of(0.6, 1.4)), 0.3)); }
    ctx.globalCompositeOperation = "destination-in";
    P.shape(ctx, "#000", () => { ctx.moveTo(18, 172); for (const [x, y] of [[44, 214], [92, 250], [120, 306], [150, 262], [204, 232], [262, 172], [262, 100], [18, 100]]) ctx.lineTo(x, y); });
    ctx.globalCompositeOperation = "source-over";
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, 280, 190);
    ctx.clip();
    P.disc(ctx, 140, 174, 124, css([92, 116, 84]), 16);
    P.blades(ctx, 280, (x) => 176 - Math.sqrt(Math.max(0, 1 - ((x - 140) / 124) ** 2)) * 15, { colour: [92, 120, 84], roll, tall: 14, many: 1 });
    ctx.restore();
    P.broadleaf(ctx, 96, 168, 156, { colour: [112, 128, 86], roll });
    P.pine(ctx, 222, 170, 84, { colour: [62, 88, 78], roll });
    P.boards(ctx, 150, 134, 48, 32, { colour: [150, 122, 98], roll, wide: 6, across: true });
    P.shape(ctx, css([112, 70, 58]), () => { ctx.moveTo(142, 136); ctx.lineTo(174, 106); ctx.lineTo(206, 136); });
  }
  //: The whale, if anyone is up to see it: its stars, and the lines somebody once drew between them.
  const WHALE = [[0, 40], [70, 6], [170, -14], [280, -6], [370, 22], [450, 34], [520, 6], [560, -34], [548, 34], [586, 70], [470, 58], [360, 74], [250, 92], [130, 88], [48, 70], [150, 126], [206, 88], [58, 34]];
  const BONES = [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7], [6, 8], [8, 9], [5, 10], [10, 11], [11, 12], [12, 13], [13, 14], [14, 0], [13, 15], [15, 16]];

  // --- the place ----------------------------------------------------------------
  //: What it keeps while it is up.
  function state(kit) {
    const { roll } = kit;
    const kinds = clusters(roll);
    const S = {
      far: L.stars(kit, 420, { line: 900, turn: 0.0005 }),
      dust: L.list(170, () => ({ x: roll.near(2600), y: roll.near(1500), z: roll.of(NEAR, FAR), s: roll.of(5, 10) })),
      groups: L.list(9, (i) => place(i, { z: NEAR + 300 + (i / 9) * (FAR - NEAR) })),
      cranes: L.sometimes(kit, { gap: [40, 130], lasts: [40, 62], start: () => ({ way: roll() < 0.6 ? 1 : -1, y: roll.of(240, 480), n: 3 + Math.floor(roll() * 5) }) }),
      island: L.sometimes(kit, { gap: [60, 190], lasts: [130, 190], start: () => ({ way: roll() < 0.5 ? 1 : -1, y: roll.of(420, 520), s: roll.of(0.7, 1.1) }) }),
      whale: L.sometimes(kit, { gap: [500, 1900], lasts: [110, 150], start: () => ({ y: roll.of(230, 330) }) }),
      comet: L.sometimes(kit, { gap: [420, 1500], lasts: [120, 200], start: () => ({ x: roll.of(0.1, 0.5), y: roll.of(90, 230) }) }),
      lamps: L.list(7, () => ({ x: roll() * 3000, y: roll.of(330, 640), v: roll.of(5, 14), s: roll.of(0.45, 1), p: roll() * 9 })),
      pages: L.list(6, () => ({ x: roll() * 2600, y: roll.of(300, 760), v: roll.of(14, 30), p: roll() * 9, s: roll.of(12, 22) })),
      meteors: L.meteors(kit, { gap: [9, 50], line: 430, onstart: (one) => kit.guest?.look(one.x, one.y) }), wake: roll() * 9,
    };
    function place(i, one = {}) {
      const side = i % 2 ? 1 : -1;
      return Object.assign(one, { kind: kinds[Math.floor(roll() * kinds.length)], x: side * roll.of(260, 1500), y: roll.of(-820, 260), turn: roll() * P.TAU, spin: roll.near(0.012) });
    }
    const look = { amb: [0.34, 0.37, 0.5], key: [0.34, 0.32, 0.36], air: [0.13, 0.14, 0.24], rim: [0.2, 1, 0.8], rimC: [0.9, 0.7, 0.62], season: [0, 0, 0, 0] };
    const ship = { x: 0, y: 0, a: 0 };
    const seat = () => ship.y - 2;
    return { kinds, S, place, look, ship, seat };
  }

  //: Where the companion can go in it and what there is to do there, and the light.
  function ways(kit, me) {
    const { S, look, ship, seat } = me;
    return {
      wide: 0, line: 900, S,
      world: { sky: ["clear"], hour: "night" },
      camera: (k, dt) => {
        void dt;
        const t = k.t;
        k.cam.x = 0;
        k.cam.sway = Math.sin(t * 0.041) * 150 + Math.sin(t * 0.0173) * 190 - (k.lean?.x || 0) * 70;
        k.cam.lift = Math.sin(t * 0.031 + 1) * 70;
        Object.assign(ship, { x: Math.max(260, k.size[0] * 0.4) + Math.sin(t * 0.037) * 46, y: 838 + Math.sin(t * 0.62) * 7 + Math.sin(t * 0.27) * 9, a: Math.sin(t * 0.53 + 0.6) * 0.022 + Math.sin(t * 0.21) * 0.02 });
        if (k.guest) k.guest.x = ship.x - 116 + (k.guest.spot?.id === "bow" ? 214 : 0);
      },
      light: () => look,
      lamps: () => [{ x: ship.x + 262, y: ship.y - 190, reach: 420, power: 0.95 + 0.05 * Math.sin(kit.t * 5), colour: [1.1, 0.72, 0.36] }],
      lightOn: () => [0.78, 0.7, 0.72],
      start: () => ({ x: Math.max(260, kit.size[0] * 0.4) - 116 }),
      ground: () => ({ y: seat(), size: 0.86, tilt: ship.a }),
      spots: [["sit", 0, ["look", "daydream"], 2], ["read", 0, ["read", "sketch"], 1], ["stars", 0, ["stars", "look"], 2], ["nap", 0, ["nap"], 0.8], ["tea", 0, ["tea", "rest"], 1]]
        .map(([id, , acts, often]) => ({ id, get x() { return kit.guest ? kit.guest.x : ship.x; }, y: seat, pose: "sit", secs: [28, 70], acts, when: () => often })),
    };
  }

  function pictures(kit, me) {
    return [
      ["low", 2400, 250, (c, r, w, h) => clouds(c, r, w, h, [150, 136, 156], [42, 44, 72])],
      ["mid", 2400, 280, (c, r, w, h) => clouds(c, r, w, h, [186, 164, 172], [48, 50, 82])],
      ["hull", 634, 264, boat(false)], ["island", 280, 310, island], ["lantern", 40, 48, lantern, { share: 1.3 }],
      ["crane0", 130, 110, crane(true)], ["crane1", 130, 110, crane(false)],
      ["bow", 634, 264, boat(true), { front: true }], ["near", 2400, 340, (c, r, w, h) => clouds(c, r, w, h, [214, 194, 196], [56, 58, 92]), { front: true }],
    ];
  }

  //: The things in it that move by themselves.
  function living(kit, me) {
    const { roll, cells } = kit;
    const { S, place, ship } = me;
    function box() { return [ship.x - 317, ship.y - 202, 634, 264]; }
    function bank(stage, picture, y, shift, alpha) {
      const x = -(((shift % 2400) + 2400) % 2400);
      for (const at of [x, x + 2399]) stage.layer(picture, [at, y, 2400, picture.h], { alpha, season: false });
    }
    //: One cluster after another, from far to near; what has gone by comes again as another, a long way off.
    function fly(stage, w, t, dt) {
      const [cx, cy] = [w * 0.54 - kit.cam.sway * 0.4, 400 - kit.cam.lift];
      for (const one of S.dust) {
        one.z -= dt * PACE * 1.2;
        if (one.z < NEAR) Object.assign(one, { z: FAR, x: roll.near(2600), y: roll.near(1500) });
        const k = EYE / one.z;
        stage.sprite(kit.sheet, cells.glow, cx + (one.x - kit.cam.sway) * k, cy + one.y * k, one.s * k * 1.4, one.s * k * 1.4, 0, [0.86, 0.9, 1], ease(FAR, FAR * 0.6, one.z) * 0.8, 1);
      }
      for (const [i, one] of S.groups.entries()) {
        one.z -= dt * PACE;
        if (one.z < NEAR) place(i, Object.assign(one, { z: FAR }));
      }
      for (const one of [...S.groups].sort((a, b) => b.z - a.z)) {
        const there = ease(FAR, FAR * 0.62, one.z) * ease(NEAR, NEAR * 2.2, one.z);
        const base = EYE / one.z;
        const [gx, gy] = [cx + (one.x - kit.cam.sway) * base, cy + one.y * base];
        if (there < 0.02 || gx < -500 * base - 100 || gx > w + 500 * base + 100) continue;
        stage.sprite(kit.sheet, cells.glow, gx, gy, 1050 * base, 720 * base, 0, one.kind.haze, 0.2 * there, 1);
        const a = one.turn + t * one.spin;
        const [ca, sa] = [Math.cos(a), Math.sin(a)];
        const at = one.kind.dots.map((dot) => {
          const k = EYE / Math.max(120, one.z + dot.z);
          const [x, y] = [dot.x * ca - dot.y * sa, dot.x * sa + dot.y * ca];
          return [cx + (one.x + x - kit.cam.sway) * k, cy + (one.y + y) * k, k];
        });
        //: Its lines are drawn as it comes near, one after another, as a finger would.
        const drawn = ease(2900, 1100, one.z) * one.kind.lines.length;
        one.kind.lines.forEach(([from, to], n) => {
          const go = clamp(drawn - n * 0.8);
          if (!go) return;
          const [p, q] = [at[from], at[to]];
          const [x, y] = [p[0] + (q[0] - p[0]) * go, p[1] + (q[1] - p[1]) * go];
          stage.sprite(kit.sheet, cells.disc, (p[0] + x) / 2, (p[1] + y) / 2, Math.hypot(x - p[0], y - p[1]), 1.5, Math.atan2(y - p[1], x - p[0]), one.kind.hue, 0.32 * there, 1);
        });
        one.kind.dots.forEach((dot, n) => {
          const [x, y, k] = at[n];
          const beat = 0.8 + 0.2 * Math.sin(t * dot.w + dot.p);
          const s = dot.s * k * 2.1;
          stage.sprite(kit.sheet, s > 15 ? cells.star : cells.glow, x, y, s * 1.6, s * 1.6, 0, one.kind.hue, beat * there, 1);
          stage.sprite(kit.sheet, cells.glow, x, y, s * 0.55, s * 0.55, 0, [1, 1, 1], beat * there, 1);
        });
      }
    }
    function birds(stage, pic, w, t) {
      S.cranes.draw((q, one) => {
        for (let i = 0; i < one.n; i += 1) {
          const side = i % 2 ? 1 : -1;
          const back = Math.ceil(i / 2) * 84;
          const x = (one.way > 0 ? -160 + q * (w + 700) : w + 160 - q * (w + 700)) - back * one.way;
          const y = one.y + side * back * 0.42 + Math.sin(t * 0.8 + i) * 10 - q * 90;
          const s = 0.62 - Math.ceil(i / 2) * 0.05;
          stage.layer(pic[Math.sin(t * 3.4 + i * 0.9) > 0 ? "crane0" : "crane1"], [x - 65 * s * one.way, y - 55 * s, 130 * s * one.way, 110 * s], { rim: 0.8, season: false });
        }
      });
    }
    function whale(stage, w, t) {
      S.whale.draw((q, one) => {
        const there = Math.min(1, q * 7, (1 - q) * 7);
        const at = WHALE.map(([x, y]) => [w + 80 - q * (w * 0.9 + 700) + x, one.y + y + Math.sin(t * 0.7 - x * 0.006) * (x > 380 ? 26 : 9) + Math.sin(q * 6) * 40]);
        for (const [a, b] of BONES) stage.sprite(kit.sheet, cells.disc, (at[a][0] + at[b][0]) / 2, (at[a][1] + at[b][1]) / 2, Math.hypot(at[b][0] - at[a][0], at[b][1] - at[a][1]), 1.4, Math.atan2(at[b][1] - at[a][1], at[b][0] - at[a][0]), [0.7, 0.84, 1], 0.4 * there, 1);
        at.forEach(([x, y], i) => stage.sprite(kit.sheet, cells.star, x, y, 20, 20, 0, [0.86, 0.94, 1], (0.75 + 0.25 * Math.sin(t * 1.3 + i)) * there, 1));
        stage.sprite(kit.sheet, cells.glow, at[2][0] + 90, at[2][1] + 40, 820, 300, 0, [0.3, 0.46, 0.7], 0.16 * there, 1);
      });
    }
    return { box, bank, fly, birds, whale };
  }

  function moving(kit, me) {
    const { cells } = kit;
    const { S, ship } = me;
    const { box, bank, fly, birds, whale } = living(kit, me);
    return {
      frame(k, t, dt) {
        const { back: stage, size, pictures: pic, sheet } = k;
        const [w] = size;
        const lead = S.groups.reduce((a, b) => (Math.abs(b.z - 1500) < Math.abs(a.z - 1500) ? b : a)).kind.haze;
        S.haze = mix(S.haze || lead, lead, Math.min(1, dt * 0.05));
        stage.low("nebula", [420, 260], () => stage.draw("nebula", NEBULA_FS, { drift: S.wake + k.cam.sway * 0.0001, a: S.haze, b: [0.5, 0.56, 0.78] }, undefined, {}, (ctx) => {
          const g = ctx.createLinearGradient(0, 0, 0, 1000);
          for (const [at, colour] of [[0, [6, 9, 22]], [0.62, [22, 26, 48]], [0.8, [66, 46, 52]], [1, [24, 26, 46]]]) g.addColorStop(at, css(colour));
          ctx.fillStyle = g;
          ctx.fillRect(0, 0, w, 1000);
        }));
        S.far(stage, 0.8);
        S.meteors(stage);
        S.comet.draw((q, one) => {
          const there = Math.min(1, q * 9, (1 - q) * 9);
          stage.sprite(sheet, cells.tail, one.x * w + q * 220, one.y + q * 50, 300, 34, 0.24, [0.76, 0.88, 1], 0.7 * there, 1);
          stage.sprite(sheet, cells.glow, one.x * w + q * 220, one.y + q * 50, 30, 30, 0, [1, 1, 1], there, 1);
        });
        whale(stage, w, t);
        fly(stage, w, t, dt);
        bank(stage, pic.low, 672, t * 5 + k.cam.sway * 0.3, 0.8);
        S.island.draw((q, one) => {
          const x = one.way > 0 ? -300 + q * (w + 600) : w + 300 - q * (w + 600);
          const y = one.y + Math.sin(t * 0.3) * 8;
          stage.layer(pic.island, [x - 140 * one.s, y - 60, 280 * one.s, 310 * one.s], { fog: [0.16, 0.5, 2], rim: 1, season: false });
          stage.sprite(sheet, cells.glow, x + 34 * one.s, y - 60 + 150 * one.s, 60, 50, 0, [1, 0.72, 0.4], 0.75, 1);
          stage.sprite(sheet, cells.disc, x + 34 * one.s, y - 60 + 150 * one.s, 7, 8, 0, [1, 0.86, 0.6], 1, 0.4);
        });
        for (const one of S.lamps) {
          const x = ((one.x + t * one.v) % (w + 500)) - 250;
          const y = one.y + Math.sin(t * 0.24 + one.p) * 26;
          stage.sprite(sheet, cells.glow, x, y, 130 * one.s, 130 * one.s, 0, [1, 0.6, 0.28], 0.42, 1);
          stage.layer(pic.lantern, [x - 14 * one.s, y - 18 * one.s, 28 * one.s, 34 * one.s], { own: 0.95, season: false });
        }
        birds(stage, pic, w, t);
        bank(stage, pic.mid, 722, t * 11 + k.cam.sway * 0.6, 0.94);
        stage.sprite(sheet, cells.glow, ship.x, ship.y + 28, 640, 90, 0, [0.1, 0.1, 0.18], 0.6);
        //: The lantern's light on the cloud, and the boat, its back half first.
        stage.sprite(sheet, cells.glow, ship.x + 262, ship.y - 150, 560, 460, 0, [1, 0.64, 0.32], 0.24, 1);
        stage.layer(pic.hull, box(), { rim: 0.6, season: false, sway: [ship.a * 160, 0, 0, 1] });
        const lx = ship.x - 317 + 584 + ship.a * 160;
        P.hang(stage, pic.lantern, "lantern", lx, ship.y - 164, 34, 41, Math.sin(t * 0.9) * 0.07 - ship.a, [1, 1, 1]);
        stage.sprite(sheet, cells.glow, lx, ship.y - 144, 90, 90, 0, [1, 0.8, 0.5], 0.8, 1);
      },
      fore(k, t) {
        const { front: stage, size, pictures: pic, frontSheet: sheet } = k;
        stage.layer(pic.bow, box(), { rim: 0.4, season: false, sway: [ship.a * 160, 0, 0, 1] });
        for (const one of S.pages) {
          const x = ((one.x + t * one.v) % (size[0] + 400)) - 200;
          const y = one.y + Math.sin(t * 0.7 + one.p) * 34;
          stage.sprite(sheet, cells.disc, x, y, one.s * (0.25 + 0.75 * Math.abs(Math.sin(t * 0.8 + one.p))), one.s * 0.72, Math.sin(t * 0.5 + one.p) * 0.9, [0.8, 0.78, 0.8], 0.75);
        }
        bank(stage, pic.near, 764, t * 24 + k.cam.sway, 1);
      },
    };
  }

  screensaverPlaces.sky = (kit) => {
    const me = state(kit);
    return { ...ways(kit, me), paint: () => pictures(kit, me), ...moving(kit, me) };
  };
})();
