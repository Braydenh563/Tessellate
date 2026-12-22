// The generative background (Settings, Appearance, Background art): what
// each style draws, and the runtime that mounts, pauses, stills and removes
// it. settings.js decides *whether* and *how* (the setting, the motion and
// performance rules, the intensity, the accent) and calls `bgArtRun` and
// `bgArtHalt` here. This file is fetched by settings.js, whose
// own tail starts the art; nothing here runs at parse time except
// definitions and three window listeners. It is a lazy bundle (`bgArt`):
// settings.js fetches it when the art is on or the Appearance grid draws.
//
// **Three kinds of style, cheapest first.**
//
// 1. CSS styles (`dom: true`; none at present). The mesh and the bubbles
//    were CSS animations: no page work, but the compositor redrew their
//    large layers at the display's full rate, and the whole browser spent
//    about a core on them (bgartcost.js's browser CPU), more than any
//    canvas style, so both became canvas styles. The runtime keeps the path.
// 2. Canvas styles (every style now): they draw on a plain canvas with
//    a loop of their own (no p5; see the runtime below). Their per-frame
//    rules: particles live in typed arrays, not an object each; nothing is
//    allocated per frame (colour strings, gradients, sprites and grids are
//    built once in `init`, and a mark's fade is `globalAlpha`, not a new
//    colour string); neighbour searches go through a counting-sort grid, not
//    every pair; anything repeated is a pre-rendered sprite; anything soft
//    is drawn at a reduced pixel density and scaled up by the compositor,
//    never by `drawImage` (a scaled full-window `drawImage` costs 5ms a
//    frame in software, 34ms at "high" smoothing, measured at 1440x900);
//    the pixel density is never above 1; and the loop draws 30 frames a
//    second, 20 on a small machine or on battery.
// 3. Still (reduced motion, Movement "Still", Performance or Battery mode):
//    a canvas style renders one frame off the page, the frame is captured
//    to an image (`toBlob` to an object URL), and the image becomes the CSS
//    background of one fixed element. No loop runs and no canvas is left in
//    the page. A CSS style is simply mounted without its animations. The
//    capture is redone only when something that changes the picture changes
//    (theme, accent, style, intensity, a resize, debounced).
//
// A moving style also stops when the window is hidden, when it has been
// unfocused for thirty seconds, when nothing has been touched for two
// minutes, and when something opaque covers the whole window (checked
// every two seconds by `bgArtCovered`).
//
// Measured by `scratchpad/ui-sweeps/bgartcost.js`: paint time per frame
// (the draw plus the raster it causes), allocations over ten seconds, and
// requestAnimationFrame callbacks in still mode.
//
// Colour comes from the accent (`ctx.baseHue`) and a few hue offsets from
// it, never a fixed palette, so a palette or accent change repaints the art
// in the new colour. Dark mode adds light ("lighter" compositing, luminous
// marks); light mode lays down ink (mid lightness, more saturation), since
// the art sits at `--bg-art-opacity` over a near-white page.

// --- shared helpers -------------------------------------------------------------

// **The dark theme's luminance cap.** Text that sits straight on the page
// (the Dashboard's section labels, a search hint) is muted grey at about
// 5:1 against the dark page with the art off, so there is very little room:
// a bright mark behind it takes it under AA. Measured with
// `scratchpad/ui-sweeps/bgartcontrast.js`, the first bright aurora and the
// constellation both did, where the old styles had not. So while a style
// builds its colours in the dark theme (its `init` or `mount`, never per
// frame), every colour is scaled down to at most the relative luminance the
// style names as `darkCap`: the hue and saturation stay, the light is
// lowered to what the text can bear. `bgLumCap` is 0 the rest of the time.
//
// The light theme is the same problem the other way up: dark muted text on
// a pale page loses contrast to anything darker behind it, so a style can
// name a `lightFloor`, and its colours are mixed toward white until their
// luminance reaches it (`bgLumFloor`).
(() => {
  window.BgArtKit = window.BgArtKit || { state: {} };
  const kit = window.BgArtKit;
  kit.state.bgLumCap = 0;
  let bgLumFloor = 0;

  // `bgLuma` is settings.js's (boot code needs it for the accent contrast).

  function bgCapRgb(rgb) {
    if (kit.state.bgLumCap) {
      const y = bgLuma(rgb);
      if (y > kit.state.bgLumCap) {
        const k = (kit.state.bgLumCap / y) ** (1 / 2.2);
        return [rgb[0] * k, rgb[1] * k, rgb[2] * k];
      }
    }
    if (bgLumFloor && bgLuma(rgb) < bgLumFloor) {
      // Toward white by the least that reaches the floor (a few halvings; a
      // colour is built once per style, never per frame).
      let lo = 0, hi = 1;
      for (let i = 0; i < 12; i++) {
        const m = (lo + hi) / 2;
        const mixed = [rgb[0] + (255 - rgb[0]) * m, rgb[1] + (255 - rgb[1]) * m, rgb[2] + (255 - rgb[2]) * m];
        if (bgLuma(mixed) < bgLumFloor) lo = m;
        else hi = m;
      }
      return [rgb[0] + (255 - rgb[0]) * hi, rgb[1] + (255 - rgb[1]) * hi, rgb[2] + (255 - rgb[2]) * hi];
    }
    return rgb;
  }

  function bgHsla(h, s, l, a) {
    const hue = ((h % 360) + 360) % 360;
    const al = Math.max(0, Math.min(1, a)).toFixed(3);
    if (kit.state.bgLumCap || bgLumFloor) {
      const [r, g, b] = bgHslToRgb(hue, s, l);
      return `rgba(${Math.round(r)},${Math.round(g)},${Math.round(b)},${al})`;
    }
    return `hsla(${hue.toFixed(1)},${s}%,${l}%,${al})`;
  }

  // The styles' noise: smooth along one axis, changing with time, as two
  // layers of a table sliding past each other (so a second axis can ride on
  // the time argument where a field is wanted). It replaced p5's Perlin noise,
  // four octaves in a loop, which V8 would not inline: called with fractional
  // arguments it boxed every one of them, and the aurora alone, at about
  // 2,500 values a frame, made 22MB of garbage every ten seconds (measured).
  // This is small enough to inline where it is called, and allocates nothing.
  const BG_FLOW = new Float32Array(1024);
  for (let i = 0; i < 1024; i++) BG_FLOW[i] = Math.random();

  function bgFlow(x, t) {
    const u = x + t, v = x * 1.13 - t * 0.71 + 311;
    let i = Math.floor(u), f = u - i;
    f = f * f * (3 - 2 * f);
    const a = BG_FLOW[i & 1023] + (BG_FLOW[(i + 1) & 1023] - BG_FLOW[i & 1023]) * f;
    i = Math.floor(v);
    f = v - i;
    f = f * f * (3 - 2 * f);
    const b = BG_FLOW[i & 1023] + (BG_FLOW[(i + 1) & 1023] - BG_FLOW[i & 1023]) * f;
    return (a + b) * 0.5;
  }

  // `bgFlow` for a run of seeds, written into an array: the same arithmetic, but a frame that asks for forty
  // values one call at a time hands each call boxed doubles (the browser's mid tier did not inline it), where
  // here nothing crosses a call but typed arrays and one time.
  function bgFlowFill(out, seeds, add, t, count) {
    for (let k = 0; k < count; k++) {
      const x = seeds[k] + add;
      const u = x + t, v = x * 1.13 - t * 0.71 + 311;
      let i = Math.floor(u), f = u - i;
      f = f * f * (3 - 2 * f);
      const a = BG_FLOW[i & 1023] + (BG_FLOW[(i + 1) & 1023] - BG_FLOW[i & 1023]) * f;
      i = Math.floor(v);
      f = v - i;
      f = f * f * (3 - 2 * f);
      const b = BG_FLOW[i & 1023] + (BG_FLOW[(i + 1) & 1023] - BG_FLOW[i & 1023]) * f;
      out[k] = (a + b) * 0.5;
    }
  }

  // Drift's noise (INBOX 1436, from the owner's wallpaper renderer): value noise
  // on a hashed lattice with a smoothstep blend, three octaves. `bgHash2` is an
  // integer hash of a lattice point and a seed, 0..1.
  function bgHash2(ix, iy, seed) {
    let h = (Math.imul(ix, 374761393) + Math.imul(iy, 668265263) + Math.imul(seed, 1274126177)) | 0;
    h = Math.imul(h ^ (h >>> 13), 1274126177);
    return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
  }

  // The lattice itself: 256 by 256 hashed values, built once per style so the
  // per-pixel loop reads a table instead of hashing (a hash per corner per
  // octave per pixel is where the first version spent its time and its garbage).
  function bgLattice(seed) {
    const t = new Float32Array(65536);
    for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) t[y * 256 + x] = bgHash2(x, y, seed);
    return t;
  }

  // One row of Drift's field: `n` samples of three-octave value noise (smoothstep
  // blend, each octave half the weight and twice the frequency) from `x0` in
  // steps of `dx` along the row at height `y`, as bytes in `out`. Everything is
  // in this one function on purpose: called per pixel with fractional
  // arguments, the three helpers it replaced boxed every one of them (58MB of
  // garbage in ten seconds, measured), and V8 would not inline them.
  function bgFbmRow(lat, out, n, x0, dx, y) {
    for (let i = 0; i < n; i++) {
      let sum = 0, amp = 1, f = 1;
      for (let o = 0; o < 3; o++) {
        const u = (x0 + i * dx) * f, v = y * f;
        const ix = Math.floor(u), iy = Math.floor(v);
        let fx = u - ix, fy = v - iy;
        fx = fx * fx * (3 - 2 * fx);
        fy = fy * fy * (3 - 2 * fy);
        const r0 = (iy & 255) << 8, r1 = ((iy + 1) & 255) << 8, c0 = ix & 255, c1 = (ix + 1) & 255;
        const a = lat[r0 + c0], b = lat[r0 + c1], c = lat[r1 + c0], d = lat[r1 + c1];
        sum += amp * (a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy);
        amp *= 0.5; f *= 2;
      }
      out[i] = (sum / 1.75 * 255) | 0;
    }
  }

  // Wander's edge rule: a step heading out of [lo, hi] turns round; one
  // already heading in is left alone.
  function bgTurnBack(p, v, lo, hi) {
    return (p < lo && v < 0) || (p > hi && v > 0) ? -v : v;
  }

  // p5's `random`: nothing, one bound, or two.
  function bgRand(a, b) {
    const r = Math.random();
    if (a === undefined) return r;
    if (b === undefined) return r * a;
    return a + r * (b - a);
  }

  // The exact string p5's `color(h, s, l, a).toString()` gives in
  // `colorMode(HSL, 360, 100, 100, 1)` (its `hslaToRGBA`, levels rounded to
  // 0..255), so the waves, drawn without p5 now, set the same fill as before.
  function bgP5Rgba(h, s, l, a) {
    const S = s / 100, L = l / 100;
    let r = L, g = L, b = L;
    if (S !== 0) {
      const r6 = 6 * (h / 360);
      const q = L < 0.5 ? (1 + S) * L : L + S - L * S;
      const p0 = 2 * L - q;
      const f = (e) => {
        let u = e;
        if (u < 0) u += 6;
        else if (u >= 6) u -= 6;
        return u < 1 ? p0 + (q - p0) * u : u < 3 ? q : u < 4 ? p0 + (q - p0) * (4 - u) : p0;
      };
      r = f(2 + r6); g = f(r6); b = f(r6 - 2);
    }
    return `rgba(${Math.round(r * 255)},${Math.round(g * 255)},${Math.round(b * 255)},${a})`;
  }

  // HSL (degrees, percent, percent) to RGB in 0..255, for the styles that
  // write pixels themselves.
  function bgHslToRgb(h, s, l) {
    const hue = (((h % 360) + 360) % 360) / 360;
    const sat = s / 100, lig = l / 100;
    if (!sat) return bgCapRgb([lig * 255, lig * 255, lig * 255]);
    const q = lig < 0.5 ? lig * (1 + sat) : lig + sat - lig * sat;
    const pp = 2 * lig - q;
    const ch = (t) => {
      let u = t;
      if (u < 0) u += 1;
      if (u > 1) u -= 1;
      if (u < 1 / 6) return pp + (q - pp) * 6 * u;
      if (u < 1 / 2) return q;
      if (u < 2 / 3) return pp + (q - pp) * (2 / 3 - u) * 6;
      return pp;
    };
    return bgCapRgb([ch(hue + 1 / 3) * 255, ch(hue) * 255, ch(hue - 1 / 3) * 255]);
  }

  // The hue of a CSS colour, the same number p5's `hue()` gave for it (the
  // CSS styles need it without loading p5 at all). Reads #rgb, #rrggbb and
  // rgb()/rgba(); anything else falls back to the default indigo's hue.
  function bgColourHue(colour) {
    const c = String(colour || "").trim();
    let r, g, b;
    let m = /^#([0-9a-f]{3})$/i.exec(c);
    if (m) {
      [r, g, b] = m[1].split("").map((d) => parseInt(d + d, 16));
    } else if ((m = /^#([0-9a-f]{6})/i.exec(c))) {
      r = parseInt(m[1].slice(0, 2), 16);
      g = parseInt(m[1].slice(2, 4), 16);
      b = parseInt(m[1].slice(4, 6), 16);
    } else if ((m = /rgba?\(\s*([\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)/i.exec(c))) {
      r = Number(m[1]); g = Number(m[2]); b = Number(m[3]);
    } else {
      return 230;
    }
    r /= 255; g /= 255; b /= 255;
    const max = Math.max(r, g, b), min = Math.min(r, g, b);
    const d = max - min;
    if (!d) return 0;
    let h;
    if (max === r) h = ((g - b) / d) % 6;
    else if (max === g) h = (b - r) / d + 2;
    else h = (r - g) / d + 4;
    return (h * 60 + 360) % 360;
  }

  // A small offscreen canvas, painted once.
  function bgSprite(w, h, paint) {
    const c = document.createElement("canvas");
    c.width = Math.max(1, Math.round(w));
    c.height = Math.max(1, Math.round(h));
    // Under the cost sweep's CPU-canvas hook (see bgArtSurface) the sprites
    // are CPU-backed as well, as they would be on a machine with no GPU
    // canvas: a GPU sprite drawn into a CPU canvas is a readback per draw,
    // which no real frame pays and which would swamp the measurement.
    paint(c.getContext("2d", window.__bgArtCpu === true ? { willReadFrequently: true } : undefined), c.width, c.height);
    return c;
  }

  // A soft round glow: a star's halo, an organism's aura, a soft dot.
  function bgGlowSprite(hue, sat, light, alpha, size = 64, core = 0.35) {
    return bgSprite(size, size, (g, w) => {
      const r = w / 2;
      const grad = g.createRadialGradient(r, r, 0, r, r, r);
      grad.addColorStop(0, bgHsla(hue, sat, light, alpha));
      grad.addColorStop(core, bgHsla(hue, sat, light, alpha * 0.45));
      grad.addColorStop(1, bgHsla(hue, sat, light, 0));
      g.fillStyle = grad;
      g.fillRect(0, 0, w, w);
    });
  }

  function bgClamp(v, lo, hi) {
    return v < lo ? lo : v > hi ? hi : v;
  }

  // A seeded 0..1 generator for the CSS styles, which have no p5 to ask.
  function bgRandom(seed) {
    let s = (seed >>> 0) || 1;
    return () => {
      s ^= s << 13; s >>>= 0;
      s ^= s >>> 17;
      s ^= s << 5; s >>>= 0;
      return s / 4294967296;
    };
  }

  // A counting-sort grid over points held in typed arrays, rebuilt each frame
  // into the same buffers: `start[c]..start[c + 1]` indexes `items` for cell
  // `c`. Replaces a Map of arrays rebuilt every frame, which was most of what
  // the neighbour searches allocated.
  function bgGrid(W, H, cell, cap) {
    const cols = Math.ceil((W + 80) / cell) + 1;
    const rows = Math.ceil((H + 80) / cell) + 1;
    const start = new Int32Array(cols * rows + 1);
    const fill = new Int32Array(cols * rows);
    const items = new Int32Array(cap);
    const cellOf = new Int32Array(cap);
    return {
      cols, rows, start, items,
      // The cell each point was indexed into by `build`: read back by index, so no coordinate is passed (a
      // double argument is boxed on the heap when the call is not inlined).
      cell: cellOf,
      // Index points `from..to` of `xs`/`ys` into the grid.
      build(xs, ys, from, to) {
        start.fill(0);
        for (let i = from; i < to; i++) {
          // Written out, not a call: a call took its coordinates boxed.
          let gx = Math.floor((xs[i] + 40) / cell), gy = Math.floor((ys[i] + 40) / cell);
          gx = gx < 0 ? 0 : gx > cols - 1 ? cols - 1 : gx;
          gy = gy < 0 ? 0 : gy > rows - 1 ? rows - 1 : gy;
          const c = gy * cols + gx;
          cellOf[i] = c;
          start[c + 1]++;
        }
        for (let c = 0; c < cols * rows; c++) start[c + 1] += start[c];
        for (let c = 0; c < cols * rows; c++) fill[c] = start[c];
        for (let i = from; i < to; i++) items[fill[cellOf[i]]++] = i;
      },
    };
  }

  // Opacities as numbers boxed once: a number read from a plain array is the same heap object each time, where
  // a computed one is a new box per assignment to `globalAlpha`. 32 steps (a twinkle moves by far less).
  const BG_ALPHA_STEPS = 32;
  const BG_ALPHAS = [null];
  for (let i = 0; i <= BG_ALPHA_STEPS; i++) BG_ALPHAS[i] = i / BG_ALPHA_STEPS;
  const bgAlpha = (a) => BG_ALPHAS[(a <= 0 ? 0 : a >= 1 ? BG_ALPHA_STEPS : a * BG_ALPHA_STEPS + 0.5) | 0];

  // One mycelium colony's traits, read off its strain's genome (`ink` is the stroke lightness, `forms` the growth forms).
  function bgMyceliumColony(strain, index, ctx, ink, forms) {
    const gene = bgArtGenome(strain);
    const form = gene.pick(forms, 7, 31);
    const hue = ctx.baseHue + gene.span(5, 61, -55, 55);
    return {
      index, strain, form, hue,
      branch: gene.span(19, 101, 0.025, 0.055) * (form === "rhizome" ? 0.6 : 1),
      angle: gene.span(29, 97, 0.35, 0.95),
      curl: gene.span(31, 83, 0.03, 0.12),
      step: gene.span(11, 71, 0.8, 1.4),
      weight: gene.span(13, 59, 0.8, 1.5) * (form === "rhizome" ? 1.35 : 1),
      seed: (gene.sum % 997) / 10,
      stroke: bgHsla(hue, 58, ink, ctx.dark ? 0.55 : 0.5),
      node: bgHsla(hue, 65, ink, ctx.dark ? 0.6 : 0.55),
    };
  }

  // The aurora ray's profile: transparent at the
  // top, a faint cool veil, the band's colour, a bright lower edge, then a
  // quick fade below it. Premultiplied, so bands add or layer directly.
  function bgAuroraProfile(hue, steps, light, sat, dark) {
    const stops = [
      [0, hue + 46, light, 0],
      [0.4, hue + 30, light, 0.3],
      [0.78, hue + 8, light + 4, 0.8],
      [0.9, hue, light + (dark ? 14 : 2), 1],
      [1, hue - 6, light, 0],
    ];
    const lut = new Float32Array(steps * 4);
    for (let k = 0; k < steps; k++) {
      const u = k / (steps - 1);
      let s = 0;
      while (s < stops.length - 2 && u > stops[s + 1][0]) s++;
      const [u0, h0, l0, a0] = stops[s], [u1, h1, l1, a1] = stops[s + 1];
      const f = (u - u0) / (u1 - u0);
      const [r, g, b] = bgHslToRgb(h0 + (h1 - h0) * f, sat, l0 + (l1 - l0) * f);
      const a = a0 + (a1 - a0) * f;
      lut[k * 4] = r * a; lut[k * 4 + 1] = g * a; lut[k * 4 + 2] = b * a; lut[k * 4 + 3] = a;
    }
    return lut;
  }

  // --- genomes: species traits from the letters of a name ----------------------------
  //
  // Adapted from helixlabs (Braydenh563, MIT licence; `generateDNAProfile` in
  // its sketch.js). A string's character codes, each weighted by its position,
  // sum to one number, and every trait is that number through a different
  // multiplier and modulus, so the same string always grows the same species
  // and moving one letter changes all of them. helixlabs builds a species
  // from a DNA string a person types; here the string is the person's display
  // name (or "Tessellate" when they have not set one), so each person's
  // background is an ecosystem of its own.
  function bgArtGenome(text) {
    let sum = 0;
    for (let i = 0; i < text.length; i++) sum += text.charCodeAt(i) * (i + 1);
    // One change from helixlabs: each residue is taken from the sum after an
    // integer mix, not from the sum itself. Plain `(sum * 17) % 3` and
    // `(sum * 13 + 53) % 3` both depend only on `sum % 3`, so the glow fixed
    // the wake and a third of all species came out with the same pair; mixed,
    // each trait is its own draw from the same letters.
    const mix = (mul, add) => {
      let h = (Math.imul(sum, mul) + add) | 0;
      h = Math.imul(h ^ (h >>> 16), 0x85ebca6b);
      h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35);
      return (h ^ (h >>> 16)) >>> 0;
    };
    return {
      sum,
      pick: (list, mul, add = 0) => list[mix(mul, add) % list.length],
      // `lo..hi` from a residue: the same shape as helixlabs'
      // `map((sumCode * 19) % 101, 0, 100, lo, hi)`.
      span: (mul, mod, lo, hi) => lo + ((mix(mul, 0) % mod) / (mod - 1)) * (hi - lo),
      int: (mul, mod, lo) => (mix(mul, 0) % mod) + lo,
    };
  }

  function bgArtSeedOf(text) {
    const t = text ? String(text).trim() : "";
    return t || "Tessellate";
  }

  // The strains one name grows. Each is a rotation of the name plus a letter
  // for its place, so the rotation changes which character carries which
  // weight and every strain's sum differs, even for a name of one repeated
  // letter.
  function bgArtStrains(text, count) {
    const src = bgArtSeedOf(text);
    const out = [];
    for (let i = 0; i < count; i++) {
      const r = (i * 3) % src.length;
      out.push(src.slice(r) + src.slice(0, r) + String.fromCharCode(65 + i));
    }
    return out;
  }

  // helixlabs names each species from its sum (`generateSpeciesName`); these
  // are this app's own syllables, in the same spirit.
  const BG_GENUS_HEAD = ["Lu", "Ve", "Or", "Ta", "Mi", "Sy", "Ca", "Ne", "Pho", "Zo", "Ar", "Hel"];
  const BG_GENUS_TAIL = ["mora", "sica", "bella", "nula", "phora", "cilla", "dora", "thea"];
  const BG_EPITHET = ["serena", "lucida", "vagans", "gemina", "ornata", "placida", "volans", "minuta", "aurea", "nexa"];

  function bgArtSpeciesName(strain) {
    const gene = bgArtGenome(strain);
    return `${gene.pick(BG_GENUS_HEAD, 3, 1)}${gene.pick(BG_GENUS_TAIL, 11, 5)} ${gene.pick(BG_EPITHET, 17, 3)}`;
  }

  // How many strains a name grows (three to five), read from the whole name.
  function bgArtStrainCount(text) {
    return 3 + (bgArtGenome(bgArtSeedOf(text)).sum % 3);
  }

  // The text every seeded style grows from: the display name from
  // Preferences, or the app's name before one is set.
  function bgArtSeedText() {
    const name = typeof prefsCache !== "undefined" && prefsCache && prefsCache.display_name;
    return bgArtSeedOf(name);
  }

  // --- the styles -----------------------------------------------------------------
  //
  // A canvas style is a factory `(p, ctx) => { init, frame(t), background,
  // pixelDensity?, settle?, seeded? }`. `background` says what a frame starts
  // from: "wash" paints a translucent rect over the last frame so marks leave
  // trails (the waves), "clear" wipes it, "keep" leaves it (the mycelium
  // accumulates). `settle` runs a simulation forward before a still frame.
  //
  // A CSS style is `{ dom: true, mount(layer, ctx, still) }`: it fills the
  // layer element with its own elements; the runtime adds `is-moving` when it
  // should move.

  const BG_ART_BUILDERS = {
    // Curtains of light. Each band is a row of vertical rays, one per backing
    // column, whose height and brightness follow two noise fields: one slow
    // (the folds of the curtain, drifting sideways) and one fine (the
    // striations). Each ray's colour runs from the band's hue at its bright
    // lower edge to a cooler, fainter hue at its top, the way an aurora does.
    // A scatter of motes drifts up through it. The old aurora was particles on
    // a flow field with a rotating emblem ring at the centre; the ring read as
    // an object in the middle of the page and the particles as dust.
    //
    // **Cost.** The curtain is written pixel by pixel into one reused
    // ImageData at a fifth of the pixel density (a twenty-fifth of the
    // pixels; the compositor's upscale is the blur a curtain wants anyway),
    // and only the rows the curtain touched this frame or the last are
    // cleared, converted and put back. The first version drew each ray as a scaled sprite:
    // about 400 `drawImage` calls a frame, 7.7ms in the dark theme, most of it
    // per-call overhead. Each ray's colour profile is a lookup table built once.
    aurora(p, ctx) {
      // Half that again vertically: a ray changes slowly along its length,
      // so ninety rows carry the same curtain as a hundred and eighty, and
      // the per-pixel loop below is the whole cost of this style.
      const PD = 0.2, PDY = 0.1;
      const OFFSETS = [-26, 18, 52];
      const LUT = 96; // steps in a ray's colour profile, top to bottom
      let W = 0, H = 0, bw = 0, bh = 0;
      let img = null, px = null, acc = null;
      let prevTop = 0, prevBottom = -1;
      const bands = [];
      let n = 0, mx, my, mz, mph, mhue;
      const moteFill = [];
      const light = ctx.dark ? 68 : 50;
      const sat = ctx.dark ? 85 : 72;
      const profile = (hue) => bgAuroraProfile(hue, LUT, light, sat, ctx.dark);
      return {
        background: "clear",
        pixelDensity: PD,
        pixelDensityY: PDY,
        darkCap: 0.1,
        lightFloor: 0.35,
        // The curtain's noise and the motes (0.12 to 0.37 px a frame) move
        // slowly: 15 frames a second show the same sky at half the per-pixel
        // loops (L-ui-modernisation-20). `k` is how many of the old frames one
        // draw stands for, so the clock and the motes keep their speed.
        fps: 15,
        init() {
          W = p.width; H = p.height;
          const canvas = p.drawingContext.canvas;
          bw = canvas.width; bh = canvas.height;
          img = p.drawingContext.createImageData(bw, bh);
          px = img.data;
          acc = new Float32Array(bw * bh * 4);
          for (let i = 0; i < OFFSETS.length; i++) {
            bands.push({
              lut: profile(ctx.baseHue + OFFSETS[i]),
              y: 0.34 + i * 0.13 + p.random(-0.03, 0.03),
              amp: 0.16 + p.random(0.05),
              h: 0.34 + p.random(0.12),
              seed: p.random(1000),
              drift: (p.random() < 0.5 ? -1 : 1) * p.random(0.03, 0.06),
              alpha: (ctx.dark ? 1.4 : 0.9) * (i === 1 ? 1 : 0.8),
            });
            moteFill.push(bgHsla(ctx.baseHue + OFFSETS[i], 70, ctx.dark ? 82 : 45, ctx.dark ? 0.9 : 0.7));
          }
          n = Math.max(12, Math.round(56 * ctx.density));
          mx = new Float32Array(n); my = new Float32Array(n);
          mz = new Float32Array(n); mph = new Float32Array(n);
          mhue = new Uint8Array(n);
          for (let i = 0; i < n; i++) {
            mx[i] = p.random(W); my[i] = p.random(H); mz[i] = p.random(0.3, 1);
            mph[i] = p.random(Math.PI * 2); mhue[i] = i % OFFSETS.length;
          }
        },
        frame(t) {
          const g = p.drawingContext;
          const k = Math.min(30, bgArtFrameRate()) / Math.min(15, bgArtFrameRate());
          t *= k;
          // Only the rows written last frame hold anything to clear.
          if (prevBottom >= prevTop) acc.fill(0, prevTop * bw * 4, (prevBottom + 1) * bw * 4);
          let rowTop = bh, rowBottom = -1;
          const add = ctx.dark; // light adds up in the dark, layers like ink in the light
          for (let bi = 0; bi < bands.length; bi++) {
            const b = bands[bi];
            const lut = b.lut;
            for (let x = 0; x < bw; x++) {
              const nx = x / bw;
              // Fade the curtain out at both edges so it hangs in the sky
              // rather than being cut off by the window.
              const edge = Math.min(1, nx * 5, (1 - nx) * 5);
              if (edge <= 0) continue;
              const fold = bgFlow(b.seed + nx * 2.4 + t * b.drift, t * 0.3);
              // The envelope (where the curtain is bright) and the rays inside
              // it: forty noise cycles across the window, a ray every few
              // columns, each its own height.
              const fine = bgFlow(b.seed + 40 + nx * 7 - t * 0.12, t * 0.5);
              const ray = bgFlow(b.seed + 90 + nx * 40 + t * b.drift * 4, t * 0.25);
              let a = fine * fine * 1.9 * b.alpha * edge * (0.45 + fold) * (0.35 + 0.9 * ray);
              if (a < 0.02) continue;
              if (a > 1) a = 1;
              const base = (b.y + (fold - 0.5) * b.amp + Math.sin(nx * 5 + t * 0.7 + b.seed) * 0.015) * bh;
              const h = b.h * bh * (0.45 + fine * 0.5 + ray * 0.45);
              const top = base - h * 0.9;
              const y0 = Math.max(0, Math.ceil(top)), y1 = Math.min(bh - 1, Math.floor(top + h));
              if (y0 < rowTop) rowTop = y0;
              if (y1 > rowBottom) rowBottom = y1;
              const scale = (LUT - 1) / h;
              for (let y = y0; y <= y1; y++) {
                const k = ((y - top) * scale) | 0;
                const l = k * 4;
                const sa = lut[l + 3] * a;
                if (sa < 0.004) continue;
                const o = (y * bw + x) * 4;
                if (add) {
                  acc[o] += lut[l] * a; acc[o + 1] += lut[l + 1] * a;
                  acc[o + 2] += lut[l + 2] * a; acc[o + 3] += sa;
                } else {
                  const keep = 1 - sa;
                  acc[o] = lut[l] * a + acc[o] * keep;
                  acc[o + 1] = lut[l + 1] * a + acc[o + 1] * keep;
                  acc[o + 2] = lut[l + 2] * a + acc[o + 2] * keep;
                  acc[o + 3] = sa + acc[o + 3] * keep;
                }
              }
            }
          }
          // Premultiplied to straight alpha, for ImageData, over this frame's
          // rows and last frame's (which may need clearing to nothing).
          const r0 = Math.min(rowTop, prevTop), r1 = Math.max(rowBottom, prevBottom);
          prevTop = rowTop; prevBottom = rowBottom;
          for (let o = r0 * bw * 4, end = (r1 + 1) * bw * 4; o < end; o += 4) {
            const al = acc[o + 3];
            if (al <= 0.002) { px[o + 3] = 0; continue; }
            const A = al < 1 ? al : 1;
            const inv = 1 / al; // the profile is already in 0..255
            px[o] = acc[o] * inv; px[o + 1] = acc[o + 1] * inv; px[o + 2] = acc[o + 2] * inv;
            px[o + 3] = A * 255;
          }
          if (r1 >= r0) g.putImageData(img, 0, 0, 0, r0, bw, r1 - r0 + 1);
          // Motes: at a fifth of the density each is about one soft backing
          // pixel, a speck of light rather than a hard dot.
          g.globalCompositeOperation = ctx.dark ? "lighter" : "source-over";
          let lastHue = -1;
          for (let i = 0; i < n; i++) {
            const z = mz[i];
            my[i] -= (0.12 + z * 0.25) * k;
            mx[i] += (bgFlow(mx[i] * 0.004 + t * 0.2, my[i] * 0.004) - 0.5) * 0.8 * k;
            if (my[i] < -8) { my[i] = H + 8; mx[i] = p.random(W); }
            if (mx[i] < -8) mx[i] = W + 8;
            else if (mx[i] > W + 8) mx[i] = -8;
            if (mhue[i] !== lastHue) { lastHue = mhue[i]; g.fillStyle = moteFill[lastHue]; }
            g.globalAlpha = (0.55 + 0.45 * Math.sin(t * 6 * z + mph[i])) * z;
            const s = 5 + z * 4;
            g.fillRect(mx[i] - s / 2, my[i] - s / 2, s, s);
          }
          g.globalAlpha = 1;
          g.globalCompositeOperation = "source-over";
        },
      };
    },

    // Layered scrolling sine waves, looking as they did (the owner likes
    // them): the same layers, curves, colours and trail wash. What changed is
    // only the cost: the colours are built once (the exact string p5's
    // `color(...).toString()` gave, see bgP5Rgba), the curves go straight to
    // the canvas as one path each instead of through p5's vertex list, which
    // allocated per vertex, and the canvas is at half the pixel density: the
    // waves are translucent fills with no line in them, and the compositor's
    // upscale softens their edges by one pixel, which is the only difference.
    waves(p, ctx) {
      let fills = [];
      let layers = 0;
      return {
        background: "wash",
        pixelDensity: 0.5,
        // A crest moves under a pixel a frame (INBOX 1436): 15 frames a second.
        fps: 15,
        init() {
          // Five layers at full intensity, fewer at less.
          layers = Math.max(2, Math.round(5 * ctx.density));
          fills = [];
          for (let l = 0; l < layers; l++) {
            const hue = (ctx.baseHue + l * 12) % 360;
            fills.push(bgP5Rgba(hue, 62, ctx.dark ? 55 : 58, 0.16));
          }
        },
        frame(t0) {
          const g = p.drawingContext;
          const W = p.width, H = p.height;
          const t = t0 * (Math.min(30, bgArtFrameRate()) / Math.min(15, bgArtFrameRate()));
          for (let l = 0; l < layers; l++) {
            const yBase = H * (0.35 + l * 0.13);
            const amp = 26 + l * 10;
            g.fillStyle = fills[l];
            g.beginPath();
            g.moveTo(0, H);
            for (let x = 0; x <= W; x += 14) {
              const y = yBase + Math.sin(x * 0.006 + t * (0.6 + l * 0.18) + l) * amp
                + Math.sin(x * 0.013 - t * 0.4) * (amp * 0.35);
              g.lineTo(x, y);
            }
            // The last step stopped short of the right edge (x is a multiple
            // of 14), which left a sliver of the window uncovered at every
            // width but a multiple of 14: the curve is carried on to the edge.
            if (W % 14) {
              g.lineTo(W, yBase + Math.sin(W * 0.006 + t * (0.6 + l * 0.18) + l) * amp
                + Math.sin(W * 0.013 - t * 0.4) * (amp * 0.35));
            }
            g.lineTo(W, H);
            g.closePath();
            g.fill();
          }
        },
      };
    },

    // Glass bubbles rising at three depths. Each bubble is a pre-rendered
    // image (made once, here); near bubbles are large, quick and out of
    // focus, far ones small, slow and soft, the middle ones in focus: a
    // coloured rim, a clear centre, a highlight and a reflection. Each rises,
    // sways on its own period and wobbles.
    //
    // **Cost.** A frame clears only where each bubble was (its last box, not
    // the window) and copies two dozen images: under a millisecond in a
    // software canvas at 1440x900. The version before this was the same
    // images as seventy-two CSS-animated elements, which cost the page
    // nothing but kept the compositor redrawing at the display's full rate:
    // the whole browser spent about a core on it (1,000ms of CPU a second
    // against 150 with the art off, in software compositing, bgartcost.js),
    // more than any canvas style.
    bubbles(p, ctx) {
      let W = 0, H = 0, n = 0, secs = 0;
      let bx, by, br, bspeed, bdx, bsw, bsp, bww, bwp, balpha, bimg;
      let last = null; // each bubble's last drawn box: x, y, w, h
      const images = [];
      return {
        background: "keep",
        lightFloor: 0.3,
        // The fastest bubble rises 0.72 pixels a frame at 30 (INBOX 1436):
        // `dt` is in seconds, so 15 frames a second move the same.
        fps: 15,
        init() {
          W = p.width; H = p.height;
          const rand = bgRandom(Math.round(ctx.baseHue * 1000) + 7);
          const L = ctx.dark ? 62 : 52;
          const SPRITE = 160;
          const glass = (hue) => bgSprite(SPRITE, SPRITE, (g, w) => {
            const r = w / 2;
            const body = g.createRadialGradient(r, r, r * 0.1, r, r, r);
            body.addColorStop(0, bgHsla(hue, 70, L, 0.04));
            body.addColorStop(0.62, bgHsla(hue, 70, L, 0.1));
            body.addColorStop(0.86, bgHsla(hue + 18, 75, L, 0.34));
            body.addColorStop(0.96, bgHsla(hue + 30, 80, L - 6, 0.55));
            body.addColorStop(1, bgHsla(hue + 30, 80, L, 0));
            g.fillStyle = body;
            g.beginPath(); g.arc(r, r, r, 0, Math.PI * 2); g.fill();
            // The iridescent side: a second tint pooled at the lower right.
            const film = g.createRadialGradient(r * 1.35, r * 1.35, 0, r * 1.35, r * 1.35, r * 0.9);
            film.addColorStop(0, bgHsla(hue + 60, 75, L + 8, 0.22));
            film.addColorStop(1, bgHsla(hue + 60, 75, L + 8, 0));
            g.fillStyle = film;
            g.beginPath(); g.arc(r, r, r * 0.97, 0, Math.PI * 2); g.fill();
            const hx = r * 0.62, hy = r * 0.56;
            const spec = g.createRadialGradient(hx, hy, 0, hx, hy, r * 0.32);
            spec.addColorStop(0, `rgba(255,255,255,${ctx.dark ? 0.7 : 0.9})`);
            spec.addColorStop(1, "rgba(255,255,255,0)");
            g.fillStyle = spec;
            g.beginPath(); g.arc(hx, hy, r * 0.32, 0, Math.PI * 2); g.fill();
            g.strokeStyle = `rgba(255,255,255,${ctx.dark ? 0.28 : 0.5})`;
            g.lineWidth = r * 0.04;
            g.beginPath(); g.arc(r, r, r * 0.8, Math.PI * 0.15, Math.PI * 0.45); g.stroke();
          });
          const bokeh = (hue) => bgSprite(SPRITE / 2, SPRITE / 2, (g, w) => {
            const r = w / 2;
            const body = g.createRadialGradient(r, r, 0, r, r, r);
            body.addColorStop(0, bgHsla(hue, 70, L, 0.3));
            body.addColorStop(0.7, bgHsla(hue, 70, L, 0.22));
            body.addColorStop(0.9, bgHsla(hue, 70, L, 0.1));
            body.addColorStop(1, bgHsla(hue, 70, L, 0));
            g.fillStyle = body;
            g.fillRect(0, 0, w, w);
          });
          const hues = [0, 32, -34].map((o) => ctx.baseHue + o);
          for (const h of hues) images.push(glass(h));
          for (const h of hues) images.push(bokeh(h));
          n = Math.max(6, Math.round(24 * ctx.density));
          const f = () => new Float32Array(n);
          bx = f(); by = f(); br = f(); bspeed = f(); bdx = f(); bsw = f(); bsp = f();
          bww = f(); bwp = f(); balpha = f(); bimg = new Uint8Array(n);
          last = new Float32Array(n * 4);
          for (let i = 0; i < n; i++) {
            // Far to near in order, so near bubbles paint on top.
            const z = i / n;
            const r = 10 + z * z * 88;
            const blurred = z < 0.3 || z > 0.86;
            const kind = Math.floor(rand() * 3);
            br[i] = r;
            bx[i] = (rand() * 1.04 - 0.02) * W;
            // Anywhere on its way up, so the window starts full.
            by[i] = rand() * (H + r * 2) - r;
            // 0.12 to 0.72 pixels a frame at 30 frames a second.
            bspeed[i] = (0.12 + z * 0.6) * 30;
            bdx[i] = (8 + rand() * 26) * (0.4 + z);
            bsw[i] = Math.PI / (4 + rand() * 5);
            bsp[i] = rand() * Math.PI * 2;
            bww[i] = Math.PI / (1.3 + rand() * 0.6);
            bwp[i] = rand() * Math.PI * 2;
            bimg[i] = blurred ? 3 + kind : kind;
            balpha[i] = blurred ? (z < 0.3 ? 0.55 + z : 0.6) : 0.95;
          }
        },
        frame() {
          const g = p.drawingContext;
          const dt = 1 / Math.min(15, bgArtFrameRate());
          secs += dt;
          // Clear each bubble's last box (a pixel wider for the smoothing).
          for (let i = 0; i < n; i++) {
            const o = i * 4;
            if (last[o + 2]) g.clearRect(last[o] - 1, last[o + 1] - 1, last[o + 2] + 2, last[o + 3] + 2);
          }
          for (let i = 0; i < n; i++) {
            const r = br[i];
            by[i] -= bspeed[i] * dt;
            if (by[i] < -r * 1.1) { by[i] = H + r * 1.1; bx[i] = (bgRand() * 1.04 - 0.02) * W; }
            const x = bx[i] + Math.sin(secs * bsw[i] + bsp[i]) * bdx[i];
            // The wobble: wider as it is shorter and back, 3.5% each way.
            const wob = Math.sin(secs * bww[i] + bwp[i]) * 0.035;
            const w = r * 2 * (1 + wob), h = r * 2 * (1 - wob);
            const left = x - w / 2, top = by[i] - h / 2;
            g.globalAlpha = balpha[i];
            g.drawImage(images[bimg[i]], left, top, w, h);
            const o = i * 4;
            last[o] = left; last[o + 1] = top; last[o + 2] = w; last[o + 3] = h;
          }
          g.globalAlpha = 1;
        },
      };
    },

    // A living mesh gradient: a handful of large soft colour fields drifting
    // on slow crossed paths (each axis its own period, so each field traces a
    // Lissajous-like loop) over a tinted ground.
    //
    // **Cost.** Everything here is soft, so it is drawn on a canvas at a
    // fifth of the pixel density (288 by 180 backing pixels at 1440x900; an
    // eighth showed the upscale's grid) and the compositor's upscale is the
    // blur the fields want anyway: a frame is one tinted fill and seven small
    // sprite copies into fifty thousand pixels. And it moves so slowly (a field crosses a few pixels a frame at
    // most) that fifteen frames a second look the same as sixty. The version
    // before this was seven CSS-animated elements up to 120vmax across,
    // composited at the display's full rate: no page work, but the whole
    // browser spent a core on it (1,000ms of CPU a second against 150 with the
    // art off, measured in software compositing by bgartcost.js), more than
    // any canvas style.
    mesh(p, ctx) {
      const offsets = [0, 38, -34, 74, -68, 16, 150];
      const fields = [];
      let ground = "", W = 0, H = 0, secs = 0;
      return {
        background: "keep",
        pixelDensity: 0.2,
        fps: 15,
        darkCap: 0.05,
        lightFloor: 0.55,
        init() {
          W = p.width; H = p.height;
          const rand = bgRandom(Math.round(ctx.baseHue * 1000) + 3);
          ground = bgHsla(ctx.baseHue, ctx.dark ? 35 : 45, ctx.dark ? 13 : 95, 1);
          const n = bgClamp(Math.round(4 + 3 * ctx.density), 4, offsets.length);
          const l = ctx.dark ? 42 : 70;
          const vmax = Math.max(W, H) / 100;
          for (let i = 0; i < n; i++) {
            const hue = ctx.baseHue + offsets[i];
            // The far hues are quieter, so the accent stays the lead.
            const sat = Math.abs(offsets[i]) > 60 ? 50 : 75;
            const r = (38 + rand() * 22) * vmax; // radius
            const cx = (0.2 + rand() * 0.6) * W, cy = (0.2 + rand() * 0.6) * H; // centre
            const ax = (0.18 + rand() * 0.2) * W, ay = (0.16 + rand() * 0.18) * H; // reach
            // A full swing each way takes 20 to 45 seconds.
            const wx = Math.PI / (20 + rand() * 25), wy = Math.PI / (22 + rand() * 25);
            const px = rand() * Math.PI * 2, py = rand() * Math.PI * 2;
            // The field: a radial gradient, strong at the centre, half way at
            // half the radius, gone at the edge, painted once at about the
            // size it is drawn (from 64 pixels, the upscale showed a grid).
            const sprite = bgSprite(256, 256, (g, w) => {
              const c = w / 2;
              const grad = g.createRadialGradient(c, c, 0, c, c, c);
              grad.addColorStop(0, bgHsla(hue, sat, l, ctx.dark ? 0.75 : 0.8));
              grad.addColorStop(0.5, bgHsla(hue, sat, l, ctx.dark ? 0.3 : 0.32));
              grad.addColorStop(1, bgHsla(hue, sat, l, 0));
              g.fillStyle = grad;
              g.fillRect(0, 0, w, w);
            });
            fields.push({ sprite, r, cx, cy, ax, ay, wx, wy, px, py });
          }
        },
        frame() {
          const g = p.drawingContext;
          // Seconds, at whatever rate the loop runs, so the drift keeps its
          // speed at 20 frames a second as at 30.
          secs += 1 / Math.min(15, bgArtFrameRate());
          g.fillStyle = ground;
          // Past the edges: the backing size is rounded, and a part-covered
          // last row showed as a line along the bottom.
          g.fillRect(0, 0, W + 10, H + 10);
          for (let i = 0; i < fields.length; i++) {
            const f = fields[i];
            const x = f.cx + Math.sin(secs * f.wx + f.px) * f.ax;
            const y = f.cy + Math.sin(secs * f.wy + f.py) * f.ay;
            g.drawImage(f.sprite, x - f.r, y - f.r, f.r * 2, f.r * 2);
          }
        },
      };
    },

    // **The light end** (Brief 95, INBOX 858: "varied from simple, to complex,
    // heavy, and light"). Four styles drawn for cost first: each is a handful
    // of canvas calls a frame into a small backing store, at a low frame rate,
    // with every colour and sprite built in `init`. Their measured frame costs
    // are in `BG_ART_COST` below.
    //
    // Dusk: a sky graded from the accent's deep to a pale horizon, and a glow
    // that breathes and drifts along the horizon. A tenth of the pixel density
    // (144 by 90 backing pixels at 1440x900) and ten frames a second: the
    // compositor's upscale is the softness a sky wants, and a frame is one
    // stretched one-pixel-wide strip and one sprite copy.
    dusk(p, ctx) {
      let sky = null, glow = null, W = 0, H = 0, secs = 0;
      return {
        background: "keep",
        pixelDensity: 0.1,
        // The glow crosses 4 pixels a draw at 5 frames a second, 0.4 of this
        // canvas's own: the compositor's upscale shows no step (INBOX 1436).
        fps: 5,
        darkCap: 0.05,
        lightFloor: 0.55,
        init() {
          W = p.width; H = p.height;
          const h = ctx.baseHue;
          sky = bgSprite(1, 64, (g) => {
            const grad = g.createLinearGradient(0, 0, 0, 64);
            grad.addColorStop(0, bgHsla(h + 20, ctx.dark ? 45 : 50, ctx.dark ? 9 : 93, 1));
            grad.addColorStop(0.6, bgHsla(h, ctx.dark ? 40 : 55, ctx.dark ? 16 : 90, 1));
            grad.addColorStop(1, bgHsla(h - 30, ctx.dark ? 50 : 65, ctx.dark ? 24 : 86, 1));
            g.fillStyle = grad;
            g.fillRect(0, 0, 1, 64);
          });
          glow = bgSprite(64, 64, (g) => {
            const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
            grad.addColorStop(0, bgHsla(h - 40, 70, ctx.dark ? 40 : 75, ctx.dark ? 0.6 : 0.7));
            grad.addColorStop(1, bgHsla(h - 40, 70, ctx.dark ? 40 : 75, 0));
            g.fillStyle = grad;
            g.fillRect(0, 0, 64, 64);
          });
        },
        frame() {
          const g = p.drawingContext;
          secs += 1 / Math.min(5, bgArtFrameRate());
          g.drawImage(sky, 0, 0, W + 20, H + 20);
          const r = Math.max(W, H) * (0.35 + 0.05 * Math.sin(secs * 0.3)) * (0.7 + 0.3 * ctx.density);
          const x = W * (0.5 + 0.3 * Math.sin(secs * 0.05));
          g.drawImage(glow, x - r, H * 0.95 - r, r * 2, r * 2);
        },
      };
    },

    // Ripples: rings widening and fading from a few points, as rain on still
    // water seen from above. At most eight at once, each three strokes of one
    // circle; half the pixel density, twenty frames a second at most.
    ripples(p, ctx) {
      const N = 8;
      const rx = new Float32Array(N), ry = new Float32Array(N), age = new Float32Array(N), life = new Float32Array(N);
      let ink = "", W = 0, H = 0, rand = Math.random;
      const respawn = (i) => {
        rx[i] = rand() * W; ry[i] = rand() * H;
        life[i] = 5 + rand() * 4; age[i] = -rand() * 3;
      };
      return {
        background: "clear",
        pixelDensity: 0.5,
        fps: 20,
        darkCap: 0.22,
        lightFloor: 0.2,
        init() {
          W = p.width; H = p.height;
          rand = bgRandom(Math.round(ctx.baseHue * 7) + 11);
          ink = bgHsla(ctx.baseHue, 60, ctx.dark ? 60 : 22, 1);
          for (let i = 0; i < N; i++) { respawn(i); age[i] = rand() * life[i]; }
        },
        frame() {
          const g = p.drawingContext;
          const n = Math.max(3, Math.round(N * ctx.density));
          const step = 1 / Math.min(20, bgArtFrameRate());
          g.strokeStyle = ink;
          g.lineWidth = 2.5;
          for (let i = 0; i < n; i++) {
            age[i] += step;
            if (age[i] > life[i]) respawn(i);
            if (age[i] < 0) continue;
            const k = age[i] / life[i];
            for (let ring = 0; ring < 3; ring++) {
              const r = (k * 180) - ring * 22;
              if (r <= 2) continue;
              g.globalAlpha = (1 - k) * (1 - ring * 0.25);
              g.beginPath();
              g.arc(rx[i], ry[i], r, 0, Math.PI * 2);
              g.stroke();
            }
          }
          g.globalAlpha = 1;
        },
      };
    },

    // Fireflies: soft lights wandering on a slow noise field, each pulsing on
    // its own period. One glow sprite made once, copied per light with a
    // `globalAlpha`; positions in typed arrays.
    fireflies(p, ctx) {
      const MAX = 48;
      const fx = new Float32Array(MAX), fy = new Float32Array(MAX), fp = new Float32Array(MAX), fs = new Float32Array(MAX);
      let sprite = null, W = 0, H = 0, n = 0, secs = 0;
      return {
        background: "clear",
        pixelDensity: 0.5,
        // A light moves 0.5 to 1.1 pixels a frame at 20 (INBOX 1436): 15 a
        // second, each draw carrying a third more motion.
        fps: 15,
        darkCap: 0.12,
        lightFloor: 0.3,
        init() {
          W = p.width; H = p.height;
          const rand = bgRandom(Math.round(ctx.baseHue * 13) + 5);
          n = Math.round(16 + 32 * ctx.density);
          for (let i = 0; i < n; i++) {
            fx[i] = rand() * W; fy[i] = rand() * H; fp[i] = rand() * 6.28; fs[i] = 0.6 + rand() * 0.8;
          }
          const hue = ctx.baseHue + 40;
          sprite = bgSprite(32, 32, (g) => {
            const grad = g.createRadialGradient(16, 16, 0, 16, 16, 16);
            grad.addColorStop(0, bgHsla(hue, 90, ctx.dark ? 75 : 45, 1));
            grad.addColorStop(0.25, bgHsla(hue, 90, ctx.dark ? 60 : 50, 0.6));
            grad.addColorStop(1, bgHsla(hue, 90, ctx.dark ? 50 : 55, 0));
            g.fillStyle = grad;
            g.fillRect(0, 0, 32, 32);
          });
        },
        frame() {
          const g = p.drawingContext;
          secs += 1 / Math.min(15, bgArtFrameRate());
          const k = Math.min(20, bgArtFrameRate()) / Math.min(15, bgArtFrameRate());
          for (let i = 0; i < n; i++) {
            const a = bgFlow(i * 0.37, secs * 0.05) * 6.28;
            fx[i] += Math.cos(a) * fs[i] * 0.8 * k;
            fy[i] += (Math.sin(a) * fs[i] * 0.8 - 0.1) * k;
            if (fx[i] < -20) fx[i] += W + 40; else if (fx[i] > W + 20) fx[i] -= W + 40;
            if (fy[i] < -20) fy[i] += H + 40; else if (fy[i] > H + 20) fy[i] -= H + 40;
            g.globalAlpha = 0.25 + 0.75 * Math.max(0, Math.sin(secs * fs[i] + fp[i]));
            const s = 10 + fs[i] * 10;
            g.drawImage(sprite, fx[i] - s, fy[i] - s, s * 2, s * 2);
          }
          g.globalAlpha = 1;
        },
      };
    },

    // Rain: fine slanted streaks at two depths, the far ones slower and
    // fainter. Every streak of a depth is one segment in one path, stroked
    // once: two strokes a frame however many drops.
    rain(p, ctx) {
      const MAX = 220;
      const dx = new Float32Array(MAX), dy = new Float32Array(MAX), dv = new Float32Array(MAX);
      const inks = [];
      let W = 0, H = 0, n = 0;
      return {
        background: "clear",
        pixelDensity: 0.5,
        fps: 30,
        darkCap: 0.1,
        lightFloor: 0.35,
        init() {
          W = p.width; H = p.height;
          const rand = bgRandom(Math.round(ctx.baseHue * 17) + 3);
          n = Math.round(80 + 140 * ctx.density);
          for (let i = 0; i < n; i++) {
            dx[i] = rand() * W; dy[i] = rand() * H; dv[i] = i % 2 ? 9 + rand() * 4 : 5 + rand() * 3;
          }
          inks.length = 0;
          inks.push(bgHsla(ctx.baseHue, 40, ctx.dark ? 60 : 45, ctx.dark ? 0.3 : 0.28));
          inks.push(bgHsla(ctx.baseHue, 50, ctx.dark ? 70 : 40, ctx.dark ? 0.55 : 0.45));
        },
        frame() {
          const g = p.drawingContext;
          const step = 30 / Math.min(30, bgArtFrameRate());
          g.lineWidth = 1.2;
          for (let depth = 0; depth < 2; depth++) {
            g.strokeStyle = inks[depth];
            g.beginPath();
            for (let i = depth; i < n; i += 2) {
              dy[i] += dv[i] * step;
              dx[i] += dv[i] * step * 0.18;
              if (dy[i] > H + 20) { dy[i] = -20; dx[i] = (dx[i] * 7.31) % W; }
              if (dx[i] > W) dx[i] -= W;
              const len = dv[i] * 2.2;
              g.moveTo(dx[i], dy[i]);
              g.lineTo(dx[i] - len * 0.18, dy[i] - len);
            }
            g.stroke();
          }
        },
      };
    },

    // Wander: pen strokes that walk. A few strokes (the accent's hue and two
    // offsets from it) each take a handful of small random steps a frame, each
    // frame's steps one path onto a canvas that is never cleared, so the drawing
    // grows as it goes. A stroke that reaches the window's edge turns back. Old
    // marks go by a faint clear every few seconds (`destination-out`, one
    // fillRect), not a redraw: a frame is a few line segments and nothing
    // else. The pen keeps a little of its last heading, so it travels instead of
    // shivering in place. Still: a finished drawing (`settle` walks it ahead).
    wander(p, ctx) {
      const MAX = 6, STEPS = 7, LIFE = 2600;
      const px = new Float32Array(MAX), py = new Float32Array(MAX);
      const vx = new Float32Array(MAX), vy = new Float32Array(MAX), age = new Int32Array(MAX);
      const inks = [];
      let W = 0, H = 0, n = 0, rand = Math.random, fadeEvery = 80;
      const respawn = (i) => {
        px[i] = W * (0.1 + 0.8 * rand()); py[i] = H * (0.1 + 0.8 * rand());
        vx[i] = 0; vy[i] = 0; age[i] = 0;
      };
      // One frame's steps for every stroke: a path per stroke, stroked once.
      const walk = (g) => {
        g.lineWidth = 2;
        for (let i = 0; i < n; i++) {
          g.strokeStyle = inks[i % inks.length];
          g.beginPath();
          g.moveTo(px[i], py[i]);
          for (let s = 0; s < STEPS; s++) {
            vx[i] = vx[i] * 0.82 + (rand() - 0.5) * 3.2;
            vy[i] = vy[i] * 0.82 + (rand() - 0.5) * 3.2;
            vx[i] = bgTurnBack(px[i], vx[i], 0, W);
            vy[i] = bgTurnBack(py[i], vy[i], 0, H);
            px[i] += vx[i]; py[i] += vy[i];
            g.lineTo(px[i], py[i]);
          }
          g.stroke();
          if (++age[i] > LIFE) respawn(i);
        }
      };
      return {
        background: "keep",
        pixelDensity: 0.5,
        fps: 20,
        darkCap: 0.14,
        lightFloor: 0.3,
        init() {
          W = p.width; H = p.height;
          rand = bgRandom(Math.round(ctx.baseHue * 19) + 23);
          n = Math.max(3, Math.round(MAX * (0.5 + 0.5 * ctx.density)));
          inks.length = 0;
          for (const off of [0, 40, -40]) inks.push(bgHsla(ctx.baseHue + off, ctx.dark ? 70 : 62, ctx.dark ? 66 : 42, ctx.dark ? 0.7 : 0.6));
          for (let i = 0; i < n; i++) respawn(i);
          fadeEvery = Math.round(Math.min(20, bgArtFrameRate()) * 4);
        },
        settle() {
          const g = p.drawingContext;
          for (let i = 0; i < 70; i++) walk(g);
        },
        frame() {
          const g = p.drawingContext;
          walk(g);
          // Every few seconds the drawing loses a tenth of its ink.
          if (p.frameCount % fadeEvery === 0) {
            g.globalCompositeOperation = "destination-out";
            g.globalAlpha = 0.1;
            g.fillRect(0, 0, W, H);
            g.globalAlpha = 1;
            g.globalCompositeOperation = "source-over";
          }
        },
      };
    },

    // Drift: value noise as slow weather. Three octaves of hashed-lattice noise
    // (`bgFbmRow`) mapped through a table of colours between a dark and a light
    // tone of the accent forty degrees apart, written into one reused
    // ImageData at an eighth of the window a side, and put on a canvas the
    // compositor stretches (never `drawImage`). The field slides slowly across
    // the lattice; only a third of the rows are recomputed a frame, at twelve
    // frames a second, so the whole picture is refreshed four times a second.
    drift(p, ctx) {
      const LUT = new Uint32Array(256);
      let img = null, px = null, row = null, lat = null, bw = 0, bh = 0, ox = 0, oy = 0, phase = 0;
      return {
        background: "keep",
        pixelDensity: 0.125,
        fps: 12,
        darkCap: 0.06,
        lightFloor: 0.6,
        init() {
          const g = p.drawingContext;
          bw = p.canvas.width; bh = p.canvas.height;
          img = g.createImageData(bw, bh);
          px = new Uint32Array(img.data.buffer);
          const seed = Math.round(ctx.baseHue * 31) + 7;
          lat = bgLattice(seed);
          row = new Uint8Array(bw);
          ox = (seed % 97) * 0.7; oy = (seed % 53) * 0.9;
          // The tones: dark mode adds light (deep to glowing), light mode lays ink
          // (pale wash to a mid tone), both capped by the runtime's luminance rules.
          const lo = bgHslToRgb(ctx.baseHue, ctx.dark ? 50 : 55, ctx.dark ? 9 : 80);
          const hi = bgHslToRgb(ctx.baseHue + 40, ctx.dark ? 60 : 62, ctx.dark ? 30 : 64);
          for (let i = 0; i < 256; i++) {
            const k = i / 255;
            LUT[i] = (255 << 24) | ((lo[2] + (hi[2] - lo[2]) * k) << 16) | ((lo[1] + (hi[1] - lo[1]) * k) << 8) | (lo[0] + (hi[0] - lo[0]) * k);
          }
        },
        settle() {
          for (phase = 0; phase < 3; phase++) this.rows();
        },
        // Rows `phase`, `phase + 3`, ... at the field's present offset.
        rows() {
          const scale = 6 / bw; // about six lattice cells across the window
          for (let y = phase; y < bh; y += 3) {
            bgFbmRow(lat, row, bw, ox, scale, y * scale + oy);
            const at = y * bw;
            for (let x = 0; x < bw; x++) px[at + x] = LUT[row[x]];
          }
        },
        frame() {
          ox += 0.011; oy += 0.004;
          phase = (phase + 1) % 3;
          this.rows();
          p.drawingContext.putImageData(img, 0, 0);
        },
      };
    },
  };

  // --- the runtime ------------------------------------------------------------------
  //
  // No p5. The canvas styles were written against a few of p5's calls, and
  // `bgArtSurface` gives them those they still use (`width`, `height`,
  // `drawingContext`, `random`, `clear`, `pixelDensity`; the noise is
  // `bgFlow`) over a plain canvas, with a loop of its own. p5 cost the art its whole per-frame
  // machinery (about 1MB of allocations every ten seconds in its draw loop
  // alone, measured) and a 1MB script to load for nothing but that.

  let bgArtInstance = null; // the running loop, when a canvas style is moving
  let bgArtLayer = null; // the element a `dom` style or a still frame lives on
  let bgArtMounted = null; // what a `dom` style gave back: { ready, wake(on), stop() }
  let bgArtStillUrl = ""; // the captured still's object URL, revoked when replaced
  let bgArtGeneration = 0; // bumped by every run and halt; a late capture from an old run is dropped
  let bgArtSeedUsed = null; // the name a seeded style grew from, or null
  //: Whether a seeded style on screen grew from a name that has since changed (settings.js asks, after a rename).
  function bgArtSeedStale() {
    return bgArtSeedUsed !== null && bgArtSeedUsed !== bgArtSeedText();
  }
  let bgArtCoverTimer = 0;
  let bgArtBlurTimer = 0;
  let bgArtResizeTimer = 0;
  let bgArtRestart = null; // settings.js's startBgArt, for a resize to call
  let bgArtLastInput = 0;
  // Pictures on their way out: [element, object URL] pairs kept on screen
  // until whatever replaces them is ready, so a theme or accent change swaps
  // one picture for the next instead of flashing the bare page between. A
  // run that is itself replaced before it is ready hands them on.
  let bgArtRetiring = [];
  //: `pointerAt`: the last pointer move, press or touch, for the calm rate.
  const bgArtPaused = { hidden: false, blurred: false, covered: false, idle: false, pointerAt: performance.now() };

  // **A long pause becomes a picture** (INBOX 1436). A pause already stops the
  // loop, but the live canvas stays mounted, holding its bitmap. After
  // `BG_ART_FREEZE_MS` of pause the canvas is captured through the same path a
  // still takes (`bgArtMountStill`: `toBlob`, an object URL, one fixed element
  // with the image as its background) and taken out of the page; the element
  // keeps the style's state (its typed arrays, its seed, its place in time),
  // and a resume puts the canvas back and carries on from there. The kept state
  // includes the canvas bitmap, so the page's memory is not freed, only its
  // layers and its compositor work; restarting the style from its seed instead
  // would free the bitmap but lose the picture the person was looking at.
  const BG_ART_FREEZE_MS = 20000;
  const BG_FREEZE = { pausedAt: 0, timer: 0, frozen: null }; // pausedAt is performance.now() at pause; frozen is { layer, url } while the picture stands in

  // Pure: has this pause lasted long enough, and is it not frozen already?
  function bgArtShouldFreeze(pausedAt, now, frozen) {
    return !frozen && pausedAt > 0 && now - pausedAt >= BG_ART_FREEZE_MS;
  }

  // Idle: no pointer, key or wheel for two minutes. The art holds still
  // until the next one, and carries on from where it was.
  const BG_ART_IDLE_MS = 120000;

  // Thirty frames a second, twenty on a machine that says it is small (four
  // cores or fewer, or four gigabytes of memory or less) or on battery. The
  // motion is per frame, so at twenty it is two thirds as fast rather than
  // jumping to keep up: calmer, and cheaper still.
  const BG_ART_SMALL_MACHINE =
    (navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 4;
  let bgArtOnBattery = false;

  //: No pointer for 30 s: nobody is watching it move, so it draws 12 frames a
  //: second (a style's own per-frame step scales with the rate it asks for).
  //: Keys do not count: typing is not looking.
  const BG_ART_CALM_MS = 30000;
  const BG_ART_CALM_FPS = 12;

  function bgArtCalm() {
    return performance.now() - bgArtPaused.pointerAt > BG_ART_CALM_MS;
  }

  function bgArtFrameRate() {
    const base = BG_ART_SMALL_MACHINE || bgArtOnBattery ? 20 : 30;
    return bgArtCalm() ? Math.min(base, BG_ART_CALM_FPS) : base;
  }

  if (typeof navigator.getBattery === "function") {
    navigator.getBattery().then((battery) => {
      const read = () => { bgArtOnBattery = !battery.charging; };
      read();
      battery.addEventListener("chargingchange", read);
    }).catch(() => {});
  }

  // The surface a canvas style draws on: a canvas at the style's pixel
  // density (at most 1: on a 2x screen, a quarter of the pixels, for marks
  // that sit behind frosted glass at partial opacity), with the few p5 calls
  // the styles use.
  function bgArtSurface(pd, pdY = pd, W = window.innerWidth, H = window.innerHeight) {
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(W * pd));
    canvas.height = Math.max(1, Math.round(H * pdY));
    // `__bgArtCpu` is a measurement hook (scratchpad/ui-sweeps/bgartcost.js):
    // a CPU-backed canvas rasterises on the page's own thread, as it would on
    // a machine without GPU canvas, so the sweep can time that honestly
    // instead of timing a GPU readback. Nothing in the app sets it.
    const g = canvas.getContext("2d", window.__bgArtCpu === true ? { willReadFrequently: true } : undefined);
    g.setTransform(pd, 0, 0, pdY, 0, 0);
    return {
      canvas, width: W, height: H, drawingContext: g, frameCount: 0,
      random: bgRand,
      pixelDensity: () => pd,
      // A quarter-pixel space for path coordinates: `moveTo(x * 4 | 0, ...)` hands the canvas small integers,
      // which are passed as they are; a fractional coordinate is boxed on the heap for every call (about
      // 6 KB a frame of garbage for the constellation's links, L-world-class-391).
      quarter(on) { g.setTransform(on ? pd / 4 : pd, 0, 0, on ? pdY / 4 : pdY, 0, 0); },
      clear() {
        g.setTransform(1, 0, 0, 1, 0, 0);
        g.clearRect(0, 0, canvas.width, canvas.height);
        g.setTransform(pd, 0, 0, pdY, 0, 0);
      },
    };
  }

  function bgArtApplyPause() {
    const b = bgArtPaused;
    const paused = b.hidden || b.blurred || b.covered || b.idle;
    if (bgArtInstance) {
      if (paused && bgArtInstance.isLooping()) bgArtInstance.noLoop();
      else if (!paused && !bgArtInstance.isLooping()) {
        bgArtThaw();
        bgArtInstance.loop();
      }
      if (paused && !BG_FREEZE.pausedAt) {
        BG_FREEZE.pausedAt = performance.now();
        clearTimeout(BG_FREEZE.timer);
        BG_FREEZE.timer = setTimeout(bgArtFreeze, BG_ART_FREEZE_MS);
      } else if (!paused) {
        BG_FREEZE.pausedAt = 0;
        clearTimeout(BG_FREEZE.timer);
      }
    }
    if (bgArtLayer && bgArtLayer.classList.contains("bg-art-layer")) {
      bgArtLayer.classList.toggle("is-paused", paused);
      bgArtMounted?.wake(!paused);
    }
  }

  // The pause has run its time: swap the canvas for its picture. A timer that
  // fires early (a throttled background tab) waits out the rest.
  function bgArtFreeze() {
    BG_FREEZE.timer = 0;
    const inst = bgArtInstance;
    if (!inst || BG_FREEZE.frozen || inst.isLooping() || !BG_FREEZE.pausedAt) return;
    const left = BG_ART_FREEZE_MS - (performance.now() - BG_FREEZE.pausedAt);
    if (!bgArtShouldFreeze(BG_FREEZE.pausedAt, performance.now(), false)) {
      BG_FREEZE.timer = setTimeout(bgArtFreeze, Math.max(250, left));
      return;
    }
    const pausedAt = BG_FREEZE.pausedAt;
    inst.capture(bgArtGeneration, (layer, url) => {
      // Resumed, or replaced, while the picture was encoding: it is not needed.
      if (bgArtInstance !== inst || BG_FREEZE.pausedAt !== pausedAt) {
        layer.remove();
        URL.revokeObjectURL(url);
        return;
      }
      // Take the canvas out only once the picture can be drawn, so there is no
      // frame with neither.
      const done = () => {
        if (bgArtInstance !== inst || BG_FREEZE.pausedAt !== pausedAt) {
          layer.remove();
          URL.revokeObjectURL(url);
          return;
        }
        inst.detach();
        BG_FREEZE.frozen = { layer, url };
      };
      const probe = new Image();
      probe.src = url;
      (probe.decode ? probe.decode() : Promise.resolve()).then(done, done);
    });
  }

  // A resume: the canvas goes back where it was, then the picture goes.
  function bgArtThaw() {
    if (!BG_FREEZE.frozen) return;
    const { layer, url } = BG_FREEZE.frozen;
    BG_FREEZE.frozen = null;
    if (bgArtInstance) bgArtInstance.attach();
    layer.remove();
    URL.revokeObjectURL(url);
  }

  // Is the whole window covered by something opaque? The topmost element at
  // the centre, and each of its ancestors short of <body>, is checked for
  // covering the full viewport with an opaque background and full opacity.
  // A colour this cannot read (a wide-gamut `color()` value, say) counts as
  // not opaque, so the art keeps drawing: a wrong "covered" would freeze art
  // someone can see, a wrong "not covered" only spends a frame.
  function bgArtCovered() {
    const w = window.innerWidth, h = window.innerHeight;
    let el = document.elementFromPoint(w / 2, h / 2);
    while (el && el !== document.body && el !== document.documentElement) {
      const r = el.getBoundingClientRect();
      if (r.left <= 0 && r.top <= 0 && r.right >= w && r.bottom >= h) {
        const cs = getComputedStyle(el);
        const m = /^rgba?\(([^)]*)\)$/.exec(cs.backgroundColor);
        if (m && Number(cs.opacity) >= 1) {
          const parts = m[1].split(/[\s,/]+/).filter(Boolean);
          const alpha = parts.length > 3 ? Number(parts[3]) : 1;
          if (alpha >= 1) return true;
        }
      }
      el = el.parentElement;
    }
    return false;
  }

  // Every two seconds while something moves: covered? idle?
  function bgArtWatch() {
    clearInterval(bgArtCoverTimer);
    bgArtLastInput = performance.now();
    bgArtPaused.hidden = document.hidden;
    bgArtPaused.covered = bgArtCovered();
    bgArtPaused.idle = false;
    bgArtApplyPause();
    bgArtCoverTimer = setInterval(() => {
      const covered = bgArtCovered();
      const idle = performance.now() - bgArtLastInput > BG_ART_IDLE_MS;
      if (covered !== bgArtPaused.covered || idle !== bgArtPaused.idle) {
        bgArtPaused.covered = covered;
        bgArtPaused.idle = idle;
        bgArtApplyPause();
      }
    }, 2000);
  }

  function bgArtRetire() {
    for (const [el, url, mounted] of bgArtRetiring) {
      mounted?.stop();
      el.remove();
      if (url) URL.revokeObjectURL(url);
    }
    bgArtRetiring = [];
  }

  // Stops everything. `handingOver`: a new run is about to start, so the
  // current picture is kept on screen (see bgArtRetiring) rather than removed.
  function bgArtHalt(handingOver = false) {
    bgArtGeneration++;
    clearInterval(bgArtCoverTimer);
    bgArtCoverTimer = 0;
    clearTimeout(BG_FREEZE.timer);
    BG_FREEZE.timer = 0;
    BG_FREEZE.pausedAt = 0;
    if (BG_FREEZE.frozen) {
      // The picture of a paused canvas stands in for it until what replaces it
      // is ready, as a moving canvas does.
      if (handingOver) bgArtRetiring.push([BG_FREEZE.frozen.layer, BG_FREEZE.frozen.url]);
      else {
        BG_FREEZE.frozen.layer.remove();
        URL.revokeObjectURL(BG_FREEZE.frozen.url);
      }
      BG_FREEZE.frozen = null;
    }
    const canvas = document.getElementById("bg-art-canvas");
    if (bgArtInstance) {
      // Handing over, a moving canvas stops but stays on screen until its
      // replacement is ready: a still frame takes most of a second to encode.
      if (handingOver && canvas) bgArtInstance.noLoop();
      else bgArtInstance.remove();
      bgArtInstance = null;
    }
    for (const el of [canvas, document.getElementById("bg-art-twin")]) {
      if (!el) continue;
      if (handingOver) {
        el.id = "";
        bgArtRetiring.push([el, ""]);
      } else {
        el.remove();
      }
    }
    bgArtMounted?.wake(false);
    if (bgArtLayer) bgArtRetiring.push([bgArtLayer, bgArtStillUrl, bgArtMounted]);
    bgArtMounted = null;
    bgArtLayer = null;
    bgArtStillUrl = "";
    if (!handingOver) bgArtRetire();
    bgArtSeedUsed = null;
  }

  // The still path, shared by a still frame and a long pause: encode `source`
  // (a canvas) to a PNG, and hand `done` a fixed element with that image as its
  // background and the image's object URL. `extra` is a CSS background the
  // canvas element itself carried (the constellation's nebula), laid under it.
  // A capture from a run that has since been replaced is dropped.
  function bgArtMountStill(source, gen, extra, done) {
    source.toBlob((blob) => {
      if (gen !== bgArtGeneration || !blob) return;
      const url = URL.createObjectURL(blob);
      const layer = document.createElement("div");
      layer.id = "bg-art-still";
      layer.className = "bg-art-canvas bg-art-still";
      layer.setAttribute("aria-hidden", "true");
      layer.style.backgroundImage = extra ? `url("${url}"), ${extra}` : `url("${url}")`;
      document.body.appendChild(layer);
      done(layer, url);
    }, "image/png");
  }

  // A timestamp gate: the browser offers every display frame, and a frame
  // is drawn only when a thirtieth (or twentieth) of a second has passed.
  // `last` advances by whole intervals, so the rate holds steady instead of
  // drifting down to every other offer at the edge.
  //: **One wake per frame drawn** (L-general-633): the loop took every display frame, 60 a second, to draw 15 or 30.
  //: It sleeps to just short of the next due frame (12 ms early, which the gate allows), so the frame it then takes is the one it draws.
  function bgArtLoop(style, draw) {
    let raf = 0, wait = 0, looping = false, last = 0;
    const again = () => { if (looping) raf = requestAnimationFrame(tick); };
    function tick(now) {
      if (!looping) return;
      // A style may ask for fewer (the mesh moves too slowly to need more than fifteen), never more.
      const interval = 1000 / Math.min(style.fps || 30, bgArtFrameRate());
      if (!last || now - last >= interval - 12) {
        last = last && now - last < interval * 2 ? last + interval : now;
        draw();
      }
      const sleep = Math.floor(last + interval - performance.now() - 12);
      if (sleep >= 8) wait = setTimeout(again, sleep);
      else again();
    }
    return {
      isLooping: () => looping,
      loop() { if (!looping) { looping = true; last = 0; again(); } },
      noLoop() { looping = false; cancelAnimationFrame(raf); clearTimeout(wait); },
    };
  }

  // Mount one style. `o`: { style, dark, accent, density, seedText, still,
  // requested (Movement is explicitly "Moving"), restart }.
  function bgArtRun(o) {
    bgArtHalt(true);
    const retire = bgArtRetire;
    const gen = bgArtGeneration;
    bgArtRestart = o.restart || null;
    const entry = BG_ART_BUILDERS[o.style] || BG_ART_BUILDERS.aurora;
    const ctx = {
      dark: o.dark,
      baseHue: bgColourHue(o.accent),
      density: o.density,
      seedText: o.seedText,
      still: !!o.still,
      requested: !!o.requested,
    };

    if (entry.dom) {
      const layer = document.createElement("div");
      layer.id = "bg-art-layer";
      layer.className = "bg-art-canvas bg-art-layer";
      layer.setAttribute("aria-hidden", "true");
      if (!o.still) layer.classList.add("is-moving");
      if (o.requested) layer.classList.add("is-requested");
      document.body.appendChild(layer);
      bgArtLayer = layer;
      const mounted = (bgArtMounted = entry.mount(layer, ctx, o.still));
      mounted.ready.catch((err) => console.warn("Background failed:", err)).then(() => gen === bgArtGeneration && retire());
      if (!o.still) bgArtWatch();
      return;
    }

    // The factory runs before the surface exists (it only defines), so the
    // style can say what pixel density it wants first.
    let surface = null;
    const shim = {};
    const style = entry(shim, ctx);
    const pd = Math.min(style.pixelDensity || 1, 1, window.devicePixelRatio || 1);
    surface = bgArtSurface(pd, Math.min(style.pixelDensityY || pd, pd));
    Object.assign(shim, surface);
    // Getters rather than copies: the frame counter moves.
    Object.defineProperty(shim, "frameCount", { get: () => surface.frameCount });
    bgArtSeedUsed = style.seeded ? bgArtSeedOf(o.seedText) : null;
    // A second canvas the same size, for a style that cross-fades one
    // picture into the next (the mycelium's generations): the old picture
    // fades by its element's opacity, which costs the page nothing a frame.
    // Only while moving; a still frame is one picture.
    let twin = null;
    if (style.twin && !o.still) {
      const t = bgArtSurface(pd, Math.min(style.pixelDensityY || pd, pd));
      t.canvas.id = "bg-art-twin";
      t.canvas.className = "bg-art-canvas";
      t.canvas.setAttribute("aria-hidden", "true");
      twin = { canvas: t.canvas, g: t.drawingContext, clear: t.clear };
    }
    shim.twin = twin;
    const { canvas, drawingContext: g } = surface;
    canvas.id = "bg-art-canvas";
    canvas.className = "bg-art-canvas";
    canvas.setAttribute("aria-hidden", "true");
    const wash = bgP5Rgba(0, 0, o.dark ? 12 : 98, o.dark ? 0.1 : 0.12);
    kit.state.bgLumCap = o.dark ? style.darkCap || 0 : 0;
    bgLumFloor = o.dark ? 0 : style.lightFloor || 0;
    try {
      style.init();
    } finally {
      kit.state.bgLumCap = 0;
      bgLumFloor = 0;
    }

    if (o.still) {
      // One frame, captured to an image; the canvas is never put in the page
      // and nothing is left running.
      if (style.background === "wash") {
        g.fillStyle = bgP5Rgba(0, 0, o.dark ? 12 : 98, 1);
        g.fillRect(0, 0, surface.width, surface.height);
      }
      if (style.settle) style.settle();
      style.frame(0);
      bgArtMountStill(canvas, gen, "", (layer, url) => {
        bgArtStillUrl = url;
        bgArtLayer = layer;
        retire();
      });
      return;
    }

    document.body.appendChild(canvas);
    if (twin) document.body.appendChild(twin.canvas);
    retire();
    const run = bgArtLoop(style, () => handle.draw());
    const handle = {
      drawingContext: g,
      // Called by the loop through the handle, so a measurement can wrap it
      // (scratchpad/ui-sweeps/bgartcost.js).
      draw() {
        surface.frameCount++;
        if (style.background === "wash") {
          // A translucent wash over the last frame, so marks leave gentle
          // trails instead of hard clears.
          g.fillStyle = wash;
          g.fillRect(0, 0, surface.width, surface.height);
        } else if (style.background === "clear") {
          surface.clear();
        }
        style.frame(surface.frameCount * 0.01);
      },
      isLooping: run.isLooping, loop: run.loop, noLoop: run.noLoop,
      remove() {
        handle.noLoop();
        canvas.remove();
        if (twin) twin.canvas.remove();
      },
      // The long pause (see BG_ART_FREEZE_MS): the picture of what is on
      // screen, the canvas out of the page, the canvas back.
      capture(gen, done) {
        let source = canvas;
        if (twin) {
          // Two generations cross-fading: flatten them as they stand.
          source = document.createElement("canvas");
          source.width = canvas.width; source.height = canvas.height;
          const c = source.getContext("2d");
          for (const el of [canvas, twin.canvas]) {
            const k = /\* ([\d.]+)\)$/.exec(el.style.opacity);
            c.globalAlpha = k ? Number(k[1]) : 1;
            c.drawImage(el, 0, 0);
          }
        }
        bgArtMountStill(source, gen, canvas.style.backgroundImage, done);
      },
      detach() {
        canvas.remove();
        if (twin) twin.canvas.remove();
      },
      attach() {
        if (!canvas.isConnected) document.body.appendChild(canvas);
        if (twin && !twin.canvas.isConnected) document.body.appendChild(twin.canvas);
      },
    };
    bgArtInstance = handle;
    handle.draw();
    bgArtWatch();
  }

  // **What each style costs, measured** (Brief 95): the CPU time of one
  // frame, the draw and the raster it causes, at 1440x900 on a CPU-backed
  // canvas in this project's four-core sandbox (bgartcpu.js: the renderer
  // thread's own time, the least of three runs of 90 frames, the larger of
  // the two themes and of two sweeps). The Settings cards grade them from it:
  // Light under 0.5ms, Medium under 1.2ms, Heavy above; none may pass 2ms.
  const BG_ART_COST = {
    aurora: 0.91, constellation: 1.47, waves: 0.97, bubbles: 1.59, mesh: 1.09, microbes: 1.68,
    mycelium: 0.25, dusk: 0.05, ripples: 0.18, fireflies: 0.38, rain: 0.13, wander: 0.12, drift: 0.41,
  };

  function bgArtTier(style) {
    const ms = BG_ART_COST[style] ?? 2;
    return ms < 0.5 ? "Light" : ms < 1.2 ? "Medium" : "Heavy";
  }

  // One still frame of a style for its Settings card, drawn into `target` (a
  // small canvas). The style is built at its own pixel density over a window
  // three times the card's size (at the window's own size a hairline, the rain
  // or a ripple, scaled down nine times, vanished), and scaled down once: a
  // preview costs one frame per style when the cards are drawn, and nothing
  // after.
  function bgArtPreview(name, o, target) {
    const entry = BG_ART_BUILDERS[name];
    if (!entry) return;
    if (entry.dom) return entry.preview(target, o);
    const shim = {};
    const ctx = { dark: o.dark, baseHue: bgColourHue(o.accent), density: o.density, seedText: o.seedText, still: true };
    const style = entry(shim, ctx);
    const pd = Math.min(style.pixelDensity || 1, 1);
    const surface = bgArtSurface(pd, Math.min(style.pixelDensityY || pd, pd), target.width * 3, target.height * 3);
    Object.assign(shim, surface);
    shim.twin = null;
    kit.state.bgLumCap = o.dark ? style.darkCap || 0 : 0;
    bgLumFloor = o.dark ? 0 : style.lightFloor || 0;
    try {
      style.init();
    } finally {
      kit.state.bgLumCap = 0;
      bgLumFloor = 0;
    }
    const g = surface.drawingContext;
    if (style.background === "wash") {
      g.fillStyle = bgP5Rgba(0, 0, o.dark ? 12 : 98, 1);
      g.fillRect(0, 0, surface.width, surface.height);
    }
    if (style.settle) style.settle();
    style.frame(0);
    const out = target.getContext("2d");
    out.clearRect(0, 0, target.width, target.height);
    out.drawImage(surface.canvas, 0, 0, target.width, target.height);
  }

  // A hidden window draws nothing. Chromium already stops requestAnimationFrame
  // in a background tab, but the desktop window's WebView is not a tab and a
  // minimised window is not always "hidden" to it, so the loop is stopped
  // outright rather than trusted to be throttled.
  document.addEventListener("visibilitychange", () => {
    bgArtPaused.hidden = document.hidden;
    bgArtApplyPause();
  });

  // Unfocused for five seconds (another app in front, the window left on a
  // second screen): stop; focus again: go on. Five, not thirty (L-world-class-111,
  // WORLD_CLASS 25 (o) "pause on blur only after 30s"): nobody is looking at
  // it, and a quick switch away and back still does not stop it.
  const BG_ART_BLUR_MS = 5000;
  window.addEventListener("blur", () => {
    clearTimeout(bgArtBlurTimer);
    bgArtBlurTimer = setTimeout(() => {
      bgArtPaused.blurred = true;
      bgArtApplyPause();
    }, BG_ART_BLUR_MS);
  });
  window.addEventListener("focus", () => {
    clearTimeout(bgArtBlurTimer);
    if (bgArtPaused.blurred) {
      bgArtPaused.blurred = false;
      bgArtApplyPause();
    }
  });

  // Any input ends idle at once; otherwise it only stamps the time, which
  // is all a pointer move can afford to cost.
  for (const type of ["pointermove", "pointerdown", "keydown", "wheel", "touchstart"]) {
    window.addEventListener(type, () => {
      bgArtLastInput = performance.now();
      if (type !== "keydown") bgArtPaused.pointerAt = performance.now();
      if (bgArtPaused.idle) {
        bgArtPaused.idle = false;
        bgArtApplyPause();
      }
    }, { passive: true, capture: true });
  }

  // Every canvas style sizes its buffers and population to the window, and a
  // still is an image of one size, so a resize rebuilds either, once the
  // resizing stops (a drag fires this every frame). A CSS style is laid out
  // in viewport units and needs nothing.
  onViewportResize({ // the one resize phase (prefs.js): the debounce is its own
    write: () => {
      clearTimeout(bgArtResizeTimer);
      bgArtResizeTimer = setTimeout(() => {
        const canvasStyle = bgArtInstance || (bgArtLayer && bgArtLayer.id === "bg-art-still");
        if (canvasStyle && bgArtRestart) bgArtRestart();
      }, 250);
    },
  });

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  // `__bgArtProbe` is a measurement hook (scratchpad/ui-sweeps/bgartcost.js, L-world-class-894): the sweep times the
  // running loop's draw, which lives in this scope. Read-only, and nothing in the app sets the flag.
  if (window.__bgArtProbe === true) Object.defineProperty(window, "__bgArtInstance", { get: () => bgArtInstance });
  Object.assign(kit, { BG_ALPHAS, BG_ALPHA_STEPS, BG_ART_BUILDERS, bgAlpha, bgArtFrameRate, bgArtGenome, bgArtSeedOf, bgArtSpeciesName, bgArtStrainCount, bgArtStrains, bgClamp, bgFlow, bgFlowFill, bgGlowSprite, bgGrid, bgHsla, bgMyceliumColony, bgSprite });
  Object.assign(window, { BG_ART_COST, bgArtHalt, bgArtPreview, bgArtRun, bgArtSeedStale, bgArtSeedText, bgArtSpeciesName, bgArtStrainCount, bgArtStrains, bgArtTier });
})();
