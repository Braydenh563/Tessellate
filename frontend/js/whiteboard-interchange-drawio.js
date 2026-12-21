// whiteboard-interchange-drawio.js: the draw.io writer: styles, shapes, plan and the edge path, out of whiteboard-interchange.js (L-world-class-914 size cap).
// Classic script, wrapped; loads right after whiteboard-interchange.js, sharing the `window.WbInterchangeKit` kit.

(() => {
  const kit = window.WbInterchangeKit;

  //: **A `.drawio` file, cell by cell** (INBOX 797, canvasdepth; the draw.io
  //: programme's decision 3 maps each style key to the board's own). A style
  //: string `ellipse;fillColor=#dae8fc;` as keys, its bare first word (the
  //: shape: ellipse, rhombus, text, swimlane) as `_kind`.
  function wbDrawioStyle(style) {
    const out = {};
    for (const part of String(style || "").split(";")) {
      if (!part) continue;
      const eq = part.indexOf("=");
      if (eq < 0) {
        if (!out._kind) out._kind = part.trim();
        out[part.trim()] = "1";
      } else {
        out[part.slice(0, eq).trim()] = part.slice(eq + 1).trim();
      }
    }
    return out;
  }

  //: A label as plain text: draw.io keeps HTML in `value` when `html=1`. Read
  //: with string rules, not a parser, so nothing in a file can run. A cell
  //: whose style says `html=0` holds plain text (this app's own export writes
  //: it so), kept as it stands.
  function wbDrawioText(value, html = true) {
    if (!html) return String(value || "").trim();
    const named = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " " };
    return String(value || "")
      .replace(/<br\s*\/?>/gi, "\n")
      .replace(/<\/(div|p|li)>/gi, "\n")
      .replace(/<[^>]*>/g, "")
      .replace(/&(#x?[0-9a-f]+|[a-z]+);/gi, (m, code) => {
        if (code[0] !== "#") return named[code.toLowerCase()] ?? m;
        const n = code[1] === "x" || code[1] === "X" ? parseInt(code.slice(2), 16) : parseInt(code.slice(1), 10);
        return Number.isFinite(n) && n > 0 && n < 0x110000 ? String.fromCodePoint(n) : m;
      })
      .split("\n").map((l) => l.trim()).filter((l, i, all) => l || (i > 0 && i < all.length - 1)).join("\n").trim();
  }

  //: draw.io's ends to the board's (decision 3's caps row).
  const WB_DRAWIO_CAPS = { classic: "arrow", block: "arrow", open: "arrow", openThin: "arrow", classicThin: "arrow", blockThin: "arrow", oval: "circle", ERone: "er-one-only", ERmandOne: "er-one", ERmany: "er-many", ERoneToMany: "er-one-many", ERzeroToOne: "er-zero-one", ERzeroToMany: "er-zero-many", cross: "cross", openAsync: "half-arrow", async: "half-arrow", doubleBlock: "double-arrow" };
  //: Style keys with no counterpart here, counted in the import's report.
  const WB_DRAWIO_DROPPED = ["sketch", "glass", "comic"];

  //: A vertex's look in the board's keys: stroke, fill, width (draw.io 1 is
  //: the board's 2), dash, label colour, size and weight.
  function wbDrawioLook(s) {
    const hex = (v) => (/^#[0-9a-f]{6}$/i.test(v || "") ? v.toLowerCase() : null);
    const look = {};
    if (s.strokeColor === "none") look.noStroke = true;
    else if (hex(s.strokeColor)) look.color = hex(s.strokeColor);
    //: draw.io's fillOpacity and strokeOpacity are percentages, 100 when absent.
    const pct = (v) => (v === undefined || v === "" || !Number.isFinite(Number(v)) ? null : Math.max(0, Math.min(100, Number(v))) / 100);
    if (hex(s.fillColor)) Object.assign(look, { fill: hex(s.fillColor), fillOpacity: pct(s.fillOpacity) ?? 1 });
    if (pct(s.strokeOpacity) !== null && pct(s.strokeOpacity) < 1) look.opacity = pct(s.strokeOpacity);
    if (hex(s.fontColor)) look.label_color = hex(s.fontColor);
    if (Number(s.fontStyle) & 1) look.label_bold = true;
    if (Number(s.fontStyle) & 2) look.label_italic = true;
    if (Number(s.fontSize) > 0) look.label_size = Math.round(Number(s.fontSize));
    look.width = Math.max(1, Math.round((Number(s.strokeWidth) || 1) * 2));
    if (s.dashed === "1") look.dash = "dashed";
    //: A gradient needs the fill it starts from; draw.io's direction is the board's (`gradientDirection` south by default).
    if (look.fill && hex(s.gradientColor)) look.gradient = { to: hex(s.gradientColor), dir: { south: "s", north: "n", east: "e", west: "w", radial: "radial" }[s.gradientDirection] || "s" };
    //: draw.io's shadow is a soft drop two across and three down.
    if (s.shadow === "1") Object.assign(look, { shadow: true, shadow_x: 2, shadow_y: 3, shadow_blur: 4 });
    return look;
  }

  //: **A shape's own connection points in a draw.io style** (a property of `wbDrawioStyle`, to add no global) (`points=[[x,y,perimeter,dx,dy],...]`, L-whiteboard-13): the two
  //: fractions of the box, whether the point slides to the outline, and a pixel offset from there. They are the shape's
  //: `ports` (the name is the board's own and has no place in the style). `read` is bounded as the server bounds them.
  wbDrawioStyle.points = {
    MAX: 64,
    OFFSET: 2000,
    read(style) {
      let list = null;
      try { list = JSON.parse(style?.points); } catch { return []; }
      if (!Array.isArray(list)) return [];
      const round = (n) => Math.round(n * 1e4) / 1e4;
      const out = [];
      for (const q of list) {
        if (!Array.isArray(q) || !Number.isFinite(q[0]) || !Number.isFinite(q[1]) || Math.abs(q[0]) > 4 || Math.abs(q[1]) > 4) continue;
        const port = { x: round(q[0]), y: round(q[1]) };
        if (Number(q[2]) === 1) port.perimeter = true;
        for (const [key, i] of [["dx", 3], ["dy", 4]]) {
          const n = Number(q[i]);
          if (Number.isFinite(n) && n !== 0) port[key] = round(Math.max(-wbDrawioStyle.points.OFFSET, Math.min(wbDrawioStyle.points.OFFSET, n)));
        }
        out.push(port);
        if (out.length >= wbDrawioStyle.points.MAX) break;
      }
      return out;
    },
    write(ports) {
      const list = (Array.isArray(ports) ? ports : []).filter((q) => Number.isFinite(q?.x) && Number.isFinite(q?.y)).slice(0, wbDrawioStyle.points.MAX);
      if (!list.length) return "";
      return `points=${JSON.stringify(list.map((q) => [q.x, q.y, q.perimeter ? 1 : 0, Number(q.dx) || 0, Number(q.dy) || 0]))};`;
    },
  };

  //: What a vertex is drawn as, from its style: the kinds the board has a
  //: path for, else a box (counted when its shape was something else).
  function wbDrawioShape(s) {
    //: cylinder3, cube, step, umlActor...: the JS-drawn kinds of whiteboard-shape-table.js, drawn again at any size.
    //: The shape table loads after this file and is absent where this half runs alone (node tests), so it is looked up, not assumed.
    const drawn = (typeof wbFmtState === "undefined" ? {} : wbFmtState).shapeTable?.fromDrawio(s);
    if (drawn) return drawn;
    const kind = s.shape || s._kind || "";
    if (kind === "ellipse" || s.ellipse === "1") return "ellipse";
    if (kind === "rhombus") return "diamond";
    if (kind === "triangle") return "triangle";
    if (kind === "hexagon") return "hexagon";
    if (kind === "parallelogram") return "parallelogram";
    if (s.rounded === "1") return "rounded";
    return "rect";
  }

  //: The cells of one page (`{id, parent, vertex, edge, source, target, style,
  //: value, geo: {x, y, width, height, relative}, sourcePoint, targetPoint,
  //: points}`) to what the board makes: `items` (shape, text, frame) with
  //: absolute boxes, `links` between item ids or free points, and `dropped`
  //: (style keys with no counterpart, and shapes drawn as a box).
  function wbDrawioPlan(cells) {
    const byId = new Map(cells.map((c) => [c.id, c]));
    const roots = new Set(cells.filter((c) => !c.parent || !byId.has(c.parent) || !byId.get(c.parent).parent).map((c) => c.id));
    const dropped = {};
    const drop = (k) => { dropped[k] = (dropped[k] || 0) + 1; };
    const origin = (id, guard = 0) => {
      const c = byId.get(id);
      if (!c || roots.has(id) || !c.vertex || guard > 32) return { x: 0, y: 0 };
      const up = origin(c.parent, guard + 1);
      return { x: up.x + (Number(c.geo?.x) || 0), y: up.y + (Number(c.geo?.y) || 0) };
    };
    const items = [], links = [], edgeLabels = new Map();
    for (const c of cells) {
      if (!c.vertex || roots.has(c.id)) continue;
      const s = wbDrawioStyle(c.style);
      const parent = byId.get(c.parent);
      if (parent?.edge) {
        edgeLabels.set(parent.id, wbDrawioText(c.value, s.html !== "0"));
        continue;
      }
      const ownPicture = s.shape === "image" && /^\/media\/[A-Za-z0-9][A-Za-z0-9._-]*$/.test(s.image || "");
      //: A picture that travels inside the file (`data:image/png,<base64>`, draw.io writes no `;base64`) is uploaded to this notebook on the way in; an outside address never is.
      const inline = s.shape === "image" ? /^data:(image\/(?:png|jpeg|gif|webp|svg\+xml)),([A-Za-z0-9+/=]{1,8000000})$/.exec(s.image || "") : null;
      const turn = wbDrawioStyle.more.rotation(s);
      for (const k of WB_DRAWIO_DROPPED) if (s[k] && s[k] !== "0") drop(k);
      if (s._kind === "group") continue;
      const at = origin(c.id);
      const box = { x: at.x, y: at.y, w: Math.max(1, Number(c.geo?.width) || 0), h: Math.max(1, Number(c.geo?.height) || 0) };
      const label = wbDrawioText(c.value, s.html !== "0");
      if (ownPicture) {
        //: Only a picture already on this notebook comes back; an outside address would make the board call out.
        const border = /^#[0-9a-f]{6}$/i.test(s.imageBorder || "") ? { border_color: s.imageBorder.toLowerCase(), border_width: Math.max(1, Math.min(40, Math.round(Number(s.strokeWidth) || 1))) } : {};
        items.push({ id: c.id, kind: "image", ...box, url: s.image, look: border, ...(turn ? { rotation: turn } : {}) });
      } else if (inline) {
        items.push({ id: c.id, kind: "image", ...box, url: null, inline: { mime: inline[1], base64: inline[2] }, look: {}, ...(turn ? { rotation: turn } : {}) });
      } else if (s._kind === "swimlane" || s.swimlane === "1") items.push({ id: c.id, kind: "frame", ...box, label });
      else if (s._kind === "text") items.push({ id: c.id, kind: "text", ...box, label, look: { font_size: Math.round(Number(s.fontSize) || 16), ...(wbDrawioLook(s).label_color ? { color: wbDrawioLook(s).label_color } : {}) }, ...(turn ? { rotation: turn } : {}) });
      else {
        const shape = wbDrawioShape(s);
        if (shape === "rect" && (s.shape || (s._kind && !["rounded", "whiteSpace", "html"].includes(s._kind)))) drop(`shape ${s.shape || s._kind}`);
        const ports = wbDrawioStyle.points.read(s);
        items.push({ id: c.id, kind: "shape", ...box, shape, label, look: wbDrawioLook(s), ...(ports.length ? { ports } : {}), ...(turn ? { rotation: turn } : {}) });
      }
    }
    for (const c of cells) {
      if (!c.edge) continue;
      const s = wbDrawioStyle(c.style);
      const data = { width: Math.max(1, Math.round((Number(s.strokeWidth) || 1) * 2)) };
      if (/^#[0-9a-f]{6}$/i.test(s.strokeColor || "")) data.color = s.strokeColor.toLowerCase();
      if (s.edgeStyle === "orthogonalEdgeStyle" || s.edgeStyle === "elbowEdgeStyle") data.route = "elbow";
      if (s.edgeStyle === "entityRelationEdgeStyle") data.route = "er";
      if (s.edgeStyle === "isometricEdgeStyle") data.route = "iso";
      //: draw.io's edge shapes (`shape=` on an edge) are the board's connector shapes (`shape` on a link).
      const edgeShape = { link: "double", arrow: "block", flexArrow: "flex", taperedArrow: "tapered", pipe: "pipe", wire: "wire" }[s.shape];
      if (edgeShape) data.shape = edgeShape;
      const end = s.endArrow ?? "classic";
      if (end !== "none" && end !== "") data.endCap = WB_DRAWIO_CAPS[end] || "arrow";
      if (s.startArrow && s.startArrow !== "none") data.startCap = WB_DRAWIO_CAPS[s.startArrow] || "arrow";
      if (s.dashed === "1") data.dash = "dashed";
      const label = wbDrawioText(c.value, s.html !== "0") || edgeLabels.get(c.id) || "";
      if (label) data.label = label;
      const source = byId.get(c.source)?.vertex ? c.source : null, target = byId.get(c.target)?.vertex ? c.target : null;
      if (!source && c.sourcePoint) data.sourcePoint = { x: Number(c.sourcePoint.x) || 0, y: Number(c.sourcePoint.y) || 0 };
      if (!target && c.targetPoint) data.targetPoint = { x: Number(c.targetPoint.x) || 0, y: Number(c.targetPoint.y) || 0 };
      if ((!source && !data.sourcePoint) || (!target && !data.targetPoint)) {
        drop("loose connector");
        continue;
      }
      if (Array.isArray(c.points) && c.points.length && !["elbow", "er", "iso"].includes(data.route)) data.points = c.points.map((p) => ({ x: Number(p.x) || 0, y: Number(p.y) || 0 }));
      links.push({ id: c.id, type: s.curved === "1" ? "link-curved" : "link-straight", source, target, data });
    }
    return { items, links, dropped };
  }

  const WB_DRAWIO_SHAPES_OUT = { circle: "ellipse", diamond: "rhombus", triangle: "triangle", rect: "rounded=0" };

  //: **A board as a `.drawio` file** (OPEN 807: the import had no way back).
  //: Frames are swimlanes, text boxes and stickies are text or filled boxes,
  //: closed shapes are vertices in their own shape, and connectors are edges
  //: joined to the cells that took their ends. What a draw.io page has no
  //: counterpart for (pictures, tables, cards, drawn lines) is counted in
  //: `skipped` and named to the person, never dropped silently. One uncompressed
  //: page, so any text editor can read it. `box(kind, item)` is a shape's
  //: bounds (the board's `wbItemBBox` in the page); `hidden(kind, item)`
  //: leaves out what the layers panel hides.
  function wbBoardToDrawio(state, { title = "Board", box = null, hidden = null } = {}) {
    const bounds = box || (() => null);
    const esc = (v) => String(v ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/\r?\n/g, "&#xa;");
    const hex = (v) => (/^#[0-9a-f]{6}$/i.test(v || "") ? v.toLowerCase() : null);
    //: A fill or a line under 100% says so, as draw.io's own percentages.
    const opacityKeys = (d) => `${hex(d.fill) && d.fillOpacity != null && d.fillOpacity < 1 ? `fillOpacity=${Math.round(d.fillOpacity * 100)};` : ""}${d.opacity != null && d.opacity < 1 ? `strokeOpacity=${Math.round(d.opacity * 100)};` : ""}`;
    //: The board's gradient and shadow as draw.io's keys (the reader's table, turned round).
    const paintKeys = (d) => `${hex(d.fill) && hex(d.gradient?.to) ? `gradientColor=${hex(d.gradient.to)};gradientDirection=${{ s: "south", n: "north", e: "east", w: "west", radial: "radial" }[d.gradient.dir] || "south"};` : ""}${d.shadow ? "shadow=1;" : ""}`;
    const skipped = {};
    const skip = (what) => { skipped[what] = (skipped[what] || 0) + 1; };
    const ids = new Map();
    const cells = [];
    let n = 1;
    const geo = (b) => `<mxGeometry x="${Math.round(b.x)}" y="${Math.round(b.y)}" width="${Math.max(1, Math.round(b.w))}" height="${Math.max(1, Math.round(b.h))}" as="geometry"/>`;
    const vertex = (key, style, value, b) => {
      const id = `c${++n}`;
      ids.set(key, id);
      cells.push(`<mxCell id="${id}" value="${esc(value)}" style="${style}" vertex="1" parent="1">${geo(b)}</mxCell>`);
    };
    const font = (size, bold, italic, underline, ink) => {
      const bits = (bold ? 1 : 0) | (italic ? 2 : 0) | (underline ? 4 : 0);
      return `${Number(size) > 0 ? `fontSize=${Math.round(size)};` : ""}${bits ? `fontStyle=${bits};` : ""}${hex(ink) ? `fontColor=${hex(ink)};` : ""}`;
    };
    const objects = [...(state.objects || [])].filter((o) => !(hidden && hidden("object", o)));
    //: Frames first, so they sit behind what is on them, then by stacking order.
    objects.sort((a, b) => (b.kind === "frame") - (a.kind === "frame") || (a.z || 0) - (b.z || 0));
    for (const o of objects) {
      const d = o.data || {};
      const b = { x: o.x || 0, y: o.y || 0, w: o.width || 160, h: o.height || 60 };
      //: A card, text box or picture turns about its centre; a drawn shape has its turn in its path.
      const turn = Number(o.rotation) ? `rotation=${Math.round(Number(o.rotation) * 100) / 100};` : "";
      if (o.kind === "frame") vertex(`object:${o.id}`, "swimlane;startSize=30;html=0;whiteSpace=wrap;", d.content || "Frame", b);
      else if (o.kind === "text") {
        const filled = hex(d.bg) || hex(d.border_color);
        const look = font(d.font_size, d.bold, d.italic, d.underline, d.color);
        if (filled) vertex(`object:${o.id}`, `${turn}rounded=0;whiteSpace=wrap;html=0;${paintKeys({ fill: d.bg, shadow: d.shadow, gradient: d.gradient })}${hex(d.bg) ? `fillColor=${hex(d.bg)};${d.bg_alpha != null && d.bg_alpha < 1 ? `fillOpacity=${Math.round(d.bg_alpha * 100)};` : ""}` : ""}${hex(d.border_color) ? `strokeColor=${hex(d.border_color)};` : ""}${look}`, d.content || "", b);
        else vertex(`object:${o.id}`, `${turn}text;whiteSpace=wrap;html=0;align=left;verticalAlign=top;${look}`, d.content || "", b);
      } else if (o.kind === "table" && Array.isArray(d.cells) && d.cells.length) {
        //: A table is its cells, one vertex each (a merged cell as one spanning its rows and columns), so the file draws it as the board does.
        for (const cell of wbTableRules.wbTableCellBoxes(o, b.w, b.h)) {
          const fill = cell.head ? "#eef1f6" : cell.stripe ? "#f4f6fa" : "#ffffff";
          vertex(`object:${o.id}:${cell.r}:${cell.c}`, `rounded=0;whiteSpace=wrap;html=0;align=left;verticalAlign=top;fillColor=${fill};strokeColor=#9aa3b5;${cell.head ? "fontStyle=1;" : ""}`, cell.text, { x: b.x + cell.x, y: b.y + cell.y, w: cell.w, h: cell.h });
        }
      } else if (o.kind === "image" && /^\/media\/[A-Za-z0-9][A-Za-z0-9._-]*$/.test(d.url || "")) {
        //: A picture of this notebook's: its address and its border (draw.io's `imageBorder` and `strokeWidth`).
        vertex(`object:${o.id}`, `${turn}shape=image;html=0;aspect=fixed;image=${d.url};${hex(d.border_color) && d.border_width > 0 ? `imageBorder=${hex(d.border_color)};strokeWidth=${Math.round(d.border_width)};` : ""}`, "", b);
      } else if (o.kind === "image" || o.kind === "table") skip(o.kind === "image" ? "pictures" : "tables");
      else skip("other items");
    }
    if ((state.nodes || []).length) skipped.cards = state.nodes.length;
    const links = [];
    for (const sk of state.sketches || []) {
      if (hidden && hidden("sketch", sk)) continue;
      let d = null;
      try { d = JSON.parse(sk.data); } catch { continue; }
      if (!d) continue;
      if (String(d.type || "").startsWith("link-")) { links.push([sk, d]); continue; }
      const closed = typeof d.d === "string" && /[Zz]\s*$/.test(d.d.trim());
      //: A table shape (cylinder, cube, step...) goes out under its draw.io `shape=` word, open sub-paths and all.
      const drawn = d.shapeKind ? (typeof wbFmtState === "undefined" ? {} : wbFmtState).shapeTable?.toDrawio(d.shapeKind) || "" : "";
      if (typeof d.d !== "string" || !(drawn || WB_DRAWIO_SHAPES_OUT[d.shape] || d.shape === "custom" || closed)) { skip("drawn lines"); continue; }
      const bb = bounds("sketch", sk);
      if (!bb) { skip("drawn lines"); continue; }
      if (!drawn && (d.shape === "custom" || (!WB_DRAWIO_SHAPES_OUT[d.shape] && closed))) skip("shapes drawn as boxes");
      const shape = drawn ? drawn.replace(/;$/, "") : WB_DRAWIO_SHAPES_OUT[d.shape] || "rounded=0";
      const width = Math.max(1, Math.round((Number(d.width) || 2) / 2));
      vertex(`sketch:${sk.id}`,
        `${shape};whiteSpace=wrap;html=0;${hex(d.color) ? `strokeColor=${hex(d.color)};` : ""}${hex(d.fill) ? `fillColor=${hex(d.fill)};` : "fillColor=none;"}${opacityKeys(d)}${paintKeys(d)}strokeWidth=${width};${d.dash === "dashed" || d.dash === "dotted" ? "dashed=1;" : ""}${wbDrawioStyle.points.write(d.ports)}${font(d.label_size, d.label_bold, d.label_italic, d.label_underline, d.label_color)}`,
        d.label || "", { x: bb.minX, y: bb.minY, w: bb.maxX - bb.minX, h: bb.maxY - bb.minY });
    }
    for (const [sk, stored] of links) {
      //: draw.io has no end on an edge's line, so an end on a connector goes out as the free point it resolves to now.
      const d = (typeof wbFmtState === "undefined" ? null : wbFmtState.linkEdge)?.pinned(stored) ?? stored;
      const ref = (side) => {
        const id = ids.get(`${d[`${side}Kind`] || "node"}:${d[`${side}Id`]}`);
        return id ? ` ${side}="${id}"` : "";
      };
      const point = (side) => {
        const p = d[`${side}Point`];
        return p && !ref(side) ? `<mxPoint x="${Math.round(p.x)}" y="${Math.round(p.y)}" as="${side}Point"/>` : "";
      };
      const joined = (side) => ref(side) || d[`${side}Point`];
      if (!joined("source") || !joined("target")) { skip("loose connectors"); continue; }
      //: A .drawio edge carries one value here; the second label (`label2`) has no cell of its own to ride, so the notice names it.
      if (d.label2) skip("second connector labels");
      //: The board's end marks to draw.io's (the import's table, turned round).
      const capsOut = { arrow: "classic", circle: "oval", "er-one-only": "ERone", "er-one": "ERmandOne", "er-many": "ERmany", "er-one-many": "ERoneToMany", "er-zero-one": "ERzeroToOne", "er-zero-many": "ERzeroToMany", cross: "cross", "half-arrow": "openAsync", "double-arrow": "doubleBlock" };
      const capOf = (cap, flag) => (cap && cap !== "none" ? capsOut[cap] || "classic" : flag ? "classic" : "none");
      const end = capOf(d.endCap, d.endStyle === "end" || d.endStyle === "both");
      const start = capOf(d.startCap, d.endStyle === "both");
      const way = Array.isArray(d.points) && !["elbow", "er", "iso"].includes(d.route) ? `<Array as="points">${d.points.map((p) => `<mxPoint x="${Math.round(p.x)}" y="${Math.round(p.y)}"/>`).join("")}</Array>` : "";
      const edgeShape = { double: "link", block: "arrow", flex: "flexArrow", tapered: "taperedArrow", pipe: "pipe", wire: "wire" }[d.shape];
      const style = `${edgeShape ? `shape=${edgeShape};` : ""}${{ elbow: "edgeStyle=orthogonalEdgeStyle;", er: "edgeStyle=entityRelationEdgeStyle;", iso: "edgeStyle=isometricEdgeStyle;" }[d.route] || ""}${d.type === "link-curved" ? "curved=1;" : ""}html=0;endArrow=${end};startArrow=${start};` +
        `${hex(d.color) ? `strokeColor=${hex(d.color)};` : ""}strokeWidth=${Math.max(1, Math.round((Number(d.width) || 2) / 2))};${d.dash === "dashed" || d.dash === "dotted" ? "dashed=1;" : ""}`;
      cells.push(`<mxCell id="c${++n}" value="${esc(d.label || "")}" style="${style}" edge="1" parent="1"${ref("source")}${ref("target")}>` +
        `<mxGeometry relative="1" as="geometry">${point("source")}${point("target")}${way}</mxGeometry></mxCell>`);
    }
    const shapes = cells.filter((c) => c.includes('vertex="1"')).length;
    const xml = '<?xml version="1.0" encoding="UTF-8"?>\n<mxfile host="Tessellate">' +
      `<diagram name="${esc(String(title).slice(0, 120))}" id="page1"><mxGraphModel grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="0" math="0" shadow="0">` +
      `<root><mxCell id="0"/><mxCell id="1" parent="0"/>${cells.join("")}</root></mxGraphModel></diagram></mxfile>\n`;
    return { xml, shapes, links: cells.length - shapes, skipped };
  }

  //: A box's outline as a path the board draws (M, L, C and Z only, so the
  //: ports and the hit test read it).
  function wbDrawioPath(shape, x, y, w, h) {
    const k = 0.5523;
    const rx = w / 2, ry = h / 2, cx = x + rx, cy = y + ry;
    if (shape === "ellipse") return `M ${cx} ${y} C ${cx + rx * k} ${y} ${x + w} ${cy - ry * k} ${x + w} ${cy} C ${x + w} ${cy + ry * k} ${cx + rx * k} ${y + h} ${cx} ${y + h} C ${cx - rx * k} ${y + h} ${x} ${cy + ry * k} ${x} ${cy} C ${x} ${cy - ry * k} ${cx - rx * k} ${y} ${cx} ${y} Z`;
    if (shape === "diamond") return `M ${cx} ${y} L ${x + w} ${cy} L ${cx} ${y + h} L ${x} ${cy} Z`;
    if (shape === "triangle") return `M ${x} ${y} L ${x + w} ${cy} L ${x} ${y + h} Z`;
    if (shape === "hexagon") return `M ${x + w / 4} ${y} L ${x + (w * 3) / 4} ${y} L ${x + w} ${cy} L ${x + (w * 3) / 4} ${y + h} L ${x + w / 4} ${y + h} L ${x} ${cy} Z`;
    if (shape === "parallelogram") return `M ${x + w / 5} ${y} L ${x + w} ${y} L ${x + (w * 4) / 5} ${y + h} L ${x} ${y + h} Z`;
    if (shape === "rounded") {
      const r = Math.min(10, w / 4, h / 4);
      return `M ${x + r} ${y} L ${x + w - r} ${y} C ${x + w} ${y} ${x + w} ${y} ${x + w} ${y + r} L ${x + w} ${y + h - r} C ${x + w} ${y + h} ${x + w} ${y + h} ${x + w - r} ${y + h} L ${x + r} ${y + h} C ${x} ${y + h} ${x} ${y + h} ${x} ${y + h - r} L ${x} ${y + r} C ${x} ${y} ${x} ${y} ${x + r} ${y} Z`;
    }
    return `M ${x} ${y} L ${x + w} ${y} L ${x + w} ${y + h} L ${x} ${y + h} Z`;
  }

  //: **draw.io beyond a single file** (a property of `wbDrawioStyle`, to add no global): a turn, a picture inside
  //: a file, a library file (`mxlibrary`), the CSV import, and a plan as a library entry. Each is pure but the
  //: ones that read XML or upload, which `kit.wbDrawioCells` and the notebook's media route do.
  wbDrawioStyle.more = {
    //: A turn in degrees from a style (`rotation=`), clockwise as the board's: 0 when absent or whole turns.
    rotation(s) {
      const deg = Number(s.rotation);
      return Number.isFinite(deg) && deg % 360 !== 0 ? Math.round((((deg % 360) + 360) % 360) * 100) / 100 : 0;
    },
    //: A path of M, L, C and Z turned `deg` clockwise about a centre.
    turn(d, deg, cx, cy) {
      const rad = (deg * Math.PI) / 180, cos = Math.cos(rad), sin = Math.sin(rad);
      const round = (n) => Math.round(n * 100) / 100;
      const nums = String(d).match(/[MLCZ]|-?\d*\.?\d+/g) || [];
      const out = [];
      for (let i = 0; i < nums.length; i++) {
        if (/[MLCZ]/.test(nums[i])) { out.push(nums[i]); continue; }
        const x = Number(nums[i]) - cx, y = Number(nums[++i]) - cy;
        out.push(round(cx + x * cos - y * sin), round(cy + x * sin + y * cos));
      }
      return out.join(" ");
    },
    //: A shape's `sketch` data at `dx, dy`: its path (turned when it has a turn), its look, label and ports.
    shapeData(item, dx, dy, ink) {
      const own = (typeof wbFmtState === "undefined" ? {} : wbFmtState).shapeTable?.shapePathAt(item.shape, item.x + dx, item.y + dy, item.w, item.h);
      const path = own || wbDrawioPath(item.shape, item.x + dx, item.y + dy, item.w, item.h);
      const data = {
        d: item.rotation ? wbDrawioStyle.more.turn(path, item.rotation, item.x + dx + item.w / 2, item.y + dy + item.h / 2) : path,
        shape: item.rotation ? "custom" : item.shape === "ellipse" ? "circle" : item.shape === "diamond" ? "diamond" : item.shape === "rect" ? "rect" : "custom", color: ink, ...item.look,
      };
      if (own) {
        data.shapeKind = item.shape;
        data.label_area = wbFmtState.shapeTable.area(item.shape);
        if (item.rotation) delete data.shapeKind; //: a turned outline is only stretched, never drawn again
      }
      if (item.label) data.label = item.label;
      if (item.ports?.length) data.ports = item.ports;
      return data;
    },
    //: A picture inside a `.drawio` file, uploaded to this notebook as board-only media (as a pasted picture is); its address, or null.
    //: An SVG one is drawn to a PNG first: the upload takes no `.svg` (a script could ride in one), so it would be lost.
    async picture({ mime, base64 }, box = { w: 256, h: 256 }) {
      try {
        let file = new Blob([Uint8Array.from(atob(base64), (ch) => ch.charCodeAt(0))], { type: mime });
        if (mime === "image/svg+xml") file = await wbDrawioStyle.more.svgToPng(file, box);
        if (!file) return null;
        const ext = file.type.slice(6).replace("jpeg", "jpg");
        const form = new FormData();
        form.append("file", new File([file], `drawio-picture.${ext}`, { type: file.type }));
        form.append("board", "true");
        return (await apiJson("/media/upload", { method: "POST", headers: authHeaders(), body: form }))?.url || null;
      } catch {
        return null;
      }
    },
    //: An SVG picture as a PNG at twice its box on the board (the SVG may carry no size of its own), or null.
    async svgToPng(svg, { w, h }) {
      const width = Math.round(Math.max(1, w) * 2), height = Math.round(Math.max(1, h) * 2);
      if (width * height > 64e6) return null;
      const url = URL.createObjectURL(svg);
      try {
        const img = new Image();
        img.src = url;
        await img.decode();
        const canvas = Object.assign(document.createElement("canvas"), { width, height });
        canvas.getContext("2d").drawImage(img, 0, 0, width, height);
        return await new Promise((done) => canvas.toBlob(done, "image/png"));
      } catch {
        return null;
      } finally {
        URL.revokeObjectURL(url);
      }
    },
    //: draw.io's packing of XML: URI-encoded, deflated raw, base64.
    async inflate(packed) {
      const bytes = Uint8Array.from(atob(String(packed).trim()), (ch) => ch.charCodeAt(0));
      const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
      return decodeURIComponent(await new Response(stream).text());
    },
    async deflate(xml) {
      const stream = new Blob([encodeURIComponent(xml)]).stream().pipeThrough(new CompressionStream("deflate-raw"));
      const bytes = new Uint8Array(await new Response(stream).arrayBuffer());
      let bin = "";
      for (const b of bytes) bin += String.fromCharCode(b);
      return btoa(bin);
    },

    //: A plan as a library entry's payload (the board's own element format): item boxes from the plan's
    //: top-left, shapes as drawings, links between the items they join. A picture inside the file has no
    //: notebook address to keep and a connector with a loose end joins nothing, so both are counted in `skipped`.
    payload(plan) {
      if (!plan.items.length) return null;
      const box = {
        minX: Math.min(...plan.items.map((i) => i.x)), minY: Math.min(...plan.items.map((i) => i.y)),
        maxX: Math.max(...plan.items.map((i) => i.x + i.w)), maxY: Math.max(...plan.items.map((i) => i.y + i.h)),
      };
      box.w = box.maxX - box.minX;
      box.h = box.maxY - box.minY;
      const keys = new Map();
      const items = [];
      let skipped = 0;
      for (const [i, it] of plan.items.entries()) {
        const key = `d${i}`;
        const x = Math.round(it.x - box.minX), y = Math.round(it.y - box.minY);
        const turn = it.rotation ? { rotation: it.rotation } : {};
        if (it.kind === "frame") items.push({ key, kind: "object", type: "frame", data: { content: it.label || "Frame" }, x, y, w: it.w, h: it.h, z: -1 });
        else if (it.kind === "text") items.push({ key, kind: "object", type: "text", data: { content: it.label || "", ...it.look }, x, y, w: it.w, h: it.h, z: i + 1, ...turn });
        else if (it.kind === "image") {
          if (!it.url) { skipped += 1; continue; }
          items.push({ key, kind: "object", type: "image", data: { url: it.url, ...it.look }, x, y, w: it.w, h: it.h, z: i + 1, ...turn });
        } else items.push({ key, kind: "sketch", data: wbDrawioStyle.more.shapeData(it, -box.minX, -box.minY, "ink"), z: i + 1 });
        keys.set(it.id, key);
      }
      const links = [];
      for (const l of plan.links) {
        if (!keys.has(l.source) || !keys.has(l.target)) { skipped += 1; continue; }
        const data = { type: l.type, color: "ink", ...l.data };
        if (data.points) data.points = data.points.map((p) => ({ x: p.x - box.minX, y: p.y - box.minY }));
        links.push({ from: keys.get(l.source), to: keys.get(l.target), data });
      }
      return { payload: { box: { w: Math.max(1, Math.round(box.w)), h: Math.max(1, Math.round(box.h)) }, items, links }, skipped };
    },

    //: **`mxlibrary`** (a draw.io shape library): `<mxlibrary>[{"xml", "w", "h", "title"}]</mxlibrary>`, each `xml`
    //: plain or packed. `read` is the entries (null when the text is not one); `body` is the board library's own
    //: import body, every entry through the same cell reader and planner a `.drawio` file takes.
    mxlibrary: {
      LIMIT: 500,
      read(text) {
        const m = /<mxlibrary[^>]*>([\s\S]*?)<\/mxlibrary>/i.exec(String(text || ""));
        if (!m) return null;
        const body = m[1].replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&amp;/g, "&");
        let list = null;
        try { list = JSON.parse(body); } catch { return null; }
        if (!Array.isArray(list)) return null;
        return list.slice(0, wbDrawioStyle.more.mxlibrary.LIMIT).map((e) => ({ xml: typeof e?.xml === "string" ? e.xml : "", title: String(e?.title || "").slice(0, 80) }));
      },
      async body(text, name = "draw.io library") {
        const entries = wbDrawioStyle.more.mxlibrary.read(text);
        if (!entries) return null;
        const items = [];
        let skipped = 0;
        for (const [i, e] of entries.entries()) {
          let made = null;
          try {
            const xml = e.xml.trimStart().startsWith("<") ? e.xml : await wbDrawioStyle.more.inflate(e.xml);
            const read = e.xml ? await kit.wbDrawioCells(xml) : null;
            made = read ? wbDrawioStyle.more.payload(wbDrawioPlan(read.cells)) : null;
          } catch {
            made = null;
          }
          if (!made) { skipped += 1; continue; }
          skipped += made.skipped;
          items.push({ kind: "element", name: e.title || `Shape ${i + 1}`, tags: ["draw.io"], payload: made.payload });
        }
        return { body: { format: "memorymap-library", version: 1, library: { name: String(name).slice(0, 80) }, items }, skipped };
      },
      //: A library's items (the export route's JSON) as an `mxlibrary` file, each through the cell writer. Items
      //: with no shapes in them (styles, palettes, branches) are left out and counted.
      async write(lib) {
        const entries = [];
        let left = 0;
        for (const it of lib.items || []) {
          const p = it.payload;
          if (!["element", "shape", "preset"].includes(it.kind) || !Array.isArray(p?.items) || !p.items.length) { left += 1; continue; }
          const at = new Map();
          const state = { objects: [], sketches: [], nodes: [] };
          const boxes = new Map();
          for (const [i, item] of p.items.entries()) {
            if (item.kind === "object") {
              state.objects.push({ id: i, kind: item.type, x: item.x, y: item.y, width: item.w, height: item.h, z: item.z, rotation: item.rotation, data: item.data || {} });
              at.set(item.key, ["object", i]);
            } else {
              const row = { id: i, data: JSON.stringify(item.data || {}) };
              const nums = /[Aa]/.test(item.data?.d || "") ? [] : (String(item.data?.d || "").match(/-?\d*\.?\d+/g) || []).map(Number);
              const xs = nums.filter((_, n) => n % 2 === 0), ys = nums.filter((_, n) => n % 2 === 1);
              boxes.set(row, xs.length && ys.length ? { minX: Math.min(...xs), minY: Math.min(...ys), maxX: Math.max(...xs), maxY: Math.max(...ys) } : { minX: 0, minY: 0, maxX: p.box.w, maxY: p.box.h });
              state.sketches.push(row);
              at.set(item.key, ["sketch", i]);
            }
          }
          let n = state.sketches.length + state.objects.length;
          for (const l of p.links || []) {
            const a = at.get(l.from), b = at.get(l.to);
            if (a && b) state.sketches.push({ id: ++n + 1000, data: JSON.stringify({ ...l.data, sourceKind: a[0], sourceId: a[1], targetKind: b[0], targetId: b[1] }) });
          }
          const out = wbBoardToDrawio(state, { title: it.name, box: (_, row) => boxes.get(row) || null });
          const model = /<mxGraphModel[\s\S]*<\/mxGraphModel>/.exec(out.xml)?.[0];
          if (!model) { left += 1; continue; }
          entries.push({ xml: await wbDrawioStyle.more.deflate(model), w: Math.round(p.box.w), h: Math.round(p.box.h), aspect: "fixed", title: String(it.name || "Shape").slice(0, 80) });
        }
        const json = JSON.stringify(entries).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
        return { xml: `<mxlibrary>${json}</mxlibrary>\n`, count: entries.length, left };
      },
    },

    //: **draw.io's CSV import** (`# label:`, `# style:`, `# connect:` and the rest above a table with a header
    //: row). Each row is a vertex whose label and style are templates over its columns (`%name%`), each
    //: `connect` line joins rows by a column that holds the other row's value, and `layout` places them with the
    //: board's flow layout (the Mermaid import's) or a grid when it names none. Same cells as a file's, so the
    //: planner and the placer are the `.drawio` ones.
    csv: {
      //: A directive is `# key: value`, or `## key: value`; the file is CSV when one of these comes first.
      DIRECTIVE: /^\s*#{1,2}\s*(label|style|parentstyle|stylename|styles|identity|parent|namespace|connect|width|height|padding|ignore|nodespacing|levelspacing|edgespacing|layout|link|labelname|labels|left|top)\s*:\s*(.*)$/i,
      is(text) {
        const first = String(text || "").slice(0, 4000).split(/\r?\n/).find((l) => l.trim());
        return Boolean(first && wbDrawioStyle.more.csv.DIRECTIVE.test(first));
      },
      //: Directives in order, and the table's records (quotes may hold commas, quotes and line breaks).
      split(text) {
        const directives = [], table = [];
        let row = [], field = "", quoted = false, lineStart = true;
        const src = String(text || "").replace(/^﻿/, "");
        for (let i = 0; i < src.length; i += 1) {
          const ch = src[i];
          if (lineStart && !quoted && ch === "#") {
            let end = src.indexOf("\n", i);
            if (end < 0) end = src.length;
            const m = wbDrawioStyle.more.csv.DIRECTIVE.exec(src.slice(i, end).replace(/\r$/, ""));
            if (m) directives.push([m[1].toLowerCase(), m[2].trim()]);
            i = end;
            continue;
          }
          lineStart = false;
          if (quoted) {
            if (ch === '"' && src[i + 1] === '"') { field += '"'; i += 1; } else if (ch === '"') quoted = false; else field += ch;
          } else if (ch === '"' && !field) quoted = true;
          else if (ch === ",") { row.push(field); field = ""; } else if (ch === "\n" || ch === "\r") {
            if (ch === "\r" && src[i + 1] === "\n") i += 1;
            row.push(field);
            field = "";
            if (row.some((v) => v.trim())) table.push(row);
            row = [];
            lineStart = true;
          } else field += ch;
        }
        row.push(field);
        if (row.some((v) => v.trim())) table.push(row);
        return { directives, table };
      },
      //: The cells (as `wbDrawioModelCells` makes them) for CSV text, `dropped` (what has no counterpart) and the layout used.
      read(text) {
        const { directives, table } = wbDrawioStyle.more.csv.split(text);
        if (table.length < 2) return null;
        const dir = (key) => directives.filter((d) => d[0] === key).map((d) => d[1]);
        const one = (key, otherwise = "") => dir(key)[0] ?? otherwise;
        const head = table[0].map((h) => h.trim());
        const rows = table.slice(1).map((r) => Object.fromEntries(head.map((h, i) => [h, (r[i] ?? "").trim()])));
        const dropped = {};
        const fill = (tpl, row) => String(tpl).replace(/%(\w+)%/g, (m, k) => (k in row ? row[k] : m)).replace(/%%/g, "%");
        const styleMap = (() => { try { return JSON.parse(one("styles", "{}")) || {}; } catch { return {}; } })();
        const styleName = one("stylename");
        const baseStyle = one("style", "whiteSpace=wrap;html=1;");
        const labelTpl = one("label", `%${head[0]}%`);
        for (const k of ["parent", "parentstyle"]) if (one(k)) dropped[`csv ${k}`] = 1;
        const gapX = Math.max(10, Number(one("nodespacing")) || 40), gapY = Math.max(10, Number(one("levelspacing")) || 100);
        const wantW = Number(one("width")), wantH = Number(one("height"));
        const identity = one("identity");
        const nodes = rows.map((row, i) => {
          const id = `csv${i}`;
          const value = fill(labelTpl, row);
          const plain = wbDrawioText(value, true);
          const lines = plain.split("\n");
          const w = wantW > 0 ? wantW : Math.max(90, Math.min(280, Math.max(...lines.map((l) => l.length)) * 8 + 30));
          const h = wantH > 0 ? wantH : Math.max(48, lines.length * 20 + 24);
          const extra = styleName && styleMap[row[styleName]] ? String(styleMap[row[styleName]]) : "";
          return { id, row, value, w, h, style: `${fill(baseStyle, row)}${extra && !/;$/.test(fill(baseStyle, row)) ? ";" : ""}${extra}` };
        });
        //: Edges: a row's `from` column holds values (comma separated) of other rows' `to` column.
        const edges = [];
        for (const raw of dir("connect")) {
          let rule = null;
          try { rule = JSON.parse(raw); } catch { dropped["csv connect not JSON"] = (dropped["csv connect not JSON"] || 0) + 1; continue; }
          const to = rule.to === "id" && identity ? identity : rule.to;
          if (!rule.from || !to) continue;
          for (const n of nodes) {
            for (const ref of String(n.row[rule.from] ?? "").split(",").map((v) => v.trim()).filter(Boolean)) {
              for (const other of nodes) {
                if (other === n || other.row[to] !== ref) continue;
                const [source, target] = rule.invert ? [other, n] : [n, other];
                edges.push({ id: `csve${edges.length}`, source: source.id, target: target.id, value: rule.label ? fill(rule.label, n.row) : "", style: String(rule.style || "endArrow=classic;") });
              }
            }
          }
        }
        //: Placement: the board's flow layout for the flow and tree names, a grid for none.
        const named = one("layout", "auto").toLowerCase();
        const flow = { horizontalflow: "LR", horizontaltree: "LR", verticalflow: "TB", verticaltree: "TB" }[named];
        const pos = new Map();
        if (flow || (!["auto", "none", ""].includes(named) && edges.length)) {
          if (!flow) dropped[`layout ${named}`] = 1;
          const wide = Math.max(...nodes.map((n) => n.w));
          const high = Math.max(...nodes.map((n) => n.h));
          const graph = { dir: flow || "TB", nodes: nodes.map((n) => ({ id: n.id, h: n.h })), edges: edges.map((e) => ({ from: e.source, to: e.target })) };
          const place = kit.wbMermaidLayout(graph, { w: wide, h: high, gapX: flow === "LR" ? wide + gapY : wide + gapX, gapY: flow === "LR" ? high + gapX : high + gapY });
          for (const n of nodes) { const c = place.get(n.id); pos.set(n.id, { x: c.x - n.w / 2, y: c.y - n.h / 2 }); }
        } else {
          if (!["auto", "none", ""].includes(named)) dropped[`layout ${named}`] = 1;
          const across = Math.max(1, Math.ceil(Math.sqrt(nodes.length)));
          const wide = Math.max(...nodes.map((n) => n.w)), high = Math.max(...nodes.map((n) => n.h));
          nodes.forEach((n, i) => pos.set(n.id, { x: (i % across) * (wide + gapX), y: Math.floor(i / across) * (high + gapX) }));
        }
        const cells = [{ id: "0" }, { id: "1", parent: "0" }];
        for (const n of nodes) {
          const p = pos.get(n.id);
          cells.push({ id: n.id, parent: "1", vertex: true, value: n.value, style: n.style, geo: { x: p.x, y: p.y, width: n.w, height: n.h } });
        }
        for (const e of edges) cells.push({ id: e.id, parent: "1", edge: true, source: e.source, target: e.target, value: e.value, style: e.style, geo: {} });
        return { cells, dropped, layout: named, rows: nodes.length };
      },
    },
  };
  Object.assign(kit, { wbBoardToDrawio, wbDrawioPlan, wbDrawioStyle });
  Object.assign(window, { wbDrawioStyle });
  //: Folded in from whiteboard-interchange-timeline.js (the boards pack is one request per file); its own closure.
  // whiteboard-interchange-timeline.js: a Mermaid `timeline` read onto a board (L-whiteboard-150), out of whiteboard-interchange.js (size cap).
  // Classic script, wrapped; loads after whiteboard-interchange.js, names whiteboard.js functions at run time only.

  (() => {
    //: **A Mermaid `timeline` as text**: `title X`, `section Name`, then one line
    //: per period, `2002 : LinkedIn` or `2004 : Facebook : Google` (further
    //: events may sit on indented `: Event` lines under it). Periods before any
    //: `section` belong to an unnamed one. Lines it cannot read are counted.
    function wbMermaidTimelineParse(source) {
      const lines = String(source || "").split("\n").map((l) => l.replace(/%%.*$/, "").trimEnd());
      const out = { title: "", sections: [], skipped: 0 };
      let section = null, period = null, seenHead = false;
      for (const raw of lines) {
        const line = raw.trim();
        if (!line) continue;
        if (!seenHead) { seenHead = /^timeline\b/i.test(line); continue; }
        let m = line.match(/^title\s+(.+)$/i);
        if (m) { out.title = m[1].trim(); continue; }
        m = line.match(/^section\s+(.+)$/i);
        if (m) { section = { name: m[1].trim(), periods: [] }; out.sections.push(section); period = null; continue; }
        if (line.startsWith(":")) {
          if (!period) { out.skipped++; continue; }
          period.events.push(...line.slice(1).split(":").map((s) => s.trim()).filter(Boolean));
          continue;
        }
        const parts = line.split(":").map((s) => s.trim());
        if (!parts[0]) { out.skipped++; continue; }
        if (!section) { section = { name: "", periods: [] }; out.sections.push(section); }
        period = { label: parts[0], events: parts.slice(1).filter(Boolean) };
        section.periods.push(period);
      }
      return out;
    }

    //: One frame per period, left to right, titled with its label and holding one
    //: sticky per event; a section's name and the title are text above. One undo step.
    async function wbImportMermaidTimeline(source, at = wbViewCentre()) {
      const tl = wbMermaidTimelineParse(source);
      const periods = tl.sections.flatMap((s) => s.periods);
      if (!periods.length) {
        toast("No timeline found. Start with a line like: timeline, then lines such as 2004 : Event", "info");
        return 0;
      }
      const frameW = 200, gap = 24, stickyH = 56, pad = 16, head = 40;
      const tallest = Math.max(...periods.map((p) => p.events.length), 1);
      const frameH = head + pad + tallest * (stickyH + 8) + pad;
      const total = periods.length * frameW + (periods.length - 1) * gap;
      const left = Math.round(at[0] - total / 2), top = Math.round(at[1] - frameH / 2);
      const textAt = (content, x, y, w, size) => wbCreateObject("text", { content, font_size: size, color: "#2a2a1f" }, x, y, w, 32);
      let events = 0, x = left;
      await wbRecordGesture(async () => {
        if (tl.title) await textAt(tl.title.slice(0, 200), left, top - 96, Math.max(total, frameW), 24);
        for (const s of tl.sections) {
          if (s.name) await textAt(s.name.slice(0, 200), x, top - 48, Math.max(s.periods.length * (frameW + gap) - gap, frameW), 18);
          for (const p of s.periods) {
            await wbCreateObject("frame", { content: p.label.slice(0, 200) }, x, top, frameW, frameH);
            let y = top + head + pad;
            for (const ev of p.events) {
              await wbCreateObject("text", { content: ev.slice(0, 500), sticky: true, bg: (typeof WB_STICKY_PAPERS !== "undefined" && WB_STICKY_PAPERS[0]?.value) || "#fff3a3", color: "#2a2a1f", font_size: 16 }, x + pad, y, frameW - pad * 2, stickyH);
              y += stickyH + 8;
              events++;
            }
            x += frameW + gap;
          }
        }
      });
      renderWhiteboardNow();
      const said = `Brought in ${nounCount(periods.length, "period")} and ${nounCount(events, "event")}${tl.skipped ? `; ${nounCount(tl.skipped, "line")} left out` : ""}.`;
      wbAnnounce(said);
      toast(said, "info");
      return periods.length + events;
    }

    //: Mermaid `mindmap` in and a frame out (L-whiteboard-151) join the functions of whiteboard-interchange.js (size cap); both exist by now, it loads first.
    //: Guarded so the parser above also loads on its own (its test runs this file alone in node).
    if (globalThis.wbMermaidKind && globalThis.wbExportMermaid) {
      //: A Mermaid `mindmap` as the flowchart graph the import places (L-whiteboard-151): indentation is the depth, each
      //: node a box joined to its parent, the root a circle, laid out left to right. `id((words))`, `id[words]`, `id(words)`
      //: and bare words are read; icon and class lines carry no topic. The map's own import is the server's
      //: `_mermaid_mindmap_outline`, which reads the same text.
      wbMermaidKind.mindmap = function (source) {
        const out = { dir: "LR", nodes: [], edges: [], subgraphs: [], skipped: 0 };
        const path = [];
        let started = false;
        for (const raw of String(source || "").split("\n")) {
          const line = raw.replace(/%%.*$/, "").replace(/\t/g, "    ").trimEnd();
          const words = line.trim();
          if (!words) continue;
          if (!started) {
            started = /^mindmap\b/i.test(words);
            continue;
          }
          if (words.startsWith("::")) continue;
          const shaped = words.match(/^(?:[^\s()[\]{}]+)?(?:\(\(|\)\)|\{\{|[(\[)])(.*?)(?:\)\)|\(\(|\}\}|[)\](])$/);
          const text = (shaped ? shaped[1] : words).trim().replace(/^["`]+|["`]+$/g, "");
          if (!text) {
            out.skipped += 1;
            continue;
          }
          const indent = line.length - line.trimStart().length;
          while (path.length && path[path.length - 1].indent >= indent) path.pop();
          const node = { id: `m${out.nodes.length + 1}`, text: text.slice(0, 200), shape: path.length ? "rounded" : "circle", indent };
          if (path.length) out.edges.push({ from: path[path.length - 1].id, to: node.id, arrow: false });
          out.nodes.push(node);
          path.push(node);
        }
        return out;
      };

      //: A frame as Mermaid, to the clipboard (L-whiteboard-151): only the connectors whose two ends lie inside that frame,
      //: written inside a subgraph of its title, as the whole-board export does.
      wbExportMermaid.frame = async function (frame) {
        const inside = (kind, item) => wbMermaidFrameOf(kind, item)?.id === frame.id;
        const at = (kind, id) => (wbState[{ node: "nodes", object: "objects", sketch: "sketches" }[kind]] || []).find((i) => i.id === id);
        const sketches = (wbState.sketches || []).filter((s) => {
          try {
            const d = JSON.parse(s.data);
            if (!String(d?.type || "").startsWith("link-") || d.sourceId == null || d.targetId == null) return false;
            const a = at(d.sourceKind || "node", d.sourceId), b = at(d.targetKind || "node", d.targetId);
            return Boolean(a && b && inside(d.sourceKind || "node", a) && inside(d.targetKind || "node", b));
          } catch { return false; }
        });
        const text = wbBoardToMermaid({ ...wbState, sketches }, wbCardTitleForExport, wbMermaidFrameOf);
        if (text.trim() === "flowchart TD") return toast("Nothing in this frame is joined by a connector, so there is no flowchart to copy.", "info");
        if (await copyToClipboard(text)) toast("Copied the frame as a Mermaid flowchart.", "info");
      };
    }

    //: `globalThis`, not `window`: the folded timeline runs inside the node tests' pure slice of the interchange (beab5321).
    Object.assign((globalThis.WbInterchangeKit = globalThis.WbInterchangeKit || { state: {} }), { wbMermaidTimelineParse, wbImportMermaidTimeline });
  })();
})();
