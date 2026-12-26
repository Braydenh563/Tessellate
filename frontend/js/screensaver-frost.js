// screensaver-frost.js: Window frost, a battery saver (owner, 2026-12-26: more of every kind, light to run, another each
// time). It is meant to feel like breathing on a cold pane before school: ice comes in from the edges of the black, a
// feather at a time, and where two feathers meet both stop. Nothing is planned; every one grows where there is still
// glass. Grown one step every second and a half, and after ten minutes the pane is wiped and begun from other edges.
(() => {
  const P = screensaverPaint;
  const { css, dice, mix } = P;
  const { canvas, clock, work, still, PALE } = P.saverKit;
  const ICE = [198, 220, 244];
  const WIPE_MIN = 10;
  const EVERY_MS = 1500;
  const TURN = 1.02; // a side feather leaves its stem at about sixty degrees, as ice does
  //: How long each kind of feather lives in steps, how thick it is and how bright: the stem, its sides, theirs.
  const KINDS = [{ wide: 1.6, bright: 0.78 }, { wide: 1, bright: 0.56 }, { wide: 0.8, bright: 0.36 }];

  const BREATH = 0xffff;
  //: A pane: what is taken, and the tips still growing. `step` calls `draw` once for each line it adds. `clear` is where
  //: somebody has breathed on it ([x, y, rx, ry]): no ice comes there, so the time is never read through any.
  function pane(roll, w, h, clear) {
    const [cell, long] = [Math.max(2.2, h * 0.0034), Math.max(2.6, h * 0.0044)];
    const [cols, rows] = [Math.ceil(w / cell) + 1, Math.ceil(h / cell) + 1];
    const taken = new Uint16Array(cols * rows);
    if (clear) {
      const [cx, cy, rx, ry] = clear;
      for (let r = 0; r < rows; r += 1) for (let c = 0; c < cols; c += 1) if (((c * cell - cx) / rx) ** 2 + ((r * cell - cy) / ry) ** 2 < 1) taken[r * cols + c] = BREATH;
    }
    let [tips, made] = [[], 0];
    const tip = (x, y, a, kind, life, way) => ({ x, y, a, kind, life, way, at: 0, id: (made += 1) % BREATH || 1, bend: kind ? -way * roll.of(0.002, 0.016) : roll.near(0.011), curl: kind ? 0 : roll.near(0.0004), next: 1 + Math.floor(roll() * 3) });
    //: One comes in from an edge, leaning into the room; low ones and the ones in the corners are the longest, as cold falls.
    const seed = () => {
      const side = roll();
      const [x, y, a] = side < 0.5 ? [w * roll(), h, -Math.PI / 2 + roll.near(0.7)] : side < 0.72 ? [0, h * roll.of(0.3, 1), -0.5 + roll.near(0.6)]
        : side < 0.94 ? [w, h * roll.of(0.3, 1), Math.PI + 0.5 + roll.near(0.6)] : [w * roll(), 0, Math.PI / 2 + roll.near(0.6)];
      tips.push(tip(x, y, a, 0, Math.round(roll.of(70, 230) * (0.55 + 0.45 * y / h)), roll() < 0.5 ? 1 : -1));
    };
    const cellOf = (x, y) => (x < 0 || y < 0 || x >= w || y >= h ? -1 : Math.floor(y / cell) * cols + Math.floor(x / cell));
    //: What leaves the stem here: a side feather to one hand and then the other, never at one pace, of any length up to what
    //: its place allows (long in the middle of the stem), and bent the way the stem goes.
    const branch = (one, into) => {
      if (one.kind > 1 || one.at < one.next) return;
      one.next = one.at + 1 + Math.floor(roll() * (one.kind ? 3 : 2.4));
      const [gone, left] = [one.at / (one.at + one.life), one.life];
      one.way = -one.way;
      const life = Math.round(one.kind ? Math.min(left * 0.7, roll.of(3, 9)) : Math.min(left * 0.75, 64 * Math.sin(Math.PI * Math.min(1, gone + 0.18)) * roll() ** 0.7));
      if (life > 2) into.push(tip(one.x, one.y, one.a + one.way * (TURN + roll.near(0.09)), one.kind + 1, life, one.way));
    };
    return {
      get growing() { return tips.length; },
      seed,
      step(draw) {
        const next = [];
        for (const one of tips) {
          const [x, y] = [one.x + Math.cos(one.a) * long, one.y + Math.sin(one.a) * long];
          const here = cellOf(x, y);
          //: At its own root it stands among its parent's lines; past that, a taken place is another feather, and the end.
          if (here < 0 || taken[here] === BREATH || (taken[here] && taken[here] !== one.id && one.at > 1)) continue;
          taken[here] = one.id;
          draw(one, x, y);
          Object.assign(one, { x, y, a: one.a + one.bend + one.curl * one.at + roll.near(0.024), at: one.at + 1, life: one.life - 1 });
          branch(one, next);
          if (one.life > 0) next.push(one);
        }
        tips = next;
      },
    };
  }

  function frost(kit) {
    const { view, run } = kit;
    const [w, h] = [view.clientWidth || 1, view.clientHeight || 1];
    const el = canvas(kit, "back");
    el.classList.add("screensaver-fades");
    const share = Math.min(1.5, window.devicePixelRatio || 1);
    [el.width, el.height] = [Math.round(w * share), Math.round(h * share)];
    const ctx = el.getContext("2d");
    ctx.setTransform(share, 0, 0, share, 0, 0);
    ctx.lineCap = "round";
    const roll = dice(Date.now() & 0xffffff);
    let [glass, count, inks, breath] = [null, 0, [], null];
    const line = (one, x, y) => {
      const kind = KINDS[one.kind];
      ctx.strokeStyle = inks[one.kind];
      ctx.lineWidth = kind.wide * (one.kind ? 1 : 0.6 + 0.6 * Math.min(1, one.life / 40));
      ctx.beginPath();
      ctx.moveTo(one.x, one.y);
      ctx.lineTo(x, y);
      ctx.stroke();
    };
    const grow = () => {
      if (glass.growing < 24 && roll() < 0.16) glass.seed();
      glass.step(line);
    };
    //: Another pane, some minutes old already: a bare one says nothing.
    const wipe = () => {
      ctx.clearRect(0, 0, w, h);
      const ice = kit.tint(mix(ICE, PALE, roll() * 0.5));
      inks = KINDS.map((kind) => css(ice, kind.bright));
      const [rx, ry] = [Math.min(w * 0.49, Math.max(190, w * 0.25)), Math.max(130, h * 0.24)];
      breath = [rx + (w - rx * 2) * roll(), Math.max(ry, h * roll.of(0.26, 0.46)), rx, ry];
      glass = pane(roll, w, h, kit.rec.time || kit.rec.logo ? breath : null);
      for (let i = 0; i < 9; i += 1) glass.seed();
      for (let i = 0; i < (run.quiet || still() ? 260 : 130); i += 1) grow();
    };
    kit.fading = () => (count % WIPE_MIN === 0 ? [el] : []);
    //: The time stands where the pane was breathed on, elsewhere in it each minute: inside the oval by its own corners.
    kit.placed = (more, box) => {
      const [cx, cy, rx, ry] = breath;
      const [bw, bh] = [box.offsetWidth / 2, box.offsetHeight / 2];
      const across = Math.max(0, rx * 0.94 - bw) * more.of(-0.9, 0.9);
      const down = Math.max(0, ry * Math.sqrt(Math.max(0, 1 - ((Math.abs(across) + bw) / rx) ** 2)) - bh);
      return [Math.min(w - bw * 2, Math.max(0, cx + across - bw)), cy + down * more.near(0.9) - bh];
    };
    clock(kit, { small: true, onminute: () => { if (count % WIPE_MIN === 0) wipe(); count += 1; } });
    const step = work(kit, grow);
    const each = () => {
      step();
      run.later("frost", EVERY_MS, each);
    };
    if (!run.quiet) run.later("frost", EVERY_MS, each);
  }

  //: The setting's small picture.
  const small = (ctx, w, h) => {
    const roll = dice(7);
    const glass = pane(roll, w * 3, h * 3);
    ctx.save();
    ctx.scale(1 / 3, 1 / 3);
    for (let i = 0; i < 5; i += 1) glass.seed();
    for (let i = 0; i < 120; i += 1) {
      glass.step((one, x, y) => {
        ctx.strokeStyle = css(ICE, Math.min(1, KINDS[one.kind].bright * 1.4));
        ctx.lineWidth = KINDS[one.kind].wide * 1.6;
        ctx.beginPath(); ctx.moveTo(one.x, one.y); ctx.lineTo(x, y); ctx.stroke();
      });
    }
    ctx.restore();
  };
  P.savers.frost = frost;
  P.savers.small.frost = small;
})();
