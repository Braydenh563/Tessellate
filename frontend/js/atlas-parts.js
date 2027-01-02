// atlas-parts.js: helix, bands, mouths, eyes, hair, ears and extras.
// Split out of atlas.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: **The galaxy strand** (the reference's nebula swirl): a ribbon of deep
//: indigo running to violet along its length, with a lit edge, star
//: specks and pink and blue nebula clouds inside and a haze of larger
//: clouds round it (`ATLAS_BAND`, below). Its width swells and thins
//: along the way, so it turns edge-on and reads as a ribbon rather than a
//: stripe, and a pale stream weaves inside it as in the tail.
//: **One orbit round the whole figure** (the owner, round 9: "can the
//: nebular stream ... go around the whole figure including the hair and
//: not be mostly hidden by the hair and cosmic rings"). Rounds 6 to 8 drew
//: it all behind, so on the feminine look the mane and the rings covered
//: its upper half and it read as a loop round the legs. Now it is a helix
//: of one and a third turns about the figure's axis (x 31), seen from a
//: little above: it starts thin at the lower right, passes in front under
//: the feet, rises up the left side, goes behind the body and the head,
//: comes out at the right over the mane, crosses in front over the crown
//: and trails off thin past the left ear. `atlasHelixAt` is the centre
//: line at an angle round the axis (90 is nearest the viewer, 270 the far
//: side), so which half is near is a fact of the geometry, not a guess:
//: the near spans are one path drawn over the figure, the hair and the
//: rings (`part` "front" in `atlasBand`), the far span one path under
//: everything, and the two meet end to end where the orbit turns at the
//: sides (seams under a speck each). The near half is wider and carries a
//: brighter stream, the far half narrower and quieter, so it has depth.
//: Round 6's objection to a front crossing ("cut across the legs") is
//: kept: the near spans pass under the feet and over the crown, clear of
//: the face, the torso and the legs.
//: Y at each quarter turn from 0 to 540 degrees (Catmull-Rom between), and
//: the tilt `e` that lowers the near side, fading from 8 to 3 up the turn.
const ATLAS_HELIX_Y = [92, 87, 77, 56, 16, -7, -12];

const ATLAS_HELIX = { from: 38, to: 505, r: 37, near: [196, 334] };

function atlasHelixAt(deg) {
  const u = Math.max(0, Math.min(5.999, deg / 90));
  const k = Math.floor(u);
  const f = u - k;
  const Y = ATLAS_HELIX_Y;
  const p0 = Y[Math.max(0, k - 1)], p1 = Y[k], p2 = Y[k + 1], p3 = Y[Math.min(Y.length - 1, k + 2)];
  const y = 0.5 * (2 * p1 + (p2 - p0) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f + (3 * p1 - p0 - 3 * p2 + p3) * f * f * f);
  const rad = (deg * Math.PI) / 180;
  const e = 8 - 5 * (deg / 540);
  return [31 + ATLAS_HELIX.r * Math.cos(rad), y + e * Math.sin(rad)];
}

//: The helix from `a` to `b` degrees as cubics a quarter of a right angle
//: apart (Hermite tangents by a central difference), in `atlasStem`'s form.
function atlasHelixSegs(a, b) {
  const n = Math.max(1, Math.round((b - a) / 22.5));
  const h = (b - a) / n;
  const tan = (d) => {
    const [x0, y0] = atlasHelixAt(d - 0.5);
    const [x1, y1] = atlasHelixAt(d + 0.5);
    return [(x1 - x0) * (h / 3), (y1 - y0) * (h / 3)];
  };
  const segs = [];
  for (let i = 0; i < n; i += 1) {
    const d0 = a + i * h;
    const d1 = d0 + h;
    const [x0, y0] = atlasHelixAt(d0);
    const [x1, y1] = atlasHelixAt(d1);
    const [tx0, ty0] = tan(d0);
    const [tx1, ty1] = tan(d1);
    segs.push([x0, y0, x0 + tx0, y0 + ty0, x1 - tx1, y1 - ty1, x1, y1]);
  }
  return segs;
}

//: Width at an angle: a taper from a thin start to a thin end; depth, the
//: near side (sin > 0) a third wider than the far; and a twist that turns
//: the ribbon edge-on exactly where the halves meet, so neither seam is a
//: square end: the near half comes out of the mane as a ribbon turning
//: towards the viewer, not a cut (the first draft's, measured on the
//: feminine look). A gentler turn between keeps it reading as a ribbon.
function atlasHelixWidth(deg) {
  const t = (deg - ATLAS_HELIX.from) / (ATLAS_HELIX.to - ATLAS_HELIX.from);
  const base = 0.5 + 8.4 * Math.sin(Math.PI * Math.min(1, Math.max(0, t))) ** 0.7;
  const near = (1 + Math.sin((deg * Math.PI) / 180)) / 2;
  const pinch = ATLAS_HELIX.near.reduce((w, at) => w - 0.86 * Math.exp(-(((deg - at) / 20) ** 2)), 1);
  const twist = 0.78 + 0.22 * Math.abs(Math.cos(Math.PI * 2.4 * t + 0.35));
  return base * pinch * twist * (0.66 + 0.34 * near);
}

//: One span's fill, lit edge and stream. The stream is the near side's
//: light: a third of the ribbon at the front, a sliver at the back.
function atlasHelixSpan(a, b) {
  const segs = atlasHelixSegs(a, b);
  const at = (t) => a + (b - a) * t;
  const width = (t) => atlasHelixWidth(at(t));
  const near = (t) => (1 + Math.sin((at(t) * Math.PI) / 180)) / 2;
  return {
    fill: atlasStem(segs, width, { samples: 5, cap: false }),
    edge: atlasStemEdge(segs, width, 5),
    stream: atlasStem(segs, (t) => width(t) * (0.12 + 0.24 * near(t)), { samples: 5, cap: false, shift: (t) => width(t) * 0.22 * Math.sin(Math.PI * 0.011 * at(t)) }),
  };
}

function atlasBandPaths() {
  const { from, to, near } = ATLAS_HELIX;
  const spans = { back: [[near[0], near[1]]], front: [[from, near[0]], [near[1], to]] };
  const out = {};
  for (const [part, list] of Object.entries(spans)) {
    const paths = list.map(([a, b]) => atlasHelixSpan(a, b));
    out[part] = { fill: paths.map((p) => p.fill).join(""), edge: paths.map((p) => p.edge).join(""), stream: paths.map((p) => p.stream).join("") };
  }
  return out;
}

const ATLAS_BAND = atlasBandPaths();

//: Specks, clouds and haze, placed by angle round the orbit so they stay on
//: it: [angle, radius] for a speck, [angle, rx, ry, colour] for a cloud;
//: `atlasBandSplit` turns them into points and sorts them into the half
//: their angle is in. The seams get a speck each.
const ATLAS_BAND_STARS = [[50, 0.3], [72, 0.42], [110, 0.34], [150, 0.4], [196, 0.5], [214, 0.34], [240, 0.3], [300, 0.36], [334, 0.5], [352, 0.4], [378, 0.34], [404, 0.42], [428, 0.3], [452, 0.36], [476, 0.3], [496, 0.24]];

const ATLAS_BAND_CLOUDS = [[68, 12, 5, "pink"], [132, 11, 7, "blue"], [210, 8, 10, "pink"], [300, 10, 7, "blue"], [372, 9, 9, "pink"], [420, 11, 6, "blue"], [470, 9, 5, "pink"]];

//: No haze round it (INBOX 536, the owner: "the companion background glow
//: needs a lot of fixing"): six unclipped clouds along the ribbon, the
//: largest 16 units across, read in the large view as stray stains, one
//: beside the chest and one over the head. The ribbon's own clouds stay
//: clipped to it, and the figure has one glow, its aura.
function atlasBandSplit(list, part) {
  const [n0, n1] = ATLAS_HELIX.near;
  return list.filter(([deg]) => (deg >= n0 && deg <= n1) === (part === "back")).map(([deg, ...rest]) => [...atlasHelixAt(deg), ...rest]);
}

//: Twelve mouths, drawn at a larger scale round (32, 38) and set under the
//: eyes by one transform (`atlasHead`). `fill` shapes are open mouths, with
//: a tongue where it shows; the rest are one stroke.
const ATLAS_MOUTHS = {
  smile: { d: "M28.6 36.8Q32 39.8 35.4 36.8" },
  grin: { d: "M27.6 36.2Q32 37.1 36.4 36.2Q36 41.6 32 41.6Q28 41.6 27.6 36.2Z", fill: true, tongue: "M29.7 40.2Q32 38.5 34.3 40.2Q33.3 41.5 32 41.5Q30.7 41.5 29.7 40.2Z" },
  big: { d: "M26.6 35.6Q32 36.9 37.4 35.6Q37 43.6 32 43.6Q27 43.6 26.6 35.6Z", fill: true, tongue: "M28.9 41.7Q32 39.3 35.1 41.7Q33.8 43.5 32 43.5Q30.2 43.5 28.9 41.7Z" },
  laugh: { d: "M25.8 35.2Q32 37.8 38.2 35.2Q37.4 44.8 32 44.8Q26.6 44.8 25.8 35.2Z", fill: true, tongue: "M28.6 42.7Q32 40.1 35.4 42.7Q34 44.7 32 44.7Q30 44.7 28.6 42.7Z" },
  o: { ellipse: [32, 39.4, 2.5, 3.1] },
  tinyo: { ellipse: [32, 38.8, 1.4, 1.7] },
  //: Round 9: the doze's mouth, a small relaxed curve narrower and flatter
  //: than `smile`, where sleepy wore `tinyo`, which read as a pout or a kiss
  //: (the owner: "also what is this face").
  rest: { d: "M29.4 37.4Q32 39.3 34.6 37.4" },
  //: Thinking's: lopsided, one corner up (INBOX 1402). It sagged in the
  //: middle (its handle 0.95 above the corners), so every chat turn wore a
  //: small frown.
  hmm: { d: "M29.8 38.3Q32.4 39.4 35.2 37.6" },
  wavy: { d: "M27.8 38.4Q29.2 37 30.6 38.4Q32 39.8 33.4 38.4Q34.8 37 36.2 38.4" },
  frown: { d: "M28.8 39.8Q32 36.8 35.2 39.8" },
  smug: { d: "M28.2 37.6Q32.2 40.2 36.4 35.8" },
  cat: { d: "M28.4 37.2Q30.2 39.8 32 37.8Q33.8 39.8 35.6 37.2" },
  set: { d: "M28.8 38.6Q32 37.9 35.2 38.6" },
};

function atlasSpark(parent, x, y, s, cls) {
  return atlasMake("path", {
    class: cls,
    d: `M${x} ${y - s}Q${x + s * 0.18} ${y - s * 0.18} ${x + s} ${y}Q${x + s * 0.18} ${y + s * 0.18} ${x} ${y + s}Q${x - s * 0.18} ${y + s * 0.18} ${x - s} ${y}Q${x - s * 0.18} ${y - s * 0.18} ${x} ${y - s}Z`,
  }, parent);
}

function atlasHeart(parent, x, y, s, cls) {
  return atlasMake("path", {
    class: cls,
    d: `M${x} ${y + s * 0.9}C${x - s * 1.3} ${y} ${x - s * 1.1} ${y - s * 1} ${x - s * 0.5} ${y - s * 1}C${x - s * 0.15} ${y - s * 1} ${x} ${y - s * 0.7} ${x} ${y - s * 0.45}C${x} ${y - s * 0.7} ${x + s * 0.15} ${y - s * 1} ${x + s * 0.5} ${y - s * 1}C${x + s * 1.1} ${y - s * 1} ${x + s * 1.3} ${y} ${x} ${y + s * 0.9}Z`,
  }, parent);
}

function atlasDrop(parent, x, y, s, cls) {
  return atlasMake("path", {
    class: cls,
    d: `M${x} ${y - s * 1.6}Q${x - s} ${y - s * 0.2} ${x - s} ${y + s * 0.4}A${s} ${s} 0 0 0 ${x + s} ${y + s * 0.4}Q${x + s} ${y - s * 0.2} ${x} ${y - s * 1.6}Z`,
  }, parent);
}

//: A big rounded eye, 37% of the head's width, its outer corner a touch
//: lifted. `side` is 1 for the eye on the viewer's left (its outer corner
//: is on the left).
function atlasAlmond(cx, cy, side) {
  const ox = cx - 5.1 * side;
  const ix = cx + 4.9 * side;
  return {
    d: `M${ox} ${cy - 0.8}Q${cx - 0.6 * side} ${cy - 8.2} ${ix} ${cy + 0.2}Q${cx + 0.2 * side} ${cy + 6.6} ${ox} ${cy - 0.8}Z`,
    upper: `M${ox} ${cy - 0.8}Q${cx - 0.6 * side} ${cy - 8.2} ${ix} ${cy + 0.2}`,
    lower: `M${ox + 0.8 * side} ${cy + 1.6}Q${cx + 0.2 * side} ${cy + 5.6} ${ix - 0.6 * side} ${cy + 1.4}`,
  };
}

//: One eye: the white, then (clipped to it) the iris that looks about and
//: the lids that slide over it, the fine lash line on its upper edge, a
//: soft lower lid, and outside the clip the three closed shapes a mood can
//: swap the open eye for. The iris is deep navy-violet, fills nearly the
//: whole eye and lightens toward its foot (a gradient), centred at rest,
//: with two catchlights always at the upper left and one tiny sparkle.
function atlasEye(parent, id, [cx, cy, side], tiny, lashes) {
  const eye = atlasGroup(parent, `atl-eye atl-eye-${side > 0 ? "l" : "r"}`, [cx, cy]);
  const open = atlasGroup(eye, "atl-eye-open");
  const blink = atlasGroup(open, "nm-blinks atl-blink", [cx, cy]);
  const shape = atlasAlmond(cx, cy, side);
  atlasMake("path", { class: "atl-sclera", d: shape.d }, blink);
  const inner = atlasMake("g", { "clip-path": `url(#${id}-e${side > 0 ? "l" : "r"})` }, blink);
  const look = atlasGroup(inner, "nm-eyes");
  const pupil = atlasGroup(look, "atl-pupil", [cx, cy]);
  const iris = atlasGroup(pupil, "atl-iris");
  if (tiny) {
    //: The eye the bust has, at icon size: the iris, the pupil and the
    //: big catchlight, and the lash line over them (INBOX 650: a solid ink
    //: almond is what read as an alien's eye).
    atlasMake("ellipse", { class: "atl-iris-fill", cx, cy: cy - 0.3, rx: 4.6, ry: 5.2 }, iris);
    atlasMake("ellipse", { class: "atl-ink", cx, cy: cy - 0.4, rx: 2.2, ry: 2.6 }, iris);
    atlasMake("circle", { class: "atl-catch", cx: cx - 1.8, cy: cy - 2.2, r: 1.6 }, iris);
    atlasMake("path", { class: "atl-liner", d: shape.upper }, blink);
  } else {
    atlasMake("ellipse", { class: "atl-iris-fill", cx, cy: cy - 0.3, rx: 4.6, ry: 5.2 }, iris);
    atlasMake("ellipse", { class: "atl-iris-foot", cx, cy: cy + 2.6, rx: 2.6, ry: 1.5 }, iris);
    atlasMake("ellipse", { class: "atl-ink", cx, cy: cy - 0.6, rx: 1.9, ry: 2.3 }, iris);
    atlasMake("circle", { class: "atl-catch", cx: cx - 1.9, cy: cy - 2.4, r: 1.5 }, iris);
    atlasMake("circle", { class: "atl-catch", cx: cx - 2.9, cy: cy + 0.4, r: 0.65 }, iris);
    atlasMake("circle", { class: "atl-catch", cx: cx + 2.1, cy: cy + 2, r: 0.5 }, iris);
    //: The upper lid is the head's own skin sliding down over the white,
    //: with a lash line on its edge; the lower lid rises for a squint.
    const lid = atlasGroup(inner, "atl-lid", [cx, cy]);
    atlasMake("path", { class: "atl-skin", d: `M${cx - 7} ${cy - 16}H${cx + 7}V${cy - 4.6}Q${cx} ${cy - 3.6} ${cx - 7} ${cy - 4.6}Z` }, lid);
    atlasMake("path", { class: "atl-lash", d: `M${cx - 7} ${cy - 4.6}Q${cx} ${cy - 3.6} ${cx + 7} ${cy - 4.6}` }, lid);
    //: No pose rests the lid half down (INBOX 1301 D4, the owner: "the half
    //: lidded eyes on atlas look creepy and like fnaf"): a mood or a state
    //: keeps it under 30% of the eye (the CSS, `--atl-lid`) and squints
    //: from below (`--atl-low`); only a blink passes through the middle.
    const low = atlasGroup(inner, "atl-lid-low", [cx, cy]);
    //: Its edge is an arch, and carries the line up with it: a cheek pushing up is what tells a smile from a tired eye.
    atlasMake("path", { class: "atl-skin", d: `M${cx - 7} ${cy + 12}H${cx + 7}V${cy + 5.4}Q${cx} ${cy + 2.2} ${cx - 7} ${cy + 5.4}Z` }, low);
    atlasMake("path", { class: "atl-liner atl-liner-lift", d: `M${cx - 7} ${cy + 5.4}Q${cx} ${cy + 2.2} ${cx + 7} ${cy + 5.4}` }, low);
    atlasMake("path", { class: "atl-liner", d: shape.upper }, blink);
    atlasMake("path", { class: "atl-liner atl-liner-low", d: shape.lower }, blink);
    if (lashes) {
      const ox = cx - 5.1 * side;
      const more = lashes === "flick" ? "" : `M${ox + 0.9 * side} ${cy - 2.6}l${-1.4 * side} -1.2M${ox + 2.3 * side} ${cy - 4}l${-1 * side} -1.4`;
      atlasMake("path", { class: "atl-lashes", d: `M${ox} ${cy - 0.8}l${-1.6 * side} -0.9${more}` }, blink);
    }
  }
  //: Love's heart is the whole eye, over no white and under no lid: as an iris it read as a bloodshot eye.
  const heart = atlasGroup(eye, "atl-heart-eye", [cx, cy]);
  atlasHeart(heart, cx, cy + 0.5, tiny ? 4.9 : 4.3, "atl-heart");
  atlasMake("ellipse", { class: "atl-catch", cx: cx - 2.2, cy: cy - 1.8, rx: 1.2, ry: 0.8, transform: `rotate(-32 ${cx - 2.2} ${cy - 1.8})` }, heart);
  const w = tiny ? 2.6 : 1.8;
  atlasMake("path", { class: "atl-e-happy atl-stroke", "stroke-width": w, d: `M${cx - 4.6} ${cy + 1.2}Q${cx} ${cy - 5} ${cx + 4.6} ${cy + 1.2}` }, eye);
  atlasMake("path", { class: "atl-e-shut atl-stroke", "stroke-width": w, d: `M${cx - 4.8} ${cy - 0.4}Q${cx} ${cy + 3.6} ${cx + 4.8} ${cy - 0.4}M${cx - 4.8 * side} ${cy - 0.4}l${-1.3 * side} -1` }, eye);
  //: **Dozing** (round 9): a lid at rest rather than a shut squeeze: a
  //: thinner, softer, lower curve in the lash colour, and on the feminine
  //: look two short lashes resting down from it, where `atl-e-shut` (a
  //: heavy ink arc with a flick) read as screwed tight.
  const doze = atlasGroup(eye, "atl-e-doze");
  atlasMake("path", { class: "atl-doze-line", "stroke-width": tiny ? 2.2 : 1.15, d: `M${cx - 4.4} ${cy + 0.8}Q${cx} ${cy + 3.4} ${cx + 4.4} ${cy + 0.8}` }, doze);
  if (lashes === true && !tiny) {
    atlasMake("path", { class: "atl-doze-lash", d: `M${cx - 3.3 * side} ${cy + 2}l${-0.6 * side} 1.1M${cx - 1.5 * side} ${cy + 2.6}l${-0.3 * side} 1.2` }, doze);
  }
  atlasMake("path", {
    class: "atl-e-squeeze atl-stroke",
    "stroke-width": w,
    d: `M${cx - 3.3 * side} ${cy - 3.2}L${cx + 2.8 * side} ${cy}L${cx - 3.3 * side} ${cy + 3.2}`,
  }, eye);
  return eye;
}

//: The small extras a mood can bring, each hidden until its mood asks.
//: Placed round the head, clear of the ears and the mane.
//: **The night cap** (round 9, the owner: "wearing a night cap"): a soft
//: cap of night sky over the crown, flopping to the right, a pale fluffy
//: brim, three small stars on it and a star at the tip. Drawn over the
//: ears and the crown's wisps (under them it read as a dark patch in the
//: hair), and hidden until the doze asks for it (`--atl-nightcap`), when it
//: fades in with the mood's other parts.
function atlasNightcap(parent) {
  const cap = atlasGroup(parent, "atl-nightcap");
  atlasMake("path", { class: "atl-cap", d: "M21.6 12.8C22 4.6 29.6 -0.8 37.6 0C43.8 0.6 48.4 4.8 50.6 10.6C48.6 8.6 46 7.6 43.4 7.8C42.6 9.2 42 10.8 41.6 12.2Q31.4 7.6 21.6 12.8Z" }, cap);
  atlasMake("path", { class: "atl-cap-sheen", d: "M25.4 8.6C27.6 4.2 32 1.8 36.8 1.8" }, cap);
  atlasMake("path", { class: "atl-cap-brim", d: "M20.4 13.4Q31 5.8 42.2 12Q43.4 14.2 41.4 14.8Q31 9.6 21.8 15.6Q19.6 15.4 20.4 13.4Z" }, cap);
  atlasSpecks(cap, [[29, 5.6, 0.45], [35.4, 3.8, 0.35], [41.4, 5.4, 0.4]], "atl-cap-star");
  atlasMake("circle", { class: "atl-cap-tip-glow", cx: 50.8, cy: 11, r: 2.6 }, cap);
  atlasSpark(cap, 50.8, 11, 1.5, "atl-cap-tip");
  return cap;
}

function atlasExtras(parent) {
  const fx = atlasGroup(parent, "atl-fx");
  const sparkle = atlasGroup(fx, "atl-fx-sparkle");
  atlasSpark(sparkle, 11, 20, 2.4, "atl-sparkle");
  atlasSpark(sparkle, 52, 24, 1.9, "atl-sparkle atl-late");
  atlasSpark(sparkle, 24, -2, 1.4, "atl-sparkle atl-later");
  const hearts = atlasGroup(fx, "atl-fx-hearts");
  atlasHeart(atlasGroup(hearts, "atl-float", [51, 20]), 51, 20, 2.6, "atl-heart");
  atlasHeart(atlasGroup(hearts, "atl-float atl-late", [12, 14]), 12, 14, 1.9, "atl-heart");
  //: **The doze's Zs** (round 9, the owner: "more emotes like zzzz coming
  //: off it for sleeping"): three, largest nearest the head, each in a
  //: group of its own that rises, sways and fades on a slow loop, a third
  //: of the loop apart (`atl-z-drift`, the CSS). Drawn as soft rounded
  //: strokes in the lash colour, not ink, so they read as breath rather
  //: than a comic's caption.
  const zz = atlasGroup(fx, "atl-fx-zz");
  [[47.6, 18.2, 3.2, ""], [52.4, 11.6, 2.4, " atl-late"], [55.6, 5.8, 1.8, " atl-later"]].forEach(([x, y, s, late], k) => {
    const z = atlasGroup(zz, `atl-float atl-zf atl-zf-${k}${late}`, [x + s / 2, y + s / 2]);
    atlasMake("path", { class: "atl-stroke atl-z", d: `M${x} ${y}h${s}l${-s} ${+(s * 1.05).toFixed(2)}h${s}` }, z);
  });
  const dots = atlasGroup(fx, "atl-fx-dots");
  for (const [i, x, y, r] of [[0, 14.4, 16.4, 1], [1, 10.8, 12, 1.4], [2, 6.4, 6.4, 2]]) {
    atlasMake("circle", { class: `atl-dot atl-dot-${i}`, cx: x, cy: y, r }, dots);
  }
  const q = atlasGroup(fx, "atl-fx-q", [10, 10]);
  atlasMake("path", { class: "atl-stroke atl-mark-ink", d: "M6.8 7.6Q6.8 4.2 10 4.2Q13.2 4.2 13.2 7Q13.2 9 11 10Q9.9 10.6 9.9 12.4" }, q);
  atlasMake("circle", { class: "atl-mark-dot", cx: 9.9, cy: 15.2, r: 1 }, q);
  const bang = atlasGroup(fx, "atl-fx-bang", [10, 10]);
  atlasMake("path", { class: "atl-stroke atl-mark-ink", d: "M9.4 4V11.4" }, bang);
  atlasMake("circle", { class: "atl-mark-dot", cx: 9.4, cy: 14.6, r: 1.1 }, bang);
  const tear = atlasGroup(fx, "atl-fx-tear");
  atlasDrop(atlasGroup(tear, "atl-fall", [20.4, 32]), 20.4, 32, 1.3, "atl-drop");
  const sweat = atlasGroup(fx, "atl-fx-sweat");
  atlasDrop(atlasGroup(sweat, "atl-fall atl-slow", [46.6, 18]), 46.6, 18, 1.3, "atl-drop");
  return fx;
}

//: The mane, the ears and the wisps. The mane is drawn behind the head
//: (its roots hidden under the crown), the ears and the wisps over it; all
//: of them perk up with a good mood and droop with a low one
//: (`--atl-crest`, the left ear mirrored). Drawn like the body: the edges
//: under every fill, then the fills. Each lock is translucent with a
//: lighter leading edge and speckle stars; each ear has its inner ear of
//: galaxy and a star at the tip; the feminine ears trail a wisp down
//: beside the cheek.
function atlasMane(parent, level, edge, look) {
  const spec = ATLAS_LOOKS[look] || ATLAS_LOOKS.masculine;
  if (level === "tiny") {
    //: The head mark's locks, fills only, then one shading pass over them
    //: all (one path, so the overlaps are painted once).
    const hair = atlasGroup(parent, "atl-crest atl-mane atl-tiny-hair", ATLAS_GEO.hair);
    spec.headPaths.slice().reverse().forEach((lock) => {
      atlasMake("path", { class: edge ? "atl-edge" : `atl-skin atl-lock${lock.mass ? " atl-hair-mass" : ""}`, d: lock.fill }, hair);
    });
    if (!edge) atlasMake("path", { class: "atl-overlay atl-hair-root", d: spec.headPaths.map((l) => l.fill).join("") }, hair);
    return hair;
  }
  const locks = level === "head" ? spec.headPaths : spec.lockPaths;
  const mane = atlasGroup(parent, "atl-crest atl-mane", ATLAS_GEO.hair);
  //: The lower locks first, so the upper ones lie over them; a lock
  //: marked `mass` is the soft body of the hair under all of them, with no
  //: leading edge of its own.
  locks.slice().reverse().forEach((lock) => {
    atlasMake("path", { class: edge ? "atl-edge" : `atl-skin atl-lock${lock.mass ? " atl-hair-mass" : ""}`, d: lock.fill }, mane);
    if (!edge) {
      atlasMake("path", { class: "atl-overlay atl-hair-neb", d: lock.fill }, mane);
      atlasMake("path", { class: "atl-overlay atl-hair-root", d: lock.fill }, mane);
      if (!lock.mass) atlasMake("path", { class: "atl-hair-light", d: lock.light }, mane);
      if (lock.sheen) atlasMake("path", { class: "atl-lock-sheen", d: lock.sheen }, mane);
      //: INBOX 567: the hair behind, a shade deeper than the locks over it.
      if (lock.mass && spec.roundLocks) atlasMake("path", { class: "atl-overlay atl-hair-back", d: lock.fill }, mane);
    }
  });
  if (!edge) {
    //: His specks sit on his short crest (INBOX 1696 gg), hers down her back.
    atlasSpecks(mane, spec.roundLocks ? [[44, 9.6, 0.3], [50, 14, 0.24], [53, 22, 0.3], [49, 30, 0.2], [55, 36, 0.24]] : [[44, 6.4, 0.3], [49, 9.4, 0.24], [38, 4.2, 0.2]], "atl-speck atl-speck-soft");
    //: The feminine look's hair carries a constellation (the reference's
    //: "long flowing hair with constellations"): star points along the
    //: locks, threaded.
    if (spec.hairStars && level !== "head") {
      atlasMake("path", { class: "atl-thread atl-hair-thread", d: spec.hairStars.map(([x, y], i) => `${i ? "L" : "M"}${x} ${y}`).join("") }, mane);
      for (const [cx, cy] of spec.hairStars) atlasMake("circle", { class: "atl-node-dot", cx, cy, r: 0.6 }, mane);
    }
  }
  return mane;
}

//: **The hair's cap** (round 9): the hair drawn over the top of the skull
//: in the locks' own paint, down to a soft hairline, so the hair grows from
//: the scalp and flows back into the mass behind as one shape; shaded
//: deeper at the roots like every lock, with a faint parting where the look
//: has one. Drawn over the head and under the ears, so the ears and wings
//: rise out of it. It replaces round 8's scalp, a cap faded out towards the
//: brow by a mask, which left the crown reading bald; like it, it carries no
//: strands over the forehead (the owner, round 8: "get rid of the feminine
//: fringe").
function atlasHairCap(parent, spec) {
  const g = atlasGroup(parent, "atl-hair-cap");
  atlasMake("path", { class: "atl-skin atl-lock atl-cap-fill", d: spec.cap }, g);
  atlasMake("path", { class: "atl-overlay atl-hair-neb", d: spec.cap }, g);
  atlasMake("path", { class: "atl-overlay atl-hair-root", d: spec.cap }, g);
  //: **The fringe, on the cap** (INBOX 550, 555: "a wierd gap on the
  //: fringe in the top right corner"): drawn in the cap's own group, under
  //: the ears, so the two are one piece of hair that no mood's lift of the
  //: crest (`.atl-crest`) or turn of the head can part. Its shadow on the
  //: brow, set down and to the right; each lock in the cap's paint; the
  //: nebula's tint and the roots' shade over all of them; the highlight in
  //: two bands (broad and soft, then narrow and bright inside it, so the
  //: light falls off across the lock); the flyaways; the star at the
  //: parting.
  if (spec.fringePaths) {
    const under = atlasGroup(g, "atl-fringe-under");
    under.setAttribute("transform", "translate(0.3 0.6)");
    atlasMake("path", { class: "atl-fringe-shadow", d: spec.fringePaths.map((l) => l.under).join("") }, under);
    for (const l of spec.fringePaths) atlasMake("path", { class: "atl-skin atl-lock atl-fringe-lock", d: l.fill }, g);
    const all = spec.fringePaths.map((l) => l.fill).join("");
    atlasMake("path", { class: "atl-overlay atl-hair-neb atl-fringe-neb", d: all }, g);
    atlasMake("path", { class: "atl-overlay atl-hair-root", d: all }, g);
    atlasMake("path", { class: "atl-fringe-sheen", d: spec.fringePaths.map((l) => l.soft).join("") }, g);
    atlasMake("path", { class: "atl-fringe-sheen atl-fringe-sheen-hi", d: spec.fringePaths.map((l) => l.bright).join("") }, g);
    atlasMake("path", { class: "atl-flyaway", d: spec.flyaways }, g);
    if (spec.browStar) {
      const [x, y, k] = spec.browStar;
      atlasMake("circle", { class: "atl-brow-halo", cx: x, cy: y, r: k * 1.8 }, g);
      atlasSpark(g, x, y, k, "atl-glint atl-brow-star");
    }
  }
  return g;
}

//: The cap at icon size: its fill and the fringe's locks, one fill each,
//: so the hairline and the feminine fringe read; no shading, flyaways or star.
function atlasMiniCap(parent, spec) {
  const g = atlasGroup(parent, "atl-hair-cap");
  atlasMake("path", { class: "atl-skin atl-lock atl-cap-fill", d: spec.cap }, g);
  if (spec.fringePaths) atlasMake("path", { class: "atl-skin atl-lock atl-fringe-lock", d: spec.fringePaths.map((l) => l.fill).join("") }, g);
  atlasMake("path", { class: "atl-overlay atl-hair-root", d: spec.fringePaths ? spec.cap + spec.fringePaths.map((l) => l.fill).join("") : spec.cap }, g);
  return g;
}

//: The neck and shoulders under the icon's head: the body's own torso and
//: arms at rest (the look's, tuned), glow edge then skin then the body's
//: rim shade, cropped by the icon's viewBox just under the shoulders. The
//: bust draws the head at 0.76 of the body (`--atl-head-k`); the icon keeps
//: the head whole for its face and widens the body instead, 1.3 about the
//: neck, so it reads as shoulders and not a stalk.
function atlasMiniShoulders(parent, look) {
  const spec = ATLAS_LOOKS[look] || ATLAS_LOOKS.masculine;
  const g = atlasMake("g", { class: "atl-shoulders", transform: "translate(31 36) scale(1.3) translate(-31 -36)" }, parent);
  //: His night-sky tail curls up behind the shoulder, with its star: without it the bust is a pale peg.
  const tail = atlasMake("g", { class: "atl-mini-tail" }, parent);
  atlasMake("path", { class: "atl-edge", d: ATLAS_GEO.miniTail }, tail);
  atlasMake("path", { class: "atl-tail-galaxy", d: ATLAS_GEO.miniTail }, tail);
  atlasSpark(tail, 48.6, 28.6, 3.4, "atl-glint");
  parent.insertBefore(tail, g);
  const torso = spec.torsoNow || ATLAS_TORSO_PATH;
  const arms = (spec.armPaths || ATLAS_LIMBS.arms).map(([, d]) => d).join("");
  for (const cls of ["atl-edge", "atl-skin"]) {
    atlasMake("path", { class: cls, d: arms }, g);
    atlasMake("path", { class: cls, d: torso }, g);
  }
  atlasMake("path", { class: "atl-overlay atl-rim-body", d: torso }, g);
  atlasMake("ellipse", { class: "atl-chest-glow", cx: 31, cy: 42, rx: 3.4, ry: 2.6 }, g);
  return g;
}

function atlasEars(parent, level, edge, look) {
  const spec = ATLAS_LOOKS[look] || ATLAS_LOOKS.masculine;
  const tiny = level === "tiny";
  const out = {};
  for (const side of ["l", "r"]) {
    const m = (d) => (side === "l" ? d : atlasMirror(d));
    const g = atlasGroup(parent, `atl-crest atl-ear atl-ear-${side}`, ATLAS_GEO.ear[side === "l" ? 0 : 1]);
    if (spec.strand && !tiny) atlasMake("path", { class: edge ? "atl-edge" : "atl-skin atl-strand", d: m(spec.strand) }, g);
    if (spec.earGlow && !edge && !tiny) {
      const [cx, cy, rx, ry] = spec.earGlow;
      atlasMake("ellipse", { class: "atl-ear-glow", cx: side === "l" ? cx : 62 - cx, cy, rx, ry }, g);
    }
    atlasMake("path", { class: edge ? "atl-edge" : "atl-skin", d: m(spec.ear) }, g);
    if (!edge) {
      atlasMake("path", { class: "atl-overlay atl-rim-limb", d: m(spec.ear) }, g);
      if (spec.earIn) atlasMake("path", { class: "atl-ear-in", d: m(spec.earIn) }, g);
      if (spec.earFeathers) atlasMake("path", { class: "atl-ear-feather", d: m(spec.earFeathers) }, g);
      if (!tiny) {
        if (!spec.fin) {
          atlasSpecks(g, [[17.4, 6.2, 0.28], [19.6, 9.4, 0.2], [18.2, 4.4, 0.16]].map(([x, y, r]) => [side === "l" ? x : 62 - x, y, r]));
        }
        const [tx, ty] = spec.earTip;
        atlasSpark(g, side === "l" ? tx : 62 - tx, ty, spec.fin ? 0.9 : 1.1, "atl-glint atl-hair-star");
      }
    }
    out[side] = g;
  }
  const wisps = atlasGroup(parent, "atl-crest atl-wisps", ATLAS_GEO.hair);
  //: The feminine look's fringe is drawn with the cap (`atlasHairCap`).
  if (spec.fringePaths) {
    out.wisps = wisps;
    return out;
  }
  for (const d of ATLAS_WISPS) {
    atlasMake("path", { class: edge ? "atl-edge" : "atl-skin", d }, wisps);
    if (!edge && !tiny) atlasMake("path", { class: "atl-overlay atl-hair-neb", d }, wisps);
  }
  out.wisps = wisps;
  return out;
}

//: **The tail**, from the lower back: its root inside the hips, under the
//: body, so it grows out with no seam. `.atl-tail` takes the pose and the
//: mood (lying along a ledge, hanging, curled, lifted, drooping);
//: `.atl-tail-swish` inside it takes the loop (a slow sway at rest, a wag
//: when pleased). A ribbon of cosmic water: the body's blue runs into navy
//: galaxy along it (a gradient along its length), two narrower streams
//: weave inside it, star dots ride it, and the tip is a bright comet glow.
function atlasTail(layer, edge, look) {
  const spec = ATLAS_LOOKS[look] || ATLAS_LOOKS.masculine;
  const tail = atlasGroup(layer, "atl-tail", spec.tailSegsNow ? spec.tailSegsNow[0].slice(0, 2) : ATLAS_GEO.tail);
  const swish = atlasGroup(tail, "atl-tail-swish", spec.tailSegsNow ? spec.tailSegsNow[0].slice(0, 2) : ATLAS_GEO.tail);
  //: Every paint but the skin fades in from the root (`tailroot`, INBOX 601).
  const fade = { mask: `url(#atl-${ATLAS_LOOKS[look] ? look : "masculine"}-tailroot)` };
  if (!edge) atlasMake("path", { class: "atl-tail-glow", d: spec.tailPath, ...fade }, swish);
  atlasMake("path", { class: edge ? "atl-edge" : "atl-skin", d: spec.tailPath, ...(edge ? fade : {}) }, swish);
  if (edge) return tail;
  atlasMake("path", { class: "atl-overlay atl-tail-galaxy", d: spec.tailPath, ...fade }, swish);
  atlasMake("path", { class: "atl-tail-silk", d: spec.silkPath, ...fade }, swish);
  atlasMake("path", { class: "atl-tail-stream", d: spec.streamPath, ...fade }, swish);
  atlasMake("path", { class: "atl-tail-edge", d: spec.tailPath, ...fade }, swish);
  if (spec.tailFilamentPaths) atlasMake("path", { class: "atl-tail-filament", d: spec.tailFilamentPaths, ...fade }, swish);
  const stars = atlasGroup(swish, "atl-tail-core");
  atlasSpecks(stars, spec.tailStarsNow);
  const [tx, ty] = spec.tailTipNow;
  if (spec.tailRound) {
    //: The wings' glow at her tail's fine tip, and one small glint.
    atlasMake("ellipse", { class: "atl-ear-glow atl-tail-tip-glow", cx: tx, cy: ty, rx: 4.2, ry: 3.6 }, stars);
    atlasSpark(stars, tx, ty, 1.4, "atl-glint");
    return tail;
  }
  atlasMake("circle", { class: "atl-tip-glow", cx: tx, cy: ty, r: 8 }, stars);
  atlasMake("circle", { class: "atl-tip-core", cx: tx, cy: ty, r: 2.4 }, stars);
  atlasSpark(stars, tx, ty, 2.4, "atl-glint");
  atlasSpark(stars, tx - 4, ty - 3.4, 1, "atl-glint atl-ring-glint").style.setProperty("--atl-k", "7");
  atlasSpark(stars, tx + 2.6, ty + 3.8, 0.8, "atl-glint atl-ring-glint").style.setProperty("--atl-k", "8");
  return tail;
}

//: **The nebula** (the reference's galaxy band; light and secondary): the
//: ribbon, with its nebula, the clouds
//: clipped to it, a pale stream, a faint lit edge and a few star dots.
//: `part` is the orbit's half (`ATLAS_BAND`): "back" under the whole
//: figure, "front" over the hair and the rings' near halves.
//: On the feminine look the strand's stars are four-point glints, sized
//: from their specks (INBOX 550, "dot sparkles"); the masculine keeps dots.
function atlasBand(layer, id, part = "back", look = "masculine") {
  const band = ATLAS_BAND[part];
  const g = atlasGroup(layer, `atl-band atl-band-${part}`, [31, 52]);
  atlasMake("path", { class: "atl-band-fill", d: band.fill }, g);
  atlasMake("path", { class: "atl-overlay atl-band-neb", d: band.fill }, g);
  const clouds = atlasMake("g", { "clip-path": `url(#${id}-band${part === "front" ? "f" : ""})` }, g);
  for (const [cx, cy, rx, ry, colour] of atlasBandSplit(ATLAS_BAND_CLOUDS, part)) atlasMake("ellipse", { class: `atl-band-cloud atl-band-cloud-${colour}`, cx, cy, rx, ry }, clouds);
  atlasMake("path", { class: "atl-band-stream", d: band.stream }, g);
  atlasMake("path", { class: "atl-band-edge atl-band-edge-soft", d: band.edge }, g);
  //: **The strand's last stars (past 404 degrees) are not drawn on the feminine
  //: look** (INBOX 1576, the owner: stars "permanently stuck to the end of the
  //: feminine atlas ... should instead become a movement or animation or
  //: behaviour"): they sat at the swirl's loose end by her left hand. She casts
  //: her own now, from that hand (`atlasMicroCast`, atlas-micro.js).
  if (look === "feminine") for (const [x, y, r] of atlasBandSplit(ATLAS_BAND_STARS.filter(([deg]) => deg < 404), part)) atlasSpark(g, atlasFix(x), atlasFix(y), atlasFix(r * 2.6), "atl-band-glint");
  else atlasSpecks(g, atlasBandSplit(ATLAS_BAND_STARS, part));
  return g;
}

// --- the companion's props, in Atlas's own language ---------------------------
//: The companion shows a prop slot (`.nmp-*`, the character interface in
//: avatars.js) while something is going on around it. Atlas answers each
//: in its own materials, light and notes: glowing cups for music (its
//: glints pulse to the beat, in the CSS), a crescent moon hung on its ear
//: at night, half-moon lenses of light for a long read, a bell of light
//: for a reminder, one of its own stars held up as a lantern, offline a
//: snapped link between two notes (and, in the CSS, the whole figure
//: goes dark navy with its constellation faint), and a translucent bubble
//: round it when it is startled. Drawn for the companion's figure only,
//: hidden until asked.
function atlasHeadProps(sway, ears, look) {
  const spec = ATLAS_LOOKS[look] || ATLAS_LOOKS.masculine;
  const phones = atlasGroup(sway, "nmp nmp-headphones");
  atlasMake("path", { class: "atl-prop-band", d: "M18.6 26C17 9.4 45 9.4 43.4 26" }, phones);
  for (const x of [18.8, 43.2]) {
    atlasMake("rect", { class: "atl-prop-cup", x: x - 2.8, y: 21, width: 5.6, height: 10.4, rx: 2.8 }, phones);
    atlasMake("circle", { class: "atl-prop-cup-glow", cx: x, cy: 26.2, r: 1.3 }, phones);
  }
  const note = atlasGroup(phones, "atl-prop-note", [9, 14]);
  atlasMake("path", { class: "atl-prop-note-ink", d: "M9.6 15.6V8.4L14 7.2V14.4" }, note);
  for (const [x, y] of [[8.2, 15.8], [12.6, 14.6]]) atlasMake("ellipse", { class: "atl-prop-note-head", cx: x, cy: y, rx: 1.6, ry: 1.2 }, note);
  const moon = atlasGroup(ears.r, "nmp nmp-nightcap");
  const [mx, my] = [62 - spec.earTip[0] + 3, spec.earTip[1] + 3];
  atlasMake("circle", { class: "atl-prop-moon-glow", cx: mx, cy: my, r: 5.5 }, moon);
  atlasMake("path", { class: "atl-prop-moon", d: `M${mx - 0.8} ${my - 4.6}A4.6 4.6 0 1 0 ${mx + 4} ${my + 2.6}A3.7 3.7 0 1 1 ${mx - 0.8} ${my - 4.6}Z` }, moon);
  atlasSpark(moon, mx - 5.6, my - 0.8, 1.2, "atl-sparkle");
  const glasses = atlasGroup(sway, "nmp nmp-glasses");
  for (const [cx, cy] of ATLAS_GEO.eyes) {
    atlasMake("path", { class: "atl-prop-lens", d: `M${cx - 5.6} ${cy + 0.2}Q${cx} ${cy + 7} ${cx + 5.6} ${cy + 0.2}Z` }, glasses);
  }
  atlasMake("path", { class: "atl-prop-rim", d: `M${ATLAS_GEO.eyes[0][0] + 5.6} ${ATLAS_GEO.eyes[0][1] + 0.2}Q31 ${ATLAS_GEO.eyes[0][1] - 1.2} ${ATLAS_GEO.eyes[1][0] - 5.6} ${ATLAS_GEO.eyes[1][1] + 0.2}` }, glasses);
}

//: Reading (the sprite grid's `reading` cell): an open book of light held
//: in both hands at the chest (the arms turn in, the CSS), its pages lit
//: from inside with a small constellation on them. Drawn last, over the
//: body and arms, not under the figure: a book read from below its feet
//: made no sense (K14). The CSS shows it while a long answer is read.
function atlasBookProp(layer) {
  const book = atlasGroup(layer, "nmp nmp-book");
  atlasMake("ellipse", { class: "atl-prop-moon-glow", cx: 31, cy: 56.7, rx: 12, ry: 5 }, book);
  const pageL = "M31 53.4C27.5 52 23.5 52.3 19.8 53.9C19.6 55.9 19.7 57.9 20 59.8C23.5 58.2 27.5 58 31 59.3Z";
  const pageR = "M31 53.4C34.5 52 38.5 52.3 42.2 53.9C42.4 55.9 42.3 57.9 42 59.8C38.5 58.2 34.5 58 31 59.3Z";
  for (const d of [pageL, pageR]) atlasMake("path", { class: "atl-prop-page", d }, book);
  atlasMake("path", { class: "atl-prop-page-edge", d: "M20 59.8C23.5 58.2 27.5 58 31 59.3C34.5 58 38.5 58.2 42 59.8" }, book);
  atlasMake("path", { class: "atl-thread", d: "M22.5 55.9L25 54.8L27 56.4L29.3 55M33 55L35.5 56.2L37.8 54.6L40 56" }, book);
  for (const [x, y] of [[22.5, 55.9], [25, 54.8], [27, 56.4], [29.3, 55], [33, 55], [35.5, 56.2], [37.8, 54.6], [40, 56]]) {
    atlasMake("circle", { class: "atl-node-dot", cx: x, cy: y, r: 0.4 }, book);
  }
  return book;
}

//: Juggling (the grid's `Juggling Stars` cell): three stars on an arc over
//: the raised hands, drawn over the head so the arc passes in front of
//: the ears; the CSS shows them and, with motion on, sends them round.
function atlasStarsProp(parent) {
  const stars = atlasGroup(parent, "nmp nmp-stars");
  atlasMake("path", { class: "atl-thread atl-juggle-arc", d: "M10 17Q31 -9 52 17" }, stars);
  [[10, 17, 2], [31, 4, 2.4], [52, 17, 2]].forEach(([x, y, r], k) => {
    const star = atlasGroup(stars, `atl-juggle atl-juggle-${k}`, [31, 17]);
    atlasMake("circle", { class: "atl-prop-moon-glow", cx: x, cy: y, r: r * 2.2 }, star);
    atlasSpark(star, x, y, r, "atl-juggle-star");
  });
  return stars;
}

//: Sitting (the grid's `Sit` cell): the strand coils under the figure and
//: Atlas sits inside it. One turn of the ribbon round the hips, drawn as a
//: stem along an ellipse whose width swells and thins twice on the way
//: round, so the coil turns edge-on at its sides; the same paint as the
//: strand. The companion's `data-pose="sit"` shows it.
function atlasCoilProp(layer) {
  const coil = atlasGroup(layer, "nmp nmp-coil");
  const k = 0.5523;
  const [cx, cy, rx, ry] = [31, 72, 27, 7.5];
  const segs = [
    [cx, cy + ry, cx - rx * k, cy + ry, cx - rx, cy + ry * k, cx - rx, cy],
    [cx - rx, cy, cx - rx, cy - ry * k, cx - rx * k, cy - ry, cx, cy - ry],
    [cx, cy - ry, cx + rx * k, cy - ry, cx + rx, cy - ry * k, cx + rx, cy],
    [cx + rx, cy, cx + rx, cy + ry * k, cx + rx * k, cy + ry, cx, cy + ry],
  ];
  const width = (t) => 2.2 + 4.2 * Math.abs(Math.sin(Math.PI * 2 * t + 0.5));
  const d = atlasStem(segs, width, { samples: 8, cap: false });
  atlasMake("path", { class: "atl-band-glow", d }, coil);
  atlasMake("path", { class: "atl-band-fill", d }, coil);
  atlasMake("path", { class: "atl-overlay atl-band-neb", d }, coil);
  atlasMake("path", { class: "atl-band-stream", d: atlasStem(segs, (t) => width(t) * 0.3, { samples: 8, cap: false, shift: (t) => width(t) * 0.24 * Math.sin(Math.PI * 3 * t) }) }, coil);
  atlasMake("path", { class: "atl-band-edge", d: atlasStemEdge(segs, width, 8) }, coil);
  atlasSpecks(coil, [[8, 74, 0.45], [20, 78.6, 0.35], [44, 78, 0.5], [54, 72, 0.35], [36, 65.6, 0.3]]);
  return coil;
}

//: **Its seats are its own, sat on** (INBOX 1589, the owner: "it still looks
//: like it is standing up", "it doesnt even look like it is sitting in the
//: chair"). The companion's generic chair and beanbag were a 38-unit chair and
//: a flat dome behind a figure that stood on: Atlas now has a chair and a
//: beanbag in its own paint, behind the body, drawn where the act's lowering
//: of the whole figure (the CSS: 6 and 12px) puts the seat under its hips
//: (59 in the figure's units), and the CSS folds its lower body onto it. A
//: property, not a global (`tests/test_global_scope_ratchet.py`).
atlasCoilProp.seats = function (layer) {
  const chair = atlasGroup(layer, "nmp nmp-chair");
  atlasMake("path", { class: "atl-prop-seat", d: "M12 59V40Q12 35 17 35H45Q50 35 50 40V59Z" }, chair);
  for (const x of [12.5, 46.5]) atlasMake("rect", { class: "atl-prop-seat", x, y: 62, width: 3, height: 22, rx: 1.2 }, chair);
  atlasMake("rect", { class: "atl-prop-seat atl-prop-seat-top", x: 10, y: 57, width: 42, height: 6.5, rx: 2 }, chair);
  for (const [x, y] of [[15, 41], [47.4, 45.6], [15.6, 51.4]]) atlasMake("circle", { class: "atl-node-dot", cx: x, cy: y, r: 0.6 }, chair);
  const bag = atlasGroup(layer, "nmp nmp-beanbag");
  atlasMake("path", { class: "atl-prop-bag", d: "M8 80C0 74 1 57 9 51C14 47 20 50 23 56Q31 61 39 56C42 50 48 47 53 51C61 57 62 74 54 80Z" }, bag);
  atlasMake("ellipse", { class: "atl-prop-bag-sheen", cx: 12.5, cy: 58, rx: 3.6, ry: 2, transform: "rotate(-40 12.5 58)" }, bag);
  atlasMake("path", { class: "atl-prop-page-edge", d: "M14 74Q31 79.5 48 74" }, bag);
  return [chair, bag];
};

//: The starry map (the grid's `Starry Map` cell): a folded panel of night
//: sky with two constellations on it. **Held open in front, read** (INBOX
//: 1589, the owner: "the read a map is like behind half atlas's body and it
//: doesnt even look at the map"): it was a 30 by 38 panel drawn behind the
//: body at its right, the arm turned onto it. Now it is drawn over the body
//: (the front layer, with the book), 23 by 14 at the belly, its lower
//: corners at the hands (the CSS turns each arm 13 degrees out to them), and
//: the eyes and the head go down to it.
function atlasMapProp(layer) {
  const map = atlasGroup(layer, "nmp nmp-map");
  atlasMake("ellipse", { class: "atl-prop-moon-glow", cx: 31, cy: 55, rx: 14, ry: 9 }, map);
  atlasMake("path", { class: "atl-prop-map", d: "M20.6 49.4Q20.8 48.2 22 48.2L40 48.2Q41.2 48.2 41.4 49.4L42.8 60.4Q43 61.8 41.6 61.8L20.4 61.8Q19 61.8 19.2 60.4Z" }, map);
  atlasMake("path", { class: "atl-prop-page-edge", d: "M31 48.6V61.4" }, map);
  atlasMake("path", { class: "atl-thread", d: "M22.8 57.6L25.8 52.4L29 55.6M33 53.2L36.2 58.2L39.4 52.6" }, map);
  for (const [x, y] of [[22.8, 57.6], [25.8, 52.4], [29, 55.6], [33, 53.2], [36.2, 58.2], [39.4, 52.6]]) atlasMake("circle", { class: "atl-node-dot", cx: x, cy: y, r: 0.5 }, map);
  return map;
}
