// timeline-cal-year.js: a whole year on the Timeline's calendar, twelve small months coloured by what was written about.
// Loaded by timeline-calendar.js the first time a year is drawn. It draws the rows the calendar has read, so the kinds,
// the search and the Show filter hold here as they do in the month.

(() => {
  //: A day's shade: one item, two, three or four, five and more. Fixed steps, so two years side by side read alike.
  const STEPS = [1, 2, 3, 5];
  //: Names in the key before "more": the ones that hold most of a year, in about one row.
  const KEY_MAX = 8;
  const MONTH = new Intl.DateTimeFormat(undefined, { month: "long" });
  const DAY = clockOptions.days({ weekday: "long", day: "numeric", month: "long" });
  const items = (n) => `${n} ${n === 1 ? "item" : "items"}`;

  let allNames = false;

  //: What the year is coloured and filtered by: the grouping in Options, less the name that means "none".
  function namesOf(row, group) {
    if (group === "tag") return row.tags;
    return group === "category" && row.category && row.category !== "Uncategorised" ? [row.category] : [];
  }

  //: Every name in the year with how many items carry it, the largest first.
  function tally(rows, group) {
    const counts = new Map();
    for (const row of rows) for (const name of namesOf(row, group)) counts.set(name, (counts.get(name) || 0) + 1);
    return [...counts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  }

  //: The name most of a day's items carry. Between two as common, the rarer one in the year: it is what sets the day apart.
  function leading(rows, group, only, order) {
    if (only) return only;
    const here = tally(rows, group);
    const top = here.filter(([, n]) => n === here[0][1]).map(([name]) => name);
    return top.sort((a, b) => order.indexOf(b) - order.indexOf(a))[0] || "";
  }

  const level = (n) => STEPS.filter((least) => n >= least).length;

  function facts(count, lead) {
    return `${count ? items(count) : "nothing"}${lead ? `, most in ${lead}` : ""}`;
  }

  //: A day: its number on its colour. Not a button on a phone, where 24px squares are too small to press one by one and
  //: the month is the target.
  function dayCell(key, day, look, stop) {
    const cell = document.createElement(look.phone ? "span" : "div");
    cell.className = "timeline-cal-yearday";
    cell.textContent = String(Number(key.slice(8)));
    const rows = day ? day.rows : [];
    const lead = rows.length ? leading(rows, look.group, look.only, look.order) : "";
    if (rows.length) {
      cell.dataset.level = String(level(rows.length));
      if (look.group === "category") cell.style.setProperty("--swatch", categoryDotColour(lead || "Uncategorised"));
    }
    cell.classList.toggle("is-today", key === look.today);
    if (look.phone) {
      cell.dataset.day = key;
      return cell;
    }
    const holiday = timelineCal.holidays[key];
    const extra = [holiday && `${holiday}, a public holiday`, ...(timelineCal.birthdays[key] || []).map(birthdayWords)].filter(Boolean);
    cell.classList.add("timeline-cal-stop");
    cell.dataset.calDay = key;
    cell.setAttribute("role", "button");
    cell.tabIndex = stop ? 0 : -1;
    cell.title = [DAY.format(timelineCalDate(key)), facts(rows.length, lead), ...extra].join(", ");
    cell.setAttribute("aria-label", cell.title);
    return cell;
  }

  const birthdayWords = (b) => birthdays.who(b);

  //: A phone's whole month is the target (its days are under 24px): the day the finger landed on is the one opened.
  function pressedDay(event) {
    const grid = event?.target.closest("section")?.querySelector(".timeline-cal-yeargrid");
    const box = grid?.getBoundingClientRect();
    if (!box || !event.clientY || event.clientY < box.top || event.clientY > box.bottom) return null;
    const away = (cell) => {
      const at = cell.getBoundingClientRect();
      return Math.hypot(event.clientX - at.x - at.width / 2, event.clientY - at.y - at.height / 2);
    };
    return [...grid.querySelectorAll("[data-day]")].sort((a, b) => away(a) - away(b))[0]?.dataset.day;
  }

  function openMonth(first, event) {
    timelineCal.stepped = false;
    const kept = timelineCal.focus.slice(0, 7) === first.slice(0, 7) ? timelineCal.focus : first;
    timelineCal.focus = pressedDay(event) || kept;
    timelineCal.parts.span("month");
  }

  function monthOf(first, days, look, focus) {
    const box = document.createElement("section");
    box.className = "timeline-cal-yearmonth";
    const start = timelineCalDate(first);
    const count = new Date(start.getFullYear(), start.getMonth() + 1, 0).getDate();
    const keys = Array.from({ length: count }, (_, i) => timelineDayShift(first, i));
    const rows = keys.flatMap((key) => days.get(key)?.rows || []);
    const words = `${MONTH.format(start)} ${start.getFullYear()}`;
    const lead = rows.length ? leading(rows, look.group, look.only, look.order) : "";
    const how = look.weeks ? ", week by week" : "";
    const name = smallButton(MONTH.format(start), `Open ${words}${how}: ${facts(rows.length, lead)}`, (event) => openMonth(first, event));
    name.classList.add("timeline-cal-yearname");
    name.setAttribute("aria-label", name.title);
    const grid = document.createElement("div");
    grid.className = "timeline-cal-yeargrid";
    grid.setAttribute("role", "group");
    grid.setAttribute("aria-label", words);
    if (look.phone) grid.setAttribute("aria-hidden", "true");
    //: 2024-01-01 was a Monday: weekday letters in the reader's language.
    for (let i = 0; i < 7; i += 1) {
      const letter = Object.assign(document.createElement("span"), { className: "timeline-cal-yeardow", ariaHidden: "true" });
      letter.textContent = new Date(2024, 0, 1 + i).toLocaleDateString(undefined, { weekday: "narrow" });
      grid.appendChild(letter);
    }
    keys.forEach((key, i) => {
      const cell = dayCell(key, days.get(key), look, key === focus);
      if (!i) cell.style.gridColumnStart = String(((start.getDay() + 6) % 7) + 1);
      grid.appendChild(cell);
    });
    box.append(name, grid);
    return box;
  }

  //: Kinds left out in Options: photos are off until chosen, so their absence hides nothing.
  const narrowed = () => {
    const kinds = timelineCal.only ? [timelineCal.only] : timelineKindChoice();
    return TIMELINE_KINDS.some((kind) => kind.key !== "photo" && !kinds.includes(kind.key));
  };

  //: The year in one line: how many days hold something, and the fullest of them. The bar above has the count.
  function summary(first, last, days) {
    const line = document.createElement("p");
    line.className = "timeline-cal-yearsum muted";
    let filled = 0;
    let best = ["", 0];
    for (const [key, day] of days) {
      if (key < first || key > last) continue;
      //: An event running on past midnight leaves an entry with nothing of its own on the second day.
      if (!day.rows.length) continue;
      filled += 1;
      if (day.rows.length > best[1] || (day.rows.length === best[1] && key > best[0])) best = [key, day.rows.length];
    }
    //: A year cut short has its early days unread, which must not pass for empty ones.
    const unread = timelineCal.readTo ? ` Too much to show at once: this starts at ${DAY.format(timelineCalDate(timelineCal.readTo))}.` : "";
    line.textContent = filled
      ? `${filled} ${filled === 1 ? "day" : "days"} with something.${best[1] > 1 ? ` The fullest: ${DAY.format(timelineCalDate(best[0]))}, with ${best[1]}.` : ""}${unread}`
      : `${timelineCal.rows.length || narrowed() ? "Nothing matches" : "Nothing here"} in ${first.slice(0, 4)}.${unread}`;
    return line;
  }

  //: The colours, named, and each one a filter: press Cooking to see when the year was about cooking.
  function key(names, look) {
    const row = document.createElement("div");
    row.className = "timeline-cal-yearkey";
    row.setAttribute("role", "group");
    row.setAttribute("aria-label", `${look.group === "category" ? "What the colours mean" : "The year's tags"}. Press one to see only its days`);
    const shown = allNames || names.length <= KEY_MAX + 1 ? names : names.filter(([name], i) => i < KEY_MAX || name === look.only);
    shown.forEach(([name, count], i) => {
      const chip = document.createElement("button");
      chip.type = "button";
      const on = look.only === name;
      chip.className = `library-chip${on ? " active" : ""}`;
      chip.title = on ? "Show every day again" : `Show only ${name}`;
      chip.dataset.calAct = `key${i}`;
      chip.setAttribute("aria-pressed", String(on));
      if (look.group === "category") chip.append(categoryMark(name));
      chip.append(name, Object.assign(document.createElement("span"), { className: "library-chip-count", textContent: count }));
      chip.addEventListener("click", () => timelineShowOnly(on ? null : name));
      row.appendChild(chip);
    });
    if (shown.length < names.length || allNames && names.length > KEY_MAX + 1) {
      const more = smallButton(allNames ? "Fewer" : `${names.length - shown.length} more`, allNames ? "Show the largest only" : "Name every colour", () => {
        allNames = !allNames;
        paintTimelineCalendar();
      });
      more.dataset.calAct = "key-more";
      row.appendChild(more);
    }
    return row;
  }

  function grid(first, last, days) {
    const box = document.createElement("div");
    box.className = "timeline-cal-year";
    const group = $("timeline-group").value;
    const inYear = timelineVisibleRows(timelineCal.rows, null).filter((row) => {
      const at = timelineBucketKey(row.when, "day");
      return at >= first && at <= last;
    });
    const names = tally(inYear, group);
    const look = {
      group,
      only: names.some(([name]) => name === timelineFilter) ? timelineFilter : "",
      order: names.map(([name]) => name),
      today: timelineBucketKey(new Date(), "day"),
      //: Between a tablet and 1024 a month is drawn a week at a time (timeline-calendar.js), and the name says so.
      weeks: !window.matchMedia("(min-width: 1024px)").matches && window.matchMedia("(min-width: 768px)").matches,
      phone: !window.matchMedia("(min-width: 768px)").matches,
    };
    box.classList.toggle("by-month", look.phone);
    const months = document.createElement("div");
    months.className = "timeline-cal-yearmonths";
    const focus = timelineCal.parts.stop(first, last);
    for (let m = 1; m <= 12; m += 1) months.appendChild(monthOf(`${first.slice(0, 5)}${String(m).padStart(2, "0")}-01`, days, look, focus));
    const top = document.createElement("div");
    top.className = "timeline-cal-yeartop";
    if (names.length) top.append(key(names, look));
    top.append(summary(first, last, days));
    box.append(top, months);
    return box;
  }

  Object.assign(window, { timelineYear: { grid, tally, leading, level } });
})();
