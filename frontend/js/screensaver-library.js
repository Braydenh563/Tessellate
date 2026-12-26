// screensaver-library.js: Endless library. One long hall of everything anybody ever wrote down, walked slowly, with the
// lamps lit ahead and the moon in at the side. The hall is a true one: every dot is a line of sight followed to a wall, the
// floor or the vault, so the depth is measured and not painted, and it costs the same however far it goes.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, clamp } = P;
  const BAY = 4.4; // from one pillar to the next, in the hall's own metres; it is 2 to a wall and 2.6 to where the vault begins
  const SEEN = 9; // bays before the haze has it all
  const HALL_FS = `in vec2 at; out vec4 o; uniform sampler2D noise, shelf, stone; uniform vec2 view, eye, look; uniform vec3 lampC, moonC, haze, wood; uniform float time, go, windows, lampS;
float hash(float n){ return fract(sin(n * 91.7) * 4371.3); }
void main(){
  vec2 p = (at - vec2(view.x * 0.5, view.y * 0.5)) / view.y; vec3 ray = normalize(vec3(p.x + look.x, -p.y + look.y, 0.82));
  float side = sign(ray.x); float tw = (2.0 - side * eye.x) / max(abs(ray.x), 0.0001);
  float tf = ray.y < 0.0 ? (1.5 + eye.y) / -ray.y : 1e5; float t = min(tw, tf); int what = tf < tw ? 1 : 0;
  vec3 hit = vec3(eye, 0.0) + ray * t;
  if (what == 0 && hit.y > 1.5) { float a = dot(ray.xy, ray.xy), b = dot(vec2(eye.x, eye.y - 1.5), ray.xy), c = dot(vec2(eye.x, eye.y - 1.5), vec2(eye.x, eye.y - 1.5)) - 4.0; t = (-b + sqrt(max(b * b - a * c, 0.0))) / a; hit = vec3(eye, 0.0) + ray * t; what = 2; }
  float z = hit.z + go; float bay = floor(z / ${BAY.toFixed(1)}); float u = fract(z / ${BAY.toFixed(1)}); float far = t / ${(BAY * SEEN).toFixed(1)};
  float fine = clamp(1.0 - far * 1.5, 0.0, 1.0); vec3 n; vec3 base; float shine = 0.0; float open = 0.0;
  float post = smoothstep(0.075, 0.06, min(u, 1.0 - u));
  if (what == 0) {
    n = vec3(-side, 0.0, 0.0); float v = (hit.y + 1.5) / 3.0; bool win = hash(bay * 2.0 + side) < windows;
    vec2 arch = vec2((u - 0.5) * ${BAY.toFixed(1)}, hit.y - 0.35); float r = arch.y > 0.0 ? length(arch) : max(abs(arch.x), -arch.y - 0.95 + 0.62);
    open = win ? smoothstep(0.62, 0.6, r) : 0.0;
    vec2 q = vec2(fract((side > 0.0 ? u : 1.0 - u) * 0.5 + floor(hash(bay * 3.0 + side) * 2.0) * 0.5), 1.0 - v);
    base = textureLod(shelf, q, clamp(far * 7.0, 0.0, 0.0)).rgb; base = mix(vec3(dot(base, vec3(0.33))) * vec3(1.1, 0.92, 0.72), base, 0.45 + 0.55 * fine);
    if (win) { float rim = smoothstep(0.72, 0.7, r); base = mix(base, wood * 0.9, rim); float bars = max(smoothstep(0.03, 0.015, abs(arch.x)), smoothstep(0.03, 0.015, abs(fract(arch.y * 1.6) - 0.5) / 1.6)); open *= 1.0 - bars * fine; }
    float cu = min(u, 1.0 - u) / 0.07; base = mix(base, wood * (0.55 + 0.75 * sqrt(clamp(1.0 - cu * cu * 0.8, 0.0, 1.0))), post);
    base = mix(base, wood * 0.8, smoothstep(0.93, 0.945, v)); base *= 0.7 + 0.3 * smoothstep(0.0, 0.08, v);
  } else if (what == 1) {
    n = vec3(0.0, 1.0, 0.0); vec2 q = vec2(hit.x * 0.25, z * 0.25); base = texture(stone, fract(q)).rgb; float rug = smoothstep(0.86, 0.84, abs(hit.x)); float hem = rug * smoothstep(0.03, 0.02, abs(abs(hit.x) - 0.72)) ;
    vec3 cloth = mix(vec3(0.34, 0.1, 0.12), vec3(0.62, 0.42, 0.2), hem + 0.5 * smoothstep(0.1, 0.05, abs(length(vec2(hit.x, (u - 0.5) * 4.4)) - 0.42)) * fine); base = mix(base, cloth * (0.8 + 0.4 * texture(noise, q * 3.0).a), rug); shine = 1.0 - rug;
  } else {
    n = -normalize(vec3(hit.xy - vec2(0.0, 1.5), 0.0)); float a = atan(hit.x, hit.y - 1.5); float rib = max(post, smoothstep(0.02, 0.01, abs(fract(a * 1.9 + 0.5) - 0.5) * 0.4) * 0.8 * fine);
    base = mix(wood * 0.42 * (0.85 + 0.3 * texture(noise, vec2(a, z) * 0.6).r), wood * 1.05, rib);
  }
  vec3 light = vec3(0.075, 0.07, 0.1);
  for (int i = 0; i < 4; i++) { float lz = (floor(go / ${BAY.toFixed(1)}) + float(i) + 0.5) * ${BAY.toFixed(1)}; if (lz < go - 0.5) continue; vec3 d = vec3(lampS, 1.62, lz) - vec3(hit.xy, z); float r2 = dot(d, d);
    float beat = 0.92 + 0.08 * sin(time * (4.0 + hash(lz)) + lz); light += lampC * beat * (0.22 + max(dot(n, d) / sqrt(r2), 0.0)) * 2.3 / (0.6 + r2); }
  light += lampC * 0.5 * smoothstep(0.35, 0.9, far);
  if (shine > 0.0) { float lz = z + 2.0; light += lampC * 0.24 * exp(-abs(hit.x) * 2.2) * (0.5 + 0.5 * sin(z * 1.43)) * fine; }
  float beam = 0.0; if (what == 1) { float ws = step(hash(bay * 2.0 + 1.0), windows); beam = ws * smoothstep(0.34, 0.2, abs(u - 0.5 + hit.x * 0.05)) * smoothstep(-2.0, 0.4, hit.x); beam *= 0.7 + 0.3 * step(0.12, abs(fract(u * 9.0) - 0.5)); }
  vec3 c = base * light + moonC * beam * 0.3 * base * 3.0; c = mix(c, moonC * (0.42 + 0.3 * smoothstep(-0.8, 1.0, hit.y) + 0.5 * smoothstep(0.42, 0.7, texture(noise, vec2(z * 0.07 + time * 0.0015, hit.y * 0.16)).r)), open);
  c = mix(c, haze, smoothstep(0.18, 1.0, far)); vec2 e = p / vec2(view.x / view.y, 1.0); c *= 1.0 - 0.7 * dot(e, e); o = vec4(c, 1.0); }`;

  const WOODS = [
    { wood: [0.46, 0.28, 0.17], books: [[132, 52, 44], [58, 82, 74], [150, 112, 60], [62, 66, 100], [112, 74, 52]], lamp: [1, 0.66, 0.34] },
    { wood: [0.3, 0.22, 0.2], books: [[86, 96, 120], [146, 130, 98], [96, 56, 72], [62, 92, 96], [176, 150, 104]], lamp: [1, 0.72, 0.42] },
    { wood: [0.5, 0.38, 0.24], books: [[72, 98, 70], [168, 128, 68], [142, 74, 50], [204, 182, 140], [70, 78, 92]], lamp: [1, 0.76, 0.46] },
  ];
  //: Two bays of shelves side by side: books upright, a few leaning, some on their sides, a gap, a jar.
  const shelves = (own) => (ctx, roll, w, h) => {
    const timber = own.wood.map((v) => v * 255);
    ctx.fillStyle = css(tone(timber, 0.24));
    ctx.fillRect(0, 0, w, h);
    const rows = 8;
    const high = h / rows;
    for (let r = 0; r < rows; r += 1) {
      const foot = (r + 1) * high - 7;
      for (let x = 4; x < w - 8;) {
        const what = roll();
        if (what < 0.03) { x += roll.of(16, 46); continue; }
        if (what < 0.06) { const wide = roll.of(40, 60); for (let i = 0; i < 3; i += 1) { ctx.fillStyle = css(tone(roll.pick(own.books), roll.of(0.7, 1.2))); ctx.fillRect(x + roll.of(0, 5), foot - (i + 1) * 10, wide - 6, 9); } x += wide + 3; continue; }
        const [thick, tall, colour] = [roll.of(7, 17), high * roll.of(0.58, 0.84), tone(roll.pick(own.books), roll.of(0.62, 1.24))];
        ctx.save();
        ctx.translate(x, foot);
        if (what > 0.965) { ctx.rotate(0.16); x += 9; }
        const g = ctx.createLinearGradient(0, 0, thick, 0);
        g.addColorStop(0, css(tone(colour, 0.7))); g.addColorStop(0.35, css(tone(colour, 1.24))); g.addColorStop(1, css(tone(colour, 0.6)));
        ctx.fillStyle = g;
        ctx.fillRect(0, -tall, thick - 0.8, tall);
        ctx.fillStyle = css([226, 190, 120], 0.75);
        if (roll() < 0.6) { ctx.fillRect(1.4, -tall * 0.82, thick - 3.6, 1.6); ctx.fillRect(1.4, -tall * 0.2, thick - 3.6, 1.6); }
        if (roll() < 0.3) ctx.fillRect(2, -tall * 0.66, thick - 4.8, tall * 0.16);
        ctx.restore();
        x += thick;
      }
      ctx.fillStyle = css(tone(timber, 1.02));
      ctx.fillRect(0, foot, w, 7);
      ctx.fillStyle = "rgba(0,0,0,0.42)";
      ctx.fillRect(0, r * high, w, high * 0.13);
    }
  };
  //: Boards for the floor, waxed.
  const floor = (own) => (ctx, roll, w, h) => P.boards(ctx, 0, 0, w, h, { colour: own.wood.map((v) => v * 215), roll, wide: w / 8 });

  screensaverPlaces.library = (kit) => {
    const { roll, cells } = kit;
    const own = roll.pick(WOODS);
    const dark = document.documentElement.dataset.mode === "dark";
    const day = !dark && kit.rec.hour !== "night" && kit.rec.hour !== "dusk";
    const S = {
      go: roll.of(0, 400), eye: [0, 0.1], look: [0, 0], windows: roll.pick([0.2, 0.34, 0.5]), side: roll.near(0.0001),
      motes: L.list(kit.run.behind ? 26 : 70, () => ({ x: roll.near(1.8), y: roll.of(-1.2, 2.6), z: roll() * 18, p: roll() * 9 })),
      pages: L.list(kit.run.behind ? 5 : 9, () => ({ x: roll.near(1.3), y: roll.of(-0.5, 1.7), z: roll() * 30, p: roll() * 9, v: roll.of(0.7, 1.3) })),
      flight: L.sometimes(kit, { gap: [10, 46], lasts: [9, 13], start: () => ({ way: roll() < 0.5 ? 1 : -1, y: roll.of(0.2, 1.3), z: roll.of(4, 9), n: 3 + Math.floor(roll() * 6), p: roll() * 9 }) }),
    };
    const light = day ? [1.0, 0.96, 0.84] : [0.42, 0.54, 0.86];
    const haze = own.lamp.map((v, i) => v * (day ? 0.6 : 0.36) + light[i] * (day ? 0.24 : 0.05));
    //: Where a point of the hall is on the screen, and how big a metre is there.
    function seen(k, x, y, z) {
      if (z < 0.35) return null;
      const s = 0.82 / z * k.size[1];
      return [k.size[0] / 2 + (x - S.eye[0]) * s - S.look[0] * k.size[1], k.size[1] / 2 - (y - S.eye[1]) * s + S.look[1] * k.size[1], s];
    }
    const faint = (z) => clamp((z - 0.4) * 1.6) * clamp(1.25 - z / 26);
    const passing = (z) => clamp((z - 1.5) * 0.9); // a page at arm's length would be all there is to see
    function lamps(stage, k) {
      for (let i = 6; i >= 0; i -= 1) {
        const z = (Math.floor(S.go / BAY) + i + 0.5) * BAY - S.go;
        const at = seen(k, 0, 1.62, z);
        if (!at) continue;
        const [x, y, s] = at;
        const a = faint(z);
        stage.sprite(k.sheet, cells.disc, x, y - s * 0.95, s * 0.018 + 0.6, s * 1.7, 0, [0.2, 0.14, 0.1], a);
        stage.sprite(k.sheet, cells.glow, x, y, s * 2.1, s * 2.1, 0, own.lamp, 0.42 * a, 1);
        stage.sprite({ picture: k.pictures.lamp, name: "lamp" }, [0, 0, 1, 1], x, y, s * 0.4, s * 0.4, Math.sin(k.t * 0.5 + i) * 0.02, [1, 1, 1], a);
        stage.sprite(k.sheet, cells.glow, x, y + s * 0.02, s * 0.5, s * 0.5, 0, [1, 0.88, 0.66], 0.8 * a, 1);
      }
    }
    //: A page that has got out, turning over as it goes.
    function page(stage, k, x, y, z, turn, flap, size = 0.2) {
      const at = seen(k, x, y, z);
      if (!at) return;
      const near = clamp(1.25 - z / 16);
      const lit = 0.5 + 0.42 * Math.abs(Math.cos(flap));
      stage.sprite({ picture: k.pictures.page, name: "page" }, [0, 0, 1, 1], at[0], at[1], at[2] * size * Math.max(0.16, Math.abs(Math.cos(flap))), at[2] * size * 1.3, turn, [lit, lit * 0.92, lit * 0.78], passing(z) * near);
    }
    function flight(stage, k, t) {
      S.flight.draw((go, one) => {
        for (let i = 0; i < one.n; i += 1) {
          const x = one.way * (-3.4 + 6.8 * go) - one.way * i * 0.34;
          const z = one.z - go * 2.6 + (i % 3) * 0.5;
          const at = seen(k, x, one.y + Math.sin(go * 6 + i * 0.7 + one.p) * 0.34, z);
          if (!at || Math.abs(x) > 1.9) continue;
          const beat = Math.sin(t * 7 + i * 1.3);
          const tint = tone(own.books[i % 5], 1 / 150);
          for (const side of [-1, 1]) stage.sprite({ picture: k.pictures.page, name: "page" }, [0, 0, 1, 1], at[0] + side * at[2] * 0.085, at[1] - beat * at[2] * 0.03, at[2] * 0.17, at[2] * 0.21, side * (0.3 + beat * 0.55), [0.92, 0.84, 0.68], faint(z));
          stage.sprite(k.sheet, cells.disc, at[0], at[1] + at[2] * 0.02, at[2] * 0.035, at[2] * 0.21, 0, tint, faint(z));
        }
      });
    }
    return {
      world: false, line: 620, S,
      camera(k, dt) {
        const pace = 0.34 + 0.1 * Math.sin(k.t * 0.11);
        S.go += dt * pace * k.speed;
        S.eye = [Math.sin(k.t * 0.061) * 0.55 + (k.lean ? k.lean.x * 0.12 : 0), 0.1 + Math.sin(k.t * 0.083) * 0.22];
        S.look = [Math.sin(k.t * 0.047 + 1) * 0.1, Math.sin(k.t * 0.039) * 0.035];
      },
      light: () => ({ amb: [1, 1, 1], key: [0, 0, 0], air: haze, rim: [0, 1, 0], rimC: [0, 0, 0], season: [0, 0, 0, 0] }),
      paint: () => [
        ["shelf", 1024, 512, shelves(own), { share: 1 }], ["stone", 256, 256, floor(own), { share: 1 }],
        ["page", 48, 62, (c, r) => { c.fillStyle = "#fff"; c.fillRect(2, 2, 44, 58); for (let y = 10; y < 54; y += 5) P.line(c, [[7, y], [r.of(24, 41), y]], 1.4, "rgba(90,84,80,0.55)"); }, { share: 1.4 }],
        ["lamp", 96, 96, (c) => { const g = c.createRadialGradient(48, 52, 4, 48, 50, 34); g.addColorStop(0, "#fff6dc"); g.addColorStop(0.6, "#ffcf86"); g.addColorStop(1, "#d98a44"); P.shape(c, g, () => { c.moveTo(24, 66); c.bezierCurveTo(16, 34, 34, 22, 48, 22); c.bezierCurveTo(62, 22, 80, 34, 72, 66); }); for (const y of [22, 67]) P.line(c, [[y === 22 ? 38 : 22, y], [y === 22 ? 58 : 74, y]], 5, "#5a4028"); for (const x of [30, 48, 66]) P.line(c, [[48 + (x - 48) * 0.5, 23], [x, 66]], 1.6, "rgba(80,50,30,0.7)"); }, { share: 1.4 }],
      ],
      frame(k, t) {
        const { back: stage, pictures: pic } = k;
        const values = { view: k.size, eye: S.eye, look: S.look, lampC: own.lamp, moonC: light, haze, wood: own.wood, go: S.go, windows: S.windows, lampS: 0 };
        stage.draw("hall", HALL_FS, values, undefined, { shelf: pic.shelf, stone: pic.stone }, (ctx) => flat(ctx, k));
        lamps(stage, k);
        for (const one of S.pages) {
          const z = ((one.z - S.go * 1.05) % 30 + 30) % 30;
          page(stage, k, one.x + Math.sin(t * 0.21 * one.v + one.p) * 0.4, one.y + Math.sin(t * 0.33 * one.v + one.p * 2) * 0.3, z, Math.sin(t * 0.4 + one.p) * 0.9, t * 0.7 * one.v + one.p);
        }
        flight(stage, k, t);
        for (const one of S.motes) {
          const z = ((one.z - S.go) % 18 + 18) % 18;
          const at = seen(k, one.x + Math.sin(t * 0.13 + one.p) * 0.2, one.y + Math.sin(t * 0.17 + one.p * 3) * 0.2, z);
          if (at) stage.sprite(k.sheet, cells.glow, at[0], at[1], Math.min(16, at[2] * 0.03), Math.min(16, at[2] * 0.03), 0, own.lamp, 0.55 * faint(z), 1);
        }
      },
    };
    //: Without a graphics card's shader: the shelves in slices, each bay a step smaller, to the light at the end.
    function flat(ctx, k) {
      const [w, h] = k.size;
      ctx.fillStyle = css(haze.map((v) => v * 255));
      ctx.fillRect(0, 0, w, h);
      const from = Math.floor(S.go / BAY);
      const rib = (z) => { const [a, b] = [seen(k, -2, 1.5, z), seen(k, 2, -1.5, z)]; return a && b ? [a[0], a[1], b[0], b[1]] : null; };
      for (let i = SEEN; i >= 0; i -= 1) {
        const [near, far] = [Math.max(0.4, (from + i) * BAY - S.go), (from + i + 1) * BAY - S.go];
        const [a, b] = [rib(near), rib(far)];
        if (!a || !b) continue;
        const dim = clamp(0.95 - i / SEEN);
        ctx.globalAlpha = 1;
        for (const [x, y, colour] of [[0, 1, 0.5], [2, 1, 0.5], [1, 0, 0.3], [3, 0, 0.62]]) {
          ctx.fillStyle = css(P.mix(haze, tone(own.wood, colour * 1.5), dim).map((v) => v * 255));
          ctx.beginPath();
          const corner = (r, n) => (y ? [r[x], r[n ? 3 : 1]] : [r[n ? 2 : 0], r[x]]);
          ctx.moveTo(...corner(a, 0)); ctx.lineTo(...corner(a, 1)); ctx.lineTo(...corner(b, 1)); ctx.lineTo(...corner(b, 0));
          ctx.fill();
        }
        ctx.strokeStyle = css(tone(own.wood, 255 * (0.5 + 0.4 * dim)));
        ctx.lineWidth = Math.max(1, 12 * dim);
        ctx.strokeRect(b[0], b[1], b[2] - b[0], b[3] - b[1]);
      }
    }
  };
})();
