// timeline-rows.js: a Timeline row's date column, out of timeline.js (its size cap).
// Also the span of days the strip covers (moved from the scrubber for its size cap).
// Classic script, loaded right after timeline.js (the `timeline` bundle, lazy-entries.js); everything else hangs on
// `timelineRowElement`; the shared names are `timelineDensitySpanOf` and `timelineEvent` (an event's row, for the feed,
// the calendar and the detail).
(() => {
  //: **An event is a reminder with an end, a place and people** (L-timeline-22, 23; TIMELINE_PLAN decision 27).
  //: One name for what the feed, the calendar and the detail share: the clock span, whether it is all day, what a move sends, where
  //: and with whom (a name with a page opens it; names only, no contact book).
  const timelineEvent = {
    //: An event (L-timeline-22, 23): where it ends, where, and who (names, each with its page's id when one exists).
    //: Whole days, or a day and more, are all day: only that has a last day in the feed. An evening past midnight is a clock's.
    facts(entry) {
      const [from, end] = [timelineRowMoment(entry), entry.end_at ? new Date(entry.end_at) : null];
      const allDay = Boolean(entry.all_day || (entry.event && end && (end - from >= 864e5 || reminderDueText.whole(from, end))));
      return {
        event: Boolean(entry.event), end, allDay, repeat: Boolean(entry.repeat),
        until: entry.event && !allDay ? null : entry.until || null,
        location: entry.location || "",
        people: Array.isArray(entry.people) ? entry.people : [],
      };
    },
    clock: (row, format = TIMELINE_ROW_TIME) => (row.allDay ? "All day" : row.event && row.end ? `${format.format(row.when)} to ${format.format(row.end)}` : format.format(row.when)),
    //: What a move sends beside the start: nothing, since the server keeps the length; the end it had, to go back; and an
    //: hour for a whole day dropped on an hour.
    shift(row, start) {
      const at = new Date(start);
      if (!row.end) return {};
      if (at.getTime() === row.when.getTime()) return { end_at: row.end.toISOString() };
      return at.getHours() && reminderDueText.whole(row.when, row.end) ? { end_at: new Date(at.getTime() + 36e5).toISOString() } : {};
    },
    line(row) {
      const start = reminderDueText.span(row.from || row.when, row.end);
      return row.location ? `${start}. At ${row.location}.` : `${start}.`;
    },
    people(people) {
      const line = document.createElement("div");
      line.className = "row timeline-row-actions";
      for (const person of people) {
        if (person.entity_id) line.appendChild(smallButton(`ph:user ${person.name}`, `Open the page for ${person.name}`, () => openEntityPage(person.entity_id)));
        else line.appendChild(Object.assign(document.createElement("span"), { className: "tag", textContent: person.name }));
      }
      return line;
    },
    //: Something still ahead with a contact in it leads to their page before you meet (contact-brief.js); `place` is
    //: where the buttons go, once the server has said who it is with.
    async meet(row, place) {
      //: One that says no end is an hour long, as the page itself counts it (`meeting_people.USUAL`).
      if (row.done || (row.end || new Date(+row.when + 36e5)) < new Date()) return;
      const { contacts = [] } = await apiJson(`/reminders/${row.id}/brief/contacts`, { silent: true }).catch(() => ({}));
      for (const who of contacts.slice(0, 3)) {
        place.append(smallButton(`ph:address-book Before you meet ${who.name}`, "What is open between you, the last time, and what to raise", () => (closeHelpPopovers(), openContact(who.id, "before"))));
      }
    },
  };

  function timelineDensitySpanOf(density, head = -Infinity) {
    const days = Object.keys(density);
    if (!days.length) return null;
    let newest = head;
    let oldest = Infinity;
    for (const day of days) {
      const at = new Date(`${day}T00:00:00`).getTime();
      if (Number.isNaN(at)) continue;
      if (at > newest) newest = at;
      if (at < oldest) oldest = at;
    }
    if (!Number.isFinite(newest) || !Number.isFinite(oldest)) return null;
    // A range of one day would divide by zero; a day is a day wide.
    const width = Math.max(newest - oldest, 86400000);
    return { newest, oldest: newest - width, width };
  }
  Object.assign(window, { timelineDensitySpanOf, timelineEvent });

  //: **When, beside the mark and before the title.** At the row's far end the
  //: date sat 1,200px from the title it dates (1440), so a week read as a flat
  //: list with a column of dates somewhere else. A day's rows share their date with
  //: the header above, so the row shows the time; a longer bucket shows the date,
  //: which the header no longer says, with today named.
  timelineRowElement.when = (row, density) => {
    const when = document.createElement("time");
    when.className = "timeline-row-when";
    when.dateTime = row.whenIso;
    const today = timelineBucketKey(row.when, "day") === timelineBucketKey(new Date(), "day");
    if (density === "full") {
      when.textContent = row.until ? `To ${TIMELINE_ROW_DAY.format(new Date(`${row.until}T00:00:00`))}` : row.allDay ? "All day" : timelineEvent.clock(row);
    } else {
      when.classList.toggle("is-today", today && !row.until);
      when.classList.toggle("is-repeat", density === "compact" && !!row.sameDay);
      when.textContent = row.until ? TIMELINE_ROW_FULL_DATE.span(row.when, row.until) : today ? "Today" : (density === "compact" ? TIMELINE_ROW_DAY.named : TIMELINE_ROW_DAY).format(row.when);
    }
    TIMELINE_ROW_FULL_DATE.name(when, row);
    return when;
  };

  //: A list that dates its rows by the day still says at what time a reminder or a meeting is: that is the fact it is for.
  timelineRowElement.clock = (row, density) => {
    if (density === "full" || row.allDay || row.until || !(row.kind === "reminder" || row.placedBy === "meeting")) return null;
    const clock = document.createElement("span");
    clock.className = "timeline-row-clock";
    clock.textContent = timelineEvent.clock(row);
    return clock;
  };

  //: Which rows share the day of the row above: a week's list prints each day
  //: once, at its first row. A span keeps its own dates, so the row under it says its day again.
  timelineRowElement.markDays = (rows) => {
    let last = "";
    for (const row of rows) {
      const key = timelineBucketKey(row.when, "day");
      row.sameDay = key === last && !row.until;
      last = row.until ? "" : key;
    }
  };

  //: **Tab lands on the first row in view, not on the newest one** (design review 2026-12-22: the feed opens at today,
  //: 470px down on a notebook with days to come, and Tab threw it back to the top). Read once a scroll has settled.
  timelineRowElement.stopInView = () => {
    const pane = $("timeline-scroll");
    if (!pane.clientHeight || pane.contains(document.activeElement)) return;
    const top = pane.getBoundingClientRect().top + 48; // under the bucket's sticky head
    const row = [...pane.querySelectorAll(".timeline-row")].find((el) => el.getBoundingClientRect().bottom > top);
    timelineRowElement.stopKey = pane.scrollTop ? row?.dataset.key : null;
    applyTimelineRowTabOrder();
  };
  //: **The first row whole under the stuck head says its day** though a row above it, scrolled off, said it first
  //: (L-timeline-3160): a week's list began with a blank date column. Marked once a scroll has settled.
  timelineRowElement.leadDay = () => {
    const pane = $("timeline-scroll");
    if (!pane.clientHeight || timelineViewMode() !== "feed") return;
    const head = pane.querySelector(".timeline-bucket-head")?.offsetHeight || 0;
    //: The date's own line, not the row: a compact row's padding passes under the head with the day still whole.
    const top = pane.getBoundingClientRect().top + head;
    const day = [...pane.querySelectorAll(".timeline-row > .timeline-row-when")].find((el) => el.getBoundingClientRect().top >= top);
    const old = pane.querySelector(".timeline-row-when.is-lead");
    if (old === day) return;
    old?.classList.remove("is-lead");
    day?.classList.add("is-lead");
  };
  //: The row Today means in a date-sorted table: newest first, the first that
  //: has reached today (the days ahead are above it); oldest first, the first
  //: from today on. Failing that, the one nearest it.
  timelineRowElement.todayRow = (sorted, dir, now = new Date()) => {
    const day = new Date(now);
    day.setHours(0, 0, 0, 0);
    if (dir !== "asc") day.setDate(day.getDate() + 1);
    return sorted.find((row) => (dir === "asc" ? row.when >= day : row.when < day)) || sorted[sorted.length - 1] || null;
  };

  //: The table's half of Today (audit b3: a phone opens on the table, and it
  //: opened months ahead). `sorted` is the table's own order, by date.
  timelineRowElement.tableToToday = (sorted, dir) => {
    const found = timelineRowElement.todayRow(sorted, dir);
    const tr = found && timelineRowByKey(found.key);
    if (!tr) return null;
    const box = $("timeline-scroll");
    const head = $("timeline-table-head").offsetHeight;
    //: Twice, as the feed does: the shells scrolled past change height when built.
    const gap = () => tr.getBoundingClientRect().top - box.getBoundingClientRect().top - head;
    box.scrollTop += gap();
    box.scrollTop += gap();
    return tr;
  };
  onSurface("timeline", () => {
    $("timeline-scroll").addEventListener("scrollend", () => {
      timelineRowElement.leadDay();
      timelineRowElement.stopInView();
    }, { passive: true });
  });
})();
