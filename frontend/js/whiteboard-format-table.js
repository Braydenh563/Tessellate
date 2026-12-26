// whiteboard-format-table.js: the table item: its cells, rules, SVG and menu rows, out of whiteboard-format.js (L-world-class-914 size cap).
// Classic script, wrapped; loads right after whiteboard-format.js, sharing the `window.WbFormatKit` kit.

(() => {
  const kit = window.WbFormatKit;
  const { wbFmtState } = kit;

  //: --- Tables (draw.io's; canvasdepth2) -------------------------------------
  //:
  //: An object of kind `table`: `data.cells`, rows of text, and `data.header`
  //: for a bold first row. The grid fills the object's box, so resizing the
  //: table is the object's own resize; each row and column takes an equal
  //: share. Double-click a cell to type in it; Tab and Shift+Tab walk the
  //: cells, Enter keeps the words, Escape drops them. The cell last pressed is
  //: where the menu's rows and columns go in or come out.
  //: table-core-begin (pure; tests/test_wb_table_merge.py runs this block under node)
  const WB_TABLE_ROW_H = 40;
  const WB_TABLE_COL_W = 120;

  function wbTableCells(d) {
    const cells = Array.isArray(d.data?.cells) && d.data.cells.length ? d.data.cells : [[""]];
    return cells.map((row) => (Array.isArray(row) ? row.map((c) => String(c ?? "")) : [""]));
  }

  //: **A table's column widths** (wb5): `data.col_widths`, one relative weight
  //: per column with a mean of 1, so the box's width times a weight over the
  //: column count is that column's width. Absent, or not one weight per column,
  //: reads as equal, so a table made before this is unchanged.
  const WB_TABLE_WEIGHT_MIN = 0.25;
  const WB_TABLE_WEIGHT_MAX = 6;

  function wbTableWeights(d) {
    const cols = wbTableCells(d)[0].length;
    const w = d.data?.col_widths;
    const ok = Array.isArray(w) && w.length === cols && w.every((n) => Number.isFinite(n) && n > 0);
    return ok ? w : Array(cols).fill(1);
  }

  //: The weights with column `c` scaled by `factor`, held to the least and most
  //: a column may take and scaled back to a mean of 1 (so the others give way
  //: and the table keeps its width). `null` when nothing would change.
  function wbTableResizeColumn(weights, c, factor) {
    const next = weights.map((n, i) => (i === c ? Math.min(WB_TABLE_WEIGHT_MAX, Math.max(WB_TABLE_WEIGHT_MIN, n * factor)) : n));
    const mean = next.reduce((a, n) => a + n, 0) / next.length;
    const out = next.map((n) => Math.round((n / mean) * 1000) / 1000);
    return out.every((n, i) => Math.abs(n - weights[i]) < 0.001) ? null : out;
  }

  //: Where each column (or row) starts, as a share of the whole: [0, ..., 1].
  function wbTableColumnEdges(weights) {
    const sum = weights.reduce((a, n) => a + n, 0);
    let at = 0;
    return [0, ...weights.map((n) => (at += n / sum))];
  }

  const wbTableRules = (() => {
    //: **A table's row heights**, the same kind of weights as the columns' (mean 1,
    //: `data.row_heights`, absent or the wrong length reads as equal).
    function wbTableRowWeights(d) {
      const rows = wbTableCells(d).length;
      const h = d.data?.row_heights;
      const ok = Array.isArray(h) && h.length === rows && h.every((n) => Number.isFinite(n) && n > 0);
      return ok ? h : Array(rows).fill(1);
    }

    //: Weights after a drag of the line between track `i` and the next: the two
    //: trade `shift` (in weight units), each held to the least and most a track
    //: may take, so the others and the table's size are untouched. `null` when
    //: nothing would change.
    function wbTableDragWeights(weights, i, shift) {
      const a = weights[i];
      const b = weights[i + 1];
      if (a === undefined || b === undefined || !Number.isFinite(shift)) return null;
      const lo = Math.max(WB_TABLE_WEIGHT_MIN - a, b - WB_TABLE_WEIGHT_MAX);
      const by = Math.max(lo, Math.min(WB_TABLE_WEIGHT_MAX - a, b - WB_TABLE_WEIGHT_MIN, shift));
      const out = weights.map((n, k) => Math.round((k === i ? a + by : k === i + 1 ? b - by : n) * 1000) / 1000);
      return out.every((n, k) => Math.abs(n - weights[k]) < 0.001) ? null : out;
    }

    //: Weights after a row or column goes in or out at `at` (a new track takes an
    //: average share), back to a mean of 1.
    function wbTableAxisWeights(weights, at, remove) {
      const total = weights.reduce((a, n) => a + n, 0);
      const grown = remove ? weights.filter((_, i) => i !== at) : [...weights.slice(0, at), total / weights.length, ...weights.slice(at)];
      const mean = grown.reduce((a, n) => a + n, 0) / grown.length;
      return grown.map((n) => Math.round((n / mean) * 1000) / 1000);
    }

    //: **Merged cells**: `data.merges`, each `{r, c, rs, cs}`, the cell at row r,
    //: column c spanning rs rows and cs columns. Only those inside the grid,
    //: covering two cells or more and clear of the ones before them are kept, so a
    //: hand-edited or stale list cannot break the grid.
    function wbTableCleanMerges(list, rows, cols) {
      const taken = new Set();
      const out = [];
      for (const m of Array.isArray(list) ? list : []) {
        const ok = [m?.r, m?.c, m?.rs, m?.cs].every(Number.isInteger) && m.r >= 0 && m.c >= 0 && m.rs >= 1 && m.cs >= 1 && m.rs * m.cs > 1 && m.r + m.rs <= rows && m.c + m.cs <= cols;
        if (!ok) continue;
        const spots = [];
        for (let r = m.r; r < m.r + m.rs; r += 1) for (let c = m.c; c < m.c + m.cs; c += 1) spots.push(r * 1000 + c);
        if (spots.some((k) => taken.has(k))) continue;
        spots.forEach((k) => taken.add(k));
        out.push({ r: m.r, c: m.c, rs: m.rs, cs: m.cs });
      }
      return out;
    }

    function wbTableMerges(d) {
      const cells = wbTableCells(d);
      return wbTableCleanMerges(d.data?.merges, cells.length, cells[0].length);
    }

    //: The merge that holds the cell at (r, c), its origin or a cell under it.
    function wbTableMergeAt(merges, r, c) {
      return merges.find((m) => r >= m.r && r < m.r + m.rs && c >= m.c && c < m.c + m.cs) || null;
    }

    //: A cell hidden under another one's span (not the origin).
    function wbTableCovered(merges, r, c) {
      const m = wbTableMergeAt(merges, r, c);
      return Boolean(m) && (m.r !== r || m.c !== c);
    }

    //: A picked range as {r0, c0, r1, c1}, corners in order.
    function wbTableRect(a, b) {
      return { r0: Math.min(a.r, b.r), c0: Math.min(a.c, b.c), r1: Math.max(a.r, b.r), c1: Math.max(a.c, b.c) };
    }

    //: The range grown until no merge is cut by its edge (a merge half inside joins it whole).
    function wbTableGrowRect(merges, rect) {
      let now = { ...rect };
      for (let again = true; again;) {
        again = false;
        for (const m of merges) {
          const hit = m.r <= now.r1 && m.r + m.rs - 1 >= now.r0 && m.c <= now.c1 && m.c + m.cs - 1 >= now.c0;
          const grown = { r0: Math.min(now.r0, m.r), c0: Math.min(now.c0, m.c), r1: Math.max(now.r1, m.r + m.rs - 1), c1: Math.max(now.c1, m.c + m.cs - 1) };
          if (hit && JSON.stringify(grown) !== JSON.stringify(now)) {
            now = grown;
            again = true;
          }
        }
      }
      return now;
    }

    //: The cells and merges after the range becomes one cell: its words (the
    //: non-empty ones, in reading order) go to the top-left, the rest are emptied.
    //: `null` when the range is one cell.
    function wbTableMergeRect(cells, merges, rect) {
      const now = wbTableGrowRect(merges, rect);
      if (now.r0 === now.r1 && now.c0 === now.c1) return null;
      const words = [];
      const next = cells.map((row, r) => row.map((text, c) => {
        const inside = r >= now.r0 && r <= now.r1 && c >= now.c0 && c <= now.c1;
        if (inside && text.trim()) words.push(text.trim());
        return inside ? "" : text;
      }));
      next[now.r0][now.c0] = words.join(" ").slice(0, 500);
      const kept = merges.filter((m) => !(m.r >= now.r0 && m.r <= now.r1 && m.c >= now.c0 && m.c <= now.c1));
      return { cells: next, merges: [...kept, { r: now.r0, c: now.c0, rs: now.r1 - now.r0 + 1, cs: now.c1 - now.c0 + 1 }], rect: now };
    }

    //: The merges left once every one touching the range is split.
    function wbTableSplitRect(merges, rect) {
      return merges.filter((m) => !(m.r <= rect.r1 && m.r + m.rs - 1 >= rect.r0 && m.c <= rect.c1 && m.c + m.cs - 1 >= rect.c0));
    }

    //: The merges after a row or column goes in or out at `at`: one below moves
    //: down, one the new track lands inside grows, one that loses a track shrinks
    //: and one left covering a single cell is dropped.
    function wbTableReshapeMerges(merges, axis, at, remove) {
      const [start, span] = axis === "row" ? ["r", "rs"] : ["c", "cs"];
      const out = [];
      for (const m of merges) {
        const next = { ...m };
        if (remove) {
          if (at < m[start]) next[start] -= 1;
          else if (at < m[start] + m[span]) next[span] -= 1;
        } else if (at <= m[start]) next[start] += 1;
        else if (at < m[start] + m[span]) next[span] += 1;
        if (next.rs * next.cs > 1) out.push(next);
      }
      return out;
    }

    //: Whether row `r` wears the stripe tint: every other body row, the first body row plain.
    function wbTableStripe(d, r) {
      const first = d.data?.header ? 1 : 0;
      return Boolean(d.data?.stripes) && r >= first && (r - first) % 2 === 1;
    }

    //: Where a grip may sit along the line after track `i` of `axis` ("col" or
    //: "row"): runs of [from, to) over the other axis's tracks, leaving out the
    //: stretches a merged cell crosses (its inside is not a border, and a grip
    //: there would be on top of the cell's own words).
    function wbTableGripRuns(merges, axis, i, along) {
      const col = axis === "col";
      const crossed = (k) => merges.some((m) => (col
        ? m.c <= i && i < m.c + m.cs - 1 && m.r <= k && k < m.r + m.rs
        : m.r <= i && i < m.r + m.rs - 1 && m.c <= k && k < m.c + m.cs));
      const out = [];
      let from = -1;
      for (let k = 0; k <= along; k += 1) {
        const free = k < along && !crossed(k);
        if (free && from < 0) from = k;
        if (!free && from >= 0) {
          out.push([from, k]);
          from = -1;
        }
      }
      return out;
    }

    //: Every drawn cell of a table in the box's own pixels (the covered ones left
    //: out, a merged one spanning its rows and columns): what the SVG and the
    //: draw.io file are drawn from, so both agree with the board.
    function wbTableCellBoxes(d, width, height) {
      const cells = wbTableCells(d);
      const merges = wbTableMerges(d);
      const xs = wbTableColumnEdges(wbTableWeights(d));
      const ys = wbTableColumnEdges(wbTableRowWeights(d));
      const out = [];
      cells.forEach((row, r) => row.forEach((text, c) => {
        if (wbTableCovered(merges, r, c)) return;
        const m = wbTableMergeAt(merges, r, c);
        const c2 = c + (m ? m.cs : 1);
        const r2 = r + (m ? m.rs : 1);
        out.push({
          r, c, text, head: r === 0 && Boolean(d.data?.header), stripe: wbTableStripe(d, r),
          x: xs[c] * width, y: ys[r] * height, w: (xs[c2] - xs[c]) * width, h: (ys[r2] - ys[r]) * height,
        });
      }));
      return out;
    }
    return { wbTableRowWeights, wbTableDragWeights, wbTableAxisWeights, wbTableCleanMerges, wbTableMerges, wbTableMergeAt, wbTableCovered, wbTableRect, wbTableGrowRect, wbTableMergeRect, wbTableSplitRect, wbTableReshapeMerges, wbTableStripe, wbTableGripRuns, wbTableCellBoxes };
  })();
  //: table-core-end

  //: **A text box, a sticky or a table, as the export draws it.** The export
  //: drew a text box as its words alone and left a table out of the file, so a
  //: yellow sticky came out as dark text on the board's white and a table as
  //: nothing (SVG, PNG and PDF all read the one SVG). Paint is read off the
  //: drawn element, as a map topic's is, so the theme, the paper and the corners
  //: it really wears travel; an item culled off screen falls back to its data.
  function wbSvgRoundedPath(w, h, radii) {
    const [a, b, c, d] = radii.map((r) => Math.max(0, Math.min(Number(r) || 0, w / 2, h / 2)));
    return `M${a} 0H${w - b}A${b} ${b} 0 0 1 ${w} ${b}V${h - c}A${c} ${c} 0 0 1 ${w - c} ${h}H${d}A${d} ${d} 0 0 1 0 ${h - d}V${a}A${a} ${a} 0 0 1 ${a} 0Z`;
  }

  function wbSvgBoxRadii(el, data, w, h) {
    if (!el) return Array.isArray(data?.radii) ? data.radii : [6, 6, 6, 6];
    const style = getComputedStyle(el);
    const px = (v, side) => (/%$/.test(v) ? (parseFloat(v) / 100) * side : parseFloat(v) || 0);
    return ["TopLeft", "TopRight", "BottomRight", "BottomLeft"].map((corner) => px(style[`border${corner}Radius`], Math.min(w, h)));
  }

  function wbSvgBoxBackdrop(el, data, w, h) {
    const paper = data?.bg && data.bg !== "transparent" ? (wbExportColour(wbPaperPaint(data)) || data.bg) : "none";
    const paint = el ? wbExportPaint(el) : { fill: paper, edge: data?.border_color || null };
    //: A sticky's paper can be a gradient, which has no background colour to read.
    const fill = paint.fill !== "none" ? paint.fill : paper;
    if (fill === "none" && !paint.edge) return "";
    const edge = paint.edge ? ` stroke="${wbSvgEscape(paint.edge)}" stroke-width="1.5"` : "";
    return `<path d="${wbSvgRoundedPath(w, h, wbSvgBoxRadii(el, data, w, h))}" fill="${wbSvgEscape(fill)}"${edge} />`;
  }

  //: **A sticky's folded corner, as the export draws it.** The board paints
  //: it as `::after` (a square in the bottom-right, a hard-stopped gradient:
  //: the board's ground on the outer half, the paper a shade darker on the
  //: inner), so the file had a square-cornered sheet. The two colours are read
  //: off the gradient the browser computed, so the theme and the paper travel;
  //: a sticky with the fold turned off draws none.
  function wbSvgFoldColours(gradient) {
    const stops = [...String(gradient || "").matchAll(/(rgba?\([^)]*\)|color\([^)]*\))\s+50%/g)].map((m) => m[1]);
    return stops.length === 2 ? stops : null;
  }

  function wbSvgStickyFold(el, w, h) {
    if (!el?.classList.contains("wb-sticky") || el.classList.contains("wb-no-fold")) return "";
    const fold = getComputedStyle(el, "::after");
    const size = parseFloat(fold.width) || 0;
    const colours = size > 0 && fold.content !== "none" ? wbSvgFoldColours(fold.backgroundImage) : null;
    const [cut, paper] = (colours || []).map((c) => wbSvgEscape(wbExportColour(c) || c));
    if (!colours || size > w || size > h) return "";
    return `<path d="M${w - size} ${h}H${w}V${h - size}Z" fill="${cut}" />` +
      `<path d="M${w - size} ${h - size}V${h}L${w} ${h - size}Z" fill="${paper}" />`;
  }

  function wbSvgTableCell(paint, text, box, size) {
    const edge = wbSvgEscape(paint.edge || "#9aa3b5");
    const rect = `<rect x="${box.x}" y="${box.y}" width="${box.w}" height="${box.h}" fill="${wbSvgEscape(paint.fill)}" stroke="${edge}" stroke-width="1" />`;
    if (!text) return rect;
    const lines = wbSvgWrapLines(text, box.w - 12, Math.max(1, Math.floor(box.h / (size * 1.25))), size * 0.55);
    return rect + wbSvgText(lines, box.x + 6, box.y + size + 4, { fontSize: size, fill: paint.ink, lineHeight: size * 1.25 });
  }

  function wbSvgTable(el, obj) {
    const plain = { fill: "#ffffff", edge: "#9aa3b5", ink: "#1f2430" };
    const paintOf = (sel, fallback) => {
      const node = el?.querySelector(sel);
      return (node && wbExportPaint(node)) || fallback;
    };
    const body = paintOf(".wb-table-cell:not([data-head]):not([data-stripe])", plain);
    const head = paintOf(".wb-table-cell[data-head]", { ...plain, fill: "#eef1f6" });
    const stripe = paintOf(".wb-table-cell[data-stripe]", { ...plain, fill: "#f4f6fa" });
    const sample = el?.querySelector(".wb-table-cell:not([data-head])");
    const size = parseFloat(sample && getComputedStyle(sample).fontSize) || 14;
    return wbTableRules.wbTableCellBoxes(obj, obj.width, obj.height)
      .map((cell) => wbSvgTableCell(cell.head ? head : cell.stripe ? stripe : body, cell.text, cell, size)).join("");
  }

  function wbBuildTable(el, d) {
    const selectedHere = () => wbSelectedItem?.kind === "object" && wbSelectedItem.id === d.id && wbMultiSelection.size <= 1;
    el.append("div").attr("class", "wb-table-grid").attr("role", "grid").attr("aria-label", "Table")
      .on("pointerdown", (event) => {
        const cell = event.target.closest(".wb-table-cell");
        const here = wbFmtState.tableCell;
        //: Shift on a second cell picks the range between it and the cell last pressed.
        if (cell && event.shiftKey && selectedHere() && here?.id === d.id) {
          wbFmtState.tableRange = { id: d.id, ...wbTableRules.wbTableRect(here, { r: Number(cell.dataset.r), c: Number(cell.dataset.c) }) };
        } else if (cell) {
          wbFmtState.tableCell = { id: d.id, r: Number(cell.dataset.r), c: Number(cell.dataset.c) };
          wbFmtState.tableRange = null;
        }
        wbTableRules.wbTableShowRange(el.node(), d);
        if (cell?.isContentEditable) event.stopPropagation();
      })
      //: A shift-click that picked a range is not a multi-select toggle of the table.
      .on("click", (event) => {
        if (event.shiftKey && selectedHere() && wbFmtState.tableCell?.id === d.id && event.target.closest(".wb-table-cell")) event.stopPropagation();
      })
      .on("dblclick", (event) => {
        const cell = event.target.closest(".wb-table-cell");
        if (!cell) return;
        event.stopPropagation();
        wbEditTableCell(d.id, Number(cell.dataset.r), Number(cell.dataset.c));
      });
  }

  //: The cells of the picked range wear `is-picked`; cheap when nothing changed.
  wbTableRules.wbTableShowRange = function wbTableShowRange(node, d) {
    const grid = node?.querySelector(".wb-table-grid");
    if (!grid) return;
    const pick = wbFmtState.tableRange?.id === d.id ? wbFmtState.tableRange : null;
    const marker = pick ? JSON.stringify(pick) : "";
    if ((grid.dataset.range || "") === marker) return;
    grid.dataset.range = marker;
    for (const cell of grid.querySelectorAll(".wb-table-cell")) {
      const r = Number(cell.dataset.r);
      const c = Number(cell.dataset.c);
      cell.classList.toggle("is-picked", Boolean(pick) && r >= pick.r0 && r <= pick.r1 && c >= pick.c0 && c <= pick.c1);
    }
  };

  //: The grid's tracks from the weights, and each grip on the stretch of line it drags.
  wbTableRules.wbTableTracks = function wbTableTracks(grid, colWeights, rowWeights) {
    grid.style.gridTemplateColumns = colWeights.map((n) => `minmax(0, ${n}fr)`).join(" ");
    grid.style.gridTemplateRows = rowWeights.map((n) => `minmax(0, ${n}fr)`).join(" ");
    const cols = wbTableColumnEdges(colWeights);
    const rows = wbTableColumnEdges(rowWeights);
    const pct = (n) => `${n * 100}%`;
    for (const grip of grid.querySelectorAll(".wb-table-grip")) {
      const at = Number(grip.dataset.i) + 1;
      const [from, to] = [Number(grip.dataset.from), Number(grip.dataset.to)];
      if (grip.dataset.axis === "col") {
        grip.style.left = pct(cols[at]);
        grip.style.top = pct(rows[from]);
        grip.style.height = pct(rows[to] - rows[from]);
      } else {
        grip.style.top = pct(rows[at]);
        grip.style.left = pct(cols[from]);
        grip.style.width = pct(cols[to] - cols[from]);
      }
    }
  };

  //: **A line dragged to size a row or column** (`data.col_widths`, `data.row_heights`):
  //: the two tracks either side of the line trade width, so the table keeps its size.
  //: The grid follows the pointer; the weights are written once, on release, as
  //: one Undo step. The menu's Widen, Taller and the like are the keyboard's way.
  wbTableRules.wbTableGripDrag = function wbTableGripDrag(event, d, grip) {
    const grid = grip.parentElement;
    if (event.button > 0 || !grid || wbIsLocked("object", d)) return;
    event.preventDefault();
    event.stopPropagation();
    const col = grip.dataset.axis === "col";
    const i = Number(grip.dataset.i);
    const box = grid.getBoundingClientRect();
    const before = col ? wbTableWeights(d) : wbTableRules.wbTableRowWeights(d);
    const unit = (col ? box.width : box.height) / before.length;
    const from = col ? event.clientX : event.clientY;
    let next = null;
    grip.setPointerCapture?.(event.pointerId);
    grip.classList.add("is-dragging");
    const show = (weights) => wbTableRules.wbTableTracks(grid, col ? weights : wbTableWeights(d), col ? wbTableRules.wbTableRowWeights(d) : weights);
    const move = (e) => {
      next = unit > 0 ? wbTableRules.wbTableDragWeights(before, i, ((col ? e.clientX : e.clientY) - from) / unit) : null;
      show(next || before);
    };
    const end = async (e) => {
      grip.removeEventListener("pointermove", move);
      grip.removeEventListener("pointerup", end);
      grip.removeEventListener("pointercancel", end);
      grip.classList.remove("is-dragging");
      if (!next || e.type === "pointercancel") return show(before);
      await wbSetTable(d, wbTableCells(d), null, col ? "Column resized." : "Row resized.", { [col ? "col_widths" : "row_heights"]: next });
    };
    grip.addEventListener("pointermove", move);
    grip.addEventListener("pointerup", end);
    grip.addEventListener("pointercancel", end);
  };

  //: Rebuilt only when the cells, the header, the stripes, the merges or the
  //: tracks change, and never under a cell being typed in.
  function wbPaintTable(node, d) {
    const grid = node.querySelector(".wb-table-grid");
    if (!grid || grid.querySelector("[contenteditable='true']")) return;
    const cells = wbTableCells(d);
    const weights = wbTableWeights(d);
    const heights = wbTableRules.wbTableRowWeights(d);
    const merges = wbTableRules.wbTableMerges(d);
    const key = JSON.stringify([cells, Boolean(d.data?.header), Boolean(d.data?.stripes), weights, heights, merges]);
    if (grid.dataset.key === key) return wbTableRules.wbTableShowRange(node, d);
    grid.dataset.key = key;
    grid.dataset.range = "";
    grid.classList.toggle("has-header", Boolean(d.data?.header));
    const out = [];
    cells.forEach((row, r) => row.forEach((text, c) => {
      if (wbTableRules.wbTableCovered(merges, r, c)) return;
      const m = wbTableRules.wbTableMergeAt(merges, r, c);
      const cell = document.createElement("div");
      cell.className = "wb-table-cell";
      cell.setAttribute("role", r === 0 && d.data?.header ? "columnheader" : "gridcell");
      cell.dataset.r = String(r);
      cell.dataset.c = String(c);
      if (r === 0 && d.data?.header) cell.dataset.head = "1";
      else if (wbTableRules.wbTableStripe(d, r)) cell.dataset.stripe = "1";
      cell.style.gridRow = `${r + 1} / span ${m ? m.rs : 1}`;
      cell.style.gridColumn = `${c + 1} / span ${m ? m.cs : 1}`;
      if (m) {
        cell.dataset.rs = String(m.rs);
        cell.dataset.cs = String(m.cs);
      }
      cell.textContent = text;
      out.push(cell);
    }));
    const grip = (axis, i, from, to) => {
      const g = document.createElement("div");
      g.className = axis === "col" ? "wb-table-grip wb-table-grip-col" : "wb-table-grip wb-table-grip-row";
      Object.assign(g.dataset, { axis, i: String(i), from: String(from), to: String(to) });
      g.title = axis === "col" ? "Drag to size the columns either side" : "Drag to size the rows either side";
      //: The object's own drag listens for mouse and touch as well as pointer events.
      for (const type of ["mousedown", "touchstart"]) g.addEventListener(type, (event) => event.stopPropagation(), { passive: true });
      g.addEventListener("pointerdown", (event) => wbTableRules.wbTableGripDrag(event, d, g));
      return g;
    };
    for (let c = 0; c < weights.length - 1; c += 1) for (const [from, to] of wbTableRules.wbTableGripRuns(merges, "col", c, heights.length)) out.push(grip("col", c, from, to));
    for (let r = 0; r < heights.length - 1; r += 1) for (const [from, to] of wbTableRules.wbTableGripRuns(merges, "row", r, weights.length)) out.push(grip("row", r, from, to));
    grid.replaceChildren(...out);
    wbTableRules.wbTableTracks(grid, weights, heights);
    wbTableRules.wbTableShowRange(node, d);
  }

  async function wbInsertTable(rows = 3, cols = 3) {
    const [cx, cy] = wbViewCentre();
    const w = cols * WB_TABLE_COL_W;
    const h = rows * WB_TABLE_ROW_H;
    const cells = Array.from({ length: rows }, () => Array.from({ length: cols }, () => ""));
    const made = await wbCreateObject("table", { cells, header: true }, cx - w / 2, cy - h / 2, w, h);
    if (!made) return null;
    clearWbSelection();
    wbHandleItemClick("object", made.id, { shiftKey: false });
    wbAnnounce(`Table added, ${rows} rows by ${cols} columns. Double-click a cell to type in it.`);
    return made;
  }

  //: Writes new cells (and a new size) as one Undo step. `patch` is the table's
  //: other data keys (`col_widths`, `row_heights`, `merges`, `stripes`): a value
  //: of `null` (or an empty list) clears the key, `undefined` leaves it.
  async function wbSetTable(d, cells, size = null, said = "", patch = {}) {
    if (!d || wbIsLocked("object", d)) return;
    wbPushUndo({ action: "move", kind: "object", id: d.id, before: WB_KIND_INFO.object.payload(d) });
    d.data = { ...d.data, cells };
    for (const [key, value] of Object.entries(patch)) {
      if (value === undefined) continue;
      if (value === null || value === false || (Array.isArray(value) && !value.length)) delete d.data[key];
      else d.data[key] = value;
    }
    if (size) Object.assign(d, size);
    await wbSaveObject(d);
    wbScheduleRender();
    if (said) wbAnnounce(said);
  }

  function wbEditTableCell(id, r, c) {
    const d = (wbState.objects || []).find((o) => o.id === id);
    const node = wbInstances.query(`.wb-object[data-id="${id}"]`);
    const cell = node?.querySelector(`.wb-table-cell[data-r="${r}"][data-c="${c}"]`);
    if (!d || !cell || wbIsLocked("object", d)) return;
    wbFmtState.tableCell = { id, r, c };
    const before = cell.textContent;
    cell.contentEditable = "true";
    cell.focus();
    document.getSelection()?.selectAllChildren(cell);
    let moveTo = null;
    //: The next cell takes the keyboard before this one is saved, so typing
    //: straight on after Tab loses nothing; a cell being typed in is never
    //: redrawn under it (`wbPaintTable`).
    const done = (keep) => {
      cell.removeEventListener("keydown", onKey);
      cell.removeEventListener("blur", onBlur);
      cell.contentEditable = "false";
      const text = cell.innerText.replace(/\n+$/, "").slice(0, 500);
      if (!keep) cell.textContent = before;
      if (moveTo) wbEditTableCell(id, moveTo[0], moveTo[1]);
      if (keep && text !== before) {
        const cells = wbTableCells(d);
        cells[r][c] = text;
        wbSetTable(d, cells);
      }
    };
    const onBlur = () => done(true);
    const onKey = (event) => {
      event.stopPropagation();
      if (event.key === "Escape") {
        event.preventDefault();
        cell.removeEventListener("blur", onBlur);
        done(false);
      } else if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        cell.blur();
      } else if (event.key === "Tab") {
        event.preventDefault();
        const cells = wbTableCells(d);
        const cols = cells[0].length;
        const merges = wbTableRules.wbTableMerges(d);
        //: A cell under a merged one has no box to type in, so Tab steps over it.
        let at = r * cols + c;
        do at += event.shiftKey ? -1 : 1;
        while (at >= 0 && at < cells.length * cols && wbTableRules.wbTableCovered(merges, Math.floor(at / cols), at % cols));
        if (at >= 0 && at < cells.length * cols) moveTo = [Math.floor(at / cols), at % cols];
        cell.blur();
      }
    };
    cell.addEventListener("keydown", onKey);
    cell.addEventListener("blur", onBlur);
  }

  //: Insert or remove a row or column at `at` (`axis` "row" or "col"); the
  //: table grows or shrinks by one row's or column's share, so the others keep
  //: their size. Merged cells and a set row height or column width follow.
  function wbTableReshape(d, axis, at, remove) {
    const [maxRows, maxCols] = [50, 20];
    const cells = wbTableCells(d);
    const rows = cells.length;
    const cols = cells[0].length;
    if (remove && (axis === "row" ? rows : cols) <= 1) {
      toast(`A table keeps at least one ${axis === "row" ? "row" : "column"}; delete the table instead.`, "info");
      return;
    }
    if (!remove && (axis === "row" ? rows >= maxRows : cols >= maxCols)) {
      toast(axis === "row" ? `A table holds up to ${maxRows} rows.` : `A table holds up to ${maxCols} columns.`, "info");
      return;
    }
    let next;
    if (axis === "row") {
      next = remove ? cells.filter((_, i) => i !== at) : [...cells.slice(0, at), Array(cols).fill(""), ...cells.slice(at)];
    } else {
      next = cells.map((row) => (remove ? row.filter((_, i) => i !== at) : [...row.slice(0, at), "", ...row.slice(at)]));
    }
    //: A track takes the size it has (a removed one gives up its own), a new one
    //: an average share; the weights go back to a mean of 1 so the others keep
    //: their pixels.
    const row = axis === "row";
    const weights = row ? wbTableRules.wbTableRowWeights(d) : wbTableWeights(d);
    const total = weights.reduce((a, n) => a + n, 0);
    const extent = row ? d.height : d.width;
    const share = remove ? (extent * weights[at]) / total : extent / weights.length;
    const grown = Math.max(row ? WB_TABLE_ROW_H / 2 : WB_TABLE_COL_W / 2, extent + (remove ? -share : share));
    const size = row ? { height: grown } : { width: grown };
    const kept = Array.isArray(d.data?.[row ? "row_heights" : "col_widths"]);
    const patch = {
      merges: wbTableRules.wbTableReshapeMerges(wbTableRules.wbTableMerges(d), axis, at, remove),
      [row ? "row_heights" : "col_widths"]: kept ? wbTableRules.wbTableAxisWeights(weights, at, remove) : undefined,
    };
    const word = row ? "Row" : "Column";
    const said = `${word} ${remove ? "removed" : "added"}.`;
    //: A connector joined to a row stays on that row (whiteboard-shape-more.js), in the same Undo step.
    const carry = row ? wbFmtState.shapeMore?.carryRowPorts(d, at, remove, rows) : null;
    if (!carry) return wbSetTable(d, next, size, said, patch);
    return wbRecordGesture(async () => {
      await wbSetTable(d, next, size, said, patch);
      await carry();
    });
  }

  //: The size rows of the item menu: a quarter wider or taller, or a fifth
  //: narrower or shorter, at the cell last pressed (the others give way, the
  //: table keeps its size), and back to equal once any has been set.
  wbTableRules.wbTableSizeRows = function wbTableSizeRows(d, cells, r, c, at) {
    const sizes = [
      ["column", "col_widths", c, wbTableWeights, ["Widen this column", "Narrow this column", "Equal column widths"]],
      ["row", "row_heights", r, wbTableRules.wbTableRowWeights, ["Taller row", "Shorter row", "Equal row heights"]],
    ];
    return sizes.flatMap(([word, key, index, weightsOf, [more, less, equal]]) => {
      const here = at ? `The ${word} of the cell you pressed` : `The last ${word}; press a cell first to pick another`;
      const set = (factor, said) => () => {
        const next = wbTableResizeColumn(weightsOf(d), index, factor);
        if (next) wbSetTable(d, wbTableCells(d), null, said, { [key]: next });
      };
      const rows = [
        [more, `${here}, a quarter bigger`, set(1.25, `${word[0].toUpperCase()}${word.slice(1)} enlarged.`)],
        [less, `${here}, a fifth smaller`, set(0.8, `${word[0].toUpperCase()}${word.slice(1)} reduced.`)],
      ];
      if (Array.isArray(d.data?.[key])) rows.push([equal, `Every ${word} the same share again`, () => wbSetTable(d, cells, null, `${word[0].toUpperCase()}${word.slice(1)}s equal.`, { [key]: null })]);
      return rows;
    });
  };

  //: The merge rows of the item menu. With a range picked (Shift and click a
  //: second cell) it merges that range; with none, the pressed cell joins the one
  //: to its right or below, which is also the way without a shift key. Split
  //: undoes every merge the pressed cell or the range touches.
  wbTableRules.wbTableMergeRows = function wbTableMergeRows(d, cells, r, c, at) {
    const merges = wbTableRules.wbTableMerges(d);
    const pick = wbFmtState.tableRange?.id === d.id ? wbFmtState.tableRange : null;
    const range = pick && (pick.r1 > pick.r0 || pick.c1 > pick.c0) ? pick : null;
    const merge = (rect, said) => {
      const out = wbTableRules.wbTableMergeRect(cells, merges, rect);
      if (!out) return;
      wbFmtState.tableRange = null;
      wbFmtState.tableCell = { id: d.id, r: out.rect.r0, c: out.rect.c0 };
      return wbSetTable(d, out.cells, null, said, { merges: out.merges });
    };
    const rows = [];
    const here = wbTableRules.wbTableMergeAt(merges, r, c);
    const [r1, c1] = here ? [here.r + here.rs - 1, here.c + here.cs - 1] : [r, c];
    const top = here ? here.r : r;
    const left = here ? here.c : c;
    if (range) rows.push(["Merge cells", "The cells you picked become one; the words are joined", () => merge(range, "Cells merged.")]);
    else if (at) {
      if (c1 + 1 < cells[0].length) rows.push(["Merge with the cell on the right", "This cell and the next one become one", () => merge({ r0: top, c0: left, r1, c1: c1 + 1 }, "Cells merged.")]);
      if (r1 + 1 < cells.length) rows.push(["Merge with the cell below", "This cell and the next one down become one", () => merge({ r0: top, c0: left, r1: r1 + 1, c1 }, "Cells merged.")]);
    }
    const rect = range || { r0: r, c0: c, r1: r, c1: c };
    const split = wbTableRules.wbTableSplitRect(merges, rect);
    if (split.length !== merges.length) {
      rows.push(["Split cell", range ? "Every merged cell in the range goes back to single cells" : "The merged cell goes back to single cells", () => {
        wbFmtState.tableRange = null;
        return wbSetTable(d, cells, null, "Cells split.", { merges: split });
      }]);
    }
    return rows;
  };

  //: The table's rows for the item menu: around the cell last pressed when it
  //: is this table's, else at the ends.
  function wbTableMenuRows(d) {
    const cells = wbTableCells(d);
    const at = wbFmtState.tableCell?.id === d.id ? wbFmtState.tableCell : null;
    const r = at ? Math.min(at.r, cells.length - 1) : cells.length - 1;
    const c = at ? Math.min(at.c, cells[0].length - 1) : cells[0].length - 1;
    const here = at ? "this cell's" : "the last";
    //: Past a merged cell's far edge, so a row or column lands beside it, not inside it.
    const span = wbTableRules.wbTableMergeAt(wbTableRules.wbTableMerges(d), r, c);
    const below = r + (span ? span.rs : 1);
    const right = c + (span ? span.cs : 1);
    const toggle = (key, said) => async () => {
      wbPushUndo({ action: "move", kind: "object", id: d.id, before: WB_KIND_INFO.object.payload(d) });
      d.data = { ...d.data, [key]: !d.data?.[key] || undefined };
      if (!d.data[key]) delete d.data[key];
      await wbSaveObject(d);
      wbScheduleRender();
      wbAnnounce(said(Boolean(d.data[key])));
    };
    return [
      ["Add a row below", `Under ${here} row`, () => wbTableReshape(d, "row", below, false)],
      ["Add a row above", `Over ${here} row`, () => wbTableReshape(d, "row", r, false)],
      ["Add a column to the right", `Beside ${here} column`, () => wbTableReshape(d, "col", right, false)],
      ["Add a column to the left", `Before ${here} column`, () => wbTableReshape(d, "col", c, false)],
      [at ? "Delete this row" : "Delete the last row", at ? "The row of the cell you pressed" : "Press a cell first to pick another", () => wbTableReshape(d, "row", r, true)],
      [at ? "Delete this column" : "Delete the last column", at ? "The column of the cell you pressed" : "Press a cell first to pick another", () => wbTableReshape(d, "col", c, true)],
      ...wbTableRules.wbTableMergeRows(d, cells, r, c, at),
      ...wbTableRules.wbTableSizeRows(d, cells, r, c, at),
      [d.data?.header ? "Plain first row" : "First row as a header", "Bold on a tint, or like the rest", toggle("header", (on) => (on ? "First row is a header." : "First row is plain."))],
      [d.data?.stripes ? "Plain rows" : "Striped rows", "Every other row on a tint, or all alike", toggle("stripes", (on) => (on ? "Rows striped." : "Rows plain."))],
    ];
  }
  Object.assign(window, { wbTableRules, wbSvgRoundedPath, wbSvgBoxRadii, wbSvgBoxBackdrop, wbSvgStickyFold, wbSvgTable, wbBuildTable, wbPaintTable, wbInsertTable, wbTableMenuRows });
})();
