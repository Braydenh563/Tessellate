// screensaver-world.js: the hour, the weather and the year of a screensaver's place (L-general-4650). One object a scene
// asks for its light: `hour` is this device's own (or the part of the day chosen), the weather moves from one spell to
// the next every few minutes and never by a jump, the year starts at today's date and goes round in about two hours, so
// a long evening sees leaves turn and snow lie. No place, no forecast: none of it comes from anywhere.
(() => {
  const { clamp, ease, mix, dice, moon } = screensaverPaint;
  const YEAR_S = 2 * 60 * 60;
  const PARTS = { dawn: [5.7, 7.6], day: [9.5, 15.5], dusk: [18.4, 20.2], night: [22, 27.5] };
  const PART_S = 40 * 60; // a chosen part is gone through this slowly, there and back
  const DAY_S = 30 * 60; // "a whole day in half an hour"

  //: By the hour, 0 to 1: the sky from its top to the line, the light around the sun, what lies in shade and what is in
  //: the light, the far air, the two sides of a cloud. Between two hours each is mixed.
  const HOURS = [
    [0, { top: [0.018, 0.03, 0.075], mid: [0.042, 0.07, 0.15], low: [0.095, 0.14, 0.24], glow: [0.32, 0.37, 0.46], amb: [0.18, 0.225, 0.36], key: [0.17, 0.21, 0.31], air: [0.07, 0.105, 0.18], cloudL: [0.13, 0.16, 0.24], cloudD: [0.04, 0.055, 0.1] }],
    [4.6, { top: [0.03, 0.055, 0.13], mid: [0.08, 0.12, 0.23], low: [0.22, 0.24, 0.34], glow: [0.32, 0.35, 0.44], amb: [0.2, 0.24, 0.37], key: [0.12, 0.15, 0.24], air: [0.17, 0.2, 0.3], cloudL: [0.24, 0.25, 0.35], cloudD: [0.09, 0.11, 0.19] }],
    [6, { top: [0.18, 0.27, 0.44], mid: [0.55, 0.5, 0.57], low: [0.95, 0.67, 0.5], glow: [0.95, 0.5, 0.26], amb: [0.42, 0.42, 0.53], key: [0.52, 0.34, 0.24], air: [0.78, 0.62, 0.58], cloudL: [1, 0.71, 0.55], cloudD: [0.42, 0.37, 0.48] }],
    [7.6, { top: [0.31, 0.47, 0.67], mid: [0.63, 0.73, 0.81], low: [0.95, 0.85, 0.7], glow: [0.85, 0.6, 0.34], amb: [0.46, 0.5, 0.58], key: [0.75, 0.6, 0.42], air: [0.83, 0.81, 0.77], cloudL: [1, 0.94, 0.85], cloudD: [0.62, 0.62, 0.69] }],
    [10.5, { top: [0.25, 0.46, 0.7], mid: [0.51, 0.69, 0.84], low: [0.82, 0.89, 0.92], glow: [0.5, 0.46, 0.36], amb: [0.5, 0.56, 0.65], key: [0.76, 0.71, 0.6], air: [0.75, 0.84, 0.9], cloudL: [1, 0.99, 0.97], cloudD: [0.68, 0.73, 0.8] }],
    [15.5, { top: [0.27, 0.46, 0.67], mid: [0.55, 0.7, 0.81], low: [0.88, 0.87, 0.82], glow: [0.6, 0.5, 0.34], amb: [0.5, 0.54, 0.62], key: [0.8, 0.71, 0.55], air: [0.8, 0.83, 0.84], cloudL: [1, 0.98, 0.93], cloudD: [0.67, 0.69, 0.76] }],
    [18, { top: [0.24, 0.37, 0.56], mid: [0.62, 0.63, 0.66], low: [0.98, 0.79, 0.53], glow: [0.95, 0.58, 0.24], amb: [0.44, 0.44, 0.53], key: [0.86, 0.56, 0.32], air: [0.88, 0.73, 0.58], cloudL: [1, 0.84, 0.64], cloudD: [0.55, 0.5, 0.57] }],
    [19.5, { top: [0.12, 0.17, 0.34], mid: [0.44, 0.34, 0.46], low: [0.93, 0.52, 0.34], glow: [0.95, 0.4, 0.17], amb: [0.33, 0.32, 0.45], key: [0.48, 0.28, 0.22], air: [0.58, 0.4, 0.43], cloudL: [0.97, 0.52, 0.4], cloudD: [0.28, 0.24, 0.37] }],
    [20.7, { top: [0.045, 0.075, 0.18], mid: [0.12, 0.16, 0.31], low: [0.34, 0.3, 0.42], glow: [0.4, 0.33, 0.4], amb: [0.23, 0.26, 0.41], key: [0.12, 0.14, 0.23], air: [0.21, 0.22, 0.34], cloudL: [0.3, 0.27, 0.39], cloudD: [0.1, 0.11, 0.21] }],
    [22.2, { top: [0.018, 0.03, 0.075], mid: [0.042, 0.07, 0.15], low: [0.095, 0.14, 0.24], glow: [0.32, 0.37, 0.46], amb: [0.18, 0.225, 0.36], key: [0.17, 0.21, 0.31], air: [0.07, 0.105, 0.18], cloudL: [0.13, 0.16, 0.24], cloudD: [0.04, 0.055, 0.1] }],
    [24, null],
  ];
  HOURS[HOURS.length - 1][1] = HOURS[0][1];
  function lightAt(hour) {
    const i = Math.max(1, HOURS.findIndex(([at]) => at > hour));
    const [[a, from], [b, to]] = [HOURS[i - 1], HOURS[i]];
    const t = (hour - a) / (b - a);
    return Object.fromEntries(Object.keys(from).map((key) => [key, mix(from[key], to[key], t)]));
  }

  //: Each kind of weather, and how likely it is by season (winter, spring, summer, autumn).
  const SKIES = {
    clear: { cloud: 0.12, rain: 0, mist: 0, wind: 0.35, odds: [3, 3, 5, 2] },
    fair: { cloud: 0.42, rain: 0, mist: 0, wind: 0.55, odds: [3, 5, 5, 4] },
    grey: { cloud: 0.86, rain: 0, mist: 0.12, wind: 0.6, odds: [3, 2, 1, 3] },
    wet: { cloud: 0.95, rain: 0.75, mist: 0.3, wind: 0.75, odds: [4, 3, 1.4, 3] },
    shower: { cloud: 0.6, rain: 0.42, mist: 0.1, wind: 0.8, odds: [1, 3, 1.6, 1.5] },
    mist: { cloud: 0.35, rain: 0, mist: 0.85, wind: 0.12, odds: [1.5, 1.2, 0.4, 2.4] },
    windy: { cloud: 0.5, rain: 0, mist: 0, wind: 1.25, odds: [1.4, 1.4, 0.6, 2.6] },
  };
  //: What a person may ask for, as the spells it is made of; a place that never has them keeps its own.
  const ASKED = { clear: ["clear", "fair"], wet: ["wet", "shower"], grey: ["grey"], mist: ["mist"], windy: ["windy"] };
  const SEASONS = { spring: 0.32, summer: 0.55, autumn: 0.83, winter: 0.03 };
  const SPELL_S = [200, 520];
  const TURN_S = 75; // from one weather to the next

  //: `rec.hour` and `rec.colours` are the person's choices, `seed` what makes this start its own.
  function screensaverWorld(rec, seed, { sky: own = Object.keys(SKIES), hour: held, moonlit = 1 } = {}) {
    const roll = dice(seed);
    const asked = (ASKED[rec.sky] || []).filter((name) => own.includes(name));
    const choose = asked.length ? asked : own;
    const now = new Date();
    const yearAt = (now.getMonth() + now.getDate() / 31) / 12;
    const quarter = (year) => Math.floor(((year + 1 / 12) % 1) * 4) % 4; // December begins the winter
    const world = { rain: 0, snow: 0, lying: 0, wetness: 0, cloud: 0.3, mist: 0, wind: 0.5, time: 0, rainbow: 0, phase: 0.18 + roll() * 0.6, drift: roll() * 40 };
    let spell = null;
    let from = null;
    let since = 0;
    let until = 0;
    const next = () => {
      const q = quarter(world.year);
      const odds = choose.map((name) => (name === spell && choose.length > 1 ? 0 : SKIES[name].odds[q]));
      let left = roll() * odds.reduce((a, b) => a + b, 0);
      return choose[Math.max(0, odds.findIndex((one) => (left -= one) <= 0))];
    };
    function hourAt(t) {
      const part = held || (rec.colours === "night" ? "night" : rec.hour);
      if (PARTS[part]) {
        const [a, b] = PARTS[part];
        return (a + (b - a) * (0.5 - 0.5 * Math.cos((t / PART_S + world.phase) * Math.PI * 2))) % 24;
      }
      const real = new Date();
      const hour = real.getHours() + real.getMinutes() / 60 + real.getSeconds() / 3600;
      return part === "passing" ? (hour + t / DAY_S * 24) % 24 : hour;
    }
    function weather(t, dt) {
      if (!spell || t > until) {
        from = { cloud: world.cloud, rain: world.fall || 0, mist: world.mist, wind: world.wind };
        const was = spell;
        spell = next();
        if (!was) from = { ...SKIES[spell] };
        if (was && SKIES[was].rain && !SKIES[spell].rain && world.hour > 7 && world.hour < 18.5) world.bowFrom = t;
        since = t;
        until = t + roll.of(...SPELL_S);
      }
      const k = ease(0, TURN_S, t - since);
      const to = SKIES[spell];
      for (const key of ["cloud", "mist", "wind"]) world[key] = mix(from[key], to[key], k);
      world.fall = mix(from.rain, to.rain, k);
      world.cold = ease(0.78, 0.9, Math.cos((world.year - 0.03) * Math.PI * 2) * 0.5 + 0.5);
      world.rain = world.fall * (1 - world.cold);
      world.snow = world.fall * world.cold;
      world.lying = clamp(world.lying + dt * (world.snow * 0.006 - (1 - world.cold) * 0.01 - world.rain * 0.02), 0, 0.95);
      world.wetness = clamp(world.wetness + dt * (world.rain * 0.03 - 0.004));
      world.rainbow = world.bowFrom ? ease(5, 45, t - world.bowFrom) * (1 - ease(120, 190, t - world.bowFrom)) : 0;
      world.gust = world.wind * (0.6 + 0.4 * Math.sin(t * 0.21) * Math.sin(t * 0.083 + 1) + 0.25 * Math.sin(t * 0.9) * Math.sin(t * 0.37));
      world.spell = spell;
    }
    //: Everything at `t` seconds; `dt` since the last. The view's own size in units says where the sun stands.
    world.step = (t, dt, view = [1600, 1000], line = 560) => {
      world.time = t;
      world.year = SEASONS[rec.year] ?? (yearAt + t / YEAR_S) % 1; // a season asked for stays
      world.season = ["winter", "spring", "summer", "autumn"][quarter(world.year)];
      world.hour = hourAt(t);
      weather(t, dt);
      const { hour, cloud, mist } = world;
      const it = lightAt(hour);
      const sunUp = Math.sin((hour - 6) / 13.6 * Math.PI) * (hour > 4.5 && hour < 21 ? 1 : 0) - (hour > 4.5 && hour < 21 ? 0 : 0.4);
      const night = 1 - ease(-0.22, 0.05, sunUp);
      const moonHour = (hour + 24 - 18) % 24; // up at about six, down at six
      const moonUp = moonHour < 12 ? Math.sin(moonHour / 12 * Math.PI) : -0.4;
      const across = (k) => view[0] * (0.12 + 0.76 * k);
      world.sun = { x: across((hour - 6) / 13.6), y: line - sunUp * line * 0.86, up: sunUp };
      //: The moon keeps to the side the time is not on: behind the date it was a smudge, and the date hard to read.
      world.moon = { x: view[0] * (0.1 + (view[0] < 900 ? 0.2 : 0.46) * moonHour / 12), y: line - moonUp * line * 0.8, up: moonUp };
      const lamp = night > 0.6 ? world.moon : world.sun;
      const veil = 1 - cloud * 0.72;
      world.night = night;
      world.dark = clamp(1 - (it.amb[1] + it.key[1] * 0.7 * veil) / 0.62);
      world.stars = night * clamp(1.05 - cloud * 0.95 - mist * 0.4);
      const grey = (c, by) => mix(c, Array(3).fill(c[0] * 0.3 + c[1] * 0.5 + c[2] * 0.2), by);
      const dull = cloud * cloud;
      const flat = grey(mix(it.mid, it.cloudD, 0.55), 0.55);
      world.sky = {
        top: mix(it.top, flat, dull * 0.8), mid: mix(it.mid, flat, dull * 0.75), low: mix(it.low, mix(flat, it.low, 0.35), dull * 0.8), glow: it.glow,
        cloudL: grey(it.cloudL, dull * 0.75).map((v) => v * (1 - dull * 0.2)), cloudD: grey(it.cloudD, dull * 0.6),
        sun: [lamp.x, lamp.y, clamp((night > 0.6 ? 0.28 * moonlit : 1) * veil * ease(-0.2, 0.02, lamp.up)), 0],
        cloud: [cloud, 0.22, 0.0011 + world.wind * 0.0009, 1], aurora: [0, 0, 0, 0], river: [0, 0, 0, 0], time: world.drift + t,
      };
      //: Over water the moon does more (`moonlit`): it comes twice.
      const lift = 1 + (moonlit - 1) * night * (0.45 + 0.55 * veil);
      const low = 1 - clamp(lamp.up * 1.6);
      const side = Math.sign(view[0] / 2 - lamp.x) || 1;
      world.light = {
        amb: grey(it.amb, dull * 0.5).map((v) => v * (1 + dull * 0.06) * lift), key: grey(it.key, dull * 0.6).map((v) => v * (1 - cloud * 0.62) * lift), air: mix(it.air, grey(it.air, 0.8), dull),
        rim: [-side * 0.8, 1, (0.25 + low * 0.75) * veil * ease(-0.25, 0.05, lamp.up)], rimC: night > 0.6 ? [0.4, 0.48, 0.62] : mix(it.glow, [1, 0.95, 0.85], 0.4),
        season: [ease(0.68, 0.82, world.year) * (1 - ease(0.88, 0.93, world.year)), Math.max(ease(0.87, 0.95, world.year), 1 - ease(0.13, 0.24, world.year)) * 0.85, world.lying, 0],
      };
      world.fog = mist * 0.55 + world.rain * 0.22 + world.snow * 0.3;
      return world;
    };
    //: The colour a small thing is drawn in: its own by the light of the hour.
    world.lit = (colour, key = 0.8) => colour.map((v, i) => Math.min(1.2, v * (world.light.amb[i] + world.light.key[i] * key)));
    world.moonPicture = () => moon(world.phase);
    world.roll = roll;
    if (rec.year === "winter" && rec.sky !== "clear") world.lying = 0.5; // it has snowed already
    //: For the tests and the pictures: a weather held from now on.
    world.hold = (name, year) => {
      spell = name;
      from = SKIES[name];
      since = -TURN_S;
      until = Infinity;
      if (year !== undefined) world.lying = SKIES[name].rain && ease(0.78, 0.9, Math.cos((year - 0.03) * Math.PI * 2) * 0.5 + 0.5) > 0.5 ? 0.7 : 0;
    };
    return world;
  }
  screensaverPaint.world = screensaverWorld;
})();
