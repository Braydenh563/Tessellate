// avatars-draw-face.js: drawCharacter layers on the head: eyes, mouth, extras, glasses and hats
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NAME_MARK_EYEWEAR_KINDS, NAME_MARK_HAT_KINDS, NAME_MARK_HEAD_KINDS, NM_CHAR_INK, nmLineFor, nmLuma, nmMix } = K;
  //: One layer of `drawCharacter`: reads what the layers before it made from `ctx`, hands on what the layers after it use.
  function drawCharacterEyes(ctx) {
    const { base, beast, body, creature, face, hairColour, line, make, person, reading, shape, spread, style } = ctx;
    // --- the face ---------------------------------------------------------------------
    const head = make("g", { class: "nm-buddy-head" }, body);
    K.nmRows(ctx, head, "eyemask");
    K.nmRows(ctx, head, "facing");
    const eyeY = creature?.eyeY ?? (creature?.eyesUp ? 10 : 30);
    const eyes = [];
    if (creature?.oneEye || reading.mutant?.eyes === 1) eyes.push([32, eyeY - 1, 1.9]);
    else if (reading.mutant?.eyes === 3) eyes.push([32 - spread, eyeY, 1], [32 + spread, eyeY, 1], [32, eyeY - 10, 0.8]);
    else eyes.push([32 - spread, eyeY, 1], [32 + spread, eyeY, 1]);
    if (beast?.patches) for (const [x, y] of eyes) make("ellipse", { cx: x, cy: y + 1, rx: 7, ry: 8.5, transform: `rotate(${x < 32 ? 25 : -25} ${x} ${y})`, fill: beast.patches }, head);
    if (beast?.rings) for (const [x, y] of eyes) make("circle", { cx: x, cy: y, r: 8, fill: beast.rings }, head);
    if (beast?.muzzle) make("ellipse", { cx: 32, cy: 40, rx: 10.5, ry: 7.5, fill: beast.muzzle }, head);
    if (beast?.snout) {
      shape("ellipse", { cx: 32, cy: 39, rx: 6.5, ry: 4.8, fill: beast.snout }, head);
      for (const x of [30, 34]) make("ellipse", { cx: x, cy: 39, rx: 1, ry: 1.6, fill: nmMix(beast.snout, "#000000", 0.45) }, head);
    }
    //: Eyes: whites and a pupil with a catchlight read on any body colour;
    //: a light body can have the beady ones too.
    let eyeStyle = face.eyes || (beast && ["dot", "button"].includes(style.eyes) && nmLuma(base) > 0.3 ? "beady" : style.eyes === "anime" || style.eyes === "sparkle" || style.eyes === "starry" ? "sparkle" : "round");
    if (reading.flavours?.includes("scream")) eyeStyle = "wide";
    if (beast?.eyes === "alien") eyeStyle = "alien";
    if (reading.mutant?.googly) eyeStyle = "googly";
    eyeStyle = K.nmEyeStyle(ctx, eyeStyle);
    const eyesG = make("g", { class: "nm-eyes" }, head);
    const blinks = make("g", { class: "nm-blinks" }, eyesG);
    const stroke = (d, parent, width = 1.8, colour = NM_CHAR_INK) =>
      make("path", { d, fill: "none", stroke: colour, "stroke-width": width, "stroke-linecap": "round", "stroke-linejoin": "round" }, parent);
    const heart = (x, y, r, colour, parent, cls) =>
      make("path", { class: cls, d: `M${x} ${y + r * 0.9} C${x - r * 1.6} ${y - r * 0.2} ${x - r * 0.9} ${y - r * 1.3} ${x} ${y - r * 0.4} C${x + r * 0.9} ${y - r * 1.3} ${x + r * 1.6} ${y - r * 0.2} ${x} ${y + r * 0.9} Z`, fill: colour }, parent);
    const star = (x, y, r, colour, parent, cls) => {
      const pts = [];
      for (let i = 0; i < 10; i += 1) {
        const a = -Math.PI / 2 + (Math.PI * i) / 5;
        const rr = i % 2 ? r * 0.45 : r;
        pts.push(`${(x + Math.cos(a) * rr).toFixed(2)},${(y + Math.sin(a) * rr).toFixed(2)}`);
      }
      return make("polygon", { class: cls, points: pts.join(" "), fill: colour, stroke: nmMix(colour, "#000000", 0.4), "stroke-width": 0.7, "stroke-linejoin": "round" }, parent);
    };
    const winkLeft = reading.flavours?.includes("wink");
    eyes.forEach(([x, y, k], index) => {
      const eye = make("g", {}, blinks);
      const s = winkLeft && index === 0 ? "happy" : eyeStyle;
      const white = (rx, ry) => make("ellipse", { cx: x, cy: y, rx: rx * k, ry: ry * k, fill: "#ffffff", stroke: line, "stroke-width": 0.9 }, eye);
      const pupil = (r, dx = 0, dy = 0.6) => {
        make("ellipse", { cx: x + dx, cy: y + dy, rx: r * k, ry: r * 1.15 * k, fill: NM_CHAR_INK }, eye);
        make("circle", { cx: x + dx + r * 0.4 * k, cy: y + dy - r * 0.45 * k, r: 0.9 * k, fill: "#ffffff" }, eye);
      };
      const out = index === 0 ? -1 : 1;
      //: A frog's eyes sit on its head bumps: a closed or happy eye there was a
      //: dark arc on green with no eye white, so the bump gets the white.
      if (creature?.eyesUp && ["happy", "content", "closed", "squeeze"].includes(s)) white(5.2, 5.2);
      //: On a dark patch (a panda, a sloth) a closed eye is drawn in white.
      const lidInk = ctx.art.dark ? "#ffffff" : NM_CHAR_INK;
      if (K.nmEye(ctx, eye, s, [x, y, k])) return;
      if (s === "squeeze") stroke(`M${x + out * 3} ${y - 3} L${x - out * 3} ${y} L${x + out * 3} ${y + 3}`, eye, 2, lidInk);
      else if (s === "happy" || s === "content") stroke(`M${x - 3.6} ${y + 1.2} Q${x} ${y - (s === "content" ? 2 : 3.6)} ${x + 3.6} ${y + 1.2}`, eye, 2, lidInk);
      else if (s === "closed") stroke(`M${x - 3.6} ${y - 0.6} Q${x} ${y + 3} ${x + 3.6} ${y - 0.6}`, eye, 2, lidInk);
      else if (s === "beady" && !beast?.patches) pupil(2.8, 0, 0);
      else if (s === "heart") heart(x, y, 4.2 * k, "#e8364f", eye);
      else if (s === "star") star(x, y, 5 * k, "#f5c518", eye);
      else if (s === "x") stroke(`M${x - 3} ${y - 3} L${x + 3} ${y + 3} M${x + 3} ${y - 3} L${x - 3} ${y + 3}`, eye, 2);
      else if (s === "spiral") stroke(`M${x} ${y} m-0.8 0 a0.8 0.8 0 1 1 1.6 0 a1.8 1.8 0 1 1 -3.6 0 a2.8 2.8 0 1 1 5.6 0 a3.6 3.6 0 1 1 -7.2 0`, eye, 1.2);
      else if (s === "dollar") {
        make("circle", { cx: x, cy: y, r: 4.4, fill: "#f5c518", stroke: "#8a6d00", "stroke-width": 0.9 }, eye);
        stroke(`M${x + 1.6} ${y - 1.8} C${x - 2.6} ${y - 3} ${x - 2.6} ${y} ${x} ${y} C${x + 2.6} ${y} ${x + 2.6} ${y + 3} ${x - 1.6} ${y + 1.8} M${x} ${y - 3.4} L${x} ${y + 3.4}`, eye, 0.9, "#6b5300");
      } else if (s === "alien") make("ellipse", { cx: x, cy: y, rx: 4.6, ry: 6, transform: `rotate(${x < 32 ? 25 : -25} ${x} ${y})`, fill: NM_CHAR_INK }, eye);
      else if (s === "shades") {
        // Drawn with the eyewear below.
      } else if (s === "googly") {
        white(5, 5);
        pupil(2, (index % 2 ? 1 : -1) * 1.4, 1.2);
        const googly = eye.lastChild.previousSibling;
        //: A googly pupil rolls round its own eye (the `nm-roll` loop).
        googly?.setAttribute("class", "nm-pupil");
        googly?.style.setProperty("transform-origin", x + "px " + y + "px");
      } else if (s === "wide") {
        white(4.6, 5.4);
        pupil(1.7, 0, 0.2);
      } else if (s === "narrow" || s === "evil") {
        white(4.6, 3.4);
        pupil(2.2, index === 0 ? 0.8 : -0.8, 0.4);
        make("path", { d: `M${x - 4.9} ${y - (index === 0 ? 3.6 : 1)} L${x + 4.9} ${y - (index === 0 ? 1 : 3.6)} A4.9 3.7 0 0 0 ${x - 4.9} ${y - (index === 0 ? 3.6 : 1)} Z`, fill: base }, eye);
        //: The lid is the eye's own top, its edge in the skin's outline: a flat box wider than the eye
        //: (unshaded on a shaded face) and an ink line wider than the brow read as a second brow under
        //: the first (owner 2026-12-05, "three sets of brows").
        stroke(`M${x - 4.6} ${y - (index === 0 ? 3.3 : 1.3)} L${x + 4.6} ${y - (index === 0 ? 1.3 : 3.3)}`, eye, 1, nmLineFor(base));
      } else if (s === "halflid") {
        white(4.4, 4.8);
        pupil(2.3, 0, 1.2);
        make("path", { d: `M${x - 4.7} ${y + 0.4} A4.7 5.1 0 0 1 ${x + 4.7} ${y + 0.4} Z`, fill: base }, eye);
        stroke(`M${x - 4.4} ${y + 0.4} Q${x} ${y + 1.2} ${x + 4.4} ${y + 0.4}`, eye, 1, nmLineFor(base));
      } else if (s === "mismatch") {
        white(index ? 3.4 : 5, index ? 3.8 : 5.6);
        pupil(index ? 1.6 : 2.4);
      } else if (beast?.patches || (beast && nmLuma(base) < 0.12)) {
        //: On a dark patch or a dark coat a dark iris would vanish: whites.
        const big = s === "sparkle" || s === "glossy";
        white(big ? 5 : 4.4, big ? 5.8 : 5.2);
        pupil(big ? 3 : 2.5);
        if (big) make("circle", { cx: x - 1.2 * k, cy: y + 2 * k, r: 0.7 * k, fill: "#ffffff" }, eye);
      } else {
        //: The default eye, in Atlas's family: a big dark iris, lighter at
        //: its foot, with a large catchlight and a small one. Whites around a
        //: small pupil read as startled at every size.
        const big = s === "sparkle" || s === "glossy";
        const rx = (big ? 3.7 : 3.2) * k;
        const ry = (big ? 4.5 : 4) * k;
        make("ellipse", { cx: x, cy: y + 0.4, rx, ry, fill: NM_CHAR_INK }, eye);
        make("ellipse", { cx: x, cy: y + 0.4 + ry * 0.5, rx: rx * 0.66, ry: ry * 0.34, fill: "#6d5a86", "fill-opacity": 0.9 }, eye);
        make("circle", { cx: x + rx * 0.32, cy: y - ry * 0.32, r: (big ? 1.6 : 1.3) * k, fill: "#ffffff" }, eye);
        make("circle", { cx: x - rx * 0.42, cy: y + ry * 0.42, r: 0.65 * k, fill: "#ffffff" }, eye);
      }
      if (style.features?.includes("lashes") && !["x", "spiral", "heart", "star", "dollar"].includes(s)) {
        stroke(`M${x + (index === 0 ? -4 : 4)} ${y - 3} L${x + (index === 0 ? -6 : 6)} ${y - 5}`, eye, 1.2);
      }
    });
    if (creature?.stalks || reading.mutant?.stalks) for (const [x] of eyes) stroke(`M${x} ${eyeY - 5} L${x} ${eyeY - 14}`, head, 2, line);
    // Brows.
    const browY = eyeY - 8.5;
    const browPaths = {
      raised: (x, i) => `M${x - 3.5} ${browY + 0.5} Q${x} ${browY - 2.5} ${x + 3.5} ${browY + 0.5}`,
      sad: (x, i) => (i === 0 ? `M${x - 3.5} ${browY + 1.2} L${x + 3.2} ${browY - 1.2}` : `M${x - 3.2} ${browY - 1.2} L${x + 3.5} ${browY + 1.2}`),
      angry: (x, i) => (i === 0 ? `M${x - 3.5} ${browY - 1} L${x + 3.5} ${browY + 2}` : `M${x - 3.5} ${browY + 2} L${x + 3.5} ${browY - 1}`),
      flat: (x) => `M${x - 3.5} ${browY + 1} L${x + 3.5} ${browY + 1}`,
      dramatic: (x) => `M${x - 4} ${browY} Q${x} ${browY - 4} ${x + 4} ${browY}`,
      sly: (x, i) => (i === 0 ? `M${x - 3.5} ${browY + 1} L${x + 3.5} ${browY + 1}` : `M${x - 3.5} ${browY} Q${x} ${browY - 3} ${x + 3.5} ${browY - 1}`),
      confused: (x, i) => (i === 0 ? `M${x - 3.5} ${browY - 1.5} Q${x} ${browY - 4} ${x + 3.5} ${browY - 1.5}` : `M${x - 3.5} ${browY + 1.5} L${x + 3.5} ${browY + 0.5}`),
    };
    //: A person always has brows, weighted by presentation (heavy and
    //: straight, fine and arched, or between), in the hair's own colour
    //: taken darker; a mood's brows keep their shape and take the weight.
    browPaths.soft = (x) => `M${x - 3.6} ${browY + 0.8} Q${x} ${browY - 1.2} ${x + 3.6} ${browY + 0.8}`;
    browPaths.straight = (x, i) => (i === 0 ? `M${x - 4} ${browY + 0.6} L${x + 3.6} ${browY - 0.3}` : `M${x - 3.6} ${browY - 0.3} L${x + 4} ${browY + 0.6}`);
    browPaths.arched = (x) => `M${x - 3.8} ${browY + 1.2} Q${x - 0.5} ${browY - 2.4} ${x + 3.8} ${browY + 0.2}`;
    const browKind = face.brows || (person ? { masculine: "straight", feminine: "arched" }[reading.look] || "soft" : null);
    const browWeight = !person ? 1.6 : reading.look === "masculine" ? 2.5 : reading.look === "feminine" ? 1.3 : 1.9;
    const browInk = person ? nmMix(hairColour, "#000000", nmLuma(hairColour) > 0.2 ? 0.45 : 0.2) : NM_CHAR_INK;
    if (browKind && browPaths[browKind] && eyes.length === 2 && !creature?.headClear) {
      eyes.forEach(([x], i) => {
        const brow = stroke(browPaths[browKind](x, i), head, browWeight, browInk);
        //: Attitude: one brow up.
        if (i === 1 && style.features?.includes("raisedbrow")) brow.setAttribute("transform", `translate(0 -2.4) rotate(-8 ${x} ${browY})`);
      });
      //: A scar through the right brow: a pale nick that breaks it.
      if (style.features?.includes("scar")) stroke(`M${eyes[1][0] + 1.2} ${browY - 3.2} L${eyes[1][0] + 3.2} ${browY + 2.6}`, head, 1.3, nmMix(base, "#ffffff", 0.5));
    }
    Object.assign(ctx, { eyeStyle, eyeY, eyes, head, heart, star, stroke });
  }

  //: The cheeks sit under the eyes, or beside the mouth of a kind whose eyes stand up on stalks.
  const cheekY = (creature, eyeY) => (creature?.mouthY ? creature.mouthY - 3.5 : eyeY + 7.5);

  //: One layer of `drawCharacter`: reads what the layers before it made from `ctx`, hands on what the layers after it use.
  function drawCharacterMouth(ctx) {
    const { LW, base, beast, creature, eyeY, face, hairColour, hairLine, head, line, make, mini, reading, shape, stroke, style, worn } = ctx;
    // Cheeks: always a little blush; more when the mood or the name says so.
    const flushed = face.extras?.includes("blush") || style.features?.includes("blush") || reading.flavours?.includes("blush");
    const cheek = face.extras?.includes("greenblush") ? "#7fbf6a" : "#ff6f91";
    const cheekSize = reading.look === "feminine" ? 4.4 : 3.8;
    const cheekLift = reading.look === "masculine" && !flushed ? 0.14 : flushed ? 0.55 : 0.28;
    for (const sx of [-1, 1]) make("ellipse", { cx: 32 + sx * 16, cy: cheekY(creature, eyeY), rx: cheekSize, ry: cheekSize * 0.6, fill: cheek, "fill-opacity": cheekLift }, head);
    if (!mini && style.features?.includes("freckles")) for (const sx of [-1, 1]) for (const [dx, dy] of [[0, 0], [2.4, 1], [-2, 1.4]]) make("circle", { cx: 32 + sx * 16 + dx, cy: eyeY + 6 + dy, r: 0.55, fill: nmMix(base, "#000000", 0.4) }, head);
    if (!mini && style.features?.includes("mole")) make("circle", { cx: 41, cy: eyeY + 13, r: 0.8, fill: NM_CHAR_INK }, head);
    if (beast?.whiskers) for (const sx of [-1, 1]) for (const dy of [-1.5, 1.5]) stroke(`M${32 + sx * 12} ${40 + dy} L${32 + sx * 20} ${39 + dy * 2}`, head, 0.8, line);
    // Nose, beak or bill.
    if (beast?.beak) shape("path", { d: "M27.5 36 L32 33.5 L36.5 36 L32 41 Z", fill: beast.beak }, head);
    else if (beast?.bill) shape("path", { d: "M25 37 C25 34 39 34 39 37 C39 41 25 41 25 37 Z", fill: beast.bill }, head);
    else if (beast?.muzzle || beast?.nose || creature?.nose || creature?.bigNose) make("ellipse", { cx: 32, cy: 36.5, rx: creature?.bigNose ? 3.6 : 2.4, ry: creature?.bigNose ? 2.8 : 1.7, fill: creature?.bigNose ? nmMix(base, "#000000", 0.2) : NM_CHAR_INK }, head);
    else if (style.nose === "button") make("ellipse", { cx: 32, cy: 36.5, rx: 1.6, ry: 1.2, fill: nmMix(base, "#000000", 0.25) }, head);
    if (worn.includes("rednose")) shape("circle", { cx: 32, cy: 36.5, r: 3.4, fill: "#e8364f" }, head);
    // The mouth.
    const my = creature?.mouthY ?? (beast?.beak || beast?.bill ? 44 : eyeY + 11);
    let mouth = face.mouth || { smile: "smile", grin: "grin", toothy: "toothy", lopsided: "lopsided", bigD: "grin", buck: "buck", gap: "gap", cat3: "cat" }[style.smile] || "smile";
    if (face.loud && reading.intense) mouth = face.loud;
    if (reading.flavours?.includes("scream")) mouth = "gasp";
    if (beast?.mouth && !face.mouth) mouth = beast.mouth;
    //: Attitude: a smirk in place of a plain smile.
    if (style.features?.includes("smirk") && ["smile", "grin", "toothy", "lopsided", "cat"].includes(mouth)) mouth = "smirk";
    const inner = "#6b2238";
    const openMouth = (d) => {
      make("path", { d, fill: inner, stroke: NM_CHAR_INK, "stroke-width": 1.4, "stroke-linejoin": "round" }, head);
    };
    if (mouth === "smile") stroke(`M27 ${my - 1} Q32 ${my + 3.4} 37 ${my - 1}`, head);
    else if (mouth === "lopsided") stroke(`M27 ${my} Q33 ${my + 3} 37.5 ${my - 2}`, head);
    else if (mouth === "smirk") stroke(`M28 ${my + 0.5} Q33 ${my + 1.8} 37 ${my - 1.8}`, head);
    else if (mouth === "yum") {
      //: A smile licking its lip: the tip of a tongue at one corner.
      stroke(`M27 ${my - 1} Q32 ${my + 3.4} 37 ${my - 1}`, head);
      make("ellipse", { cx: 35.6, cy: my + 1.6, rx: 1.9, ry: 1.6, fill: "#ff7a95", stroke: NM_CHAR_INK, "stroke-width": 0.9 }, head);
    }
    else if (mouth === "frown") stroke(`M27.5 ${my + 1.6} Q32 ${my - 2} 36.5 ${my + 1.6}`, head);
    else if (mouth === "flat") stroke(`M28 ${my} L36 ${my}`, head);
    else if (mouth === "wavy") stroke(`M26.5 ${my} Q28.5 ${my - 1.8} 30.5 ${my} Q32.5 ${my + 1.8} 34.5 ${my} Q36.5 ${my - 1.8} 38 ${my}`, head, 1.5);
    else if (mouth === "cat") stroke(`M27 ${my - 1} Q29.5 ${my + 2} 32 ${my - 0.4} Q34.5 ${my + 2} 37 ${my - 1}`, head, 1.6);
    else if (mouth === "o") make("ellipse", { cx: 32, cy: my + 0.5, rx: 2.2, ry: 2.6, fill: inner, stroke: NM_CHAR_INK, "stroke-width": 1.3 }, head);
    else if (mouth === "gasp" || mouth === "yawn") make("ellipse", { cx: 32, cy: my + 1, rx: 3.4, ry: mouth === "yawn" ? 3.6 : 4.4, fill: inner, stroke: NM_CHAR_INK, "stroke-width": 1.4 }, head);
    else {
      // An open smile, with what the style or mood puts in it.
      openMouth(`M25.5 ${my - 1.5} Q32 ${my - 0.4} 38.5 ${my - 1.5} Q38 ${my + 6.5} 32 ${my + 6.5} Q26 ${my + 6.5} 25.5 ${my - 1.5} Z`);
      if (["grin", "tongue", "toothy", "gap", "buck", "evil", "teeth"].includes(mouth)) make("ellipse", { cx: 32, cy: my + 4.6, rx: 3.6, ry: 1.9, fill: "#ff7a95" }, head);
      if (mouth === "toothy" || mouth === "teeth") make("path", { d: `M26.6 ${my - 1.1} Q32 ${my - 0.2} 37.4 ${my - 1.1} L37 ${my + 1} Q32 ${my + 1.6} 27 ${my + 1} Z`, fill: "#ffffff" }, head);
      if (mouth === "buck") make("rect", { x: 29.8, y: my - 1, width: 4.4, height: 2.8, rx: 0.6, fill: "#ffffff", stroke: NM_CHAR_INK, "stroke-width": 0.6 }, head);
      if (mouth === "gap") for (const x of [28.4, 33.2]) make("rect", { x, y: my - 1, width: 2.4, height: 2.2, rx: 0.4, fill: "#ffffff" }, head);
      if (mouth === "evil" || worn.includes("fangs") || creature?.tusks) for (const x of [28.6, 35.4]) make("path", { d: `M${x - 1.3} ${my - 1} L${x} ${my + 2.4} L${x + 1.3} ${my - 1} Z`, fill: "#ffffff" }, head);
      if (mouth === "tongue") shape("ellipse", { cx: 33, cy: my + 6.6, rx: 2.6, ry: 2.6, fill: "#ff7a95", "stroke-width": 1 }, head);
    }
    if (style.accessories?.includes("lipstick")) make("path", { d: `M27 ${my - 1} Q32 ${my + 1.5} 37 ${my - 1}`, fill: "none", stroke: "#d6336c", "stroke-width": 1.2, "stroke-linecap": "round" }, head);
    if (!mini && style.accessories?.includes("stubble")) for (const [dx, dy] of [[-4, 4], [-1, 5], [2, 5], [5, 4], [-6, 2], [7, 2]]) make("circle", { cx: 32 + dx, cy: my + dy, r: 0.45, fill: nmMix(base, "#000000", 0.45) }, head);
    if (style.accessories?.includes("beard") || worn.includes("beard") || creature?.beard) {
      const beard = creature?.beard || hairColour;
      make("path", { d: `M12 ${my + 1.5} C13 ${my + 19} 51 ${my + 19} 52 ${my + 1.5} C45 ${my + 6} 38 ${my + 5} 32 ${my + 7} C26 ${my + 5} 19 ${my + 6} 12 ${my + 1.5} Z`, fill: beard, stroke: nmMix(beard, "#000000", 0.4), "stroke-width": LW, "stroke-linejoin": "round" }, head);
    }
    if (worn.includes("moustache") || style.accessories?.includes("moustache")) make("path", { d: `M32 ${my - 2.4} C29 ${my - 4.6} 24 ${my - 3.6} 23.5 ${my - 0.6} C26 ${my - 2} 29 ${my - 1} 32 ${my - 1.2} C35 ${my - 1} 38 ${my - 2} 40.5 ${my - 0.6} C40 ${my - 3.6} 35 ${my - 4.6} 32 ${my - 2.4} Z`, fill: hairColour === base ? "#2b2a33" : hairColour }, head);
    //: One earring, a small hoop low on the left.
    if (!mini && style.features?.includes("earring")) make("circle", { cx: 6.5, cy: 39, r: 1.9, fill: "none", stroke: "#e0b43a", "stroke-width": 1.2 }, head);
    //: A plaster across the bridge of the nose.
    if (style.features?.includes("plaster")) {
      const plaster = make("g", { transform: "rotate(-16 32 34.5)" }, head);
      make("rect", { x: 27.8, y: 33, width: 8.4, height: 3.2, rx: 1.3, fill: "#f3dcb8", stroke: "#b89a6c", "stroke-width": 0.6 }, plaster);
      for (const dx of [-1.2, 1.2]) make("circle", { cx: 32 + dx, cy: 34.6, r: 0.35, fill: "#b89a6c" }, plaster);
    }
    //: A short beard along the jaw, leaving the mouth clear.
    if (style.accessories?.includes("shortbeard")) make("path", { d: `M10.5 ${my - 7} C10 ${my + 6} 20 ${my + 11} 32 ${my + 11} C44 ${my + 11} 54 ${my + 6} 53.5 ${my - 7} C51 ${my + 1} 46 ${my + 5.5} 41 ${my + 7.5} C37 ${my + 9} 27 ${my + 9} 23 ${my + 7.5} C18 ${my + 5.5} 13 ${my + 1} 10.5 ${my - 7} Z`, fill: hairColour, stroke: hairLine, "stroke-width": LW * 0.7, "stroke-linejoin": "round" }, head);
    if (!mini && (style.accessories?.includes("earrings") || creature?.earrings)) for (const sx of [-1, 1]) make("circle", { cx: 32 + sx * 27, cy: 38, r: 1.6, fill: "#f5c518", stroke: "#8a6d00", "stroke-width": 0.6 }, head);
    ctx.my = my;
    K.nmFaceParts(ctx);
  }

  //: One layer of `drawCharacter`: reads what the layers before it made from `ctx`, hands on what the layers after it use.
  function drawCharacterExtras(ctx) {
    const { creature, eyeY, face, head, heart, line, make, mini, my, reading, spread, star, stroke, style, worn } = ctx;
    // --- the extras a mood brings ----------------------------------------------------
    const extras = [...(face.extras || []), ...(reading.intense ? face.louder || [] : [])].filter((extra) => !mini || ["tear", "tear2", "blush"].includes(extra));
    if (!mini && reading.flavours?.includes("doomed")) extras.push("sweat");
    //: The extras that float above the head's right move down beside it
    //: when something sits on the head, so a "zz" never lands on a crown.
    const hatted = worn.some((p) => NAME_MARK_HEAD_KINDS.includes(p)) || style.accessories?.some((bit) => NAME_MARK_HEAD_KINDS.includes(bit)) || creature?.gnomeHat;
    const fx = hatted ? 6 : 0;
    const fy = hatted ? 14 : 0;
    const drop = (x, y, cls) => make("path", { class: cls, d: `M${x} ${y - 3.2} C${x + 2.4} ${y} ${x + 2.4} ${y + 2.4} ${x} ${y + 2.4} C${x - 2.4} ${y + 2.4} ${x - 2.4} ${y} ${x} ${y - 3.2} Z`, fill: "#7cc4f0", stroke: "#3d86b8", "stroke-width": 0.7 }, head);
    if (extras.includes("tear")) drop(32 - spread - 1, eyeY + 7, "nm-tear");
    if (extras.includes("tear2")) drop(32 + spread + 1, eyeY + 7, "nm-tear nm-tear-late");
    if (extras.includes("sweat")) drop(52, 16, "nm-sweat");
    if (extras.includes("sweat2")) drop(12, 18, "nm-sweat");
    if (extras.includes("zz")) {
      const z = make("g", { class: "nm-z" }, head);
      stroke(`M${50 + fx} ${4 + fy} L${55 + fx} ${4 + fy} L${50 + fx} ${9 + fy} L${55 + fx} ${9 + fy}`, z, 1.3);
    }
    if (extras.includes("heart")) heart(54 + fx, 6 + fy, 3.4, "#e8364f", head, "nm-heart");
    if (extras.includes("spark")) star(55 + fx, 7 + fy, 4, "#f5c518", head, "nm-spark");
    if (extras.includes("question")) {
      const q = make("g", { class: "nm-q" }, head);
      stroke(`M${52 + fx} ${3 + fy} C${52 + fx} ${-1 + fy} ${58 + fx} ${-1 + fy} ${58 + fx} ${3 + fy} C${58 + fx} ${6 + fy} ${55 + fx} ${6 + fy} ${55 + fx} ${9 + fy}`, q, 1.6);
      make("circle", { cx: 55 + fx, cy: 12 + fy, r: 0.9, fill: NM_CHAR_INK }, q);
    }
    if (extras.includes("vein")) stroke("M47 11 L50 14 M50 11 L47 14 M49 9 L49 11 M52 12 L50 12", make("g", { class: "nm-vein" }, head), 1.2, "#e8364f");
    if (extras.includes("glint") || extras.includes("glint2")) star(38, my + 1, 1.8, "#ffffff", head, "nm-spark");
    if (extras.includes("stars")) for (const [x, y] of [[14, 6], [32, 0], [50, 6]]) star(x, y, 2.6, "#f5c518", head, "nm-spark nm-spark-late");
    if (extras.includes("bubble")) make("circle", { class: "nm-heart", cx: 44, cy: my + 2, r: 2.4, fill: "#cfe8ff", stroke: "#7cc4f0", "stroke-width": 0.7 }, head);
    if (extras.includes("drool")) drop(36, my + 6, "nm-sweat");
    if (extras.includes("thermometer")) {
      //: Glass stem out of the mouth, red mercury and a big red bulb at the
      //: outer end: a white stick with a red tip in the mouth was a cigarette.
      const therm = make("g", { transform: `rotate(-18 34 ${my})` }, head);
      make("rect", { x: 34, y: my - 1.1, width: 9, height: 2.2, rx: 1.1, fill: "#e6f1fb", stroke: line, "stroke-width": 0.6 }, therm);
      make("path", { d: `M38 ${my} L43 ${my}`, stroke: "#e8364f", "stroke-width": 0.9, "stroke-linecap": "round" }, therm);
      make("circle", { cx: 43.6, cy: my, r: 2.5, fill: "#e8364f", stroke: line, "stroke-width": 0.6 }, therm);
    }
  }

  //: One layer of `drawCharacter`: reads what the layers before it made from `ctx`, hands on what the layers after it use.
  function drawCharacterSpecs(ctx) {
    const { LW, body, eyeStyle, eyes, full, head, heart, make, my, star, stroke, worn } = ctx;
    // --- what it wears on its head and face --------------------------------------------
    const top = make("g", { class: "nmc-top" }, body);
    const props = worn;
    const eyewear = props.find((p) => NAME_MARK_EYEWEAR_KINDS.includes(p)) || (eyeStyle === "shades" ? "shades" : null);
    if (eyewear && eyes.length === 2 && !K.nmFacewear(ctx, eyewear)) {
      const [lx, ly] = eyes[0];
      const [rx2] = eyes[1];
      const rim = { glasses: "#2b2a33", squareglasses: "#2b2a33", monocle: "#b8860b", goggles: "#6b4a2f", threed: "#f5f4ef", starglasses: "#e36fa6", heartglasses: "#e8364f", visor: "#3fd0e0", shades: "#1c1b22" }[eyewear] || "#2b2a33";
      //: On the face, not the crown: it goes with the head's tilt and turn
      //: (K14, the owner: "the sunglasses ... dont move with the face"). A
      //: figure in shades has no eyes drawn under them, so it has closed lids
      //: of its own, shown only asleep, when the shades go up (K25b).
      if (full && eyeStyle === "shades") {
        const lids = make("g", { class: "nmc-lids" }, head);
        for (const [x, y] of eyes) stroke(`M${x - 3.6} ${y - 0.6} Q${x} ${y + 3} ${x + 3.6} ${y - 0.6}`, lids, 2);
      }
      const g = make("g", { class: "nm-eyewear" }, head);
      if (eyewear === "visor") make("rect", { x: 9, y: ly - 5, width: 46, height: 10, rx: 5, fill: "#3fd0e0", "fill-opacity": 0.75, stroke: "#1b7f8c", "stroke-width": 1.2 }, g);
      else if (eyewear === "shades") {
        for (const x of [lx, rx2]) make("path", { d: `M${x - 6} ${ly - 3.5} L${x + 6} ${ly - 3.5} L${x + 5} ${ly + 3} Q${x} ${ly + 5.5} ${x - 5} ${ly + 3} Z`, fill: rim }, g);
        stroke(`M${lx + 6} ${ly - 3} L${rx2 - 6} ${ly - 3}`, g, 1.4, rim);
        stroke(`M${lx - 3} ${ly - 1.5} L${lx - 1} ${ly - 2.5}`, g, 1, "#ffffff");
      } else if (eyewear === "monocle") {
        make("circle", { cx: rx2, cy: ly, r: 6, fill: "#ffffff", "fill-opacity": 0.15, stroke: rim, "stroke-width": 1.4 }, g);
        stroke(`M${rx2 + 4} ${ly + 5} Q${rx2 + 6} ${ly + 14} ${rx2 + 1} ${ly + 20}`, g, 0.8, rim);
      } else if (eyewear === "starglasses" || eyewear === "heartglasses") {
        for (const x of [lx, rx2]) (eyewear === "starglasses" ? star(x, ly, 7, rim, g) : heart(x, ly, 5.2, rim, g)).setAttribute("fill-opacity", "0.85");
        stroke(`M${lx + 5} ${ly - 1} L${rx2 - 5} ${ly - 1}`, g, 1.2, rim);
      } else {
        const square = eyewear === "squareglasses";
        const lens = eyewear === "threed" ? ["#e8364f", "#3b82f6"] : eyewear === "goggles" ? ["#9fd8ef", "#9fd8ef"] : ["#ffffff", "#ffffff"];
        if (eyewear === "goggles") stroke(`M4 ${ly} L60 ${ly}`, g, 3, "#6b4a2f");
        [lx, rx2].forEach((x, i) => {
          if (square) make("rect", { x: x - 6, y: ly - 5, width: 12, height: 10, rx: 2.5, fill: lens[i], "fill-opacity": 0.18, stroke: rim, "stroke-width": 1.5 }, g);
          else make("circle", { cx: x, cy: ly, r: 6.2, fill: lens[i], "fill-opacity": eyewear === "threed" ? 0.55 : 0.18, stroke: rim, "stroke-width": eyewear === "goggles" ? 2.4 : 1.5 }, g);
        });
        stroke(`M${lx + 6} ${ly - 0.5} Q32 ${ly - 3} ${rx2 - 6} ${ly - 0.5}`, g, 1.4, rim);
      }
    }
    //: A patch and a mask are on the face too, with the eyes and mouth they
    //: cover; hats stay on the crown, which does not turn (K14).
    if (props.includes("eyepatch") && eyes.length === 2) {
      const [x, y] = eyes[1];
      stroke(`M8 ${y - 9} L56 ${y + 2}`, head, 1.2, "#1c1b22");
      make("ellipse", { cx: x, cy: y, rx: 5.6, ry: 5, fill: "#1c1b22" }, head);
    }
    if (props.includes("ninjamask")) {
      make("path", { d: `M6 ${my - 5} C12 ${my - 7} 52 ${my - 7} 58 ${my - 5} L56 ${my + 12} C44 ${my + 18} 20 ${my + 18} 8 ${my + 12} Z`, fill: "#2b2a33", stroke: nmLineFor("#2b2a33"), "stroke-width": LW }, head);
      make("path", { d: "M6 14 C16 10 48 10 58 14 L58 19 C48 16 16 16 6 19 Z", fill: "#2b2a33" }, head);
    }
    Object.assign(ctx, { eyewear, props, top });
  }

  //: One layer of `drawCharacter`: reads what the layers before it made from `ctx`, hands on what the layers after it use.
  function drawCharacterHats(ctx) {
    const { LW, back, base, beast, creature, line, lock, make, outlined, pair, props, shape, star, stroke, style, top, worn } = ctx;
    const headwear = props.find((p) => NAME_MARK_HAT_KINDS.includes(p) || ["halo", "horns", "antenna", "headphones", "helmet"].includes(p));
    K.nmRows(ctx, top, "crest");
    const gold = "#f5c518";
    const goldLine = "#9a7300";
    if (props.includes("halo")) make("ellipse", { cx: 32, cy: -6, rx: 14, ry: 3.6, fill: "none", stroke: gold, "stroke-width": 2.4 }, top);
    if (props.includes("horns")) for (const sx of [-1, 1]) make("path", { d: `M${32 + sx * 14} 8 C${32 + sx * 16} 0 ${32 + sx * 20} -3 ${32 + sx * 22} -5 C${32 + sx * 22} 2 ${32 + sx * 21} 6 ${32 + sx * 19} 10 Z`, fill: "#c0392b", stroke: "#6e1f17", "stroke-width": LW, "stroke-linejoin": "round" }, top);
    if (props.includes("antenna") || beast?.antenna) {
      stroke("M32 5 L32 -8", top, 1.6, line);
      make("circle", { cx: 32, cy: -9, r: 3, fill: "#e8364f", stroke: "#7d1426", "stroke-width": 1 }, top);
    }
    if (beast?.antennae) for (const sx of [-1, 1]) {
      stroke(`M${32 + sx * 6} 6 Q${32 + sx * 10} -4 ${32 + sx * 14} -6`, top, 1.4, "#2b2a28");
      make("circle", { cx: 32 + sx * 14, cy: -6, r: 2, fill: "#2b2a28" }, top);
    }
    if (creature?.mane === "rainbow") {
      //: A rainbow forelock from the horn to the right temple (INBOX 1696 r):
      //: the strands were behind the head, and only the blue showed past its
      //: edge, a grey scythe at 64 px. One outline under all five, then the colours.
      const forelock = ["M33 3 C42 2 50 7 52 13", "M33.6 5 C43 4.4 51 9.4 53 15.2", "M34.2 7 C44 6.8 52 11.8 54 17.4", "M34.8 9 C45 9.2 53 14.2 55 19.6", "M35.4 11 C46 11.6 54 16.6 56 21.8"];
      const lock = make("g", { class: "nmc-forelock" }, top);
      for (const ink of [line, null]) forelock.forEach((d, i) => make("path", { d, fill: "none", stroke: ink || ["#e15759", "#f28e2c", "#edc949", "#59a14f", "#4e79a7"][i], "stroke-width": ink ? 2.6 + LW * 2 : 2.6, "stroke-linecap": "round" }, lock));
    }
    if (beast?.smallHorns || beast?.unihorn || beast?.bullHorns || beast?.antlers) {
      if (beast.unihorn) make("path", { d: "M28 6 L32 -14 L36 6 Z", fill: gold, stroke: goldLine, "stroke-width": LW, "stroke-linejoin": "round" }, top);
      if (beast.smallHorns) for (const sx of [-1, 1]) make("path", { d: `M${32 + sx * 10} 7 L${32 + sx * 13} -2 L${32 + sx * 16} 8 Z`, fill: beast.smallHorns, stroke: nmMix(beast.smallHorns, "#000000", 0.4), "stroke-width": LW, "stroke-linejoin": "round" }, top);
      if (beast.bullHorns) for (const sx of [-1, 1]) make("path", { d: `M${32 + sx * 20} 12 C${32 + sx * 30} 10 ${32 + sx * 32} 0 ${32 + sx * 28} -6 C${32 + sx * 28} 2 ${32 + sx * 24} 6 ${32 + sx * 18} 7 Z`, fill: "#e8dcc0", stroke: "#7a6a48", "stroke-width": LW, "stroke-linejoin": "round" }, top);
      if (beast.antlers) for (const sx of [-1, 1]) stroke(`M${32 + sx * 10} 6 L${32 + sx * 14} -8 M${32 + sx * 12.5} -3 L${32 + sx * 19} -6 M${32 + sx * 13.6} -6 L${32 + sx * 10} -12`, top, 2.4, beast.antlers);
    }
    if (beast?.tuft) outlined("M30 5 C28 -2 34 -3 32 -7", base, 2.4, top);
    if (creature?.flameCrest) for (const [x, hgt, c] of [[26, -6, "#f28e2c"], [32, -12, "#edc949"], [38, -6, "#e15759"]]) make("path", { d: `M${x - 4} 6 C${x - 4} ${hgt + 6} ${x} ${hgt + 2} ${x} ${hgt} C${x + 2} ${hgt + 4} ${x + 4} ${hgt + 6} ${x + 4} 6 Z`, fill: c }, top);
    if (worn.includes("hood")) {
      //: A hood: its shell behind the head (drawn into the back layer, so it
      //: covers long hair), its rim in front over the hair's edge.
      const hood = ctx.paint.h;
      const hoodLine = nmLineFor(hood);
      back.appendChild(make("path", { d: "M-1 38 C-3 10 14 -5 32 -5 C50 -5 67 10 65 38 C64 47 58 53 52 55 L12 55 C6 53 0 47 -1 38 Z", fill: nmMix(hood, "#000000", 0.12), stroke: hoodLine, "stroke-width": LW, "stroke-linejoin": "round" }));
      make("path", { class: "nm-hat", d: "M3 46 C-1 14 14 -1 32 -1 C50 -1 65 14 61 46", fill: "none", stroke: hoodLine, "stroke-width": 5 + LW * 2, "stroke-linecap": "round" }, top);
      make("path", { d: "M3 46 C-1 14 14 -1 32 -1 C50 -1 65 14 61 46", fill: "none", stroke: hood, "stroke-width": 5, "stroke-linecap": "round" }, top);
    }
    if (creature?.gnomeHat || headwear) {
      const kind = creature?.gnomeHat ? "gnome" : headwear;
      //: A kind with something where a brim would fall (stalks, a tall mantle) wears its hat higher.
      const lift = creature?.hatLift;
      const hat = make("g", { class: "nm-hat" }, lift ? make("g", { transform: `translate(0 ${-lift})` }, top) : top);
      const hatColour = ctx.paint.h;
      const hatLine = nmLineFor(hatColour);
      const fill = (d, colour = hatColour, lineColour = hatLine) => make("path", { d, fill: colour, stroke: lineColour, "stroke-width": LW, "stroke-linejoin": "round" }, hat);
      K.nmHat(ctx, kind, hat);
      if (kind === "hat") {
        fill("M18 8 C24 -4 30 -18 40 -22 C36 -12 44 -2 48 8 Z", "#5b4bb5", "#2d2366");
        make("ellipse", { cx: 32, cy: 8, rx: 24, ry: 4.4, fill: "#5b4bb5", stroke: "#2d2366", "stroke-width": LW }, hat);
        star(31, -2, 2.4, gold, hat);
        star(38, -10, 1.6, gold, hat);
      } else if (kind === "gnome") {
        fill("M12 12 C18 0 28 -20 38 -24 C36 -12 46 0 52 12 Z", "#e2574c", "#7d231c");
      } else if (kind === "chefhat") {
        for (const [x, y] of [[20, -4], [32, -9], [44, -4]]) make("circle", { cx: x, cy: y, r: 8, fill: "#ffffff", stroke: "#9aa0a6", "stroke-width": LW }, hat);
        fill("M16 -2 L48 -2 L47 9 C38 7 26 7 17 9 Z", "#ffffff", "#9aa0a6");
      } else if (kind === "cowboy") {
        fill("M20 6 C20 -6 26 -8 32 -4 C38 -8 44 -6 44 6 Z", "#a0714f", "#4a3020");
        make("path", { d: "M2 8 C10 14 54 14 62 8 C58 4 50 7 32 7 C14 7 6 4 2 8 Z", fill: "#a0714f", stroke: "#4a3020", "stroke-width": LW, "stroke-linejoin": "round" }, hat);
        make("path", { d: "M20 4 L44 4", stroke: "#4a3020", "stroke-width": 2 }, hat);
      } else if (kind === "partyhat") {
        fill("M22 8 L33 -18 L44 8 Z", "#e36fa6", "#7a1f4f");
        stroke("M26 -1 L40 -1 M29 -8 L37 -8", hat, 1.6, "#f5c518");
        make("circle", { cx: 33, cy: -19, r: 3, fill: gold, stroke: goldLine, "stroke-width": 1 }, hat);
      } else if (kind === "crown") {
        fill("M16 9 L14 -6 L22 1 L32 -10 L42 1 L50 -6 L48 9 Z", gold, goldLine);
        for (const x of [22, 32, 42]) make("circle", { cx: x, cy: 5, r: 1.6, fill: "#e8364f" }, hat);
      } else if (kind === "tiara") {
        //: A thin band with three points and a gem (INBOX 1696 r): the old
        //: grey triangle on the crown read as a paper hat or a fin.
        fill("M19 8 C24 5.4 40 5.4 45 8 L44.4 10.2 C39 7.8 25 7.8 19.6 10.2 Z", "#dfe6ee", "#7a8796");
        for (const d of ["M23 6.8 L25.5 0.5 L28 5.8 Z", "M29.5 5.6 L32 -5 L34.5 5.6 Z", "M36 5.8 L38.5 0.5 L41 6.8 Z"]) fill(d, "#dfe6ee", "#7a8796");
        make("circle", { cx: 32, cy: 1.2, r: 1.7, fill: "#e36fa6", stroke: "#7a1f4f", "stroke-width": 0.6 }, hat);
      } else if (kind === "tricorn") {
        fill("M4 8 C14 -6 22 -8 32 -4 C42 -8 50 -6 60 8 C48 4 16 4 4 8 Z", "#2b2a33", nmLineFor("#2b2a33"));
        make("circle", { cx: 32, cy: 1, r: 2.4, fill: "#f5f4ef" }, hat);
      } else if (kind === "cap") {
        fill("M9 12 C9 -2 20 -6 32 -6 C44 -6 55 -2 55 12 Z");
        make("path", { d: "M40 10 C50 8 62 10 66 14 C58 16 46 14 40 12 Z", fill: hatColour, stroke: hatLine, "stroke-width": LW, "stroke-linejoin": "round" }, hat);
        make("circle", { cx: 32, cy: -6, r: 1.6, fill: hatLine }, hat);
      } else if (kind === "beanie") {
        fill("M8 13 C8 -4 20 -8 32 -8 C44 -8 56 -4 56 13 Z");
        make("rect", { x: 7, y: 8, width: 50, height: 7, rx: 3.5, fill: nmMix(hatColour, "#ffffff", 0.3), stroke: hatLine, "stroke-width": LW }, hat);
        make("circle", { cx: 32, cy: -10, r: 4, fill: "#f5f4ef", stroke: "#9aa0a6", "stroke-width": LW }, hat);
      } else if (kind === "flowercrown") {
        for (const [x, y, c] of [[12, 12, "#e36fa6"], [21, 5, "#f5c518"], [32, 3, "#ffffff"], [43, 5, "#e36fa6"], [52, 12, "#f5c518"]]) {
          for (let i = 0; i < 5; i += 1) {
            const a = (Math.PI * 2 * i) / 5;
            make("circle", { cx: x + Math.cos(a) * 2.2, cy: y + Math.sin(a) * 2.2, r: 1.9, fill: c, stroke: nmMix(c, "#000000", 0.3), "stroke-width": 0.5 }, hat);
          }
          make("circle", { cx: x, cy: y, r: 1.2, fill: "#f28e2c" }, hat);
        }
      } else if (kind === "bandana") {
        //: Across the forehead, clear of the brows (at 21.5) and the eyes.
        make("path", { d: "M5 16 C14 9 50 9 59 16 L59 21 C50 14 14 14 5 21 Z", fill: "#e2574c", stroke: nmMix("#e2574c", "#000000", 0.4), "stroke-width": LW }, hat);
        make("path", { d: "M58 16 L66 12 L64 20 Z M58 19 L67 23 L60 25 Z", fill: "#e2574c", stroke: nmMix("#e2574c", "#000000", 0.4), "stroke-width": 1 }, hat);
      } else if (kind === "headband") {
        //: The karate band, white with a red sun at the front and long tails
        //: (INBOX 1696 r): it was the bandana's red band in another red.
        make("path", { d: "M5 16 C14 9 50 9 59 16 L59 20 C50 13 14 13 5 20 Z", fill: "#f5f4ef", stroke: "#8a8f99", "stroke-width": LW }, hat);
        make("circle", { cx: 32, cy: 13.4, r: 2.4, fill: "#e8364f" }, hat);
        make("path", { d: "M58 17 L67 22 L64 26 Z M58 19 L64 28 L60 30 Z", fill: "#f5f4ef", stroke: "#8a8f99", "stroke-width": 1 }, hat);
      } else if (kind === "headphones") {
        make("path", { d: "M8 30 C6 6 58 6 56 30", fill: "none", stroke: "#2b2a33", "stroke-width": 3 }, hat);
        for (const x of [4, 60]) make("rect", { x: x - 4, y: 24, width: 8, height: 13, rx: 4, fill: "#e2574c", stroke: "#2b2a33", "stroke-width": LW }, hat);
      } else if (kind === "helmet") {
        make("circle", { cx: 32, cy: 28, r: 32, fill: "#cfe8ff", "fill-opacity": 0.22, stroke: "#9aa0a6", "stroke-width": 2 }, hat);
        stroke("M12 12 Q18 6 24 5", hat, 1.6, "#ffffff");
      }
    }
    if (style.accessories?.includes("bow") || props.includes("bow")) {
      const g = make("g", { class: "nm-bow" }, top);
      make("path", { d: "M44 4 L38 0 L38 8 Z M44 4 L50 0 L50 8 Z", fill: "#e36fa6", stroke: "#7a1f4f", "stroke-width": 1, "stroke-linejoin": "round" }, g);
      make("circle", { cx: 44, cy: 4, r: 1.6, fill: "#e36fa6", stroke: "#7a1f4f", "stroke-width": 0.8 }, g);
    }
    if (props.includes("sushiclip")) {
      //: Sushi in the hair: the same nigiri, small, pinned at the crown's
      //: right, where a bow would sit.
      K.nameMarkSushi(make, shape, make("g", { class: "nm-clip", transform: "translate(47 7) rotate(-24) scale(0.66)" }, top));
    }
    if (style.accessories?.includes("flowerclip")) {
      for (let i = 0; i < 5; i += 1) make("circle", { cx: 14 + Math.cos(i * 1.26) * 2.2, cy: 12 + Math.sin(i * 1.26) * 2.2, r: 1.8, fill: "#ffffff", stroke: "#c9c3b8", "stroke-width": 0.5 }, top);
      make("circle", { cx: 14, cy: 12, r: 1.2, fill: "#f5c518" }, top);
    }
  }
  Object.assign(K, { drawCharacterExtras, drawCharacterEyes, drawCharacterHats, drawCharacterMouth, drawCharacterSpecs });
})();
