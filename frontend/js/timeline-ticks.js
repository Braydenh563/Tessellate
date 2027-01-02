// timeline-ticks.js: year and month labels beside the Timeline's density strip
// (TIMELINE_PLAN 10 row 6, VC2). Lazy: `drawTimelineScrubber` (timeline.js)
// asks for it once the strip shows, and it fetches d3 itself, so the boot
// carries no d3 and no label code. The strip is linear in time (newest at the
// top), which is what a time scale is: d3's `scaleTime` puts the ticks, its
// intervals choose how coarse they are, `timeFormat` writes them.
//
// A label is drawn only when there is room for it. The step (day, week,
// month, year) is the finest whose ticks sit at least `TIMELINE_TICK_GAP`
// pixels apart on a strip of this height, so two labels never share a line
// whatever the span: a week of notes reads in days, fourteen months in months,
// a decade in years. Without d3 (the file blocked or offline), the strip is
// what it was: a shape with no labels.

//: A label's line (`--text-sm`, about 11 px) and some air; the months of a
//: 28-day February against a 31-day July differ by 10%, so the gap is chosen
//: with that already taken off: the closest two ticks still clear 12 px.
(() => {
  const TIMELINE_TICK_GAP = 28;
  //: Hold the first and last label off the strip's ends, where half of it would
  //: be cut by the rounded corner.
  const TIMELINE_TICK_EDGE = 7;
  //: The d3 formats (built once, d3 loads lazily) and the plan last drawn.
  //: `height` is the strip's, as the observer last told us (`null` before it has).
  const timelineTickCache = { formats: null, key: "", height: null };

  //: The steps, finest first, each with the days one tick stands for (the
  //: nominal length, to choose by) and d3's interval (to place by).
  function timelineTickSteps() {
    return [
      { step: "day", days: 1, every: d3.timeDay.every(1) },
      { step: "week", days: 7, every: d3.timeMonday },
      { step: "month", days: 30.44, every: d3.timeMonth.every(1) },
      { step: "month", days: 91.3, every: d3.timeMonth.every(3) },
      { step: "month", days: 182.6, every: d3.timeMonth.every(6) },
      { step: "year", days: 365.25, every: d3.timeYear.every(1) },
      { step: "year", days: 730.5, every: d3.timeYear.every(2) },
      { step: "year", days: 1826, every: d3.timeYear.every(5) },
      { step: "year", days: 3652, every: d3.timeYear.every(10) },
    ];
  }

  //: The label of one tick, by the step it belongs to: the year on a year or a
  //: January, else the month; a week by its Monday and a day by its date, both
  //: with the month ("Oct 5"), since a strip of one week has no other month in
  //: view to say which.
  function timelineTickLabel(date, step) {
    timelineTickCache.formats ||= { y: d3.timeFormat("%Y"), m: d3.timeFormat("%b"), w: d3.timeFormat("%b %-d") };
    const f = timelineTickCache.formats;
    if (step === "year") return f.y(date);
    if (step === "month") return date.getMonth() === 0 ? f.y(date) : f.m(date);
    return f.w(date);
  }

  //: `span` is `timelineDensitySpan()`'s ({newest, oldest, width} in ms),
  //: `height` the strip's pixel height. Returns the step chosen and the ticks,
  //: top to bottom, each at its pixel `y` with its label and whether it is a
  //: month or year start (drawn heavier).
  function timelineTickPlan(span, height) {
    const steps = timelineTickSteps();
    const spanDays = span.width / 86400000;
    const chosen = steps.find((s) => (s.days / spanDays) * height >= TIMELINE_TICK_GAP) || steps[steps.length - 1];
    const scale = d3.scaleTime().domain([new Date(span.newest), new Date(span.oldest)]).range([0, height]);
    const ticks = scale
      .ticks(chosen.every)
      .map((date) => ({ date, y: Math.round(scale(date) * 10) / 10 }))
      .filter((t) => t.y >= TIMELINE_TICK_EDGE && t.y <= height - TIMELINE_TICK_EDGE)
      .sort((a, b) => a.y - b.y)
      .map((t) => ({
        y: t.y,
        label: timelineTickLabel(t.date, chosen.step),
        major: chosen.step === "year" || (chosen.step === "month" && t.date.getMonth() === 0) || (chosen.step === "day" && t.date.getDate() === 1),
      }));
    return { step: chosen.step, ticks };
  }

  //: Draws the labels for the strip as it is now, and again whenever its height
  //: changes (a window resize, the dock wrapping). A plan that has not changed
  //: is not redrawn: the strip repaints on every density read.
  //: Whether the labels are wanted (Options, Dates beside the strip): a
  //: remembered, per-viewer choice, on until turned off.
  function timelineTicksWanted() {
    try {
      return prefs.get("timeline-ticks", "1") !== "0";
    } catch {
      return true;
    }
  }

  // The node harness loads this file without a page, so the wiring waits for one.
  if (typeof document !== "undefined") {
    $("timeline-ticks-toggle").checked = timelineTicksWanted();
    $("timeline-ticks-toggle").addEventListener("change", (event) => {
      try {
        prefs.set("timeline-ticks", event.target.checked ? "1" : "0");
      } catch {
        /* private mode: the choice holds until the page closes */
      }
      timelineTickCache.key = "";
      timelineTicks();
    });
  }

  async function timelineTicks() {
    const strip = $("timeline-scrubber");
    if (!timelineTicksWanted()) {
      strip.querySelector(".timeline-ticks")?.remove();
      strip.classList.remove("has-ticks");
      return;
    }
    if (!strip.dataset.ticksWatched) {
      strip.dataset.ticksWatched = "1";
      //: The observer hands over the height free; `clientHeight` here laid the
      //: page out after the draw's writes (INBOX 1446).
      if (typeof ResizeObserver === "function") {
        new ResizeObserver((entries) => {
          timelineTickCache.height = entries[entries.length - 1].contentRect.height;
          timelineTicks();
        }).observe(strip);
      }
    }
    const [loaded] = await Promise.all([lazyScript("/vendor/d3.v7.min.js"), lazyScript("/css/timeline-ticks-lazy.css")]);
    const span = timelineDensitySpan();
    const height = timelineTickCache.height ?? strip.clientHeight;
    if (!loaded || !span || strip.classList.contains("hidden") || height < 60) return;
    const plan = timelineTickPlan(span, height);
    const key = `${plan.step}|${height}|${span.newest}|${span.width}`;
    if (key === timelineTickCache.key && strip.querySelector(".timeline-ticks")) return;
    timelineTickCache.key = key;
    let layer = strip.querySelector(".timeline-ticks");
    if (!layer) {
      layer = document.createElement("div");
      layer.className = "timeline-ticks";
      layer.setAttribute("aria-hidden", "true");
      strip.prepend(layer);
    }
    strip.classList.add("has-ticks");
    layer.replaceChildren(
      ...plan.ticks.map((tick) => {
        const el = document.createElement("span");
        el.className = tick.major ? "timeline-tick is-major" : "timeline-tick";
        el.textContent = tick.label;
        el.style.top = `${tick.y}px`;
        return el;
      }),
    );
  }

  //: **One soft shape down the right edge** (the owner, 2026-12-24: the strip was "looking worse"): a bar per slot was
  //: a ladder of hard blocks with gaps, an outlined step chart before it a broken line. Each slot leans on its
  //: neighbours (the highest of them, faded by distance, so a busy day keeps its full reach) and the edge is a curve
  //: through the slots over a thin rail. `shares` are square roots, so one busy day does not flatten the rest.
  const LEAN = [1, 0.72, 0.3, 0.08];
  function timelineStripShape(shares, step) {
    const x = shares.map((_, at) => {
      let reach = 0;
      for (let by = 1 - LEAN.length; by < LEAN.length; by += 1) reach = Math.max(reach, (shares[at + by] || 0) * LEAN[Math.abs(by)]);
      return 39 - reach * 35;
    });
    const mid = (at) => (at + 0.5) * step;
    let d = `M 40 0 H ${x[0].toFixed(1)}`;
    //: Each slot is the curve's handle and the points between slots are on it, so a slope is a slope, not a stair.
    for (let at = 0; at < x.length - 1; at += 1) {
      d += ` Q ${x[at].toFixed(1)} ${mid(at).toFixed(1)} ${((x[at] + x[at + 1]) / 2).toFixed(1)} ${((at + 1) * step).toFixed(1)}`;
    }
    return `${d} V ${(x.length * step).toFixed(1)} H 40 Z`;
  }

  //: The density strip (`drawTimelineScrubber`, timeline.js, asks for this
  //: file and then this): moved from the boot with its labels, for the boot
  //: JS cap (INBOX 1316).
  function drawTimelineStrip() {
    const strip = $("timeline-scrubber");
    const span = timelineDensitySpan();
    // One slot per band of time, filled with everything written inside it: the
    // strip is a shape, not a list of days, and 120 slots is about one per 8
    // pixels of a full-height strip.
    const slots = new Array(TIMELINE_SCRUBBER_SLOTS).fill(0);
    if (span) {
      for (const [day, count] of Object.entries(timelineDensity)) {
        const at = new Date(`${day}T00:00:00`).getTime();
        if (Number.isNaN(at)) continue;
        const fraction = (span.newest - at) / span.width;
        const slot = Math.min(TIMELINE_SCRUBBER_SLOTS - 1, Math.max(0, Math.round(fraction * (TIMELINE_SCRUBBER_SLOTS - 1))));
        slots[slot] += count;
      }
    }
    const peak = Math.max(...slots, 1);
    //: The shape decides, not the count: see the constants above. The slotting
    //: has to run first to ask the question at all, which is cheap (120 numbers
    //: over the days in range) and is the work this function was going to do
    //: anyway on every notebook large enough to draw.
    //: **The density strip** (TIMELINE_PLAN decision 7). The one thing the feed
    //: cannot show: how much was written across the *whole* range, including the
    //: pages that have not been fetched, so that six months of silence and the
    //: fortnight everything happened in are visible at a glance and one drag away.
    //: It is the only SVG left in the tab, and it is one path.
    //:
    //: **It hides when the shape it would draw says nothing**, which the plan
    //: asked to be measured rather than assumed (section 7: "it may read as noise
    //: and should hide below a threshold measured then"). It hid under 200 notes
    //: until 2026-09-20, and the measurement
    //: (`scratchpad/ui-sweeps/timelinedensity.js`, over a 2,000-note seed sliced
    //: into every size from 25 notes up, in both of the two shapes a notebook
    //: comes in) says a count is the wrong variable: it admits a notebook the
    //: strip cannot draw and hides one it can.
    //:
    //: - **A young notebook**, everything written in the last few weeks. The span
    //:   is the range, so 200 notes over 18 days fill 18 of the 120 slots and the
    //:   other 102 are empty: a comb of 18 teeth, which is the same complaint the
    //:   48-note seed earned, at the size that passed. 86% of the strip is either
    //:   empty or at the peak.
    //: - **An old, sparse notebook**, a few notes a month for years. 150 notes
    //:   fill 103 slots with a peak of 5, and that reads as a profile: 16% at an
    //:   extreme. The count rule hid it.
    //:
    //: So the test is on the drawn shape: enough slots carry something that the
    //: strip is not a comb, and the peak is deep enough that the bars differ at
    //: all (with a peak of 1 to 3 every bar is full, a third or two thirds, which
    //: is a bar code). Measured values: a fifth of the slots, and a peak of four.
    //: Both are read off the density of the **whole range**, not off what is
    //: loaded, so the strip does not appear halfway down a notebook that was
    //: always big enough.
    const minSlots = 24;
    const minPeak = 4;
    const show =
      span !== null &&
      slots.filter((count) => count > 0).length >= minSlots &&
      peak >= minPeak;
    strip.classList.toggle("hidden", !show);
    prefs.set("timeline-strip", show ? (timelineTicksWanted() ? "ticks" : "plain") : ""); //: held at the next opening (`timelineRecall.hold`)
    if (!show) return;
    const step = TIMELINE_SCRUBBER_HEIGHT / TIMELINE_SCRUBBER_SLOTS;
    $("timeline-density-path").setAttribute("d", timelineStripShape(slots.map((count) => Math.sqrt(count / peak)), step));
    timelineTicks();
    drawTimelineWindow();
  }
  Object.assign(window, { drawTimelineStrip });
})();
