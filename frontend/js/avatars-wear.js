// avatars-wear.js: how the picked parts of a generated character are put on: colours, sleeves, legs, shoes, garments, eyes and kinds
// L-general-8500. The drawing layers (avatars-draw*.js) call these where the part belongs; the art itself is in avatars-parts.js.
(() => {
  const K = window.AvatarKit;
  const { NM_BACK, NM_BEARDS, NM_BOTTOMS, NM_EAR_THINGS, NM_EYE_TONES, NM_FACEWEAR, NM_HATS, NM_HELD, NM_MARKS, NM_NECK, NM_SHOES, NM_TONES, NM_WEAR, nmArt } = K;
  //: The sleeves today's clothes have when a costume or a new Shuffle dresses the figure; picked alone they stay as they always were, bare.
  const SLEEVES_KNOWN = { tee: "short", hoodie: "long", scoop: "short", collar: "long", sweater: "long", blazer: "long", suit: "long", dress: "short" };
  const apart = (one, two) => [1, 3, 5].reduce((sum, i) => sum + Math.abs(parseInt(one.slice(i, i + 2), 16) - parseInt(two.slice(i, i + 2), 16)), 0) > 90;

  //: One figure's colours: the garment `a` and the colour beside it `b`, the hat `h`, the neck `n`, the back `k`, the legs, and what it holds.
  //: The rows this figure has, by the name of where they go (`nmRows`): what the layers ask for, so none of them asks who it is.
  function nmPlaces({ beast, creature, full, hairStyle, hatOn, style, worn }) {
    const own = creature || {};
    const hair = hairStyle || {};
    const headwear = worn.some((p) => K.NAME_MARK_HEAD_KINDS.includes(p));
    return {
      pack: NM_BACK[style.back || own.pack]?.behind, tailed: (full || own.tailUp) && own.tailed, behind: own.behind, marking: own.marking,
      facing: own.facing, crest: !(own.capped && headwear) && own.crest,
      hairBehind: [...(hair.behind || []), ...((!hatOn && hair.tops) || [])], hairFalls: hair.falls, eyemask: worn.includes("eyemask") && NM_FACEWEAR.eyemask,
      dark: Boolean(beast?.patches || beast?.bandit || creature?.glow || nmDarkCoat(creature, style)),
    };
  }
  function nmRows(ctx, parent, place, className) {
    if (ctx.art[place]) nmArt(ctx, className ? ctx.make("g", { class: className }, parent) : parent, ctx.art[place], ctx.paint);
  }

  //: The garment worn (a creature wears one only when it was picked), its row in `NM_WEAR` and its colour.
  function garmentOf({ beast, pair, reading, style }, picked) {
    const outfit = !beast || (reading.wears && reading.clad) ? style.outfit : null;
    const wear = NM_WEAR[outfit];
    const cloth = outfit === "suit" ? "#33323a" : pair.cloth[((style.outfitColour || 0) + ((outfit || "").length & 1)) % pair.cloth.length];
    return { outfit, wear, a: picked || wear?.cloth || cloth };
  }

  function nmPalette(ctx) {
    const { base, line, pair, style } = ctx;
    const tone = (key) => NM_TONES[style[key]] || null;
    const { outfit, wear, a } = garmentOf(ctx, tone("outfittone"));
    const other = pair.cloth.find((cloth) => cloth !== a) || pair.cloth[0];
    const beside = (hex) => (apart(a, hex) ? hex : K.nmLuma(a) > 0.4 ? NM_TONES.charcoal : NM_TONES.cream);
    const extra = tone("extratone");
    const b = beside(extra || (style.outfittone ? tone("bottomtone") || NM_TONES.cream : other));
    ctx.wear = wear;
    ctx.outfit = outfit;
    ctx.art = nmPlaces(ctx);
    ctx.paint = {
      base, line, a, b, h: tone("hattone") || pair.cloth[((style.outfitColour || 0) + 1) % pair.cloth.length], n: extra || b, k: extra || b,
      legs: tone("bottomtone") || NM_TONES[wear?.legs] || (wear?.legs ? a : NM_TONES.charcoal), tie: pair.cloth[0], hg: pair.body, a2: extra || pair.cloth[0], h2: extra || pair.cloth[1], gl: extra || "#6fd3f5",
    };
    ctx.paint.cloth = K.nmPaint(wear?.under || "a", ctx.paint);
  }

  // --- arms --------------------------------------------------------------------
  //: The first `t` of a two- or three-point curve, as a path: a sleeve is the arm's own line, cut short.
  function cut(points, t) {
    const mid = (p, q) => [p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t];
    const kept = [points[0]];
    for (let row = points; row.length > 1; kept.push(row[0])) row = row.slice(1).map((p, i) => mid(row[i], p));
    return `M${kept[0].join(" ")} ${kept.length === 3 ? "Q" : "C"}${kept.slice(1).map((p) => p.join(" ")).join(" ")}`;
  }
  const sleeveOf = ({ outfit, reading, style, wear }) => style.sleeves || wear?.sleeve || (reading.wears && SLEEVES_KNOWN[outfit]) || "none";

  //: The left arm's line, hanging and held up; the right is its mirror.
  const ARMS = { rest: [[13.5, 56], [9, 61], [7.5, 67]], held: [[14, 56], [-2, 52], [-6, 18], [6, -6]] };
  function nmSleeve(ctx, arm, side, pose) {
    const points = side === "l" ? ARMS[pose] : ARMS[pose].map(([px, py]) => [64 - px, py]);
    const kind = sleeveOf(ctx);
    if (kind === "none" || !ctx.outfit) return;
    const { LW, make, paint, wear } = ctx;
    const colour = K.nmPaint(wear?.arms || (kind === "plate" ? "steel" : "a"), paint);
    const long = kind === "long" || kind === "wide";
    const [t, width] = [long ? 0.78 : 0.5, kind === "wide" ? 9.6 : 7.2];
    const line = K.nmLineFor(colour);
    const [x, y] = points[0];
    const run = (ink, wide, end) => {
      make("circle", { cx: x, cy: y, r: wide / 2, fill: ink }, arm);
      make("path", { d: cut(points, end), fill: "none", stroke: ink, "stroke-width": wide }, arm);
    };
    run(line, width + LW * 2, t + LW / 14);
    run(colour, width, t);
  }

  // --- legs and feet ----------------------------------------------------------------
  function nmLegwear(ctx, leg, x, side) {
    const { paint, shape, style, wear } = ctx;
    const bottoms = NM_BOTTOMS[style.bottoms] || (wear?.legs && !style.bottoms ? NM_BOTTOMS.trousers : null);
    if (bottoms?.leg) {
      const w = bottoms.slim ? 3.9 : 4.6;
      shape("path", { d: `M${x - w} 65 L${x - w} ${bottoms.leg} L${x + w} ${bottoms.leg} L${x + w} 65 Z`, fill: paint.legs }, leg);
    }
    const shoes = NM_SHOES[style.shoes];
    if (shoes) nmArt(ctx, leg, side === "l" ? shoes : shoes.map(([d, ...rest]) => [`@${d}`, ...rest]), paint);
    return Boolean(shoes);
  }

  //: The trousers' waist and the skirts, over the garment's foot.
  function nmBottoms(ctx, clip, torso) {
    const { LW, make, paint, style, wear } = ctx;
    const legs = paint.legs;
    const bottoms = NM_BOTTOMS[style.bottoms] || (wear?.legs && wear.legs !== "a" && !style.bottoms ? NM_BOTTOMS.trousers : null);
    if (!bottoms || wear?.long) return;
    if (bottoms.leg) make("path", { d: "M0 69.5 C12 72 52 72 64 69.5 L64 92 L0 92 Z", fill: legs, stroke: K.nmLineFor(legs), "stroke-width": LW }, clip);
    else nmArt(ctx, torso, [[bottoms.skirt, "s"], ...bottoms.hang.map(([d, fill, stroke, width]) => [d, fill, stroke.replace("b", "s"), width])], { ...paint, s: legs });
  }

  //: A new garment, over the plain fill the old ones share.
  function nmGarment(ctx, clip, torso) {
    const { paint, wear } = ctx;
    if (wear) nmArt(ctx, clip, wear.rows, paint);
    nmBottoms(ctx, clip, torso);
    if (ctx.outfit) nmArt(ctx, clip, ctx.creature?.below, paint);
    if (wear?.skirt) nmArt(ctx, torso, [[wear.skirt, "a"]], paint);
    if (wear?.hang) nmArt(ctx, torso, wear.hang, paint);
  }

  function nmNeckAndBack(ctx, torso) {
    nmArt(ctx, torso, NM_BACK[ctx.style.back]?.front, ctx.paint);
    nmArt(ctx, torso, NM_NECK[ctx.style.neck], ctx.paint);
  }

  // --- the face ----------------------------------------------------------------------
  const SHUT = ["happy", "content", "closed", "squeeze"];
  //: The eyes it was given: a picked shape wins over the mood's own, except in a passing expression; a picked colour opens shut eyes.
  function nmEyeStyle({ creature, face, passing, style }, wanted) {
    if (creature?.glow && (!face.eyes || face.eyes === "dot")) wanted = "glow";
    if (passing) return wanted;
    if (wanted === "shades" && style.noShades && !style.eyePick) return "halflid";
    return style.eyePick || (style.eyetone && SHUT.includes(wanted) ? "sparkle" : wanted);
  }

  //: The shapes and colours the first eyes did not have. Answers false for a shape it leaves to them.
  function nmEye(ctx, eye, s, [x, y, k]) {
    const { base, line, make, paint } = ctx;
    const dark = ctx.art.dark || K.nmLuma(base) < 0.12;
    const tone = NM_EYE_TONES[ctx.style.eyetone];
    const dot = (cx, cy, r, fill, ry = r) => make("ellipse", { cx, cy, rx: r * k, ry: ry * k, fill }, eye);
    const ink = K.NM_CHAR_INK;
    if (s === "glow") {
      const glow = ctx.creature.glow;
      make("rect", { x: x - 3.4, y: y - 4, width: 6.8, height: 8, rx: 2.6, fill: glow, stroke: K.nmMix(glow, "#000000", 0.45), "stroke-width": 0.8 }, eye);
      make("path", { d: `M${x - 1.4} ${y - 2} L${x + 0.6} ${y - 2}`, stroke: "#ffffff", "stroke-width": 1.4, "stroke-linecap": "round" }, eye);
      return true;
    }
    if (s === "button") {
      dot(x, y, 2.9, dark ? "#ffffff" : ink);
      return true;
    }
    const iris = tone || NM_EYE_TONES.brown;
    if (s === "almond" || s === "cat") {
      const out = x < 32 ? -1 : 1;
      make("path", { d: `M${x + out * 5.6} ${y - 1.8} C${x + out * 3} ${y - 5.4} ${x - out * 2.6} ${y - 4.8} ${x - out * 5} ${y + 1.2} C${x - out * 2} ${y + 4.4} ${x + out * 3.4} ${y + 4.4} ${x + out * 5.6} ${y - 1.8} Z`, fill: s === "cat" ? K.nmMix(iris, "#ffffff", 0.25) : "#ffffff", stroke: dark ? line : ink, "stroke-width": 1.2, "stroke-linejoin": "round" }, eye);
      if (s === "almond") dot(x, y - 0.1, 3, iris, 3.5);
      dot(x, y - 0.1, s === "cat" ? 1.2 : 1.7, ink, s === "cat" ? 3.5 : 2);
      dot(x + 1.1, y - 1.6, 0.95, "#ffffff");
      return true;
    }
    if (tone && s === "mismatch") {
      make("ellipse", { cx: x, cy: y, rx: 4.7 * k, ry: 5.2 * k, fill: "#ffffff", stroke: line, "stroke-width": 0.9 }, eye);
      dot(x, y + 0.4, 3.1, iris, 3.5);
      dot(x, y + 0.5, 1.8, ink, 2.1);
      dot(x + 1.2, y - 1.1, 1, "#ffffff");
      return true;
    }
    if (tone && ["round", "sparkle", "glossy", "wide", "dot"].includes(s)) {
      const big = s !== "round" && s !== "dot";
      const [rx, ry] = big ? [3.9, 4.8] : [3.4, 4.2];
      if (dark) make("ellipse", { cx: x, cy: y + 0.4, rx: (rx + 1.4) * k, ry: (ry + 1.2) * k, fill: "#ffffff" }, eye);
      dot(x, y + 0.4, rx, K.nmMix(tone, ink, 0.5), ry);
      dot(x, y + 0.9, rx - 0.9, tone, ry - 1);
      dot(x, y + 0.3, rx * 0.46, ink, ry * 0.46);
      dot(x, y + ry * 0.66, rx * 0.5, K.nmMix(tone, "#ffffff", 0.45), ry * 0.2);
      dot(x + rx * 0.34, y - ry * 0.34, big ? 1.6 : 1.3, "#ffffff");
      dot(x - rx * 0.42, y + ry * 0.42, 0.65, "#ffffff");
      return true;
    }
    return false;
  }

  function nmFaceParts(ctx) {
    const { creature, head, mini, paint, person, style } = ctx;
    if (creature?.noseArt) nmArt(ctx, head, creature.noseArt, paint);
    if (Array.isArray(NM_BEARDS[style.beard])) nmArt(ctx, head, NM_BEARDS[style.beard], paint);
    if (mini) return;
    if (Array.isArray(NM_MARKS[style.marks])) nmArt(ctx, head, NM_MARKS[style.marks], paint);
    if (person) nmArt(ctx, head, NM_EAR_THINGS[style.ears], paint);
  }

  //: Glasses and masks of the new kinds, moving with the face like the old ones. A mask goes under the eyes, so `drawCharacterEyes` asks for it.
  function nmFacewear(ctx, kind) {
    const rows = NM_FACEWEAR[kind];
    if (!rows) return false;
    //: These rims are drawn at a face's own height: a frog's eyes are up on its head, and a pair hung under its mouth. It wears round ones on them.
    if (ctx.creature?.eyesUp && /^(halfmoon|aviators|cateye)$/.test(kind)) return false;
    if (kind !== "eyemask") nmArt(ctx, ctx.make("g", { class: "nm-eyewear" }, ctx.head), rows, ctx.paint);
    return true;
  }

  function nmHeld(ctx, parent, kind, x, y, otherwise) {
    if (!NM_HELD[kind]) otherwise();
    else nmArt(ctx, ctx.make("g", { transform: `translate(${x} ${y})` }, parent), NM_HELD[kind], ctx.paint);
  }

  function nmHat(ctx, kind, hat) {
    const art = NM_HATS[kind];
    if (!art) return;
    if (art.behind) nmArt(ctx, ctx.back, art.behind, ctx.paint);
    if (art.falls) nmArt(ctx, ctx.full ? ctx.top : hat, art.falls, ctx.paint);
    nmArt(ctx, hat, art.rows, ctx.paint);
  }

  //: A kind with no legs of its own stands on its foot: a snowman's base, a cloud's.
  function nmBase(ctx) {
    const { base, body, creature, make, shape } = ctx;
    //: A legless kind's own foot (a coil, a tail fin): no leg layer, so nothing walks it on two.
    if (creature.stand) return nmArt(ctx, make("g", { class: "nmc-stand" }, body), creature.stand, ctx.paint);
    if (creature.shape !== "base") return;
    const foot = make("g", { class: "nmb-leg nmb-leg-l nmb-leg-r", "data-pivot": "32 66" }, body);
    if (ctx.creature.wool) for (const [x, r] of [[14, 8], [50, 8], [24, 9.5], [40, 9.5]]) shape("circle", { cx: x, cy: 80, r, fill: base }, foot);
    else shape("ellipse", { cx: 32, cy: 78, rx: 24, ry: 12, fill: base }, foot);
  }

  // --- a kind's own legs and arms (avatars-kinds.js) ------------------------------
  //: Rows drawn for the left side; the right is their mirror. Each side is its own layer, so it walks, taps and waves as any leg or arm does.
  const mirrored = (rows) => rows.map(([d, ...rest]) => [`@${d}`, ...rest]);
  function nmOwnLegs(ctx) {
    const { body, creature, make, paint } = ctx;
    const wavy = creature.limbs === "tentacles" ? " nm-tentacle" : "";
    for (const [side, x] of [["l", 25.5], ["r", 38.5]]) {
      const leg = make("g", { class: `nmb-leg nmb-leg-${side}${wavy}`, "data-pivot": `${x} 68` }, body);
      nmArt(ctx, leg, side === "l" ? creature.legs : mirrored(creature.legs), paint);
    }
  }
  const ARM_REST = { d: { l: "M13.5 56 Q9 61 7.5 67", r: "M50.5 56 Q55 61 56.5 67" }, w: 6 };
  //: A path of M, L, Q and C points, mirrored about x 32.
  const flip = (d) => {
    let i = 0;
    return d.replace(/-?[\d.]+/g, (n) => ((i += 1) % 2 ? String(64 - Number(n)) : n));
  };
  const nmArmPath = (creature, side) => {
    const own = creature?.arm;
    if (!own) return [ARM_REST.d[side], ARM_REST.w];
    return [side === "l" ? own.l : own.r || flip(own.l), own.w];
  };
  //: What ends a kind's arm (a claw, a wing).
  function nmHandArt(ctx, arm, side) {
    const { creature, paint } = ctx;
    if (creature?.hand) nmArt(ctx, arm, side === "l" ? creature.hand : mirrored(creature.hand), paint);
  }

  //: One of the figure's two front arms: the kind's own limb and what ends it, or the rest arm in its sleeve and cuff.
  function nmArm(ctx, side) {
    const { base, body, creature, cuff, make, outlined } = ctx;
    const own = creature?.arm;
    const [d, width] = nmArmPath(creature, side);
    const pivot = own?.big?.[side] || (side === "l" ? "13.5 56" : "50.5 56");
    const swung = own?.swing ? " nmc-ownswing" : "";
    const kindOfArm = `nmb-arm nmb-arm-${side}${own?.big ? " nmc-bigclaw" : ""}${own?.hideLeft ? " nmc-tailarm" : ""}${swung}`;
    //: A kind whose one "arm" is its tail has nothing on the left: an empty group holds what that hand would.
    if (own?.hideLeft && side === "l") return make("g", { class: kindOfArm, "data-pivot": pivot }, body);
    const arm = outlined(d, base, width, body, { class: kindOfArm, "data-pivot": pivot });
    if (!own) nmSleeve(ctx, arm, side, "rest");
    nmHandArt(ctx, arm, side);
    if (cuff && !own) {
      const [ax, ay, bx, by] = side === "l" ? [5, 61.9, 12.4, 65.1] : [59, 61.9, 51.6, 65.1];
      make("path", { d: `M${ax} ${ay} L${bx} ${by}`, stroke: cuff.fill, "stroke-width": 3.6 }, arm);
      for (const o of [-1.5, 1.5]) make("path", { d: `M${ax} ${ay + o} L${bx} ${by + o}`, stroke: cuff.line, "stroke-width": 0.7 }, arm);
    }
    return arm;
  }

  //: The goggles' strap: across the usual head, or cut to a kind's own outline (it stuck out past a duck's narrow head on
  //: both sides); under stalk eyes there is no head at that height, so it only joins the two lenses.
  function nmStrap({ creature, id, make, stroke }, g, [[lx, y], [rx]]) {
    if (creature?.headClear) return stroke(`M${lx} ${y} L${rx} ${y}`, g, 3, "#6b4a2f");
    if (!K.nmOutline(creature)) return stroke(`M4 ${y} L60 ${y}`, g, 3, "#6b4a2f");
    return stroke(`M-10 ${y} L74 ${y}`, make("g", { "clip-path": `url(#${id("c")})` }, g), 3, "#6b4a2f");
  }

  //: The two arms raised to a ledge (hanging, climbing); a tail-armed kind hangs by its tail alone.
  function nmHolds(ctx, back) {
    const { base, creature, make, outlined } = ctx;
    const claws = creature?.arm?.big;
    const reach = claws ? [["l", "M12 54 C-4 50 -10 34 -2 16"], ["r", "M52 54 C68 50 74 34 66 16"]] : [["l", "M14 56 C-2 52 -6 18 6 -6"], ["r", "M50 56 C66 52 70 18 58 -6"]];
    for (const [side, d] of reach) {
      const attrs = { class: `nmb-hold nmb-hold-${side}`, "data-pivot": side === "l" ? "14 56" : "50 56" };
      if (side === "l" && creature?.arm?.hideLeft) {
        make("g", attrs, back);
        continue;
      }
      const arm = outlined(d, base, 6, back, attrs);
      nmSleeve(ctx, arm, side, "held");
      //: Raised, a claw is still a claw: the same art, smaller, on the end of the arm.
      if (claws) nmHandArt(ctx, make("g", { transform: side === "l" ? "translate(-3 -23) scale(0.56)" : "translate(31.2 -23) scale(0.56)" }, arm), side);
    }
  }

  //: What a kind's silhouette row (avatars-kinds.js) changes in a layer of `drawCharacter`.
  const nmWingGrown = (creature, x0, LW) => {
    const rise = creature?.wingRise;
    //: Bigger wings stand up from the root they flap on rather than reaching out of the box; the outline keeps its width.
    return rise ? { transform: `translate(${x0} 56) scale(1 ${rise}) translate(${-x0} -56)`, "stroke-width": LW / Math.sqrt(rise) } : {};
  };
  const nmTail = (creature, tail) => creature.tail !== false && !creature.tailed && tail;
  //: A kind with its own `behind` rows draws no generic mane or wool.
  const nmRuff = (creature) => (creature?.behind ? null : creature);
  function nmStood(ctx) {
    if (ctx.creature?.shape) nmBase(ctx);
    else if (ctx.creature?.legs) nmOwnLegs(ctx);
    else return false;
    return true;
  }
  const nmEyeY = (creature) => creature?.eyeY ?? (creature?.eyesUp ? 10 : 30);
  const nmMouthY = (creature, beast, eyeY) => creature?.mouthY ?? (beast?.beak || beast?.bill ? 44 : eyeY + 11);
  //: Under stalk eyes a crooked smile reads as a mouth off the centre line, so it is drawn level.
  const nmEvenMouth = (creature, mouth) => (creature?.headClear && (mouth === "lopsided" || mouth === "smirk") ? "smile" : mouth);
  //: A kind with something where a brim would fall (stalks, a tall mantle) wears its hat higher.
  const nmHatSeat = ({ creature, make }, top) => (creature?.hatLift ? make("g", { transform: `translate(0 ${-creature.hatLift})` }, top) : top);

  //: What shut eyes and a drawn mouth are inked in: light on a dark patch, the screen's own light on a screen.
  const nmFaceInk = ({ art, creature }) => creature?.glow || (art.dark ? "#ffffff" : K.NM_CHAR_INK);

  const nmLipInk = (creature, style) => creature?.glow || (nmDarkCoat(creature, style) && !creature?.muzzle && !creature?.snout ? "#ffffff" : K.NM_CHAR_INK);
  //: A black cat's face is drawn light, or it is not there at all.
  //: Only a creature has a coat: one kept from before turned a person's mouth white.
  function nmDarkCoat(creature, style) {
    return Boolean(creature && !creature.human)
      && Boolean(K.NM_TONES[style.coat]) && K.nmLuma(K.NM_TONES[style.coat]) < 0.25;
  }
  //: Half the way between the eyes: a frog's are out in the bulges on its head.
  const nmEyeSpread = (creature, rolled) => creature?.eyeX ?? rolled;

  Object.assign(K, { nmArm, nmEyeSpread, nmFaceInk, nmLipInk, nmEvenMouth, nmHolds, nmEyeY, nmHatSeat, nmMouthY, nmRuff, nmStood, nmStrap, nmTail, nmWingGrown });
  Object.assign(K, { nmArmPath, nmHandArt, nmOwnLegs, nmBase, nmEye, nmEyeStyle, nmFaceParts, nmFacewear,
    nmGarment, nmHat, nmHeld, nmLegwear, nmNeckAndBack, nmPalette, nmRows, nmSleeve });
})();
