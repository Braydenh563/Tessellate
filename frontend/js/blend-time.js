// The blended design's Timeline (design/blend/system.md, "Days"): every row's stop stands on the line of its subject, dotted
// above now and solid below it, large beside now and small far from it; the months at the side say how much was written, and
// Year is the same lines seen from further off. Comes with the Timeline's own files (`LAZY_MODULES.timeline`); the rows,
// the table, the calendar and what a press does are the app's.
(() => {
  const MOST = 7; // lines side by side that an eye can still tell apart
  const YEAR = "timeline-year-view";
  const month = (at) => `${at.getFullYear()}-${String(at.getMonth() + 1).padStart(2, "0")}`;
  const named = (key, how = "short") => new Date(`${key}-01T00:00:00`).toLocaleDateString(undefined, { month: how });
  const clock = (at) => at.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() });
  const state = { years: [], year: prefs.get(YEAR, "0") === "1", of: new Date().getFullYear(), open: null, subjects: [], shown: "", wait: 0 };

  // --- a row's own words -------------------------------------------------------------------------------------------------
  //: When, the way it is said: the clock today, the day's name this week, its date after that.
  const day = (row, now = new Date()) => {
    if (row.until) return `To ${new Date(`${row.until}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short" })}`;
    const days = blend.dayGap(now, row.when);
    if (days === 0) return row.allDay || row.placedBy === "mentioned" ? "Today" : clock(row.when);
    if (Math.abs(days) === 1) return days > 0 ? "Tomorrow" : "Yesterday";
    if (Math.abs(days) < 7) return row.when.toLocaleDateString(undefined, days > 0 ? { weekday: "short", day: "numeric" } : { weekday: "long" });
    return row.when.toLocaleDateString(undefined, { day: "numeric", month: "short", ...(row.when.getFullYear() === now.getFullYear() || days > 0 && days < 300 ? {} : { year: "numeric" }) });
  };
  //: Every scale draws the same row, with its first words; how a day is grouped is a heading over it, only when asked for.
  for (const scale of Object.keys(TIMELINE_DENSITY)) TIMELINE_DENSITY[scale] = "full";
  TIMELINE_ROW_GUESS.full = 36;
  const when = timelineRowElement.when;
  timelineRowElement.when = (row, density) => Object.assign(when(row, density), { textContent: day(row) });
  //: What is due says at what time, where a note says its first words.
  const drawn = timelineRow.snippet;
  timelineRow.snippet = (entry, rest, title) => {
    const said = drawn(entry, rest, title);
    if (entry.kind !== "reminder" || entry.all_day) return said;
    const at = timelineRowMoment(entry);
    return [blend.dayGap(new Date(), at) ? clock(at) : "", entry.done ? "Done" : "", said].filter(Boolean).join(", ");
  };

  // --- the lines ---------------------------------------------------------------------------------------------------------
  const lay = async () => {
    const { notes, due } = await blend.read();
    const tally = new Map();
    for (const n of notes) if (n.subject !== "Uncategorised") tally.set(n.subject, (tally.get(n.subject) || 0) + 1);
    state.subjects = [...tally].sort((a, b) => b[1] - a[1]).slice(0, MOST).map(([name]) => name);
    state.due = due;
    lines();
    mark();
  };
  //: `lit` is the line to leave lit while its name is pointed at.
  const lines = (lit = null) => {
    const feed = $("timeline-feed");
    const gap = blend.wide.matches ? 22 : 12;
    const first = blend.wide.matches ? 12 : 8;
    state.at = state.subjects.map((_, i) => first + i * gap);
    const paint = (name) => `color-mix(in oklab, ${categoryDotColour(name)} ${lit && lit !== name ? 14 : 55}%, var(--ground))`;
    feed.style.backgroundImage = state.subjects.map((name) => `linear-gradient(${paint(name)}, ${paint(name)})`).join(",") || "none";
    feed.style.backgroundPosition = state.at.map((x) => `${x - 1}px 0`).join(",");
    feed.style.setProperty("--lanes-wide", `${(state.at.at(-1) ?? 0) + (blend.wide.matches ? 18 : 14)}px`);
  };

  //: The app draws and windows its own rows; this only says where each stands and how near it is.
  const mark = () => {
    const feed = $("timeline-feed");
    if (!feed || !state.at) return;
    const now = new Date();
    let last = null;
    let near = 0;
    for (const li of feed.querySelectorAll(".timeline-row, .row-shell")) {
      const row = timelineById.get(li.dataset.key);
      if (!row) continue;
      const ahead = row.when > now;
      const here = !ahead && !near;
      if (here && last) last.dataset.near = "2";
      //: Today's rows are the second size, a handful at most, so a busy day still reads as a list.
      li.dataset.near = here ? "2" : !ahead && ++near < 5 && blend.dayGap(now, row.when) === 0 ? "1" : "0";
      if (here) near = 1;
      li.classList.toggle("is-ahead", ahead);
      li.classList.toggle("is-now", here);
      last = ahead ? li : null;
      if (li.classList.contains("timeline-row")) dress(li, row);
    }
    for (const el of feed.querySelectorAll(".timeline-bucket-head, .timeline-gap")) {
      const next = (el.closest(".timeline-bucket") || el).querySelector(".timeline-row, .row-shell") || el.nextElementSibling?.querySelector(".timeline-row, .row-shell");
      el.classList.toggle("is-ahead", Boolean(next?.classList.contains("is-ahead")));
    }
    feed.toggleAttribute("data-headed", $("timeline-scale").value !== "auto");
    tick();
  };
  const dress = (li, row) => {
    //: A reminder has no subject of its own: it stands on its note's.
    const subject = row.kind === "reminder" ? state.due?.find((r) => String(r.id) === String(row.id))?.subject : row.category;
    const known = subject && subject !== "Uncategorised";
    const lane = state.subjects.indexOf(subject);
    li.classList.toggle("has-subject", Boolean(known));
    if (known) li.style.setProperty("--subject", categoryDotColour(subject));
    li.style.setProperty("--lane", lane < 0 ? "var(--lanes-wide)" : `${state.at[lane]}px`);
    const meta = li.querySelector(".timeline-row-meta");
    if (known && !meta.querySelector(".chip.category")) meta.prepend(blend.el("span", "chip category", subject));
    li.querySelector(".timeline-row-when").dataset.of = known ? subject : TIMELINE_KIND_NAMES[row.kind] || "";
    //: Not a note, and of no subject: the row says what it is in the same place.
    if (!known && row.kind !== "note") meta.dataset.kind = TIMELINE_KIND_NAMES[row.kind];
  };
  //: "Now, 15:20", kept true while the page is looked at.
  const rule = blend.el("span", "blend-now", blend.el("i", ""), blend.el("b", ""));
  const tick = () => {
    const at = $("timeline-feed")?.querySelector(".timeline-row.is-now");
    if (!at) return rule.remove();
    if (rule.parentElement !== at) at.prepend(rule);
    const said = `Now, ${clock(new Date())}`;
    if (rule.lastChild.textContent !== said) rule.lastChild.textContent = said;
  };
  //: On the one clock every ticking display shares, while Timeline is the page.
  const clocked = () => (document.body.dataset.tab === "timeline" ? tick() : secondTick.remove(clocked));

  // --- going somewhere ---------------------------------------------------------------------------------------------------
  const rowOf = (key) => timelineRowByKey(key);
  //: Twice: the rows passed on the way change height as they are drawn.
  const bring = (li, above) => {
    const box = $("timeline-scroll");
    const gap = () => li.getBoundingClientRect().top - box.getBoundingClientRect().top - above;
    for (let i = 0; i < 2; i += 1) box.scrollTop += gap();
  };
  //: Now stands under the nearest things to come, never at the very top: what is next is half of what a timeline is for.
  const toNow = () => {
    const feed = $("timeline-feed");
    mark();
    const all = [...feed.querySelectorAll(".timeline-row, .row-shell")];
    const at = Math.max(0, all.findIndex((li) => li.classList.contains("is-now")));
    if (!all.length) return null;
    //: As many whole rows of it as a third of the page holds, so none is cut by the top edge.
    let first = at;
    const room = $("timeline-scroll").clientHeight / 3;
    for (let i = at; i >= Math.max(0, at - 5); i -= 1) all[i] = rowOf(all[i].dataset.key) || all[i];
    mark();
    while (first > 0 && at - first < 5 && all[at].getBoundingClientRect().top - all[first - 1].getBoundingClientRect().top < room) first -= 1;
    feed.style.paddingBottom = "";
    bring(all[first], 0);
    return all[at].closest(".timeline-bucket");
  };
  const app = timelineScrollToToday;
  timelineScrollToToday = () => (timelineViewMode() === "feed" ? toNow() : app());

  const show = (view) => {
    state.year = view === "year";
    prefs.set(YEAR, state.year ? "1" : "0");
    if (!state.year) $("timeline-view-seg").querySelector(`[data-timeline-view="${view}"]`).click();
    if (view === "feed") setTimeout(toNow);
    sync();
  };
  //: The newest thing of a month, at the top of the list; the pages between are asked for on the way.
  const toMonth = async (key) => {
    if (state.year || timelineViewMode() !== "feed") show("feed");
    if (key === month(new Date())) return toNow();
    const [y, m] = key.split("-").map(Number);
    const end = new Date(y, m, 1);
    const find = () => timelineVisibleRows().find((row) => row.when < end);
    for (let i = 0; i < 60 && !find() && timelineNextCursor; i += 1) await timelineLoadMore();
    const row = find();
    const li = row && rowOf(row.key);
    if (!li) return;
    mark();
    bring(li, 24);
    timelineRowStop(li).focus({ preventScroll: true });
    announce(`${named(key, "long")} ${y}`);
  };

  // --- the months at the side --------------------------------------------------------------------------------------------
  const side = blend.el("nav", "blend-months");
  side.ariaLabel = "Months";
  const totals = () => {
    const years = new Map();
    for (const [at, count] of Object.entries(timelineDensity)) {
      const year = years.get(at.slice(0, 4)) || years.set(at.slice(0, 4), new Map()).get(at.slice(0, 4));
      year.set(at.slice(0, 7), (year.get(at.slice(0, 7)) || 0) + count);
    }
    return years;
  };
  const press = (cls, act, ...kids) => {
    const b = blend.el("button", cls, ...kids);
    b.type = "button";
    b.addEventListener("click", act);
    return b;
  };
  const months = () => {
    const years = totals();
    const most = Math.max(1, ...[...years.values()].flatMap((year) => [...year.values()]));
    const now = month(new Date());
    years.set(now.slice(0, 4), years.get(now.slice(0, 4)) || new Map());
    state.open ||= now.slice(0, 4);
    const said = JSON.stringify([state.open, now, [...years].map(([y, m]) => [y, [...m]])]);
    if (side.dataset.of === said) return;
    side.dataset.of = said;
    side.replaceChildren(...[...years.keys()].sort().reverse().flatMap((year) => {
      const own = years.get(year);
      if (year !== state.open) return [press("blend-year", () => ((state.open = year), months(), toMonth([...own.keys()].sort().at(-1))), year)];
      const rows = [];
      for (let m = 12; m > 0; m -= 1) {
        const key = `${year}-${String(m).padStart(2, "0")}`;
        const count = own.get(key) || 0;
        if (!count && key > now) continue;
        const bar = blend.el("i", "");
        bar.style.width = `${count ? Math.max(6, (count / most) * 100) : 0}%`;
        const b = press("", () => toMonth(key), blend.el("span", "", named(key)), blend.el("span", "", bar));
        b.dataset.month = key;
        b.ariaLabel = `${named(key, "long")} ${year}, ${count ? nounCount(count, "item") : "nothing"}`;
        b.disabled = !count && key !== now;
        rows.push(b);
      }
      return [blend.el("strong", "blend-year", year), ...rows];
    }));
    reading();
  };
  //: The month the list is at, from the row under its top edge.
  const reading = () => {
    const box = $("timeline-scroll").getBoundingClientRect();
    if (!box.height || !side.offsetParent) return;
    const at = document.elementsFromPoint(box.left + box.width / 2, box.top + 60).map((el) => el.closest?.(".timeline-row, .row-shell")).find(Boolean);
    const row = at && timelineById.get(at.dataset.key);
    //: What is to come is read from now.
    const key = month(!row || row.when > new Date() ? new Date() : row.when);
    if (key.slice(0, 4) !== state.open && totals().has(key.slice(0, 4))) return (state.open = key.slice(0, 4)), months();
    for (const b of side.querySelectorAll("[data-month]")) b.ariaCurrent = b.dataset.month === key ? "date" : null;
  };

  // --- the year ----------------------------------------------------------------------------------------------------------
  //: **The river**: a band for each subject, as wide in each month as what was written in it. Beside the page's words it runs
  //: from January to now; on a phone it runs down, now first, the way the feed does.
  const page = blend.el("section", "blend-river");
  page.ariaLabel = "The year";
  const written = (notes) => {
    const now = new Date();
    const mine = notes.filter((n) => n.at.getFullYear() === state.of);
    const tally = new Map();
    for (const n of mine) if (n.subject !== "Uncategorised") tally.set(n.subject, (tally.get(n.subject) || 0) + 1);
    const thisYear = state.of === now.getFullYear();
    return {
      mine, tally, thisYear,
      //: From the first month anything was written, half a year at the least, so a new notebook is not mostly empty.
      from: Math.min(6, ...mine.map((n) => n.at.getMonth())),
      last: thisYear ? now.getMonth() : 11,
      //: In the order of the feed's lines, then the rest by size.
      names: [...new Set([...state.subjects, ...[...tally].sort((a, b) => b[1] - a[1]).map(([name]) => name)])].filter((name) => tally.has(name)).slice(0, MOST + 1),
    };
  };
  const monthsOf = ({ mine, from, last, thisYear }, upright) => {
    const line = blend.el("div", "blend-river-months");
    line.style.setProperty("--months", 12 - from);
    for (let m = from; m < 12; m += 1) {
      const month = `${state.of}-${String(m + 1).padStart(2, "0")}`;
      const sum = mine.filter((n) => n.at.getMonth() === m).length;
      const b = press("", () => toMonth(month), named(month));
      const today = thisYear && m === last;
      b.ariaLabel = `${named(month, "long")}, ${sum ? nounCount(sum, "note") : "nothing"}`;
      b.ariaCurrent = today ? "date" : null;
      b.disabled = !sum && !today;
      upright ? line.prepend(b) : line.append(b);
    }
    return line;
  };
  const yearSaid = ({ mine, thisYear }) => {
    if (!mine.length) return `Nothing was written in ${state.of}.`;
    const streak = thisYear && $("timeline-streak")?.querySelector(".timeline-streak-words")?.textContent;
    return `${nounCount(mine.length, "note")} ${thisYear ? "this year" : `in ${state.of}`}${streak ? `, the last ${streak}` : ""}. A band is as wide as what you wrote that month. Press a month to read it.`;
  };
  //: Every subject by name too, to press or to reach by key: a narrow band has no room for its own.
  const keyOf = ({ names, tally }) => blend.el("div", "blend-river-key", ...names.map((name) => {
    const by = press("", () => blend.subject(name), blend.el("i", ""), name, blend.el("small", "", String(tally.get(name))));
    by.style.setProperty("--subject", categoryDotColour(name));
    by.ariaLabel = `${name}, ${nounCount(tally.get(name), "note")}`;
    return by;
  }));
  //: The bands themselves: along time, then across it; a phone's river is turned, newest first.
  const bands = ({ mine, names, tally, from, last }, svg, { long, across, step, end, upright }) => {
    const xy = (t, v) => (upright ? `${v.toFixed(1)} ${(long - t).toFixed(1)}` : `${t.toFixed(1)} ${v.toFixed(1)}`);
    const curve = (points) => points.slice(1).map(([t, v], i) => {
      const [t0, v0] = points[i];
      const mid = (t0 + t) / 2;
      return `C${xy(mid, v0)} ${xy(mid, v)} ${xy(t, v)}`;
    }).join("");
    const values = names.map((name) => Array.from({ length: Math.max(last + 1 - from, 1) }, (_, m) => mine.filter((n) => n.at.getMonth() === m + from && n.subject === name).length));
    const sums = Array.from({ length: Math.max(last + 1 - from, 1) }, (_, m) => values.reduce((all, v) => all + v[m], 0));
    const unit = (across * (upright ? 1 : 0.8)) / Math.max(...sums, 1);
    const times = sums.map((_, m) => Math.min((m + 0.5) * step, end));
    const edge = (at) => [[0, at[0]], ...times.map((t, m) => [t, at[m]]), [end, at.at(-1)]];
    const [least, inset] = upright ? [24, 20] : [20, 40];
    let under = sums.map((sum) => across / 2 - (sum * unit) / 2);
    return names.flatMap((name, i) => {
      const over = under.map((v, m) => v + values[i][m] * unit);
      const [top, low] = [edge(under), edge(over).reverse()];
      const band = blend.svg("path", { d: `M${xy(...top[0])}${curve(top)}L${xy(...low[0])}${curve(low)}Z`, class: "blend-band has-subject" }, svg);
      band.style.setProperty("--subject", categoryDotColour(name));
      blend.svg("title", {}, band).textContent = `${name}, ${nounCount(tally.get(name), "note")}`;
      band.addEventListener("click", () => blend.subject(name));
      //: Named once, in the widest place its name fits.
      const [room, m] = values[i].map((v, at) => [v * unit, at]).sort((a, b) => b[0] - a[0] || b[1] - a[1])[0];
      const label = [name, room, ...xy(Math.min(times[m], end - inset), under[m] + room / 2).split(" ")];
      under = over;
      return room >= least ? [label] : [];
    });
  };
  const river = async () => {
    const year = written((await blend.read()).notes);
    const upright = !blend.wide.matches;
    const drawing = blend.el("div", "blend-river-drawing");
    page.replaceChildren(drawing, monthsOf(year, upright), keyOf(year), blend.el("p", "", yearSaid(year)));
    const [w, h] = [drawing.clientWidth, drawing.clientHeight];
    if (!w || !h || !year.mine.length) return;
    const svg = blend.svg("svg", { viewBox: `0 0 ${w} ${h}`, width: w, height: h, role: "img" });
    svg.ariaLabel = `Notes in ${state.of} by subject: ${year.names.map((name) => `${name} ${year.tally.get(name)}`).join(", ")}`;
    const [long, across] = upright ? [h, w] : [w, h];
    const step = long / (12 - year.from);
    const gone = new Date().getDate() / new Date(state.of, year.last + 1, 0).getDate();
    const end = year.thisYear ? (year.last - year.from + gone) * step : long;
    const labels = bands(year, svg, { long, across, step, end, upright });
    drawing.prepend(svg);
    for (const [name, room, x, y] of labels) {
      const text = blend.svg("text", { x, y, class: "blend-band-name", "text-anchor": "middle", "dominant-baseline": "central" }, svg);
      text.textContent = name;
      if (upright && text.getComputedTextLength() + 8 > room) text.remove();
    }
    if (!year.thisYear) return;
    const nowAt = blend.el("span", "blend-river-now", blend.el("b", "", "Now"));
    nowAt.style[upright ? "top" : "left"] = `${upright ? long - end : end}px`;
    drawing.append(nowAt);
  };

  // --- the line of words -------------------------------------------------------------------------------------------------
  const words = blend.el("div", "blend-words");
  words.role = "group";
  words.ariaLabel = "How to see your days";
  for (const [key, word] of Object.entries({ feed: "Feed", table: "Table", calendar: "Calendar", year: "Trends" })) {
    const b = press("", () => show(key), blend.el("span", "", word));
    b.dataset.view = key;
    words.append(b);
  }
  //: One press for what the page is about: a subject, or a kind of thing; in Year, which year.
  const about = press("blend-about", () => (state.year ? years() : only()), blend.el("span", ""), blend.el("i", "ph ph-caret-down"));
  about.ariaHasPopup = "menu";
  const pick = (item, word, on, click, disabled = false) => item(`ph ph-${on ? "check" : "none"}`, word, { on, click, disabled });
  const only = () => blend.menu(about, (item, line) => {
    pick(item, "Everything", !timelineFilter && $("timeline-days").value === "0", () => (range("0"), timelineShowOnly("")));
    for (const { value, textContent } of [...$("timeline-band").options].slice(1)) pick(item, textContent, timelineFilter === value, () => timelineShowOnly(value));
    line();
    const chosen = timelineKindChoice();
    for (const { key, label } of TIMELINE_KINDS) pick(item, label, chosen.includes(key), () => toggleTimelineKind(key), chosen.length === 1 && chosen[0] === key);
    line();
    pick(item, "This day in other years", $("timeline-days").value === "onthisday", () => range($("timeline-days").value === "onthisday" ? "0" : "onthisday"));
  });
  const years = () => blend.menu(about, (item) => {
    for (const year of [...new Set([new Date().getFullYear(), ...state.years])].sort().reverse()) pick(item, String(year), year === state.of, () => ((state.of = year), sync()));
  });
  const range = (value) => {
    if ($("timeline-days").value === value) return;
    $("timeline-days").value = value;
    $("timeline-days").dispatchEvent(new Event("change", { bubbles: true }));
  };
  const sync = () => {
    const mode = state.year ? "year" : timelineViewMode();
    for (const b of words.querySelectorAll("[data-view]")) b.ariaPressed = String(b.dataset.view === mode);
    const days = $("timeline-days");
    const kinds = timelineKindChoice();
    const usual = TIMELINE_KINDS.length - kinds.length <= 1 && !(kinds.length === TIMELINE_KINDS.length - 1 && kinds.includes("photo"));
    const some = kinds.length === 1 ? TIMELINE_KINDS.find((k) => k.key === kinds[0]).label : usual ? "" : "Some kinds";
    const within = days.value === "0" ? "" : days.selectedOptions[0].textContent;
    const said = state.year ? String(state.of) : [timelineFilter, some, within].filter(Boolean).join(", ");
    about.firstChild.textContent = said || "Everything";
    about.ariaLabel = state.year ? `Year, ${state.of}` : `Showing ${said || "everything"}`;
    about.classList.toggle("is-filtered", Boolean(said) && !state.year);
    about.hidden = mode === "calendar" && !said;
    const tab = $("tab-timeline");
    tab.classList.toggle("is-year", state.year);
    tab.dataset.view = mode;
    if (state.year) river(); else page.replaceChildren();
    months();
  };

  // --- wiring ------------------------------------------------------------------------------------------------------------
  //: The day the month calendar gives is that day's page: going to a time is what the months and the years are for.
  timelineJumpToDay = (key) => (closeHelpPopovers(), openDayPage(key)); // eslint-disable-line no-func-assign
  const shown = paintTimeline;
  paintTimeline = () => (shown(), lines(), mark(), sync()); // eslint-disable-line no-func-assign
  //: Auto is one run of rows, its days said by the rows themselves; a scale chosen in the menu puts its headings back.
  const scaled = timelineResolvedScale;
  timelineResolvedScale = () => ($("timeline-scale").value === "auto" ? "month" : scaled()); // eslint-disable-line no-func-assign
  let wire = () => {
    wire = () => {};
    const feed = $("timeline-feed");
    const body = feed.closest(".timeline-body");
    body.append(side);
    body.before(page); //: before it: the app reads what stands over its empty words (`timelineBodyEmpty`)
    //: The whole notebook, a page at a time: nothing older is left out until asked for.
    if ($("timeline-days").value === "365") $("timeline-days").value = "0";
    const marking = { write: mark };
    blend.watch(feed, { childList: true, subtree: true }, () => resizeNextFrame(marking));
    blend.wide.addEventListener("change", () => (lines(), mark(), sync()));
    $("timeline-scroll").addEventListener("scroll", () => (state.wait ||= setTimeout(() => ((state.wait = 0), reading()), 120)), { passive: true });
    $("timeline-jump-today").addEventListener("click", (e) => (e.stopImmediatePropagation(), show("feed")), true);
    //: A subject's name lights its line, and opens it.
    const over = (e) => {
      const name = e.type === "pointerover" ? e.target.closest(".chip.category")?.textContent.trim() : null;
      if (name !== state.lit) lines((state.lit = state.subjects.includes(name) ? name : null));
    };
    for (const type of ["pointerover", "pointerleave"]) feed.addEventListener(type, over);
    feed.addEventListener("click", ({ target }) => {
      const chip = target.closest(".timeline-row-meta > .chip.category");
      if (chip) blend.subject(chip.textContent.trim());
    });
    //: **The one box finds in time**: what is typed there can be all the feed shows, so the page needs no search of its own.
    blend.one.here.timeline = ["Show only these in Timeline", (text) => {
      if (state.year) show("feed");
      const field = $("timeline-search");
      field.value = text;
      field.dispatchEvent(new Event("input", { bubbles: true }));
      setTimeout(() => ($("timeline-scroll").scrollTop = 0), 400);
    }];
    observeSize(body.parentElement, { write: () => state.year && river() }, true);
  };
  blend.timeline = {
    arrive() {
      wire();
      secondTick.add(clocked);
      blend.shell.place();
      blend.read().then(({ notes }) => (state.years = notes.map((n) => n.at.getFullYear())));
      lay().then(() => (sync(), state.year || (timelineViewMode() === "feed" && toNow())));
    },
    place(here) {
      if (blend.wide.matches) here.querySelector(":scope > .is-here")?.prepend(words, about);
      else $("tab-timeline").prepend(words), $("timeline-options").prepend(about);
      const menu = $("timeline-options-menu");
      const today = () => openDayPage(timelineBucketKey(new Date(), "day"));
      blend.timeline.today ||= Object.assign(blend.button("calendar-dot", "Today's page", today), { id: "blend-today" });
      blend.tuck(menu, $("timeline-month-btn"), "calendar-blank", "Another day's page", true);
      setLabel($("timeline-jump-today"), "ph:clock-clockwise Back to now");
      blend.tuck(menu, blend.timeline.today, "calendar-dot", "Today's page", true);
      //: What the page shows first, then what can be done: the two were mixed row by row.
      const list = menu.querySelector(".doc-dock-menu-list");
      list.prepend(...[about, ...list.querySelectorAll(":scope > .dock-menu-section")].filter((row) => row.parentElement === list));
    },
  };
})();
