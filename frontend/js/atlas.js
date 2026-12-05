// atlas.js: Atlas, the assistant's own character. Loaded straight after
// avatars.js, whose `registerCharacter` it answers through; every other file
// reaches it by the old names (`atlasMark`, `setAtlasMood`,
// `atlasRestingMood`), so no call site changed when it moved here.
//
//: **The design note.** Atlas is a small celestial spirit built from two of
//: the owner's reference sheets, by their decision: the "conceptual art"
//: pose grid for the head's features (the flame ear tufts, the face, the
//: chest constellation, the comet tail, the nebula strand, the orbit rings
//: with their planets, the states) and the ghostly "base concept" sheet
//: for the head's oval, the lower body and the limbs (a torso that flows
//: as one outline into soft tendril legs with no feet, tendril arms, the
//: glossy head highlight, the bright chest star) and its "comet drifter"
//: for the mane. The owner's verdicts on the drafts before this one are
//: the rules: "cool and aura", "cute but not fat baby cute", "like a
//: pokemon or Rimuru", "the arms and legs aren't properly attached", "a
//: space onion", "too alien like", "too rigid ... no smooth organic flow",
//: "lego hands", "wizard cap", "very purple and a lot of the blue is
//: missing", "it doesn't need to be a large round head".
//:
//: - **Proportions** (the companion's 64 by 92 box, one unit is one px at
//:   the companion's size). The head is a soft oval a little taller than
//:   wide, 27 by 30, from 8 to 38.4: a third of the height. No neck: it
//:   sits straight on the body. The body is small and soft, 25 wide at the
//:   belly, narrowing at the waist to 73; the main look's legs run from
//:   inside the hips to the soles' line at 90, and the feminine look has
//:   none, only a skirt of ribbons from the waist (round 6); the arms are
//:   18 long from a shoulder inside the chest, just under the chin. The eyes are 10 wide, 37% of the head,
//:   13 apart, set 63% down the head; the mouth 90% down.
//: - **One silhouette, all curves** (the owner: "no smooth organic flow or
//:   shape ... all too rigid"). Every shape is cubic Beziers with matching
//:   tangents at the joins, no straight segments and no corners. Every
//:   limb, lock, wisp and the tail is a tapered stem generated from a
//:   centreline (`atlasStem`): thick where it grows out of the body, fine
//:   and soft at the tip, its root well inside the body. All outlines are
//:   drawn first as one layer (`atl-edges`) and every fill on top
//:   (`atl-fills`), so where parts overlap the fills close the seams and
//:   the figure has one outer contour; the "outline" is a soft, wide
//:   glow in the sky-blue light colour at low opacity (the owner: "not
//:   organic and more like a doll or puppet"), a subsurface light round
//:   the whole silhouette rather than a drawn line, so the gradients do
//:   the modelling; only the tiny icon keeps a real line. Each limb is in both layers
//:   under the same companion class, so a pose turns outline and fill
//:   together about a joint inside the body.
//: - **The ears, the wisps and the mane.** Two soft flame tufts, one each
//:   side of the crown, that sweep up and out with two small tongues
//:   flicked along the outer edge, an inner ear of galaxy and a star at
//:   the tip (the feminine ones longer, with a wisp trailing down beside
//:   the cheek); a small tuft of three wisps on the crown between them;
//:   and behind them a mane that starts as wide as the crown and streams
//:   back and down in layered, overlapping locks, each broad at the root
//:   and tapering to a soft point along a long S, never straight and
//:   never upward, translucent with speckle stars and a lighter leading
//:   edge (three locks for the masculine look, five longer ones flowing
//:   further down for the feminine).
//: - **The tail.** From the lower back, a flame: it thickens then tapers
//:   along an S, with small tongues flicked off its edge, the body's blue
//:   running into navy galaxy with star dots along it and a bright white
//:   comet glow at the tip. The feminine tail runs longer with a second
//:   curve. It is the companion's tail too: it lies along a ledge when
//:   Atlas sits, hangs when it hangs, curls when it sleeps and wags when
//:   it is pleased. Since INBOX 601 its root is inside the lower body and
//:   it is widest where it leaves, in the body's colour, deepening into the
//:   galaxy along its length; in the layered figure it bends along its
//:   whole length by what it is doing (`atlasTailFrame`).
//: - **The signature.** A faded constellation inside the chest and belly:
//:   a few small dim stars joined by hairlines, each in a soft glow, the
//:   heart among them only a little brighter (round 6: "they should be
//:   faded constelations"; the four-point star is gone). Three thin
//:   concentric rings of light orbit the head at cheek level, tilted,
//:   passing behind the head and in front of the chin, with a tiny planet
//:   or star glint on each. And the nebula: one ribbon of deep navy with
//:   violet and pink clouds and star dots that sweeps behind the body from
//:   the upper right and curls round under it, in a haze of soft clouds,
//:   all of it behind the figure, light and secondary (round 6; it used to
//:   cross once in front of the legs). Restraint: nothing else.
//: - **Material.** Soft and painterly: one radial gradient in the drawing's
//:   own space (a sky-blue-white core at the forehead through periwinkle
//:   to a blue-violet shade and deep blue at the far rim) fills head,
//:   mane, body and limbs alike, so the light falls on the whole figure at
//:   once; a lighter belly, as if lit from inside; a rim shade per part (a
//:   radial gradient, clear in the middle and violet at the edge, so each
//:   part rounds off); a glossy specular on the head's upper left and a
//:   smaller one on the body (white through a radial fade); a few specks
//:   inside; a subtle aura. No filters anywhere: every glow is a radial
//:   gradient.
//: - **Palette, sampled** (k-means over the reference sheets' regions,
//:   `scratchpad/palette.py`; the owner: "they are very purple and a lot of
//:   the blue is missing"). The body is blue: a sky-blue-white core
//:   (#c8e1f7, the forehead's largest cluster), periwinkle (#a3bbea, the
//:   torso's), blue-violet shade (#7d91cf) and deep blue at the far side
//:   (#505aac, the legs'). Violet only where the references have it: the
//:   ear and hair tips (#413b94, the hero's crest) and the lilac nebula
//:   (#b098d6). Navy for the eyes (#081241) and the galaxy (#1c235a);
//:   white-blue for highlights and starlight (#e7f6fd). Fixed in the CSS;
//:   the live `--accent` tints only the aura, the rings' glow and the
//:   iris's foot, never the body.
//: - **Face.** Big rounded eyes, the iris deep navy-violet filling nearly
//:   the whole eye and lightening toward its foot, centred by default, two
//:   catchlights always at the upper left and one tiny sparkle; a fine
//:   lash line; soft lower lids; faint brows; a small closed smile at rest
//:   (open only pleased or laughing); soft cheeks with blush. Fifteen
//:   moods, each a combination of all of these plus head tilt, body
//:   squash, ear, hair, tail and ring lift and star brightness and one
//:   small extra (sparkles, hearts, a thought, a tear). The combinations
//:   are CSS (`[data-atlas-mood]` in 05-sidebars-themes.css); this file draws
//:   the parts and says which mood.
//: - **Life.** Breathing squash and stretch from the feet, blinks with an
//:   occasional double blink, the tail swaying (wagging when pleased) with
//:   its starlight glinting, the tendril tips drifting, dust drifting round
//:   the rings, a slow head sway and the glow pulsing. All of it is CSS
//:   transform and opacity on this one SVG, runs only while the mark is on
//:   screen and motion is on, slows under reduced motion and stops under
//:   Avatar animation Off. The companion's figure (INBOX 540, 554, 564,
//:   575) adds a rig: jointed arms eased on springs between the poses the
//:   CSS names (`atlasRig`), a lid that sweeps down for a blink
//:   (`atlasBlink`), the lower body's pose for what it is doing
//:   (`ATLAS_LOWER_STATES`), the hair on a layer that trails the sway and a
//:   wave down her tail.
//: - **Sizes.** `full` (a figure with margins, 96px and up: the welcome,
//:   the large view), `figure` (the companion's 64 by 92 box, parts named
//:   for the companion's behaviours), `head` (the head, its ears and a
//:   shorter cut of the mane, 28 to 95px: the dashboard mark, chat heads,
//:   persona rows) and `tiny` (under 28px: a miniature bust, the head
//:   mark's hair, ears and eyes over the shoulders, no overlays, lids,
//:   brows or motion; INBOX 650).


//: The gradients, per drawing (ids are per drawing, so two on a page never
//: share one): the skin in the drawing's own space, so mane, head, arms
//: and body are one continuous surface; the lighter belly; the rim shades;
//: the specular; the iris; the constellation's glow; the tail's galaxy;
//: the inner ears; the strand's nebula; each eye's clip; and the rings'
//: front halves.
//: The wave's three masks (`tailWave`), drawn from the tail itself, each a
//: run of it widened past its glow: `tailhard`, the root half to just past
//: the joint's zone (its skin); `tailsoft`, the root half fading out across
//: the zone (its other paints); `tailtip`, the tip half fading in across
//: it, with its glow at the end. The fades are eight slices of the zone,
//: each a step lighter or darker, a hair overlapped so no seam shows.
function atlasTailMasks(defs, id, spec) {
  const segs = spec.tailSegsNow;
  const [z0, z1] = spec.tailWave.zone;
  const run = (a, b, extra = 3.6) => {
    const { segs: cut, at } = atlasSegsCut(segs, a, b);
    return atlasStem(cut, (t) => spec.tailWidth(at(t)) + extra, { samples: 6, cap: false });
  };
  const mask = (name) => atlasMake("mask", { id: `${id}-${name}`, maskUnits: "userSpaceOnUse", x: -30, y: -30, width: 124, height: 150 }, defs);
  atlasMake("path", { d: run(0, Math.min(1, z1 + 0.03)), fill: "white" }, mask("tailhard"));
  const soft = mask("tailsoft");
  const tip = mask("tailtip");
  atlasMake("path", { d: run(0, z0 + 0.004), fill: "white" }, soft);
  atlasMake("path", { d: run(z1 - 0.004, 1, 3.6), fill: "white" }, tip);
  const [tx, ty] = segs.at(-1).slice(6, 8);
  atlasMake("circle", { cx: tx, cy: ty, r: 5, fill: "white" }, tip);
  const n = 8;
  for (let i = 0; i < n; i += 1) {
    const a = z0 + ((z1 - z0) * i) / n;
    const b = z0 + ((z1 - z0) * (i + 1)) / n;
    const k = (i + 0.5) / n;
    atlasMake("path", { d: run(Math.max(0, a - 0.0015), Math.min(1, b + 0.0015)), fill: "white", "fill-opacity": atlasFix(1 - k) }, soft);
    atlasMake("path", { d: run(Math.max(0, a - 0.0015), Math.min(1, b + 0.0015)), fill: "white", "fill-opacity": atlasFix(k) }, tip);
  }
}

//: **Shared defs** (round 4, the companion's cost): the gradients and
//: clips are drawn once per look into a hidden `<svg class="atl-defs">`
//: at the end of the body, and every drawing refers to them by id
//: (`atl-<look>-<name>`), which cuts 74 nodes from each drawing. A
//: gradient's colours resolve where it lives, so there is one set per
//: look (the feminine palette differs), the set carries the look's data
//: attribute, and the lab's tuned colours are set on the sets as well as
//: on each drawing (`atlasRetune`). The pages that copy a drawing's
//: markup elsewhere (the sheet scripts) copy the sets with it.
function atlasDefs(svg, look) {
  const id = `atl-${look}`;
  let host = document.getElementById(`${id}-defs`);
  if (!host) {
    host = atlasMake("svg", { id: `${id}-defs`, class: "nm-atlas atl-defs", width: 0, height: 0, "aria-hidden": "true", focusable: "false" });
    host.dataset.atlasLook = look;
    atlasBuildDefs(host, id);
    (document.body || document.documentElement).appendChild(host);
  }
  //: The paints name their gradients through custom properties, so the CSS
  //: can say "skin" without knowing the look.
  for (const name of ATLAS_DEF_NAMES) svg.style.setProperty(`--atl-${name}`, `url(#${id}-${name})`);
  return id;
}

const ATLAS_DEF_NAMES = ["skin", "belly", "rimh", "rimb", "riml", "sheen", "aura", "core", "iris", "galaxy", "hneb", "earin", "bneb", "bandg", "cloudp", "cloudb", "tip", "skirt", "flow", "chestglow", "chestshade", "hroot"];

//: Her wisps' paints and the masks that fade each out about its ends (`atlasBuildDefs`).
function atlasWispMasks(defs, id, lookSpec, stops) {
  const ends = atlasMake("radialGradient", { id: `${id}-wispendg` }, defs);
  stops(ends, [[0, "atl-st-ink"], [0.3, "atl-st-ink-mid"], [1, "atl-st-ink-0"]]);
  const masks = ["wispends", "wispfront"].map((name) => {
    const mask = atlasMake("mask", { id: `${id}-${name}`, maskUnits: "userSpaceOnUse", x: -30, y: -30, width: 124, height: 150 }, defs);
    atlasMake("rect", { x: -30, y: -30, width: 124, height: 150, fill: "white" }, mask);
    return mask;
  });
  lookSpec.wisps.forEach(({ seg, back = [] }, i) => {
    const [x0, y0] = seg[0];
    const [x1, y1] = seg.at(-1).slice(6, 8);
    const grad = atlasMake("linearGradient", { id: `${id}-wisp${i}`, gradientUnits: "userSpaceOnUse", x1: x0, y1: y0, x2: x1, y2: y1 }, defs);
    stops(grad, [[0, "atl-st-wisp0"], [0.5, "atl-st-wisp1"], [1, "atl-st-wisp2"]]);
    let len = 0;
    for (let t = 0.02; t <= 1; t += 0.02) len += Math.hypot(...[0, 1].map((k) => atlasSegsAt(seg, t)[k] - atlasSegsAt(seg, t - 0.02)[k]));
    const r = atlasFix(Math.min(6, len / 3));
    for (const mask of masks) for (const [cx, cy] of [[x0, y0], [x1, y1]]) atlasMake("circle", { cx, cy, r, fill: `url(#${id}-wispendg)` }, mask);
    //: Where a front run turns behind the body, it fades out over 2.6.
    for (const t of back.flat().filter((t) => t > 0 && t < 1)) {
      const [cx, cy] = atlasSegsAt(seg, t).map(atlasFix);
      atlasMake("circle", { cx, cy, r: 2.6, fill: `url(#${id}-wispendg)` }, masks[1]);
    }
  });
}

//: The tail's root fade and the masks at its join with the body (`atlasBuildDefs`).
function atlasTailJoinMasks(defs, id, look, stops) {
  const [rx, ry] = look.tailSegsNow[0];
  const rootFade = atlasMake("radialGradient", { id: `${id}-tailrootg`, gradientUnits: "userSpaceOnUse", cx: rx, cy: ry, r: 15 }, defs);
  stops(rootFade, [[0.4, "atl-st-white-0"], [0.95, "atl-st-white"]]);
  const root = atlasMake("mask", { id: `${id}-tailroot`, maskUnits: "userSpaceOnUse", x: -30, y: -30, width: 124, height: 150 }, defs);
  atlasMake("rect", { x: -30, y: -30, width: 124, height: 150, fill: `url(#${id}-tailrootg)` }, root);
  const [jx, jy, jr] = look.tailJoin;
  const holeFade = atlasMake("radialGradient", { id: `${id}-tailjoing`, gradientUnits: "userSpaceOnUse", cx: jx, cy: jy, r: jr }, defs);
  stops(holeFade, [[0.35, "atl-st-white-0"], [1, "atl-st-white"]]);
  const hole = atlasMake("mask", { id: `${id}-tailjoin`, maskUnits: "userSpaceOnUse", x: -30, y: -30, width: 124, height: 150 }, defs);
  atlasMake("rect", { x: -30, y: -30, width: 124, height: 150, fill: `url(#${id}-tailjoing)` }, hole);
  const cap = atlasMake("mask", { id: `${id}-tailcap`, maskUnits: "userSpaceOnUse", x: -30, y: -30, width: 124, height: 150 }, defs);
  atlasMake("ellipse", { cx: jx, cy: jy, rx: jr * 0.8, ry: jr * 0.8, fill: `url(#${id}-shoulderg)` }, cap);
}

function atlasBuildDefs(svg, id) {
  const defs = atlasMake("defs", {}, svg);
  const stops = (grad, list) => {
    for (const [offset, cls] of list) atlasMake("stop", { offset, class: cls }, grad);
  };
  const skin = atlasMake("radialGradient", { id: `${id}-skin`, gradientUnits: "userSpaceOnUse", cx: 26, cy: 16, r: 74, fx: 25, fy: 13 }, defs);
  stops(skin, [[0, "atl-st-hi"], [0.16, "atl-st-lt"], [0.42, "atl-st-md"], [0.78, "atl-st-dp"], [1, "atl-st-rim"]]);
  //: Round 7: the belly's light and the body's rim shade are shaped so
  //: that neither reaches the torso's hem, where the legs leave it: the
  //: light is higher and smaller (it was at 56, radius 14, and lit the hem
  //: paler than the legs under it), the shade an upright ellipse (radius
  //: 12.5 across, twice that down), so it rounds the flanks and leaves the
  //: hips the skin's own colour, the same as the legs' tops. The seam where
  //: the egg of the body sat on two tubes was that difference in colour.
  const belly = atlasMake("radialGradient", { id: `${id}-belly`, gradientUnits: "userSpaceOnUse", cx: 30, cy: 51, r: 12 }, defs);
  stops(belly, [[0, "atl-st-white-mid"], [1, "atl-st-white-0"]]);
  //: Rim shades: clear in the middle, violet at the edge. The head's and
  //: the body's are in the drawing's space (their light is where the
  //: specular is); a limb's is in its own box, centred toward its root so
  //: the joint stays clear and the tip rounds off.
  const rimHead = atlasMake("radialGradient", { id: `${id}-rimh`, gradientUnits: "userSpaceOnUse", cx: 27.5, cy: 19, r: 20 }, defs);
  stops(rimHead, [[0.62, "atl-st-clear"], [1, "atl-st-shade"]]);
  //: **One shade for the body and the limbs** (round 7, the owner: "less
  //: obviously built from separate shapes"). Each limb had its own rim, in
  //: its own box, and the body another about its middle, so where a limb
  //: overlapped the body the two shades differed and drew the join: the
  //: egg of the torso sat on two tubes with a tube at each shoulder. Now
  //: the body and every limb take the same shade, in the drawing's space:
  //: an upright ellipse about the belly (15 across, 2.6 times that down),
  //: clear in the middle and deepening toward the hands and the feet, so a
  //: point has one colour whichever part it belongs to and only the
  //: outline of the whole figure shows.
  //: (The ears and the thinking hand keep a rim of their own, `riml`.)
  const rimBody = atlasMake("radialGradient", { id: `${id}-rimb`, gradientUnits: "userSpaceOnUse", cx: 30.5, cy: 50, r: 15, gradientTransform: "translate(30.5 50) scale(1 2.6) translate(-30.5 -50)" }, defs);
  stops(rimBody, [[0.4, "atl-st-clear"], [1, "atl-st-shade"]]);
  const rimLimb = atlasMake("radialGradient", { id: `${id}-riml`, cx: 0.5, cy: 0.15, r: 0.95 }, defs);
  stops(rimLimb, [[0.55, "atl-st-clear"], [1, "atl-st-shade"]]);
  const sheen = atlasMake("radialGradient", { id: `${id}-sheen` }, defs);
  stops(sheen, [[0, "atl-st-white"], [0.55, "atl-st-white-mid"], [1, "atl-st-white-0"]]);
  const aura = atlasMake("radialGradient", { id: `${id}-aura` }, defs);
  stops(aura, [[0, "atl-st-aura0"], [0.5, "atl-st-aura1"], [1, "atl-st-aura2"]]);
  const core = atlasMake("radialGradient", { id: `${id}-core` }, defs);
  stops(core, [[0, "atl-st-core0"], [1, "atl-st-core1"]]);
  const iris = atlasMake("linearGradient", { id: `${id}-iris`, x1: 0, y1: 0, x2: 0, y2: 1 }, defs);
  stops(iris, [[0, "atl-st-iris0"], [0.7, "atl-st-iris1"], [1, "atl-st-iris2"]]);
  //: The tail: the body's blue into navy galaxy along its length, with a
  //: lilac nebula on the way, and white starlight at its tip.
  const galaxy = atlasMake("radialGradient", { id: `${id}-galaxy`, gradientUnits: "userSpaceOnUse", cx: 36, cy: 64, r: 40 }, defs);
  stops(galaxy, [[0.12, "atl-st-galaxy0"], [0.5, "atl-st-galaxy1"], [0.8, "atl-st-galaxy2"], [1, "atl-st-galaxy3"]]);
  //: The inner ears and the mane's ends: navy through violet to lilac.
  const hairNeb = atlasMake("radialGradient", { id: `${id}-hneb`, cx: 0.7, cy: 0.1, r: 0.9 }, defs);
  stops(hairNeb, [[0, "atl-st-neb20"], [0.5, "atl-st-neb0"], [1, "atl-st-neb1"]]);
  const earIn = atlasMake("linearGradient", { id: `${id}-earin`, x1: 0, y1: 0, x2: 0.4, y2: 1 }, defs);
  stops(earIn, [[0, "atl-st-navy"], [0.55, "atl-st-neb20"], [1, "atl-st-neb0"]]);
  //: The nebula strand: pink and violet clouds along the band.
  const bandNeb = atlasMake("radialGradient", { id: `${id}-bneb`, gradientUnits: "userSpaceOnUse", cx: 28, cy: 50, r: 34 }, defs);
  stops(bandNeb, [[0, "atl-st-neb0"], [0.5, "atl-st-neb20"], [1, "atl-st-neb1"]]);
  //: The strand's own run: indigo to violet and back up its orbit, from
  //: the feet to above the crown (round 9, where it ran from the upper
  //: right to the lower left). The top fades in from nothing
  //: (`band-fade`) through violet, so the ribbon's upper tip reads as
  //: nebula thinning out, not a dark whip over the hair.
  const bandRun = atlasMake("linearGradient", { id: `${id}-bandg`, gradientUnits: "userSpaceOnUse", x1: 31, y1: -11, x2: 31, y2: 99 }, defs);
  stops(bandRun, [[0, "atl-st-band-fade"], [0.1, "atl-st-band1"], [0.3, "atl-st-band0"], [0.52, "atl-st-band1"], [0.74, "atl-st-band0"], [1, "atl-st-band2"]]);
  for (const [name, cls] of [["cloudp", "atl-st-cloud-pink"], ["cloudb", "atl-st-cloud-blue"]]) {
    const cloud = atlasMake("radialGradient", { id: `${id}-${name}` }, defs);
    stops(cloud, [[0, cls], [1, "atl-st-clear"]]);
  }
  //: The skirt (the feminine look, round 6): the skin's light at the
  //: waist, fading to nothing by the hem, so the ribbons end in wisps.
  //: The feminine chest's light (round 9, `chestLight`): a glow lit from
  //: above and a shade, each fading to nothing at its rim, so neither has
  //: an edge to read as a line.
  //: The hair's roots (round 9, `atl-hair-root`): deeper at the scalp,
  //: gone by the ends, in the drawing's space, so every lock shades as one
  //: mass growing from the head.
  const hairRoot = atlasMake("radialGradient", { id: `${id}-hroot`, gradientUnits: "userSpaceOnUse", cx: 31, cy: 16, r: 30 }, defs);
  stops(hairRoot, [[0, "atl-st-hroot"], [0.35, "atl-st-hroot-mid"], [1, "atl-st-clear"]]);
  const chestGlow = atlasMake("radialGradient", { id: `${id}-chestglow`, cx: 0.45, cy: 0.35, r: 0.6 }, defs);
  stops(chestGlow, [[0, "atl-st-chest-glow"], [1, "atl-st-chest-clear"]]);
  const chestShade = atlasMake("radialGradient", { id: `${id}-chestshade`, cx: 0.5, cy: 0.4, r: 0.6 }, defs);
  stops(chestShade, [[0, "atl-st-chest-shade"], [1, "atl-st-clear"]]);
  //: The masculine trail fades over a longer run (to 108, not 96), so the
  //: main wisp's curled tip at 98 still shows rather than vanishing a few
  //: units before its end (INBOX 435 (3)).
  const skirt = atlasMake("linearGradient", { id: `${id}-skirt`, gradientUnits: "userSpaceOnUse", x1: 0, y1: 52, x2: 0, y2: id.endsWith("masculine") ? 108 : 96 }, defs);
  stops(skirt, [[0, "atl-st-skirt0"], [0.45, "atl-st-skirt1"], [1, "atl-st-skirt2"]]);
  //: The feminine tail (INBOX 535): her skin's light at the hips,
  //: deepening through lilac to the nebula's violet toward its point.
  //: His cloak (INBOX 564) wears the same paint down its own S to the hem.
  const lookSpec = ATLAS_LOOKS[id.slice(4)] || {};
  const flow = atlasMake("linearGradient", { id: `${id}-flow`, gradientUnits: "userSpaceOnUse", x1: 31, y1: 58, x2: lookSpec.cloak ? 30 : -2, y2: lookSpec.cloak ? 100 : 86 }, defs);
  stops(flow, [[0, "atl-st-flow0"], [0.4, "atl-st-flow1"], [0.75, "atl-st-flow2"], [1, "atl-st-flow3"]]);
  //: **Round 8, two fades** (the owner, of the feminine look: "the massive
  //: hair strands look separate from the head" and "the torso should flow
  //: smoothly into the wispy lower body, not read as an egg sitting on the
  //: ribbons"). Masks in the drawing's space: `waist` shows everything above
  //: 54 and nothing below 63, so the torso dissolves into the skirt under
  //: it instead of ending in a round hem; `scalp` shows the hair's roots
  //: drawn over the crown (`atlasScalp`) at full strength over the crown and
  //: fades them out down to the brow, so the hair grows out of the head.
  const fade = (name, y1, y2) => {
    const grad = atlasMake("linearGradient", { id: `${id}-${name}g`, gradientUnits: "userSpaceOnUse", x1: 0, y1, x2: 0, y2 }, defs);
    stops(grad, [[0, "atl-st-white"], [1, "atl-st-white-0"]]);
    const mask = atlasMake("mask", { id: `${id}-${name}`, maskUnits: "userSpaceOnUse", x: -30, y: -30, width: 124, height: 150 }, defs);
    atlasMake("rect", { x: -30, y: -30, width: 124, height: 150, fill: `url(#${id}-${name}g)` }, mask);
  };
  //: The feminine tail is her hips (INBOX 535): her torso fades into it
  //: below the waist, over 52 to 58, along one shared outline, and the tail
  //: shows from the waist (50 to 53), where the torso still covers its root.
  //: His cloak (INBOX 564) joins the torso as her dress does.
  const sower = id.endsWith("feminine") || !!lookSpec.cloak;
  fade("waist", sower ? 52 : 54, sower ? 58 : 63);
  fade("lowerin", sower ? 53 : 60, sower ? 50 : 52);
  //: The band (the body's layer) holds the dress down to 56.5 and gives it to the lower body by 59 (L-world-class-880):
  //: the lower box turns about 31 55.5, so its offset from the band grows row by row; by 66 the two drew 4 to 6px apart.
  fade("bandin", 56.5, 59);
  fade("lowerrest", 59, 56.5);
  //: **The lower body's stipple of stars** (L742, the owner 2026-11-12: "the lower body gets texture"): a tile of uneven
  //: specks that her dress and his trail take over their nebula, so the wisps under `.atl-lw-lower` read as starry cloth in
  //: both looks. A pattern, not more specks: one tile of seven dots, and it moves with the lower body's own morph.
  const stipple = atlasMake("pattern", { id: `${id}-stipple`, patternUnits: "userSpaceOnUse", width: 9, height: 11 }, defs);
  for (const [x, y, r] of [[1.2, 1.6, 0.34], [5.8, 0.8, 0.2], [3.6, 4.6, 0.26], [7.6, 5.8, 0.38], [0.8, 7.4, 0.22], [4.8, 9.2, 0.3], [8.2, 9.8, 0.18]]) atlasMake("circle", { class: "atl-stipple-dot", cx: x, cy: y, r }, stipple);
  //: The dress's last third dissolves into light (INBOX 559): a soft
  //: round fade about its end, gone at the end and whole 22 units off.
  //: The cloak's too, about its hem's end.
  if (sower) {
    const [tx, ty] = (lookSpec.lowers.find((l) => l.main) || lookSpec.lowers[0]).seg.at(-1).slice(6, 8);
    const grad = atlasMake("radialGradient", { id: `${id}-hemfadeg`, gradientUnits: "userSpaceOnUse", cx: tx, cy: ty, r: 22 }, defs);
    stops(grad, [[0, "atl-st-white-0"], [0.4, "atl-st-white-mid"], [1, "atl-st-white"]]);
    const mask = atlasMake("mask", { id: `${id}-hemfade`, maskUnits: "userSpaceOnUse", x: -30, y: -30, width: 124, height: 150 }, defs);
    atlasMake("rect", { x: -30, y: -30, width: 124, height: 150, fill: `url(#${id}-hemfadeg)` }, mask);
  }
  //: Her astral wisps (INBOX 550): each painted along its run, from its
  //: root to its tip, pink nebula into the nebula's violet into the
  //: accent-tinted glow (`wisp<i>`); and masks that fade every wisp out
  //: about its two ends (`wispends`), a radius of up to 6 or a third of its
  //: length, so neither end is a cut whatever its curve, and its front runs
  //: where they turn behind the body too (`wispfront`, INBOX 554).
  if (lookSpec.tailWave) atlasTailMasks(defs, id, lookSpec);
  if (lookSpec.wisps) atlasWispMasks(defs, id, lookSpec, stops);
  const tip = atlasMake("radialGradient", { id: `${id}-tip` }, defs);
  stops(tip, [[0, "atl-st-white"], [0.4, "atl-st-white-mid"], [1, "atl-st-white-0"]]);
  //: The shoulder joins (round 9, `atl-shoulders` in `atlasBody`): the
  //: torso's paint over each arm root, full at the joint and gone by the
  //: ellipse's rim. **On each look's own roots** (INBOX 1607 c, the owner:
  //: "the connection between the sholders and the arms could be
  //: smoother"): one placing on his roots, full only to y 43.5, left his
  //: arm's shaded inner edge crossing the torso below it (16 of 28 points a
  //: line at 1x, atlasm1108.js) and sat 1.8 off hers; now each look's, and
  //: full to y 46.2, past where an arm's inner edge leaves the torso.
  const shoulderFade = atlasMake("radialGradient", { id: `${id}-shoulderg` }, defs);
  stops(shoulderFade, [[0, "atl-st-white"], [0.55, "atl-st-white"], [1, "atl-st-white-0"]]);
  const shoulders = atlasMake("mask", { id: `${id}-shoulders`, maskUnits: "userSpaceOnUse", x: -30, y: -30, width: 124, height: 150 }, defs);
  const roots = ATLAS_LOOKS[id.slice(4)];
  for (const cx of roots ? [roots.armL[0][0], roots.arm[0][0]] : [25.6, 36.4]) atlasMake("ellipse", { cx, cy: 42.6, rx: 4.8, ry: 6.6, fill: `url(#${id}-shoulderg)` }, shoulders);
  for (const [cx, cy, side] of ATLAS_GEO.eyes) {
    const clip = atlasMake("clipPath", { id: `${id}-e${side > 0 ? "l" : "r"}` }, defs);
    atlasMake("path", { d: atlasAlmond(cx, cy, side).d }, clip);
    //: The blink's lid (`atlasLids`): the almond, enlarged up and out (about a
    //: point low in the eye, so it stops at the lid's shut edge, clear of the
    //: blush) to cover the
    //: liner's width round it, and with lashes, the three lashes flicked up
    //: off its outer corner (an oval clear of the brow's outer end), which
    //: would otherwise stand over a closed eye.
    const lid = atlasMake("clipPath", { id: `${id}-lid${side > 0 ? "l" : "r"}` }, defs);
    atlasMake("path", { d: atlasScalePath(atlasAlmond(cx, cy, side).d, 1.3, cx, cy + 1.6) }, lid);
    if (ATLAS_LOOKS[id.slice(4)]?.lashes) atlasMake("ellipse", { cx: cx - 5.4 * side, cy: cy - 2.7, rx: 2.5, ry: 2.8 }, lid);
  }
  //: **The tail grows out of the body** (INBOX 601, the owner: "make the
  //: tail seem more integrated with the body instead of just coming out
  //: from the butt"). Its root is inside the lower body now, wide, and every
  //: paint but its skin (the galaxy, the silk, the stream, the lit edge,
  //: the glow, the outline) fades in from nothing over its first stretch
  //: (`tailroot`, a radial fade about the root, in the tail's own space so
  //: it turns with it): where it leaves the body it is the body's own
  //: colour, and it deepens into the galaxy along its length. The body's
  //: glow edge stops short of the join (`tailjoin`) and the join itself
  //: wears the body's skin without its rim shade (`tailcap`), so no line
  //: is drawn across it either way.
  const look = ATLAS_LOOKS[id.slice(4)];
  if (look?.tailSegsNow) atlasTailJoinMasks(defs, id, look, stops);
  //: The rings' front halves, in the ring frame.
  const front = atlasMake("clipPath", { id: `${id}-front` }, defs);
  atlasMake("rect", { x: -50, y: 0, width: 100, height: 50 }, front);
  //: The nebula's clouds, clipped to its ribbon.
  const bandClip = atlasMake("clipPath", { id: `${id}-band` }, defs);
  atlasMake("path", { d: ATLAS_BAND.back.fill }, bandClip);
  const bandClipFront = atlasMake("clipPath", { id: `${id}-bandf` }, defs);
  atlasMake("path", { d: ATLAS_BAND.front.fill }, bandClipFront);
}

//: What each level shows, and the box it is drawn in. `full` keeps margins
//: for the glow, the rings, the mane, the tail and a raised hand; `head` is
//: square round the head, its ears and a shorter cut of the mane; `tiny`
//: crops to the face because at 16px every unit counts.
const ATLAS_LEVELS = {
  full: { viewBox: [-12, -10, 88, 110], body: true },
  figure: { viewBox: [0, 0, 64, 92], body: true },
  //: Head and shoulders, square: the whole figure drawn and cropped at the
  //: chest star, so the rings, the mane and the strand's first sweep show.
  bust: { viewBox: [4, -8, 54, 54], body: true },
  head: { viewBox: [7, -6, 50, 50], body: false },
  //: **Under 28px, a miniature of the bust** (INBOX 650, the owner: the
  //: small heads "aren't up to date and they look like aliens"). It was a
  //: crop round a bald egg with two solid ink almonds for eyes and a heavy
  //: sticker outline; now it is the head mark's own hair (the head level's
  //: locks and cap), its eyes (white, iris, pupil, one catchlight), its
  //: ears, and the neck and shoulders under them, with every overlay,
  //: speck, lid and glint left out, so a reply's head stays a few dozen
  //: nodes (`atlasMiniShoulders`, the `tiny` branches below).
  tiny: { viewBox: [8, -2, 46, 46], body: false, shoulders: true },
};

function atlasLevelFor(size) {
  if (size < 28) return "tiny";
  if (size < 96) return "head";
  return "full";
}

//: The tune's non-geometric parts, and the delay every drawing shares,
//: ride on custom properties of the drawing.
function atlasTuneStyle(svg) {
  svg.style.setProperty("--nm-delay", "-1.3s");
  const tune = atlasTune();
  if (tune.headSize !== 1) svg.style.setProperty("--atl-tune-head", String(tune.headSize));
  if (tune.starSize !== 1) svg.style.setProperty("--atl-tune-star", String(tune.starSize));
  if (tune.strandOpacity !== 1) svg.style.setProperty("--atl-tune-strand", String(tune.strandOpacity));
  for (const [key, value] of Object.entries(tune.colours)) svg.style.setProperty(`--atl-${key}`, value);
}

//: **One aura, on the figure** (INBOX 536): the glow behind the whole
//: figure, centred on its drawn bounds (hair to tail) rather than on the
//: body's axis: 2 units below the body's middle for both looks (the
//: tail and the nebula reach further down than the hair rises), and her
//: hair streams further to her left than his, so her centre is 2.5 units
//: over (atlasaura.js measures it within 4% of the figure's box, stand,
//: sit and hang). Its gradient falls to nothing at its rim.
function atlasAuraAt(spec) {
  const [cx, cy] = spec.auraAt || [31, 46];
  return { cx, cy, rx: 40, ry: 52 };
}

//: **The companion's figure as five layers** (round 4; the companion agent
//: measured Atlas repainting its 455-node drawing twenty times a second
//: at rest). A transform or opacity animated on an element inside an SVG
//: makes the browser lay out and repaint the whole drawing every frame;
//: on an SVG's root element, an HTML box, it runs on the compositor and
//: costs the main thread nothing. So the figure is five `<svg>` roots
//: stacked in its 64 by 92 box, in drawing order: `back` (the aura, the
//: rings' far halves, the strand's back sweep, the props it sits on),
//: `tail`, `body` (legs, the strand's front crossing, torso, arms, head),
//: `lids` (skin over the eyes and the closed-eye strokes, shown for a
//: blink) and `front` (the rings' near halves, the juggling stars, the
//: startle bubble). At rest the body breathes, the tail sways, the front
//: shimmers and the lids blink, each an animation on its own root; the
//: same loops inside a drawing are off in the layers (the CSS), and the
//: pose and mood transforms inside stay static, which costs nothing.
//: Every layer carries the mood and look attributes, so the CSS variables
//: agree across them, and the lids layer mirrors the head's tilt.
const ATLAS_ROOT_BOXES = ["body", "tail", "lower", "leg-l", "leg-r", "neb", "neb-front", "wisps", "wisps-back", "glint-a", "glint-b"];
//: Why the figure is built the way `atlasDrawFigure` builds it, moved out of the function so it stays under the size cap
//: (js_size_seed.json); each note says which part of the loop or of the tail of the function it explains.
//: In the layer loop, where each root is put in its box:
//: **A `rotate` or `translate` loop goes on a box of its own.** The
//: body's slow sway, the tail's and the nebula's flow, the skirt's and
//: the legs' limb gestures (`nameMarkBuddyLimbs`, rotate and scale; a
//: leg's step, kick and dangle are `transform`, which an svg root
//: does run on the compositor): Chromium never runs those two
//: properties on the compositor for an `<svg>` root, so each restyled
//: the page every frame (140 to 500ms of every 2.6s). On a plain HTML
//: box they do, so the root sits in one (`.atl-lw`).
//: **The lids breathe and sway with the face** (INBOX 540). The body
//: layer breathed on its own root and swayed on its box, and the lids
//: layer did neither, so a blink landed up to a unit off the eye it
//: covered (measured: 0.9px at 1x, the right eye's white showing past
//: the lid). Now the body's box holds a breathing box of its own
//: (`.atl-lw-breathe`, the loop moved there from the root) and both
//: the body and the lids roots sit in it.
//: **The hair, a layer of its own** (INBOX 554, 564: secondary motion
//: on the compositor). The mane is drawn behind the head in a root of
//: its own, under the body's, in a box (`.atl-lw-hair`) that sways it
//: about its roots a beat behind the body's sway, so the hair trails
//: the head; the box is inside the body's breathing box, so it breathes
//: and sways with the figure as well.
//: The tip half turns about the joint in a box of its own inside the
//: tail's box (`.atl-lw-tip`), so the root's sway carries it and its
//: own sway, a quarter behind, is the wave.
//: After the loop, where the lower body is seated in the body's breathing box:
//: **The lower body moves with the torso** (INBOX 615, the owner: "the
//: atlas masculine main body and lower body are slightly misaligned").
//: The body's box swayed about the feet and breathed, and the lower
//: body's box did neither, so at the join, where the torso fades into it,
//: the two outlines slid apart by up to 3.4px at 2.2x at rest, and further
//: through a change of pose (atlas615-join.js). Its box now sits in the
//: body's breathing box, first, under the hair and the body as before, so
//: every sway and breath moves the two as one; what it does of its own
//: (its wind, its pose for the state) turns about the join itself.
//: The extras the head drew in the body layer, the two that rise, moved to their roots (`atlasDrawFigure`).
function atlasMoveFx(layers) {
  const extras = layers.head.rig.querySelector(".atl-fx");
  if (extras) {
    for (const [name, late] of [["fx-1", false], ["fx-2", true]]) {
      const fx = atlasGroup(layers[name].rig, "atl-fx");
      for (const cls of ["atl-fx-hearts", "atl-fx-zz"]) {
        const wrap = atlasGroup(fx, cls);
        for (const el of [...extras.querySelectorAll(`.${cls} > .atl-float`)]) {
          if (el.classList.contains("atl-late") === late) wrap.appendChild(el);
        }
      }
    }
  }
}

//: The lower body's box into the body's breathing box (`atlasDrawFigure`).
function atlasLowerIntoBreath(frag) {
  const lowerBox = [...frag.children].find((el) => el.classList.contains("atl-lw-lower"));
  const breathe = frag.querySelector(".atl-lw-breathe");
  if (lowerBox && breathe) {
    Object.assign(lowerBox.style, { position: "absolute", left: "0", top: "0", width: "64px", height: "92px" });
    breathe.prepend(lowerBox);
  }
}

//: The lower body's chest-swell box, inside its pose box and about the same origin (L-world-class-873).
function atlasJoinBox(pose, ox, oy) {
  const wrap = document.createElement("span");
  wrap.className = "atl-lw-join";
  Object.assign(wrap.style, { position: "absolute", left: "0", top: "0", width: "64px", height: "92px", transformOrigin: `${ox}px ${oy}px`, willChange: "transform" });
  pose.appendChild(wrap);
  return wrap;
}

function atlasDrawFigure(mood) {
  const look = atlasLook();
  const frag = document.createDocumentFragment();
  const layers = {};
  let hairBox = null;
  let torsoBox = null;
  const spec = ATLAS_LOOKS[look] || ATLAS_LOOKS.masculine;
  //: The legs are two layers of their own, under the body as the drawing
  //: has them, and each root wears the companion's `nmb-leg-<side>` class:
  //: every step, kick, dangle and pose rule written for a leg group turns
  //: the root instead, on the compositor. Before this the walk's steps
  //: repainted the body layer every frame (atlaswalk.js, 2026-09-26).
  //: `fx-1` and `fx-2` carry the sleepy Zs and the love hearts (one of
  //: each per root, the second pair the late one), so their rise is the
  //: root's and no mood leaves an animation inside a drawing.
  //: A look with no legs (the feminine, round 6) builds no leg layers: two
  //: fewer composited roots, and nothing for a step to move.
  const legs = spec.legs !== false;
  //: `neb` (round 6) is the nebula alone, under everything, so it can
  //: drift on its own root: a slow turn and a breath of opacity on the
  //: compositor, no layout and no paint (`.atl-layer-neb`, the CSS).
  //: `neb-front` (round 9) is the orbit's near half, over the rings, on
  //: the same drift so the two halves move as one ribbon.
  //: **A root's own loop runs on a box round it** (L-ui-modernisation-201):
  //: the front's shimmer, the skirt's idle drift and the nebula's drift ran
  //: on the `<svg>` roots, and Chromium composites no animation on an SVG
  //: element, the outer `<svg>` included, so each restyled the figure every
  //: frame. The box (`.atl-lw-root`, the same 64 by 92 at the same place)
  //: runs the same keyframes on the compositor; the nebula's lean and pose
  //: turn move to it with its drift, so they compose in the order they did.
  //: Whole class names, not a template, so the unused-CSS lint can find them.
  const loopBoxClass = { front: "atl-lw-root-front", lower: "atl-lw-root-lower", neb: "atl-lw-root-neb", "neb-front": "atl-lw-root-neb-front" };
  const loopBox = (name, svg) => {
    if (!Object.hasOwn(loopBoxClass, name)) return svg;
    const box = document.createElement("span");
    box.className = `atl-lw-root ${loopBoxClass[name]}`;
    box.dataset.atlasLook = look;
    box.appendChild(svg);
    return box;
  };
  const names = ["neb", "back", ...(spec.wisps ? ["wisps-back"] : []), "tail", ...(spec.tailWave ? ["tail-tip"] : []), ...(spec.lowers ? ["lower"] : []), ...(legs ? ["leg-l", "leg-r"] : []), "hair", "torso", "body", "head", "lidf-1", "lidf-2", "lids", "front", "neb-front", ...(spec.wisps ? ["wisps", "glint-a", "glint-b"] : []), "fx-1", "fx-2"];
  for (const name of names) {
    const legSide = name.startsWith("leg-") ? name.slice(4) : "";
    //: Her tail's tip half (`tailWave`) is a tail layer too, so every
    //: rule for the tail's root (its swish, its wag, the lean) moves both.
    const also = name === "tail-tip" ? " atl-layer-tail" : name.startsWith("lidf") ? " atl-layer-lids atl-layer-lidf" : legSide ? ` nmb-leg nmb-leg-${legSide}` : "";
    const svg = atlasMake("svg", { viewBox: "0 0 64 92", width: 64, height: 92, class: `nm-atlas atl atl-figure atl-layer atl-layer-${name}${also}`, "aria-hidden": "true", focusable: "false" });
    svg.dataset.nmSeed = "Atlas";
    svg.dataset.atlasLook = look;
    svg.dataset.atlasLayer = name;
    atlasTuneStyle(svg);
    atlasDefs(svg, look);
    const pose = atlasGroup(svg, "atl-pose", ATLAS_GEO.feet);
    const rig = atlasGroup(atlasGroup(pose, "atl-mood", ATLAS_GEO.feet), "atl-rig", ATLAS_GEO.feet);
    layers[name] = { svg, pose, rig };
    if (name === "tail-tip" && frag.querySelector(".atl-lw-tail")) {
      const tip = document.createElement("span");
      tip.className = "atl-lw atl-lw-tip";
      tip.dataset.atlasLook = look;
      const [jx, jy] = atlasSegsAt(spec.tailSegsNow, spec.tailWave.t);
      tip.style.transformOrigin = `${atlasFix(jx)}px ${atlasFix(jy)}px`;
      tip.appendChild(svg);
      frag.querySelector(".atl-lw-pose-tail").appendChild(tip);
    } else if (name === "hair") {
      //: The hair's pose for what it is doing (INBOX 575, the rig).
      const pose = atlasDrawFigure.box("atl-lw-pose atl-lw-pose-hair", look, svg);
      pose.style.transformOrigin = "32px 15px";
      hairBox = atlasDrawFigure.box("atl-lw atl-lw-hair", look, pose);
    } else if (name === "torso") torsoBox = atlasDrawFigure.box("atl-lw-torso", look, svg);
    else if (name === "head" && frag.querySelector(".atl-lw-breathe")) frag.querySelector(".atl-lw-breathe").appendChild(atlasDrawFigure.box("atl-lw-head", look, svg));
    else if (name.startsWith("lid") && frag.querySelector(".atl-lw-head")) frag.querySelector(".atl-lw-head").appendChild(svg);
    else if (ATLAS_ROOT_BOXES.includes(name)) {
      const box = document.createElement("span");
      box.className = `atl-lw atl-lw-${name}`;
      //: The tail turns about its own root, inside the body (INBOX 601).
      if (name === "tail") box.style.transformOrigin = svg.style.transformOrigin = spec.tailSegsNow[0].slice(0, 2).map((v) => `${v}px`).join(" ");
      box.dataset.atlasLook = look;
      let into = box;
      if (name === "body") {
        into = document.createElement("span");
        into.className = "atl-lw-breathe";
        box.appendChild(into);
        if (hairBox) into.appendChild(hairBox);
        if (torsoBox) into.appendChild(torsoBox);
      }
      //: The lower body's and the tail's pose for what it is doing (INBOX
      //: 575, `atlasLowerState`): a box inside each one's loop box, turned,
      //: stretched and leaned by the rig, on the compositor; her wisps, which
      //: wrap the dress, take most of the dress's pose so they stay round it.
      if (["lower", "tail", "wisps", "wisps-back", "glint-a", "glint-b", "neb", "neb-front"].includes(name)) {
        into = document.createElement("span");
        into.className = `atl-lw-pose atl-lw-pose-${name}`;
        //: The lower body's and her wisps' pose turn about the join itself,
        //: the middle of the torso's fade into it (`lowerPivot`, INBOX 615).
        const [ox, oy] = name === "tail" ? spec.tailSegsNow[0].slice(0, 2) : name.startsWith("neb") ? [31, 52] : spec.lowerPivot || [31, 55.5];
        into.style.transformOrigin = `${ox}px ${oy}px`;
        box.appendChild(into);
        //: Her wisps' and glints' drawings turn and drift on a box of their own: `translate` and `rotate` on an svg root are
        //: refused by the compositor (bit 19) and ran on the main thread (L176, atlas-lazy.css `.atl-lw-drift-box`).
        //: The lower body's chest swell (`atlasBreathFrame`) runs on a box of its own about the join: on the pose box, which
        //: has its own sway and bob, a second animation cost the map pan 3x (L-world-class-873, mapperf THROTTLE=4).
        if (name === "lower") into = atlasJoinBox(into, ox, oy);
        if (name.startsWith("wisps") || name.startsWith("glint")) {
          const wrap = document.createElement("span");
          wrap.className = "atl-lw-drift-box";
          //: Placed inline, like the pose box it sits in: the boot sheet is at its byte cap.
          Object.assign(wrap.style, { position: "absolute", left: "0", top: "0", width: "64px", height: "92px" });
          Object.assign(svg.style, { position: "absolute", left: "0", top: "0", overflow: "visible" });
          into.appendChild(wrap);
          into = wrap;
        }
      }
      into.appendChild(loopBox(name, svg));
      frag.appendChild(box);
    } else frag.appendChild(loopBox(name, svg));
  }
  atlasLowerIntoBreath(frag);
  const id = `atl-${look}`;
  atlasMake("title", {}, layers.body.svg);
  atlasMake("ellipse", { class: "atl-aura", ...atlasAuraAt(spec) }, layers.back.pose);
  //: The rings, in boxes of their own over and under the figure (`atlasRings`).
  layers.back.svg.after(atlasRings(look, false));
  atlasBody(layers.body.rig, id, true, look, { neb: layers.neb.rig, back: layers.back.rig, torso: layers.torso.rig, tail: layers.tail.rig, tailTip: layers["tail-tip"]?.rig, lower: layers.lower?.rig, wisps: layers.wisps?.rig, wispsBack: layers["wisps-back"]?.rig, glints: spec.wisps ? [layers["glint-a"].rig, layers["glint-b"].rig] : null, legs: legs ? { l: layers["leg-l"].rig, r: layers["leg-r"].rig } : null, front: layers.front.rig });
  //: `atl-head-lag` (the rig, INBOX 564): the head's lag behind a change of
  //: pose, a turn of its own inside every rule that turns the head.
  const headChain = (rig) => atlasGroup(atlasGroup(atlasGroup(rig, "nm-buddy-head", ATLAS_GEO.neck), "atl-head-lag", ATLAS_GEO.neck), "name-mark atl-face");
  const host = headChain(layers.head.rig);
  //: The hair layer turns as the head does: the same chain of groups, so
  //: every rule that turns, tilts or nods the head moves its hair.
  const hairAt = atlasGroup(atlasGroup(headChain(layers.hair.rig), "atl-head", ATLAS_GEO.neck), "atl-sway", ATLAS_GEO.neck);
  atlasHead(host, id, "figure", look, hairAt);
  atlasLids(layers.lids.rig, look);
  //: The blink's two in-between frames, the lid a third and two thirds of
  //: the way down (`atlasBlink`).
  atlasLids(layers["lidf-1"].rig, look, 0.38);
  atlasLids(layers["lidf-2"].rig, look, 0.72);
  layers.front.svg.parentElement.after(atlasRings(look, true));
  atlasBand(layers["neb-front"].rig, id, "front", look);
  //: The head drew its extras in the body layer; the two that rise (the
  //: Zs, the hearts) move to their roots, each pair under the wrappers the
  //: mood shows and hides (`.atl-fx-hearts`, `.atl-fx-zz`).
  atlasMoveFx(layers);
  atlasStarsProp(layers.front.rig);
  for (const { svg } of Object.values(layers)) atlasApply(svg, mood);
  frag.appendChild(atlasOrbits());
  return frag;
}
//: A layer's HTML box holding `child`. The torso's (`atl-lw-torso`) and the head's (`atl-lw-head`, with the lids in it) are
//: boxes of their own inside the breath box (L-ui-modernisation-201), so the chest's swell (`atlasBreathFrame`) and the
//: micro habits' tilt and hum (atlas-micro.js) are a `transform` on an HTML box the compositor runs, not a change on an
//: SVG group the main thread lays out and repaints every frame (about 80 ms/s while a tilt ran).
atlasDrawFigure.box = (className, look, child) => {
  const box = document.createElement("span");
  box.className = className;
  box.dataset.atlasLook = look;
  box.appendChild(child);
  return box;
};

//: **The planets go round their rings** (round 7, INBOX 430, the owner:
//: "the bodies on them slowly orbit, cheaply"). A planet drawn in a layer's
//: svg can only move by a change inside the svg, which lays the drawing
//: out and repaints it every frame; so each is a small element of its own
//: over the figure, moved on the compositor by three nested transforms:
//: the ring's frame (`.atl-orbit`, fixed: to the ring's centre, the ring's
//: tilt, flattened to its ellipse), an arm that turns (`.atl-orbit-arm`,
//: a `rotate` animation), and the planet at the arm's end (`translate`
//: the radius), turned back by the same angle and un-flattened (`scale`),
//: so it stays a round disc with its light on the upper left while its
//: centre runs round the ellipse. Behind the head it fades out (an
//: `opacity` keyframe on the same clock), which stands in for the layer
//: order a compositor animation cannot change. Every property animated is
//: one the compositor runs (`rotate`, `opacity`); nothing is laid out.
//: Each starts where the drawing puts it (`--atl-at`, a fraction of the
//: turn, as a negative delay), and a static figure shows them there.
function atlasOrbits() {
  const { cx, cy, flat, tilt } = ATLAS_GEO.ringFrame;
  const box = document.createElement("span");
  box.className = "atl-orbits";
  box.setAttribute("aria-hidden", "true");
  ATLAS_GEO.rings.forEach(({ r, glints }, k) => {
    const frame = document.createElement("span");
    frame.className = `atl-orbit atl-orbit-${k}`;
    //: 1px, not an empty box: the compositor refuses a loop on one (L138); `transform-origin` is 0 0, so nothing moves.
    frame.style.width = frame.style.height = "1px";
    frame.style.transform = `translate(${cx}px, ${cy}px) rotate(${tilt}deg) scale(1, ${flat})`;
    for (const [deg, drawn, kind] of glints) {
      //: A ring's star glint goes round with it too, a small pale body (INBOX
      //: 601: the rings are their own boxes now, `atlasRings`).
      const star = kind === "star";
      const size = star ? drawn * 0.7 : drawn;
      const arm = document.createElement("span");
      arm.className = "atl-orbit-arm";
      arm.style.width = arm.style.height = "1px";
      arm.style.setProperty("--atl-at", String(+(deg / 360).toFixed(4)));
      arm.style.rotate = `${deg}deg`;
      const body = document.createElement("span");
      body.className = `atl-orbiter atl-orbiter-${star ? "pale atl-orbiter-star" : kind}`;
      const d = `${+(size * 2).toFixed(2)}px`;
      body.style.width = d;
      body.style.height = d;
      body.style.margin = `${-size}px 0 0 ${-size}px`;
      body.style.translate = `${r}px 0`;
      body.style.rotate = `${-deg}deg`;
      body.style.scale = `1 ${+(1 / flat).toFixed(4)}`;
      //: Where the animation is off, the same fade behind the head.
      const t = (deg * Math.PI) / 180;
      if (Math.sin(t) < 0 && Math.abs(Math.cos(t)) < 0.6) body.style.opacity = "0";
      //: Each planet's own light and its astral swirl (INBOX 601: "the
      //: astral swirl around each could have a bit of movement"): a soft
      //: glow that swells and brightens, and two thin arcs of the rings'
      //: light round it, which turn (`atlasRingLoops`). Inline: the boot
      //: stylesheets are at their budget.
      const ring = (cls, inset, background, mask) => {
        const el = document.createElement("span");
        el.className = cls;
        Object.assign(el.style, { position: "absolute", inset, borderRadius: "50%", background, pointerEvents: "none" });
        if (mask) for (const p of ["mask", "-webkit-mask"]) el.style.setProperty(p, mask);
        body.appendChild(el);
      };
      ring("atl-orbiter-glow", "-70%", "radial-gradient(closest-side, rgb(255 255 255 / 0.6), transparent)");
      if (!star) ring("atl-orbiter-swirl", "-150%", "conic-gradient(transparent 0 6%, var(--atl-ring-c) 20%, transparent 34% 52%, rgb(255 255 255 / 0.8) 66%, transparent 80%)", "radial-gradient(closest-side, transparent 50%, #000 58% 68%, transparent 86%)");
      arm.appendChild(body);
      frame.appendChild(arm);
    }
    box.appendChild(frame);
  });
  return box;
}

//: **The rings move** (INBOX 601, the owner: "the celestial rings and
//: planets on it which dont move or look different, and the astral swirl
//: around each could have a bit of movement or subtle animation as well").
//: In the layered figure the rings were drawn into the back and front
//: layers and held still there (any motion inside a layer repaints it), so
//: only the planets went round, once a minute or two. Now each ring is a
//: box of its own, the planets' frame (`atlasOrbits`) in HTML: the ring's
//: centre, tilt and flattening, then a box that turns (`.atl-ring-spin`)
//: holding a small svg of the ring's glow, line and dust, so the dust runs
//: round the ring; the near half is the same ring under a box that clips
//: to the frame's lower half, over the figure, the far half under it. Every
//: frame, ring and planet alike, sways its tilt and its flattening on a
//: clock of its own (`ATLAS_RING_SWAY`), so the three never line up, and
//: each planet's glow swells and its swirl turns on its own clock too
//: (`atlasRingLoops`). All of it `transform`, `rotate`, `scale` and
//: `opacity` on boxes: the compositor's, nothing repainted.
const ATLAS_RING_SWAY = [[11.3, 2.6, 0.06], [14.7, 2.1, 0.07], [18.1, 2.9, 0.05]];
function atlasRings(look, front) {
  const { cx, cy, flat, tilt } = ATLAS_GEO.ringFrame;
  const box = document.createElement("span");
  box.className = `atl-orbits atl-rings atl-rings-${front ? "front" : "back"}`;
  box.setAttribute("aria-hidden", "true");
  const place = (el, x, y, w, h) => Object.assign(el.style, { position: "absolute", left: `${x}px`, top: `${y}px`, width: `${w}px`, height: `${h}px` });
  ATLAS_GEO.rings.forEach(({ r }, k) => {
    const R = r + 3;
    const frame = document.createElement("span");
    frame.className = `atl-ring-frame atl-ring-frame-${k}`;
    //: 1px, not 0: the compositor takes no loop on an empty box (L138, `.atl-orbit` in 08-consistency.css).
    place(frame, 0, 0, 1, 1);
    frame.style.transformOrigin = "0 0";
    frame.style.transform = `translate(${cx}px, ${cy}px) rotate(${tilt}deg) scale(1, ${flat})`;
    const clip = document.createElement("span");
    place(clip, -R, front ? 0 : -R, 2 * R, front ? R : 2 * R);
    if (front) clip.style.overflow = "hidden";
    const spin = document.createElement("span");
    spin.className = "atl-ring-spin";
    place(spin, 0, front ? -R : 0, 2 * R, 2 * R);
    const svg = atlasMake("svg", { viewBox: `${-R} ${-R} ${2 * R} ${2 * R}`, width: 2 * R, height: 2 * R, class: "nm-atlas atl atl-ring-svg", "aria-hidden": "true", focusable: "false" });
    svg.dataset.atlasLook = look;
    svg.style.display = "block";
    atlasTuneStyle(svg);
    atlasApply(svg, atlasMoodNow);
    const g = atlasMake("g", { class: `atl-ring atl-ring-${k}` }, svg);
    for (const cls of ["atl-ring-glow", "atl-ring-line", "atl-dust"]) atlasMake("circle", { class: cls, r }, g);
    spin.appendChild(svg);
    clip.appendChild(spin);
    frame.appendChild(clip);
    box.appendChild(frame);
  });
  return box;
}

//: (`lower`, the feminine look's skirt of ribbons, sits between the tail
//: and the body and sways from the waist: always a little, and more when
//: the companion walks (a glide), is carried, kicks or dangles.)
//: The lids layer: over each eye, the head's own skin in the eye's
//: outline a little enlarged, and the closed eye's stroke on it (the
//: feminine look's lashes too). Shown for a blink by the layer's opacity;
//: scaled away while the eyes are drawn closed by a mood.
//: **The blink is a lid that sweeps down** (INBOX 540, the owner: "one of
//: the feminine atlas blinking animations has MASSSSIVE eyebrows", then
//: "can you fix the female atlas blinking animation??"). The lids layer
//: used to fade in a patch of skin 1.3 times the eye's size with a 1.8
//: wide ink arc across the eye's middle and two lashes flicked up from the
//: outer corner; at 6x, halfway through the fade, the ink arc and the
//: patch's top edge sat over the open eye as a dark band above the iris,
//: which reads as a heavy brow, and the patch was never the eye's own
//: scale (her eyes are drawn at 0.9, his at 0.84). Now each eye has a lid
//: in the eye's own group (so it takes the look's and the mood's eye
//: scale), clipped to the eye's almond a little enlarged (`lidl`, `lidr`
//: in the defs, wide enough to take the liner): skin whose lower edge is
//: the almond's own lower curve, with a fine lash line on that edge.
//: Closed (no translate) it covers the eye exactly and the edge is the
//: closed eye's line along its foot; open, it sits `ATLAS_LID_TRAVEL`
//: above, wholly outside the clip; `shut` draws it part of the way down,
//: the frames a blink (`atlasBlink`) shows in turn; her two lashes, down
//: and out off the edge, only on the shut lid. Nothing in this layer is a brow, so a blink
//: never touches the brows.
const ATLAS_LID_TRAVEL = 8;
function atlasLids(parent, look, shut = 1) {
  const spec = ATLAS_LOOKS[look] || ATLAS_LOOKS.masculine;
  const head = atlasGroup(parent, "atl-head atl-lids", ATLAS_GEO.neck);
  const id = `atl-${look}`;
  for (const [cx, cy, side] of ATLAS_GEO.eyes) {
    const s = side > 0 ? "l" : "r";
    const eye = atlasGroup(head, `atl-eye atl-eye-${s} atl-lid-eye`, [cx, cy]);
    const ox = cx - 5.1 * side;
    const ix = cx + 4.9 * side;
    const edge = `M${ox} ${cy - 0.8}Q${cx + 0.2 * side} ${cy + 6.6} ${ix} ${cy + 0.2}`;
    const far = 2.4 * side;
    const clip = atlasMake("g", { "clip-path": `url(#${id}-lid${s})` }, eye);
    const sweep = atlasMake("g", shut < 1 ? { class: "atl-lid-sweep", transform: `translate(0 ${atlasFix(-(1 - shut) * ATLAS_LID_TRAVEL)})` } : { class: "atl-lid-sweep" }, clip);
    //: The lid wears the face's own paint, the skin and the head's rim
    //: shade, so no patch shows round a shut eye.
    const lidShape = `${edge}L${ix + far} ${cy + 0.2}L${ix + far} ${cy - 16}L${ox - far} ${cy - 16}L${ox - far} ${cy - 0.8}Z`;
    atlasMake("path", { class: "atl-skin", d: lidShape }, sweep);
    atlasMake("path", { class: "atl-overlay atl-rim-head", d: lidShape }, sweep);
    atlasMake("path", { class: "atl-lid-edge", d: edge }, sweep);
    if (spec.lashes === true && shut === 1) {
      //: Two lashes off the edge's outer third, down and out, as the doze
      //: line's lashes are.
      const lashes = atlasMake("g", { class: "atl-lid-lashes" }, eye);
      const at = (t) => [(1 - t) ** 2 * ox + 2 * (1 - t) * t * (cx + 0.2 * side) + t * t * ix, (1 - t) ** 2 * (cy - 0.8) + 2 * (1 - t) * t * (cy + 6.6) + t * t * (cy + 0.2)];
      const [ax, ay] = at(0.14);
      const [bx, by] = at(0.3);
      atlasMake("path", { class: "atl-doze-lash", d: `M${atlasFix(ax)} ${atlasFix(ay)}l${-0.9 * side} 1M${atlasFix(bx)} ${atlasFix(by)}l${-0.4 * side} 1.1` }, lashes);
    }
  }
  return head;
}

function atlasDraw(size = 20, mood = atlasMoodNow, level = atlasLevelFor(size)) {
  atlasSheet();
  if (level === "figure") return atlasDrawFigure(mood);
  if (atlasStyle() === "classic") return atlasClassicMark(size, mood);
  const spec = ATLAS_LEVELS[level] || ATLAS_LEVELS.head;
  const [x, y, w, h] = spec.viewBox;
  const width = Math.round((size * w) / h);
  const figure = false;
  const svg = atlasMake("svg", {
    viewBox: `${x} ${y} ${w} ${h}`,
    width: figure ? 64 : width,
    height: figure ? 92 : size,
    class: `${figure ? "" : "name-mark "}nm-atlas atl atl-${level}`,
    "aria-hidden": "true",
    focusable: "false",
  });
  svg.dataset.nmSeed = "Atlas";
  const look = atlasLook();
  svg.dataset.atlasLook = look;
  atlasTuneStyle(svg);
  atlasMake("title", {}, svg);
  const id = atlasDefs(svg, look);
  const anchor = spec.body ? ATLAS_GEO.feet : ATLAS_GEO.chin;
  const pose = atlasGroup(svg, "atl-pose", anchor);
  if (spec.shoulders) atlasMiniShoulders(pose, look);
  if (level !== "tiny") {
    const aura = spec.body ? atlasAuraAt(ATLAS_LOOKS[look] || ATLAS_LOOKS.masculine) : { cx: 31, cy: 20, rx: 26, ry: 26 };
    atlasMake("ellipse", { class: "atl-aura", ...aura }, pose);
  }
  const moodLoop = atlasGroup(pose, "atl-mood", anchor);
  const rig = atlasGroup(moodLoop, "atl-rig", anchor);
  if (spec.body) {
    ATLAS_GEO.rings.forEach((ring, k) => atlasRing(rig, id, ring, k, false));
  }
  //: **The mane under the body** (L461): drawn with the head, after the
  //: body, its locks covered her right arm held out at the full size. It
  //: takes the layered figure's order, its own `atl-head` and `atl-sway`
  //: chain under the body, so every rule that turns the head turns it too.
  const hairAt = spec.body && !figure ? atlasGroup(atlasGroup(rig, "atl-head", ATLAS_GEO.neck), "atl-sway", ATLAS_GEO.neck) : null;
  if (spec.body) atlasBody(rig, id, figure, look);
  //: The companion turns the head where it sits on the body
  //: (`.nm-buddy-head`) and looks for its face (`.name-mark`, with
  //: `.nm-eyes` and `.nm-blinks` in it).
  let host = rig;
  if (figure) {
    host = atlasGroup(rig, "nm-buddy-head", ATLAS_GEO.neck);
    host = atlasGroup(host, "name-mark atl-face");
  }
  atlasHead(host, id, level, look, hairAt);
  if (spec.body) {
    ATLAS_GEO.rings.forEach((ring, k) => atlasRing(rig, id, ring, k, true));
    atlasBand(rig, id, "front", look);
  }
  if (figure) atlasStarsProp(rig);
  atlasApply(svg, mood);
  if (!figure) watchNameMark(svg);
  return svg;
}

//: **The avatar** (the owner: "maybe the atlas guide can have the atlas
//: avatar?? same with the popup agent and find anything search??"): head
//: and shoulders at any size. `atlasDressMarks` fills every
//: `[data-atlas-avatar="<px>"]` host on the page with one, once the
//: document is ready, so the markup keeps a plain icon as its fallback.
function atlasAvatar(size = 32, mood = atlasMoodNow) {
  return atlasDraw(size, mood, "bust");
}

function atlasDressMarks(root = document) {
  for (const host of root.querySelectorAll("[data-atlas-avatar]")) {
    const size = Number(host.dataset.atlasAvatar) || 32;
    //: Whichever face Appearance, Assistant avatar names (chat-agent.js).
    if (typeof paintAssistantAvatar === "function") paintAssistantAvatar(host, size);
    else host.replaceChildren(atlasAvatar(size));
  }
}
//: The tail's own clock, woken with the rig (atlas-life.js attaches the tail;
//: a figure has no tail to wake before then, so this stays at boot).
function atlasTailWake(box) {
  const tail = box?.atlasTail;
  if (tail && !tail.raf) tail.raf = atlasRigWake.after((now) => atlasTailFrame(tail, now), 2);
}


//: **Nothing runs under the entrance fade** (atlasfade-1107). Chromium refuses
//: for good any animation whose box is empty when it is created (compositeFailed
//: bit 17), and on the reload path `#nm-buddy` is opacity 0, `nmb-away` and then
//: the first frame of its fade, while the figure is built: 22 CSS loops and the
//: ring, pose and tail animations were refused, and every restyle restyled them.
//: So `go` waits for the companion to show: at once for a figure outside it, else
//: the rig's next wake (a class change on the companion, the away class coming
//: off: `atlasRigWake`) looks again, and while it fades looks every three frames.
//: The boot sheet keeps every animation name off the box until `go` adds
//: `atl-lit` (07-whiteboard-misc.css).
function atlasWhenShown(box, go) {
  if (box.classList.contains("atl-lit")) return;
  const buddy = box.closest("#nm-buddy");
  if (!buddy || +getComputedStyle(buddy).opacity) {
    box.atlasShow = null;
    go();
    return;
  }
  //: A figure taken off the page before it showed (the large view's redraw, a style
  //: change under the fade) would look every three frames for good. `atlasFigure`'s
  //: settle wait gives a new one 30 frames to attach, so 30 looks is far past that.
  if (!box.isConnected && (box.atlasLost = (box.atlasLost || 0) + 1) > 30) {
    box.atlasShow = null;
    return;
  }
  box.atlasShow = () => atlasWhenShown(box, go);
  if (!buddy.classList.contains("nmb-away")) atlasRigWake.after(box.atlasShow, 3);
}

//: The companion's figure: the same drawing in its 64 by 92 box.
function atlasFigure() {
  if (atlasStyle() === "classic") return atlasClassicFigure();
  const figure = document.createElement("span");
  figure.className = "nm-figure nm-live atl-figure-box";
  //: The look on the box too, for her idle float (INBOX 554, the CSS).
  figure.dataset.atlasLook = atlasLook();
  atlasSheet();
  figure.appendChild(atlasDrawFigure(atlasMoodNow));
  atlasWatchFigure(figure);
  atlasBlinkStart();
  //: The rig takes the arms once the figure is on the page (it watches the
  //: companion or the box the figure sits in).
  atlasRigAttach(figure);
  //: The tail's life and the rings' loops arrive with atlas-life.js (a lazy
  //: bundle, the boot budget); until then the figure stands in its drawn
  //: shape, which is the shape the tail and the rings rest in.
  //: And not under the entrance fade (`atlasWhenShown`).
  ensureModule("atlasLife").then((ok) => atlasWhenShown(figure, () => {
    figure.classList.add("atl-lit");
    if (!ok) return;
    atlasRigLowerAttach(figure);
    figure.atlasLoops = atlasRingLoops(figure);
    figure.atlasPropLoops = atlasPropLoops(figure);
    atlasTailAttach(figure);
  }));
  const settle = (tries) => (figure.isConnected ? atlasRigWake(figure) : tries && requestAnimationFrame(() => settle(tries - 1)));
  requestAnimationFrame(() => settle(30));
  return figure;
}

//: **Off screen, off** (round 4): a figure's loops pause while its box is
//: out of the viewport (`atl-off`, one observer for every figure) and
//: while the tab is hidden (`data-atlas-hidden` on the root); the CSS
//: pauses every animation under either.
let atlasFigureObserver = null;
function atlasWatchFigure(figure) {
  if (typeof IntersectionObserver !== "function") return;
  if (!atlasFigureObserver) {
    atlasFigureObserver = new IntersectionObserver((entries) => {
      for (const e of entries) e.target.classList.toggle("atl-off", !e.isIntersecting);
    });
  }
  atlasFigureObserver.observe(figure);
}
//: **Nothing of Atlas runs behind the lock or in a hidden window** (Brief 34
//: decision 7). The lock screen covers the page but left every loop running
//: under it; `data-atlas-hidden` now stands for either, and the CSS and the
//: tail's loop rest on it (`atlasTailFrame`).
function atlasHiddenSync() {
  const lock = document.getElementById("lock-overlay");
  const hidden = document.hidden || Boolean(lock && !lock.classList.contains("hidden") && lock.dataset.mode !== "prompt");
  if (hidden === document.documentElement.hasAttribute("data-atlas-hidden")) return;
  document.documentElement.toggleAttribute("data-atlas-hidden", hidden);
  if (!hidden) {
    for (const box of document.querySelectorAll(".atl-figure-box")) {
      atlasTailWake(box);
      atlasRigWake(box);
    }
  }
}
document.addEventListener("visibilitychange", atlasHiddenSync);
//: `typeof MutationObserver`: tests/test_atlas_shape.py loads this file in a node vm with a bare `document`.
if (typeof MutationObserver === "function" && document.getElementById("lock-overlay")) {
  new MutationObserver(atlasHiddenSync).observe(document.getElementById("lock-overlay"), { attributes: true, attributeFilter: ["class", "data-mode"] });
}
atlasHiddenSync();

//: A mood is one attribute: the CSS turns it into brows, lids, eyes,
//: mouth, blush, tilt, squash and halo, and eases between them.
function atlasApply(svg, mood) {
  const next = ATLAS_MOODS[mood] ? mood : "calm";
  //: Written only on a change: a same-value write still restyles ancestors' :has() (INBOX 1726).
  if (svg.dataset.atlasMood !== next) svg.dataset.atlasMood = next;
  //: The layered figure's box carries the mood too: a mood's body move
  //: (characters-lazy.css, `.atl-figure-box[data-atlas-mood]`) runs on the
  //: box, one element on the compositor moving every layer together, not
  //: on the `.atl-mood` group inside each layer's svg.
  const box = svg.classList.contains("atl-layer") ? svg.closest(".atl-figure-box") : null;
  if (box && box.classList.contains("atl-figure-box") && box.dataset.atlasMood !== next) box.dataset.atlasMood = next;
  const name = typeof aiNameNow === "function" ? aiNameNow() : "Atlas";
  const words = ATLAS_MOODS[next].words;
  const title = svg.querySelector(":scope > title");
  const said = words ? `${name}, ${words}` : `${name}, the keeper of this notebook`;
  if (title && title.textContent !== said) title.textContent = said;
}

// --- the classic globe ----------------------------------------------------------
//: **Atlas style: Classic globe** (the owner, of the first face: "i actually
//: dont mind atlas with the circle avatar and blurred out edges so maybe
//: that can be a toggle??"). Settings, Appearance, Atlas style chooses the
//: character (the default) or this: the globe in the accent colour glowing
//: in a night sky, the logo's ring of linked notes orbiting under its chin,
//: with its own five moods. The drawing below is the one Atlas had before
//: atlas.js, kept as it was; only its name changed, and its moods come from
//: Atlas's fifteen through the table.
const ATLAS_CLASSIC_MOODS = {
  calm: "calm", happy: "happy", delighted: "happy", laughing: "happy", proud: "happy", love: "happy", shy: "happy",
  thinking: "thinking", determined: "thinking", curious: "thinking", confused: "thinking",
  surprised: "surprised", worried: "surprised", sad: "sleepy", sleepy: "sleepy", miffed: "thinking", smirk: "happy",
};

function atlasStyle() {
  return typeof appearancePref === "function" && appearancePref("atlas-style", "character") === "classic" ? "classic" : "character";
}

function atlasClassicMark(size = 20, mood = atlasMoodNow) {
  const svgNs = "http://www.w3.org/2000/svg";
  const make = (tag, attrs) => {
    const el = document.createElementNS(svgNs, tag);
    for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, String(value));
    return el;
  };
  const accent = (typeof currentAccentHex === "function" && currentAccentHex()) || "#6d5dfc";
  const mix = (hex, other, t) => {
    const a = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
    const b = [1, 3, 5].map((i) => parseInt(other.slice(i, i + 2), 16));
    return `#${a.map((v, i) => Math.round(v + (b[i] - v) * t).toString(16).padStart(2, "0")).join("")}`;
  };
  const light = mix(accent, "#ffffff", 0.5);
  const deep = mix(accent, "#000000", 0.35);
  mood = ATLAS_CLASSIC_MOODS[mood] || "calm";
  const id = `nm-atlas-${nameMarkNextSerial().toString(36)}`;
  const moodClass = { calm: "nm-calm", thinking: "nm-confused", happy: "nm-happy", surprised: "nm-surprised", sleepy: "nm-sleepy" }[mood] || "nm-calm";
  const svg = make("svg", { viewBox: "0 0 36 36", width: size, height: size, class: `name-mark nm-atlas atl-classic ${moodClass}`, "aria-hidden": "true" });
  svg.dataset.nmSeed = "Atlas";
  svg.dataset.atlasMood = mood;
  svg.style.setProperty("--nm-delay", "-1.3s");
  const title = make("title", {});
  title.textContent = { thinking: "Atlas, thinking", happy: "Atlas, pleased", surprised: "Atlas, surprised", sleepy: "Atlas, dozing" }[mood] || "Atlas, the librarian of this notebook";
  svg.appendChild(title);
  const defs = make("defs", {});
  const clip = make("clipPath", { id: `${id}-c` });
  clip.appendChild(make("circle", { cx: 18, cy: 18, r: 18 }));
  const globe = make("radialGradient", { id: `${id}-g`, cx: "36%", cy: "30%", r: "75%" });
  for (const [offset, colour] of [[0, light], [0.55, accent], [1, deep]]) globe.appendChild(make("stop", { offset, "stop-color": colour }));
  const sky = make("radialGradient", { id: `${id}-s`, cx: "50%", cy: "45%", r: "70%" });
  for (const [offset, colour] of [[0, mix(accent, "#12142a", 0.72)], [1, "#0d0f22"]]) sky.appendChild(make("stop", { offset, "stop-color": colour }));
  //: The aura: the accent, glowing out from the globe and fading into the sky.
  const aura = make("radialGradient", { id: `${id}-a`, cx: "50%", cy: "50%", r: "50%" });
  for (const [offset, colour, opacity] of [[0.55, light, 0.75], [0.78, accent, 0.28], [1, accent, 0]]) {
    aura.appendChild(make("stop", { offset, "stop-color": colour, "stop-opacity": opacity }));
  }
  defs.append(clip, globe, sky, aura);
  const g = make("g", { "clip-path": `url(#${id}-c)` });
  g.appendChild(make("rect", { width: 36, height: 36, fill: `url(#${id}-s)` }));
  const stars = make("g", { class: "nm-starfield", fill: "#ffffff" });
  for (const [x, y, r] of [[5, 7, 0.5], [30, 6, 0.4], [8, 30, 0.35], [31, 29, 0.5], [26, 3.6, 0.3], [3.4, 17, 0.3], [33, 16, 0.35]]) {
    stars.appendChild(make("circle", { cx: x, cy: y, r, opacity: 0.8 }));
  }
  g.appendChild(stars);
  g.appendChild(make("circle", { cx: 18, cy: 18.6, r: 17, fill: `url(#${id}-a)`, class: "nm-aura" }));
  const body = make("g", { class: "nm-body" });
  const tilt = "translate(0 6.4) rotate(-14 18 19)";
  const nodes = [[3.4, 19], [8.4, 14.6], [27.6, 14.6], [32.6, 19], [27.6, 23.4], [8.4, 23.4]];
  const back = make("g", { transform: tilt });
  back.appendChild(make("path", { d: "M3.4 19A14.6 4.4 0 0 1 32.6 19", fill: "none", stroke: light, "stroke-width": 0.7, "stroke-opacity": 0.55 }));
  back.appendChild(make("path", { d: "M8.4 14.6L27.6 14.6M3.4 19L8.4 14.6M27.6 14.6L32.6 19", fill: "none", stroke: light, "stroke-width": 0.45, "stroke-opacity": 0.5 }));
  for (const [x, y] of nodes.slice(0, 4)) back.appendChild(make("circle", { cx: x, cy: y, r: 1.2, fill: light, class: "nm-spark" }));
  body.appendChild(back);
  body.appendChild(make("circle", { cx: 18, cy: 18.6, r: 11.2, fill: `url(#${id}-g)` }));
  body.appendChild(make("path", { d: "M18 7.4a5.2 11.2 0 0 1 0 22.4a5.2 11.2 0 0 1 0-22.4M7 15h22M7 22.2h22", fill: "none", stroke: "#ffffff", "stroke-width": 0.3, "stroke-opacity": 0.16 }));
  const ink = "#1c1c1a";
  const face = make("g", {});
  const stroke = (d, width, colour = ink) => make("path", { d, fill: "none", stroke: colour, "stroke-width": width, "stroke-linecap": "round", "stroke-linejoin": "round" });
  const eyes = make("g", { class: `nm-eyes${mood === "calm" || mood === "thinking" || mood === "surprised" ? " nm-blinks" : ""}`, fill: ink });
  for (const x of [14.2, 21.8]) {
    if (mood === "happy") {
      eyes.appendChild(stroke(`M${x - 1.8} 19.2q1.8-2.8 3.6 0`, 1.4));
    } else if (mood === "sleepy") {
      eyes.appendChild(stroke(`M${x - 1.8} 18.4q1.8 1.8 3.6 0`, 1.3));
    } else if (mood === "surprised") {
      eyes.appendChild(make("circle", { cx: x, cy: 18.2, r: 2.2, fill: "#ffffff", stroke: ink, "stroke-width": 0.6 }));
      eyes.appendChild(make("circle", { cx: x, cy: 18.4, r: 0.95 }));
    } else {
      //: Big glossy eyes with two catchlights: the cute. Thinking looks up.
      const up = mood === "thinking" ? -0.7 : 0;
      eyes.appendChild(make("ellipse", { cx: x, cy: 18.4, rx: 1.95, ry: 2.45 }));
      eyes.appendChild(make("ellipse", { cx: x + 0.6 + up * 0.2, cy: 17.4 + up, rx: 0.8, ry: 0.9, fill: "#ffffff" }));
      eyes.appendChild(make("circle", { cx: x - 0.6, cy: 19.5 + up, r: 0.38, fill: "#ffffff" }));
    }
  }
  face.appendChild(eyes);
  if (mood === "happy") {
    face.appendChild(make("path", { d: "M15.4 22.6h5.2a2.6 2.4 0 0 1-5.2 0z", fill: ink }));
    face.appendChild(make("path", { d: "M16.6 24.1q1.4-.9 2.8 0q-1.4.8-2.8 0z", fill: "#ff7aa0" }));
  } else if (mood === "surprised" || mood === "sleepy") {
    face.appendChild(make("ellipse", { cx: 18, cy: 23.4, rx: mood === "sleepy" ? 0.9 : 1.2, ry: mood === "sleepy" ? 1.1 : 1.5, fill: ink }));
  } else if (mood === "thinking") {
    face.appendChild(stroke("M16.4 23.2q1.2-.6 2.4 0t2 0", 1.1));
  } else {
    face.appendChild(stroke("M15.8 22.6q1.1 1.3 2.2 0q1.1 1.3 2.2 0", 1.1));
  }
  for (const x of [11.4, 24.6]) face.appendChild(make("ellipse", { cx: x, cy: 21.6, rx: 1.9, ry: 1.1, fill: "#ff7aa0", opacity: 0.55 }));
  body.appendChild(face);
  const front = make("g", { transform: tilt });
  front.appendChild(make("path", { d: "M3.4 19A14.6 4.4 0 0 0 32.6 19", fill: "none", stroke: light, "stroke-width": 0.8 }));
  front.appendChild(make("path", { d: "M3.4 19L8.4 23.4L27.6 23.4L32.6 19M8.4 23.4L18 23.4", fill: "none", stroke: light, "stroke-width": 0.5, "stroke-opacity": 0.75 }));
  for (const [i, [x, y]] of [...nodes.slice(4), [18, 23.4], [3.4, 19], [32.6, 19]].entries()) {
    front.appendChild(make("circle", { cx: x, cy: y, r: 1.35, fill: i % 2 ? light : "#ffffff", stroke: deep, "stroke-width": 0.35, class: `nm-spark${i % 2 ? " nm-spark-late" : ""}` }));
  }
  body.appendChild(front);
  //: Sparkles drifting in the aura, and the north star over the head.
  const spark = (x, y, s, fill, late) =>
    make("path", { d: `M${x} ${y - s}Q${x} ${y} ${x + s} ${y}Q${x} ${y} ${x} ${y + s}Q${x} ${y} ${x - s} ${y}Q${x} ${y} ${x} ${y - s}z`, fill, class: `nm-spark${late ? " nm-spark-late" : ""}` });
  body.appendChild(spark(18, 4.8, 2.4, "#ffd84a"));
  body.appendChild(spark(6.6, 11, 1.1, "#ffffff", true));
  body.appendChild(spark(29.8, 10, 1.3, "#ffffff"));
  body.appendChild(spark(28.4, 28.6, 0.9, light, true));
  if (mood === "thinking") {
    //: A thought bubble: three rising dots.
    for (const [x, y, r] of [[26.4, 11.6, 0.7], [28.4, 9.2, 1], [30.8, 6.4, 1.4]]) body.appendChild(make("circle", { cx: x, cy: y, r, fill: "#ffffff", opacity: 0.9, class: "nm-z" }));
  }
  if (mood === "sleepy") {
    body.appendChild(stroke("M25.4 9.6h2.2l-2.2 2.4h2.2", 0.8, "#ffffff")).classList.add("nm-z");
    body.appendChild(stroke("M28.6 5.8h1.6l-1.6 1.8h1.6", 0.7, "#ffffff")).classList.add("nm-z", "nm-z-late");
  }
  g.appendChild(body);
  svg.append(defs, g);
  watchNameMark(svg);
  return svg;
}


//: The classic globe as the companion: no limbs, it floats, and the props
//: that suit a head (headphones, reading glasses, a nightcap) sit on the
//: globe; asleep, its eyes close like any face's.
function atlasClassicFigure() {
  const figure = document.createElement("span");
  figure.className = "nm-figure nm-live atl-classic-box";
  const head = document.createElement("span");
  head.className = "nm-buddy-head";
  head.appendChild(atlasClassicMark(NMB_HEAD));
  const props = atlasMake("svg", { class: "atl-classic-props", viewBox: "0 0 36 36", width: NMB_HEAD, height: NMB_HEAD, "aria-hidden": "true", focusable: "false" });
  const phones = atlasGroup(props, "nmp nmp-headphones");
  atlasMake("path", { class: "atl-cl-band", d: "M7.2 20C6.4 4.4 29.6 4.4 28.8 20" }, phones);
  for (const x of [7.2, 28.8]) atlasMake("rect", { class: "atl-cl-cup", x: x - 2, y: 15.6, width: 4, height: 8, rx: 2 }, phones);
  const glasses = atlasGroup(props, "nmp nmp-glasses");
  for (const x of [14.2, 21.8]) atlasMake("circle", { class: "atl-cl-lens", cx: x, cy: 18.6, r: 3.1 }, glasses);
  atlasMake("path", { class: "atl-cl-rim", d: "M17.3 18.2Q18 17.2 18.7 18.2" }, glasses);
  const cap = atlasGroup(props, "nmp nmp-nightcap");
  atlasMake("path", { class: "atl-cl-cap", d: "M7.6 14C9 5 20 2.4 27 5.6C31 7.4 33.6 10 35 14.6L31.6 13.6C27 9.8 20 8.6 14 10.6C11.6 11.4 9.4 12.6 7.6 14Z" }, cap);
  atlasMake("path", { class: "atl-cl-brim", d: "M7.4 14.4C13 10.6 23 9.6 29.4 12.2" }, cap);
  atlasMake("circle", { class: "atl-cl-pom", cx: 35, cy: 15, r: 2 }, cap);
  head.appendChild(props);
  figure.appendChild(head);
  return figure;
}

//: A change of style redraws every Atlas on the page: the marks in place,
//: the companion through its own sync, the dashboard's mark and the
//: welcome's card if it is open.
function atlasRepaint() {
  for (const svg of document.querySelectorAll("svg.nm-atlas, svg.atl-rest")) {
    //: Not the shared defs (`atlasDefs`): each look keeps its gradients in a
    //: hidden `svg.nm-atlas.atl-defs` under <body>, and redrawing it made a
    //: visible 20px head at the bottom left, one more per change of look
    //: (the owner's "column of four small Atlas heads"; strayheads.js).
    if (svg.closest("#nm-buddy, #atl-rest-host") || !svg.isConnected || svg.classList.contains("atl-defs")) continue;
    //: A layer of a layered figure (the large view) is not a drawing of its
    //: own: redrawing it made a whole figure in place of each layer. The
    //: figure is redrawn once, whole (INBOX 430).
    if (svg.classList.contains("atl-layer")) {
      const box = svg.closest(".atl-figure-box");
      if (box && box.isConnected) {
        dropAnimations(box);
        box.replaceWith(atlasFigure());
      }
      continue;
    }
    const size = Number(svg.getAttribute("height")) || 20;
    svg.replaceWith(svg.classList.contains("atl-bust") ? atlasAvatar(size) : atlasDraw(size));
  }
  const buddy = document.getElementById("nm-buddy");
  if (buddy && typeof syncNameMarkBuddy === "function") {
    delete buddy.dataset.seed;
    syncNameMarkBuddy();
  }
  if (typeof paintDashEmblem === "function") paintDashEmblem();
  document.dispatchEvent(new Event("atlas-repainted"));
}

// --- moods that follow the app ------------------------------------------------
//: Calm at rest; thinking while a chat turn runs, and determined if it runs
//: long; happy with a nod when it lands; surprised, then worried, when it
//: fails; proud when a note is saved; worried at an error; delighted with a
//: spin at a streak; sleepy after ten idle minutes or in the small hours;
//: a hello and a wave the first time the notebook is opened in a session;
//: and a poke gets a giggle, a blush or a heart. Every Atlas on the page
//: changes together, in place, so the change is an eased transition rather
//: than a redraw.
let atlasMoodNow = "calm";
let atlasMoodTimer = 0;
let atlasLastInput = Date.now();
//: Woken by a poke, Atlas stays up this long before it may doze again, so a
//: wake is a wake and not a flicker back to sleep on the next minute's tick.
let atlasAwakeUntil = 0;
const ATLAS_WAKE_MS = 2400;
const ATLAS_AWAKE_HOLD_MS = 45 * 1000;
const ATLAS_DOZE_MS = 3000;

//: Sleepy only once nobody has been about for a while: ten minutes by day, three in the small hours. The small hours
//: used to be sleepy whatever you did, so a woken Atlas dozed again 45 s later while you worked (the owner, 2026-11-04,
//: about 2:40 am: "atlas always just instantly falls back asleep even when I wake it").
function atlasRestingMood() {
  if (Date.now() < atlasAwakeUntil) return "calm";
  const quiet = new Date().getHours() < 5 ? 3 : 10;
  return Date.now() - atlasLastInput > quiet * 60 * 1000 ? "sleepy" : "calm";
}
//: The blink's pending timer, the rig's trace when a sweep records one
//: (`atlasluster.js` sets `rigTrace` to an array and reads it back), and the
//: pending ease of an act (`setAtlasMood`). Here, at boot, because
//: `setAtlasMood` runs before atlas-motion.js (the blink and the rig) loads.
const atlasState = { blinkTimer: 0, rigTrace: null, easeTimer: 0 };
//: The mood drift's clock and memory (`atlasDrift`), here for the same reason.
const atlasDriftState = { timer: 0, searchTimer: 0, recent: [], changedAt: 0 };


//: `easeMs` turns a mood change into a slow cross-fade (`.atl-easing`, whose fade the CSS gives a fixed
//: length) rather than the quick step every other change takes: waking and dozing are the two that
//: should never snap. **No length is written** (INBOX 1778 d): a `--atl-ease` custom property was set on
//: every Atlas svg here, and nothing in any stylesheet read it; an unregistered custom property restyles
//: the whole drawing, so each eased mood paid it for nothing (about 20 svgs and 790 elements: median 169ms
//: of forced style at 4x CPU, against 21ms for the class alone).
//: `backEaseMs` eases the return to the resting mood when `forMs` runs out,
//: for a mood that should settle rather than snap (a poke's reaction).
function setAtlasMood(mood, forMs = 0, { quiet = false, easeMs = 0, backEaseMs = 0 } = {}) {
  const next = ATLAS_MOODS[mood] ? mood : "calm";
  clearTimeout(atlasMoodTimer);
  atlasMoodTimer = 0;
  if (next !== atlasMoodNow) atlasDriftState.changedAt = Date.now();
  atlasMoodNow = next;
  if (!quiet && typeof nameMarkBuddyCue === "function") nameMarkBuddyCue(ATLAS_MOODS[next].cue);
  const marks = [...document.querySelectorAll(".nm-atlas:not([data-atl-rest])")];
  clearTimeout(atlasState.easeTimer);
  //: **The ease is written inside `apply`, after the hand-over has read.**
  //: `nameMarkBuddyBlend` reads where every part is before the change; the
  //: ease's class and custom property written first made that read settle
  //: style on its own, then the change settled it again (a mood's return at
  //: 4x CPU: two restyles of 160 to 210ms in one timer, INBOX 1534).
  const apply = () => {
    for (const svg of marks) {
      svg.classList.toggle("atl-easing", !!easeMs);
    }
    if (easeMs) {
      atlasState.easeTimer = setTimeout(() => {
        for (const svg of document.querySelectorAll(".nm-atlas.atl-easing")) svg.classList.remove("atl-easing");
      }, easeMs + 100);
    }
    for (const svg of marks) {
      //: The classic globe draws a mood rather than easing into one.
      if (svg.classList.contains("atl-classic")) svg.replaceWith(atlasClassicMark(Number(svg.getAttribute("width")) || 20, next));
      else atlasApply(svg, next);
    }
  };
  //: **A mood's move hands back, never snaps** (INBOX 600, the owner: "when
  //: I click on atlas in the enlarged view, it might sway or do something
  //: for a couple seconds but will then snap still"). A poke's mood runs a
  //: loop on the figure's box and its tail (a giggle, a hop, a sway, a
  //: wag); the mood's end took the loop away and every part landed at rest
  //: in one frame (atlas600-still.js: the tail's stars 11 to 59px in a
  //: frame). Each part a loop leaves is eased from where it is into what
  //: now moves it, over 0.7s (`nameMarkBuddyBlend`, the companion's own
  //: hand-over), in every layered figure on screen.
  //: Not the corner figure while a modal covers it (INBOX 1587): drawn at
  //: opacity 0, its hand-over is never seen, and its read settled the open
  //: overlay's whole restyle (251 to 300ms at 4x CPU with Settings open).
  const hidden = nameMarkBuddyBehindCover() ? document.getElementById("nm-buddy") : null;
  //: Nor while it waits hidden for its first perch (`nmb-away`, INBOX 1657): the boot mood's hand-over read 80 to
  //: 107ms of the page's layout at 4x CPU for an ease nobody saw.
  const boxes = [...document.querySelectorAll(".atl-figure-box:not(.atl-off)")].filter((box) => !hidden?.contains(box) && !box.closest("#nm-buddy.nmb-away"));
  //: **And never the first to read an arriving page** (a30v's found list):
  //: the blend's read of every part, inside `uiSettlingUntil`, paid the new
  //: tab's whole restyle; the change waits the few hundred ms to its end.
  const settling = (window.uiSettlingUntil || 0) - performance.now();
  //: **Not on a slow machine** (`data-atlas-lite`, atlas-life.js's frame budget): the hand-over reads
  //: every part before the change and after it, two settles of a page the rig keeps dirty, 222 to
  //: 282ms of the 255 to 347ms a mood change cost at 4x CPU. A snap is cheaper than the stall.
  const lite = document.documentElement.hasAttribute("data-atlas-lite");
  //: **And on a page a frame has drawn** (INBOX 1667: `atlas.js:3677` 100ms of forced layout at 4x): a mood
  //: timer lands between the page's writes and its frame, and the hand-over's first read paid for them.
  //: Each call has its own chain and a chain on a dirty page is longer, so a newer mood's shorter chain
  //: could land first and the older one then overwrite it: only the newest call's chain applies. A hidden
  //: tab has no frames to wait for, so it applies at once.
  const seq = (setAtlasMood.seq = (setAtlasMood.seq || 0) + 1);
  const latest = () => seq === setAtlasMood.seq && apply();
  if (boxes.length && !lite && !document.hidden) setTimeout(() => seq === setAtlasMood.seq && nmb.afterClean(() => nameMarkBuddyBlend(boxes, latest, 700), 14, latest, 160), Math.max(0, settling + 20));
  else apply();
  if (next === "surprised" && forMs > 2000) {
    //: A failure startles first, then worries until it has passed.
    atlasMoodTimer = setTimeout(() => setAtlasMood("worried", forMs - 900, { quiet: true }), 900);
  } else if (next === "thinking") {
    //: A turn that runs long gets a set jaw.
    atlasMoodTimer = setTimeout(() => setAtlasMood("determined", 0, { quiet: true }), 9000);
  } else if (forMs) {
    atlasMoodTimer = setTimeout(() => {
      const rest = atlasRestingMood();
      setAtlasMood(rest, 0, { easeMs: rest === "sleepy" ? ATLAS_DOZE_MS : backEaseMs });
    }, forMs);
  }
  if (next === "happy" && forMs) atlasPlay("nod", 1000);
}

//: A one-off move on every Atlas on the page (a nod, a spin, a hop, a
//: wave): a class that comes off when it has played. **Restarted by a frame,
//: not by a read** (INBOX 1575): it took the class off, read a box to settle
//: style, and put it back, and the read was the first one after a tab flip
//: (the arriving page's whole restyle, in a click). The class goes back two
//: frames on, the first of which restyles without it, so the move starts over;
//: a newer play of the same move takes over from an older one still waiting.
function atlasPlay(name, ms = 900) {
  const marks = [...document.querySelectorAll(".nm-atlas:not([data-atl-rest])")];
  const cls = `atl-play-${name}`;
  for (const svg of marks) svg.classList.remove(cls);
  if (!marks.length || document.hidden) return;
  //: Not while the page scrolls under the companion (`atlasRigFrame.held`, atlas-motion.js): a nod on the SVG head re-laid
  //: out its skin, edge and hair paths on every scroll frame; it plays once the hold has ended.
  if (globalThis.atlasRigFrame?.held && marks.some((svg) => svg.closest("#nm-buddy"))) {
    setTimeout(() => atlasPlay(name, ms), 250);
    return;
  }
  const turns = (atlasPlay.turns ||= {});
  const turn = (turns[name] = (turns[name] || 0) + 1);
  afterFrames(() => {
    if (turns[name] !== turn) return;
    for (const svg of marks) if (svg.isConnected) svg.classList.add(cls);
    setTimeout(() => {
      for (const svg of marks) svg.classList.remove(cls);
    }, ms);
  }, 2);
}

//: App events by name, for the callers that are not a chat turn.
function atlasOn(event) {
  if (event === "saved") {
    setAtlasMood("proud", 2600, { quiet: true });
    atlasPlay("hop", 800);
  } else if (event === "error") {
    setAtlasMood("worried", 4000, { quiet: true });
  } else if (event === "greet") {
    setAtlasMood("happy", 3600, { quiet: true });
    atlasPlay("wave", 1600);
    if (typeof nameMarkBuddyAct === "function" && document.getElementById("nm-buddy")) nameMarkBuddyAct("wave");
    window.atlasMicroCast?.();
  } else if (event === "streak") {
    setAtlasMood("delighted", 3600);
    atlasPlay("spin", 900);
  } else if (event === "done") {
    setAtlasMood("proud", 2800, { quiet: true, backEaseMs: 1200 });
  } else if (event === "found" || event === "nothing") {
    //: A search as you type answers every key: only the last one in 1.5s.
    clearTimeout(atlasDriftState.searchTimer);
    atlasDriftState.searchTimer = setTimeout(() => {
      if (atlasMoodNow === "calm" || atlasMoodNow === "curious") setAtlasMood(event === "found" ? "happy" : "confused", 2600, { quiet: true, backEaseMs: 1200 });
      //: And the companion's body, whoever it is (INBOX 1581, `NMB_MIND.saw`).
      nameMarkBuddyReact(event);
    }, 1500);
  }
}

//: **A calm Atlas does not hold one face for minutes** (INBOX 742, the
//: owner: "atlas doesnt seem to change emotions alot if at all"; 2026-10-10:
//: "I barely get to see atlas change expression"). Measured before
//: (companiondepth2.js companionmoods, three minutes as the companion with a save, an error
//: and the chat box in them): see the commit. Its moods came only from app
//: events, so a session of reading and browsing showed one face. Now, every
//: 35 to 75 seconds while it is calm, seen and has not changed for 20
//: seconds, it passes through a nearby mood for 4 to 8 seconds and eases
//: back: curious, pleased, bashful, proud, fond, a laugh, a thought; at
//: night drowsier ones. Never one of the last two, never on a hidden tab or
//: behind the lock. One timer, one mood change a minute at most.
//: **The day has four parts** (INBOX 1581, the owner: "more behaviour and npc
//: improvements"): bright and curious in the morning, thoughtful in the
//: afternoon, softer in the evening, drowsy at night, and the drift comes
//: less often as the day winds down (`atlasDriftState.pace`). The part of the day
//: is `atlasDriftState.phase(hour)`, which the small moves (atlas-micro.js)
//: and the companion's energy (avatars.js) read too.
const ATLAS_DRIFT_POOL = {
  morning: [["curious", 3], ["happy", 3.4], ["proud", 1.1], ["laughing", 0.7], ["shy", 1], ["thinking", 0.7]],
  afternoon: [["thinking", 2.2], ["curious", 2.6], ["happy", 2.4], ["proud", 1.4], ["shy", 1], ["love", 0.5]],
  evening: [["happy", 2.4], ["love", 1.3], ["shy", 1.8], ["curious", 1.6], ["thinking", 0.7], ["sleepy", 0.6]],
  night: [["sleepy", 2], ["curious", 1.5], ["happy", 1], ["shy", 1], ["love", 0.5]],
};
atlasDriftState.pace = { morning: 0.85, afternoon: 1, evening: 1.15, night: 1.3 };
//: L180: a drift every 20 to 40 s (it was 35 to 75) and 8 s of calm after a face change (it was 20), so with the small
//: expressions (atlas-micro.js) a still figure changes its face 3 or more times a minute.
atlasDriftState.gap = (phase) => (20000 + Math.random() * 20000) * atlasDriftState.pace[phase];
atlasDriftState.coolMs = 8000;
atlasDriftState.phase = (hour) => (hour >= 22 || hour < 6 ? "night" : hour < 11 ? "morning" : hour < 17 ? "afternoon" : "evening");
function atlasDrift() {
  const phase = atlasDriftState.phase(new Date().getHours());
  atlasDriftState.timer = setTimeout(atlasDrift, atlasDriftState.gap(phase));
  if (document.documentElement.hasAttribute("data-atlas-hidden") || atlasMoodNow !== "calm" || Date.now() - atlasDriftState.changedAt < atlasDriftState.coolMs) return;
  //: Not at rest (owner decision Q10): a mood is two face changes, 40 layouts; the next input ends the rest (`atlasTailCalm.rest`).
  if (globalThis.atlasTailCalm?.rest.on) return;
  if (!document.querySelector(".nm-atlas")) return;
  const pool = ATLAS_DRIFT_POOL[phase].filter(([mood]) => !atlasDriftState.recent.includes(mood));
  let r = Math.random() * pool.reduce((sum, [, w]) => sum + w, 0);
  let pick = pool[0][0];
  for (const [mood, w] of pool) {
    r -= w;
    if (r <= 0) {
      pick = mood;
      break;
    }
  }
  atlasDriftState.recent = [pick, ...atlasDriftState.recent].slice(0, 2);
  setAtlasMood(pick, 4000 + Math.random() * 4000, { quiet: true, backEaseMs: 1200 });
}
atlasDriftState.timer = setTimeout(atlasDrift, 30000);

//: A streak is celebrated once a day, from the dashboard's own count.
function atlasStreak(days) {
  if (!(days >= 3)) return;
  const today = new Date().toDateString();
  try {
    if (prefs.get("atlas-streak-seen", null) === today) return;
    prefs.set("atlas-streak-seen", today);
  } catch (e) {
    // Celebrated this once without remembering it.
  }
  atlasOn("streak");
}

//: **Input is only recorded, never reacted to.** This listener used to set
//: "surprised" for 700ms whenever Atlas was sleepy, so in the small hours
//: (sleepy is the resting mood before 5am) every click anywhere, and every
//: auto-repeat of a held Ctrl, startled every Atlas on the page and snapped
//: it back: three owner reports of a face that flickered for no reason
//: (measured: Ctrl held, 13 of 40 frames surprised). A held key's repeats
//: and a modifier on its own are not somebody coming back, so they do not
//: count as input either. Waking is `atlasWake`'s, on a poke of Atlas itself
//: or on the minute's tick once somebody is back.
const ATLAS_MODIFIER_KEYS = new Set(["Control", "Shift", "Alt", "Meta", "AltGraph", "CapsLock", "Fn", "OS"]);
for (const type of ["pointerdown", "keydown"]) {
  document.addEventListener(type, (event) => {
    if (event.repeat || ATLAS_MODIFIER_KEYS.has(event.key)) return;
    atlasLastInput = Date.now();
  }, { passive: true, capture: true });
}

//: Sleepy to calm over `ATLAS_WAKE_MS`, then awake for at least
//: `ATLAS_AWAKE_HOLD_MS` before the resting mood may be sleepy again.
//: `easeMs` is shorter when it is asked for something (the large view's acts). Woken again within a quarter of an
//: hour, it stays up longer each time (45 s, 90 s, 3, 6, then 10 minutes): roused often, it is properly awake.
function atlasWake(easeMs = ATLAS_WAKE_MS) {
  const now = Date.now();
  atlasLastInput = now;
  atlasWake.recent = (atlasWake.recent || []).filter((t) => now - t < 15 * 60 * 1000).concat(now);
  const hold = Math.min(10 * 60 * 1000, ATLAS_AWAKE_HOLD_MS * 2 ** (atlasWake.recent.length - 1));
  atlasAwakeUntil = now + easeMs + hold;
  if (atlasMoodNow === "sleepy") setAtlasMood("calm", 0, { quiet: true, easeMs });
}

setInterval(() => {
  const rest = atlasRestingMood();
  if (atlasMoodNow === "calm" && rest === "sleepy") setAtlasMood("sleepy", 0, { easeMs: ATLAS_DOZE_MS });
  //: Back from away: input since it dozed, and not the small hours.
  else if (atlasMoodNow === "sleepy" && rest === "calm") atlasWake();
}, 60 * 1000);

//: A poke: a giggle, a blush, a heart or a delighted wiggle, for a moment.
const ATLAS_POKES = ["laughing", "shy", "love", "delighted", "curious"];
const ATLAS_POKE_HOLD_MS = 3800;
const ATLAS_POKE_BACK_MS = 1200;
let atlasPokeIndex = 0;
document.addEventListener("click", (event) => {
  const mark = event.target.closest?.(".nm-atlas");
  if (!mark || ["thinking", "determined"].includes(atlasMoodNow)) return;
  //: A sleeping Atlas poked wakes slowly; the giggle is for one already up.
  if (atlasMoodNow === "sleepy") {
    atlasWake();
    return;
  }
  //: Not in a fixed order: the next one is any other, so taps do not read as
  //: a loop (INBOX 705).
  atlasPokeIndex = (atlasPokeIndex + 1 + Math.floor(Math.random() * (ATLAS_POKES.length - 1))) % ATLAS_POKES.length;
  //: Held long enough to read (it snapped back after 1.8s, the companion's
  //: report), then eased back over 1.2s rather than cut.
  setAtlasMood(ATLAS_POKES[atlasPokeIndex], ATLAS_POKE_HOLD_MS, { quiet: true, backEaseMs: ATLAS_POKE_BACK_MS });
});

//: Errors (an error toast) worry it; the first unlock of a session greets.
if (typeof MutationObserver === "function") {
  const toasts = document.getElementById("toast-box");
  if (toasts) {
    new MutationObserver((records) => {
      for (const record of records) {
        for (const node of record.addedNodes) {
          if (node.classList?.contains("error")) atlasOn("error");
        }
      }
    }).observe(toasts, { childList: true });
  }
  const lock = document.getElementById("lock-overlay");
  if (lock) {
    let greeted = false;
    const watch = new MutationObserver(() => {
      if (greeted || !lock.classList.contains("hidden")) return;
      greeted = true;
      watch.disconnect();
      setTimeout(() => atlasOn("greet"), 900);
    });
    watch.observe(lock, { attributes: true, attributeFilter: ["class"] });
  }
}

//: A sentence in the chat's box: Atlas leans in to listen.
document.addEventListener("focusin", (event) => {
  if (event.target?.id === "chat-input" && atlasMoodNow === "calm" && !(globalThis.atlasTailCalm?.rest.on)) setAtlasMood("curious", 2400, { quiet: true });
});

// --- the character interface ---------------------------------------------------
if (typeof registerCharacter === "function") {
  registerCharacter({
    name: "atlas",
    matches: (seed) => (typeof isAtlasSeed === "function" ? isAtlasSeed(seed) : String(seed || "").trim().toLowerCase() === "atlas"),
    make: (seed) => ({
      kind: "atlas",
      seed,
      mark: (size) => atlasDraw(size),
      figure: () => atlasFigure(),
      poses: ["stand", "sit", "hang", "float", "lean"],
      moods: Object.keys(ATLAS_MOODS),
    }),
  });
}

//: The avatar hosts in the markup are dressed once the page is parsed;
//: atlas.js loads at the end of the body, so the document is usually ready
//: already.
onDomReady(() => atlasDressMarks());

//: A task of its own, so the files' parse and this are two long tasks, not one;
//: and then one task a job, in call order (INBOX 1657: all seven in one task
//: were 161ms at 4x CPU, 47ms of it forced layout), so a frame can land
//: between them.
//: **Named, and no job inside it** (INBOX 1741, the owner's log: `inline TimerHandler:setTimeout 290ms`
//: after the dashboard opened; LoAF cannot name an anonymous arrow, and the first job ran inside it: the
//: chat heads' dressing, 60ms of the 65 at 6x CPU). The task only opens the queue; the first job is the
//: next task, so the arrival's own timer holds the page for a few lines only.
function charactersArrived() {
  //: The bundle's sheet (characters-lazy.css, L-world-class-364) is in before the first face is drawn: a figure built a frame ahead of its rules shows every layer at once.
  //: The cue sheet holds companion rules too (the large view's pace, a remark's press), so it comes with the bundle, Atlas drawn or not.
  atlasSheet();
  const sheet = typeof lazyFileLoads === "object" ? lazyFileLoads.get("/css/characters-lazy.css") : null;
  (sheet || Promise.resolve()).then(() => setTimeout(function charactersArrivedTask() {
    charactersLoaded = true;
    const jobs = [...characterWaiters].map((fn) => [fn, []]);
    for (const [name, args] of characterBacklog) jobs.push([name, args]);
    characterWaiters.clear();
    characterBacklog.clear();
    const step = () => {
      const job = jobs.shift();
      if (!job) {
        document.dispatchEvent(new Event("characters-painted"));
        return;
      }
      runCharacterJob(typeof job[0] === "string" ? window[job[0]] : job[0], job[1]);
      setTimeout(step, 0);
    };
    setTimeout(step, 0);
  }, 0));
}

//: **Older replies wear their face at rest** (D9, s58left3-1110). A chat
//: reply's corner mark is Atlas's tiny head: 161 nodes, so a long chat held
//: tens of thousands of them for a picture that does not move (faces under
//: 28px are never watched, `watchNameMark`). Only the newest reply keeps the
//: drawn head (it takes the mood changes and the poke); every older one is
//: an `<svg><use></svg>` of one shared copy per look, mood and size, kept in
//: a hidden host: 2 nodes a reply, the same picture. The copy is a clone of
//: the head being retired, so it looks exactly as that head did; it is
//: frozen (`data-atl-rest`: `setAtlasMood` and `atlasPlay` skip it) and
//: redrawn with the others on a change of look (`atlas-repainted`). Wrapped
//: whole and exporting nothing, so it adds no global name.
//: rest-begin
(() => {
  const sources = new Map();
  let made = 0;

  function host() {
    let el = document.getElementById("atl-rest-host");
    if (!el) {
      el = document.createElement("div");
      el.id = "atl-rest-host";
      el.className = "atl-rest-host";
      el.setAttribute("aria-hidden", "true");
      document.body.appendChild(el);
    }
    return el;
  }

  function restFace(live) {
    const width = live.getAttribute("width");
    const height = live.getAttribute("height");
    const key = `${live.dataset.atlasLook}|${live.dataset.atlasMood}|${width}|${height}`;
    let id = sources.get(key);
    if (!id) {
      id = `atl-rest-${++made}`;
      const source = live.cloneNode(true);
      source.id = id;
      source.dataset.atlRest = "";
      host().appendChild(source);
      sources.set(key, id);
    }
    const face = atlasMake("svg", { class: "atl-rest", width, height, "aria-hidden": "true", focusable: "false" });
    atlasMake("use", { href: `#${id}`, width, height }, face);
    return face;
  }

  function retireOlder() {
    const bubbles = document.querySelectorAll("#chat-messages .msg.assistant");
    const newest = bubbles[bubbles.length - 1];
    for (const face of document.querySelectorAll("#chat-messages .msg.assistant .msg-avatar > svg.atl-tiny")) {
      if (!newest.contains(face)) face.replaceWith(restFace(face));
    }
  }

  //: Each reply paints its head through `paintAssistantAvatar` once it is in
  //: the page, so that is the moment the ones before it are retired: no
  //: observer of its own to wake. One pass for a burst (a reopened chat).
  let queued = false;
  function retireSoon() {
    if (queued) return;
    queued = true;
    queueMicrotask(() => {
      queued = false;
      retireOlder();
    });
  }
  const paint = globalThis.paintAssistantAvatar;
  globalThis.paintAssistantAvatar = (holder, size) => {
    paint(holder, size);
    retireSoon();
  };
  //: A change of Appearance, Assistant avatar repaints every head, and heads
  //: that waited for the characters (a reopened chat) are drawn by the loader
  //: without passing through `paintAssistantAvatar`: both end in a retire.
  const repaint = globalThis.repaintAssistantAvatars;
  if (repaint) {
    globalThis.repaintAssistantAvatars = (...args) => {
      repaint(...args);
      retireSoon();
    };
  }
  document.addEventListener("characters-painted", retireSoon);

  //: A new look draws every head again: the copies are of the old look.
  document.addEventListener("atlas-repainted", () => {
    sources.clear();
    host().replaceChildren();
    retireOlder();
  });
  retireOlder();
})();
//: rest-end
