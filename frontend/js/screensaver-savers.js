// screensaver-savers.js: the battery savers (L-general-4650): a clock, one line, a postcard, an ember. The screen is black
// but for the one thing on it (six more are in screensaver-quiet.js), which moves each minute so that nothing is held in one place; at most one small thing is
// drawn a second, there is no WebGL and no frame loop, and a hidden window does nothing at all.
(() => {
  const P = screensaverPaint;
  const { dice, cloth, css, disc, glow } = P;
  const still = () => AvatarKit.nameMarkMotionStill();
  const PALE = [186, 184, 176];
  const span = (name) => Object.assign(document.createElement("span"), { className: `screensaver-${name}` });

  //: Every drawing goes through here, so what a saver costs can be counted.
  const work = (kit, fn) => (...given) => {
    const began = performance.now();
    fn(...given);
    kit.pace.frames += 1;
    kit.pace.ms += performance.now() - began;
  };
  const toMinute = () => 60000 - (Date.now() % 60000) + 20;
  const FADE_MS = 1400; // `.screensaver-saver`'s own transition (screensaver-lazy.css), and a moment of dark
  //: Out, changed in the dark, and in again: nothing in a saver jumps (the owner, 2026-12-23: "can it have fade in
  //: transitions"). The fades are the compositor's; a still picture and reduced motion change at once.
  function swap({ run }, parts, change) {
    if (run.quiet || still()) return void change();
    for (const el of parts) el.style.opacity = "0";
    run.later("fade", FADE_MS, () => {
      change();
      for (const el of parts) el.style.opacity = "";
    });
  }
  //: The time and the mark, somewhere else each minute. `small` is the one beside another saver, `mark` how much of the
  //: height a mark takes that is the saver itself: it settles again wherever it is put.
  function clock(kit, { small = false, mark = 0, onminute } = {}) {
    const { view, rec, run } = kit;
    const timed = !small || rec.time;
    const marked = mark || rec.logo;
    const shown = timed || marked;
    const box = document.createElement("div");
    box.className = `screensaver-saver${small ? " is-small" : ""}`;
    const [time, date] = [span("hours"), span("date")];
    if (timed) box.append(time, date);
    if (marked && !mark) box.prepend(P.mark(kit, small ? 0.05 : 0.09, false));
    box.style.color = css(kit.tint(PALE));
    if (shown) view.append(box);
    const roll = dice(Date.now() & 0xffffff);
    const minute = work(kit, () => {
      const now = new Date();
      time.textContent = now.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() });
      date.textContent = now.toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" });
      if (mark) {
        box.querySelector(".screensaver-mark")?.remove();
        box.prepend(P.mark(kit, mark));
      }
      const [w, h] = [view.clientWidth, view.clientHeight];
      const [free, tall] = [Math.max(0, w - box.offsetWidth), Math.max(0, h - box.offsetHeight)];
      const [x, y] = kit.placed?.(roll, box) || [free * roll.of(0.06, 0.94), tall * roll.of(0.08, 0.9)];
      box.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
    });
    const turn = () => {
      onminute?.(roll);
      if (shown) minute();
    };
    const each = () => {
      swap(kit, [box, ...(kit.fading?.() || [])], turn);
      run.later("clock", toMinute(), each);
    };
    turn();
    run.later("clock", toMinute(), each);
    return { box, minute };
  }
  function canvas(kit, name) {
    const el = Object.assign(document.createElement("canvas"), { className: `screensaver-${name}` });
    kit.view.append(el);
    return el;
  }

  //: A line that is always being drawn at one end and taken away at the other. The path is three slow turns that never
  //: come back to where they were together, so it is nowhere twice and holds no pixel for more than its own length.
  const TAIL = 300;
  const path = (n, seed) => [0.5 + 0.3 * Math.sin(n * 0.0212 + seed) + 0.15 * Math.sin(n * 0.0497 + seed * 2.3), 0.5 + 0.27 * Math.sin(n * 0.0171 + seed * 1.7) + 0.16 * Math.cos(n * 0.0413 + seed)];
  const ROOM = 0.3; // of the height, the time's own: the line never goes through it
  function line(kit) {
    const { view, run } = kit;
    const el = canvas(kit, "back");
    const [w, h] = [view.clientWidth || 1, view.clientHeight || 1];
    const share = Math.min(1.5, window.devicePixelRatio || 1);
    [el.width, el.height] = [Math.round(w * share), Math.round(h * share)];
    const ctx = el.getContext("2d", { alpha: false });
    ctx.lineCap = "round";
    const seed = (Date.now() % 100000) / 700;
    const ink = kit.tint([214, 196, 160]);
    const wide = Math.max(1.2, h * 0.0026) * share;
    const below = seed % 2 < 1; // the line under the time, or over it
    const own = kit.rec.time || kit.rec.logo ? ROOM : 0;
    const at = (i) => path(i, seed).map((v, k) => (k ? (v * (1 - own) + (below ? own : 0)) * el.height : v * el.width));
    const stroke = (i, colour, thick) => {
      ctx.beginPath();
      ctx.moveTo(...at(i - 1));
      ctx.quadraticCurveTo(...at(i - 0.5).map((v, k) => 2 * v - (at(i - 1)[k] + at(i)[k]) / 2), ...at(i));
      ctx.lineWidth = thick;
      ctx.strokeStyle = colour;
      ctx.stroke();
    };
    let n = TAIL;
    //: Taking the oldest away nicks what crosses it, so the few that cross are put back.
    const step = work(kit, () => {
      const old = n - TAIL;
      stroke(old + 1, "#000", wide * 3.4);
      const [ox, oy] = at(old + 0.5);
      const reach = Math.hypot(at(old)[0] - at(old + 1)[0], at(old)[1] - at(old + 1)[1]) + wide * 5;
      for (let i = old + 3; i < n; i += 1) if (Math.hypot(at(i)[0] - ox, at(i)[1] - oy) < reach) stroke(i, css(ink), wide);
      n += 1;
      stroke(n, css(ink), wide);
    });
    const whole = () => {
      ctx.fillStyle = "#000";
      ctx.fillRect(0, 0, el.width, el.height);
      for (let i = n - TAIL + 1; i <= n; i += 1) stroke(i, css(ink), wide);
    };
    whole();
    const each = () => {
      if (run.quiet) return;
      step();
      run.later("line", 1000, each);
    };
    if (!run.quiet) run.later("line", 1000, each);
    //: In its own part of the screen, somewhere else in it each minute.
    kit.placed = (dicing, box) => {
      const [free, tall] = [w - box.offsetWidth, Math.max(0, h * (own - 0.05) - box.offsetHeight)];
      return [free * dicing.of(0.05, 0.95), (below ? 0.02 : 1 - own + 0.05) * h + tall * dicing.of(0.1, 0.95)];
    };
    clock(kit, { small: true, onminute: () => { if (run.quiet) { n += 60; whole(); } } });
  }

  // --- the dark room: a fire nearly out, and what it still lights ----------------
  //: Everything is measured from the middle of the hearth, where it meets the floor, in hundredths of the screen's height
  //: (`u`). It is painted in its own colours, then all of it at once is given the fire's light, which falls off with the way.
  const ROOM_MIN = 5; // the dark room is set out afresh; its time moves each minute as in the rest
  const EMBER = [255, 150, 62];
  const rectOf = (on, u) => (x, y, w, h, colour, alpha = 1) => { on.fillStyle = css(colour, alpha); on.fillRect(x * u, y * u, w * u, h * u); };
  const shape = (on, u, points, colour) => {
    on.beginPath();
    for (const [x, y, cx, cy] of points) if (cx === undefined) on.lineTo(x * u, y * u); else on.quadraticCurveTo(cx * u, cy * u, x * u, y * u);
    on.closePath();
    if (colour) { on.fillStyle = css(colour); on.fill(); }
  };
  function walls(on, u, roll, [left, right, foot]) {
    const put = rectOf(on, u);
    put(left, -110, right - left, 110, [92, 84, 78]);
    for (let x = Math.floor(left / 5) * 5; x < right; x += 5) put(x, -110, 2.2, 86, [104, 92, 82], 0.5); // the paper's stripe
    put(left, -24, right - left, 24, [84, 60, 44]);
    for (let x = Math.floor(left / 13) * 13; x < right; x += 13) {
      put(x + 1.6, -20, 9.8, 15, [62, 43, 32]);
      put(x + 2.2, -19.4, 8.6, 13.8, [92, 66, 48]);
    }
    put(left, -25.4, right - left, 1.8, [128, 92, 64]);
    put(left, -2.4, right - left, 2.4, [112, 80, 56]);
    put(left, 0, right - left, foot, [104, 68, 44]);
    //: Boards, coming towards whoever sits here.
    for (let i = -40; i < 40; i += 1) {
      const [a, b] = [i * 7, (i + 1) * 7];
      shape(on, u, [[a, 0], [b, 0], [b * 2.2, foot], [a * 2.2, foot]], [96 + roll.near(16), 62 + roll.near(10), 40 + roll.near(7)]);
      on.strokeStyle = css([30, 18, 12], 0.8);
      on.lineWidth = u * 0.16;
      on.stroke();
    }
  }
  function hearth(on, u, roll) {
    const put = rectOf(on, u);
    put(-31, -110, 62, 110, [118, 108, 98]);
    for (let y = 0, row = 0; y < 110; y += 6.4, row += 1) {
      for (let x = -31 - (row % 2) * 5; x < 31; x += 10.4) {
        const from = Math.max(-31, x);
        const shade = roll.near(13);
        put(from + 0.2, -y - 6.2, Math.min(31, x + 10.4) - from - 0.4, 6, [134 + shade, 122 + shade, 110 + shade]);
      }
    }
    for (const side of [-1, 1]) {
      put(side * 20.5 - 4, -40, 8, 40, [150, 138, 124]);
      put(side * 20.5 - 2.6, -36, 5.2, 32, [126, 115, 103]);
      put(side * 20.5 - 4.8, -3.4, 9.6, 3.4, [158, 146, 132]);
      put(side * 20.5 - 4.8, -41.5, 9.6, 2.4, [160, 148, 134]);
    }
    //: The mouth: an arch of brick, black with old fires, and lit from below.
    const mouth = [[-15.5, 0], [-15.5, -22], [0, -31, -14.5, -31], [15.5, -22, 14.5, -31], [15.5, 0]];
    shape(on, u, [[-18, 0], [-18, -23], [0, -34, -17, -34], [18, -23, 17, -34], [18, 0]], [120, 74, 56]);
    shape(on, u, mouth, [26, 17, 14]);
    on.save();
    shape(on, u, mouth);
    on.clip();
    for (let y = 0, row = 0; y < 32; y += 2.6, row += 1) for (let x = -16 - (row % 2) * 3; x < 16; x += 6) put(x + 0.2, -y - 2.4, 5.6, 2.2, [74 - y * 1.5 + roll.near(9), 44 - y + roll.near(5), 34 - y * 0.8]);
    on.restore();
    put(-29, 0, 58, 2.6, [150, 140, 128]);
    put(-29, 2.6, 58, 1.8, [92, 84, 76]);
    put(-29, -47, 58, 3.6, [156, 102, 64]);
    put(-27.5, -43.4, 55, 1.6, [112, 72, 46]);
    put(-29, -47, 58, 0.7, [190, 132, 86]);
  }
  function mantel(on, u) {
    const put = rectOf(on, u);
    shape(on, u, [[-5, -47], [-5, -54], [0, -60, -5, -60], [5, -54, 5, -60], [5, -47]], [104, 62, 40]);
    disc(on, 0, -53.6 * u, 3.2 * u, css([206, 196, 172]));
    on.strokeStyle = css([40, 30, 24]);
    on.lineWidth = u * 0.36;
    on.beginPath();
    on.moveTo(1.5 * u, -54.6 * u);
    on.lineTo(0, -53.6 * u);
    on.lineTo(-0.4 * u, -56 * u);
    on.stroke();
    for (const x of [-22, -17.5]) {
      put(x - 1.6, -48, 3.2, 1, [170, 132, 72]);
      put(x - 0.4, -53, 0.8, 5, [186, 146, 82]);
      put(x - 0.7, -59 + (x > -20 ? 2 : 0), 1.4, 6 - (x > -20 ? 2 : 0), [208, 198, 176]);
    }
    [[13, 7, [126, 52, 44]], [14.8, 8.2, [58, 82, 74]], [16.8, 6.6, [150, 116, 66]], [18.4, 7.6, [66, 66, 98]]].forEach(([x, high, colour]) => put(x, -47 - high, 1.5, high, colour));
    put(-13, -84, 26, 18, [138, 94, 56]);
    put(-11.6, -82.6, 23.2, 15.2, [92, 104, 108]);
    shape(on, u, [[-11.6, -72], [-5, -77], [0, -73], [6, -79], [11.6, -73], [11.6, -67.4], [-11.6, -67.4]], [58, 66, 62]);
  }
  //: A chair pulled up to it, and somebody asleep on the rug.
  function company(on, u, side) {
    const ring = (rx, ry, colour) => { on.beginPath(); on.ellipse(0, 15 * u, rx * u, ry * u, 0, 0, P.TAU); on.fillStyle = css(colour); on.fill(); };
    ring(40, 6.6, [120, 52, 44]);
    ring(35, 5.6, [168, 144, 108]);
    ring(32, 5.1, [70, 78, 92]);
    ring(20, 3.1, [140, 66, 52]);
    on.save();
    on.scale(side, 1);
    shape(on, u, [[31, 13], [31, -3], [35, -7, 31, -7], [38, -7], [40, -28], [46, -34, 40, -34], [57, -33, 52, -36], [62, -24, 63, -32], [60, 13]], [116, 66, 50]);
    shape(on, u, [[31, 1], [31, -3], [35, -7, 31, -7], [50, -6], [50, 1]], [142, 84, 62]);
    shape(on, u, [[38, -7], [40, -28], [46, -34, 40, -34], [45, -26, 43, -31], [44, -7]], [158, 94, 68]);
    for (const x of [32.5, 57]) shape(on, u, [[x, 13], [x + 2.4, 13], [x + 1.8, 17.5], [x + 0.8, 17.5]], [64, 40, 28]);
    on.restore();
    const [cx, cy] = [-side * 13, 13.2];
    const fur = [112, 92, 80];
    on.fillStyle = css(fur);
    on.beginPath();
    on.ellipse(cx * u, cy * u, 6.4 * u, 3 * u, 0, 0, P.TAU);
    on.ellipse((cx + side * 4.6) * u, (cy - 0.1) * u, 2.5 * u, 2.1 * u, 0, 0, P.TAU);
    on.fill();
    for (const at of [3.1, 5.2]) shape(on, u, [[cx + side * at, cy - 1.4], [cx + side * (at + 0.5), cy - 3.6], [cx + side * (at + 1.6), cy - 1.5]], fur);
    on.strokeStyle = css([134, 110, 96]);
    on.lineWidth = u * 1.3;
    on.lineCap = "round";
    on.beginPath();
    on.moveTo((cx - side * 5.6) * u, (cy + 1) * u);
    on.quadraticCurveTo(cx * u, (cy + 4) * u, (cx + side * 3.6) * u, (cy + 1.6) * u);
    on.stroke();
  }
  //: The one other light: a window a long way from the fire, and what of the moon comes through it.
  function moonlit(on, u, x, roll) {
    const put = rectOf(on, u);
    put(x - 13, -76, 26, 44, [7, 8, 12]);
    for (const [dx, dy] of [[-11.6, -74.6], [0.6, -74.6], [-11.6, -53.4], [0.6, -53.4]]) {
      const sky = on.createLinearGradient(0, -76 * u, 0, -32 * u);
      sky.addColorStop(0, css([13, 18, 34]));
      sky.addColorStop(1, css([27, 34, 54]));
      on.fillStyle = sky;
      on.fillRect((x + dx) * u, dy * u, 11 * u, 20.2 * u);
      for (let i = 0; i < 4; i += 1) disc(on, (x + dx + roll.of(1, 10)) * u, (dy + roll.of(1, 13)) * u, u * 0.1, css([170, 180, 210], roll.of(0.3, 0.8)));
    }
    glow(on, (x + 6) * u, -64 * u, 9 * u, [120, 136, 176], 0.28);
    disc(on, (x + 6) * u, -64 * u, 1.7 * u, css([176, 184, 206]));
    on.fillStyle = css([96, 116, 166], 0.07);
    for (const at of [0, 1]) {
      shape(on, u, [[x - 11 + at * 12, 3], [x + at * 12, 3], [x - 6 + at * 14, 14], [x - 19 + at * 14, 14]]);
      on.fill();
    }
  }
  function room(on, w, h, u, at, side) {
    const roll = dice(41);
    const [x0, y0] = at;
    on.fillStyle = "#000";
    on.fillRect(0, 0, w, h);
    on.save();
    on.translate(x0, y0);
    walls(on, u, roll, [-x0 / u, (w - x0) / u, (h - y0) / u]);
    hearth(on, u, roll);
    mantel(on, u);
    company(on, u, side);
    const light = on.createRadialGradient(0, -3 * u, 0, 0, -3 * u, 112 * u);
    for (const [far, colour] of [[0, [255, 164, 88]], [0.12, [222, 116, 56]], [0.28, [124, 56, 28]], [0.5, [54, 25, 16]], [0.8, [20, 11, 10]], [1, [11, 8, 9]]]) light.addColorStop(far, css(colour));
    on.globalCompositeOperation = "multiply";
    on.fillStyle = light;
    on.fillRect(-x0, -y0, w, h);
    on.globalCompositeOperation = "source-over";
    moonlit(on, u, side * 88, roll);
    on.globalCompositeOperation = "lighter";
    glow(on, 0, -3 * u, 26 * u, [255, 96, 28], 0.3);
    on.restore();
  }
  //: What is in the grate, twice: gone cold, and burning. The two are put over each other by how warm it is just now.
  const [GRATE_W, GRATE_H] = [30, 15];
  function coals(roll) {
    const bed = Array.from({ length: 74 }, () => {
      const x = roll.near(12);
      return { x, y: -0.8 - roll() * 4.6 * (1 - (x / 12.6) ** 2), r: roll.of(0.6, 1.35), turn: roll() * 3, heat: roll.of(0.35, 1) };
    });
    bed.sort((a, b) => a.y - b.y);
    return bed;
  }
  function embers(on, u, bed, roll, hot) {
    on.save();
    on.translate(GRATE_W / 2 * u, (GRATE_H - 1.4) * u);
    if (hot) glow(on, 0, -2.4 * u, 14 * u, [255, 84, 20], 0.5);
    for (const { x, y, r, turn, heat } of bed) {
      on.beginPath();
      on.ellipse(x * u, y * u, r * u, r * 0.72 * u, turn, 0, P.TAU);
      const lit = on.createRadialGradient(x * u, (y + 0.3) * u, 0, x * u, y * u, r * u);
      const [core, rim] = hot ? [[255, 150 + 80 * heat, 50 + 70 * heat], [190 * heat + 30, 44 * heat + 8, 8]] : [[52, 34, 28], [20, 13, 11]];
      lit.addColorStop(0, css(core));
      lit.addColorStop(1, css(rim));
      on.fillStyle = lit;
      on.fill();
    }
    //: Two logs burnt through: bark in scales, and the fire in the cracks between them.
    for (const [x, y, long, lean] of [[-3.4, -5.6, 15, -0.1], [3.2, -7.6, 13, 0.15]]) {
      on.save();
      on.translate(x * u, y * u);
      on.rotate(lean);
      on.beginPath();
      on.roundRect(-long / 2 * u, -1.5 * u, long * u, 3 * u, 1.4 * u);
      on.fillStyle = hot ? css([236, 98, 30]) : css([34, 22, 18]);
      on.fill();
      on.clip();
      for (let at = -long / 2; at < long / 2; at += 1.5) for (let row = 0; row < 3; row += 1) {
        on.beginPath();
        on.roundRect((at + (row % 2) * 0.6 + 0.1) * u, (-1.5 + row + 0.1) * u, (1.34 + roll.near(0.12)) * u, (0.84 - row * 0.05) * u, 0.24 * u);
        on.fillStyle = css(row === 0 ? [86, 78, 74] : [36 + (hot ? 34 * row : 0), 20 + (hot ? 6 * row : 0), 16]);
        on.fill();
      }
      on.restore();
    }
    on.fillStyle = css([10, 8, 8]);
    for (let x = -12; x <= 12; x += 4) on.fillRect((x - 0.24) * u, -3.4 * u, 0.48 * u, 4.2 * u);
    on.fillRect(-13.4 * u, -0.6 * u, 26.8 * u, 0.7 * u);
    on.fillRect(-13.4 * u, -3.6 * u, 26.8 * u, 0.4 * u);
    on.restore();
  }
  const grates = (u) => {
    const bed = coals(dice(19));
    return [false, true].map((hot) => {
      const one = cloth(GRATE_W * u, GRATE_H * u);
      embers(one.ctx, u, bed, dice(23), hot);
      return one.canvas;
    });
  };

  //: The room is painted once, and again a little to the side each minute; the grate, a step each second: it breathes about
  //: once in ten, one end and then the other, and the light on the room goes with it. Now and then a spark goes up.
  function dim(kit) {
    const { view, run } = kit;
    const [back, fire] = [canvas(kit, "back"), canvas(kit, "ember")];
    const all = Object.assign(document.createElement("div"), { className: "screensaver-fades" });
    view.append(all);
    all.append(back, fire);
    let count = 0;
    kit.fading = () => (count % ROOM_MIN === 0 ? [all] : []);
    const [w, h] = [view.clientWidth || 1, view.clientHeight || 1];
    const u = Math.min(h / 100, w / 72);
    const side = Date.now() % 2 ? 1 : -1; // which way the chair, the window and the time are from the fire
    const wide = w > 120 * u;
    [back.width, back.height] = [w, h];
    const [cold, hot] = grates(u);
    [fire.width, fire.height] = [cold.width, Math.round(cold.height * 1.8)];
    [fire.style.width, fire.style.height] = [`${fire.width}px`, `${fire.height}px`];
    const [ground, on] = [back.getContext("2d", { alpha: false }), fire.getContext("2d")];
    const foot = fire.height - cold.height;
    let beat = 0;
    const step = work(kit, () => {
      const breath = still() ? 0.7 : 0.62 + 0.22 * Math.sin(beat * 0.62) + 0.1 * Math.sin(beat * 0.23 + 1);
      on.clearRect(0, 0, fire.width, fire.height);
      on.drawImage(cold, 0, foot);
      const band = fire.width / 12;
      for (let i = 0; i < 12; i += 1) {
        on.globalAlpha = still() ? breath : Math.min(1, Math.max(0.2, breath + 0.16 * Math.sin(beat * 0.5 - i * 0.7)));
        on.drawImage(hot, i * band, 0, band, cold.height, i * band, foot, band, cold.height);
      }
      on.globalAlpha = 1;
      const rise = beat % 19 - 14;
      if (rise > 0 && !still()) disc(on, fire.width * (0.42 + (beat % 3) * 0.08) + rise * u * 0.7, foot + (3 - rise * 2.6) * u, u * 0.16, css(EMBER, 1 - rise * 0.18));
      back.style.opacity = (0.8 + 0.2 * breath).toFixed(3);
      beat += 1;
    });
    const each = () => {
      step();
      if (!run.quiet) run.later("ember", 1000, each);
    };
    clock(kit, { small: true, onminute: (dicing) => {
      count += 1;
      if (count % ROOM_MIN !== 1) return;
      const at = [Math.round(w * (wide ? 0.5 - side * 0.17 : 0.5) + u * dicing.near(2)), Math.round(h * 0.79 + u * dicing.near(1))];
      room(ground, w, h, u, at, side);
      fire.style.transform = `translate(${Math.round(at[0] - fire.width / 2)}px, ${Math.round(at[1] - fire.height + u)}px)`;
      //: The time keeps to the dark wall over the chair, or over the mantel where there is no other.
      kit.placed = (more, box) => (wide
        ? [at[0] + side * 52 * u - box.offsetWidth / 2 + more.near(4) * u, h * more.of(0.08, 0.26)]
        : [(w - box.offsetWidth) * more.of(0.1, 0.9), Math.max(0, at[1] - 90 * u - box.offsetHeight) * more.of(0.3, 0.9)]);
    } });
    each();
  }

  //: A picture from one of the places, the whole of the screen, drawn once and left; another every five minutes, under the
  //: one that is up until it is whole. (On four fifths of it, on black, it looked unfinished: the owner, 2026-12-23.)
  const EVERY_MIN = 5;
  async function postcard(kit) {
    const { view, rec, run } = kit;
    const places = screensaverScenes.filter((scene) => scene.group === "full").map((scene) => scene.id);
    const roll = dice(Date.now() & 0xffffff);
    let [now, last, count] = [null, "", 0];
    kit.gone = () => now?.stop();
    kit.woke = (on) => now?.wake(on);
    async function next() {
      last = roll.pick(places.filter((id) => id !== last));
      await screensaverDo("fetch", last);
      if (!run.on) return;
      const began = performance.now();
      const [was, old] = [now, view.querySelector(".screensaver-frame")];
      const card = document.createElement("div");
      card.className = "screensaver-frame";
      view.prepend(card);
      now = screensaverScene(card, { ...rec, scene: last, time: rec.time, moves: "usual" }, { quiet: true, small: run.small, preview: run.preview });
      screensaverScene.now = kit;
      await now.ready;
      if (old) {
        delete old.dataset.ready;
        await new Promise((go) => setTimeout(go, parseFloat(getComputedStyle(old.firstElementChild).transitionDuration) * 1000));
        was.stop();
        old.remove();
      }
      kit.pace.frames += 1;
      kit.pace.ms += performance.now() - began;
    }
    const minute = () => {
      count += 1;
      if (count % EVERY_MIN === 0) next();
      run.later("clock", toMinute(), minute);
    };
    await next();
    run.later("clock", toMinute(), minute);
  }

  //: What each looks like in the setting's grid: a drawing, so nothing has to run for it.
  const small = {
    clock(ctx, w, h) {
      ctx.fillStyle = css(PALE);
      ctx.font = `300 ${Math.round(h * 0.34)}px system-ui, sans-serif`;
      ctx.textAlign = "center";
      ctx.fillText(new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() }), w * 0.46, h * 0.6, w * 0.84);
    },
    line(ctx, w, h) {
      ctx.beginPath();
      for (let i = 0; i < TAIL; i += 1) { const [x, y] = path(i, 40); ctx.lineTo(x * w, y * h); }
      ctx.lineWidth = Math.max(1, h * 0.012);
      ctx.strokeStyle = css([214, 196, 160]);
      ctx.stroke();
    },
    dim(ctx, w, h) {
      const u = h / 82;
      const at = [w * 0.42, h * 0.8];
      room(ctx, w, h, u, at, 1);
      ctx.drawImage(grates(u)[1], at[0] - GRATE_W / 2 * u, at[1] - (GRATE_H - 1) * u);
    },
    logo(ctx, w, h) {
      const at = new Image();
      at.onload = () => ctx.drawImage(at, w * 0.36, h * 0.26, h * 0.48, h * 0.48);
      at.src = "/favicon.svg";
    },
    //: The picture of the first place, as a card; the setting hands it over.
    still(ctx, w, h, card) {
      if (card) ctx.drawImage(card, w * 0.28, h * 0.12, w * 0.6, h * 0.6);
    },
  };
  screensaverPaint.saverKit = { PALE, canvas, clock, still, work };
  screensaverPaint.savers = {
    small, line, dim,
    logo: (kit) => void clock(kit, { small: true, mark: 0.2 }),
    clock: (kit) => void clock(kit),
    still: postcard,
  };
})();
