// ask-chart.js: a chart drawn from a counting or trend question asked in the
// Ask box (WORLD_CLASS_PLAN section 17 row 4, "charts from questions").
//
// Lazy, in the Ask history's bundle (app.js `LAZY_MODULES.askHistory`): the
// Ask box asks for it only when a question reads as a count ("how many notes
// per category this month", "notes per week in 2026"), so nothing here runs on
// an ordinary question. The numbers come from `POST /charts/question`
// (routes_vision.py), which reads the words with no model and counts the
// records, so the chart is the same with the model off; the answer under it is
// whatever the model says, and the chart does not wait for it.
//
// The recipe (DESIGN.md, "A chart answering a question"): one `.ask-chart`
// card above the answer, its title and a total, an SVG of bars (a category or
// a tag) or a line (time), drawn from the theme's tokens through classes so
// both themes hold, the same numbers as a table under it, and Save as PNG. The
// SVG is the one picture; the table is what a screen reader reads.

(() => {
  const ASK_CHART_W = 640;
  const ASK_CHART_H = 220;
  const ASK_CHART_PAD = { top: 12, right: 12, bottom: 44, left: 40 };
  //: A phone's finger needs a 44 px target where the marks sit closer (L-world-class-936).
  const askChartCoarse = () => Boolean(window.matchMedia?.("(pointer: coarse)")?.matches);
  const SVG_NS = "http://www.w3.org/2000/svg";

  function askChartSvgEl(name, attrs = {}) {
    const el = document.createElementNS(SVG_NS, name);
    for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, String(value));
    return el;
  }

  //: Round numbers for the axis: a step of 1, 2, 2.5 or 5 times a power of ten
  //: (2.5 only from 25 up, so a count never ticks at a fraction), at most four
  //: steps, the last at or above the top. A step of max / 4 put 310, 620 and
  //: 930 on a 0 to 1,240 axis.
  function askChartTicks(max) {
    if (max <= 4) return Array.from({ length: max + 1 }, (_, i) => i);
    const raw = max / 4;
    const mag = 10 ** Math.floor(Math.log10(raw));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw && Number.isInteger(s));
    const out = [];
    for (let tick = 0; tick < max + step; tick += step) out.push(tick);
    return out;
  }

  //: The axis is 40 of the chart's 640 units: four digits and a thousands
  //: separator fit beside it ("9,999" is 32.8 at 12px; VC3), five digits do
  //: not, so ten thousand and up is said in thousands.
  function askChartTickLabel(tick) {
    return tick >= 10000 ? `${Math.round(tick / 1000)}k` : tick.toLocaleString();
  }

  //: **The axis**: from nought for a count; for a number the person keeps (`chart.floor`, ai/kept_numbers_ask.py)
  //: around its own values, so 1.2 to 0.7 is a slope and not a line along the top. `chart.tick` "clock" marks
  //: minutes and seconds.
  const ASK_CLOCK_STEPS = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200];
  function askChartClock(seconds) {
    const two = (n) => String(n).padStart(2, "0");
    const [h, m, s] = [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, Math.round(seconds % 60)];
    return h ? `${h}:${two(m)}:${two(s)}` : `${m}:${two(s)}`;
  }

  function askChartAxis(chart) {
    if (!chart.floor) return { ticks: askChartTicks(Math.max(1, ...chart.rows.map((r) => r.value))), said: askChartTickLabel };
    const values = chart.rows.flatMap((r) => (Number.isFinite(r.value2) ? [r.value, r.value2] : [r.value]));
    const [low, high] = [Math.min(...values), Math.max(...values)];
    const raw = (high - low || Math.abs(high) || 1) / 3;
    const mag = 10 ** Math.floor(Math.log10(raw));
    const steps = chart.tick === "clock" ? ASK_CLOCK_STEPS : [1, 2, 2.5, 5, 10].map((m) => m * mag);
    const step = steps.find((s) => s >= raw) || steps[steps.length - 1];
    const from = Math.floor(low / step + 1e-9);
    const to = Math.max(from + 1, Math.ceil(high / step - 1e-9));
    //: Counted in steps, then rounded: 0.1 added three times is 0.30000000000000004.
    const ticks = Array.from({ length: to - from + 1 }, (_, i) => +((from + i) * step).toPrecision(10));
    return { ticks, said: chart.tick === "clock" ? askChartClock : (tick) => (tick >= 10000 ? askChartTickLabel(tick) : tick.toLocaleString(undefined, { maximumFractionDigits: 3 })) };
  }

  //: How wide a label is drawn, from the axis text's own font; a cached
  //: canvas, as the SVG is built before it is placed.
  function askChartTextWidth(text) {
    const ctx = (askChartTextWidth.ctx ||= document.createElement("canvas").getContext("2d"));
    const probe = document.querySelector(".ask-chart-axis") || document.body;
    const style = getComputedStyle(probe);
    ctx.font = `${probe === document.body ? "12px" : style.fontSize} ${style.fontFamily}`;
    return ctx.measureText(text).width;
  }

  //: A label cut to the room its mark has, so neighbours never run into each
  //: other (the owner, 2026-11-12: "the titles at the bottom clash"); the
  //: tooltip and the table keep the whole name.
  function askChartFit(text, room) {
    if (askChartTextWidth(text) <= room) return text;
    let cut = text.length;
    while (cut > 1 && askChartTextWidth(`${text.slice(0, cut).trimEnd()}…`) > room) cut -= 1;
    return `${text.slice(0, cut).trimEnd()}…`;
  }

  function askChartLabel(chart, label) {
    if (chart.by === "month") {
      const [y, m] = label.split("-").map(Number);
      return new Date(y, m - 1, 1).toLocaleDateString(undefined, { month: "short", year: "2-digit" });
    }
    if (chart.by === "day" || chart.by === "week") {
      return new Date(`${label}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short" });
    }
    if (chart.by === "weekday") return label.slice(0, 3);
    if (chart.by === "hour") return label.slice(0, 2);
    return label.length > 12 ? `${label.slice(0, 11)}…` : label;
  }

  //: The words for one mark, spoken and shown: the period in full and the exact
  //: value ("March 2026: 12 notes"). `chart.unit` is [one, many] for a count of
  //: something other than notes (the Statistics page's feature uses).
  function askChartTipText(chart, row) {
    let when = row.label;
    if (chart.by === "month") {
      const [y, m] = row.label.split("-").map(Number);
      when = new Date(y, m - 1, 1).toLocaleDateString(undefined, { month: "long", year: "numeric" });
    } else if (chart.by === "day" || chart.by === "week") {
      when = new Date(`${row.label}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });
    }
    if (row.text) return `${when}: ${row.text}`;
    const [one, many] = chart.unit || ["note", "notes"];
    return `${when}: ${row.value.toLocaleString()} ${row.value === 1 ? one : many}`;
  }

  //: Which mark an arrow key lands on; the ends stop rather than wrap.
  function askChartStep(index, key, count) {
    if (key === "ArrowRight" || key === "ArrowDown") return Math.min(count - 1, index + 1);
    if (key === "ArrowLeft" || key === "ArrowUp") return Math.max(0, index - 1);
    if (key === "Home") return 0;
    if (key === "End") return count - 1;
    return index;
  }

  //: A chart that follows its card draws at the card's width, so the text keeps
  //: its size instead of scaling with the picture.
  function askChartWidth(measured) {
    if (!measured) return ASK_CHART_W;
    return Math.max(320, Math.min(1400, Math.round(measured)));
  }

  //: A histogram is bars of how many values fall in each equal-width range (L-chat-252); the table
  //: under it says the same, so the ranges are its rows.
  function askChartBinned(chart) {
    const values = chart.rows.map((row) => row.value);
    const low = Math.min(...values);
    const high = Math.max(...values);
    const count = Math.max(1, Math.min(12, Math.ceil(Math.sqrt(values.length))));
    const step = (high - low) / count || 1;
    const bins = Array.from({ length: count }, (_, i) => ({ label: `${+(low + step * i).toFixed(2)} to ${+(low + step * (i + 1)).toFixed(2)}`, value: 0 }));
    for (const value of values) bins[Math.min(count - 1, Math.floor((value - low) / step))].value += 1;
    return { ...chart, kind: "bar", rows: bins, columns: ["Range", "Values"] };
  }

  //: **A pie: one whole, cut into its shares** (L-world-class-179, the owner's
  //: "pie charts for the dashboard"). The largest five rows and the rest as
  //: "Other", since a seventh slice is a sliver nobody can name; each slice is
  //: the row's own colour when it has one (a category's dot, `row.colour`)
  //: and the accent otherwise, so both themes hold. The legend beside it names
  //: each share, and the marks are `.ask-chart-pt` groups like a bar's, so the
  //: tooltip, the arrow keys and `onPick` work unchanged.
  const ASK_PIE_SLICES = 6;
  function askChartPieRows(rows) {
    const sorted = [...rows].filter((row) => row.value > 0).sort((a, b) => b.value - a.value);
    if (sorted.length <= ASK_PIE_SLICES) return sorted;
    const rest = sorted.slice(ASK_PIE_SLICES - 1);
    return [...sorted.slice(0, ASK_PIE_SLICES - 1), { label: "Other", value: rest.reduce((sum, row) => sum + row.value, 0), other: true }];
  }

  function askChartPieSvg(chart, width) {
    //: Filtered here too, so a caller that skips `askChartPieRows` cannot
    //: draw a zero or negative slice (review 5907752577).
    const rows = chart.rows.filter((row) => row.value > 0);
    const whole = rows.reduce((sum, row) => sum + row.value, 0) || 1;
    //: The legend keeps 130 units for "Category 20%": a narrow card takes the
    //: room from the pie, never from the names (measured: a 322-unit card cut
    //: three of six names at a full-height pie).
    const r = Math.max(48, Math.min(ASK_CHART_H / 2 - 14, (width - 14 - 24 - 130) / 2));
    const cx = r + 14;
    const cy = ASK_CHART_H / 2;
    const svg = askChartSvgEl("svg", { viewBox: `0 0 ${width} ${ASK_CHART_H}`, class: "ask-chart-svg ask-chart-pie", role: chart.interactive ? "group" : "img" });
    svg.setAttribute("aria-label", `${chart.title}, as a pie chart; the table below has the numbers`);
    const legendX = cx + r + 24;
    const room = width - legendX - 8;
    const step = Math.min(28, (ASK_CHART_H - 24) / Math.max(1, rows.length));
    let angle = -Math.PI / 2;
    rows.forEach((row, i) => {
      const share = row.value / whole;
      const pct = Math.round(share * 100);
      const end = angle + share * Math.PI * 2;
      const at = (a) => `${(cx + r * Math.cos(a)).toFixed(2)},${(cy + r * Math.sin(a)).toFixed(2)}`;
      //: One row is the whole circle: an arc from a point to itself draws nothing.
      const mark = rows.length === 1
        ? askChartSvgEl("circle", { cx, cy, r, class: "ask-chart-slice" })
        : askChartSvgEl("path", { d: `M${cx},${cy} L${at(angle)} A${r},${r} 0 ${share > 0.5 ? 1 : 0} 1 ${at(end)} Z`, class: "ask-chart-slice" });
      if (row.colour) mark.style.fill = row.colour;
      else if (row.other) mark.classList.add("is-other");
      else mark.style.fillOpacity = String(Math.max(0.35, 1 - i * 0.13));
      angle = end;
      const y = 12 + step * i + step / 2;
      const swatch = askChartSvgEl("rect", { x: legendX, y: y - 6, width: 12, height: 12, rx: 3, class: mark.getAttribute("class") });
      swatch.style.cssText = mark.style.cssText;
      const text = askChartSvgEl("text", { x: legendX + 18, y: y + 4, class: "ask-chart-axis ask-chart-legend" });
      text.textContent = askChartFit(`${row.label} ${pct}%`, room - 18);
      const label = `${askChartTipText(chart, row)}, ${pct}%`;
      //: A category with an icon wears it here as everywhere (DESIGN.md "A category's mark", L-general-4100). The
      //: swatch stays under it, hidden by the sheet: a saved picture has no icon font and shows the swatch.
      const marks = [swatch];
      if (chart.by === "category" && !row.other && categoryMeta.get(row.label)?.icon) {
        swatch.classList.add("is-iconed");
        const box = askChartSvgEl("foreignObject", { x: legendX - 1, y: y - 7, width: 14, height: 14 });
        box.append(categoryMark(row.label, "ask-chart-mark"));
        marks.push(box);
      }
      if (!chart.interactive) {
        const tip = askChartSvgEl("title");
        tip.textContent = label;
        mark.appendChild(tip);
        svg.append(mark, ...marks, text);
        return;
      }
      const group = askChartSvgEl("g", { class: "ask-chart-pt", tabindex: i === 0 ? 0 : -1, role: chart.onPick ? "button" : "img", "aria-label": label, "data-i": i });
      group.append(mark, ...marks, text);
      svg.appendChild(group);
    });
    return svg;
  }

  //: `shown` is the width in pixels it will be drawn at, when known (the 320-unit floor can be wider).
  function askChartSvg(chart, width = ASK_CHART_W, shown = width) {
    if (chart.kind === "pie") return askChartPieSvg(chart, width);
    const rows = chart.rows;
    const { ticks, said } = askChartAxis(chart);
    const [base, top] = [ticks[0], ticks[ticks.length - 1] || 1];
    const { top: pt, right: pr, bottom: pb, left: pl } = ASK_CHART_PAD;
    const plotW = width - pl - pr;
    const plotH = ASK_CHART_H - pt - pb;
    const y = (value) => pt + plotH - ((value - base) / (top - base)) * plotH;
    const svg = askChartSvgEl("svg", { viewBox: `0 0 ${width} ${ASK_CHART_H}`, class: "ask-chart-svg", role: chart.interactive ? "group" : "img" });
    svg.setAttribute("aria-label", `${chart.title}, as a ${chart.kind} chart${chart.plain ? "" : `; the ${chart.bare ? "list" : "table"} below has the numbers`}`);
    for (const tick of ticks) {
      svg.appendChild(askChartSvgEl("line", { x1: pl, x2: width - pr, y1: y(tick), y2: y(tick), class: "ask-chart-grid" }));
      const text = askChartSvgEl("text", { x: pl - 6, y: y(tick) + 4, "text-anchor": "end", class: "ask-chart-axis" });
      text.textContent = said(tick);
      svg.appendChild(text);
    }
    const slot = plotW / Math.max(1, rows.length);
    //: Every label when they fit, else every nth: a label per day of a month
    //: is thirty words on top of each other. A bar of a name needs less room
    //: than a date, as `askChartFit` cuts it to its slot: skipping every other
    //: one left bars with no name (the owner, 2026-11-12).
    const isBar = chart.kind === "bar";
    const named = isBar && !["day", "week", "month"].includes(chart.by);
    const every = Math.max(1, Math.ceil(rows.length / Math.floor(plotW / (named ? 36 : 54))));
    const barW = Math.max(2, Math.min(48, slot * 0.7));
    //: A scatter puts each mark at its label's number (the x), the others in equal slots.
    //: So does a kept number's line, at its day: two readings a day apart and two a month apart are not one gap.
    const dated = Boolean(chart.floor && chart.by === "day" && rows[0].label !== rows[rows.length - 1].label);
    const placed = chart.kind === "scatter" || dated;
    const xs = rows.map((row, i) => (dated ? Date.parse(row.label) / 864e5 : placed && Number.isFinite(Number(row.label)) ? Number(row.label) : i));
    const [xLow, xHigh] = placed ? [Math.min(...xs), Math.max(...xs)] : [0, Math.max(1, rows.length - 1)];
    const xAt = (i) => (placed ? pl + 8 + ((xs[i] - xLow) / (xHigh - xLow || 1)) * (plotW - 16) : pl + slot * i + slot / 2);
    if (chart.kind === "line" || chart.kind === "area") {
      const points = rows.map((row, i) => `${xAt(i).toFixed(1)},${y(row.value).toFixed(1)}`).join(" ");
      if (chart.kind === "area") svg.appendChild(askChartSvgEl("polygon", { points: `${xAt(0).toFixed(1)},${pt + plotH} ${points} ${xAt(rows.length - 1).toFixed(1)},${pt + plotH}`, class: "ask-chart-area" }));
      svg.appendChild(askChartSvgEl("polyline", { points, class: "ask-chart-line" }));
      //: A blood pressure's lower number: the same line, quieter.
      const second = rows.map((row, i) => (Number.isFinite(row.value2) ? `${xAt(i).toFixed(1)},${y(row.value2).toFixed(1)}` : "")).filter(Boolean);
      if (second.length > 1) svg.appendChild(askChartSvgEl("polyline", { points: second.join(" "), class: "ask-chart-line", "stroke-opacity": 0.5 }));
    }
    let labelled = -Infinity;
    rows.forEach((row, i) => {
      const cx = xAt(i);
      const last = i === rows.length - 1;
      //: The last day is set back from the edge, so the one before it needs half a label more.
      const room = !dated || last || (cx - labelled >= 60 && xAt(rows.length - 1) - cx >= 80);
      if ((dated || i % every === 0) && room && (chart.kind !== "scatter" || i === 0 || last)) {
        labelled = cx;
        //: 20 below the floor, so a name reaching back under the axis clears
        //: the "0" tick's 12px line box (statistics row 3, 320 and 390).
        const text = askChartSvgEl("text", { x: cx, y: ASK_CHART_H - pb + 20, "text-anchor": "middle", class: "ask-chart-axis" });
        if (dated && last) text.setAttribute("text-anchor", "end");
        text.textContent = askChartFit(askChartLabel(chart, row.label), placed ? 80 : slot * every - 6);
        svg.appendChild(text);
      }
      const mark = isBar
        ? askChartSvgEl("rect", { x: cx - barW / 2, y: y(row.value), width: barW, height: Math.max(0, pt + plotH - y(row.value)), rx: 3, class: "ask-chart-bar" })
        : askChartSvgEl("circle", { cx, cy: y(row.value), r: rows.length > 40 ? 1.5 : 3, class: "ask-chart-dot" });
      const under = Number.isFinite(row.value2) && !isBar ? [askChartSvgEl("circle", { cx, cy: y(row.value2), r: rows.length > 40 ? 1.5 : 3, class: "ask-chart-dot", "fill-opacity": 0.6 })] : [];
      if (!chart.interactive) {
        const tip = askChartSvgEl("title");
        tip.textContent = `${row.label}: ${row.value}`;
        mark.appendChild(tip);
        svg.appendChild(mark);
        return;
      }
      //: One group per mark: a transparent hit area the whole height of its slot
      //: (a 3-unit dot is not a target), the mark, and the roving tab stop.
      const group = askChartSvgEl("g", {
        class: "ask-chart-pt",
        tabindex: i === 0 ? 0 : -1,
        role: chart.onPick ? "button" : "img",
        "aria-label": askChartTipText(chart, row),
        "data-i": i,
      });
      //: On a touch screen the hit area is at least 44 px wide and overlaps its neighbours;
      //: `askChartWire` hands a press to the nearest mark.
      const hit = Math.max(slot, askChartCoarse() ? (44 * width) / shown : 0);
      group.append(askChartSvgEl("rect", { x: cx - hit / 2, y: pt, width: hit, height: plotH, class: "ask-chart-hit" }), ...under, mark);
      svg.appendChild(group);
    });
    return svg;
  }

  function askChartTable(chart) {
    const wrap = document.createElement("details");
    wrap.className = "ask-chart-numbers";
    wrap.open = chart.kind === "table";
    //: The answer folds' own disclosure (`.fold-summary`): a bare summary took the boxed
    //: control look and read as a heavy filled bar under a chart in Chat (L-chat-467).
    const summary = document.createElement("summary");
    summary.className = "fold-summary";
    setLabel(summary, `ph:table The numbers (${chart.rows.length})`);
    const table = document.createElement("table");
    table.className = "ask-chart-table";
    const head = table.createTHead().insertRow();
    //: `columns` names a chart that is not notes counted (the Statistics
    //: page's Most used: a feature and its uses).
    for (const name of chart.columns || [{ category: "Category", tag: "Tag" }[chart.by] || "When", "Notes"]) {
      const th = document.createElement("th");
      th.scope = "col";
      th.textContent = name;
      head.appendChild(th);
    }
    const body = table.createTBody();
    for (const row of chart.rows) {
      const tr = body.insertRow();
      tr.insertCell().textContent = askChartWhen(row.label);
      tr.insertCell().textContent = row.text || String(row.value);
    }
    //: A total for counts only (a custom `columns` chart is not notes counted), and for more than one row.
    if (!chart.columns && chart.rows.length > 1) {
      const sum = chart.rows.reduce((n, row) => n + (Number(row.value) || 0), 0);
      const foot = table.createTFoot().insertRow();
      foot.insertCell().textContent = "Total";
      foot.insertCell().textContent = String(+sum.toFixed(2));
    }
    //: Capped: a daily chart of a year is 365 rows, which scroll inside the answer instead of lengthening it.
    const scroll = document.createElement("div");
    scroll.className = "ask-chart-scroll";
    scroll.tabIndex = 0;
    scroll.setAttribute("role", "region");
    scroll.setAttribute("aria-label", "The numbers behind the chart");
    scroll.appendChild(table);
    wrap.append(summary, scroll);
    return wrap;
  }

  //: "2026-12-14" reads "14 Dec 2026" and "2026-12" "Dec 2026"; any other label stays as it came.
  function askChartWhen(label) {
    const found = /^(\d{4})-(\d{2})(?:-(\d{2}))?$/.exec(String(label));
    if (!found) return label;
    const at = new Date(Date.UTC(+found[1], +found[2] - 1, +(found[3] || 1)));
    return at.toLocaleDateString(undefined, { timeZone: "UTC", day: found[3] ? "numeric" : undefined, month: "short", year: "numeric" });
  }

  //: The SVG as a standalone file: the resolved colours written onto each mark.
  function askChartSvgText(svg) {
    const clone = askChartInline(svg);
    const wide = svg.viewBox.baseVal.width || ASK_CHART_W;
    clone.setAttribute("width", wide);
    clone.setAttribute("height", ASK_CHART_H);
    return new XMLSerializer().serializeToString(clone);
  }

  function askChartInline(svg) {
    const clone = svg.cloneNode(true);
    const live = [svg, ...svg.querySelectorAll("*")];
    const copies = [clone, ...clone.querySelectorAll("*")];
    live.forEach((el, i) => {
      const style = getComputedStyle(el);
      for (const prop of ["fill", "stroke", "stroke-width", "font-size", "font-family", "opacity"]) {
        copies[i].setAttribute(prop, style.getPropertyValue(prop));
      }
    });
    clone.querySelectorAll("foreignObject").forEach((node) => node.remove());
    clone.setAttribute("xmlns", SVG_NS);
    return clone;
  }

  //: The chart as a PNG: the SVG with its resolved colours written onto each
  //: mark (a file has no stylesheet), on the card's own flat background.
  function askChartPng(svg, title) {
    const name = `${title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "chart"}.png`;
    return askChartSave(askChartInline(svg), svg.viewBox.baseVal.width || ASK_CHART_W, ASK_CHART_H, name);
  }

  //: A drawing with its colours on it, as a PNG at twice its size.
  async function askChartSave(clone, wide, tall, name) {
    clone.setAttribute("width", wide * 2);
    clone.setAttribute("height", tall * 2);
    const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(clone)], { type: "image/svg+xml;charset=utf-8" }));
    try {
      const img = new Image();
      await new Promise((resolve, reject) => {
        img.onload = resolve;
        img.onerror = () => reject(new Error("Couldn't draw the chart."));
        img.src = url;
      });
      const canvas = document.createElement("canvas");
      canvas.width = wide * 2;
      canvas.height = tall * 2;
      const ctx = canvas.getContext("2d");
      //: A flat card colour per theme, as the graph's PNG does: the page's own
      //: background is a gradient and a translucent card, neither a fill.
      ctx.fillStyle = document.documentElement.dataset.theme === "dark" ? "rgb(27, 30, 38)" : "rgb(255, 255, 255)";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      const blob = await new Promise((resolve, reject) =>
        canvas.toBlob((made) => (made ? resolve(made) : reject(new Error("Couldn't save the chart."))), "image/png")
      );
      await saveFile(name, blob);
    } finally {
      URL.revokeObjectURL(url);
    }
  }

  //: **A row of full-size buttons under a chart whose marks open something**
  //: (audit 1031 Z5): on a phone the twelve marks of the growth chart were 21 px
  //: wide each, under the 24 px of WCAG 2.5.8. Below 600 px the chips take the
  //: press (`--target-min` tall) and the marks only draw; wider, the chips are
  //: not shown. Both name the period and the value the same way.
  function askChartChips(chart) {
    const row = document.createElement("div");
    row.className = "ask-chart-chips";
    chart.rows.forEach((item, i) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "ghost small ask-chart-chip";
      chip.textContent = `${askChartLabel(chart, item.label)}: ${item.value.toLocaleString()}`;
      chip.setAttribute("aria-label", askChartTipText(chart, item));
      chip.addEventListener("click", () => chart.onPick(item, i));
      row.appendChild(chip);
    });
    return row;
  }

  //: On a page of charts the same buttons wait behind one: thirty days of them each was a phone's whole screen.
  function askChartEach(chart) {
    const each = document.createElement("details");
    each.className = "ask-chart-each";
    const summary = document.createElement("summary");
    summary.textContent = "Show each";
    each.append(summary, askChartChips(chart));
    return each;
  }

  //: Draws the chart for `question` into `host`, or leaves it hidden when the
  //: question is not a count. `isCurrent` says whether this question is still
  //: the one on screen, so a slow answer never draws over a newer one.
  async function renderAskChart(question, host, isCurrent = () => true) {
    const answer = await apiJson("/charts/question", {
      method: "POST",
      body: JSON.stringify({ question }),
      readOnly: true,
      silent: true,
      //: Nobody pressed anything for the chart: a failure is the console's
      //: (`backgroundWriteFailed`), and the answer above it stands alone.
    }).catch(backgroundWriteFailed);
    if (!isCurrent()) return;
    drawAskChart(host, answer?.chart && { ...answer.chart, statsDoor: true });
  }

  //: The drawing alone, from a chart object: the Ask box's fetched one above,
  //: and a Chat answer's bar of counts (CHAT_PLAN decision 59, step 2: a
  //: `chart` stream event from `realise.chart`, drawn by chat-attach.js).
  function drawAskChart(host, chart) {
    if (!chart || !chart.rows || !chart.rows.length) {
      host.replaceChildren();
      host.classList.add("hidden");
      return;
    }
    //: Every chart shows a mark's value under the pointer and the keyboard,
    //: not only the Statistics page's (the owner, 2026-11-12: "I cant
    //: interact with or see the values"); only `onPick` makes a mark a button.
    chart = { ...chart, interactive: true };
    if (chart.kind === "histogram") chart = askChartBinned(chart);
    if (chart.kind === "pie") chart.rows = askChartPieRows(chart.rows);
    const head = document.createElement("div");
    head.className = "ask-chart-head";
    const title = document.createElement("strong");
    title.className = "ask-chart-title";
    title.textContent = chart.title;
    const total = document.createElement("span");
    total.className = "muted text-sm";
    const source = chart.source || "from your notes";
    if (chart.total != null) total.textContent = `${chart.total.toLocaleString()} in all, ${source}`;
    else total.textContent = source[0].toUpperCase() + source.slice(1);
    const svg = chart.kind === "table" ? null : askChartSvg(chart);
    const asPicture = () => askChartPng(host.querySelector(".ask-chart-svg"), chart.title).catch((error) => toast(error.message, true));
    //: One save is a button; a chart block's three are one menu, so its head stays one line (the owner, 2026-12-23).
    const save = chart.saves
      ? labelledMenu("ph:download-simple Save as", [...(svg ? [{ label: "ph:image PNG picture", run: asPicture }] : []), ...chart.saves(Boolean(svg))], "Save this chart as a file")
      : smallButton("ph:download-simple Save as PNG", "Save this chart as a picture", asPicture);
    save.classList.add("quiet");
    //: A chart of the notebook's own counts opens the page that holds them all (the owner, 2026-12-13:
    //: "can I see more statistics? can there be a button for it?"); never on Statistics itself.
    //: A number the person keeps opens its own sheet: every reading, and a box to add today's.
    const door = chart.series ? [smallButton("ph:hash All readings", `Open every reading of ${chart.title}`, () => ensureModule("inbox").then(() => openKeptNumbers(chart.series)))] : chart.statsDoor ? [smallButton("ph:chart-bar Statistics", "Open Statistics: every count of your notebook", () => openStatistics())] : [];
    door.forEach((button) => button.classList.add("quiet", "ask-chart-stats"));
    //: `bare`: the sheet it is drawn in has the title over it and the readings under it. `plain`: one of many on
    //: the Statistics page, which says its days once and saves itself whole.
    head.append(...(chart.bare ? [] : [title]), ...(chart.plain ? [] : [total, ...door, ...(svg ? [save] : [])]));
    host.replaceChildren(head, ...(svg ? [svg] : []), ...(chart.onPick ? [chart.plain ? askChartEach(chart) : askChartChips(chart)] : []), ...(chart.bare || chart.plain ? [] : [askChartTable(chart)]));
    host.classList.remove("hidden");
    if (!svg) return;
    if (chart.interactive) askChartWire(host, chart);
    else askChartFollow(host, chart);
  }

  const askChartMid = (group) => {
    const box = group.lastElementChild.getBoundingClientRect();
    return box.left + box.width / 2;
  };

  //: Every chart (`chart.interactive`, set by `drawAskChart`): a tooltip with the
  //: period and exact value under the pointer or the keyboard's focus, arrow
  //: keys between marks, a click or Enter handing the row to `chart.onPick`,
  //: and a redraw at the card's width as it resizes.
  function askChartWire(host, chart) {
    const tip = document.createElement("div");
    tip.className = "ask-chart-tip hidden";
    tip.setAttribute("aria-hidden", "true");
    host.appendChild(tip);
    const show = (group) => {
      tip.textContent = group.getAttribute("aria-label");
      tip.classList.remove("hidden");
      const at = group.getBoundingClientRect();
      const box = host.getBoundingClientRect();
      const half = tip.offsetWidth / 2;
      const mid = at.left + at.width / 2 - box.left;
      tip.style.left = `${Math.max(half, Math.min(box.width - half, mid))}px`;
      tip.style.top = `${at.top - box.top + at.height * 0.25}px`;
    };
    const hide = () => tip.classList.add("hidden");
    //: Hit areas overlap on a touch screen, so a pointer goes to the mark nearest it, not the topmost.
    const groupOf = (event) => {
      const hit = event.target.closest?.(".ask-chart-pt");
      //: A dated line's marks crowd where the readings did, so it too.
      if (!hit || !(askChartCoarse() || chart.floor) || !(event.clientX >= 0)) return hit;
      const away = (group) => Math.abs(event.clientX - askChartMid(group));
      return [...host.querySelectorAll(".ask-chart-pt")].reduce((near, group) => (away(group) < away(near) ? group : near), hit);
    };
    const pick = (group) => chart.onPick?.(chart.rows[Number(group.dataset.i)], Number(group.dataset.i));
    host.addEventListener("pointerover", (event) => {
      const group = groupOf(event);
      if (group) show(group);
    });
    host.addEventListener("pointerout", (event) => {
      if (groupOf(event)) hide();
    });
    host.addEventListener("focusin", (event) => {
      const group = groupOf(event);
      if (group) show(group);
    });
    host.addEventListener("focusout", hide);
    host.addEventListener("click", (event) => {
      const group = groupOf(event);
      if (group) pick(group);
    });
    host.addEventListener("keydown", (event) => {
      const group = groupOf(event);
      if (!group) return;
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        pick(group);
        return;
      }
      const from = Number(group.dataset.i);
      const to = askChartStep(from, event.key, chart.rows.length);
      if (to === from && !["Home", "End"].includes(event.key)) return;
      event.preventDefault();
      const marks = [...host.querySelectorAll(".ask-chart-pt")];
      marks.forEach((mark, i) => mark.setAttribute("tabindex", i === to ? "0" : "-1"));
      marks[to].focus();
    });
    askChartFollow(host, chart, hide);
  }

  //: **Every chart is drawn at its card's width** (UX4: a 640-unit picture in a
  //: 306 px card scaled the axis text to 4.9 px). The picture is redrawn when
  //: the card's width moves by 8 px or more; `onRedraw` is the tooltip's reset.
  function askChartFollow(host, chart, onRedraw = () => {}) {
    host._chartObserver?.disconnect();
    let drawn = ASK_CHART_W;
    //: A job on the shared observer (`observeSize`, prefs.js): the svg's width is read with every other job's reads, before
    //: any of them writes (the owner's log: `ask-chart.js ResizeObserverCallback 20ms` twice a frame, the read behind a write).
    const job = {
      read: () => {
        //: Fires once while the host is still detached (it is built before it is
        //: placed): not a reason to stop watching.
        if (!host.isConnected) return null;
        const old = host.querySelector(".ask-chart-svg");
        const measured = old ? old.getBoundingClientRect().width : 0;
        if (!measured) return null;
        const width = askChartWidth(measured);
        return Math.abs(width - drawn) < 8 ? null : { old, measured, width };
      },
      write: (seen) => {
        if (!seen || !seen.old.isConnected) return;
        const { old, measured, width } = seen;
        drawn = width;
        const keep = old.contains(document.activeElement) ? document.activeElement.dataset.i : null;
        const next = askChartSvg(chart, width, measured);
        old.replaceWith(next);
        onRedraw();
        if (keep != null) next.querySelector(`.ask-chart-pt[data-i="${keep}"]`)?.focus();
      },
    };
    host._chartObserver = { disconnect: () => observeSize.stop(host, job) };
    observeSize(host, job);
  }

  //: **The chart maker** (L171, L254): paste values (CSV or two columns), get a bar
  //: or line chart, export it as SVG, PNG or CSV, and save it to a note as a fenced
  //: chart block that every note view draws. One object on `drawAskChart`, so the
  //: shared scope gains no name (tests/test_global_scope_ratchet.py).
  //:
  //: The block is plain text: `title:` and `kind:` lines, then a label and a number a
  //: line, split on a comma, tab or semicolon (or the last run of spaces).
  const chartMaker = {
    parse(text) {
      const chart = { title: "Chart", kind: "bar", rows: [] };
      for (const raw of String(text || "").split(/\r?\n/)) {
        const line = raw.trim();
        if (!line) continue;
        const head = line.match(/^(title|kind)\s*:\s*(.+)$/i);
        if (head) {
          if (head[1].toLowerCase() === "title") chart.title = head[2].trim().slice(0, 80);
          else chart.kind = (head[2].trim().toLowerCase().match(/^(line|area|pie|scatter|histogram|table)/) || ["", "bar"])[1];
          continue;
        }
        const cells = line.split(/[,;\t]/).length > 1 ? line.split(/[,;\t]/) : line.split(/\s+(?=\S+$)/);
        const value = Number(String(cells[cells.length - 1]).trim().replace(/^\$/, "").replace(/,/g, ""));
        const label = cells.slice(0, -1).join(", ").trim();
        //: A header row ("Day, Hours") has no number in its last cell: skipped, not an error.
        if (!label || !Number.isFinite(value) || value < 0) continue;
        chart.rows.push({ label: label.slice(0, 60), value });
      }
      chart.rows = chart.rows.slice(0, 60);
      return chart;
    },
    csv(chart) {
      const cell = (text) => (/[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text);
      return ["Label,Value", ...chart.rows.map((row) => `${cell(row.label)},${row.value}`)].join("\n") + "\n";
    },
    fence(chart) {
      return ["```chart", `title: ${chart.title}`, `kind: ${chart.kind}`, ...chart.rows.map((row) => `${row.label}, ${row.value}`), "```"].join("\n");
    },
    //: The finished card for a block's text: the chart, the numbers, and the three exports.
    render(host, text) {
      const chart = chartMaker.parse(text);
      if (!chart.rows.length) return false;
      host.className = "ask-chart chart-block";
      const name = chart.title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "chart";
      const keep = (kind, words, type) => saveFile(`${name}.${kind}`, new Blob([words], { type })).catch((error) => toast(error.message, true));
      const asDrawing = { label: "ph:file-svg SVG drawing", run: () => keep("svg", askChartSvgText(host.querySelector(".ask-chart-svg")), "image/svg+xml") };
      const asNumbers = { label: "ph:table CSV numbers", run: () => keep("csv", chartMaker.csv(chart), "text/csv") };
      drawAskChart(host, { ...chart, source: "from a chart block", unit: ["", ""], saves: (drawn) => [...(drawn ? [asDrawing] : []), asNumbers] });
      return true;
    },
    //: The maker: a sheet with the values, the kinds, the live chart, and Add to note (`onInsert(block)`) when it was
    //: opened from a note's editor. Wide, the values stand beside the chart; the act stays in view under both.
    open({ onInsert = null, text = "" } = {}) {
      openSheet({
        label: "Chart maker",
        name: "chart-maker",
        build: (card, close) => {
          card.classList.add("chart-maker-card");
          const help = document.createElement("p");
          help.className = "muted text-sm";
          help.textContent = "Paste values, one label and number a line, or CSV.";
          const box = document.createElement("textarea");
          box.className = "chart-maker-box";
          box.rows = 6;
          box.value = text || "title: My chart\nMon, 3\nTue, 5\nWed, 4";
          box.setAttribute("aria-label", "Chart values");
          const kinds = document.createElement("div");
          kinds.className = "tabs-line popup-kinds chart-maker-kinds edge-fade scroll-row";
          kinds.setAttribute("role", "tablist");
          kinds.setAttribute("aria-label", "Chart kind");
          let kind = text ? chartMaker.parse(text).kind || "bar" : "bar";
          const preview = document.createElement("div");
          const draw = () => {
            const source = /^kind\s*:/im.test(box.value) ? box.value.replace(/^kind\s*:.*$/im, `kind: ${kind}`) : `kind: ${kind}\n${box.value}`;
            preview.replaceChildren();
            if (!chartMaker.render(preview, source)) {
              preview.className = "muted text-sm";
              preview.textContent = "Add a label and a number on each line to see the chart.";
            }
            return chartMaker.parse(source);
          };
          for (const [key, name] of [["bar", "Bar"], ["line", "Line"], ["area", "Area"], ["pie", "Pie"], ["scatter", "Scatter"], ["histogram", "Histogram"], ["table", "Table"]]) {
            const button = document.createElement("button");
            button.type = "button";
            button.textContent = name;
            button.setAttribute("role", "tab");
            const choose = (on) => {
              button.setAttribute("aria-selected", String(on));
              button.classList.toggle("active", on);
              button.tabIndex = on ? 0 : -1;
            };
            choose(key === kind);
            button.addEventListener("click", () => {
              kind = key;
              for (const other of kinds.children) other.choose(other === button);
              draw();
            });
            button.choose = choose;
            kinds.appendChild(button);
          }
          //: The arrows walk the kinds, as in every row of tabs.
          kinds.addEventListener("keydown", (event) => {
            const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
            const at = [...kinds.children].indexOf(event.target);
            if (!step || at < 0) return;
            event.preventDefault();
            const next = kinds.children[(at + step + kinds.children.length) % kinds.children.length];
            next.click();
            next.focus();
          });
          box.addEventListener("input", draw);
          const strip = document.createElement("div");
          strip.className = "scroll-row-host";
          strip.append(kinds);
          const side = document.createElement("div");
          side.className = "stack chart-maker-side";
          side.append(strip, preview);
          const body = document.createElement("div");
          body.className = "chart-maker-body";
          body.append(box, side);
          const actions = document.createElement("div");
          actions.className = "row right space-dialog-actions";
          const add = smallButton(onInsert ? (text ? "ph:check Save chart" : "ph:plus Add to note") : "ph:copy Copy chart block", onInsert ? "Put this chart in the note" : "Copy the chart block to paste into a note", async () => {
            const chart = draw();
            if (!chart.rows.length) return toast("Add at least one label and number first.", "info");
            if (onInsert) onInsert(chartMaker.fence(chart));
            else await navigator.clipboard?.writeText(chartMaker.fence(chart));
            close();
          }, false);
          actions.appendChild(add);
          card.append(help, body, actions);
          edgeFadeWire(kinds);
          draw();
          box.focus();
        },
      });
    },
  };
  //: A ```chart fence in a note view (L171): drawn in place of its code card; code when it holds no number.
chartMaker.swap = (block, text) => {
  const host = document.createElement("div");
  if (block.isConnected && chartMaker.render(host, text)) block.replaceWith(host);
};
drawAskChart.maker = chartMaker;
//: The Statistics page's picture is made of these (statistics-save.js).
Object.assign(drawAskChart, { inline: askChartInline, save: askChartSave });
//: A Chat answer's chart under its bubble, live and on reopen (L-chat-380): one recipe, no new global name.
drawAskChart.inChat = (holder, chart) => {
  const host = document.createElement("div");
  host.className = "ask-chart";
  holder.appendChild(host);
  drawAskChart(host, { ...chart, statsDoor: true });
};

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { askChartSvgEl, drawAskChart, renderAskChart });
})();
