// statistics.js: the Statistics page and the dashboard's This week card
// (owner, 2026-12-22: "improve and expand on the statistics page").
//
// Lazy (`LAZY_MODULES.statistics`, with ask-chart.js and utilities-lazy.css):
// reached through `openStatistics`'s stand-in or `ensureModule`. One period
// for the whole page, chosen in one place; every figure and every bar comes
// from `GET /statistics?period=` (ai/stats_page.py) with the question that
// lists exactly what it counted (`opens`, `GET /statistics/items`), so the
// number opened is the number shown. The ask box is statistics-ask.js; saving
// and arranging the page is statistics-save.js, loaded when first used. The
// one figure made here is what of the app was never opened, because the
// features the app offers are this page's own (`usageLabels`, usage-ledger.js).

(() => {
  const STATS_PERIODS = [
    ["week", "This week"],
    ["month", "This month"],
    ["year", "This year"],
    ["all", "All time"],
    ["range", "Choose dates"],
  ];
  const STATS_VIEW_KEY = "stats-view";
  const STATS_USAGE_TOP = 6;

  const statsCard = { close: null };
  let shown = null;

  const el = (tag, className = "", text = "") => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  };

  //: This page's own choices, on this device: the period last looked at, and
  //: which sections show in what order.
  const statsView = () => prefs.json(STATS_VIEW_KEY, {}) || {};
  const statsKeepView = (change) => prefs.setJSON(STATS_VIEW_KEY, { ...statsView(), ...change });

  // --- tiles and chips Settings draws with ---------------------------------

  function statsTile(value, label, go) {
    //: A tile that can open what it counts is a button; one that cannot stays a block.
    const tile = el(go ? "button" : "div", go ? "stats-tile is-link" : "stats-tile");
    if (go) {
      tile.type = "button";
      tile.title = `Open ${label}`;
      tile.addEventListener("click", () => statsGo(go));
    }
    //: A reading that is already words ("15.7 GB") is shown as it is.
    tile.append(
      el("strong", "stats-tile-value", typeof value === "string" ? value : Number(value || 0).toLocaleString()),
      el("span", "muted stats-tile-label", label),
    );
    return tile;
  }

  function statsTiles(pairs) {
    const grid = el("div", "stats-tiles");
    //: [value, "note", "notes", go]: the one form a count of 1 takes, and
    //: where a click on the tile goes (none: the tile only counts).
    for (const [value, one, many = one, go] of pairs) grid.appendChild(statsTile(value, value === 1 ? one : many, go));
    return grid;
  }

  //: A list a person scans (feature names): chips, the first twelve, the rest one press away.
  function statsChips(names, limit = 12, make = (name) => chip(name)) {
    const row = el("div", "stats-chips");
    const draw = (all) => {
      row.replaceChildren(...(all ? names : names.slice(0, limit)).map(make));
      if (names.length <= limit) return;
      const more = smallButton(all ? "Show fewer" : `Show all (${names.length})`, all ? "Show the first ones only" : "Show every one", () => {
        draw(!all);
        row.lastElementChild.focus();
      });
      more.setAttribute("aria-expanded", String(all));
      row.appendChild(more);
    };
    draw(false);
    return row;
  }

  // --- going where a thing is ----------------------------------------------

  //: Closes the card, or what it opens would be behind it, then opens the thing.
  async function statsGo(go) {
    statsCard.close?.({ stay: true });
    try {
      await go();
    } catch {
      toast(voiceLine("failed", "open that"), true, { action: ["Try again", () => statsGo(go)] });
    }
  }

  function statsOpenFeature(name) {
    return statsGo(async () => {
      if (name.startsWith("tab:")) return switchTab(name.slice(4));
      await lazyScript("/js/app-features.js");
      const command = paletteCommands().find((c) => usageFeatureName(c.label) === name);
      if (command) command.run();
    });
  }

  const statsPeek = (path) => async () => {
    await ensureModule("replyKit");
    return openCitationPeek.openAddress(`#/library/${path}`);
  };

  //: One counted thing that opens in its peek; the rest open by kind (things.js), and what is kept on a note opens that note.
  const STATS_OPENERS = {
    image: (row) => statsPeek(`image/${row.id}`)(),
    goal: (row) => statsPeek(`goal/${row.id}`)(),
    step: () => switchTab("notes").then(() => showNotesSection("goals")),
  };

  const statsOpenRow = (row) => statsGo(() => (STATS_OPENERS[row.kind] ? STATS_OPENERS[row.kind](row) : thingKind(row.kind) ? openThing(row.kind, row.id) : flashEntry(row.note)));

  // --- words ----------------------------------------------------------------

  function statsNumber(value, said) {
    return said || Number(value || 0).toLocaleString();
  }

  //: "up from 3", said beside the count so nobody compares two numbers by eye.
  function statsChange(figure) {
    if (figure.before == null || figure.standing) return "";
    if (figure.before === figure.value) return "the same";
    return `${figure.value > figure.before ? "up" : "down"} from ${statsNumber(figure.before, figure.shown_before)}`;
  }

  function statsDate(iso) {
    const day = new Date(iso.length > 10 ? iso : `${iso}T00:00:00`);
    const year = day.getFullYear() === new Date().getFullYear() ? undefined : "numeric";
    return day.toLocaleDateString(undefined, { day: "numeric", month: "short", year });
  }

  // --- figures, bars, charts -------------------------------------------------

  //: A sentence the page says (ai/stats_lead.py): words, and counted things that open what they counted.
  function statsSaid(parts, open, className = "stats-says") {
    const line = el("p", className);
    for (const part of parts) {
      if (typeof part === "string") {
        line.append(part);
        continue;
      }
      const button = el("button", "link-button", part.text);
      button.type = "button";
      button.addEventListener("click", () => open(part.opens));
      line.append(button);
    }
    return line;
  }

  //: One count in a row: the number, what it is of, and the change. It opens the list of what it counted; an average or
  //: a share counts no one list, and a nought has none, so neither is a button.
  function statsFigure(figure, open) {
    const opens = figure.value ? figure.opens : null;
    const row = opens ? el("button", "stats-figure") : el("div", "stats-figure");
    row.dataset.stat = figure.key;
    //: The spaces are what a screen reader says between them.
    row.append(el("strong", "", statsNumber(figure.value, figure.shown)), " ", el("span", "", figure.label), " ", el("span", "muted stats-change", statsChange(figure)));
    if (opens) {
      row.type = "button";
      row.addEventListener("click", () => open(opens));
    }
    return row;
  }

  function statsFigures(figures, open) {
    const rows = el("div", "stats-figures");
    rows.append(...figures.map((figure) => statsFigure(figure, open)));
    return rows;
  }

  //: Counts by name: the dashboard's category bars (`.cat-row`), each pressed for its things.
  //: `kind` "category": each row in its category's own colour and mark, as everywhere else.
  function statsBars(rows, open, says, kind = "") {
    const list = el("div", "cat-bars");
    const top = Math.max(...rows.map((row) => row.value), 1);
    for (const row of rows) {
      const line = el(row.opens ? "button" : "div", "cat-row stats-bar");
      if (row.opens) line.type = "button";
      const track = el("span", "cat-track");
      const fill = el("span", "cat-fill");
      fill.style.width = row.value ? `${Math.max(2, (row.value / top) * 100)}%` : "0";
      track.appendChild(fill);
      const name = el("span", "cat-name");
      if (kind === "category") {
        fill.style.setProperty("--cat-fill", categoryDotColour(row.label));
        name.append(categoryMark(row.label));
      }
      name.append(row.label);
      name.title = row.label;
      line.append(name, track, el("span", "cat-count", says(row)));
      if (row.opens) line.addEventListener("click", () => open(row.opens));
      list.appendChild(line);
    }
    return list;
  }

  function statsBlock(title, ...inside) {
    const block = el("div", "stats-block");
    block.append(el("h4", "", title), ...inside);
    return block;
  }

  const statsCount = (n, [one, many]) => `${n.toLocaleString()} ${n === 1 ? one : many}`;

  //: The categories' shares of the notes counted, as a ring in their own colours with the whole in the middle. Its key is
  //: the bars beside it: a row under the pointer or the focus lifts its slice. What has no row is the muted rest.
  function statsRing(chart, bars) {
    const rest = chart.whole - chart.rows.reduce((sum, row) => sum + row.value, 0);
    const slices = [...chart.rows, ...(rest > 0 ? [{ label: "Other", value: rest, other: true }] : [])];
    const ring = askChartSvgEl("svg", { viewBox: "0 0 100 100", class: "stats-ring", role: "img", "aria-label": `${chart.title}: each one's share of ${statsCount(chart.whole, chart.unit)}` });
    let from = 0;
    for (const [i, row] of slices.entries()) {
      const share = (row.value / chart.whole) * 100;
      //: A hair between neighbours, and never so much that a small slice goes.
      const drawn = slices.length > 1 ? Math.max(share - 1, share / 2) : 100;
      const slice = askChartSvgEl("circle", { cx: 50, cy: 50, r: 41, pathLength: 100, "stroke-dasharray": `${drawn} ${100 - drawn}`, "stroke-dashoffset": 25 - from, class: "stats-slice", "data-i": i });
      if (!row.other) slice.style.stroke = categoryDotColour(row.label);
      const tip = askChartSvgEl("title");
      tip.textContent = `${row.label}: ${statsCount(row.value, chart.unit)} (${Math.round(share)}%)`;
      slice.appendChild(tip);
      ring.appendChild(slice);
      from += share;
    }
    const whole = askChartSvgEl("text", { x: 50, y: 52, class: "stats-ring-whole" });
    whole.textContent = chart.whole.toLocaleString();
    const unit = askChartSvgEl("text", { x: 50, y: 63, class: "stats-ring-unit" });
    unit.textContent = chart.unit[chart.whole === 1 ? 0 : 1];
    ring.append(whole, unit);
    const lift = (event) => {
      const at = ["pointerleave", "focusout"].includes(event.type) ? -1 : [...bars.children].indexOf(event.target.closest(".stats-bar"));
      ring.classList.toggle("is-lifted", at >= 0);
      ring.querySelectorAll(".stats-slice").forEach((slice, i) => slice.classList.toggle("is-on", i === at));
    };
    for (const name of ["pointerover", "pointerleave", "focusin", "focusout"]) bars.addEventListener(name, lift);
    return ring;
  }

  function statsChart(chart, open) {
    if (chart.counts) return statsHeat(chart, open);
    if (chart.kind === "bars") {
      const bars = statsBars(chart.rows, open, (row) => row.value.toLocaleString(), chart.share ? "category" : "");
      const shares = chart.share && el("div", "stats-shares");
      if (shares) shares.append(statsRing(chart, bars), bars);
      const block = statsBlock(chart.title, shares || bars);
      if (chart.total > chart.rows.length) block.appendChild(smallButton(`Show all ${chart.total.toLocaleString()}`, `Every one of the ${chart.title.toLowerCase()}`, () => open(chart.opens)));
      return block;
    }
    const host = el("div", "ask-chart stats-chart");
    //: A day's bar says no address of its own: it is the chart's, on the day the bar is named for.
    const picked = (row) => open(row.opens || { ...chart.opens, from: row.label, to: row.label });
    drawAskChart(host, { ...chart, plain: true, columns: ["When", chart.unit[1][0].toUpperCase() + chart.unit[1].slice(1)], onPick: picked });
    return host;
  }

  //: The days as the dashboard's grid; each opens that day. One tab stop: the
  //: arrow keys move by a day and by a week.
  function statsHeat(chart, open) {
    const first = new Date(`${chart.from}T12:00:00`);
    const [grid, legend] = renderHeatmapWidget.grid(chart.counts, chart.from, chart.title);
    const cells = [...grid.querySelectorAll("[data-i]")].sort((a, b) => a.dataset.i - b.dataset.i);
    grid.setAttribute("role", "group");
    grid.removeAttribute("tabindex");
    //: An eighth row: each month's name under the week it begins in.
    [...grid.children].filter((_, i) => i % 7 === 6).forEach((saturday) => {
      const week = [saturday];
      while (week.length < 7) week.unshift(week[0].previousElementSibling);
      const begins = week.map((cell) => cell.dataset.i).filter(Boolean).map((i) => new Date(first.getFullYear(), first.getMonth(), first.getDate() + Number(i))).find((day) => day.getDate() === 1);
      const name = el("span", "stats-heat-month muted", begins ? begins.toLocaleDateString(undefined, { month: "short" }) : "");
      name.setAttribute("aria-hidden", "true");
      saturday.after(name);
    });
    const at = cells.length - 1;
    cells.forEach((cell, i) => {
      cell.setAttribute("role", "button");
      cell.setAttribute("aria-label", cell.title);
      cell.tabIndex = i === at ? 0 : -1;
    });
    const press = (cell) => {
      const day = new Date(first);
      day.setDate(day.getDate() + Number(cell.dataset.i));
      const iso = `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, "0")}-${String(day.getDate()).padStart(2, "0")}`;
      open({ thing: "notes", from: iso, to: iso });
    };
    grid.addEventListener("click", (event) => event.target.dataset.i && press(event.target));
    grid.addEventListener("keydown", (event) => {
      const step = { ArrowUp: -1, ArrowDown: 1, ArrowLeft: -7, ArrowRight: 7 }[event.key];
      if (!event.target.dataset.i || !(step || event.key === "Enter" || event.key === " ")) return;
      event.preventDefault();
      if (!step) return press(event.target);
      const next = cells[Number(event.target.dataset.i) + step];
      if (!next) return;
      event.target.tabIndex = -1;
      next.tabIndex = 0;
      next.focus();
    });
    const block = statsBlock(chart.title, grid, legend);
    block.classList.add("is-wide");
    return block;
  }

  function statsList(list, open) {
    if (list.moved) {
      return statsBlock(list.title, statsBars(list.rows.map((row) => ({ ...row, label: row.title })), open, (row) => `${row.value.toLocaleString()}, was ${row.before.toLocaleString()}`));
    }
    return statsBlock(list.title, statsRows(list.rows, open));
  }

  //: Things by name, each a row that opens it, or the narrower list it stands for.
  function statsRows(rows, open) {
    const list = el("ul", "stats-rows");
    for (const row of rows) {
      const line = el("button", "stats-row");
      line.type = "button";
      const day = row.at ? statsDate(row.at) : "";
      line.append(el("span", "stats-row-name", row.title || day), el("span", "muted", [row.side, row.title ? day : ""].filter(Boolean).join(", ")));
      line.addEventListener("click", () => (row.opens ? open(row.opens) : statsOpenRow(row)));
      const item = el("li");
      item.appendChild(line);
      list.appendChild(item);
    }
    return list;
  }

  //: One part of the page: what it says and its counts on the left, the charts and lists they are drawn from on the
  //: right. A part of counts alone has them in the right's place (`.has-counts-only`).
  function statsSection({ key, title, say = [], figures = [], charts = [], lists = [], note = "" }, open) {
    const section = el("section", "stats-section");
    section.dataset.section = key;
    const side = el("div", "stats-side");
    const heading = el("h3", "", title);
    heading.id = `stats-part-${key}`;
    section.setAttribute("aria-labelledby", heading.id);
    side.appendChild(heading);
    if (note) side.appendChild(el("p", "muted stats-note", note));
    if (say.length) side.appendChild(statsSaid(say, open));
    section.appendChild(side);
    const counts = figures.length ? statsFigures(figures, open) : null;
    const blocks = [...charts.map((chart) => statsChart(chart, open)), ...lists.map((list) => statsList(list, open))];
    if (counts) (blocks.length ? side : section).appendChild(counts);
    if (blocks.length) {
      const grid = el("div", "stats-blocks");
      grid.append(...blocks);
      section.appendChild(grid);
    }
    section.classList.toggle("has-counts-only", !blocks.length);
    section.classList.toggle("is-empty", !counts && !blocks.length);
    return section;
  }

  // --- what of the app is used -----------------------------------------------

  //: Which of the app's own features have no use in the ledger's window: the
  //: page knows what it offers, the ledger knows what was used.
  async function statsUnused(usage, asOf) {
    await ensureModule("usageLedger");
    const labels = await usageLabels();
    const cutoff = new Date(asOf);
    cutoff.setDate(cutoff.getDate() - (usage.unused_days || 90));
    const since = cutoff.toISOString().slice(0, 10);
    const used = new Map(usage.features.map((f) => [f.name, f]));
    //: "Not used lately" needs a ledger older than the window: on a day-old
    //: notebook it named 112 palette commands (audit 1030 Y10).
    const first = usage.features.reduce((oldest, f) => (f.first && f.first < oldest ? f.first : oldest), since);
    if (first >= since) return { labels, unused: null };
    const unused = Object.keys(labels).filter((name) => !used.has(name) || String(used.get(name).last || "") < since);
    return { labels, unused };
  }

  //: The ledger keeps no days, so this section says since when it counts and does not follow the period.
  async function statsUsageSection(usage, asOf) {
    if (!usage?.features.length) return null;
    const { labels, unused } = await statsUnused(usage, asOf).catch(() => ({ labels: {}, unused: null }));
    const top = usage.features.filter((f) => labels[f.name]).slice(0, STATS_USAGE_TOP);
    usage.labels = labels;
    const section = statsSection({
      key: "usage", title: "Use of the app",
      note: `Counted on this computer only${usage.since ? `, since ${statsDate(usage.since)}` : ""}.`,
    });
    const grid = el("div", "stats-blocks");
    if (top.length) {
      const rows = top.map((f) => ({ label: labels[f.name], value: f.count, opens: f.name }));
      grid.appendChild(statsBlock("Most used", statsBars(rows, statsOpenFeature, (row) => statsCount(row.value, ["use", "uses"]))));
    }
    if (unused?.length) {
      grid.appendChild(statsBlock(`Not opened in ${nounCount(usage.unused_days, "day")}`, statsChips(unused, 12, (name) => smallButton(labels[name] || name, `Open ${labels[name] || name}`, () => statsOpenFeature(name)))));
    }
    section.appendChild(grid);
    section.classList.remove("is-empty", "has-counts-only");
    return grid.children.length ? section : null;
  }

  // --- the list behind a number ----------------------------------------------

  const statsQuery = (opens, offset = 0) => new URLSearchParams({ ...opens, ...(offset ? { offset } : {}) }).toString();

  //: The things one number counted, in the page's place, with the way back.
  //: `upto`: how many rows were read when the page was left here.
  async function statsShowList(page, opens, upto = 0) {
    //: "Your longest note" is one thing, opened as it is.
    if (opens.kind) return statsOpenRow(opens);
    const { body } = page;
    const from = { nodes: [...body.childNodes], top: body.scrollTop, focus: document.activeElement };
    page.trail = [...page.trail, opens];
    const back = () => {
      page.back = from.back;
      page.trail = page.trail.slice(0, -1);
      body.replaceChildren(...from.nodes);
      page.card.classList.toggle("is-list", Boolean(from.back));
      body.scrollTop = from.top;
      from.focus?.focus?.({ preventScroll: true });
    };
    from.back = page.back;
    const view = el("div", "stats-list");
    const head = el("div", "stats-list-head");
    const backButton = smallButton("ph:arrow-left Back", "Back to the page", back);
    const said = el("p", "stats-said", "Counting…");
    said.setAttribute("role", "status");
    head.append(backButton, said);
    view.appendChild(head);
    body.replaceChildren(view);
    page.back = back;
    page.card.classList.add("is-list");
    body.scrollTop = 0;
    backButton.focus();
    const open = (deeper) => statsShowList(page, deeper);
    const add = async (offset) => {
      const found = await apiJson(`/statistics/items?${statsQuery(opens, offset)}`, { silent: true });
      if (!offset) {
        said.textContent = found.said;
        const copy = smallButton("ph:copy Copy", "Copy this sentence", () => copyToClipboard(found.said).then((ok) => ok && toast(voiceLine("done", "Copied"))));
        head.appendChild(copy);
      }
      if (found.rows.length) view.appendChild(statsRows(found.rows, open));
      if (!found.more) return;
      if (offset + found.rows.length < upto) return add(offset + found.rows.length);
      const more = smallButton("Show more", `${(found.total - offset - found.rows.length).toLocaleString()} more`, async () => {
        const list = more.previousElementSibling;
        more.disabled = true;
        try {
          await add(offset + found.rows.length);
          more.remove();
          list.nextElementSibling?.querySelector("button")?.focus();
        } catch {
          more.disabled = false;
          toast(voiceLine("failed", "read the rest"), true, { action: ["Try again", () => more.click()] });
        }
      });
      view.appendChild(more);
    };
    try {
      await add(0);
    } catch {
      surfaceFailed(view, "the list", () => {
        back();
        statsShowList(page, opens);
      });
    }
  }

  // --- the page ---------------------------------------------------------------

  //: The sections in the order the person put them, without the ones they put away.
  function statsArranged(sections) {
    const { order = [], hidden = [] } = statsView();
    const place = (key) => (order.includes(key) ? order.indexOf(key) : order.length);
    return sections.filter(({ key }) => !hidden.includes(key)).sort((a, b) => place(a.key) - place(b.key));
  }

  //: The sections as they fill the page, and those with nothing for these days in one line at the foot rather than a
  //: heading over nothing each.
  function statsLaidOut(sections, open) {
    const made = sections.map((section) => ({ title: section.title, node: section.node || statsSection(section, open) }));
    const drawn = made.filter(({ node }) => !node.classList.contains("is-empty")).map(({ node }) => node);
    const none = made.filter(({ node }) => node.classList.contains("is-empty")).map(({ title }) => title);
    return { drawn, quiet: none.length ? el("p", "muted stats-note", `Nothing for these days: ${none.join("; ")}.`) : null };
  }

  //: Today's focus is timed in this browser and never sent, so the page reads it where the Focus widget does.
  function statsWithFocus(data) {
    const minutes = Math.floor(focusTodaySeconds() / 60);
    const home = minutes && (data.sections.find(({ key }) => key === "doing") || data.sections.find(({ key }) => key === "writing"));
    if (!home) return data;
    const figure = { key: "focus", label: `${minutes === 1 ? "minute" : "minutes"} focused today`, value: minutes, before: null, standing: true };
    return { ...data, sections: data.sections.map((one) => (one === home ? { ...one, note: "", figures: [...one.figures, figure] } : one)) };
  }

  //: Chosen dates that are not both there (kept half chosen by an older page) are this month.
  const statsDays = ({ period = "month", from = "", to = "" }) => (period !== "range" ? { period } : from && to ? { period, from, to } : { period: "month" });
  const statsAddress = (view) => `/statistics?${new URLSearchParams({ sections: "true", ...statsDays(view) })}`;

  async function statsPaint(page) {
    const { body } = page;
    const view = statsView();
    const turn = (page.turn = (page.turn || 0) + 1);
    body.setAttribute("aria-busy", "true");
    let data;
    try {
      data = statsWithFocus(await apiJson(statsAddress(view), { silent: true }));
    } catch {
      if (turn !== page.turn) return;
      page.say();
      surfaceFailed(body, "the statistics", () => statsPaint(page));
      return;
    } finally {
      if (turn === page.turn) body.removeAttribute("aria-busy");
    }
    const usage = await statsUsageSection(data.usage, data.as_of).catch(() => null);
    if (turn !== page.turn) return;
    surfaceRecovered(body);
    page.data = data;
    page.keys = [...data.sections.map(({ key, title }) => ({ key, title })), ...(usage ? [{ key: "usage", title: "Use of the app" }] : [])];
    page.say(data);
    const open = (opens) => statsShowList(page, opens);
    page.ask ||= statsCard.askBox(open);
    page.ask.starters(data.ask);
    const { drawn, quiet } = statsLaidOut(statsArranged([...data.sections, ...(usage ? [{ key: "usage", title: "Use of the app", node: usage }] : [])]), open);
    const none = el("p", "muted stats-note", "Save some notes and they are counted here.");
    const top = el("div", "stats-top");
    top.append(statsSaid(data.say, open, "stats-lead"), statsFigures(data.headline, open), page.ask.node);
    body.replaceChildren(...(data.headline.length ? [top, ...drawn] : [none, ...drawn]));
    if (quiet) body.appendChild(quiet);
    if (page.keys.length && !drawn.length && !quiet) {
      const line = el("p", "muted stats-note", "Every section is hidden. ");
      line.appendChild(smallButton("Choose sections", "Which sections show, and their order", () => page.choose()));
      body.appendChild(line);
    }
    if (data.archived) body.appendChild(el("p", "muted stats-note", `${statsCount(data.archived, ["archived note is", "archived notes are"])} not counted.`));
    page.back = null;
    page.trail = [];
    page.card.classList.remove("is-list");
  }

  //: The one period control, with the days it stands for and what they are set against.
  function statsPeriodBar(page) {
    const bar = el("div", "stats-period");
    const select = el("select");
    select.id = "stats-period";
    select.setAttribute("aria-label", "Period");
    for (const [value, name] of STATS_PERIODS) select.add(new Option(name, value));
    const view = statsView();
    select.value = view.period || "month";
    const dates = el("span", "stats-dates");
    const field = (name, label) => {
      const input = el("input");
      input.type = "date";
      input.setAttribute("aria-label", label);
      input.value = view[name] || "";
      input.addEventListener("change", () => {
        if (!input.value) return;
        const [first, last] = [from.value, to.value];
        if (!first || !last) return;
        if (first > last) [from.value, to.value] = [last, first];
        statsKeepView({ from: from.value, to: to.value });
        statsPaint(page);
      });
      return input;
    };
    const from = field("from", "From");
    const to = field("to", "To");
    dates.append(from, el("span", "muted", "to"), to);
    dates.hidden = select.value !== "range";
    const days = el("p", "muted stats-days");
    select.addEventListener("change", () => {
      const kept = { period: select.value };
      if (select.value === "range") {
        //: The dates start as the period just looked at, all time from the first note, so the page never goes blank.
        from.value ||= page.data?.period.from || page.data?.period.since || "";
        to.value ||= page.data?.period.to || "";
        Object.assign(kept, { from: from.value, to: to.value });
      }
      dates.hidden = select.value !== "range";
      statsKeepView(kept);
      statsPaint(page);
    });
    //: Nothing said while the figures under it could not be read.
    page.say = ({ period, as_of: asOf } = {}) => {
      if (!period) return days.replaceChildren();
      from.max = to.max = asOf.slice(0, 10);
      days.textContent = period.against ? `${period.days}, against ${period.against}` : period.days;
    };
    bar.append(select, dates, days);
    return bar;
  }

  //: Where the page was left for a thing it opened: the lists above it, the rows read, the scroll, the button pressed.
  let left = null;
  const statsPressable = (page) => [...page.body.querySelectorAll("button, [role=button]")];

  async function statsReturn(page, was) {
    if (was.asked) await page.ask.ask(...was.asked);
    for (const [i, opens] of was.trail.entries()) await statsShowList(page, opens, i === was.trail.length - 1 ? was.rows : 0);
    page.body.scrollTop = was.top;
    statsPressable(page)[was.at]?.focus({ preventScroll: true });
  }

  //: `again`: the browser's Back, which returns to the place the page was left at.
  function openStatistics(at, again = false) {
    if (document.querySelector(".stats-overlay")) return;
    const returnFocus = document.activeElement;
    const overlay = el("div", "modal-overlay stats-overlay");
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-labelledby", "stats-title");
    const card = el("div", "card modal-card stats-card");
    const page = { card, body: el("div", "stats-body", "Counting…"), trail: [] };
    const head = el("div", "dialog-head");
    const title = el("h2", "dialog-head-title", "Statistics");
    title.id = "stats-title";
    const actions = el("span", "dialog-head-actions");
    const help = smallButton("ph:question", "About statistics", () => {});
    help.classList.add("icon-only", "graph-help-toggle");
    help.dataset.helpFor = "stats-help";
    help.setAttribute("aria-controls", "stats-help");
    help.setAttribute("aria-expanded", "false");
    const close = (opts) => {
      //: Gone to open a thing: the browser's Back finds the list, the row and the last question again.
      if (opts?.stay) left = { trail: page.trail, rows: page.body.querySelectorAll(".stats-row").length, top: page.body.scrollTop, at: statsPressable(page).indexOf(page.body.contains(document.activeElement) ? document.activeElement : null), asked: page.ask?.last() };
      statsCard.close = null;
      shown = null;
      document.removeEventListener("keydown", onKey, true);
      overlay.remove();
      if (returnFocus?.isConnected) returnFocus.focus?.();
      if (typeof overlayClosed === "function") overlayClosed("Statistics", { stay: opts?.stay === true });
    };
    const onKey = (event) => {
      if (event.key !== "Escape" || document.querySelector(".confirm-overlay, #stats-help:not(.hidden), .sheet-overlay:not(.hidden), .menu-pop, .date-pop:not(.hidden), .select-menu:not(.hidden), [role=menu]:not(.hidden)")) return;
      event.stopPropagation();
      if (event.target.id === "stats-ask-input" && event.target.value) event.target.value = "";
      else if (page.back) page.back();
      else close();
    };
    const later = (run) => async () => {
      if (!page.data) return;
      await lazyScript("/js/statistics-save.js");
      return run();
    };
    page.choose = later(() => statsCard.save.arrange(page));
    const menu = kebabMenu(
      [
        makeMenuItem("ph:list-checks Choose sections", "Which sections show, and their order", page.choose),
        makeMenuItem("ph:table Save as CSV", "Every number on this page, for a spreadsheet", later(() => statsCard.save.saveCsv(page))),
        makeMenuItem("ph:image Save as a picture", "This page as one PNG", later(() => statsCard.save.savePicture(page))),
      ],
      "More for statistics",
    );
    const x = smallButton("ph:x", "Close", close);
    x.classList.add("icon-only", "dialog-head-btn");
    actions.append(help, menu, x);
    head.append(title, actions);
    const helpBody = helpCard("stats-help", "About statistics", "Your notebook in numbers, counted on this computer.", [
      ["The period", "For the whole page. Changes are against the same days before."],
      ["Look closer", "Press a figure, bar or day to see what it counts."],
      ["Ask", "Composer counts with no model, AI words the same counts."],
      ["Left out", "Private, archived, draft and binned notes."],
    ], "statistics#What it shows");
    card.append(head, helpBody, statsPeriodBar(page), page.body);
    overlay.appendChild(card);
    document.body.appendChild(overlay);
    shown = page;
    statsCard.close = close;
    recordTabVisit("Statistics");
    ensureModule("quickNote");
    wireBackdropClose(overlay, close);
    document.addEventListener("keydown", onKey, true);
    initHelpToggles(card);
    x.focus();
    return lazyScript("/js/statistics-ask.js").then(() => statsPaint(page)).then(() => {
      const was = again && left;
      left = null;
      if (was && page.ask) return statsReturn(page, was);
      return at?.thing && statsShowList(page, at);
    });
  }

  // --- the dashboard's This week card --------------------------------------------

  //: One of the features not used lately, the same all week (Monday to
  //: Sunday) and the next one the week after (L595). None when all are used.
  function statsWeeklyOffer(unused, asOf) {
    if (!unused || !unused.length) return null;
    //: 1970-01-01 was a Thursday, so three days on makes every week start on a Monday.
    const week = Math.floor((Math.floor(Date.parse(`${String(asOf).slice(0, 10)}T00:00:00Z`) / 864e5) + 3) / 7);
    if (!Number.isFinite(week)) return null;
    return unused[((week % unused.length) + unused.length) % unused.length];
  }

  //: The page's own headline for this week, each figure opening its list there.
  async function renderWeekWidget(body) {
    let data;
    try {
      data = await apiJson("/statistics?period=week", { silent: true });
    } catch {
      surfaceFailed(body, "this week's counts", () => renderWeekWidget(body));
      return;
    }
    const { days, against } = data.period;
    const span = el("p", "muted stats-days", against ? `${days}, against ${against}` : days);
    const foot = el("div", "row stats-more");
    foot.appendChild(smallButton("ph:chart-bar All statistics", "Open the Statistics page", () => openStatistics()));
    body.replaceChildren(span, statsFigures(data.headline, (opens) => openStatistics(opens)), foot);
    if (!data.usage) return;
    const { labels, unused } = await statsUnused(data.usage, data.as_of).catch(() => ({ labels: {}, unused: null }));
    const offer = statsWeeklyOffer(unused, data.as_of);
    if (!offer) return;
    const label = labels[offer] || offer;
    const tip = el("p", "muted stats-offer");
    tip.append("Not used lately: ", smallButton(label, `Open ${label}`, () => statsOpenFeature(offer)));
    foot.before(tip);
  }

  //: Settings draws with these too (What you use, the health readings, the hardware), and the page's other two files
  //: with the rest, so they hang on the one object this file already shares rather than on new globals.
  Object.assign(statsCard, {
    tiles: statsTiles, chips: statsChips, openFeature: statsOpenFeature,
    el, date: statsDate, bars: statsBars, rows: statsRows, change: statsChange, number: statsNumber, days: statsDays, view: statsView, keepView: statsKeepView, arranged: statsArranged,
    repaint: () => shown && statsPaint(shown),
  });

  Object.assign(window, { openStatistics, renderWeekWidget, statsCard });
})();
