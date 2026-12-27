// screensaver-atlantis-way.js: the great way of Atlantis. Every so often the street is crossed by an avenue that runs straight
// out to a palace on the far hill: seven pairs of pillars on one line, so they close up, open like a door and close again as
// the city goes by, and the depth is walked past and not only painted. Something in the palace is still alight. It beats, and
// every beat is handed down the avenue from lamp to lamp until it reaches the street.
(() => {
  const P = screensaverPaint;
  const { css, tone, mix, ease, clamp } = P;
  const EVERY = 5120; // from one avenue to the next: every second round mosaic lies in the crossing
  const HALF = 330; // from the middle of the way to a pillar
  const PALACE = 0.146;
  const STEPS = [5.28, 4.58, 3.88, 3.18, 2.48, 1.78, 1.08].map((deep) => ({ deep, far: 1 / deep })); // how far off each pair is: as many paces each
  const [TALL, WIDE, FOOT] = [660, 220, 34];
  const HEARTS = [[1, 0.74, 0.36], [0.42, 0.94, 0.9], [1, 0.56, 0.5], [0.7, 0.72, 1]];
  const BEAT = 15; // seconds
  const WHOLE = [0, 0, 1, 1];

  function pillar(run, broken) {
    return (ctx, roll) => {
      const b = P.mason(ctx, roll, WIDE, TALL, { foot: FOOT, eye: 300, stone: run.stone });
      const x = WIDE / 2;
      b.box(x - 62, x + 62, 0, 26, -50, 50, tone(b.stone, 0.92));
      b.box(x - 50, x + 50, 26, 46, -40, 40, tone(b.stone, 1.02));
      b.column(x, 46, broken ? 330 : 520, 34, { order: "leaf", broken, plinth: false });
      if (!broken) {
        b.box(x - 40, x + 40, 520, 534, -36, 36, tone(b.stone, 1.05));
        P.shape(ctx, css(tone(P.city.BRONZE, 0.9)), () => { const y = TALL - FOOT - 576; ctx.moveTo(x - 38, y); ctx.bezierCurveTo(x - 32, y + 44, x + 32, y + 44, x + 38, y); });
      }
      b.weather({ much: 0.8 + run.growth * 0.5 });
    };
  }
  //: The palace: a stair as wide as itself, a hall behind columns, a tower at each side, and the dome with the light under it.
  function palace(run) {
    return (ctx, roll) => {
      const b = P.mason(ctx, roll, 1000, 860, { foot: 30, eye: 95, stone: tone(run.stone, 1.06), fine: 0.4 });
      for (let i = 0; i < 7; i += 1) b.box(40 + i * 24, 960 - i * 24, i * 14, i * 14 + 14, -60 + i * 10, 240, tone(b.stone, 0.92 + (i % 2) * 0.06));
      for (const s of [-1, 1]) {
        const x = 500 + s * 316;
        b.wall(x - 74, x + 74, () => 440, { y0: 98, thick: 150, course: 40, block: 90 });
        for (const y of [150, 270, 370]) b.opening({ x, y, w: 40, h: 74 }, { thick: 30, wake: 1 });
        b.lintel(x - 86, x + 86, 440, 26, { z: -8, thick: 160 });
        b.drum(x, 54, 468, 540, { z: 60, windows: 3, course: 24 });
        b.dome(x, 540, 58, { z: 60, colour: P.city.BRONZE, ribs: 7 });
      }
      b.wall(260, 740, () => 330, { y0: 98, z: 60, thick: 120, course: 40, block: 90, colour: tone(b.stone, 0.72) });
      b.opening({ x: 500, y: 98, w: 120, h: 200 }, { z: 60, thick: 40, wake: 1 });
      for (let i = 0; i < 8; i += 1) if (i !== 3 && i !== 4) b.column(282 + i * 62.5, 98, 320, 15, { order: "plain", flutes: 5, plinth: false });
      b.lintel(258, 742, 322, 36, { z: -10, thick: 120 });
      b.gable(280, 720, 360, 84, {});
      b.drum(500, 150, 384, 500, { z: 80, windows: 7, course: 30 });
      b.dome(500, 500, 156, { z: 80, colour: tone(P.city.GOLD, 0.8), ribs: 11 });
      b.weather({ much: 0.5 });
    };
  }

  //: `clear(x, far, room)`: is a place on the plane `far` out of the way of every avenue?
  function clear(run) {
    const first = run.seal0 + EVERY / 4;
    return (x, far, room) => { const own = (x - 800) / far + 800 - first; return Math.abs(own - Math.round(own / EVERY) * EVERY) > room / far; };
  }
  function avenue(kit, me, footAt) {
    const { way: { run }, look } = me;
    const { cells } = kit;
    const first = run.seal0 + EVERY / 4;
    const own = P.dice((kit.seed ^ 0x3c6ef372) >>> 0);
    const heart = own.pick(HEARTS);
    const gone = Array.from({ length: 97 }, () => own() < 0.17);
    const at = [0, 0, 0, 0];
    const [tint, opts] = [[0, 0, 0], STEPS.map(({ far }) => ({ fog: [0.66 * (1 - far) ** 1.6, 0.05, 2], rim: 0.45, own: 0 }))];
    const [far, shade] = [{ fog: [0.5, 0.16, 1.4], rim: 0.5, own: 0 }, [0.01, 0.03, 0.045]];
    //: The one avenue nearest to the middle of the view, and where its line meets the plane `far`.
    const nearest = () => Math.round((kit.cam.x + 800 - first) / EVERY);
    const along = (n, deep, side = 0) => 800 + (first + n * EVERY + side - 800 - kit.cam.x) * deep;
    //: How much of a beat is at a depth now: it leaves the palace, and is a street wide by the time it gets here.
    const beat = (deep) => { if (kit.run.quiet) return 0.8; const go = (kit.t % BEAT) / 5.5 * 6.4; const gap = 6.2 - deep - go; return gap > 0 ? Math.exp(-gap * gap * 7) : Math.exp(gap * 1.1); };
    const lit = () => 0.3 + 0.7 * look.dark;
    const seen = (x, room) => x > -room && x < kit.size[0] + room;
    function hall(stage, pic, n) {
      const x = along(n, PALACE);
      //: Only the palace whose avenue is before us: the haze has it before the next one is found.
      const near = 1 - ease(190, 292, Math.abs(x - 800));
      if (near <= 0) return;
      const [foot, now] = [footAt(PALACE) + 12, beat(6.2)];
      const strong = near * lit() * (0.55 + 0.45 * now);
      stage.sprite(kit.sheet, cells.glow, x, foot - 190, 960, 800, 0, heart, 0.5 * strong, 1);
      stage.sprite(kit.sheet, cells.glow, x, foot - 520, 150 + 60 * now, 1300, 0, heart, 0.6 * strong, 1);
      at[0] = x - 240; at[1] = foot - 400; at[2] = 480; at[3] = 413;
      far.own = 0.26 * strong; far.alpha = near;
      stage.layer(pic.palace, at, far);
      for (const side of [-1, 1]) stage.sprite(kit.sheet, cells.glow, x + side * 152, foot - 130, 90, 200, 0, heart, 0.5 * strong, 1);
      stage.sprite(kit.sheet, cells.glow, x, foot - 84, 150, 190, 0, heart, strong, 1);
      stage.sprite(kit.sheet, cells.glow, x, foot - 80, 50, 90, 0, [1, 0.96, 0.88], strong, 1);
      stage.sprite(kit.sheet, cells.glow, x, foot - 214, 260, 120, 0, heart, 0.5 * strong, 1);
      stage.sprite(kit.sheet, cells.glow, x, foot + 16, 420, 44, 0, heart, 0.5 * strong, 1);
    }
    function pair(stage, pic, n, i) {
      const { deep, far: f } = STEPS[i];
      const now = beat(deep);
      for (const side of [-HALF, HALF]) {
        const x = along(n, f, side);
        if (!seen(x, WIDE * f)) continue;
        const foot = footAt(f);
        const broken = gone[(((n * 14 + i * 2 + (side > 0 ? 1 : 0)) % 97) + 97) % 97];
        stage.sprite(kit.sheet, cells.glow, x, foot + 4 * f, 230 * f, 50 * f, 0, shade, 0.6 * f + 0.1);
        at[0] = side > 0 ? x + WIDE * f / 2 : x - WIDE * f / 2; at[1] = foot - (TALL - FOOT) * f; at[2] = side > 0 ? -WIDE * f : WIDE * f; at[3] = TALL * f;
        opts[i].own = 0.12 * now * lit();
        stage.layer(broken ? pic.pillar1 : pic.pillar0, at, opts[i]);
        if (broken) continue;
        const strong = lit() * (0.34 + 0.66 * now);
        const y = foot - 590 * f;
        for (let c = 0; c < 3; c += 1) tint[c] = mix(heart[c], 1, 0.45);
        stage.sprite(kit.sheet, cells.glow, x, y, 330 * f, 330 * f, 0, heart, 0.52 * strong, 1);
        stage.sprite(kit.sheet, cells.glow, x, y + 4 * f, 62 * f, 80 * f, 0, tint, 0.95 * clamp(strong * 1.3), 1);
        stage.sprite(kit.sheet, cells.glow, x, foot + 10 * f, 420 * f, 90 * f, 0, heart, 0.3 * now * lit() * ease(0.12, 0.3, f), 1);
      }
    }
    return {
      paint: () => [["palace", 1000, 860, palace(run), { share: 0.62 }], ["pillar0", WIDE, TALL, pillar(run, false), { share: 0.95 }], ["pillar1", WIDE, TALL, pillar(run, true), { share: 0.8 }]],
      hall: (stage, pic) => hall(stage, pic, nearest()),
      //: The pairs from one place in `STEPS` up to another, the far ones first.
      pairs(stage, pic, from, to) { const n = nearest(); for (let i = from; i < to; i += 1) for (let by = -1; by < 2; by += 1) pair(stage, pic, n + by, i); },
    };
  }
  P.city.avenue = { clear, avenue };
})();
