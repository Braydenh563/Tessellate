// screensaver-nature.js: Rain on the window (owner, 2026-12-22), an animated background grown into a scene: a window seat
// with a lamp, and a wet street. The drops on the glass are the background's own (screensaver-art.js).
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { art, css, ease } = P;

  const PANE = 520;
  const PANES = 6;
  const FAR = 0.3; // the street's share of the camera's way
  const SILL = 812;
  //: One light of the window, half a post at each side of it, and the seat under it.
  const pane = (WOOD) => (ctx, roll, w) => {
    for (const x of [0, w]) P.boards(ctx, x - 17, 0, 34, 822, { colour: WOOD, roll, wide: 17 });
    P.boards(ctx, 0, 0, w, 40, { colour: WOOD, roll, wide: 40, across: true });
    P.boards(ctx, 0, 330, w, 15, { colour: P.tone(WOOD, 0.94), roll, wide: 15, across: true });
    P.boards(ctx, 0, 806, w, 26, { colour: P.tone(WOOD, 1.12), roll, wide: 26, across: true });
    P.boards(ctx, 0, 832, w, 168, { colour: P.tone(WOOD, 0.74), roll, wide: 84 });
  };
  // --- what is on the sill: every painter's foot is the foot of its picture ---
  function cushion(ctx, roll, w, h) {
    const c = roll.pick([[134, 72, 66], [82, 98, 116], [128, 108, 70]]);
    P.shape(ctx, css(c), () => ctx.roundRect(4, h - 32, w - 8, 30, 14));
    P.shape(ctx, css(P.tone(c, 1.3)), () => ctx.roundRect(10, h - 31, w - 20, 12, 6));
  }
  function books(ctx, roll, w, h) {
    let y = h;
    for (let i = 0; i < 3 + Math.floor(roll() * 2); i += 1) {
      const wide = roll.of(88, 116);
      y -= 17;
      P.boards(ctx, (w - wide) / 2 + roll.near(5), y, wide, 16, { colour: roll.pick([[72, 92, 104], [176, 136, 84], [122, 62, 58], [86, 104, 76]]), roll, wide: 16, across: true });
    }
  }
  function cup(ctx, _, w, h) {
    P.shape(ctx, css([214, 200, 178]), () => ctx.roundRect(4, h - 28, 28, 28, 4));
    P.line(ctx, [[31, h - 23], [41, h - 19], [39, h - 10], [30, h - 7]], 3, css([200, 186, 164]));
  }
  const pot = (ctx, x, h, c) => P.shape(ctx, css(c), () => { ctx.moveTo(x - 38, h - 54); ctx.lineTo(x + 38, h - 54); ctx.lineTo(x + 28, h); ctx.lineTo(x - 28, h); });
  function ivy(ctx, roll, w, h) {
    pot(ctx, w / 2, h, [170, 100, 74]);
    for (let i = 0; i < 9; i += 1) {
      const [x, a] = [w / 2 + roll.near(30), roll.of(-1, 1)];
      const points = L.list(6, (n) => [x + a * n * 13, h - 54 - Math.sin(n * 0.9) * 34 * (1 - n * 0.09) + n * n * 2]);
      P.line(ctx, points, 2, css([66, 92, 56]));
      for (const [lx, ly] of points) P.leaves(ctx, lx, Math.min(ly, h - 8), 13, { colour: [84, 118, 70], roll, dab: 6 });
    }
  }
  function geranium(ctx, roll, w, h) {
    pot(ctx, w / 2, h, [140, 92, 76]);
    for (let i = 0; i < 11; i += 1) {
      const [a, long] = [roll.near(0.8), roll.of(40, 104)];
      const [x, y] = [w / 2 + Math.sin(a) * long, h - 52 - Math.cos(a) * long];
      P.line(ctx, [[w / 2 + a * 14, h - 54], [x, y]], 2.4, css([84, 104, 62]));
      if (i % 3) P.leaves(ctx, x, y + 10, 18, { colour: [92, 126, 72], roll, dab: 9 });
      else for (let k = 0; k < 9; k += 1) P.disc(ctx, x + roll.near(11), y + roll.near(8), 5, css(P.tone([206, 84, 82], roll.of(0.8, 1.2))));
    }
  }
  function ship(ctx, _, w, h) {
    P.boards(ctx, 28, h - 10, w - 56, 10, { colour: [92, 74, 58], roll: P.dice(3), wide: 10, across: true });
    P.shape(ctx, css([122, 78, 56]), () => { ctx.moveTo(18, h - 40); ctx.quadraticCurveTo(w / 2, h - 28, w - 16, h - 46); ctx.quadraticCurveTo(w - 34, h - 10, w / 2, h - 10); ctx.quadraticCurveTo(34, h - 10, 18, h - 40); });
    for (const [x, tall] of [[w * 0.36, 82], [w * 0.62, 96]]) {
      P.line(ctx, [[x, h - 34], [x, h - 34 - tall]], 2.4, css([150, 122, 88]));
      for (const [y, wide] of [[0.1, 17], [0.5, 23]]) P.shape(ctx, css([222, 208, 180]), () => { const at = h - 34 - tall + y * tall; ctx.moveTo(x - wide * 0.8, at); ctx.lineTo(x + wide * 0.8, at); ctx.quadraticCurveTo(x + wide * 1.5, at + 16, x + wide, at + 30); ctx.lineTo(x - wide, at + 30); ctx.quadraticCurveTo(x - wide * 0.4, at + 16, x - wide * 0.8, at); });
    }
  }
  function radio(ctx, roll, w, h) {
    P.boards(ctx, 6, h - 76, w - 12, 72, { colour: [142, 92, 62], roll, wide: 72, across: true });
    P.shape(ctx, css([196, 172, 130]), () => ctx.roundRect(16, h - 66, w * 0.5, 50, 5));
    for (let x = 22; x < 12 + w * 0.5; x += 6) P.line(ctx, [[x, h - 62], [x, h - 20]], 1.6, css([110, 84, 60]));
    P.shape(ctx, css([246, 214, 150]), () => ctx.roundRect(w * 0.64, h - 64, w * 0.26, 16, 3));
    for (const x of [w * 0.7, w * 0.84]) P.disc(ctx, x, h - 28, 9, css([70, 52, 42]));
    P.line(ctx, [[w - 22, h - 74], [w - 10, 6]], 2, css([176, 176, 180]));
  }
  //: A cat asleep in a ring, its tail over its nose.
  function cat(ctx, roll, w, h) {
    const c = roll.pick([[176, 120, 76], [92, 88, 92], [206, 196, 182]]);
    P.disc(ctx, w / 2 + 6, h - 30, 66, css(P.tone(c, 0.86)), 29);
    P.disc(ctx, w / 2 + 12, h - 37, 52, css(c), 20);
    for (let i = 0; i < 9; i += 1) P.line(ctx, [[w / 2 - 10 + i * 10, h - 56], [w / 2 - 14 + i * 11, h - 40]], 3.4, css(P.tone(c, 0.66), 0.6));
    P.disc(ctx, 40, h - 24, 23, css(P.tone(c, 1.06)), 18);
    for (const x of [26, 48]) P.shape(ctx, css(P.tone(c, 0.9)), () => { ctx.moveTo(x - 8, h - 34); ctx.lineTo(x - 2, h - 53); ctx.lineTo(x + 8, h - 38); });
    P.line(ctx, [[27, h - 23], [33, h - 21]], 1.6, css([46, 36, 32]));
    P.line(ctx, [[w - 14, h - 26], [w - 36, h - 8], [70, h - 7], [32, h - 13]], 13, css(P.tone(c, 0.78)));
  }
  function stand(ctx, roll, w, h) {
    P.shape(ctx, css([92, 78, 66]), () => ctx.roundRect(w / 2 - 24, h - 9, 48, 9, 3));
    P.boards(ctx, w / 2 - 3, 6, 6, h - 12, { colour: [140, 118, 88], roll, wide: 6 });
  }
  //: Each: width, height, painter, and what somebody does beside it.
  const THINGS = {
    cushion: [250, 36, cushion], lamp: [60, 110, stand], books: [130, 76, books], cup: [44, 32, cup], ivy: [190, 116, ivy], geranium: [210, 170, geranium], ship: [150, 140, ship], radio: [150, 120, radio], cat: [170, 66, cat],
  };
  function street(ctx, roll, w, h) {
    for (const [low, tall, colour] of [[14, 24, [40, 46, 66]], [26, 20, [28, 32, 48]]]) for (let x = -4; x < w;) {
      const [wide, top] = [roll.of(11, 24), h - low - 8 - roll() * tall + (low > 20 ? 14 : -8)];
      P.shape(ctx, css(P.tone(colour, roll.of(0.85, 1.15))), () => { ctx.moveTo(x, h); ctx.lineTo(x, top + 4); ctx.lineTo(x + wide * (roll() < 0.5 ? 0.5 : 0.02), top); ctx.lineTo(x + wide, top + 4); ctx.lineTo(x + wide, h); });
      if (roll() < 0.4) P.boards(ctx, x + wide * 0.7, top - 1, 2, 5, { colour, roll, wide: 2 });
      x += wide * roll.of(0.9, 1.05);
    }
  }
  function towers(ctx, roll, w, h) {
    for (const [tall, colour] of [[h * 0.95, [44, 50, 74]], [h * 0.6, [30, 34, 52]]]) for (let x = -4; x < w; x += roll.of(9, 20)) P.shape(ctx, css(P.tone(colour, roll.of(0.8, 1.2))), () => ctx.rect(x, h - tall * roll.of(0.35, 1), roll.of(8, 17), h));
  }
  //: Hills over the water, and the masts of what is tied up.
  function quay(ctx, roll, w, h) {
    const line = P.wave(roll, 0.006, 3);
    P.shape(ctx, css([38, 44, 64]), () => { ctx.moveTo(0, h); for (let x = 0; x <= w; x += 6) ctx.lineTo(x, h - 20 - 9 * line(x)); ctx.lineTo(w, h); });
    P.shape(ctx, css([26, 34, 52]), () => ctx.rect(0, h - 13, w, 13));
    for (let i = 0; i < 15; i += 1) { const [x, tall] = [roll() * w, roll.of(12, 34)]; P.line(ctx, [[x, h - 8], [x, h - 8 - tall]], 1, css([66, 70, 88])); P.shape(ctx, css([54, 58, 76]), () => ctx.ellipse(x + 2, h - 8, 9, 3, 0, 0, Math.PI)); }
  }
  function trees(ctx, roll, w, h) {
    for (const [low, colour] of [[16, [36, 48, 56]], [4, [24, 34, 40]]]) for (let x = -6; x < w; x += roll.of(8, 20)) { const r = roll.of(9, 21); P.disc(ctx, x, h - low - r * 0.8, r, css(P.tone(colour, roll.of(0.8, 1.15))), r * 1.2); }
  }
  //: What is behind the wet glass this time. Through it anything is only its lights: `lights(roll)` says where they are,
  //: how big and in which of the `tints`; `more` is whether cars and trams go by, and how much of a light lies on the wet.
  const WARM = [[1, 0.7, 0.36], [1, 0.8, 0.52], [1, 0.52, 0.3], [0.62, 0.86, 0.86], [0.96, 0.4, 0.34]];
  const NEON = [[1, 0.34, 0.62], [0.3, 0.8, 1], [0.7, 0.44, 1], [1, 0.76, 0.42], [0.4, 0.95, 0.76]];
  const VIEWS = {
    street: { roofs: street, cars: true, wet: 0.2, haze: [0.5, 0.32, 0.2], lights: (roll) => L.list(60, (i) => ({ x: roll.of(-100, 2400), y: i < 18 ? roll.of(600, 730) : roll.of(330, 690), r: i < 18 ? roll.of(54, 96) : roll.of(20, 48), c: i < 18 ? WARM[i % 5] : WARM[roll() < 0.8 ? 1 : 3] })) },
    //: High up: windows in columns, and signs in all their colours far below.
    towers: { roofs: towers, cars: true, wet: 0.12, haze: [0.34, 0.24, 0.5], lights: (roll) => L.list(84, (i) => (i < 14 ? { x: roll.of(-100, 2400), y: roll.of(560, 740), r: roll.of(52, 104), c: NEON[i % 5] } : { x: Math.round(roll.of(-3, 44)) * 54 + (i % 3) * 13, y: 150 + Math.round(roll.of(0, 15)) * 36, r: roll.of(15, 25), c: roll() < 0.72 ? WARM[1] : [0.7, 0.86, 1] })) },
    //: The quay's lamps in a row, long in the water; red and green on the masts.
    harbour: { roofs: quay, wet: 0.36, haze: [0.2, 0.3, 0.38], lights: (roll) => L.list(48, (i) => (i < 15 ? { x: -80 + i * 172 + roll.near(26), y: 650 + roll.near(12), r: roll.of(52, 72), c: WARM[i % 2] } : { x: roll.of(-100, 2400), y: roll.of(430, 640), r: roll.of(14, 30), c: roll.pick([[1, 0.3, 0.26], [0.3, 0.95, 0.6], WARM[1], [0.86, 0.94, 1]]) })) },
    //: A garden with its lights left on, strung from tree to tree, and a neighbour's window or two.
    garden: { roofs: trees, wet: 0.08, haze: [0.3, 0.3, 0.16], lights: (roll) => {
      const from = roll() * 300;
      return L.list(74, (i) => {
        if (i < 6) return { x: roll.of(-60, 2400), y: roll.of(560, 660), r: roll.of(52, 78), c: WARM[1] };
        const [string, u] = [Math.floor((i - 6) / 17), ((i - 6) % 17) / 16];
        return { x: string * 560 - 60 + from + u * 600, y: 440 + (string % 2) * 74 + 104 * (1 - (2 * u - 1) ** 2), r: 21 + roll() * 9, c: string % 3 ? WARM[1] : NEON[i % 5] };
      });
    } },
  };
  //: Somebody going home under an umbrella, as wet glass shows them.
  function walker(ctx) {
    ctx.filter = "blur(3px)";
    P.shape(ctx, css([26, 28, 40]), () => ctx.roundRect(30, 44, 24, 58, 10));
    P.disc(ctx, 42, 42, 9, css([40, 38, 46]));
    for (const x of [36, 48]) P.line(ctx, [[42, 96], [x, 128]], 7, css([22, 24, 34]));
    P.shape(ctx, css([120, 60, 62]), () => { ctx.moveTo(4, 34); ctx.quadraticCurveTo(42, -12, 80, 34); });
    ctx.filter = "none";
  }

  //: What is on the seat this time: a cushion and a lamp always, a plant to water, and three more of what there is.
  function laid(kit) {
    const { rolls } = P.travel(kit);
    const roll = rolls("sill");
    const bag = (list) => { const own = [...list]; for (let i = own.length - 1; i > 0; i -= 1) { const j = Math.floor(roll() * (i + 1)); [own[i], own[j]] = [own[j], own[i]]; } return own; };
    const rest = bag(["books", "ship", "radio", "cat", "geranium", "ivy"]);
    const plant = rest.splice(rest.findIndex((name) => name === "ivy" || name === "geranium"), 1)[0];
    const mids = bag([...rest.slice(0, 3), plant]);
    //: The cushion and the lamp are side by side, near the middle; the rest is about them.
    const [soft, light] = roll() < 0.5 ? [2, 3] : [3, 2];
    mids.splice(2, 0, ...(soft < light ? ["cushion", "lamp"] : ["lamp", "cushion"]));
    const things = mids.map((name, i) => ({ name, x: PANE * (i + 0.5) + (name === "cushion" || name === "lamp" ? roll.near(24) : roll.near(110)), flip: roll() < 0.5 }));
    const by = things.find((one) => one.name === "lamp").x;
    const cupX = by + (soft < light ? 1 : -1) * roll.of(150, 190);
    things.push({ name: "cup", x: cupX, flip: false });
    return { things, cupX, lamp: by, cushion: things.find((one) => one.name === "cushion").x, plant: things.find((one) => one.name === plant).x, wide: PANE * PANES };
  }

  screensaverPlaces.rain = (kit) => {
    const { roll, cells } = kit;
    const sill = laid(kit);
    const glass = art(kit, "rain", { hue: 208, density: 0.9, wide: PANE * 4 });
    const T = P.travel(kit);
    const name = roll.pick(Object.keys(VIEWS));
    const view = VIEWS[name];
    const wood = roll.pick([[128, 100, 76], [98, 72, 60], [142, 134, 122], [92, 104, 104]]);
    const S = {
view: name, lights: view.lights(roll).map((one) => ({ ...one, p: roll() * 900, on: roll.of(160, 700) })),
      cars: T.passer({ far: FAR, gap: [4, 18], speed: [120, 230], room: 250, start: () => ({ y: roll.of(738, 768) }) }), tram: T.passer({ far: FAR, gap: [50, 180], speed: [90, 130], room: 700 }),
      walkers: T.passer({ far: FAR, gap: [10, 70], speed: [26, 44], room: 60, start: () => ({ n: roll() < 0.3 ? 2 : 1, y: roll.of(640, 668) }) }), mark: { at: -999, x: 700 }, turn: roll() * 90,
    };
    const lamp = () => 0.95 + 0.05 * Math.sin(kit.t * 0.9);
    //: It comes down harder for a while, and eases.
    const hard = () => 0.62 + 0.38 * Math.sin(kit.t * 0.011 + S.turn) * Math.sin(kit.t * 0.0047 + S.turn * 2);
    const spot = (id, x, acts, weight, more) => ({ id, x, secs: [30, 80], acts, when: () => weight, ...more });
    const light = { amb: [0.34, 0.3, 0.32], key: [0.12, 0.1, 0.09], air: [0.1, 0.12, 0.18], rim: [0.3, 1, 0.5], rimC: [0.4, 0.5, 0.66], season: [0, 0, 0, 0] };
    const draws = Math.floor(sill.cushion / PANE) * PANE + (sill.lamp > sill.cushion ? -180 : PANE + 180); // the pane past the cushion
    return {
      wide: sill.wide, line: 700, S, world: { sky: ["wet"], hour: "night" }, light: () => light, strolls: true, going: 6, from: Math.max(0, (sill.cushion + sill.lamp) / 2 - kit.size[0] / 2),
      start: () => ({ x: kit.size[0] < 900 ? sill.lamp - 110 : sill.cushion + roll.near(60) }),
      ground: () => ({ y: 822, size: 1.02 }),
      lamps: ({ cam }) => [{ x: sill.lamp - cam.x, y: 690, reach: 900, power: lamp(), colour: [1.25, 0.8, 0.44] }],
      lightOn: (guest) => { const by = Math.max(0, 1 - Math.abs(guest.x - sill.lamp) / 1100) * lamp(); return [0.42, 0.42, 0.5].map((v, i) => v + by * [0.62, 0.42, 0.22][i]); },
      spots: [
        spot("cushion", sill.cushion, ["read", "knit", "tea", "daydream"], 2.4, { y: 800, pose: "sit" }), spot("doze", sill.cushion - 20, ["nap", "yawn"], 1, { y: 800 }), spot("lamp", sill.lamp - 90, ["journal", "sketch", "puzzle"], 1.5, { pose: "sit" }),
        spot("draw", draws, ["look", "stretch"], 1.7, { secs: [12, 20], on: () => { S.mark = { at: kit.t, x: draws - 10 }; } }), spot("water", sill.plant + 110, ["plant", "look"], 0.9, { secs: [9, 14], face: -1 }), spot("watch", sill.wide - 300, ["look", "rest"], 1.2), spot("start", 300, ["look", "stretch"], 0.8),
      ],
      paint: () => {
        glass.again();
        const shade = (c) => { const g = c.createLinearGradient(0, 0, 0, 92); g.addColorStop(0, css([214, 158, 92])); g.addColorStop(1, css([255, 226, 168])); P.shape(c, g, () => { c.moveTo(42, 4); c.lineTo(108, 4); c.lineTo(144, 92); c.lineTo(6, 92); }); };
        return [["pane0", PANE, 1000, pane(wood)], ["pane1", PANE, 1000, pane(wood)], ["street", 300, 60, view.roofs, { share: 0.6 }], ["walker", 84, 134, walker], ["shade", 150, 100, shade], ...[...new Set(sill.things.map((one) => one.name))].map((name) => [name, ...THINGS[name]])];
      },
      frame(k, t, dt) {
        glass.step(dt);
        outside(k, t);
        //: The glass has a place in the window: it is as wide as four lights, and its ends are behind a post.
        const own = PANE * 4;
        for (let x = -(k.cam.x % own); x < k.size[0]; x += own) glass.draw(k.back, [x, 0, own, 1000], { tone: [0.9, 0.95, 1, 0.5 + 0.45 * hard()] });
        breath(k, t);
        seat(k);
      },
    };
    function outside(k, t) {
      const { back: stage, cam, pictures: pic, sheet, world, size } = k;
      stage.sky(world.sky, 700, !(k.n = ((k.n || 0) + 1) % 6) || k.run.quiet);
      const far = cam.x * FAR;
      stage.sprite(sheet, cells.glow, size[0] / 2, 700, size[0] * 1.5, 420, 0, view.haze, 0.5, 1);
      //: Roofs, drawn so small that the wet glass has already blurred them.
      stage.copy(pic.street, [-160 - far, 330, 2660, 480], { tone: [1, 1, 1, 0.9] });
      for (const one of S.lights) {
        const on = (one.r > 50 ? 1 : ease(-0.2, 0, Math.sin((t + one.p) / one.on * 6))) * (0.88 + 0.12 * Math.sin(t * 0.7 + one.p));
        stage.sprite(sheet, cells.disc, one.x - far, one.y, one.r, one.r, 0, one.c, (one.r > 32 ? 0.24 : 0.42) * on, 1);
        stage.sprite(sheet, cells.ring, one.x - far, one.y, one.r, one.r, 0, one.c, 0.18 * on, 1);
        //: And long in the wet street under it.
        if (one.r > 50) stage.sprite(sheet, cells.glow, one.x - far + Math.sin(t * 1.1 + one.p) * 3, 790, one.r * 0.8, 210, 0, one.c, view.wet * on, 1);
      }
      S.walkers.draw((x, one, age) => { for (let i = 0; i < one.n; i += 1) stage.layer(pic.walker, P.box(one.way < 0, x - 36 - i * 58 * one.way, one.y + Math.abs(Math.sin(age * 3 + i)) * 3, 72, 114), { own: 0.4, alpha: 0.85, season: false }); });
      if (!view.cars) return;
      S.cars.draw((x, one) => { for (const [dx, c, r] of [[0, one.way > 0 ? [1, 0.94, 0.8] : [1, 0.24, 0.18], 62], [58, one.way > 0 ? [1, 0.94, 0.8] : [1, 0.24, 0.18], 54]]) { stage.sprite(sheet, cells.disc, x + dx, one.y, r, r, 0, c, 0.34, 1); stage.sprite(sheet, cells.glow, x + dx, one.y + 60, r, 170, 0, c, 0.24, 1); } });
      S.tram.draw((x) => { for (let i = 0; i < 9; i += 1) { stage.sprite(sheet, cells.disc, x + i * 66 - 264, 668, 58, 58, 0, [1, 0.88, 0.62], 0.34, 1); stage.sprite(sheet, cells.glow, x + i * 66 - 264, 780, 60, 160, 0, [1, 0.8, 0.5], 0.14, 1); } });
    }
    //: The breath on the pane and the three tiles drawn in it, going again from the edges in.
    function breath({ back: stage, cam, sheet }, t) {
      const since = t - S.mark.at;
      if (since >= 90) return;
      const [x, there] = [S.mark.x - cam.x, ease(0, 6, since) * (1 - ease(40, 90, since))];
      stage.sprite(sheet, cells.puff, x, 610, 250, 210, 0, [0.7, 0.78, 0.86], 0.42 * there);
      for (const [hx, hy] of [[-21, 14], [21, 14], [0, -22]]) for (let i = 0; i < 24; i += 1) { const a = Math.floor(i / 4) * Math.PI / 3 + Math.PI / 6; const b = a + Math.PI / 3; const u = i % 4 / 4; if (since > 2 + i * 0.16) stage.sprite(sheet, cells.disc, x + hx + 22 * (Math.cos(a) * (1 - u) + Math.cos(b) * u), 610 + hy + 22 * (Math.sin(a) * (1 - u) + Math.sin(b) * u), 5, 5, 0, [0.08, 0.1, 0.16], 0.7 * there); }
    }
    function seat(k) {
      const { back: stage, cam, pictures: pic, sheet } = k;
      for (let i = 0; i < PANES; i += 1) stage.layer(pic[`pane${i % 2}`], [i * PANE - cam.x, 0, PANE, 1000], { season: false, rim: 0.5 });
      for (const one of sill.things) { const [w, h] = THINGS[one.name]; stage.sprite(sheet, cells.glow, one.x - cam.x, SILL + 2, w * 1.05, 18, 0, [0.02, 0.02, 0.03], 0.4); stage.layer(pic[one.name], P.box(one.flip, one.x - w / 2 - cam.x, SILL - h, w, h), { season: false, rim: 0.4 }); }
      stage.layer(pic.shade, [sill.lamp - 75 - cam.x, 622, 150, 100], { own: 0.9, season: false });
      stage.sprite(sheet, cells.glow, sill.lamp - cam.x, 700, 760, 620, 0, [1, 0.62, 0.3], 0.34 * lamp(), 1);
      L.smoke(k, stage, sill.cupX - 4 - cam.x, SILL - 34, { n: 6, tall: 74, size: 17, alpha: 0.2 });
      k.guest?.shadow(stage, { alpha: 0.62, lean: false });
    }
  };
})();
