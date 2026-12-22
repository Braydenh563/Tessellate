// screensaver-relief.js: Pale tiles (L-general-4650), a light scene. It is meant to feel like morning light moving over
// plaster: a wall of raised tiles, some higher than others and slowly breathing, whose shadows go round with the light;
// every so often a wave passes and the wall is laid another way.
(() => {
  const P = screensaverPaint;
  const { ease } = P;
  const KINDS = 6;
  const RELIEF_FS = `in vec2 at; out vec4 o; uniform sampler2D noise; uniform float time, wave, strong; uniform int from, to; uniform vec2 origin, shift; uniform vec3 sun, light, shade, glaze;
${screensaverTilings}
float rise(float d, float k, float n){ float up = 0.34 + 0.66 * (0.5 + 0.5 * sin(time * (0.05 + n * 0.09) + n * 40.0 + k * 2.1)); return up * smoothstep(0.012, 0.06, d) * (0.8 + 0.2 * smoothstep(0.0, 0.42, d)) ; }
float high(vec2 p, float turned){ float low = abs(turned * 2.0 - 1.0); vec3 t = tiling(turned > 0.5 ? to : from, p); return rise(t.x, t.y, t.z) * low * low; }
void main(){ vec2 p = at / 150.0 + shift; float far = length(p - origin); float turned = clamp((wave - far) * 0.55, 0.0, 1.0); turned = turned * turned * (3.0 - 2.0 * turned);
  float h = high(p, turned); float e = 0.02; vec2 slope = vec2(high(p + vec2(e, 0.0), turned) - h, high(p + vec2(0.0, e), turned) - h) / e * 0.11;
  vec3 n = normalize(vec3(-slope, 1.0)); float lit = max(dot(n, sun), 0.0); float dark = 0.0; vec2 way = -sun.xy / sun.z * 0.11;
  for (int i = 1; i < 6; i++) { float s = float(i) / 5.0; dark = max(dark, smoothstep(0.0, 0.2, high(p - way * s * 2.4, turned) - h - s)); }
  vec3 t = tiling(turned > 0.5 ? to : from, p); vec3 col = mix(vec3(0.955, 0.94, 0.915), glaze, step(0.8, t.z) * 0.75); col *= 0.97 + 0.045 * t.z; float g = texture(noise, at * 0.011).b * 0.6 + texture(noise, at * 0.0027).r * 0.4; col *= 0.965 + 0.06 * g;
  // A tall window's light on the wall, slanted and slow, with a branch outside it: what makes it morning and not wallpaper.
  vec2 r = vec2(dot(at, vec2(0.9, 0.44)), dot(at, vec2(-0.34, 0.94))); vec2 w = vec2(mod(r.x + time * 2.2, 1240.0) - 620.0, r.y - 330.0 + 60.0 * sin(time * 0.013));
  float soft = 26.0; float win = (1.0 - smoothstep(410.0 - soft, 410.0 + soft, abs(w.x))) * (1.0 - smoothstep(390.0 - soft, 390.0 + soft, abs(w.y)));
  vec2 bar = abs(mod(w + vec2(136.0, 130.0), vec2(273.0, 260.0)) - vec2(136.5, 130.0)); win *= smoothstep(2.0, 20.0, 136.5 - bar.x) * smoothstep(2.0, 20.0, 130.0 - bar.y);
  vec2 blow = vec2(sin(time * 0.31), cos(time * 0.23)) * 0.012; float leaf = texture(noise, at * vec2(0.0021, 0.0013) + blow).r * 0.6 + texture(noise, at * vec2(0.0062, 0.0041) + blow * 2.3).g * 0.4;
  float pane = mix(1.0 - strong, 1.0 + 0.2 * strong, win * mix(1.0, smoothstep(0.4, 0.56, leaf), smoothstep(-260.0, 330.0, w.x) * 0.8));
  float open = clamp(0.62 + 0.38 * h + 4.0 * min(t.x, 0.06), 0.0, 1.0); vec3 c = col * (shade * open + light * lit * (1.0 - 0.86 * dark) * pane); o = vec4(c, 1.0); }`;

  screensaverPlaces.relief = (kit) => {
    const { roll } = kit;
    const S = { from: 1 + Math.floor(roll() * (KINDS - 1)), wave: -1, next: roll.of(16, 34), origin: [3, 3], turn: roll() * P.TAU };
    S.to = (S.from + 1 + Math.floor(roll() * (KINDS - 1))) % KINDS;
    const glaze = kit.tint(roll.pick([[196, 160, 128], [150, 172, 160], [168, 176, 196], [214, 178, 142]])).map((v) => 0.35 + v / 255 * 0.62);
    return {
      world: false, line: 700, S, wide: 0, ink: "dark",
      camera: () => {},
      light: () => ({ amb: [1, 1, 1], key: [0, 0, 0], air: [1, 1, 1], rim: [0, 1, 0], rimC: [0, 0, 0], season: [0, 0, 0, 0] }),
      paint: () => [],
      frame(k, t, dt) {
        if (S.wave > -1 || t > S.next) S.wave = Math.max(S.wave, -0.99) + dt * 0.42;
        const drift = [t * 0.011, t * 0.004 + Math.sin(t * 0.013) * 0.3];
        if (S.wave > 17) {
          Object.assign(S, { from: S.to, wave: -1, next: t + roll.of(40, 90), origin: [drift[0] + roll.of(1, k.size[0] / 150 - 1), drift[1] + roll.of(1, 5)] });
          S.to = (S.from + 1 + Math.floor(roll() * (KINDS - 1))) % KINDS;
        }
        //: The light goes round once in about seven minutes, lower and warmer at its ends.
        const a = S.turn + t * 0.015;
        const low = 0.5 + 0.5 * Math.sin(t * 0.021 + S.turn);
        const flat = 0.66 + 0.24 * low;
        const sun = [Math.cos(a) * flat, Math.sin(a) * flat, Math.sqrt(1 - flat * flat)];
        const warm = P.mix([1.02, 1.0, 0.96], [1.08, 0.94, 0.8], ease(0.5, 1, low));
        k.back.draw("relief", RELIEF_FS, { wave: S.wave, strong: 0.6, from: S.from, to: S.to, origin: S.origin, shift: drift, sun, light: warm.map((v) => v * 0.47 / Math.max(0.42, sun[2])), shade: P.mix([0.52, 0.52, 0.56], [0.53, 0.5, 0.53], low), glaze }, undefined, {}, (ctx) => {
          ctx.fillStyle = "#cfcac0";
          ctx.fillRect(0, 0, k.size[0], 1000);
          for (let y = 0; y < 1000; y += 100) for (let x = 0; x < k.size[0]; x += 100) { ctx.fillStyle = `rgba(80,72,70,0.3)`; ctx.fillRect(x + 8 - sun[0] * 12, y + 8 - sun[1] * 12, 88, 88); ctx.fillStyle = (x + y) % 300 ? "#f0ece3" : P.css(glaze.map((v) => v * 255)); ctx.fillRect(x + 6, y + 6, 88, 88); }
        });
      },
    };
  };
})();
