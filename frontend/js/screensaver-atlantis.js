// screensaver-atlantis.js: Atlantis, a drowned city to drift through. Every run is another city: its seed chooses the quarter it
// is in and the one beside it, what stood there, how each building was planned and how it fell, the stone and the water.
// All of it stands in one space: the line of sight is at `EYE`, and what is `far` (1 is the companion's street) has its foot
// at EYE + far * DEEP, so the street, the houses and the hills belong together. By night the city remembers its lights.
(() => {
  const P = screensaverPaint;
  const { life: L, css, tone, mix, clamp, ease } = P;
  const { buildings, things, NEAR } = P.city;
  const EYE = 560;
  const DEEP = 325;
  const footAt = (far) => EYE + far * DEEP;
  const LOOP = 40960; // after this much street the paving's numbers begin again, where nobody can tell
  const EVERY = 2560; // from one round mosaic to the next
  const ALL = { ...buildings, ...things };

  // --- the light, by the hour ------------------------------------------------------------
  const KEYS = ["top", "air", "amb", "key", "ray"];
  const NIGHT = [[0.03, 0.075, 0.18], [0.03, 0.095, 0.19], [0.1, 0.18, 0.33], [0.1, 0.16, 0.26], [0.15, 0.25, 0.42]];
  const DAWN = [[0.56, 0.45, 0.47], [0.27, 0.34, 0.41], [0.24, 0.31, 0.42], [0.58, 0.4, 0.31], [0.62, 0.42, 0.34]];
  const DAY = [[0.34, 0.74, 0.76], [0.1, 0.38, 0.46], [0.19, 0.35, 0.43], [0.78, 0.69, 0.46], [0.6, 0.6, 0.38]];
  const DUSK = [[0.84, 0.46, 0.2], [0.29, 0.22, 0.25], [0.26, 0.23, 0.31], [0.64, 0.37, 0.17], [0.86, 0.46, 0.16]];
  const HOURS = [[0, NIGHT], [4.8, NIGHT], [6.3, DAWN], [7.4, DAWN], [9.4, DAY], [16, DAY], [18.8, DUSK], [19.9, DUSK], [21.7, NIGHT], [24, NIGHT]];

  // --- shaders ---------------------------------------------------------------------------
  //: The water behind everything: bright where it ends above, the far air at the line of sight, light coming down through it.
  const WATER_FS = `in vec2 uv; out vec4 o; uniform sampler2D noise; uniform float time, shift, wide, sun; uniform vec3 top, air, ray;
void main(){ float y = uv.y; vec3 c = mix(top, air, 1.0 - pow(1.0 - clamp(y / 0.56, 0.0, 1.0), 1.7));
  vec2 s = vec2((uv.x - sun) * wide, y + 0.42); float a = s.x / s.y;
  float r = smoothstep(0.44, 0.74, texture(noise, vec2(a * 0.42 + shift + time * 0.0028, 0.2 + time * 0.0017)).r) * (0.4
    + texture(noise, vec2(a * 1.3 + shift * 2.0 - time * 0.0036, 0.6)).g);
  c += ray * (r * 0.55 * exp(-y * 1.9) + 0.42 * exp(-dot(s, s) * 2.6));
  float web = abs(texture(noise, vec2(s.x * 0.5 / (0.12 + y) + shift, 0.09 / (0.04 + y) + time * 0.006)).r
    - texture(noise, vec2(s.x * 0.56 / (0.12 + y) + 0.4 + shift, 0.1 / (0.04 + y) - time * 0.005)).g);
  c += ray * pow(1.0 - clamp(web * 6.0, 0.0, 1.0), 2.5) * smoothstep(0.17, 0.0, y) * 0.9;
  o = vec4(c, 1.0); }`;
  //: The street, seen as far as it goes: paving, the sand over it, the line of gold beside the way and the round mosaics, the
  //: net of light, and the tide of the night in the gold.
  const STREET_FS = `in vec2 uv; in vec2 at; out vec4 o; uniform sampler2D noise, pave, seal;
    uniform float time, shift, seal0, night, sandy; uniform vec3 amb, key, air, ray, stone; uniform vec4 tide;
float net(vec2 q){ return pow(1.0 - clamp(abs(texture(noise, q + time * vec2(0.0042, 0.003)).r
    - texture(noise, q * 1.13 + 0.4 - time * vec2(0.0036, -0.0026)).g) * 5.5, 0.0, 1.0), 3.0); }
void main(){ float f = (at.y - ${EYE}.0) / ${DEEP}.0; float d = 1.0 / max(f, 0.03); vec2 g = vec2((at.x - 800.0) * d + 800.0 + shift, 900.0 * d);
  float fine = smoothstep(0.1, 0.5, f); vec4 p = texture(pave, fract(g / 640.0)); float lum = mix(0.68, p.r, fine * 0.8);
  vec4 wide = texture(noise, g * 20.0 / ${LOOP}.0), mid = texture(noise, g * 100.0 / ${LOOP}.0); float heap = wide.r * 0.6 + mid.g * 0.4;
  float s = smoothstep(0.5, 0.62, heap + sandy + (0.7 - lum) * 0.16);
  vec3 c = stone * lum * (0.7 + 0.5 * heap);
  float z = g.y - 1010.0; float wave = sin(g.x * 0.0613592315);
  float line = max(smoothstep(4.0, 2.0, abs(abs(z) - 24.0)), smoothstep(4.5, 2.0, abs(z - wave * 13.0)));
  vec2 q = vec2(mod(g.x - seal0, ${EVERY}.0) - ${EVERY / 2}.0, g.y - 1130.0) / 215.0; float in1 = step(max(abs(q.x), abs(q.y)), 0.995);
  vec2 q2 = vec2(0.0, 0.6 * d * d / 215.0); vec4 m = vec4(0.0);
  if (in1 > 0.0) m = (texture(seal, (q + q2) * 0.5 + 0.5) + texture(seal, (q - q2) * 0.5 + 0.5)) * 0.5;
  line *= smoothstep(1.0, 1.12, length(q)) * fine; c = mix(c, vec3(0.8, 0.62, 0.3), line * 0.75); c = c * (1.0 - m.a) + m.rgb * 0.92;
  float gold = max(line, smoothstep(0.2, 0.42, m.r - m.b)); vec3 sand = vec3(0.8, 0.75, 0.6) * (0.9 + 0.16 * sin(g.y * 0.11 + wide.g * 26.0) * fine);
  c = mix(c, sand, s * 0.92); gold *= 1.0 - s;
  vec3 r = c * (amb + key * 0.86) + ray * net(g * vec2(0.0011, 0.00098)) * mix(0.25, 0.62, fine) * (0.55 + 0.45 * lum);
  if (night > 0.01) { float e = mid.r * 190.0; float x = (at.x - tide.x) * tide.z + e; float x2 = (at.x - tide.y) * tide.z + e;
  float lit = smoothstep(0.0, -260.0, x) * smoothstep(-420.0, 0.0, x2); float edge = exp(-pow(x / 95.0, 2.0));
  r += night * gold * (vec3(1.05, 0.68, 0.24) * lit * 0.9 + vec3(0.16, 0.55, 0.95) * edge * 1.3) * (0.8 + 0.2 * sin(time * 0.7 + g.x * 0.01)) * tide.w;
  r += night * vec3(0.05, 0.2, 0.36) * edge * 0.5 * fine; }
  r = mix(r, air, exp(-f * 2.9)); r *= 1.0 - 0.4 * smoothstep(0.98, 1.36, f); o = vec4(r, 1.0) * smoothstep(0.018, 0.09, f); }`;
  //: What is laid over a building, light only: the net on all that looks up, and at night its windows, lamps and carved lines.
  const WAKE_FS = `in vec2 uv; in vec2 at; out vec4 o; uniform sampler2D noise, mask;
    uniform float time, night, shift, share, seed, dimmed; uniform vec3 ray; uniform vec4 tide;
void main(){ vec4 m = texture(mask, uv); vec3 c = vec3(0.0); if (m.a < 0.01) { o = vec4(0.0); return; }
  if (m.g > 0.02) { vec2 q = vec2((at.x + shift) * 0.0019, at.y * 0.0034) / share;
  float n = pow(1.0 - clamp(abs(texture(noise, q + time * vec2(0.0046, 0.0034)).r
    - texture(noise, q * 1.15 + 0.4 - time * vec2(0.004, -0.003)).g) * 5.0, 0.0, 1.0), 3.0);
    c = ray * n * m.g * m.g * 0.6; }
  if (night > 0.01 && m.r + m.b > 0.01) { float own = smoothstep(0.25, 0.75, texture(noise, uv * vec2(0.11, 0.05) * share * 2.0 + seed).r);
  float e = own * 340.0; float x = (at.x - tide.x) * tide.z + e; float x2 = (at.x - tide.y) * tide.z + e;
    float lit = smoothstep(0.0, -170.0, x) * smoothstep(-300.0, 0.0, x2); float edge = exp(-pow((x + 40.0) / 80.0, 2.0));
    float beat = 0.86 + 0.14 * sin(time * (0.8 + own * 1.7) + own * 40.0);
    c += night * tide.w * (vec3(1.4, 0.86, 0.34) * lit * beat * (m.r * (0.62 + 0.6 * uv.y * (0.5 + 0.5 * sin(own * 40.0))) + m.b * 0.62)
    + vec3(0.2, 0.62, 1.1) * edge * (m.r + m.b * 0.8)); }
  o = vec4(c * dimmed, 0.0); }`;
  //: The building as it was, between two edges that cross the view; the edges are of light.
  const THEN_FS = `in vec2 uv; in vec2 at; out vec4 o; uniform sampler2D noise, was; uniform vec4 edges; uniform vec3 glow;
void main(){ vec4 c = texture(was, uv); float n = (texture(noise, at * 0.0021).r - 0.5) * 260.0; float a = (at.x - edges.x) * edges.z + n;
float b = (at.x - edges.y) * edges.z + n;
  float on = smoothstep(0.0, -130.0, a) * smoothstep(-130.0, 0.0, b); float rim = exp(-pow((a + 60.0) / 46.0, 2.0)) + exp(-pow((b + 60.0) / 46.0, 2.0));
  o = vec4(c.rgb * glow * on + vec3(1.0, 0.78, 0.4) * rim * 0.4 * c.a, c.a * on); }`;

  // --- the plan --------------------------------------------------------------------------
  //: A quarter: what is great in it, what stands along the street, what lies there.
  const QUARTERS = {
    hill: { great: ["temple", "rotunda", "needles"], court: ["rowed", "guard", "guard"], town: "temple" },
    harbour: { great: ["pharos", "ship", "head"], court: ["hand", "jars", "guard"], town: "tower" },
    arches: { great: ["aqueduct", "gate", "houses"], court: ["rowed", "drums"], town: "low" },
    gardens: { great: ["rotunda", "gate", "sphere"], court: ["guard", "rowed", "jars"], town: "dome" },
    stars: { great: ["sphere", "needles", "temple"], court: ["rowed", "guard", "drums"], town: "dome" },
  };
  //: How big each stands: in the great row, and along the street.
  const GREAT = { temple: 0.9, rotunda: 0.98, needles: 0.86, pharos: 0.75, ship: 1, head: 1.12, aqueduct: 0.8, gate: 0.98, houses: 0.95, sphere: 1.15 };
  const COURT = { rowed: 0.92, guard: 0.86, hand: 0.8, jars: 0.95, drums: 0.95 };
  const [FAR, MID, ROW, STREET] = [0.14, 0.3, 0.58, 0.82];
  const FOGS = { sky: [0.8, 0.12, 1], far: [0.6, 0.1, 1], mid: [0.4, 0.1, 1], row: [0.15, 0.06, 2], court: [0.05, 0.03, 2], near: [0.02, 0, 1],
    glass: [0.1, 0, 1] };

  function city(kit) {
    const T0 = P.dice((kit.seed ^ 0x5bd1e995) >>> 0);
    const names = Object.keys(QUARTERS);
    const home = T0.pick(names);
    const other = T0.pick(names.filter((name) => name !== home));
    const T = P.travel(kit, { kinds: [home, other], long: [2100, 3000], first: home });
    const great = [...new Set([home, other].flatMap((name) => QUARTERS[name].great))];
    const court = [...new Set([home, other].flatMap((name) => QUARTERS[name].court))];
    const plans = Object.fromEntries([...great, ...court].map((name) => [name, ALL[name].plan(P.dice(Math.floor(T0() * 1e9) + 1))]));
    const run = {
      home, other, great, court, plans,
      stone: T0.pick([[204, 202, 190], [212, 192, 178], [210, 192, 154], [172, 188, 180], [196, 188, 196]]),
      weeds: T0() < 0.5, tint: T0.pick([[1, 1, 1], [0.86, 1.02, 1.08], [1.06, 1.02, 0.86], [0.9, 1.06, 0.94]]), sandy: T0.of(-0.03, 0.09),
        seal: Math.floor(T0() * 3), sun: T0.of(0.22, 0.78), seal0: T0.of(-660, -160), growth: T0.of(0.5, 1),
    };
    const order = (kind) => T.rolls(`order ${kind}`).pick([[0, 1, 2], [1, 2, 0], [2, 0, 1], [0, 2, 1]]);
    const of = (kind, n) => { const own = QUARTERS[kind].great; return own[order(kind)[((n % own.length) + own.length) % own.length]]; };
    const put = (roll, name, x, s, far) => ({ name, x, s, far, flip: roll() < 0.5, seed: roll(), w: ALL[name].size[0] * s, h: ALL[name].size[1] * s,
      foot: footAt(far) + ALL[name].foot * s });
    //: The round mosaics are kept clear: nothing stands or grows on one. `x` is a place on the plane `far`.
    const clear = (x, far, room) => { const own = (x - 800) / far + 800 - run.seal0 - EVERY / 2; return Math.abs(own - Math.round(own / EVERY)
      * EVERY) > room; };
    const open = P.city.avenue.clear(run);
    //: One great building after another, each in the middle of its own lot, with a gap that shows what is behind.
    const row = T.row("great", { far: ROW, step: 1120, reach: 720, make: (roll, x, at, i) => { const name = of(at.kind, i);
      return [put(roll, name, x + 560 + roll.near(110), GREAT[name] * roll.of(0.94, 1.05), ROW)].filter((one) => open(one.x, ROW, one.w * 0.42 + 60)); } });
    const mid = T.row("mid", { far: MID, step: 520, reach: 420, make: (roll, x, at, i) => { const name = of(at.kind, i * 2 + 1); return roll() < 0.9
      && !["ship", "head", "sphere"].includes(name) && [put(roll, name, x + 260 + roll.near(90), GREAT[name] * 0.56 * roll.of(0.86, 1.12), MID)].filter((one) => open(one.x, MID, one.w * 0.42 + 90)); } });
    const street = T.row("court", { far: STREET, step: 940, reach: 460, make: (roll, x, at) => roll() < 0.86
      && [put(roll, roll.pick(QUARTERS[at.kind].court), x + 300 + roll() * 340, 1, STREET)].filter((one) => clear(one.x, STREET,
        260 + ALL[one.name].size[0] * 0.4)).map((one) => put(roll, one.name, one.x, COURT[one.name] * roll.of(0.94, 1.06), STREET)) });
    const lies = T.row("lies", { step: 620, reach: 420, make: (roll, x, at, i) => L.list(roll() < 0.75 ? 1 : 2,
      (k) => ({ pic: roll() < 0.62 * run.growth + 0.1 ? `coral${(((i + k) % 3) + 3) % 3}` : roll.pick(["heap", "tuft", "tuft"]), x: x + roll() * 620,
        s: roll.of(0.42, 0.86), flip: roll() < 0.5, y: roll.of(-26, 8) })).filter((one) => clear(one.x, 1, 200 + SIZES[one.pic][0] * one.s * 0.42)) });
    const near = T.row("glass", { far: 1.6, step: 1900, reach: 1300, make: (roll, x, at, i) => roll() < 0.92
      && [{ x: i ? x + roll() * 900 : roll.pick([-420, 1420, 1560]), pic: roll.pick(["nearWeed", "nearWeed", "nearColumn", "nearArch"]), flip: roll() < 0.5, s: roll.of(0.92, 1.12) }] });
    const hills = T.land("hills", { far: FAR, wide: 1700, lap: 120, kinds: ["town0", "town1"], turned: false });
    const line = T.land("skyline", { far: 0.05, wide: 1700, lap: 120, kinds: ["sky0", "sky1"], turned: false });
    const rests = T.row("rests", { step: 760, reach: 0, make: (roll, x, at, i) => {
      const [here, own] = [x + roll.of(60, 700), roll.pick([{ secs: [30, 80], acts: ["lie", "nap"], when: () => 0.7 + kit.world.night }, {
        pose: "sit", secs: [24, 70], acts: ["rest", "look", "daydream"], when: () => 1.3 }, { secs: [14, 36], acts: ["look", "sketch"], when: () => 1.4 }, {
          secs: [14, 30], acts: ["crouch", "look"], when: () => 1 }])];
      return [{ x: here, spot: { ...own, id: `rest ${i}`, x: here } }];
    } });
    return { T, run, row, mid, street, lies, near, hills, line, rests };
  }

  // --- what is painted -------------------------------------------------------------------
  //: One building is up to three pictures: as it is, where light falls and wakes on it, and as it was.
  function raised(kit, { run }, name, far, scale) {
    const { size: [w, h], foot } = ALL[name];
    let kept = null;
    const build = (ctx, roll, whole) => {
      const b = P.mason(ctx, roll, w, h, { foot, eye: far * DEEP / scale, stone: whole ? tone(run.stone, 1.08) : run.stone, fine: whole ? 0.3 : 1 });
      ALL[name].raise(b, run.plans[name], whole);
      return b;
    };
    const then = (ctx, roll) => {
      const b = build(ctx, roll, true);
      const { canvas } = ctx;
      const lights = P.cloth(w, h, canvas.width / w);
      lights.ctx.drawImage(b.mask, 0, 0, w, h);
      const [to, from] = [ctx.getImageData(0, 0, canvas.width, canvas.height), lights.ctx.getImageData(0, 0, lights.canvas.width, lights.canvas.height).data];
      for (let i = 0; i < Math.min(to.data.length, from.length); i += 4) { const on = from[i] / 255; to.data[i] += on * 230; to.data[i + 1] += on
        * 160; to.data[i + 2] += on * 60; }
      ctx.putImageData(to, 0, 0);
    };
    const share = scale * (w > 1200 ? 0.86 : 0.96);
    return [
      [name, w, h, (ctx, roll) => { const b = build(ctx, roll, false); b.weather({ much: 0.7 + run.growth * 0.6 }); kept = b.mask; }, { share }],
      [`${name} light`, w, h, (ctx) => { ctx.drawImage(P.city.shining(kept), 0, 0, w, h); kept = null; }, { share: share * 0.5 }],
      ...(far === ROW ? [[`${name} then`, w, h, then, { share: share * 0.5 }]] : []),
    ];
  }
  const MIST = 3200;
  //: The four banks, brightest white: 0.8 of their height, as the rest of it is a hundredth of the light. No edge at its foot.
  const mist = (ctx, _, w, h) => {
    for (let i = -2; i < 7; i += 1) {
      ctx.save(); ctx.translate(i * w / 4, h / 2 + 24 * Math.sin(((i + 4) % 4) * 2.6)); ctx.scale(900, h * 0.625);
      P.glow(ctx, 0, 0, 1, [255, 255, 255]); ctx.restore();
    }
    ctx.globalCompositeOperation = "destination-in";
    const g = ctx.createLinearGradient(0, 0, 0, h);
    for (const [at, a] of [[0, 0], [0.12, 1], [0.88, 1], [1, 0]]) g.addColorStop(at, css([255, 255, 255], a));
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h); ctx.globalCompositeOperation = "source-over";
  };
  const VEIL_FS = `in vec2 uv; out vec4 o; uniform sampler2D mist; uniform vec2 along; uniform vec3 tint; uniform float much;
void main(){ float a = texture(mist, vec2(fract(along.x + uv.x * along.y), uv.y)).a * much; o = vec4(tint * a, a); }`;
  function pictures(kit, me) {
    const { way } = me;
    const { run } = way;
    const maskOf = {};
    const town = (i, kind) => [[`town${i}`, 1700, 420, (ctx, roll, w, h) => { maskOf[i] = P.city.town(kind)(ctx, roll, w, h); }, { share: 0.7 }],
      [`town${i} light`, 1700, 420, (ctx, roll, w, h) => { ctx.drawImage(P.city.shining(maskOf[i], 26), 0, 0, w, h); maskOf[i] = null; }, { share: 0.5 }]];
    const glass = (name) => { const [w, h, draw] = NEAR[name]; return [`near${name[0].toUpperCase()}${name.slice(1)}`, w, h,
      P.city.blurred(name === "weed" ? 8 : 15, draw), { front: true, share: 0.24 }]; };
    return [
      ["sky0", 1700, 460, P.city.skyline, { share: 0.45 }], ["sky1", 1700, 460, P.city.skyline, { share: 0.45 }], ...town(0, QUARTERS[run.home].town),
        ...town(1, QUARTERS[run.other].town),
      ...run.great.flatMap((name) => raised(kit, way, name, ROW, GREAT[name])), ...run.court.flatMap((name) => raised(kit, way, name, STREET, COURT[name])),
      ["pave", 512, 512, P.city.paving, { share: 1 }], ["seal", 512, 512, P.city.seal(run.seal), { share: 1 }], ["hoop", 520, 520, hoop, { share: 0.8 }], ["mist", MIST, 400, mist, { share: 0.1 }],
      ["coral0", 760, 330, P.city.reef], ["coral1", 760, 330, P.city.reef], ["coral2", 760, 330, P.city.reef],
      ["heap", 420, 130, (c, r, w, h) => { for (let i = 0; i < 14; i += 1) P.stone(c, r.of(50, w - 50), h - 8 - r.of(0, 16), r.of(30, 104), r.of(18, 60),
        { roll: r, colour: run.stone, moss: 0.6 }); P.fade(c, w, h, 12); }],
      ["tuft", 460, 150, (c, r, w, h) => { P.blades(c, w, (x) => h - 16 + 90 * (1 - P.inner(x, w, 0, 90)), {
        colour: r.pick([[96, 132, 84], [132, 124, 72], [128, 92, 96]]), roll: r, tall: 112, many: 0.9, lean: 0.24, wide: 3.6 }); P.fade(c, w, h, 24); }],
      ...me.avenue.paint(), glass("weed"), glass("column"), glass("arch"), ...P.city.living(),
    ];
  }
  //: One ring of the great sphere, face on: bronze, with its marks; it is narrowed as it turns.
  function hoop(ctx, roll, w) {
    const c = w / 2;
    for (const [r, thick, by] of [[c - 16, 26, 0.62], [c - 11, 9, 1.35], [c - 24, 5, 0.4]]) { ctx.beginPath(); ctx.arc(c, c, r, 0, P.TAU);
      ctx.lineWidth = thick; ctx.strokeStyle = css(tone(P.city.BRONZE, by)); ctx.stroke(); }
    for (let i = 0; i < 72; i += 1) { const a = i / 72 * P.TAU; const long = i % 6 ? 6 : 15;
      P.line(ctx, [[c + Math.cos(a) * (c - 27), c + Math.sin(a) * (c - 27)], [c + Math.cos(a) * (c - 27 + long), c + Math.sin(a) * (c - 27 + long)]],
        2.4, css(P.city.GOLD)); }
    for (let i = 0; i < 40; i += 1) { const a = roll() * P.TAU; P.disc(ctx, c + Math.cos(a) * (c - 15), c + Math.sin(a) * (c - 15), roll.of(3, 9),
      css([84, 104, 84], 0.55)); }
  }

  // --- what it keeps, and its light ------------------------------------------------------
  function state(kit) {
    const { roll } = kit;
    const way = city(kit);
    const S = {
      p: roll() * 9, was: new Float32Array(4), tide: new Float32Array([0, 0, 1, 1]), next: null, bubbles: [],
      shafts: L.list(9, (i) => ({ x: (i + roll.of(0.2, 0.8)) / 9, far: i % 3 ? MID + 0.1 : ROW + 0.14, w: roll.of(150, 380), p: roll() * 40,
        v: roll.of(0.11, 0.21) })),
      snow: L.list(70, () => ({ x: roll(), y: roll(), z: roll.of(0.3, 1), p: roll() * 9 })),
    };
    const zero = () => [0, 0, 0];
    const look = { top: zero(), amb: zero(), key: zero(), air: zero(), ray: zero(), pearl: zero(), stone: zero(), rim: [0, 1, 0.6], rimC: zero(),
      veil: { tint: null, much: 0, along: [0, 0] }, mist: zero(), dust: zero(), season: [0, 0, 0, 0], dark: 0, tideful: 0 };
    //: The hour's colours, mixed in place.
    const relight = () => {
      const { hour } = kit.world;
      let i = 1;
      while (HOURS[i][0] < hour) i += 1;
      const [[a, from], [b, to]] = [HOURS[i - 1], HOURS[i]];
      const t = (hour - a) / (b - a);
      const was = S.was[3] * 0.4;
      for (let k = 0; k < KEYS.length; k += 1) for (let c = 0; c < 3; c += 1) look[KEYS[k]][c] = (from[k][c] + (to[k][c] - from[k][c]) * t)
        * (k > 2 ? 1 : way.run.tint[c]) + was * WARM[c] * (k === 2 ? 1 : k === 1 ? 0.3 : 0);
      look.dark = clamp(1 - (look.amb[1] + look.key[1] * 0.7) / 0.62);
      look.tideful = ease(0.38, 0.66, look.dark);
      for (let c = 0; c < 3; c += 1) { look.pearl[c] = look.amb[c] * 1.5 + look.key[c] * 0.6 + 0.08; look.stone[c] = (look.amb[c] + look.key[c] * 0.8)
        * way.run.stone[c] / 255; look.dust[c] = mix(look.stone[c] * 1.7, look.air[c], 0.3); look.rimC[c] = look.ray[c] * 1.2;
          look.mist[c] = look.air[c] * 1.12 + look.ray[c] * 0.12; }
      return look;
    };
    return { S, way, look, relight };
  }
  const WARM = [0.34, 0.2, 0.06];

  //: The tide of the night: it comes in from one side, stays a while, goes out by the other, and it is dark; then again from
  //: the side it went. A still picture has it half way over.
  function tideNow(kit, S) {
    const wide = kit.size[0] + 1100;
    if (kit.run.quiet) { S.tide[0] = kit.size[0] * 0.74; S.tide[1] = -600; S.tide[2] = 1; return; }
    const age = (kit.t + S.p * 9) % 164;
    const right = age < 82;
    const k = right ? age : age - 82;
    const [on, off] = [ease(3, 34, k) * wide - 400, ease(45, 78, k) * wide - 400];
    S.tide[2] = right ? 1 : -1;
    S.tide[0] = right ? on : kit.size[0] - on;
    S.tide[1] = right ? off : kit.size[0] - off;
  }

  function ways(kit, me) {
    const { way, look, S } = me;
    const step = () => (kit.guest?.walking ? Math.abs(Math.sin(kit.t * 2.1)) * 15 : 0);
    const on = [0, 0, 0];
    const place = {
      endless: true, line: 700, going: 17, S, plan: way.run,
      start: () => ({ x: 900 }),
      ground: () => ({ y: footAt(1.02) - step(), size: 0.9, tilt: Math.sin(kit.t * 0.7) * 0.02 }),
      light: me.relight,
      lamps: () => me.life.lampsNow(),
      lightOn: () => { const n = 0.07 * Math.sin(kit.t * 1.1) + 0.04 * Math.sin(kit.t * 1.9); for (let i = 0; i < 3; i += 1) on[i] = 0.2 + look.amb[i]
        * 0.9 + look.key[i] * (0.62 + n); return on; },
    };
    me.step = step;
    return way.T.spots(place, (from, to) => way.rests.near(from, to).map((one) => one.spot));
  }

  // --- each frame ------------------------------------------------------------------------
  //: What a browser without the shaders is given for the water and the street.
  function plain(kit, look) {
    const byte = (c, a = 1) => css(c.map((v) => clamp(v) * 255), a);
    const flatWater = (ctx) => { const g = ctx.createLinearGradient(0, 0, 0, EYE + 20); g.addColorStop(0, byte(look.top));
      g.addColorStop(0.55, byte(mix(look.top, look.air, 0.86))); g.addColorStop(1, byte(look.air)); ctx.fillStyle = g; ctx.fillRect(0, 0, kit.size[0], 1000); };
    const flatStreet = (ctx) => { const g = ctx.createLinearGradient(0, EYE, 0, 1000); g.addColorStop(0, byte(look.air));
      g.addColorStop(0.5, byte(mix(look.air, look.stone, 0.62))); g.addColorStop(1, byte(tone(look.stone, 0.72))); ctx.fillStyle = g;
        ctx.fillRect(0, EYE + 6, kit.size[0], 1000); };
    return { flatWater, flatStreet };
  }
  function beaming(kit, me) {
    const { S, way: { run }, look } = me;
    const { cells } = kit;
    //: The sphere of rings still turns, every ring at its own pace, round a light that has not gone out.
    const metal = [0, 0, 0];
    const own = { picture: null, name: "hoop" };
    function rings(stage, pic, one, sx) {
      const t = kit.t;
      const y = one.foot - (60 + 208 + 168) * one.s;
      for (let i = 0; i < 3; i += 1) metal[i] = mix((look.amb[i] + look.key[i] * 0.9) * 1.1, look.air[i], 0.16);
      own.picture = pic.hoop;
      for (let i = 0; i < 4; i += 1) {
        const size = (396 - i * 64) * one.s;
        const c = Math.cos(t * (0.09 + i * 0.043) * (i % 2 ? -1 : 1) + i * 1.3 + one.seed * 6);
        stage.sprite(own, WHOLE, sx, y, size * (Math.abs(c) < 0.06 ? 0.06 * Math.sign(c || 1) : c), size, 0, metal, 1);
      }
      stage.sprite(kit.sheet, cells.glow, sx, y, 260 * one.s, 260 * one.s, 0, EMBER, 0.34 + 0.4 * look.dark + 0.06 * Math.sin(t * 0.9), 1);
      stage.sprite(kit.sheet, cells.disc, sx, y, 46 * one.s, 46 * one.s, 0, EMBER, 0.9);
    }
    //: Shafts of light hang from above the view, breathe, and lean with the sun.
    const beam = { picture: null, name: "shaft" };
    function shafts(stage, pic, t, far) {
      beam.picture = pic.shaft;
      const w = kit.size[0] + 700;
      for (const one of S.shafts) {
        if ((one.far > 0.5) !== far) continue;
        const x = ((((one.x * w - kit.cam.x * one.far) % w) + w) % w) - 350;
        const a = 0.17 + 0.05 * Math.sin(t * 0.05 + one.p) - (run.sun - 0.5) * 0.7;
        const on = (0.5 + 0.5 * Math.sin(t * one.v + one.p)) ** 1.5 * ease(-350, -150, x) * ease(kit.size[0] + 350, kit.size[0] + 150, x);
        stage.sprite(beam, WHOLE, x - Math.sin(a) * 470, -110 + Math.cos(a) * 470, one.w, 940, a, look.ray, 0.62 * on, 1);
      }
    }
    return { rings, shafts };
  }
  function drawn(kit, me) {
    const { S, way, look } = me;
    const { run } = way;
    const { cells } = kit;
    const at = [0, 0, 0, 0];
    const wake = { night: 0, shift: 0, share: 1, seed: 0, dimmed: 1, ray: look.ray, tide: S.tide };
    const held = { mask: null };
    const then = { edges: S.was, glow: [1.16, 1.02, 0.82] };
    const old = { was: null };
    const GROUND = [0, EYE + 6, 0, 1000 - EYE - 6];
    const street = { shift: 0, seal0: run.seal0, night: 0, sandy: run.sandy, amb: look.amb, key: look.key, air: look.air, ray: look.ray,
      stone: run.stone.map((v) => v / 255), tide: S.tide };
    const tiles = { pave: null, seal: null };
    const water = { shift: 0, wide: 1.6, sun: run.sun, top: look.top, air: look.air, ray: look.ray };
    const shade = [0.01, 0.03, 0.045];
    const { flatWater, flatStreet } = plain(kit, look);
    const { rings, shafts } = beaming(kit, me);
    let here = null;
    const surface = () => here.draw("water", WATER_FS, water, undefined, NONE, flatWater);
    const seen = () => Math.max(at[0], at[0] + at[2]) > 0 && Math.min(at[0], at[0] + at[2]) < kit.size[0];
    //: How far the tide of the night has lit what stands at `x`.
    const tideAt = (x) => { const [a, b, way1] = S.tide; return ease(-60, -300, (x - a) * way1) * ease(-560, -200, (x - b) * way1); };
    const tideOn = (l, r) => { const [a, b, way1] = S.tide; const [low, high] = way1 > 0 ? [b - 700, a + 250] : [a - 250, b + 700]; return r > low
      && l < high; };
    function set(one, sx) {
      const left = sx - one.w / 2;
      at[0] = one.flip ? left + one.w : left; at[1] = one.foot - one.h; at[2] = one.flip ? -one.w : one.w; at[3] = one.h;
    }
    //: The light on it, over the picture just drawn at `at`.
    function waking(stage, pic, far, seed, dimmed = 1) {
      if (!pic || !seen()) return;
      //: Far off nobody sees the net of light; there only the tide of the night is drawn, and only where it is.
      const [l, r] = [Math.min(at[0], at[0] + at[2]), Math.max(at[0], at[0] + at[2])];
      if (far < ROW && (look.tideful < 0.02 || !tideOn(l, r))) return;
      wake.night = look.tideful; wake.shift = (kit.cam.x * far) % LOOP; wake.share = far; wake.seed = seed; wake.dimmed = dimmed;
      held.mask = pic;
      stage.draw("wake", WAKE_FS, wake, at, held);
    }
    function standing(stage, pic, fog, light, one, sx) {
      set(one, sx);
      if (!seen()) return;
      stage.sprite(kit.sheet, cells.glow, sx, footAt(one.far) + 6 * one.far, one.w * 1.12, 74 * one.far, 0, shade, 0.62 * (1 - fog[0]));
      stage.layer(pic[one.name], at, fog === FOGS.row ? OPTS.row : fog === FOGS.mid ? OPTS.mid : OPTS.court);
      waking(stage, pic[`${one.name} light`], one.far, one.seed, light);
      //: What its windows throw on the paving before it.
      const spill = look.tideful * tideAt(sx);
      if (spill > 0.02 && one.far > MID) stage.sprite(kit.sheet, cells.glow, sx, footAt(one.far) + 26, one.w * 1.1, 150 * one.far, 0, EMBER, 0.48 * spill, 1);
      if (one.name === "sphere") rings(stage, pic, one, sx);
      if (S.was[2] && pic[`${one.name} then`] && one.far === ROW) {
        old.was = pic[`${one.name} then`]; stage.draw("then", THEN_FS, then, at, old, () => stage.layer(old.was, at, { alpha: S.was[3], own: 0.4 })); }
    }
    //: The water between two rows of the city: what is behind it is paler, most of all near the ground.
    //: Four long banks of it, that go by as the row does. They lie the same way always, so they are one picture (`mist`):
    //: eight soft sprites a frame had filled the view four times over.
    const banks = { mist: null };
    const veil = (stage, pic, far, y, high, a) => {
      at[0] = 0; at[1] = y - high * 0.4; at[2] = kit.size[0]; at[3] = high * 0.8;
      look.veil.tint = look.mist; look.veil.much = a; banks.mist = pic.mist;
      look.veil.along[0] = kit.cam.x * far / MIST % 1; look.veil.along[1] = kit.size[0] / MIST;
      stage.draw("veil", VEIL_FS, look.veil, at, banks);
    };
    const hills = (stage, pic, row, y, high, name, fog, far) => row.each((one, sx) => {
      at[0] = sx; at[1] = y; at[2] = 1700; at[3] = high;
      stage.layer(pic[one.kind], at, fog);
      if (name) waking(stage, pic[`${one.kind} light`], far, one.i * 0.37, 0.8);
    });
    return {
      water(stage, size) {
        water.shift = (kit.cam.x * 0.00006) % 1; water.wide = size[0] / 1000;
        here = stage; stage.low("atlantis", SMALL, surface);
      },
      street(stage, pic, size) {
        GROUND[2] = size[0]; street.shift = ((kit.cam.x % LOOP) + LOOP) % LOOP; street.night = look.tideful; tiles.pave = pic.pave; tiles.seal = pic.seal;
        stage.draw("street", STREET_FS, street, GROUND, tiles, flatStreet);
      },
      standing, shafts, hills, veil,
      lying(stage, pic) {
        way.lies.each((one, sx) => {
          const [w, h] = SIZES[one.pic];
          at[0] = one.flip ? sx + w * one.s / 2 : sx - w * one.s / 2; at[2] = (one.flip ? -w : w) * one.s; at[3] = h * one.s; at[1] = footAt(1)
            + one.y + 16 - at[3];
          stage.sprite(kit.sheet, cells.glow, sx, footAt(1) + one.y + 6, w * one.s, 34, 0, shade, 0.5);
          if (one.pic === "tuft") { SWAY[0] = 22 * (0.7 + 0.3 * Math.sin(kit.t * 0.09)); stage.layer(pic.tuft, at, OPTS.tuft);
            } else stage.layer(pic[one.pic], at, OPTS.near);
        });
      },
      glass(stage, pic) {
        way.near.each((one, sx) => {
          const [w, h] = NEARS[one.pic];
          at[0] = one.flip ? sx + w * one.s : sx; at[2] = (one.flip ? -w : w) * one.s; at[3] = h * one.s; at[1] = 1060 - at[3];
          stage.layer(pic[one.pic], at, one.pic === "nearWeed" ? OPTS.weed : OPTS.glass);
        });
      },
    };
  }
  const WHOLE = [0, 0, 1, 1];
  const SMALL = [420, 260];
  const NONE = {};
  const EMBER = [1, 0.72, 0.36];
  const SWAY = [22, 0.004, 0.62, 1.4];
  const OPTS = {
    sky: { fog: FOGS.sky }, far: { fog: FOGS.far, rim: 0.3 }, mid: { fog: FOGS.mid, rim: 0.4 }, row: { fog: FOGS.row, rim: 0.4 }, court: {
      fog: FOGS.court, rim: 0.4 }, near: { fog: FOGS.near, rim: 0.6 },
    tuft: { fog: FOGS.near, rim: 0.5, sway: SWAY }, weed: { fog: FOGS.glass, dim: 0.62, sway: [70, 0.003, 0.4, 1.4] }, glass: { fog: FOGS.glass, dim: 0.36 },
  };
  const SIZES = { coral0: [760, 330], coral1: [760, 330], coral2: [760, 330], heap: [420, 130], tuft: [460, 150] };
  const NEARS = { nearWeed: NEAR.weed, nearColumn: NEAR.column, nearArch: NEAR.arch };

  function moving(kit, me) {
    const { roll, cells } = kit;
    const { S, way, look } = me;
    const { water, street, standing, shafts, hills, veil, lying, glass } = drawn(kit, me);
    const { life, events } = me;
    const puff = (x, y, n) => { for (let i = 0; i < n && S.bubbles.length < 60; i += 1) S.bubbles.push({ x: x + roll.near(5), y: y + roll.near(8),
      s: roll.of(4, 13), at: kit.t + i * 0.13, p: roll() * 9, v: roll.of(46, 90) }); };
    //: Bound once: a frame makes no function of its own.
    let [stage, pic] = [null, null];
    const midly = (one, sx) => standing(stage, pic, FOGS.mid, 0.6, one, sx);
    const greatly = (one, sx) => standing(stage, pic, FOGS.row, 1, one, sx);
    const courtly = (one, sx) => standing(stage, pic, FOGS.court, 1, one, sx);
    return {
      frame(k, t, dt) {
        const { size } = k;
        [stage, pic] = [k.back, k.pictures];
        tideNow(kit, S);
        events.then(size);
        life.gather(dt);
        water(stage, size);
        hills(stage, pic, way.line, 176, 460, "", OPTS.sky, 0.05);
        events.above(stage, pic, t);
        street(stage, pic, size);
        hills(stage, pic, way.hills, footAt(FAR) - 372, 420, "town", OPTS.far, FAR);
        me.avenue.hall(stage, pic);
        veil(stage, pic, FAR, footAt(FAR) - 40, 420, 0.4);
        shafts(stage, pic, t, false);
        me.avenue.pairs(stage, pic, 0, 3);
        way.mid.each(midly);
        veil(stage, pic, MID, footAt(MID) - 60, 520, 0.28);
        me.avenue.pairs(stage, pic, 3, 5);
        life.lantern(stage, pic, t, life.lanterns[0]);
        me.avenue.pairs(stage, pic, 5, 6);
        life.shoaling(stage, t, false);
        shafts(stage, pic, t, true);
        way.row.each(greatly);
        P.sea.school(kit, look, stage, life.passing[0], t);
        events.falling(stage, t);
        life.shoaling(stage, t, true);
        events.walking(stage, pic, t);
        life.flying(stage, pic);
        way.street.each(courtly);
        life.lantern(stage, pic, t, life.lanterns[1]);
        me.avenue.pairs(stage, pic, 6, 7);
        events.shade(stage);
        lying(stage, pic);
        P.sea.school(kit, look, stage, life.passing[1], t);
        life.rowing(stage, pic, t);
        if (!k.guest) return;
        k.guest.shadow(stage, { alpha: 0.45 * (1 - me.step() / 30), lean: false });
        if (k.guest.walking) life.stirs(k.guest.x - k.cam.x, k.guest.y - 90, 170);
        if (roll() < dt * 0.5) puff(k.guest.x + 12, k.guest.y - 176 * k.guest.size, 1 + Math.floor(roll() * 3));
      },
      fore(k, t, dt) {
        const { front, cam, size, frontSheet: sheet } = k;
        for (let i = S.bubbles.length - 1; i >= 0; i -= 1) {
          const one = S.bubbles[i];
          const age = t - one.at;
          const y = one.y - age * one.v;
          if (y < -20) { S.bubbles.splice(i, 1); continue; }
          if (age > 0) front.sprite(sheet, cells.bubble, one.x - cam.x + Math.sin(age * 3.2 + one.p) * 7, y, one.s * (1 + age * 0.04),
            one.s * (1 + age * 0.04), 0, look.pearl, 0.8);
        }
        for (const one of S.snow) {
          const y = ((one.y + t * 0.006 * one.z) % 1) * 1040 - 20;
          const x = ((((one.x * size[0] + Math.sin(t * 0.3 + one.p) * 26 - cam.x * one.z) % size[0]) + size[0]) % size[0]);
          front.sprite(sheet, cells.glow, x, y, 4.6 * one.z, 4.6 * one.z, 0, look.pearl, 0.36 * one.z);
        }
        life.sparkle(front, sheet, t, dt);
        glass(front, k.pictures);
      },
    };
  }

  screensaverPlaces.atlantis = (kit) => {
    const me = state(kit);
    const { S, way } = me;
    const s = (one) => one.x - kit.cam.x * ROW;
    //: The great building nearest to the middle of the view, for whoever wants to go round it.
    let best = null;
    const nearer = (one) => { if (best === null || Math.abs(s(one) - kit.size[0] / 2) < Math.abs(s(best) - kit.size[0] / 2)) best = one; };
    me.tower = () => { best = null; way.row.each(nearer); return best && s(best); };
    me.roof = () => { me.tower(); return best || { x: kit.cam.x * ROW + kit.size[0] / 2, foot: footAt(ROW), h: 600, w: 700 }; };
    me.wasAt = (x) => { const [a, b, z] = S.was; return z ? ease(0, -130, (x - a) * z) * ease(-130, 0, (x - b) * z) : 0; };
    me.avenue = P.city.avenue.avenue(kit, me, footAt);
    me.life = P.city.life(kit, me);
    me.events = P.city.events(kit, me);
    return Object.assign(ways(kit, me), { life: me.life, events: me.events, paint: () => pictures(kit, me) }, moving(kit, me));
  };
})();
