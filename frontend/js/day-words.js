// day-words.js: the day a log is headed by, for the Activity panel and the Library's Activity rows.
//: "Today", "Yesterday", a weekday, then the date, counted in local midnights.
function dayWords(seconds, now = new Date()) {
  const at = new Date(seconds * 1000);
  const midnight = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const days = Math.round((midnight(now) - midnight(at)) / 86400000);
  if (days <= 0) return "Today";
  if (days === 1) return "Yesterday";
  if (days < 7) return at.toLocaleDateString(undefined, { weekday: "long" });
  return at.toLocaleDateString(undefined, { day: "numeric", month: "long", ...(at.getFullYear() === now.getFullYear() ? {} : { year: "numeric" }) });
}
window.dayWords = dayWords;
