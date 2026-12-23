// screensaver-home.js: Companion home (L-general-4650; its first room was L-documents-312; its rooms are L-general-5601).
// It is meant to feel like coming in from the cold to a house somebody kept warm: windows with the real hour in them, a
// fire, a chair, things that have been put down and not put away. The companion lives here, and the plant remembers being
// watered. The rooms are painted by screensaver-rooms.js; here is which of them this house has, and what moves in them.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const R = screensaverPaint.rooms;
  const { clamp, ease, mix } = P;
  const { FLOOR, ROOMS, HEARTH, CLOCK } = R;
  const FEET = 872;
  const NEARER = 1.3; // how much quicker what is nearer than the companion goes by
  const OUTSIDE = 0.45; // and how much slower the garden does

  //: What stands out on a room's floor: [picture, middle, foot, wide, high], back to front.
  const STANDS = {
    living: [["plant", 440, 806, 410, 351], ["lamp", 1905, 834, 120, 430], ["chair", 1790, 846, 276, 312], ["cat", 1650, 884, 134, 78]],
    kitchen: [["ktable", 1590, 826, 368, 214]],
    study: [["table", 1360, 814, 172, 242]],
    bedroom: [["bed", 1180, 826, 600, 300]],
    sunroom: [["leafy", 545, 792, 410, 351], ["lamp", 1052, 800, 120, 430], ["wicker", 1240, 836, 260, 302], ["leafy", 1512, 806, 440, 376]],
    hall: [["leafy", 440, 790, 250, 214]],
  };
  const RUGS = { living: [["rug0", 1400, 878, 820, 150], ["rug1", 800, 832, 430, 78]], kitchen: [], study: [["rug0", 900, 862, 760, 138]], bedroom: [["rug1", 1180, 872, 760, 130]], sunroom: [["rug1", 1100, 872, 520, 92]], hall: [["rug1", 250, 806, 260, 56]] };
  //: What hangs in it: [picture, middle, top, how far it swings, how long one swing takes].
  const HANGS = {
    kitchen: [["pan0", 1200, 234, 0.012, 3.1], ["pan1", 1262, 234, 0.016, 2.7], ["pan0", 1322, 234, 0.011, 3.4], ["pan1", 1384, 234, 0.015, 2.9], ["pendant", 1590, 34, 0.006, 6.1]],
    sunroom: [["basket", 800, 34, 0.014, 5.3]], bedroom: [["birds", 960, 34, 0.02, 7.1]],
  };
  const NEAR = { living: [["fore", 330, 640, 528, 450], ["lowtable", 1130, 850, 620, 190]], kitchen: [["chairback", 1240, 800, 230, 260]], study: [["lowtable", 480, 858, 620, 190]], bedroom: [["chest", 620, 880, 520, 170]], sunroom: [["fore", 300, 650, 528, 450], ["fore", 1300, 700, 528, 450]], hall: [["fore", 1080, 690, 528, 450]] };
  //: Its lights: [which, where, high, reach].
  const LIGHTS = {
    living: [["fire", HEARTH.mid, HEARTH.foot - 6, 560], ["lamp", 1905, 412, 520]], kitchen: [["range", 1360, 600, 330], ["lamp", 1590, 374, 520]],
    study: [["lamp", 1060, 540, 460]], bedroom: [["lamp", 1610, 540, 460]], sunroom: [["lamp", 1052, 378, 520]], hall: [["lamp", 420, 216, 480]],
  };

  //: What there is to do in each: the same shape everywhere, `x` in the room's own measure.
  const always = (n) => () => n;
  function todo(S, kit, lampOn) {
    const looks = (w) => (w.night > 0.6 ? ["stars", "look"] : w.rain > 0.2 ? ["tea", "look"] : ["look", "daydream"]);
    return {
      living: [
        { id: "sill", x: 800, y: 672, pose: "sit", secs: [26, 60], acts: looks, when: (w) => 1.2 + w.rain + w.snow * 2 + w.stars },
        { id: "chair", x: 1790, y: 736, pose: "sit", secs: [36, 80], acts: (w) => (w.night > 0.7 ? ["read", "nap"] : ["read", "knit"]), when: () => 1 + lampOn() },
        { id: "fire", x: 1300, secs: [30, 80], acts: (w) => (w.night > 0.5 ? ["lie", "nap"] : ["lounge", "rest", "lie"]), when: (w) => 1 + w.night + w.cold, on: () => { S.stir = 1; } },
        { id: "poke", x: 1370, secs: [6, 10], face: 1, acts: ["crouch"], when: always(0.8), on: () => { S.stir = 2.2; } },
        { id: "plant", x: 545, secs: [8, 13], face: -1, acts: ["plant", "crouch"], when: () => 1.6 - S.plant.grown, on: () => { S.plant.wet = 1; } },
        { id: "books", x: 260, secs: [10, 18], face: -1, acts: ["look", "read"], when: always(1) },
        { id: "cat", x: 1560, secs: [8, 14], face: 1, acts: ["crouch", "groom"], when: always(0.9), on: () => { S.purr = kit.t; } },
        { id: "rug", x: 1060, secs: [16, 40], acts: ["dance", "juggle", "puzzle", "stretch", "sketch"], when: (w) => 1 - w.night * 0.6 },
      ],
      kitchen: [
        { id: "sink", x: 760, secs: [10, 24], acts: looks, when: always(1) },
        { id: "kettle", x: 1250, secs: [12, 26], face: 1, acts: ["tea"], when: (w) => 1 + w.cold },
        { id: "dresser", x: 300, secs: [8, 16], face: -1, acts: ["look", "stretch"], when: always(0.7) },
        { id: "kitchen floor", x: 1000, secs: [10, 22], acts: ["dance", "juggle"], when: (w) => 1 - w.night * 0.6 },
      ],
      study: [
        { id: "desk", x: 900, secs: [20, 50], acts: ["sketch", "read", "puzzle"], when: () => 1 + lampOn() },
        { id: "shelves", x: 420, secs: [10, 20], face: -1, acts: ["look", "read"], when: always(1) },
        { id: "bowl", x: 1250, secs: [10, 18], face: 1, acts: ["crouch", "look"], when: always(1), on: () => { S.fed = kit.t; } },
      ],
      bedroom: [
        { id: "bed", x: 1130, y: 678, pose: "sit", secs: [36, 90], acts: (w) => (w.night > 0.4 ? ["nap", "yawn", "read"] : ["read", "daydream"]), when: (w) => 0.8 + w.night * 1.4 },
        { id: "bedroom window", x: 620, secs: [12, 30], acts: looks, when: always(1) },
        { id: "wake", x: 780, secs: [10, 20], acts: ["stretch", "yawn"], when: (w) => (w.hour < 9 ? 1.6 : 0.4) },
      ],
      sunroom: [
        { id: "wicker", x: 1240, y: 742, pose: "sit", secs: [30, 80], acts: ["tea", "read", "daydream"], when: (w) => 1.4 - w.night * 0.6 },
        { id: "pots", x: 660, secs: [8, 14], face: -1, acts: ["plant", "crouch"], when: always(1.1) },
        { id: "panes", x: 900, secs: [14, 34], acts: looks, when: (w) => 1 + w.stars + w.snow },
      ],
      hall: [
        { id: "coats", x: 640, secs: [8, 14], acts: ["look", "stretch"], when: always(0.6) },
        { id: "stairs", x: 800, secs: [16, 36], face: -1, acts: ["rest", "daydream"], when: always(0.8) },
      ],
    };
  }

  // --- the place ----------------------------------------------------------------
  //: Which rooms this house has: the one with the fire, and three of the others, in an order of its own.
  function house(T) {
    const roll = T.rolls("house");
    const others = Object.keys(ROOMS).filter((name) => name !== "living").map((name) => [roll(), name]).sort((a, b) => a[0] - b[0]).map(([, name]) => name).slice(0, 3);
    others.splice(Math.floor(roll() * 4), 0, "living");
    let x = 0;
    return others.map((name) => {
      const one = { name, x, wide: ROOMS[name].wide };
      x += one.wide;
      return one;
    });
  }
  //: Its things, each at its place in the whole house.
  const placed = (rooms, list) => rooms.flatMap((room) => (list[room.name] || []).map(([pic, x, ...rest]) => ({ room, pic, x: room.x + x, rest })));

  //: What it keeps while it is up.
  function state(kit) {
    const { roll } = kit;
    const T = P.travel(kit);
    const rooms = house(T);
    const wide = rooms.at(-1).x + rooms.at(-1).wide;
    const fire = rooms.find((room) => room.name === "living").x + HEARTH.mid;
    const panes = rooms.flatMap((room) => ROOMS[room.name].glass.map(([x, y, w, h]) => ({ room, x: room.x + x, y, w, h })));
    const seen = (one, by = 0) => one.x + one.w - kit.cam.x > -by && one.x - kit.cam.x < kit.size[0] + by;
    const S = {
      fall: L.fall(kit, 150), stars: L.stars(kit, 130, { line: 620 }),
      motes: L.fireflies(kit, 46, { x: [0, 1900], y: [380, 860], tint: [1, 0.9, 0.7], wrap: true }),
      mouse: T.passer({ gap: [80, 260], speed: [46, 70], room: 60, when: () => kit.world.dark > 0.3 }),
      robin: L.sometimes(kit, { gap: [40, 150], lasts: [14, 34], when: () => kit.world.night < 0.3 && panes.some((one) => one.h > 200 && seen(one)), start: () => { const one = panes.find((pane) => pane.h > 200 && seen(pane)); return { x: one.x + roll.of(0.2, 0.8) * one.w, y: one.y + one.h, way: roll() < 0.5 ? 1 : -1 }; } }),
      sparks: [], plant: { grown: 0.3, wet: 0 }, stir: 0,
    };
    //: The rooms' own light: some of the day's, and warmth where a lamp or the fire gives it.
    const inside = { amb: [0, 0, 0], key: [0, 0, 0], air: [0.1, 0.08, 0.08], rim: [0.7, 1, 0], rimC: [1, 0.8, 0.6], season: [0, 0, 0, 0] };
    const lampOn = () => ease(0.12, 0.32, kit.world.dark);
    const beat = () => 0.86 + 0.09 * Math.sin(kit.t * 7.1) * Math.sin(kit.t * 3.3) + 0.05 * Math.sin(kit.t * 13.7);
    const day = () => 1 - kit.world.dark;
    const lights = placed(rooms, LIGHTS);
    const garden = T.land("garden", { far: OUTSIDE, wide: R.GARDEN, kinds: ["garden0", "garden1", "garden2"], pick: (r, at, i) => `garden${((i % 3) + 3) % 3}` });
    const tasks = todo(S, kit, lampOn);
    const spots = rooms.flatMap((room) => tasks[room.name].map((spot) => ({ ...spot, x: spot.x + room.x })));
    return { S, T, rooms, wide, fire, panes, seen, inside, lampOn, beat, day, lights, garden, spots };
  }

  //: The nearest four lights, the fourth giving way as a fifth comes as near, so none is seen to go out.
  function nearest(all, middle) {
    const far = all.map((one) => [Math.abs(one.x - middle), one]).sort((a, b) => a[0] - b[0]);
    const fifth = far[4]?.[0] ?? Infinity;
    return far.slice(0, 4).map(([d, one]) => ({ ...one, power: one.power * ease(0, 200, fifth - d) }));
  }

  //: Where the companion can go in it, and the light.
  function ways(kit, me) {
    const { roll } = kit;
    const { S, wide, fire, panes, inside, lampOn, beat, day, lights, spots } = me;
    const colours = { fire: () => mix([1.25, 0.6, 0.24], [0.6, 0.3, 0.14], day()), range: () => [0.7, 0.36, 0.16], lamp: () => [1.35, 0.92, 0.5] };
    const strength = { fire: beat, range: () => 0.8 * beat(), lamp: lampOn };
    const place = {
      wide, line: 640, S, strolls: true,
      //: Alone it opens somewhere about the house; a small picture of it opens on the fire.
      from: kit.run.small || kit.size[0] < 900 ? fire - kit.size[0] * 0.55 : roll.of(0, wide - kit.size[0]),
      start: () => ({ x: kit.size[0] < 900 ? fire - roll.of(150, 190) : fire - roll.of(240, 700) }),
      ground: () => ({ y: FEET, size: 0.94 }),
      light: ({ world }) => {
        const d = world.light.amb.map((v, i) => v * 0.62 + world.light.key[i] * 0.2);
        inside.amb = d.map((v, i) => v * (0.5 + 0.5 * day()) + [0.075, 0.05, 0.04][i]);
        inside.key = d.map((v, i) => v * 0.42 + [0.04, 0.02, 0.01][i]);
        return inside;
      },
      lamps: ({ cam, world, size }) => {
        const glass = world.light.key.map((v, i) => v * 0.9 + world.light.amb[i] * 0.55);
        const all = [
          ...panes.filter((one) => one.h > 200).map((one) => ({ x: one.x + one.w / 2 - cam.x, y: 420, reach: 520, power: 0.8, colour: glass })),
          ...lights.map(({ pic: kind, x, rest: [y, reach] }) => ({ x: x - cam.x, y, reach, power: strength[kind](), colour: colours[kind]() })),
        ].filter((one) => one.power > 0.01);
        return nearest(all, size[0] / 2);
      },
      lightOn: (guest) => {
        const by = (kind, reach) => Math.max(0, ...lights.filter((one) => one.pic === kind).map((one) => 1 - Math.abs(guest.x - one.x) / reach)) ** 1.4;
        const glass = Math.max(0, ...panes.map((one) => 1 - Math.abs(guest.x - one.x - one.w / 2) / 560)) ** 1.4;
        const [hot, lamp] = [by("fire", 620) * beat(), by("lamp", 520) * lampOn()];
        return inside.amb.map((v, i) => v + inside.key[i] + hot * [0.62, 0.34, 0.16][i] + lamp * [0.6, 0.45, 0.28][i] + glass * day() * 0.34);
      },
    };
    //: It goes from a room to the next one, not from one end of the house to the other.
    return Object.defineProperty(place, "spots", { enumerable: true, get: () => { const x = kit.guest?.x ?? fire; return spots.filter((spot) => Math.abs(spot.x - x) < 1700); } });
  }

  function painted(kit, me) {
    const { rooms } = me;
    const has = new Set(rooms.map((room) => room.name));
    const uses = (list, name) => rooms.some((room) => (list[room.name] || []).some(([pic]) => pic === name));
    const stands = [["chair", 276, 312, R.chair], ["lamp", 120, 430, R.lampStand], ["table", 172, 242, R.table], ["ktable", 368, 214, R.kitchenTable], ["bed", 600, 300, R.bed], ["wicker", 260, 302, R.wicker], ["leafy", 480, 412, (c, r) => R.monstera(c, r)],
      ["plant", 480, 412, (c, r) => R.monstera(c, r)], ["cat", 134, 78, R.cat, { share: 1.3 }]].filter(([name]) => uses(STANDS, name));
    return [
      ...[0, 1, 2].map((kind) => [`garden${kind}`, R.GARDEN, 480, R.garden(kind), { share: 0.8 }]),
      ["moon", 144, 144, (c) => c.drawImage(kit.world.moonPicture(), 0, 0, 144, 144)],
      ...rooms.map(({ name, wide }) => [`wall ${name}`, wide, FLOOR, R.wall(name)]),
      ["wood", 2000, 1000 - FLOOR, R.floor("wood")], ["stone", 1800, 1000 - FLOOR, R.floor("stone")],
      ["post", 260, FLOOR + 6, R.post], ["board", 76, 1000 - FLOOR, R.board],
      ["rug0", 820, 150, R.rug], ["rug1", 520, 92, R.rug],
      ["curtain0", 150, 560, R.curtain], ["curtain1", 150, 560, R.curtain],
      ...stands,
      ["young", 480, 412, (c, r) => R.monstera(c, r, { stems: 6, pot: false, size: 1.16 })],
      ["grate", 204, 64, R.grate], ["kerb", 330, 36, R.kerb],
      ["bob", ...R.HUNG.bob], ...["pan0", "pan1", "pendant", "basket", "birds"].filter((name) => uses(HANGS, name)).map((name) => [name, ...R.HUNG[name]]),
      ["beam", 420, 150, R.beam, { share: 0.6 }],
      ["robin", 60, 50, (c) => { P.disc(c, 28, 28, 15, P.css([124, 104, 84]), 12.5); P.disc(c, 35, 30, 9, P.css([206, 104, 58]), 10); P.disc(c, 38, 16, 9, P.css([124, 104, 84])); P.disc(c, 42, 19, 5.4, P.css([206, 104, 58])); P.shape(c, P.css([70, 58, 48]), () => { c.moveTo(47, 15); c.lineTo(54, 17); c.lineTo(47, 19); }); P.disc(c, 41, 14, 1.7, "#111"); P.line(c, [[14, 27], [2, 32]], 6, P.css([98, 82, 68])); for (const x of [25, 31]) P.line(c, [[x, 39], [x, 47]], 1.6, P.css([90, 70, 56])); }, { share: 1.4 }],
      ["mouse", 60, 34, (c) => { P.disc(c, 26, 22, 17, P.css([148, 134, 124]), 10); P.disc(c, 43, 20, 9, P.css([156, 142, 132]), 7.5, 0.2); P.disc(c, 38, 11, 5.5, P.css([184, 156, 146])); P.disc(c, 47, 18, 1.5, "#161214"); P.disc(c, 52, 22, 1.7, P.css([206, 140, 134])); c.beginPath(); c.moveTo(10, 24); c.quadraticCurveTo(-2, 30, 4, 16); c.lineWidth = 1.8; c.strokeStyle = P.css([176, 140, 130]); c.stroke(); }, { share: 1.4 }],
      ...Object.entries(R.NEAR).filter(([name]) => uses(NEAR, name)).map(([name, [w, h, paint]]) => [name, w, h, paint, { front: true }]),
    ].filter(([name]) => has.size && name);
  }

  //: The things in it that move by themselves.
  function living(kit, me) {
    const { roll, cells } = kit;
    const { S, inside, lampOn, panes, seen, fire: hot } = me;
    const own = (k = 1.2) => inside.amb.map((v, c) => (v + inside.key[c]) * k);
    function light(stage, pic, world) {
      //: Where the sun (or the moon) puts each window on the floor: it walks across the room through the day.
      const one = world.night > 0.6 ? world.moon : world.sun;
      const strong = clamp(world.sky.sun[2] * 1.2) * ease(0, 0.14, one.up);
      if (strong < 0.02) return;
      const side = clamp((kit.size[0] / 2 - one.x) / (kit.size[0] * 0.4), -1, 1);
      const long = 120 + (1 - clamp(one.up)) * 90;
      const tint = world.night > 0.6 ? [0.3, 0.38, 0.56] : mix(world.light.key, [1, 0.92, 0.76], 0.4);
      for (const pane of panes) if (pane.h > 200 && seen(pane, 600)) {
        const x = pane.x + pane.w / 2 - 205 + side * 240 - kit.cam.x;
        stage.copy(pic.beam, [x - side * 60, 744, pane.w * 0.98, long], { tone: [...tint, 0.5 * strong], add: 1, skew: side * 210 });
        stage.sprite(kit.sheet, cells.glow, x + 230 + side * 80, 800, 900, 420, 0, tint, 0.1 * strong, 1);
      }
    }
    //: The fire, in its basket behind the hearth's own bars: its foot is above the floor and its head under the arch.
    function fire(stage, pic, t, dt) {
      const [x, y] = [hot - kit.cam.x, HEARTH.foot];
      S.stir = Math.max(0, S.stir - dt * 0.12);
      if (x < -900 || x > kit.size[0] + 900) return;
      const size = 1.1 + S.stir * 0.16;
      L.flame(kit, stage, x - 34, y + 2, size * 0.62, kit.sheet, 0.17);
      L.flame(kit, stage, x + 36, y + 2, size * 0.7, kit.sheet, 0.63);
      const b = L.flame(kit, stage, x, y, size);
      for (let i = 0; i < 9; i += 1) stage.sprite(kit.sheet, cells.disc, x - 60 + i * 15, y + 6 - (i % 3) * 3, 12, 7, i, [1, 0.36 + 0.18 * Math.sin(t * 2 + i * 1.7), 0.1], 0.5 + 0.3 * Math.sin(t * 1.4 + i * 2.1), 0.8);
      if (S.sparks.length < 6 + S.stir * 12 && roll() < dt * (1.2 + S.stir * 6)) S.sparks.push({ x: roll.near(40), at: t, v: roll.of(40, 75), p: roll() * 9 });
      S.sparks = S.sparks.filter((one) => t - one.at < 1.8);
      for (const one of S.sparks) {
        const age = t - one.at;
        stage.sprite(kit.sheet, cells.glow, x + one.x + Math.sin(age * 5 + one.p) * 9, y - 20 - age * one.v, 7, 7, 0, [1, 0.62, 0.24], 1 - age / 1.8, 1);
      }
      stage.layer(pic.grate, [x - 102, FLOOR - 64, 204, 64], { season: false });
      stage.sprite(kit.sheet, cells.glow, x, y - 40, 1100, 700, 0, [1, 0.46, 0.16], 0.07 * b * (1 + kit.world.dark), 1);
    }
    function candles(stage, t) {
      const on = lampOn();
      const x = hot - kit.cam.x;
      if (on < 0.02 || x < -200 || x > kit.size[0] + 200) return;
      for (const [dx, y] of [[-90, 414], [-62, 424]]) {
        const f = 1 + 0.12 * Math.sin(t * 9 + dx) + 0.06 * Math.sin(t * 23 + dx);
        stage.sprite(kit.sheet, cells.glow, x + dx, y, 110, 110, 0, [1, 0.62, 0.28], 0.4 * on * f, 1);
        stage.sprite(kit.sheet, cells.glow, x + dx + Math.sin(t * 3 + dx), y - 3, 9, 22 * f, 0, [1, 0.88, 0.6], on, 0.9);
      }
    }
    //: In the bowl on the little table, whose middle is at `x` and foot at `y`.
    function fishes(stage, t, x, y) {
      const fed = S.fed && t - S.fed < 10 ? 1 : 0;
      for (let i = 0; i < 2; i += 1) {
        const a = t * (0.42 + i * 0.13 + fed * 0.5) + i * 2.6;
        const way = Math.cos(a) > 0 ? 1 : -1;
        stage.sprite(kit.sheet, cells.fish, x + Math.sin(a) * 30, y - 174 + Math.sin(a * 1.7 + i) * (fed ? 6 : 15) - fed * 16 + i * 7, 21 * way * Math.max(0.4, Math.abs(Math.cos(a))), 15, 0, i ? [0.94, 0.86, 0.7] : [0.96, 0.5, 0.2], 0.95);
      }
      const up = (t * 0.32) % 1;
      stage.sprite(kit.sheet, cells.bubble, x + 18 + Math.sin(t * 3) * 2, y - 142 - up * 62, 5, 5, 0, [1, 1, 1], 0.6);
    }
    //: The one that grows: its young leaves behind the old, and flowers when it has been looked after.
    function plant(stage, pic, t, x) {
      const it = S.plant;
      const sway = 2 + Math.sin(t * 0.3);
      const s = 0.55 + it.grown * 0.55;
      stage.layer(pic.young, [x - 240 * s, 720 - 330 * s, 480 * s, 412 * s], { sway: [sway * 1.6, 0.02, 0.7, 1], season: false });
      stage.layer(pic.plant, [x - 205, 806 - 351, 410, 351], { sway: [sway, 0.012, 0.6, 2], season: false });
      const n = Math.floor((it.grown - 0.45) * 14);
      for (let i = 0; i < n; i += 1) {
        const [fx, fy] = [x + Math.sin(i * 2.4) * 74, 560 - (i * 37) % 110];
        for (let q = 0; q < 5; q += 1) stage.sprite(kit.sheet, cells.petal, fx + Math.cos(q * 1.257) * 8, fy + Math.sin(q * 1.257) * 7, 11, 14, q * 1.257 + 1.57, own(1.2).map((v, c) => v * [1.2, 1.12, 0.96][c]), 1);
      }
    }
    const grow = (dt) => {
      const it = S.plant;
      it.wet = Math.max(0, it.wet - dt * 0.05);
      it.grown = clamp(it.grown + it.wet * dt * 0.008 + dt * 0.00006, 0.2, 1);
    };
    return { light, fire, candles, fishes, plant, grow, own };
  }

  //: Outside, seen through the glass: the sky, and the garden, which goes by more slowly than the rooms.
  function outside(kit, { S, panes, seen, garden }) {
    return (stage, k, t) => {
      const { world, pictures: pic } = k;
      if (!panes.some((one) => seen(one))) return;
      const [room, lamps] = [stage.light, stage.lamps];
      stage.light = world.light;
      stage.lamps = [];
      stage.sky(world.sky, 640, !(k.n = ((k.n || 0) + 1) % 3) || k.run.quiet);
      S.stars(stage, world.stars);
      if (world.night > 0.5 && world.moon.up > 0) stage.copy(pic.moon, [world.moon.x - 26, world.moon.y - 26, 52, 52], { tone: [1, 1, 1, clamp(1 - world.cloud * 0.8)] });
      garden.each((one, sx) => stage.layer(pic[one.kind], P.box(one.flip, sx, 180, R.GARDEN, 480), { fog: [0.1 + world.fog * 0.6, 0, 1], sway: [1.5 + world.gust * 4, 0.007, 1, 3], rim: 0.6 }));
      S.fall(stage);
      stage.lamps = lamps;
      stage.light = room;
    };
  }

  //: The walls and what is on them and in them.
  function walls(kit, me, { own }) {
    const { cells } = kit;
    const { S, rooms, panes, seen, lampOn } = me;
    const hangs = placed(rooms, HANGS);
    const clock = rooms.find((room) => room.name === "living").x + CLOCK;
    //: Its hands tell the time it is; its pendulum is one stiff piece that turns about the top of its rod, a second each way.
    function time(stage, pic, t, x) {
      const now = new Date();
      const hands = [[now.getHours() / 6 * Math.PI + now.getMinutes() / 360 * Math.PI, 19, 4], [now.getMinutes() / 30 * Math.PI + now.getSeconds() / 1800 * Math.PI, 29, 3]];
      for (const [a, long, wide] of hands) stage.sprite(kit.sheet, cells.disc, x + Math.sin(a) * long * 0.42, 328 - Math.cos(a) * long * 0.42, wide, long, a, [0.16, 0.11, 0.09], 1);
      P.hang(stage, pic.bob, "bob", x, 412, 30, 172, Math.sin(t * Math.PI) * 0.075, own(1.1));
    }
    return (stage, k, t) => {
      const { world, pictures: pic, cam, size } = k;
      const on = (x, w) => x + w > cam.x && x < cam.x + size[0];
      for (const room of rooms) if (on(room.x, room.wide)) stage.layer(pic[`wall ${room.name}`], [room.x - cam.x, 0, room.wide, FLOOR], { season: false });
      S.robin.draw((q, one) => {
        const there = Math.min(1, q * 14, (1 - q) * 14);
        stage.layer(pic.robin, [one.x - cam.x + (one.way < 0 ? 44 : 0), one.y - 34 - Math.abs(Math.sin(t * 2.2)) ** 14 * 7 - (1 - there) * 60, 44 * one.way, 37], { alpha: there, season: false });
      });
      panes.forEach((one, n) => {
        if (!seen(one, 140)) return;
        const x = one.x - cam.x;
        //: Rain on the panes: drops that gather and run.
        if (world.rain > 0.05) for (let i = 0; i < 46 * world.rain * one.w / 530; i += 1) {
          const run = (t * (0.05 + (i % 7) * 0.012) + i * 0.37) % 1;
          stage.sprite(k.sheet, cells.bubble, x + ((i * 97.3) % one.w), one.y + (run ** 2.4 * 0.9 + 0.05 * (i % 3)) * one.h, 5, 7 + run * 7, 0, world.lit([1, 1.05, 1.1]), 0.55);
        }
        if (!ROOMS[one.room.name].bare) for (const [cx, flip] of [[x - 104, 1], [x + one.w + 104, -1]]) stage.layer(pic[`curtain${n % 2}`], [cx, one.y - 40, 128 * flip, one.h + (ROOMS[one.room.name].seat ? 110 : 60)], { sway: [2.4 + world.gust * 2.2, 0.02, 0.6, -1.4], season: false });
      });
      if (on(clock - 60, 120)) time(stage, pic, t, clock - cam.x);
      for (const { pic: name, x, rest: [y, far, secs] } of hangs) if (on(x - 140, 280)) {
        const [w, h] = R.HUNG[name];
        P.hang(stage, pic[name], name, x - cam.x, y, w, h, Math.sin(t * Math.PI * 2 / secs + x) * far, own(name === "pendant" ? 1.2 + lampOn() * 0.8 : 1.15));
      }
    };
  }

  function moving(kit, me) {
    const { cells } = kit;
    const { S, rooms, lampOn, day, lights } = me;
    const parts = living(kit, me);
    const { light, fire, candles, fishes, plant, grow } = parts;
    const [view, back] = [outside(kit, me), walls(kit, me, parts)];
    const [rugs, stands, near] = [RUGS, STANDS, NEAR].map((list) => placed(rooms, list));
    const lamps = lights.filter((one) => one.pic === "lamp");
    const inView = (one, w) => one.x + w / 2 > kit.cam.x && one.x - w / 2 < kit.cam.x + kit.size[0];
    const breath = (t) => 1 + Math.sin(t * 1.5) * 0.022 + (S.purr && t - S.purr < 14 ? 0.025 * Math.sin(t * 9) : 0);
    function floor(stage, pic, cam) {
      for (const room of rooms) if (room.x + room.wide > cam.x && room.x < cam.x + kit.size[0]) stage.layer(pic[ROOMS[room.name].floor], [room.x - cam.x, FLOOR, ROOMS[room.name].floor === "wood" ? 2000 : 1800, 1000 - FLOOR], { season: false });
      for (const room of rooms.slice(1)) {
        stage.layer(pic.board, [room.x - 38 - cam.x, FLOOR, 76, 1000 - FLOOR], { season: false });
        stage.layer(pic.post, [room.x - 130 - cam.x, 0, 260, FLOOR + 6], { season: false });
      }
      stage.layer(pic.kerb, [me.fire - 165 - cam.x, FLOOR - 3, 330, 36], { season: false });
      for (const { pic: name, x, rest: [y, w, h] } of rugs) stage.layer(pic[name], [x - w / 2 - cam.x, y - h / 2, w, h], { season: false });
    }
    function stand(stage, k, t, one) {
      const { pictures: pic, cam } = k;
      const [foot, w, h] = one.rest;
      if (!inView(one, w + 60)) return;
      const x = one.x - cam.x;
      stage.sprite(k.sheet, cells.glow, x, foot - 2, w * (one.pic === "plant" || one.pic === "leafy" ? 0.5 : 1.12), 30, 0, [0.03, 0.02, 0.02], 0.6);
      if (one.pic === "plant") return void plant(stage, pic, t, x);
      const high = one.pic === "cat" ? h * breath(t) : h;
      stage.layer(pic[one.pic], [x - w / 2, foot - high, w, high], { own: one.pic === "lamp" ? lampOn() * 0.25 : 0, season: false, ...(one.pic === "leafy" && { sway: [2, 0.012, 0.6, 2] }) });
      if (one.pic === "table") fishes(stage, t, x, foot);
    }
    const gleam = (stage, sheet) => {
      if (lampOn() > 0.02) for (const one of lamps) if (inView(one, 520)) {
        stage.sprite(sheet, cells.glow, one.x - kit.cam.x, one.rest[0] + 46, 520, 420, 0, [1, 0.74, 0.4], 0.32 * lampOn(), 1);
        stage.sprite(sheet, cells.glow, one.x - kit.cam.x, one.rest[0] + 40, 124, 104, 0, [1, 0.86, 0.6], 0.5 * lampOn(), 1);
      }
    };
    return {
      frame(k, t, dt) {
        const { back: stage, world, cam, pictures: pic } = k;
        view(stage, k, t);
        back(stage, k, t);
        fire(stage, pic, t, dt);
        candles(stage, t);
        floor(stage, pic, cam);
        light(stage, pic, world);
        grow(dt);
        S.mouse.draw((x, one) => {
          const stop = Math.sin(t * 1.7) > 0.2 ? 0 : 1;
          stage.layer(pic.mouse, [x - 19 * one.way, 752 - stop * Math.abs(Math.sin(t * 18)) * 2, 38 * one.way, 21], { season: false });
        });
        for (const one of stands) stand(stage, k, t, one);
        gleam(stage, k.sheet);
        const kettle = rooms.find((room) => room.name === "kitchen");
        if (kettle && inView({ x: kettle.x + 1294 }, 200)) L.smoke(k, stage, kettle.x + 1294 - cam.x, 486, { n: 6, tall: 110, size: 24, alpha: 0.13, tint: [1.2, 1.2, 1.2] });
        k.guest?.shadow(stage, { alpha: 0.5, lean: false });
      },
      fore(k, t) {
        const { front: stage, world, cam, pictures: pic, size, frontSheet: sheet } = k;
        S.motes.draw(stage, day() * (1 - world.cloud * 0.6) * 0.6, sheet);
        if (lampOn() > 0.3) for (const one of lamps) if (inView(one, 300)) {
          const a = t * 2.3 + one.x;
          stage.sprite(sheet, cells.moth, one.x - cam.x + Math.cos(a) * 74 + Math.sin(t * 5) * 13, one.rest[0] + 34 + Math.sin(a * 1.3) * 40, 17 * (0.5 + 0.5 * Math.abs(Math.sin(t * 19))), 17, Math.sin(a), [1, 0.86, 0.64], lampOn());
        }
        for (const { pic: name, x, rest: [y, w, h] } of near) {
          const sx = (x - cam.x - size[0] / 2) * NEARER + size[0] / 2;
          if (sx + w / 2 < 0 || sx - w / 2 > size[0]) continue;
          stage.layer(pic[name], [sx - w / 2, y, w, h], { dim: 0.55, season: false, ...(name === "fore" && { sway: [3, 0.01, 0.5, 0.8] }) });
          if (name === "lowtable") L.smoke(k, stage, sx - w / 2 + 161, y + 24, { n: 7, tall: 120, size: 26, alpha: 0.16, tint: [1.3, 1.25, 1.2], sheet });
        }
      },
    };
  }

  screensaverPlaces.home = (kit) => {
    const me = state(kit);
    return Object.assign(ways(kit, me), { paint: () => painted(kit, me) }, moving(kit, me));
  };
})();
