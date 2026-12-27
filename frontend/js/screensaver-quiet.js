// screensaver-quiet.js: six more battery savers (the owner, 2026-12-23: "can ther ebe more cheap options as well??"): the
// northern sky as it stands at this hour, the moon in its real phase, a clock in five faces, one leaf at a time, the lit
// windows of a city, and the year as a ring of days. As with the others (screensaver-savers.js, whose clock and count they
// use) the screen is black but for the one thing on it, drawn once a minute (the windows: one of them a second); the leaf
// is one small picture the compositor moves. Each start is another, and nothing stays in one place.
(() => {
  const P = screensaverPaint;
  const { TAU, dice, css, disc, glow, mix, tone } = P;
  const { canvas, clock, work, still, PALE } = P.saverKit;
  const HOUR = 3600000;
  const DAY = 24 * HOUR;
  const turnOf = (deg) => ((deg % 360) + 360) % 360;

  // --- what the sky really is -----------------------------------------------------
  //: The moon's age as a share of its month (0 new, 0.5 full), by Meeus' chief terms: right to about a quarter of an hour.
  function moonAge(ms) {
    const T = (ms / DAY - 10957.5) / 36525;
    const rad = (deg) => deg * Math.PI / 180;
    const [D, M, A] = [297.8501921 + 445267.1114034 * T, 357.5291092 + 35999.0502909 * T, 134.9633964 + 477198.8675055 * T];
    const s = (deg) => Math.sin(rad(deg));
    return turnOf(D + 6.289 * s(A) - 2.1 * s(M) + 1.274 * s(2 * D - A) + 0.658 * s(2 * D) + 0.214 * s(2 * A) + 0.11 * s(D)) / 360;
  }
  //: When the moon is next at `age` (0 or 0.5): stepped to by hours, then by minutes.
  function moonNext(ms, age) {
    const past = (at) => (moonAge(at) - age + 1) % 1 < 0.5;
    let at = ms;
    while (past(at)) at += 6 * HOUR;
    while (!past(at)) at += HOUR;
    for (at -= HOUR; !past(at);) at += 60000;
    return at;
  }
  function moonName(age) {
    const near = (at) => Math.min(Math.abs(age - at), 1 - Math.abs(age - at)) < 0.017;
    if (near(0)) return "New moon";
    if (near(0.25)) return "First quarter";
    if (near(0.5)) return "Full moon";
    if (near(0.75)) return "Last quarter";
    return `${age < 0.5 ? "Waxing" : "Waning"} ${age < 0.25 || age > 0.75 ? "crescent" : "gibbous"}`;
  }
  //: The hour of the stars where this clock is kept: its zone stands for how far east it is.
  const starHour = (now) => (((18.697374558 + 24.06570982441908 * (now.getTime() / DAY - 10957.5) - now.getTimezoneOffset() / 60) % 24) + 24) % 24;

  //: The figures round the pole: hours east, degrees north and how bright, then what is joined to what.
  const FIGURES = {
    "The Plough": [[[11.06, 61.75, 1.8], [11.03, 56.38, 2.4], [11.9, 53.69, 2.4], [12.26, 57.03, 3.3], [12.9, 55.96, 1.8], [13.4, 54.93, 2.2], [13.79, 49.31, 1.9]], "01 12 23 30 34 45 56"],
    "Little Bear": [[[2.53, 89.26, 2], [17.54, 86.59, 4.3], [16.77, 82.04, 4.2], [15.73, 77.79, 4.3], [16.29, 75.76, 4.9], [15.35, 71.83, 3], [14.85, 74.16, 2.1]], "01 12 23 34 45 56 63"],
    Cassiopeia: [[[0.15, 59.15, 2.3], [0.675, 56.54, 2.2], [0.945, 60.72, 2.4], [1.43, 60.24, 2.7], [1.906, 63.67, 3.4]], "01 12 23 34"],
    Cepheus: [[[21.31, 62.59, 2.5], [21.48, 70.56, 3.2], [23.66, 77.63, 3.2], [22.83, 66.2, 3.5], [22.18, 58.2, 3.4]], "01 12 23 34 40 13"],
    Draco: [[[17.94, 51.49, 2.2], [17.51, 52.3, 2.8], [17.54, 55.18, 4.9], [17.89, 56.87, 3.7], [19.21, 67.66, 3.1], [18.35, 72.73, 3.6], [17.15, 65.71, 3.2], [16.4, 61.51, 2.7], [16.03, 58.57, 4], [15.42, 58.97, 3.3], [14.07, 64.38, 3.7], [12.56, 69.79, 3.9], [11.52, 69.33, 3.8]], "01 12 23 30 34 45 56 67 78 89 9a ab bc"],
    Cygnus: [[[20.69, 45.28, 1.3], [20.37, 40.26, 2.2], [20.77, 33.97, 2.5], [19.75, 45.13, 2.9], [19.51, 27.96, 3.1]], "01 12 13 14"],
    Perseus: [[[3.405, 49.86, 1.8], [3.08, 53.51, 2.9], [3.136, 40.96, 2.1], [3.715, 47.79, 3], [3.964, 40.01, 2.9], [3.902, 31.88, 2.9]], "01 02 03 34 45"],
    Auriga: [[[5.278, 46, 0.1], [5.992, 44.95, 1.9], [5.995, 37.21, 2.6], [5.438, 28.61, 1.7], [4.95, 33.17, 2.7]], "01 12 23 34 40"],
    Andromeda: [[[0.14, 29.09, 2.1], [0.655, 30.86, 3.3], [1.162, 35.62, 2.1], [2.065, 42.33, 2.1]], "01 12 23"],
    Lyra: [[[18.62, 38.78, 0], [18.75, 37.6, 4.3], [18.91, 36.9, 4.3], [18.98, 32.69, 3.2], [18.83, 33.36, 3.5]], "01 12 23 34 41"],
    Boötes: [[[14.26, 19.18, 0], [14.75, 27.07, 2.4], [15.26, 33.31, 3.5], [15.03, 40.39, 3.5], [14.53, 38.31, 3], [14.53, 30.37, 3.6]], "01 12 23 34 45 50"],
    Gemini: [[[7.577, 31.89, 1.6], [7.755, 28.03, 1.1], [7.335, 21.98, 3.5], [6.733, 25.13, 3]], "01 12 03"],
  };
  const DUST = (() => { const roll = dice(2718); return Array.from({ length: 620 }, () => [roll() * 24, Math.asin(roll.of(0.17, 1)) * 180 / Math.PI, roll() ** 2.4, roll()]); })();
  const HUES = [[196, 210, 255], [236, 236, 240], [255, 226, 190]];

  //: Looking north: later stars to the right, so the whole of it goes round against the clock.
  function sky(w, h, hour, pole) {
    const degree = h / 76;
    const at = ([ra, dec]) => { const a = (ra - hour) / 24 * TAU; const r = (90 - dec) * degree; return [pole[0] + Math.sin(a) * r, pole[1] - Math.cos(a) * r]; };
    const of = (name) => FIGURES[name][0].map(at);
    return {
      w, h, at,
      within: ([x, y]) => x > -9 && y > -9 && x < w + 9 && y < h + 9,
      whole: () => Object.keys(FIGURES).filter((name) => of(name).every(([x, y]) => x > w * 0.04 && x < w * 0.96 && y > h * 0.05 && y < h * 0.86)),
      foot: (name) => { const all = of(name); return [all.reduce((sum, one) => sum + one[0], 0) / all.length, Math.max(...all.map((one) => one[1]))]; },
    };
  }
  function joined(ctx, at, name, ink, unit, alpha = 0.34) {
    const [stars, joins] = FIGURES[name];
    ctx.beginPath();
    for (const pair of joins.split(" ")) { const [a, b] = [...pair].map((k) => at(stars[parseInt(k, 36)])); ctx.moveTo(...a); ctx.lineTo(...b); }
    ctx.lineWidth = Math.max(0.8, unit);
    ctx.strokeStyle = css(ink, alpha);
    ctx.stroke();
  }
  //: `shown` is the figure drawn (or all of them), `shade` what a colour becomes on a pale page (bg-art-quiet.js).
  const same = (colour) => colour;
  function heavens(ctx, { h, at, within }, shown, ink, fine = 1, shade = same) {
    const unit = Math.max(0.9, h / 800) * fine;
    for (const one of DUST) {
      const [x, y] = at(one);
      const size = unit * (0.9 + one[2] * 1.3);
      if (!within([x, y])) continue;
      ctx.fillStyle = css(shade(HUES[Math.floor(one[3] * 3)]), 0.24 + one[2] * 0.6);
      ctx.fillRect(x - size / 2, y - size / 2, size, size);
    }
    for (const name of shown ? [shown].flat() : []) joined(ctx, at, name, ink, unit);
    Object.values(FIGURES).forEach(([stars]) => stars.forEach((one, i) => {
      const [x, y] = at(one);
      if (!within([x, y])) return;
      const bright = Math.max(0.2, 1 - one[2] * 0.17);
      if (bright > 0.6) glow(ctx, x, y, unit * 9 * bright, shade(HUES[i % 3]), 0.22);
      disc(ctx, x, y, unit * (0.8 + 1.7 * bright), css(shade(HUES[(i * 5 + 1) % 3]), 0.5 + 0.5 * bright));
    }));
  }

  // --- where things stand ---------------------------------------------------------
  function sized(el, w, h) {
    const share = Math.min(1.5, window.devicePixelRatio || 1);
    [el.width, el.height] = [Math.max(1, Math.round(w * share)), Math.max(1, Math.round(h * share))];
    [el.style.width, el.style.height] = [`${w}px`, `${h}px`];
    const ctx = el.getContext("2d");
    ctx.setTransform(share, 0, 0, share, 0, 0);
    return ctx;
  }
  const says = (name, text = "") => Object.assign(document.createElement("span"), { className: `screensaver-${name}`, textContent: text });
  const FOOT = 72; // kept clear at the bottom, where the hint stands
  //: One thing in its own part of the view and the time in the other, both somewhere else each minute.
  function beside(kit, parts, draw, timed = kit.rec.time) {
    const { view, rec } = kit;
    const box = Object.assign(document.createElement("div"), { className: "screensaver-saver is-small" });
    box.append(...parts);
    box.style.color = css(kit.tint(PALE));
    view.append(box);
    kit.fading = () => [box];
    const room = () => [view.clientWidth, view.clientHeight - FOOT];
    let [first, edge] = [Math.random() < 0.5, 0];
    const put = (el, x, y) => { el.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`; };
    //: Along the longer way: the thing at one end with two thirds to be in, the time in what is left.
    function minute(roll) {
      draw(new Date());
      if (roll() < 0.12) first = !first;
      const [size, own] = [room(), [box.offsetWidth, box.offsetHeight]];
      const long = size[0] >= size[1] ? 0 : 1;
      const free = size.map((v, i) => Math.max(0, v * (i === long && (timed || rec.logo) ? 0.66 : 1) - own[i]));
      const at = [free[0] * roll.of(0.05, 0.95), free[1] * roll.of(0.06, 0.94)];
      if (!first) at[long] = size[long] - own[long] - at[long];
      put(box, ...at);
      edge = at[long] + (first ? own[long] : 0);
    }
    const placed = (roll, other) => {
      const [size, own] = [room(), [other.offsetWidth, other.offsetHeight]];
      const long = size[0] >= size[1] ? 0 : 1;
      const at = size.map((v, i) => (v - own[i]) * roll.of(0.1, 0.9));
      at[long] = first ? edge + (size[long] - edge - own[long]) * roll.of(0.15, 0.9) : (edge - own[long]) * roll.of(0.1, 0.85);
      return at;
    };
    clock({ ...kit, placed, rec: { ...rec, time: timed } }, { small: true, onminute: work(kit, minute) });
  }

  // --- the northern sky, the moon -------------------------------------------------
  function turning(kit) {
    const [w, h] = [kit.view.clientWidth || 1, kit.view.clientHeight || 1];
    const ctx = sized(canvas(kit, "back"), w, h);
    //: The figure and its name on a layer of their own, which fades out and in while the stars stay where they are.
    const lit = canvas(kit, "back");
    lit.classList.add("screensaver-fades");
    const on = sized(lit, w, h);
    kit.fading = () => [lit];
    const ink = kit.tint(PALE);
    const lead = Math.random() * 9;
    let [last, middle] = ["", 0];
    //: The time in the half the named figure is not in.
    kit.placed = (roll, box) => [Math.max(0, w / 2 - box.offsetWidth) * roll.of(0.1, 0.9) + (middle < w / 2 ? w / 2 : 0), (h - box.offsetHeight) * roll.of(0.08, 0.9)];
    const minute = work(kit, (roll) => {
      const now = new Date();
      const slow = now.getTime() % (900 * HOUR) / HOUR + lead;
      const over = sky(w, h, starHour(now), [w * (0.5 + 0.2 * Math.sin(slow * 0.9)), h * (0.46 + 0.16 * Math.sin(slow * 1.3 + lead))]);
      const whole = over.whole().filter((name) => name !== last);
      last = whole.length ? roll.pick(whole) : last;
      ctx.clearRect(0, 0, w, h);
      heavens(ctx, over, "", ink);
      on.clearRect(0, 0, w, h);
      if (!last) return;
      const unit = Math.max(0.9, h / 800);
      joined(on, over.at, last, ink, unit, 0.42);
      for (const one of FIGURES[last][0]) glow(on, ...over.at(one), unit * 13, ink, 0.3);
      const [x, y] = over.foot(last);
      middle = x;
      on.font = `400 ${Math.max(12, h * 0.02)}px system-ui, sans-serif`;
      on.textAlign = "center";
      on.fillStyle = css(ink, 0.8);
      on.fillText(last, x, y + Math.max(24, h * 0.042));
    });
    clock(kit, { small: true, onminute: minute });
  }

  //: Its own light round it, as much as is lit; the dark part faintly seen by the light off the earth; then the lit part.
  function paintMoon(ctx, size, age) {
    const [c, r] = [size / 2, size / 3.4];
    const face = (phase) => ctx.drawImage(P.moon(phase, r), c - r * 1.2, c - r * 1.2, r * 2.4, r * 2.4);
    const bright = (1 - Math.cos(age * TAU)) / 2;
    glow(ctx, c, c, c, [150, 170, 220], 0.1 + 0.2 * bright);
    disc(ctx, c, c, r, css([12, 15, 24]));
    ctx.globalAlpha = 0.13;
    face(0.5);
    ctx.globalAlpha = 1;
    ctx.globalAlpha = 0.9; // a little of the dark through it, so that it is light and not a white disc
    face(age);
    ctx.globalAlpha = 1;
  }
  //: Behind it, the northern sky of this hour, faint: the moon hangs in something.
  function faintSky(kit) {
    const [w, h] = [kit.view.clientWidth || 1, kit.view.clientHeight || 1];
    const ctx = sized(canvas(kit, "back"), w, h);
    ctx.globalAlpha = 0.45;
    return (now) => { ctx.clearRect(0, 0, w, h); heavens(ctx, sky(w, h, starHour(now), [w * 0.62, h * 0.3]), "", PALE, 0.9, kit.tint); };
  }
  function moon(kit) {
    const stars = faintSky(kit);
    const el = document.createElement("canvas");
    el.className = "screensaver-face";
    const size = Math.round(Math.min(kit.view.clientHeight * 0.52, kit.view.clientWidth * 0.86)) || 200;
    const ctx = sized(el, size, size);
    const [name, lit, next] = [says("name"), says("date"), says("date")];
    beside(kit, [el, name, lit, next], (now) => {
      const age = moonAge(now.getTime());
      stars(now);
      ctx.clearRect(0, 0, size, size);
      paintMoon(ctx, size, age);
      const to = age < 0.5 ? 0.5 : 0;
      name.textContent = moonName(age);
      lit.textContent = `${Math.round(50 - 50 * Math.cos(age * TAU))}% lit`;
      next.textContent = `${to ? "Full" : "New"} on ${new Date(moonNext(now.getTime(), to)).toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" })}`;
    });
  }

  // --- a clock in five faces ------------------------------------------------------
  const ring = (n, r, u) => { const a = u * TAU; return [n / 2 + Math.sin(a) * r, n / 2 - Math.cos(a) * r]; };
  const hand = (ctx, n, u, from, to, wide, colour) => P.line(ctx, [ring(n, from, u), ring(n, to, u)], wide, colour);
  const LETTERS = ["ITLISASAMPM", "ACQUARTERDC", "TWENTYFIVEX", "HALFSTENFTO", "PASTERUNINE", "ONESIXTHREE", "FOURFIVETWO", "EIGHTELEVEN", "SEVENTWELVE", "TENSEOCLOCK"];
  const PAST = [[], ["2:FIVE"], ["3:TEN"], ["1:QUARTER"], ["2:TWENTY"], ["2:TWENTY", "2:FIVE"], ["3:HALF"]];
  const HOURS = ["8:TWELVE", "5:ONE", "6:TWO", "5:THREE", "6:FOUR", "6:FIVE", "5:SIX", "8:SEVEN", "7:EIGHT", "4:NINE", "9:TEN", "7:ELEVEN"];
  //: The time to the last five minutes in words, each with the row of letters it stands in.
  function wordsAt(now) {
    const five = Math.floor(now.getMinutes() / 5);
    const to = five > 6;
    const some = PAST[to ? 12 - five : five];
    return ["0:IT", "0:IS", ...some, ...(some.length ? [to ? "3:TO" : "4:PAST"] : []), HOURS[(now.getHours() + (to ? 1 : 0)) % 12], ...(some.length ? [] : ["9:OCLOCK"])];
  }
  //: Cut out, so that what is behind the clock shows there, black or a page.
  const hole = (ctx, draw) => { ctx.globalCompositeOperation = "destination-out"; draw(); ctx.globalCompositeOperation = "source-over"; };
  const FACES = {
    hands(ctx, n, now, ink) {
      const [m, h] = [now.getMinutes() / 60, (now.getHours() % 12 + now.getMinutes() / 60) / 12];
      for (let i = 0; i < 60; i += 1) hand(ctx, n, i / 60, n * (i % 5 ? 0.455 : 0.43), n * 0.47, n * (i % 5 ? 0.0025 : 0.006), css(ink, i % 5 ? 0.35 : 0.8));
      hand(ctx, n, h, -n * 0.03, n * 0.25, n * 0.014, css(ink));
      hand(ctx, n, m, -n * 0.04, n * 0.39, n * 0.007, css(ink));
      disc(ctx, n / 2, n / 2, n * 0.014, css(ink));
      hole(ctx, () => disc(ctx, n / 2, n / 2, n * 0.005, "#000"));
    },
    dots(ctx, n, now, ink) {
      const [m, h] = [now.getMinutes(), now.getHours() % 12 || 12];
      for (let i = 1; i <= 60; i += 1) disc(ctx, ...ring(n, n * 0.44, i / 60), n * (i <= m ? 0.0105 : 0.004), css(ink, i <= m ? 0.9 : 0.4));
      for (let i = 1; i <= 12; i += 1) disc(ctx, ...ring(n, n * 0.3, i / 12), n * (i <= h ? 0.026 : 0.008), css(mix(ink, [232, 168, 96], 0.6), i <= h ? 0.95 : 0.4));
    },
    words(ctx, n, now, ink) {
      const lit = new Set();
      for (const one of wordsAt(now)) { const [row, word] = one.split(":"); const at = one === "0:IS" ? 3 : LETTERS[row].indexOf(word); for (let i = 0; i < word.length; i += 1) lit.add(row * 11 + at + i); }
      ctx.font = `500 ${n * 0.056}px system-ui, sans-serif`;
      ctx.textAlign = "center";
      LETTERS.forEach((line, row) => [...line].forEach((letter, i) => {
        ctx.fillStyle = css(ink, lit.has(row * 11 + i) ? 1 : 0.13);
        ctx.fillText(letter, n * (0.09 + i * 0.082), n * (0.13 + row * 0.088));
      }));
    },
    leaves(ctx, n, now, ink, card = [30, 30, 32]) {
      const said = now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", ...clockOptions() }).match(/\d+/g).map((v) => v.padStart(2, "0"));
      said.forEach((pair, i) => {
        const [x, y, w, h] = [n * (0.02 + i * 0.5), n * 0.24, n * 0.46, n * 0.52];
        for (const [top, colour] of [[y, card], [y + h / 2, tone(card, 0.8)]]) { ctx.fillStyle = css(colour); ctx.beginPath(); ctx.roundRect(x, top, w, h / 2, top === y ? [n * 0.03, n * 0.03, 0, 0] : [0, 0, n * 0.03, n * 0.03]); ctx.fill(); }
        ctx.font = `600 ${h * 0.8}px system-ui, sans-serif`;
        ctx.textAlign = "center";
        ctx.fillStyle = css(ink);
        ctx.fillText(pair, x + w / 2, y + h * 0.79, w * 0.9);
        hole(ctx, () => ctx.fillRect(x, y + h / 2 - n * 0.004, w, n * 0.008));
        for (const pin of [x + n * 0.012, x + w - n * 0.024]) { ctx.fillStyle = css(tone(ink, 0.45)); ctx.fillRect(pin, y + h / 2 - n * 0.022, n * 0.012, n * 0.044); }
      });
    },
    //: One hand that goes round once a day, midnight at the foot.
    day(ctx, n, now, ink) {
      const u = (now.getHours() + now.getMinutes() / 60) / 24 + 0.5;
      ctx.lineWidth = n * 0.012;
      for (let i = 0; i < 96; i += 1) {
        const up = Math.max(0, Math.sin((i / 96 - 0.25) * TAU) + 0.12);
        ctx.strokeStyle = css(mix([52, 60, 96], [232, 178, 104], Math.min(1, up * 1.6)), 0.85);
        ctx.beginPath();
        ctx.arc(n / 2, n / 2, n * 0.45, (i / 96 + 0.25) * TAU, ((i + 0.72) / 96 + 0.25) * TAU);
        ctx.stroke();
      }
      ctx.font = `400 ${n * 0.045}px system-ui, sans-serif`;
      ctx.textAlign = "center";
      ctx.fillStyle = css(ink, 0.7);
      for (let i = 0; i < 24; i += 3) { const [x, y] = ring(n, n * 0.385, i / 24 + 0.5); ctx.fillText(String(i), x, y + n * 0.016); }
      hand(ctx, n, u, -n * 0.05, n * 0.33, n * 0.009, css(ink));
      disc(ctx, n / 2, n / 2, n * 0.016, css(ink));
    },
  };
  const FACE_MIN = 10;
  function faces(kit) {
    const el = document.createElement("canvas");
    const size = Math.round(Math.min(kit.view.clientHeight * 0.52, kit.view.clientWidth * 0.78)) || 200;
    const ctx = sized(el, size, size);
    const date = says("date");
    const names = Object.keys(FACES);
    let [at, count] = [Math.floor(Math.random() * names.length), 0];
    beside(kit, [el, date], (now) => {
      if (kit.rec.face in FACES) at = names.indexOf(kit.rec.face);
      else if (count && count % FACE_MIN === 0) at += 1;
      count += 1;
      el.dataset.face = names[at % names.length];
      ctx.clearRect(0, 0, size, size);
      FACES[el.dataset.face](ctx, size, now, kit.tint(PALE));
      date.textContent = now.toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" });
    }, false);
  }

  // --- the year -------------------------------------------------------------------
  //: Round the ring once a year; in or out by the day of the week, so a week is one slanting stroke.
  const MONTHS = [[132, 158, 204], [146, 164, 206], [138, 186, 158], [146, 198, 130], [174, 204, 116], [214, 204, 104], [232, 186, 92], [232, 164, 84], [218, 138, 80], [202, 116, 82], [164, 118, 122], [136, 138, 182]];
  function yearRing(ctx, n, now, ink, shade = same) {
    const first = new Date(now.getFullYear(), 0, 1);
    const count = Math.round((new Date(now.getFullYear() + 1, 0, 1) - first) / DAY);
    const today = Math.round((new Date(now.getFullYear(), now.getMonth(), now.getDate()) - first) / DAY);
    for (let i = 0; i < count; i += 1) {
      const day = new Date(now.getFullYear(), 0, 1 + i);
      const [x, y] = ring(n, n * (0.325 + ((day.getDay() + 6) % 7) * 0.021), i / count);
      const colour = shade(MONTHS[day.getMonth()]);
      if (i === today) { glow(ctx, x, y, n * 0.045, shade([255, 214, 150]), 0.7); disc(ctx, x, y, n * 0.0125, css(shade([255, 236, 204]))); } else disc(ctx, x, y, n * (i < today ? 0.0062 : 0.003), css(colour, i < today ? 0.82 : 0.5));
    }
    ctx.textAlign = "center";
    ctx.fillStyle = css(ink);
    ctx.font = `300 ${n * 0.2}px system-ui, sans-serif`;
    ctx.fillText(String(now.getDate()), n / 2, n * 0.535);
    ctx.font = `400 ${n * 0.045}px system-ui, sans-serif`;
    ctx.fillStyle = css(ink, 0.75);
    ctx.fillText(now.toLocaleDateString([], { month: "long" }), n / 2, n * 0.61);
    ctx.fillStyle = css(ink, 0.5);
    const left = count - today - 1;
    ctx.fillText(left ? `${left} ${left === 1 ? "day" : "days"} to go` : "The last day", n / 2, n * 0.675);
  }
  function year(kit) {
    const el = document.createElement("canvas");
    const size = Math.round(Math.min(kit.view.clientHeight * 0.68, kit.view.clientWidth * 0.86)) || 200;
    const ctx = sized(el, size, size);
    beside(kit, [el], (now) => { ctx.clearRect(0, 0, size, size); yearRing(ctx, size, now, kit.tint(PALE)); });
  }

  // --- one leaf -------------------------------------------------------------------
  //: Half an outline, foot to tip: the other half is its mirror. `veins` leave the middle one at these heights.
  const LEAVES = {
    maple: { edge: [[0.02, 0], [0.06, 0.05], [0.26, -0.02], [0.24, 0.1], [0.46, 0.14], [0.4, 0.26], [0.5, 0.42], [0.36, 0.4], [0.2, 0.36], [0.26, 0.56], [0.2, 0.62], [0.12, 0.6], [0.08, 0.78], [0, 1]], veins: [[0.02, 0.26, 0], [0.04, 0.44, 0.4], [0.24, 0.22, 0.58]], sharp: true, hues: [[196, 72, 40], [214, 112, 44], [176, 46, 42]] },
    oak: { edge: [[0.03, 0], [0.09, 0.08], [0.17, 0.16], [0.1, 0.24], [0.25, 0.33], [0.13, 0.43], [0.27, 0.54], [0.15, 0.63], [0.22, 0.76], [0.13, 0.84], [0.1, 0.95], [0, 1]], veins: [[0.1, 0.15, 0.16], [0.24, 0.22, 0.33], [0.42, 0.24, 0.54], [0.62, 0.19, 0.76]], hues: [[158, 104, 52], [176, 128, 58], [134, 84, 50]] },
    beech: { edge: [[0.02, 0], [0.16, 0.13], [0.25, 0.32], [0.27, 0.5], [0.21, 0.7], [0.1, 0.88], [0, 1]], veins: [[0.08, 0.17, 0.2], [0.2, 0.23, 0.34], [0.33, 0.25, 0.48], [0.47, 0.22, 0.62], [0.61, 0.15, 0.76]], hues: [[92, 142, 62], [118, 158, 66], [78, 126, 66]] },
    ginkgo: { edge: [[0.015, 0], [0.05, 0.2], [0.2, 0.44], [0.46, 0.62], [0.47, 0.72], [0.36, 0.84], [0.2, 0.93], [0.07, 0.95], [0.02, 0.8], [0, 0.76]], veins: [[0.05, 0.4, 0.7], [0.05, 0.26, 0.86], [0.05, 0.12, 0.9]], hues: [[226, 186, 62], [212, 172, 52]] },
    petal: { edge: [[0.03, 0], [0.18, 0.2], [0.29, 0.5], [0.26, 0.78], [0.12, 0.97], [0, 0.88]], veins: [[0.06, 0.12, 0.7], [0.06, 0.05, 0.8]], hues: [[238, 186, 198], [244, 206, 212]] },
  };
  //: What comes down in each month: blossom, green leaves, the turned ones, snow.
  const FALLS = ["snow", "snow", "petal", "petal", "petal", "beech", "beech", "beech", "maple oak ginkgo", "maple oak ginkgo", "oak maple", "snow"];
  function paintLeaf(ctx, n, name, roll) {
    const { edge, veins, sharp, hues } = LEAVES[name];
    const colour = roll.pick(hues);
    const at = (x, y, side) => [n / 2 + x * side * n * 0.86, n * (0.84 - y * 0.76)];
    const round = [...edge.map(([x, y]) => at(x, y, 1)), ...edge.slice(0, -1).reverse().map(([x, y]) => at(x, y, -1))];
    ctx.beginPath();
    round.forEach((one, i) => { const to = round[(i + 1) % round.length]; if (sharp) ctx.lineTo(...one); else ctx.quadraticCurveTo(...one, (one[0] + to[0]) / 2, (one[1] + to[1]) / 2); });
    ctx.closePath();
    const lit = ctx.createLinearGradient(n * 0.2, 0, n * 0.8, n);
    [1.12, 0.92, 0.66].forEach((k, i) => lit.addColorStop(i / 2, css(tone(colour, k))));
    ctx.fillStyle = lit;
    ctx.fill();
    ctx.save();
    ctx.clip();
    for (let i = 0; i < 26; i += 1) glow(ctx, roll() * n, roll() * n, n * roll.of(0.02, 0.1), tone(colour, roll() < 0.5 ? 0.55 : 1.3), 0.22);
    ctx.fillStyle = "rgb(0 0 0 / 0.16)"; // the half turned from the light
    ctx.fillRect(n / 2, 0, n / 2, n);
    ctx.restore();
    //: A fine edge the light catches.
    ctx.lineWidth = n * 0.004;
    ctx.strokeStyle = css(tone(colour, 1.45), 0.55);
    ctx.stroke();
    const vein = css(tone(colour, name === "petal" ? 0.86 : 1.35), 0.6);
    const fine = css(tone(colour, name === "petal" ? 0.86 : 1.3), 0.3);
    P.line(ctx, [at(0, -0.17, 1), at(0.01, -0.06, 1), at(0, 0.02, 1), at(0, edge.at(-1)[1] * 0.94, 1)], n * 0.009, vein);
    for (const [from, x, y] of veins) for (const side of [-1, 1]) {
      const bend = [x * 0.55, from + (y - from) * 0.62];
      P.line(ctx, [at(0, from, side), at(...bend, side), at(x, y, side)], n * 0.0045, vein);
      //: And the small ones off each, to both sides of it.
      if (name !== "petal") for (const u of [0.3, 0.55, 0.8]) {
        const [px, py] = [x * u * 0.96, from + (y - from) * u];
        for (const [dx, dy] of [[0.075, 0.015], [0.02, 0.085]]) P.line(ctx, [at(px, py, side), at(px + dx * (1 - u * 0.5), py + dy * (1 - u * 0.5), side)], n * 0.0022, fine);
      }
    }
  }
  //: A crystal: one arm by chance, six times round, and each side of it the same.
  function paintSnow(ctx, n, roll, shade = same) {
    const many = 3 + Math.floor(roll() * 3);
    const twigs = Array.from({ length: many }, (_, i) => [0.24 + 0.6 * (i + roll.of(0.1, 0.8)) / many, roll.of(0.11, 0.3)]);
    const [heart, tip] = [roll.of(0.13, 0.22), roll.of(0.04, 0.08)];
    const [bright, pale] = [shade([226, 238, 255]), shade([170, 196, 236])];
    const r = n * 0.42;
    ctx.save();
    ctx.translate(n / 2, n / 2);
    glow(ctx, 0, 0, n / 2, pale, 0.16);
    const plate = Array.from({ length: 6 }, (_, k) => [Math.sin(k * TAU / 6) * heart * r, -Math.cos(k * TAU / 6) * heart * r]);
    P.shape(ctx, css(pale, 0.22), () => plate.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))));
    P.line(ctx, [...plate, plate[0]], n * 0.006, css(bright, 0.9));
    for (let k = 0; k < 6; k += 1) {
      ctx.rotate(TAU / 6);
      P.line(ctx, [[0, 0], [0, -r]], n * 0.01, css(bright));
      for (const [y, long] of twigs) for (const side of [-1, 1]) {
        const [x, up] = [side * long * r * 0.87, -(y + long * 0.5) * r];
        P.line(ctx, [[0, -y * r], [x, up]], n * 0.006, css(pale));
        P.line(ctx, [[x * 0.55, -y * r + (up + y * r) * 0.55], [x * 0.56, -y * r + (up + y * r) * 0.55 - long * r * 0.32]], n * 0.0035, css(pale, 0.85));
      }
      P.shape(ctx, css(bright), () => [[0, -r - tip * r * 1.4], [tip * r * 0.7, -r], [0, -r + tip * r], [-tip * r * 0.7, -r]].forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))));
    }
    ctx.restore();
  }
  function picture(size, roll, month, shade) {
    const el = document.createElement("canvas");
    const ctx = sized(el, size, size);
    const name = roll.pick(FALLS[month].split(" "));
    if (name === "snow") paintSnow(ctx, size, roll, shade);
    else paintLeaf(ctx, size, name, roll);
    el.className = "screensaver-ember";
    el.dataset.falls = name;
    return el;
  }
  //: Down in a slow swing, tipping into each side as it goes, to lie at the foot, at `x`.
  function fall(roll, w, h, size, x = w * roll.of(0.16, 0.8)) {
    const [swing, turn, way] = [w * roll.of(0.05, 0.1), roll.of(-60, 60), roll() < 0.5 ? 1 : -1];
    const [beats, drift] = [5 + Math.floor(roll() * 3), w * roll.near(0.1)];
    const frames = Array.from({ length: beats * 8 + 1 }, (_, i) => {
      const u = i / (beats * 8);
      const side = Math.sin(u * beats * Math.PI + 0.4) * way;
      const calm = 1 - u ** 6;
      return { transform: `translate(${Math.round(x + drift * (u - 1) + side * swing * calm)}px, ${Math.round(-size + (h - size * 0.1) * u - Math.abs(side) * size * 0.5 * calm)}px) rotate(${(turn + side * 38 * calm + u * way * 70).toFixed(1)}deg)` };
    });
    return { frames, takes: 9000 + beats * 1400 };
  }
  const leafSize = (roll, h, month) => Math.round(h * (FALLS[month] === "petal" ? 0.055 : 0.11) * roll.of(0.85, 1.2));
  //: Three at three depths, each on a way of its own: a large one near, two smaller and dimmer further off. Each comes
  //: down, stays a while and goes out; a minute or so later another is on its way. A soft light lies where they land.
  const DEPTHS = [{ size: 1.7, show: 1, slow: 1, begun: 0.3 }, { size: 1, show: 0.55, slow: 1.3, begun: 0.62 }, { size: 0.65, show: 0.34, slow: 1.7, begun: 0.85 }];
  function leaf(kit) {
    const { view, run } = kit;
    const roll = dice(Date.now() & 0xffffff);
    const pool = Object.assign(document.createElement("div"), { className: "screensaver-pool" });
    pool.style.setProperty("--halo", css(kit.tint(P.saverKit.hourHue(new Date())), 0.13));
    view.append(pool);
    const made = (depth) => {
      const month = new Date().getMonth();
      const el = picture(Math.round(leafSize(roll, Math.min(view.clientHeight, view.clientWidth * 1.2), month) * depth.size), roll, month);
      el.style.opacity = String(depth.show);
      el.classList.toggle("is-far", depth.show < 1);
      return el;
    };
    const lies = (el, frames) => { el.style.transform = frames.at(-1).transform; };
    //: The time and what falls keep out of each other's way: a bright flake over the hour hid it. Of a few throws, the one
    //: that meets the least of the other's whole way down.
    const up = new Map();
    let words = [0, 0, 0, 0];
    const meets = (frames, size, [x, y, w, h]) => frames.filter(({ transform }) => {
      const [left, top] = transform.match(/-?\d+/g).map(Number);
      return left < x + w && left + size > x && top < y + h && top + size > y;
    }).length;
    const best = (thrown, cost) => {
      let [won, least] = [null, Infinity];
      for (let i = 0; i < 24 && least; i += 1) { const one = thrown(); const c = cost(one); if (c < least) [won, least] = [one, c]; }
      return won;
    };
    const wide = (el) => parseFloat(el.style.width);
    const way = (el) => {
      const won = best(() => fall(roll, view.clientWidth, view.clientHeight, wide(el)), ({ frames }) => meets(frames, wide(el), words));
      up.set(el, won.frames);
      return won;
    };
    kit.placed = (dicing, box) => {
      for (const el of up.keys()) if (!el.isConnected) up.delete(el);
      const [w, h] = [box.offsetWidth, box.offsetHeight];
      words = best(() => [(view.clientWidth - w) * dicing.of(0.06, 0.94), (view.clientHeight - h) * dicing.of(0.08, 0.9), w, h],
        (at) => [...up].reduce((sum, [el, frames]) => sum + meets(frames, wide(el), at) * Number(el.style.opacity), 0));
      return words;
    };
    //: `begun`: how far down the first of a start already is, so the screen is not empty while they come.
    const drop = (k, begun = 0) => work(kit, () => {
      const el = made(DEPTHS[k]);
      const { frames, takes } = way(el);
      const all = takes * DEPTHS[k].slow;
      view.append(el);
      if (still()) { el.style.transform = frames[Math.floor(roll.of(0.3, 1) * (frames.length - 1))].transform; run.later(`leaf${k}`, 60000, () => { el.remove(); drop(k)(); }); return; }
      lies(el, frames);
      el.animate(frames, { duration: all, delay: -all * begun, easing: "linear" });
      run.later(`lie${k}`, all * (1 - begun) + 40000, () => { el.style.opacity = "0"; el.animate([{ opacity: DEPTHS[k].show }, { opacity: 0 }], { duration: 4000 }).finished.then(() => el.remove(), () => {}); });
      run.later(`leaf${k}`, all * (1 - begun) + roll.of(46000, 70000), drop(k));
    });
    if (run.quiet) {
      const [across, high] = [view.clientWidth, view.clientHeight];
      for (const [k, x, y] of [[0, 0.3, 0.56], [1, 0.66, 0.34], [2, 0.14, 0.2]]) {
        const el = made(DEPTHS[k]);
        el.style.transform = `translate(${Math.round(across * x * roll.of(0.85, 1.15))}px, ${Math.round(high * y)}px) rotate(${Math.round(roll.of(-50, 50))}deg)`;
        view.append(el);
        up.set(el, [{ transform: el.style.transform }]);
      }
      clock(kit, { small: true });
      return;
    }
    clock(kit, { small: true });
    DEPTHS.forEach((depth, k) => drop(k, depth.begun)());
  }

  // --- city windows ---------------------------------------------------------------
  //: Who is up, by the hour: the share of all windows that are lit.
  const UP = [0.12, 0.07, 0.04, 0.03, 0.03, 0.05, 0.12, 0.2, 0.14, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.12, 0.18, 0.26, 0.32, 0.36, 0.38, 0.36, 0.3, 0.2];
  const LAMPS = [[255, 206, 132], [255, 222, 168], [246, 184, 106], [206, 222, 244]];
  function city(roll, w, h) {
    const quay = h * 0.8;
    const [blocks, panes] = [[], []];
    for (const back of [1, 0]) {
      for (let x = -w * roll.of(0, 0.04); x < w;) {
        const wide = h * roll.of(0.06, 0.15) * (back ? 0.8 : 1);
        const middle = 1 - Math.abs((x + wide / 2) / w - 0.5) * 1.1;
        const tall = h * (back ? roll.of(0.2, 0.5) * middle + 0.12 : roll.of(0.08, 0.3));
        const block = { x, y: quay - tall, w: wide, h: tall, back, roof: Math.floor(roll() * 4), high: roll.of(0.02, 0.06) * h };
        blocks.push(block);
        const [step, floor] = [h * roll.of(0.013, 0.018), h * roll.of(0.019, 0.025)];
        const across = Math.floor((wide - step) / step);
        for (let row = 0; row < Math.floor((tall - floor) / floor); row += 1) for (let i = 0; i < across; i += 1) panes.push({ x: x + (wide - across * step) / 2 + i * step + step * 0.22, y: block.y + floor * (row + 0.6), w: step * 0.56, h: floor * 0.5, back, lamp: roll.pick(LAMPS), on: false, order: blocks.length });
        x += wide * (back ? roll.of(0.9, 1.5) : roll.of(1, 1.25));
      }
    }
    //: What stands behind something else has no window to be seen in.
    const near = blocks.filter((one) => !one.back);
    return { quay, blocks, panes: panes.filter((one) => !one.back || !near.some((b) => one.x + one.w > b.x - 2 && one.x < b.x + b.w + 2 && one.y + one.h > b.y - 2)) };
  }
  //: By night; bg-art-quiet.js has the same town by day.
  const NIGHT = { back: [11, 13, 19], front: [17, 19, 26], quay: [9, 11, 16], off: [[22, 24, 32], [15, 17, 24]], lit: (one) => tone(one.lamp, one.back ? 0.62 : 0.86) };
  function paintCity(ctx, { quay, blocks }, w, h, look = NIGHT) {
    ctx.clearRect(0, 0, w, h);
    for (const b of blocks) {
      ctx.fillStyle = css(b.back ? look.back : look.front);
      ctx.fillRect(b.x, b.y, b.w, b.h);
      if (b.roof === 1) ctx.fillRect(b.x + b.w * 0.25, b.y - b.high * 0.5, b.w * 0.5, b.high * 0.5);
      if (b.roof === 2) ctx.fillRect(b.x + b.w * 0.5 - 1, b.y - b.high, 2, b.high);
      if (b.roof === 3) { ctx.beginPath(); ctx.moveTo(b.x, b.y + 0.5); ctx.lineTo(b.x + b.w * 0.5, b.y - b.high * 0.6); ctx.lineTo(b.x + b.w, b.y + 0.5); ctx.fill(); }
    }
    ctx.fillStyle = css(look.quay);
    ctx.fillRect(0, quay, w, h * 0.006);
  }
  //: One window, and what the river makes of it.
  function pane(ctx, { quay }, one, h, look = NIGHT) {
    const down = quay + h * 0.012 + (quay - one.y) * 0.42;
    ctx.fillStyle = css(one.on ? look.lit(one) : look.off[one.back]);
    ctx.fillRect(one.x, one.y, one.w, one.h);
    ctx.clearRect(one.x - 0.5, down - 0.5, one.w + 1, one.h * 2.2 + 1);
    if (!one.on) return;
    ctx.fillStyle = css(one.lamp, one.back ? 0.1 : 0.16);
    ctx.fillRect(one.x, down, one.w, one.h * 2.2);
  }
  const lights = (town, roll, share) => { for (const one of town.panes) one.on = roll() < share; };
  const upNow = () => { const now = new Date(); const at = now.getHours(); return mix(UP[at], UP[(at + 1) % 24], now.getMinutes() / 60); };
  const CITY_MIN = 12;
  function windows(kit) {
    const { view, run } = kit;
    const [w, h] = [view.clientWidth || 1, view.clientHeight || 1];
    const el = canvas(kit, "back");
    el.classList.add("screensaver-fades");
    const ctx = sized(el, w, h);
    const roll = dice(Date.now() & 0xffffff);
    let [town, lit, count] = [null, 0, 0];
    kit.fading = () => (count % CITY_MIN === 0 ? [el] : []);
    const whole = () => {
      town = city(roll, w, h);
      lights(town, roll, upNow());
      lit = town.panes.filter((one) => one.on).length;
      paintCity(ctx, town, w, h);
      for (const one of town.panes) pane(ctx, town, one, h);
    };
    const step = work(kit, () => {
      const want = lit < town.panes.length * upNow() ? roll() < 0.75 : roll() < 0.25;
      const some = Array.from({ length: 12 }, () => roll.pick(town.panes)).find((one) => one.on !== want);
      if (!some) return;
      some.on = want;
      lit += want ? 1 : -1;
      pane(ctx, town, some, h);
    });
    const each = () => {
      step();
      run.later("window", 1000 + roll() * 2200, each);
    };
    //: In the sky, over the lowest roofs of a few places tried: a tower had stood behind the date.
    kit.placed = (more, box) => {
      const [bw, bh] = [box.offsetWidth, box.offsetHeight];
      const under = (x) => Math.min(...town.blocks.filter((b) => b.x < x + bw && b.x + b.w > x).map((b) => b.y - b.high));
      const spots = Array.from({ length: 8 }, () => (w - bw) * more.of(0.05, 0.95)).map((x) => [x, under(x) - bh - h * 0.015]);
      const [x, low] = spots.find(([, room]) => room > h * 0.03) || spots.reduce((a, b) => (b[1] > a[1] ? b : a));
      return [x, Math.max(0, Math.min(low, h * more.of(0.03, 0.16)))];
    };
    clock(kit, { small: true, onminute: () => { if (count % CITY_MIN === 0) whole(); count += 1; } });
    if (!run.quiet) run.later("window", 1500, each);
  }

  // --- the setting's small pictures -----------------------------------------------
  const inBox = (ctx, x, y, draw) => { ctx.save(); ctx.translate(x, y); draw(); ctx.restore(); };
  const small = {
    turning: (ctx, w, h) => heavens(ctx, sky(w, h, 3, [w * 0.46, h * 0.5]), "The Plough", PALE, 0.6),
    moon: (ctx, w, h) => { const el = document.createElement("canvas"); const n = h * 0.9; paintMoon(sized(el, n, n), n, 0.36); ctx.drawImage(el, w * 0.44, h * 0.04, n, n); },
    faces: (ctx, w, h) => inBox(ctx, w * 0.24, h * 0.1, () => FACES.hands(ctx, h * 0.8, new Date(2026, 0, 1, 10, 9), PALE)),
    leaf: (ctx, w, h) => { ctx.save(); ctx.translate(w * 0.56, h * 0.5); ctx.rotate(0.6); ctx.translate(-h * 0.28, -h * 0.28); paintLeaf(ctx, h * 0.56, "maple", dice(5)); ctx.restore(); },
    windows: (ctx, w, h) => { const roll = dice(11); const town = city(roll, w * 2, h * 2); lights(town, roll, 0.3); ctx.save(); ctx.scale(0.5, 0.5); paintCity(ctx, town, w * 2, h * 2); for (const one of town.panes) pane(ctx, town, one, h * 2); ctx.restore(); },
    year: (ctx, w, h) => inBox(ctx, w / 2 - h * 0.46, h * 0.04, () => yearRing(ctx, h * 0.92, new Date(2026, 7, 21), PALE)),
  };
  Object.assign(P.savers, { turning, moon, faces, leaf, windows, year });
  Object.assign(P.savers.small, small);
  P.quietSums = { moonAge, moonNext, moonName, starHour, wordsAt, LETTERS };
  P.quietArt = { FACES, FIGURES, city, fall, heavens, leafSize, lights, paintCity, pane, picture, sized, sky, upNow, yearRing };
})();
