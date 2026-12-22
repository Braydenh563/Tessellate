// timeline-rows.js: a Timeline row's date column, out of timeline.js (its size cap).
// Classic script, loaded right after timeline.js (the `timeline` bundle, lazy-entries.js); everything hangs on
// `timelineRowElement`, so it adds no shared name.
(() => {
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
  onSurface("timeline", () => {
    $("timeline-scroll").addEventListener("scrollend", timelineRowElement.stopInView, { passive: true });
  });
})();
