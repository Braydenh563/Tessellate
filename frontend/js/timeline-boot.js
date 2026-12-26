// timeline-boot.js: the date helpers of timeline.js that eager files and early lazy bundles (a note card's day
// pair, quick add, the graph popup) call for a value (L-general-153). timeline.js and timeline-scrubber.js are
// lazy (bundle `timeline`, lazy-entries.js) and arrive with the Timeline tab.

//: **The buckets are computed here, not fetched.** `/timeline` labels every
//: entry with a bucket for the `scale` it was asked for, which made a change
//: of scale a round trip, and made "auto" impossible: the rule for auto is a
//: count of what is in range, which is only known once the range has arrived.
//: Bucketing from the row's own moment instead makes Day/Week/Month/Year a
//: repaint (measured at 0 requests), and keeps one definition of "which week
//: is this" rather than one here and one in Python.
//:
//: Monday starts the week, matching `routes_timeline.py`'s `weekday()`, so the
//: two agree for as long as the endpoint's own labels are still read by
//: anything.
function timelineBucketKey(when, scale) {
  const day = new Date(when.getTime());
  day.setHours(0, 0, 0, 0);
  if (scale === "week") day.setDate(day.getDate() - ((day.getDay() + 6) % 7));
  if (scale === "month") day.setDate(1);
  if (scale === "year") {
    day.setMonth(0);
    day.setDate(1);
  }
  return `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, "0")}-${String(
    day.getDate()
  ).padStart(2, "0")}`;
}

//: The day `delta` days from `key`, as a key. Local time, like every other
//: bucket key here; `setDate` carries over month ends and clock changes.
function timelineDayShift(key, delta) {
  const day = new Date(`${key}T00:00:00`);
  day.setDate(day.getDate() + delta);
  return timelineBucketKey(day, "day");
}

// A date with no time, in the reader's locale. Used where a full timestamp is
// noise: a card header, a tooltip's second line.
function shortDate(iso) {
  const date = parseServerTime(iso) || new Date(iso);
  return Number.isNaN(date.getTime())
    ? ""
    : date.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}
