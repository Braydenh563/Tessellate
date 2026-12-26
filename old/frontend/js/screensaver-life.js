// screensaver-life.js: what lives and falls in the screensaver's places (L-general-4650): birds that turn as one, leaves,
// fireflies, butterflies, rain and the rings it makes, snow, stars and what falls from them. A place asks for the ones it
// has; each keeps its own time, so nothing in a scene comes round together.
(() => {
  const { TAU, clamp, ease, mix } = screensaverPaint;
  const list = (n, make) => Array.from({ length: n }, (_, i) => make(i));
  const around = (v, span) => ((v % span) + span) % span;
  //: Something that is now and then: `draw(k, own)` with k 0 to 1 while it lasts, then nothing for `gap` seconds.
  function sometimes(kit, { gap, lasts, when = () => true, start = () => ({}) }) {
    const roll = kit.roll;
    let [next, from, long, own] = [kit.t + roll.of(gap[0] * 0.3, gap[1]), 0, 0, null];
    return {
      get on() { return Boolean(own); },
      soon() { next = kit.t; },
      draw(paint) {
        const t = kit.t;
        if (!own && t >= next) {
          if (!when(kit)) return void (next = t + 6);
          [own, from, long] = [start(kit), t, roll.of(...lasts)];
        }
        if (!own) return;
        const k = (t - from) / long;
        if (k >= 1) {
          own = null;
          next = t + roll.of(...gap);
        } else paint(k, own);
      },
    };
  }

  //: Tongues of flame: noise that rises quicker the higher it gets, inside a shape that narrows.
  const FLAME_FS = `in vec2 uv; out vec4 o; uniform sampler2D noise; uniform float time, seed;
void main(){ vec2 q = vec2(uv.x * 2.0 - 1.0, 1.0 - uv.y);
  float n = texture(noise, vec2(q.x * 0.13 + seed, q.y * 0.17 - time * 0.33)).r * 0.6 + texture(noise, vec2(q.x * 0.3 - seed, q.y * 0.36 - time * 0.62)).g * 0.4;
  n = smoothstep(0.3, 0.7, n) - 0.5;
  float wide = mix(0.66, 0.1, pow(q.y, 0.75)) * smoothstep(-0.05, 0.16, q.y);
  float f = 1.0 - abs(q.x + n * q.y * 0.9) / wide + n * 1.5 * q.y - q.y * 0.35;
  f = smoothstep(0.0, 0.8, f) * smoothstep(1.0, 0.7, q.y);
  vec3 c = mix(vec3(0.62, 0.1, 0.02), vec3(1.0, 0.46, 0.1), smoothstep(0.0, 0.5, f));
  c = mix(c, vec3(1.0, 0.86, 0.52), smoothstep(0.55, 1.0, f) * (1.0 - q.y * 0.6));
  o = vec4(c * f, f * 0.45); }`;

  const life = {
    list,
    sometimes,
    //: Layered stars: many faint, few bright, each its own beat; they stand still but for the sky's slow turn.
    stars(kit, n = 420, { line = 560, turn = 0.0016 } = {}) {
      const { roll } = kit;
      const reach = Math.hypot(kit.size[0], line) * 0.75;
      const all = list(n, (i) => ({ a: roll() * TAU, d: Math.sqrt(roll()) * reach * 1.5, s: i < n * 0.045 ? roll.of(13, 26) : i < n * 0.3 ? roll.of(5.5, 9) : roll.of(3, 5.4), b: roll.of(0.5, 1.3), p: roll() * 50, w: roll.of(0.4, 2.2), c: roll.pick([[1, 0.93, 0.82], [0.86, 0.92, 1], [1, 1, 1], [1, 0.86, 0.72]]) }));
      return (stage, bright, view = kit.size) => {
        if (bright < 0.02) return;
        const [cx, cy] = [view[0] * 0.62, line * 0.16];
        for (const one of all) {
          const a = one.a + kit.t * turn;
          const [x, y] = [cx + Math.cos(a) * one.d, cy + Math.sin(a) * one.d];
          if (y > line || y < -10 || x < -10 || x > view[0] + 10) continue;
          const beat = 0.78 + 0.22 * Math.sin(kit.t * one.w + one.p);
          stage.sprite(kit.sheet, one.s > 9 ? kit.cells.star : kit.cells.glow, x, y, one.s, one.s, 0, one.c, one.b * beat * bright * (1 - ease(0.72, 1, y / line)), 1);
        }
      };
    },
    //: A meteor now and then; `onstart` tells the place, whose companion looks up.
    meteors(kit, { gap = [16, 70], line = 460, onstart } = {}) {
      const { roll } = kit;
      const own = sometimes(kit, { gap, lasts: [0.7, 1.5], when: () => (kit.world?.stars ?? 1) > 0.45, start: () => {
        const one = { x: roll.of(0.1, 0.9) * kit.size[0], y: roll.of(0.05, 0.45) * line, a: roll.of(0.25, 0.6) + (roll() < 0.4 ? Math.PI - 0.85 : 0), far: roll.of(260, 620), big: roll.of(0.6, 1.3) };
        onstart?.(one);
        return one;
      } });
      return (stage) => own.draw((k, one) => {
        const go = 1 - (1 - k) ** 1.6;
        const [x, y] = [one.x + Math.cos(one.a) * one.far * go, one.y + Math.sin(one.a) * one.far * go];
        stage.sprite(kit.sheet, kit.cells.tail, x, y, 190 * one.big, 7 * one.big, one.a, [0.95, 0.97, 1], Math.sin(k * Math.PI) ** 0.6, 1);
      });
    },
    //: Birds as one flock, each a little after its neighbour; or a skein, in a line.
    flock(kit, { n = 13, high = [120, 330], gap = [40, 130], when, tint = [0.16, 0.17, 0.22], size = 17, skein = false } = {}) {
      const { roll } = kit;
      const own = sometimes(kit, { gap, lasts: [34, 60], when, start: () => ({ way: roll() < 0.5 ? 1 : -1, cam: kit.cam.x, y: roll.of(...high), sway: roll.of(20, 70), birds: list(n, (i) => (skein ? { x: -Math.abs(i - n / 2) * 30, y: (i - n / 2) * 11, p: i * 0.7, s: 1 } : { x: roll.near(150), y: roll.near(55), p: roll() * TAU, s: roll.of(0.7, 1.15) })) }) });
      return (stage) => own.draw((k, one) => {
        const w = kit.size[0];
        const head = (one.way > 0 ? -260 + k * (w + 620) : w + 260 - k * (w + 620)) - (kit.cam.x - one.cam) * 0.1;
        for (const b of one.birds) {
          const x = head + b.x * one.way + Math.sin(kit.t * 0.3 + b.p) * 22;
          const y = one.y + b.y + Math.sin(k * 7 + b.x * 0.004) * one.sway + Math.sin(kit.t * 0.5 + b.p * 2) * 9;
          const beat = Math.sin(kit.t * 6.5 * (skein ? 0.6 : 1) + b.p);
          const glide = !skein && Math.sin(kit.t * 0.4 + b.p) > 0.55;
          const cell = glide ? kit.cells.bird1 : beat > 0.35 ? kit.cells.bird0 : beat > -0.35 ? kit.cells.bird1 : kit.cells.bird2;
          stage.sprite(kit.sheet, cell, x, y, size * b.s, size * b.s, one.way * 0.08, mix(tint, kit.world?.light.air || tint, 0.25), 0.9);
        }
      });
    },
    //: Things in the air near the ground: fireflies by night, seeds and midges in the light by day. `wrap`: one that goes
    //: out at one side of the view comes in at the other, on a way that has no end.
    fireflies(kit, n, { x = [0, 1600], y = [640, 900], tint = [1, 0.86, 0.36], wrap = false } = {}) {
      const { roll } = kit;
      const all = list(n, () => ({ x: roll.of(...x), y: roll.of(...y), p: roll() * 90, r: roll.of(20, 90), w: roll.of(0.12, 0.4), b: roll.of(0.5, 1.4) }));
      all.at = (one, t = kit.t) => [one.x + Math.sin(t * one.w + one.p) * one.r + Math.sin(t * one.w * 2.7 + one.p * 3) * one.r * 0.3, one.y + Math.cos(t * one.w * 0.83 + one.p) * one.r * 0.45];
      all.draw = (stage, bright, sheet = kit.sheet, far = 1) => {
        if (bright < 0.03) return;
        for (const one of all) {
          const [wx, sy] = all.at(one);
          const sx = wrap ? around(wx - kit.cam.x * far, kit.size[0] + 160) - 80 : wx - kit.cam.x * far;
          const lit = ease(0.1, 0.75, Math.sin(kit.t * one.b + one.p * 5)) * bright;
          if (lit < 0.02 || sx < -20 || sx > kit.size[0] + 20) continue;
          stage.sprite(sheet, kit.cells.glow, sx, sy, 44, 44, 0, tint, lit * 0.3, 1);
          stage.sprite(sheet, kit.cells.glow, sx, sy, 8, 8, 0, [1, 0.96, 0.7], lit, 1);
        }
      };
      return all;
    },
    //: Butterflies that go from flower to flower: `spots` lists them, or gives the ones about here on a way that goes on.
    butterflies(kit, spots, n = 4, kinds = ["fly", "blue"]) {
      const { roll } = kit;
      const flower = () => { const have = typeof spots === "function" ? spots() : spots; return have.length ? roll.pick(have) : [kit.cam.x - 900, 860]; };
      const all = list(n, (i) => ({ kind: kinds[i % kinds.length], from: flower(), to: flower(), at: kit.t - roll() * 12, long: roll.of(6, 12), rest: roll.of(2, 9), p: roll() * 9 }));
      return (stage, there, sheet = kit.sheet) => {
        if (there < 0.03) return;
        for (const one of all) {
          let k = (kit.t - one.at) / one.long;
          if (k > 1 + one.rest / one.long) {
            Object.assign(one, { from: Math.abs(one.to[0] - kit.cam.x - 800) > 2600 ? [kit.cam.x + (roll() < 0.5 ? -700 : kit.size[0] + 700), 860] : one.to, to: flower(), at: kit.t, long: roll.of(5, 13), rest: roll.of(2, 12) });
            k = 0;
          }
          const fly = clamp(k);
          const e = ease(0, 1, fly);
          const air = Math.sin(fly * Math.PI);
          const x = mix(one.from[0], one.to[0], e) + Math.sin(kit.t * 2.3 + one.p) * 26 * air - kit.cam.x;
          const y = mix(one.from[1], one.to[1], e) - air * 80 + Math.sin(kit.t * 3.7 + one.p) * 14 * air;
          const beat = air > 0.02 ? Math.sin(kit.t * 17 + one.p) > 0 : Math.sin(kit.t * 1.7 + one.p) > 0.2;
          stage.sprite(sheet, kit.cells[`${one.kind}${beat ? 0 : 1}`], x, y, 21, 21, Math.sin(kit.t * 1.3 + one.p) * 0.5, kit.world.lit([1.25, 1.25, 1.25], 0.6), there);
        }
      };
    },
    //: Leaves (or petals, in spring) let go of a tree one by one and rock down to `ground`. `x` may be asked for each time:
    //: `[from, to]` under a tree that is in the view now, or nothing.
    falling(kit, n, { x = [0, 1600], y = [200, 500], ground = 900, tints, cell = "leaf", size = [9, 16] }) {
      const { roll } = kit;
      const place = () => { const at = typeof x === "function" ? x() : x; return at ? roll.of(...at) : null; };
      const fresh = (one, high) => Object.assign(one, { x: place(), y: high ? roll.of(...y) : roll.of(y[0], ground), p: roll() * 9, s: roll.of(...size), v: roll.of(26, 52), tint: roll.pick(tints), off: roll() });
      const all = list(n, () => fresh({}, false));
      return (stage, there, sheet = kit.sheet, dt = 0) => {
        if (there < 0.02) return;
        for (const one of all) {
          one.y += one.v * dt;
          one.x += (kit.world.gust * 46 + Math.sin(kit.t * 1.5 + one.p) * 30) * dt;
          if (one.y > ground) fresh(one, true);
          if (one.off > there || one.x === null) continue;
          const turn = Math.sin(kit.t * 1.6 + one.p) * 1.1 + one.p;
          stage.sprite(sheet, kit.cells[cell], one.x - kit.cam.x, one.y, one.s * (0.35 + 0.65 * Math.abs(Math.cos(kit.t * 1.9 + one.p))), one.s, turn, kit.world.lit(one.tint, 0.8), 0.95);
        }
      };
    },
    //: Rain or snow over the whole view, near drops bigger and quicker than far ones.
    fall(kit, n = 260) {
      const { roll } = kit;
      const all = list(n, () => ({ x: roll(), y: roll(), z: roll() ** 1.6, p: roll() * 9 }));
      return (stage, sheet = kit.sheet) => {
        const { rain, snow, gust } = kit.world;
        const [w, h] = kit.size;
        const drops = Math.round(n * clamp(rain * 1.3));
        const tint = kit.world.lit([0.95, 1, 1.08], 0.5).map((v) => v + 0.12);
        const lean = 0.06 + gust * 0.12;
        for (let i = 0; i < drops; i += 1) {
          const one = all[i];
          const y = ((one.y + kit.t * (0.9 + one.z * 1.1)) % 1) * (h + 120) - 60;
          const x = ((((one.x * w * 1.3 - y * lean - kit.cam.x * (0.6 + one.z * 0.8)) % (w * 1.2)) + w * 1.2) % (w * 1.2)) - w * 0.1;
          stage.sprite(sheet, kit.cells.streak, x, y, 2.6 + one.z * 4, 34 + one.z * 60, lean, tint, 0.16 + one.z * 0.3);
        }
        const flakes = Math.round(n * clamp(snow * 1.5));
        const pale = kit.world.lit([1.15, 1.17, 1.22], 0.6).map((v) => v + 0.08);
        for (let i = 0; i < flakes; i += 1) {
          const one = all[i];
          const y = ((one.y + kit.t * (0.035 + one.z * 0.06)) % 1) * (h + 60) - 30;
          const x = ((((one.x * w * 1.3 + Math.sin(kit.t * 0.7 + one.p) * 26 + kit.t * gust * 22 - kit.cam.x * (0.5 + one.z * 0.8)) % (w * 1.2)) + w * 1.2) % (w * 1.2)) - w * 0.1;
          const s = 3.5 + one.z * 11;
          stage.sprite(sheet, one.z > 0.55 ? kit.cells.flake : kit.cells.glow, x, y, s, s, kit.t * 0.4 + one.p, pale, 0.55 + one.z * 0.4);
        }
      };
    },
    //: Rings on water: the rain's many small ones, and the ones something made.
    //: `share(y)` is how much of the camera's way the water at a height on the screen goes by.
    rings(kit, share = () => 1) {
      const own = [];
      return {
        add: (x, y, power = 1, wide = 170) => own.push({ x: x - kit.cam.x, cam: kit.cam.x, y, at: kit.t, power, wide }) > 14 && own.shift(),
        now() {
          while (own.length && kit.t - own[0].at > 7) own.shift();
          return own.slice(-8).map((one) => {
            const k = (kit.t - one.at) / 7;
            return [one.x - (kit.cam.x - one.cam) * share(one.y), one.y, 6 + one.wide * (1 - (1 - k) ** 1.7), one.power * (1 - k) ** 1.5];
          });
        },
        rain(stage, amount, top, foot) {
          const n = Math.round(amount * 80);
          for (let i = 0; i < n; i += 1) {
            const beat = (kit.t * 1.4 + i * 0.618) % 1;
            const turn = Math.floor(kit.t * 1.4 + i * 0.618);
            const h = (k) => (Math.sin((i * 12.9898 + turn * 78.233) * k) * 43758.5453 % 1 + 1) % 1;
            const d = h(1.3) ** 0.7;
            const s = (7 + 34 * d) * (0.2 + beat);
            const y = mix(top, foot, d);
            const wide = kit.size[0] + 60;
            stage.sprite(kit.sheet, kit.cells.ring, around(h(0.7) * wide - kit.cam.x * share(y), wide) - 30, y, s, s * 0.34, 0, kit.world.lit([1.1, 1.15, 1.2]), 0.4 * (1 - beat));
          }
        },
      };
    },
    //: The moon of the hour, and its picture for the list of a scene's.
    moon(kit, stage, strong = kit.world.night) {
      const { moon, cloud } = kit.world;
      if (moon.up > -0.1) stage.copy(kit.pictures.moon, [moon.x - 36, moon.y - 36, 72, 72], { tone: [1, 1, 1, clamp(1 - cloud * 0.8) * clamp(strong)] });
    },
    moonly: (kit) => ["moon", 144, 144, (c) => c.drawImage(kit.world.moonPicture(), 0, 0, 144, 144)],
    //: Mist in long low banks, one behind another.
    mist(kit, n = 9, { y = [520, 640], tall = 90, far = 0.4 } = {}) {
      const { roll } = kit;
      const all = list(n, () => ({ x: roll() * 2600, y: roll.of(...y), w: roll.of(500, 1100), h: tall * roll.of(0.6, 1.4), v: roll.of(3, 9), p: roll() * 9 }));
      return (stage, amount, sheet = kit.sheet) => {
        if (amount < 0.02) return;
        const tint = mix(kit.world.light.air, [1, 1, 1], 0.12);
        for (const one of all) {
          const span = kit.size[0] + 2200;
          const x = ((((one.x + kit.t * one.v * (0.4 + kit.world.wind) - kit.cam.x * far) % span) + span) % span) - 1100;
          stage.sprite(sheet, kit.cells.puff, x, one.y + Math.sin(kit.t * 0.05 + one.p) * 8, one.w, one.h, 0, tint, amount * (0.34 + 0.1 * Math.sin(kit.t * 0.07 + one.p)));
        }
      };
    },
    //: Smoke from a chimney or a fire: puffs that grow, lean with the wind and thin out.
    smoke(kit, stage, x, y, { n = 9, tall = 130, size = 34, alpha = 0.3, tint = [0.8, 0.8, 0.84], sheet = kit.sheet } = {}) {
      for (let i = 0; i < n; i += 1) {
        const k = (kit.t * 0.055 + i / n) % 1;
        const lean = k * k * (30 + 90 * kit.world.gust) + Math.sin(kit.t * 0.5 + k * 6 + i) * 6 * k;
        stage.sprite(sheet, kit.cells.puff, x + lean, y - k * tall, size * (0.25 + k * 1.5), size * (0.25 + k * 1.2), k * 2 + i, kit.world.lit(tint, 0.7), alpha * Math.sin(Math.min(1, k * 4) * Math.PI / 2) * (1 - k));
      }
    },
    //: A flame of a few tongues and its light, never the same twice.
    flame(kit, stage, x, y, s = 1, sheet = kit.sheet, seed = 0.31) {
      const beat = 0.85 + 0.15 * Math.sin(kit.t * 9.1) * Math.sin(kit.t * 5.3 + 1);
      stage.sprite(sheet, kit.cells.glow, x, y - 10 * s, 250 * s, 190 * s, 0, [1, 0.5, 0.16], 0.3 * beat, 1);
      const wide = 96 * s;
      stage.draw("flame", FLAME_FS, { seed }, [x - wide / 2, y - 118 * s, wide, 124 * s], {}, () => {
        for (let i = 0; i < 9; i += 1) {
          const k = (kit.t * (0.9 + i * 0.07) + i * 0.37) % 1;
          const w = 1 - k;
          stage.sprite(sheet, kit.cells.glow, x + Math.sin(kit.t * 4 + i * 2) * 7 * s * k + (i % 3 - 1) * 9 * s * w, y - k * 64 * s, 30 * s * w + 5, 50 * s * w + 8, 0, mix([1, 0.8, 0.36], [1, 0.32, 0.08], k), 0.75 * w * beat, 0.9);
        }
      });
      return beat;
    },
  };
  screensaverPaint.life = life;
})();
