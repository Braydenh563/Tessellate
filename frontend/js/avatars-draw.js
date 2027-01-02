// avatars-draw.js: drawCharacter: palettes, hair styles and the look it works out from a name
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const kst = K.st;
  const { NAME_MARK_CREATURES, NAME_MARK_FACES, NAME_MARK_HAIR_ALIASES, NAME_MARK_HAT_KINDS, NAME_MARK_HEAD_KINDS, NAME_MARK_MOOD_GROUNDS, nameMarkLean, nameMarkOwnFor, nameMarkTitle, nameMood } = K;
  // --- the generated characters ------------------------------------------------------
  //: **One character, not a disc with a body stuck under it** (INBOX 425; the
  //: owner: "get rid of the whole avatar circle with a body attached look, it
  //: looks off and ai feel like they could be designed and generated a lot
  //: better and more naturally"). Every generated face is now one small
  //: mascot drawn as one silhouette: a soft bean whose head (about 58% of its
  //: height) flows through a slight neck into the body, stubby limbs that
  //: grow out from behind it with rounded ends, one linear gradient for its
  //: shading, one outline (the body colour at half its lightness, 1.6 units,
  //: the same on every part) and a flat contact shadow. The features sit on
  //: that shape: eyes with whites and catchlights (readable on any body
  //: colour), a mouth for the mood, brows, blush. The reading from `nameMood`
  //: maps onto it: its colour, a species' own silhouette cues (ears break
  //: the outline, a muzzle, a beak, a tail, wings, tentacles, a ghost's hem),
  //: hair and clothes for people, the props on the head and the thing in its
  //: hand.
  //:
  //: Drawn in the companion's 64 by 92 box (`NMB_*` below), so the figure
  //: and the head-only mark are the same drawing: `mode` "figure" draws
  //: everything; "mark" leaves out the legs, arms, hand and shadow and crops
  //: the view to the head, which is what every list, bubble and picker shows;
  //: "mini" is that mark at 28px and under (see `mini` in `drawCharacter`).
  //:
  //: **Colour** (the owner: "no muddy or clashing combinations", then "I
  //: want a better aesthetic"). Nothing is rolled one colour at a time:
  //:
  //: - A person has a natural skin tone (`NM_CHAR_SKINS`, seven, from
  //:   porcelain to deep, picked by the name's hash like everything else and
  //:   never read from the name) and a hair colour from a natural palette
  //:   (`NM_CHAR_HAIR_TONES`) tuned to that skin: each skin lists only the
  //:   tones that read against it (1.8:1 or more), so fair skin takes black,
  //:   brown, chestnut, auburn, copper or honey, deep skin black, copper,
  //:   blond or platinum.
  //: - Clothes, hats and a creature's coat come from one of twelve pairs
  //:   (`NM_CHAR_PAIRS`): a soft gel body, in the family of Atlas's, for a
  //:   creature that has no coat of its own, and two cloth tones that sit
  //:   with it.
  //:
  //: `tests/test_name_mood.py` checks them all: a coat or its outline at 3:1
  //: on the light page and the dark one, a skin at 2:1 on both, every hair
  //: tone against its skin, the cloth apart from the coat. The first way
  //: (the app's ten category colours for a body, ten hair colours and ten
  //: cloth colours, each rolled on its own) gave a blue face with orange hair
  //: and a grey top.
  const NM_CHAR_PAIRS = [
    { name: "peach", body: "#f6b89a", cloth: ["#2f8582", "#5569c0"] },
    { name: "sky", body: "#8fc9f2", cloth: ["#f2b547", "#e5705f"] },
    { name: "mint", body: "#96dbbb", cloth: ["#e8747c", "#7a64c8"] },
    { name: "lilac", body: "#c3aef0", cloth: ["#f39b73", "#8c6d1f"] },
    { name: "butter", body: "#f6d87e", cloth: ["#4f7fd9", "#b5532e"] },
    { name: "coral", body: "#f7a397", cloth: ["#3b6fb6", "#2f9e75"] },
    { name: "rose", body: "#f5afcc", cloth: ["#3fa37e", "#5569c0"] },
    { name: "aqua", body: "#86d6d2", cloth: ["#ef8a5b", "#e8747c"] },
    { name: "apricot", body: "#f9c38c", cloth: ["#3f6fb5", "#8a5cc2"] },
    { name: "periwinkle", body: "#a8b6f4", cloth: ["#f2b547", "#2f9e75"] },
    { name: "pistachio", body: "#bfe08f", cloth: ["#e5705f", "#5569c0"] },
    { name: "sand", body: "#e9c9a6", cloth: ["#6b7f2a", "#c9577a"] },
  ];
  const NM_CHAR_SKINS = [
    { name: "porcelain", skin: "#fde4d4", hair: ["black", "espresso", "brown", "chestnut", "auburn", "copper", "honey"] },
    { name: "fair", skin: "#f8d0b4", hair: ["black", "espresso", "brown", "chestnut", "auburn", "copper", "honey"] },
    { name: "peach", skin: "#f1bf9a", hair: ["black", "espresso", "brown", "chestnut", "auburn", "copper"] },
    { name: "tan", skin: "#dca27a", hair: ["black", "espresso", "brown", "chestnut", "auburn"] },
    { name: "olive", skin: "#c28c62", hair: ["black", "espresso", "brown", "chestnut", "auburn"] },
    { name: "brown", skin: "#9c6645", hair: ["black", "espresso", "blond", "platinum"] },
    { name: "deep", skin: "#77482f", hair: ["black", "black", "copper", "blond", "platinum"] },
  ];
  const NM_CHAR_HAIR_TONES = {
    black: "#26222b", espresso: "#3d2b25", brown: "#6a432e", chestnut: "#8d4e2b", auburn: "#a8472a",
    copper: "#c56d36", honey: "#c7963f", blond: "#dcb25e", platinum: "#ecdcb4",
  };

  //: **Hair** (the owner, 2026-09-24: "I still dont like my hair for
  //: 'Brayden' and I want a better aesthetic"). Each style is drawn by hand
  //: as its own shape, never a cap laid on the head: it stands a little off
  //: the skull for volume, has a parting or a fringe that goes one way, a
  //: hairline that frames the forehead and temples, sideburns where the style
  //: has them, and a back layer behind the head for anything longer than a
  //: crop. Coordinates are the character's own (the head's crown at 32,4,
  //: its widest at y 29, the brows at 21.5, the eyes at 30 about x 22 and
  //: 42), and no edge comes below 17.5 between x 16 and 48 (its shadow, 2
  //: lower, would read as a second brow: L-general-110).
  //:
  //: - `front`: the hair over the head. Its copy two units lower, in the
  //:   skin's shade and clipped to the head, is the shadow the fringe casts.
  //: - `back`: behind the head and body, in the tone's shade (the nape).
  //: - `part`: the parting, a line in the shade.
  //: - `strands`: a few strokes of texture in the shade (left out at 28px).
  //: - `shine`: the one highlight sweep, in the tone lifted towards white.
  //: - `curls`, `backCurls`, `locs`, `bun`, `tail`: the parts a style adds;
  //:   `sides` is a shaved layer under the top (an undercut, a mohawk),
  //:   `shaved` draws the whole style as close-cropped, `line` is a line
  //:   clipped into it, and `tall` marks a style that rises off the crop.
  //:
  //: Every style must look right on its own; the name only picks among them.
  const NM_HAIR_STYLES = {
    crop: {
      front: "M5 31 C3 24 3 17 6 12 C9 5 18 0 30 -1 C44 -2 56 4 59 13 C61 19 61 25 59 31 L56.5 31 C56 26 54.5 22 52 19.5 Q50 19 48 16.2 Q45 18.5 42 15.5 Q39 18 36 15.2 Q33 17.5 30 14.8 Q27 17.5 24 14.8 Q21 17.5 18 15.2 Q15 17.5 12.5 19.5 C9.5 22 8 26 7.5 31 Z",
      strands: ["M16 12 Q18 8 22 6", "M26 10 Q28 5 33 3", "M38 11 Q41 6 46 5", "M47 13 Q51 10 54 11"],
      shine: "M11 11 Q16 4 24 2",
    },
    sweep: {
      front: "M5 32 C2 22 4 11 12 5 C20 -1 34 -3 45 0 C55 3 61 12 60 22 C60 26 59.5 29 59 32 L56.5 32 C56 27 55 23 52.5 18 C48 16.6 40 16.4 33 15.2 C28 13.5 25 11.5 23 9 C21 13 17 15.5 12.5 19 C9.5 21.5 8 26 7.5 32 Z",
      part: "M23 9 C22 5 21 2 20 0",
      strands: ["M25 7 C33 11 42 15 51 18", "M28 3 C37 6 46 10 56 15", "M18 6 C15 9 12 13 9 17"],
      shine: "M31 4 C39 6 46 9 52 13",
    },
    quiff: {
      front: "M5 31 C3 24 3 16 7 11 C10 5 15 1 22 -1 C28 -6 40 -8 49 -4 C56 -1 60 6 59 13 C61 19 61 25 59 31 L56.5 31 C56 25 54.5 21 52 18.5 C50 15 47 12.5 43 12 C38 11.5 33 13 28 12 C23 11.5 18 13.5 14 17 C10.5 20 8.5 25 7.5 31 Z",
      strands: ["M16 10 C22 2 32 -3 44 -5", "M20 12 C27 6 36 3 48 1", "M27 12 C33 8 42 7 53 9"],
      shine: "M22 1 C28 -3 36 -5 44 -5",
    },
    curtains: {
      front: "M4 36 C1 24 3 12 11 5 C18 -1 26 -2 32 -2 C38 -2 46 -1 53 5 C61 12 63 24 60 36 L56.5 36 C56.5 29 55 24.5 51.5 18 C46 16 38 14 33 7 L31 7 C26 14 19 15.5 14 17.2 C10.5 19.5 7.5 28 7.5 36 Z",
      part: "M32 -1 L32 7",
      strands: ["M30 5 C26 11 19 15 11 20", "M34 5 C38 11 45 15 53 20", "M28 1 C22 5 16 10 10 16", "M36 1 C42 5 48 10 54 16"],
      shine: "M12 12 Q17 5 25 2",
    },
    messy: {
      front: "M5 31 C3 24 3 17 6 12 Q5 5 11 5 Q12 -2 19 1 Q22 -5 28 -1 Q33 -6 38 -1 Q44 -5 47 1 Q54 -1 54 6 Q60 9 59 16 C61 21 60 27 59 31 L56.5 31 C56 26 55 22 52 19.5 Q51 19 47.5 16.4 Q46 13.4 43 15 Q40 17.2 37 14.6 Q34 17 31 14.3 Q28 16.5 24.5 14.8 Q22 13.5 19 15.8 Q16 16.8 13 19.5 C9.5 22.5 8 26 7.5 31 Z",
      strands: ["M14 9 Q18 12 20 16", "M26 4 Q28 9 27 14", "M36 3 Q38 9 41 13", "M46 6 Q48 11 51 14"],
      shine: "M12 10 Q16 4 23 3",
    },
    curls: {
      front: "M5 30 C3 16 14 3 32 3 C50 3 61 16 59 30 L56.5 30 C55 24 52 18.5 48 17 L16 17 C12 18.5 9 24 7.5 30 Z",
      curls: [[8, 24, 4.6], [8.5, 15.5, 5.4], [14.5, 8, 6], [23, 3.5, 6], [32, 2, 6.2], [41, 3.5, 6], [49.5, 8, 6], [55.5, 15.5, 5.4], [56, 24, 4.6], [15, 13.3, 4.2], [23, 11.8, 4.2], [31.5, 11.3, 4.2], [40, 11.8, 4.2], [48, 13.3, 4.2]],
      shine: "M11 10 Q15 4 21 1",
    },
    wavy: {
      back: "M3 30 C1 13 14 0 32 0 C50 0 63 13 61 30 C60 35 63 39 61 44 C62 48 58 50 55 48 C53 50 49 49 49 46 L15 46 C15 49 11 50 9 48 C6 50 2 48 3 44 C1 39 4 35 3 30 Z",
      front: "M3 40 C0 24 4 10 13 4 C21 -1 34 -3 45 0 C55 3 62 13 61 24 C60.5 30 61.5 35 60 40 L56.5 40 C57.5 34 55.5 29 54 25 C52 21 50 18 47 16.8 C40 16.6 32 14.5 25 9 C22 13 17 16 12.5 20 C9 24 7 29 8 34 C8.5 36.5 7.5 38.5 7 40 Z",
      part: "M25 9 C24 5 23 2 22 0",
      strands: ["M26 6 C34 11 42 15 50 18", "M29 2 C38 6 47 11 56 17", "M9 22 C7 28 9 33 7 38", "M57 24 C59 29 57 34 59 38"],
      shine: "M31 4 C39 6 46 9 52 13",
    },
    long: {
      back: "M3 30 C2 10 16 -1 32 -1 C48 -1 62 10 61 30 L62 64 C57 66 53 65 51 62 L13 62 C11 65 7 66 2 64 Z",
      front: "M3 46 C0 26 3 11 12 4 C19 -1 27 -2 33 -2 C42 -2 52 2 57 9 C63 18 63 30 61 46 L57 46 L56.5 30 C55.5 25 53 20.5 49 17.2 C42 16.5 37 13 34 7 C30 13 23 16 16 17.2 C11 20 8.5 25 8 30 L7.5 46 Z",
      part: "M34 -1 L34 7",
      strands: ["M9 26 L8.5 44", "M56 26 L56.5 44", "M33 3 C29 10 22 15 14 18", "M35 3 C39 10 45 15 52 18"],
      shine: "M12 12 Q17 4 26 1",
    },
    waves: {
      back: "M3 30 C1 12 15 -1 32 -1 C49 -1 63 12 61 30 C64 36 60 42 63 48 C66 54 61 60 63 64 C58 67 54 65 52 62 L12 62 C10 65 6 67 1 64 C3 60 -2 54 1 48 C4 42 0 36 3 30 Z",
      front: "M3 46 C0 26 4 10 13 4 C21 -1 34 -3 45 0 C55 3 62 13 61 24 C60 30 63 36 60 42 C59.5 44 60 45 60.5 46 L57 46 C56 42 58 36 55 30 C53.5 25 51 19.5 47 16.8 C40 16.6 32 14.5 25 9 C22 13 17 16 12.5 20 C9 24 7 29 9 34 C10 38 6 42 7.5 46 Z",
      part: "M25 9 C24 5 23 2 22 0",
      strands: ["M26 6 C34 11 42 15 50 18", "M9 24 C7 30 11 35 8 42", "M57 26 C60 31 56 36 59 42"],
      shine: "M31 4 C39 6 46 9 52 13",
    },
    bob: {
      back: "M3 30 C1 10 16 -1 32 -1 C48 -1 63 10 61 30 L61.5 45 C58 48 54 47 52 44 L12 44 C10 47 6 48 2.5 45 Z",
      front: "M3 45 C1 24 5 9 14 3 C22 -2 38 -2 47 1 C57 5 62 16 61 30 L61 45 L56.5 45 L56.5 30 C56 25 53 19.5 49 16.8 C43 16.8 35 15.5 29 12 C26 14 20 15.5 14.5 17.2 C10 20 8 26 7.5 30 L7.5 45 Z",
      part: "M29 12 C28 7 27 3 26 0",
      strands: ["M31 8 C37 13 44 16 52 18", "M10 26 L10 42", "M54 26 L54 42"],
      shine: "M14 9 Q19 3 27 1",
    },
    bun: {
      front: "M5 30 C3 16 13 2 32 2 C51 2 61 16 59 30 L56.5 30 C56 23 52 17 46 14 C41 12 36 12.5 32 14 C28 12.5 23 12 18 14 C12 17 8 23 7.5 30 Z",
      bun: [32, -6, 8],
      strands: ["M32 3 L32 13", "M24 4 C20 8 16 12 12 18", "M40 4 C44 8 48 12 52 18"],
      shine: "M13 12 Q18 5 25 4",
    },
    ponytail: {
      front: "M5 30 C3 16 13 2 32 2 C51 2 61 16 59 30 L56.5 30 C56 23 52 17 46 14 C41 12 36 12.5 32 14 C28 12.5 23 12 18 14 C12 17 8 23 7.5 30 Z",
      tail: "M51 8 C64 9 71 25 67 43 C65 50 60 53 57 49 C62 38 61 24 52 15 Z",
      strands: ["M32 3 L32 13", "M24 4 C20 8 16 12 12 18", "M40 4 C44 8 48 12 52 18", "M60 16 C65 24 66 34 63 44"],
      shine: "M13 12 Q18 5 25 4",
    },
    locs: {
      front: "M4 32 C1 22 3 11 11 5 C18 -1 26 -2 32 -2 C38 -2 46 -1 53 5 C61 11 63 22 60 32 L56.5 32 C56 26 54 20.5 50.5 17 C45 16 38 14 33 7 L31 7 C26 14 19 16 13.5 18.5 C10 22 8 26 7.5 32 Z",
      part: "M32 -1 L32 7",
      locs: [[3.5, 16, 50], [8.5, 20, 54], [13.5, 26, 50], [50.5, 26, 50], [55.5, 20, 54], [60.5, 16, 50]],
      frontLocs: [[5.5, 24, 46], [58.5, 24, 46], [11, 17, 26], [53, 17, 26]],
      strands: ["M30 4 C26 10 20 14 13 18", "M34 4 C38 10 44 14 51 18", "M26 1 C21 5 15 9 10 14", "M38 1 C43 5 49 9 54 14"],
      shine: "M12 11 Q17 4 25 1",
    },
    undercut: {
      sides: "M5 31 C3 22 5 13 11 9 L53 9 C59 13 61 22 59 31 L56.5 31 C56 26 55 22 52.5 19 L48 17.5 L16 17.5 L11.5 19 C9.5 22 8 26 7.5 31 Z",
      front: "M9 17 C6 6 16 -4 32 -5 C47 -6 59 0 60 10 C61 15 57 18.5 50 17.2 C42 17.2 31 16 23 12 C19 14.5 13 17 9 17 Z",
      strands: ["M14 8 C22 2 34 0 46 1", "M24 11 C32 12 42 14 52 14", "M18 4 C28 -2 40 -3 52 1"],
      shine: "M18 1 C25 -3 34 -4 42 -3",
    },
    spiky: {
      front: "M5 31 C3 24 3 17 6 12 L3 5 L11 7 L10 -2 L18 3 L20 -7 L27 0 L32 -9 L37 0 L44 -7 L46 3 L54 -2 L53 7 L61 5 L58 12 C61 19 61 25 59 31 L56.5 31 C56 26 54.5 22 52 17.5 L49.5 14.5 L46.5 16.5 L43.5 14 L40.5 16.5 L37.5 14 L34.5 16.5 L31.5 14 L28.5 16.5 L25.5 14 L22.5 16.5 L19.5 14 L16.5 16.5 L14 14.5 L12.5 17.5 C9.5 22 8 26 7.5 31 Z",
      strands: ["M20 10 L19 2", "M32 9 L32 -3", "M44 10 L45 2"],
      shine: "M13 9 L19 3",
    },
    mohawk: {
      sides: "M5 31 C3 22 5 11 12 6 C20 1 44 1 52 6 C59 11 61 22 59 31 L56.5 31 C56 26 55 22 52.5 19 L48 17.5 L16 17.5 L11.5 19 C9.5 22 8 26 7.5 31 Z",
      front: "M24 16 C22 8 23 -2 27 -9 L30 -5 L32 -13 L35 -5 L38 -10 C42 -2 42 8 40 16 C37 17.2 27 17.2 24 16 Z",
      strands: ["M32 -8 L32 14", "M28 -2 L29 14", "M36 -2 L35 14"],
      shine: "M28 -4 C29 2 29 8 28 14",
      tall: true,
    },
    fringe: {
      front: "M4 36 C1 22 4 8 14 3 C22 -1 42 -1 50 3 C60 8 63 22 60 36 L56.5 36 C56 30 55 25 53 21 L50 16.5 L47 17.5 L43 14.5 L39 17.5 L35 14.5 L31 17.5 L27 14.5 L23 17.5 L19 14.5 L15 17.5 L11.5 21 C9 25 7.5 30 7.5 36 Z",
      strands: ["M19 8 L19.5 13", "M27 6 L27 13", "M35 6 L35 13", "M43 8 L43 13"],
      shine: "M13 10 Q18 4 26 2",
    },
    slick: {
      front: "M5 29 C3 17 12 3 32 2 C52 1 61 15 59 29 L56.5 29 C56 22 53 16 47 13 C40 10 24 10 17 13 C11 16 8 22 7.5 29 Z",
      strands: ["M18 11 C22 6 28 3 34 3", "M26 11 C30 6 36 4 42 4", "M36 11 C40 7 45 6 50 8"],
      shine: "M14 13 C18 6 26 3 36 3",
    },
    longcurls: {
      back: "M3 30 C1 10 16 -1 32 -1 C48 -1 63 10 61 30 L62 58 L2 58 Z",
      backCurls: [[4, 22, 6], [3, 32, 6.5], [4, 42, 6.5], [6, 52, 6], [11, 59, 5.5], [60, 22, 6], [61, 32, 6.5], [60, 42, 6.5], [58, 52, 6], [53, 59, 5.5], [20, 61, 5], [44, 61, 5], [32, 62, 5]],
      front: "M5 30 C3 16 14 3 32 3 C50 3 61 16 59 30 L56.5 30 C55 24 52 18.5 48 17 L16 17 C12 18.5 9 24 7.5 30 Z",
      curls: [[6.5, 40, 4.6], [6, 32, 4.8], [8, 24, 4.6], [8.5, 15.5, 5.4], [14.5, 8, 6], [23, 3.5, 6], [32, 2, 6.2], [41, 3.5, 6], [49.5, 8, 6], [55.5, 15.5, 5.4], [56, 24, 4.6], [58, 32, 4.8], [57.5, 40, 4.6], [15, 13.3, 4.2], [23, 11.8, 4.2], [31.5, 11.3, 4.2], [40, 11.8, 4.2], [48, 13.3, 4.2]],
      shine: "M11 10 Q15 4 21 1",
    },
    buzzline: {
      shaved: true,
      front: "M6 24 C6 10 18 2 32 2 C46 2 58 10 58 24 C55 19 51 16.5 46 16 C38 15 26 15 18 16 C13 16.5 9 19 6 24 Z",
      line: "M11 14 L19 10",
      shine: "M13 10 Q18 5 25 4",
    },
  };
  const NM_CHAR_INK = "#2a2330";
  //: The body's outline, in one place: a figure reads as designed when every
  //: part is drawn with the same line.
  const NM_CHAR_LINE = 1.6;
  //: The silhouette: head, neck and body in one path.
  const NM_CHAR_BODY = "M32 4 C48 4 59 14 59 29 C59 40 55 46 50.5 50 C55 55 56.5 65 53 71.5 C48 76.5 16 76.5 11 71.5 C7.5 65 9 55 13.5 50 C9 46 5 40 5 29 C5 14 16 4 32 4 Z";
  //: The jaw and cheeks by presentation: a squarer, wider jaw for masculine,
  //: a softer, narrower chin for feminine; the same head above the cheeks.
  const NM_CHAR_BODY_MASCULINE = "M32 4 C48 4 59 14 59 29 C59.5 39 58 45.5 51.5 50 C55 55 56.5 65 53 71.5 C48 76.5 16 76.5 11 71.5 C7.5 65 9 55 12.5 50 C6 45.5 4.5 39 5 29 C5 14 16 4 32 4 Z";
  const NM_CHAR_BODY_FEMININE = "M32 4 C48 4 59 14 59 29 C59 39 55.5 45 50 49.5 C55 55 56.5 65 53 71.5 C48 76.5 16 76.5 11 71.5 C7.5 65 9 55 14 49.5 C8.5 45 5 39 5 29 C5 14 16 4 32 4 Z";
  const NM_CHAR_GHOST = "M32 4 C48 4 59 14 59 29 C59 40 56 48 55 56 C56 66 58 76 56 84 C52 80 49 86 45 82 C41 88 37 82 32 86 C27 82 23 88 19 82 C15 86 12 80 8 84 C6 76 8 66 9 56 C8 48 5 40 5 29 C5 14 16 4 32 4 Z";

  function nmHex(value) {
    return hexRgb.six(value) ? value : null;
  }

  function nmMix(hex, other, t) {
    const a = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
    const b = [1, 3, 5].map((i) => parseInt(other.slice(i, i + 2), 16));
    return `#${a.map((v, i) => Math.round(v + (b[i] - v) * t).toString(16).padStart(2, "0")).join("")}`;
  }

  //: The one outline colour for a fill: half its lightness, except on a fill
  //: that is nearly black already (dark hair, a pirate's hat, a suit), where a
  //: darker line vanished into a dark page; there it is a lighter rim.
  function nmLineFor(hex) {
    return nmLuma(hex) < 0.045 ? nmMix(hex, "#ffffff", 0.38) : nmMix(hex, "#000000", 0.5);
  }

  function nmLuma(hex) {
    const c = [1, 3, 5]
      .map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
      .map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
  }

  //: The first shapes, hair and skins with those the wider wardrobe added (avatars-parts.js).
  const SHAPES = { ghost: NM_CHAR_GHOST, slime: K.NM_SLIME };
  const HAIR_STYLES = { ...NM_HAIR_STYLES, ...K.NM_HAIR_MORE };
  const SKINS = NM_CHAR_SKINS.concat(K.NM_MORE_SKINS);
  //: A colour of the person's own (`#rrggbb`) in place of a named tone.
  const nmOwnTone = (own, tone) => (hexRgb.six(own) ? own : tone);
  //: The chosen skin, or the one the name rolled; an own colour keeps the rolled skin's hair colours.
  function nmSkinFor(chosen, roll) {
    const rolled = NM_CHAR_SKINS[Math.floor(roll * NM_CHAR_SKINS.length)];
    const named = SKINS.find((one) => one.name === chosen);
    return named || { ...rolled, skin: nmOwnTone(chosen, rolled.skin) };
  }

  function drawCharacter(seed, size = 20, mode = "mark") {
    const full = mode === "figure";
    const ns = "http://www.w3.org/2000/svg";
    const make = (tag, attrs = {}, parent = null) => {
      const el = document.createElementNS(ns, tag);
      for (const [key, value] of Object.entries(attrs)) {
        if (value !== undefined && value !== null) el.setAttribute(key, String(value));
      }
      if (parent) parent.appendChild(el);
      return el;
    };
    //: The name's own hash, as `nameMark` always took it, turned by your own
    //: shuffle when it is your name.
    let h = 2166136261;
    for (const ch of String(seed || "?").trim().toLowerCase()) {
      h ^= ch.codePointAt(0);
      h = Math.imul(h, 16777619) >>> 0;
    }
    const own = nameMarkOwnFor(seed);
    if (own?.variant) h = (h ^ Math.imul(Number(own.variant), 0x2545f491)) >>> 0;
    //: A finaliser before the xorshift: FNV of a short name alone is weakly
    //: mixed, and measured over 26 everyday names it put 15 of them on two of
    //: the eight colour pairs.
    h ^= h >>> 16;
    h = Math.imul(h, 0x85ebca6b) >>> 0;
    h ^= h >>> 13;
    h = Math.imul(h, 0xc2b2ae35) >>> 0;
    h = (h ^ (h >>> 16)) >>> 0 || 1;
    //: Taken before the rolls, so the face's leanings never move a colour.
    const lean = h;
    const rnd = () => {
      h ^= h << 13;
      h >>>= 0;
      h ^= h >>> 17;
      h ^= h << 5;
      h >>>= 0;
      return h / 4294967296;
    };
    for (let i = 0; i < 4; i += 1) rnd();
    const reading = nameMood(seed);
    const creature = reading.animal ? NAME_MARK_CREATURES[reading.animal] : null;
    const beast = creature && !creature.human ? creature : null;
    const style = reading.style || {};
    //: **The small mark** (28px and under, `nameMark`): the face and at most
    //: one cue that breaks the outline. A species' ears are its cue, so a
    //: creature's hat goes; the freckles, earrings, stubble and the floating
    //: extras (a "zz", a question mark, a heart) go too, since at that size
    //: they are specks; and the line is thicker so the shape still holds.
    const mini = mode === "mini";
    const LW = mini ? 2.4 : NM_CHAR_LINE;
    const worn = mini && beast ? reading.props.filter((p) => !NAME_MARK_HEAD_KINDS.includes(p)) : reading.props;
    const hatOn = Boolean(creature?.gnomeHat) || worn.some(K.nmPresses);
    //: Under a hat or a hood a style that rises off the head (a quiff, a
    //: mohawk, spikes) is pressed flat: drawn as the crop.
    let hairKey = beast ? null : NAME_MARK_HAIR_ALIASES[creature?.hairFixed || style.hair] || creature?.hairFixed || style.hair;
    if (hatOn && ["quiff", "mohawk", "spiky", "fauxhawk", "flare"].includes(hairKey)) hairKey = "crop";
    const hairStyle = (!worn.some(K.nmWraps) && HAIR_STYLES[hairKey]) || null;
    //: The companion's passing expression (`nameMarkBuddyExpress`) is its
    //: face only: the colours stay the ones its name gave it.
    const expr = full && kst.nameCharacterExpression && NAME_MARK_FACES[kst.nameCharacterExpression] ? kst.nameCharacterExpression : "";
    const faceMood = expr || reading.mood || "";
    const face = nameMarkLean(expr ? NAME_MARK_FACES[expr] : reading.mood ? NAME_MARK_FACES[reading.mood] || {} : {}, faceMood, lean);
    const bias = reading.source !== "seed" && reading.mood ? NAME_MARK_MOOD_GROUNDS[reading.mood] : null;
    const colourRoll = rnd();
    const pair = NM_CHAR_PAIRS[bias ? bias[Math.floor(colourRoll * bias.length)] : Math.floor(colourRoll * NM_CHAR_PAIRS.length)];
    //: A person (anyone who is not a creature or a mutant) has a skin tone;
    //: a creature with no coat of its own takes the pair's gel body.
    const person = !beast && !reading.mutant;
    const skinRoll = rnd();
    const skin = nmSkinFor(style.skin, skinRoll);
    const base = nmHex(beast ? K.nmCoat(creature, style) : null) || (person ? skin.skin : pair.body);
    const light = nmMix(base, "#ffffff", 0.28);
    const shade = nmMix(base, "#000000", 0.16);
    const line = nmLineFor(base);
    const spread = K.nmEyeSpread(creature, 9 + rnd() * 2.2);
    const delay = rnd();
    const tailRoll = rnd();
    const serial = (kst.nameMarkSerial += 1);
    const id = (part) => `nmc-${serial}-${part}`;

    //: A head-only mark is cropped to the head and what stands on it; a tall
    //: hat, long ears or a horn widen the crop rather than lose their tops.
    const tall = worn.concat(reading.animal).some(K.nmTowers) || (hairStyle?.bun && !hatOn) || hairStyle?.tall
      || creature?.gnomeHat || creature?.unihorn || creature?.ears === "long" || creature?.antenna || creature?.flameCrest;
    const svg = make("svg", {
      class: `name-mark nm-char${expr || reading.mood ? ` nm-${expr || reading.mood}` : ""}`,
      viewBox: full ? "0 0 64 92" : tall ? (mini ? "-6 -18 76 76" : "-8 -21 80 80") : mini ? "-1 -5 66 66" : "-3 -9 70 70",
      width: size,
      height: full ? Math.round((size * 92) / 64) : size,
      "aria-hidden": "true",
      focusable: "false",
      overflow: full ? "visible" : null,
    });
    svg.dataset.nmSeed = String(seed || "");
    svg.style.setProperty("--nm-delay", `${(-delay * 5).toFixed(2)}s`);
    const title = nameMarkTitle(reading);
    if (title) make("title", {}, svg).textContent = title;
    const defs = make("defs", {}, svg);
    const grad = make("linearGradient", { id: id("g"), x1: 0.2, y1: 0, x2: 0.8, y2: 1 }, defs);
    make("stop", { offset: 0, "stop-color": light }, grad);
    make("stop", { offset: 0.55, "stop-color": base }, grad);
    make("stop", { offset: 1, "stop-color": shade }, grad);
    const outline = K.nmOutline(creature, style.build, SHAPES)
      || (!person ? NM_CHAR_BODY : reading.look === "masculine" ? NM_CHAR_BODY_MASCULINE : reading.look === "feminine" ? NM_CHAR_BODY_FEMININE : NM_CHAR_BODY);
    const bodyPath = K.nmBuild(outline, style.build);
    make("path", { d: bodyPath }, make("clipPath", { id: id("c") }, defs));

    const outlined = (d, colour, width, parent, extra = {}) => {
      const g = make("g", extra, parent);
      make("path", { d, fill: "none", stroke: line, "stroke-width": width + LW * 2, "stroke-linecap": "round", "stroke-linejoin": "round" }, g);
      make("path", { d, fill: "none", stroke: colour, "stroke-width": width, "stroke-linecap": "round", "stroke-linejoin": "round" }, g);
      return g;
    };
    const shape = (tag, attrs, parent) => make(tag, { stroke: line, "stroke-width": LW, "stroke-linejoin": "round", ...attrs }, parent);

    if (full) make("ellipse", { class: "nmc-shadow", cx: 32, cy: 90.5, rx: 16, ry: 2.4, fill: "#000000", "fill-opacity": 0.16 }, svg);
    const body = make("g", { class: "nm-body" }, svg);
    const back = make("g", { class: "nmc-back" }, body);

    const ctx = { LW, back, base, beast, body, bodyPath, creature, defs, face, full, hairStyle, hatOn, id, line, make, mini, outlined, pair, person, reading, shade, shape, skin, spread, style, svg, tailRoll, worn, passing: Boolean(expr) };
    K.nmPalette(ctx);
    K.drawCharacterBack(ctx);
    K.drawCharacterBody(ctx);
    K.drawCharacterEyes(ctx);
    K.drawCharacterMouth(ctx);
    K.drawCharacterExtras(ctx);
    K.drawCharacterSpecs(ctx);
    K.drawCharacterHats(ctx);
    K.drawCharacterFront(ctx);
    return svg;
  }
  Object.assign(K, { NM_CHAR_HAIR_TONES: { ...NM_CHAR_HAIR_TONES, ...K.NM_MORE_HAIR_TONES }, NM_CHAR_INK, NM_CHAR_SKINS: SKINS, drawCharacter, nmHex, nmLineFor, nmLuma, nmMix, nmOwnTone });
})();
