// statistics-save.js: arranging the Statistics page and saving it (owner,
// 2026-12-22). Loaded from the page's menu when first used. Both files are
// made from the payload the page already holds: nothing is counted again.

(() => {
  const { el, number, change, date } = statsCard;
  const PICTURE_W = 960;

  const drawnSections = (page) => {
    const names = Object.fromEntries(page.keys.map(({ key, title }) => [key, title]));
    return statsCard.arranged([...page.data.sections, ...page.keys.filter(({ key }) => key === "usage")]).filter(({ key }) => names[key]);
  };

  // --- which sections, in what order -----------------------------------------

  function arrange(page) {
    openSheet({
      label: "Choose sections",
      name: "stats-sections",
      build: (card) => {
        const list = el("ul", "stats-choose");
        const kept = () => statsCard.view();
        const place = () => {
          const order = kept().order || [];
          const at = (key) => (order.includes(key) ? order.indexOf(key) : order.length);
          return [...page.keys].sort((a, b) => at(a.key) - at(b.key));
        };
        const save = (change) => {
          statsCard.keepView(change);
          statsCard.repaint();
        };
        const move = (key, step) => {
          const order = place().map((section) => section.key);
          const from = order.indexOf(key);
          [order[from], order[from + step]] = [order[from + step], order[from]];
          save({ order });
          draw();
          const again = [...list.querySelectorAll(`[data-key="${key}"] button`)];
          (again[step < 0 ? 0 : 1].disabled ? again.find((button) => !button.disabled) : again[step < 0 ? 0 : 1])?.focus();
        };
        const draw = () => {
          const rows = place();
          list.replaceChildren(...rows.map(({ key, title }, i) => {
            const row = el("li", "stats-choose-row");
            row.dataset.key = key;
            const label = el("label", "setting-check");
            const box = el("input");
            box.type = "checkbox";
            box.setAttribute("role", "switch");
            box.checked = !(kept().hidden || []).includes(key);
            box.addEventListener("change", () => save({ hidden: [...(kept().hidden || []).filter((one) => one !== key), ...(box.checked ? [] : [key])] }));
            label.append(box, el("span", "", title));
            const up = smallButton("ph:arrow-up", `Move ${title} up`, () => move(key, -1));
            const down = smallButton("ph:arrow-down", `Move ${title} down`, () => move(key, 1));
            up.disabled = i === 0;
            down.disabled = i === rows.length - 1;
            for (const button of [up, down]) button.classList.add("icon-only");
            row.append(label, up, down);
            return row;
          }));
        };
        draw();
        card.appendChild(list);
      },
    });
  }

  // --- a spreadsheet -----------------------------------------------------------

  //: A cell that starts as a formula would is text: a note's title is not to be run by a spreadsheet.
  const cell = (value) => {
    const text = String(value ?? "");
    const safe = typeof value === "string" && /^[=+\-@\t\r]/.test(text) ? `'${text}` : text;
    return /[",\n\r]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe;
  };

  function csvRows(page) {
    const { data } = page;
    const rows = [["Section", "Count", "For", "Number", "Before"]];
    const figures = (title, list) => list.forEach((figure) => rows.push([title, figure.label, "", figure.value, figure.before ?? ""]));
    rows.push(["Period", data.period.days, "", "", data.period.against || ""]);
    figures("Headline", data.headline);
    for (const section of drawnSections(page)) {
      if (section.key === "usage" && !section.figures) {
        data.usage.features.forEach((feature) => rows.push([section.title, "Uses", data.usage.labels?.[feature.name] || feature.name, feature.count, ""]));
        continue;
      }
      figures(section.title, section.figures || []);
      for (const chart of section.charts || []) {
        if (!chart.counts) {
          chart.rows.forEach((row) => rows.push([section.title, chart.title, row.label, row.value, ""]));
          continue;
        }
        chart.counts.forEach((count, i) => {
          const day = new Date(`${chart.from}T12:00:00Z`);
          day.setUTCDate(day.getUTCDate() + i);
          if (count) rows.push([section.title, chart.title, day.toISOString().slice(0, 10), count, ""]);
        });
      }
      for (const list of section.lists || []) {
        list.rows.forEach((row) => rows.push([section.title, list.title, row.title, row.value ?? row.side ?? "", row.before ?? ""]));
      }
    }
    return rows;
  }

  const fileName = (page, kind) => `Statistics ${page.data.period.from ? `${page.data.period.from} to` : "to"} ${page.data.period.to || page.data.as_of.slice(0, 10)}.${kind}`;

  const saveCsv = (page) => saveFile(fileName(page, "csv"), new Blob([`\ufeff${csvRows(page).map((row) => row.map(cell).join(",")).join("\r\n")}\r\n`], { type: "text/csv;charset=utf-8" }));

  // --- a picture ---------------------------------------------------------------

  //: The page as one drawing: its words as text, its charts drawn for the file (chart-picture.js). Nothing is cut: a long
  //: name takes a second line. Its title and its days go round it with the frame every saved picture has.
  function drawing(page) {
    const { widthOf, wrap } = saveFile.picture;
    const svg = askChartSvgEl("svg", { xmlns: "http://www.w3.org/2000/svg" });
    const ink = getComputedStyle(page.card).color;
    const quiet = getComputedStyle(page.card.querySelector(".muted")).color;
    const accent = getComputedStyle(page.card).getPropertyValue("--accent").trim();
    const font = getComputedStyle(page.card).fontFamily;
    let y = 0;
    const put = (text, x, size, { fill = ink, weight = 400, anchor = "start", at = y } = {}) => {
      const node = askChartSvgEl("text", { x, y: at, fill, "font-size": size, "font-weight": weight, "font-family": font, "text-anchor": anchor });
      node.textContent = text;
      svg.appendChild(node);
    };
    //: The lines of one row side by side; the row is as tall as its tallest.
    const across = (texts, xs, room, size, options) => {
      const wrapped = texts.map((text) => wrap(text || "", room, size, options?.weight));
      wrapped.forEach((lines, n) => lines.forEach((line, i) => put(line, xs[n], size, { ...options, at: y + i * (size + 3) })));
      y += Math.max(0, ...wrapped.map((lines) => lines.length - 1)) * (size + 3);
    };
    //: The counts as the page has them, a row each, two rows side by side.
    const figures = (list) => {
      const half = PICTURE_W / 2;
      const names = Math.max(0, ...list.map((figure) => widthOf(number(figure.value, figure.shown), 14))) + 14;
      if (list.length) y += 8;
      for (let i = 0; i < list.length; i += 2) {
        const some = list.slice(i, i + 2);
        y += 22;
        some.forEach((figure, n) => put(number(figure.value, figure.shown), n * half, 14, { weight: 600 }));
        across(some.map((figure) => [figure.label, change(figure)].filter(Boolean).join(", ")), [names, half + names], half - names - 16, 13);
      }
    };
    const says = (parts, size) => {
      if (!parts?.length) return;
      y += size + 12;
      across([parts.map((part) => part.text ?? part).join("")], [0], PICTURE_W * 0.8, size);
    };
    const head = (title) => {
      y += 32;
      put(title, 0, 14, { weight: 600 });
    };
    const bars = (title, rows, says = (row) => row.value.toLocaleString()) => {
      if (!rows.length) return;
      head(title);
      const top = Math.max(...rows.map((row) => row.value), 1);
      const names = Math.min(320, Math.max(...rows.map((row) => widthOf(row.label || row.title, 12)))) + 16;
      const said = Math.max(...rows.map((row) => widthOf(says(row), 12))) + 16;
      for (const row of rows) {
        y += 22;
        svg.appendChild(askChartSvgEl("rect", { x: names, y: y - 10, width: row.value && Math.max(2, (row.value / top) * (PICTURE_W - names - said)), height: 10, rx: 4, fill: accent }));
        put(says(row), PICTURE_W, 12, { anchor: "end", fill: quiet });
        across([row.label || row.title], [0], names - 12, 12);
      }
    };
    //: Two charts side by side, each drawn for half the page.
    const pair = (charts) => {
      const half = (PICTURE_W - 32) / 2;
      head("");
      charts.forEach((chart, n) => put(chart.title, n * (half + 32), 14, { weight: 600 }));
      y += 10;
      const tall = charts.map((chart, n) => {
        const made = drawAskChart.picture.drawing({ ...chart, plain: true }, { wide: half });
        for (const [name, value] of Object.entries({ x: n * (half + 32), y, width: made.width, height: made.height })) made.svg.setAttribute(name, value);
        svg.appendChild(made.svg);
        return made.height;
      });
      y += Math.max(...tall);
    };
    const heat = (title, block) => {
      head(title);
      y += 12;
      const grid = block.querySelector(".heatmap");
      const days = [...grid.querySelectorAll(".heat-cell")];
      const weeks = Math.ceil(days.length / 7);
      const size = Math.min(17, PICTURE_W / weeks);
      const square = (cell, x, top) => svg.appendChild(askChartSvgEl("rect", { x, y: top, width: size - 2, height: size - 2, rx: 2, fill: getComputedStyle(cell).backgroundColor, "fill-opacity": getComputedStyle(cell).opacity }));
      days.forEach((one, i) => one.dataset.i !== undefined && square(one, (weeks - 1 - Math.floor(i / 7)) * size, y + (i % 7) * size));
      y += 7 * size + 12;
      grid.querySelectorAll(".stats-heat-month").forEach((month, i) => month.textContent && put(month.textContent, (weeks - 1 - i) * size, 11, { fill: quiet }));
      //: What the shades mean, as the page says it: Less, the five, More.
      y += 22;
      let x = 0;
      for (const part of block.querySelector(".heat-legend").children) {
        if (part.classList.contains("heat-cell")) square(part, x, y - size + 4);
        else put(part.textContent, x, 11, { fill: quiet });
        x += part.classList.contains("heat-cell") ? size : widthOf(part.textContent, 11) + 8;
      }
    };
    const section = (title) => {
      y += y ? 44 : 16;
      put(title, 0, 17, { weight: 700 });
    };
    says(page.data.say, 18);
    figures(page.data.headline);
    for (const one of drawnSections(page)) {
      section(one.title);
      if (!one.figures) {
        const { labels = {}, features } = page.data.usage;
        bars("Most used", features.filter((feature) => labels[feature.name]).slice(0, 6).map((feature) => ({ label: labels[feature.name], value: feature.count })));
        continue;
      }
      const node = page.body.querySelector(`.stats-section[data-section="${one.key}"]`);
      says(one.say, 13);
      figures(one.figures);
      const plots = (one.charts || []).filter((chart) => !chart.counts && chart.kind !== "bars" && chart.rows.length);
      for (let i = 0; i < plots.length; i += 2) pair(plots.slice(i, i + 2));
      for (const chart of one.charts || []) {
        const block = chart.counts && [...node.querySelectorAll(".stats-block")].find((each) => each.querySelector(".heatmap") && each.querySelector("h4").textContent === chart.title);
        if (block) heat(chart.title, block);
        else if (chart.kind === "bars") bars(chart.title, chart.rows);
      }
      for (const list of one.lists || []) {
        if (list.moved) {
          bars(list.title, list.rows, (row) => `${row.value.toLocaleString()}, was ${row.before.toLocaleString()}`);
          continue;
        }
        head(list.title);
        for (const row of list.rows) {
          y += 21;
          const day = row.at ? date(row.at) : "";
          const side = [row.side, row.title ? day : ""].filter(Boolean).join(", ");
          put(side, PICTURE_W, 12, { anchor: "end", fill: quiet });
          across([row.title || day], [0], PICTURE_W - widthOf(side, 12) - 24, 12);
        }
      }
    }
    svg.setAttribute("viewBox", `0 0 ${PICTURE_W} ${Math.ceil(y + 8)}`);
    return svg;
  }

  async function savePicture(page) {
    if (page.back) page.back();
    try {
      if (!(await ensureModule("pictureFrame")) || !(await lazyScript("/js/chart-picture.js"))) throw new Error("The part that saves files could not be loaded. Try again.");
      const { frame, png } = saveFile.picture;
      const text = new XMLSerializer().serializeToString(drawing(page));
      await saveFile(fileName(page, "png"), await png(frame(text, { title: "Statistics", note: page.card.querySelector(".stats-days").textContent, pad: 28 })));
    } catch (error) {
      toast(error.message, true);
    }
  }

  statsCard.save = { arrange, saveCsv, savePicture };
})();
