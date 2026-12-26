// avatars-draw-body.js: drawCharacter layers behind and around the body: wings, tail, hair, ears, legs, outfit
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NAME_MARK_HAIR_TONE_KINDS, NM_CHAR_HAIR_TONES, NM_HAT_BRIM, NM_NIGHTCAP_BRIM, nmHex, nmLineFor, nmLuma, nmMix } = K;
  //: One layer of `drawCharacter`: reads what the layers before it made from `ctx`, hands on what the layers after it use.
  function drawCharacterBack(ctx) {
    const { LW, back, base, beast, creature, defs, full, hairStyle, hatOn, id, line, make, outlined, pair, reading, shade, shape, skin, style, tailRoll, worn } = ctx;
    // --- behind the body: tail, wings, long hair, a mane, raised arms ---------
    K.nmRows(ctx, back, "pack");
    const wing = reading.wing || creature?.wing || null;
    if (wing) {
      const wingColour = { angel: "#ffffff", bird: nmMix(base, "#ffffff", 0.35), phoenix: "#f28e2c", dragon: nmMix(base, "#000000", 0.25), bat: "#4a3f55", fairy: "#cfe8ff", bee: "#e8f4ff", butterfly: pair.cloth[0] }[wing] || "#ffffff";
      const soft = ["fairy", "bee"].includes(wing);
      for (const [side, sx] of [["l", -1], ["r", 1]]) {
        const w = make("g", { class: `nm-wing nm-wing-${side}` }, back);
        const x0 = 32 + sx * 14;
        const span = creature?.wingSpan;
        const d = ["bat", "dragon"].includes(wing)
          ? `M${x0} 50 C${x0 + sx * 10} 38 ${x0 + sx * 24} 36 ${x0 + sx * 28} 42 C${x0 + sx * 24} 46 ${x0 + sx * 22} 50 ${x0 + sx * 24} 56 C${x0 + sx * 18} 54 ${x0 + sx * 14} 58 ${x0 + sx * 12} 62 C${x0 + sx * 8} 58 ${x0 + sx * 4} 58 ${x0} 60 Z`
          : `M${x0} 52 C${x0 + sx * 8} 36 ${x0 + sx * 24} 34 ${x0 + sx * 27} 44 C${x0 + sx * 22} 46 ${x0 + sx * 24} 52 ${x0 + sx * 19} 55 C${x0 + sx * 17} 60 ${x0 + sx * 8} 62 ${x0} 60 Z`;
        //: A kind's wider wings grow from the root they flap on; the outline keeps its width.
        const grown = span ? { transform: `translate(${x0} 56) scale(${span}) translate(${-x0} -56)`, "stroke-width": LW / span } : {};
        shape("path", { d, fill: wingColour, "fill-opacity": soft ? 0.7 : 1, ...grown }, w);
      }
    }
    const tails = {
      cat: "thin", tiger: "thin", lion: "tuft", wolf: "bushy", fox: "bushy", mouse: "thin", raccoon: "ringed", dog: "wag",
      bunny: "puff", sheep: "puff", pig: "curl", dino: "thick", dragon: "thick", monkey: "curly", bear: "puff", panda: "puff",
      hamster: "puff", deer: "puff", cow: "tuft", unicorn: "tuft", koala: "puff", shark: "thick", snake: "thick",
      otter: "thick", turtle: "thin", leafling: "puff", tideling: "thick", jackalope: "puff", moonrabbit: "puff",
    };
    const tail = beast ? creature.tail !== false && !creature.tailed && tails[reading.animal] : reading.mutant && tailRoll < 0.3 ? "thin" : null;
    if (tail && full) {
      const t = make("g", { class: "nm-tail" }, back);
      const tailColour = nmMix(base, "#000000", 0.08);
      if (tail === "puff") shape("circle", { cx: 50, cy: 70, r: 5, fill: nmMix(base, "#ffffff", 0.3) }, t);
      else if (tail === "curl") outlined("M50 66 C58 64 60 70 56 72 C52 74 52 68 57 67", tailColour, 2.2, t);
      else if (tail === "bushy" || tail === "ringed") {
        shape("path", { d: "M49 68 C58 70 64 60 62 50 C60 44 55 44 56 50 C57 58 54 62 48 62 Z", fill: tailColour }, t);
        if (reading.animal === "fox") shape("path", { d: "M62 50 C60 44 55 44 56 50 C57 52 60 53 62 50 Z", fill: "#f5f4ef" }, t);
        if (tail === "ringed") for (const y of [52, 57]) make("path", { d: `M55 ${y} L62 ${y - 1}`, stroke: "#2b2a28", "stroke-width": 2 }, t);
      } else if (tail === "thick") shape("path", { d: "M46 64 C56 66 62 72 66 80 C58 78 52 76 46 72 Z", fill: tailColour }, t);
      else if (tail === "wag") outlined("M50 66 C56 64 58 58 57 54", tailColour, 3.2, t);
      else if (tail === "curly") outlined("M50 68 C60 70 64 62 60 56 C57 52 53 56 56 59", tailColour, 2.4, t);
      else {
        outlined("M50 68 C58 70 62 64 60 56", tailColour, 2.4, t);
        if (tail === "tuft") shape("circle", { cx: 60, cy: 55, r: 2.8, fill: creature?.mane && creature.mane !== "rainbow" ? creature.mane : line }, t);
      }
    }
    K.nmRows(ctx, back, "tailed", "nm-tail");
    const toneKey = NAME_MARK_HAIR_TONE_KINDS.includes(style.hairTone) ? style.hairTone : skin.hair[((style.hairColour || 0) + (style.hair || "").length) % skin.hair.length];
    const hairColour = creature?.hairTone || NM_CHAR_HAIR_TONES[toneKey];
    //: Hair's own outline: darker than the hair, except on near-black hair,
    //: where it is a faint lighter rim so the shape holds on a dark page.
    const hairLine = nmLuma(hairColour) < 0.045 ? nmMix(hairColour, "#ffffff", 0.22) : nmMix(hairColour, "#000000", 0.45);
    const hairShade = nmMix(hairColour, "#000000", 0.24);
    Object.assign(ctx.paint, { hair: hairColour, hairline: hairLine });
    const hairLit = nmMix(hairColour, "#ffffff", nmLuma(hairColour) > 0.3 ? 0.5 : 0.32);
    const hairShape = (d, parent, fill = hairColour) => make("path", { d, fill, stroke: hairLine, "stroke-width": LW, "stroke-linejoin": "round" }, parent);
    const lock = (x, y0, y1, fill, parent) => {
      const g = make("g", {}, parent);
      make("path", { d: `M${x} ${y0} L${x} ${y1}`, stroke: hairLine, "stroke-width": 4 + LW * 2, "stroke-linecap": "round" }, g);
      make("path", { d: `M${x} ${y0} L${x} ${y1}`, stroke: fill, "stroke-width": 4, "stroke-linecap": "round" }, g);
      return g;
    };
    //: **Hair under a hat** (K25, the owner: "the hair is showing from
    //: behind the hat"): under a hat that covers the crown, nothing of the
    //: hair above its brim is drawn; under the nightcap, which comes and
    //: goes, the hair above its band is a piece of its own
    //: (`nmc-hair-crown`) that the CSS hides while the cap shows. It reaches half a unit under
    //: the band, so the two pieces overlap: edge to edge they left a pale line.
    const brimAt = creature?.gnomeHat ? NM_HAT_BRIM.gnome : NM_HAT_BRIM[worn.find((p) => NM_HAT_BRIM[p])];
    const capSlot = full && !hatOn;
    const brimLine = brimAt ? `M-40 ${brimAt} L104 ${brimAt}` : capSlot ? NM_NIGHTCAP_BRIM : "";
    if (brimLine) {
      make("path", { d: `${brimLine} L104 120 L-40 120 Z` }, make("clipPath", { id: id("hb") }, defs));
      if (!brimAt) make("path", { d: `${brimLine} L104 -40 L-40 -40 Z`, transform: "translate(0 0.5)" }, make("clipPath", { id: id("hc") }, defs));
    }
    const hairUnder = (parent, draw) => {
      if (!brimLine) return draw(parent);
      draw(make("g", { "clip-path": `url(#${id("hb")})` }, parent));
      if (!brimAt) draw(make("g", { class: "nmc-hair-crown", "clip-path": `url(#${id("hc")})` }, parent));
    };
    //: Behind the head: the back layer in the shade, a ponytail, locs, a bun.
    const backHair = (parent) => {
      if (hairStyle?.back) hairShape(hairStyle.back, parent, hairShade);
      K.nmRows(ctx, parent, "hairBehind");
      if (hairStyle?.tail) hairShape(hairStyle.tail, parent);
      if (hairStyle?.locs) for (const [x, y0, y1] of hairStyle.locs) lock(x, y0, y1, hairShade, parent);
      if (hairStyle?.backCurls) {
        for (const [cx, cy, r] of hairStyle.backCurls) make("circle", { cx, cy, r, fill: hairLine, stroke: hairLine, "stroke-width": LW * 2 }, parent);
        for (const [cx, cy, r] of hairStyle.backCurls) make("circle", { cx, cy, r, fill: hairShade }, parent);
      }
      if (hairStyle?.bun && !hatOn) {
        const [cx, cy, r] = hairStyle.bun;
        make("circle", { cx, cy, r, fill: hairColour, stroke: hairLine, "stroke-width": LW }, parent);
        make("path", { d: `M${cx - r * 0.55} ${cy + r * 0.1} C${cx - r * 0.4} ${cy - r * 0.6} ${cx + r * 0.5} ${cy - r * 0.6} ${cx + r * 0.55} ${cy}`, fill: "none", stroke: hairShade, "stroke-width": 0.9, "stroke-linecap": "round" }, parent);
        make("path", { d: `M${cx - r * 0.6} ${cy - r * 0.35} Q${cx - r * 0.2} ${cy - r * 0.85} ${cx + r * 0.3} ${cy - r * 0.8}`, fill: "none", stroke: hairLit, "stroke-width": 1.6, "stroke-linecap": "round", "stroke-opacity": 0.8 }, parent);
      }
    };
    hairUnder(back, backHair);
    if (creature?.mane && !creature.behind) {
      if (creature.mane !== "rainbow") {
        for (let i = 0; i < 12; i += 1) {
          const a = (Math.PI * 2 * i) / 12;
          make("circle", { cx: 32 + Math.cos(a) * 27, cy: 28 + Math.sin(a) * 24, r: 8, fill: creature.mane, stroke: nmMix(creature.mane, "#000000", 0.45), "stroke-width": LW }, back);
        }
      }
    }
    if (creature?.wool && !creature.behind) {
      for (let i = 0; i < 9; i += 1) {
        const a = Math.PI + (Math.PI * i) / 8;
        make("circle", { cx: 32 + Math.cos(a) * 25, cy: 26 + Math.sin(a) * 21, r: 7.5, fill: creature.wool, stroke: nmMix(creature.wool, "#000000", 0.35), "stroke-width": LW }, back);
      }
    }
    if (creature?.quills) {
      for (let i = 0; i < 9; i += 1) {
        const a = Math.PI * 0.95 + (Math.PI * 1.1 * i) / 8;
        const x = 32 + Math.cos(a) * 26;
        const y = 32 + Math.sin(a) * 26;
        make("path", { d: `M${x - 5} ${y} L${32 + Math.cos(a) * 36} ${32 + Math.sin(a) * 36} L${x + 5} ${y + 2} Z`, fill: creature.quills, stroke: nmMix(creature.quills, "#000000", 0.4), "stroke-width": LW, "stroke-linejoin": "round" }, back);
      }
    }
    K.nmRows(ctx, back, "behind");
    // Ears that stand above the head, behind it.
    const earInner = creature?.inner || nmMix(base, "#ff9da7", 0.45);
    const earColour = nmHex(creature?.ear) || base;
    const earScale = (creature?.earSize || 4) / 4;
    const ears = beast?.ears;
    if (ears === "pointy") {
      for (const sx of [-1, 1]) {
        shape("path", { d: `M${32 + sx * 13} 9 L${32 + sx * 25} -6 L${32 + sx * 26} 17 Z`, fill: earColour }, back);
        make("path", { d: `M${32 + sx * 16} 9 L${32 + sx * 23.5} 0 L${32 + sx * 24} 13 Z`, fill: earInner }, back);
      }
    } else if (ears === "round") {
      for (const sx of [-1, 1]) {
        shape("circle", { cx: 32 + sx * 20, cy: 8, r: 7.5 * earScale, fill: earColour }, back);
        make("circle", { cx: 32 + sx * 20, cy: 8.5, r: 4.2 * earScale, fill: earInner }, back);
      }
    } else if (ears === "long") {
      for (const sx of [-1, 1]) {
        shape("ellipse", { cx: 32 + sx * 11, cy: -6, rx: 5.5, ry: 14, transform: `rotate(${sx * 12} ${32 + sx * 11} 8)`, fill: earColour }, back);
        make("ellipse", { cx: 32 + sx * 11, cy: -5, rx: 2.8, ry: 10, transform: `rotate(${sx * 12} ${32 + sx * 11} 8)`, fill: earInner }, back);
      }
    } else if (ears === "tufts") {
      for (const sx of [-1, 1]) shape("path", { d: `M${32 + sx * 14} 8 L${32 + sx * 24} -3 L${32 + sx * 25} 14 Z`, fill: shade }, back);
    }
    if (creature?.eyesUp) for (const sx of [-1, 1]) shape("circle", { cx: 32 + sx * 11, cy: 8, r: 9, fill: base }, back);
    if (beast?.fin) shape("path", { d: "M26 6 C30 -6 38 -10 42 -8 C38 -2 38 2 40 6 Z", fill: shade }, back);
    if (beast?.spikes) for (const x of [18, 32, 46]) shape("path", { d: `M${x - 6} ${x === 32 ? 5 : 8} L${x} ${x === 32 ? -6 : -2} L${x + 6} ${x === 32 ? 5 : 8} Z`, fill: beast.spikes }, back);
    if (full) {
      for (const [side, d] of [["l", "M14 56 C-2 52 -6 18 6 -6"], ["r", "M50 56 C66 52 70 18 58 -6"]]) {
        const hold = outlined(d, base, 6, back, { class: `nmb-hold nmb-hold-${side}`, "data-pivot": side === "l" ? "14 56" : "50 56" });
        K.nmSleeve(ctx, hold, side, "held");
      }
    }
    Object.assign(ctx, { capSlot, earColour, ears, hairColour, hairLine, hairLit, hairShade, hairShape, hairUnder, lock });
  }

  //: One layer of `drawCharacter`: reads what the layers before it made from `ctx`, hands on what the layers after it use.
  function drawCharacterBody(ctx) {
    const { LW, base, beast, body, bodyPath, creature, earColour, ears, full, hairColour, hairLine, hairLit, hairShade, hairShape, hairStyle, hairUnder, hatOn, id, line, lock, make, mini, outlined, pair, reading, shape, style } = ctx;
    // --- legs, the body, and the arms in front ----------------------------------
    if (full) {
      const legColour = nmMix(base, "#000000", 0.1);
      const limbs = reading.limbs || creature?.limbs;
      const footColour = nmHex(beast?.foot) || legColour;
      if (creature?.shape) {
        // A ghost has no legs to stand on; its hem is its feet. A slime is its own puddle, a tree friend its own root (`nmBase`).
        K.nmBase(ctx);
      } else if (creature?.legs) {
        K.nmOwnLegs(ctx);
      } else if (limbs === "tentacles") {
        for (const [side, x] of [["l", 22], ["l", 29], ["r", 35], ["r", 42]]) {
          outlined(`M${x} 66 C${x - 3} 76 ${x + 3} 82 ${x - 1} 89`, legColour, 5, body, { class: `nmb-leg nmb-leg-${side} nm-tentacle`, "data-pivot": `${x} 66` });
        }
      } else if (limbs === "tail") {
        const g = make("g", { class: "nmb-leg nmb-leg-l nmb-leg-r", "data-pivot": "32 66" }, body);
        shape("path", { d: "M20 66 C22 80 30 84 32 86 C34 84 42 80 44 66 Z", fill: hairColour === base ? "#3fb8a8" : "#3fb8a8" }, g);
        shape("path", { d: "M32 84 L22 91 L32 88 L42 91 Z", fill: "#3fb8a8" }, g);
      } else {
        for (const [side, x] of [["l", 25.5], ["r", 38.5]]) {
          const leg = make("g", { class: `nmb-leg nmb-leg-${side}`, "data-pivot": `${x} 68` }, body);
          outlined(`M${x} 68 L${x} 84`, legColour, 7, leg);
          K.nmLegwear(ctx, leg, x, side) || shape("ellipse", { cx: x + (side === "l" ? -1.4 : 1.4), cy: 87, rx: 5.6, ry: 3.3, fill: footColour }, leg);
        }
      }
    }
    const torso = make("g", { class: "nmb-torso" }, body);
    shape("path", { d: bodyPath, fill: `url(#${id("g")})` }, torso);
    const clip = make("g", { "clip-path": `url(#${id("c")})` }, torso);
    //: People wear clothes on the lower half; creatures show a paler belly.
    const { outfit } = ctx;
    K.nmRows(ctx, clip, "marking");
    let cuff = null;
    if (outfit) {
      // The garment joins the roll, so two names on one pair and one roll still differ.
      const cloth = ctx.paint.cloth;
      const clothLine = nmLineFor(cloth);
      make("path", { d: "M0 52 C12 56 52 56 64 52 L64 92 L0 92 Z", fill: cloth }, clip);
      make("path", { d: "M0 52 C12 56 52 56 64 52", fill: "none", stroke: clothLine, "stroke-width": LW }, clip);
      if (outfit === "collar" || outfit === "suit" || outfit === "blazer") {
        make("path", { d: "M24 54 L32 66 L40 54 Z", fill: "#ffffff", stroke: clothLine, "stroke-width": 1 }, clip);
        if (outfit !== "blazer") make("path", { d: "M32 57 L30 61 L32 70 L34 61 Z", fill: "#e2574c", stroke: "#8e2a24", "stroke-width": 0.8 }, clip);
      } else if (outfit === "hoodie") {
        make("path", { d: "M22 54 C26 60 38 60 42 54", fill: "none", stroke: clothLine, "stroke-width": 1.4 }, clip);
        for (const x of [28, 36]) make("path", { d: `M${x} 58 L${x} 65`, stroke: "#f5f4ef", "stroke-width": 1.2, "stroke-linecap": "round" }, clip);
      } else if (outfit === "scoop") {
        make("path", { d: "M22 53 C26 61 38 61 42 53", fill: base, stroke: clothLine, "stroke-width": 1 }, clip);
        for (const x of [27, 32, 37]) make("circle", { cx: x, cy: x === 32 ? 59.5 : 58, r: 1, fill: "#f5f4ef" }, clip);
      } else if (outfit === "sweater") {
        //: A ribbed hem and ribbed cuffs (the arms draw them below): two faint
        //: lines were the tee at 64 px (INBOX 1696 r).
        const rib = nmMix(cloth, "#000000", 0.16);
        make("path", { d: "M0 69 C12 71 52 71 64 69 L64 92 L0 92 Z", fill: rib }, clip);
        make("path", { d: "M0 69 C12 71 52 71 64 69", fill: "none", stroke: clothLine, "stroke-width": 1 }, clip);
        for (let x = 6; x <= 58; x += 3) make("path", { d: `M${x} 72 L${x} 78`, stroke: clothLine, "stroke-width": 0.8, "stroke-opacity": 0.7 }, clip);
        cuff = { fill: rib, line: clothLine };
      } else if (outfit === "dress") {
        //: A skirt that flares past the hips to below the body (INBOX 1696 r):
        //: the tee with a white stripe said nothing of a dress. Under the arms.
        make("path", { d: "M10 60 C24 63 40 63 54 60 L60 79 C44 83 20 83 4 79 Z", fill: cloth, stroke: clothLine, "stroke-width": LW, "stroke-linejoin": "round" }, torso);
        make("path", { d: "M10 60 C24 63 40 63 54 60", fill: "none", stroke: "#f5f4ef", "stroke-width": 1.6, "stroke-linecap": "round" }, torso);
      } else if (!ctx.wear) {
        make("path", { d: "M26 54 C28 58 36 58 38 54", fill: "none", stroke: clothLine, "stroke-width": 1.2 }, clip);
      }
    } else if (!ctx.art.marking) {
      make("ellipse", { cx: 32, cy: 64, rx: 12, ry: 8.5, fill: beast?.mask && reading.animal === "penguin" ? "#f5f4ef" : "#ffffff", "fill-opacity": beast?.mask ? 0.9 : 0.28 }, clip);
    }
    K.nmGarment(ctx, clip, torso);
    if (beast?.beeStripes) for (const y of [58, 66]) make("rect", { x: 0, y, width: 64, height: 4, fill: "#2b2a28" }, clip);
    if (beast?.stripes) for (const [x, y] of [[8, 24], [56, 24], [10, 32], [54, 32]]) make("path", { d: `M${x} ${y} L${x < 32 ? x + 7 : x - 7} ${y + 1.5}`, stroke: "#2b2a28", "stroke-width": 2, "stroke-linecap": "round" }, clip);
    if (beast?.stripes) make("path", { d: "M28 6 L32 12 L36 6", fill: "none", stroke: "#2b2a28", "stroke-width": 2, "stroke-linecap": "round" }, clip);
    if (beast?.spots || reading.mutant?.spots) {
      const spotColour = beast?.spots || nmMix(base, "#000000", 0.25);
      const count = beast?.spots ? 4 : reading.mutant.spots;
      const at = [[14, 18, 5], [50, 14, 4], [48, 60, 5], [18, 62, 4], [40, 8, 3]];
      for (let i = 0; i < count; i += 1) make("circle", { cx: at[i % 5][0], cy: at[i % 5][1], r: at[i % 5][2], fill: spotColour }, clip);
    }
    if (beast?.mask && reading.animal !== "penguin") make("ellipse", { cx: 32, cy: 33, rx: 20, ry: 16, fill: beast.mask }, clip);
    if (reading.animal === "penguin") make("path", { d: "M12 36 C12 18 22 14 32 20 C42 14 52 18 52 36 C52 50 12 50 12 36 Z", fill: "#f5f4ef" }, clip);
    if (beast?.bandit) make("path", { d: "M6 26 C16 22 48 22 58 26 L58 34 C48 31 16 31 6 34 Z", fill: beast.bandit }, clip);
    if (beast?.bandages) for (const y of [14, 24, 44, 60]) make("path", { d: `M0 ${y} L64 ${y + 4}`, stroke: "#f5f1e6", "stroke-width": 3, "stroke-opacity": 0.9 }, clip);
    if (beast?.stitches) make("path", { d: "M14 16 L24 20 M16 14 L16 18 M20 16 L20 20", stroke: "#2b2a28", "stroke-width": 1 }, clip);
    // Ears on the sides of the head, in front of it.
    if (ears === "floppy") for (const sx of [-1, 1]) shape("ellipse", { cx: 32 + sx * 25, cy: 22, rx: 5.5, ry: 11, transform: `rotate(${sx * -18} ${32 + sx * 25} 22)`, fill: earColour }, torso);
    if (ears === "side") for (const sx of [-1, 1]) shape("ellipse", { cx: 32 + sx * 28, cy: 22, rx: 7, ry: 4, fill: earColour }, torso);
    if (creature?.sideEars) for (const sx of [-1, 1]) shape("path", { d: `M${32 + sx * 26} 26 L${32 + sx * (34 + creature.sideEars * 4)} 18 L${32 + sx * 26} 34 Z`, fill: base }, torso);
    if (beast?.gills) for (const sx of [-1, 1]) for (const dy of [-5, 0, 5]) outlined(`M${32 + sx * 26} ${30 + dy} L${32 + sx * 34} ${27 + dy * 1.6}`, beast.gills, 2.4, torso);
    // The front hair.
    const frontHair = (parent) => {
      if (hairStyle) {
        //: The fringe's shadow on the forehead: its own shape two units
        //: lower, in the skin's shade, clipped to the head.
        make("path", { d: hairStyle.sides || hairStyle.front, transform: "translate(0 2)", fill: nmMix(base, "#000000", 0.22), "fill-opacity": 0.45 }, make("g", { "clip-path": `url(#${id("c")})` }, parent));
        //: A shaved layer reads as the hair colour thinned over the skin.
        if (hairStyle.sides) make("path", { d: hairStyle.sides, fill: nmMix(hairColour, base, 0.35), stroke: hairLine, "stroke-width": LW * 0.6, "stroke-linejoin": "round" }, parent);
        hairShape(hairStyle.front, parent, hairStyle.shaved ? nmMix(hairColour, base, 0.3) : hairColour);
        const texture = (d, colour, width, opacity) => make("path", { d, fill: "none", stroke: colour, "stroke-width": width, "stroke-opacity": opacity, "stroke-linecap": "round", "stroke-linejoin": "round" }, parent);
        if (hairStyle.curls) {
          //: One cloud of curls with one outline round the outside: every
          //: curl's outline first, then every curl's fill over them, so the
          //: line only shows where the cloud meets the page or the face. A
          //: small arc in the shade on every other curl is the texture.
          for (const [cx, cy, r] of hairStyle.curls) make("circle", { cx, cy, r, fill: hairLine, stroke: hairLine, "stroke-width": LW * 2 }, parent);
          for (const [cx, cy, r] of hairStyle.curls) make("circle", { cx, cy, r, fill: hairColour }, parent);
          if (!mini) hairStyle.curls.forEach(([cx, cy, r], i) => {
            if (i % 2 === 0) texture(`M${cx - r * 0.5} ${cy + r * 0.1} Q${cx - r * 0.1} ${cy + r * 0.6} ${cx + r * 0.45} ${cy + r * 0.2}`, hairShade, 0.9, 0.75);
          });
        }
        if (hairStyle.frontLocs) {
          for (const [x, y0, y1] of hairStyle.frontLocs) {
            lock(x, y0, y1, hairColour, parent);
            if (!mini) for (let y = y0 + 5; y < y1; y += 6) texture(`M${x - 2} ${y} Q${x} ${y + 1.2} ${x + 2} ${y}`, hairShade, 0.8, 0.8);
          }
        }
        if (hairStyle.part) texture(hairStyle.part, hairShade, 1.1, 0.9);
        if (hairStyle.line) texture(hairStyle.line, base, 1.4, 1);
        if (!mini) for (const d of hairStyle.strands || []) texture(d, hairShade, 0.9, 0.7);
        if (hairStyle.bun && !hatOn) make("ellipse", { cx: 32, cy: 2.4, rx: 4.4, ry: 1.8, fill: pair.cloth[0], stroke: nmLineFor(pair.cloth[0]), "stroke-width": 0.8 }, parent);
        if (hairStyle.tail) make("ellipse", { cx: 52, cy: 10, rx: 2.2, ry: 3, transform: "rotate(-30 52 10)", fill: pair.cloth[0], stroke: nmLineFor(pair.cloth[0]), "stroke-width": 0.8 }, parent);
        if (hairStyle.shine) texture(hairStyle.shine, hairLit, 2.2, 0.85);
      }
    };
    hairUnder(torso, frontHair);
    if (creature?.snakeHair) for (const x of [14, 24, 34, 44, 52]) outlined(`M${x} 10 C${x - 4} 2 ${x + 4} -2 ${x} -8`, creature.snakeHair, 3, torso);
    if (creature?.topknot) shape("circle", { cx: 32, cy: 0, r: 6, fill: creature.topknot }, torso);
    K.nmRows(ctx, torso, "hairFalls");
    K.nmNeckAndBack(ctx, torso);
    //: A soft sheen on a bare crown, top left, the gloss Atlas's gel has
    //: (hair carries its own).
    if (!hairStyle && !creature?.wool && !creature?.mane) make("path", { class: "nmc-sheen", d: "M12 14 Q16 6 25 4", fill: "none", stroke: "#ffffff", "stroke-opacity": 0.55, "stroke-width": 2.2, "stroke-linecap": "round" }, torso);
    Object.assign(ctx, { cuff });
  }
  Object.assign(K, { drawCharacterBack, drawCharacterBody });
})();
