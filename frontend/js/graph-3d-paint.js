// graph-3d-paint.js: paints a 3D scene of notes (L-graph-2803) onto a canvas of its own, which the graph and the
// screensaver copy onto theirs. WebGL written by hand (no library): three draw calls a frame, a fourth while a note is
// pointed at: the stars, dust and brain as points, the links as thin quads, the notes as round points. Where there is no WebGL (or it was lost and will not come
// back) the same scene is painted with Canvas 2D, from the same numbers. `free` hands the GPU its memory back.
(() => {
  const HEAD = `precision highp float; uniform mat3 turn; uniform vec3 eye, view; uniform vec2 mid; uniform float dist, dpr, far;
vec3 seen(vec3 p) { vec3 v = turn * (p - eye); return vec3(v.xy, dist - v.z); }
vec2 spot(vec3 v) { return vec2(mid.x + v.x * view.z / v.z, mid.y - v.y * view.z / v.z); }
vec4 clip(vec2 s, float z) { return vec4(s.x / view.x * 2.0 - 1.0, 1.0 - s.y / view.y * 2.0, 1.0 - 0.16 / max(z, 0.08), 1.0); }
float back(float z) { return 1.0 - far * smoothstep(-0.35, 0.55, z - dist); }`;
  //: A fragment shader that shares a uniform with its vertex shader says highp too, or some drivers will not link them.
  const SOFT = `precision mediump float; varying vec4 ink; void main() {
  float a = ink.a * smoothstep(0.5, 0.12, length(gl_PointCoord - 0.5)); gl_FragColor = vec4(ink.rgb * a, a); }`;
  const PROGRAMS = {
    //: The solid parts: already lit, fading into the page's own ground with distance, and hiding what is behind them.
    faces: [`${HEAD} attribute vec3 at, rgb; uniform vec3 fog; varying vec3 ink; void main() {
  vec3 v = seen(at); vec2 flat_ = vec2(mid.x * v.z + v.x * view.z, mid.y * v.z - v.y * view.z) * 2.0 / view.xy;
  gl_Position = vec4(flat_.x - v.z, v.z - flat_.y, v.z - 0.16, v.z);
  ink = mix(fog, rgb, back(v.z)); }`, `precision mediump float; varying vec3 ink; void main() { gl_FragColor = vec4(ink, 1.0); }`],
    points: [`${HEAD} attribute vec3 at; attribute vec4 rgba; attribute float size; varying vec4 ink; void main() {
  vec3 v = seen(at); if (v.z < 0.08) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); gl_PointSize = 1.0; ink = vec4(0.0); return; }
  gl_Position = clip(spot(v), v.z - 0.004); float s = size * view.z / v.z; gl_PointSize = clamp(s, 1.6, size > 0.1 ? 240.0 : 26.0) * dpr;
  ink = vec4(rgba.rgb, rgba.a * back(v.z) * smoothstep(0.08, 0.5, v.z)); }`, SOFT],
    lines: [`${HEAD} attribute vec3 at, to; attribute vec2 corner; attribute vec4 rgba; uniform float wide, dim;
varying vec4 ink; varying float edge; void main() {
  vec3 a = seen(at), b = seen(to); if (max(a.z, b.z) < 0.1) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
  if (a.z < 0.1) a = mix(b, a, (b.z - 0.1) / (b.z - a.z)); if (b.z < 0.1) b = mix(a, b, (a.z - 0.1) / (a.z - b.z));
  vec2 p = spot(a), q = spot(b), way = q - p; way = length(way) > 0.001 ? normalize(way) : vec2(1.0, 0.0);
  float half_ = wide * 0.5 + 0.75 / dpr; vec2 here = mix(p, q, corner.x) + vec2(-way.y, way.x) * corner.y * half_;
  gl_Position = clip(here, mix(a.z, b.z, corner.x) - 0.006); edge = corner.y * half_ * dpr;
  ink = vec4(rgba.rgb, rgba.a * dim * back(mix(a.z, b.z, corner.x))); }`,
    `precision highp float; varying vec4 ink; varying float edge; uniform float wide, dpr; void main() {
  float a = ink.a * clamp(wide * dpr * 0.5 + 0.5 - abs(edge), 0.0, 1.0); gl_FragColor = vec4(ink.rgb * a, a); }`],
    notes: [`${HEAD} attribute vec3 disc; attribute vec4 rgba; attribute float glow; varying vec4 ink; varying vec2 r; void main() {
  gl_Position = clip(disc.xy, 0.08); float all = glow > 1.5 ? disc.z * 3.2 : glow > 0.0 ? disc.z * 2.6 : disc.z + 1.5; gl_PointSize = all * 2.0 * dpr;
  r = vec2(disc.z, all) * dpr; ink = rgba; if (glow <= 0.0) r.y = -r.y; }`,
    `precision highp float; varying vec4 ink; varying vec2 r; uniform vec3 rim; uniform float dpr, halo;
float soft(float x) { return x * x * (0.8 + 0.2 * x); }
float tile(vec2 p) { p = abs(p); return max(p.x, p.x * 0.5 + p.y * 0.866) / 0.9; } // a design's own mark (GC.look), flat: a halo under nothing asks for it
void main() {
  float all = abs(r.y); vec2 p = (gl_PointCoord - 0.5) * 2.0 * all; bool flat_ = halo < 0.0; float d = flat_ ? tile(p) : length(p); float body = clamp(r.x + 0.5 - d, 0.0, 1.0);
  float ring = clamp(r.x - dpr + 0.5 - d, 0.0, 1.0); vec3 c = mix(rim, ink.rgb * (1.0 + (flat_ ? 0.0 : 0.16) * (1.0 - d / max(r.x, 1.0))), r.x > 3.0 * dpr ? ring : 1.0);
  float g = flat_ ? (all > r.x * 3.0 && r.y > 0.0 ? 0.25 * clamp(r.x * 1.7 - d, 0.0, 1.0) * (1.0 - body) : 0.0) : r.y > 0.0 ? halo * soft(clamp(1.0 - (d - r.x) / (all - r.x), 0.0, 1.0)) * (1.0 - body) : 0.0;
  float a = (body + g) * ink.a; gl_FragColor = vec4((min(c, 1.0) * body + ink.rgb * g) * ink.a, a); }`],
  };
  const NOTE = 8; // x, y, r, red, green, blue, alpha, glow

  function build(gl, [vertex, fragment]) {
    const program = gl.createProgram();
    for (const [type, text] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, text);
      gl.compileShader(shader);
      gl.attachShader(program, shader);
      gl.deleteShader(shader); // goes with its program
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS) && !gl.isContextLost()) throw new Error(gl.getProgramInfoLog(program) || "3D view: a shader did not link");
    const at = {};
    for (let i = gl.getProgramParameter(program, gl.ACTIVE_UNIFORMS) - 1; i >= 0; i -= 1) {
      const { name } = gl.getActiveUniform(program, i);
      at[name] = gl.getUniformLocation(program, name);
    }
    return { program, at };
  }

  //: A scene's points as one run of numbers: place, colour, size. Its links as six corners each.
  function pointRun(sets) {
    const total = sets.reduce((sum, set) => sum + set.pos.length / 3, 0);
    const run = new Float32Array(total * 8);
    let k = 0;
    for (const { pos, rgba, size } of sets) for (let i = 0; i < pos.length / 3; i += 1, k += 8) {
      run.set([pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2], rgba[i * 4], rgba[i * 4 + 1], rgba[i * 4 + 2], rgba[i * 4 + 3], size[i]], k);
    }
    return run;
  }
  function faceRun(faces) {
    if (!faces) return new Float32Array(0);
    const { pos, rgb } = faces;
    const run = new Float32Array(pos.length * 2);
    for (let i = 0; i < pos.length / 3; i += 1) for (let k = 0; k < 3; k += 1) {
      run[i * 6 + k] = pos[i * 3 + k];
      run[i * 6 + 3 + k] = rgb[i * 3 + k];
    }
    return run;
  }
  const CORNERS = [[0, -1], [0, 1], [1, -1], [1, -1], [0, 1], [1, 1]];
  function lineRun(lines) {
    const run = new Float32Array(lines.length * 72);
    let k = 0;
    for (const { from, to, inks } of lines) for (const corner of CORNERS) for (const part of [from, to, corner, inks[corner[0]]]) {
      for (let i = 0; i < part.length; i += 1) run[k++] = part[i];
    }
    return run;
  }

  function glPainter(canvas, deep) {
    const look = { alpha: true, antialias: false, depth: deep, stencil: false, powerPreference: "low-power" };
    const gl = canvas.getContext("webgl2", look) || canvas.getContext("webgl", look);
    if (!gl) return null;
    const programs = Object.fromEntries(Object.entries(PROGRAMS).map(([name, texts]) => [name, build(gl, texts)]));
    const buffers = { faces: gl.createBuffer(), points: gl.createBuffer(), lines: gl.createBuffer(), lit: gl.createBuffer(), notes: gl.createBuffer() };
    let closed = false;
    const count = { faces: 0, points: 0, lines: 0, lit: 0 };
    const fill = (name, run, how) => { gl.bindBuffer(gl.ARRAY_BUFFER, buffers[name]); gl.bufferData(gl.ARRAY_BUFFER, run, how); };
    //: One draw: the program, its uniforms, and what each attribute reads of the run (`[name, how many]`, in order).
    function pass(name, mode, many, reads, uniforms, store = name) {
      if (!many) return 0;
      const { program, at } = programs[name];
      gl.useProgram(program);
      for (const [key, value] of Object.entries(uniforms)) {
        if (!at[key]) continue;
        if (typeof value === "number") gl.uniform1f(at[key], value);
        else if (value.length === 9) gl.uniformMatrix3fv(at[key], false, value);
        else gl[`uniform${value.length}fv`](at[key], value);
      }
      gl.bindBuffer(gl.ARRAY_BUFFER, buffers[store]);
      const stride = reads.reduce((sum, [, n]) => sum + n, 0) * 4;
      const on = [];
      let from = 0;
      for (const [key, n] of reads) {
        const place = gl.getAttribLocation(program, key);
        gl.enableVertexAttribArray(place);
        gl.vertexAttribPointer(place, n, gl.FLOAT, false, stride, from);
        on.push(place);
        from += n * 4;
      }
      gl.drawArrays(mode, 0, many);
      for (const place of on) gl.disableVertexAttribArray(place);
      return 1;
    }
    return {
      kind: "webgl",
      lost: () => gl.isContextLost(),
      load({ points, lines, faces }) {
        count.faces = faces ? faces.pos.length / 3 : 0;
        closed = Boolean(faces?.closed);
        fill("faces", faceRun(faces), gl.STATIC_DRAW);
        const [dots, quads] = [pointRun(points), lineRun(lines)];
        fill("points", dots, gl.STATIC_DRAW);
        fill("lines", quads, gl.STATIC_DRAW);
        [count.points, count.lines] = [dots.length / 8, quads.length / 12];
      },
      //: The links of the note pointed at, over the others.
      light(lines) {
        const quads = lineRun(lines);
        fill("lit", quads, gl.DYNAMIC_DRAW);
        count.lit = quads.length / 12;
      },
      draw(eye, frame) {
        const { view, cam, focal, turn: t } = eye;
        gl.viewport(0, 0, canvas.width, canvas.height);
        gl.clearColor(0, 0, 0, 0);
        gl.depthMask(true);
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        const all = {
          turn: [t[0], t[3], t[6], t[1], t[4], t[7], t[2], t[5], t[8]], eye: [cam.x, cam.y, cam.z], view: [view.w, view.h, focal],
          mid: [view.cx, view.cy], dist: cam.dist, dpr: frame.dpr, far: frame.far, wide: frame.wide, dim: frame.dim, rim: frame.rim, halo: frame.halo, fog: frame.fog,
        };
        //: Only a scene with solid parts looks at depth: they hide the lights and links behind them, never a note's dot.
        gl[count.faces ? "enable" : "disable"](gl.DEPTH_TEST);
        gl.disable(gl.BLEND); // the solid parts hide what is behind them: nothing to mix, and a processor drawing alone feels it
        if (closed) gl.enable(gl.CULL_FACE);
        let calls = pass("faces", gl.TRIANGLES, count.faces, [["at", 3], ["rgb", 3]], all);
        gl.disable(gl.CULL_FACE);
        gl.depthMask(false);
        gl.enable(gl.BLEND);
        gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        calls += pass("points", gl.POINTS, count.points, [["at", 3], ["rgba", 4], ["size", 1]], all);
        const line = [["at", 3], ["to", 3], ["corner", 2], ["rgba", 4]];
        calls += pass("lines", gl.TRIANGLES, count.lines, line, all);
        calls += pass("lines", gl.TRIANGLES, count.lit, line, { ...all, wide: frame.wide * 1.8, dim: 1, far: frame.far * 0.4 }, "lit");
        gl.disable(gl.DEPTH_TEST);
        fill("notes", frame.notes, gl.DYNAMIC_DRAW);
        return calls + pass("notes", gl.POINTS, frame.notes.length / NOTE, [["disc", 3], ["rgba", 4], ["glow", 1]], all);
      },
      free() {
        for (const { program } of Object.values(programs)) gl.deleteProgram(program);
        for (const buffer of Object.values(buffers)) gl.deleteBuffer(buffer);
        gl.getExtension("WEBGL_lose_context")?.loseContext();
      },
    };
  }

  //: The plain one. Fewer of the dust and brain points (every `skip`th), since each is a rectangle of its own here.
  const PLAIN_POINTS = 2600;
  const FLOOR = 1; // painted before the rest
  const SHADES = 40; // how many strengths a plain line has
  function flatPainter(canvas) {
    const ctx = canvas.getContext("2d");
    let scene = { points: [], lines: [] };
    let [lit, solid] = [[], []];
    const css = (r, g, b) => `rgb(${Math.round(r * 255)} ${Math.round(g * 255)} ${Math.round(b * 255)})`;
    const behind = (depth, dist, far) => (far ? 1 - far * Math.min(1, Math.max(0, (depth - dist + 0.35) / 0.9)) : 1);
    function dots(eye, frame) {
      const total = scene.points.reduce((sum, set) => sum + set.pos.length / 3, 0);
      const skip = Math.max(1, Math.ceil(total / PLAIN_POINTS)); // the haze is left out: a soft edge is dear here
      const out = [0, 0, 0];
      for (const { pos, rgba, size } of scene.points) for (let i = 0; i < pos.length / 3; i += skip) {
        if (size[i] > 0.1 || !eye.see(pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2], out) || out[0] < 0 || out[1] < 0 || out[0] > eye.view.w || out[1] > eye.view.h) continue;
        const s = Math.min(8, Math.max(1, (size[i] * eye.focal * 0.6) / out[2]));
        ctx.globalAlpha = Math.min(1, rgba[i * 4 + 3] * behind(out[2], eye.cam.dist, frame.far));
        ctx.fillStyle = css(rgba[i * 4], rgba[i * 4 + 1], rgba[i * 4 + 2]);
        ctx.fillRect(out[0] - s / 2, out[1] - s / 2, s, s);
      }
    }
    //: The solid parts as whole pieces, once a scene: two triangles that share a side and are near enough one colour are one
    //: piece of paint, in the middle of its corners' colours. Half as many to fill, and no eye can tell.
    function pieces(faces) {
      if (!faces) return [];
      const { pos, rgb } = faces;
      const same = (i, j) => pos[i] === pos[j] && pos[i + 1] === pos[j + 1] && pos[i + 2] === pos[j + 2];
      const near = (i, j) => [0, 1, 2].every((k) => Math.abs(rgb[i + k] - rgb[j + k]) < 0.06);
      const lone = (i, j) => [0, 3, 6].filter((k) => ![0, 3, 6].some((m) => same(i + k, j + m)));
      const out = [];
      for (let i = 0; i < pos.length; i += 9) {
        let corners = [i, i + 3, i + 6];
        const [mine, its] = i + 9 < pos.length ? [lone(i, i + 9), lone(i + 9, i)] : [[], []];
        if (mine.length === 1 && its.length === 1 && near(i + ((mine[0] + 3) % 9), i + 9 + its[0])) {
          corners = [i + mine[0], i + ((mine[0] + 3) % 9), i + 9 + its[0], i + ((mine[0] + 6) % 9)];
        }
        const ink = [0, 1, 2].map((k) => corners.reduce((sum, c) => sum + rgb[c + k], 0) / corners.length);
        //: The sea and the floor lie under all the rest: by its middle alone a wedge of sea went over half an island.
        const under = pos[i + 1] < 0 && corners.every((c) => pos[c + 1] === pos[i + 1]) ? FLOOR : 0;
        out.push({ at: corners.map((c) => pos.subarray(c, c + 3)), ink, under });
        if (corners.length > 3) i += 9;
      }
      return out;
    }
    //: Far first, each over what is behind it; the backs of closed ones are not painted.
    function solids(eye, frame) {
      const seen = [];
      const o = [0, 0, 0];
      const { closed } = scene.faces || {};
      for (const piece of solid) {
        const run = [];
        let deep = 0;
        for (const p of piece.at) {
          if (!eye.see(p[0], p[1], p[2], o)) break;
          run.push(o[0], o[1]);
          deep += o[2];
        }
        const n = piece.at.length;
        if (run.length < n * 2) continue;
        if (closed && (run[2] - run[0]) * (run[5] - run[1]) - (run[3] - run[1]) * (run[4] - run[0]) >= 0) continue;
        seen.push({ deep: deep / n, under: piece.under, run, ink: piece.ink });
      }
      seen.sort((a, b) => b.under - a.under || b.deep - a.deep);
      ctx.globalAlpha = 1;
      const { fog } = frame;
      for (const { deep, run, ink } of seen) {
        const t = behind(deep, eye.cam.dist, frame.far);
        ctx.fillStyle = css(fog[0] + (ink[0] - fog[0]) * t, fog[1] + (ink[1] - fog[1]) * t, fog[2] + (ink[2] - fog[2]) * t);
        //: Each a hair larger than it is, which closes the line of ground between two; a stroke round it cost as much again.
        const [mx, my] = [(run[0] + run[4]) / 2, (run[1] + run[5]) / 2];
        ctx.beginPath();
        for (let k = 0; k < run.length; k += 2) {
          ctx.lineTo(run[k] + Math.sign(run[k] - mx) * 0.45, run[k + 1] + Math.sign(run[k + 1] - my) * 0.45);
        }
        ctx.fill();
      }
    }
    //: Lines of one colour and about one strength are one stroke: 3,000 pieces of link were 3,000 of them.
    function strokes(eye, frame, lines, wide, dim) {
      const [a, b] = [[0, 0, 0], [0, 0, 0]];
      const runs = new Map();
      for (const { from, to, inks } of lines) {
        if (!eye.see(...from, a) || !eye.see(...to, b)) continue;
        const alpha = Math.round(inks[0][3] * dim * behind((a[2] + b[2]) / 2, eye.cam.dist, frame.far) * SHADES);
        if (alpha <= 0) continue;
        const key = `${alpha} ${css(...inks[0])}`;
        let path = runs.get(key);
        if (!path) runs.set(key, (path = []));
        path.push(a[0], a[1], b[0], b[1]);
      }
      ctx.lineWidth = wide;
      for (const [key, path] of runs) {
        const cut = key.indexOf(" ");
        ctx.globalAlpha = Math.min(1, key.slice(0, cut) / SHADES);
        ctx.strokeStyle = key.slice(cut + 1);
        ctx.beginPath();
        for (let k = 0; k < path.length; k += 4) {
          ctx.moveTo(path[k], path[k + 1]);
          ctx.lineTo(path[k + 2], path[k + 3]);
        }
        ctx.stroke();
      }
    }
    return {
      kind: "2d",
      lost: () => false,
      load(next) {
        scene = next;
        solid = pieces(next.faces);
      },
      light(lines) { lit = lines; },
      draw(eye, frame) {
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        ctx.setTransform(frame.dpr, 0, 0, frame.dpr, 0, 0);
        solids(eye, frame);
        dots(eye, frame);
        strokes(eye, frame, scene.lines, frame.wide, frame.dim);
        strokes(eye, frame, lit, frame.wide * 1.8, 1);
        for (let i = 0; i < frame.notes.length; i += NOTE) {
          const [x, y, r, red, green, blue, alpha, glow] = frame.notes.subarray(i, i + NOTE);
          if (glow > 1) { // changed this week
            ctx.globalAlpha = alpha * 0.22;
            ctx.fillStyle = css(red, green, blue);
            ctx.beginPath();
            window.GraphCanvasKit.gcDot(ctx, x, y, r * 2);
            ctx.fill();
          }
          ctx.globalAlpha = alpha;
          ctx.fillStyle = css(red, green, blue);
          ctx.beginPath();
          window.GraphCanvasKit.gcDot(ctx, x, y, r);
          ctx.fill();
        }
        ctx.globalAlpha = 1;
        return 0;
      },
      free() { [scene, lit, solid] = [{ points: [], lines: [] }, [], []]; },
    };
  }

  //: A painter on its own canvas. `plain` asks for the Canvas 2D one, `deep` for a depth buffer (solid parts).
  function painter({ plain = false, deep = false } = {}) {
    let canvas = document.createElement("canvas");
    let own = null;
    //: A browser that has WebGL and will not link these shaders still has its picture.
    if (!plain) try { own = glPainter(canvas, deep); } catch (error) { console.warn(error); }
    if (!own) {
      canvas = document.createElement("canvas"); // one that was asked for WebGL has no 2D
      own = flatPainter(canvas);
    }
    return {
      ...own, canvas, deep,
      size(w, h, dpr) {
        const [wide, high] = [Math.max(1, Math.round(w * dpr)), Math.max(1, Math.round(h * dpr))];
        if (canvas.width !== wide) canvas.width = wide;
        if (canvas.height !== high) canvas.height = high;
      },
      free() {
        own.free();
        canvas.width = canvas.height = 0;
      },
    };
  }

  Object.assign(window.Graph3d, { painter, NOTE });
})();
