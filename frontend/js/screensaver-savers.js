// screensaver-savers.js: the battery savers (L-general-4650): a clock, one line, a postcard, an ember. The screen is black
// but for the one thing on it, which moves each minute so that nothing is held in one place; at most one small thing is
// drawn a second, there is no WebGL and no frame loop, and a hidden window does nothing at all.
(() => {
  const P = screensaverPaint;
  const { dice, cloth, css, disc, glow } = P;
  const still = () => AvatarKit.nameMarkMotionStill();
  const PALE = [186, 184, 176];
  const span = (name) => Object.assign(document.createElement("span"), { className: `screensaver-${name}` });

  //: Every drawing goes through here, so what a saver costs can be counted.
  const work = (kit, fn) => () => {
    const began = performance.now();
    fn();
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
    box.style.setProperty("--saver-ink", css(kit.tint(PALE)));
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
    const at = (i) => path(i, seed).map((v, k) => v * (k ? el.height : el.width));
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
    //: Out of the line's way: the corner it is farthest from.
    kit.placed = (roll, box) => {
      const [free, tall] = [w - box.offsetWidth, h - box.offsetHeight];
      const [x, y] = path(n, seed);
      return [free * (x > 0.5 ? roll.of(0.05, 0.3) : roll.of(0.7, 0.95)), tall * (y > 0.5 ? roll.of(0.06, 0.24) : roll.of(0.76, 0.92))];
    };
    clock(kit, { small: true, onminute: () => { if (run.quiet) { n += 60; whole(); } } });
  }

  //: One ember, breathing about once in five seconds, a step each second; now and then a spark.
  function dim(kit) {
    const { view, run } = kit;
    const el = canvas(kit, "ember");
    const size = Math.round((view.clientHeight || 600) * 0.26);
    const at = cloth(size, size, 1);
    const roll = dice(Date.now() & 0xffff);
    const lumps = Array.from({ length: 9 }, () => [roll.near(0.17), roll.near(0.05), roll.of(0.05, 0.11), roll() * 9]);
    [el.width, el.height] = [size, size];
    [el.style.width, el.style.height] = [`${size}px`, `${size}px`];
    const ctx = el.getContext("2d");
    let beat = 0;
    const step = work(kit, () => {
      const { ctx: on } = at;
      on.clearRect(0, 0, size, size);
      const breath = still() ? 0.6 : 0.55 + 0.3 * Math.sin(beat * 1.25) + 0.15 * Math.sin(beat * 0.37);
      glow(on, size / 2, size / 2, size * 0.48, [120, 34, 10], 0.24 + 0.2 * breath);
      for (const [x, y, r, p] of lumps) {
        const heat = Math.max(0, breath + 0.4 * Math.sin(beat * 0.6 + p));
        disc(on, size * (0.5 + x), size * (0.52 + y), size * r, css([38 + 150 * heat, 12 + 44 * heat, 8 + 10 * heat]), size * r * 0.62);
        glow(on, size * (0.5 + x), size * (0.51 + y), size * r * 0.8, [255, 150, 62], 0.55 * heat);
      }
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
      view.querySelector(".screensaver-card")?.remove();
      const card = document.createElement("div");
      card.className = "screensaver-card";
      view.prepend(card);
      const share = run.small || run.preview ? 0.86 : 0.62;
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
      glow(ctx, w * 0.62, h * 0.7, h * 0.3, [120, 34, 10], 0.6);
      for (const [x, y, r] of [[0, 0, 0.05], [-0.06, 0.01, 0.035], [0.05, 0.015, 0.04]]) { disc(ctx, w * 0.62 + x * h, h * (0.7 + y), h * r, css([170, 52, 18]), h * r * 0.6); glow(ctx, w * 0.62 + x * h, h * (0.69 + y), h * r, [255, 160, 70], 0.7); }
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
  window.screensaverSavers = {
    small, line, dim,
    logo: (kit) => void clock(kit, { small: true, mark: 0.2 }),
    clock: (kit) => void clock(kit),
    still: postcard,
  };
})();
