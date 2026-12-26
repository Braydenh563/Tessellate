// own-palette.js: your own palette from one colour, and the colours of a picture. Pure: no DOM, so node runs it
// (tests/test_own_palette_8501.py). Lazy: fetched to build or preview a palette, never at boot.
//
// The ground takes its hue from the relationship named, at a chroma low enough to read on; the accent is the
// colour itself moved to a readable lightness for each mode; ink, muted and accent are moved by lightness until
// the ratios tests/test_palette_contrast_8501.py holds are met, so no seed gives an unreadable look.

(() => {
  const ROTATE = { monochromatic: 0, analogous: -30, complementary: 180, triadic: 120 };
  const SPEC = /^#[0-9a-f]{6}\/(monochromatic|analogous|complementary|triadic)$/;

  const linear = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  const gamma = (c) => (c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055);
  const rgbOf = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const lum = ([r, g, b]) => 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b);
  const ratio = (a, b) => (Math.max(lum(a), lum(b)) + 0.05) / (Math.min(lum(a), lum(b)) + 0.05);
  const over = (top, alpha, under) => top.map((t, i) => alpha * t + (1 - alpha) * under[i]);

  function oklab(rgb) {
    const [r, g, b] = rgb.map(linear);
    const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
    const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
    const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
    return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
      1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
      0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
  }

  function fromOklab(L, a, b) {
    const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
    const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
    const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
    return [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
      -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
      -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s].map(gamma);
  }

  const toHex = (rgb) => `#${rgb.map((v) => Math.round(Math.min(1, Math.max(0, v)) * 255).toString(16).padStart(2, "0")).join("")}`;

  //: OKLCH to hex, giving up chroma (not hue or lightness) until it is a colour a screen has.
  function lch(L, C, h) {
    let c = C;
    for (;;) {
      const rgb = fromOklab(L, c * Math.cos(h), c * Math.sin(h));
      if (c < 0.002 || rgb.every((v) => v > -0.001 && v < 1.001)) return toHex(rgb);
      c *= 0.9;
    }
  }

  function lchOf(hex) {
    const [L, a, b] = oklab(rgbOf(hex));
    return [L, Math.hypot(a, b), Math.atan2(b, a)];
  }

  //: `--accent-text` as 00-tokens-shell.css derives it from the accent.
  function accentText(hex, dark) {
    const [L, C, h] = lchOf(hex);
    const l = dark ? Math.max(L, 0.8) : Math.min(L, 0.45);
    const c = Math.min(C, dark ? 0.12 : 0.16);
    return rgbOf(toHex(fromOklab(l, c * Math.cos(h), c * Math.sin(h))));
  }

  //: Move `from` toward `end` in small steps until `ok`; the end itself always passes for these pairs.
  function solve(from, end, make, ok) {
    const step = end > from ? 0.01 : -0.01;
    for (let L = from; (end - L) * step > 0; L += step) if (ok(make(L))) return make(L);
    return make(end);
  }

  const alpha = (hex, a) => `rgba(${rgbOf(hex).map((v) => Math.round(v * 255)).join(", ")}, ${a})`;

  function side(seed, kind, dark) {
    const [L, C, h] = lchOf(seed);
    const ground = h + ((ROTATE[kind] || 0) * Math.PI) / 180;
    //: A grey seed tints nothing; a vivid one tints a little.
    const tint = C < 0.02 ? 0 : Math.min(0.016, C * 0.14);
    const grounds = dark
      ? { page: lch(0.19, tint, ground), card: lch(0.235, tint * 1.1, ground), inner: lch(0.275, tint * 1.1, ground), input: lch(0.205, tint, ground), modal: lch(0.25, tint * 1.1, ground) }
      : { page: lch(0.93, tint, ground), card: lch(0.985, tint * 0.35, ground), inner: lch(0.955, tint * 0.7, ground), input: lch(0.997, tint * 0.15, ground), modal: lch(0.985, tint * 0.35, ground) };
    const soft = dark ? 0.16 : 0.11;
    const chipAlpha = dark ? 0.07 : 0.055;
    const accentAt = (l) => lch(l, Math.min(C, dark ? 0.13 : 0.16), h);
    const accentOk = (hex) => {
      const rgb = rgbOf(hex);
      const card = rgbOf(grounds.card);
      const text = accentText(hex, dark);
      //: The fill words sit on: the accent in the dark, 88% of it with black in the light.
      const [a, b, c] = oklab(rgb);
      const fill = dark ? rgb : rgbOf(toHex(fromOklab(a * 0.88, b * 0.88, c * 0.88)));
      return ratio(dark ? rgbOf("#0d1017") : [1, 1, 1], fill) >= 4.6 && ratio(rgb, rgbOf(grounds.page)) >= 3.1 && ratio(rgb, card) >= 3.1
        && ratio(text, card) >= 4.6 && ratio(text, over(rgb, soft, card)) >= 4.6;
    };
    const accent = solve(dark ? Math.max(L, 0.74) : Math.min(L, 0.52), dark ? 0.97 : 0.2, accentAt, accentOk);
    const inkHex = dark ? lch(0.93, tint * 0.6, ground) : lch(0.25, tint * 1.6, ground);
    const reads = (target) => (hex) => {
      const fg = rgbOf(hex);
      const card = rgbOf(grounds.card);
      const under = Object.values(grounds).map(rgbOf).concat([over(rgbOf(inkHex), chipAlpha, card)]);
      return under.every((bg) => ratio(fg, bg) >= target);
    };
    const ink = solve(dark ? 0.93 : 0.25, dark ? 1 : 0, (l) => lch(l, tint * 1.6, ground), reads(7));
    const muted = solve(dark ? 0.74 : 0.5, dark ? 1 : 0, (l) => lch(l, tint * 1.8, ground), reads(4.7));
    const shade = dark
      ? "0 1px 2px rgba(0, 0, 0, calc(0.4 * var(--shadow-low) + 0.5 * var(--shadow-t)))"
      : `0 1px 2px ${alpha(ink, "calc(0.06 * var(--shadow-low) + 0.44 * var(--shadow-t))")}, 0 2px 8px ${alpha(ink, "calc(0.04 * var(--shadow-low) + 0.46 * var(--shadow-t))")}`;
    return {
      "--page": grounds.page, "--blob-a": "transparent", "--blob-b": "transparent",
      "--card": grounds.card, "--inner": grounds.inner, "--input-bg": grounds.input, "--modal-bg": grounds.modal,
      "--glass-border": "var(--border)", "--glass-shadow": shade, "--ink": ink, "--muted": muted,
      "--accent": accent, "--accent-soft": alpha(accent, soft), "--border": alpha(ink, dark ? 0.11 : 0.12), "--chip-bg": alpha(ink, chipAlpha),
    };
  }

  const ownPalette = (seed, kind = "monochromatic") => ({ light: side(seed, kind, false), dark: side(seed, kind, true) });

  //: The rules of `:root[data-palette="own"]` for a kept spec ("#rrggbb/kind"), "" for anything else.
  function ownPaletteCss(spec) {
    if (typeof spec !== "string" || !SPEC.test(spec)) return "";
    const [seed, kind] = spec.split("/");
    const made = ownPalette(seed, kind);
    const head = ':root[data-palette="own"]';
    return ["light", "dark"].map((mode) => {
      const sel = head + (mode === "dark" ? '[data-mode="dark"]' : "");
      const block = Object.entries(made[mode]).map(([k, v]) => `${k}:${v}`).join(";");
      const thin = ["--card", "--inner", "--input-bg"]
        .map((k) => `${k}:color-mix(in srgb, ${made[mode][k]} calc(var(--glass-opacity) * 100%), transparent)`).join(";");
      return `${sel}{${block}}\n${sel}:not([data-glass="off"]):not([data-contrast="on"]){${thin}}`;
    }).join("\n");
  }

  //: A colour in words, for a swatch a screen reader can name.
  const HUES = [[15, "rose"], [45, "red"], [75, "orange"], [110, "yellow"], [135, "olive"], [165, "green"], [200, "teal"], [235, "cyan"], [270, "blue"], [305, "violet"], [345, "plum"], [361, "rose"]];
  function colourName(hex) {
    const [L, C, h] = lchOf(hex);
    const tone = L < 0.38 ? "dark " : L > 0.78 ? "pale " : "";
    if (C < 0.035) return L < 0.22 ? "black" : L > 0.93 ? "white" : `${tone}grey`;
    const degrees = ((h * 180) / Math.PI + 360) % 360;
    return tone + HUES.find(([upTo]) => degrees < upTo)[1];
  }

  //: Up to five colours of an RGBA pixel array: k-means in OKLab (seeded by spread, so one picture is one answer),
  //: ranked by the share of the picture times its chroma, near twins merged. `grey` when nothing has any chroma.
  function pictureColours(data, k = 8) {
    const points = [];
    for (let i = 0; i + 3 < data.length; i += 4) {
      if (data[i + 3] >= 128) points.push(oklab([data[i] / 255, data[i + 1] / 255, data[i + 2] / 255]));
    }
    if (!points.length) return { colours: [], grey: true };
    const far = (p, q) => (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2;
    const centres = [points[0]];
    while (centres.length < k) {
      let best = null;
      let distance = 0.0004;
      for (const p of points) {
        const d = Math.min(...centres.map((c) => far(p, c)));
        if (d > distance) [best, distance] = [p, d];
      }
      if (!best) break;
      centres.push(best);
    }
    let sizes = [];
    for (let round = 0; round < 8; round += 1) {
      const sums = centres.map(() => [0, 0, 0, 0]);
      for (const p of points) {
        let at = 0;
        for (let c = 1; c < centres.length; c += 1) if (far(p, centres[c]) < far(p, centres[at])) at = c;
        const s = sums[at];
        s[0] += p[0]; s[1] += p[1]; s[2] += p[2]; s[3] += 1;
      }
      sizes = sums.map((s) => s[3]);
      sums.forEach((s, c) => { if (s[3]) centres[c] = [s[0] / s[3], s[1] / s[3], s[2] / s[3]]; });
    }
    const chroma = (c) => Math.hypot(c[1], c[2]);
    const grey = centres.every((c, i) => sizes[i] / points.length < 0.02 || chroma(c) < 0.03);
    const ranked = centres
      .map((c, i) => ({ c, share: sizes[i] / points.length, score: (sizes[i] / points.length) * (0.01 + chroma(c)) }))
      .filter((x) => x.share >= 0.01)
      .sort((a, b) => b.score - a.score);
    const kept = [];
    for (const x of ranked) if (kept.length < 5 && kept.every((y) => far(x.c, y.c) >= 0.006)) kept.push(x);
    const chosen = grey ? kept.sort((a, b) => b.share - a.share).slice(0, 1) : kept;
    return { grey, colours: chosen.map((x) => ({ hex: toHex(fromOklab(...x.c)), share: x.share, name: colourName(toHex(fromOklab(...x.c))) })) };
  }

  Object.assign(window, { ownPalette, ownPaletteCss, pictureColours });
})();
