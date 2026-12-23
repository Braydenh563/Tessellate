// chart-picture.js: a chart as a file (L-general-5521). The card on the page has its title, its total and its values in
// the page round the drawing, so the saved picture had none of them; and it was drawn as wide as the card, a phone's
// 320 units with every name cut. Here the chart is drawn again off the page, at a width its names fit, with the axis
// names, the values and the key drawn in it, and picture-frame.js puts the title and the ground round it. Lazy: loaded
// by ask-chart.js's `askChartSave` and statistics-save.js on the first save.
(() => {
  const WIDE = 720;
  const SLOT = 84; //: what one named bar gets, so a two-word name takes two lines and is never cut
  const [LEFT, RIGHT, NAMES_Y] = [40, 12, 196]; //: the plot's edges as ask-chart.js draws them
  const HEAD = 30; //: over the plot: the upright axis's name, and room for the highest value
  const LINE = 14;
  const PERIODS = { month: "Month", week: "Week", day: "Day", weekday: "Weekday", hour: "Hour" };
  const THINGS = { ...PERIODS, category: "Category", tag: "Tag" };

  const upper = (text) => (text ? text[0].toUpperCase() + text.slice(1) : "");

  //: The unit every reading ends in ("72.5 kg"), "" when they differ or have none.
  function unitOf(rows) {
    const ends = new Set(rows.map((row) => /^[\d.,:/\s-]+(\D{1,12})$/.exec(row.text || "")?.[1].trim() || ""));
    return ends.size === 1 ? [...ends][0] : "";
  }

  //: What the two axes measure. Named by the chart (a header row, a feature and its uses), else by what it counts.
  function axisNames(chart) {
    const [across, up] = chart.axes || chart.columns || [];
    const unit = unitOf(chart.rows);
    const counted = chart.axes ? "" : upper(chart.unit ? chart.unit[1] : "notes");
    return [across && across !== "When" ? across : THINGS[chart.by] || "", up ? (unit ? `${up} (${unit})` : up) : counted];
  }

  //: The drawing with its colours written on each mark, and nothing of the page's (its classes, tab stops and spoken
  //: labels): a file has no stylesheet. `fill-opacity` with them: a pie's slices are told apart by it.
  function inline(live) {
    const clone = live.cloneNode(true);
    const from = [live, ...live.querySelectorAll("*")];
    [clone, ...clone.querySelectorAll("*")].forEach((el, i) => {
      const style = getComputedStyle(from[i]);
      for (const name of ["class", "style", "tabindex", "role", "aria-label", "data-i"]) el.removeAttribute(name);
      for (const name of ["fill", "fill-opacity", "stroke", "stroke-width", "stroke-opacity", "opacity", "font-size", "font-weight", "font-family"]) el.setAttribute(name, style.getPropertyValue(name));
    });
    //: A category's icon is a font's glyph in page markup: a file shows the swatch under it.
    clone.querySelectorAll("foreignObject").forEach((node) => node.remove());
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    return clone;
  }

  const middle = (mark) => (mark.localName === "rect" ? Number(mark.getAttribute("x")) + Number(mark.getAttribute("width")) / 2 : Number(mark.getAttribute("cx")));
  const height = (mark) => Number(mark.getAttribute(mark.localName === "rect" ? "y" : "cy"));

  //: Each mark's value over it, when every one fits beside its neighbours: half of them would read as a choice.
  function values(chart, marks, wide, put) {
    const { widthOf } = saveFile.picture;
    const said = chart.rows.map((row) => row.text || row.value.toLocaleString());
    const room = Math.min(...marks.map((mark, i) => (i ? Math.abs(middle(mark) - middle(marks[i - 1])) : Infinity)));
    if (said.some((text) => widthOf(text, 12) + 6 > room)) return;
    marks.forEach((mark, i) => {
      const half = widthOf(said[i], 12) / 2;
      put(said[i], Math.max(LEFT + half, Math.min(wide - half - 1, middle(mark))), height(mark) - 8, { halo: true });
    });
  }

  //: The chart alone as one `<svg>` element, `{svg, width, height, top, key}`: `wide` fixes its width (one of a pair on the
  //: Statistics picture), else it is as wide as its names need.
  function drawing(chart, { wide = 0 } = {}) {
    const { widthOf, wrap, ground, inkFor } = saveFile.picture;
    const pie = chart.kind === "pie";
    const named = !pie && chart.kind !== "scatter" && !PERIODS[chart.by];
    const names = pie ? Math.max(...chart.rows.map((row) => widthOf(`${row.label} 100%`, 12))) + 270 : 0;
    const width = Math.ceil(wide || (pie ? Math.max(480, names) : Math.max(WIDE, named ? chart.rows.length * SLOT + LEFT + RIGHT : 0)));
    const host = Object.assign(document.createElement("div"), { className: "ask-chart", hidden: true });
    host.append(drawAskChart.draw({ ...chart, interactive: true, onPick: null }, width));
    document.body.append(host);
    const svg = inline(host.firstElementChild);
    host.remove();
    svg.querySelectorAll('rect[fill="rgba(0, 0, 0, 0)"], rect[fill="transparent"]').forEach((hit) => hit.remove());
    if (pie) return { svg, width, height: 220, top: 0, key: [] };

    const ink = inkFor(ground());
    const face = getComputedStyle(document.body).fontFamily;
    const put = (text, x, y, { anchor = "middle", weight = 400, halo = false } = {}) => {
      const node = askChartSvgEl("text", { x: +x.toFixed(1), y: +y.toFixed(1), "text-anchor": anchor, "font-size": 12, "font-weight": weight, "font-family": face, fill: ink });
      if (halo) for (const [name, value] of Object.entries({ stroke: ground(), "stroke-width": 3, "stroke-linejoin": "round", "paint-order": "stroke" })) node.setAttribute(name, value);
      node.textContent = text;
      svg.append(node);
    };
    const marks = [...svg.querySelectorAll(":scope > g")].map((group) => group.lastElementChild);
    values(chart, marks, width, put);
    let bottom = NAMES_Y;
    if (named) {
      svg.querySelectorAll(`:scope > text[y="${NAMES_Y}"]`).forEach((cut) => cut.remove());
      const room = (width - LEFT - RIGHT) / chart.rows.length - 8;
      chart.rows.forEach((row, i) => wrap(row.label, room, 12).forEach((line, n) => {
        put(line, middle(marks[i]), NAMES_Y + n * LINE);
        bottom = Math.max(bottom, NAMES_Y + n * LINE);
      }));
    }
    const [across, up] = axisNames(chart);
    if (up) put(up, 0, 14 - HEAD, { anchor: "start", weight: 600 });
    if (across) put(across, (LEFT + width - RIGHT) / 2, (bottom += 24), { weight: 600 });
    const tall = Math.ceil(bottom + 8 + HEAD);
    svg.setAttribute("viewBox", `0 ${-HEAD} ${width} ${tall}`);
    //: Two lines are one colour, the second paler: what tells them apart is said.
    const line = svg.querySelector("polyline")?.getAttribute("stroke") || ink;
    const key = chart.rows.some((row) => Number.isFinite(row.value2)) ? [{ text: "Higher number", colour: line }, { text: "Lower number", colour: line, opacity: 0.5 }] : [];
    return { svg, width, height: tall, top: -HEAD, key };
  }

  //: The whole picture: `{svg, width, height}`, its svg as text.
  function framed(chart) {
    const { svg, key } = drawing(chart);
    return saveFile.picture.frame(new XMLSerializer().serializeToString(svg), {
      title: chart.title || "",
      note: chart.total != null ? `${chart.total.toLocaleString()} in all` : "",
      legend: key,
    });
  }

  async function save(chart, kind = "png") {
    const { name, png, faced } = saveFile.picture;
    const made = framed(chart);
    const blob = kind === "svg" ? new Blob([await faced(made.svg)], { type: "image/svg+xml" }) : await png(made);
    await saveFile(name(chart.title, kind, "Chart"), blob);
  }

  drawAskChart.picture = { drawing, framed, inline, save };
})();
