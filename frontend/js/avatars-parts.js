// avatars-parts.js: the wider wardrobe of the generated characters: more hair, builds, clothes, legs, shoes, hats, things on the back and held
// L-general-8500. Data in one row shape, drawn by `nmArt`; it shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  //: **Art rows.** `[shape, fill, stroke, width]`. A shape is a path, or `o cx cy rx ry` for a circle or an ellipse. A fill is a hex or a
  //: palette word (`nmPaint`), with `-` or `+` after it for its shade or its light; no stroke means the fill's own outline, 0 means none, and
  //: a row with no fill is a line. Every row is still drawing, so a part costs its picture once and nothing at rest.
  //:
  //: **None of these is read from a name.** The word lists in `avatars-mood.js` and its rolls are as they were, so every name and every saved
  //: figure draws as it did (`tests/test_saved_figures_8500.py`); a new part is worn only when it is picked, or by a costume or a new Shuffle.
  const mirror = (rows) => rows.concat(rows.map(([d, ...rest]) => [`@${d}`, ...rest]));
  const TONES = {
    cream: "#f3ead7", grey: "#9aa3ad", charcoal: "#45444e", black: "#2b2a31", brown: "#8a5a3b", sand: "#d8bd94", mustard: "#e0a93a", orange: "#ea8345",
    coral: "#ea6f62", red: "#cf4640", wine: "#8f2f45", pink: "#ee97b8", lilac: "#b69be6", purple: "#7a5bc0", blue: "#4878cc", sky: "#7fbbe8",
    teal: "#2f8f8a", mint: "#8bd2b4", green: "#4b9a5f", forest: "#2f6647", olive: "#7f8440",
  };
  const PAINT = { ink: "#2a2330", white: "#ffffff", cream: "#f5f0e4", gold: "#eebc3d", steel: "#c9d1d9", wood: "#8a5a2b", leather: "#7d4c2c", red: "#d8493f", dark: "#33323a" };

  function nmPaint(word, own) {
    if (!word || word[0] === "#") return word || null;
    if (word.endsWith("-line")) return own[word] || K.nmLineFor(nmPaint(word.slice(0, -5), own));
    const last = word[word.length - 1];
    const lift = last === "-" || last === "+" ? last : "";
    const plain = lift ? word.slice(0, -1) : word;
    const hex = own[plain] || PAINT[plain] || TONES[plain];
    return lift ? K.nmMix(hex, lift === "-" ? "#000000" : "#ffffff", lift === "-" ? 0.2 : 0.35) : hex;
  }

  function nmArt(ctx, parent, rows, own) {
    const flipped = [];
    for (const [d, fill, stroke, width] of rows || []) {
      const colour = nmPaint(fill, own);
      const line = stroke === 0 ? null : nmPaint(stroke, own) || (colour ? K.nmLineFor(colour) : null);
      const host = d[0] === "@" ? (flipped[0] ||= ctx.make("g", { transform: "matrix(-1 0 0 1 64 0)" }, parent)) : parent;
      const at = d[0] === "@" ? d.slice(1) : d;
      const look = { fill: colour || "none", stroke: line, "stroke-width": line ? width || (colour ? ctx.LW : 1.4) : null, "stroke-linejoin": "round", "stroke-linecap": "round" };
      if (at[0] === "o") {
        const [, cx, cy, rx, ry] = at.split(" ");
        ctx.make("ellipse", { cx, cy, rx, ry: ry || rx, ...look }, host);
      } else ctx.make("path", { d: at, ...look }, host);
    }
  }

  // --- hair -------------------------------------------------------------------
  //: The same shape as `NM_HAIR_STYLES` (avatars-draw.js), with rows of their own: `tops` stands on the crown and goes under a hat,
  //: `behind` falls behind the body, `falls` in front of it.
  const PULLED = "M5 30 C3 16 13 2 32 2 C51 2 61 16 59 30 L56.5 30 C56 23 52 17 46 14 C41 12 36 12.5 32 14 C28 12.5 23 12 18 14 C12 17 8 23 7.5 30 Z";
  const PARTED = "M4 36 C1 24 3 12 11 5 C18 -1 26 -2 32 -2 C38 -2 46 -1 53 5 C61 12 63 24 60 36 L56.5 36 C56.5 29 55 24.5 51.5 18 C46 16 38 14 33 7 L31 7 C26 14 19 15.5 14 17.2 C10.5 19.5 7.5 28 7.5 36 Z";
  const LONG_BACK = "M3 30 C2 10 16 -1 32 -1 C48 -1 62 10 61 30 L62 64 C57 66 53 65 51 62 L13 62 C11 65 7 66 2 64 Z";
  const plait = [42, 47.5, 53, 58.5].map((y) => [`o 7.5 ${y} 3.7 3.5`, "hair", "hairline"]);
  const NM_HAIR_MORE = {
    afro: {
      front: "M5 30 C3 16 14 3 32 3 C50 3 61 16 59 30 L56.5 30 C55 24 52 18.5 48 17 L16 17 C12 18.5 9 24 7.5 30 Z",
      backCurls: [[3, 32, 7], [61, 32, 7], [0, 22, 8.5], [64, 22, 8.5]],
      curls: [[4.5, 27, 5.4], [2.5, 16, 8], [9, 4.5, 9], [20, -3, 9], [32, -5.5, 9.4], [44, -3, 9], [55, 4.5, 9], [61.5, 16, 8], [59.5, 27, 5.4], [14.5, 11.6, 5], [23, 10.4, 5], [32, 9.8, 5], [41, 10.4, 5], [49.5, 11.6, 5]],
      shine: "M9 3 Q15 -5 25 -8",
      tall: true,
    },
    puffs: { front: PULLED, tops: mirror([["o 8 -1 9.4", "hair", "hairline"], ["M3 -2 Q6 1 9 -2 M8 -6 Q11 -4 13 -7 M8 4 Q11 5 13 2", null, "hair-", 1]]), part: "M32 2 L32 14", strands: ["M24 4 C18 7 13 10 10 16", "M40 4 C46 7 51 10 54 16"], shine: "M17 9 Q20 6 25 4", tall: true },
    spacebuns: { front: "M5 31 C3 16 13 1 32 1 C51 1 61 16 59 31 L56.5 31 C55.5 25 53 20 49 17 L44 14.4 L38 17.2 L32 14.4 L26 17.2 L20 14.4 L15 17 C11 20 8.5 25 7.5 31 Z", tops: mirror([["o 11 0 7.6", "hair", "hairline"], ["M7 0 A4 4 0 1 1 11.6 4 A2 2 0 1 1 11.4 0", null, "hair-", 1.1]]), part: "M32 1 L32 9", shine: "M16 9 Q20 5 26 4", tall: true },
    braids: { front: PARTED, falls: mirror([...plait, ["o 7.5 63 2.4 1.7", "tie"], ["M5.4 64.6 L7.5 70 L9.6 64.6 Z", "hair", "hairline"]]), part: "M32 -1 L32 7", strands: ["M30 5 C26 11 19 15 11 20", "M34 5 C38 11 45 15 53 20"], shine: "M12 12 Q17 5 25 2" },
    twintails: { front: "M5 33 C2 18 11 1 32 1 C53 1 62 18 59 33 L56.5 33 C56 27 54.5 22 52 18 L48 14.4 L43 17.4 L38 14.4 L33 17.4 L28 14.4 L23 17.4 L18 14.4 L12 18 C9.5 22 8 27 7.5 33 Z", behind: mirror([["M10 9 C-9 8 -16 28 -11 50 C-9 59 -3 60 -2 52 C-2 40 1 29 10 22 Z", "hair", "hairline"], ["M4 14 C-6 20 -8 36 -6 50", null, "hair-", 1.1], ["o 8.4 13 2.6 3.8", "tie"]]), part: "M32 1 L32 8", shine: "M14 11 Q18 5 26 3" },
    pixie: { front: "M5 29 C3 14 14 0 33 -1 C52 -1 62 14 59 34 C57.5 32 56.5 29 55 25 C54 21.5 52.5 19 50 17 C42 17.4 30 16 21 11 C19 14 15.5 16.6 12 18.6 C9.5 21 8 25 7.5 29 Z", strands: ["M23 6 C32 11 42 13 52 16", "M27 2 C37 5 47 9 55 15", "M15 6 C12 9 10 12 8 17"], shine: "M31 3 C39 4 46 7 52 11" },
    mullet: { back: "M6 24 C2 40 2 54 6 63 C10 61 12 62 15 65 C22 61 42 61 49 65 C52 62 54 61 58 63 C62 54 62 40 58 24 Z", front: "M5 31 C3 24 3 17 6 12 C9 4 18 -1 32 -2 C46 -1 55 4 58 12 C61 19 61 25 59 31 L56.5 31 C56 26 54.5 22 52 18.5 L47 14.6 L42 17.4 L37 14.4 L32 17.4 L27 14.4 L22 17.4 L17 14.6 L12 18.5 C9.5 22 8 26 7.5 31 Z", strands: ["M16 10 Q19 6 24 4", "M29 8 Q31 4 35 2", "M42 8 Q46 5 50 7"], shine: "M12 10 Q17 4 25 1" },
    topknot: { sides: "M5 31 C3 22 5 11 12 6 C20 1 44 1 52 6 C59 11 61 22 59 31 L56.5 31 C56 26 55 22 52.5 19 L48 17.5 L16 17.5 L11.5 19 C9.5 22 8 26 7.5 31 Z", front: "M12 13 C14 4 22 0 32 0 C42 0 50 4 52 13 C44 9 20 9 12 13 Z", tops: [["o 32 -5.5 6", "hair", "hairline"], ["M28.6 -5 Q32 -9.6 35.6 -5.4", null, "hair-", 1], ["o 32 0.6 4 1.6", "tie"]], strands: ["M20 9 Q26 4 30 2", "M44 9 Q38 4 34 2"], tall: true },
    halfup: { back: LONG_BACK, front: "M3 46 C1 28 5 2 32 2 C59 2 63 28 61 46 L57 46 L56.5 30 C56 23 52 17 46 14 C41 12 36 12.5 32 14 C28 12.5 23 12 18 14 C12 17 8 23 7.5 30 L7 46 Z", tops: [["o 32 -4 6.6", "hair", "hairline"], ["M28.4 -3.6 Q32 -8.6 35.8 -4", null, "hair-", 1], ["o 32 2.2 4.4 1.7", "tie"]], strands: ["M24 4 C20 8 16 12 12 18", "M40 4 C44 8 48 12 52 18", "M8.5 26 L8 43", "M55.5 26 L56 43"], shine: "M13 12 Q18 5 25 4", tall: true },
    bowl: { front: "M4 33 C0 14 13 -2 32 -2 C51 -2 64 14 60 33 L56.5 33 C56.4 27 55.6 22 54 17.2 C46 15.6 18 15.6 10 17.2 C8.4 22 7.6 27 7.5 33 Z", strands: ["M20 3 L18 13", "M28 1 L27 13", "M36 1 L37 13", "M44 3 L46 13"], shine: "M11 10 Q17 2 27 0" },
    hime: { back: "M3 30 C2 10 16 -2 32 -2 C48 -2 62 10 61 30 L63 74 C56 76 52 75 50 72 L14 72 C12 75 8 76 1 74 Z", front: "M3 48 C0 26 4 -2 32 -2 C60 -2 64 26 61 48 L54 48 C55 38 55 28 53 17.2 C45 15.8 19 15.8 11 17.2 C9 28 9 38 10 48 Z", strands: ["M20 3 L19 13", "M27 1 L26.4 13", "M37 1 L37.6 13", "M44 3 L45 13", "M7 26 L6.6 45", "M57 26 L57.4 45"], shine: "M12 10 Q18 3 28 1" },
    shag: { back: "M3 28 C0 42 -2 50 1 58 L7 53 L10 61 L15 55 L20 62 L44 62 L49 55 L54 61 L57 53 L63 58 C66 50 64 42 61 28 Z", front: "M4 42 C0 22 6 -3 32 -3 C58 -3 64 22 60 42 L56 36 C56 29 55 24 52 18 L48 13.6 L43 17.2 L38 13.6 L32 17.2 L26 13.6 L21 17.2 L16 13.6 L12 18 C9 24 8 29 8 36 Z", strands: ["M17 8 Q20 3 26 1", "M30 9 Q32 4 37 2", "M43 9 Q47 5 52 7", "M7 26 Q5.6 32 6 38", "M57 26 Q58.4 32 58 38"], shine: "M11 11 Q16 4 24 1" },
    cornrows: { shaved: true, front: "M6 26 C5 10 17 1.6 32 1.6 C47 1.6 59 10 58 26 C55 19 51 16 46 15.4 C38 14 26 14 18 15.4 C13 16 9 19 6 26 Z", behind: mirror([[45, 11], [51, 13]].map(([y, x]) => [`M${x - 5} 30 L${x - 7} ${y + 4}`, null, "hair", 3.4])), strands: ["M12 17 Q15 9 20 5", "M19 14.4 Q21 8 25 3.6", "M27 13.4 L29 2.6", "M37 13.4 L35 2.6", "M45 14.4 Q43 8 39 3.6", "M52 17 Q49 9 44 5"] },
    fauxhawk: { sides: "M5 31 C3 22 5 11 12 6 C20 1 44 1 52 6 C59 11 61 22 59 31 L56.5 31 C56 26 55 22 52.5 19 L48 17.5 L16 17.5 L11.5 19 C9.5 22 8 26 7.5 31 Z", front: "M17 15.6 C14 8 17 -1 23 -4 L25 -8 L30 -6 L33 -11 L37 -6 L42 -8 L43 -3 C49 1 50 9 47 15.6 C40 17.4 24 17.4 17 15.6 Z", strands: ["M24 -2 Q22 6 23 13", "M32 -6 L32 13", "M40 -3 Q43 6 41 13"], shine: "M21 2 Q22 -2 26 -4", tall: true },
    flare: { front: "M4 33 C1 27 0 20 2 13 L-6 9 L4 5 L1 -6 L13 -2 L16 -14 L25 -5 L34 -18 L39 -5 L51 -13 L51 -1 L63 -5 L59 6 L70 9 L62 14 C64 21 63 27 60 33 L56.5 31 C56 26 55 22 52 17.6 L46 12 L42 17.2 L37 12.6 L33 17.4 L27 12 L22 17.2 L17 12.6 L12 18 C9.5 22 8 26 7.5 31 Z", strands: ["M17 8 L18 -3", "M28 7 L33 -8", "M42 7 L47 -5", "M10 14 L4 9", "M54 14 L61 9"], shine: "M10 8 Q14 2 19 0", tall: true },
  };
  const NM_MORE_HAIR_TONES = { silver: "#c3c8d2", white: "#eeeae2", pink: "#ec8fb5", teal: "#3a9c9c", blue: "#4f7fd0", purple: "#8a63c4", green: "#5c9f58", red: "#cf4238" };
  const NM_MORE_SKINS = [
    { name: "ivory", skin: "#fbe0c4", hair: ["black", "brown"] }, { name: "honey", skin: "#d99a62", hair: ["black", "espresso"] },
    { name: "bronze", skin: "#ab6f42", hair: ["black"] }, { name: "ebony", skin: "#5c3626", hair: ["black"] },
    { name: "mint", skin: "#9fdcb8", hair: ["black"] }, { name: "lilac", skin: "#c5b2ee", hair: ["black"] }, { name: "sky", skin: "#9ccbf0", hair: ["black"] }, { name: "rose", skin: "#f2abc4", hair: ["black"] },
  ];

  // --- the body ---------------------------------------------------------------
  //: The torso below the neck, by build; the head stays the look's own (`NM_CHAR_BODY*`), so hair, hats and faces fit every one.
  const NM_BUILDS = {
    slim: ["C52.5 54 53.5 64 50.5 71.5 C46.5 76 17.5 76 13.5 71.5 C10.5 64 11.5 54", 0],
    sturdy: ["C57.5 53 59.5 62 55 71.5 C50 77 14 77 9 71.5 C4.5 62 6.5 53", 0],
    round: ["C56 54 62.5 66 56 73.5 C50 79 14 79 8 73.5 C1.5 66 8 54", 0],
  };
  function nmBuild(path, build) {
    const torso = NM_BUILDS[build]?.[0];
    return torso ? path.replace(/C55 55 56\.5 65 53 71\.5 C48 76\.5 16 76\.5 11 71\.5 C7\.5 65 9 55/, torso) : path;
  }

  // --- clothes ----------------------------------------------------------------
  //: `rows` lie on the garment and are cut to the body, `over` hang off it; `sleeve` is the sleeve it comes with, `cloth` the one colour it
  //: always is, `under` the colour of what shows beneath it, and `long` says it reaches the knee, so no trousers are drawn over it.
  const hem = (y) => `M0 ${y} C12 ${y + 2} 52 ${y + 2} 64 ${y}`;
  const lapels = [["M22 52 L32 68 L42 52 Z", "cream", "a-line", 1], ["M20 51 L32 69 L27 72 L15 54 Z", "a-", "a-line", 1], ["M44 51 L32 69 L37 72 L49 54 Z", "a-", "a-line", 1]];
  const crossed = (colour) => [["M42 51 L26 70 L20 70 L38 50 Z", colour, "a-line", 1], ["M22 51 L40 71 L46 71 L26 50 Z", colour, "a-line", 1]];
  const NM_WEAR = {
    stripes: { sleeve: "long", rows: [57.5, 62.5, 67.5, 72.5].map((y) => [hem(y), null, "b", 2]).concat([["M25 53 C28 57 36 57 39 53", null, "a-line", 1.2]]) },
    dungarees: { sleeve: "short", under: "b", rows: [["M20 60 L44 60 L47 92 L17 92 Z", "a"], ["M20 61 L15 51 M44 61 L49 51", null, "a-line", 5.6], ["M20 61 L15 51 M44 61 L49 51", null, "a", 3.4], ["M27 65 L37 65 L36 71 L28 71 Z", "a-", "a-line", 1], ["o 21.4 61.5 1.4", "gold"], ["o 42.6 61.5 1.4", "gold"]], legs: "a" },
    varsity: { sleeve: "long", arms: "cream", rows: [["M25 52 L32 60 L39 52 Z", "cream", "a-line", 1], ["M32 60 L32 80", null, "a-line", 1.1], [hem(70), null, "cream", 3], ["o 29.4 64 0.9", "cream", 0], ["o 29.4 68 0.9", "cream", 0], ["M41 60 L45 60 M43 60 L43 65.6", null, "cream", 1.9]] },
    cardigan: { sleeve: "long", under: "cream", rows: [["M24 50 L30 66 L30 92 L0 92 L0 50 Z", "a"], ["M40 50 L34 66 L34 92 L64 92 L64 50 Z", "a"], ["o 28 67 0.9", "cream", 0], ["o 28 71.5 0.9", "cream", 0], [hem(72), null, "a-line", 0.9]] },
    turtleneck: { sleeve: "long", rows: [["M18 47 C24 52 40 52 46 47 L48 53 C40 58 24 58 16 53 Z", "a+", "a-line", 1.1], ["M24 51 L23.6 55 M29 52 L29 56 M35 52 L35 56 M40 51 L40.4 55", null, "a-line", 0.8]] },
    flannel: { sleeve: "long", rows: [[hem(59), null, "b", 1.8], [hem(66), null, "b", 1.8], [hem(73), null, "b", 1.8], ["M18 50 L17 80 M25 50 L24.6 80 M39 50 L39.4 80 M46 50 L47 80", null, "b", 1.4], ["M32 58 L32 80", null, "a-line", 1.1], ["M24 51 L32 59 L40 51 L43 57 L36 61 L32 58 L28 61 L21 57 Z", "a", "a-line", 1]] },
    kit: { sleeve: "short", rows: [["M25 52 L32 59 L39 52", null, "b", 2], ["M28.4 62 L35.6 62 L31 72", null, "b", 2.2], ["M12 52 L10 80 M52 52 L54 80", null, "b", 2.4]] },
    tunic: { sleeve: "short", rows: [["M27 52 L32 62 L37 52 Z", "b", "a-line", 1], ["M29 55.4 L35 57.6 M35 55.4 L29 57.6", null, "a-line", 0.8], ["M0 68 C12 70 52 70 64 68 L64 72.4 C52 74.4 12 74.4 0 72.4 Z", "leather"], ["M29.4 68.4 L34.6 68.4 L34.6 74 L29.4 74 Z", "gold", "leather-", 1]], skirt: "M11 71 C24 74 40 74 53 71 L57 80 L50 78.4 L44 82 L38 79 L32 82.6 L26 79 L20 82 L14 78.4 L7 80 Z" },
    lab: { sleeve: "long", cloth: "#f4f6f8", long: true, under: "b", rows: [["M23 50 L31 68 L31 92 L0 92 L0 50 Z", "a"], ["M41 50 L33 68 L33 92 L64 92 L64 50 Z", "a"], ["M23 50 L30 66 L25 66 L18 53 Z", "a", "a-line", 1], ["M41 50 L34 66 L39 66 L46 53 Z", "a", "a-line", 1], ["M40 65 L47 65", null, "a-line", 1.1], ["M43 65 L43 61.6 M45 65 L45 62.4", null, "red", 1.2]], skirt: "M9 69 C24 73 40 73 55 69 L58 82 C50 84 42 84.4 33.4 84.4 L32 76 L30.6 84.4 C22 84.4 14 84 6 82 Z" },
    coat: { sleeve: "long", long: true, rows: [...lapels, ["o 27.6 74 1.1", "gold"], ["o 36.4 74 1.1", "gold"]], skirt: "M9 69 C24 73 40 73 55 69 L59 83 C50 85 14 85 5 83 Z", hang: [["M32 72 L32 84", null, "a-line", 1.1], ["M8 71 C24 75 40 75 56 71", null, "a-line", 3.6], ["M8 71 C24 75 40 75 56 71", null, "a-", 2.4]] },
    raincoat: { sleeve: "long", long: true, rows: [["M19 50 C24 58 40 58 45 50 L48 54 C41 62 23 62 16 54 Z", "a+", "a-line", 1.1], ["M32 60 L32 80", null, "a-line", 1.1], ["M29 65 L35 65 M29 71 L35 71", null, "wood", 2]], skirt: "M9 69 C24 73 40 73 55 69 L60 82 C48 86 16 86 4 82 Z", hang: [["M32 72 L32 84.6", null, "a-line", 1.1], ["M15 76 L23 77.4 M49 76 L41 77.4", null, "a-line", 1.3]] },
    kimono: { sleeve: "wide", long: true, rows: crossed("cream"), skirt: "M9 68 C24 72 40 72 55 68 L57 86 C46 88.4 18 88.4 7 86 Z", hang: [["M34 72 L31 87.4", null, "a-line", 1.1], ["M8 65 C24 69 40 69 56 65 L56 73 C40 77 24 77 8 73 Z", "b"], ["M9 69 C24 73 40 73 55 69", null, "cream", 1.2], ["o 46 81 1.6", "b+", 0], ["o 15 80 1.6", "b+", 0], ["o 20.6 83.4 1.1", "b+", 0]] },
    robe: { sleeve: "wide", long: true, rows: [["M25 50 L32 74 L39 50 Z", "cream", "a-line", 1], ["M31 54 L33 54 L34.4 64 L32 68 L29.6 64 Z", "b", "b-", 0.8], ["M22 50 L31 76 M42 50 L33 76", null, "b", 2.6]], skirt: "M9 68 C24 72 40 72 55 68 L61 86 C48 89.6 16 89.6 3 86 Z", hang: [["M32 72 L32 88", null, "b", 2.2], ["M22 74 L19 86 M42 74 L45 86", null, "a-line", 1]] },
    toga: { sleeve: "none", cloth: "#f7f3e8", long: true, rows: [["M48 48 L58 50 L30 80 L8 80 Z", "a-", "a-line", 1], ["M46 50 C36 60 24 66 8 70", null, "b", 2.4], ["M52 53 C42 64 30 71 14 76", null, "a-line", 0.9]], skirt: "M9 68 C24 72 40 72 55 68 L58 85 C46 88 18 88 6 85 Z", hang: [["M24 73 L22 86 M34 74 L34 87 M45 73 L47 86", null, "a-line", 0.9], ["M6 83 C18 86 46 86 58 83", null, "b", 2]] },
    chiton: { sleeve: "none", cloth: "#fbf8f0", long: true, rows: [["M16 51 C24 62 40 62 48 51", null, "gold", 2], ["o 16 52 2.2", "gold"], ["o 48 52 2.2", "gold"]], skirt: "M10 66 C24 70 40 70 54 66 L60 85 C46 88.6 18 88.6 4 85 Z", hang: [["M10 67 C24 71 40 71 54 67", null, "gold", 2.4], ["M22 72 L18 86 M32 73 L32 88 M42 72 L46 86", null, "a-line", 0.9]] },
    gi: { sleeve: "wide", rows: [...crossed("a+"), ["M0 67 C12 69 52 69 64 67 L64 71.4 C52 73.4 12 73.4 0 71.4 Z", "b"]], legs: "a", hang: [["M31 70 L26 79 L29.4 80 L33 72 L36.6 80 L39.6 78.6 L34.4 70 Z", "b"]] },
    sailor: { sleeve: "short", cloth: "#f8f6f1", rows: [["M12 48 L52 48 L47 58 L32 66 L17 58 Z", "b"], ["M15.4 56 L32 64 L48.6 56", null, "white", 1.1], ["M26 50 L32 59 L38 50 Z", "base", "a-line", 0.9]], hang: [["M32 65 L24 60.6 L25 69 Z M32 65 L40 60.6 L39 69 Z", "red"], ["M31 65.6 L28 73 L32 71 L36 73 L33 65.6 Z", "red"], ["o 32 65 1.7", "red+", "red-", 0.8]] },
    armour: { sleeve: "plate", cloth: "#b9c3ce", rows: [["M32 54 L32 80", null, "a-line", 1], ["M14 60 C22 68 42 68 50 60", null, "a-line", 1.1], ["M20 53 C26 58 38 58 44 53", null, "a+", 2.4], ["M0 69 C12 71 52 71 64 69 L64 73 C52 75 12 75 0 73 Z", "leather"]], hang: mirror([["M8 58 C4 50 12 46 18 51 C18 56 14 59 8 58 Z", "a+", "a-line"], ["M12 73 L22 74.6 L21 82 L14 80.6 Z", "a"], ["M23 74.8 L31.4 75.4 L31.4 83 L24 82.4 Z", "a"]]), legs: "charcoal" },
    apron: { sleeve: "short", under: "cream", rows: [["M23 50 L20 58 M41 50 L44 58", null, "a", 2.6], ["M20 57 L44 57 L49 92 L15 92 Z", "a"]], hang: [["M14 70 C24 73 40 73 50 70 L52 82 C42 85 22 85 12 82 Z", "a"], ["M25 75 L39 75 L38 81 L26 81 Z", "a-", "a-line", 1]] },
    hero: { sleeve: "long", rows: [["M20 52 C26 59 38 59 44 52", null, "b", 2.4], ["M25 59 L39 59 L36 68 L32 71 L28 68 Z", "b"], ["M33.6 60.6 L29.6 65 L32 65 L30.6 69 L35 64.2 L32.6 64.2 Z", "a+", 0], ["M0 70 C12 72 52 72 64 70 L64 74 C52 76 12 76 0 74 Z", "b"]], legs: "a" },
    spacesuit: { sleeve: "long", cloth: "#eef1f5", rows: [["M17 47 C24 53 40 53 47 47 L49 53 C40 59 24 59 15 53 Z", "steel"], ["M24 61 L40 61 L40 70 L24 70 Z", "dark"], ["o 28 65.5 1.5", "red", 0], ["o 32.4 65.5 1.5", "gold", 0], ["M35.4 64 L38 64 M35.4 67 L38 67", null, "mint", 1.2], ["M10 56 L15 57 M54 56 L49 57", null, "b", 2.4]], legs: "a" },
    vest: { sleeve: "none", under: "cream", rows: [["M26 50 L29 60 L27 92 L0 92 L0 50 Z", "a"], ["M38 50 L35 60 L37 92 L64 92 L64 50 Z", "a"], ["M13 65 L22 66 M51 65 L42 66", null, "a-line", 1.3], ["M29.4 63 L34.6 63 M29 68 L35 68", null, "wood", 1.3]] },
    gown: { sleeve: "none", long: true, rows: [["M19 53.4 C26 62 38 62 45 53.4 C38 51 26 51 19 53.4 Z", "base", 0], ["M18 53 C26 62.6 38 62.6 46 53", null, "a-line", 3.4], ["M18 53 C26 62.6 38 62.6 46 53", null, "b", 1.8]], skirt: "M13 65 C24 68 40 68 51 65 C54 74 60 80 64 87 C48 91 16 91 0 87 C4 80 10 74 13 65 Z", hang: [["M13 66 C24 69 40 69 51 66", null, "b", 2.4], ["M20 71 C18 78 14 83 11 88 M32 72 L32 90 M44 71 C46 78 50 83 53 88", null, "a-line", 0.9]] },
  };
  const NM_SLEEVES = ["none", "short", "long", "wide"];
  const NM_BOTTOMS = {
    trousers: { leg: 84 }, shorts: { leg: 75.4 }, leggings: { leg: 85, slim: true },
    skirt: { skirt: "M11 67 C24 70 40 70 53 67 L60 80 C46 83.6 18 83.6 4 80 Z", hang: [["M20 71 L16 81.4 M32 72 L32 82.6 M44 71 L48 81.4", null, "b-", 0.9]] },
    longskirt: { skirt: "M11 67 C24 70 40 70 53 67 L60 86 C46 89.6 18 89.6 4 86 Z", hang: [["M20 72 L15 87 M32 73 L32 88.6 M44 72 L49 87", null, "b-", 0.9]] },
    kilt: { skirt: "M11 67 C24 70 40 70 53 67 L57 80 C46 83 18 83 7 80 Z", hang: [["M8 73 C24 77 40 77 56 73 M18 69 L15 81.4 M27 70 L25.4 82.4 M37 70 L38.6 82.4 M46 69 L49 81.4", null, "b+", 1.4], ["M43 68 L45 82", null, "b-", 1.2]] },
  };
  //: The left foot; the right is its mirror. The heel is at x 25.5, the sole at y 90.
  const NM_SHOES = {
    trainers: [["M20.4 84 C20 82.4 29.6 82.4 29.8 84 L30 90 L17 90 C15.8 86.8 18.4 85 20.4 84 Z", "white", "charcoal"], ["M16.6 88.8 L30 88.8", null, "red", 1.8], ["M20.6 85.4 L23 86.6 M22.4 84.2 L24.6 85.6", null, "charcoal", 0.9]],
    boots: [["M20.4 77.4 L30.4 77.4 L30.4 90 L16.6 90 C15.6 86.4 18.4 84.6 20.8 84 Z", "leather"], ["M20.4 80 L30.4 80", null, "leather-", 1.2], ["M16.4 89.6 L30.4 89.6", null, "ink", 1.6]],
    wellies: [["M20 74.6 L30.8 74.6 L30.6 90 L16.4 90 C15.4 86.4 18.4 84.4 20.8 83.6 Z", "mustard"], ["M20 77 L30.8 77", null, "mustard-", 1.5], ["M22.6 80 L22.8 84", null, "white", 1.4]],
    sandals: [["M17 88.2 L30 88.2 L30 90.4 L16.8 90.4 Z", "leather"], ["M18.6 88 C19.6 84 24 84 25.4 88 M24 84.6 L30 81.6", null, "leather", 1.9]],
    slippers: [["M20.6 85.4 C20 83.6 29.8 83.6 30 85.4 L30 90 L17 90 C15.6 87 18 85.6 20.6 85.4 Z", "pink"], ["o 20.4 85.2 2.4", "white", "pink-", 0.9]],
    dress: [["M20.6 84.8 C20.4 83.6 29.8 83.6 30 84.8 L30 90 L15.6 90 C15.6 87.4 18.4 86.2 20.6 84.8 Z", "black"], ["M17.6 87.4 Q20 86 22 86.6", null, "white", 1]],
    pumps: [["M17 87 C19 90.6 24 88 30 85.4 L30 89.6 C26 90.8 20 90.8 16.4 90 C15.8 88.8 16.2 87.6 17 87 Z", "red"], ["M21 87.6 Q25 83.6 30 84.4", null, "red", 1.4]],
    skates: [["M20.4 78.6 L30.4 78.6 L30.4 87.4 L17 87.4 C16 84.6 18.6 83.6 20.8 83 Z", "white", "charcoal"], ["M20.6 81 L30 81", null, "sky", 1.5], ["o 19.8 89.4 2", "red"], ["o 27.6 89.4 2", "red"]],
  };

  // --- on the head --------------------------------------------------------------
  const G = ["#f0c14b", "#94701a"];
  const PLUME = "M32 -5 C30 -20 48 -22 54 -8 C57 0 56 10 52 16 C52 4 46 -4 36 -4 Z";
  //: `h` is the hat's own colour. `behind` goes in the back layer. A brim (in `NM_HAT_BRIM`) hides the hair above it.
  const NM_HATS = {
    bucket: { brim: 12, rows: [["M13 9 C14 -6 22 -9 32 -9 C42 -9 50 -6 51 9 Z", "h"], ["M13 7 C6 9 0 13 -1 17 C14 11 50 11 65 17 C64 13 58 9 51 7 C40 4.6 24 4.6 13 7 Z", "h"], ["M13.4 4 C24 1.6 40 1.6 50.6 4", null, "h-", 1.2]] },
    beret: { brim: 10, rows: [["M7 12 C-2 4 10 -10 32 -10 C54 -10 68 -2 60 8 C56 13 20 6 7 12 Z", "h"], ["M34 -9.6 L36 -14", null, "h-line", 2.6], ["M8 12 C20 7 44 7 56 11", null, "h-", 2.4], ["M14 0 Q20 -6 30 -6.4", null, "h+", 1.8]] },
    tophat: { brim: 9, tall: true, rows: [["M16 7 L14 -18 C24 -21 40 -21 50 -18 L48 7 Z", "black"], ["M15.4 -1 C26 1.6 38 1.6 48.6 -1 L48.2 5 C38 7.4 26 7.4 15.8 5 Z", "h"], ["M4 7 C14 3.6 50 3.6 60 7 C60 12 4 12 4 7 Z", "black"], ["M19 -15 L19.8 -5", null, "charcoal+", 1.4]] },
    strawhat: { brim: 12, rows: [["M14 9 C14 -7 22 -10 32 -10 C42 -10 50 -7 50 9 Z", "#eccb7c"], ["M13.8 3 C26 0 38 0 50.2 3 L50.4 9 C38 6 26 6 13.6 9 Z", "h"], ["M-6 12 C8 4 56 4 70 12 C58 17 6 17 -6 12 Z", "#eccb7c"], ["M2 11.6 C16 8 48 8 62 11.6", null, "#b8924a", 0.9], ["M18 -2 L22 -7 M26 -4 L28 -9 M42 -2 L40 -8", null, "#b8924a", 0.8]] },
    headscarf: { brim: 16, behind: [["M4 14 C-3 32 -2 48 8 58 L56 58 C66 48 67 32 60 14 Z", "h-", "h-line"]], rows: [["M4 32 C0 10 12 -4 32 -4 C52 -4 64 10 60 32 C58 22 53 15.6 47 14 C38 12 26 12 17 14 C11 15.6 6 22 4 32 Z", "h"], ["M17 14 C26 9.6 38 9.6 47 14", null, "h-", 1.2], ["M12 8 Q18 1 28 -0.6", null, "h+", 1.8]] },
    hijab: { brim: 17, wrap: true, behind: [["M3 14 C-5 34 -2 50 4 62 L60 62 C66 50 69 34 61 14 Z", "h-", "h-line"]], rows: [["M32 -4 C54 -4 64 12 62 34 C61 46 56 52 48 56 C52 48 55.4 38 54 28 C52 18.4 44 14.6 32 14.6 C20 14.6 12 18.4 10 28 C8.6 38 12 48 16 56 C8 52 3 46 2 34 C0 12 10 -4 32 -4 Z", "h"], ["M10 28 C12 18.6 20 14.6 32 14.6 C44 14.6 52 18.6 54 28", null, "h-", 1.2], ["M12 9 Q18 1.4 28 -0.4", null, "h+", 1.8]], falls: [["M12 49 C22 57 42 57 52 49 L56 56 C48 68 26 70 14 62 C10 59 9 54 12 49 Z", "h"], ["M16 56 C28 63 42 61 52 54", null, "h-", 1.1]] },
    turban: { brim: 14, rows: [["M5 14 C0 -4 14 -13 32 -13 C50 -13 64 -4 59 14 C52 8 42 6 32 9 C22 6 12 8 5 14 Z", "h"], ["M6 9 C20 8 36 0 46 -11 M8 1 C20 0 28 -4 34 -13 M58 9 C46 8 38 4 32 9 M58 0 C50 0 44 -2 40 -5", null, "h-line", 1.1]] },
    hardhat: { brim: 11, rows: [["M8 11 C8 -8 20 -12 32 -12 C44 -12 56 -8 56 11 Z", "#f5b935"], ["M27 -11.6 L27 8 M37 -11.6 L37 8", null, "#a87812", 1.2], ["M3 11 C16 7 48 7 61 11 C60 15.6 4 15.6 3 11 Z", "#f5b935"], ["M14 2 Q16 -5 22 -7.4", null, "#ffe6a3", 2]] },
    catears: { band: true, rows: mirror([["M9 9 L6 -9 L22 -1 Z", "h"], ["M11.4 5.6 L10 -3.6 L18 0.4 Z", "pink", 0]]).concat([["M6 17 C8 5 18 0 32 0 C46 0 56 5 58 17", null, "h-line", 4.2], ["M6 17 C8 5 18 0 32 0 C46 0 56 5 58 17", null, "h", 2.2]]) },
    bunnyears: { band: true, tall: true, rows: mirror([["M15 3 C8 -10 10 -24 16 -23 C22 -22 23 -8 21 1 Z", "white", "grey"], ["M16.4 -1 C13 -10 13.4 -18 16 -18 C18.8 -17.6 19.6 -8 19 -1 Z", "pink", 0]]).concat([["M6 17 C8 5 18 0 32 0 C46 0 56 5 58 17", null, "grey", 4.2], ["M6 17 C8 5 18 0 32 0 C46 0 56 5 58 17", null, "white", 2.2]]) },
    gradcap: { brim: 9, tall: true, rows: [["M14 9 C14 0 50 0 50 9 L49 13 C40 9.6 24 9.6 15 13 Z", "black"], ["M32 -13 L66 -2 L32 8 L-2 -2 Z", "black"], ["M32 -2 L58 1.6 L58 11", null, "gold", 1.6], ["M56 10 L60 10 L61 18 L55 18 Z", "gold"], ["o 32 -2.4 1.7", "gold"]] },
    deerstalker: { brim: 12, rows: [["M9 11 C9 -5 19 -10 32 -10 C45 -10 55 -5 55 11 Z", "#a98558"], ["M20 -8 L20 9 M32 -10 L32 9 M44 -8 L44 9 M10 2 C24 -1 40 -1 54 2", null, "#7b5a34", 1], ["M11 8 C2 9 -3 14 -4 18 C6 15 14 13.6 20 13.4 Z", "#a98558"], ["M53 8 C62 9 67 14 68 18 C58 15 50 13.6 44 13.4 Z", "#a98558"], ["M32 -10 L26 -15 L28 -9 Z M32 -10 L38 -15 L36 -9 Z", "#7b5a34"], ["M9 10.4 C22 7 42 7 55 10.4", null, "#7b5a34", 2.2]] },
    feathercap: { brim: 10, tall: true, rows: [["M8 11 C10 -2 22 -12 44 -10 L62 6 C50 5 30 5 8 11 Z", "h"], ["M4 13 C18 5 44 4 66 7 C58 13 22 13 4 13 Z", "h-"], ["M20 5 C22 -8 32 -18 46 -21 C44 -8 34 2 22 6 Z", "red"], ["M22 5 C28 -4 36 -12 44 -19", null, "red-", 1]] },
    wingedhelm: { brim: 13, tall: true, behind: mirror([["M9 6 C-4 2 -10 -10 -8 -22 C-2 -16 2 -16 4 -21 C6 -14 9 -13 11 -17 C13 -8 14 0 13 6 Z", "white", "grey"], ["M5 -1 C0 -5 -3 -11 -4 -15 M9 0 C6 -4 4 -9 4 -13", null, "grey", 0.9]]), rows: [["M7 14 C6 -5 18 -10 32 -10 C46 -10 58 -5 57 14 Z", "steel"], ["M32 -10 L32 11", null, "grey-", 1.2], ["M5 14 C18 8.6 46 8.6 59 14 L59 18 C46 12.6 18 12.6 5 18 Z", G[0], G[1]], ["M14 4 Q17 -3 23 -5.6", null, "white", 1.8]] },
    hornedhelm: { brim: 13, tall: true, behind: mirror([["M11 5 C0 7 -9 -1 -9 -16 C-3 -8 4 -6 13 -4 Z", "#efe4c8", "#8a7a56"]]), rows: [["M7 14 C6 -5 18 -10 32 -10 C46 -10 58 -5 57 14 Z", "steel"], ["M29 -10 L35 -10 L35 12 L29 12 Z", "leather"], ["M5 14 C18 8.6 46 8.6 59 14 L59 18.4 C46 13 18 13 5 18.4 Z", "leather"], ["o 14 13 0.9", "steel", 0], ["o 22 11 0.9", "steel", 0], ["o 42 11 0.9", "steel", 0], ["o 50 13 0.9", "steel", 0]] },
    crestedhelm: { brim: 13, tall: true, behind: [[PLUME, "h"]], rows: [["M27 -9 C20 -26 52 -28 60 -8 C52 -16 44 -16 38 -9 Z", "h"], ["M36 -17 L37 -11 M42 -18.6 L42 -13 M48 -17 L46 -13", null, "h-line", 1], ["M6 14 C5 -5 17 -10 32 -10 C47 -10 59 -5 58 14 C46 9 18 9 6 14 Z", G[0], G[1]], ["M6 14 L5 32 C9 34 12 32 13 28 L13.6 12 Z M58 14 L59 32 C55 34 52 32 51 28 L50.4 12 Z", G[0], G[1]], ["M14 3 Q17 -4 24 -6", null, "#fff0bd", 1.8]] },
    laurel: { rows: mirror([["M8 21 C4 16 4 10 8 6", null, "forest", 1.6], ["M7 20 C0 20 -2 15 -1 12 C5 12 8 16 7 20 Z", "green"], ["M5.6 13 C0 11 -1 6 1 3 C6 5 8 9 5.6 13 Z", "green"], ["M8.6 8 C5 4 6 -1 9 -3 C12 1 12 5 8.6 8 Z", "green"], ["M14.6 3.6 C13 -1 16 -5 19 -5.6 C20.4 -1 18.6 2 14.6 3.6 Z", "green"], ["M21.4 1 C21.4 -4 25 -7 28 -6.4 C27.6 -2 25 0.6 21.4 1 Z", "green"]]) },
    plateband: { rows: [["M5 16 C14 9 50 9 59 16 L59 21 C50 14 14 14 5 21 Z", "h"], ["M58 17 L68 15 L65 21 Z M58 20 L67 26 L62 28 Z", "h"], ["M19 9 C26 7.4 38 7.4 45 9 L45 17 C38 15.4 26 15.4 19 17 Z", "steel", "grey-"], ["M27 13.4 C28 10 33 10 34 12.6 C34.8 14.6 31.6 15 31.4 13 M34 12.6 L38 10.6", null, "charcoal", 1.2], ["o 21.4 12.6 0.8", "charcoal", 0], ["o 42.6 12.6 0.8", "charcoal", 0]] },
    kabuto: { brim: 13, tall: true, behind: mirror([["M8 12 C-2 20 -4 30 -2 38 L10 36 Z", "h"], ["M4 20 L-1.6 23 M3.4 27 L-3 30", null, "h-line", 1]]), rows: [["M6 14 C5 -5 17 -10 32 -10 C47 -10 59 -5 58 14 Z", "h"], ["M22 -8 L20 10 M32 -10 L32 9 M42 -8 L44 10", null, "h-line", 1], ["M2 15 C16 8 48 8 62 15 C58 20 6 20 2 15 Z", "black"], ["M30 9 C18 6 11 -4 13 -19 C18 -8 24 -2 31 -1 L33 -1 C40 -2 46 -8 51 -19 C53 -4 46 6 34 9 Z", G[0], G[1]], ["o 32 5.4 2.8", "red"]] },
    nemes: { brim: 15, behind: [["M4 14 C-4 32 -6 48 0 60 L64 60 C70 48 68 32 60 14 Z", "h-", "h-line"]], rows: [["M5 33 C1 10 12 -6 32 -6 C52 -6 63 10 59 33 C57 22 54 16 49 14.4 C38 11.4 26 11.4 15 14.4 C10 16 7 22 5 33 Z", "h"], ["M10 8 Q14 11 13 14.6 M18 0 Q22 6 21 12 M46 0 Q42 6 43 12 M54 8 Q50 11 51 14.6", null, G[0], 2.6], ["M14.6 15 C26 11.4 38 11.4 49.4 15", null, G[0], 3], ["M30 11 C27 4 29 -3 32 -5 C35 -3 37 4 34 11 Z", G[0], G[1]], ["o 32 0 1.1", "red", 0]], falls: mirror([["M4 34 C2 44 2 54 5 63 L15 63 C13 55 13 48 14.6 46 C10 43 8 38 7.4 33 Z", "h"], ["M4 41 L10.6 43 M4 48 L13.6 48.6 M4.6 55 L13.8 55", null, G[0], 2.2]]) },
    goldcrown: { tall: true, brim: 9, rows: [["M12 10 L10 -8 L20 0 L25 -12 L32 -2 L39 -12 L44 0 L54 -8 L52 10 C40 6.4 24 6.4 12 10 Z", G[0], G[1]], ["M12.4 10 C24 6.4 40 6.4 51.6 10", null, "#fff0bd", 1.6], ["o 25 -12 2", "red"], ["o 39 -12 2", "red"], ["o 10 -8 2", "blue"], ["o 54 -8 2", "blue"], ["M32 0 L35 4 L32 8 L29 4 Z", "red"]] },
    circlet: { rows: [["M8 15.4 C20 9.6 44 9.6 56 15.4", null, G[1], 3.6], ["M8 15.4 C20 9.6 44 9.6 56 15.4", null, G[0], 2], ["M32 5 L35.4 11 L32 17 L28.6 11 Z", "teal"]] },
    monkeyband: { rows: [["M7 17 C18 10 46 10 57 17", null, G[1], 5], ["M7 17 C18 10 46 10 57 17", null, G[0], 3.2], ["M26 11 C26 5 32 6 32 11 C32 6 38 5 38 11", null, G[1], 3.6], ["M26 11 C26 5 32 6 32 11 C32 6 38 5 38 11", null, G[0], 2]] },
    moonband: { rows: [["M8 15.4 C20 9.6 44 9.6 56 15.4", null, G[1], 3.6], ["M8 15.4 C20 9.6 44 9.6 56 15.4", null, G[0], 2], ["M35.4 4.6 A6.4 6.4 0 1 0 35.4 15.6 A5.2 5.2 0 1 1 35.4 4.6 Z", G[0], G[1], 1]] },
  };
  //: Head things the names could already wear and the builder never offered.
  const NM_HATS_KNOWN = ["headphones", "helmet", "hood", "halo", "horns", "antenna"];
  const NM_FACEWEAR = {
    aviators: mirror([["M14 25.6 C19 24.4 25 24.8 28.6 26.4 C29.4 32 26.6 37.4 21.4 37 C16 36.4 13.4 31 14 25.6 Z", "#8a5a2b", G[1], 1.2], ["M16.6 28 L20 27.4", null, "#ffffff", 1.2]]).concat([["M28.6 26.6 Q32 25 35.4 26.6 M28.6 29 Q32 27.6 35.4 29", null, G[1], 1.1]]),
    cateye: mirror([["M12.6 25 C18 25.6 24 25 28 26.6 C28.6 32.6 26 36 21.6 36 C16.6 36 14.8 31 12.6 25 Z", null, "h", 2.2]]).concat([["M28.4 28.6 Q32 26.8 35.6 28.6", null, "h", 1.6]]),
    halfmoon: mirror([["M15.4 31 L28 31 C28 38 15.4 38 15.4 31 Z", null, G[1], 1.4], ["M15.4 31 L8 28", null, G[1], 1.2]]).concat([["M28 31.6 Q32 29.4 36 31.6", null, G[1], 1.4]]),
    eyemask: [["M6 26 C14 19 24 21 32 24 C40 21 50 19 58 26 C58 35 50 40 43 38 C38 37 35 33 32 33 C29 33 26 37 21 38 C14 40 6 35 6 26 Z", "h"]],
    scouter: [["M35.4 24.6 L50 24.6 L48.6 35.4 L36.6 35.4 Z", "#7fd6a0", "#2f6647", 1.2], ["M50 27 L58 25 L60 36 L55 38 Z", "white", "grey"], ["M38.6 32 L44 32 M38.6 29 L46 29", null, "#2f6647", 1]],
  };
  const NM_FACEWEAR_KNOWN = ["eyepatch", "ninjamask", "rednose"];

  // --- the face -------------------------------------------------------------------
  const NM_BEARDS = {
    stubble: "stubble", shortbeard: "shortbeard", moustache: "moustache", beard: "beard",
    goatee: [["M27 46.6 C28 53 36 53 37 46.6 C35 49 29 49 27 46.6 Z", "hair", "hairline", 1]],
    handlebar: [["M32 38.6 C28 36.6 24 38 22.4 41 C20.6 42 19 40.6 19.6 38.6 C16.6 41 18.6 45 22.4 44 C27 43 30 41.6 32 40.4 C34 41.6 37 43 41.6 44 C45.4 45 47.4 41 44.4 38.6 C45 40.6 43.4 42 41.6 41 C40 38 36 36.6 32 38.6 Z", "hair", "hairline", 0.9]],
    longbeard: [["M10 34 C10 48 14 54 20 60 C24 68 28 74 32 80 C36 74 40 68 44 60 C50 54 54 48 54 34 C51 40 46 43.6 41 44.4 C38 48 26 48 23 44.4 C18 43.6 13 40 10 34 Z", "hair", "hairline"], ["M24 50 C26 60 29 67 31 73 M32 50 L32 76 M40 50 C38 60 35 67 33 73", null, "hair-", 1], ["M32 38.6 C28 36.4 23 37.6 21 42.6 C25 42 29 41.8 32 40.6 C35 41.8 39 42 43 42.6 C41 37.6 36 36.4 32 38.6 Z", "hair+", "hairline", 0.9]],
  };
  const NM_MARKS = {
    freckles: "freckles", mole: "mole", scar: "scar", plaster: "plaster", blush: "blush",
    bolt: [["M33.4 7.6 L28.6 13.6 L31.8 13.6 L30 19 L35.6 12.4 L32.4 12.4 Z", "gold", "#8a6614", 0.8]],
    whiskers: mirror([["M8 34 L16 35.4 M7.6 38 L16 38 M8.6 42 L16 40.6", null, "ink", 1.2]]),
    warpaint: mirror([["M10 34.4 L19 36.4 M10.6 38.4 L19 39.6", null, "blue", 2.4]]),
    tribal: mirror([["M9 33 C13 33 16 35 18 39 C14 39.6 11 38 9 33 Z", "teal", 0], ["M10 41 C13 41.6 15 42.6 17 45 C13.6 45 11.6 44 10 41 Z", "teal", 0]]),
    vitiligo: [["M8 24 C12 20 18 22 19 27 C20 32 15 36 10 35 Z", "base+", 0], ["M36 44 C41 41 47 44 46 48 C43 50 38 50 36 47 Z", "base+", 0], ["M46 14 C50 13 54 17 53 21 C49 21 46 18 46 14 Z", "base+", 0]],
    hearts: mirror([["M15 39.6 C11.4 37 12.4 33.8 15 35.6 C17.6 33.8 18.6 37 15 39.6 Z", "#ec5f86", 0]]),
    gem: [["M32 8.6 L35 13 L32 17.4 L29 13 Z", "teal"]],
    thirdeye: [["M26 13.6 Q32 8.6 38 13.6 Q32 18.6 26 13.6 Z", "white", "ink", 1], ["o 32 13.6 2", "purple", 0]],
    stars: mirror([["M14 33 L15.2 35.8 L18.2 36 L15.9 37.9 L16.6 40.8 L14 39.2 L11.4 40.8 L12.1 37.9 L9.8 36 L12.8 35.8 Z", "gold", "#a87812", 0.6]]),
  };
  const NM_EAR_THINGS = {
    studs: mirror([["o 5.8 37.4 1.7", G[0], G[1], 0.7]]), hoops: mirror([["o 5.4 40.4 3.2", null, G[1], 2], ["o 5.4 40.4 3.2", null, G[0], 1.1]]),
    drops: mirror([["M5.6 36.4 L5.6 39", null, G[1], 1], ["M5.6 38.6 C2.6 43 3.6 46 5.6 46 C7.6 46 8.6 43 5.6 38.6 Z", "teal"]]),
    hearingaid: mirror([["M5.6 24 C-0.4 25 -0.6 35 4.6 37.4", null, "charcoal", 4.4], ["M5.6 24 C-0.4 25 -0.6 35 4.6 37.4", null, "sky", 2.6], ["o 6.4 37 1.9", "sky", "charcoal", 0.9]]),
  };
  const NM_EYES = ["round", "sparkle", "beady", "halflid", "almond", "cat", "button", "closed"];
  const NM_EYE_TONES = { brown: "#8a5128", hazel: "#9c7a34", green: "#3f8f55", blue: "#3f78c9", grey: "#7b8794", violet: "#7d57c2", amber: "#d18a1e", red: "#c23a3a", teal: "#26898a", pink: "#d9608f" };

  // --- round the neck and on the back -------------------------------------------------
  const NM_NECK = {
    scarf: [["M37 55 L46 54 L48 70 L40 71 Z", "n"], ["M40.6 71 L40.8 74 M43.8 70.8 L44 74 M47 70.4 L47.4 73.4", null, "n", 1.4], ["M11 48 C22 55 42 55 53 48 L55 55 C42 62 22 62 9 55 Z", "n"], ["M14 53.4 C26 58.6 38 58.6 50 53.4", null, "n-", 1]],
    stripescarf: [["M37 55 L46 54 L48 72 L40 73 Z", "n"], ["M38.4 61 L46.8 60 M39.2 67 L47.6 66", null, "cream", 2.8], ["M11 48 C22 55 42 55 53 48 L55 55 C42 62 22 62 9 55 Z", "n"], ["M19 52 L17.6 58.4 M28 54 L27.6 60.4 M37 54 L37.6 60.4 M46 52 L47.6 58", null, "cream", 2.8]],
    bowtie: [["M32 55.5 L22.6 50.6 L22.6 60.4 Z M32 55.5 L41.4 50.6 L41.4 60.4 Z", "n"], ["o 32 55.5 2.3", "n-"]],
    tie: [["M29.4 51.6 L34.6 51.6 L33.6 56 L30.4 56 Z", "n"], ["M30.6 56 L33.4 56 L36 69 L32 73 L28 69 Z", "n"]],
    pearls: [17, 21, 25.4, 30, 34, 38.6, 43, 47].map((x, i) => [`o ${x} ${[51.6, 54.4, 56.4, 57.4, 57.4, 56.4, 54.4, 51.6][i]} 2`, "#fbf6ec", "#a79c86", 0.7]),
    pendant: [["M17 50 C22 60 28 63 32 64 C36 63 42 60 47 50", null, G[1], 1.2], ["M32 62 L35.4 66 L32 71 L28.6 66 Z", "n"]],
    medal: [["M22 50 L30 63 L34 63 L42 50 L37 50 L32 58 L27 50 Z", "red"], ["o 32 66.6 5", G[0], G[1]], ["M32 63.6 L33 65.8 L35.2 66 L33.4 67.4 L34 69.6 L32 68.4 L30 69.6 L30.6 67.4 L28.8 66 L31 65.8 Z", "#fff0bd", 0]],
    lanyard: [["M20 50 L31 64 M44 50 L33 64", null, "n", 2], ["M26 63 L38 63 L38 73 L26 73 Z", "white", "grey"], ["o 30 67 1.7", "sky", 0], ["M33 66 L36.4 66 M33 69 L36.4 69", null, "grey", 1]],
    choker: [["M14.6 50 C24 55 40 55 49.4 50", null, "black", 2.8], ["o 32 55 1.9", G[0], G[1], 0.8]],
    bell: [["M13 50 C24 56 40 56 51 50", null, "red-", 4.4], ["M13 50 C24 56 40 56 51 50", null, "red", 3], ["o 32 58 3.6", G[0], G[1]], ["M29 57.4 L35 57.4 M32 59.4 L32 61", null, G[1], 1]],
    goldcollar: [["M10 49 C20 55 44 55 54 49 C54 58 44 65 32 65 C20 65 10 58 10 49 Z", G[0], G[1]], ["M12 52.6 C22 59 42 59 52 52.6", null, "teal", 2.2], ["M15 57 C24 62.4 40 62.4 49 57", null, "red", 1.8]],
    bandana: [["M11 48 C22 54 42 54 53 48 L54 53 L32 69 L10 53 Z", "n"], ["o 24 56 1", "white", 0], ["o 32 58 1", "white", 0], ["o 40 56 1", "white", 0], ["o 32 63 1", "white", 0]],
    garland: [["o 14 52 3", "pink"], ["o 19 57 3", "cream"], ["o 25 60.4 3", "coral"], ["o 32 62 3", "pink"], ["o 39 60.4 3", "cream"], ["o 45 57 3", "coral"], ["o 50 52 3", "pink"], ["o 14 52 1", "gold", 0], ["o 32 62 1", "gold", 0], ["o 50 52 1", "gold", 0], ["o 25 60.4 1", "gold", 0], ["o 39 60.4 1", "gold", 0]],
  };
  const NM_BACK = {
    cape: { behind: [["M14 50 C2 60 -4 74 -6 86 C4 89 12 85 18 88 C26 91 38 91 46 88 C52 85 60 89 70 86 C68 74 62 60 50 50 Z", "k"], ["M10 62 C6 70 4 78 3 85 M54 62 C58 70 60 78 61 85", null, "k-", 1.4]], front: [["M12 50 C24 57 40 57 52 50", null, "k-line", 4.6], ["M12 50 C24 57 40 57 52 50", null, "k", 3], ["o 32 55.4 2.4", G[0], G[1]]] },
    backpack: { behind: [["M6 52 C2 52 0 56 0 62 L1 76 C2 80 62 80 63 76 L64 62 C64 56 62 52 58 52 Z", "k"], ["M0 66 L8 67 M64 66 L56 67", null, "k-line", 1.2]], front: mirror([["M17 51 C13 56 13 64 15 71", null, "k-line", 4.6], ["M17 51 C13 56 13 64 15 71", null, "k", 3]]) },
    quiver: { behind: [["M48 40 L60 44 L54 72 L42 68 Z", "leather"], ["M50 42 L55 24 M54 43 L60 26 M58 44 L65 30", null, "wood", 1.6], ["M54 27 L52 20 L57 21 L56.6 27.6 Z M59.4 29 L58.6 21.6 L63 23.4 L61.6 29.6 Z M64 33 L64 25.6 L68 28.4 L66 34 Z", "red"]], front: [["M15 50 C26 60 38 68 50 73", null, "leather-", 4], ["M15 50 C26 60 38 68 50 73", null, "leather", 2.4]] },
    shell: { behind: [["M32 46 C6 46 -2 62 4 76 C14 84 50 84 60 76 C66 62 58 46 32 46 Z", "green"], ["M4 72 C14 79 50 79 60 72", null, "cream", 2.6], ["M8 58 L2 66 M56 58 L62 66", null, "forest", 1.6]] },
    jetpack: { behind: mirror([["M4 50 C-2 50 -4 54 -4 60 L-4 74 L10 74 L10 54 Z", "steel"], ["M-3 74 L9 74 L7 79 L-1 79 Z", "dark"], ["M0 79 C-1 84 2 88 3 91 C5 88 8 84 6 79 Z", "orange", "gold", 1], ["M-4 62 L10 62", null, "red", 2]]) },
    kite: { behind: [["M58 -14 L70 -2 L60 18 L48 2 Z", "k"], ["M58 -14 L60 18 M48 2 L70 -2", null, "k-line", 1], ["M60 18 C54 30 64 40 56 56", null, "grey", 1], ["M58 27 L54 25 L55 30 Z M60 38 L64 35 L64.6 40 Z", "gold"]] },
  };
  const NM_BACK_WINGS = ["angel", "fairy", "butterfly", "bat", "dragon"];

  // --- held -------------------------------------------------------------------------
  //: Drawn about the hand at (0, 0): the hand itself is a disc of radius 3. `both` sits before the body instead, in two arms.
  const NM_HELD = {
    kitten: [["M4 -14 C12 -16 16 -9 14 -2 C13 3 1 3 0 -2 C-1 -8 0 -13 4 -14 Z", "hg"], ["M1 -13 L0 -20 L6 -16 Z M9 -16 L15 -19 L14 -12 Z", "hg"], ["M4 -10.6 L4 -9.4 M10 -10.6 L10 -9.4", null, "ink", 2], ["M5.4 -7.6 Q7 -6 8.6 -7.6", null, "ink", 1.1], ["M13 0 C19 0 20 -6 18 -9", null, "hg-line", 3.6], ["M13 0 C19 0 20 -6 18 -9", null, "hg", 2.2]],
    teddy: [["o 2 -17 3", "#b9824f"], ["o 12 -17 3", "#b9824f"], ["o 7 -3 5.8 6.4", "#b9824f"], ["o 7 -12.6 6.4", "#b9824f"], ["o 7 -10.6 3 2.2", "#ecd3ae", 0], ["o 4.6 -13.6 0.9", "ink", 0], ["o 9.4 -13.6 0.9", "ink", 0], ["o 7 -11.4 1.1 0.8", "ink", 0], ["M3 -6.6 L7 -5 L11 -6.6 L11 -3.4 L7 -5 L3 -3.4 Z", "red", "red-", 0.7]],
    umbrella: [["M0 6 L10 -34", null, "wood-", 3], ["M0 6 L10 -34", null, "wood", 1.6], ["M-6 -29 C-6 -43 5 -48 11 -48 C20 -48 32 -41 31 -24 C28 -27 24 -28 20.6 -25 C17 -29 11 -30 8 -27 C4 -31 -2 -31 -6 -29 Z", "a2"], ["M11 -48 L8 -28 M11 -48 C4 -44 1 -37 0 -30 M11 -48 C18 -42 20 -34 20.4 -26", null, "a2-line", 1]],
    camera: [["M-3 -11 L1 -11 L2.6 -14 L9 -14 L10.6 -11 L15 -11 L15 0 L-3 0 Z", "dark"], ["o 6 -5.4 4.2", "steel"], ["o 6 -5.4 2.4", "blue", "ink", 0.8], ["o 12.4 -8.8 1", "red", 0], ["o 5 -6.4 0.8", "white", 0]],
    guitar: [["M-4 -8 L18 -34", null, "wood-", 4.4], ["M-4 -8 L18 -34", null, "wood", 2.8], ["M16 -33 L21 -39 L24 -36 L19 -30 Z", "dark"], ["M-10 -10 C-6 -16 0 -13 2 -10 C6 -10 9 -5 5 0 C4 8 -6 12 -13 6 C-19 0 -16 -8 -10 -10 Z", "orange"], ["o -5 -1.6 3.2", "ink", 0], ["M-11 6 L-7 2", null, "ink", 2], ["M-9 4 L17 -32", null, "cream", 0.7]],
    laptop: [["M-4 -14 L15 -14 L15 -2 L-4 -2 Z", "steel"], ["M-2 -12 L13 -12 L13 -4 L-2 -4 Z", "#38506e", 0], ["M0 -9.6 L6 -9.6 M0 -7 L9 -7", null, "mint", 1.2], ["M-7 -2 L18 -2 L16 2 L-5 2 Z", "grey+"]],
    icecream: [["M0 -7 L10 -7 L5 6 Z", "#e2ab63"], ["M2 -6 L6.6 1 M8 -6 L3.8 1", null, "#a8733a", 0.8], ["o 1.6 -10 4.4", "#f6b8cd"], ["o 8.6 -10 4.4", "#fdf1d6"], ["o 5 -15.4 4.4", "#9edbc0"], ["o 5 -20.4 1.6", "red"]],
    boba: [["M-1 -14 L11 -14 L9 2 L1 2 Z", "#e8c9a2"], ["M-1.6 -14 C1 -18 9 -18 11.6 -14 Z", "white", "grey"], ["M5 -16 L8 -24", null, "h2", 2.4], ["o 3 -1 1.2", "ink", 0], ["o 6.4 -0.6 1.2", "ink", 0], ["o 4.6 -3.8 1.2", "ink", 0], ["o 8 -3.4 1.2", "ink", 0], ["M1.6 -11 L2.2 -6", null, "white", 1.2]],
    plant: [["M5 -6 C-4 -8 -6 -16 -2 -20 C4 -18 6 -12 5 -6 Z", "green"], ["M5 -6 C14 -8 17 -15 13 -20 C7 -18 4 -12 5 -6 Z", "green"], ["M5 -6 C1 -14 2 -22 5 -25 C9 -22 9 -14 5 -6 Z", "mint"], ["M-1 -6 L11 -6 L9.4 3 L0.6 3 Z", "coral"], ["M-2 -7 L12 -7 L11.6 -4 L-1.6 -4 Z", "coral"]],
    football: [["o 5 -4 7", "white", "charcoal"], ["M5 -7.4 L8.2 -5 L7 -1.4 L3 -1.4 L1.8 -5 Z", "charcoal", 0], ["M5 -7.4 L5 -11 M8.2 -5 L11.8 -6 M7 -1.4 L9 2 M3 -1.4 L1 2 M1.8 -5 L-1.8 -6", null, "charcoal", 1.1]],
    basketball: [["o 5 -4 7", "orange"], ["M-2 -4 L12 -4 M5 -11 L5 3 M0 -9 C3 -6 3 -2 0 1 M10 -9 C7 -6 7 -2 10 1", null, "ink", 1]],
    monsterball: [["o 5 -4 7", "teal"], ["M-1.8 -2.6 A7 7 0 0 0 11.8 -2.6 Z", "cream", "teal-", 1.1], ["M-2 -4 L12 -4", null, "ink", 1.8], ["M5 -7 L8 -4 L5 -1 L2 -4 Z", "gold", "ink", 1], ["M0.6 -7.6 Q2 -9.6 4 -10", null, "white", 1.2]],
    lightblade: [["M1 -4 L6 -34", null, "gl", 7.4], ["M1 -4 L6 -34", null, "white", 3], ["M-0.6 5 L1 -4.6", null, "ink", 5], ["M-0.6 5 L1 -4.6", null, "steel", 3.2], ["M-1.6 -1 L2.8 -0.4", null, "red", 1.4]],
    thunderbolt: [["M8 -34 L-5 -15 L2 -15 L-4 3 L-7 -1 L-4 12 L5 2 L0 3 L14 -19 L7 -19 L15 -34 Z", "#ffd84a", "#a87812"]],
    staff: [["M-1 22 L3 -36", null, "wood-", 4.2], ["M-1 22 L3 -36", null, "wood", 2.6], ["M3 -34 C-6 -38 -4 -50 5 -49 C12 -48 12 -39 6 -38", null, "wood-", 4.2], ["M3 -34 C-6 -38 -4 -50 5 -49 C12 -48 12 -39 6 -38", null, "wood", 2.6], ["o 4 -43 3.4", "teal"], ["o 3 -44 1", "white", 0]],
    goldstaff: [["M-1 22 L3 -40", null, "#8f1f1f", 4.8], ["M-1 22 L3 -40", null, "red", 3], ["M2 -32 L3 -42 M-0.2 13 L-1 23", null, G[1], 5.6], ["M2 -32 L3 -42 M-0.2 13 L-1 23", null, G[0], 3.8]],
    lamp: [["M0 -4 C0 -12 12 -12 12 -4", null, "wood-", 1.6], ["o 6 4 9 10", "#ffd96a55", 0], ["M0 -3 L12 -3 L11 11 L1 11 Z", "#ffe9a3", "wood-"], ["M-1 -4 L13 -4 L11 -7 L1 -7 Z M0 11 L12 11 L12 13.4 L0 13.4 Z", "wood"], ["M6 9 C2.6 6 5.4 3 6 0 C6.6 3 9.4 6 6 9 Z", "orange", 0]],
    letter: [["M-3 -12 L16 -12 L16 1 L-3 1 Z", "cream"], ["M-3 -12 L6.5 -4 L16 -12", null, "sand-", 1.3], ["o 6.5 -4 2.6", "red"]],
    key: [["o 4 -20 5", null, G[1], 5], ["o 4 -20 5", null, G[0], 3], ["M3.6 -15 L1.4 3 M2 -2 L7 -1.4 M1.6 2 L6 2.6", null, G[1], 4.4], ["M3.6 -15 L1.4 3 M2 -2 L7 -1.4 M1.6 2 L6 2.6", null, G[0], 2.6]],
    scroll: [["M-2 -16 L12 -16 L12 2 L-2 2 Z", "#f3e3bd"], ["M1 -12 L9 -12 M1 -8.6 L9 -8.6 M1 -5.2 L6 -5.2", null, "#9a7b45", 1.1], ["M-4 -18.6 L14 -18.6 L14 -14.6 L-4 -14.6 Z M-4 0 L14 0 L14 4 L-4 4 Z", "#e3c88f"]],
    skateboard: [["M-3 14 C-6 10 1 -22 5 -26 C9 -27 11 -24 10 -20 L3 14 C2 18 -1 18 -3 14 Z", "teal"], ["M2.4 6 L6 -14", null, "teal-", 1.2], ["o -4.4 9 2.4", "cream"], ["o 0.4 -15 2.4", "cream"]],
    telescope: [["M-6 4 L4 -10 L8 -7 L-2 7 Z", "leather"], ["M4 -12 L12 -23 L17.4 -19.4 L9 -7.6 Z", G[0], G[1]], ["M11.4 -25 L19.4 -19.6", null, G[1], 3.4]],
    shield: [["M-9 -12 C-3 -12 3 -14 6 -17 C9 -14 15 -12 21 -12 C21 2 16 11 6 16 C-4 11 -9 2 -9 -12 Z", "h2"], ["M6 -17 L6 16 M-9 -4 L21 -4", null, "steel", 3], ["o 6 -4 3.6", G[0], G[1]]],
    cards: [["M-8 -10 L1 -15 L7 -3 L-2 2 Z", "white", "grey"], ["M-2 -15 L8 -16 L10 -3 L0 -2 Z", "white", "grey"], ["M5 -15 L15 -12 L12 1 L2 -2 Z", "white", "grey"], ["M8.6 -5 L6 -8.4 L9.6 -11 L11.8 -7.4 Z", "red", 0]],
    lute: [["M2 -4 L12 -32", null, "wood-", 4], ["M2 -4 L12 -32", null, "wood", 2.4], ["M10 -30 L6 -35 M12 -33 L18 -34", null, "wood-", 2.6], ["M-8 8 C-13 0 -5 -11 4 -8 C11 -5 8 7 1 12 C-3 14 -6 12 -8 8 Z", "#d39a55"], ["o -1 1 2.6", "ink", 0]],
    pompom: [["o 3 -8 8", "h2"], ["M-4 -12 L10 -4 M-4 -4 L10 -12 M3 -16 L3 0", null, "h2+", 1.8]],
    trophy: [["M0 -20 C-7 -20 -7 -12 1 -11 M12 -20 C19 -20 19 -12 11 -11", null, G[1], 2], ["M-1 -22 L13 -22 C13 -13 10 -8 6 -8 C2 -8 -1 -13 -1 -22 Z", G[0], G[1]], ["M6 -8 L6 -2 M0 0 L12 0", null, G[1], 3.6]],
    wandmoon: [["M-1 8 L5 -20", null, "pink-", 4], ["M-1 8 L5 -20", null, "pink", 2.4], ["M10 -35 A8 8 0 1 0 12 -22 A6.6 6.6 0 1 1 10 -35 Z", G[0], G[1]], ["o 7 -28 1.8", "red", 0]],
    crook: [["M-1 22 L3 -30 C3 -44 17 -43 15 -33 C14.4 -29 10 -29 9.6 -32", null, G[1], 4.8], ["M-1 22 L3 -30 C3 -44 17 -43 15 -33 C14.4 -29 10 -29 9.6 -32", null, G[0], 3.2], ["M0.4 4 L0.9 -2 M1.6 -10 L2 -16 M2.6 -24 L3 -30", null, "blue", 3.2]],
    ankh: [["M4 2 L4 -13 M-3 -10 L11 -10 M4 -12 C-5 -20 -1 -27 4 -27 C9 -27 13 -20 4 -12", null, G[1], 5], ["M4 2 L4 -13 M-3 -10 L11 -10 M4 -12 C-5 -20 -1 -27 4 -27 C9 -27 13 -20 4 -12", null, G[0], 3]],
    katana: [["M0.6 -5 C2 -18 6 -30 13 -39", null, "steel-", 4.4], ["M0.6 -5 C2 -18 6 -30 13 -39", null, "steel+", 2.6], ["M-4 -5 L5 -4", null, G[1], 3.6], ["M-1 7 L0.4 -4", null, "ink", 4.4], ["M-1.4 5 L0.6 2 M-0.8 1.4 L1 -1.6", null, "cream", 1]],
    throwingstar: [["M4 -18 L7 -8 L17 -5 L7 -2 L4 8 L1 -2 L-9 -5 L1 -8 Z", "steel"], ["o 4 -5 2", "dark"]],
    drum: [["M-6 -8 L14 -8 L12 4 L-4 4 Z", "red"], ["M-6 -7 L0 4 L4 -7 L8 4 L14 -7", null, "cream", 1.2], ["o 4 -8.6 10 3", "cream", "red-"]],
  };

  // --- kinds the builder offers beside the ones a name can ask for ----------------------
  //: The creature shape of `NAME_MARK_CREATURES` plus rows of its own: `behind` the body, `marking` cut to it, `facing` under the face, `crest`
  //: over the head. `tailed` is a tail's rows.
  const bushy = (tip) => [["M49 70 C60 74 68 62 66 48 C64 38 55 38 57 48 C58 58 54 63 47 63 Z", "base-"], ["M66 48 C64 38 55 38 57 48 C58 52 63 52 66 48 Z", tip]];
  const NM_KINDS = {
    redpanda: { head: "#c2592e", ears: "round", earSize: 4.2, inner: "#fbf1e2", ear: "#fbf1e2", muzzle: "#fbf1e2", nose: true, foot: "#3a2a26", tailed: [...bushy("#7d331c"), ["M58 60 L65.4 57.4 M58.4 53.6 L66.4 52.6", null, "#7d331c", 2.4]], facing: mirror([["M12 23 C14 17 22 16 25 21 C22 24 17 25 12 23 Z", "#fbf1e2", 0], ["M19 36 C15 37 12 41 14 45 C19 45 23 42 23 38 Z", "#7d331c", 0]]) },
    otter: { head: "#8a6148", ears: "side", ear: "#6e4a36", muzzle: "#e9d6bd", nose: true, whiskers: true },
    seal: { head: "#a9b6c4", muzzle: "#dfe7ee", nose: true, whiskers: true, tailed: [["M46 70 C56 72 60 78 70 74 C68 80 64 82 58 82 C62 86 60 90 56 90 C52 84 48 80 42 78 Z", "base-"]], marking: [["o 14 14 2.4", "base-", 0], ["o 20 9 1.6", "base-", 0], ["o 50 16 2.2", "base-", 0], ["o 51 66 2", "base-", 0]] },
    turtle: { head: "#8fc27a", pack: "shell", marking: [["M12 54 C22 58 42 58 52 54 L53 78 L11 78 Z", "#e9dca6", "#a89658", 1], ["M32 56 L32 78 M13 64 C24 67 40 67 51 64", null, "#a89658", 1]] },
    squirrel: { head: "#b9713f", ears: "tufts", muzzle: "#f3dfc4", nose: true, tailed: [["M46 74 C66 80 76 60 70 40 C67 26 50 26 52 40 C53 48 60 48 59 42 C64 52 58 64 44 64 Z", "base-"], ["M62 36 C68 46 67 60 58 68", null, "base", 1.8]] },
    fennec: { head: "#efc58c", muzzle: "#fff6e8", mouth: "cat", tailed: bushy("#fff6e8"), behind: mirror([["M18 12 C4 8 -8 -4 -10 -18 C4 -18 18 -10 25 2 Z", "base"], ["M16 8 C6 4 -3 -4 -5 -13 C5 -12 14 -6 20 3 Z", "#f6b7a8", 0]]) },
    snowleopard: { head: "#dfe3e8", ears: "round", earSize: 3.4, muzzle: "#ffffff", mouth: "cat", whiskers: true, tailed: bushy("#5a6170"), marking: [[14, 14], [22, 9], [44, 9], [51, 15], [8, 27], [56, 27], [14, 60], [50, 60], [18, 68], [46, 68]].map(([x, y]) => [`o ${x} ${y} 2.2 1.7`, null, "#5a6170", 1.4]) },
    parrot: { head: "#d9483f", beak: "#f3c14b", wing: "bird", limbs: "feet", foot: "#7b8794", facing: mirror([["o 21 31 8 8.6", "#fff6e8", 0]]), crest: [["M28 5 C24 -4 30 -10 33 -12 C34 -6 36 -4 40 -9 C41 -2 38 3 36 5 Z", "#3f78c9"]] },
    robot: {
      head: "#aebbc8", foot: "#5b6675", facing: [["M11 20 C24 17 40 17 53 20 L53 41 C40 44 24 44 11 41 Z", "#25303d"], ["M15 23 L22 22.4", null, "#5a7086", 1.6]], glow: "#6fe3ee", behind: mirror([["M8 24 L-1 24 L-1 36 L8 36 Z", "#7d8a99"]]),
      marking: [["o 32 63 6", "#25303d"], ["o 32 63 3", "#6fe3ee", 0], ["o 14 60 1.2", "#5b6675", 0], ["o 50 60 1.2", "#5b6675", 0], ["M14 12 Q18 7 24 6", null, "#eef3f7", 2.2]], crest: [["M32 5 L32 -6", null, "#5b6675", 2.4], ["o 32 -8 3.4", "#ea6f62"]], tall: true,
    },
    mushroom: { head: "#f7ead5", marking: [["M9 53 C20 60 44 60 55 53", null, "#d9c4a0", 2.4], ["M9 57 C20 64 44 64 55 57", null, "#d9c4a0", 1.4]], crest: [["M-7 17 C-8 -9 14 -20 32 -20 C50 -20 72 -9 71 17 C58 23 48 13 32 13 C16 13 6 23 -7 17 Z", "#d8493f"], ["o 14 -1 5.4 4.8", "#fff4e4", 0], ["o 36 -9 6 4.6", "#fff4e4", 0], ["o 57 3 4.6 5", "#fff4e4", 0], ["o 29 5 3 2.4", "#fff4e4", 0], ["o -1 11 2.6 3", "#fff4e4", 0]], tall: true, capped: true },
    cactus: { head: "#6fb46c", marking: [["M20 6 C16 24 16 52 20 76 M32 4 L32 24 M44 6 C48 24 48 52 44 76 M32 48 L32 76", null, "#4c8d50", 1.4], ["M12 20 L9 18 M12 52 L9 50 M52 20 L55 18 M52 62 L55 60 M26 14 L24 11 M38 14 L40 11 M26 66 L24 64 M39 58 L41 56", null, "#eef7e4", 1.2]], crest: [["o 26 1 4", "#ee97b8"], ["o 38 1 4", "#ee97b8"], ["o 32 -4 4.4", "#ee97b8"], ["o 32 1.6 3", "#f3c14b"]] },
    cloud: { head: "#f2f6fb", wool: "#f2f6fb", shape: "base", marking: [["M10 62 C20 70 44 70 54 62 L54 80 L10 80 Z", "#d6e3f1", 0]], crest: mirror([["M20 2 Q24 -2 29 -1", null, "#ffffff", 2]]) },
    jellyfish: { head: "#b69be6", limbs: "tentacles", marking: [["M8 48 C16 54 22 47 32 53 C42 47 48 54 56 48", null, "#efe6ff", 2.6], ["o 18 13 3", "#d9caf7", 0], ["o 42 10 2.4", "#d9caf7", 0], ["o 50 20 1.8", "#d9caf7", 0]] },
    snowman: { head: "#f8fafc", shape: "base", noseArt: [["M31 34.6 L45 38 L31 39 C29 38 29 35.6 31 34.6 Z", "#ea8345"]], marking: [["o 32 58 1.7", "ink", 0], ["o 32 64 1.7", "ink", 0], ["o 32 70 1.7", "ink", 0]] },
    pumpkin: { head: "#ee8f36", marking: [["M20 4 C8 18 8 40 20 50 M32 4 L32 22 M44 4 C56 18 56 40 44 50 M13 52 C10 62 11 70 16 75 M51 52 C54 62 53 70 48 75", null, "#c06a1c", 1.6]], crest: [["M28 6 C28 -2 26 -6 21 -9 L28 -13 C34 -8 35 -1 36 6 Z", "#5d8a46"], ["M36 1 C42 -5 48 -3 47 1 C46 4 43 2 44.6 0", null, "#5d8a46", 1.8]] },
    slime: { head: "#7fd6b0", shape: "slime", marking: [["o 18 60 3", "#c9f2df", 0], ["o 47 66 2.2", "#c9f2df", 0], ["o 44 14 3.6 2.6", "#e4faf0", 0], ["M10 24 C11 14 17 9 24 7", null, "#e4faf0", 3]] },
    forestspirit: { head: "#f4f1e6", marking: [["M9 53 C20 60 44 60 55 53", null, "#9dbb86", 3]], facing: [["M11 25 C13 15 24 12 32 18 C40 12 51 15 53 25 C54 40 44 48 32 48 C20 48 10 40 11 25 Z", "#ffffff", "#c6c0ac", 1]], crest: mirror([["M22 6 C18 -4 8 -6 6 -15 M15 -3.6 C10 -3 6 -4 3 -7 M19 1 C20 -6 17 -10 18 -16", null, "#5b4330", 4.2], ["M22 6 C18 -4 8 -6 6 -15 M15 -3.6 C10 -3 6 -4 3 -7 M19 1 C20 -6 17 -10 18 -16", null, "#8a6a4a", 2.4], ["M5 -14 C-1 -16 -2 -21 0 -23 C5 -22 7 -18 5 -14 Z", "#7fae62"], ["M18 -16 C15 -20 17 -24 20 -25 C23 -21 22 -17 18 -16 Z", "#7fae62"]]), tall: true },
    voltling: { head: "#8fe0d8", mouth: "cat", behind: mirror([["M20 9 L10 -4 L14 -5 L4 -21 L22 -9 L18 -8 L28 5 Z", "base"], ["M9 -13 L4 -21 L13 -15 Z", "#2b5f7a", 0]]), tailed: [["M48 70 L58 66 L55 62 L66 56 L62 51 L74 40 L70 53 L75 55 L64 63 L67 67 L50 76 Z", "#f3c14b"]], marking: [["M12 56 L18 58 L15 61 L22 64", null, "#2b5f7a", 2], ["M52 56 L46 58 L49 61 L42 64", null, "#2b5f7a", 2]], facing: mirror([["o 13 38 3.6", "#f3c14b", 0]]), tall: true },
    emberling: { head: "#ef7f5d", muzzle: "#fce0bf", mouth: "cat", crest: [["M22 7 C17 -2 23 -9 24 -17 C29 -13 30 -9 30 -5 C33 -11 34 -17 39 -21 C40 -12 47 -5 42 7 Z", "#f3a93b"], ["M28 7 C25 1 29 -4 31 -8 C33 -4 38 0 36 7 Z", "#fde08a", 0]], tailed: [["M48 72 C58 74 62 66 61 58", null, "base-line", 6.6], ["M48 72 C58 74 62 66 61 58", null, "base", 4], ["M61 60 C54 56 57 48 61 42 C64 47 69 52 66 58 C65 61 62 61 61 60 Z", "#f3a93b"]], marking: [["M16 56 C24 62 40 62 48 56 L48 78 L16 78 Z", "#fce0bf", 0]], tall: true },
    leafling: { head: "#a9d67a", crest: [["M32 6 L32 -4", null, "#4f7f3a", 2.6], ["M32 -4 C22 0 13 -5 11 -14 C22 -17 31 -13 32 -4 Z", "#5fa04a"], ["M32 -4 C42 0 51 -5 53 -14 C42 -17 33 -13 32 -4 Z", "#5fa04a"], ["M16 -11 Q24 -9 30 -5 M48 -11 Q40 -9 34 -5", null, "#a9d67a", 1.1]], marking: [["M9 53 C14 60 18 55 22 61 C26 55 30 62 32 57 C34 62 38 55 42 61 C46 55 50 60 55 53", null, "#5fa04a", 2.6]], tall: true },
    tideling: { head: "#6fb3ea", mouth: "smile", behind: mirror([["M9 22 C-2 16 -9 18 -12 26 C-7 27 -7 30 -11 34 C-3 38 5 36 9 32 Z", "#3f78c9"]]), crest: [["M24 6 C24 -6 34 -14 44 -13 C39 -8 40 -2 42 6 Z", "#3f78c9"]], marking: [["M15 56 C24 62 40 62 49 56 L49 78 L15 78 Z", "#e6f4ff", 0], ["M18 65 C26 69 38 69 46 65", null, "#a8cdea", 1.4]] },
    anubis: { head: "#3a3944", mouth: "cat", behind: mirror([["M13 14 C6 2 6 -14 11 -24 C19 -16 25 -4 26 5 Z", "base"], ["M14 6 C10 -2 10 -10 12.4 -17 C17 -11 20 -3 21 3 Z", "#8a6b2a", 0]]), muzzle: "#565563", nose: true, tall: true },
    kitsune: { head: "#fbf4ea", ears: "pointy", ear: "#fbf4ea", inner: "#e0665a", mouth: "cat", tailed: [["M44 72 C40 60 50 44 60 34 C64 44 62 60 50 72 Z", "base"], ["M46 73 C50 62 62 52 76 48 C76 58 66 70 50 76 Z", "base"], ["M46 74 C56 70 68 70 78 76 C70 84 56 84 46 78 Z", "base"], ["M54 42 C56 38 58 36 60 34 C62 38 62 42 61.6 45 Z M66 52 C70 49.6 73 48.6 76 48 C76 52 74 56 72 59 Z M70 72 C74 73 76 74.6 78 76 C75 79 71 81 67 81.6 Z", "#e0665a"]], facing: [["M32 9 C30 13 30 17 32 20 C34 17 34 13 32 9 Z", "#d8493f", 0], ...mirror([["M14 37 L20 38.6 M14 41 L20 41", null, "#d8493f", 1.7]])] },
    griffin: { head: "#fbf4ea", beak: "#f3c14b", wing: "bird", ears: "tufts", tailed: [["M49 70 C60 74 66 64 63 54", null, "#8a6530", 6], ["M49 70 C60 74 66 64 63 54", null, "#d9a75a", 3.4], ["M63 56 C56 52 58 44 64 41 C70 46 69 54 63 56 Z", "#8a5a2b"]], marking: [["M0 53 C6 60 10 55 14 61 C18 55 23 62 27 57 C30 62 34 62 37 57 C41 62 46 55 50 61 C54 55 58 60 64 53 L64 92 L0 92 Z", "#d9a75a"]], foot: "#f3c14b" },
    oni: { head: "#e0665a", mouth: "evil", crest: mirror([["M15 9 C10 1 11 -8 15 -13 C19 -8 23 -2 25 5 Z", "#f7ead0", "#8a7a56"], ["M13 -1 L20 -4", null, "#c9b684", 1.2]]), tusks: true, tall: true },
    jackalope: { head: "#d3b089", ears: "long", inner: "#f6c6b8", mouth: "cat", nose: true, crest: mirror([["M23 6 C20 -2 8 -4 5 -13 M14 -3.4 C13 -8 14 -11 16 -14 M8.4 -8 L1 -7", null, "#4d3826", 4.2], ["M23 6 C20 -2 8 -4 5 -13 M14 -3.4 C13 -8 14 -11 16 -14 M8.4 -8 L1 -7", null, "#8a6a4a", 2.4]]), tall: true },
    golem: { head: "#a7a294", glow: "#f3c14b", marking: [["M14 10 L22 16 L19 23 M46 6 L43 13 L49 19 M12 58 L20 62 L18 70 M48 56 L42 63 L47 71", null, "#6f6a5e", 1.5], ["M4 14 C10 10 14 14 18 9 C14 5 8 7 4 14 Z M44 74 C48 70 54 72 58 66 L58 80 L44 80 Z", "#7fae62", 0]] },
    faun: { head: "#e5b58d", sideEars: 1, crest: mirror([["M17 8 C10 4 8 -4 12 -12 C15 -7 21 -3 25 4 Z", "#8a6a4a"]]), wool: "#7a4a2e", foot: "#4d3826", marking: [["M0 66 C10 70 14 66 20 70 C26 66 32 71 38 67 C44 71 52 66 64 66 L64 92 L0 92 Z", "#7a4a2e", 0]] },
    pegasus: { head: "#fdfbf6", ears: "pointy", ear: "#fdfbf6", inner: "#cfe0f2", wing: "angel", muzzle: "#eee6da", crest: [["M33 5 C42 0 54 6 57 17 C60 26 57 32 60 40 C54 38 51 31 51 25 C50 16 42 12 33 13 Z", "#8fc1ec"], ["M37 6 C46 5 53 12 54.6 21", null, "#d5eaf9", 1.4]], tailed: [["M49 70 C60 68 66 74 66 86 C58 86 50 82 46 75 Z", "#8fc1ec"]], foot: "#c9b684" },
    moonrabbit: { head: "#f3eefb", ears: "long", inner: "#c8b4ee", mouth: "cat", facing: [["M35.4 8.6 A5.4 5.4 0 1 0 35.4 18 A4.4 4.4 0 1 1 35.4 8.6 Z", "#eebc3d", "#94701a", 0.8]] },
    kraken: { head: "#d2605a", limbs: "tentacles", facing: mirror([["M12 21 C16 17 22 17 26 21", null, "#8f2f2f", 2]]), marking: [["o 14 12 2.6", "#e98f84", 0], ["o 22 7.6 1.8", "#e98f84", 0], ["o 50 14 2.4", "#e98f84", 0], ["o 15 62 2", "#e98f84", 0], ["o 49 62 2", "#e98f84", 0]] },
  };
  const NM_SLIME = "M32 4 C48 4 59 14 59 29 C59 38 58 44 60 52 C63 60 66 68 64 78 C63 88 56 90 48 89.4 C40 88.6 24 88.6 16 89.4 C8 90 1 88 0 78 C-2 68 1 60 4 52 C6 44 5 38 5 29 C5 14 16 4 32 4 Z";

  //: **What the rest of the drawing reads.** The pickers' lists take the new keys after their own, so a saved word still means what it meant.
  const more = (list, words) => list.push(...words.filter((word) => !list.includes(word)));
  more(K.NAME_MARK_HAIR_KINDS, Object.keys(NM_HAIR_MORE));
  more(K.NAME_MARK_HAIR_TONE_KINDS, Object.keys(NM_MORE_HAIR_TONES));
  more(K.NAME_MARK_SKIN_KINDS, NM_MORE_SKINS.map((one) => one.name));
  more(K.NAME_MARK_HAT_KINDS, Object.keys(NM_HATS));
  more(K.NAME_MARK_HEAD_KINDS, Object.keys(NM_HATS));
  more(K.NAME_MARK_EYEWEAR_KINDS, Object.keys(NM_FACEWEAR));
  more(K.NAME_MARK_FACE_KINDS, Object.keys(NM_FACEWEAR));
  for (const [kind, hat] of Object.entries(NM_HATS)) if (hat.brim) K.NM_HAT_BRIM[kind] = hat.brim;
  Object.assign(K.NAME_MARK_CREATURES, NM_KINDS);
  //: What a thing on the head does to the hair under it: a brim presses it, a wrap hides it; a tall one asks for a taller mark.
  const nmPresses = (part) => ["helmet", "hood"].includes(part) || (K.NAME_MARK_HAT_KINDS.includes(part) && (!NM_HATS[part] || Boolean(NM_HATS[part].brim)));
  const nmWraps = (part) => Boolean(NM_HATS[part]?.wrap);
  const nmTowers = (part) => ["hat", "partyhat", "chefhat", "halo", "antenna", "crown"].includes(part) || Boolean((NM_HATS[part] || K.NAME_MARK_CREATURES[part])?.tall);

  Object.assign(K, {
    NM_BACK, NM_BACK_WINGS, NM_BEARDS, NM_BOTTOMS, NM_BUILDS, NM_EAR_THINGS, NM_EYES, NM_EYE_TONES, NM_FACEWEAR, NM_FACEWEAR_KNOWN, NM_HAIR_MORE, NM_HATS, NM_HATS_KNOWN, NM_HELD,
    NM_KINDS, NM_MARKS, NM_MORE_HAIR_TONES, NM_MORE_SKINS, NM_NECK, NM_SHOES, NM_SLEEVES, NM_SLIME, NM_TONES: TONES, NM_WEAR, nmArt, nmBuild, nmPaint, nmPresses, nmTowers, nmWraps,
  });
})();
