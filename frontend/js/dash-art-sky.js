// dash-art-sky.js: where the constellation's stars stand and how they are painted
// (dash-art.js holds the card and the sketch). Classic script, wrapped; the lazy
// `dashArt` bundle loads it after dash-art-still.js, and `window.dashArtStill.sky` is its surface.
//
// A star is a note, its size the note's length; a cluster is a category, its spread
// the category's share. A cluster's brightest stars are joined by the shortest lines
// that join them all, so it reads as a figure rather than a mesh.

(() => {
  //: As many as `GET /insights/sky` answers with (routes_insights.py `SKY_CATEGORIES`, `SKY_EACH`).
  const CATEGORIES = 8;
  const EACH = 24;
  //: How many of a cluster's stars, the biggest first, its figure is drawn through.
  const FIGURE = 9;
  //: The name under a cluster: its size, and the room kept for it.
  const LABEL_PX = 12;
  const LABEL_ROOM = 22;

  //: The grid whose cells are nearest to one and a half wide: eight categories are four by two
  //: on a wide card and three by three on a phone, so names never share a line of sky.
  function artGrid(n, width, height) {
    let best = { rows: 1, cols: n, off: Infinity };
    for (let rows = 1; rows <= n; rows++) {
      const cols = Math.ceil(n / rows);
      const off = Math.abs(Math.log(width / cols / (height / rows) / 1.5)) + (rows * cols - n) * 0.05;
      if (off < best.off) best = { rows, cols, off };
    }
    return best;
  }

  //: Each category's cell in a shuffled order, its centre moved about inside the room its spread leaves.
  function artClusters(p, groups, width, height) {
    const { rows, cols } = artGrid(groups.length, width, height);
    const order = groups.map((group) => ({ group, at: p.random() })).sort((a, b) => a.at - b.at);
    const cellH = height / rows;
    const most = Math.max(...groups.map((g) => g.count), 1);
    return order.map(({ group }, i) => {
      const row = Math.floor(i / cols);
      const inRow = row === rows - 1 ? groups.length - cols * row : cols;
      const cellW = width / inRow;
      const share = 0.6 + 0.4 * Math.sqrt(group.count / most);
      const rx = Math.min(cellW * 0.4, 104) * share;
      const ry = ((cellH - LABEL_ROOM) / 2 - 8) * share;
      const roomX = Math.max(0, Math.min(cellW / 2 - rx - 10, cellW * 0.16));
      const roomY = Math.max(0, (cellH - LABEL_ROOM) / 2 - ry - 6);
      return {
        name: group.name,
        hue: group.hue,
        x: cellW * ((i % cols) + 0.5) + p.random(-roomX, roomX),
        y: cellH * row + (cellH - LABEL_ROOM) / 2 + p.random(-roomY, roomY),
        rx,
        ry,
        room: cellW - 12,
      };
    });
  }

  //: Join the stars given by the shortest set of lines that reaches all of them (Prim's): each
  //: star but the first keeps the one it hangs from in `to`.
  function artFigure(stars) {
    const far = (a, b) => (a.baseX - b.baseX) ** 2 + (a.baseY - b.baseY) ** 2;
    const open = stars.slice(1).map((star) => ({ star, to: stars[0], d: far(star, stars[0]) }));
    while (open.length) {
      open.sort((a, b) => b.d - a.d);
      const { star, to } = open.pop();
      star.to = to;
      for (const other of open) {
        const d = far(other.star, star);
        if (d < other.d) Object.assign(other, { to: star, d });
      }
    }
  }

  //: A cluster's stars: the notes there are to name, or as many unnamed ones as its count when
  //: the names did not arrive. Each takes the emptiest of a few random places, so none hide another.
  function artStars(p, cluster, group, sized) {
    const notes = group.notes;
    const stars = [];
    const count = notes.length || Math.min(EACH, group.count);
    const grow = Math.min(1, Math.sqrt(14 / count));
    for (let i = 0; i < count; i++) {
      let place = null;
      for (let tries = 0; tries < 9; tries++) {
        const turn = p.random(p.TWO_PI);
        const out = Math.sqrt(p.random());
        const x = cluster.x + Math.cos(turn) * out * cluster.rx;
        const y = cluster.y + Math.sin(turn) * out * cluster.ry;
        const gap = stars.length ? Math.min(...stars.map((s) => Math.hypot(s.baseX - x, s.baseY - y))) : 1;
        if (!place || gap > place.gap) place = { x, y, gap };
      }
      const says = notes.length ? sized(notes[i].length) : p.random();
      stars.push({
        baseX: place.x,
        baseY: place.y,
        x: 0,
        y: 0,
        phase: p.random(p.TWO_PI),
        amp: p.random(1, 4),
        size: (2.6 + says * 6.4) * (0.7 + 0.3 * grow),
        hue: cluster.hue,
        //: Which star this is across a Regenerate (INBOX 686): the n-th star
        //: of a category glides to where the n-th star of that category goes.
        cat: cluster.name,
        idx: i,
        note: notes[i] || null,
      });
    }
    artFigure([...stars].sort((a, b) => b.size - a.size).slice(0, FIGURE));
    return stars;
  }

  function layout(p, groups, width, height) {
    const clusters = artClusters(p, groups, width, height);
    const byName = new Map(groups.map((group) => [group.name, group]));
    //: This notebook's shortest note is the smallest star and its longest the largest, by the logarithm
    //: between; notes within a factor of eight of each other use only part of that range.
    const lengths = groups.flatMap((group) => group.notes.map((note) => Math.log(Math.max(note.length, 20))));
    const least = Math.min(...lengths);
    const range = Math.max(Math.log(8), Math.max(...lengths) - least);
    const sized = (length) => (Math.log(Math.max(length, 20)) - least) / range;
    return { clusters, stars: clusters.flatMap((cluster) => artStars(p, cluster, byName.get(cluster.name), sized)) };
  }

  //: **One path and one fill per colour, not one per shape** (INBOX 1501's
  //: sweep: `scene` was 7 to 18 ms a frame at 4x, most of it a colour string
  //: and a stroke or two fills for every line and every star). A line's alpha and a
  //: star's twinkle are cut into steps too fine to see (0.03 and a twelfth), so
  //: the lines and the glows fall into a handful of buckets, each drawn as one
  //: `Path2D` with one `strokeStyle`/`fillStyle`; the bucket's colour string is made once (`ART_CSS`).
  //: A hue below nought is no hue: the notes in no category, grey here as in the legend.
  const ART_GREY = -220;
  const ART_CSS = new Map();
  const artCss = (hue, sat, light, alpha) => {
    const key = `${hue}|${sat}|${light}|${alpha}`;
    let css = ART_CSS.get(key);
    if (!css) ART_CSS.set(key, (css = `hsla(${Math.abs(hue)}, ${hue < 0 ? 8 : sat}%, ${light}%, ${alpha})`));
    return css;
  };
  const ART_LINE_STEP = 0.03;
  const ART_TWINKLE_STEPS = 12;
  //: A bucket is one colour's path, made on first use this frame. Its key is a
  //: number (`hue` times 100 plus the step, no string made per line or star);
  //: the bucket keeps the hue and step it stands for.
  const artBucket = (buckets, hue, step) => {
    const key = hue * 100 + step;
    let bucket = buckets.get(key);
    if (!bucket) buckets.set(key, (bucket = { hue, step, path: new Path2D() }));
    return bucket.path;
  };
  function artDrawLines(ctx, particles, lines, dark) {
    if (lines <= 0) return;
    const buckets = new Map();
    for (const a of particles) {
      const b = a.to;
      if (!b) continue;
      const alpha = 0.6 * lines * Math.min(a.vis, b.vis) * a.lit;
      const path = artBucket(buckets, a.hue, Math.round(alpha / ART_LINE_STEP));
      path.moveTo(a.x, a.y);
      path.lineTo(b.x, b.y);
    }
    ctx.lineWidth = 1;
    for (const { hue, step, path } of buckets.values()) {
      ctx.strokeStyle = artCss(hue, dark ? 60 : 50, dark ? 72 : 45, (step * ART_LINE_STEP).toFixed(3));
      ctx.stroke(path);
    }
  }
  //: A light-theme star's core lightness: 40, or darker until it is 3:1 on the
  //: well (ledger 934: yellow was 2.1:1, cyan 2.0). Saturation 80, as drawn.
  const artCoreLights = new Map();
  function artCoreLight(hue) {
    if (hue === ART_GREY) return 40;
    if (artCoreLights.has(hue)) return artCoreLights.get(hue);
    const lum = (l) => {
      const a = 0.8 * Math.min(l, 1 - l);
      const c = (n) => { const k = (n + hue / 30) % 12; const v = l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)); return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
      return 0.2126 * c(0) + 0.7152 * c(8) + 0.0722 * c(4);
    };
    let l = 40;
    while (l > 20 && 0.83 / (lum(l / 100) + 0.05) < 3) l -= 2;
    artCoreLights.set(hue, l);
    return l;
  }
  //: A star's light, falling away to nothing: one picture per colour, stamped under each star. The
  //: gradient is made once, where a gradient per star per frame was most of a frame's cost.
  const GLOW_PX = 64;
  const artGlows = new Map();
  function artGlow(hue, dark) {
    const key = `${hue}|${dark}`;
    if (artGlows.has(key)) return artGlows.get(key);
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = GLOW_PX;
    const ctx = canvas.getContext("2d");
    const fall = ctx.createRadialGradient(GLOW_PX / 2, GLOW_PX / 2, 0, GLOW_PX / 2, GLOW_PX / 2, GLOW_PX / 2);
    for (const [stop, part] of [[0, 0.62], [0.2, 0.42], [0.45, 0.15], [0.7, 0.04], [1, 0]]) fall.addColorStop(stop, artCss(hue, dark ? 85 : 75, dark ? 66 : 55, part));
    ctx.fillStyle = fall;
    ctx.fillRect(0, 0, GLOW_PX, GLOW_PX);
    artGlows.set(key, canvas);
    return canvas;
  }
  //: The stars: a soft glow halo under a bright core, twinkling. Every halo is
  //: drawn, then every core, so a neighbour's halo never covers a core.
  function artDrawStars(ctx, dots, t, dark) {
    const cores = new Map();
    for (const dot of dots) {
      const twinkle = (0.85 + 0.15 * Math.sin(t * 2 + dot.phase)) * dot.vis * dot.lit;
      const step = Math.round(twinkle * ART_TWINKLE_STEPS);
      const reach = dot.drawSize * 3;
      ctx.globalAlpha = Math.max(0, twinkle);
      ctx.drawImage(artGlow(dot.hue, dark), dot.x - reach, dot.y - reach, reach * 2, reach * 2);
      const core = artBucket(cores, dot.hue, step);
      core.moveTo(dot.x + dot.drawSize / 2, dot.y);
      core.arc(dot.x, dot.y, dot.drawSize / 2, 0, Math.PI * 2);
    }
    ctx.globalAlpha = 1;
    for (const { hue, step, path } of cores.values()) {
      ctx.fillStyle = artCss(hue, 80, dark ? 82 : artCoreLight(hue), (step / ART_TWINKLE_STEPS).toFixed(3));
      ctx.fill(path);
    }
  }

  //: Everything behind the stars, painted once for an arrangement and copied each frame: the wash,
  //: the arcs of a star chart, a cloud of each category's colour and a dust of faint far stars.
  //: Light is an off-white well, lightness 97 down to 92, the accent's hue
  //: faintly in it, as dark is a deep one: it was 250 to 240, which HSL
  //: clamps to pure white, the same as the card it sat on (INBOX 803).
  function artGround(p, clusters, width, height, washHue, dark, scale) {
    const canvas = document.createElement("canvas");
    canvas.width = Math.floor(width * scale);
    canvas.height = Math.floor(height * scale);
    const ctx = canvas.getContext("2d");
    ctx.scale(scale, scale);
    const wash = ctx.createLinearGradient(0, 0, 0, height);
    wash.addColorStop(0, `hsl(${washHue} ${dark ? 38 : 34}% ${dark ? 9 : 97}%)`);
    wash.addColorStop(1, `hsl(${washHue} ${dark ? 34 : 32}% ${dark ? 18 : 92}%)`);
    ctx.fillStyle = wash;
    ctx.fillRect(0, 0, width, height);
    ctx.strokeStyle = artCss(washHue, 40, dark ? 75 : 40, dark ? 0.08 : 0.1);
    for (let r = height * 0.9; r < Math.hypot(width / 2, height * 2); r += height * 0.42) {
      ctx.beginPath();
      ctx.arc(width / 2, height * 2, r, Math.PI, Math.PI * 2);
      ctx.stroke();
    }
    for (const c of clusters) {
      const reach = c.rx * 1.7;
      ctx.save();
      ctx.translate(c.x, c.y);
      ctx.scale(1, Math.min(1, (c.ry * 1.9) / reach));
      const cloud = ctx.createRadialGradient(0, 0, 0, 0, 0, reach);
      for (const [stop, part] of [[0, 1], [0.35, 0.62], [0.7, 0.18], [1, 0]]) {
        cloud.addColorStop(stop, artCss(c.hue, dark ? 70 : 75, dark ? 58 : 68, ((dark ? 0.26 : 0.24) * part).toFixed(3)));
      }
      ctx.fillStyle = cloud;
      ctx.fillRect(-reach, -reach, reach * 2, reach * 2);
      ctx.restore();
    }
    const dust = new Map();
    for (let i = 0; i < (width * height) / 1100; i++) {
      const [x, y, r] = [p.random(width), p.random(height), p.random(0.3, dark ? 0.9 : 0.8)];
      const path = artBucket(dust, washHue, Math.ceil(p.random(5)));
      path.moveTo(x + r, y);
      path.arc(x, y, r, 0, Math.PI * 2);
    }
    for (const { hue, step, path } of dust.values()) {
      ctx.fillStyle = artCss(hue, 30, dark ? 88 : 40, ((dark ? 0.12 : 0.07) * step).toFixed(3));
      ctx.fill(path);
    }
    return canvas;
  }

  //: A cluster's name as a picture, its rim and letters drawn once and copied each frame: outlining the
  //: letters was half of what a frame cost (222 of 402 ms in the first 2.6 s of a load at 4x CPU).
  //: Not kept while a font is still coming, or the name would stay in the one before it.
  function artSign(c, { washHue, dark, font }) {
    if (c.sign) return c.sign;
    const scale = Math.ceil(window.devicePixelRatio) || 1;
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");
    const write = () => (ctx.font = `600 ${LABEL_PX}px ${font}`);
    write();
    const words = artFit(ctx, c.name, c.room);
    const [w, h] = [Math.ceil(ctx.measureText(words).width) + 8, LABEL_PX * 2];
    canvas.width = w * scale;
    canvas.height = h * scale;
    ctx.scale(scale, scale);
    write();
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.lineJoin = "round";
    ctx.lineWidth = 3;
    ctx.strokeStyle = artCss(washHue, 34, dark ? 13 : 95, 0.8);
    ctx.strokeText(words, w / 2, h / 2);
    ctx.fillStyle = artCss(c.hue, dark ? 60 : 55, dark ? 86 : 26, 1);
    ctx.fillText(words, w / 2, h / 2);
    const sign = { canvas, w, h, scale };
    if (document.fonts?.status !== "loading") c.sign = sign;
    return sign;
  }

  //: The names, in the sky under their clusters. Drawn after the view is undone, so they keep
  //: their size while the stars come closer; a rim of the sky's own colour keeps a line off the letters.
  function artLabels(ctx, clusters, { view, strength, lit, ...ink }) {
    for (const c of clusters) {
      const alpha = strength * lit(c.name);
      if (alpha < 0.02) continue;
      const { canvas, w, h, scale } = artSign(c, ink);
      //: On whole pixels, or the copy is a blur.
      const whole = (at) => Math.round(at * scale) / scale;
      ctx.globalAlpha = Math.min(1, alpha);
      ctx.drawImage(canvas, whole(view.sx(c.x) - w / 2), whole(view.sy(c.y + c.ry) + LABEL_ROOM / 2 + 3 - h / 2), w, h);
    }
    ctx.globalAlpha = 1;
  }
  function artFit(ctx, words, room) {
    if (ctx.measureText(words).width <= room) return words;
    let cut = words;
    while (cut.length > 1 && ctx.measureText(`${cut}…`).width > room) cut = cut.slice(0, -1);
    return `${cut.trimEnd()}…`;
  }

  //: The ring round the star in hand.
  function artRing(ctx, x, y, r, dark) {
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = dark ? "#fff" : "#1b1d28";
    ctx.stroke();
  }

  window.dashArtStill.sky = { CATEGORIES, ART_GREY, layout, artDrawLines, artDrawStars, artGround, artLabels, artRing };
})();
