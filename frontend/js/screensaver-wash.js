// screensaver-wash.js: Watercolour (L-general-4650), a light scene. It is meant to feel like watching paint find its own
// way: one wash after another laid on wet paper, each running out to its own edge and drying darker there, until there
// is a picture nobody planned. It stays a while, then the sheet is changed. No two are the same.
(() => {
  const P = screensaverPaint;
  const { clamp, ease } = P;
  const MOST = 14;
  const NAMES = Array.from({ length: MOST }, (_, i) => i);
  //: x, y, wide, high; then colour, how strong, how wet. `ink` is what each lets through of white, as paint does.
  const WASH_FS = `in vec2 at; out vec4 o; uniform sampler2D noise; uniform float fresh, wideness; uniform vec3 lamp; uniform vec2 shift;
${NAMES.map((i) => `uniform vec4 b${i}, c${i}; uniform vec3 w${i};`).join("\n")}
vec2 warp; float grain;
float foot(float kind, vec2 d){ if (kind < -4.5) return smoothstep(-0.72, -0.68, d.y) * (1.0 - smoothstep(0.76, 0.8, d.y)); if (kind >= 0.0) return 1.0 - kind * smoothstep(-0.95, 0.1, d.y); if (kind > -1.5) return smoothstep(-0.12, 0.0, d.y);
  if (kind > -3.5) return (1.0 - smoothstep(0.0, 0.03, d.y)) * smoothstep(-0.03, 0.03, kind > -2.5 ? d.x : -d.x); return 1.0 - smoothstep(0.0, 0.8, d.y); }
void lay(vec4 b, vec4 ink, vec3 wet, inout vec3 col){ if (ink.a < 0.004) return; vec2 d = (at + warp * (26.0 + 92.0 * wet.x) - b.xy) / b.zw; if (wet.z < -3.5 && wet.z > -4.5) d.x *= 1.0 + 1.1 * clamp(0.3 - d.y, 0.0, 1.3); float r = length(d); if (r > 1.35) return;
  float ragged = (texture(noise, at * 0.0052 + b.xy * 0.01).r - 0.5) * (0.24 + 0.5 * wet.x) + (texture(noise, at * 0.021 + b.yx * 0.01).g - 0.5) * 0.1; r += ragged * (wet.z > 0.0 ? min(1.0, 150.0 / b.w) : 1.0);
  float soft = mix(0.018, 0.34, wet.x); float body = 1.0 - smoothstep(1.0 - soft, 1.0, r); float rim = exp(-pow((r - 0.968) / 0.026, 2.0)) * (1.0 - wet.x) * wet.y;
  float pool = 0.62 + 0.5 * texture(noise, at * 0.0019 + b.xy * 0.003).g; float back = smoothstep(0.55, 0.62, texture(noise, at * 0.0034 - b.xy * 0.002).r) * 0.18;
  float dens = ink.a * (body * (pool - back) * (0.82 + grain * 0.42) + rim * 0.62) * foot(wet.z, d); col *= pow(max(ink.rgb, vec3(0.02)), vec3(dens * 1.35)); }
void main(){ warp = vec2(texture(noise, at * 0.0011 + shift).r, texture(noise, at * 0.0011 + shift + 0.37).g) - 0.5; vec2 lie = mat2(0.86, 0.5, -0.5, 0.86) * at; float tooth = texture(noise, lie * 0.0137).b * 0.6 + texture(noise, at * 0.043).b * 0.4; grain = tooth - 0.5;
  vec3 col = vec3(0.982, 0.968, 0.935);
${NAMES.map((i) => `  lay(b${i}, c${i}, w${i}, col);`).join("\n")}
  col = mix(vec3(0.982, 0.968, 0.935), col, fresh); float slope = texture(noise, lie * 0.0137 + vec2(0.0045, 0.006)).b - texture(noise, lie * 0.0137).b; col *= 1.0 + slope * 0.13;
  vec2 e = abs(at - vec2(wideness * 0.5, 500.0)) / vec2(wideness * 0.5, 500.0); col *= 1.0 - 0.05 * pow(max(e.x, e.y), 6.0); o = vec4(col * lamp, 1.0); }`;

  //: Paints that lie well together, as light let through.
  const BOXES = [
    { sky: [0.52, 0.72, 0.84], far: [0.5, 0.6, 0.72], near: [0.36, 0.48, 0.44], warm: [0.95, 0.66, 0.4], deep: [0.2, 0.28, 0.4] },
    { sky: [0.94, 0.72, 0.58], far: [0.66, 0.56, 0.68], near: [0.42, 0.36, 0.5], warm: [0.96, 0.52, 0.36], deep: [0.26, 0.2, 0.34] },
    { sky: [0.68, 0.82, 0.76], far: [0.54, 0.7, 0.62], near: [0.34, 0.5, 0.36], warm: [0.96, 0.8, 0.42], deep: [0.2, 0.32, 0.26] },
    { sky: [0.8, 0.8, 0.86], far: [0.6, 0.66, 0.74], near: [0.4, 0.46, 0.54], warm: [0.9, 0.42, 0.38], deep: [0.2, 0.22, 0.28] },
  ];
  //: One wash: where, how big, what colour, how strong, how wet (1 runs, 0 keeps its edge), how long it takes to get there.
  const wash = (x, y, w, h, colour, strong, wet, secs = 26) => ({ x, y, w, h, colour, strong, wet, secs, down: 0 });
  //: Ground, or water: from its top edge down past the foot of the sheet, thinner as it goes, as a loaded brush leaves it.
  //: Bands with a foot of their own hung in the air with bare paper under them.
  const band = (x, top, w, colour, strong, wet, down, secs = 30) => ({ ...wash(x, 1090, w, 1090 - top, colour, strong, wet, secs), down });
  //: Cut to a shape: a hull is the lower half of a wash, a sail a quarter of one on either side of the mast, and a tree
  //: comes to a point and goes out into the ground at its foot, and a jar is flat at its mouth and where it stands. Whole ovals were pods and balloons.
  const [HULL, RIGHT, LEFT, TREE, JAR] = [-1, -2, -3, -4, -5];
  const cut = (one, down) => ({ ...one, down });
  const PICTURES = {
    hills(roll, box, w) {
      //: On a phone a hill is as wide as elsewhere, and runs off both sides: narrowed with the screen, it was a spike.
      const broad = Math.max(w, 1200);
      const sun = w * roll.of(0.2, 0.62);
      const near = [band(w * 0.26, 640, broad * 0.7, box.near, 0.66, 0.16, 0.7, 34), band(w * 0.86, 690, broad * 0.66, box.near, 0.76, 0.12, 0.6, 34)];
      const ridge = (x) => Math.min(...near.map((b) => b.y - b.h * Math.sqrt(Math.max(0, 1 - ((x - b.x) / b.w) ** 2))));
      //: A few trees together where the ridge is, with their feet in it.
      const wood = w * roll.of(0.1, 0.9);
      const tree = (i) => { const [x, tall] = [wood + (i - 1.5) * 50 + roll.near(20), roll.of(...(i % 3 ? [84, 120] : [46, 74]))]; return cut(wash(x, ridge(x) + 30 - tall * 0.4, tall * 0.3, tall, box.deep, 0.85, 0.02, 12), TREE); };
      return [wash(w * roll.of(0.3, 0.7), 210, w * 0.72, 330, box.sky, 0.6, 1, 40), wash(sun, 300, 86, 86, box.warm, 0.95, 0.06, 14), wash(sun, 330, 330, 210, box.warm, 0.32, 1, 34),
        ...[0, 1, 2].map((i) => band(w * roll.of(0.05 + i * 0.3, 0.35 + i * 0.3), roll.of(430, 540), broad * roll.of(0.36, 0.5), box.far, 0.6, 0.12 + 0.08 * i, 0.85)),
        ...near, ...[0, 1, 2, 3].map(tree), band(w * 0.5, 850, broad * 1.1, box.deep, 0.62, 0.4, 0.3)];
    },
    poppies(roll, box, w) {
      const heads = Array.from({ length: 4 }, (_, i) => [w * (0.15 + 0.235 * i + roll.near(0.05)), roll.of(...(i % 2 ? [250, 380] : [420, 590])), Math.min(w * 0.12, roll.of(70, 160))]);
      return [wash(w * roll.of(0.3, 0.6), roll.of(320, 520), w * 0.55, 380, box.sky, 0.34, 1, 44), band(w * 0.5, 800, w * 0.95, box.near, 0.5, 0.8, 0.3, 36),
        ...heads.map(([x, y, r]) => wash(x, y, r, r * roll.of(0.72, 0.95), box.warm, roll.of(0.72, 1), roll.of(0.05, 0.3), 24)),
        ...heads.map(([x, y, r]) => wash(x, (y + r * 0.5 + 960) / 2, 7, (960 - y - r * 0.5) / 2, box.near, 0.9, 0.01, 16)), ...heads.map(([x, y, r]) => wash(x, y + r * 0.12, r * 0.26, r * 0.22, box.deep, 0.95, 0.25, 10))];
    },
    sea(roll, box, w) {
      const [at, isle] = [w * roll.of(0.3, 0.7), roll.of(0.02, 0.14)];
      return [wash(w * 0.5, 200, w * 0.7, 330, box.sky, 0.5, 1, 40), wash(w * roll.of(0.1, 0.9), 250, 300, 120, box.far, 0.42, 1, 30), band(w * 0.5, 520, w * 1.7, box.far, 0.62, 0.1, 0.8), band(w * 0.4, 630, w * 1.3, box.near, 0.5, 0.22, 0.75, 32), band(w * 0.62, 750, w * 1.4, box.near, 0.6, 0.3, 0.6, 32), band(w * 0.5, 890, w * 1.5, box.deep, 0.56, 0.5, 0.3),
        cut(wash(at + 4, 566, 84, 214, box.warm, 0.95, 0.02, 14), RIGHT), cut(wash(at - 6, 566, 60, 168, box.warm, 0.6, 0.02, 14), LEFT), cut(wash(at + 6, 572, 104, 38, box.deep, 0.95, 0.02, 12), HULL), wash(at + 24, 700, 60, 84, box.warm, 0.34, 0.7, 24), cut(wash(w * (at > w / 2 ? isle : 1 - isle), 540, 230, 74, box.far, 0.6, 0.08, 22), TREE)];
    },
    still(roll, box, w) {
      const at = w * roll.of(0.4, 0.58);
      //: A bunch in a jar: each stalk goes from under its head to just inside the mouth.
      const heads = [-1.5, -0.5, 0.5, 1.5].map((i) => [at + i * 58 + roll.near(8), 300 + Math.abs(i) * 56 + roll.near(34), roll.of(50, 70), i]);
      return [wash(at, 520, w * 0.42, 420, box.sky, 0.36, 1, 44), band(w * 0.5, 800, w * 0.95, box.far, 0.5, 0.5, 0.4, 36),
        ...heads.map(([x, y, r]) => wash(x, (y + r * 0.7 + 606) / 2, 7, (606 - y - r * 0.7) / 2, box.near, 0.9, 0.02, 16)),
        wash(at + 26, 838, 200, 20, box.deep, 0.42, 0.5, 20), cut(wash(at, 698, 142, 172, box.far, 0.85, 0.03, 28), JAR),
        ...heads.map(([x, y, r, i]) => wash(x, y, r, r * roll.of(0.8, 1), Math.abs(i) > 1 ? P.mix(box.warm, box.far, 0.4) : box.warm, 0.95, roll.of(0.03, 0.12), 22)),
        wash(at + Math.min(230, w * 0.32), 806, 40, 36, box.warm, 0.9, 0.03, 18), wash(at + Math.min(290, w * 0.4), 814, 34, 30, box.near, 0.8, 0.03, 18)];
    },
  };

  //: Without a graphics card's shader: each wash an edge of its own, soft where it ran, a darker rim where it dried.
  function flat(ctx, k, values) {
    ctx.fillStyle = "#faf7ee";
    ctx.fillRect(0, 0, k.size[0], 1000);
    ctx.globalCompositeOperation = "multiply";
    for (const i of NAMES) {
      const [[x, y, w, h], c, [wet, dry, down]] = [values[`b${i}`], values[`c${i}`], values[`w${i}`]];
      const strong = clamp(c[3] * values.fresh);
      if (strong < 0.01) continue;
      const paint = (a) => P.css(c.slice(0, 3).map((v) => 255 * v), clamp(a));
      const edge = (r) => {
        ctx.beginPath();
        for (let n = 0; n <= 72; n += 1) {
          const a = (n / 72) * P.TAU;
          const out = r * (1 + (0.03 + 0.07 * wet) * (Math.sin(a * 3 + x) + 0.6 * Math.sin(a * 7 + y) + 0.4 * Math.sin(a * 13 + x * 2)));
          ctx.lineTo(Math.cos(a) * out, Math.sin(a) * out);
        }
      };
      ctx.save();
      ctx.translate(x, y);
      ctx.scale(w, h);
      if (down < 0) {
        ctx.beginPath();
        ctx.rect(...(down === HULL ? [-2, 0, 4, 2] : down === RIGHT ? [0, -2, 2, 2] : down === LEFT ? [-2, -2, 2, 2] : down === JAR ? [-2, -0.7, 4, 1.48] : [-2, -2, 4, 2.4]));
        ctx.clip();
      }
      const pool = down > 0 ? ctx.createLinearGradient(0, -1, 0, 0.1) : ctx.createRadialGradient(-0.2, -0.15, 0, 0, 0, 1.15);
      pool.addColorStop(0, paint(strong * (down > 0 ? 0.8 * (1 - wet) : 0.62)));
      pool.addColorStop(down > 0 ? 0.05 + 0.3 * wet : clamp(0.94 - wet * 0.7), paint(strong * 0.8));
      pool.addColorStop(1, paint(strong * (down > 0 ? 0.8 * (1 - down) : wet > 0.5 ? 0 : 0.86 - wet)));
      ctx.fillStyle = pool;
      edge(1);
      ctx.fill();
      ctx.lineWidth = 5 / Math.max(w, h);
      ctx.strokeStyle = paint(strong * 0.4 * dry * (1 - wet));
      ctx.stroke();
      ctx.restore();
    }
    if (values.lamp[0] < 1) { ctx.fillStyle = P.css(values.lamp.map((v) => 255 * v)); ctx.fillRect(0, 0, k.size[0], 1000); }
    ctx.globalCompositeOperation = "source-over";
  }

  screensaverPlaces.wash = (kit) => {
    const { roll } = kit;
    //: In a dark room the sheet lies under a low lamp: white paper there was the brightest thing in it.
    const lamp = !kit.run.behind && document.documentElement.dataset.mode === "dark" ? [0.76, 0.71, 0.66] : [1, 1, 1];
    const S = { last: "", all: [], at: -999, still: 0 };
    function fresh(t) {
      const kinds = Object.keys(PICTURES).filter((name) => name !== S.last);
      S.last = roll.pick(kinds);
      S.all = PICTURES[S.last](roll, roll.pick(BOXES), kit.size[0]).slice(0, MOST);
      let due = 1.5;
      S.all.forEach((one) => { one.secs *= 0.7; one.at = due; due += one.secs * roll.of(0.2, 0.36); });
      //: The first sheet is one somebody has been at for a while: an empty one says nothing.
      Object.assign(S, { at: S.at < 0 ? t - due * 0.96 : t, still: due + roll.of(60, 110), shift: [roll() * 9, roll() * 9] });
    }
    return {
      world: false, line: 700, S, wide: 0, ink: "dark",
      camera: () => {},
      light: () => ({ amb: [1, 1, 1], key: [0, 0, 0], air: [1, 1, 1], rim: [0, 1, 0], rimC: [0, 0, 0], season: [0, 0, 0, 0] }),
      paint: () => [],
      frame(k, t) {
        //: Paint is slow: twelve pictures a second are plenty, and the rest of the machine's time is left alone.
        k.pace.gap = Math.max(k.pace.gap, 80);
        if (k.run.quiet && !S.all.length) { fresh(t); S.at = t - S.still + 4; }
        if (t - S.at > S.still + 14) fresh(t);
        const age = t - S.at;
        const values = { fresh: ease(S.still + 13, S.still, age), wideness: k.size[0], shift: S.shift, lamp };
        for (const i of NAMES) {
          const one = S.all[i];
          const go = one ? clamp((age - one.at) / one.secs) : 0;
          const big = 0.24 + 0.76 * (1 - (1 - go) ** 2.6);
          values[`b${i}`] = one ? [one.x, one.y, Math.max(3, one.w * big), Math.max(3, one.h * big)] : [0, 0, 1, 1];
          values[`c${i}`] = one ? [...one.colour, one.strong * ease(0, 0.12, go) * (1.24 - 0.24 * go)] : [1, 1, 1, 0];
          values[`w${i}`] = one ? [one.wet, ease(0.3, 1, go), one.down] : [0, 0, 0];
        }
        k.back.draw("wash", WASH_FS, values, undefined, {}, (ctx) => flat(ctx, k, values));
      },
    };
  };
})();
