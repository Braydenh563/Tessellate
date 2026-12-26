// own-palette.js: your own palette from one colour, the colours of a picture, and their row in Settings. The maker
// and the picture reader are pure, so node runs them
// (tests/test_own_palette_8501.py). Lazy: fetched with Settings or to wear your own palette, never at boot.
//
// The ground takes its hue from the relationship named, at a chroma low enough to read on; the accent is the
// colour itself moved to a readable lightness for each mode; ink, muted and accent are moved by lightness until
// the ratios tests/test_palette_contrast_8501.py holds are met, so no seed gives an unreadable look.

(() => {
  const ROTATE = { monochromatic: 0, analogous: -30, complementary: 180, triadic: 120 };
  //: "#rrggbb/kind", and "/tinted" or "/deep" after it when the ground carries more of the hue than a hint.
  const SPEC = /^#[0-9a-f]{6}\/(monochromatic|analogous|complementary|triadic)(\/(tinted|deep))?$/;
  //: How much of the hue the ground carries: the most chroma, and its share of the seed's.
  const DEPTH = { hint: [0.016, 0.14], tinted: [0.032, 0.28], deep: [0.052, 0.45] };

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

  function side(seed, kind, dark, depth) {
    const [L, C, h] = lchOf(seed);
    const ground = h + ((ROTATE[kind] || 0) * Math.PI) / 180;
    //: A grey seed tints nothing; a vivid one tints up to its depth.
    const [most, share] = DEPTH[depth] || DEPTH.hint;
    const tint = C < 0.02 ? 0 : Math.min(most, C * share);
    const grounds = dark
      ? { page: lch(0.19, tint, ground), card: lch(0.235, tint * 1.1, ground),
        inner: lch(0.275, tint * 1.1, ground), input: lch(0.205, tint, ground), modal: lch(0.25, tint * 1.1, ground) }
      : { page: lch(0.93, tint, ground), card: lch(0.985, tint * 0.35, ground),
        inner: lch(0.955, tint * 0.7, ground), input: lch(0.997, tint * 0.15, ground), modal: lch(0.985, tint * 0.35, ground) };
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
      : `0 1px 2px ${alpha(ink, "calc(0.06 * var(--shadow-low) + 0.44 * var(--shadow-t))")}, `
        + `0 2px 8px ${alpha(ink, "calc(0.04 * var(--shadow-low) + 0.46 * var(--shadow-t))")}`;
    return {
      "--page": grounds.page, "--blob-a": "transparent", "--blob-b": "transparent",
      "--card": grounds.card, "--inner": grounds.inner, "--input-bg": grounds.input, "--modal-bg": grounds.modal,
      "--glass-border": "var(--border)", "--glass-shadow": shade, "--ink": ink, "--muted": muted,
      "--accent": accent, "--accent-soft": alpha(accent, soft), "--border": alpha(ink, dark ? 0.11 : 0.12), "--chip-bg": alpha(ink, chipAlpha),
    };
  }

  const ownPalette = (seed, kind = "monochromatic", depth = "hint") => ({ light: side(seed, kind, false, depth), dark: side(seed, kind, true, depth) });

  //: The rules of `:root[data-palette="own"]` for a kept spec, "" for anything else.
  function ownPaletteCss(spec) {
    if (typeof spec !== "string" || !SPEC.test(spec)) return "";
    const made = ownPalette(...spec.split("/"));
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
  const HUES = [[15, "rose"], [45, "red"], [75, "orange"], [110, "yellow"], [135, "olive"], [165, "green"], [200, "teal"], [235, "cyan"],
     [270, "blue"], [305, "violet"], [345, "plum"], [361, "rose"]];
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

  // --- a palette said in words -------------------------------------------------------
  //: No model: each word is a colour someone would name for it. A colour's own name decides the accent, else the last
  //: word known ("rainy library" is a library, in the rain); the word before it is the ground's hue, by the
  //: relationship nearest to it. The same words always make the same palette.
  const NAMED = `c0392b red crimson scarlet ruby|e2725b coral terracotta|e07b39 orange tangerine|c98a1b amber ochre mustard
b99a00 yellow lemon|7a8b2f olive|3f8f4f green emerald|7f9f7a sage|1f8a83 teal turquoise|2a9db5 cyan aqua|2f6fd0 blue azure cobalt
2b3f78 navy|4b4fc4 indigo|7a55c7 violet purple|9a7fd0 lavender lilac|8a3f7a plum aubergine magenta|d0628f pink rose|8a5a3b brown
8b8b8b grey gray silver|3a3a3a black|e8e6e1 white`;
  const THINGS = `5b7f95 rain rainy storm stormy drizzle thunder cloud cloudy slate monsoon umbrella|8a9aa3 fog foggy mist misty overcast
6f9fc4 sky morning breeze wind windy denim|7fb0cc ice icy snow snowy frost frosty winter glacier arctic alpine mint-ice
2f7f9f ocean sea lake river wave harbour harbor water whale|1f8f94 lagoon reef tropical island pool swimming mermaid
33507f midnight night evening space galaxy star starry moon moonlit moonlight|b08d57 beach sand sandy dune desert savanna wheat straw
d97a35 autumn fall pumpkin fox carrot marmalade copper rust sunset october|d9a02b sun sunny summer honey gold golden sunflower butter
7f9f3a spring lime meadow grass pear matcha avocado pickle|3f7a4a forest wood woodland jungle garden park leaf leafy fern ivy
2f6b55 pine cedar spruce fir christmas|6f8f5a moss mossy herb basil olive-grove tea|8fae8b eucalyptus succulent cactus celery
7a4f33 library book leather coffee cocoa chocolate cabin walnut oak mahogany tobacco espresso whisky|a06a42 bread biscuit cinnamon caramel toast bakery cafe pub
b5533c clay brick canyon mars pottery adobe barn|c4452f fire fiery ember lava tomato chilli cherry-red volcano strawberry
b03a5b wine berry cherry raspberry cranberry valentine beetroot burgundy|d4708f blossom sakura peony flamingo candy bubblegum romance
e08f74 peach apricot salmon shell dawn sunrise grapefruit|8f7fc0 heather wisteria twilight dusk iris violet-hour dream dreamy
6b4fa0 grape amethyst wizard magic witch velvet disco|5a3f8f cosmic nebula cyber neon synthwave arcade
4f6f5f army military camp camping|9a8f7a linen paper parchment stone pebble oat oatmeal mushroom wool cotton
4c5a66 steel iron concrete city urban factory metal office graphite|9fb7a5 spa calm quiet zen peaceful yoga
2f8f6f jade malachite poker peacock|5b8f3f frog dinosaur alien|3f6f8f jeans whale-watch train station
a0522d horse saddle cowboy western autumnal|4f7fa8 school uniform hospital clean`;
  const TONES = { dark: "deep", deep: "deep", rich: "deep", moody: "deep", dim: "deep", cosy: "tinted", cozy: "tinted", warm: "tinted", vivid: "deep", bold: "deep",
    bright: "tinted", old: "tinted", soft: "tinted", gentle: "hint", pale: "hint", light: "hint", muted: "hint", dusty: "hint", faded: "hint" };
  const FILLER = new Set("a an and at by for from in into like my of on or some the to under with very colour color colours colors look palette theme".split(" "));
  const joinWords = (list) => new Intl.ListFormat("en-GB").format(list);
  let words = null;

  function wordSeed(word) {
    if (!words) {
      words = new Map();
      for (const [named, list] of [[true, NAMED], [false, THINGS]]) {
        for (const line of list.split(/[|\n]/)) {
          const [hex, ...names] = line.trim().split(/\s+/);
          for (const name of names) if (!words.has(name)) words.set(name, { hex: `#${hex}`, named });
        }
      }
    }
    //: "forests", "books", "leaves" are the words without their ending.
    const forms = [word, word.replace(/s$/, ""), word.replace(/es$/, ""), word.replace(/ies$/, "y"), word.replace(/ves$/, "f")];
    return forms.map((form) => words.get(form)).find(Boolean);
  }

  //: { hex, kind, depth, known, unknown } for a phrase; `hex` is "" when no word in it is known.
  function paletteFromWords(phrase) {
    const said = String(phrase).toLowerCase().match(/[a-z]+/g) || [];
    const known = [];
    const unknown = [];
    let depth = "";
    for (const word of said) {
      const seed = wordSeed(word);
      if (Object.hasOwn(TONES, word)) depth = TONES[word];
      if (seed) known.push({ word, ...seed });
      else if (!Object.hasOwn(TONES, word) && !FILLER.has(word) && !unknown.includes(word)) unknown.push(word);
    }
    const lead = known.findLast((k) => k.named) || known.at(-1);
    if (!lead) return { hex: "", kind: "monochromatic", depth: depth || "tinted", known: [], unknown };
    const other = known.findLast((k) => k !== lead && k.hex !== lead.hex);
    let kind = "monochromatic";
    if (other && lchOf(other.hex)[1] >= 0.02) {
      const turn = lchOf(other.hex)[2] - lchOf(lead.hex)[2];
      const off = (k) => Math.abs(Math.atan2(Math.sin(turn - (ROTATE[k] * Math.PI) / 180), Math.cos(turn - (ROTATE[k] * Math.PI) / 180)));
      kind = Object.keys(ROTATE).sort((a, b) => off(a) - off(b))[0];
    }
    return { hex: lead.hex, kind, depth: depth || "tinted", known: known.map((k) => k.word), unknown };
  }

  function sayWords() {
    const phrase = $("own-words").value;
    const note = $("harmony-note");
    if (!phrase.trim()) return void (note.textContent = "");
    const made = paletteFromWords(phrase);
    const missing = made.unknown.length ? `I have no colour for ${joinWords(made.unknown.slice(0, 3))}.` : "";
    if (!made.hex) return void (note.textContent = `${missing || "That names no colour yet."} Try a place, a season, some weather or a food.`);
    $("harmony-base").value = made.hex;
    $("harmony-kind").value = made.kind;
    $("own-depth").value = made.depth;
    preview();
    note.textContent = `From ${joinWords(made.known)}. ${missing}`.trim();
  }

  //: The row under Settings, Appearance, Colour. Everything below touches the page; node never calls it.
  function spec() {
    const depth = $("own-depth").value;
    return `${$("harmony-base").value.toLowerCase()}/${$("harmony-kind").value}${depth === "hint" ? "" : `/${depth}`}`;
  }
  function paint(mini, side) {
    for (const name of settingsLook.miniTokens) mini.style.setProperty(name, side[name]);
  }

  function card(tag, name) {
    const box = document.createElement(tag);
    box.className = "theme-card";
    const preview = settingsLook.miniPage("", "", "theme-preview");
    const label = document.createElement("span");
    label.className = "theme-name";
    label.textContent = name;
    box.append(preview, label);
    return box;
  }

  //: Both modes, while choosing, before Apply.
  function preview() {
    const box = $("own-preview");
    if (!box.childElementCount) box.append(card("div", "Light"), card("div", "Dark"));
    const made = ownPalette(...spec().split("/"));
    [made.light, made.dark].forEach((side, i) => paint(box.children[i].firstChild, side));
    box.classList.remove("hidden");
  }

  function wear() {
    const chosen = spec();
    settingsLook.lookFile.changeWithUndo("Made your own palette", "Your own palette is on.", () => {
      //: As choosing a palette does: an accent or page set earlier would sit on top of it.
      for (const key of ["page-bg", "page-bg-dark"]) prefs.remove(key);
      applyPageBackground(null);
      prefs.set("palette-own", chosen);
      LOOK.choose("own");
    });
    $("harmony-note").textContent = `Kept as Yours, from ${colourName($("harmony-base").value)}.`;
  }

  //: The "Yours" card of the palette grid, after the shipped ones.
  function gridCard(grid) {
    const kept = appearancePref("palette-own");
    let own = grid.querySelector("[data-own]");
    if (!SPEC.test(kept)) return (own?.closest(".theme-card-cell") || own)?.remove();
    if (!own) {
      own = card("button", "Yours");
      own.type = "button";
      own.dataset.own = "";
      own.title = "Your own palette";
      own.addEventListener("click", () => settingsLook.lookFile.changeWithUndo("Palette", "Palette: Yours.", () => LOOK.choose("own")));
      grid.appendChild(own);
    }
    own.setAttribute("aria-pressed", String(activePalette() === "own"));
    paint(own.firstChild, ownPalette(...kept.split("/"))[resolvedTheme() === "dark" ? "dark" : "light"]);
  }

  async function readPicture(file) {
    const note = $("harmony-note");
    const list = $("own-swatches");
    list.replaceChildren();
    let found;
    try {
      const bitmap = await createImageBitmap(file);
      const scale = Math.min(1, 128 / Math.max(bitmap.width, bitmap.height));
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(bitmap.width * scale));
      canvas.height = Math.max(1, Math.round(bitmap.height * scale));
      const ink = canvas.getContext("2d", { willReadFrequently: true });
      ink.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      bitmap.close();
      found = pictureColours(ink.getImageData(0, 0, canvas.width, canvas.height).data);
    } catch {
      note.textContent = "That file isn't a picture I can read. Try a PNG or a JPEG.";
      return;
    }
    if (!found.colours.length) {
      note.textContent = "That picture is see-through all over, so there is no colour to take.";
      return;
    }
    const choose = (hex, button) => {
      $("harmony-base").value = hex;
      for (const other of list.children) other.setAttribute("aria-pressed", String(other === button));
      preview();
    };
    for (const { hex, name, share } of found.colours) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "ghost small";
      const dot = document.createElement("span");
      dot.className = "picture-dot";
      dot.style.background = hex;
      button.append(dot, ` ${name}`);
      button.title = `${hex}, ${Math.max(1, Math.round(share * 100))}% of the picture`;
      button.addEventListener("click", () => choose(hex, button));
      list.appendChild(button);
    }
    choose(found.colours[0].hex, list.firstChild);
    note.textContent = found.grey
      ? "That picture is mostly grey, so here is its grey."
      : "Colours from your picture, read on this computer. Choose one, then Apply.";
  }

  const imageIn = (items) => [...(items || [])].find((f) => f && f.type.startsWith("image/"));

  function wire() {
    const row = $("own-row");
    if (row.dataset.wired) return;
    row.dataset.wired = "1";
    //: The row starts from the palette you kept, so a small change to it is one press.
    const kept = appearancePref("palette-own");
    if (SPEC.test(kept)) [$("harmony-base").value, $("harmony-kind").value, $("own-depth").value] = [...kept.split("/"), "hint"];
    $("harmony-base").addEventListener("input", preview);
    $("harmony-kind").addEventListener("change", preview);
    $("own-depth").addEventListener("change", preview);
    $("own-words").addEventListener("input", sayWords);
    $("own-words").addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.isComposing && paletteFromWords(e.target.value).hex) wear();
    });
    $("harmony-apply").addEventListener("click", wear);
    $("own-picture").addEventListener("click", () => $("own-picture-file").click());
    $("own-picture-file").addEventListener("change", (e) => {
      const file = e.target.files[0];
      e.target.value = "";
      if (file) readPicture(file);
    });
    //: A picture dropped or pasted here is for its colours, not for the Library.
    const take = (event, file) => {
      if (!file) return;
      event.preventDefault();
      event.stopPropagation();
      readPicture(file);
    };
    row.addEventListener("dragover", (e) => e.preventDefault());
    row.addEventListener("drop", (e) => take(e, imageIn(e.dataTransfer?.files)));
    row.addEventListener("paste", (e) => take(e, imageIn(e.clipboardData?.files)));
  }

  //: `lchOf` and `contrast` are for the mood chips over the look grids (settings-appearance.js).
  LOOK.own = { palette: ownPalette, css: ownPaletteCss, picture: pictureColours, words: paletteFromWords, wire, card: gridCard, lchOf, contrast: (a, b) => ratio(rgbOf(a), rgbOf(b)) };
})();
