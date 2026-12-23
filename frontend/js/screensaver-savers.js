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
    const each = () => {
      onminute?.(roll);
      if (shown) minute();
      run.later("clock", toMinute(), each);
    };
    each();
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

  //: What is left of a fire: a heap of broken coals, back row first, each with its edges, its cracks and its ash.
  function coals(roll) {
    return Array.from({ length: 13 }, (_, i) => {
      const row = i < 6 ? 0 : i < 10 ? 1 : 2;
      const [many, at] = [[6, 4, 3][row], [i, i - 6, i - 10][row]];
      const sides = 6 + Math.floor(roll() * 3);
      const turned = roll() * P.TAU;
      return {
        x: 0.5 + ((at + 0.5) / many - 0.5) * [0.62, 0.42, 0.3][row] + roll.near(0.02), y: 0.6 + [0.02, 0.09, 0.15][row] - (row ? 0 : 0.06 * (1 - Math.abs(at - 2.5) / 2.5)) + roll.near(0.012), beat: roll() * 9,
        edge: Array.from({ length: sides }, (__, k) => { const [a, out] = [turned + k / sides * P.TAU, roll.of(0.75, 1.12) * [0.075, 0.07, 0.062][row]]; return [Math.cos(a) * out * 1.18, Math.sin(a) * out * 0.82]; }),
        crack: [roll.of(-0.3, 0.3), roll.of(-0.3, 0.3)],
      };
    });
  }
  function embers(on, size, lumps, heatOf) {
    const s = (v) => v * size;
    for (const { x, y, edge, beat, crack } of lumps) {
      const heat = Math.min(1.2, heatOf(beat));
      const path = (k) => { on.beginPath(); edge.forEach(([ex, ey]) => on.lineTo(s(x + ex * k), s(y + ey * k))); on.closePath(); };
      glow(on, s(x), s(y + 0.03), s(0.12), [255, 110, 34], 0.3 * heat);
      path(1);
      on.fillStyle = css([30 + 34 * heat, 14 + 8 * heat, 11]);
      on.fill();
      //: Each face by how it is turned: the ones that look down are lit by the coals under them.
      edge.forEach(([ax, ay], k) => {
        const [bx, by] = edge[(k + 1) % edge.length];
        const down = Math.max(0, (ay + by) / 2 / 0.06);
        on.beginPath();
        on.moveTo(s(x + ax), s(y + ay));
        on.lineTo(s(x + bx), s(y + by));
        on.lineTo(s(x + bx * 0.5 + crack[0] * 0.02), s(y + by * 0.5));
        on.lineTo(s(x + ax * 0.5 + crack[0] * 0.02), s(y + ay * 0.5));
        on.fillStyle = css([44 + 150 * heat * down, 20 + 46 * heat * down, 14 + 8 * down], 0.9);
        on.fill();
      });
      on.strokeStyle = css([255, 132 + 40 * heat, 58], Math.min(1, 0.3 + 0.6 * heat));
      on.lineWidth = Math.max(0.8, s(0.0055) * (0.5 + heat * 0.5));
      on.lineJoin = "round";
      on.beginPath();
      on.moveTo(s(x + edge[0][0] * 0.94), s(y + edge[0][1] * 0.94));
      on.lineTo(s(x + crack[0] * 0.05), s(y + crack[1] * 0.04));
      on.lineTo(s(x + edge[3][0] * 0.94), s(y + edge[3][1] * 0.94));
      on.moveTo(s(x + crack[0] * 0.05), s(y + crack[1] * 0.04));
      on.lineTo(s(x + edge[5][0] * 0.7), s(y + edge[5][1] * 0.7));
      on.stroke();
      //: Ash where nothing has fallen on it.
      path(0.42);
      on.fillStyle = css([112, 104, 100], 0.2);
      on.fill();
    }
  }

  //: The heap, breathing about once in five seconds, a step each second; now and then a spark.
  function dim(kit) {
    const { view, run } = kit;
    const el = canvas(kit, "ember");
    const size = Math.round((view.clientHeight || 600) * 0.26);
    const at = cloth(size, size, 1);
    const roll = dice(Date.now() & 0xffff);
    const lumps = coals(roll);
    [el.width, el.height] = [size, size];
    [el.style.width, el.style.height] = [`${size}px`, `${size}px`];
    const ctx = el.getContext("2d");
    let beat = 0;
    const step = work(kit, () => {
      const { ctx: on } = at;
      on.clearRect(0, 0, size, size);
      const breath = still() ? 0.6 : 0.55 + 0.3 * Math.sin(beat * 1.25) + 0.15 * Math.sin(beat * 0.37);
      glow(on, size / 2, size / 2, size * 0.48, [120, 34, 10], 0.24 + 0.2 * breath);
      embers(on, size, lumps, (p) => Math.max(0, breath + 0.4 * Math.sin(beat * 0.6 + p)));
      if (beat % 23 > 20) disc(on, size * (0.5 + 0.02 * (beat % 23)) - size * 0.4, size * (0.4 - 0.05 * (beat % 23 - 20)), 1.6, "rgb(255,170,90)");
      ctx.clearRect(0, 0, size, size);
      ctx.drawImage(at.canvas, 0, 0, size, size);
      beat += 1;
    });
    const each = () => {
      step();
      if (!run.quiet) run.later("ember", 1000, each);
    };
    clock(kit, { small: true, onminute: (dicing) => {
      const [x, y] = [(view.clientWidth - size) * dicing.of(0.1, 0.9), (view.clientHeight - size) * dicing.of(0.3, 0.95)];
      el.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
      kit.placed = (more, box) => [(view.clientWidth - box.offsetWidth) * more.of(0.1, 0.9), Math.max(0, y - box.offsetHeight) * more.of(0.1, 0.7)];
    } });
    each();
  }

  //: A picture from one of the places, drawn once and left, on black; another, somewhere else, every five minutes.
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
      now?.stop();
      view.querySelector(".screensaver-frame")?.remove();
      const card = document.createElement("div");
      card.className = "screensaver-frame";
      view.prepend(card);
      const share = run.small || run.preview ? 0.86 : 0.8;
      const [w, h] = [view.clientWidth, view.clientHeight];
      [card.style.width, card.style.height] = [`${Math.round(w * share)}px`, `${Math.round(h * share)}px`];
      card.style.transform = `translate(${Math.round(w * (1 - share) * roll())}px, ${Math.round(h * (1 - share) * roll())}px)`;
      now = screensaverScene(card, { ...rec, scene: last, time: rec.time, moves: "usual" }, { quiet: true, small: run.small, preview: run.preview });
      screensaverScene.now = kit;
      await now.ready;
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
      const size = h * 0.62;
      ctx.save();
      ctx.translate(w * 0.6 - size / 2, h * 0.3);
      glow(ctx, size / 2, size * 0.66, size * 0.46, [120, 34, 10], 0.5);
      embers(ctx, size, coals(dice(7)), (p) => 0.7 + 0.3 * Math.sin(p));
      ctx.restore();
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
