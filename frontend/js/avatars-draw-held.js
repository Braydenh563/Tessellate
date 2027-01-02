// avatars-draw-held.js: drawCharacter arms in front, and what a character holds
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { nmMix } = K;
  //: **The presence spells' props** (L-chat-915), the plain figures' own: a mug with steam in the right hand (`nmp-mug`, in the
  //: arm, upright at whatever angle the arm sips at), two crossed needles with a ball of yarn and a strip of knitting over the
  //: lap (`nmp-knitting`, in the body, between the hands), and a crescent with three stars over the head (`nmp-skyline`, in the
  //: head-top slot). Drawn hidden like every slot; `nmb-act-tea`, `-knit` and `-stars` show them (characters-lazy.css).
  function nameCharacterSpellProps(ctx, arm) {
    const { LW, body, make, star, top } = ctx;
    //: A long arm, a claw or a tail lifts a share as far (`swing`, avatars-doings.js), so its mug is turned back that share.
    const back = Math.round(112 * (ctx.creature?.arm?.swing || 1));
    const mug = make("g", { class: "nmp nmp-mug", transform: `rotate(${back} 56.5 67)` }, arm);
    make("rect", { x: 52.5, y: 62, width: 8.5, height: 9.5, rx: 1.8, fill: "#f6f1e7", stroke: "#8a6d4a", "stroke-width": LW }, mug);
    make("path", { d: "M52.5 64.5 Q48 64.5 48 67.5 Q48 70.5 52.5 70.5", fill: "none", stroke: "#8a6d4a", "stroke-width": 1.4, "stroke-linecap": "round" }, mug);
    make("ellipse", { cx: 56.75, cy: 62.6, rx: 3.6, ry: 1, fill: "#9a6338" }, mug);
    for (const x of [55, 58.6]) {
      make("path", { d: `M${x} 60 Q${x - 2} 57.5 ${x} 55 Q${x + 2} 52.5 ${x} 50`, fill: "none", stroke: "#b8bcc4", "stroke-width": 1.2, "stroke-linecap": "round" }, mug);
    }
    const knit = make("g", { class: "nmp nmp-knitting" }, body);
    make("rect", { x: 26, y: 70, width: 12, height: 8, rx: 1, fill: "#e9a23b", stroke: "#a86a14", "stroke-width": 0.8 }, knit);
    for (const y of [72.5, 75]) make("path", { d: `M26.6 ${y} L37.4 ${y}`, stroke: "#a86a14", "stroke-width": 0.6, "stroke-dasharray": "1.6 1" }, knit);
    for (const d of ["M18 59 L46 77", "M46 59 L18 77"]) make("path", { d, stroke: "#c9a46a", "stroke-width": 1.8, "stroke-linecap": "round" }, knit);
    for (const x of [18, 46]) make("circle", { cx: x, cy: 59, r: 1.5, fill: "#8a6d4a" }, knit);
    make("circle", { cx: 49, cy: 81, r: 5, fill: "#e2574c", stroke: "#9b2f26", "stroke-width": LW }, knit);
    make("path", { d: "M45 79 Q49 77 53 80 M45.5 83 Q49 81 52.5 84 M43 82 Q40 80 36 77", fill: "none", stroke: "#9b2f26", "stroke-width": 0.7, "stroke-linecap": "round" }, knit);
    const sky = make("g", { class: "nmp nmp-skyline", transform: "translate(0 5)" }, top);
    make("path", { d: "M10 -3 A6 6 0 1 0 17 -11 A4.6 4.6 0 1 1 10 -3 Z", fill: "#f5e7a8", stroke: "#a8923a", "stroke-width": 0.8, "stroke-linejoin": "round" }, sky);
    [[28, -9, 3.2], [40, -4, 2.4], [52, -11, 2.8]].forEach(([x, y, r]) => star(x, y, r, "#ffd84a", sky));
  }

  //: Where a hand's things are drawn: they are drawn about (56.5, 67), and a kind whose arm ends elsewhere (`grip`: a claw, a
  //: curl, the tip of a sloth's long arm) has them moved there. Acts read the same numbers off the mark (avatars-doings.js).
  function nmGrip({ creature, make, svg }, arm, side) {
    const { grip, swing, from = [50.5, 56] } = creature?.arm || {};
    if (!grip) return arm;
    svg.dataset.nmGrip = [swing, ...from, ...grip].join(" ");
    const dx = grip[0] - 56.5;
    return make("g", { transform: `translate(${side === "r" ? dx : -dx} ${grip[1] - 67})` }, arm);
  }

  //: One layer of `drawCharacter`: reads what the layers before it made from `ctx`, hands on what the layers after it use.
  function drawCharacterFront(ctx) {
    const { LW, base, beast, body, capSlot, cuff, eyes, eyewear, full, head, heart, line, make, mini, outlined, reading, shape, star, stroke, svg, top } = ctx;
    // --- arms in front, and the thing in its hand (the figure only) ------------------
    if (full) {
      for (const side of ["l", "r"]) {
        const arm = K.nmArm(ctx, side);
        const hand = nmGrip(ctx, arm, side);
        if (side === "r" && reading.hand) nameCharacterHeld(reading.hand, arm, { hand, make, shape, stroke, outlined, star, heart, base, line, ctx });
        //: The hand slots: a bell and a lantern held up in the right hand,
        //: the unplugged cable in the left.
        if (side === "r") {
          const note = make("g", { class: "nmp nmp-note" }, hand);
          make("rect", { x: 51, y: 60, width: 11, height: 13, rx: 1.5, fill: "#fffbe6", stroke: "#b8a55a", "stroke-width": LW, transform: "rotate(-10 56.5 66.5)" }, note);
          for (const ly of [64, 67, 70]) make("path", { d: `M53.5 ${ly} L59.5 ${ly - 1}`, stroke: "#c9b56a", "stroke-width": 0.8, "stroke-linecap": "round" }, note);
          const bell = make("g", { class: "nmp nmp-bell" }, hand);
          make("path", { d: "M51.5 73 C51.5 64 61.5 64 61.5 73 L63 75 L50 75 Z", fill: "#f5c518", stroke: "#8a6d00", "stroke-width": LW, "stroke-linejoin": "round" }, bell);
          make("circle", { cx: 56.5, cy: 77, r: 1.6, fill: "#8a6d00" }, bell);
          nameCharacterSpellProps(ctx, hand);
          const lantern = make("g", { class: "nmp nmp-lantern" }, hand);
          make("circle", { class: "nmp-lantern-glow", cx: 56.5, cy: 74, r: 9, fill: "#ffd84a", "fill-opacity": 0.35 }, lantern);
          make("rect", { x: 52.5, y: 69, width: 8, height: 10, rx: 2, fill: "#ffe9a3", stroke: "#6b4a2f", "stroke-width": LW }, lantern);
          make("path", { d: "M54 69 C54 65 59 65 59 69", fill: "none", stroke: "#6b4a2f", "stroke-width": 1.2 }, lantern);
        } else {
          const cable = make("g", { class: "nmp nmp-cable" }, hand);
          make("path", { d: "M7 68 C4 76 12 82 6 90", fill: "none", stroke: "#33323a", "stroke-width": 1.6, "stroke-linecap": "round" }, cable);
          make("rect", { x: 3, y: 64, width: 8, height: 6, rx: 1.4, fill: "#6b7a8f", stroke: "#33323a", "stroke-width": 1 }, cable);
          for (const x of [5, 9]) make("path", { d: `M${x} 64 L${x} 61`, stroke: "#9aa0a6", "stroke-width": 1.2 }, cable);
        }
      }
      //: The head slots: headphones and a nightcap on top, reading glasses on
      //: the face (in the face group, so they follow the eyes).
      const phones = make("g", { class: "nmp nmp-headphones" }, top);
      make("path", { d: "M7 30 C5 3 59 3 57 30", fill: "none", stroke: "#2b2a33", "stroke-width": 3.2, "stroke-linecap": "round" }, phones);
      for (const x of [5, 59]) make("rect", { x: x - 4.5, y: 23, width: 9, height: 14, rx: 4.5, fill: "#e2574c", stroke: "#2b2a33", "stroke-width": LW }, phones);
      //: Not over a hat it wears already: two hats at once (K14).
      if (capSlot) {
        const cap = make("g", { class: "nmp nmp-nightcap" }, top);
        make("path", { d: "M9 15 C13 1 30 -5 42 -1 C52 3 59 11 63 24 L57 22 C51 12 41 9 31 11 C23 12 16 14 9 15 Z", fill: "#4f7fd9", stroke: "#23407a", "stroke-width": LW, "stroke-linejoin": "round" }, cap);
        make("path", { d: "M8 16 C18 9 46 7 58 14", fill: "none", stroke: "#f5f4ef", "stroke-width": 4, "stroke-linecap": "round" }, cap);
        make("circle", { cx: 63, cy: 24, r: 3.4, fill: "#f5f4ef", stroke: "#9aa0a6", "stroke-width": 1 }, cap);
      }
      //: Not over glasses it wears already: two pairs at once (K14).
      if (eyes.length === 2 && !eyewear) {
        const glasses = make("g", { class: "nmp nmp-glasses" }, head);
        for (const [x, y] of eyes) make("circle", { cx: x, cy: y, r: 5.4, fill: "#ffffff", "fill-opacity": 0.18, stroke: "#6b4a2f", "stroke-width": 1.3 }, glasses);
        stroke(`M${eyes[0][0] + 5.4} ${eyes[0][1]} Q32 ${eyes[0][1] - 2.4} ${eyes[1][0] - 5.4} ${eyes[1][1]}`, glasses, 1.2, "#6b4a2f");
      }
    }
    //: **What it holds shows in the head mark too** (INBOX 426 f, the owner:
    //: "they still look bland and are missing a lot of the flare they used to
    //: have"). The first faces drew the held thing in a hand raised at the
    //: disc's lower right (a wand, a pickaxe, a mug); the head-only mark had
    //: dropped it, so a name that asked for one showed nothing of it outside
    //: the companion. The same hand and the same drawing as the figure's,
    //: four-fifths size, rising from the mark's lower right edge. Not in the
    //: small mark, which keeps its one cue.
    if (!full && !mini && reading.hand) {
      const hand = make("g", { class: "nmc-mark-hand", transform: "translate(4 -6) scale(0.82)" }, svg);
      outlined("M61 82 Q59 74 56.5 67", base, 6, hand);
      nameCharacterHeld(reading.hand, hand, { hand, make, shape, stroke, outlined, star, heart, base, line, ctx });
    }
    svg.dataset.nmChar = "1";
    if (ctx.creature?.headClear) svg.dataset.nmLevel = "1";
    //: What it holds, so a pose that needs both hands (hanging) can keep the
    //: holding hand down and the thing in it on show.
    if (reading.hand) svg.dataset.nmHeld = reading.hand;
  }

  //: A nigiri about (0, 0), about 18 units wide: held in a hand or, scaled
  //: down, pinned in the hair.
  function nameMarkSushi(make, shape, g) {
    shape("path", { d: "M-8 1.5 C-9 -3 9 -3 8 1.5 C7 4.5 -7 4.5 -8 1.5 Z", fill: "#fbf7ee" }, g);
    shape("path", { d: "M-9.5 -1 C-6 -8 6 -8.5 9.5 -1.5 C5 0.6 -5 0.6 -9.5 -1 Z", fill: "#f58a63" }, g);
    for (const x of [-4.5, -0.5, 4]) make("path", { d: `M${x} -5.6 L${x + 1.6} -1.2`, stroke: "#ffe1d2", "stroke-width": 0.9, "stroke-linecap": "round" }, g);
    make("rect", { x: -1.7, y: -6.4, width: 3.4, height: 10.6, rx: 0.8, fill: "#24352b" }, g);
  }

  //: **Which of its colours a held thing's own colour takes the place of** (`handtone`): the first thing filled, as things are drawn body first,
  //: but for these, whose body comes later or is a line. A colour as `nmPaint` says it. A gesture is a hand, so it has none.
  const NM_DYED = {
    guitar: "orange", lute: "#d39a55", plant: "coral", icecream: "#f6b8cd", lamp: "wood", telescope: "#f0c14b", trophy: "#f0c14b", lightblade: "gl", goldstaff: "red",
    key: "#f0c14b", ankh: "#f0c14b", crook: "#f0c14b", katana: "#f5f0e4", wandmoon: "pink", sword: "#8a5a2b", trident: "#f5c518", magnifier: "#2b2a33", bow: "#8a5a2b",
    fishingrod: "#8a5a2b", wand: "#2b2a33", sushi: "#f58a63", tableflip: "#8a5a2b", thumbsup: "", peace: "", wave: "",
  };

  function nmDyeHeld(ctx, g, kind) {
    const hex = K.NM_TONES[ctx.style.handtone];
    const every = (node) => [...node.children].flatMap((one) => [one, ...every(one)]);
    const parts = hex ? every(g) : [];
    const filled = parts.map((one) => one.getAttribute("fill")).find((fill) => fill && fill !== "none");
    const own = kind in NM_DYED ? K.nmPaint(NM_DYED[kind], ctx.paint) : filled;
    if (!own || !hex) return;
    //: The dark lines that went with the old colour go with the new one: a thing's edge and ribs, or the wider line under a line.
    const shade = K.nmLineFor(hex);
    const dark = new Set([K.nmLineFor(own), K.nmMix(own, "#000000", 0.2), own === "#f0c14b" ? "#94701a" : ""]);
    for (const one of parts) {
      for (const at of ["fill", "stroke"]) {
        const was = one.getAttribute(at);
        if (was === own) one.setAttribute(at, hex);
        else if (dark.has(was)) one.setAttribute(at, shade);
      }
    }
  }

  //: The thing in its right hand, drawn about the hand at (56.5, 67). Every
  //: kind the name can ask for has a shape; a gesture raises the arm.
  function nameCharacterHeld(kind, arm, t) {
    const { make, shape, stroke, outlined, star, heart } = t;
    const hx = 57;
    const hy = 67;
    const g = make("g", { class: "nmc-held" }, t.hand);
    const wood = "#8a5a2b";
    const steel = "#c9d1d9";
    const pole = (x1, y1, x2, y2, colour = wood, width = 2) => outlined(`M${x1} ${y1} L${x2} ${y2}`, colour, width, g);
    switch (kind) {
      case "mug":
        shape("rect", { x: hx - 1, y: hy - 7, width: 8, height: 9, rx: 2, fill: "#f5f4ef" }, g);
        stroke(`M${hx + 7} ${hy - 5} C${hx + 11} ${hy - 5} ${hx + 11} ${hy} ${hx + 7} ${hy}`, g, 1.4, "#6b7a8f");
        make("path", { class: "nm-steam", d: `M${hx + 2} ${hy - 10} Q${hx + 4} ${hy - 13} ${hx + 2} ${hy - 16}`, fill: "none", stroke: "#9aa0a6", "stroke-width": 1, "stroke-linecap": "round" }, g);
        break;
      case "beer":
        shape("rect", { x: hx - 1, y: hy - 9, width: 8, height: 11, rx: 1.5, fill: "#f0b429" }, g);
        make("path", { d: `M${hx - 1.5} ${hy - 9} C${hx} ${hy - 13} ${hx + 7} ${hy - 13} ${hx + 7.5} ${hy - 9} Z`, fill: "#ffffff" }, g);
        break;
      case "wine":
        shape("path", { d: `M${hx - 2} ${hy - 12} L${hx + 6} ${hy - 12} C${hx + 6} ${hy - 6} ${hx - 2} ${hy - 6} ${hx - 2} ${hy - 12} Z`, fill: "#8e1b3a" }, g);
        stroke(`M${hx + 2} ${hy - 7} L${hx + 2} ${hy - 1} M${hx - 1} ${hy - 1} L${hx + 5} ${hy - 1}`, g, 1, "#9aa0a6");
        break;
      case "book":
        shape("rect", { x: hx - 2, y: hy - 8, width: 10, height: 12, rx: 1.2, fill: "#3b6fb6" }, g);
        stroke(`M${hx} ${hy - 6} L${hx + 6} ${hy - 6}`, g, 1, "#ffffff");
        break;
      case "phone":
        shape("rect", { x: hx - 1, y: hy - 10, width: 7, height: 12, rx: 1.6, fill: "#2b2a33" }, g);
        make("rect", { x: hx, y: hy - 9, width: 5, height: 9, rx: 0.8, fill: "#7cc4f0" }, g);
        break;
      case "flower":
        pole(hx, hy, hx + 2, hy - 12, "#59a14f", 1.2);
        for (let i = 0; i < 5; i += 1) make("circle", { cx: hx + 2 + Math.cos(i * 1.26) * 2.6, cy: hy - 14 + Math.sin(i * 1.26) * 2.6, r: 2.2, fill: "#e36fa6", stroke: "#7a1f4f", "stroke-width": 0.5 }, g);
        make("circle", { cx: hx + 2, cy: hy - 14, r: 1.5, fill: "#f5c518" }, g);
        break;
      case "balloon":
        stroke(`M${hx} ${hy} Q${hx + 4} ${hy - 12} ${hx + 2} ${hy - 22}`, g, 0.8, "#6b7a8f");
        shape("ellipse", { class: "nm-balloon", cx: hx + 2, cy: hy - 28, rx: 6, ry: 7.4, fill: "#e2574c" }, g);
        break;
      case "pizza":
        shape("path", { d: `M${hx - 3} ${hy - 4} L${hx + 11} ${hy - 8} L${hx + 4} ${hy + 5} Z`, fill: "#f5c542" }, g);
        for (const [dx, dy] of [[4, -4], [6, 0]]) make("circle", { cx: hx + dx, cy: hy + dy, r: 1.2, fill: "#c0392b" }, g);
        break;
      case "donut":
        shape("circle", { cx: hx + 3, cy: hy - 4, r: 6, fill: "#e8a0c0" }, g);
        make("circle", { cx: hx + 3, cy: hy - 4, r: 2, fill: "#c86a94", stroke: "#7a1f4f", "stroke-width": 1 }, g);
        break;
      case "sushi":
        //: A nigiri held up: a rice pillow, a salmon slice with its pale
        //: lines, a band of nori round the middle.
        nameMarkSushi(make, shape, make("g", { transform: `translate(${hx + 1.5} ${hy - 4}) rotate(-14)` }, g));
        break;
      case "sword":
        pole(hx, hy + 2, hx + 3, hy - 22, steel, 2.4);
        stroke(`M${hx - 3} ${hy - 2} L${hx + 5} ${hy - 1}`, g, 2, "#8a5a2b");
        break;
      case "spear":
      case "trident":
        pole(hx - 1, hy + 10, hx + 2, hy - 24);
        if (kind === "spear") shape("path", { d: `M${hx + 2} ${hy - 30} L${hx - 1} ${hy - 23} L${hx + 5} ${hy - 23} Z`, fill: steel }, g);
        else stroke(`M${hx - 3} ${hy - 30} L${hx - 3} ${hy - 24} L${hx + 7} ${hy - 24} L${hx + 7} ${hy - 30} M${hx + 2} ${hy - 32} L${hx + 2} ${hy - 24}`, g, 1.6, "#f5c518");
        break;
      case "wand":
        pole(hx - 1, hy + 2, hx + 6, hy - 12, "#2b2a33", 1.6);
        star(hx + 7, hy - 14, 3.4, "#f5c518", g, "nm-spark");
        break;
      case "magnifier":
        pole(hx, hy, hx + 4, hy - 6, "#2b2a33", 1.6);
        make("circle", { cx: hx + 7, cy: hy - 10, r: 4.6, fill: "#cfe8ff", "fill-opacity": 0.5, stroke: "#2b2a33", "stroke-width": 1.6 }, g);
        break;
      case "mic":
        pole(hx, hy, hx + 2, hy - 7, "#2b2a33", 2);
        shape("circle", { cx: hx + 2.5, cy: hy - 10, r: 3.4, fill: "#9aa0a6" }, g);
        break;
      case "controller":
        shape("path", { d: `M${hx - 5} ${hy - 6} C${hx - 7} ${hy + 2} ${hx - 2} ${hy + 3} ${hx} ${hy} L${hx + 6} ${hy} C${hx + 8} ${hy + 3} ${hx + 13} ${hy + 2} ${hx + 11} ${hy - 6} Z`, fill: "#33323a" }, g);
        make("circle", { cx: hx + 7, cy: hy - 3.5, r: 1, fill: "#e2574c" }, g);
        break;
      case "paintbrush":
        //: A handle, a steel ferrule and a tuft of paint-loaded bristles: the
        //: stump was a triangle 3 wide.
        pole(hx, hy + 2, hx + 4, hy - 12, wood, 2.2);
        stroke(`M${hx + 3.3} ${hy - 12.6} L${hx + 4.6} ${hy - 15.4}`, g, 3.2, steel);
        shape("path", { d: `M${hx + 2.6} ${hy - 15} C${hx + 1.6} ${hy - 21} ${hx + 5} ${hy - 25} ${hx + 7.4} ${hy - 24} C${hx + 8.4} ${hy - 20} ${hx + 7.4} ${hy - 16} ${hx + 6.4} ${hy - 15} Z`, fill: "#4e79a7" }, g);
        break;
      case "hammer":
      case "axe":
      case "pickaxe":
        pole(hx, hy + 4, hx + 2, hy - 16);
        if (kind === "hammer") shape("rect", { x: hx - 4, y: hy - 21, width: 12, height: 6, rx: 1.2, fill: "#6b7a8f" }, g);
        else if (kind === "axe") shape("path", { d: `M${hx + 2} ${hy - 16} C${hx + 10} ${hy - 20} ${hx + 12} ${hy - 10} ${hx + 2} ${hy - 10} Z`, fill: steel }, g);
        else shape("path", { d: `M${hx - 8} ${hy - 14} C${hx - 2} ${hy - 22} ${hx + 6} ${hy - 22} ${hx + 12} ${hy - 14} C${hx + 6} ${hy - 18} ${hx - 2} ${hy - 18} ${hx - 8} ${hy - 14} Z`, fill: "#4fd1c5" }, g);
        break;
      case "fishingrod":
        pole(hx, hy + 2, hx + 10, hy - 24, wood, 1.4);
        stroke(`M${hx + 10} ${hy - 24} L${hx + 12} ${hy - 6}`, g, 0.6, "#9aa0a6");
        break;
      case "bow":
        stroke(`M${hx + 2} ${hy - 16} C${hx + 12} ${hy - 8} ${hx + 12} ${hy + 4} ${hx + 2} ${hy + 10}`, g, 1.8, wood);
        stroke(`M${hx + 2} ${hy - 16} L${hx + 2} ${hy + 10}`, g, 0.6, "#dcdcdc");
        break;
      case "blaster":
        shape("path", { d: `M${hx - 3} ${hy - 6} L${hx + 11} ${hy - 6} L${hx + 11} ${hy - 2} L${hx + 3} ${hy - 2} L${hx + 1} ${hy + 3} L${hx - 2} ${hy + 3} Z`, fill: "#7b61c4" }, g);
        break;
      case "tableflip":
        //: A table caught mid-flip: its top and two legs, tilted off the hand
        //: (a lone brown bar read as a stick).
        {
          const tbl = make("g", { transform: `rotate(-52 ${hx + 3} ${hy - 6})` }, g);
          shape("rect", { x: hx - 6, y: hy - 12, width: 18, height: 3.6, rx: 1, fill: wood }, tbl);
          for (const lx of [hx - 4.4, hx + 8.4]) shape("rect", { x: lx, y: hy - 9, width: 2.2, height: 7, rx: 0.8, fill: wood }, tbl);
        }
        break;
      case "wave":
      case "thumbsup":
      case "peace":
        arm.classList.add("nmc-raised");
        //: The raised arm shows in the figure (`.nmc-raised`, not the
        //: `.nmb-hold` pair, which is the hanging reach): only the digits
        //: were too small for 64 px, so they are longer and wider.
        if (kind === "thumbsup") shape("ellipse", { cx: hx + 1, cy: hy - 5, rx: 2.3, ry: 4.4, fill: t.base }, g);
        if (kind === "peace") shape("ellipse", { cx: hx + 1.6, cy: hy - 5, rx: 1.8, ry: 4.6, fill: t.base }, g);
        if (kind === "peace") shape("ellipse", { cx: hx - 2.2, cy: hy - 4.6, rx: 1.8, ry: 4.6, fill: t.base, transform: `rotate(-22 ${hx - 2.2} ${hy - 4.6})` }, g);
        break;
      default:
        K.nmHeld(t.ctx, g, kind, hx, hy, () => heart(hx + 2, hy - 4, 2.6, "#e8364f", g));
    }
    nmDyeHeld(t.ctx, g, kind);
  }

  // --- what a face does when you meet it ------------------------------------
  //: The owner: "maybe the eyes and heads can tilt slightly to follow the
  //: user's mouse if toggled?? and they can do something if clicked?? can
  //: there also be a way to expand them or have them sit in the corner of the
  //: screen ... but it has to be movable or hidable ... so it doesnt get
  //: annoying". Four pieces, each behind its own Appearance setting where it
  //: could get in the way: a click reaction, a large viewer, eyes that follow
  //: the pointer, and a companion in the corner (off until asked for).
  Object.assign(K, { drawCharacterFront, nameMarkSushi });
})();
