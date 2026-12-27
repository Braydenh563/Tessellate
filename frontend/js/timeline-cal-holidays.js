// timeline-cal-holidays.js: public holidays on the Timeline's calendar (L-timeline-18)
// Loaded by timeline-calendar.js at each paint (once per page); the server reads
// the locale's region (`GET /timeline/holidays`, `ai/recognise_holidays.py`).

(() => {
  //: The public holidays of the window, by day: the locale's own country (the server reads the region), none on a
  //: failed read (a holiday is a hint, never a reason to show the calendar broken).
  async function load(first, last) {
    //: Birthdays ride the same read (L-general-4686): by day, beside the holidays.
    const born = (await lazyScript("/js/birthdays.js")) ? await birthdays.between(first, last) : [];
    timelineCal.birthdays = {};
    for (const b of born) (timelineCal.birthdays[b.day] ||= []).push(b);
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

  //: A phone's holidays and birthdays from the picked day to its month's end: one line a day under the month, or none.
  function list(from, to = `${from.slice(0, 7)}-31`) {
    const born = timelineCal.birthdays || {};
    const keys = [...new Set([...Object.keys(timelineCal.holidays), ...Object.keys(born)])].filter((key) => key >= from && key <= to).sort();
    if (!keys.length) return null;
    const list = document.createElement("ul");
    list.className = "timeline-cal-holidays";
    list.setAttribute("aria-label", "Public holidays and birthdays");
    for (const key of keys) {
      const line = document.createElement("li");
      line.append(`${TIMELINE_CAL_SHORT.format(timelineCalDate(key))}:`, ...(timelineCal.holidays[key] ? [` ${timelineCal.holidays[key]}`] : []), ...(born[key] || []).map((b) => birthdays.opener(b, birthdays.who(b))));
      list.appendChild(line);
    }
    return list;
  }

  window.timelineHolidays = { load, mark, list };
})();
