// companion-rides.js: what a companion rides to get somewhere far, and how each creature walks (L-general-8500)
// Lazy, with companion-travel.js (companion-menu.js asks for both at the companion's first tick).
//
//: **The owner: "also cover modes of transport, movement options, transitions".** A broom for a wizard, a board for a skater, jets for a
//: star pilot, a wave for a sea god, and a handful anyone may take. A ride is one of the far moves (`companionTravelChoose`): each is a
//: small drawing under, over or beside the figure, moving on the same frames as the figure, so the two never come apart. It is asked for,
//: leans back as it sets off, forward on its way and back again to stop, and the ride goes on without it when it steps off.
//: One animation each of `translate`, `rotate`, `scale` and `opacity`; a trail of a few dots; nothing here runs per frame.
//:
//: **How it walks** (`nmb.step`): a rabbit hops along, a penguin waddles, a robot rolls smoothly, a turtle plods. `data-step` on the
//: companion, read by the walk's own rules in companion-travel-lazy.css.
(() => {
  const INK = "#4a4152";
  const NS = "http://www.w3.org/2000/svg";
  //: Drawn facing right in the figure's own box, 64 by 92, its feet at 87. A shape is `[path, fill]`, or `[path, colour, width]` for a line.
  //: `on`: "ground" keeps level, "air" goes in an arc, "hops" bounces along. `sit`: ridden sitting down. `trail`: the colour of what it leaves.
  const ride = (on, trail, shapes, more = {}) => ({ on, trail, shapes, ...more });
  const line = (d, colour, width) => [d, colour, width];
  const wheel = (x, y, r, fill) => [`M${x - r} ${y}a${r} ${r} 0 1 0 ${r * 2} 0a${r} ${r} 0 1 0 ${-r * 2} 0Z`, fill];
  const RIDES = {
    broom: ride("air", "#c9a2ff", [["M4 74C-4 68-14 70-18 66-16 74-18 78-20 82-12 82-4 84 4 78Z", "#e0ab5c"], line("M-14 72-2 75M-14 78-2 77", "#a8743a", 1.2), line("M2 76 68 72", INK, 5.4), line("M2 76 68 72", "#9a6a42", 3), ["M1 72.6 6 72.4 6.4 79.4 1.4 79.8Z", "#7d5fc4"]], { sit: true }),
    carpet: ride("air", "#f2c14e", [["M-4 80C8 73 20 87 32 80S56 73 68 80L68 86C56 79 44 93 32 86S8 79-4 86Z", "#c8465a"], line("M-1 82.6C10 76 21 89.6 32 82.8S54 76 65 82.6", "#f2c14e", 1.6), line("M-4 80V89M-6.6 81V88M68 80V89M70.6 81V88", "#f2c14e", 1.4)], { sit: true, wave: true }),
    umbrella: ride("air", "#a9d0ea", [line("M52 60V-14", INK, 3.6), line("M52 60V-14", "#b98a5a", 1.8), ["M20-10C24-32 80-32 84-10 80-14 74-14 71-10 67-14 60-14 57-10 53-14 49-14 46-10 42-14 36-14 33-10 29-14 24-14 20-10Z", "#5b9bd0"], ["M46-10C46-20 49-26 52-27 55-26 58-20 57-10 53-14 49-14 46-10Z", "#8cc0e6"]], { drift: true }),
    balloons: ride("air", "", [line("M54 58C50 30 44 10 40-8M54 58C56 30 58 10 58-14M54 58C62 32 70 14 75-6", INK, 1), ["M40-6C30-10 29-28 40-28S50-10 40-6Z", "#e2574c"], ["M58-12C47-17 46-37 58-37S69-17 58-12Z", "#f2c14e"], ["M75-4C65-8 64-26 75-26S85-8 75-4Z", "#5fa8e8"], line("M36-22C35-20 35-18 35-16M53-31C52-29 52-26 52-24M71-20C70-18 70-16 70-14", "#ffffff", 1.6)], { drift: true }),
    board: ride("ground", "", [["M4 84C6 87 9 87.4 12 87.4H52C55 87.4 58 87 60 84L62 85.6C60 90 56 91 52 91H12C8 91 4 90 2 85.6Z", "#ef7d57"], wheel(15, 93, 3.2, "#f6e7c8"), wheel(49, 93, 3.2, "#f6e7c8")], { quick: true }),
    scooter: ride("ground", "", [["M8 87H50V90.6H8C5 90.6 5 87 8 87Z", "#4fb6a6"], line("M52 88 58 52", INK, 4.6), line("M52 88 58 52", "#dfe5ec", 2.4), line("M51 52H65", INK, 4), line("M51 52H65", "#4a4a55", 2), wheel(9, 92, 3.6, "#3f4350"), wheel(53, 92, 3.6, "#3f4350")], { quick: true }),
    hover: ride("ground", "#6fe3f0", [["M8 92.6C16 98 48 98 56 92.6Z", "#7de8f4"], ["M3 86C16 84 48 84 61 86 60 91 54 92.4 48 92.4H16C10 92.4 4 91 3 86Z", "#5b6cc9"], line("M10 88.4H54", "#b9f3fa", 1.4)], { quick: true, lift: 5 }),
    plane: ride("air", "#cfd8e6", [["M-14 80 70 84 20 94Z", "#dfe6f0"], ["M-14 80 70 84 12 86Z", "#ffffff"], ["M12 86 20 94 24 88.6 70 84Z", "#b9c5d8"]], {}),
    jets: ride("air", "#ffb35c", [["M21 88C14 96 18 104 22 112 26 104 30 96 27 88Z", "#ff8a3d"], ["M37 88C34 96 38 104 42 112 46 104 50 96 43 88Z", "#ff8a3d"], ["M22 88C19 94 21 99 23 104 25 99 27 94 26 88Z", "#ffe08a"], ["M38 88C37 94 39 99 41 104 43 99 45 94 42 88Z", "#ffe08a"]], { flicker: true, quick: true }),
    wave: ride("ground", "#9fd8f5", [["M-30 98C-20 86-16 62 6 58 20 56 26 66 20 72 17 66 10 68 10 76 11 88 30 90 80 98Z", "#5fb6e8"], ["M-14 98C-6 88-6 70 6 63-2 74 0 90 40 98Z", "#a9dcf7"], ["M6 87C24 92 48 90 66 80 60 92 24 97 6 87Z", "#f6d98a"], line("M14 89.6C30 92 46 90 58 84.6", "#ef7d57", 1.6)], { quick: true }),
    nimbus: ride("air", "#f7dc8a", [["M-20 92C-28 90-26 82-18 83-20 75-8 73-5 79-2 72 10 72 12 78 18 72 30 74 32 79 38 73 50 75 51 81 60 78 66 86 60 91 56 97 44 97 40 94 34 99 22 98 18 94 12 98 0 98-4 94-10 97-16 95-20 92Z", "#f7d978"], line("M-8 88C-5 84 0 85 0 88M20 89C23 84 30 86 29 90M44 88C47 84 52 86 51 89", "#d9a93f", 1.6)], {}),
    leaf: ride("air", "#9fd07a", [["M-14 82C4 70 46 74 72 86 46 98 6 98-14 82Z", "#86c566"], line("M-24 78C-6 82 40 84 66 86M12 82 20 76M12 83 18 91M32 84 40 78M32 84.6 38 92", "#4f8b45", 1.5)], { drift: true }),
    moon: ride("air", "#f7e3a0", [["M-4 66C0 98 44 108 68 72 60 86 26 90 14 76 6 68 8 60 10 56 2 58-5 62-4 66Z", "#f9dc7f"], line("M4 80C14 94 36 98 52 88", "#fff3c4", 1.8)], { sit: true }),
    sled: ride("ground", "#dfeefb", [line("M-2 93H56C64 93 68 88 64 83", INK, 4.4), line("M-2 93H56C64 93 68 88 64 83", "#c9d3df", 2.2), line("M10 92V86M46 92V86", INK, 2.6), ["M0 81H58C61 81 61 86.4 58 86.4H0C-3 86.4-3 81 0 81Z", "#c8465a"]], { sit: true, quick: true }),
    pogo: ride("hops", "", [line("M32 44V96", INK, 5), line("M32 44V96", "#dfe5ec", 2.8), line("M21 45H43", INK, 4.6), line("M21 45H43", "#ef7d57", 2.6), line("M22 86H42", INK, 4.4), line("M22 86H42", "#5b6cc9", 2.4), line("M28.6 90 35.4 91.6 28.6 93.2 35.4 94.8", "#8a93a5", 1.6)], {}),
    book: ride("air", "#e9d7a8", [["M32 84C22 76 4 76-8 80V92C4 88 22 88 32 95 42 88 60 88 72 92V80C60 76 42 76 32 84Z", "#7a5bb8"], ["M32 83C22 74 6 74-5 78V88.6C6 85 22 85 32 92 42 85 58 85 69 88.6V78C58 74 42 74 32 83Z", "#fbf4e2"], line("M32 83V92M4 79.6C12 78.6 20 80 27 84M4 83.4C12 82.4 20 84 27 87.6M60 79.6C52 78.6 44 80 37 84M60 83.4C52 82.4 44 84 37 87.6", "#cdbf9c", 1.1)], { flap: true }),
    rocket: ride("air", "#ff9a4d", [["M-6 78C-18 74-28 80-36 82-28 86-18 90-6 86Z", "#ff8a3d"], ["M-6 80C-14 78-20 81-26 82-20 84-14 86-6 84Z", "#ffe08a"], ["M0 74-10 66-8 80ZM0 90-10 98-8 84Z", "#c8465a"], ["M-6 74H44C58 74 68 78 74 82 68 86 58 90 44 90H-6C-9 84-9 80-6 74Z", "#eef1f6"], ["M52 74.6C62 76 69 79 74 82 69 85 62 88 52 89.4 55 84 55 80 52 74.6Z", "#c8465a"], wheel(40, 82, 3.4, "#7cc4e8")], { sit: true, quick: true }),
  };
  //: Who takes what: a costume first, then the kind, then what it holds. Anyone may take one of `ANY`.
  const OWN = {
    costume: {
      wizardpupil: ["broom", "book"], oldwizard: ["carpet", "book"], merlin: ["carpet", "moon"], monstertrainer: ["board", "leaf"], villageninja: ["leaf", "nimbus"], strawhatpirate: ["wave"], moonguardian: ["moon"], goldenfighter: ["nimbus", "jets"],
      starknight: ["hover"], starpilot: ["rocket", "jets"], timetraveller: ["hover", "umbrella"], wallscout: ["jets"], detective: ["umbrella"], maskedhero: ["board"], smalltraveller: ["leaf"], spiritcleaner: ["broom"], vampirecount: ["moon", "umbrella"], snowqueen: ["sled"],
      zeus: ["nimbus"], athena: ["book"], poseidon: ["wave"], aphrodite: ["wave", "nimbus"], thor: ["nimbus"], odin: ["nimbus"], loki: ["carpet"], valkyrie: ["nimbus"], pharaoh: ["carpet"], monkeyking: ["nimbus"], foxspirit: ["leaf", "moon"], robinhood: ["leaf"], cleopatra: ["carpet"],
      genielamp: ["carpet"], astronaut: ["rocket", "jets"], scientist: ["rocket", "hover"], chef: ["scooter"], gardener: ["leaf"], painter: ["plane"], builder: ["scooter"], graduate: ["book", "plane"], rainyday: ["umbrella"], footballer: ["board"], rockstar: ["board"],
    },
    kind: {
      robot: ["hover", "jets"], alien: ["hover", "rocket"], mermaid: ["wave"], otter: ["wave"], seal: ["wave", "sled"], tideling: ["wave"], octopus: ["wave"], kraken: ["wave"], penguin: ["sled"], snowman: ["sled"], yeti: ["sled"], bear: ["sled"], bunny: ["pogo"], moonrabbit: ["moon", "pogo"], frog: ["leaf", "pogo"],
      leafling: ["leaf"], forestspirit: ["leaf"], mouse: ["leaf", "plane"], squirrel: ["leaf"], mushroom: ["leaf"], genie: ["carpet"], emberling: ["jets"], monkey: ["nimbus", "board"], cat: ["broom", "carpet"], fox: ["leaf"], jackalope: ["pogo"], slime: ["pogo"], pumpkin: ["broom"],
    },
    hand: { broom: ["broom"], wand: ["broom"], wandmoon: ["moon"], umbrella: ["umbrella"], balloon: ["balloons"], book: ["book"], staff: ["carpet"] },
  };
  const ANY = ["board", "scooter", "plane", "balloons", "umbrella", "leaf", "pogo", "book", "carpet"];
  //: Atlas keeps to what suits a reader of maps: a book, a folded plane, a leaf.
  const ATLAS = ["book", "plane", "leaf", "carpet"];

  const ownRides = (reading) => OWN.costume[reading?.costume] || OWN.kind[reading?.animal] || OWN.hand[reading?.hand] || [];
  //: Pure: which one, for a way `dy` up or down, two rolls and the last one taken. A ride along the ground wants a level way.
  function rideFor({ reading, atlas = false, dy = 0, size = 64, last = "", share = Math.random(), roll = Math.random() }) {
    const level = Math.abs(dy) <= size * 0.6;
    const fits = (name) => (RIDES[name].on === "air" || level) && name !== last;
    const mine = (atlas ? ATLAS : ownRides(reading)).filter(fits);
    const pool = mine.length && (atlas || share < 0.7) ? mine : ANY.filter(fits);
    return pool[Math.min(pool.length - 1, Math.floor(roll * pool.length))] || "";
  }

  function drawing(shapes) {
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 64 92");
    svg.setAttribute("aria-hidden", "true");
    for (const [d, colour, width] of shapes) {
      const path = document.createElementNS(NS, "path");
      path.setAttribute("d", d);
      const look = width ? { fill: "none", stroke: colour, "stroke-width": width } : { fill: colour, stroke: INK, "stroke-width": 1.6 };
      for (const [k, v] of Object.entries({ ...look, "stroke-linecap": "round", "stroke-linejoin": "round" })) path.setAttribute(k, v);
      svg.append(path);
    }
    return svg;
  }

  const IN = 0.14;
  const OUT = 0.86;
  const smooth = (t) => t * t * (3 - 2 * t);
  //: Where the pair is at `u` of the way (0 to 1), from (dx, dy) back to (0, 0): an arc in the air, a level run, or hops.
  function pathAt(spec, u, dx, dy, lift, hops) {
    const e = smooth(u);
    const rise = spec.on === "hops" ? Math.abs(Math.sin(u * Math.PI * hops)) * lift : Math.sin(u * Math.PI) * lift;
    const sway = spec.drift ? Math.sin(u * Math.PI * 4) * 7 * Math.sin(u * Math.PI) : 0;
    return [dx * (1 - e) + sway, dy * (1 - e) - rise];
  }
  function rideTime(spec, d) {
    //: Peak speed is one and a half times the mean; at the quickest that is 26 px a frame.
    return Math.round(Math.min(4200, 900 + d * (spec.quick ? 1.5 : 2.3)));
  }
  //: Fills in the move's `ctx` (companion-travel.js plays it) and puts the ride beside it.
  function play(buddy, dx, dy, ctx, kit) {
    const name = ctx.ride;
    const spec = RIDES[name];
    const d = Math.hypot(dx, dy);
    const T = rideTime(spec, d);
    const way = dx > 0 ? -1 : 1;
    const top = Math.min(ctx.was.y, nmb.y);
    const hops = Math.max(3, Math.round(d / 90));
    const lift = spec.on === "ground" ? 0 : spec.on === "hops" ? 26 : Math.max(0, Math.min(58, 14 + d * 0.08, top - 6));
    const steps = spec.on === "hops" ? hops * 6 : 14;
    const points = Array.from({ length: steps + 1 }, (_, i) => [i / steps, ...pathAt(spec, i / steps, dx, dy, lift, hops)]);
    const path = (ox, oy) => points.map(([u, x, y]) => ({ translate: `${(x - ox).toFixed(1)}px ${(y - oy).toFixed(1)}px`, offset: IN + u * (OUT - IN) }));
    ctx.ms = T;
    ctx.frames = [{ translate: `${dx}px ${dy}px`, offset: 0 }, ...path(0, 0), { translate: "0px 0px", offset: 1 }];
    ctx.turn = way > 0 ? "r" : "l";
    //: Up onto it, back as it goes, forward on the way, back to stop, and down off it.
    const h = -(spec.lift || 0) - (spec.on === "ground" ? 3 : 1);
    const tilt = spec.sit ? 5 : 8;
    const bob = spec.on === "hops" ? 0 : 2.4;
    const lean = [
      [0.1, -14, 0], [IN, h, -tilt * way], [0.3, h - bob, tilt * way], [0.44, h + bob, tilt * 0.5 * way], [0.58, h - bob, tilt * 0.8 * way], [0.72, h, tilt * 0.3 * way], [OUT - 0.04, h, -tilt * way], [OUT + 0.05, -9, 0], [0.96, 0, 0],
    ];
    ctx.body = [{ translate: "0px 0px", rotate: "0deg", offset: 0 }, ...lean.map(([offset, y, r]) => ({ translate: `0px ${y}px`, rotate: `${r}deg`, offset })), { translate: "0px 0px", rotate: "0deg", offset: 1 }];

    const fx = kit.fx(buddy, "nmb-ride", dx, dy, 0, 0, T + 420);
    if (fx) {
      const art = drawing(spec.shapes);
      if (spec.flicker || spec.flap || spec.wave) art.classList.add(spec.flicker ? "nmb-ride-flicker" : spec.flap ? "nmb-ride-flap" : "nmb-ride-swell");
      const face = document.createElement("span");
      face.style.scale = `${way} 1`;
      face.append(art);
      fx.append(face);
      const run = path(dx, dy).map((f) => ({ ...f, opacity: 1, scale: "1" }));
      const off = way * 60;
      //: It goes on past where the figure stepped off, and fades.
      fx.animate([{ translate: `${-way * 34}px 0px`, opacity: 0, scale: "0.6", offset: 0 }, { translate: "0px 0px", opacity: 1, scale: "1.06", offset: 0.09 }, ...run, { translate: `${(-dx + off).toFixed(1)}px ${(-dy - (spec.on === "air" ? 26 : 0)).toFixed(1)}px`, opacity: 0, scale: "0.8", offset: 1 }], { duration: T, easing: "linear", fill: "both" });
      face.animate([{ rotate: "0deg", offset: 0 }, ...lean.map(([offset, , r]) => ({ rotate: `${offset === 0.1 || offset > OUT ? 0 : r}deg`, offset })), { rotate: "0deg", offset: 1 }], { duration: T, easing: NMB_CURVE.inOut });
    }
    if (spec.trail) {
      for (const [u, x, y] of points.slice(1, -1)) {
        const dot = kit.fx(buddy, "nmb-ride-dot", x - way * 22, y, T * (IN + u * (OUT - IN)), 1, 700);
        dot?.style.setProperty("--nmb-ride-trail", spec.trail);
      }
    }
    //: Its pose on the way: sitting on what is sat on, else on its feet, and its own again as it comes in.
    const pose = spec.sit ? "sit" : "stand";
    if (buddy.dataset.pose !== pose) nameMarkBuddyBlend(buddy, () => (buddy.dataset.pose = pose));
    kit.at(T * OUT, () => nameMarkBuddyBlend(buddy, () => (buddy.dataset.pose = nmb.pose)));
  }

  //: **Asked for a ride** (its menu's "Go for a ride"): off to a free place at least three of its own widths away, and home again after a
  //: while, as after a wander (`nmb.home`). False when it may not travel or the window has no such place.
  const mayRide = () => !AvatarKit.nameMarkBuddyNoTravel() && !AvatarKit.nameMarkBuddyActOff("ride");
  function go() {
    const { nameMarkBuddyChoose, nameMarkBuddyIndexReset, nameMarkBuddyMoveTo, nameMarkBuddyTab } = AvatarKit;
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || !mayRide()) return false;
    const tab = nameMarkBuddyTab();
    nameMarkBuddyIndexReset();
    const obstacles = nmb.measure.obstacles(tab);
    const size = 64 * Math.max(0.7, nmb.scale || 1);
    const way = nmb.x > innerWidth / 2 ? -1 : 1;
    const spot = [way * innerWidth * 0.55, way * innerWidth * 0.35, way * size * 5, -way * size * 5]
      .map((off) => nameMarkBuddyChoose(tab, obstacles, [Math.min(Math.max(0, nmb.x + off), innerWidth - size), nmb.y], 4, true))
      .find((at) => at && Math.hypot(at.x - nmb.x, at.y - nmb.y) > size * 3);
    if (!spot) return false;
    nmb.home ||= { ...(nmb.spot || {}), x: nmb.x, y: nmb.y, pose: nmb.pose, legs: nmb.legs, tab, at: Date.now() };
    nmb.moveWhy = "asked for a ride";
    nmb.travelForce = "ride";
    nameMarkBuddyMoveTo(buddy, spot);
    nmb.travelForce = "";
    return true;
  }

  //: Its row in the companion's menu; none while it is pinned, or where nothing travels. With no room for one, a hop says it heard.
  const menu = () => (nmb.pinned || !mayRide() ? [] : [{ group: "say", label: "ph:rocket-launch Go for a ride", run: () => {
    if (nameMarkBuddyAsleep(document.getElementById("nm-buddy"))) AvatarKit.nameMarkBuddyWake(true);
    if (!go()) AvatarKit.nameMarkBuddyAct("hop");
  } }]);

  // --- how it walks ----------------------------------------------------------------------------
  const STEPS = {
    hop: ["bunny", "frog", "jackalope", "moonrabbit", "slime", "sheep"], waddle: ["penguin", "duck", "chick", "seal", "otter", "pumpkin", "snowman", "panda", "bear", "redpanda", "cactus"],
    roll: ["robot"], plod: ["turtle", "sloth", "golem", "yeti", "elephant", "koala", "dino"], scamper: ["mouse", "squirrel", "hedgehog", "fennec", "voltling", "emberling"], prowl: ["cat", "tiger", "lion", "snowleopard", "fox", "wolf", "kitsune", "griffin", "anubis"],
  };
  const STEP_OF = Object.fromEntries(Object.entries(STEPS).flatMap(([step, kinds]) => kinds.map((k) => [k, step])));
  function step(buddy) {
    const own = isAtlasSeed(buddy.dataset.seed || "") ? "" : STEP_OF[nmb.reading?.animal] || "";
    if ((buddy.dataset.step || "") === own) return;
    if (own) buddy.dataset.step = own;
    else delete buddy.dataset.step;
  }
  Object.assign(nmb, { step, rides: { go, menu, RIDES, OWN, ANY, ATLAS, STEPS, rideFor, play, pathAt, rideTime, drawing } });
})();
