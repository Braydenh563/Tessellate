// screensaver-atlantis-things.js: what lies and stands about in Atlantis near the eye (a fallen giant's head and hand, a ship, the
// guards, columns that fell, jars), what is far off (the town on its hills, the towers in the haze), the paving, and what is
// so near the glass that it is out of focus. The great buildings are screensaver-atlantis-city.js.
(() => {
  const P = screensaverPaint;
  const { css, tone, mix, clamp, TAU } = P;
  const { list, GOLD, BRONZE, broken, grown } = P.city;

  //: Light from above over something painted at any turn: pale where it looks up, dark below.
  function sunk(b, x0, x1, y0, y1, { top = 0.34, low = 0.6 } = {}) {
    const { ctx } = b;
    ctx.globalCompositeOperation = "source-atop";
    const g = ctx.createLinearGradient(0, y0, 0, y1);
    g.addColorStop(0, `rgba(255,248,226,${top})`);
    g.addColorStop(0.4, "rgba(255,248,226,0)");
    g.addColorStop(0.55, "rgba(20,34,38,0)");
    g.addColorStop(1, `rgba(20,34,38,${low})`);
    ctx.fillStyle = g;
    ctx.fillRect(x0, y0, x1 - x0, y1 - y0);
    ctx.globalCompositeOperation = "source-over";
    b.m.globalCompositeOperation = "source-atop";
    const net = b.m.createLinearGradient(0, y0, 0, y1);
    net.addColorStop(0, "rgba(0,255,0,0.9)");
    net.addColorStop(0.55, "rgba(0,255,0,0.12)");
    net.addColorStop(1, "rgba(0,0,0,0.5)");
    b.m.fillStyle = net;
    b.m.fillRect(x0, y0, x1 - x0, y1 - y0);
    b.m.globalCompositeOperation = "source-over";
  }
  //: Sand up against its foot.
  function drift(b, x0, x1, high = 34) {
    const [ctx, y] = [b.ctx, b.h - b.foot];
    for (const c of [ctx, b.m]) c.clearRect(0, y + 12, b.w, b.foot);
    for (let i = 0; i < 9; i += 1) { const x = mix(x0, x1, (i + 0.5) / 9); P.glow(ctx, x, y + 14, (x1 - x0) * 0.13, [188, 178, 148], 0.5); }
    b.form((c) => { c.moveTo(x0, y + 12); c.bezierCurveTo(mix(x0, x1, 0.2), y - high * 0.2, mix(x0, x1, 0.3), y - high, mix(x0, x1, 0.46),
      y - high * 0.7); c.bezierCurveTo(mix(x0, x1, 0.6), y - high * 0.4, mix(x0, x1, 0.8), y - high * 0.9, x1, y + 12);
        c.quadraticCurveTo((x0 + x1) / 2, y + 30, x0, y + 12); }, b.down(y - high, y + 20, [[0, [214, 204, 172]], [1, [176, 168, 142]]]), 0.8);
    P.fade(ctx, b.w, y + 24, 16);
  }

  // --- the giant, in pieces --------------------------------------------------------------
  const head = {
    size: [760, 560], foot: 60, gap: 380,
    plan: (roll) => ({ turn: roll.of(0.5, 0.86) * (roll() < 0.5 ? 1 : -1), curls: list(60, () => roll()), nose: roll() < 0.5, crown: roll() < 0.6 }),
    raise(b, plan, whole) {
      const { ctx, w, h, foot, stone } = b;
      if (whole) return void bust(b, plan);
      b.turned(w / 2, h - foot - 172, plan.turn, () => visage(b, plan));
      sunk(b, 0, w, h - foot - 440, h - foot + 40);
      drift(b, 60, w - 60, 74);
      for (let i = 0; i < 5; i += 1) P.stone(ctx, w * b.roll.of(0.1, 0.9), h - foot + 10, b.roll.of(30, 90),
        b.roll.of(16, 44), { roll: b.roll, colour: stone, moss: 0.5 });
    },
  };
  //: As it was: on its shoulders, in a cloak pinned with gold, on a block in the square.
  function bust(b, plan) {
    const { ctx, w, h, foot, stone } = b;
    b.box(w / 2 - 236, w / 2 + 236, 0, 62, 0, 150);
    b.turned(w / 2, h - foot, 0, () => {
      const folds = b.across(-220, 220, [[0, tone(stone, 0.6)], [0.3, tone(stone, 1.14)], [0.62, tone(stone, 0.9)], [1, tone(stone, 0.46)]]);
      b.form((c) => { c.moveTo(-204, -58); c.bezierCurveTo(-232, -150, -190, -196, -76, -216); c.lineTo(76, -216);
        c.bezierCurveTo(190, -196, 232, -150, 204, -58); }, folds, 0.4);
      for (let i = 0; i < 9; i += 1) { const x = 150 - i * 40;
        P.line(ctx, [[148 - i * 5, -188 + i * 3], [x * 0.9 + 14, -120], [x, -60]], 5, css(tone(stone, 0.52), 0.6), 0.5); }
      P.disc(ctx, 146, -186, 17, css(GOLD)); P.disc(b.m, 146, -186, 17, "rgb(255,0,0)");
    });
    b.turned(w / 2, h - foot - 300, 0, () => visage(b, { ...plan, nose: false }), 0.74);
  }
  function visage(b, plan) {
    const { ctx, m, stone, roll } = b;
    const dark = (v) => css(tone(stone, v));
    //: Hair behind, the face over it, the beard over that: every lock a curl with its own light.
    const lock = (x, y, r, way, by) => {
      const g = ctx.createRadialGradient(x - r * 0.3, y - r * 0.4, r * 0.1, x, y, r * 1.05);
      g.addColorStop(0, dark(by * 1.25)); g.addColorStop(0.6, dark(by)); g.addColorStop(1, dark(by * 0.5));
      P.disc(ctx, x, y, r, g); P.disc(m, x, y, r, "rgb(0,120,0)");
      ctx.beginPath();
      for (let i = 0; i <= 16; i += 1) { const [a, d] = [i / 16 * TAU * 1.25 * way, r * (0.86 - i * 0.045)]; ctx.lineTo(x + Math.cos(a) * d,
        y + Math.sin(a) * d); }
      ctx.lineWidth = Math.max(1.4, r * 0.12); ctx.strokeStyle = css(tone(stone, 0.45), 0.8); ctx.stroke();
    };
    const { curls } = plan;
    for (let i = 0; i < 26; i += 1) { const a = Math.PI * (0.94 + i / 25 * 1.12); lock(Math.cos(a) * (150 + curls[i] * 16), -34 + Math.sin(a)
      * (170 + curls[i + 9] * 16), 30 + curls[i + 5] * 12, i % 2 ? 1 : -1, 0.82); }
    b.form((c) => { c.moveTo(-122, -60); c.bezierCurveTo(-124, -170, 124, -170, 122, -60); c.bezierCurveTo(126, 40, 92, 130, 0, 150);
      c.bezierCurveTo(-92, 130, -126, 40, -122, -60); }, (() => { const g = ctx.createRadialGradient(-36, -50, 10, 0, -10, 190);
        g.addColorStop(0, dark(1.2)); g.addColorStop(0.55, dark(1)); g.addColorStop(1, dark(0.56)); return g; })(), 0.4);
    const soft = (x, y, r, by, a) => P.glow(ctx, x, y, r, tone(stone, by), a);
    //: The brow's shade, the sockets, the cheeks, the forehead.
    soft(0, -104, 90, 1.3, 0.5); soft(-62, 22, 46, 1.25, 0.5); soft(62, 22, 46, 1.1, 0.4);
    for (const s of [-1, 1]) {
      soft(s * 52, -34, 42, 0.4, 0.75);
      b.form((c) => { c.moveTo(s * 12, -52); c.quadraticCurveTo(s * 50, -84, s * 100, -52); c.quadraticCurveTo(s * 54, -66, s * 14, -38); },
        tone(stone, 1.24), 0.6);
      const eye = (c) => { c.moveTo(s * 24, -26); c.quadraticCurveTo(s * 52, -50, s * 84, -26); c.quadraticCurveTo(s * 54, -8, s * 24, -26); };
      b.form(eye, tone(stone, 1.06), 0.3);
      //: A blank eye, as marble has it: round, and in the shade of a heavy lid.
      P.glow(ctx, s * 50, -32, 26, tone(stone, 1.4), 0.7);
      b.form((c) => { c.moveTo(s * 18, -30); c.quadraticCurveTo(s * 52, -66, s * 92, -30); c.quadraticCurveTo(s * 54, -47, s * 18, -30); },
        tone(stone, 0.94), 0.4);
      b.form((c) => { c.moveTo(s * 24, -24); c.quadraticCurveTo(s * 54, -4, s * 86, -24); c.quadraticCurveTo(s * 54, -13, s * 24, -24); },
        tone(stone, 1.2), 0.3);
      ctx.beginPath(); ctx.moveTo(s * 20, -29); ctx.quadraticCurveTo(s * 53, -46, s * 90, -29); ctx.lineWidth = 2.4;
        ctx.strokeStyle = css(tone(stone, 0.34), 0.8); ctx.stroke();
      P.glow(m, s * 54, -28, 26, [255, 0, 0], 0.9);
      ctx.beginPath(); ctx.moveTo(s * 26, 44); ctx.quadraticCurveTo(s * 58, 56, s * 62, 92); ctx.lineWidth = 5;
        ctx.strokeStyle = css(tone(stone, 0.5), 0.5); ctx.stroke();
    }
    b.form((c) => { c.moveTo(-13, -50); c.lineTo(11, -50); c.bezierCurveTo(12, -10, 20, 16, 30, 34); c.quadraticCurveTo(26, 50, 0, 50);
      c.quadraticCurveTo(-28, 50, -29, 34); c.bezierCurveTo(-18, 14, -13, -10, -13, -50); },
        b.across(-28, 30, [[0, tone(stone, 0.9)], [0.4, tone(stone, 1.34)], [0.62, tone(stone, 0.96)], [1, tone(stone, 0.52)]]), 0.5);
    for (const s of [-1, 1]) P.disc(ctx, s * 12, 46, 6, dark(0.3), 3.4);
    if (plan.nose) b.face([[-34, 52], [-24, 20], [-2, 4], [14, 22], [34, 52]], tone(stone, 0.7), 0.1);
    for (let row = 4; row >= 0; row -= 1) for (let i = 0; i < 9 - row; i += 1) { const u = (i + 0.5) / (9 - row) * 2 - 1;
      lock(u * (126 - row * 18), 88 + row * 34 + (1 - u * u) * 26 - Math.abs(u) * 52, 25 - row * 1.6, i % 2 ? 1 : -1, 1.02 - row * 0.05 - Math.max(0,
        u) * 0.24); }
    b.form((c) => { c.moveTo(-42, 80); c.quadraticCurveTo(-18, 66, 0, 73); c.quadraticCurveTo(18, 66, 42, 80); c.quadraticCurveTo(0, 104, -42, 80); },
      tone(stone, 1.12), 0.4);
    P.line(ctx, [[-42, 80], [-14, 83], [0, 80], [14, 83], [42, 80]], 4, dark(0.36));
    for (const s of [-1, 1]) for (let i = 0; i < 4; i += 1) lock(s * (20 + i * 22), 62 + i * i * 3.4, 15 - i, s, 1.1 - (s > 0 ? 0.2 : 0));
    if (plan.crown) {
      b.form((c) => { c.moveTo(-140, -96); for (let i = 0; i <= 8; i += 1) { const x = -140 + i * 35; const y = -128 - 40 * Math.sin(i / 8 * Math.PI);
        c.lineTo(x, y - (i % 2 ? 58 : 18)); } c.lineTo(140, -96); c.quadraticCurveTo(0, -168, -140, -96); },
          b.across(-140, 140, [[0, tone(BRONZE, 0.7)], [0.36, tone(BRONZE, 1.3)], [1, tone(BRONZE, 0.5)]]), 0.5);
      for (let i = 1; i < 8; i += 1) { const [x, y] = [-140 + i * 35, -118 - 36 * Math.sin(i / 8 * Math.PI)]; P.disc(ctx, x, y, 6, css(GOLD));
        P.disc(m, x, y, 6, "rgb(255,0,0)"); }
    } else for (let i = 0; i < 13; i += 1) { const u = i / 12 * 2 - 1; lock(u * 128, -142 + u * u * 66, 26, i % 2 ? 1 : -1, 1.06 - Math.max(0, u) * 0.3); }
    P.line(ctx, [[-84, -150], [-74, -110], [-92, -72], [-86, -52]], 2, css(tone(stone, 0.4), 0.6));
    void roll;
  }

  //: The hand, as if it still held on to something, up out of the sand.
  const hand = {
    size: [460, 560], foot: 60, gap: 260,
    plan: (roll) => ({ curl: list(4, () => roll.of(0.7, 1.1)), lost: roll() < 0.5 ? Math.floor(roll() * 4) : -1, lean: roll.near(0.2) }),
    raise(b, plan, whole) {
      const { ctx, w, h, foot, stone } = b;
      const shade = (x0, x1) => b.across(x0, x1, [[0, tone(stone, 0.6)], [0.3, tone(stone, 1.16)], [0.6, tone(stone, 0.9)], [1, tone(stone, 0.42)]]);
      b.turned(w / 2, h - foot, whole ? 0 : plan.lean, () => {
        b.form((c) => { c.moveTo(-62, 40); c.lineTo(-58, -110); c.bezierCurveTo(-100, -170, -96, -240, -82, -290); c.lineTo(86, -290);
          c.bezierCurveTo(100, -210, 88, -150, 58, -110); c.lineTo(64, 40); }, shade(-96, 98), 0.3);
        for (let i = 0; i < 4; i += 1) {
          const x = -62 + i * 43;
          const long = [92, 118, 110, 80][i];
          const cut = !whole && plan.lost === i;
          const joint = (y, r, dx, by) => { b.form((c) => c.ellipse(x + dx, y, r, r * 1.15, 0, 0, TAU), shade(x + dx - r, x + dx + r), 0.4);
            P.line(ctx, [[x + dx - r * 0.6, y + r * 0.3], [x + dx + r * 0.6, y + r * 0.3]], 2, css(tone(stone, 0.45), by)); };
          b.form((c) => c.roundRect(x - 21, -290 - long * (cut ? 0.35 : 0.7), 42, long * (cut ? 0.5 : 0.95), 18), shade(x - 21, x + 21), 0.4);
          if (cut) { b.form((c) => c.ellipse(x, -290 - long * 0.35, 20, 7, 0, 0, TAU), tone(stone, 1.3), 1); continue; }
          joint(-290 - long * 0.66, 22, 3, 0.6);
          b.form((c) => c.roundRect(x - 14, -290 - long * 0.7 - long * 0.5 * plan.curl[i], 37, long * 0.62, 17), shade(x - 14, x + 24), 0.6);
          b.form((c) => c.ellipse(x + 7, -290 - long * 0.7 - long * 0.42 * plan.curl[i], 10, 13, 0, 0, TAU), tone(stone, 1.2), 0.8);
        }
        b.form((c) => { c.moveTo(-60, -130); c.bezierCurveTo(-120, -170, -160, -230, -168, -292); c.bezierCurveTo(-168, -326, -128, -322, -124, -290);
          c.bezierCurveTo(-116, -250, -90, -222, -64, -216); }, shade(-168, -60), 0.5);
        for (const [x0, y0, x1, y1] of [[-60, -240, 40, -262], [-40, -190, 70, -236], [-56, -130, -10, -230]]) { ctx.beginPath(); ctx.moveTo(x0, y0);
          ctx.quadraticCurveTo((x0 + x1) / 2, (y0 + y1) / 2 - 16, x1, y1); ctx.lineWidth = 3.4; ctx.strokeStyle = css(tone(stone, 0.5), 0.6); ctx.stroke(); }
        b.form((c) => c.roundRect(-72, -96, 144, 34, 8), b.across(-72, 72, [[0, tone(BRONZE, 0.7)], [0.3, tone(BRONZE, 1.3)], [1, tone(BRONZE, 0.5)]]), 0.4);
        for (let i = 0; i < 7; i += 1) { P.disc(ctx, -57 + i * 19, -79, 6, css(GOLD)); P.disc(b.m, -57 + i * 19, -79, 6, "rgb(255,0,0)"); }
      });
      sunk(b, 0, w, 20, h, { low: 0.4 });
      if (!whole) drift(b, 40, w - 40, 56);
    },
  };

  //: One of the guards on its block: a cloak, a helmet, a trident that may be gone.
  const guard = {
    size: [360, 700], foot: 50, gap: 200,
    plan: (roll) => ({ headless: roll() < 0.3, staff: roll() < 0.6, lean: roll.near(0.06), way: roll() < 0.5 ? 1 : -1 }),
    raise(b, plan, whole) {
      const { ctx, w, h, foot, stone } = b;
      const x = w / 2;
      b.box(x - 100, x + 100, 0, 30, -70, 90); b.box(x - 80, x + 80, 30, 150, -50, 70); b.box(x - 94, x + 94, 150, 170, -64, 84, tone(stone, 1.06));
      b.carve(x - 66, x + 66, 74, 34, -50, "wave");
      const [px, py] = b.at(x, 168, 0);
      const fold = (x0, x1) => b.across(x0, x1, list(9, (i) => [i / 8, tone(stone, [0.6, 1.16, 0.74, 1.24, 0.8, 1.06, 0.6, 0.86, 0.42][i])]));
      b.turned(px, py, whole ? 0 : plan.lean, () => {
        b.form((c) => { c.moveTo(-58, 0); c.bezierCurveTo(-52, -120, -60, -190, -56, -282); c.quadraticCurveTo(-30, -312, 0, -312);
          c.quadraticCurveTo(34, -312, 58, -280); c.bezierCurveTo(56, -190, 60, -100, 66, 0); }, fold(-60, 66), 0.3);
        b.form((c) => { c.moveTo(-54, -270); c.quadraticCurveTo(-10, -214, 50, -176); c.lineTo(56, -140); c.quadraticCurveTo(-30, -190, -58, -230); },
          fold(-90, 80), 0.4);
        for (let i = 0; i < 6; i += 1) { ctx.beginPath(); ctx.moveTo(-44 + i * 18, -4); ctx.quadraticCurveTo(-34 + i * 14, -90, -46 + i * 18, -190);
          ctx.lineWidth = 3; ctx.strokeStyle = css(tone(stone, 0.45), 0.55); ctx.stroke(); }
        const arm = plan.way * 60;
        b.form((c) => { c.moveTo(arm * 0.8, -290); c.quadraticCurveTo(arm * 1.7, -270, arm * 1.72, -214); c.lineTo(arm * 1.4, -206);
          c.quadraticCurveTo(arm * 1.2, -236, arm * 0.7, -240); }, fold(Math.min(arm, arm * 1.7), Math.max(arm, arm * 1.7)), 0.5);
        if (whole || !plan.headless) {
          b.form((c) => c.ellipse(0, -338, 28, 35, 0, 0, TAU), b.across(-28, 28, [[0, tone(stone, 0.7)], [0.35, tone(stone, 1.2)],
            [1, tone(stone, 0.46)]]), 0.4);
          b.form((c) => { c.moveTo(-34, -330); c.bezierCurveTo(-36, -396, 36, -396, 34, -330); c.lineTo(14, -340); c.lineTo(3, -316);
            c.lineTo(-10, -340); }, b.across(-34, 34, [[0, tone(BRONZE, 0.7)], [0.35, tone(BRONZE, 1.3)], [1, tone(BRONZE, 0.45)]]), 0.6);
          b.form((c) => { c.moveTo(-8, -376); c.quadraticCurveTo(-46 * plan.way, -428, -64 * plan.way, -352); c.quadraticCurveTo(-34 * plan.way, -390,
            8, -374); }, tone(BRONZE, 0.8), 0.6);
          for (const s of [-1, 1]) P.disc(b.m, s * 11, -335, 5, "rgb(255,0,0)");
        } else b.form((c) => c.ellipse(0, -310, 17, 6, 0, 0, TAU), tone(stone, 1.35), 1);
        if (whole || plan.staff) {
          P.line(ctx, [[arm * 1.6, 0], [arm * 1.56, -420]], 8, css(tone(BRONZE, 0.9))); P.line(ctx, [[arm * 1.6 - 2, 0], [arm * 1.56 - 2, -420]], 2,
            css(tone(BRONZE, 1.5)));
          for (const d of [-20, 0, 20]) { P.line(ctx, [[arm * 1.56, -404], [arm * 1.56 + d, -420], [arm * 1.56 + d, -466 - (d ? 0 : 12)]], 6,
            css(BRONZE)); P.line(b.m, [[arm * 1.56 + d, -424], [arm * 1.56 + d, -466]], 5, "rgb(255,0,0)"); }
        }
      });
      if (!whole) { grown(b, x - 90, x + 90, 170, -60, 2, 1.4); grown(b, x - 90, x + 90, 30, -60, 2); }
      void h; void foot;
    },
  };

  //: A ship that came home too late.
  const ship = {
    size: [1100, 700], foot: 70, gap: 620,
    plan: (roll) => ({ lean: roll.of(0.05, 0.16) * (roll() < 0.5 ? 1 : -1), mast: roll() < 0.6,
      wood: roll.pick([[128, 102, 78], [112, 96, 84], [136, 108, 74]]), gone: list(200, () => roll()), eye: roll() < 0.7 }),
    raise(b, plan, whole) {
      const { ctx, m, w, h, foot, roll } = b;
      const { wood } = plan;
      const rail = (x) => -190 - 64 * Math.abs(x / 400) ** 2.6 - (x < 0 ? 10 : 0);
      const keel = (x) => -20 - 66 * Math.max(0, Math.abs(x) / 400 - 0.42) ** 1.5 * 2.4;
      const ends = [-420, 410];
      b.turned(w / 2, h - foot + 14, whole ? 0 : plan.lean, () => {
        if (whole || plan.mast) { P.line(ctx, [[0, -150], [whole ? 0 : 40, -560]], 18, css(tone(wood, 0.8)));
          P.line(ctx, [[-4, -150], [whole ? -4 : 36, -560]], 4, css(tone(wood, 1.35))); const y = -500;
            P.line(ctx, [[-210, y + (whole ? 0 : 60)], [250, y - (whole ? 0 : 30)]], 11, css(tone(wood, 0.72))); if (whole) sail(b, y);
              else for (let i = 0; i < 9; i += 1) { const x = -190 + i * 50; rag(b, x, y + 60 - (x + 210) * 0.2, roll); } }
        b.form((c) => { for (let x = ends[0]; x <= ends[1]; x += 20) c.lineTo(x, rail(x) + 14); for (let x = ends[1]; x >= ends[0];
          x -= 20) c.lineTo(x, keel(x)); }, tone(wood, 0.3), 0);
        for (let x = -380; x < 400; x += 44) P.line(ctx, [[x, rail(x) + 6], [x + 5, (rail(x) + keel(x)) / 2], [x, keel(x)]], 9, css(tone(wood, 0.56)));
        const rows = 9;
        for (let r = 0; r < rows; r += 1) for (let i = 0; i < 9; i += 1) {
          const [x0, x1] = [Math.max(ends[0], -420 + i * 94 - (r % 2) * 40), Math.min(ends[1], -420 + (i + 1) * 94 - (r % 2) * 40)];
          const hurt = Math.exp(-(((x0 + 47 - 120) / 130) ** 2)) * 0.95;
          if (x1 - x0 < 8 || (!whole && plan.gone[r * 9 + i] < hurt * (r < 7 ? 1 : 0.4))) continue;
          const y = (x, t) => mix(rail(x), keel(x), t);
          const c = tone(wood, roll.of(0.84, 1.12) * (1.14 - r * 0.075));
          b.face([[x0, y(x0, r / rows)], [x1, y(x1, r / rows)], [x1, y(x1, (r + 0.93) / rows)], [x0, y(x0, (r + 0.93) / rows)]], c, r ? 0.12 : 0.7);
          P.line(ctx, [[x0, y(x0, r / rows)], [x1, y(x1, r / rows)]], 1.6, css(tone(c, 1.4), 0.6));
          for (const x of [x0 + 5, x1 - 5]) P.disc(ctx, x, y(x, (r + 0.5) / rows), 1.7, css(tone(wood, 0.4)));
        }
        for (let i = 0; i < 9; i += 1) { const x = -260 + i * 58; P.disc(ctx, x, mix(rail(x), keel(x), 0.27), 8, css(tone(wood, 0.24)));
          P.disc(m, x, mix(rail(x), keel(x), 0.27), 7, whole ? "rgb(255,0,0)" : "rgb(120,0,0)"); }
        const stripe = list(43, (i) => { const x = -420 + i * 19.7; return [x, rail(x) + 4]; });
        P.line(ctx, stripe, 13, css(tone(wood, 1.12))); P.line(ctx, stripe.map(([x, y]) => [x, y - 5]), 3, css(tone(wood, 1.6)));
          P.line(m, stripe.map(([x, y]) => [x, y - 5]), 5, "rgb(0,230,0)");
        //: The stern curls over like a wave, the prow ends in a ram.
        const curl = (c) => { c.moveTo(-396, -236); c.bezierCurveTo(-470, -300, -500, -420, -420, -450); c.bezierCurveTo(-366, -462, -350, -410, -384, -400); };
        for (const [c, style, thick] of [[ctx, css(tone(wood, 0.8)), 26], [ctx, css(tone(wood, 1.3)), 5], [m, "rgb(0,150,0)", 14]]) {
          c.beginPath(); curl(c); c.lineWidth = thick; c.strokeStyle = style; c.lineCap = "round"; c.stroke(); }
        b.form((c) => { c.moveTo(380, -70); c.lineTo(500, -52); c.lineTo(496, -36); c.lineTo(370, -30); },
          b.down(-70, -30, [[0, tone(BRONZE, 1.3)], [1, tone(BRONZE, 0.5)]]), 0.7);
        b.form((c) => { c.moveTo(396, -240); c.quadraticCurveTo(452, -300, 440, -360); c.quadraticCurveTo(470, -290, 416, -196); }, tone(wood, 1.06), 0.6);
        if (plan.eye) { b.form((c) => c.ellipse(330, -150, 30, 17, 0, 0, TAU), [226, 216, 186], 0.3); P.disc(ctx, 334, -150, 12, css([44, 84, 104]));
          P.disc(ctx, 334, -150, 5, "#12181c"); P.disc(m, 334, -150, 12, "rgb(255,0,0)"); }
        if (!whole) for (let i = 0; i < 12; i += 1) { const x = roll.of(-400, 400); beard(b, x, rail(x) + 6, roll.of(26, 80)); }
      });
      if (!whole) drift(b, 60, w - 60, 66);
    },
  };
  function sail(b, y) {
    b.form((c) => { c.moveTo(-200, y + 6); c.lineTo(240, y + 6); c.quadraticCurveTo(284, y + 130, 226, y + 262); c.quadraticCurveTo(20, y + 226, -186,
      y + 262); c.quadraticCurveTo(-154, y + 130, -200, y + 6); },
        b.across(-200, 250, list(9, (i) => [i / 8, tone(i % 2 ? [226, 214, 186] : [178, 66, 58], 1 - i * 0.03)])), 0.4);
    P.disc(b.ctx, 24, y + 124, 46, css(GOLD)); P.disc(b.ctx, 24, y + 124, 32, css([178, 66, 58]));
  }
  const rag = (b, x, y, roll) => { const long = roll.of(20, 120); b.form((c) => { c.moveTo(x - 18, y); c.lineTo(x + 20, y - 6);
    c.quadraticCurveTo(x + 12, y + long * 0.6, x + roll.near(12), y + long); }, [146, 138, 116], 0.2); };
  const beard = (b, x, y, long) => { for (let i = 0; i < 12; i += 1) { const [u, k] = [b.roll.near(18), b.roll.of(0.5, 1)];
    P.line(b.ctx, [[x + u, y], [x + u + b.roll.near(5), y + long * k * (1 - Math.abs(u) / 26)]], 2, css(tone([92, 110, 76], b.roll.of(0.6, 1.2)), 0.9)); } };

  //: The foot of the great sphere of rings; the rings themselves turn, and are drawn by the scene.
  const sphere = {
    size: [560, 420], foot: 60, gap: 460,
    plan: () => ({}),
    raise(b, plan, whole) {
      const x = b.w / 2;
      for (let i = 0; i < 3; i += 1) P.city.round(b, x, 236 - i * 34, i * 20, 20);
      b.drum(x, 92, 60, 190, { top: 70, course: 22 }); b.carve(x - 70, x + 70, 104, 36, -4, "wave"); b.drum(x, 104, 190, 208, { colour: tone(b.stone, 1.06) });
      const [px, py] = b.at(x, 208, 0);
      for (const s of [-1, 1]) for (const [thick, by] of [[20, 0.7], [7, 1.4]]) { b.ctx.beginPath(); b.ctx.moveTo(px + s * 40, py);
        b.ctx.quadraticCurveTo(px + s * 110, py - 30, px + s * 170, py - 118); b.ctx.lineWidth = thick; b.ctx.lineCap = "round";
          b.ctx.strokeStyle = css(tone(BRONZE, by * (s > 0 ? 0.8 : 1))); b.ctx.stroke(); }
      if (!whole) grown(b, x - 90, x + 90, 60, -20, 2.4);
    },
  };

  // --- near by ---------------------------------------------------------------------------
  const rowed = {
    size: [820, 520], foot: 40, gap: 0,
    plan: (roll) => ({ n: roll.pick([3, 4, 5]), tall: roll.of(320, 420), up: list(5, () => roll() < 0.45), cut: list(5, () => roll.of(0.12, 0.66)),
      order: roll.pick(["leaf", "scroll", "plain"]), kind: roll.pick(["wave", "key", "leaf"]) }),
    raise(b, plan, whole) {
      const { n, tall } = plan;
      const x = (i) => 90 + i * 640 / (n - 1);
      b.box(30, 790, 0, 24, -40, 70, tone(b.stone, 0.96));
      const up = (i) => whole || plan.up[i];
      for (let i = 0; i < n; i += 1) b.column(x(i), 24, 24 + tall * (up(i) ? 1 : plan.cut[i]), 31, { order: plan.order, broken: !up(i), flutes: 11 });
      for (let i = 0; i < n - 1; i += 1) if (up(i) && up(i + 1)) b.lintel(x(i) - 40, x(i + 1) + 40, 24 + tall, 62, {
        z: -20, kind: plan.kind, jag: [i > 0 && !up(i - 1), i < n - 2 && !up(i + 2)] });
      if (!whole) { grown(b, 40, 780, 24, -36, 1.4); for (let i = 0; i < n; i += 1) if (!up(i)) grown(b, x(i) - 26, x(i) + 26,
        24 + tall * plan.cut[i], -6, 3); }
    },
  };
  //: The drums of a column that came down, and what it carried on its head.
  const drums = {
    size: [640, 220], foot: 40, gap: 0,
    plan: (roll) => ({ all: list(4, (i) => [70 + i * 118 + roll.near(12), roll.of(-0.16, 0.16), roll.of(44, 56)]), order: roll.pick(["leaf", "scroll"]) }),
    raise(b, plan) {
      const { ctx, h, foot, stone, roll } = b;
      for (const [x, turn, r] of plan.all) b.turned(x, h - foot - r * 0.9, turn, () => {
        const g = b.down(-r, r, [[0, tone(stone, 1.24)], [0.45, tone(stone, 0.92)], [1, tone(stone, 0.42)]]);
        b.form((c) => { c.rect(-42, -r, 84, r * 2); c.ellipse(42, 0, r * 0.34, r, 0, -Math.PI / 2, Math.PI / 2); }, g, 0.5);
        for (let i = 1; i < 9; i += 1) { const y = -Math.cos(i / 9 * Math.PI) * r;
          P.line(ctx, [[-42, y], [42 + Math.sin(i / 9 * Math.PI) * r * 0.34, y]], 2, css(tone(stone, 0.45), 0.55));
            P.line(ctx, [[-42, y + 2], [42, y + 2]], 1, css(tone(stone, 1.4), 0.4)); }
        b.form((c) => c.ellipse(-42, 0, r * 0.34, r, 0, 0, TAU), b.down(-r, r, [[0, tone(stone, 1.02)], [1, tone(stone, 0.6)]]), 0.3);
        ctx.beginPath(); ctx.ellipse(-42, 0, r * 0.26, r * 0.78, 0, 0, TAU); ctx.lineWidth = 2; ctx.strokeStyle = css(tone(stone, 0.5), 0.6); ctx.stroke();
        P.disc(ctx, -42, 0, 5, css(tone(stone, 0.3)), 9);
      });
      b.turned(560, h - foot - 20, 0.42, () => b.form((c) => { c.moveTo(-54, 26); c.lineTo(54, 26); c.lineTo(66, -10); c.lineTo(66, -30);
        c.lineTo(-66, -30); c.lineTo(-66, -10); }, b.down(-30, 26, [[0, tone(stone, 1.3)], [0.3, tone(stone, 0.8)], [0.4, tone(stone, 1.1)],
          [1, tone(stone, 0.5)]]), 0.7));
      for (let i = 0; i < 9; i += 1) P.stone(ctx, roll.of(20, 620), h - foot + 14, roll.of(14, 54), roll.of(8, 26), { roll, colour: stone, moss: 0.5 });
      for (const [x, , r] of plan.all) b.weed(x + roll.near(20), r * 1.86, 0, [104, 124, 78], 0.9);
      P.fade(ctx, b.w, h, 10);
    },
  };
  const jars = {
    size: [420, 210], foot: 34, gap: 0,
    plan: (roll) => ({ all: [[70, 1.25, 1], [170, 0.02, 1.15], [262, -0.16, 0.86], [346, -1.3, 1.02]].map(([x, turn, s]) => [x + roll.near(10),
      turn + roll.near(0.08), s * roll.of(0.9, 1.08), roll.pick([[186, 116, 78], [170, 124, 88], [156, 100, 74], [196, 148, 104]])]) }),
    raise(b, plan) {
      const { ctx, m, h, foot, roll } = b;
      for (const [x, turn, s, colour] of plan.all) b.turned(x, h - foot - (Math.abs(turn) > 1 ? 30 : 58) * s, turn, () => {
        for (const side of [-1, 1]) { ctx.beginPath(); ctx.moveTo(side * 11, -56); ctx.bezierCurveTo(side * 38, -60, side * 36, -34, side * 27, -22);
          ctx.lineWidth = 6; ctx.strokeStyle = css(tone(colour, side < 0 ? 1 : 0.6)); ctx.stroke(); }
        b.form((c) => { c.moveTo(-12, -68); c.quadraticCurveTo(-9, -44, -32, -22); c.quadraticCurveTo(-40, 24, -9, 60); c.lineTo(9, 60);
          c.quadraticCurveTo(40, 24, 32, -22); c.quadraticCurveTo(9, -44, 12, -68); },
            b.across(-36, 36, [[0, tone(colour, 0.66)], [0.3, tone(colour, 1.28)], [0.6, tone(colour, 0.92)], [1, tone(colour, 0.4)]]), 0.4);
        for (const y of [-20, 14]) { ctx.beginPath(); for (let i = 0; i <= 20; i += 1) {
          const u = i / 10 - 1; ctx.lineTo(u * 33, y + Math.sin(i * 1.25) * 4 + (1 - u * u) * 4); } ctx.lineWidth = 2.4;
            ctx.strokeStyle = css([48, 40, 40], 0.75); ctx.stroke(); m.beginPath(); for (let i = 0; i <= 20; i += 1) {
              const u = i / 10 - 1; m.lineTo(u * 33, y + Math.sin(i * 1.25) * 4 + (1 - u * u) * 4); } m.lineWidth = 2.6; m.strokeStyle = "rgb(210,0,0)"; m.stroke(); }
        P.disc(ctx, 0, -68, 15, css(tone(colour, 1.15)), 5); P.disc(ctx, 0, -68, 10, css([34, 28, 30]), 3);
      }, s);
      for (let i = 0; i < 7; i += 1) P.stone(ctx, roll.of(20, 400), h - foot + 12, roll.of(14, 44), roll.of(8, 20), { roll, colour: [150, 142, 120],
        moss: 0.5 });
      P.fade(ctx, b.w, h, 8);
    },
  };

  // --- far off ---------------------------------------------------------------------------
  //: A town on a hill: a hundred houses in rows, lamps for each, a dome or a tower where it is highest. No mason: it is
  //: far enough for a front, a side and a roof each.
  const town = (kind) => (ctx, roll, w, h) => {
    const mask = P.cloth(w, h, Math.max(0.05, (ctx.getTransform?.().a || 1) * 0.8));
    const m = mask.ctx;
    const line = P.wave(roll, 0.003, 4);
    const hill = (x) => h - 60 - P.inner(x, w, 0, 420) * (kind === "low" ? 80 : 190) * clamp(0.62 + 0.5 * line(x), 0.1, 1.1);
    const stone = [178, 176, 164];
    P.land(ctx, w, h, (x) => hill(x) + 6, { colour: [120, 122, 108], foot: [92, 100, 92], roll, strokes: 0.6 });
    const window = (c, x, y, a, b) => { ctx.fillStyle = css(tone(c, 0.36)); ctx.beginPath(); ctx.roundRect(x, y, a, b, [a / 2, a / 2, 0, 0]);
      ctx.fill(); m.fillStyle = `rgba(255,0,0,${roll.of(0.3, 1)})`; m.fillRect(x - 0.6, y - 0.6, a + 1.2, b + 1.2); };
    //: A house: one or two floors with a few arched windows, and a roof of its own kind.
    const block = (x, y, wide, tall, c) => {
      ctx.fillStyle = css(c); ctx.fillRect(x, y - tall, wide, tall);
      const g = ctx.createLinearGradient(x, 0, x + wide, 0);
      g.addColorStop(0.5, css(tone(c, 0.7), 0)); g.addColorStop(1, css(tone(c, 0.5)));
      ctx.fillStyle = g; ctx.fillRect(x, y - tall, wide, tall);
      const kind = roll();
      if (kind < 0.42) { P.shape(ctx, css(tone(c, 0.82)), () => { ctx.moveTo(x - 3, y - tall); ctx.lineTo(x + wide / 2, y - tall - wide * 0.26);
        ctx.lineTo(x + wide + 3, y - tall); }); P.line(ctx, [[x - 3, y - tall], [x + wide / 2, y - tall - wide * 0.26]], 2, css(tone(c, 1.45))); }
      else if (kind < 0.54 && wide < 34) { P.shape(ctx, css(tone(c, 1.02)), () => {
        ctx.moveTo(x, y - tall); ctx.bezierCurveTo(x + 2, y - tall - wide * 0.6, x + wide - 2, y - tall - wide * 0.6, x + wide, y - tall); }); }
      else { ctx.fillStyle = css(tone(c, 1.4)); ctx.fillRect(x - 2, y - tall - 3, wide + 4, 3.4); }
      const n = Math.max(1, Math.round(wide / 17));
      for (let wy = y - tall + 9; wy < y - 10; wy += 22) for (let i = 0; i < n; i += 1) if (roll() < 0.7) window(c, x + (i + 0.5) * wide / n - 2.4, wy, 4.8, 9);
    };
    const temple = (x, y, s) => {
      ctx.fillStyle = css(tone(stone, 0.5)); ctx.fillRect(x - 44 * s, y - 46 * s, 88 * s, 46 * s);
      for (let i = 0; i < 7; i += 1) { ctx.fillStyle = css(tone(stone, 1.15 - i * 0.06)); ctx.fillRect(x - 46 * s + i * 14 * s, y - 46 * s, 7 * s, 46 * s); }
      P.shape(ctx, css(stone), () => { ctx.moveTo(x - 54 * s, y - 46 * s); ctx.lineTo(x - 54 * s, y - 58 * s); ctx.lineTo(x, y - 84 * s);
        ctx.lineTo(x + 54 * s, y - 58 * s); ctx.lineTo(x + 54 * s, y - 46 * s); });
      P.line(ctx, [[x - 54 * s, y - 58 * s], [x, y - 84 * s], [x + 54 * s, y - 58 * s]], 3, css(tone(stone, 1.4)));
      m.fillStyle = "rgba(255,0,0,0.9)"; m.fillRect(x - 38 * s, y - 36 * s, 76 * s, 34 * s);
    };
    const domed = (x, y, r, tall) => {
      const g = ctx.createLinearGradient(x - r, 0, x + r, 0);
      for (const [a, by] of [[0, 0.7], [0.3, 1.24], [1, 0.42]]) g.addColorStop(a, css(tone(stone, by)));
      ctx.fillStyle = g; ctx.fillRect(x - r, y - tall, r * 2, tall + 10);
      for (let i = 0; i < 6; i += 1) { ctx.fillStyle = css(tone(stone, 0.36)); ctx.fillRect(x - r * 0.84 + i * r * 0.3, y - tall * 0.72, r * 0.13,
        tall * 0.5); m.fillStyle = "rgb(255,0,0)"; m.fillRect(x - r * 0.84 + i * r * 0.3, y - tall * 0.72, r * 0.13, tall * 0.5); }
      P.shape(ctx, g, () => { ctx.moveTo(x - r * 1.05, y - tall); ctx.bezierCurveTo(x - r, y - tall - r * 1.2, x + r, y - tall - r * 1.2,
        x + r * 1.05, y - tall); });
      P.line(ctx, [[x, y - tall - r * 0.88], [x, y - tall - r * 1.3]], 2.4, css(GOLD)); P.disc(m, x, y - tall - r * 1.3, 4, "rgb(255,0,0)");
    };
    for (let row = 0; row < 9; row += 1) for (let x = 90 + roll() * 40; x < w - 130;) {
      const base = hill(x + 16) + 12 + row * 15;
      const [wide, tall] = [roll.of(20, 58), roll.of(15, 38)];
      if (roll() < 0.62 && base < h - 6 && P.inner(x, w, 60, 200) > 0.2) block(x, base, wide, tall * (roll() < 0.3 ? 0.5 : 1),
        tone(mix(stone, roll.pick([[190, 160, 132], [150, 170, 166], [196, 186, 150]]), 0.4), 0.72 + row * 0.045));
      x += wide + roll.of(-4, 26);
    }
    const best = list(40, (i) => 260 + i * (w - 520) / 40).sort((p, q) => hill(p) - hill(q));
    if (kind === "dome") domed(best[0], hill(best[0]) + 16, 58, 74); else if (kind === "temple") temple(best[0], hill(best[0]) + 12, 1.5);
      else if (kind === "tower") { const [x, y] = [best[0], hill(best[0])]; for (const [r, from, to] of [[25, -16, 44], [19, 40, 84], [13, 80, 112]]) {
        P.shape(ctx, css(tone(stone, 0.95)), () => { ctx.moveTo(x - r, y - from); ctx.lineTo(x - r * 0.84, y - to); ctx.lineTo(x + r * 0.84, y - to);
          ctx.lineTo(x + r, y - from); }); ctx.fillStyle = css(tone(stone, 0.5), 0.6); ctx.fillRect(x + r * 0.2, y - to, r * 0.7, to - from);
            ctx.fillStyle = css(tone(stone, 1.4)); ctx.fillRect(x - r, y - to - 3, r * 2, 5); window(stone, x - 3, y - to + 10, 6, 13); } domed(x,
              y - 110, 11, 16); }
    const other = best.find((x) => Math.abs(x - best[0]) > 300) || best[9];
    if (kind !== "low") { if (roll() < 0.5) domed(other, hill(other) + 20, 34, 46); else temple(other, hill(other) + 16, 0.9); }
    P.feather(ctx, w, h, 60); P.feather(m, w, h, 60);
    return mask.canvas;
  };
  //: What is only a shape in the haze: towers, domes, a mountain with steps up it.
  const skyline = (ctx, roll, w, h) => {
    const c = [150, 158, 156];
    const g = ctx.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, css(tone(c, 1.2))); g.addColorStop(1, css(tone(c, 0.8)));
    const line = P.wave(roll, 0.0024, 4);
    P.shape(ctx, g, () => { ctx.moveTo(0, h); for (let x = 0; x <= w; x += 12) ctx.lineTo(x, h - 40 - P.inner(x, w, 0, 420) * 70
      * clamp(0.6 + line(x))); ctx.lineTo(w, h); });
    const foot = h - 40;
    const lit = css(tone(c, 1.4), 0.55);
    //: One storey of a tower: narrower above than below, with a cornice, lit from one side.
    const storey = (x, r, y0, y1, cap = 1.16) => { P.shape(ctx, g, () => { ctx.moveTo(x - r, y0); ctx.lineTo(x - r * 0.86, y1);
      ctx.lineTo(x + r * 0.86, y1); ctx.lineTo(x + r, y0); }); ctx.fillRect(x - r * cap, y1 - r * 0.12, r * cap * 2, r * 0.2 + 2);
        P.line(ctx, [[x - r, y0], [x - r * 0.86, y1]], 2.4, lit); };
    const cupola = (x, r, y, high = 1) => { P.shape(ctx, g, () => { ctx.moveTo(x - r, y); ctx.bezierCurveTo(x - r * 1.02, y - r * 1.2 * high,
      x + r * 1.02, y - r * 1.2 * high, x + r, y); }); P.line(ctx, [[x, y - r * 0.8 * high], [x, y - r * 1.5 * high]], 2.6, g); ctx.beginPath();
        ctx.arc(x - r * 0.1, y, r * 0.86, Math.PI * 1.04, Math.PI * 1.44); ctx.lineWidth = 2.4; ctx.strokeStyle = lit; ctx.stroke(); };
    const kinds = [
      (x, r, t) => { storey(x, r, foot, foot - t * 0.5); storey(x, r * 0.72, foot - t * 0.5, foot - t * 0.82); storey(x, r * 0.46, foot - t * 0.82,
        foot - t); cupola(x, r * 0.4, foot - t, 1.2); },
      (x, r, t) => { storey(x, r * 1.5, foot, foot - t * 0.42, 1.08); for (let i = 0; i < 7; i += 1) ctx.fillRect(x - r * 1.2 + i * r * 0.38,
        foot - t * 0.6, r * 0.14, t * 0.2); ctx.fillRect(x - r * 1.35, foot - t * 0.62, r * 2.7, t * 0.05); cupola(x, r * 1.26, foot - t * 0.62); },
      (x, r, t) => { storey(x, r * 0.5, foot, foot - t * 1.05); P.shape(ctx, g, () => { ctx.moveTo(x - r * 0.52, foot - t * 1.05);
        ctx.lineTo(x, foot - t * 1.05 - r * 2.2); ctx.lineTo(x + r * 0.52, foot - t * 1.05); }); },
      (x, r, t) => { for (let i = 0; i < 6; i += 1) storey(x, r * (2.5 - i * 0.38), foot - i * t * 0.12, foot - (i + 1) * t * 0.12, 1.02);
        ctx.fillRect(x - r * 0.4, foot - t * 0.94, r * 0.8, t * 0.24); P.shape(ctx, g, () => { ctx.moveTo(x - r * 0.52, foot - t * 0.93);
          ctx.lineTo(x, foot - t * 1.03); ctx.lineTo(x + r * 0.52, foot - t * 0.93); }); },
    ];
    const deck = Math.floor(roll() * 4);
    for (let i = 0; i < 11; i += 1) kinds[(deck + i * 3 + (roll() < 0.3 ? 1 : 0)) % 4](190 + i * (w - 380) / 10 + roll.near(30), roll.of(22, 40),
      roll.of(110, 250) * (0.5 + 0.7 * Math.sin((i + 0.5) / 11 * Math.PI)));
    //: The great aqueduct that crosses all of it.
    const [from, to, top] = [roll.of(200, 700), roll.of(900, 1500), foot - roll.of(84, 128)];
    ctx.fillRect(from, top, to - from, 10);
    for (let x = from; x <= to; x += 44) { ctx.fillRect(x, top, 9, foot - top); P.shape(ctx, g, () => { ctx.moveTo(x, top); ctx.lineTo(x + 53, top);
      ctx.lineTo(x + 53, top + 34); ctx.arc(x + 26, top + 34, 18, 0, Math.PI, true); ctx.lineTo(x, top + 34); }); }
    P.feather(ctx, w, h, 60);
  };

  // --- the ground and the glass ----------------------------------------------------------
  //: One square of the paving, that goes on in all four directions: how light it is (red), what is laid in it in gold (green).
  function paving(ctx, roll, w) {
    ctx.fillStyle = "rgb(96,0,0)"; ctx.fillRect(0, 0, w, w);
    const n = 5;
    const s = w / n;
    const wrap = (x, y, wide, draw) => { for (const by of [0, -w]) if (x + wide + by > 0 && x + by < w) { ctx.save(); ctx.translate(x + by, y);
      draw(); ctx.restore(); } };
    for (let row = 0; row < n; row += 1) for (let i = 0, x = roll() * 100, left = w; i < 5; i += 1) {
      const wide = i < 4 ? left / (5 - i) * roll.of(0.76, 1.24) : left;
      left -= wide;
      const v = roll.of(172, 206);
      const cracked = roll() < 0.22;
      wrap(x, row * s, wide, () => {
        ctx.fillStyle = `rgb(${v},0,0)`; ctx.beginPath(); ctx.roundRect(1.5, 1.5, wide - 3, s - 3, 4); ctx.fill();
        ctx.fillStyle = `rgb(${v + 30},0,0)`; ctx.fillRect(4, 1.5, wide - 8, 2.4);
        ctx.fillStyle = `rgb(${v - 36},0,0)`; ctx.fillRect(4, s - 4.4, wide - 8, 2.4);
        for (let i = 0; i < 30; i += 1) P.disc(ctx, roll.of(6, wide - 6), roll.of(6, s - 6), roll.of(0.6, 3.4),
          `rgba(${roll() < 0.6 ? v - 40 : v + 24},0,0,0.42)`);
        if (cracked) P.line(ctx, [[wide * 0.3, 4], [wide * 0.36 + roll.near(9), s * 0.4], [wide * 0.5, s * 0.6], [wide * 0.44, s - 4]], 1.8,
          `rgba(${v - 84},0,0,0.8)`);
      });
      x += wide;
    }
  }
  //: The round of mosaic in a square: a sun, a ship of rays, an octopus, a compass, as gold and glass on the floor.
  const seal = (kind) => (ctx, roll, w) => {
    const c = w / 2;
    const [blue, deep, white, red] = [[58, 122, 150], [34, 74, 104], [220, 212, 190], [176, 82, 62]];
    ctx.translate(c, c);
    P.disc(ctx, 0, 0, c - 3, css(white)); P.disc(ctx, 0, 0, c * 0.95, css(deep)); P.disc(ctx, 0, 0, c * 0.79, css(white));
      P.disc(ctx, 0, 0, c * 0.76, css(blue));
    for (let i = 0; i < 26; i += 1) { ctx.save(); ctx.rotate(i / 26 * TAU); ctx.beginPath(); ctx.arc(0, -c * 0.87, c * 0.05, Math.PI * 0.9,
      TAU * 0.98); ctx.arc(c * 0.02, -c * 0.865, c * 0.026, 0, Math.PI * 1.2); ctx.lineWidth = c * 0.02; ctx.strokeStyle = css(GOLD); ctx.stroke();
        ctx.restore(); }
    if (kind === 0) for (let i = 0; i < 16; i += 1) { ctx.save(); ctx.rotate(i / 16 * TAU); P.shape(ctx, css(i % 2 ? GOLD : white), () => {
      ctx.moveTo(-c * 0.07, -c * 0.24); ctx.quadraticCurveTo(c * 0.06, -c * 0.5, 0, -c * (i % 2 ? 0.56 : 0.72)); ctx.quadraticCurveTo(-c * 0.01,
        -c * 0.44, c * 0.07, -c * 0.24); }); ctx.restore(); }
    else if (kind === 1) {
      for (let i = 0; i < 8; i += 1) { ctx.save(); ctx.rotate(i / 8 * TAU + 0.2); ctx.beginPath(); for (let k = 0; k <= 30; k += 1) {
        const t = k / 30; ctx.lineTo(Math.sin(t * 5) * c * 0.13 * t, -c * (0.14 + t * 0.54)); } ctx.lineWidth = c * 0.06; ctx.lineCap = "round";
          ctx.strokeStyle = css(red); ctx.stroke(); for (let k = 3; k < 28; k += 4) { const t = k / 30; P.disc(ctx, Math.sin(t * 5) * c * 0.13 * t,
            -c * (0.14 + t * 0.54), c * 0.014, css(GOLD)); } ctx.restore(); }
      P.disc(ctx, 0, 0, c * 0.2, css(red)); for (const s of [-1, 1]) { P.disc(ctx, s * c * 0.08, 0, c * 0.05, css(white));
        P.disc(ctx, s * c * 0.08, 0, c * 0.025, css(deep)); }
    } else for (let i = 0; i < 8; i += 1) { ctx.save(); ctx.rotate(i / 8 * TAU); const r = c * (i % 2 ? 0.46 : 0.72);
      P.shape(ctx, css(i % 2 ? white : GOLD), () => { ctx.moveTo(0, -r); ctx.lineTo(c * 0.09, -c * 0.16); ctx.lineTo(0, 0); });
        P.shape(ctx, css(i % 2 ? tone(white, 0.6) : tone(GOLD, 0.6)), () => { ctx.moveTo(0, -r); ctx.lineTo(-c * 0.09, -c * 0.16); ctx.lineTo(0, 0);
          }); ctx.restore(); }
    P.disc(ctx, 0, 0, c * (kind === 1 ? 0.0 : 0.16), css(GOLD)); P.disc(ctx, 0, 0, c * (kind === 1 ? 0 : 0.1), css(red));
    //: Every stone of it has its own joint, and some are lost.
    for (let r = c * 0.06; r < c; r += c * 0.03) { ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.lineWidth = 1; ctx.strokeStyle = "rgba(30,40,46,0.4)"; ctx.stroke(); }
    for (let i = 0; i < 80; i += 1) { ctx.save(); ctx.rotate(i / 80 * TAU); P.line(ctx, [[0, -c * 0.3], [0, -c]], 1, "rgba(30,40,46,0.35)"); ctx.restore(); }
    ctx.globalCompositeOperation = "destination-out";
    for (let i = 0; i < 9; i += 1) { const [a, d] = [roll() * TAU, c * roll.of(0.5, 1.05)]; for (let k = 0; k < 9; k += 1) P.disc(ctx, Math.cos(a) * d
      + roll.near(c * 0.1), Math.sin(a) * d + roll.near(c * 0.1), roll.of(4, c * 0.07), "rgba(0,0,0,0.8)"); }
    ctx.globalCompositeOperation = "source-over";
  };
  //: What took the street over: a bank of stone with everything on it that builds: fans like lace, plates, tubes, brains, soft fingers.
  const REEF = [[222, 104, 88], [236, 152, 84], [198, 96, 146], [146, 104, 186], [226, 190, 92], [94, 164, 170], [230, 138, 150]];
  function lace(ctx, roll, x, y, r, c) {
    const twig = (px, py, a, long, thick) => {
      const [nx, ny] = [px + Math.cos(a) * long, py + Math.sin(a) * long];
      ctx.beginPath(); ctx.moveTo(px, py); ctx.quadraticCurveTo((px + nx) / 2 + roll.near(long * 0.16), (py + ny) / 2, nx, ny); ctx.lineWidth = thick;
        ctx.strokeStyle = css(tone(c, 0.72 + 0.5 * (1 - thick / 9) + 0.16 * Math.cos(a + 2.4))); ctx.stroke();
      if (long > r * 0.075) for (const d of [-0.42, 0.06, 0.46]) if (roll() < 0.86) twig(nx, ny, a + d + roll.near(0.12), long * roll.of(0.66, 0.84),
        Math.max(1.1, thick * 0.62));
    };
    ctx.lineCap = "round";
    twig(x, y, -Math.PI / 2 + roll.near(0.2), r * 0.27, 8);
  }
  function plate(ctx, roll, x, y, r, c) {
    P.line(ctx, [[x, y], [x + roll.near(6), y - r * 0.5]], r * 0.22, css(tone(c, 0.5)));
    for (let i = 0; i < 3; i += 1) { const [w, py] = [r * (1 - i * 0.24), y - r * (0.42 + i * 0.26)]; const g = ctx.createLinearGradient(x - w, 0,
      x + w, 0); g.addColorStop(0, css(tone(c, 1.05))); g.addColorStop(0.34, css(tone(c, 1.36))); g.addColorStop(1, css(tone(c, 0.62)));
        P.disc(ctx, x + i * 5, py + w * 0.1, w, css(tone(c, 0.4)), w * 0.18); P.disc(ctx, x + i * 5, py, w, g, w * 0.15);
          for (let k = 0; k < 34; k += 1) { const a = roll() * TAU; P.disc(ctx, x + i * 5 + Math.cos(a) * w * 0.94, py + Math.sin(a) * w * 0.14, 2.2,
            css(tone(c, 1.55))); } }
  }
  function brain(ctx, roll, x, y, r, c) {
    const g = ctx.createRadialGradient(x - r * 0.35, y - r * 0.9, r * 0.1, x, y - r * 0.4, r * 1.1);
    g.addColorStop(0, css(tone(c, 1.45))); g.addColorStop(0.5, css(c)); g.addColorStop(1, css(tone(c, 0.4)));
    ctx.save(); ctx.beginPath(); ctx.ellipse(x, y - r * 0.4, r, r * 0.8, 0, 0, TAU); ctx.fillStyle = g; ctx.fill(); ctx.clip();
    for (let i = 0; i < r * 1.5; i += 1) { let [px, py, a] = [x + roll.near(r), y - r * 0.4 + roll.near(r * 0.8), roll() * TAU]; ctx.beginPath();
      ctx.moveTo(px, py); for (let k = 0; k < 6; k += 1) { a += roll.near(1); px += Math.cos(a) * 4.4; py += Math.sin(a) * 3.6; ctx.lineTo(px, py);
        } ctx.lineWidth = 1.7; ctx.strokeStyle = css(tone(c, 0.5), 0.55); ctx.stroke(); }
    ctx.restore();
  }
  function tubes(ctx, roll, x, y, r, c) {
    for (const i of [2, 0, 4, 1, 3]) { const [px, t, w] = [x + (i - 2) * r * 0.3, r * roll.of(0.8, 1.7), r * roll.of(0.13, 0.2)]; const lean = (i - 2)
      * r * 0.1; const g = ctx.createLinearGradient(px - w, 0, px + w, 0); g.addColorStop(0, css(tone(c, 0.9)));
        g.addColorStop(0.35, css(tone(c, 1.35))); g.addColorStop(1, css(tone(c, 0.5)));
          P.shape(ctx, g, () => { ctx.moveTo(px - w * 0.7, y); ctx.quadraticCurveTo(px - w + lean * 0.4, y - t * 0.6, px - w + lean, y - t);
            ctx.lineTo(px + w + lean, y - t); ctx.quadraticCurveTo(px + w + lean * 0.4, y - t * 0.6, px + w * 0.7, y); });
              P.disc(ctx, px + lean, y - t, w * 1.12, css(tone(c, 1.5)), w * 0.46); P.disc(ctx, px + lean, y - t + 1, w * 0.76, css(tone(c, 0.22)), w * 0.3); }
  }
  function fingers(ctx, roll, x, y, r, c) {
    for (let i = 0; i < 26; i += 1) { const a = -Math.PI / 2 + (i / 25 - 0.5) * 2.5 + roll.near(0.1); const long = r * roll.of(0.6, 0.95);
      const [nx, ny] = [x + Math.cos(a) * long, y + Math.sin(a) * long * 0.8]; ctx.beginPath(); ctx.moveTo(x + Math.cos(a) * 6, y);
        ctx.quadraticCurveTo(x + Math.cos(a) * long * 0.4, ny + 6, nx, ny); ctx.lineWidth = r * 0.085;
          ctx.strokeStyle = css(tone(c, 0.72 + 0.4 * roll())); ctx.stroke(); P.disc(ctx, nx, ny, r * 0.064, css(tone(c, 1.6))); }
  }
  function reef(ctx, roll, w, h) {
    const y = h - 20;
    const hump = (x) => y - 64 * P.inner(x, w, 30, 190) * (0.75 + 0.25 * Math.sin(x * 0.021 + 1));
    for (let i = 0; i < 22; i += 1) { const x = roll.of(60, w - 60); P.stone(ctx, x, mix(y, hump(x), roll()) + 12, roll.of(60, 130), roll.of(34, 62),
      { roll, colour: [150, 148, 134], moss: 0.7 }); }
    const colours = REEF.map((c) => mix(c, [150, 160, 160], 0.26)).sort(() => roll() - 0.5);
    const grows = [lace, plate, brain, tubes, fingers, lace, brain, fingers, plate, tubes, brain, fingers];
    const spots = list(12, (i) => ({ x: 90 + (i + roll.of(0.1, 0.9)) * (w - 180) / 12, grow: grows[(i * 5 + 3) % 12], back: roll() }));
    spots.sort((a, b) => b.back - a.back);
    for (const [i, { x, grow, back }] of spots.entries()) { const base = mix(y - 4, hump(x) + 12, back); const r = (grow === lace ? roll.of(170, 230)
      : grow === plate ? roll.of(44, 66) : grow === fingers ? roll.of(30, 48) : roll.of(28, 46)) * (0.75 + 0.35 * back); P.glow(ctx, x, base, r * 0.6,
        [10, 26, 34], 0.5); grow(ctx, roll, x, base, r, colours[i % 7]); }
    for (let i = 0; i < 16; i += 1) P.glow(ctx, 60 + i * (w - 120) / 15, y + 12, 46, [196, 186, 154], 0.55);
    P.fade(ctx, w, h, 22);
  }
  //: Close to the glass and out of focus: the thing drawn many times, a little beside itself.
  const blurred = (r, draw) => (ctx, roll, w, h) => {
    const own = P.cloth(w, h, Math.max(0.05, ctx.getTransform?.().a || 1));
    draw(own.ctx, roll, w, h);
    const n = 24;
    ctx.globalCompositeOperation = "lighter";
    ctx.globalAlpha = 1 / n;
    for (let i = 0; i < n; i += 1) { const [a, d] = [i * 2.4, r * Math.sqrt((i + 0.5) / n)]; ctx.drawImage(own.canvas, Math.cos(a) * d,
      Math.sin(a) * d, w, h); }
    ctx.globalCompositeOperation = "source-over";
    ctx.globalAlpha = 1;
  };
  //: What wakes at night shines on what is round it: a soft copy of the red of a mask goes in its blue, painted once.
  function shining(mask, soft = 12) {
    const [w, h] = [mask.width, mask.height];
    const small = Object.assign(document.createElement("canvas"), { width: Math.max(1, Math.round(w / soft)), height: Math.max(1, Math.round(h / soft)) });
    const blur = Object.assign(document.createElement("canvas"), { width: w, height: h });
    const [s, b, m] = [small.getContext("2d"), blur.getContext("2d", { willReadFrequently: true }), mask.getContext("2d")];
    s.fillRect(0, 0, small.width, small.height);
    s.imageSmoothingQuality = "high";
    s.drawImage(mask, 0, 0, small.width, small.height);
    b.imageSmoothingQuality = "high";
    b.drawImage(small, 0, 0, w, h);
    const [to, from] = [m.getImageData(0, 0, w, h), b.getImageData(0, 0, w, h).data];
    for (let i = 0; i < from.length; i += 4) { const glow = Math.min(255, from[i] * 1.5); to.data[i + 2] = glow;
      to.data[i + 3] = Math.max(to.data[i + 3], glow); }
    m.putImageData(to, 0, 0);
    return mask;
  }
  const mason = (ctx, roll, w, h, eye = 560) => P.mason(ctx, roll, w, h, { foot: 0, eye, stone: [186, 184, 170], fine: 0.3, deep: 700 });
  const NEAR = {
    column: [420, 1100, (ctx, roll, w, h) => { const b = mason(ctx, roll, w, h); b.box(20, 400, 0, 60, -40, 60); b.column(210, 60, 1140, 120, {
      order: "plain", flutes: 11 }); grown(b, 40, 380, 60, -40, 4); b.weather(); }],
    //: One side of a gate and the spring of its arch, broken off where the rest came down.
    arch: [820, 1100, (ctx, roll, w, h) => {
      const b = mason(ctx, roll, w, h);
      const [cx, cy, r] = [690, 560, 400];
      const end = roll.of(0.62, 0.9);
      b.box(20, 330, 0, 70, -40, 60);
      b.wall(60, 290, () => 690, { thick: 120, course: 86, block: 150 });
      b.box(40, 312, 690, 726, -30, 60);
      for (let i = 0; i < 7; i += 1) { const [a0, a1] = [Math.PI - i * end / 5, Math.PI - (i + 0.94) * end / 5];
        const [i0, o0] = [r, r + 170 - i * 9]; b.face([[a0, i0], [a0, o0], [a1, o0], [a1, i0]].map(([a, d]) => [cx + Math.cos(a) * d,
          h - 210 - cy + 130 - Math.sin(a) * d]), tone([186, 184, 170], 1.12 - i * 0.05 - (i % 2) * 0.06), 0.6); }
      grown(b, 60, 300, 726, -30, 5, 0); grown(b, 60, 300, 690, -34, 3, 5); b.weather();
    }],
    weed: [560, 900, (ctx, roll, w, h) => P.sea.kelp(4, [92, 104, 62])(ctx, roll, w, h)],
  };

  P.city.things = { head, hand, guard, ship, sphere, rowed, drums, jars };
  Object.assign(P.city, { town, skyline, paving, reef, shining, seal, blurred, NEAR, broken });
})();
