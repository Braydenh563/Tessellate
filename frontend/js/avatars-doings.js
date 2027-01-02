// avatars-doings.js: the generated companions' own version of the things Atlas does (L-general-8500).
// Lazy: companion-menu.js asks for it, with its sheet (companion-doings-lazy.css), only once a generated companion has
// been out and idle a while. Each row below names the props an act brings and where they hang on the figure; the
// sheet moves them and poses the arms. Lengths and weights are the act table's own (avatars-acts.js), never typed again.
(() => {
  const K = window.AvatarKit;
  const { NAME_MARK_BUDDY_ACTS, isAtlasSeed, nmb } = K;
  const NS = "http://www.w3.org/2000/svg";

  // --- little shape strings, in the figure's 64 by 92 drawing units ------------
  //: The figure's own outline width (1.6); flat fills, each outlined in a darker shade of itself.
  const attrs = (fill, line, extra = "") => `fill="${fill}" stroke="${line}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round" ${extra}`;
  const path = (d, fill, line, extra) => `<path d="${d}" ${attrs(fill, line, extra)}/>`;
  const circle = (x, y, r, fill, line, extra) => `<circle cx="${x}" cy="${y}" r="${r}" ${attrs(fill, line, extra)}/>`;
  const oval = (x, y, rx, ry, fill, line, extra) => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" ${attrs(fill, line, extra)}/>`;
  const box = (x, y, w, h, r, fill, line, extra) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" ${attrs(fill, line, extra)}/>`;
  const stroke = (d, colour, width = 1.2, extra = "") => `<path d="${d}" fill="none" stroke="${colour}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round" ${extra}/>`;
  //: A part the sheet moves on its own; `at` is the point it turns and grows about, in drawing units.
  const g = (cls, inner, at = "") => `<g class="${cls}" data-at="${at}">${inner}</g>`;
  const star = (x, y, r, fill, line) => {
    const pts = [];
    for (let i = 0; i < 10; i += 1) {
      const a = (i * Math.PI) / 5 - Math.PI / 2;
      const d = i % 2 ? r * 0.45 : r;
      pts.push(`${(x + Math.cos(a) * d).toFixed(1)} ${(y + Math.sin(a) * d).toFixed(1)}`);
    }
    return path(`M${pts.join(" L")} Z`, fill, line);
  };
  const heart = (x, y, r, fill, line) => path(`M${x} ${y + r} C${x - 2.4 * r} ${y - r * 0.4} ${x - r * 0.8} ${y - r * 1.9} ${x} ${y - r * 0.5} C${x + r * 0.8} ${y - r * 1.9} ${x + 2.4 * r} ${y - r * 0.4} ${x} ${y + r} Z`, fill, line);
  //: A biscuit, whole or with the bite out of the side the lips were on.
  const biscuit = (x, y, bitten) =>
    (bitten ? path(`M${x - 5} ${y - 4} a6.4 6.4 0 1 1 0 8 q3 -1 1.6 -3.2 q2 -1.6 0 -3 q0.4 -2 -1.6 -1.8 Z`, "#d99a5b", "#8a5a2b")
      : circle(x, y, 6.4, "#d99a5b", "#8a5a2b") + circle(x - 3, y - 1.6, 1.1, "#5a3720", "#5a3720"))
    + circle(x + 2.4, y + 2, 1.1, "#5a3720", "#5a3720") + circle(x + 2.2, y - 2.8, 1, "#5a3720", "#5a3720");
  const steam = (x, y) => stroke(`M${x} ${y} q-2.4 -3 0 -6 q2.4 -3 0 -6`, "#c3c8d2", 1.3);
  const puff = (x, y, r) => circle(x, y, r, "#eef1f6", "#aeb6c6");
  const note = (x, y, fill = "#6c5ce7") => oval(x, y, 2.6, 2, fill, "#3b2f8a") + stroke(`M${x + 2.3} ${y} V${y - 9} q3 1 4 3.5`, "#3b2f8a", 1.3);
  const zed = (x, y, s) => stroke(`M${x} ${y} h${s} l${-s} ${s} h${s}`, "#7c8db5", 1.6);

  //: Where the two hands are with the arms turned in (79 degrees) and low (60): the held things are drawn to them.
  const L = [23, 64];
  const R = [41, 64];

  // --- the table ---------------------------------------------------------------
  //: act -> { part: shapes } and flags. Parts: `under` lies over the belly and head but under the hands (so they
  //: grip it), `back` is behind the figure, `front` in front of all of it, `armL`/`armR` ride an arm, drawn as they
  //: should look in the pose. `arms` turns each shoulder (degrees, left then right) as the act holds them; `legs`
  //: marks an act only a figure with legs can do; `face` the mood it starts with; `paws` draws raised arms reaching
  //: where a stubby arm cannot (rubbing eyes, hugging itself); `empty` puts down what the figure carries; `eyes` is drawn about the middle of its eyes, wherever
  //: this figure's are; `lift` is what one long arm brings to the lips, drawn where the lips are, in place of the stubby one (the cup and the
  //: biscuit went up and down beside the cheek); `tail` marks an act only a figure with a tail can do. `nmd-floor` things stand on the ground.
  const DOINGS = {
    tea: {
      empty: true,
      lift: (x, y) => box(x - 5, y - 5, 10, 10, 2.4, "#fdf8ec", "#8a6d4a") + path(`M${x + 5} ${y - 2.4} q4.6 0 4.6 2.6 q0 2.8 -4.6 2.8`, "none", "#8a6d4a")
        + g("nmd-hot nmd-hot1", steam(x - 1.5, y - 7)) + g("nmd-hot nmd-hot2", steam(x + 2, y - 8)),
      arms: [10, -112],
      face: "happy",
      back: g("nmd-floor", box(-4, 80, 13, 10, 4, "#7fb3d5", "#3f6e8e") + stroke("M9 82 q6 -1 6 -6", "#3f6e8e", 2) + path("M-4 82 q-5 0 -5 4 q0 3 5 3", "none", "#3f6e8e") + oval(2.5, 80, 5, 1.8, "#a9d2ea", "#3f6e8e") + circle(2.5, 77.4, 1.6, "#f5c518", "#8a6d00")),
      front: g("nmd-blow", puff(48, 38, 2.2) + puff(53, 34, 2.8) + puff(59, 37, 2)) + g("nmd-sigh", heart(58, 12, 3, "#f7a1b5", "#b0456a")),
    },
    journal: {
      arms: [-72, 75],
      face: "calm",
      under: g("nmd-book", path("M19 57 q6.5 -3 13 0 v13 q-6.5 -3 -13 0 Z", "#fdf8ec", "#8a6d4a") + path("M32 57 q6.5 -3 13 0 v13 q-6.5 -3 -13 0 Z", "#fdf8ec", "#8a6d4a") + path("M18 58.5 v13.5 q7 -3 14 0 q7 -3 14 0 V58.5", "none", "#b5473a") + g("nmd-ink", stroke("M22 60 q3 -1.4 7 0 M22 63 q3 -1.4 7 0 M22 66 q3 -1.4 5 0", "#6b7a8f", 0.9)) + g("nmd-ink2", stroke("M35 60 q3 -1.4 7 0 M35 63 q3 -1.4 7 0", "#6b7a8f", 0.9)) + g("nmd-page", path("M32 57 q6.5 -3 13 0 v13 q-6.5 -3 -13 0 Z", "#f2ead6", "#8a6d4a"))),
      armR: g("nmd-pen", path("M37 63 L52 48 L55 51 L40 66 L36 67 Z", "#4f7fd9", "#23407a") + path("M36 67 L37 63 L40 66 Z", "#f1d6a8", "#8a6d4a")),
      front: g("nmd-idea", circle(57, 10, 4.2, "#ffe27a", "#a8801a") + box(55, 14, 4, 2.6, 1, "#b8bcc4", "#5b616e") + stroke("M57 3.5 v-2.5 M62.5 6 l2 -1.6 M51.5 6 l-2 -1.6", "#d9a400", 1.3)),
    },
    fish: {
      arms: [-12, -45],
      face: "calm",
      armR: g("nmd-rod", stroke("M57 66 Q66 49 81 35", "#8a5a2b", 2.4) + circle(61, 60.5, 2.6, "#c9d1d9", "#5b616e") + g("nmd-line", stroke("M81 35 Q86 56 84 84", "#9aa3b2", 0.8))),
      front: g("nmd-floor", g("nmd-pond", oval(82, 90, 17, 4.6, "#8fc9f2", "#4f7fa8") + stroke("M72 90 q4 -1.6 8 0 M86 92 q3 -1.2 6 0", "#ffffff", 1)) + g("nmd-float", stroke("M84 80 v4", "#8a2f26", 1) + circle(84, 85.6, 2.8, "#e2574c", "#8a2f26") + path("M81.4 85.4 h5.2 a2.6 2.6 0 0 1 -5.2 0 Z", "#ffffff", "#8a2f26")) + g("nmd-catch", path("M74 78 q6 -6 12 0 q-6 6 -12 0 Z", "#f39b4a", "#9a5214") + path("M86 78 l6 -4 v8 Z", "#f39b4a", "#9a5214") + circle(77, 77, 0.9, "#2b2a33", "#2b2a33")) + g("nmd-splash", stroke("M78 87 l-3 -5 M84 86 v-6 M90 87 l3 -5", "#4f7fa8", 1.5))),
    },
    stars: {
      arms: [8, -112],
      face: "starstruck",
      front: g("nmd-shoot", stroke("M-14 -8 l13 6", "#ffd84a", 2) + star(1, -0.5, 3.6, "#ffe27a", "#a8801a")) + g("nmd-twink", star(62, 4, 3, "#ffe27a", "#a8801a") + star(-2, 14, 2.4, "#ffe27a", "#a8801a") + star(68, 24, 2, "#ffe27a", "#a8801a")),
    },
    blanket: {
      arms: [-60, 60],
      face: "sleepy",
      under: g("nmd-quilt", path("M11 65 q10 -4 21 -3 t21 3 q5 13 4 26 q-12 3 -25 1 q-13 2 -25 -1 q-1 -13 4 -26 Z", "#c3aef0", "#6b58a8") + path("M11 65 q10 -4 21 -3 t21 3 q0 3 -1 4 q-9 -4 -20 -3 q-11 -1 -20 3 q-1 -1 -1 -4 Z", "#f5f4ef", "#6b58a8") + circle(19, 78, 3, "#f6d87e", "#a8801a") + circle(44, 80, 3, "#f6d87e", "#a8801a") + circle(31, 86, 2.4, "#86d6d2", "#2f8582") + stroke("M9 82 q11 3 23 0 t23 0", "#9d86d8", 1)),
      front: g("nmd-z1", zed(56, 18, 5)) + g("nmd-z2", zed(62, 8, 6.4)),
    },
    knit: {
      arms: [-60, 60],
      face: "calm",
      under: g("nmd-scarf", path("M26.5 74 h11 v17 h-11 Z", "#e9a23b", "#a86a14") + stroke("M27 79 h10 M27 83 h10 M27 87 h10", "#a86a14", 0.8) + stroke("M28 91 v3 M32 91 v3 M36 91 v3", "#a86a14", 1.4)),
    },
    plant: {
      arms: [6, -45],
      legs: true,
      face: "happy",
      armR: g("nmd-can", path("M66 58 l10 7 l-2.6 3.4 l-9 -6 Z", "#59a14f", "#2f6a2a") + box(56, 53, 12, 11, 3.4, "#59a14f", "#2f6a2a") + stroke("M58 53 q4 -7 9 0", "#2f6a2a", 1.8)),
      front: g("nmd-floor", g("nmd-drops", circle(75, 66, 1.5, "#8fc9f2", "#3f6e8e") + circle(77, 71, 1.3, "#8fc9f2", "#3f6e8e") + circle(73.5, 73, 1.1, "#8fc9f2", "#3f6e8e")) + g("nmd-stem", stroke("M73 81 q-2 -7 1 -13", "#3f8a3a", 2.2) + path("M72.8 75 q-9 0 -9 -6 q8 -1 9 6 Z", "#8fd07a", "#3f8a3a") + path("M73.4 72 q8 0 9 -7 q-8 -1 -9 7 Z", "#8fd07a", "#3f8a3a") + g("nmd-bloom", circle(70.5, 64, 2.8, "#f5afcc", "#a8456f") + circle(76.5, 64, 2.8, "#f5afcc", "#a8456f") + circle(73.5, 60.8, 2.8, "#f5afcc", "#a8456f") + circle(73.5, 66.8, 2.8, "#f5afcc", "#a8456f") + circle(73.5, 64, 2, "#ffd84a", "#a8801a"))) + path("M64 81 h19 l-2.6 10 h-13.8 Z", "#d08a5c", "#8a5232") + box(62.6, 79, 22, 4, 1.2, "#e09a6c", "#8a5232")),
    },
    sketch: {
      arms: [-72, 72],
      face: "serious",
      under: g("nmd-pad", box(12, 52, 26, 21, 2.4, "#c99a5c", "#7a5428") + box(14.4, 55.4, 21.2, 15.6, 1, "#fdfbf4", "#a89a7a") + box(21, 50.4, 8, 4, 1.2, "#b8bcc4", "#5b616e") + g("nmd-l1", stroke("M18 68 q3 -9 8 -4 t7 -5", "#4a4658", 1.2)) + g("nmd-l2", circle(31, 60, 2.4, "none", "#e8705f")) + g("nmd-l3", stroke("M17 68 h16 M21 68 l3 -4 l3 4", "#3f8a3a", 1.2))),
      armR: g("nmd-pencil", path("M36 66 L53 50 L57 54 L40 70 L34 72 Z", "#f6c445", "#8a6d00") + path("M34 72 L36 66 L40 70 Z", "#f1d6a8", "#8a5a2b") + path("M53 50 l2 -2 a2.6 2.6 0 0 1 4 4 l-2 2 Z", "#f5a0a8", "#a8456f")),
    },
    bubbles: {
      arms: [8, -112],
      face: "happy",
      armR: g("nmd-wand", stroke("M60 48 L51 42", "#8a5cc2", 2.4) + circle(47.5, 39.5, 4.6, "#e4dcff", "#8a5cc2", 'fill-opacity="0.45"')),
      front: [[53, 32, 3.4], [60, 22, 5], [66, 34, 2.6], [68, 12, 4], [60, 4, 2.8], [75, 24, 3.2]].map(([x, y, r], i) => g(`nmd-bubble nmd-b${i}`, circle(x, y, r, "#cfeaff", "#4f9fd0", 'fill-opacity="0.5"') + circle(x - r * 0.35, y - r * 0.4, r * 0.22, "#ffffff", "#ffffff"), `${x} ${y}`)).join(""),
    },
    firefly: {
      arms: [14, -14],
      face: "starstruck",
      front: g("nmd-fly", circle(62, 14, 6.4, "#fff3a0", "#fff3a0", 'fill-opacity="0.45" stroke-opacity="0"') + oval(62, 14, 2.6, 3.2, "#ffd84a", "#8a6d00") + stroke("M60 11 q-5 -3 -4 1 q1 3 4 1 M64 11 q5 -3 4 1 q-1 3 -4 1", "#8c93a8", 1)),
    },
    plane: {
      arms: [0, -70],
      face: "excited",
      front: g("nmd-plane", path("M55 46 L76 38 L62 55 L61 48 Z", "#f5f7fb", "#6b7a8f") + stroke("M61 48 L76 38", "#6b7a8f", 1)) + g("nmd-trail", stroke("M50 52 q-6 2 -9 6 M54 57 q-4 1 -6 4", "#b8bfcc", 1.2)),
    },
    conduct: {
      arms: [50, -90],
      face: "calm",
      armR: g("nmd-baton", stroke("M61.5 50 L75 33", "#2b2a33", 2.2) + circle(61.5, 50, 2.4, "#f5c518", "#8a6d00")),
      front: g("nmd-n1", note(-4, 24)) + g("nmd-n2", note(66, 14, "#e8636f")) + g("nmd-n3", note(70, 40, "#2f9e75")),
    },
    dance: {
      arms: [100, -100],
      legs: true,
      face: "excited",
      front: g("nmd-n1", note(-6, 30)) + g("nmd-n2", note(66, 22, "#e8636f")) + g("nmd-n3", star(68, 52, 3.4, "#ffe27a", "#a8801a")),
    },
    sneeze: {
      arms: [24, -24],
      face: "surprised",
      front: g("nmd-achoo", puff(30, 48, 3.4) + puff(20, 52, 4.4) + puff(42, 52, 4) + puff(31, 56, 2.6)) + g("nmd-bang", stroke("M8 36 l-7 2 M9 44 l-6 5 M56 36 l7 2 M55 44 l6 5", "#8c93a8", 1.6)),
    },
    hiccup: {
      arms: [-20, 20],
      face: "confused",
      front: g("nmd-hic nmd-h1", puff(68, 36, 3.4) + puff(75, 29, 2)) + g("nmd-hic nmd-h2", puff(-4, 34, 3) + puff(-10, 27, 1.8)) + g("nmd-hic nmd-h3", puff(70, 16, 2.6)),
    },
    tiptoe: {
      arms: [42, 0],
      legs: true,
      face: "sly",
      paws: "shh",
      front: g("nmd-shh", stroke("M54 14 q4 -3 8 0 M56 21 q4 -3 8 0", "#8c93a8", 1.6)),
    },
    wavepointer: {
      arms: [8, -112],
      face: "happy",
      front: g("nmd-hi", star(68, 26, 4, "#ffe27a", "#a8801a") + star(72, 40, 2.6, "#ffe27a", "#a8801a") + heart(-4, 26, 3, "#f7a1b5", "#b0456a")),
    },
    rubeyes: {
      arms: [0, 0],
      face: "sleepy",
      paws: "eyes",
      front: g("nmd-tired", zed(58, 12, 4.5)),
    },
    nodoff: {
      arms: [-8, 8],
      face: "sleepy",
      front: g("nmd-z1", zed(56, 18, 5)) + g("nmd-z2", zed(62, 8, 6)) + g("nmd-jolt", stroke("M58 6 v10", "#e8705f", 3) + circle(58, 21, 1.7, "#e8705f", "#e8705f")),
    },
    puzzle: {
      arms: [-75, 75],
      face: "serious",
      under: g("nmd-board", box(19, 56, 26, 17, 2, "#c99a5c", "#7a5428") + path("M22 59 h8 v2.4 a2 2 0 1 1 0 3 v2 h-8 Z", "#4f7fd9", "#23407a") + path("M30 59 h8 v7.4 h-8 v-2 a2 2 0 1 0 0 -3 Z", "#f6d87e", "#a8801a") + path("M22 66.4 h8 v4 h-8 Z", "#e8747c", "#9b2f26")) + g("nmd-slot", path("M30 66.4 h8 v4 h-8 Z", "#7fd6b0", "#2f7a5a")),
      armR: g("nmd-piece", path("M36 58 h8 v4 a2 2 0 1 1 0 3 v3 h-8 Z", "#7fd6b0", "#2f7a5a")),
      front: g("nmd-click", star(56, 46, 4, "#ffe27a", "#a8801a") + star(62, 58, 2.4, "#ffe27a", "#a8801a")) + g("nmd-think", stroke("M56 8 q0 -5 4.5 -5 q4.5 0 4.5 4 q0 3 -4 4 v3", "#7c8db5", 2) + circle(61, 18, 1.2, "#7c8db5", "#7c8db5")),
    },
    snack: {
      arms: [6, -112],
      face: "happy",
      lift: (x, y) => g("nmd-cookie nmd-c1", biscuit(x, y, false)) + g("nmd-cookie nmd-c2", biscuit(x, y, true)),
      armR: g("nmd-cookie nmd-c1", circle(55, 43, 7, "#d99a5b", "#8a5a2b") + circle(52.5, 41, 1.2, "#5a3720", "#5a3720") + circle(57, 45, 1.2, "#5a3720", "#5a3720") + circle(57.5, 39.5, 1, "#5a3720", "#5a3720")) + g("nmd-cookie nmd-c2", path("M55 36 a7 7 0 1 0 7 7 q-3 1 -3 -2 q-4 1 -4 -5 Z", "#d99a5b", "#8a5a2b") + circle(52.5, 41, 1.2, "#5a3720", "#5a3720") + circle(57, 47, 1.2, "#5a3720", "#5a3720")),
      front: g("nmd-crumbs", circle(49, 52, 1.2, "#d99a5b", "#8a5a2b") + circle(55, 54, 1, "#d99a5b", "#8a5a2b") + circle(45, 55, 0.9, "#d99a5b", "#8a5a2b")) + g("nmd-yum", heart(62, 26, 3.2, "#f7a1b5", "#b0456a")),
    },
    hug: {
      arms: [0, 0],
      face: "love",
      paws: "hug",
      front: g("nmd-hearts", heart(60, 22, 3.4, "#f06a8a", "#a82d52") + heart(2, 18, 2.6, "#f7a1b5", "#b0456a") + heart(66, 8, 2.2, "#f7a1b5", "#b0456a")),
    },
    tap: {
      arms: [-50, 50],
      legs: true,
      face: "unimpressed",
      front: g("nmd-taps", stroke("M46 93 l6 2 M45 89 l7 -1", "#8c93a8", 1.6)) + g("nmd-wait", circle(60, 14, 1.6, "#8c93a8", "#8c93a8") + circle(66, 14, 1.6, "#8c93a8", "#8c93a8") + circle(72, 14, 1.6, "#8c93a8", "#8c93a8")),
    },
    proud: {
      arms: [-48, 48],
      face: "cool",
      under: g("nmd-medal", stroke("M28 54 l4 9 l4 -9", "#4f7fd9", 3) + circle(32, 66, 5, "#ffd84a", "#a8801a") + star(32, 66, 2.8, "#fff6c8", "#a8801a")),
      front: g("nmd-shine", star(60, 14, 4.4, "#ffe27a", "#a8801a") + star(3, 22, 3, "#ffe27a", "#a8801a") + star(68, 34, 2.4, "#ffe27a", "#a8801a")),
    },
    lookdown: {
      arms: [-6, 6],
      face: "curious",
      front: g("nmd-floor", g("nmd-pebble", oval(40, 89, 4.4, 3, "#b8bcc4", "#5b616e") + oval(39, 88, 1.4, 0.8, "#e4e6ea", "#e4e6ea"))) + g("nmd-wonder", stroke("M56 12 q0 -5 4.5 -5 q4.5 0 4.5 4 q0 3 -4 4 v3", "#7c8db5", 2) + circle(61, 22, 1.2, "#7c8db5", "#7c8db5")),
    },
    agree: {
      arms: [0, 0],
      face: "happy",
      front: g("nmd-yes", stroke("M58 22 l4 4 l8 -9", "#2f9e75", 2.6)),
    },
    starpile: {
      arms: [-72, 72],
      face: "starstruck",
      under: g("nmd-s1", star(32, 68, 6, "#ffe27a", "#a8801a")) + g("nmd-s2", star(27, 60, 5, "#ffd84a", "#a8801a")) + g("nmd-s3", star(37, 57, 5, "#fff1a8", "#a8801a")) + g("nmd-s4", star(31, 49, 4.4, "#ffd84a", "#a8801a")),
    },
    daydream: {
      arms: [-62, 62],
      face: "calm",
      front: g("nmd-think1", circle(56, 16, 2, "#eef1f6", "#8c93a8")) + g("nmd-think2", circle(61, 9, 3, "#eef1f6", "#8c93a8")) + g("nmd-cloud", path("M60 2 q-7 0 -6 -6 q-1 -7 7 -7 q3 -6 10 -3 q9 -2 9 6 q6 2 4 7 q-2 5 -9 3 q-4 4 -9 1 q-3 2 -6 -1 Z", "#f5f7fb", "#8c93a8") + g("nmd-dream1", star(72, -7, 4, "#ffe27a", "#a8801a")) + g("nmd-dream2", heart(72, -6, 3.6, "#f06a8a", "#a82d52")) + g("nmd-dream3", path("M66 -3 q6 -9 12 0 q-6 5 -12 0 Z", "#f39b4a", "#9a5214"))),
    },
    tinker: {
      arms: [-75, 75],
      face: "serious",
      under: g("nmd-gear", path("M28 57 l2 -3 h4 l2 3 3.5 -1 3 3 -1 3.5 3 2 v4 l-3 2 1 3.5 -3 3 -3.5 -1 -2 3 h-4 l-2 -3 -3.5 1 -3 -3 1 -3.5 -3 -2 v-4 l3 -2 -1 -3.5 3 -3 Z", "#b8bcc4", "#5b616e") + circle(32, 66, 3.4, "#f2f4f8", "#5b616e")),
      armR: g("nmd-spanner", stroke("M45 67 L35 61", "#5b616e", 5.4) + stroke("M45 67 L35 61", "#c9d1d9", 2.6) + path("M36 58 a5 5 0 1 0 1 7 l-3 -0.6 l-1.6 -3 Z", "#c9d1d9", "#5b616e")),
      front: g("nmd-spark", stroke("M20 52 l-4 -4 M24 49 l-1 -6 M18 58 l-6 -1", "#d9a400", 1.8)),
    },
    weights: {
      arms: [30, -30],
      face: "serious",
      armL: g("nmd-bell", stroke("M-5 62 h16", "#5b616e", 3) + box(-8, 55.5, 5, 13, 2, "#6b7a8f", "#2b2a33") + box(9, 55.5, 5, 13, 2, "#6b7a8f", "#2b2a33")),
      armR: g("nmd-bell", stroke("M53 62 h16", "#5b616e", 3) + box(50, 55.5, 5, 13, 2, "#6b7a8f", "#2b2a33") + box(67, 55.5, 5, 13, 2, "#6b7a8f", "#2b2a33")),
      front: g("nmd-sweat", path("M58 18 q4 6 0 8 q-4 -2 0 -8 Z", "#9fd6f5", "#3f7fa8")) + g("nmd-grunt", stroke("M2 16 l-5 -3 M4 10 l-3 -5", "#8c93a8", 1.6)),
    },
    dinner: {
      arms: [-72, 72],
      face: "hungry",
      under: g("nmd-bowl", path("M19 62 h26 q-1 12 -13 12 q-12 0 -13 -12 Z", "#f7a397", "#a84a3c") + oval(32, 62, 13, 3, "#fdf8ec", "#a84a3c") + stroke("M25 68 q7 4 14 0", "#f5f4ef", 1.6)),
      armR: g("nmd-sticks", stroke("M42 66 L51 44 M38 65 L49 43", "#8a5a2b", 1.8)),
      front: g("nmd-hot nmd-hot1", steam(26, 58)) + g("nmd-hot nmd-hot2", steam(34, 56)) + g("nmd-yum", heart(62, 24, 3, "#f7a1b5", "#b0456a")),
    },
    kneel: {
      arms: [-18, -55],
      legs: true,
      face: "calm",
      front: g("nmd-floor", g("nmd-flower", stroke("M52 90 q-1 -5 1 -9", "#3f8a3a", 1.8) + circle(50, 79, 2.4, "#f5f4ef", "#8c93a8") + circle(56, 79, 2.4, "#f5f4ef", "#8c93a8") + circle(53, 76, 2.4, "#f5f4ef", "#8c93a8") + circle(53, 82, 2.4, "#f5f4ef", "#8c93a8") + circle(53, 79, 1.7, "#ffd84a", "#a8801a"))) + g("nmd-scent", puff(56, 70, 1.6) + puff(60, 64, 1.2)),
    },
    cloudpillow: {
      arms: [-60, 60],
      face: "sleepy",
      under: g("nmd-cloudbed", path("M14 74 q-9 0 -7 -9 q-2 -9 9 -8 q3 -9 14 -6 q7 -7 17 -1 q11 -2 11 8 q9 3 5 11 q-3 7 -12 4 q-6 6 -15 2 q-7 6 -14 1 q-6 2 -8 -2 Z", "#f5f7fb", "#8c93a8") + stroke("M20 66 q5 3 10 0 M36 68 q5 3 10 0", "#c3cbdb", 1.2)),
      front: g("nmd-z1", zed(56, 14, 5)) + g("nmd-z2", zed(63, 4, 6.4)),
    },
    shudder: {
      arms: [0, 0],
      face: "nervous",
      paws: "hug",
      front: g("nmd-cold", stroke("M-4 30 q4 3 0 6 q-4 3 0 6 M68 30 q4 3 0 6 q-4 3 0 6 M2 52 l-5 2 M62 52 l5 2", "#6fb6e6", 1.7)),
    },
    juggle: {
      empty: true,
      arms: [28, -28],
      face: "excited",
      front: ["#e8636f", "#4f7fd9", "#f6c445"].map((c, i) => g(`nmd-ball nmd-j${i}`, circle(56, 58, 4, c, "#4a3b5c") + stroke("M53.6 56.4 q2 -2 4 -0.6", "#ffffff", 1.1))).join(""),
    },
    map: {
      empty: true,
      arms: [-68, 71],
      face: "curious",
      under: g("nmd-chart", path("M13 54 l12.6 3 12.8 -3 12.6 3 v17 l-12.6 -3 -12.8 3 -12.6 -3 Z", "#f7ecd0", "#8a6d4a") + stroke("M25.6 57 v17 M38.4 54 v17", "#cdb78a", 1) + stroke("M18 67 q4 -7 9 -3 t9 -1", "#4f9f7a", 1.4, 'stroke-dasharray="2.4 2.2"') + stroke("M42 60.5 l4 4 M46 60.5 l-4 4", "#d64b3f", 1.8)),
      front: g("nmd-pin", path("M61 24 q-6 -7 -6 -11 a6 6 0 0 1 12 0 q0 4 -6 11 Z", "#e2574c", "#8a2f26") + circle(61, 13, 2.2, "#ffffff", "#8a2f26")),
    },
    balance: {
      arms: [68, -68],
      legs: true,
      face: "nervous",
      front: g("nmd-floor", g("nmd-roll", circle(32, 82, 8, "#7fb3d5", "#3f6e8e") + stroke("M25 79 q7 5 14 0 M32 74 q-3 8 0 16", "#f5f7fb", 1.6), "32 82")) + g("nmd-wobble", stroke("M-2 40 q-4 5 0 10 M66 40 q4 5 0 10", "#8c93a8", 1.6)),
    },
    skyfloat: {
      empty: true,
      arms: [96, -96],
      face: "content",
      under: g("nmd-ring", path("M8 71 a24 9 0 0 0 48 0 a24 9 0 0 0 -4 -5 q1 6 -20 6 q-21 0 -20 -6 a24 9 0 0 0 -4 5 Z", "#f7a397", "#a84a3c") + stroke("M14 74 l-2.4 3.6 M25 76.4 l-1 4.4 M39 76.4 l1 4.4 M50 74 l2.4 3.6", "#fdf8ec", 3.4)),
      front: g("nmd-drift", path("M-10 88 q-5 0 -4 -4 q1 -4 6 -3 q3 -5 8 -1 q6 0 5 5 q-1 3 -5 3 Z", "#f5f7fb", "#8c93a8")) + g("nmd-drift2", path("M58 94 q-4 0 -3 -3 q1 -3 5 -3 q3 -4 7 0 q5 0 4 4 q-1 2 -4 2 Z", "#f5f7fb", "#8c93a8")),
    },
    leanedge: {
      empty: true,
      arms: [-8, -58],
      legs: true,
      face: "cool",
      back: g("nmd-floor", box(56, 66, 13, 25, 2, "#c99a5c", "#7a5428") + box(53.4, 62, 18.2, 5, 1.8, "#dcb27a", "#7a5428") + stroke("M60 72 v13 M65 75 v11", "#a87a42", 1.1)),
      front: g("nmd-tune", note(70, 40)) + g("nmd-tune2", note(76, 26, "#e8636f")),
    },
    cardnap: {
      empty: true,
      arms: [-60, 60],
      face: "sleepy",
      eyes: (x, y) => g("nmd-overeyes", path(`M${x} ${y - 8} q-8 -4 -17 -1 v14 q9 -3 17 1 q8 -4 17 -1 v-14 q-9 -3 -17 1 Z`, "#6c8fd6", "#2f4a86") + stroke(`M${x} ${y - 8} v14`, "#2f4a86", 1.4) + stroke(`M${x - 13} ${y - 4} h8 M${x + 5} ${y - 4} h8`, "#dfe8fb", 1.4)),
      front: g("nmd-z1", zed(56, 12, 5)) + g("nmd-z2", zed(63, 2, 6.4)),
    },
    tailchase: {
      arms: [40, -40],
      legs: true,
      tail: true,
      face: "excited",
      front: g("nmd-whirl", stroke("M2 84 q30 13 60 0 M10 91 q22 7 44 0", "#8c93a8", 1.6)) + g("nmd-giddy", star(16, 2, 2.8, "#ffe27a", "#a8801a") + star(32, -3, 3.4, "#ffe27a", "#a8801a") + star(48, 2, 2.8, "#ffe27a", "#a8801a")),
    },
    tailstretch: {
      arms: [124, -124],
      tail: true,
      face: "content",
      front: g("nmd-ahh", stroke("M4 30 l-6 -3 M7 21 l-4 -5 M60 30 l6 -3 M57 21 l4 -5", "#8c93a8", 1.6)),
    },
    pace: {
      arms: [-6, 52],
      legs: true,
      face: "serious",
      front: g("nmd-mull", circle(58, 14, 1.8, "#eef1f6", "#8c93a8") + circle(63, 8, 2.6, "#eef1f6", "#8c93a8") + circle(71, 0, 4.4, "#eef1f6", "#8c93a8")),
    },
    game: {
      empty: true,
      arms: [-74, 74],
      face: "excited",
      under: g("nmd-console", box(15, 57, 34, 16, 6, "#8a7be0", "#40357f") + box(24, 59.4, 16, 11, 1.6, "#1f2440", "#40357f") + stroke("M18 65 h4 M20 63 v4", "#ffffff", 1.4) + circle(44.6, 65, 1.5, "#ffd84a", "#a8801a") + g("nmd-g1", box(26, 67, 3, 2, 0.4, "#7fe0a8", "#7fe0a8")) + g("nmd-g2", circle(36, 63, 1, "#ffe27a", "#ffe27a"))),
      front: g("nmd-won", star(60, 26, 4.4, "#ffe27a", "#a8801a") + star(4, 24, 3.4, "#ffe27a", "#a8801a") + star(56, 10, 2.6, "#ffe27a", "#a8801a")),
    },
    dust: {
      arms: [-56, 56],
      face: "calm",
      front: g("nmd-m1", puff(12, 74, 2.8) + puff(7, 80, 1.8)) + g("nmd-m2", puff(52, 74, 2.8) + puff(58, 81, 1.8)),
    },
  };

  //: The arm colour and outline of a figure, read once from its own drawing so paws are the same clay as its arms.
  const tints = new Map();
  function tintFor(seed) {
    if (!tints.has(seed)) {
      const [line, coat] = [...K.drawCharacter(seed, 64, "figure").querySelectorAll(".nmb-arm-l path, .nmb-arm-r path")].map((p) => p.getAttribute("stroke"));
      tints.set(seed, { coat: coat || "#c3aef0", line: line || "#4a3b5c" });
    }
    return tints.get(seed);
  }

  //: A box in drawing units, from the percentages the cut-up figure was placed with: no layout is read.
  function unitsOf(el) {
    const chain = [];
    for (let n = el; n && !n.classList.contains("name-mark"); n = n.parentElement) chain.unshift(n);
    let [x, y, w, h] = [0, 0, 64, 92];
    for (const { style } of chain) {
      x += (parseFloat(style.left) / 100) * w;
      y += (parseFloat(style.top) / 100) * h;
      w *= parseFloat(style.width) / 100;
      h *= parseFloat(style.height) / 100;
    }
    return [x, y, w, h].map((v) => +v.toFixed(2));
  }

  //: Two arms raised from the shoulders to where the act wants the paws: round the eyes, a finger to the lips, or
  //: across the chest. The stubby resting arms stay hidden while they are out.
  function pawArms(kind, { coat, line }, eyes) {
    const [lx, rx, y] = eyes;
    const reach = {
      eyes: [[13.5, 56, 8, y + 14, lx, y + 3], [50.5, 56, 56, y + 14, rx, y + 3]],
      shh: [[50.5, 56, 54, 42, 36, y + 13]],
      hug: [[13.5, 56, 18, 66, 40, 58], [50.5, 56, 46, 71, 23, 62]],
    }[kind];
    return reach.map(([sx, sy, cx, cy, ex, ey], i) => {
      const d = `M${sx} ${sy} Q${cx} ${cy} ${ex} ${ey}`;
      return g(`nmd-paw nmd-paw-${kind === "shh" ? "r" : "lr"[i]}`, stroke(d, line, 9.2) + stroke(d, coat, 6) + circle(ex, ey, 4.4, coat, line), `${sx} ${sy}`);
    }).join("");
  }

  //: One arm that brings a thing to the lips: long enough to get there, turned out beside the face between sips (the sheet's `nmd-lift`),
  //: with the thing in it turned back by as much, so a cup stays level.
  function liftArm(thing, { coat, line }, [lx, rx, y]) {
    const [x, at] = [(lx + rx) / 2, y + 11.5];
    const d = `M50.5 56 Q57 ${at + 9} ${x + 7} ${at + 3}`;
    return g("nmd-lift", stroke(d, line, 9.2) + stroke(d, coat, 6) + circle(x + 7.5, at + 3, 4, coat, line) + g("nmd-level", thing(x + 2, at), `${x + 6} ${at + 2}`), "50.5 56");
  }

  //: One layer's parts as their own boxes, each with its shapes in a small picture: an animated SVG group is laid out
  //: and painted on the main thread every frame, a box with a picture in it is the compositor's (avatars-mark.js).
  function boxes(source, view, into) {
    let run = null;
    for (const node of [...source.children]) {
      if (node.tagName !== "g") {
        run ||= into.appendChild(document.createElementNS(NS, "svg"));
        if (!run.hasAttribute("viewBox")) {
          run.setAttribute("viewBox", view.join(" "));
          run.setAttribute("preserveAspectRatio", "none");
        }
        run.appendChild(document.importNode(node, true));
        continue;
      }
      run = null;
      const part = into.appendChild(document.createElement("span"));
      part.className = node.getAttribute("class");
      const at = (node.getAttribute("data-at") || "").split(" ").map(Number);
      if (at.length === 2) part.style.transformOrigin = `${((at[0] - view[0]) / view[2]) * 100}% ${((at[1] - view[1]) / view[3]) * 100}%`;
      boxes(node, view, part);
    }
  }
  function layer(name, act, markup, view, before, parent) {
    const source = new DOMParser().parseFromString(`<svg xmlns="${NS}">${markup}</svg>`, "image/svg+xml").documentElement;
    const host = document.createElement("span");
    host.className = `nmd nmd-${act} nmd-in-${name}`;
    host.setAttribute("aria-hidden", "true");
    boxes(source, view, host);
    parent.insertBefore(host, before);
    return host;
  }

  //: What rides an arm, drawn as it looks once the arm has turned: the box is turned back by the same about the same shoulder.
  function held(side, act, spec, limb, grip, full) {
    const name = side === "l" ? "armL" : "armR";
    if (!spec[name]) return;
    const off = grip ? gripOff(grip, side, full) : [0, 0];
    const view = unitsOf(limb);
    const host = layer(name, act, spec[name], view, null, limb);
    host.style.transformOrigin = limb.style.transformOrigin;
    host.style.transform = `rotate(${-full * (grip ? grip[0] : 1)}deg) translate(${(off[0] / view[2]) * 100}%, ${(off[1] / view[3]) * 100}%)`;
  }

  //: `at` turned by `degrees` about `from`, in drawing units.
  function turned([x, y], [px, py], degrees) {
    const a = (degrees * Math.PI) / 180;
    return [px + (x - px) * Math.cos(a) - (y - py) * Math.sin(a), py + (x - px) * Math.sin(a) + (y - py) * Math.cos(a)];
  }

  //: How far from where every hand ends up this kind's does, for a prop drawn at the usual place (`nmGrip`, avatars-draw-held.js).
  function gripOff([swing, px, py, gx, gy], side, full) {
    const sign = side === "r" ? 1 : -1;
    //: Turned inward it works over the lap (a puzzle, a page): the thing stays over the work, where an arm this short of a turn cannot reach.
    if (full * sign > 0) return [0, 0];
    const across = (x) => (side === "r" ? x : 64 - x);
    const own = turned([across(gx), gy], [across(px), py], full * swing);
    const usual = turned([32 + sign * 24.5, 67], [32 + sign * 18.5, 56], full);
    return [own[0] - usual[0], own[1] - usual[1]];
  }

  //: A figure that carries something of its own (a wand, a mug) puts it down for an act that fills that hand: a plain
  //: arm, drawn as the figure's is at rest (avatars-draw-held.js), stands in for the one that holds it.
  function emptyHand(buddy, act, mark, limb) {
    const { coat, line } = tintFor(buddy.dataset.seed || "");
    const d = "M50.5 56 Q55 61 56.5 67";
    limb.classList.add(`nmd-bare-${act}`);
    //: Named, so the rule that hides them is tried on these alone and not on every element (tests/test_css_rule_buckets.py).
    for (const own of limb.children) if (!own.matches(".nmd, .nmp")) own.classList.add("nmd-own");
    layer("bare", act, stroke(d, line, 9.2) + stroke(d, coat, 6), unitsOf(limb), limb.querySelector(".nmd"), limb);
  }

  //: What an act shows before the whole figure: raised paws or the arm that lifts a thing, what lies over its eyes, and its own front shapes.
  function inFront(buddy, act, mark, right) {
    const spec = DOINGS[act];
    const front = spec.front || "";
    if (!spec.paws && !spec.eyes && !spec.lift) return front;
    const eyes = mark.querySelector(".nm-eyes");
    const [x, y, w, h] = eyes ? unitsOf(eyes) : [16, 20, 32, 12];
    const over = (spec.eyes ? spec.eyes(Math.round(x + w / 2), Math.round(y + h / 2)) : "") + front;
    //: A kind whose one "arm" is its tail has no paws to raise.
    if (!(spec.paws || spec.lift) || mark.querySelector(".nmc-tailarm")) return over;
    const at = [+(x + w * 0.28).toFixed(1), +(x + w * 0.72).toFixed(1), +(y + h / 2).toFixed(1)];
    const tint = tintFor(buddy.dataset.seed || "");
    if (spec.paws) return pawArms(spec.paws, tint, at) + over;
    right?.classList.add(`nmd-lifts-${act}`);
    return liftArm(spec.lift, tint, at) + over;
  }

  //: Puts one act's props on the figure that is out, once; a face that is swapped in gets them again.
  function build(buddy, act) {
    const spec = DOINGS[act];
    const mark = buddy.querySelector(".nm-figure:not(.nmb-fig-leaving) > .name-mark.nm-char");
    if (!mark) return;
    const arms = ["l", "r"].map((side) => mark.querySelector(`.nmb-arm-${side}`));
    //: A claw, a tail or a long arm turns a share as far (characters-lazy.css says why), and what it holds is set upright by the same angle.
    const grip = mark.dataset.nmGrip?.split(" ").map(Number);
    const full = buddy.dataset.doSide === "l" && act === "wavepointer" ? [-spec.arms[1], -spec.arms[0]] : spec.arms;
    arms.forEach((limb, i) => limb?.style.setProperty("--nmd-a", `${full[i] * (grip ? grip[0] : 1)}deg`));
    if (mark.querySelector(`.nmd-${act}`)) return;
    const body = mark.querySelector(":scope > .nm-body");
    if (spec.back) layer("back", act, spec.back, unitsOf(body), body.firstChild, body);
    if (spec.under) layer("under", act, spec.under, unitsOf(body), arms[0], body);
    if ((spec.armR || spec.empty) && mark.dataset.nmHeld && arms[1]) emptyHand(buddy, act, mark, arms[1]);
    held("l", act, spec, arms[0], grip, full[0]);
    held("r", act, spec, arms[1], grip, full[1]);
    const front = inFront(buddy, act, mark, arms[1]);
    if (front) layer("front", act, front, [0, 0, 64, 92], null, mark);
  }

  //: A generated companion starts `act`: its props, the act's length for the sheet (from the act table) and its face.
  function show(buddy, act) {
    const spec = DOINGS[act];
    if (!spec || isAtlasSeed(buddy.dataset.seed || "")) return;
    buddy.style.setProperty("--nmd-ms", `${NAME_MARK_BUDDY_ACTS[act].ms}ms`);
    //: A wave at the pointer is toward the side the pointer is on.
    buddy.dataset.doSide = act === "wavepointer" && nmb.pointer && nmb.pointer[0] < nmb.x + 32 ? "l" : "r";
    build(buddy, act);
    if (spec.face) K.nameMarkBuddyExpress(spec.face, NAME_MARK_BUDDY_ACTS[act].ms, { drift: true });
    //: The face swapped in carries no props yet.
    build(buddy, act);
  }

  //: Which of the acts this figure can do: `plain` is what lifts the pick's Atlas-only gate.
  function suit(buddy) {
    const legless = !buddy.querySelector(".nmb-leg");
    const tailless = !buddy.querySelector(".nm-tail, .nm-tails");
    for (const [act, spec] of Object.entries(DOINGS)) NAME_MARK_BUDDY_ACTS[act].plain = !(spec.legs && legless) && !(spec.tail && tailless);
  }

  //: A face swapped in mid-act (`nameMarkBuddyExpress`) is given the running act's props.
  const dress = (buddy) => DOINGS[nmb.act] && build(buddy, nmb.act);
  //: `has`: the act brings props, so getting up from it is the slow way (`nmb-unwind`).
  const has = (act) => Object.hasOwn(DOINGS, act);
  nmb.doings = { acts: DOINGS, has, show, dress, suit };
  const buddy = document.getElementById("nm-buddy");
  if (buddy) suit(buddy);
})();
