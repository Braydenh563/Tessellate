// timeline-cal-holidays.js: public holidays on the Timeline's calendar (L-timeline-18)
// Loaded by timeline-calendar.js at each paint (once per page); the server reads
// the locale's region (`GET /timeline/holidays`, `ai/recognise_holidays.py`).

(() => {
  //: The public holidays of the window, by day: the locale's own country (the server reads the region), none on a
  //: failed read (a holiday is a hint, never a reason to show the calendar broken).
  async function load(first, last) {
    try {
      const body = await apiJson(`/timeline/holidays?start=${first}&end=${last}&locale=${encodeURIComponent(navigator.language || "")}`);
      return Object.fromEntries((body.holidays || []).map((h) => [h.day, h.name]));
    } catch {
      return {};
    }
  }

  //: A day cell's holiday name, ellipsised by the cell and whole in its tooltip.
  function mark(name) {
    const mark = document.createElement("span");
    mark.className = "timeline-cal-holiday";
    mark.textContent = name;
    mark.title = `${name}, a public holiday`;
    return mark;
  }

  //: The agenda's holidays: one line a day above the feed, none when the window has none.
  function list() {
    const keys = Object.keys(timelineCal.holidays).sort();
    if (!keys.length) return null;
    const list = document.createElement("ul");
    list.className = "timeline-cal-holidays";
    list.setAttribute("aria-label", "Public holidays");
    for (const key of keys) {
      const line = document.createElement("li");
      line.textContent = `${TIMELINE_CAL_SHORT.format(timelineCalDate(key))}: ${timelineCal.holidays[key]}`;
      list.appendChild(line);
    }
    return list;
  }

  window.timelineHolidays = { load, mark, list };
})();
