// screensaver-stage.js: what the screensaver's places are drawn with (L-general-4650). A stage is one canvas and the
// few things a scene asks of it: a sky, painted layers lit by the hour, small sprites in one batch, water that gives
// back what stands over it, a picture of its own. Two of them answer to the same calls: WebGL2, where the light, the
// season, the snow and the wind are worked out for every pixel, and Canvas 2D for a machine without it
// (screensaver-stage-2d.js), where each layer is lit once and again when the light has moved on.
//
// The scene is measured in units: the view is always 1000 high and as wide as the window's shape makes it, y goes down.
(() => {
  const WHOLE = new Set(["lamps", "ringN", "from", "to"]); // the uniforms that are counts, not measures
  const HEAD = "#version 300 es\nprecision highp float;\n";
  const QUAD_VS = `${HEAD}in vec2 p; out vec2 uv; out vec2 at; uniform vec4 box; uniform vec2 view; uniform vec4 cut; uniform float flip, skew;
void main(){ uv = mix(cut.xy, cut.zw, vec2(p.x, mix(p.y, 1.0 - p.y, flip))); at = box.xy + p * box.zw + vec2(skew * p.y, 0.0);
  gl_Position = vec4(at.x / view.x * 2.0 - 1.0, 1.0 - at.y / view.y * 2.0, 0.0, 1.0); }`;

  //: A painted layer in the light of the hour. Its colours are those of a plain grey day; the light, the season (green
  //: things turn), snow on every edge that faces up, the far air and up to four lamps are put on here.
  const LAYER_FS = `${HEAD}in vec2 uv; in vec2 at; out vec4 o;
uniform sampler2D t, noise; uniform vec2 px; uniform vec3 amb, key, air, rimC; uniform vec4 fog; uniform vec3 rim;
uniform vec4 sway; uniform vec4 season; uniform vec4 lp[4]; uniform vec3 lc[4]; uniform int lamps; uniform vec4 look; uniform vec3 ripple; uniform float time;
void main(){
  vec2 q = uv; float up = 1.0 - uv.y;
  if (sway.x != 0.0) { float h = pow(sway.w < 0.0 ? uv.y : up, abs(sway.w)); q.x += sway.x * h * (sin(time * sway.z + at.x * sway.y) + 0.5 * sin(time * sway.z * 2.3 + at.x * sway.y * 2.7 + up * 5.0)); }
  if (ripple.x != 0.0) { float d = texture(noise, vec2(at.x * 0.0012, at.y * 0.012 - time * ripple.z)).r - 0.5; q.x += d * ripple.x * (0.3 + abs(uv.y - ripple.y)); }
  vec4 c = texture(t, q); if (c.a < 0.004) { discard; }
  vec3 a = c.rgb / c.a; float lum = dot(a, vec3(0.3, 0.55, 0.15));
  if (season.x + season.y + season.z > 0.0) {
  float green = clamp((a.g - max(a.r * 0.96, a.b)) * 7.0, 0.0, 1.0);
  a = mix(a, vec3(lum * 1.75, lum * 1.02, lum * 0.34) * (0.85 + 0.3 * sin(at.x * 0.021 + at.y * 0.013)), green * season.x);
  a = mix(a, vec3(lum * 1.08, lum * 1.0, lum * 0.92), green * season.y);
  if (season.z > 0.0) { float edge = c.a - texture(t, q - vec2(0.0, px.y * 5.0)).a; float s = clamp(edge * 1.6 + green * 0.9 + smoothstep(0.45, 0.85, lum) * 0.35, 0.0, 1.0) * season.z; a = mix(a, vec3(0.93, 0.95, 1.0), s); lum = mix(lum, 0.9, s); } }
  vec3 l = amb + key * (0.3 + 0.95 * smoothstep(0.12, 0.75, lum));
  for (int i = 0; i < 4; i++) { if (i >= lamps) break; vec2 d = (at - lp[i].xy) / lp[i].z; float f = 1.0 / (1.0 + 6.0 * dot(d, d)); l += lc[i] * (lp[i].w * f * f); }
  vec3 r = a * mix(l, vec3(1.0), look.x);
  if (rim.z > 0.0) { float b = clamp(c.a - texture(t, q - rim.xy * px * 3.0).a, 0.0, 1.0); r += rimC * (b * rim.z); }
  if (fog.x + fog.y > 0.0) r = mix(r, air, clamp(fog.x + fog.y * pow(uv.y, fog.z), 0.0, 1.0));
  if (look.z > 0.0) r = mix(r, vec3(dot(r, vec3(0.3, 0.55, 0.15))), look.z);
  o = vec4(r, 1.0) * (c.a * look.y); }`;

  //: A picture as it is: one that was already lit, or the scene drawn before; `tone` darkens or colours it.
  const COPY_FS = `${HEAD}in vec2 uv; in vec2 at; out vec4 o; uniform sampler2D t, noise; uniform vec4 tone; uniform float time, add;
void main(){ vec4 c = texture(t, uv); float g = texture(noise, at * 0.0039 + vec2(fract(time * 7.13), fract(time * 3.71))).a - 0.5;
  o = vec4((c.rgb + g * 0.016 * c.a) * tone.rgb, c.a * (1.0 - add)) * tone.a; }`;

  //: The whole frame through a curve of 33 stops (`toned`). A light laid over what is behind (no cover of its own) is given
  //: some, so that it cannot add up past the curve's end either.
  //: **On a light page (white stays white: the curve ends at 1) the light of a colour goes through it, not each channel**
  //: (the owner, 2026-12-26: "I dont like the look of the backgrounds ... on the light theme"). Channel by channel, all that
  //: was dark was lifted to one grey, and every place lay in a fog. The colour is kept, and deepened as its light is lifted,
  //: as far as there is room. A colour is never darker than the grey of its own light, so the words keep what the curve
  //: gave them. On a dark page that turns round (a pure blue or red is brighter than its grey): there each channel is held.
  const TONE_FS = `${HEAD}in vec2 uv; in vec2 at; out vec4 o; uniform sampler2D t; uniform float curve[33];
float to(float v){ v = clamp(v, 0.0, 1.0) * 32.0; int i = int(min(v, 31.0)); return mix(curve[i], curve[i + 1], v - float(i)); }
void main(){ vec4 c = texture(t, uv); float a = max(c.a, max(c.r, max(c.g, c.b))); if (a < 0.002) { o = vec4(0.0); return; }
  vec3 v = c.rgb / a; if (curve[32] > 0.999) { float y = dot(v, vec3(0.2126, 0.7152, 0.0722)); float up = to(y); vec3 d = v - y;
    float room = min((1.0 - up) / max(0.001, max(d.r, max(d.g, d.b))), up / max(0.001, -min(d.r, min(d.g, d.b)))); float rich = clamp(up / max(y, 0.01), 1.0, 1.7);
    rich /= 1.0 + 1.1 * rich * max(max(abs(d.r), abs(d.g)), abs(d.b)); o = vec4((up + d * min(room, rich)) * a, a); return; }
  o = vec4(vec3(to(v.r), to(v.g), to(v.b)) * a, a); }`;

  //: The sky, drawn small and drawn up: nothing in it is sharp but the sun, the moon and the stars, which are sprites.
  const SKY_FS = `${HEAD}in vec2 uv; in vec2 at; out vec4 o; uniform sampler2D noise; uniform vec3 top, mid, low, glow, cloudL, cloudD; uniform vec4 sun; uniform vec4 cloud; uniform vec4 aurora; uniform vec4 river; uniform float time; uniform vec2 view; uniform float line;
float fbm(vec2 p){ return smoothstep(0.24, 0.78, texture(noise, p).r * 0.55 + texture(noise, p * 2.13 + 0.31).g * 0.27 + texture(noise, p * 4.7 + 0.77).r * 0.18); }
void main(){
  float h = clamp(1.0 - at.y / line, 0.0, 1.0);
  vec3 c = mix(low, mid, smoothstep(0.0, 0.42, h)); c = mix(c, top, smoothstep(0.25, 1.0, h));
  vec2 d = (at - sun.xy) / view.y; float r = length(d);
  c += glow * (exp(-r * 3.6) * 0.42 + exp(-r * 15.0) * 0.5) * sun.z;
  c += glow * exp(-abs(d.y + 0.02) * 9.0) * exp(-abs(d.x) * 1.4) * 0.4 * sun.z;
  if (river.w > 0.0) { vec2 g = (at - river.xy) / view.y; float ca = cos(river.z), sa = sin(river.z); g = vec2(g.x * ca + g.y * sa, g.y * ca - g.x * sa);
    float w = texture(noise, g * vec2(0.35, 0.5) + 0.2).r - 0.5; float band = exp(-pow((g.y + w * 0.22) * 5.0, 2.0)); float dust = fbm(g * vec2(0.8, 1.5) + 0.1); float dark = smoothstep(0.5, 0.72, fbm(g * vec2(1.1, 2.3) + 0.6)) * exp(-pow((g.y + w * 0.3) * 11.0, 2.0));
    c += (vec3(0.42, 0.46, 0.62) * band * dust * 0.75 + vec3(0.62, 0.44, 0.38) * band * band * dust * 0.5) * (1.0 - dark * 0.85) * river.w; }
  if (aurora.x > 0.0) { for (int i = 0; i < 3; i++) { float k = float(i); float x = at.x / view.y; float wob = texture(noise, vec2(x * 0.11 + k * 0.37 + time * 0.0016, time * 0.0021 + k * 0.2)).r;
      float base = 0.36 + 0.13 * k + (wob - 0.5) * 0.75; float y = h - base; float rays = texture(noise, vec2(x * 0.9 + wob * 1.6 + k * 0.5, time * 0.006 + k * 0.33)).g; float fine = texture(noise, vec2(x * 4.1 + wob * 3.0, time * 0.013)).r;
      float body = smoothstep(-0.015, 0.02, y) * exp(-y * (5.2 - rays * 3.4)); float s = body * (0.25 + 0.9 * rays * rays + 0.3 * fine) * smoothstep(0.32, 0.62, texture(noise, vec2(x * 0.16 - time * 0.0011, k * 0.41 + time * 0.0007)).g);
      c += mix(vec3(0.16, 0.78, 0.5), vec3(0.42, 0.24, 0.62), smoothstep(0.0, 0.42, y + aurora.y)) * s * aurora.x * (0.85 - 0.2 * k); } }
  if (cloud.x > 0.0) { float p = 1.0 / (0.22 + h * 1.15); vec2 q = vec2((at.x - view.x * 0.5) / view.y * p * 0.16 + time * cloud.z, p * 0.42 + time * cloud.z * 0.21);
    float n = fbm(q); float edge = mix(0.86, 0.12, cloud.x); float m = smoothstep(edge, edge + cloud.y, n) * smoothstep(0.0, 0.1, h);
    vec2 to = normalize(sun.xy - at + 0.001) * vec2(1.0, -1.0); float lit = clamp((n - fbm(q + to * vec2(0.012, -0.018))) * 5.0 + 0.45, 0.0, 1.0);
    vec3 cc = mix(cloudD, cloudL, lit * (1.0 - 0.55 * smoothstep(edge, 0.95, n))); cc += glow * exp(-r * 4.0) * 0.4 * sun.z * (1.0 - m * 0.6);
    c = mix(c, cc, m * cloud.w); }
  o = vec4(c, 1.0); }`;

  //: Water under `line`: what stands over it upside down, broken by the wind, deeper towards the eye, the sun or moon in
  //: a path of glints. `rings` are drops, fish and feet.
  const WATER_FS = `${HEAD}in vec2 uv; in vec2 at; out vec4 o; uniform sampler2D t, noise; uniform vec2 view; uniform float line, time, rough, go; uniform vec3 deep, near, glint; uniform vec4 sun; uniform vec4 rings[8]; uniform int ringN; uniform float ice;
void main(){
  float d = (at.y - line) / (view.y - line); float z = 1.0 / (d + 0.1); float x = (at.x - view.x * 0.5) / view.y; float u = x * z + go;
  vec2 a = texture(noise, vec2(u * 0.19 + time * 0.011, z * 0.33 + time * 0.019)).rg - 0.5; vec2 b = texture(noise, vec2(u * 0.71 - time * 0.017, z * 0.9 - time * 0.031)).gr - 0.5;
  vec2 n = (a + b * 0.6) * rough;
  for (int i = 0; i < 8; i++) { if (i >= ringN) break; vec2 q = (at - rings[i].xy) * vec2(1.0, 2.6 + 1.5 * (1.0 - d)); float r = length(q); float w = rings[i].z; float k = exp(-pow((r - w) / (7.0 + w * 0.08), 2.0)) * rings[i].w; n += (q / max(r, 1.0)) * k * sin((r - w) * 0.35) * 1.6; }
  n *= 1.0 - ice;
  vec2 s = vec2(at.x / view.x + n.x * (0.012 + 0.05 * d), 1.0 - (line - (at.y - line) * (0.72 + 0.2 * d) - 2.0 + n.y * (10.0 + 70.0 * d)) / view.y);
  vec3 r = texture(t, vec2(s.x, clamp(s.y, 1.0 - line / view.y + 0.002, 0.998))).rgb;
  float f = mix(0.86, 0.34, smoothstep(0.0, 1.0, d)) + n.y * 0.35; vec3 c = mix(mix(deep, near, d), r, clamp(f, 0.0, 1.0));
  float path = exp(-pow((at.x - sun.x) / (26.0 + 170.0 * d), 2.0)) * smoothstep(0.1, 0.42, n.y + n.x * 0.5 + 0.06); c += glint * path * sun.z * 1.5;
  c += glint * 0.05 * smoothstep(0.27, 0.45, n.y) * (0.4 + sun.z);
  c = mix(c, r * 0.35 + vec3(0.55, 0.62, 0.7) * dot(near + deep, vec3(0.9)), ice * (0.5 + 0.35 * texture(noise, vec2(u * 0.3, z * 0.35)).b));
  c *= 1.0 - 0.35 * exp(-(at.y - line) * 0.09); o = vec4(c, 1.0); }`;

  const SPRITE_VS = `${HEAD}in vec2 p; in vec4 box; in vec4 cut; in vec4 tint; in vec2 more; out vec2 uv; out vec4 c; out float add; uniform vec2 view;
void main(){ uv = mix(cut.xy, cut.zw, p); c = tint; add = more.y; vec2 q = (p - 0.5) * box.zw; float s = sin(more.x), k = cos(more.x); vec2 at = box.xy + vec2(q.x * k - q.y * s, q.x * s + q.y * k);
  gl_Position = vec4(at.x / view.x * 2.0 - 1.0, 1.0 - at.y / view.y * 2.0, 0.0, 1.0); }`;
  const SPRITE_FS = `${HEAD}in vec2 uv; in vec4 c; in float add; out vec4 o; uniform sampler2D t;
void main(){ vec4 q = texture(t, uv); o = vec4(q.rgb * c.rgb, q.a * (1.0 - add)) * c.a; }`;
  const SPRITE_FLOATS = 14;

  // --- noise the shaders read instead of working it out ------------------------------------
  //: 256 by 256, repeating: soft clouds in red and green, creases in blue, white noise in alpha.
  //: Made in steps, a turn for as many as fit in one (`grained`): in one go it was 80 ms of a start's first task at 4x.
  let [noisePixels, noiseMaking] = [null, null];
  function* noiseSteps() {
    const N = 256;
    const roll = screensaverPaint.dice(20261222);
    //: Each column's place in the grid is worked out once an octave, not once a pixel: the sky's first frame waited 225ms
    //: at 4x on this loop (65,536 pixels, five octaves, two planes), with a closure and two arrays made at every pixel.
    const [left, right, ease] = [new Int32Array(N), new Int32Array(N), new Float64Array(N)];
    const plane = function* () {
      const out = new Float32Array(N * N);
      for (let cells = 4, amp = 0.5; cells <= 64; cells *= 2, amp *= 0.5) {
        const grid = Float32Array.from({ length: cells * cells }, () => roll());
        const step = N / cells;
        for (let x = 0; x < N; x += 1) {
          const fx = x / step - Math.floor(x / step);
          [left[x], right[x], ease[x]] = [Math.floor(x / step), (Math.floor(x / step) + 1) % cells, fx * fx * (3 - 2 * fx)];
        }
        for (let y = 0; y < N; y += 1) {
          const y0 = Math.floor(y / step);
          const fy = y / step - y0;
          const sy = fy * fy * (3 - 2 * fy);
          const [above, below, row] = [y0 * cells, ((y0 + 1) % cells) * cells, y * N];
          for (let x = 0; x < N; x += 1) {
            const sx = ease[x];
            const top = grid[above + left[x]] * (1 - sx) + grid[above + right[x]] * sx;
            const low = grid[below + left[x]] * (1 - sx) + grid[below + right[x]] * sx;
            out[row + x] += (top * (1 - sy) + low * sy) * amp;
          }
        }
        yield;
      }
      let [min, max] = [1, 0];
      for (const v of out) {
        if (v < min) min = v;
        if (v > max) max = v;
      }
      return out.map((v) => (v - min) / (max - min));
    };
    const [r, g] = [yield* plane(), yield* plane()];
    yield;
    const pixels = new Uint8Array(N * N * 4);
    for (let i = 0; i < N * N; i += 1) {
      pixels[i * 4] = r[i] * 255;
      pixels[i * 4 + 1] = g[i] * 255;
      pixels[i * 4 + 2] = (1 - Math.abs(r[i] * 2 - 1)) ** 3 * 255;
      pixels[i * 4 + 3] = roll() * 255;
    }
    noisePixels = pixels;
  }

  // --- the WebGL2 stage --------------------------------------------------------------------
  const DAYLIGHT = { amb: [0.55, 0.58, 0.66], key: [0.6, 0.56, 0.48], air: [0.75, 0.8, 0.86], rim: [0, 0, 0], rimC: [1, 0.9, 0.7], season: [0, 0, 0, 0] };

  class GlStage {
    constructor(canvas, { clear = false } = {}) {
      const gl = canvas.getContext("webgl2", { alpha: clear, antialias: false, depth: false, stencil: false, premultipliedAlpha: true, powerPreference: "low-power" });
      if (!gl) throw new Error("no WebGL2");
      Object.assign(this, { canvas, gl, clear, kind: "gl", view: [1600, 1000], light: DAYLIGHT, lamps: [], time: 0, kept: new Set(), lost: false });
      this.sprites = { data: new Float32Array(SPRITE_FLOATS * 256), n: 0, of: null };
      canvas.addEventListener("webglcontextlost", (event) => { event.preventDefault(); this.lost = true; });
      canvas.addEventListener("webglcontextrestored", () => { this.lost = false; this.make(); this.onback?.(); });
      this.make();
    }
    //: Everything the context holds, made again when it was lost; pictures come back from their painters (`onback`).
    make() {
      const { gl } = this;
      this.programs = new Map();
      this.aside = gl.getExtension("KHR_parallel_shader_compile");
      this.kept.clear();
      this.targets = {};
      this.rounds = {};
      this.quad = gl.createVertexArray();
      gl.bindVertexArray(this.quad);
      const corners = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, corners);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), gl.STATIC_DRAW);
      gl.enableVertexAttribArray(0);
      gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
      this.batch = gl.createVertexArray();
      gl.bindVertexArray(this.batch);
      gl.enableVertexAttribArray(0);
      gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
      this.batchData = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, this.batchData);
      [[1, 4], [2, 4], [3, 4], [4, 2]].reduce((at, [slot, size]) => {
        gl.enableVertexAttribArray(slot);
        gl.vertexAttribPointer(slot, size, gl.FLOAT, false, SPRITE_FLOATS * 4, at * 4);
        gl.vertexAttribDivisor(slot, 1);
        return at + size;
      }, 0);
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      this.noise = gl.createTexture();
    }
    //: The noise, before the first frame and again with a context that is back; `spent` gives the turn up when its share is
    //: gone and says whether the scene is still on. Two stages, or two scenes, make one picture between them.
    async grained(spent) {
      while (!noisePixels) {
        noiseMaking ??= noiseSteps();
        noiseMaking.next();
        if (!(await spent())) return;
      }
      const { gl } = this;
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, this.noise);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 256, 256, 0, gl.RGBA, gl.UNSIGNED_BYTE, noisePixels);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    }
    //: Null while the graphics driver is still making it (`pending`), and what draws with it draws nothing: asked whether it
    //: had linked, the page stood still until it had (0.5 to 2.3 s a scene on Windows, the owner's log of 2026-12-23).
    program(name, vs, fs) {
      const { gl } = this;
      const have = this.programs.get(name);
      if (have) return this.made(name, have);
      const program = gl.createProgram();
      for (const [type, source] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
        const shader = gl.createShader(type);
        gl.shaderSource(shader, source);
        gl.compileShader(shader);
        gl.attachShader(program, shader);
      }
      ["p", "box", "cut", "tint", "more"].forEach((attr, slot) => gl.bindAttribLocation(program, slot, attr));
      gl.linkProgram(program);
      const at = new Map();
      const made = { program, at: (uniform) => (at.has(uniform) ? at.get(uniform) : at.set(uniform, gl.getUniformLocation(program, uniform)).get(uniform)) };
      this.programs.set(name, made);
      return this.made(name, made);
    }
    made(name, one) {
      const { gl, aside } = this;
      if (one.linked) return one;
      if (aside && !gl.isContextLost() && !gl.getProgramParameter(one.program, aside.COMPLETION_STATUS_KHR)) return null;
      if (!gl.getProgramParameter(one.program, gl.LINK_STATUS) && !gl.isContextLost()) {
        throw new Error(`${name}: ${gl.getAttachedShaders(one.program).map((part) => gl.getShaderInfoLog(part)).join(" ")}`);
      }
      one.linked = true;
      return one;
    }
    //: The driver has made every program asked for, and then drawn all it was given (Windows makes the last of a program at
    //: its first draw): looked at now and then, never waited on. `again` draws once more with the programs made.
    async caughtUp(again) {
      await this.until(() => ![...this.programs].filter(([name, one]) => !this.made(name, one)).length);
      if (this.lost || this.gone) return;
      again();
      await this.drawn();
    }
    async until(done) {
      while (!this.lost && !this.gone && !done()) await new Promise((go) => setTimeout(go, 16));
    }
    //: Asking the context anything while it has work to do holds the page until that is done; this does not.
    async drawn() {
      const { gl } = this;
      const mark = this.lost || this.gone ? null : gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
      gl.flush();
      await this.until(() => !mark || gl.clientWaitSync(mark, 0, 0) !== gl.TIMEOUT_EXPIRED);
      gl.deleteSync(mark);
    }
    //: The frame just drawn, small, as bytes, once the card has them: taken in that frame and never waited on. A copy
    //: through a 2D canvas held the page for all the card had left to draw, 250 ms here and four times that on Windows.
    async glimpse(width, height) {
      const { gl, canvas } = this;
      const { frame } = this.target("glimpse", width, height);
      const [out, size] = [gl.createBuffer(), width * height * 4];
      gl.bindFramebuffer(gl.READ_FRAMEBUFFER, this.whole()?.frame || null);
      gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, frame);
      gl.blitFramebuffer(0, 0, canvas.width, canvas.height, 0, 0, width, height, gl.COLOR_BUFFER_BIT, gl.LINEAR);
      gl.bindFramebuffer(gl.READ_FRAMEBUFFER, frame);
      gl.bindBuffer(gl.PIXEL_PACK_BUFFER, out);
      gl.bufferData(gl.PIXEL_PACK_BUFFER, size, gl.STREAM_READ);
      gl.readPixels(0, 0, width, height, gl.RGBA, gl.UNSIGNED_BYTE, 0);
      gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
      gl.bindFramebuffer(gl.FRAMEBUFFER, (this.at || this.whole())?.frame || null); // the frame may not be done yet
      await this.drawn();
      if (this.lost || this.gone) return null;
      const data = new Uint8Array(size);
      gl.bindBuffer(gl.PIXEL_PACK_BUFFER, out);
      gl.getBufferSubData(gl.PIXEL_PACK_BUFFER, 0, data);
      gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
      gl.deleteBuffer(out);
      return data;
    }
    //: Uniforms by name; a list of 3s and 4s by its own length, an int where the name says so.
    use(made, values) {
      const { gl } = this;
      if (!made) return;
      gl.useProgram(made.program);
      for (const [name, value] of Object.entries(values)) {
        const at = made.at(name);
        if (at === null) continue;
        if (WHOLE.has(name)) gl.uniform1i(at, value);
        else if (typeof value === "number") gl.uniform1f(at, value);
        else if (name === "lp" || name === "rings") gl.uniform4fv(at, value);
        else if (name === "lc") gl.uniform3fv(at, value);
        else gl[`uniform${value.length}fv`](at, value);
      }
    }
    bind(unit, texture, made, name) {
      const { gl } = this;
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, texture);
      if (made) gl.uniform1i(made.at(name), unit);
    }
    size(width, height, share = 1) {
      const [w, h] = [Math.max(2, Math.round(width * share)), Math.max(2, Math.round(height * share))];
      if (this.canvas.width !== w) this.canvas.width = w;
      if (this.canvas.height !== h) this.canvas.height = h;
      this.view = [width / height * 1000, 1000];
    }
    //: A painted canvas as a picture the stage can draw; the same `into` is drawn over in place.
    picture(source, into = null) {
      const { gl } = this;
      const texture = into?.texture || gl.createTexture();
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      const made = Object.assign(into || {}, { texture, width: source.width, height: source.height });
      this.kept.add(made);
      return made;
    }
    drop(picture) {
      if (!picture) return;
      this.gl.deleteTexture(picture.texture);
      this.kept.delete(picture);
    }
    //: A picture that goes round (the Earth): no edge at its sides, and smaller copies of it for what is far away.
    round(made) {
      const { gl } = this;
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, made.texture);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
      return made;
    }
    //: A picture the stage draws into: the small sky, the scene the water gives back.
    target(name, width, height) {
      const { gl } = this;
      const have = this.targets[name];
      if (have?.width === width && have.height === height) return have;
      if (have) {
        gl.deleteTexture(have.texture);
        gl.deleteFramebuffer(have.frame);
      }
      const [texture, frame] = [gl.createTexture(), gl.createFramebuffer()];
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, width, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
      return (this.targets[name] = { texture, frame, width, height });
    }
    //: From the next frame on, every colour through `curve` (null: as it is painted). The frame is then drawn beside the
    //: canvas and put on it in one pass, at the scene's own size: a filter on the element was one at the window's.
    toned(curve) {
      this.curve = curve;
      if (curve) this.toning(); // asked for now, so that `caughtUp` waits for it too
    }
    //: The driver makes the curve's program while the pictures are painted, for a place that will want it.
    toning() {
      this.program("tone", QUAD_VS, TONE_FS);
    }
    whole() {
      return this.curve ? this.targets.whole : null;
    }
    into(target) {
      const { gl, canvas } = this;
      this.flush();
      if (!target && this.curve) this.target("whole", canvas.width, canvas.height);
      gl.bindFramebuffer(gl.FRAMEBUFFER, (target || this.whole())?.frame || null);
      gl.viewport(0, 0, target?.width || canvas.width, target?.height || canvas.height);
      this.at = target || null;
    }
    lit(time, light, lamps = []) {
      this.flush();
      Object.assign(this, { time, light: light || DAYLIGHT, lamps });
    }
    begin(time, light, lamps) {
      this.lit(time, light, lamps);
      this.into(null);
      if (this.clear || this.curve) {
        this.gl.clearColor(0, 0, 0, 0);
        this.gl.clear(this.gl.COLOR_BUFFER_BIT);
      }
    }
    end() {
      const { gl, canvas, curve } = this;
      this.flush();
      if (!curve) return;
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.viewport(0, 0, canvas.width, canvas.height);
      const made = this.program("tone", QUAD_VS, TONE_FS);
      if (!made) return;
      gl.useProgram(made.program);
      gl.uniform1fv(made.at("curve"), curve);
      this.bind(0, this.whole().texture, made, "t");
      gl.disable(gl.BLEND);
      this.fill(made, [0, 0, ...this.view], [0, 0, 1, 1], 1);
      gl.enable(gl.BLEND);
    }
    fill(made, box, cut = [0, 0, 1, 1], flip = 0, skew = 0) {
      const { gl } = this;
      if (!made) return;
      this.use(made, { box, cut, flip, skew, view: this.view, time: this.time });
      gl.bindVertexArray(this.quad);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
    //: `sky` is what screensaver-world.js says of the hour and the weather; drawn again only when `fresh`.
    sky(sky, line, fresh = true) {
      const { gl } = this;
      const small = this.target("sky", 480, 300);
      if (fresh || !small.drawn) {
        const back = this.at;
        this.into(small);
        const made = this.program("sky", QUAD_VS, SKY_FS);
        this.use(made, { ...sky, line });
        this.bind(1, this.noise, made, "noise");
        gl.disable(gl.BLEND);
        this.fill(made, [0, 0, ...this.view]);
        gl.enable(gl.BLEND);
        this.into(back);
        small.drawn = !!made;
      }
      this.copy(small, [0, 0, ...this.view], { flip: 1 });
    }
    //: Something soft, drawn small and laid over the view: a glow, an aurora, light through water.
    low(name, [width, height], draw, look = {}) {
      const { gl } = this;
      const back = this.at;
      const small = this.target(name, width, height);
      this.into(small);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
      draw();
      this.into(back);
      this.copy(small, [0, 0, ...this.view], { ...look, flip: 1 });
    }
    copy(picture, box, { tone = [1, 1, 1, 1], cut, flip = 0, skew = 0, add = 0 } = {}) {
      this.flush();
      const made = this.program("copy", QUAD_VS, COPY_FS);
      this.use(made, { tone, add });
      this.bind(0, picture.texture, made, "t");
      this.bind(1, this.noise, made, "noise");
      this.fill(made, box, cut, flip, skew);
    }
    //: One painted layer. `fog` is [all over, more towards its foot, how fast]; `sway` [how far, how close the waves, how
    //: quick, how high up it begins: below 0 it hangs, and it is its foot that goes]; `own` 1 keeps its own colours (a lit window), `ripple` breaks it as water does.
    layer(picture, box, { fog = [0, 0, 1], sway = null, rim = 0, own = 0, alpha = 1, grey = 0, flip = 0, ripple = [0, 0, 0], cut, season = true, dim = 1 } = {}) {
      if (!picture || Math.min(box[0], box[0] + box[2]) > this.view[0] || Math.max(box[0], box[0] + box[2]) < 0) return; // turned over, it is as wide the other way
      this.flush();
      const { light, lamps } = this;
      const made = this.program("layer", QUAD_VS, LAYER_FS);
      const lit = lamps.slice(0, 4);
      this.use(made, {
        px: [1 / picture.width, 1 / picture.height], amb: light.amb.map((v) => v * dim), key: light.key.map((v) => v * dim), air: light.air, rimC: light.rimC,
        rim: [light.rim[0], light.rim[1], rim * light.rim[2]], fog: [...fog, 0], sway: sway ? [sway[0] / box[2], sway[1], sway[2], sway[3] || 1.5] : [0, 0, 0, 1],
        season: season ? light.season : [0, 0, 0, 0], look: [own, alpha, grey, 0], ripple, lamps: lit.length,
        ...(lit.length && { lp: lit.flatMap((one) => [one.x, one.y, one.reach, one.power]), lc: lit.flatMap((one) => one.colour) }),
      });
      this.bind(0, picture.texture, made, "t");
      this.bind(1, this.noise, made, "noise");
      this.fill(made, box, cut, flip);
    }
    //: The distance, which moves too little to be drawn at every frame: kept as one picture, and made again at every
    //: `every`-th, or when the camera (`at`) has gone further than an eye would let pass.
    held(name, at, draw, every = 4) {
      const { canvas, gl } = this;
      const own = this.target(name, canvas.width, canvas.height);
      own.age = (own.age || 0) + 1;
      if (!own.drawn || own.age >= every || Math.abs(at - own.from) > 1) {
        const back = this.at;
        this.into(own);
        gl.clearColor(0, 0, 0, 0);
        gl.clear(gl.COLOR_BUFFER_BIT);
        draw();
        this.into(back);
        Object.assign(own, { drawn: true, age: 0, from: at });
      }
      this.shown(own);
    }
    //: A view too dear for one frame: `strip` is asked for a part of it each frame, `start` before its first and `last`
    //: over the whole, and until then the one before is shown. The first of all, and any with one part, is drawn at once.
    turns(name, parts, start, strip, last) {
      const { canvas, at: back, view: [w, h] } = this;
      const round = (this.rounds[name] ??= { part: 0, next: 0 });
      const own = this.target(`${name}${round.next}`, canvas.width, canvas.height);
      const before = this.target(`${name}${1 - round.next}`, canvas.width, canvas.height);
      const whole = parts === 1 || !before.drawn;
      if (whole) round.part = 0;
      this.into(own);
      do {
        if (!round.part) {
          start();
          round.made = true;
        }
        round.made = strip([0, round.part / parts * h, w, h / parts]) && round.made;
        round.part += 1;
      } while (whole && round.part < parts);
      const done = round.part === parts;
      if (done) last();
      this.into(back);
      if (done) Object.assign(round, { part: 0, next: round.made ? 1 - round.next : round.next });
      if (done) own.drawn = round.made;
      this.shown(done ? own : before);
    }
    //: A kept picture of the whole view, on what is drawn into now.
    shown(own) {
      const { gl } = this;
      this.flush();
      if (this.at) return void this.copy(own, [0, 0, ...this.view], { flip: 1 });
      gl.clear(gl.COLOR_BUFFER_BIT); // a browser clears a shown frame at the first thing drawn after it, and a copy is not one
      gl.bindFramebuffer(gl.READ_FRAMEBUFFER, own.frame);
      gl.blitFramebuffer(0, 0, own.width, own.height, 0, 0, own.width, own.height, gl.COLOR_BUFFER_BIT, gl.NEAREST);
      gl.bindFramebuffer(gl.READ_FRAMEBUFFER, null);
    }
    //: What stands over the water is drawn into a picture first (`over`), the water then gives it back.
    over(draw) {
      const { canvas } = this;
      const above = this.target("above", canvas.width, canvas.height);
      this.into(above);
      draw();
      this.into(null);
      this.copy(above, [0, 0, ...this.view], { flip: 1 });
      this.above = above;
    }
    water({ line, foot = this.view[1], rings = [], ...look }) {
      this.flush();
      const made = this.program("water", QUAD_VS, WATER_FS);
      this.use(made, { line, ice: 0, go: 0, ...look, ringN: rings.length, ...(rings.length && { rings: rings.flat() }) });
      this.bind(0, this.above.texture, made, "t");
      this.bind(1, this.noise, made, "noise");
      this.fill(made, [0, line, this.view[0], foot - line]);
    }
    //: A picture drawn by a scene's own words (the deep's light, the folding floor). `values` are its uniforms; false while
    //: the driver is still making it.
    draw(name, fs, values, box = [0, 0, ...this.view], pictures = {}) {
      this.flush();
      const made = this.program(name, QUAD_VS, HEAD + fs);
      this.use(made, values);
      this.bind(1, this.noise, made, "noise");
      Object.entries(pictures).forEach(([uniform, picture], i) => this.bind(2 + i, picture.texture, made, uniform));
      this.fill(made, box);
      return Boolean(made);
    }
    //: One small picture out of a sheet: gathered, and drawn together when the sheet or the turn changes.
    sprite(sheet, cell, x, y, w, h, turn = 0, tint = [1, 1, 1], alpha = 1, add = 0) {
      if (alpha <= 0.003 || x + Math.abs(w) < 0 || x - Math.abs(w) > this.view[0]) return;
      const s = this.sprites;
      if (s.of !== sheet) this.flush();
      s.of = sheet;
      if ((s.n + 1) * SPRITE_FLOATS > s.data.length) {
        const more = new Float32Array(s.data.length * 2);
        more.set(s.data);
        s.data = more;
      }
      const at = s.n * SPRITE_FLOATS;
      const d = s.data;
      d[at] = x; d[at + 1] = y; d[at + 2] = w; d[at + 3] = h;
      d[at + 4] = cell[0]; d[at + 5] = cell[1]; d[at + 6] = cell[2]; d[at + 7] = cell[3];
      d[at + 8] = tint[0]; d[at + 9] = tint[1]; d[at + 10] = tint[2]; d[at + 11] = alpha;
      d[at + 12] = turn; d[at + 13] = add;
      s.n += 1;
    }
    flush() {
      const { gl, sprites } = this;
      if (!sprites.n) return;
      const made = this.program("sprites", SPRITE_VS, SPRITE_FS);
      if (!made) return void (sprites.n = 0);
      this.use(made, { view: this.view });
      this.bind(0, sprites.of.picture.texture, made, "t");
      gl.bindVertexArray(this.batch);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.batchData);
      gl.bufferData(gl.ARRAY_BUFFER, sprites.data.subarray(0, sprites.n * SPRITE_FLOATS), gl.STREAM_DRAW);
      gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, sprites.n);
      sprites.n = 0;
    }
    stop() {
      this.onback = null;
      this.gone = true;
      const lose = this.gl.getExtension("WEBGL_lose_context");
      if (!this.lost) lose?.loseContext();
    }
  }

  //: The best stage there is for a canvas; `flat` asks for the 2D one (a machine without WebGL2, and the tests).
  function screensaverStage(canvas, { clear = false, flat = false } = {}) {
    if (!flat) {
      try {
        return new GlStage(canvas, { clear });
      } catch (error) {
        //: A canvas that has been asked for one kind of context has no other: a fresh one takes its place.
        const again = canvas.cloneNode(false);
        canvas.replaceWith(again);
        canvas = again;
      }
    }
    return new screensaverPaint.FlatStage(canvas, { clear });
  }
  screensaverPaint.stage = screensaverStage;
})();
