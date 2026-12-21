// documents-flow-layout.js: our own layout for a plain flowchart (L-documents-311, owner 2026-12-20: Mermaid lays a 40-block
// chart out again from nothing on every edit, 100 to 174 ms in one task, and has no incremental mode). Lazy: mermaid-draw.js
// asks for it when a `flowchart` or `graph` source is drawn; any other kind, and any flowchart this file does not draw
// (groups, classes, kept lines, Markdown labels, cycles), goes to Mermaid's frame as before (`draw` returns null).
//
// The layout is layered: a block's rank is its longest path from a source block; an arrow that skips ranks runs through a
// thin stand-in in each rank it crosses, so it passes between blocks. Within a rank blocks are ordered by the mean place of
// their parents (one sweep down, then one up) and placed on that mean, pushed apart to the spacing below. Adding a block
// changes the ranks from its own down: the ranks above keep the order and places they had (`memo`), so the picture above
// the edit holds still and only the rest is laid out again. Arrows are right-angled: down from the block, across on a
// track of their own in the gap, down into the next. The SVG copies Mermaid's ids and classes (`<svg id>-flowchart-<id>-<n>`
// groups with a translate and a shape before the label, `L_<from>_<to>_<n>` paths) so the builder's boxes, arrow pick,
// link layer and screen-reader line read it as they read Mermaid's.
(() => {
  const GAP = 50; //: between blocks in a rank (Mermaid's nodeSpacing)
  const RANK = 50; //: between ranks (rankSpacing)
  const LABEL = 12; //: added to a gap that holds an arrow's words, with the words' own depth
  const WRAP = 200; //: a label wraps at this width, as Mermaid's does
  const LINE = 24;
  const STAND = 8; //: the width of an arrow's stand-in in a rank it crosses
  const MARGIN = 8;
  const MEMO_MAX = 8;
  const memo = [];
  const SHAPES = new Set(["rect", "round", "stadium", "diamond", "circle", "hexagon", "cylinder", "parallelogram"]);

  let pen = null;
  //: Text width in the picture's own font. The <img> draws the SVG with the same system font, so a canvas measures it.
  function measure(text, family) {
    if (api.measure) return api.measure(text);
    if (!pen && typeof document !== "undefined") pen = document.createElement("canvas").getContext("2d");
    if (!pen) return text.length * 8.6;
    pen.font = `16px ${family}`;
    return pen.measureText(text).width;
  }

  //: The lines a label is drawn as: `<br/>` breaks, then words wrap at WRAP.
  function lines(text, family) {
    const out = [];
    for (const part of String(text).split(/<br\s*\/?>/i)) {
      let row = "";
      for (const word of part.split(/\s+/).filter(Boolean)) {
        const next = row ? `${row} ${word}` : word;
        if (row && measure(next, family) > WRAP) out.push(row), (row = word);
        else row = next;
      }
      out.push(row);
    }
    const widths = out.map((row) => measure(row, family));
    return { rows: out, w: Math.max(0, ...widths), h: out.length * LINE };
  }

  //: A block's outline for its words (w, h the box, `tw`, `th` the words): sizes near Mermaid's own.
  function blockSize(shape, tw, th) {
    if (shape === "diamond") {
      const s = Math.max(100, tw + th + 40);
      return { w: s, h: s };
    }
    if (shape === "circle") {
      const d = 2 * Math.max(40, tw / 2 + 16);
      return { w: d, h: d };
    }
    if (shape === "cylinder") {
      const w = Math.max(100, tw + 40);
      const ry = w / 2 / (2.5 + w / 50);
      return { w, h: th + 24 + 2 * ry, ry };
    }
    const h = Math.max(shape === "round" ? 50 : 44, th + 20);
    const ends = shape === "stadium" || shape === "hexagon" || shape === "parallelogram" ? h : 0;
    return { w: Math.max(150, tw + 60 + ends), h };
  }

  //: Whether this file draws `m`; null when Mermaid should.
  function plain(m) {
    if (!m || m.kind !== "flowchart" || !m.nodes.length || m.nodes.length > 120) return false;
    if (m.subgraphs?.length || m.kept?.length || (m.front || []).some((line) => !/^\s*%%(?!\{)/.test(line))) return false;
    //: Words only: a tag other than <br/>, an entity or a Mermaid `#name;` code is drawn by Mermaid.
    const words = (text) => !/<(?!br\s*\/?>)|&#?\w+;|#\w+;/i.test(String(text || ""));
    if (m.nodes.some((n) => n.md || n.meta || n.cls || n.group || !SHAPES.has(n.shape) || !words(n.text))) return false;
    const pairs = new Set();
    for (const e of m.edges) {
      const pair = `${e.from}\u0000${e.to}`;
      if (e.id || e.from === e.to || !words(e.label) || pairs.has(pair)) return false;
      pairs.add(pair);
    }
    return true;
  }

  //: Each block's rank, the longest path to it from a block with no arrow in; null for a cycle.
  function ranks(m) {
    const rank = new Map(m.nodes.map((n) => [n.id, 0]));
    const into = new Map(m.nodes.map((n) => [n.id, 0]));
    const next = new Map(m.nodes.map((n) => [n.id, []]));
    for (const e of m.edges) next.get(e.from).push(e.to), into.set(e.to, into.get(e.to) + 1);
    const ready = m.nodes.filter((n) => !into.get(n.id)).map((n) => n.id);
    let seen = 0;
    while (ready.length) {
      const id = ready.shift();
      seen++;
      for (const to of next.get(id)) {
        rank.set(to, Math.max(rank.get(to), rank.get(id) + 1));
        into.set(to, into.get(to) - 1);
        if (!into.get(to)) ready.push(to);
      }
    }
    return seen === m.nodes.length ? rank : null;
  }

  //: The layers: real blocks and stand-ins, each `{key, cross, main, up: [keys]}`, with a signature per rank that says
  //: whether it is laid out as it was (its members, their sizes, what feeds them, the words on the arrows into it).
  function layers(m, rank, size, across, said) {
    const height = Math.max(0, ...rank.values()) + 1;
    const rows = Array.from({ length: height }, () => []);
    const item = new Map();
    for (const n of m.nodes) {
      const s = size.get(n.id);
      const it = { key: n.id, cross: across ? s.w : s.h, main: across ? s.h : s.w, up: [], words: [] };
      item.set(n.id, it);
      rows[rank.get(n.id)].push(it);
    }
    const chains = [];
    m.edges.forEach((e, i) => {
      const chain = [e.from];
      for (let r = rank.get(e.from) + 1; r < rank.get(e.to); r++) {
        const it = { key: `\u0001${i}.${r}`, cross: STAND, main: 0, up: [chain[chain.length - 1]], words: [], stand: true };
        item.set(it.key, it);
        rows[r].push(it);
        chain.push(it.key);
      }
      item.get(e.to).up.push(chain[chain.length - 1]);
      if (e.label) item.get(e.to).words.push(Math.round(across ? said.get(i).h : said.get(i).w));
      chain.push(e.to);
      chains.push(chain);
    });
    const sigs = rows.map((row) => JSON.stringify(row.map((it) => [it.key, Math.round(it.cross), Math.round(it.main), [...it.up].sort(), it.words])));
    return { rows, item, chains, sigs };
  }

  //: Order rank `r` by the mean place of the neighbours in `by` (the rank above going down, below going up); a block with
  //: none keeps its place in the order it had.
  function sortBy(row, places) {
    const mean = (keys) => (keys.length ? keys.reduce((sum, k) => sum + (places.get(k) ?? 0), 0) / keys.length : null);
    const scored = row.map((it, i) => ({ it, i, at: mean(it.near) }));
    let last = 0;
    for (const s of scored) s.at = s.at === null ? last : (last = s.at);
    return scored.sort((a, b) => a.at - b.at || a.i - b.i).map((s) => s.it);
  }

  //: Place a rank on the centres `want` gives (null: no wish), pushed apart to GAP in its order, then moved as one so it
  //: sits on those centres on average.
  function place(row, at, want) {
    const wish = row.map(want);
    const x = [];
    row.forEach((it, i) => {
      const room = i ? x[i - 1] + (row[i - 1].cross + it.cross) / 2 + (it.stand || row[i - 1].stand ? GAP / 2 : GAP) : -Infinity;
      x.push(Math.max(wish[i] ?? (i ? room : 0), room));
    });
    const off = wish.map((w, i) => (w === null ? null : x[i] - w)).filter((d) => d !== null);
    const shift = off.length ? off.reduce((a, b) => a + b, 0) / off.length : (x[x.length - 1] + x[0]) / 2;
    row.forEach((it, i) => at.set(it.key, x[i] - shift));
  }
  const centre = (keys, at) => (keys.length ? keys.reduce((sum, k) => sum + at.get(k), 0) / keys.length : null);

  //: The layout: kept ranks from the closest memo, the rest ordered and placed again.
  function arrange(m, size, said) {
    const rank = ranks(m);
    if (!rank) return null;
    const across = m.dir !== "LR" && m.dir !== "RL";
    const L = layers(m, rank, size, across, said);
    let base = null;
    let kept = 0;
    for (const old of memo) {
      if (old.across !== across) continue;
      let r = 0;
      while (r < L.sigs.length && r < old.sigs.length && L.sigs[r] === old.sigs[r]) r++;
      if (r > kept) (kept = r), (base = old);
    }
    const order = L.rows.map((row, r) => (r < kept ? base.order[r].map((k) => L.item.get(k)) : row));
    //: Down: each changed rank by its parents' order; up: each changed rank but the last by its children's.
    const index = new Map();
    order.forEach((row, r) => {
      if (r >= kept && r) {
        for (const it of row) it.near = it.up;
        order[r] = sortBy(row, index);
      }
      order[r].forEach((it, i) => index.set(it.key, i));
    });
    const down = new Map();
    for (const it of L.item.values()) for (const k of it.up) (down.get(k) || down.set(k, []).get(k)).push(it.key);
    for (let r = order.length - 2; r >= Math.max(kept, 1); r--) {
      for (const it of order[r]) it.near = down.get(it.key) || [];
      order[r] = sortBy(order[r], index);
      order[r].forEach((it, i) => index.set(it.key, i));
    }
    //: Places: down on the parents, then each changed rank but the last back up on its children, so a parent sits over them.
    const at = new Map();
    order.forEach((row, r) => {
      if (r < kept) for (const it of row) at.set(it.key, base.at.get(it.key));
      else place(row, at, (it) => centre(it.up, at));
    });
    for (let r = order.length - 2; r >= Math.max(kept, 1); r--) place(order[r], at, (it) => centre(down.get(it.key) || [], at) ?? at.get(it.key));
    const entry = { across, sigs: L.sigs, order: order.map((row) => row.map((it) => it.key)), at };
    if (base) memo.splice(memo.indexOf(base), 1);
    memo.unshift(entry);
    memo.length = Math.min(memo.length, MEMO_MAX);
    //: The main axis: each rank's band is as deep as its deepest block; a gap is deeper when it holds words.
    const band = [];
    let v = 0;
    order.forEach((row, r) => {
      if (r) v += RANK + Math.max(0, ...row.flatMap((it) => it.words.map((w) => w + LABEL)));
      const depth = Math.max(0, ...row.map((it) => it.main));
      band.push({ from: v, mid: v + depth / 2, to: v + depth });
      v += depth;
    });
    return { across, rank, L, order, at, band, kept };
  }

  const esc = (text) => String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const n1 = (x) => Math.round(x * 10) / 10;
  const tint = (hue) => "#" + [1, 3, 5].map((i) => Math.round(parseInt(hue.slice(i, i + 2), 16) * 0.25 + 191.25).toString(16).padStart(2, "0")).join("");

  //: A block's outline about its centre.
  function outline(shape, s) {
    const w = n1(s.w / 2);
    const h = n1(s.h / 2);
    if (shape === "circle") return `<circle class="basic label-container shape" r="${w}" cx="0" cy="0"/>`;
    if (shape === "diamond") return `<polygon class="label-container shape" points="0,${-h} ${w},0 0,${h} ${-w},0"/>`;
    if (shape === "hexagon") return `<polygon class="label-container shape" points="${-w + h / 2},${-h} ${w - h / 2},${-h} ${w},0 ${w - h / 2},${h} ${-w + h / 2},${h} ${-w},0"/>`;
    if (shape === "parallelogram") return `<polygon class="label-container shape" points="${-w + h},${-h} ${w},${-h} ${w - h},${h} ${-w},${h}"/>`;
    if (shape === "cylinder") {
      const ry = n1(s.ry);
      const body = n1(s.h - 2 * ry);
      return `<path class="basic label-container shape" d="M${-w},${-h + ry} a${w},${ry} 0,0,0 ${2 * w},0 a${w},${ry} 0,0,0 ${-2 * w},0 l0,${body} a${w},${ry} 0,0,0 ${2 * w},0 l0,${-body}"/>`;
    }
    const r = shape === "stadium" ? h : shape === "round" ? 5 : 0;
    return `<rect class="basic label-container shape"${r ? ` rx="${r}" ry="${r}"` : ""} x="${-w}" y="${-h}" width="${n1(s.w)}" height="${n1(s.h)}"/>`;
  }

  //: Words centred on the origin, one tspan row per line (the builder's quick relabel swaps a one-row label in place).
  const words = (rows) => `<text text-anchor="middle">${rows.map((row, i) => `<tspan class="text-outer-tspan row" x="0" y="${n1(-(rows.length * LINE) / 2 + LINE * i + 17)}"><tspan class="text-inner-tspan">${esc(row)}</tspan></tspan>`).join("")}</text>`;

  //: The arrows' paths and words. A track per arrow source in each gap, in the order of their places, so two arrows never share a crossing line.
  function arrows(m, lay, said, xy, grow, id) {
    const { across, L, order, at, band } = lay;
    const rankOf = (key) => order.findIndex((row) => row.some((it) => it.key === key));
    const tracks = new Map();
    const gapOf = new Map();
    L.chains.forEach((chain) => {
      for (let i = 0; i + 1 < chain.length; i++) {
        const r = rankOf(chain[i]);
        const list = tracks.get(r) || tracks.set(r, []).get(r);
        if (at.get(chain[i]) !== at.get(chain[i + 1]) && !list.includes(chain[i])) list.push(chain[i]);
        gapOf.set(`${chain[i]}>${chain[i + 1]}`, r);
      }
    });
    for (const list of tracks.values()) list.sort((a, b) => at.get(a) - at.get(b));
    const trackAt = (r, key) => {
      const list = tracks.get(r) || [];
      const room = RANK - 16;
      return band[r].to + 8 + (room * (list.indexOf(key) + 1)) / (list.length + 1);
    };
    const ends = (key, r) => {
      const it = L.item.get(key);
      return it.stand ? [band[r].from, band[r].to] : [band[r].mid - it.main / 2, band[r].mid + it.main / 2];
    };
    const inks = new Set();
    const paths = [];
    const labels = [];
    //: Two worded arrows into one block sit side by side on its way in.
    const told = new Map();
    const telling = (to) => m.edges.filter((e) => e.to === to && e.label);
    m.edges.forEach((e, i) => {
      const chain = L.chains[i];
      const pts = [];
      for (let j = 0; j + 1 < chain.length; j++) {
        const a = chain[j];
        const b = chain[j + 1];
        const r = gapOf.get(`${a}>${b}`);
        const [, aEnd] = ends(a, r);
        const [bTop] = ends(b, r + 1);
        const ua = at.get(a);
        const ub = at.get(b);
        if (!j) pts.push([ua, aEnd]);
        if (ua !== ub) {
          const t = trackAt(r, a);
          pts.push([ua, t], [ub, t]);
        }
        pts.push([ub, bTop]);
      }
      const drawn = pts.filter((p, k) => !k || p[0] !== pts[k - 1][0] || p[1] !== pts[k - 1][1]).map(([u, v]) => xy(u, v));
      for (const [x, y] of drawn) grow(x, y);
      const ink = /^#[0-9a-f]{6}$/i.test(e.colour || "") ? e.colour.slice(1).toLowerCase() : "";
      if (ink) inks.add(ink);
      const end = ink ? `${id}-end-${ink}` : `${id}-end`;
      const cls = `flowchart-link edge-thickness-${e.style === "thick" ? "thick" : "normal"} edge-pattern-${e.style === "dotted" ? "dotted" : "solid"}${ink ? ` ink-${ink}` : ""}`;
      const name = `L_${e.from}_${e.to}_0`;
      const marks = `${e.arrow ? ` marker-end="url(#${end})"` : ""}${e.arrow && e.both ? ` marker-start="url(#${end}-start)"` : ""}`;
      paths.push(`<path d="M${drawn.map(([x, y]) => `${n1(x)},${n1(y)}`).join(" L")}" id="${id}-${esc(name)}" class="${cls}" data-id="${esc(name)}"${marks}/>`);
      if (e.label) {
        //: On the last stretch, in the room the gap was given for words.
        const t = said.get(i);
        const r = rankOf(e.to);
        const { w, h } = t;
        const peers = telling(e.to);
        const k = told.get(e.to) || 0;
        told.set(e.to, k + 1);
        const [x, y] = xy(at.get(e.to) + (k - (peers.length - 1) / 2) * ((across ? w : h) + 8), band[r].from - (across ? h : w) / 2 - LABEL / 2);
        grow(x, y, w, h);
        labels.push(`<g class="edgeLabel" transform="translate(${n1(x)}, ${n1(y)})"><g class="label" data-id="${esc(name)}"><rect class="background" x="${n1(-w / 2)}" y="${n1(-h / 2)}" width="${n1(w)}" height="${n1(h)}"/>${words(t.rows)}</g></g>`);
      }
    });
    return { paths, labels, inks };
  }

  //: The whole SVG: Mermaid's frame of groups, a sheet of the theme's colours, one marker per arrow colour.
  function sheet(m, vars, box, id, inks, nodes, paths, labels) {
    const [x0, y0] = [box[0] - MARGIN, box[1] - MARGIN];
    const [vw, vh] = [box[2] - box[0] + 2 * MARGIN, box[3] - box[1] + 2 * MARGIN];
    const c = (name, fallback) => esc(vars[name] || fallback);
    const marker = (name, colour) =>
      `<marker id="${name}" viewBox="0 0 10 10" refX="10" refY="5" markerUnits="userSpaceOnUse" markerWidth="8" markerHeight="8" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="${colour}"/></marker>` +
      `<marker id="${name}-start" viewBox="0 0 10 10" refX="10" refY="5" markerUnits="userSpaceOnUse" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="${colour}"/></marker>`;
    const hues = [...new Set(m.nodes.map((n) => (/^#[0-9a-f]{6}$/i.test(n.fill || "") ? n.fill.slice(1).toLowerCase() : "")).filter(Boolean))];
    const style =
      `#${id}{font-family:${c("fontFamily", "system-ui, sans-serif")};font-size:16px}` +
      `#${id} .node .shape{fill:${c("primaryColor", "#dee5f8")};stroke:${c("primaryBorderColor", "#2f5bd3")};stroke-width:1px}` +
      `#${id} .node .label text{fill:${c("primaryTextColor", "#1c1c1a")}}` +
      `#${id} .flowchart-link{stroke:${c("lineColor", "#60605f")};fill:none}` +
      `#${id} .edge-thickness-normal{stroke-width:1px}#${id} .edge-thickness-thick{stroke-width:3.5px}#${id} .edge-pattern-dotted{stroke-dasharray:2}` +
      `#${id} .edgeLabel rect{fill:${c("edgeLabelBackground", "#ffffff")}}#${id} .edgeLabel text{fill:${c("textColor", "#1c1c1a")}}` +
      hues.map((h) => `#${id} .tint-${h} .shape{fill:${tint("#" + h)};stroke:#${h}}#${id} .tint-${h} .label text{fill:#1a1a1a}`).join("") +
      [...inks].map((h) => `#${id} .ink-${h}{stroke:#${h};stroke-width:2px}`).join("");
    return (
      `<svg xmlns="http://www.w3.org/2000/svg" id="${id}" class="flowchart" viewBox="${n1(x0)} ${n1(y0)} ${n1(vw)} ${n1(vh)}" width="${Math.ceil(vw)}" height="${Math.ceil(vh)}" role="graphics-document document" aria-roledescription="flowchart-v2">` +
      `<rect x="${n1(x0)}" y="${n1(y0)}" width="${n1(vw)}" height="${n1(vh)}" fill="${c("background", "#ffffff")}"/><style>${style}</style>` +
      `<defs>${marker(`${id}-end`, c("lineColor", "#60605f"))}${[...inks].map((h) => marker(`${id}-end-${h}`, `#${h}`)).join("")}</defs>` +
      `<g class="root"><g class="clusters"/><g class="edgePaths">${paths.join("")}</g><g class="edgeLabels">${labels.join("")}</g><g class="nodes">${nodes.join("")}</g></g></svg>`
    );
  }

  //: The picture for `source`, `{svg}`, or null when Mermaid should draw it.
  function draw(source, vars = {}, model = typeof window !== "undefined" ? window.diagramModel : null) {
    const m = model?.parse?.(source);
    if (!plain(m)) return null;
    const family = vars.fontFamily || "system-ui, sans-serif";
    const text = new Map();
    const size = new Map();
    for (const n of m.nodes) {
      const t = lines(n.text, family);
      text.set(n.id, t);
      size.set(n.id, blockSize(n.shape, t.w, t.h));
    }
    //: An arrow's words, measured first: the gap they sit in is made deep enough for them.
    const said = new Map();
    m.edges.forEach((e, i) => {
      if (!e.label) return;
      const t = lines(e.label, family);
      said.set(i, { ...t, w: t.w + 8 });
    });
    const lay = arrange(m, size, said);
    if (!lay) return null;
    const { across, at, band } = lay;
    const flip = m.dir === "BT" || m.dir === "RL";
    //: (cross, main) to the picture's (x, y).
    const xy = (u, v) => (across ? [u, flip ? -v : v] : [flip ? -v : v, u]);
    const box = [Infinity, Infinity, -Infinity, -Infinity];
    const grow = (x, y, w = 0, h = 0) => {
      box[0] = Math.min(box[0], x - w / 2);
      box[1] = Math.min(box[1], y - h / 2);
      box[2] = Math.max(box[2], x + w / 2);
      box[3] = Math.max(box[3], y + h / 2);
    };
    const id = "mmd-flow";
    const nodes = m.nodes.map((n, i) => {
      const s = size.get(n.id);
      const [x, y] = xy(at.get(n.id), band[lay.rank.get(n.id)].mid);
      grow(x, y, s.w, s.h);
      const hue = /^#[0-9a-f]{6}$/i.test(n.fill || "") ? ` tint-${n.fill.slice(1).toLowerCase()}` : "";
      return `<g class="node default${hue}" id="${id}-flowchart-${esc(n.id)}-${i}" transform="translate(${n1(x)}, ${n1(y)})">${outline(n.shape, s)}<g class="label">${words(text.get(n.id).rows)}</g></g>`;
    });
    const { paths, labels, inks } = arrows(m, lay, said, xy, grow, id);
    const svg = sheet(m, vars, box, id, inks, nodes, paths, labels);
    return { svg, own: true, kept: lay.kept };
  }

  const api = { draw, plain, ranks, arrange, measure: null, memo };
  if (typeof window !== "undefined") window.flowLayout = api;
  if (typeof module !== "undefined") module.exports = api;
})();
