// statistics-save.js: arranging the Statistics page and saving it (owner,
// 2026-12-22). Loaded from the page's menu when first used. Both files are
// made from the payload the page already holds: nothing is counted again.

(() => {
  const { el, number, change } = statsCard;
  const PICTURE_W = 720;
  const PICTURE_PAD = 28;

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

  const fileName = (page, kind) => `statistics-${page.data.period.from || "all"}-to-${page.data.period.to || page.data.as_of.slice(0, 10)}.${kind}`;

  const saveCsv = (page) => saveFile(fileName(page, "csv"), new Blob([`\ufeff${csvRows(page).map((row) => row.map(cell).join(",")).join("\r\n")}\r\n`], { type: "text/csv;charset=utf-8" }));

  // --- a picture ---------------------------------------------------------------

  //: The page as one drawing: its words as text, its charts as the page has drawn them.
  function drawing(page) {
    const svg = askChartSvgEl("svg", { xmlns: "http://www.w3.org/2000/svg" });
    const ink = getComputedStyle(page.card).color;
    const quiet = getComputedStyle(page.card.querySelector(".muted")).color;
    const accent = getComputedStyle(page.card).getPropertyValue("--accent").trim();
    const font = getComputedStyle(page.card).fontFamily;
    const wide = PICTURE_W - 2 * PICTURE_PAD;
    let y = PICTURE_PAD;
    const put = (text, x, size, { fill = ink, weight = 400, anchor = "start" } = {}) => {
      const node = askChartSvgEl("text", { x, y, fill, "font-size": size, "font-weight": weight, "font-family": font, "text-anchor": anchor });
      node.textContent = text;
      svg.appendChild(node);
    };
    const cut = (text, most) => (text.length > most ? `${text.slice(0, most - 1)}…` : text);
    const figures = (list) => {
      const across = 3;
      const slot = wide / across;
      for (let i = 0; i < list.length; i += across) {
        y += i ? 24 : 34;
        list.slice(i, i + across).forEach((figure, n) => put(number(figure.value, figure.shown), PICTURE_PAD + n * slot, 20, { weight: 600 }));
        for (const line of [(figure) => figure.label, change]) {
          y += 16;
          list.slice(i, i + across).forEach((figure, n) => put(cut(line(figure) || "", 42), PICTURE_PAD + n * slot, 11, { fill: quiet }));
        }
        y += 8;
      }
    };
    const bars = (title, rows, says = (row) => row.value.toLocaleString()) => {
      y += 26;
      put(title, PICTURE_PAD, 13, { weight: 600 });
      const top = Math.max(...rows.map((row) => row.value), 1);
      for (const row of rows) {
        y += 20;
        put(cut(row.label || row.title, 26), PICTURE_PAD, 12);
        svg.appendChild(askChartSvgEl("rect", { x: PICTURE_PAD + 180, y: y - 9, width: row.value && Math.max(2, (row.value / top) * (wide - 270)), height: 9, rx: 4, fill: accent }));
        put(says(row), PICTURE_W - PICTURE_PAD, 12, { anchor: "end", fill: quiet });
      }
    };
    //: Two charts side by side, as wide as half the page each.
    const pair = (row) => {
      const half = (wide - PICTURE_PAD) / 2;
      y += 28;
      row.forEach(([title], n) => put(title, PICTURE_PAD + n * (half + PICTURE_PAD), 13, { weight: 600 }));
      y += 6;
      const tall = row.map(([, live], n) => {
        const { width, height } = live.viewBox.baseVal;
        const inside = drawAskChart.inline(live);
        const scaled = (height * half) / width;
        for (const [name, value] of Object.entries({ x: PICTURE_PAD + n * (half + PICTURE_PAD), y, width: half, height: scaled })) inside.setAttribute(name, value);
        svg.appendChild(inside);
        return scaled;
      });
      y += Math.max(...tall);
    };
    const heat = (title, grid) => {
      y += 26;
      put(title, PICTURE_PAD, 13, { weight: 600 });
      y += 10;
      const days = [...grid.querySelectorAll(".heat-cell")];
      const weeks = Math.ceil(days.length / 7);
      const size = Math.min(14, wide / weeks);
      days.forEach((one, i) => {
        if (one.dataset.i === undefined) return;
        const across = weeks - 1 - Math.floor(i / 7);
        svg.appendChild(askChartSvgEl("rect", { x: PICTURE_PAD + across * size, y: y + (i % 7) * size, width: size - 2, height: size - 2, rx: 2, fill: getComputedStyle(one).backgroundColor }));
      });
      y += 7 * size;
    };
    y += 12;
    put("Statistics", PICTURE_PAD, 22, { weight: 700 });
    y += 20;
    put(page.card.querySelector(".stats-days").textContent, PICTURE_PAD, 12, { fill: quiet });
    figures(page.data.headline);
    for (const section of drawnSections(page)) {
      if (!section.figures) {
        const { labels = {}, features } = page.data.usage;
        const top = features.filter((feature) => labels[feature.name]).slice(0, 6).map((feature) => ({ label: labels[feature.name], value: feature.count }));
        y += 34;
        put(section.title, PICTURE_PAD, 16, { weight: 700 });
        bars("Most used", top);
        continue;
      }
      const node = page.body.querySelector(`.stats-section[data-section="${section.key}"]`);
      y += 34;
      put(section.title, PICTURE_PAD, 16, { weight: 700 });
      figures(section.figures);
      const drawn = [...(node?.querySelectorAll(".ask-chart-svg") || [])];
      const marks = (section.charts || []).filter((chart) => !chart.counts && chart.kind !== "bars" && drawn.length).map((chart) => [chart.title, drawn.shift()]);
      for (let i = 0; i < marks.length; i += 2) pair(marks.slice(i, i + 2).filter(([, live]) => live));
      for (const chart of section.charts || []) {
        if (chart.counts) heat(chart.title, node.querySelector(".heatmap"));
        else if (chart.kind === "bars") bars(chart.title, chart.rows);
      }
      for (const list of section.lists || []) {
        if (list.moved) {
          bars(list.title, list.rows, (row) => `${row.value.toLocaleString()}, was ${row.before.toLocaleString()}`);
          continue;
        }
        y += 26;
        put(list.title, PICTURE_PAD, 13, { weight: 600 });
        for (const row of list.rows) {
          y += 19;
          put(cut(row.title || "", 70), PICTURE_PAD, 12);
          put(row.side || "", PICTURE_W - PICTURE_PAD, 12, { anchor: "end", fill: quiet });
        }
      }
    }
    y += PICTURE_PAD;
    svg.setAttribute("viewBox", `0 0 ${PICTURE_W} ${Math.ceil(y)}`);
    return { svg, tall: Math.ceil(y) };
  }

  async function savePicture(page) {
    if (page.back) page.back();
    const { svg, tall } = drawing(page);
    try {
      await drawAskChart.save(svg, PICTURE_W, tall, fileName(page, "png"));
    } catch (error) {
      toast(error.message, true);
    }
  }

  Object.assign(window, { statsSave: { arrange, saveCsv, savePicture } });
})();
