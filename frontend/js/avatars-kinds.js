// avatars-kinds.js: what makes each creature kind read from its silhouette: its head and body outline, ears, horns, fins, tail, arms and legs
// Data only, laid over `NAME_MARK_CREATURES` (lazy `characters` bundle). Rows are `[d, fill, stroke, width]` as `nmArt` reads them, in the figure's 64 by 92 box.
(() => {
  const K = window.AvatarKit;
  //: Left-hand rows and their right-hand copy (`@`, mirrored about x 32).
  const both = (...rows) => rows.concat(rows.map(([d, ...rest]) => [`@${d}`, ...rest]));
  //: A soft round limb or tail: its own outline under it, as the figure's arms are drawn.
  const tube = (d, fill, width) => [[d, null, "line", width + 3.2], [d, null, fill, width]];
  const puffs = (list, fill, stroke) => list.map(([x, y, r]) => [`o ${x} ${y} ${r}`, fill, stroke]);

  // --- outlines -----------------------------------------------------------------------
  //: Head shapes: the right half from the crown (32,4) to the shoulder, the left half back, and where the shoulders are.
  const HEADS = {
    std: ["C48 4 59 14 59 29 C59 40 55 46 50.5 50", "C9 46 5 40 5 29 C5 14 16 4 32 4", 50.5, 13.5],
    wide: ["C46 4 56 11 58 22 C68 30 68 46 53 50", "C-4 46 -4 30 6 22 C8 11 18 4 32 4", 53, 11],
    egg: ["C42 4 49 13 50 25 C51 36 54 42 54 50", "C10 42 13 36 14 25 C15 13 22 4 32 4", 54, 10],
    box: ["C54 4 61 6 61 18 L61 40 C61 48 58 50 52 50", "C6 50 3 48 3 40 L3 18 C3 6 10 4 32 4", 52, 12],
    dome: ["C54 -1 70 8 68 22 C66 36 50 42 45 50", "C14 42 -2 36 -4 22 C-6 8 10 -1 32 4", 45, 19],
    flat: ["C52 5 64 14 64 28 C64 40 58 46 52 50", "C6 46 0 40 0 28 C0 14 12 5 32 4", 52, 12],
  };
  const TORSO = "C55 55 56.5 65 53 71.5 C48 76.5 16 76.5 11 71.5 C7.5 65 9 55";
  const TORSOS = {
    broad: "C62 52 68 66 59 74 C50 80 14 80 5 74 C-4 66 2 52",
    plump: "C60 52 66 62 60 72 C52 82 12 82 4 72 C-2 62 4 52",
    slim: "C50 56 50 68 47 74 C42 78 22 78 17 74 C14 68 14 56",
    pear: "C54 58 62 66 58 73 C50 80 14 80 6 73 C2 66 10 58",
  };
  const shaped = (head, torso) => {
    const [right, left, , end] = HEADS[head || "std"];
    return `M32 4 ${right} ${TORSOS[torso] || TORSO} ${end} 50 ${left} Z`;
  };
  //: A kind's outline; a picked build wins over the kind's own torso.
  const nmOutline = (creature, build, shapes = {}) => {
    if (!creature) return null;
    const own = creature.headShape || creature.torso ? shaped(creature.headShape, K.NM_BUILDS[build]?.[0] ? "" : creature.torso) : null;
    return shapes[creature.shape] || creature.outline || own;
  };

  // --- shared pieces ------------------------------------------------------------------
  const roundEars = (cx, cy, r, fill, inner) => both([`o ${cx} ${cy} ${r}`, fill], [`o ${cx + 0.6} ${cy + 0.6} ${r * 0.56}`, inner, 0]);
  const flipper = { l: "M13.5 56 Q6 60 1 66", w: 8.5 };
  const webbed = [["M25 70 L25 82 L13 91 Q18 89 20 92 Q24 89 27 92 Q30 89 32 90 L30 82 L30 70 Z", "#f28e2c"]];
  const burst = (cx, cy, r, spikes, depth, fill, ry = r) => {
    const points = Array.from({ length: spikes * 2 }, (_, i) => {
      const a = (Math.PI * i) / spikes - Math.PI / 2;
      const k = i % 2 ? 1 - depth : 1;
      return `${(cx + Math.cos(a) * r * k).toFixed(1)} ${(cy + Math.sin(a) * ry * k).toFixed(1)}`;
    });
    return [`M${points.join(" L")} Z`, fill];
  };

  const NM_SILHOUETTES = {
    slime: { behind: [["o 62 4 7", "base"], ["o 71 -5 3.6", "base"], ...both(["o 3 34 8 11", "base"])], tall: true },
    voltling: { behind: both(["M22 12 L4 2 L11 0 L-10 -18 L20 -8 L15 -5 L30 6 Z", "base"], ["M-10 -18 L5 -13 L-1 -8 Z", "#2b5f7a", 0]) },
    emberling: { crest: [["M14 12 C0 -4 14 -8 12 -20 C22 -16 22 -8 22 -5 C24 -18 34 -16 34 -25 C46 -18 44 -10 43 -7 C48 -14 54 -14 54 -21 C64 -10 60 2 50 12 Z", "#f3a93b"], ["M24 9 C18 -2 28 -4 30 -12 C38 -4 40 0 37 9 Z", "#fbe27a", 0]], tall: true },
    griffin: {
      wingRise: 1.7, tall: true,
      behind: both(["M10 22 L-6 26 L2 31 L-9 39 L1 41 L-5 52 L8 50 L6 60 L20 50 Z", "#f3e3c0", "#a89658"]),
    },
    elf: { sideEars: null, behind: both(["M10 20 L-13 4 C-8 20 -2 30 9 36 Z", "base"], ["M7 23 L-6 13 C-3 21 1 27 7 31 Z", "#e8a58f", 0]) },
    cactus: { tall: true, behind: both(...tube("M12 50 C-6 52 -7 40 -7 24", "#6fb46c", 11)) },
    panda: { ears: null, behind: roundEars(5, 8, 12.5, "#2b2a28", "#2b2a28") },
    bear: { ears: null, headShape: "flat", torso: "broad", behind: roundEars(12, 5, 9, "base", "#d9b38c"), arm: { l: "M11 56 Q4 62 3 70", w: 9 } },
    koala: { ears: null, behind: [...both(burst(1, 19, 16, 11, 0.16, "base"), ["o 2 20 8", "#f3c6cf", 0])] },
    mouse: { ears: null, torso: "slim", behind: roundEars(6, -2, 14, "base", "#ff9da7"), tall: true },
    monkey: {
      ears: null, behind: roundEars(0, 33, 11.5, "base", "#e8c9a4"), tailUp: true, tailed: tube("M46 72 C66 78 76 60 68 46 C62 36 74 28 76 38", "base", 4),
      crest: [["M27 6 C25 -5 33 -10 41 -9 C36 -6 36 -2 39 6 Z", "base-"]],
    },
    cat: {
      ears: null, tall: true, tailed: tube("M48 72 C66 74 74 56 68 40 C66 32 70 24 75 27", "base", 5.5), tailUp: true,
      behind: both(["M8 24 L8 -12 L28 6 Z", "base"], ["M11 14 L11 -4 L21 5 Z", "#f4a9b8", 0], ["M10 34 L-3 37 L6 40 L-1 46 L14 45 Z", "base"]),
    },
    fox: {
      ears: null, tall: true, headShape: "std",
      behind: both(["M9 22 L-4 -14 C8 -10 20 -2 27 7 Z", "base"], ["M9 14 L2 -7 L19 6 Z", "#3a2a26", 0], ["M10 30 L-9 48 L2 46 L-2 55 L20 50 Z", "#f5f4ef"]),
      tailed: [["M46 74 C66 84 82 66 76 40 C70 46 62 48 60 56 C58 66 54 68 46 66 Z", "base"], ["M76 40 C70 46 62 48 62 54 C68 60 76 58 79 52 Z", "#f5f4ef"]],
    },
    wolf: {
      ears: null, tall: true, behind: both(["M11 18 L11 -15 L28 6 Z", "base"], ["M13 8 L14 -7 L22 6 Z", "#dfe3e8", 0], ["M9 16 L-8 16 L1 24 L-9 33 L1 36 L-6 48 L18 46 Z", "base"]),
      crest: [["M24 6 L27 -3 L30 3 L34 -5 L36 3 L41 -1 L40 7 Z", "base"]],
    },
    tiger: { behind: both(["M10 18 L-9 22 L0 29 L-11 37 L0 41 L-8 52 L16 48 Z", "base"]), tailUp: true, tailed: [...tube("M48 74 C66 78 74 66 72 52 C70 42 74 36 78 38", "base", 6), ["M68 66 L75 68 M68 56 L76 56 M68 46 L75 44", null, "#2b2a28", 2.4]] },
    lion: { behind: [burst(32, 29, 40, 15, 0.14, "#b0703a", 37), burst(32, 29, 33, 13, 0.1, "#c78a48", 31)], tall: true },
    dog: {
      ears: null, behind: [], torso: "slim",
      crest: both(["M14 8 C0 4 -10 18 -9 38 C-9 52 0 58 5 52 C9 46 7 32 10 24 C12 18 16 14 18 12 Z", "#9c755f"]),
    },
    frog: { headShape: "flat", tall: true, hatLift: 17, eyeX: 16.5, eyeY: 2, mouthY: 23, behind: both(["o 14 0 12.5", "base"], ["M14 68 C-6 62 -10 80 -2 86 L-8 91 L8 91 C6 84 10 78 18 78 Z", "base"]) },
    pig: {
      ears: null, headShape: "wide", torso: "plump",
      behind: both(["M16 9 C10 2 0 3 -3 11 C-4 17 0 22 6 24 Z", "base-"]),
      //: The tip folds forward over the head; only a sliver of the inside shows.
      crest: both(["M17 10 C11 6 3 7 -3 11 C-4 18 0 25 7 29 C7 22 10 15 17 10 Z", "base-"], ["M-1 12 C3 9 8 9 12 10", null, "#f07a8e", 1.8]),
      tailUp: true, tailed: tube("M54 66 C68 66 72 52 64 50 C57 49 58 60 66 60 C72 60 74 56 76 52", "base-", 3.2),
    },
    owl: {
      ears: null, headShape: "flat", tall: true, behind: both(["M10 18 L-6 -12 L6 -7 L7 -14 L27 6 Z", "base-"]),
      arm: { l: "M12 52 Q4 60 3 68", w: 7 }, hand: [["M14 46 C-4 50 -8 66 -2 78 L2 70 L5 77 L8 68 L11 73 C14 66 16 56 14 46 Z", "base-"]],
    },
    chick: {
      headShape: "wide", torso: "plump", arm: { l: "M12 56 Q4 56 -1 50", w: 7 },
      crest: [["M31 6 C22 0 20 -8 24 -12 C28 -9 30 -5 31 -2 C30 -10 32 -15 37 -17 C38 -11 36 -6 34 -2 C37 -8 41 -10 45 -9 C43 -3 38 2 33 6 Z", "base"]], tall: true,
    },
    duck: {
      headShape: "egg", torso: "pear", tail: false, legs: webbed, arm: flipper, bill: null, mouthY: 40,
      //: The bill is under the face's layers, so every mood's mouth is drawn on it.
      noseArt: null, facing: [["M32 33 C40 33 48 36 48 40.5 C48 46 40 48.5 32 48.5 C24 48.5 16 46 16 40.5 C16 36 24 33 32 33 Z", "#f28e2c"]],
      behind: [["M46 64 C60 62 68 56 76 40 C78 58 72 72 52 74 Z", "base"], ["M27 6 C24 -6 36 -10 40 -4 C35 -5 33 -2 34 5 Z", "base"]],
    },
    penguin: {
      headShape: "egg", torso: "pear", arm: { l: "M12 50 Q-1 56 -6 70", w: 8 }, legs: webbed,
      crest: both(["M25 21 C20 19 14 18 9 13", null, "#f5c518", 2.4]),
      behind: [["M24 78 L32 95 L40 78 Z", "base"]],
    },
    ghost: { crest: [["M28 6 C24 -6 34 -14 44 -10 C36 -10 34 -4 40 6 Z", "base"]], tall: true },
    alien: { headShape: "dome", torso: "slim" },
    octopus: {
      hatLift: 6, outline: "M32 -3 C51 -3 60 9 60 23 C60 36 51 43 50 50 C48 60 16 60 14 50 C13 43 4 36 4 23 C4 9 13 -3 32 -3 Z",
      legs: [...tube("M20 60 C18 76 -2 72 -2 84 C-2 93 12 92 10 85", "base-", 8), ...tube("M28 62 C28 76 18 78 20 90", "base-", 8), ...tube("M36 62 C36 76 46 78 44 90", "base-", 8), ...tube("M44 60 C46 76 66 72 66 84 C66 93 52 92 54 85", "base-", 8)],
      //: All eight arms: two curl up beside the head, so the small round picture, cut at the neck, still shows what it is.
      behind: both(...tube("M16 52 C2 60 -10 50 -5 40 C-1 33 8 38 4 44", "base-", 7)),
      facing: [["o 13 14 2.6", "base-", 0], ["o 25 2 2.2", "base-", 0], ["o 46 7 2.8", "base-", 0], ["o 52 16 2", "base-", 0]],
      arm: { l: "M13.5 54 Q9 61 7.5 67 C3 78 -13 72 -10 60 C-8 53 -1 55 -3 61", w: 7.5, swing: 0.3, grip: [68, 60] },
    },
    kraken: {
      outline: "M32 -15 C38 -7 47 0 52 5 C58 11 59 20 59 30 C59 44 52 52 50 60 C44 66 20 66 14 60 C12 52 5 44 5 30 C5 20 6 11 12 5 C17 0 26 -7 32 -15 Z", tall: true,
      behind: both(["M16 4 C4 2 -6 6 -9 18 C0 16 6 20 10 28 Z", "base-"]),
      legs: [...tube("M20 62 C18 76 24 82 14 91", "base", 6), ...tube("M29 64 C30 76 26 84 30 91", "base", 6), ...tube("M35 64 C34 76 38 84 34 91", "base", 6), ...tube("M44 62 C46 76 40 82 50 91", "base", 6)],
      arm: { l: "M13.5 56 Q9 61 7.5 67 C2 80 -14 70 -10 52 C-7 40 -16 34 -9 22 C-6 17 0 18 -1 23", w: 6.5, swing: 0.1, grip: [68, 21] },
      hand: [["o -10 46 1.4", "#e98f84", 0], ["o -11 34 1.4", "#e98f84", 0], ["o -3 72 1.4", "#e98f84", 0]],
    },
    bird: { torso: "slim", behind: [["M42 66 L66 80 L58 80 L64 90 L40 76 Z", "base-"]], crest: [["M28 6 C28 -4 38 -8 44 -6 C38 -4 36 0 36 6 Z", "base"]] },
    parrot: {
      tall: true, crest: [["M25 7 C14 -2 16 -14 22 -18 C24 -11 27 -8 29 -7 C26 -15 30 -20 37 -21 C36 -13 38 -8 40 -6 C41 -13 46 -16 52 -14 C49 -6 45 2 38 7 Z", "#3f78c9"]],
      behind: [["M24 68 C22 84 18 90 14 96 L26 92 L30 98 L34 90 L40 96 C40 86 40 76 40 68 Z", "#3f78c9"], ...both(["M10 30 C0 30 -8 36 -12 46 C-4 44 0 46 -2 52 C6 48 10 46 14 46 Z", "base-"])],
    },
    hamster: { headShape: "wide", torso: "plump", ears: null, behind: [...both(["o 5 36 16 14", "#f7dcc2"]), ...roundEars(16, 5, 6, "base", "#ff9da7")], tail: false },
    sheep: {
      behind: [...puffs([[10, 10, 9], [22, 3, 9], [33, 1, 9], [44, 3, 9], [55, 10, 9], 
        [2, 56, 11], [62, 56, 11], [3, 70, 11], [61, 70, 11], [16, 77, 10], [48, 77, 10], [32, 79, 10]], "#f5f4ef", "#a3a29e")],
      marking: [...puffs([[12, 58, 8], [24, 56, 8], [40, 56, 8], [52, 58, 8], [16, 68, 9], [32, 67, 10], [48, 68, 9]], "#f5f4ef", "#c9c7c1")],
      ears: null, tail: false, crest: both(["M12 19 C0 16 -10 22 -11 31 C-2 32 8 29 13 24 Z", "base"], ["o 18 10 7", "#f5f4ef", 0], ["o 29 7 7", "#f5f4ef", 0]),
      arm: { l: "M11 58 Q6 62 6 69", w: 6 },
    },
    cow: {
      ears: null, smallHorns: null, headShape: "box", tall: true,
      behind: both(["M12 12 C0 10 -8 4 -6 -13 C2 -4 10 0 20 3 Z", "#e8dcc0", "#7a6a48"], ["M6 18 C-4 14 -12 18 -12 27 C-4 32 4 28 9 23 Z", "base"]),
    },
    deer: {
      ears: null, antlers: null, tall: true, torso: "slim",
      behind: both(["M14 14 L12 4 C4 4 -4 -2 -7 -12 L-2 -9 L-1 -17 L4 -9 L8 -16 L10 -7 C14 -6 18 -2 21 6 Z", "#6b4a2f"], ["M10 17 C2 10 -6 12 -10 20 C-2 27 5 25 10 21 Z", "base"]),
    },
    unicorn: {
      unihorn: false, tall: true,
      crest: [["M27 7 L36 -20 L37 6 Z", "#f5c518", "#9a7300"], ["M29 2 L36 -1 M31 -5 L36 -8 M33 -11 L36 -13", null, "#9a7300", 1]],
      behind: [["M44 6 C68 6 74 26 68 38 C78 42 76 60 62 64 C68 54 62 50 56 52 C62 40 60 24 44 16 Z", "#e15759"], ["M50 14 C64 18 66 30 60 40 C70 44 70 54 66 58 C70 48 62 46 54 48 C60 36 58 24 50 18 Z", "#edc949", 0]],
    },
    dragon: {
      smallHorns: null, tall: true, behind: [...both(["M12 14 C0 16 -8 14 -15 4 C-12 16 -8 26 10 26 Z", "#e8dcc0", "#8a7a56"]), ["M22 8 L24 -8 L30 2 L32 -13 L36 2 L42 -8 L42 8 Z", "#59a14f"]],
      tailUp: true, tailed: [...tube("M46 72 C64 78 74 66 72 54", "base-", 7), ["M72 58 L62 50 L72 36 L80 50 Z", "base-"]],
    },
    dino: {
      spikes: null, headShape: "egg", torso: "pear", tail: false,
      behind: [...[[40, 6, -20], [48, 14, 8], [51, 28, 22], [54, 46, 34], [58, 62, 46]].map(([x, y, turn]) => {
        const a = ((turn + 24) * Math.PI) / 180;
        const p = (dx, dy) => `${(x + dx * Math.cos(a) - dy * Math.sin(a)).toFixed(1)} ${(y + dx * Math.sin(a) + dy * Math.cos(a)).toFixed(1)}`;
        return [`M${p(-9, 2)} L${p(0, -17)} L${p(9, 2)} Z`, "#59a14f"];
      }), ["M44 62 C58 66 66 76 80 78 C68 86 52 84 42 74 Z", "base"]],
      arm: { l: "M13.5 56 Q10 60 9 63", w: 5 },
    },
    shark: {
      fin: false, tail: false, tall: true, shape: "base",
      outline: "M32 -12 C40 -8 57 8 59 28 C60 40 55 46 50.5 50 C55 55 56 66 46 74 C42 78 38 80 38 86 L26 86 C26 80 22 78 18 74 C8 66 9 55 13.5 50 C9 46 4 40 5 28 C7 8 24 -8 32 -12 Z",
      behind: [["M46 14 C54 2 66 -6 78 -8 C70 2 68 14 70 28 C64 24 58 24 54 28 Z", "base-"], ...both(["M12 44 C0 48 -10 60 -11 74 C-2 66 8 64 16 60 Z", "base-"])],
      stand: [["M32 83 C24 82 16 86 10 94 C20 92 28 92 32 90 C36 92 44 92 54 94 C48 86 40 82 32 83 Z", "base-"]],
      noseArt: [["M22 39 Q32 41 42 39 L40 45 Q32 49 24 45 Z", "#6b2238"], ["M23 39.4 L25 43 L27 40 L29 44 L31 40.4 L33 44 L35 40.4 L37 44 L39 40 L41 39.4 Z", "#ffffff", "#2a2330", 0.5]],
      arm: { l: "M13.5 56 Q8 60 6 66", w: 6 },
    },
    snake: {
      shape: "coil", tail: false, outline: "M32 4 C47 4 58 13 58 26 C58 38 46 44 41 48 C39 54 40 60 44 66 L20 66 C24 60 25 54 23 48 C18 44 6 38 6 26 C6 13 17 4 32 4 Z",
      stand: [["o 32 82 33 9.5", "base"], ["o 30 72 27 8.5", "base"], ["o 33 64 19 7", "base"], ["M8 82 Q32 90 56 82 M12 72 Q30 79 50 72 M21 64 Q33 69 45 64", null, "base-", 2]],
      arm: { r: "M46 82 C60 84 62 74 56.5 67 C51 58 60 46 68 50", w: 6, hideLeft: true, swing: 0.16, grip: [68, 48], from: [46, 82], l: "M18 70 Q12 68 7.5 67" },
    },
    axolotl: {
      gills: null, headShape: "flat", tall: true,
      behind: both(...tube("M10 18 C2 12 -2 8 -5 -1", "#e8364f", 6), ...tube("M8 28 C0 27 -5 27 -10 24", "#e8364f", 6), ...tube("M10 38 C2 42 -2 44 -6 51", "#e8364f", 6)),
      tailed: [["M44 66 C60 62 70 70 74 86 C62 80 52 84 44 76 Z", "base"]],
    },
    crab: {
      eyeY: 13, mouthY: 37, hatLift: 6, headClear: true,
      outline: "M32 22 C48 22 57 31 57 43 C57 57 46 65 32 65 C18 65 7 57 7 43 C7 31 16 22 32 22 Z",
      behind: both(["M18 30 L17 14 L25 14 L24 30 Z", "base"], ["o 21 13 7.5", "base"]),
      legs: [...tube("M20 62 L4 72 L2 84", "base-", 4), ...tube("M24 64 L13 78 L13 90", "base-", 4), ...tube("M29 65 L24 80 L26 90", "base-", 4)],
      arm: { l: "M13 52 Q9 62 7.5 67", w: 8, big: { l: "0 52", r: "64 52" }, swing: 0.16, grip: [68, 42], from: [64, 52] },
      hand: [["M5 69 C-10 72 -21 60 -19 45 C-18 34 -13 28 -9 25 L-4 46 L4 25 C13 30 17 42 13 55 C11 63 9 67 5 69 Z", "base"], ["M-13 42 Q-15 55 -6 62", null, "base+", 2.4]],
    },
    raccoon: {
      ears: null, behind: both(["M8 22 C0 6 2 -4 7 -7 C16 -4 24 2 26 8 Z", "base"], ["M10 14 C7 6 8 2 9 0 C14 2 18 5 20 8 Z", "#2b2a28", 0], ["M9 28 L-5 40 L4 41 L1 48 L16 46 Z", "#f5f4ef"]), tail: false, tailUp: true,
      tailed: [...tube("M48 72 C66 78 76 64 72 44", "base", 11), ["M62 73 L70 80 M68 64 L79 68 M68 52 L79 52", null, "#2b2a28", 4.5]],
    },
    hedgehog: { behind: [["M4 48 L-12 46 L-2 37 L-14 28 L-1 23 L-10 10 L4 10 L0 -5 L14 1 L15 -15 L25 -4 L32 -18 L39 -4 L49 -15 L50 1 L64 -5 L60 10 L74 10 L65 23 L78 28 L66 37 L76 46 L60 48 Z", "#6b4a2f"], burst(32, 26, 34, 15, 0.14, "#8a6440", 28)], quills: null, tall: true, arm: { l: "M13.5 58 Q11 61 10 65", w: 6 } },
    sloth: {
      tail: false, headShape: "flat", behind: [burst(32, 20, 34, 9, 0.12, "base-", 21)],
      arm: { l: "M13 52 C-4 56 -8 72 -6 86", w: 7.5, swing: 0.65, grip: [70, 84] }, hand: [["M-9 85 Q-13 93 -7 95 M-5 87 Q-6 95 0 95", null, "#f3dfc4", 2.2]],
    },
    capybara: { headShape: "box", torso: "broad", ears: null, behind: roundEars(9, 5, 4.6, "base", "#5a3f2e"), legs: [["M20 70 L30 70 L30 89 L18 89 Z", "base-"]] },
    bee: {
      antennae: false, tall: true, wingRise: 1.9,
      behind: [...both(["M26 8 C22 -4 16 -8 12 -10", null, "#2b2a28", 2.6], ["o 11 -12 5", "#2b2a28"]), ["M26 72 L32 95 L38 72 Z", "#2b2a28"]],
    },
    goblin: { sideEars: null, torso: "slim", behind: both(["M10 24 C-2 16 -12 14 -18 8 C-14 24 -6 34 9 38 Z", "base"], ["M6 26 C-2 21 -8 19 -12 16 C-9 24 -3 30 6 33 Z", "#6fae66", 0]), crest: [["M26 6 Q32 -8 38 6 Z", "base"]], tall: true },
    troll: {
      sideEars: null, headShape: "wide", torso: "broad", tall: true,
      behind: both(["o -2 36 9 11", "base"], ["o -2 36 4 6", "#5f8a4f", 0]),
      crest: [["M20 8 L14 -10 L24 -5 L24 -18 L32 -8 L40 -19 L40 -5 L50 -11 L44 8 Z", "#8a4f2a"]], arm: { l: "M11 56 Q3 64 2 72", w: 9 },
    },
    genie: {
      //: A garment ends at the waist, and the tail comes out from under it.
      below: [["M-4 65 Q32 75 68 65 L68 98 L-4 98 Z", "base"], ["M-4 65 Q32 75 68 65", null, "base-", 2]],
      topknot: null, shape: "base", tall: true, outline: "M32 4 C48 4 59 14 59 29 C59 40 55 46 50.5 50 C52.5 56 52 62 50 67 C47 73 38 73 38 78 C38.5 82 44 84 50 82 C43 95 14 91 13 70 C12.7 62 13.7 56 13.5 50 C9 46 5 40 5 29 C5 14 16 4 32 4 Z",
      stand: [], crest: [["M26 6 C24 -2 30 -6 28 -12 C36 -12 44 -18 50 -14 C46 -12 46 -8 42 -8 C40 -2 38 2 38 6 Z", "#2b2a28"], ["M26 2 L39 2 L38 7 L27 7 Z", "#f5c518", "#8a6d00"]],
    },
    mummy: {
      behind: [["M46 8 C58 4 60 -8 76 -8 C68 -2 74 6 66 8 C72 12 72 20 66 24 C62 16 58 18 54 20 Z", "#d8d0bc"], ["M10 26 C-2 28 -4 40 -13 44 C-6 48 -4 46 -2 44 C-4 52 -10 56 -14 60 C-2 62 6 52 8 46 L14 44 Z", "#d8d0bc"], ["M52 58 C62 62 64 74 74 76 C66 82 56 74 50 68 Z", "#d8d0bc"]],
      arm: { l: "M13.5 54 Q5 54 -3 52", w: 6 },
    },
    zombie: {
      headShape: "egg", behind: [["M42 10 C46 -6 62 -4 62 8 C64 16 56 20 50 20 Z", "#d98a9a", "#8a4a5a"], ["M16 12 L4 4 L14 4 L10 -6 L22 2 L24 10 Z", "#4a5a3a"]],
      arm: { l: "M13.5 56 Q4 54 -8 56", w: 6.5 },
    },
    cyclops: { torso: "broad", tall: true, sideEars: null, behind: both(["M10 24 L-12 18 C-10 30 -2 38 10 40 Z", "base"]), crest: [["M25 7 L33 -18 L41 7 Z", "#e8dcc0", "#8a7a56"]] },
    golem: {
      headShape: "box", torso: "broad", arm: { l: "M8 56 Q-2 64 -3 72", w: 11 },
      behind: [...both(["M12 40 L2 36 L-13 44 L-14 58 L-2 64 L12 60 Z", "#8f8a7b"], ["M14 6 L0 2 L-5 16 L8 24 Z", "#8f8a7b"]), ["M17 8 L21 -5 L31 -1 L35 -11 L47 -6 L49 8 Z", "#8f8a7b"]], tall: true,
      legs: [["M19 68 L31 68 L31 90 L15 90 Z", "base-"]],
    },
    minotaur: { bullHorns: false, tall: true, torso: "broad", behind: both(["M14 14 C-6 16 -16 2 -10 -16 C-6 -4 4 2 20 4 Z", "#e8dcc0", "#7a6a48"], ["o 1 28 8 4.6", "base"]) },
    medusa: {
      snakeHair: null, tall: true,
      behind: [...both(...tube("M12 14 C0 12 -2 0 -10 -2", "#3f7f3a", 6.5), ...tube("M8 26 C-4 28 -4 16 -12 18", "#3f7f3a", 6.5), ...tube("M8 40 C-2 44 0 56 -10 56", "#3f7f3a", 6.5), ["o -10 -2 5 4", "#3f7f3a"], ["o -12 18 5 4", "#3f7f3a"], ["o -10 56 5 4", "#3f7f3a"]),
        ...tube("M22 8 C16 -4 28 -6 22 -16", "#3f7f3a", 6.5), ...tube("M42 8 C48 -4 36 -6 42 -16", "#3f7f3a", 6.5), ["o 22 -16 4 5", "#3f7f3a"], ["o 42 -16 4 5", "#3f7f3a"]],
    },
    phoenix: {
      flameCrest: false, tall: true,
      crest: [["M20 8 C12 -6 20 -10 18 -20 C26 -16 28 -10 27 -7 C28 -16 34 -18 33 -24 C42 -18 42 -10 40 -7 C44 -14 50 -14 50 -20 C56 -10 50 2 44 8 Z", "#f28e2c"], ["M28 7 C24 -2 30 -5 32 -12 C38 -4 38 0 36 7 Z", "#edc949", 0]],
      behind: [["M24 70 C20 82 10 86 6 98 C18 92 22 94 24 98 C28 92 30 92 32 98 C34 90 40 92 46 98 C46 88 38 82 40 70 Z", "#e15759"]],
    },
    yeti: {
      wool: null, mask: "#9fb8d0", torso: "broad", tall: true, behind: [burst(32, 38, 42, 13, 0.14, "#e8eef5", 40), ...both(["M14 12 C6 8 4 0 8 -8 C10 0 16 2 22 6 Z", "#8fa6bd"])],
      arm: { l: "M11 54 Q1 62 0 74", w: 10 },
    },
    bat: { ears: null, tall: true, torso: "slim", behind: both(["M8 24 L-4 -19 C12 -12 22 -2 28 7 Z", "base"], ["M9 14 L2 -10 L20 6 Z", "#ff9da7", 0]), wingRise: 1.75 },
    redpanda: { ears: null, tall: true, behind: both(["M8 26 C-6 12 -8 -6 -3 -14 C10 -12 22 -1 27 8 Z", "#fbf1e2"], ["M10 19 C1 10 -1 0 1 -7 C9 -6 17 0 21 8 Z", "#c2592e", 0], ["M10 30 L-8 38 L0 40 L-6 50 L14 46 Z", "#fbf1e2"]) },
    otter: {
      ears: null, headShape: "wide", torso: "slim", behind: roundEars(15, 7, 4.8, "base-", "#4a3226"),
      facing: [["o 23 40 11 8.4", "#e9d6bd", 0], ["o 41 40 11 8.4", "#e9d6bd", 0]],
      tailed: [["M40 66 C56 66 66 80 84 90 C70 96 48 92 36 76 Z", "base-"]], tail: false, arm: { l: "M16 56 Q18 62 24 63", w: 6.5 },
    },
    seal: {
      headShape: "egg", torso: "pear", shape: "base", arm: { l: "M11 58 Q2 66 -9 70", w: 9 },
      behind: both(["M16 38 C4 40 -8 48 -11 63 C-2 58 6 60 14 58 Z", "base-"]),
      stand: [["M22 74 C16 84 4 84 -4 92 C8 96 22 90 32 82 C42 90 56 96 68 92 C60 84 48 84 42 74 Z", "base-"]],
    },
    turtle: { headShape: "egg", behind: [["o 32 48 41 32", "#4b8a55"], ["M-4 42 C8 18 56 18 68 42 M10 30 L1 26 M19 22 L14 17 M45 22 L50 17 M54 30 L63 26", null, "#2f6647", 2]], arm: flipper, tall: true },
    squirrel: {
      tailUp: true, tailed: [["M46 76 C74 84 86 52 76 26 C74 8 88 4 80 -8 C66 -18 50 -2 56 14 C62 24 68 34 64 46 C60 56 54 62 44 64 Z", "base-"], ["M66 -4 C58 8 70 22 72 36", null, "base+", 3]],
      tall: true, torso: "slim",
    },
    snowleopard: { behind: roundEars(10, 6, 7, "base", "#f4c4cc"), ears: null, torso: "plump", tailUp: true,
      tailed: [...tube("M46 72 C70 82 82 62 72 52 C66 46 72 38 76 42", "#dfe3e8", 12), ...puffs([[60, 76, 2.4], [73, 66, 2.4], [72, 49, 2.4]], null, "#5a6170")] },
    robot: { headShape: "box", torso: "slim", legs: [["M22 68 L29 68 L29 84 L31 84 L31 90 L17 90 L17 84 L22 84 Z", "#7d8a99"]] },
    jellyfish: {
      tall: true, hatLift: 4,
      outline: "M32 0 C55 0 68 15 68 34 C68 40 66 44 64 48 Q58 42 53 49 Q47 42 42 49 Q37 42 32 49 Q27 42 22 49 Q17 42 11 49 Q6 42 0 48 C-2 44 -4 40 -4 34 C-4 15 9 0 32 0 Z",
      legs: [...tube("M12 46 C6 60 18 66 10 80 C8 86 12 90 14 92", "base-", 3), ...tube("M23 46 C28 60 16 70 24 92", "base+", 3), ...tube("M32 46 C26 62 38 70 32 88", "base-", 3), ...tube("M41 46 C36 60 48 70 40 92", "base+", 3), ...tube("M52 46 C58 60 46 66 54 80 C56 86 52 90 50 92", "base-", 3)],
      arm: { l: "M8 44 Q10 58 7.5 67 C5 74 10 78 6 84", w: 3.4 },
    },
    snowman: {
      shape: "base", outline: "M32 4 C45 4 54 13 54 25 C54 34 50 40 44 44 C55 47 62 57 62 66 C68 90 48 92 32 92 C16 92 -4 90 2 66 C2 57 9 47 20 44 C14 40 10 34 10 25 C10 13 19 4 32 4 Z",
      stand: [], arm: { l: "M13.5 56 Q6 54 -6 44", w: 2.4 }, hand: [["M-2 47 L-9 49 M-3 46 L-4 38", null, "#8a5a2b", 2.2]],
    },
    pumpkin: {
      outline: "M32 8 C38 2 52 3 59 12 C72 22 70 44 58 52 C63 58 60 72 52 75 C46 79 38 74 32 77 C26 74 18 79 12 75 C4 72 1 58 6 52 C-6 44 -8 22 5 12 C12 3 26 2 32 8 Z",
    },
    kitsune: {
      behind: [[-118, "#e0665a"], [-70, "#e0665a"], [70, "#e0665a"], [118, "#e0665a"]].flatMap(([turn, tip]) => {
        const a = (turn * Math.PI) / 180;
        const p = (r, w) => `${(32 + Math.sin(a) * r + Math.cos(a) * w).toFixed(1)} ${(52 - Math.cos(a) * r + Math.sin(a) * w).toFixed(1)}`;
        return [[`M${p(10, -5)} C${p(28, -18)} ${p(40, -10)} ${p(48, 0)} C${p(40, 10)} ${p(28, 18)} ${p(10, 5)} Z`, "base"],
          [`M${p(38, -7.6)} Q${p(44, -5)} ${p(48, 0)} Q${p(44, 5)} ${p(38, 7.6)} Q${p(41, 0)} ${p(38, -7.6)} Z`, tip, 0]];
      }),
      tailed: [], tall: true,
    },
    oni: { behind: [burst(32, 24, 37, 10, 0.2, "#3a2a44", 31), ["M54 52 L70 18 C76 14 82 20 78 26 L62 56 Z", "#6b4a2f"]], tall: true },
    faun: { behind: both(["M16 10 C2 -6 -16 6 -12 22 C-9 34 6 34 6 24 C2 28 -4 22 -2 16 C0 10 8 10 14 16 Z", "#8a6a4a"]), crest: [], tall: true, wool: null, torso: "slim" },
    pegasus: { tall: true, wingRise: 2.2, behind: [["M46 8 C62 6 76 16 74 30 C80 36 76 46 68 46 C70 38 64 36 58 36 C62 24 56 18 46 16 Z", "#8ec1ec"]] },
    jackalope: { crest: both(["M20 9 C16 4 6 6 0 5 C-6 4 -10 0 -14 -6 C-9 -4 -6 -3 -3 -3 C-6 -8 -6 -12 -5 -16 C-1 -11 0 -8 0 -3 C3 -6 5 -10 5 -14 C9 -9 9 -4 8 -1 C16 -2 24 0 27 7 Z", "#6b4a2f"]), tall: true },
    moonrabbit: { ears: null, behind: both(["M24 8 C8 -8 -12 -2 -12 24 C-12 40 -2 42 2 34 C4 24 8 16 20 16 Z", "base"], ["M16 7 C4 0 -6 6 -6 24 C-6 32 -2 32 -1 28 C0 18 6 11 16 11 Z", "#c8b4ee", 0]), tall: true },
  };

  // --- the box ------------------------------------------------------------------------
  //: The companion rests in its box plus about 6 px a side, so what reaches further is drawn in towards it.
  const ROWS = ["behind", "crest", "facing", "marking", "tailed", "legs", "stand", "hand", "noseArt"];
  const tuck = (x) => (x < -2 ? -2 + (x + 2) * 0.6 : x > 66 ? 66 + (x - 66) * 0.6 : x);
  const tuckPath = (d) => {
    if (d.startsWith("@")) return `@${tuckPath(d.slice(1))}`;
    //: `o cx cy rx ry`: only the centre moves.
    let i = d.startsWith("o ") ? -1 : 0;
    return d.replace(/-?[\d.]+/g, (n) => {
      i += 1;
      const isX = d.startsWith("o ") ? i === 0 : i % 2 === 1;
      return isX ? String(Number(tuck(Number(n)).toFixed(1))) : n;
    });
  };

  for (const [kind, extra] of Object.entries(NM_SILHOUETTES)) {
    const creature = K.NAME_MARK_CREATURES[kind];
    if (!creature) continue;
    Object.assign(creature, extra);
    for (const key of ROWS) if (creature[key]?.length) creature[key] = creature[key].map(([d, ...rest]) => [tuckPath(d), ...rest]);
  }
  /** The gloss on a bare crown. The round head's is drawn by hand; a head of its own shape has the piece of its own outline
   *  left of the crown, drawn in towards the middle, so the light lies on the head and never beside it. */
  const nmSheen = (ctx, parent) => {
    const { creature, bodyPath } = ctx;
    const look = { class: "nmc-sheen", fill: "none", stroke: "#ffffff", "stroke-opacity": 0.55, "stroke-width": 2.2, "stroke-linecap": "round" };
    const round = bodyPath.includes("C5 14 16 4 32 4");
    //: A person's is where it always was: a saved figure draws as it did.
    if (!creature) return ctx.make("path", { ...look, d: "M12 14 Q16 6 25 4" }, parent);
    if (round) return ctx.make("path", { ...look, d: "M14 16.5 Q17.5 9.5 25.5 7.6" }, parent);
    const top = Number(bodyPath.match(/^M\S+ (\S+)/)[1]);
    return ctx.make("path", { ...look, d: bodyPath, pathLength: 100, "stroke-dasharray": "6 100", "stroke-dashoffset": -89, transform: `translate(4.8 ${((top + 26) * 0.15).toFixed(2)}) scale(0.85)` }, parent);
  };
  //: A creature's colour is its own until one is picked, and so are its wings until "None" is.
  const nmCoat = (creature, style) => K.NM_TONES[style.coat] || creature.head;
  const nmWingOf = (reading, creature) => reading.wing || (reading.unwinged ? null : creature?.wing) || null;
  Object.assign(K, { nmCoat, nmWingOf, nmOutline, nmSheen });
})();
