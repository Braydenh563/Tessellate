// dash-art-sky.js: where the constellation's stars stand and how they are painted
// (dash-art.js holds the card and the sketch). Classic script, wrapped; the lazy
// `dashArt` bundle loads it after dash-art-still.js, and `window.dashArtStill.sky` is its surface.
//
// A star is a note: bigger the longer it is, brighter the newer. A category is a figure of its own shape, its room the
// category's share, and it stands where its name puts it, so a note more moves nothing far. A line is a link between two
// notes, and linked notes stand near each other; a thread is a link across categories. A category with few links keeps
// its dotted figure: the shortest lines through its biggest stars. The notes past the ones a category sends are its
// dust: faint points of its colour along the same shape, as many as there are of them.

(() => {
  //: As many as `GET /insights/sky` answers with (routes_insights.py `SKY_CATEGORIES`, `SKY_EACH`).
  const CATEGORIES = 8;
  const EACH = 24;
  //: How many of a cluster's stars, the biggest first, its figure is drawn through.
  const FIGURE = 7;
  //: How many links across categories are drawn at rest (a star in hand shows all of its own), one for any two categories.
  const THREADS = 8;
  //: How many of this week's notes shine. After an import every note is this week's, and a sky of nothing but glints says nothing.
  const FRESH = 12;
  //: The most dust a category is drawn with: past this it is a haze that says "many" as well as twice the points would.
  const DUST = 220;
  //: The name under a cluster: its size, and the room kept for it.
  const LABEL_PX = 12;
  const LABEL_ROOM = 22;

  //: A hue below nought is no hue: the notes in no category, grey here as in the legend.
  const ART_GREY = -220;

  //: A dice of its own for each category and each star, thrown from its name or id: what one draws never moves another.
  function artDice(seed) {
    let at = seed | 0;
    const random = (from, to) => {
      at = (at + 0x6d2b79f5) | 0;
      let t = Math.imul(at ^ (at >>> 15), 1 | at);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      const part = ((t ^ (t >>> 14)) >>> 0) / 4294967296;
      return to === undefined ? part * (from ?? 1) : from + (to - from) * part;
    };
    return { TWO_PI: Math.PI * 2, random };
  }
  const artHash = (words) => [...String(words)].reduce((hash, letter) => Math.imul(hash ^ letter.codePointAt(0), 16777619), 2166136261);

  //: The grid whose cells are nearest to one and a half wide: eight categories are four by two
  //: on a wide card and three by three on a phone, so names never share a line of sky. Never a row with nothing in it.
  function artGrid(n, width, height) {
    let best = { rows: 1, cols: n, off: Infinity };
    for (let rows = 1; rows <= n; rows++) {
      const cols = Math.ceil(n / rows);
      if ((rows - 1) * cols >= n) continue;
      const off = Math.abs(Math.log(width / cols / (height / rows) / 1.5)) + (rows * cols - n) * 0.05;
      if (off < best.off) best = { rows, cols, off };
    }
    return best;
  }

  //: Each category's cell, in an order its name gives it and Regenerate's `roll` shuffles, never its count: a person
  //: learns where Garden is. A bigger category has the wider cell; its centre moves about inside the room its spread leaves.
  function artClusters(groups, width, height, roll) {
    const dice = (group) => artDice(artHash(`${group.name}|${roll}`));
    if (groups.length === 1) return [artBand(dice(groups[0]), groups[0], width, height)];
    const { rows, cols } = artGrid(groups.length, width, height);
    const cellH = height / rows;
    const inRow = (row) => Math.min(cols, groups.length - row * cols);
    const cells = groups.map((_, i) => {
      const row = Math.floor(i / cols);
      return { x: ((i % cols) + 0.5) * (width / inRow(row)), y: cellH * (row + 0.5), row, col: i % cols };
    });
    const thrown = groups.map((group) => ({ group, p: dice(group) })).map((one) => ({ ...one, at: one.p.random() })).sort((a, b) => a.at - b.at);
    const order = artSeats(thrown, cells, roll);
    const most = Math.max(...groups.map((g) => g.count), 1);
    //: In tenths, so a note written in one category does not resize the others.
    const part = (group) => Math.round(Math.sqrt(group.count / most) * 10) / 10;
    //: Its area is its notes'. A handful of stars stay near the name under them, as on a band.
    const share = (group) => Math.max(0.4, part(group)) * Math.min(1, 0.5 + group.count / 12);
    const wide = (one) => 0.65 + 0.35 * part(one.group);
    const placed = order.map((one, i) => {
      const { row, col } = cells[i];
      const beside = order.slice(row * cols, (row + 1) * cols);
      const unit = width / beside.reduce((sum, other) => sum + wide(other), 0);
      const left = unit * beside.slice(0, col).reduce((sum, other) => sum + wide(other), 0);
      return { ...one, row, left, cellW: unit * wide(one) };
    });
    //: One measure for them all, or a category in a row of few was drawn larger than a bigger one in a row of many.
    const whole = Math.min(cellH * 0.95, ...placed.map(({ group, cellW }) => (cellW * 0.43) / share(group)));
    return placed.map(({ group, p, row, left, cellW }, i) => {
      const lean = artLean(order, cells, i);
      const rx = whole * share(group);
      const ry = ((cellH - LABEL_ROOM) / 2 - 10) * share(group);
      const roomX = Math.max(0, Math.min(cellW / 2 - rx - 10, cellW * 0.16));
      const roomY = Math.max(0, (cellH - LABEL_ROOM) / 2 - ry - 9);
      const c = {
        name: group.name,
        count: group.count,
        hue: group.hue,
        x: left + cellW / 2 + roomX * lean("x", cellW, p.random(-1, 1)),
        y: cellH * row + (cellH - LABEL_ROOM) / 2 + roomY * lean("y", cellH, p.random(-1, 1)),
        rx,
        ry,
        left,
        right: left + cellW,
        room: cellW - 12,
      };
      return Object.assign(c, { spine: artSpine(p) });
    });
  }

  //: **Categories that share more links stand nearer** (L-ui-modernisation-6400: a grid in a thrown order, so place said
  //: nothing). Each pair weighs what its links rank among all pairs, so one link more moves nothing unless it passes
  //: another pair, and the names take the cells that bring heavy pairs together: from a few thrown orders, the best that
  //: swapping two at a time comes to. With no links the thrown order stands.
  const SEATINGS = 8;
  function artSeats(thrown, cells, roll) {
    const n = thrown.length;
    const shared = (a, b) => a.group.between?.[b.group.name] || 0;
    const pairs = thrown.flatMap((a, i) => thrown.slice(i + 1).map((b, j) => ({ i, j: i + 1 + j, links: shared(a, b) })));
    const counts = pairs.map(({ links }) => links).sort((a, b) => a - b);
    if (!counts.at(-1)) return thrown;
    const pull = thrown.map(() => new Array(n).fill(0));
    for (const { i, j, links } of pairs) pull[i][j] = pull[j][i] = (counts.indexOf(links) + counts.lastIndexOf(links) + 1 - counts.length) / 2;
    const far = cells.map((a) => cells.map((b) => Math.hypot(a.x - b.x, a.y - b.y)));
    const p = artDice(artHash(`seats|${thrown.map(({ group }) => group.name).join()}|${roll}`));
    let best = null;
    for (let tries = 0; tries < SEATINGS; tries++) {
      const seat = artShuffled(n, p);
      artSwap(seat, pull, far);
      const cost = seat.reduce((sum, a, i) => sum + seat.reduce((all, b, j) => all + (j > i ? pull[a][b] * far[i][j] : 0), 0), 0);
      if (!best || cost < best.cost - 1e-6) best = { seat, cost };
    }
    //: The same nearness the other way round: what Regenerate has to turn over.
    const flip = p.random() < 0.5;
    const wide = (row) => cells.filter((cell) => cell.row === row).length;
    const at = new Map(cells.map((cell, i) => [`${cell.row}/${cell.col}`, i]));
    return cells.map(({ row, col }, i) => thrown[best.seat[flip ? at.get(`${row}/${wide(row) - 1 - col}`) : i]]);
  }
  //: Where in its cell a category stands, -1 to 1 on an axis: towards those it shares links with, by how many; one that
  //: shares none, where it was thrown.
  function artLean(order, cells, i) {
    const near = order.map((other, j) => ({ links: order[i].group.between?.[other.group.name] || 0, at: cells[j] })).filter(({ links }) => links);
    const all = near.reduce((sum, { links }) => sum + links, 0);
    return (axis, size, thrown) => {
      if (!all) return thrown;
      const to = near.reduce((sum, { links, at }) => sum + (at[axis] - cells[i][axis]) * links, 0) / all / size;
      return Math.max(-1, Math.min(1, to * 1.5)) * 0.8 + thrown * 0.2;
    };
  }
  function artShuffled(n, p) {
    const order = Array.from({ length: n }, (_, i) => i);
    for (let i = n - 1; i > 0; i--) {
      const j = Math.floor(p.random() * (i + 1));
      [order[i], order[j]] = [order[j], order[i]];
    }
    return order;
  }
  //: Swap two at a time while it brings the heavy pairs nearer.
  function artSwap(seat, pull, far) {
    const gain = (i, j) => {
      const [a, b] = [pull[seat[i]], pull[seat[j]]];
      return seat.reduce((sum, other, k) => sum + (k === i || k === j ? 0 : (a[other] - b[other]) * (far[i][k] - far[j][k])), 0);
    };
    for (let moved = true; moved; ) {
      moved = false;
      for (let i = 0; i < seat.length; i++) {
        for (let j = i + 1; j < seat.length; j++) {
          if (gain(i, j) < 1e-6) continue;
          [seat[i], seat[j]] = [seat[j], seat[i]];
          moved = true;
        }
      }
    }
  }

  //: The line a category's stars gather along, across its oval and high and low by turns: its own shape, where stars
  //: anywhere in the oval made every category the same dish of dots.
  function artSpine(p) {
    const up = p.random() < 0.5 ? 1 : -1;
    return [-0.88, -0.3, 0.28, 0.86].map((x, i) => ({ x: x + p.random(-0.1, 0.1), y: (i % 2 ? 1 : -1) * up * p.random(0.25, 0.85) }));
  }
  //: A place `along` it, off to a side by up to `wide`.
  function artBeside(p, c, along, wide) {
    const at = Math.min(0.999, Math.max(0, along)) * (c.spine.length - 1);
    const [a, b] = [c.spine[Math.floor(at)], c.spine[Math.floor(at) + 1]];
    const part = at % 1;
    const off = () => (p.random() + p.random() - 1) * wide;
    return { x: c.x + (a.x + (b.x - a.x) * part + off() * 0.7) * c.rx, y: c.y + (a.y + (b.y - a.y) * part + off()) * c.ry };
  }

  //: **A notebook with one category has the whole sky** (the owner, 2026-12-22): its stars cross it as a band, the
  //: oldest on the left and the newest on the right, with the months those are at its ends.
  const month = new Intl.DateTimeFormat(undefined, { month: "long", year: "numeric" });
  function artBand(p, group, width, height) {
    //: A handful of stars stay near the name under them.
    const few = Math.min(1, 0.55 + group.count / 26);
    const [rx, ry] = [width * 0.44 * few, (height - LABEL_ROOM) * 0.42 * few];
    const band = { name: group.name, count: group.count, hue: group.hue, x: width / 2, y: (height - LABEL_ROOM) / 2, rx, ry, room: width * 0.4, band: true, turn: p.random(p.TWO_PI) };
    const ends = [group.notes.at(-1), group.notes[0]].map((note) => note && month.format(new Date(note.created_at)));
    if (ends[0] === ends[1]) return band;
    band.marks = ends.map((name, i) => ({ name, cat: group.name, hue: ART_GREY, x: band.x + (i ? 1 : -1) * (rx - 30), y: band.y, ry, room: width * 0.28 }));
    return band;
  }

  //: A place for a star in its cluster: a figure's star at its turn along the spine, another anywhere about it, or on
  //: the band at its own time.
  function artSpot(p, c, star, count) {
    if (!c.band) return star.step === undefined ? artBeside(p, c, p.random(), 0.8) : artBeside(p, c, star.step, 0.22);
    //: A slow wave, its stars to either side of it by turns, so no two links lie along one line.
    const along = (count - 1 - star.idx + p.random(0.25, 0.75)) / count;
    const side = star.idx % 2 ? 1 : -1;
    return { x: c.x + (along * 2 - 1) * c.rx, y: c.y + c.ry * (0.42 * Math.sin(along * p.TWO_PI + c.turn) + side * p.random(0.08, 0.58)) };
  }

  //: A cluster's stars: the notes there are to name, or as many unnamed ones as its count when the names did not arrive.
  function artStars(cluster, group, sized, roll) {
    const { notes } = group;
    const count = notes.length || Math.min(EACH, group.count);
    const grow = Math.min(1, Math.sqrt(14 / count));
    const dice = (i) => artDice(artHash(`${notes[i]?.id ?? `${cluster.name}/${i}`}|${roll}`));
    return Array.from({ length: count }, (_, i) => ({ i, p: dice(i) })).map(({ i, p }) => ({
      p,
      baseX: 0,
      baseY: 0,
      x: 0,
      y: 0,
      phase: p.random(p.TWO_PI),
      amp: p.random(1, 4),
      size: (2.2 + (notes.length ? sized(notes[i].length) : p.random()) ** 1.7 * 8.4) * (0.7 + 0.3 * grow) * cluster.scale,
      hue: cluster.hue,
      //: Which star this is across a Regenerate (INBOX 686): the n-th star
      //: of a category glides to where the n-th star of that category goes.
      cat: cluster.name,
      idx: i,
      note: notes[i] || null,
      //: Every star its note is linked to; those a line is drawn to from here, and those a thread is.
      near: [],
      links: [],
      far: [],
      //: How far a line from here bows: on a band, where straight ones would lie along each other.
      bow: cluster.band ? 0.16 : 0,
      fresh: 0,
      bright: notes[i] ? artBright(notes[i], Date.now()) : 0.6,
    }));
  }
  //: How bright a note is at `now`: this week's the most, half as bright at six weeks, and an old one all but only its
  //: core, whose colour is as strong whatever its age (3:1 on the sky, ledger 934).
  const artBright = (note, now) => Math.min(1, Math.max(0.08, 1.15 / (1 + Math.max(0, now - new Date(note.created_at)) / (45 * 86_400_000))));

  //: Written out: `Math.hypot` guards against numbers no sky has, and was a third of laying out 1,000 stars.
  const artFar = (a, b) => {
    const [dx, dy] = [a.baseX - b.baseX, a.baseY - b.baseY];
    return Math.sqrt(dx * dx + dy * dy);
  };

  //: Where a cluster's stars stand: the most linked first, each in the emptiest of a few places, nearer the stars it
  //: is linked to; then eased apart where two are too close and together where a link is long.
  function artPlace(cluster, stars) {
    const space = Math.min(cluster.ry, Math.sqrt((Math.PI * cluster.rx * cluster.ry) / stars.length)) * (cluster.band ? 1 : 0.62 * artCrowd(stars));
    const placed = [];
    const main = artMain(stars);
    main.sort((a, b) => a.phase - b.phase).forEach((star, i) => (star.step = main.length > 1 ? i / (main.length - 1) : 0.5));
    const first = new Set(main);
    for (const star of [...stars].sort((a, b) => first.has(b) - first.has(a) || b.near.length - a.near.length)) {
      const kin = star.near.filter((other) => placed.includes(other));
      let best = null;
      //: The emptiest of many places is an even spread: past the first few stars a shape is worth more than the room.
      const most = cluster.band || placed.length < EACH ? 12 : 2;
      for (let tries = 0; tries < most; tries++) {
        const { x: baseX, y: baseY } = artSpot(star.p, cluster, star, stars.length);
        const gap = Math.min(space, ...placed.map((other) => artFar(other, { baseX, baseY })));
        const score = gap - kin.reduce((sum, other) => sum + artFar(other, { baseX, baseY }), 0) / (kin.length * 2 || 1);
        if (!best || score > best.score) best = { baseX, baseY, score };
      }
      star.baseX = best.baseX;
      star.baseY = best.baseY;
      placed.push(star);
    }
    for (let round = 0; round < 40; round++) artSettle(cluster, stars, space);
    if (!cluster.band) artSpread(cluster, stars);
    if (cluster.band || stars.length < 3) return;
    //: Links draw a cluster in; opened out again, it fills the room it has.
    const mid = (key) => stars.reduce((sum, star) => sum + star[key], 0) / stars.length;
    const [mx, my] = [mid("baseX"), mid("baseY")];
    const reach = Math.max(...stars.map((star) => Math.hypot((star.baseX - mx) / cluster.rx, (star.baseY - my) / cluster.ry)));
    for (const star of stars) {
      star.baseX = cluster.x + (star.baseX - mx) / reach;
      star.baseY = cluster.y + (star.baseY - my) / reach;
    }
  }
  //: 1 for a card's stars, less the more there are past those.
  const artCrowd = (stars) => Math.min(1, (EACH / stars.length) ** 0.4);
  //: The stars a category's figure goes through: its longest notes.
  const artMain = (stars) => [...stars].sort((a, b) => b.size - a.size).slice(0, FIGURE);
  //: A cluster's stars take the room there is: where they stand close, each is smaller and its light shorter, so
  //: twenty four in a phone's cell are twenty four points and not one bright smear; and none stands so low that it,
  //: its drift or its ring crosses the name.
  function artRoom(cluster, stars) {
    const space = Math.sqrt((Math.PI * cluster.rx * cluster.ry) / stars.length);
    for (const star of stars) {
      star.size = Math.min(star.size, Math.max(2.4, space * (star.step === undefined ? 0.3 * artCrowd(stars) : 0.48)));
      star.halo = Math.min(3, Math.max(1.5, (space * 0.85) / star.size));
      const low = cluster.y + cluster.ry + 6 - star.amp - star.size / 2 - RING_GAP - 1;
      star.baseY = Math.min(star.baseY, Math.max(cluster.y, low));
    }
  }
  //: What the eye takes for a category's size is how far its stars go, and links had drawn the one with the most notes
  //: into the smallest knot. A set that settled closer than its oval is opened about its middle until half its stars
  //: are past this part of the way out; one star pushed off by itself comes back to the others.
  const FILL = 0.55;
  const STRAY = 1.7;
  function artSpread(c, stars) {
    const middle = (side) => stars.map((star) => star[side]).sort((a, b) => a - b)[Math.floor(stars.length / 2)];
    const [x, y] = [middle("baseX"), middle("baseY")];
    const out = (star) => Math.hypot((star.baseX - x) / c.rx, (star.baseY - y) / c.ry);
    const half = stars.map(out).sort((a, b) => a - b)[Math.floor(stars.length / 2)] || FILL;
    const by = Math.min(2, Math.max(1, FILL / half));
    for (const star of stars) {
      const at = out(star) || 1;
      const part = (Math.min(at, half * STRAY) * by) / at;
      const [dx, dy] = [(star.baseX - x) * part, (star.baseY - y) * part];
      const over = Math.max(1, Math.hypot(dx / c.rx, dy / c.ry));
      [star.baseX, star.baseY] = [c.x + dx / over, c.y + dy / over];
    }
  }
  function artSettle(c, stars, space) {
    const move = (a, b, by) => {
      const d = artFar(a, b) || 1;
      const [dx, dy] = [((b.baseX - a.baseX) / d) * by, ((b.baseY - a.baseY) / d) * by];
      //: On a band the place along it is the note's time, so only its height gives.
      if (!c.band) [a.baseX, b.baseX] = [a.baseX - dx, b.baseX + dx];
      [a.baseY, b.baseY] = [a.baseY - dy, b.baseY + dy];
    };
    stars.forEach((a, i) => {
      for (let j = i + 1; j < stars.length; j++) {
        const d = artFar(a, stars[j]);
        if (d < space * 0.8) move(a, stars[j], (space * 0.8 - d) * 0.25);
      }
      for (const b of a.near) if (b.cat === a.cat && artFar(a, b) > space * 1.4) move(a, b, (space * 1.4 - artFar(a, b)) * 0.06);
    });
    for (const star of stars) {
      const out = Math.hypot(c.band ? 0 : (star.baseX - c.x) / c.rx, (star.baseY - c.y) / c.ry);
      if (out <= 1) continue;
      if (!c.band) star.baseX = c.x + (star.baseX - c.x) / out;
      star.baseY = c.y + (star.baseY - c.y) / out;
    }
  }

  //: Each link between two of these stars once, the shortest first.
  function artLinks(stars, wanted) {
    const at = new Map(stars.map((star, i) => [star, i]));
    return stars
      .flatMap((a) => a.near.filter((b) => at.get(b) > at.get(a) && wanted(a, b)).map((b) => ({ a, b, d: artFar(a, b) })))
      .sort((x, y) => x.d - y.d);
  }
  //: The lines a cluster shows: the links that hold its stars together first, then its shortest, up to about one a
  //: star. A note with no link is a dot alone: no line is drawn that is not one.
  function artWeave(stars) {
    const links = artLinks(stars, (a, b) => a.cat === b.cat);
    const root = new Map();
    const top = (star) => (root.has(star) ? top(root.get(star)) : star);
    const spare = [];
    let room = Math.round(stars.length * 1.1);
    const draw = ({ a, b }) => (a.links.push(b), (room -= 1));
    for (const link of links) {
      const [a, b] = [top(link.a), top(link.b)];
      if (a === b) spare.push(link);
      else {
        root.set(a, b);
        draw(link);
      }
    }
    for (const link of spare) if (room > 0) draw(link);
  }
  //: The links across categories that are drawn: the shortest between any two.
  function artThreads(stars) {
    const drawn = new Set();
    for (const { a, b } of artLinks(stars, (x, y) => x.cat !== y.cat)) {
      const two = [a.cat, b.cat].sort().join("\u0000");
      if (drawn.size === THREADS || drawn.has(two)) continue;
      drawn.add(two);
      a.far.push(b);
    }
  }
  //: This week's notes shine and today's the most, the newest of them when there are many.
  function artShine(stars, now) {
    const week = now - 7 * 86_400_000;
    const at = (star) => new Date(star.note.created_at);
    const recent = stars.filter((star) => star.note && at(star) > week).sort((a, b) => at(b) - at(a));
    for (const star of recent.slice(0, FRESH)) star.fresh = at(star).toDateString() === new Date(now).toDateString() ? 2 : 1;
  }

  //: `roll` is Regenerate's: another number is another arrangement of the same notes.
  //: The greys (notes with no category, and the far threads) in the look's own hue, held faint. Read as the sky is
  //: laid out, which a change of look does (`refreshArtForTheme`).
  function tint() {
    const root = document.documentElement.dataset;
    const grey = /^(utilitarian|paper|mono)$/.test(root.palette) ? undefined : [Math.round(emblemHsl(currentAccentHex())[0]), 28];
    if (String(grey) === String(artCss.grey)) return;
    artCss.grey = grey;
    ART_CSS.clear();
  }

  function layout(groups, width, height, roll = 0) {
    tint();
    const clusters = artClusters(groups, width, height, roll);
    const byName = new Map(groups.map((group) => [group.name, group]));
    //: This notebook's shortest note is the smallest star and its longest the largest, by the logarithm
    //: between; notes within a factor of eight of each other use only part of that range.
    const lengths = groups.flatMap((group) => group.notes.map((note) => Math.log(Math.max(note.length, 20))));
    const least = Math.min(...lengths);
    const range = Math.max(Math.log(8), Math.max(...lengths) - least);
    const sized = (length) => (Math.log(Math.max(length, 20)) - least) / range;
    //: Stars are bigger in a taller sky, and in one with few of them.
    const few = groups.reduce((n, group) => n + group.count, 0) < 14 ? 1.2 : 1;
    const scale = Math.min(1.5, Math.max(1, Math.sqrt(height / 340))) * few;
    const sets = clusters.map((cluster) => artStars(Object.assign(cluster, { scale }), byName.get(cluster.name), sized, roll));
    const stars = sets.flat();
    const byNote = new Map(stars.filter((star) => star.note).map((star) => [star.note.id, star]));
    for (const star of stars) star.near = (star.note?.links || []).map((id) => byNote.get(id)).filter(Boolean);
    artShine(stars, Date.now());
    sets.forEach((set, i) => {
      artPlace(clusters[i], set);
      artRoom(clusters[i], set);
      artWeave(set);
      clusters[i].dust = Math.min(DUST, clusters[i].count - set.length);
      clusters[i].motes = artMotes(clusters[i], roll);
    });
    artThreads(stars);
    return { clusters, stars };
  }

  //: **One path and one fill per colour, not one per shape** (INBOX 1501's
  //: sweep: `scene` was 7 to 18 ms a frame at 4x, most of it a colour string
  //: and a stroke or two fills for every line and every star). A line's alpha and a
  //: star's twinkle are cut into steps too fine to see (0.03 and a twelfth), so
  //: the lines and the glows fall into a handful of buckets, each drawn as one
  //: `Path2D` with one `strokeStyle`/`fillStyle`; the bucket's colour string is made once (`ART_CSS`).
  const ART_CSS = new Map();
  const artCss = (hue, sat, light, alpha) => {
    const key = `${hue}|${sat}|${light}|${alpha}`;
    let css = ART_CSS.get(key);
    //: A negative hue is a grey: Quiet, Paper and Mono keep theirs, any other look turns it its own way (`tint`).
    const [h, s] = hue < 0 ? (artCss.grey ?? [-hue, 8]) : [hue, sat];
    if (!css) ART_CSS.set(key, (css = `hsla(${h}, ${s}%, ${light}%, ${alpha})`));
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
  //: From one star to another, the same curve whichever of the two it is drawn from.
  function artLine(path, a, b, bow) {
    path.moveTo(a.x, a.y);
    if (bow) path.quadraticCurveTo((a.x + b.x) / 2, (a.y + b.y) / 2 - Math.abs(b.x - a.x) * bow, b.x, b.y);
    else path.lineTo(b.x, b.y);
  }
  //: The threads, then the links.
  //: A line is as thin however close the view is (L-ui-modernisation-8505: come closer to, it was thicker than a star).
  function artDrawLines(ctx, particles, lines, { dark, zoom }) {
    if (lines <= 0) return;
    ctx.lineWidth = 1 / zoom;
    for (const [kind, strength] of [["far", 0.18], ["links", 0.78]]) {
      const buckets = new Map();
      for (const a of particles) {
        for (const b of a[kind] || []) {
          const alpha = strength * lines * Math.min(a.vis, b.vis) * Math.min(a.lit, b.lit);
          const path = artBucket(buckets, kind === "far" ? ART_GREY : a.hue, Math.round(alpha / ART_LINE_STEP));
          artLine(path, a, b, kind === "far" ? 0.14 : a.bow);
        }
      }
      for (const { hue, step, path } of buckets.values()) {
        ctx.strokeStyle = artCss(hue, dark ? 60 : 50, dark ? 72 : 45, (step * ART_LINE_STEP).toFixed(3));
        ctx.stroke(path);
      }
    }
  }
  //: Every link of the star in hand, whichever of them are drawn at rest.
  function artDrawHeld(ctx, star, { dark, zoom }) {
    ctx.beginPath();
    for (const other of star.near) if (other.lit > 0.05) artLine(ctx, star, other, star.bow);
    ctx.lineWidth = 1.4 / zoom;
    ctx.strokeStyle = artCss(star.hue, 80, dark ? 82 : 32, 0.95);
    ctx.stroke();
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
    for (const [stop, part] of [[0, 0.62], [0.2, 0.42], [0.45, 0.15], [0.7, 0.04], [1, 0]]) fall.addColorStop(stop, artCss(hue, dark ? 85 : 75, dark ? 66 : 55, dark ? part : (part * 0.7).toFixed(3)));
    ctx.fillStyle = fall;
    ctx.fillRect(0, 0, GLOW_PX, GLOW_PX);
    artGlows.set(key, canvas);
    return canvas;
  }
  //: **This week's star has a ring of its own colour** (four points of light, before: the owner has no taste for a star
  //: glint), and today's a heavier one. One path a colour and weight, as the cores are.
  const RING_GAP = 2.5;
  const artRingAt = (star) => star.drawSize / 2 + RING_GAP;
  //: The stars: a soft glow halo under a bright core, twinkling. Every halo is
  //: drawn, then every core, so a neighbour's halo never covers a core.
  function artDrawStars(ctx, dots, t, dark) {
    const cores = new Map();
    //: This week's and today's.
    const rings = [new Map(), new Map()];
    for (const dot of dots) {
      const twinkle = (0.85 + 0.15 * Math.sin(t * 2 + dot.phase)) * dot.vis * dot.lit;
      const step = Math.round(twinkle * ART_TWINKLE_STEPS);
      const { bright = 1 } = dot;
      const reach = dot.drawSize * dot.halo * (0.8 + 0.4 * bright);
      const shine = dot.fresh ? twinkle : twinkle * bright;
      //: A light too faint to see is not drawn: half the cost of a sky of a thousand old notes.
      //: Nor that of a star still to come, while the sky fills, or of one a search is not for.
      if (shine > 0.1 && dot.lit > 0.32) {
        ctx.globalAlpha = shine;
        ctx.drawImage(artGlow(dot.hue, dark), dot.x - reach, dot.y - reach, reach * 2, reach * 2);
      }
      if (dot.fresh && step > 0) {
        const ring = artBucket(rings[dot.fresh - 1], dot.hue, step);
        ring.moveTo(dot.x + artRingAt(dot), dot.y);
        ring.arc(dot.x, dot.y, artRingAt(dot), 0, Math.PI * 2);
      }
      const core = artBucket(cores, dot.hue, step);
      core.moveTo(dot.x + dot.drawSize / 2, dot.y);
      core.arc(dot.x, dot.y, dot.drawSize / 2, 0, Math.PI * 2);
    }
    ctx.globalAlpha = 1;
    for (const { hue, step, path } of cores.values()) {
      ctx.fillStyle = artCss(hue, 80, dark ? 82 : artCoreLight(hue), (step / ART_TWINKLE_STEPS).toFixed(3));
      ctx.fill(path);
    }
    rings.forEach((week, today) => {
      ctx.lineWidth = today ? 1.8 : 1.1;
      for (const { hue, step, path } of week.values()) {
        ctx.strokeStyle = artCss(hue, 80, dark ? 82 : artCoreLight(hue), (step / ART_TWINKLE_STEPS).toFixed(3));
        ctx.stroke(path);
      }
    });
  }

  //: The notes a category has past the ones it sends, thickest along its shape: how many there are, seen before it is
  //: read. The first few of them are the same few however many there are, so a day more adds to the haze and moves none.
  function artMotes(c, roll) {
    const p = artDice(artHash(`${c.name}|dust|${roll}`));
    return Array.from({ length: Math.max(0, c.dust) }, () => {
      const at = c.band ? artSpot(p, c, { idx: p.random(c.count), step: 0 }, c.count) : artBeside(p, c, p.random(), 1.15);
      return { ...at, r: p.random(0.5, 1.05) };
    });
  }
  function artDust(ctx, c, dark, many = c.motes.length) {
    if (!(many > 0)) return;
    ctx.fillStyle = artCss(c.hue, dark ? 75 : 70, dark ? 78 : 38, dark ? 0.62 : 0.5);
    //: Traced once for a number of them: the larger view lays the dust every frame.
    if (c.dusted?.many !== many) {
      const path = new Path2D();
      for (const { x, y, r } of c.motes.slice(0, many)) {
        path.moveTo(x + r, y);
        path.arc(x, y, r, 0, Math.PI * 2);
      }
      c.dusted = { many, path };
    }
    ctx.fill(c.dusted.path);
  }

  //: A cloud that reaches the side of the picture goes out before it: with no ground, the cut was a line across the card.
  function artFadeEdges(ctx, width, height) {
    const depth = Math.min(36, height * 0.12);
    ctx.globalCompositeOperation = "destination-out";
    for (const [x, y] of [[depth, 0], [-depth, 0], [0, depth], [0, -depth]]) {
      const [fromX, fromY] = [x < 0 ? width : 0, y < 0 ? height : 0];
      const edge = ctx.createLinearGradient(fromX, fromY, fromX + x, fromY + y);
      edge.addColorStop(0, "rgba(0, 0, 0, 1)");
      edge.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = edge;
      ctx.fillRect(0, 0, width, height);
    }
    ctx.globalCompositeOperation = "source-over";
  }

  //: Everything behind the stars, painted once for an arrangement and copied each frame: a cloud of each category's
  //: colour and its own dust, on nothing, so **the ground is the card's own surface** in every theme (L-ui-modernisation-6400;
  //: it was a well of the accent's hue, navy in the dark, with a sprinkle of far stars that read as dust). (The arcs of a star
  //: chart it had were drawn as a link across categories is, so a curve was a link or was nothing: L-general-4816.)
  //: The larger view lays the dust itself (`many`): there it is as much as there was on the day shown.
  //: The clouds are nothing but soft, so they are painted at a quarter of the size and drawn up once: the larger view's
  //: opened with the longest task of the page.
  const CLOUD_SCALE = 0.25;
  function artGround(clusters, { width, height, dark, scale, dusty }) {
    const [canvas, clouds] = [document.createElement("canvas"), document.createElement("canvas")];
    [canvas.width, canvas.height] = [Math.floor(width * scale), Math.floor(height * scale)];
    [clouds.width, clouds.height] = [Math.ceil(width * CLOUD_SCALE), Math.ceil(height * CLOUD_SCALE)];
    const soft = clouds.getContext("2d");
    soft.scale(clouds.width / width, clouds.height / height);
    for (const c of clusters) {
      const reach = c.rx * 1.7;
      soft.save();
      soft.translate(c.x, c.y);
      soft.scale(1, Math.min(1, (c.ry * 1.9) / reach));
      const cloud = soft.createRadialGradient(0, 0, 0, 0, 0, reach);
      for (const [stop, part] of [[0, 1], [0.35, 0.62], [0.7, 0.18], [1, 0]]) {
        cloud.addColorStop(stop, artCss(c.hue, dark ? 70 : 75, dark ? 58 : 68, ((dark ? 0.26 : 0.24) * part).toFixed(3)));
      }
      soft.fillStyle = cloud;
      soft.fillRect(-reach, -reach, reach * 2, reach * 2);
      soft.restore();
    }
    artFadeEdges(soft, width, height);
    const ctx = canvas.getContext("2d");
    ctx.scale(scale, scale);
    ctx.drawImage(clouds, 0, 0, width, height);
    if (dusty) for (const c of clusters) artDust(ctx, c, dark);
    return canvas;
  }

  //: A cluster's name and count as a picture, its rim and letters drawn once and copied each frame: outlining the
  //: letters was half of what a frame cost (222 of 402 ms in the first 2.6 s of a load at 4x CPU).
  //: Not kept while a font is still coming, or the name would stay in the one before it. `c.cut` is whether it lost letters.
  //: `c.onDay` is the count on a past day (dash-art-view.js `under`); unset, it is today's.
  function artSign(c, { rim, dark, font, scale }) {
    const said = c.onDay ?? c.count;
    if (c.sign?.scale === scale && c.sign.said === said) return c.sign;
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");
    const write = () => (ctx.font = `600 ${LABEL_PX}px ${font}`);
    write();
    const count = said === undefined || said === "" ? "" : `  ${said}`;
    const counted = count && ctx.measureText(count).width;
    const words = artFit(ctx, c.name, c.room - counted);
    c.cut = words !== c.name;
    const named = ctx.measureText(words).width;
    const [w, h] = [Math.ceil(named + counted) + 8, LABEL_PX * 2];
    canvas.width = w * scale;
    canvas.height = h * scale;
    ctx.scale(scale, scale);
    write();
    ctx.textBaseline = "middle";
    ctx.lineJoin = "round";
    ctx.lineWidth = 3;
    ctx.strokeStyle = rim;
    ctx.strokeText(words + count, 4, h / 2);
    ctx.fillStyle = artCss(c.hue, dark ? 60 : 55, dark ? 86 : 26, 1);
    ctx.fillText(words, 4, h / 2);
    ctx.fillStyle = artCss(c.hue, dark ? 30 : 30, dark ? 72 : 34, 1);
    ctx.fillText(count, 4 + named, h / 2);
    const sign = { canvas, w, h, scale, said };
    if (document.fonts?.status !== "loading") c.sign = sign;
    return sign;
  }

  //: **A name that is drawn can be read**: quieter goes down to this strength, 4.5:1 on the sky in both themes, and what
  //: is fainter than `least` is not said at all (a note read left its neighbours' names at 1.3 and 1.9:1).
  //: A category's name is in its own colour, nearer the sky's to begin with, so it may fade less far.
  const QUIETEST = 0.74;
  const QUIETEST_OWN = 0.9;
  const artSaid = (part, least, quietest = QUIETEST) => (part < least ? 0 : quietest + (1 - quietest) * Math.min(1, part));

  //: The names, in the sky under their clusters. Drawn after the view is undone, so they keep
  //: their size while the stars come closer; a rim of the card's own colour keeps a line off the letters.
  //: Where a name stands: under its cluster, and inside its own cell, so it is never cut by the sky's edge or a neighbour's.
  function artLabelAt(c, view, w) {
    const middle = view.sx(c.x) - w / 2;
    //: Nor under what stands on the sky (`bars`: a phone's zoom buttons lay over the last category's name).
    const y = view.sy(c.y + c.ry);
    const covers = (at) => view.bars?.find((bar) => at < bar.x + bar.w && at + w > bar.x && y + 24 > bar.y && y < bar.y + bar.h);
    const under = covers(middle);
    //: Beside it, or, with no room there either (the key open), not in pieces between the two.
    if (under) return under.x > w && !covers(under.x - w) ? under.x - w : -2 * w;
    const [from, to] = c.left === undefined ? [middle, middle] : [view.sx(c.left) + 2, view.sx(c.right) - w - 2];
    const at = to < from ? (from + to) / 2 : Math.min(to, Math.max(from, middle));
    //: Nor by the edge of what is in the open, while any of its own stars could be: past that it goes with them.
    const last = view.open[0] - w - 4;
    if (at > last) return at + w / 2 < view.open[0] ? last : at + w;
    if (at < 4) return at + w / 2 > 0 ? 4 : at - w;
    return at;
  }
  function artLabels(ctx, clusters, { view, strength, lit, ...ink }) {
    for (const c of clusters.flatMap((cluster) => [cluster, ...(cluster.marks || [])])) {
      const alpha = strength * artSaid(lit(c.cat || c.name), 0.02, QUIETEST_OWN);
      if (alpha < 0.02) continue;
      const { canvas, w, h, scale } = artSign(c, ink);
      //: On whole pixels, or the copy is a blur.
      const whole = (at) => Math.round(at * scale) / scale;
      ctx.globalAlpha = Math.min(1, alpha);
      ctx.drawImage(canvas, whole(artLabelAt(c, view, w)), whole(view.sy(c.y + c.ry) + LABEL_ROOM / 2 + 3 - h / 2), w, h);
    }
    ctx.globalAlpha = 1;
  }
  function artFit(ctx, words, room) {
    if (ctx.measureText(words).width <= room) return words;
    let cut = words;
    while (cut.length > 1 && ctx.measureText(`${cut}…`).width > room) cut = cut.slice(0, -1);
    return `${cut.trimEnd()}…`;
  }

  //: A star's name: its size and the most room it takes.
  const NAME_PX = 12;
  const NAME_ROOM = 190;
  //: A star's name as a picture, drawn once like a category's.
  function artNameSign(star, { rim, dark, font, scale }) {
    if (star.sign?.scale === scale) return star.sign;
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");
    const write = () => (ctx.font = `500 ${NAME_PX}px ${font}`);
    write();
    const words = artFit(ctx, star.note.title, NAME_ROOM);
    const [w, h] = [Math.ceil(ctx.measureText(words).width) + 8, NAME_PX + 8];
    canvas.width = w * scale;
    canvas.height = h * scale;
    ctx.scale(scale, scale);
    write();
    ctx.textBaseline = "middle";
    ctx.lineJoin = "round";
    ctx.lineWidth = 3;
    ctx.strokeStyle = rim;
    ctx.strokeText(words, 4, h / 2);
    ctx.fillStyle = dark ? "#eef0f6" : "#23252f";
    ctx.fillText(words, 4, h / 2);
    const sign = { canvas, w, h, scale };
    if (document.fonts?.status !== "loading") star.sign = sign;
    return sign;
  }

  //: In a category entered, all of its stars are named, the longest notes first.
  const artInside = (stars, name) => stars.filter((star) => star.note && star.cat === name).sort((a, b) => b.size - a.size).map((star) => ({ star, part: 1 }));

  //: Beside each star the first free side of four, the one it had last time before the others, so a drifting sky's names
  //: stay put; a name with no free side, clear of the other names and of every star, is left out. One picked to lead
  //: (`over`: the week's newest, a category's most linked) may lie over small stars: in a full sky nothing else was free,
  //: and two thousand notes had one name.
  const SMALL = 4.5;
  function artNames(ctx, sky, picks, born = () => 1) {
    const { clusters, camera, held, strength, ink, over: boxes = [] } = sky;
    const [width, height] = camera.open;
    const taken = clusters.map((c) => ({ x: artLabelAt(c, camera, c.sign?.w ?? 90), y: camera.sy(c.y + c.ry) + 2, w: c.sign?.w ?? 90, h: 24 }));
    taken.push(...boxes);
    //: The card naming the star in hand stands over it, or under it near the top.
    if (held && !sky.quiet) taken.push({ x: camera.sx(held.x) - 110, y: camera.sy(held.y) < 80 ? camera.sy(held.y) - 10 : camera.sy(held.y) - 76, w: 220, h: 86 });
    const small = [];
    for (const star of sky.stars) {
      if (born(star) <= 0.5 || (camera.focused && star.cat !== camera.focused)) continue;
      (star.fresh || star.drawSize > SMALL ? taken : small).push({ x: camera.sx(star.x) - 4, y: camera.sy(star.y) - 4, w: 8, h: 8 });
    }
    const meets = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
    const hits = (list, box) => list.some((other) => meets(box, other));
    const free = (box, over) => box.x > 2 && box.y > 2 && box.x + box.w < width - 2 && box.y + box.h < height - 2
      && !hits(taken, box) && (over || !hits(small, box));
    for (const { star, part, over, must, clear = 0, at } of picks) {
      const said = artSaid(part * star.lit, 0.25);
      if (!said) continue;
      const { canvas, w, h, scale } = artNameSign(star, ink);
      //: One out of view is named where its line leaves it (`at`).
      const off = (star.fresh ? artRingAt(star) : star.drawSize / 2) * camera.zoom() + 4 + clear;
      const round = ({ x, y }) => [{ x: x + off, y: y - h / 2 }, { x: x - off - w, y: y - h / 2 }, { x: x - w / 2, y: y + off }, { x: x - w / 2, y: y - off - h }];
      const spots = at ? [at, ...at.ways] : [{ x: camera.sx(star.x), y: camera.sy(star.y) }];
      const sides = round((at && spots.find((spot) => round(spot).some((box) => free({ ...box, w, h }, over)))) || spots[0]);
      const order = [star.side ?? 0, 0, 1, 2, 3];
      const side = order.find((i) => free({ ...sides[i], w, h })) ?? (over ? order.find((i) => free({ ...sides[i], w, h }, true)) : undefined) ?? (must ? order[0] : undefined);
      if (side === undefined) continue;
      star.side = side;
      taken.push({ ...sides[side], w, h });
      const whole = (at) => Math.round(at * scale) / scale;
      ctx.globalAlpha = said * strength;
      ctx.drawImage(canvas, whole(sides[side].x), whole(sides[side].y), w, h);
    }
    ctx.globalAlpha = 1;
  }

  //: The ring round the star in hand.
  function artRing(ctx, x, y, r, dark) {
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = dark ? "#fff" : "#1b1d28";
    ctx.stroke();
  }

  //: The most stars a card's sky names all of: a notebook this new is read note by note.
  const ART_NAMED = 12;
  function artSkyNames(ctx, sky) {
    const picks = sky.camera.focused ? artInside(sky.stars, sky.camera.focused) : sky.stars.length <= ART_NAMED ? sky.stars.filter((star) => star.note).map((star) => ({ star, part: 1 })) : [];
    if (picks.length) artNames(ctx, sky, picks);
  }

  //: How far out the larger view goes: further than the whole sky only to have a note and all it is linked to beside
  //: the panel; and how close a note that is read is looked at, where what it is linked to leaves the room.
  const ART_FARTHEST = 0.4;
  const ART_READ_AT = 2;

  //: **A note that is read stands in the sky left in the open with every note it is linked to and room for their names
  //: round it** (L-ui-modernisation-8505: it was only slid out from under the panel, and its links ran off the foot). As
  //: close as they allow, and then as near the middle as they leave it, up to a sixth of the way over towards the rest
  //: of the sky: at its edge the middle would show half a window of nothing. `open` is the width and height in the open.
  //: But never so far out that a narrow sky cannot be read (a phone's was drawn 165px wide for one link across it): there
  //: the nearest of them that fit are framed, and the others are named at the edge their line leaves by (`artLeaves`).
  const ART_READABLE_PX = 360;
  function artFrame(home, width, height, { star, near = [], open }) {
    const [w, h] = open;
    const [halfW, halfH] = [w / 2 - Math.min(110, w * 0.22), h / 2 - Math.min(48, h * 0.2)];
    const span = (all) => [Math.min(...all), Math.max(...all)];
    const box = (stars) => [span(stars.map((s) => s.baseX)), span(stars.map((s) => s.baseY))];
    const fit = ([[left, right], [top, foot]]) => Math.min((2 * halfW) / Math.max(1, right - left), (2 * halfH) / Math.max(1, foot - top));
    const least = Math.min(1, Math.max(ART_FARTHEST, ART_READABLE_PX / width));
    const far = (s) => Math.hypot(s.baseX - star.baseX, s.baseY - star.baseY);
    const seen = [star];
    for (const other of [...near].sort((a, b) => far(a) - far(b))) if (fit(box([...seen, other])) >= least) seen.push(other);
    const [[left, right], [top, foot]] = box(seen);
    const k = Math.min(Math.max(home.k, ART_READ_AT), Math.max(least, fit(box(seen))));
    const middle = (at, low, high, half) => (high - half > low + half ? (low + high) / 2 : Math.min(low + half, Math.max(high - half, at)));
    const lean = (at, mid, most) => at + Math.max(-most, Math.min(most, mid - at));
    const x = middle(lean(star.baseX, width / 2, w / 6 / k), left, right, halfW / k);
    const y = middle(lean(star.baseY, height / 2, h / 6 / k), top, foot, halfH / k);
    return { k, x: x + (width - w) / 2 / k, y: y + (height - h) / 2 / k };
  }

  //: Where the line from one star to another leaves the open sky, a little way in, and `ways` further back along it for
  //: its name, where something stands at the edge; `null` while the other is in view.
  const EDGE_IN = 14;
  function artLeaves(camera, star, other) {
    const [w, h] = camera.open;
    const [x, y, toX, toY] = [camera.sx(star.x), camera.sy(star.y), camera.sx(other.x), camera.sy(other.y)];
    const inside = (at, size) => at >= 0 && at <= size;
    if ((inside(toX, w) && inside(toY, h)) || !inside(x, w) || !inside(y, h)) return null;
    const share = (from, to, size) => (to === from ? 1 : ((to > from ? size - EDGE_IN : EDGE_IN) - from) / (to - from));
    const part = Math.max(0, Math.min(1, share(x, toX, w), share(y, toY, h)));
    const [last, ...ways] = [1, 0.85, 0.7, 0.55].map((back) => ({ x: x + (toX - x) * part * back, y: y + (toY - y) * part * back }));
    return { ...last, ways };
  }

  const draws = { artDust, artDrawLines, artDrawHeld, artDrawStars, artGround, artLabels, artNames, artSkyNames, artRing };
  window.dashArtStill.sky = { CATEGORIES, ART_GREY, layout, artBright, artInside, artFit, artFrame, artLeaves, ART_FARTHEST, ...draws };
})();
