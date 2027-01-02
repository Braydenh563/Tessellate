// atlas-body.js: hand props, cues, sheet, head, ring, wisps and body drawing.
// Split out of atlas.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: The hand slots. The companion holds the right arm out (-70deg at the
//: shoulder, set in the CSS for Atlas's short arm) to hold a bell or a
//: lantern, so each is drawn turned the other way about the hand and
//: comes out upright once the arm is out.
//: The props are drawn about the old arm's hand (48.2, 60); a look whose
//: arm ends elsewhere names its grip (`propHand`) and they move there. The
//: masculine arm hangs to a mitten at about (42.2, 60.4), and without this
//: the bell and the lantern floated about 6 units off his hand.
function atlasHandProps(armR, armL, look) {
  const hand = [48.2, 60];
  const grip = (ATLAS_LOOKS[look] || {}).propHand || hand;
  const shift = `translate(${+(grip[0] - hand[0]).toFixed(2)} ${+(grip[1] - hand[1]).toFixed(2)}) `;
  const upright = atlasMake("g", { transform: `${shift}rotate(70 ${hand[0]} ${hand[1]})` }, armR);
  //: The carry act's note (INBOX 1589): a saved page held up, the classic companion's `nmp-note`.
  const note = atlasGroup(upright, "nmp nmp-note");
  atlasMake("path", { class: "atl-prop-page", d: "M44.4 62Q44.4 61.2 45.2 61.2H51.2Q52 61.2 52 62V70.2Q52 71 51.2 71H45.2Q44.4 71 44.4 70.2Z" }, note);
  atlasMake("path", { class: "atl-prop-page-edge", d: "M46 63.6H50.4M46 65.8H50.4M46 68H48.6" }, note);
  atlasMake("circle", { class: "atl-node-dot", cx: 50.2, cy: 69, r: 0.9 }, note);
  const bell = atlasGroup(upright, "nmp nmp-bell");
  atlasMake("circle", { class: "atl-prop-moon-glow", cx: 48.2, cy: 66.2, r: 6.5 }, bell);
  atlasMake("path", { class: "atl-prop-bell", d: "M44.2 68C44.2 61.6 52.2 61.6 52.2 68L53.6 69.8H42.8Z" }, bell);
  atlasMake("circle", { class: "atl-prop-bell-dot", cx: 48.2, cy: 71.1, r: 1.1 }, bell);
  const lantern = atlasGroup(upright, "nmp nmp-lantern");
  atlasMake("path", { class: "atl-prop-string", d: "M48.2 61V63.6" }, lantern);
  atlasMake("circle", { class: "nmp-lantern-glow atl-prop-moon-glow", cx: 48.2, cy: 67, r: 7.5 }, lantern);
  atlasMake("circle", { class: "atl-node-dot", cx: 48.2, cy: 67, r: 3.2 }, lantern);
  atlasSpark(lantern, 48.2, 67, 1.7, "atl-sparkle");
  const cable = atlasGroup(armL, "nmp nmp-cable");
  atlasMake("path", { class: "atl-prop-link", d: "M10.4 64.2L12 67.8M14 70.8L15.8 74.6" }, cable);
  atlasMake("path", { class: "atl-prop-zap", d: "M11.6 70.2L10.4 71.2M14.4 68L15.8 67.6" }, cable);
  for (const [x, y, r] of [[9.6, 62.8, 1.9], [16.4, 76, 1.9]]) atlasMake("circle", { class: "atl-node-dot", cx: x, cy: y, r }, cable);
}

//: **The desk's acts, in Atlas's own parts** (INBOX 1696 v, the owner: "I want
//: the desktop companion to be just as good as the in-app one and vice
//: versa"). The desk draws push-ups on a mat, a dumbbell, a cup of tea, a
//: snack and a fishing rod (`core/overlay/props.py`, `presence.py`,
//: `behaviour.py`); these are the same things as small vector parts in the
//: rig's paint, so both read as the same act in either theme: navy bodies,
//: the glow colour for rims, the gold for the bright bits, never a literal
//: colour. A hand's prop is drawn about the hand (the origin), inside an
//: `atl-ds-turn` group the act's CSS turns back as the arm turns, so a cup
//: stays upright while the arm lifts it. Shown by `nmb-act-<name>` in
//: atlas-lazy.css, hidden otherwise like every prop (`.nm-figure .nmp`).
atlasHandProps.deskHand = function (arm, at, name) {
  const slot = atlasMake("g", { transform: `translate(${+at[0].toFixed(2)} ${+at[1].toFixed(2)})` }, arm);
  const prop = atlasGroup(slot, ["nmp", `nmp-${name}`].join(" "));
  return atlasMake("g", { class: "atl-ds-turn" }, prop);
};

atlasHandProps.desk = function (armR, armL, look) {
  const right = (ATLAS_LOOKS[look] || {}).propHand || [48.2, 60];
  const left = [63 - right[0], right[1]];
  //: A dumbbell in each hand: a bar, a plate at each end, the plates bright.
  for (const [arm, at, side] of [[armR, right, "r"], [armL, left, "l"]]) {
    const bell = atlasHandProps.deskHand(arm, at, `dumbbell nmp-dumbbell-${side}`);
    atlasMake("rect", { class: "atl-ds-metal", x: -4.8, y: -0.7, width: 9.6, height: 1.4, rx: 0.5 }, bell);
    for (const x of [-6.8, 4.6]) atlasMake("rect", { class: "atl-ds-plate", x, y: -3, width: 2.2, height: 6, rx: 0.8 }, bell);
  }
  //: A cup on its saucer with the steam over it (the desk's `sip_tea` cup).
  const cup = atlasHandProps.deskHand(armR, right, "cup");
  atlasMake("ellipse", { class: "atl-ds-metal", cx: 0, cy: 2.9, rx: 4, ry: 0.9 }, cup);
  atlasMake("path", { class: "atl-ds-handle", d: "M2.6 -1.2Q5.2 -1.2 4.4 1.2Q3.9 2.2 2.2 1.8" }, cup);
  atlasMake("path", { class: "atl-ds-cup", d: "M-2.8 -2.4H2.8L2.2 1.8Q0 3.2 -2.2 1.8Z" }, cup);
  atlasMake("path", { class: "atl-ds-tea", d: "M-2.5 -1.4H2.5" }, cup);
  const steam = atlasGroup(cup, "atl-ds-steam");
  atlasMake("path", { class: "atl-thread", d: "M-1 -3.6Q-2.2 -5 -1 -6.4Q0.2 -7.8 -1 -9.2" }, steam);
  atlasMake("path", { class: "atl-thread atl-ds-steam-b", d: "M1.4 -3.6Q0.2 -5 1.4 -6.4Q2.6 -7.8 1.4 -9" }, steam);
  //: A round biscuit with a bite out of it and a crumb or two.
  const snack = atlasHandProps.deskHand(armR, right, "snack");
  const biscuit = atlasGroup(snack, "atl-ds-biscuit");
  atlasMake("path", { class: "atl-ds-snack", d: "M1.2 -2.5A2.8 2.8 0 1 0 2.7 0.8A1.3 1.3 0 0 1 2.2 -0.9A1.3 1.3 0 0 1 1.2 -2.5Z" }, biscuit);
  for (const [x, y] of [[-1, -0.6], [0.4, 1.2], [-0.2, -1.6]]) atlasMake("circle", { class: "atl-ds-chip", cx: x, cy: y, r: 0.4 }, biscuit);
  const crumbs = atlasGroup(snack, "atl-ds-crumbs");
  for (const [x, y] of [[3.4, 1.8], [2.2, 3.4], [4.4, 3.6]]) atlasMake("circle", { class: "atl-ds-chip", cx: x, cy: y, r: 0.35 }, crumbs);
  //: A fishing rod, its line hanging to a bobber, ripples under it.
  const rod = atlasHandProps.deskHand(armR, right, "rod");
  atlasMake("path", { class: "atl-ds-rod", d: "M-1.6 1.6L9.4 -17" }, rod);
  atlasMake("path", { class: "atl-ds-line", d: "M9.4 -17Q10.6 -6 9.8 5.2" }, rod);
  atlasMake("ellipse", { class: "atl-ds-ripple", cx: 9.8, cy: 8.2, rx: 3.6, ry: 0.9 }, rod);
  atlasMake("ellipse", { class: "atl-ds-ripple atl-ds-ripple-b", cx: 9.8, cy: 8.2, rx: 3.6, ry: 0.9 }, rod);
  atlasMake("circle", { class: "atl-ds-bobber", cx: 9.8, cy: 6.4, r: 1.6 }, rod);
  atlasMake("path", { class: "atl-ds-bobber-top", d: "M8.2 6.4A1.6 1.6 0 0 1 11.4 6.4Z" }, rod);
  //: The journal's pencil: a slim barrel with a bright tip.
  const pen = atlasHandProps.deskHand(armR, right, "pen");
  atlasMake("path", { class: "atl-ds-pen", d: "M0.6 1.2L9 -12" }, pen);
  atlasMake("circle", { class: "atl-ds-pen-tip", cx: 0.4, cy: 1.5, r: 0.7 }, pen);
  //: The watering can, in the left hand: a body, a long spout to the left, a handle.
  const can = atlasHandProps.deskHand(armL, left, "can");
  atlasMake("path", { class: "atl-ds-handle", d: "M1.8 -2.6Q6.4 -4 5.2 0.6Q4.8 2 2.6 1.8" }, can);
  atlasMake("path", { class: "atl-ds-can", d: "M-2.6 -2.6H2.6L3 2.6H-3Z" }, can);
  atlasMake("path", { class: "atl-ds-can-spout", d: "M-2.6 1.4L-8.2 -2.4" }, can);
  //: The puzzle piece that is carried: a square with a knob.
  const piece = atlasHandProps.deskHand(armR, right, "piece");
  atlasMake("path", { class: "atl-ds-piece atl-ds-piece-held", d: "M-2.2 -2.2H-0.6Q-0.6 -3.8 0.6 -3.8Q1.8 -3.8 1.8 -2.2H2.2V2.2H-2.2Z" }, piece);
  //: The tinkerer's spanner, in the right hand: a shaft and an open round jaw.
  const spanner = atlasHandProps.deskHand(armR, right, "spanner");
  atlasMake("path", { class: "atl-ds-spanner", d: "M-0.4 1.4L5.6 -7.6" }, spanner);
  atlasMake("circle", { class: "atl-ds-spanner-jaw", cx: 6.4, cy: -8.8, r: 1.9 }, spanner);
  //: E5, the desk's `eat_dinner`, `blow_bubbles` and `knit_starlight` (`core/overlay/props.py`): a bowl with steam in the
  //: left hand and a spoon in the right; a wand whose ring lets go of three bubbles; two needles crossed at their points with a strand of
  //: starlight that grows between them. Same paint as the cup, the rod and the pencil.
  const bowl = atlasHandProps.deskHand(armL, left, "bowl");
  atlasMake("path", { class: "atl-ds-cup", d: "M-4.2 -1.4H4.2Q3.8 3.8 0 4.2Q-3.8 3.8 -4.2 -1.4Z" }, bowl);
  atlasMake("ellipse", { class: "atl-ds-metal", cx: 0, cy: -1.4, rx: 4.2, ry: 0.9 }, bowl);
  const broth = atlasGroup(bowl, "atl-ds-steam");
  atlasMake("path", { class: "atl-thread", d: "M-1.2 -2.4Q-2.4 -3.8 -1.2 -5.2Q0 -6.6 -1.2 -8" }, broth);
  atlasMake("path", { class: "atl-thread atl-ds-steam-b", d: "M1.6 -2.4Q0.4 -3.8 1.6 -5.2Q2.8 -6.6 1.6 -8" }, broth);
  const spoon = atlasHandProps.deskHand(armR, right, "spoon");
  atlasMake("path", { class: "atl-ds-spoon", d: "M-0.4 1.6L-7.4 -9.4" }, spoon);
  atlasMake("ellipse", { class: "atl-ds-metal", cx: -8.4, cy: -10.8, rx: 1.7, ry: 1.2, transform: "rotate(-33 -8.4 -10.8)" }, spoon);
  const wand = atlasHandProps.deskHand(armR, right, "wand");
  atlasMake("path", { class: "atl-ds-spoon", d: "M-0.4 1.6L-6.6 -8.6" }, wand);
  atlasMake("circle", { class: "atl-ds-ring", cx: -7.8, cy: -10.6, r: 2.3 }, wand);
  const suds = atlasGroup(wand, "atl-ds-bubbles");
  [[0, 1.5], [1, 1.1], [2, 0.8]].forEach(([k, r]) => atlasMake("circle", { class: ["atl-ds-bubble", `atl-ds-bubble-${k}`].join(" "), cx: -7.8, cy: -10.6, r }, suds));
  for (const [arm, at, side, x] of [[armR, right, "r", -1], [armL, left, "l", 1]]) {
    const needle = atlasHandProps.deskHand(arm, at, `needles nmp-needles-${side}`);
    atlasMake("path", { class: "atl-ds-rod", d: `M${0.4 * x} 1.6L${7.6 * x} -9.2` }, needle);
    atlasMake("circle", { class: "atl-ds-chip", cx: 7.8 * x, cy: -9.6, r: 0.8 }, needle);
    if (side === "r") {
      const strand = atlasGroup(needle, "atl-ds-strand");
      atlasMake("path", { class: "atl-ds-yarn", d: "M-7.4 -9.4Q-3.6 -4.6 -6 0Q-8.6 4.8 -6.4 9.4" }, strand);
      atlasSpark(strand, -6.4, 9.4, 1.4, "atl-sparkle");
    }
  }
  //: L178, the desk's `paper_plane` and `conduct`: a folded plane held up to throw (it flies off in the act's loop and a
  //: dotted trail follows it), and a slim baton with a note that leaves its tip on the down beat.
  const plane = atlasHandProps.deskHand(armR, right, "plane");
  const flight = atlasGroup(plane, "atl-ds-flight");
  atlasMake("path", { class: "atl-ds-plane", d: "M7.6 -10.8L0.4 -8.6L2.4 -7.4Z" }, flight);
  atlasMake("path", { class: "atl-ds-plane-keel", d: "M7.6 -10.8L2.4 -7.4L2.8 -5.8Z" }, flight);
  atlasMake("path", { class: "atl-ds-trail atl-ds-plane-trail", d: "M2 -6.4Q-2 -5 -5.4 -6.8" }, flight);
  const baton = atlasHandProps.deskHand(armR, right, "baton");
  atlasMake("path", { class: "atl-ds-baton", d: "M0.2 1.2L8.4 -11.6" }, baton);
  atlasMake("circle", { class: "atl-ds-pen-tip", cx: 0, cy: 1.4, r: 0.9 }, baton);
  const note = atlasGroup(baton, "atl-ds-note");
  atlasMake("ellipse", { class: "atl-ds-snack", cx: 10.4, cy: -12.6, rx: 1.3, ry: 0.9 }, note);
  atlasMake("path", { class: "atl-ds-ink", d: "M11.6 -12.6V-17" }, note);
};

//: **The rest of the desk's doings, drawn in front of the body** (a diary at
//: the belly with a stroke that writes itself, a sky of stars and a
//: shooting one, a blanket over the lap, a pot with a plant that grows when it
//: is watered, a puzzle tray with a slot for the piece); the CSS shows the one
//: its act names, like the map. A property, not a global.
atlasHandProps.front = function (layer) {
  const diary = atlasGroup(layer, "nmp nmp-diary");
  atlasMake("path", { class: "atl-ds-diary", d: "M26 50.6L47 50.6L48 63.4L25 63.4Z" }, diary);
  atlasMake("path", { class: "atl-ds-page", d: "M27.4 52H45.8L46.6 62H26.6Z" }, diary);
  atlasMake("path", { class: "atl-ds-ink", d: "M29 54.6H44M29 57.4H42" }, diary);
  atlasMake("path", { class: "atl-ds-scrawl", pathLength: 1, d: "M29 60.2Q33 58.8 36 60.4T42 60.2" }, diary);
  atlasMake("path", { class: "atl-ds-ribbon", d: "M43.4 62.4V66.6" }, diary);
  const sky = atlasGroup(layer, "nmp nmp-sky");
  [[7, 12, 2.7, 0], [55, 9, 3.2, 1], [54, 27, 2.2, 2], [8, 32, 2, 1]].forEach(([x, y, r, k]) => atlasSpark(sky, x, y, r, ["atl-ds-twinkle", `atl-ds-twinkle-${k}`].join(" ")));
  const shoot = atlasGroup(sky, "atl-ds-shoot");
  atlasMake("path", { class: "atl-ds-trail", d: "M64 -2L52 6" }, shoot);
  atlasSpark(shoot, 52, 6, 1.8, "atl-ds-twinkle");
  //: **The nap's blanket drapes** (INBOX 1770, the owner: "idk what Im looking at": it was a flat box over the torso with
  //: rows of dashes and a gold diamond): its top edge climbs each shoulder and dips at the neck, a turned-down cuff runs
  //: along it with the shadow it throws, soft creases fall from the shoulders to the hem, and the hem scallops over the
  //: feet. The pillow under the head is in the back layer (`atlasHandProps.pillow`).
  const blanket = atlasGroup(layer, "nmp nmp-blanket");
  atlasMake("path", { class: "atl-ds-blanket", d: "M8 68C8 57 14 50 24 47.6Q28 46.6 32 47.4Q36 46.6 40 47.6C50 50 56 57 56 68C58 74 59 80 57 85.4Q50 88.6 44 86.6Q37 89.4 31 87.2Q25 89.4 18 86.6Q12 88.6 5 85.4C3 80 4 74 8 68Z" }, blanket);
  atlasMake("path", { class: "atl-ds-cuff", d: "M8.4 64.4C9 56.8 14.6 51 24 48.6Q28 47.6 32 48.4Q36 47.6 40 48.6C49.4 51 55 56.8 55.6 64.4Q49 60.4 42 59.2Q36 58.2 32 58.8Q28 58.2 22 59.2Q15 60.4 8.4 64.4Z" }, blanket);
  atlasMake("path", { class: "atl-ds-fold", d: "M8.4 64.4Q15 60.4 22 59.2Q28 58.2 32 58.8Q36 58.2 42 59.2Q49 60.4 55.6 64.4" }, blanket);
  atlasMake("path", { class: "atl-ds-crease", d: "M15 66Q13 76 10.6 84M24 63Q22.6 75 21 86M40 63Q41.4 75 43 86M49 66Q51 76 53.4 84" }, blanket);
  //: Two small z's over the sleeper's head, drifting up one after the other (atlas-lazy.css, `atl-nap-z`).
  const napz = atlasGroup(layer, "nmp nmp-napz");
  atlasMake("path", { class: "atl-nap-z atl-nap-z-0", d: "M45 11H50.4L45 17.4H50.4" }, napz);
  atlasMake("path", { class: "atl-nap-z atl-nap-z-1", d: "M52 4.4H56.6L52 9.8H56.6" }, napz);
  const plant = atlasGroup(layer, "nmp nmp-plant");
  atlasMake("path", { class: "atl-ds-pot", d: "M3 78H15L14 87H4Z" }, plant);
  atlasMake("path", { class: "atl-ds-pot-rim", d: "M2 76.6H16V78.6H2Z" }, plant);
  const leaves = atlasGroup(plant, "atl-ds-leaves");
  atlasMake("path", { class: "atl-ds-stem", d: "M9 77V69" }, leaves);
  atlasMake("path", { class: "atl-ds-leaf", d: "M9 71Q3 70 3.4 65Q8.6 65.4 9 71Z" }, leaves);
  atlasMake("path", { class: "atl-ds-leaf", d: "M9 69Q15 68.6 15 63.4Q9.6 63.6 9 69Z" }, leaves);
  atlasMake("path", { class: "atl-ds-leaf", d: "M9 73.6Q14.4 73.6 15 70Q10.2 69.8 9 73.6Z" }, leaves);
  const drops = atlasGroup(plant, "atl-ds-drops");
  [[4.6, 56], [6.6, 59], [8.4, 56.6]].forEach(([x, y]) => atlasMake("ellipse", { class: "atl-ds-drop", cx: x, cy: y, rx: 0.6, ry: 1 }, drops));
  const puzzle = atlasGroup(layer, "nmp nmp-puzzle");
  atlasMake("rect", { class: "atl-ds-tray", x: 26, y: 50, width: 22, height: 14, rx: 1.8 }, puzzle);
  atlasMake("path", { class: "atl-ds-piece atl-ds-piece-a", d: "M28 52H36V57H28Z" }, puzzle);
  atlasMake("path", { class: "atl-ds-piece atl-ds-piece-b", d: "M28 58H36V62H28Z" }, puzzle);
  atlasMake("path", { class: "atl-ds-piece atl-ds-piece-c", d: "M38 58H46V62H38Z" }, puzzle);
  atlasMake("path", { class: "atl-ds-slot", d: "M38 52H46V57H38Z" }, puzzle);
  atlasMake("path", { class: "atl-ds-piece atl-ds-piece-fit", d: "M38 52H46V57H38Z" }, puzzle);
  //: A thought bubble at the head's shoulder (daydreaming): two small circles rising to a cloud with a star in it.
  const dream = atlasGroup(layer, "nmp nmp-daydream");
  dream.setAttribute("transform", "translate(-3 0) translate(48 10) scale(1.4) translate(-48 -10)");
  atlasMake("circle", { class: "atl-ds-bubble", cx: 46.4, cy: 15.6, r: 0.9 }, dream);
  atlasMake("circle", { class: "atl-ds-bubble", cx: 49, cy: 12.6, r: 1.3 }, dream);
  atlasMake("path", { class: "atl-ds-bubble", d: "M48.6 7.4Q48.4 4.6 51.2 4.8Q52.4 2.4 55.4 3.6Q58.4 3.4 58.6 6.2Q60.4 8 58.2 9.6Q56 11 53.6 10Q50.6 11.2 49 9.6Q47.8 8.6 48.6 7.4Z" }, dream);
  atlasSpark(dream, 53.6, 7, 1.7, "atl-ds-twinkle");
  //: The sparks that pop over a game it has just made up.
  const game = atlasGroup(layer, "nmp nmp-game");
  [[10, 10, 2.4, 0], [53, 6, 2.8, 1], [8, 30, 2, 2], [56, 26, 2.2, 0]].forEach(([x, y, r, k]) => atlasSpark(game, x, y, r, `atl-ds-twinkle atl-ds-pop atl-ds-pop-${k}`));
  //: A gear at the belly for tinkering: a disc, eight teeth, a hole; it turns about its own centre.
  const gear = atlasGroup(layer, "nmp nmp-gear");
  const wheel = atlasGroup(gear, "atl-ds-gear", [37, 57]);
  for (let k = 0; k < 8; k += 1) atlasMake("rect", { class: "atl-ds-gear-tooth", x: 35.9, y: 51.6, width: 2.2, height: 2.6, rx: 0.4, transform: `rotate(${k * 45} 37 57)` }, wheel);
  atlasMake("circle", { class: "atl-ds-gear-disc", cx: 37, cy: 57, r: 4.1 }, wheel);
  atlasMake("circle", { class: "atl-ds-gear-hole", cx: 37, cy: 57, r: 1.4 }, wheel);
  //: Dust brushed off a shoulder: four motes that drift down and fade.
  const dust = atlasGroup(layer, "nmp nmp-dust");
  [[15, 40, 1.3], [12.6, 44, 1], [48.6, 40, 1.3], [51, 44, 1]].forEach(([x, y, r], k) => atlasMake("circle", { class: `atl-ds-mote atl-ds-mote-${k}`, cx: x, cy: y, r }, dust));
};

//: **L178's props in front of the body**: a cloud pulled out of the nebula for a pillow under the chin, a sketchbook on
//: the lap whose drawing grows a stroke at a time, a small sprout on the floor that is knelt to, and a low wall
//: leant on with a hand on its sill. Shown by their act (`nmb-act-cloudpillow`, `-sketch`, `-kneel`, `-leanedge`), like the diary.
atlasHandProps.front.more = function (layer) {
  const cloud = atlasGroup(layer, "nmp nmp-cloud");
  atlasMake("path", { class: "atl-ds-cloud", d: "M10 46Q8 39.6 14.4 39.4Q16 33.6 22.4 35.4Q26 31 31.6 34Q37.6 31 41 35.6Q47.6 34 48.6 39.6Q55 40 53.4 46Q52 49 47 48.6H15Q11 49 10 46Z" }, cloud);
  atlasMake("path", { class: "atl-ds-fold", d: "M15 46Q22 43.6 31 45Q40 43.6 48 46" }, cloud);
  const sketch = atlasGroup(layer, "nmp nmp-sketch");
  atlasMake("path", { class: "atl-ds-diary", d: "M24 51L48 51L49 64L23 64Z" }, sketch);
  atlasMake("path", { class: "atl-ds-page", d: "M25.4 52.4H46.6L47.4 62.6H24.6Z" }, sketch);
  atlasMake("path", { class: "atl-ds-scrawl atl-ds-sketch-a", pathLength: 1, d: "M27 61Q31 55 35 61" }, sketch);
  atlasMake("path", { class: "atl-ds-scrawl atl-ds-sketch-b", pathLength: 1, d: "M35.4 61Q39.6 56.4 45 61" }, sketch);
  atlasMake("circle", { class: "atl-ds-scrawl atl-ds-sketch-c", pathLength: 1, cx: 42, cy: 55.4, r: 1.6 }, sketch);
  const speck = atlasGroup(layer, "nmp nmp-speck");
  atlasMake("ellipse", { class: "atl-ds-ripple", cx: 50, cy: 87.4, rx: 4.2, ry: 0.9 }, speck);
  atlasMake("path", { class: "atl-ds-stem", d: "M50 87V82.6" }, speck);
  const sprout = atlasGroup(speck, "atl-ds-sprout", [50, 83]);
  atlasMake("path", { class: "atl-ds-leaf", d: "M50 83.4Q46 83 46.4 79.6Q49.8 80 50 83.4Z" }, sprout);
  atlasMake("path", { class: "atl-ds-leaf", d: "M50 82.6Q54 82.2 53.8 79Q50.4 79.2 50 82.6Z" }, sprout);
  atlasSpark(speck, 54.6, 76.4, 1.4, "atl-ds-twinkle");
  //: A low wall from the floor with a sill the left hand rests on (L-general-594: the old post with a crossbar 3 to 7 px
  //: under the hand read as a stray stand, not something leant on).
  const ledge = atlasGroup(layer, "nmp nmp-ledge");
  atlasMake("rect", { class: "atl-ds-mat", x: -5, y: 55, width: 14, height: 33, rx: 0.6 }, ledge);
  atlasMake("path", { class: "atl-ds-mat-line", d: "M-5 64H9M2 64V73M-5 73H9M-1 73V82M-5 82H9" }, ledge);
  atlasMake("rect", { class: "atl-ds-mat", x: -7, y: 52, width: 18, height: 3.4, rx: 1 }, ledge);
};

//: The push-ups' mat, behind the body and under its feet.
atlasHandProps.mat = function (layer) {
  const mat = atlasGroup(layer, "nmp nmp-pushmat");
  atlasMake("rect", { class: "atl-ds-mat", x: 0, y: 83, width: 62, height: 5, rx: 2.5 }, mat);
  atlasMake("path", { class: "atl-ds-mat-line", d: "M6 85.5H56" }, mat);
  return mat;
};

//: The nap's pillow, behind the head and the shoulders (INBOX 1770): a plump rounded cushion the head sinks into, with a
//: pinched seam at each end; the blanket's cuff (`atlasHandProps.front`) lies over its lower edge.
atlasHandProps.pillow = function (layer) {
  const pillow = atlasGroup(layer, "nmp nmp-pillow");
  atlasMake("path", { class: "atl-ds-pillow", d: "M12 36Q10.6 27.6 19 26.2Q32 24 45 26.2Q53.4 27.6 52 36Q53 44.4 45 45.4Q32 47.2 19 45.4Q11 44.4 12 36Z" }, pillow);
  atlasMake("path", { class: "atl-ds-pillow-seam", d: "M14.6 30.4Q17 34 14.6 41.2M49.4 30.4Q47 34 49.4 41.2" }, pillow);
  return pillow;
};

//: The head: mane, ears, wisps and skin in the edge layer; the mane's
//: fills (behind the head); the head's fill and rim shade; the ears and
//: wisps over it; the specular, blush, eyes, brows, mouths, then the
//: extras.
//: **The mood cue** (Brief 34 continues, the owner: "I barely get to see
//: atlas change expression"): at 28px the face is about 8px and at 20px
//: about 6px, so a mood carried by a lid or a brow is one face to the eye
//: (atlasdepth2.js atlasfacediff measured 2 distinct of 15 at 28px, 1 at 20px). Real
//: mascot work adds one bold sign beside the head that survives the size:
//: a note, sparkles, a heart, Zs, a mark. Drawn once at the head and tiny
//: levels, every sign hidden by its own attribute until atlas-lazy.css
//: shows the one `data-atlas-mood` names; nothing here runs per frame.
const ATLAS_CUES = {
  happy: (g) => {
    atlasMake("ellipse", { class: "atl-cue-ink-fill", cx: -1.6, cy: 3.6, rx: 2.4, ry: 1.8, transform: "rotate(-22 -1.6 3.6)" }, g);
    atlasMake("path", { class: "atl-cue-ink", d: "M0.6 3.2V-5.6Q3.6 -4.6 3.8 -1.4" }, g);
  },
  delighted: (g) => { atlasSpark(g, -1, -1.4, 4.8, "atl-sparkle"); atlasSpark(g, 3.6, 4.2, 2.6, "atl-sparkle"); },
  laughing: (g) => atlasMake("path", { class: "atl-cue-ink", d: "M-3.6 -5L0.4 -1.6M-4.6 1.2H0.6M-3.6 6.6L0.4 3.6" }, g),
  thinking: (g) => {
    for (const [x, y, r] of [[2.4, 4.6, 1.3], [-0.4, 0.4, 1.9], [-2.2, -5, 2.6]]) atlasMake("circle", { class: "atl-cue-dot", cx: x, cy: y, r }, g);
  },
  curious: (g) => atlasSpark(g, 0, 0, 5.4, "atl-sparkle"),
  surprised: (g) => {
    atlasMake("path", { class: "atl-cue-ink atl-cue-bold", d: "M-1 -7L0 1.6M2.6 -6.4L2 -1" }, g);
    atlasMake("circle", { class: "atl-cue-ink-fill", cx: 0, cy: 5.4, r: 1.8 }, g);
  },
  confused: (g) => {
    atlasMake("path", { class: "atl-cue-ink atl-cue-bold", d: "M-3.4 -3Q-3.4 -6.6 0 -6.6Q3.4 -6.6 3.4 -3.4Q3.4 -1.2 1 0Q0 0.6 0 2.4" }, g);
    atlasMake("circle", { class: "atl-cue-ink-fill", cx: 0, cy: 5.6, r: 1.5 }, g);
  },
  sleepy: (g) => atlasMake("path", { class: "atl-cue-ink atl-cue-z", d: "M-4.6 -0.4h5l-5 5.4h5M1.4 -6.6h3.6l-3.6 3.8h3.6" }, g),
  //: Sad's tear runs down the cheek under the eye, so it is not worried's
  //: drop at the temple.
  sad: (g) => { atlasDrop(g, 6.6, 11.4, 2.8, "atl-drop"); atlasMake("path", { class: "atl-cue-ink", d: "M-3.6 -3.4Q0 -6.4 3.6 -3.4" }, g); },
  proud: (g) => atlasMake("path", { class: "atl-sparkle", d: "M0 -6L1.8 -1.9L6 -1.6L2.8 1.2L3.8 5.6L0 3.3L-3.8 5.6L-2.8 1.2L-6 -1.6L-1.8 -1.9Z" }, g),
  shy: (g) => atlasMake("path", { class: "atl-cue-blush", d: "M-3.6 2.4L-1.6 -2.4M-0.6 3.4L1.4 -1.4M2.4 4.4L4.4 -0.4" }, g),
  determined: (g) => atlasMake("path", { class: "atl-cue-flame", d: "M0 6.4C-4 6.4 -5.4 2.6 -3.4 -0.8C-2.4 1.2 -1.2 1.4 -1 -0.6C-0.8 -3.6 1.2 -5.8 2.4 -7C2.2 -3.6 5.2 -1.8 4.4 2.2C3.9 4.8 2.2 6.4 0 6.4Z" }, g),
  love: (g) => atlasHeart(g, 0, 0.6, 5.2, "atl-heart"),
  worried: (g) => { atlasDrop(g, -1, -1.6, 3.2, "atl-drop"); atlasDrop(g, 3.6, 4.8, 2, "atl-drop"); },
  //: Miffed: a huff of breath; smirk: a card's diamond, the trick up a sleeve. Filled, because a bent line is a scratch at 24px.
  miffed: (g) => atlasMake("path", { class: "atl-cue-dot", d: "M-5 4A2.9 2.9 0 0 1 -4.6 -1.6A3.8 3.8 0 0 1 2 -3.8A3.3 3.3 0 0 1 5.6 0.2A2.1 2.1 0 0 1 4.4 4Z" }, g),
  smirk: (g) => atlasMake("path", { class: "atl-heart", d: "M0 -6.2L4.6 0L0 6.2L-4.6 0Z" }, g),
  //: A pencil, a heart with a spark, two stars, a crescent moon and a note of a tune.
  focused: (g) => atlasMake("path", { class: "atl-cue-flame", d: "M3 -6.4L6.4 -3L-2.4 5.8L-6.2 6.6L-5.8 2.4Z" }, g),
  grateful: (g) => { atlasHeart(g, -1.2, 1.4, 3.8, "atl-heart"); atlasSpark(g, 3.8, -4, 2.6, "atl-sparkle"); },
  awed: (g) => { atlasSpark(g, -2.4, 1.6, 4.4, "atl-sparkle"); atlasSpark(g, 3.4, -3.8, 3.4, "atl-sparkle"); },
  cosy: (g) => atlasMake("path", { class: "atl-sparkle", d: "M2 -6A6.2 6.2 0 1 0 5.8 3.6A5 5 0 0 1 2 -6Z" }, g),
  playful: (g) => {
    atlasMake("path", { class: "atl-cue-ink", d: "M0 4.2V-5.6Q3.6 -4.6 4.6 -1.6" }, g);
    atlasMake("ellipse", { class: "atl-cue-ink-fill", cx: -2.2, cy: 4.4, rx: 2.9, ry: 2.2, transform: "rotate(-18 -2.2 4.4)" }, g);
  },
};

function atlasCue(parent, tiny) {
  const cue = atlasMake("g", { class: "atl-cue", transform: tiny ? "translate(14.6 17.4) scale(1.25)" : "translate(13.2 17.6) scale(1.2)" }, parent);
  for (const [mood, draw] of Object.entries(ATLAS_CUES)) draw(atlasMake("g", { class: `atl-cue-${mood}`, opacity: 0 }, cue));
  return cue;
}

//: The cue's rules and the small sizes' bolder brows are a lazy sheet, not
//: boot CSS (tests/test_boot_budget.py); until it lands every sign stays
//: hidden by its attribute and the face is the one it was.
function atlasSheet() {
  //: The avatar lab page loads atlas.js without app.js, so no lazy loader:
  //: the faces draw there without the cue sheet rather than throw.
  window.ensureModule?.("atlasFaces");
}

function atlasHead(parent, id, level, look, hairAt = null) {
  const tiny = level === "tiny";
  const spec = ATLAS_LOOKS[look] || ATLAS_LOOKS.masculine;
  const head = atlasGroup(parent, "atl-head", ATLAS_GEO.neck);
  const sway = atlasGroup(head, "atl-sway", ATLAS_GEO.neck);
  //: In the layered figure the mane goes to its own layer (`hairAt`).
  const maneAt = hairAt || sway;
  atlasMane(maneAt, level, true, look);
  atlasEars(sway, level, true, look);
  atlasMake("path", { class: "atl-edge", d: tiny ? ATLAS_HEAD_PATH : ATLAS_HEAD_EDGE }, sway);
  atlasMane(maneAt, level, false, look);
  atlasMake("path", { class: "atl-skin", d: ATLAS_HEAD_PATH }, sway);
  atlasMake("path", { class: "atl-overlay atl-rim-head", d: ATLAS_HEAD_PATH }, sway);
  if (tiny && spec.cap) atlasMiniCap(sway, spec);
  if (!tiny && spec.cap) atlasHairCap(sway, spec);
  const ears = atlasEars(sway, level, false, look);
  if (!tiny) atlasNightcap(sway);
  if (!tiny) {
    atlasSpecks(sway, [[40.4, 15.4, 0.34], [42.2, 20.2, 0.26], [20.6, 28.4, 0.26]], "atl-speck atl-speck-soft");
    //: The gloss follows the brow's curve, on skin: an oval across the hairline read as a bald patch.
    atlasMake("path", { class: "atl-sheen atl-sheen-head", d: ATLAS_GEO.browSheen }, sway);
  }
  for (const [x, y] of ATLAS_GEO.cheeks) atlasMake("ellipse", { class: "atl-cheek", cx: x, cy: y, rx: tiny ? 3.2 : 3, ry: tiny ? 1.9 : 1.8 }, sway);
  for (const eye of ATLAS_GEO.eyes) atlasEye(sway, id, eye, tiny, spec.lashes);
  //: Brows at every size: the tiny bust had none, and a brow is what tells
  //: worried, sad and determined apart at 20px (atlas-lazy.css makes them bold).
  //: **The inner end no lower than the outer** (INBOX 1402, the owner:
  //: "atlas looks like a bored or grumpy gangster"): both brows were drawn
  //: sloping down to the nose, 6 degrees (his) and 11 (hers), a scowl in
  //: every mood that did not lift them (atlasrest1402.js). Now a soft arch
  //: whose inner end sits a touch higher, so the rest face is open and a
  //: mood's knit is the only thing that lowers it.
  for (const [x, y, side] of ATLAS_GEO.brows) {
    const brow = atlasGroup(sway, `atl-brow atl-brow-${side > 0 ? "l" : "r"}`, [x, y]);
    const d = spec.brow === "straight"
      ? `M${x - 2.5 * side} ${y + 0.3}Q${x} ${y - 0.6} ${x + 2.8 * side} ${y + 0.1}`
      : `M${x - 2.6 * side} ${y + 0.4}Q${x - 0.3 * side} ${y - 1.6} ${x + 2.6 * side} ${y + 0.2}`;
    atlasMake("path", { class: `atl-stroke atl-brow-line atl-brow-${spec.brow}`, d }, brow);
  }
  const [mx, my] = ATLAS_GEO.mouth;
  const place = atlasMake("g", { transform: tiny ? `translate(${mx} ${my - 0.6}) scale(0.62) translate(-32 -38)` : `translate(${mx} ${my}) scale(0.5) translate(-32 -38)` }, sway);
  const mouth = atlasGroup(place, "atl-mouth", [32, 38.4]);
  for (const [name, shape] of Object.entries(ATLAS_MOUTHS)) {
    const g = atlasGroup(mouth, `atl-m atl-m-${name}`);
    if (shape.ellipse) {
      const [cx, cy, rx, ry] = shape.ellipse;
      atlasMake("ellipse", { class: "atl-ink", cx, cy, rx: tiny ? rx + 0.5 : rx, ry: tiny ? ry + 0.5 : ry }, g);
    } else if (shape.fill) {
      atlasMake("path", { class: "atl-ink", d: shape.d }, g);
      if (!tiny) atlasMake("path", { class: "atl-tongue", d: shape.tongue }, g);
    } else {
      atlasMake("path", { class: "atl-stroke", d: shape.d, "stroke-width": tiny ? 2.8 : 2.4 }, g);
    }
  }
  if (!tiny) atlasExtras(sway);
  if (tiny || level === "head" || level === "portrait") atlasCue(sway, tiny);
  //: Thinking, a hand at the chin (the reference sheet): drawn here, over
  //: the head, because the body's own arm is drawn under it; the CSS shows
  //: it and hides the resting right arm while Atlas thinks.
  if (level === "full" || level === "figure") {
    const hand = atlasGroup(sway, "atl-chin-hand");
    atlasMake("path", { class: "atl-edge", d: ATLAS_CHIN_HAND }, hand);
    atlasMake("path", { class: "atl-skin", d: ATLAS_CHIN_HAND }, hand);
    atlasMake("path", { class: "atl-overlay atl-rim-limb", d: ATLAS_CHIN_HAND }, hand);
  }
  if (level === "figure") atlasHeadProps(sway, ears, look);
  return head;
}

//: `orbit` (the companion's layered figure) leaves the planets out: they
//: are drawn outside the svg by `atlasOrbits`, which moves them round.
function atlasRing(parent, id, ring, k, front, orbit = false) {
  const { cx, cy, flat, tilt } = ATLAS_GEO.ringFrame;
  const { r, glints } = ring;
  const g = atlasGroup(parent, `atl-ring atl-ring-${k} atl-ring-${front ? "front" : "back"}`, [cx, cy]);
  const frame = atlasMake("g", { transform: `translate(${cx} ${cy}) rotate(${tilt}) scale(1 ${flat})` }, g);
  if (front) frame.setAttribute("clip-path", `url(#${id}-front)`);
  atlasMake("circle", { class: "atl-ring-glow", r }, frame);
  atlasMake("circle", { class: "atl-ring-line", r }, frame);
  const drift = atlasGroup(frame, "atl-ring-drift", [0, 0]);
  atlasMake("circle", { class: "atl-dust", r }, drift);
  const a = (tilt * Math.PI) / 180;
  glints.forEach(([deg, size, kind], i) => {
    const t = (deg * Math.PI) / 180;
    if (Math.sin(t) > 0 !== front) return;
    const fx = r * Math.cos(t);
    const fy = r * Math.sin(t) * flat;
    const x = +(cx + fx * Math.cos(a) - fy * Math.sin(a)).toFixed(2);
    const y = +(cy + fx * Math.sin(a) + fy * Math.cos(a)).toFixed(2);
    if (kind === "star") {
      atlasSpark(g, x, y, size * 1.6, "atl-ring-glint").style.setProperty("--atl-k", String(i + k * 3));
      return;
    }
    if (orbit) return;
    atlasMake("circle", { class: `atl-planet atl-planet-${kind}`, cx: x, cy: y, r: size }, g);
    atlasMake("circle", { class: "atl-planet-light", cx: x - size * 0.3, cy: y - size * 0.32, r: size * 0.36 }, g);
  });
  return g;
}

//: The astral wisps of a look that has them, and their glints (`atlasBody`).
function atlasDrawWisps(spec, route, layers, back, id, glintRoots) {
  const wisps = atlasGroup(route && route.wisps ? route.wisps : layers.fill, "atl-astral");
  //: The waist and tail wisps turn with the tail: the lower layer's own
  //: turn (`.atl-astral-hips`, the CSS) and its pose group (`.atl-lower`).
  const low = atlasGroup(atlasGroup(wisps, "atl-astral-hips", [31, 57]), "atl-lower", spec.lowerPivot);
  //: Each wisp's front runs fade out at its ends and where it turns
  //: behind (`wispfront`), its back runs at its ends (`wispends`), each
  //: mask in the wisps' own space, so it turns with them; the back runs
  //: lie under the body (in the companion their own layer, `wisps-back`),
  //: dimmer and softened (`atl-astral-back`). The glints sit over them,
  //: unmasked.
  const backHost = atlasGroup(route && route.wispsBack ? route.wispsBack : back.edge, "atl-astral atl-astral-back");
  const backLow = atlasGroup(atlasGroup(backHost, "atl-astral-hips", [31, 57]), "atl-lower", spec.lowerPivot);
  const fades = [low, wisps].map((g) => atlasMake("g", { mask: `url(#${id}-wispfront)` }, g));
  const backFades = [backLow, backHost].map((g) => atlasMake("g", { mask: `url(#${id}-wispends)` }, g));
  spec.wispPaths.forEach((w, i) => {
    const paint = `url(#${id}-wisp${i})`;
    for (const [runs, into, side] of [[w.back, backFades[w.low ? 0 : 1], "back"], [w.front, fades[w.low ? 0 : 1], "front"]]) {
      for (const run of runs) {
        atlasMake("path", { class: "atl-astral-glow", d: run.glow, fill: paint }, into);
        atlasMake("path", { class: "atl-astral-core", d: run.core, fill: paint, "data-wisp": i, "data-run": side }, into);
        atlasMake("path", { class: "atl-astral-edge", d: run.edge }, into);
      }
    }
  });
  //: **The glints twinkle on the compositor** (INBOX 550). In the
  //: companion the front ones are on two layers of their own (`glint-a`,
  //: `glint-b`, `glintRoots`), each an opacity loop on its root on its
  //: own clock, so neighbours twinkle out of step and nothing inside a
  //: drawing animates. Behind the body, and everywhere else, they are
  //: drawn still.
  let n = 0;
  for (const w of spec.wispPaths) {
    for (const [x, y, k, behind] of w.glints) {
      const into = behind ? (w.low ? backLow : backHost) : glintRoots ? glintRoots[n++ % 2][w.low ? 0 : 1] : w.low ? low : wisps;
      if (k >= 1 && !behind) atlasMake("circle", { class: "atl-glint-halo", cx: x, cy: y, r: atlasFix(k * 1.7) }, into);
      atlasSpark(into, x, y, k, "atl-wisp-glint").dataset.k = k;
    }
  }
}

//: **The band** (L-world-class-873): the dress's top, drawn again in the body's own layer under the torso, so every
//: pose, loop and spring that turns the torso turns it, one timeline, no follow. It fades out over 56.5 to 59 (`bandin`, atlas.js)
//: as the lower body's own drawing (`lowerrest`) fades in, so the join takes the torso's transform and the hem the box's.
function atlasLowerBand(spec, parent, id) {
  const band = atlasGroup(parent, "atl-lower-band");
  band.setAttribute("mask", `url(#${id}-bandin)`);
  if (spec.sower) {
    const tail = atlasGroup(band, "atl-sower");
    tail.setAttribute("mask", `url(#${id}-hemfade)`);
    atlasMake("path", { class: "atl-sower-fill", d: spec.sower.fill }, tail);
    atlasMake("path", { class: "atl-overlay atl-dress-neb", d: spec.sower.fill }, tail);
    atlasMake("path", { class: "atl-lower-stipple", d: spec.sower.fill, fill: `url(#${id}-stipple)` }, tail);
    atlasMake("path", { class: "atl-dress-sheen", d: spec.sower.sheen }, tail);
    atlasMake("path", { class: "atl-dress-rim", d: spec.sower.rim }, tail);
  }
  if (spec.trail) {
    atlasMake("path", { class: "atl-ribbon-veil", d: spec.trail.fill }, band);
    atlasMake("path", { class: "atl-overlay atl-ribbon-galaxy", d: spec.trail.fill }, band);
    atlasMake("path", { class: "atl-lower-stipple", d: spec.trail.fill, fill: `url(#${id}-stipple)` }, band);
  }
}

//: The body, in the companion's part names so its behaviours can act it
//: out: legs from the hips, the raised arms it hangs and cheers with, the
//: torso with the constellation in it, and the resting arms. Each part is
//: drawn in the edge layer and again in the fill layer (see the design
//: note), with the same classes, so the companion moves both copies. The
//: tail goes first in each layer, behind the legs and the torso.
//: The body, in the companion's part names so its behaviours can act it
//: out: legs from the hips, the raised arms it hangs and cheers with, the
//: torso with the constellation in it, and the resting arms. Each part is
//: drawn in the edge layer and again in the fill layer (see the design
//: note), with the same classes, so the companion moves both copies. The
//: nebula strand's back sweep goes first, then the tail, behind the legs
//: and the body; the strand's front crossing comes after the legs, under
//: the body; the arms last. Each leg holds its tendril in a group of its
//: own (`.atl-tendril`, pivoted at the hip) so the tip can drift.
//: `route`, for the companion's layered figure (`atlasDrawFigure`), names
//: the groups the strand's back sweep and the props (`back`), the tail
//: (`tail`), the sash (`lower`), each leg (`legs.l`, `legs.r`) and the
//: bubble (`front`) go to; without it everything is drawn into `parent`, in
//: the same order. A routed leg's group carries no `nmb-leg` class: its
//: layer's root does, so the companion's steps, kicks and poses turn the
//: root (the compositor) and not a group inside the svg (a repaint).
function atlasBody(parent, id, props, look, route = null) {
  const spec = ATLAS_LOOKS[look] || ATLAS_LOOKS.masculine;
  const pair = (host) => ({ edge: atlasGroup(host, "atl-edges"), fill: atlasGroup(host, "atl-fills") });
  const layers = pair(parent);
  const back = route ? pair(route.back) : layers;
  const tailAt = route ? pair(route.tail) : layers;
  const tipAt = route && route.tailTip ? pair(route.tailTip) : null;
  const lowerAt = route && route.lower ? pair(route.lower) : layers;
  const torsoAt = route && route.torso ? pair(route.torso) : layers;
  const legAt = route && route.legs ? { l: pair(route.legs.l), r: pair(route.legs.r) } : null;
  const frontAt = route ? { fill: route.front } : layers;
  const arms = {};
  //: The companion's glint layers (INBOX 550), built as the wisps' layer is, so they hold its pose: [the dress's group, the top].
  const glintRoots = route && route.glints ? route.glints.map((rig) => {
    const top = atlasGroup(rig, "atl-astral");
    return [atlasGroup(atlasGroup(top, "atl-astral-hips", [31, 57]), "atl-lower", spec.lowerPivot), top];
  }) : null;
  atlasBand(route && route.neb ? route.neb : back.edge, id, "back", look);
  for (const [kind, layer] of Object.entries(layers)) {
    const edge = kind === "edge";
    const tailG = atlasTail(tailAt[kind], edge, look);
    //: Her tail's wave (`tailWave`): the root half here, the tip half in
    //: its own layer. Every paint of the root half fades out across the
    //: joint, but its opaque skin runs on to the zone's end under the tip
    //: half fading in, so the two always sum to one paint and no seam shows.
    if (route && route.tailTip) {
      const mask = (g, part) => {
        for (const el of g.querySelector(".atl-tail-swish").children) el.setAttribute("mask", `url(#${id}-tail${part === "tip" ? "tip" : el.classList.contains("atl-skin") ? "hard" : "soft"})`);
      };
      mask(tailG, "base");
      mask(atlasTail(tipAt[kind], edge, look), "tip");
    }
    if (!edge && props) {
      atlasCoilProp(back.fill);
      atlasCoilProp.seats(back.fill);
      atlasHandProps.mat(back.fill);
      atlasHandProps.pillow(back.fill);
    }
    //: The mermaid lower body (the feminine look): one ribbon from the
    //: hips sweeping down to the left and curling, in the tail's paint,
    //: before the torso so it grows out of it. It is not a leg: the
    //: companion's leg groups stay, empty, so its behaviours find them.
    //: Its pivot is the ribbon's root at the hips (the first point of
    //: `spec.lower`). In the companion the sway is on the layer's root
    //: (`.atl-layer-lower`, 07-whiteboard-misc.css) with the same point as its
    //: origin, so the group's own pivot is for the lab and the avatar
    //: levels, where there is no layer; the same point in every layer
    //: keeps edge and fill as one.
    //: The skirt (round 6): translucent, so it has no outline in the edge
    //: layer (a glow round a wisp thickens it back into a leg): the veil,
    //: then the ribbons over it, each the skirt's fading light over a haze
    //: of the tail's galaxy, a pale stream, a lit edge on two of them and a
    //: few star specks.
    //: The tail's edge glow (fills only), in the lower layer's edge group
    //: under the tail, in a group shaped like the tail's so every pose
    //: turns the two together and the tip feathers out the same.
    if (spec.sower && edge) {
      const lower = atlasGroup(lowerAt.edge, "atl-lower", spec.lowerPivot);
      lower.setAttribute("mask", `url(#${id}-lowerin)`);
      const glow = atlasGroup(lower, "atl-sower");
      glow.setAttribute("mask", `url(#${id}-hemfade)`);
      atlasMake("path", { class: "atl-sower-glow", d: spec.sower.glow }, glow);
    }
    if (spec.lowers && !edge) {
      const ribbon = (host, part) => {
        const g = atlasGroup(host, "atl-ribbon");
        atlasMake("path", { class: "atl-ribbon-veil", d: part.fill }, g);
        atlasMake("path", { class: "atl-overlay atl-ribbon-galaxy", d: part.fill }, g);
        atlasMake("path", { class: "atl-lower-stipple", d: part.fill, fill: `url(#${id}-stipple)` }, g);
        if (part.stream) atlasMake("path", { class: "atl-ribbon-stream", d: part.stream }, g);
        if (part.edge) atlasMake("path", { class: "atl-ribbon-edge", d: part.edge }, g);
        atlasSpecks(g, part.specks);
      };
      const lower = atlasGroup(lowerAt[kind], "atl-lower", spec.lowerPivot);
      //: **No seam at the waist** (the owner: "smoothen and blend the line
      //: between the main body and the lower body whisps"). The torso fades
      //: out over 54 to 63 (`waist`); the wisps fade in under it over 52 to
      //: 60 (`lowerin`), so they emerge from beneath the body rather than
      //: starting at a line: before this their square roots at y 56 and the
      //: skirt veil's top edge at 49 showed through the fading torso as a
      //: band across the hips. The mask is in the group's own space, so it
      //: turns and sways with the wisps in every pose.
      lower.setAttribute("mask", `url(#${id}-lowerrest)`);
      //: **The dress** (INBOX 535, 559): the fill in the flow's paint (her
      //: skin's light at the hips deepening to the nebula's violet) with a
      //: nebula's clouds in it, two soft sweeps of light for its folds, a
      //: rim light on the outer side, star dust of uneven sizes and two
      //: glints; its last third dissolving into light (`hemfade`). Fills
      //: only, no outline. Past its end, the motes it breaks into: in the
      //: companion on the glint layers, drifting and twinkling on their
      //: own clocks; elsewhere still.
      if (spec.sower) {
        const tail = atlasGroup(lower, "atl-sower");
        tail.setAttribute("mask", `url(#${id}-hemfade)`);
        atlasMake("path", { class: "atl-sower-fill", d: spec.sower.fill }, tail);
        atlasMake("path", { class: "atl-overlay atl-dress-neb", d: spec.sower.fill }, tail);
        atlasMake("path", { class: "atl-lower-stipple", d: spec.sower.fill, fill: `url(#${id}-stipple)` }, tail);
        atlasMake("path", { class: "atl-dress-sheen", d: spec.sower.sheen }, tail);
        atlasMake("path", { class: "atl-dress-rim", d: spec.sower.rim }, tail);
        atlasSpecks(tail, spec.sower.dust, "atl-speck atl-dress-star");
        for (const [x, y, k] of spec.sower.glints) atlasSpark(tail, x, y, k, "atl-dress-glint");
        const motes = glintRoots ? glintRoots[1][0] : lower;
        atlasSpecks(motes, spec.sower.motes.filter((m) => !m[3]), "atl-speck atl-dress-mote");
        for (const [x, y, k] of spec.sower.motes.filter((m) => m[3])) atlasSpark(motes, x, y, k, "atl-wisp-glint atl-dress-mote-glint").dataset.k = k;
      }
      //: The masculine trail is one silhouette (`spec.trail`, atlasBuild).
      if (spec.trail) ribbon(lower, spec.trail);
    }
    (spec.legPaths || ATLAS_LIMBS.legs).forEach(([side, d], i) => {
      const leg = atlasGroup(legAt ? legAt[side][kind] : layer, legAt ? "atl-leg" : `nmb-leg nmb-leg-${side} atl-leg`);
      const tendril = atlasGroup(leg, `atl-tendril atl-tendril-${side}`, ATLAS_GEO.hips[i]);
      atlasMake("path", { class: edge ? "atl-edge" : "atl-skin", d }, tendril);
      if (!edge) atlasMake("path", { class: "atl-overlay atl-rim-body", d }, tendril);
    });
    for (const [side, d] of ATLAS_LIMBS.holds) {
      const hold = atlasGroup(layer, `nmb-hold nmb-hold-${side}`);
      //: Raised, it turns about the same root as her arm (INBOX 1589), not his: the CSS's origin is his.
      if (spec.armPivots) hold.style.transformOrigin = spec.armPivots[side].map((v) => `${v}px`).join(" ");
      atlasMake("path", { class: edge ? "atl-edge" : "atl-skin", d }, hold);
      if (!edge) atlasMake("path", { class: "atl-overlay atl-rim-body", d }, hold);
    }
    if (spec.lowers && !edge && (spec.sower || spec.trail)) atlasLowerBand(spec, torsoAt[kind], id);
    const torso = atlasGroup(torsoAt[kind], "nmb-torso");
    //: The look that flows into a skirt has no hem: the torso fades out over the skirt's top (round 8, the `waist` mask).
    if (spec.lowers) torso.setAttribute("mask", `url(#${id}-waist)`);
    const torsoPath = spec.torsoNow;
    //: The torso's glow edge is its flanks and shoulders only (round 7).
    //: In the companion the legs and the skirt are layers under the body's,
    //: so a full outline drew its hem over them: a pale line across the
    //: tops of the legs, the lid of an egg sitting on two tubes. The hem is
    //: inside the legs or the skirt, so it needs no edge.
    //: Its glow edge stops short of where the tail leaves it (`tailjoin`).
    atlasMake("path", { class: edge ? "atl-edge" : "atl-skin", d: edge ? spec.torsoEdgeNow || torsoPath : torsoPath, ...(edge && spec.tailJoin ? { mask: `url(#${id}-tailjoin)` } : {}) }, torso);
    if (!edge) {
      atlasMake("path", { class: "atl-overlay atl-belly", d: torsoPath }, torso);
      atlasMake("path", { class: "atl-overlay atl-rim-body", d: torsoPath }, torso);
      if (spec.chestLight) {
        const k = atlasTune().bodyWidth;
        for (const [part, list] of Object.entries(spec.chestLight)) {
          for (const [cx, cy, rx, ry] of list) atlasMake("ellipse", { class: `atl-chest-${part}`, cx: +(31 + (cx - 31) * k).toFixed(2), cy, rx: +(rx * k).toFixed(2), ry }, torso);
        }
      }
      //: **The constellation, faded** (round 6). The owner's screenshot:
      //: "a bright four-point star with lines" on the chest, read as a
      //: badge. It was a white four-point star 7.6 units across with four
      //: long rays and a glow, three bright minor stars and full-strength
      //: threads. Now it is starlight seen through the skin: a few small dim
      //: stars, the heart only a little brighter than the rest, joined by
      //: hairlines at a fifth of the opacity the threads had, each star in
      //: a soft glow of its own, and one faint glow over the whole of it.
      //: No rays, no four points. `.atl-core` still takes the mood's
      //: brightness (`--atl-star`) and `.atl-star` its scale, on the heart.
      const stars = ATLAS_GEO.constellation;
      const [hx, hy] = stars[0];
      const core = atlasGroup(torso, "atl-core", [hx, hy]);
      atlasMake("ellipse", { class: "atl-core-glow", cx: hx - 0.6, cy: hy + 4.2, rx: 9, ry: 11 }, core);
      atlasMake("path", { class: "atl-const-line", d: ATLAS_GEO.constellationLines.map(([a, b]) => `M${stars[a][0]} ${stars[a][1]}L${stars[b][0]} ${stars[b][1]}`).join("") }, core);
      stars.slice(1).forEach(([x, y, r, b], i) => {
        const dot = atlasMake("circle", { class: "atl-const-glow", cx: x, cy: y, r: r * 2.6 }, core);
        dot.style.setProperty("--atl-b", String(b));
        atlasMake("circle", { class: "atl-const-dot", cx: x, cy: y, r }, core).style.setProperty("--atl-b", String(b));
        void i;
      });
      const star = atlasGroup(core, "atl-star", [hx, hy]);
      atlasMake("circle", { class: "atl-const-glow atl-const-heart", cx: hx, cy: hy, r: stars[0][2] * 3 }, star);
      atlasMake("circle", { class: "atl-const-dot atl-const-heart", cx: hx, cy: hy, r: stars[0][2] }, star);
      //: The gloss on the gel: one specular on the upper left of the body.
      atlasMake("ellipse", { class: "atl-sheen atl-sheen-body", cx: 25.6, cy: 42.6, rx: 1.1, ry: 2.8, transform: "rotate(14 25.6 42.6)" }, torso);
    }
    for (const [side, d] of spec.armPaths || ATLAS_LIMBS.arms) {
      const arm = atlasGroup(layer, `nmb-arm nmb-arm-${side}`);
      //: **Her arms turn about their own roots** (INBOX 612, the owner: "the
      //: arm on the right for the feminine atlas actually separates from the
      //: body when it moves"). Her shoulders are 1.8 units inside his, and her
      //: arms turned about his joints (the CSS's), so a big turn (love, worried,
      //: a wave) swung each root round a point at the torso's edge and out of
      //: it: 2.5px of background between arm and body at 1x
      //: (atlas612-shoulder.js). About her own roots, inside the torso, the root
      //: never leaves it at any angle.
      if (spec.armPivots) arm.style.transformOrigin = spec.armPivots[side].map((v) => `${v}px`).join(" ");
      atlasMake("path", { class: edge ? "atl-edge" : "atl-skin", d }, arm);
      if (!edge) {
        atlasMake("path", { class: "atl-overlay atl-rim-body", d }, arm);
        //: What the hand holds rides in `atl-hand`, which the rig moves with
        //: the hand when the elbow or the wrist bends (`atlasArmHand`).
        const hand = atlasMake("g", { class: "atl-hand" }, arm);
        arms[side] = hand;
        //: **The rig's probe** (`atlasRig`): an empty group with the arm's
        //: own classes, so every pose, act and mood rule and every gesture
        //: that turns an arm turns it too, at once (the CSS takes its
        //: transition away); the rig reads that angle as the shoulder's
        //: target and eases the drawn arm there.
        if (spec.armRig) atlasMake("g", { class: `nmb-arm nmb-arm-${side} atl-arm-probe` }, layer);
      }
    }
    //: **The shoulders belong to the body** (round 9, the owner: "the part
    //: where the arms of feminine atlas attach to her main body look
    //: disconnected"). The arms are drawn over the torso, and the part of
    //: each arm's root that lies inside the torso wore the arm's paint,
    //: without the belly's light or the chest's glow the torso has there,
    //: so every root read as a darker patch with an edge. The torso's own
    //: paint is laid again over the two joints, faded out from each
    //: shoulder by a soft radial mask (`shoulders`), so an arm grows out of
    //: the body's surface with no line across the join, in every pose (the
    //: roots pivot there) and both looks.
    if (!edge) {
      const cap = atlasMake("g", { class: "atl-shoulders", mask: `url(#${id}-shoulders)` }, layer);
      const torsoPath = spec.torsoNow;
      atlasMake("path", { class: "atl-skin", d: torsoPath }, cap);
      atlasMake("path", { class: "atl-overlay atl-belly", d: torsoPath }, cap);
      atlasMake("path", { class: "atl-overlay atl-rim-body", d: torsoPath }, cap);
      //: The tail's join (INBOX 601): the body's skin and its light without
      //: the rim shade that rounds the flank off, faded out from the join,
      //: so the flank runs on into the tail with no darker line between.
      if (spec.tailJoin) {
        const join = atlasMake("g", { class: "atl-tail-cap" }, layer);
        if (spec.lowers) join.setAttribute("mask", `url(#${id}-waist)`);
        const inner = atlasMake("g", { mask: `url(#${id}-tailcap)` }, join);
        atlasMake("path", { class: "atl-skin", d: torsoPath }, inner);
        atlasMake("path", { class: "atl-overlay atl-belly", d: torsoPath }, inner);
      }
      //: The torso's light (the constellation's glow, the chest's light,
      //: the gloss) moves above the joins, so the patch never covers it
      //: and the arms' roots lie under the same light as the body.
      const light = atlasGroup(layer, "atl-torso-light");
      if (spec.lowers) light.setAttribute("mask", `url(#${id}-waist)`);
      for (const el of [...torso.querySelectorAll(":scope > :is(.atl-core, .atl-sheen-body, .atl-chest-glow, .atl-chest-shade)")]) light.appendChild(el);
    }
  }
  //: The astral wisps (INBOX 535), over the figure, in their own layer in
  //: the companion so they drift on their own clock.
  if (spec.wispPaths) atlasDrawWisps(spec, route, layers, back, id, glintRoots);
  if (props) {
    atlasHandProps(arms.r, arms.l, look);
    atlasHandProps.desk(arms.r, arms.l, look);
    atlasBookProp(frontAt.fill);
    atlasMapProp(frontAt.fill);
    atlasHandProps.front(frontAt.fill);
    atlasHandProps.front.more(frontAt.fill);
    //: Startled, a translucent bubble round the whole figure (the
    //: reference's `startle` cell); the CSS shows it.
    const bubble = atlasGroup(frontAt.fill, "nmp nmp-bubble");
    atlasMake("ellipse", { class: "atl-bubble", cx: 31, cy: 48, rx: 36, ry: 46 }, bubble);
    atlasMake("ellipse", { class: "atl-bubble-shine", cx: 14, cy: 20, rx: 6, ry: 3.2, transform: "rotate(-40 14 20)" }, bubble);
  }
}
