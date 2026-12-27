// screensaver-paint.js: the brushes of the screensaver's places (L-general-4650). Everything a scene shows is painted
// here in code, once, on canvases of its own: land, trees, reeds, stones, and one sheet of small things (birds, leaves,
// snow, sparks). Colours are those of a plain grey day; the stage puts the hour's light on them (screensaver-stage.js).
(() => {
  const TAU = Math.PI * 2;
  //: Numbers from a seed, so a place is the same place when its pictures are painted again (a lost WebGL context).
  function dice(seed) {
    let at = seed >>> 0 || 1;
    const roll = () => {
      at = (at + 0x6d2b79f5) >>> 0;
      let t = at;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    roll.of = (low, high) => low + roll() * (high - low);
    roll.pick = (list) => list[Math.floor(roll() * list.length)];
    //: Around nought, most of it near.
    roll.near = (reach = 1) => (roll() + roll() + roll() - 1.5) / 1.5 * reach;
    return roll;
  }
  const clamp = (v, low = 0, high = 1) => Math.min(high, Math.max(low, v));
  const ease = (a, b, v) => {
    const t = clamp((v - a) / (b - a));
    return t * t * (3 - 2 * t);
  };
  const mix = (a, b, t) => (Array.isArray(a) ? a.map((v, i) => v + (b[i] - v) * t) : a + (b - a) * t);
  const css = (colour, alpha = 1) => `rgba(${colour.map((v) => Math.round(clamp(v, 0, 255))).join(",")},${alpha})`;
  const tone = (colour, by) => colour.map((v) => v * by);
  //: A smooth line that never repeats within a scene: `bumps` a unit at its slowest, `folds` finer ones on it.
  function wave(roll, bumps = 0.004, folds = 4) {
    const parts = Array.from({ length: folds }, (_, i) => ({ f: bumps * 2.03 ** i * roll.of(0.85, 1.15), a: 0.5 ** i, p: roll() * 100 }));
    const whole = parts.reduce((sum, one) => sum + one.a, 0);
    return (x) => parts.reduce((sum, one) => sum + (Math.sin(x * one.f * TAU + one.p) * 0.6 + Math.sin(x * one.f * 1.618 * TAU + one.p * 2.7) * 0.4) * one.a, 0) / whole;
  }
  //: A canvas of so many units, `fine` pixels to each.
  function cloth(width, height, fine = 1, how = undefined) {
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(width * fine));
    canvas.height = Math.max(1, Math.round(height * fine));
    const ctx = canvas.getContext("2d", how);
    ctx.scale(fine, fine);
    ctx.lineCap = ctx.lineJoin = "round";
    return { canvas, ctx, width, height };
  }
  //: A canvas only records until something reads it, so a turn's clock saw none of a heavy painting's cost and the
  //: hand-over to the card paid it all in one frame (L-general-6801: the sky's clouds, 1.9 s at 4x). A dot of it read
  //: into another canvas paints what is recorded now. For a painter's own steps only: on the woods it cost half again.
  let dot = null;
  function raster(ctx) {
    dot ||= cloth(1, 1, 1, { willReadFrequently: true }).ctx;
    dot.drawImage(ctx.canvas, 0, 0, 1, 1, 0, 0, 1, 1);
    dot.getImageData(0, 0, 1, 1);
  }
  function line(ctx, points, width, colour) {
    ctx.beginPath();
    points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.lineWidth = width;
    ctx.strokeStyle = colour;
    ctx.stroke();
  }
  function shape(ctx, fill, draw) {
    ctx.beginPath();
    draw(ctx);
    ctx.fillStyle = fill;
    ctx.fill();
  }
  const disc = (ctx, x, y, r, fill, ry = r, turn = 0) => shape(ctx, fill, () => ctx.ellipse(x, y, Math.max(0.05, r), Math.max(0.05, ry), turn, 0, TAU));
  //: Light from one spot to nothing.
  function glow(ctx, x, y, r, colour, alpha = 1, inner = 0) {
    const g = ctx.createRadialGradient(x, y, r * inner, x, y, r);
    for (const [at, share] of [[0, 1], [0.25, 0.62], [0.5, 0.27], [0.75, 0.08], [1, 0]]) g.addColorStop(at, css(colour, alpha * share));
    ctx.fillStyle = g;
    ctx.fillRect(x - r, y - r, r * 2, r * 2);
  }

  //: The last of a picture's foot let go into what is under it: reeds into water, a hill into mist.
  function fade(ctx, width, height, deep) {
    const g = ctx.createLinearGradient(0, height - deep, 0, height);
    g.addColorStop(0, "rgba(0,0,0,0)");
    g.addColorStop(1, "#000");
    ctx.globalCompositeOperation = "destination-out";
    ctx.fillStyle = g;
    ctx.fillRect(-10, height - deep, width + 20, deep + 10);
    ctx.globalCompositeOperation = "source-over";
  }

  // --- land ------------------------------------------------------------------------------
  //: Ground from `top(x)` down to the cloth's foot: lighter along its crest, darker below, brushed along its fall.
  function land(ctx, width, height, top, { colour, foot = tone(colour, 0.55), roll, strokes = 1, grain = 1, step = 4 }) {
    const outline = () => {
      ctx.beginPath();
      ctx.moveTo(-5, height + 5);
      for (let x = -5; x <= width + 5; x += step) ctx.lineTo(x, top(x));
      ctx.lineTo(width + 5, height + 5);
      ctx.closePath();
    };
    let high = height;
    for (let x = 0; x <= width; x += 20) high = Math.min(high, top(x));
    const g = ctx.createLinearGradient(0, high, 0, height);
    g.addColorStop(0, css(colour));
    g.addColorStop(1, css(foot));
    outline();
    ctx.fillStyle = g;
    ctx.fill();
    ctx.save();
    outline();
    ctx.clip();
    const many = Math.round(width * (height - high) / 260 * strokes);
    for (let i = 0; i < many; i += 1) {
      const x = roll.of(-10, width + 10);
      const down = roll() ** 1.6 * (height - high);
      const y = top(x) + down;
      const slope = (top(x + 6) - top(x - 6)) / 12;
      const long = roll.of(4, 22) * (1 + down / 200);
      const bright = roll.near(0.28 * grain) + 0.12 * (1 - down / (height - high + 1));
      line(ctx, [[x - long, y - long * slope], [x, y + roll.near(1.5)], [x + long, y + long * slope]], roll.of(0.8, 2.6) * (1 + down / 260), css(tone(mix(colour, foot, clamp(down / (height - high))), 1 + bright), roll.of(0.12, 0.4)));
    }
    ctx.restore();
  }
  //: A far wood: hundreds of small tops along a crest, so an edge is trees and not a line.
  function wood(ctx, width, top, { colour, roll, tall = 26, gap = 7, pines = 0.6 }) {
    for (let x = -10; x < width + 10; x += roll.of(gap * 0.4, gap * 1.5)) {
      const y = top(x) + 4;
      const h = tall * roll.of(0.5, 1.15);
      const shade = css(tone(colour, roll.of(0.72, 1.2)));
      if (roll() < pines) {
        shape(ctx, shade, () => {
          ctx.moveTo(x, y - h);
          for (let i = 1; i <= 4; i += 1) {
            ctx.lineTo(x + h * 0.055 * i + roll.near(1), y - h + h * 0.24 * i);
            ctx.lineTo(x + h * 0.03 * i, y - h + h * 0.24 * i - 1);
          }
          ctx.lineTo(x, y + 3);
          for (let i = 4; i >= 1; i -= 1) {
            ctx.lineTo(x - h * 0.03 * i, y - h + h * 0.24 * i - 1);
            ctx.lineTo(x - h * 0.055 * i + roll.near(1), y - h + h * 0.24 * i);
          }
        });
      } else for (let i = 0; i < 5; i += 1) disc(ctx, x + roll.near(h * 0.3), y - h * roll.of(0.2, 0.75), h * roll.of(0.14, 0.27), shade);
    }
  }

  // --- trees and plants --------------------------------------------------------------------
  //: A limb that tapers and bends; gives back its end.
  function limb(ctx, x, y, turn, long, thick, colour, roll, bend = 0.3) {
    let [px, py, a] = [x, y, turn];
    const steps = Math.max(3, Math.round(long / 9));
    for (let i = 0; i < steps; i += 1) {
      a += roll.near(bend / 3);
      const [nx, ny] = [px + Math.cos(a) * long / steps, py + Math.sin(a) * long / steps];
      const w = thick * (1 - i / steps * 0.62);
      line(ctx, [[px, py], [nx, ny]], w, css(colour));
      line(ctx, [[px - w * 0.22, py], [nx - w * 0.22, ny]], w * 0.32, css(tone(colour, 1.45), 0.5));
      [px, py] = [nx, ny];
    }
    return [px, py, a];
  }
  //: A mass of leaves: dabs, the ones under dark and few to the light, as an eye reads a tree against the sky.
  //: On a small picture a leaf is a pixel and a half at least: under that they were thousands of dabs nobody can tell apart.
  function leaves(ctx, x, y, r, { colour, roll, dab: asked = 3.4, many = 1, flat = 0.78 }) {
    const dab = Math.max(asked, Math.min(r / 3, 1.5 / Math.abs(ctx.getTransform().a || 1)));
    const n = Math.round(r * r / (dab * dab) * 2.1 * many);
    for (let i = 0; i < n; i += 1) {
      const k = i / n;
      const a = roll() * TAU;
      const d = Math.sqrt(roll()) * r;
      const [dx, dy] = [Math.cos(a) * d, Math.sin(a) * d * flat];
      const light = clamp(0.5 - (dy + dx * 0.45) / r * 0.55 + roll.near(0.18));
      if (k > 0.55 && light < 0.42) continue;
      disc(ctx, x + dx - k * r * 0.05, y + dy - k * r * 0.07, dab * roll.of(0.6, 1.25), css(tone(colour, 0.42 + light * (0.5 + k * 0.55)), 0.92), dab * roll.of(0.35, 0.7), roll() * 3);
    }
  }
  function broadleaf(ctx, x, y, h, { colour = [88, 122, 62], bark = [82, 68, 58], roll, many = 1, lean = 0 }) {
    const trunk = h * 0.42;
    const tips = [];
    const [tx, ty] = limb(ctx, x, y, -Math.PI / 2 + lean, trunk, h * 0.062, bark, roll, 0.16);
    for (let i = 0; i < 7; i += 1) tips.push(limb(ctx, tx, ty + roll.of(0, trunk * 0.3), -Math.PI / 2 + lean + (i - 3) * 0.36 + roll.near(0.15), h * roll.of(0.2, 0.36), h * 0.026, bark, roll, 0.35));
    for (const [bx, by] of tips) leaves(ctx, bx, by, h * roll.of(0.13, 0.19), { colour: tone(colour, roll.of(0.86, 1.1)), roll, dab: h * 0.0115, many });
    leaves(ctx, tx + lean * h * 0.3, y - h * 0.76, h * 0.23, { colour, roll, dab: h * 0.0115, many });
  }
  function pine(ctx, x, y, h, { colour = [62, 92, 70], bark = [74, 60, 52], roll }) {
    line(ctx, [[x, y], [x + roll.near(h * 0.01), y - h * 0.94]], h * 0.024, css(bark));
    const tiers = Math.round(h / 9) + 5;
    for (let i = 0; i < tiers; i += 1) {
      const t = i / tiers;
      const ty = y - h * 0.09 - (1 - t) ** 0.9 * h * 0.86;
      const half = h * (0.025 + 0.2 * t ** 0.86) * roll.of(0.8, 1.12);
      for (const side of [-1, 1]) {
        const n = 4 + Math.round(half / 5);
        for (let k = 0; k < n; k += 1) {
          const u = k / n;
          const bx = x + side * half * u;
          const by = ty + half * 0.34 * u + roll.near(h * 0.006);
          const light = side < 0 ? 1.12 : 0.76;
          line(ctx, [[bx, by], [bx + side * h * 0.018, by + h * roll.of(0.008, 0.03)]], h * 0.011, css(tone(colour, light * roll.of(0.6, 1.25) * (0.75 + 0.35 * (1 - t))), 0.95));
        }
      }
    }
  }
  //: Grass and its like: blades from a line, each its own bend and shade. `heads` are flowers or seeds, chance by blade.
  function blades(ctx, width, base, { colour, roll, tall = 40, many = 1, lean = 0.2, wide = 1.7, heads = 0, head = null, tipped = 1.35 }) {
    const n = Math.round(width * 0.42 * many);
    for (let i = 0; i < n; i += 1) {
      const x = roll() * width;
      const y = base(x) + roll.of(0, 5);
      const h = tall * roll.of(0.35, 1.1);
      const bend = roll.near(lean) * h + lean * h * 0.15;
      const shade = tone(colour, roll.of(0.55, 1.3));
      const w = wide * roll.of(0.6, 1.3);
      const g = ctx.createLinearGradient(0, y, 0, y - h);
      g.addColorStop(0, css(tone(shade, 0.6)));
      g.addColorStop(1, css(tone(shade, tipped)));
      shape(ctx, g, () => {
        ctx.moveTo(x - w, y + 2);
        ctx.quadraticCurveTo(x - w * 0.4 + bend * 0.15, y - h * 0.6, x + bend, y - h);
        ctx.quadraticCurveTo(x + w * 0.8 + bend * 0.15, y - h * 0.5, x + w, y + 2);
      });
      if (head && roll() < heads) head(ctx, x + bend, y - h, roll);
    }
  }
  const bloom = (colours, r = 3.4) => (ctx, x, y, roll) => {
    const colour = roll.pick(colours);
    const turn = roll() * TAU;
    for (let i = 0; i < 5; i += 1) disc(ctx, x + Math.cos(turn + i * TAU / 5) * r * 0.62, y + Math.sin(turn + i * TAU / 5) * r * 0.5, r * 0.56, css(tone(colour, roll.of(0.85, 1.12))), r * 0.42, turn + i * TAU / 5);
    disc(ctx, x, y, r * 0.28, css([226, 184, 92]));
  };
  const mace = (ctx, x, y, roll) => {
    line(ctx, [[x, y + 2], [x, y - 20]], 1, css([120, 104, 74]));
    line(ctx, [[x, y], [x + roll.near(1), y - 13]], 4.6, css([104, 70, 48]));
    line(ctx, [[x - 1, y - 1], [x - 1, y - 12]], 1.4, css([150, 108, 76], 0.7));
  };
  const seeds = (ctx, x, y, roll) => {
    for (let i = 0; i < 9; i += 1) line(ctx, [[x + roll.near(1), y + i * 2.2 - 4], [x + (i % 2 ? 3 : -3), y + i * 2.2 - 8]], 1.3, css([196, 176, 128], 0.9));
  };
  //: A stone with a lit top, a dark foot, moss or lichen on it.
  function stone(ctx, x, y, w, h, { colour = [128, 126, 122], roll, moss = 0.4 }) {
    const n = 11;
    const rim = Array.from({ length: n + 1 }, (_, i) => {
      const a = Math.PI + i / n * Math.PI;
      const k = roll.of(0.86, 1.07);
      return [x + Math.cos(a) * w / 2 * k, y + Math.sin(a) * h * k];
    });
    const outline = () => {
      ctx.moveTo(x - w / 2, y + h * 0.1);
      rim.forEach(([a, b]) => ctx.lineTo(a, b));
      ctx.lineTo(x + w / 2, y + h * 0.1);
    };
    const g = ctx.createLinearGradient(x - w * 0.2, y - h, x + w * 0.2, y);
    g.addColorStop(0, css(tone(colour, 1.3)));
    g.addColorStop(0.45, css(colour));
    g.addColorStop(1, css(tone(colour, 0.42)));
    shape(ctx, g, outline);
    ctx.save();
    ctx.beginPath();
    outline();
    ctx.clip();
    for (let i = 0; i < w * 0.9; i += 1) disc(ctx, x + roll.near(w * 0.6), y - roll() * h, roll.of(0.6, 3), css(tone(colour, roll.of(0.5, 1.5)), 0.3), roll.of(0.5, 1.6), roll());
    for (let i = 0; i < w * moss; i += 1) disc(ctx, x + roll.near(w * 0.5), y - h * roll.of(0.72, 1.02), roll.of(1.5, 4.5), css(tone([104, 124, 62], roll.of(0.7, 1.2)), 0.65), roll.of(1, 2.4));
    ctx.restore();
  }
  //: Boards side by side with their own shade, a line between, the grain along them.
  function boards(ctx, x, y, w, h, { colour, roll, wide = 26, across = false, alpha = 1 }) {
    ctx.save();
    ctx.beginPath();
    ctx.rect(x, y, w, h);
    ctx.clip();
    const span = across ? h : w;
    for (let at = 0; at < span;) {
      const own = wide * roll.of(0.85, 1.15);
      const shade = tone(colour, roll.of(0.86, 1.12));
      ctx.fillStyle = css(shade, alpha);
      if (across) ctx.fillRect(x, y + at, w, own);
      else ctx.fillRect(x + at, y, own, h);
      for (let i = 0; i < own * 0.7; i += 1) {
        const side = at + roll() * own;
        const from = roll() * (across ? w : h);
        const long = roll.of(20, 160);
        const p = across ? [[x + from, y + side], [x + from + long, y + side + roll.near(1.5)]] : [[x + side, y + from], [x + side + roll.near(1.5), y + from + long]];
        line(ctx, p, roll.of(0.4, 1.2), css(tone(shade, roll.of(0.7, 1.2)), 0.35));
      }
      ctx.fillStyle = css(tone(colour, 0.45), 0.7);
      if (across) ctx.fillRect(x, y + at + own - 1, w, 1);
      else ctx.fillRect(x + at + own - 1, y, 1, h);
      at += own;
    }
    ctx.restore();
  }

  // --- the sheet of small things ---------------------------------------------------------------
  //: White ones take their colour from the scene as they are drawn; the others keep theirs and take only the light.
  const CELL = 96;
  const W = [255, 255, 255];
  const wing = (ctx, up, back = 0) => shape(ctx, "#fff", () => {
    ctx.moveTo(-3, 0);
    ctx.quadraticCurveTo(-17, -up * 26, -40, -up * 21 + 5 + back);
    ctx.quadraticCurveTo(-20, -up * 13 + 4, -2, 5);
    ctx.quadraticCurveTo(0, 8, 2, 5);
    ctx.quadraticCurveTo(20, -up * 13 + 4, 40, -up * 21 + 5 + back);
    ctx.quadraticCurveTo(17, -up * 26, 3, 0);
    ctx.quadraticCurveTo(0, -5, -3, 0);
  });
  function flyer(ctx, open, body, colours) {
    for (const side of [-1, 1]) {
      disc(ctx, side * 14 * open, -9, 17 * open, colours[0], 15, side * 0.5);
      disc(ctx, side * 11 * open, 12, 12 * open, colours[1], 11, side * -0.5);
      disc(ctx, side * 19 * open, -12, 4 * open, colours[2], 4);
    }
    line(ctx, [[0, -12], [0, 14]], 4, body);
    line(ctx, [[0, -12], [-5, -22]], 1.2, body);
    line(ctx, [[0, -12], [5, -22]], 1.2, body);
  }
  const SMALL = {
    glow: (ctx) => glow(ctx, 0, 0, 47, W),
    star(ctx) {
      glow(ctx, 0, 0, 30, W, 0.5);
      glow(ctx, 0, 0, 9, W, 1, 0.3);
      for (const [a, b] of [[1, 0], [0, 1]]) line(ctx, [[-26 * a, -26 * b], [26 * a, 26 * b]], 1, css(W, 0.16));
    },
    disc: (ctx) => disc(ctx, 0, 0, 44, "#fff"),
    ring(ctx) {
      ctx.lineWidth = 2.4;
      ctx.strokeStyle = "#fff";
      ctx.beginPath();
      ctx.arc(0, 0, 43, 0, TAU);
      ctx.stroke();
    },
    leaf(ctx) {
      shape(ctx, "#fff", () => {
        ctx.moveTo(0, -38);
        ctx.bezierCurveTo(26, -16, 20, 18, 0, 34);
        ctx.bezierCurveTo(-20, 18, -26, -16, 0, -38);
      });
      line(ctx, [[0, -34], [0, 42]], 2, "rgba(120,120,120,0.8)");
    },
    petal: (ctx) => disc(ctx, 0, 0, 20, "#fff", 34, 0.3),
    flake(ctx) {
      for (let i = 0; i < 6; i += 1) {
        ctx.save();
        ctx.rotate(i * TAU / 6);
        line(ctx, [[0, 0], [0, -40]], 5, "#fff");
        line(ctx, [[-11, -33], [0, -22], [11, -33]], 4, "#fff");
        ctx.restore();
      }
      glow(ctx, 0, 0, 36, W, 0.55);
    },
    streak(ctx) {
      const g = ctx.createLinearGradient(0, -46, 0, 46);
      g.addColorStop(0, css(W, 0));
      g.addColorStop(1, css(W, 0.95));
      ctx.fillStyle = g;
      ctx.fillRect(-7, -46, 14, 92);
    },
    tail(ctx) {
      const g = ctx.createLinearGradient(-47, 0, 44, 0);
      g.addColorStop(0, css(W, 0));
      g.addColorStop(0.7, css(W, 0.35));
      g.addColorStop(1, "#fff");
      shape(ctx, g, () => {
        ctx.moveTo(-47, 0);
        ctx.quadraticCurveTo(20, -5, 42, -7);
        ctx.arc(40, 0, 7, -Math.PI / 2, Math.PI / 2);
        ctx.quadraticCurveTo(20, 5, -47, 0);
      });
    },
    bird0: (ctx) => wing(ctx, 1.25),
    bird1: (ctx) => wing(ctx, 0.35, -3),
    bird2: (ctx) => wing(ctx, -0.85, -6),
    fly0: (ctx) => flyer(ctx, 1.5, "#4a3a34", ["#e9a350", "#f3c679", "#6b3d2c"]),
    fly1: (ctx) => flyer(ctx, 0.45, "#4a3a34", ["#e9a350", "#f3c679", "#6b3d2c"]),
    blue0: (ctx) => flyer(ctx, 1.4, "#3b3f4c", ["#8fb0dc", "#b9cfec", "#51688f"]),
    blue1: (ctx) => flyer(ctx, 0.4, "#3b3f4c", ["#8fb0dc", "#b9cfec", "#51688f"]),
    dragon(ctx) {
      for (const [x, y, a] of [[-20, -10, 0.25], [20, -10, -0.25], [-17, 2, -0.2], [17, 2, 0.2]]) disc(ctx, x, y, 22, "rgba(225,238,240,0.55)", 4.5, a);
      line(ctx, [[0, -14], [0, 40]], 4, "#3d7f8a");
      disc(ctx, 0, -14, 6, "#2c5a68", 7);
    },
    fish(ctx) {
      shape(ctx, "#fff", () => {
        ctx.moveTo(40, 0);
        ctx.quadraticCurveTo(16, -17, -18, -3);
        ctx.lineTo(-40, -14);
        ctx.quadraticCurveTo(-32, 0, -40, 14);
        ctx.lineTo(-18, 3);
        ctx.quadraticCurveTo(16, 17, 40, 0);
      });
      shape(ctx, "rgba(255,255,255,0.7)", () => {
        ctx.moveTo(10, -10);
        ctx.quadraticCurveTo(-2, -24, -14, -20);
        ctx.lineTo(-10, -5);
      });
      disc(ctx, 28, -2, 2.6, "#333");
    },
    puff(ctx) {
      const roll = dice(5);
      for (let i = 0; i < 16; i += 1) glow(ctx, roll.near(20), roll.near(18), roll.of(14, 28), W, 0.17);
    },
    bubble(ctx) {
      disc(ctx, 0, 0, 38, "rgba(255,255,255,0.12)");
      ctx.lineWidth = 3;
      ctx.strokeStyle = "rgba(255,255,255,0.75)";
      ctx.beginPath();
      ctx.arc(0, 0, 38, 0, TAU);
      ctx.stroke();
      disc(ctx, -14, -16, 8, "rgba(255,255,255,0.9)", 5, -0.7);
    },
    duck(ctx) {
      shape(ctx, "#8b7762", () => {
        ctx.moveTo(-40, 2);
        ctx.quadraticCurveTo(-24, -12, 2, -8);
        ctx.quadraticCurveTo(24, -6, 24, 8);
        ctx.quadraticCurveTo(4, 18, -22, 14);
        ctx.quadraticCurveTo(-36, 12, -40, 2);
      });
      disc(ctx, -4, 2, 17, "#a8937a", 7, 0.1);
      disc(ctx, 22, -14, 9, "#35584a", 8.5);
      line(ctx, [[19, -6], [20, 2]], 9, "#35584a");
      line(ctx, [[15, -3], [24, -3]], 2.5, "#e8e4da");
      shape(ctx, "#d9a441", () => { ctx.moveTo(29, -16); ctx.lineTo(41, -11); ctx.lineTo(29, -10); });
      disc(ctx, 25, -16, 1.6, "#141414");
    },
    moth: (ctx) => flyer(ctx, 1.1, "#8c8374", ["#cfc6b2", "#ddd6c6", "#94866f"]),
    lily(ctx) {
      shape(ctx, "#fff", () => { ctx.ellipse(0, 0, 44, 15, 0, 0.18, TAU - 0.12); ctx.lineTo(0, 0); });
      for (let i = 0; i < 7; i += 1) line(ctx, [[0, 0], [Math.cos(i + 0.6) * 38, Math.sin(i + 0.6) * 12]], 1, "rgba(120,120,120,0.45)");
    },
    lotus(ctx) {
      for (const [a, k] of [[-1.1, 0.8], [1.1, 0.8], [-0.7, 1], [0.7, 1], [-0.32, 1.1], [0.32, 1.1], [0, 1.14]]) {
        ctx.save();
        ctx.rotate(a);
        disc(ctx, 0, -17 * k, 7.5, a ? "#ecd3da" : "#f8ecef", 18 * k);
        ctx.restore();
      }
      disc(ctx, 0, -5, 5, "#e8c15a", 4);
    },
  };
  let sheetCanvas = null;
  const cells = {};
  function sheet() {
    if (sheetCanvas) return sheetCanvas;
    const names = Object.keys(SMALL);
    const { canvas, ctx } = cloth(CELL * 8, CELL * Math.ceil(names.length / 8));
    names.forEach((name, i) => {
      const [x, y] = [i % 8 * CELL, Math.floor(i / 8) * CELL];
      ctx.save();
      ctx.beginPath();
      ctx.rect(x, y, CELL, CELL);
      ctx.clip();
      ctx.translate(x + CELL / 2, y + CELL / 2);
      SMALL[name](ctx);
      ctx.restore();
      cells[name] = [(x + 0.5) / canvas.width, (y + 0.5) / canvas.height, (x + CELL - 0.5) / canvas.width, (y + CELL - 0.5) / canvas.height];
    });
    return (sheetCanvas = canvas);
  }
  //: The moon's seas as they lie on the face we see: across, down (shares of its radius), how wide and how dark.
  const SEAS = [[-0.28, -0.44, 0.27, 1], [0.18, -0.42, 0.17, 1], [0.34, -0.17, 0.2, 1], [0.64, -0.27, 0.11, 1], [0.56, 0.08, 0.15, 0.8], [0.4, 0.27, 0.1, 0.8], [-0.6, -0.14, 0.3, 0.8], [-0.5, 0.14, 0.23, 0.7], [-0.2, 0.34, 0.18, 0.8], [-0.45, 0.42, 0.11, 0.9], [0.02, -0.17, 0.11, 0.7], [-0.12, -0.72, 0.2, 0.55], [0.14, -0.7, 0.17, 0.5]];
  const SEA = 30; // the sheet's side, in pixels: how soft a shore is
  //: The whole face, seas and craters: some 700 shapes, the same at every phase, so the last size's is kept.
  let faced = null;
  function moonFace(r) {
    const { canvas, ctx } = cloth(r * 2.4, r * 2.4, 1.5);
    const roll = dice(31);
    ctx.translate(r * 1.2, r * 1.2);
    ctx.save();
    disc(ctx, 0, 0, r, css([232, 230, 221]));
    ctx.clip();
    //: The seas run into one another: all in one ink on a small sheet, laid over once and softened by its own size. One at a
    //: time, each glow over the last, they were a dozen round spots.
    const seas = cloth(SEA, SEA);
    seas.ctx.scale(SEA / 2, SEA / 2);
    seas.ctx.translate(1, 1);
    for (const [x, y, s, deep] of SEAS) {
      disc(seas.ctx, x, y, s * 0.72, css([112, 116, 130], deep));
      for (let i = 0; i < 26; i += 1) {
        const [turn, out] = [roll() * TAU, s * roll.of(0.45, 0.95)];
        disc(seas.ctx, x + Math.cos(turn) * out, y + Math.sin(turn) * out, s * roll.of(0.1, 0.34), css([112, 116, 130], deep * 0.8));
      }
    }
    ctx.globalAlpha = 0.62;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(seas.canvas, -r, -r, r * 2, r * 2);
    ctx.globalAlpha = 1;
    for (let i = 0; i < 520; i += 1) disc(ctx, roll.near(r), roll.near(r), r * roll.of(0.004, 0.016), css(roll() < 0.55 ? [168, 167, 164] : [252, 251, 244], 0.45));
    //: Craters: a shadow inside one edge and light on the other.
    for (let i = 0; i < 46; i += 1) {
      const [x, y, size] = [roll.near(r * 0.95), roll.of(-0.2, 0.95) * r * (roll() < 0.3 ? -1 : 1), r * (0.012 + roll() ** 3 * 0.06)];
      disc(ctx, x - size * 0.18, y - size * 0.18, size, css([150, 148, 146], 0.4));
      disc(ctx, x + size * 0.14, y + size * 0.14, size * 0.82, css([246, 244, 236], 0.5));
      disc(ctx, x, y, size * 0.6, css([200, 198, 192], 0.55));
    }
    //: The young bright ones, the southern one with its rays.
    ctx.lineWidth = r * 0.012;
    for (let i = 0; i < 15; i += 1) {
      const [turn, long] = [i * TAU / 15 + roll.near(0.2), r * roll.of(0.3, 1.1)];
      line(ctx, [[-0.08 * r, 0.68 * r], [-0.08 * r + Math.cos(turn) * long, 0.68 * r + Math.sin(turn) * long]], r * roll.of(0.008, 0.022), css([255, 254, 248], 0.16));
    }
    for (const [x, y, s] of [[-0.08, 0.68, 0.055], [-0.32, -0.09, 0.05], [-0.56, -0.07, 0.03], [-0.68, -0.34, 0.025]]) {
      glow(ctx, x * r, y * r, s * r * 3, [255, 254, 246], 0.55);
      disc(ctx, x * r, y * r, s * r * 0.55, css([255, 253, 244]));
    }
    ctx.restore();
    //: A ball: darker towards its rim. Over what is painted, not clipped again, which left the edge a bright ring.
    const limb = ctx.createRadialGradient(0, 0, r * 0.55, 0, 0, r);
    for (const [at, alpha] of [[0, 0], [0.6, 0.1], [1, 0.42]]) limb.addColorStop(at, css([58, 58, 70], alpha));
    ctx.fillStyle = limb;
    ctx.globalCompositeOperation = "source-atop";
    ctx.fillRect(-r * 1.2, -r * 1.2, r * 2.4, r * 2.4);
    return canvas;
  }
  //: The moon lit by `phase` (0 new, 0.5 full).
  function moon(phase, r = 60) {
    if (faced?.r !== r) faced = { r, canvas: moonFace(r) };
    const { canvas, ctx } = cloth(r * 2.4, r * 2.4, 1.5);
    ctx.drawImage(faced.canvas, 0, 0, faced.canvas.width / 1.5, faced.canvas.height / 1.5); // pixel for pixel
    ctx.translate(r * 1.2, r * 1.2);
    ctx.globalCompositeOperation = "destination-in";
    const k = Math.cos(phase * TAU);
    const side = phase < 0.5 ? 1 : -1;
    shape(ctx, "#fff", () => {
      ctx.arc(0, 0, r, -Math.PI / 2, Math.PI / 2, side < 0);
      ctx.ellipse(0, 0, Math.abs(k) * r, r, 0, Math.PI / 2, -Math.PI / 2, side > 0 ? k > 0 : k < 0);
    });
    return canvas;
  }

  //: Is the page this is for a dark one? A scene whose hour can be chosen (`hours`) has it by the hour, and so has a
  //: background: it is told one always, and is drawn in a thread of its own where there is no page to look at. One told "now" goes by the clock.
  const BY_HOUR = { night: true, dusk: true, dawn: false, day: false };
  const lateNow = () => { const hour = new Date().getHours(); return hour < 6 || hour >= 18; };
  const darkly = ({ rec, run }, hours = false) => (hours || run.behind ? BY_HOUR[rec.hour] : null) ?? (run.behind ? lateNow() : document.documentElement.dataset.mode === "dark");

  window.screensaverPaint = { darkly, TAU, dice, clamp, ease, mix, css, tone, wave, cloth, raster, line, shape, disc, glow, fade, land, wood, limb, leaves, broadleaf, pine, blades, bloom, mace, seeds, stone, boards, sheet, cells, moon };
})();
