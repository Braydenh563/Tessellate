// timeline-aside.js: the day beside the Timeline's feed on a wide window (L-general-5701): every item of the day in view,
// read in full by the feed's own `timelineRowDetail`. While it is open a row pressed in the feed opens here, not under itself.

(() => {
  const TIMELINE_ASIDE_KEY = "timeline-aside";
  //: Read at once; past these an item waits for its press, so a busy day is not thirty requests.
  const DAY_ITEMS_OPEN = 4;
  let scroller;
  let aside;
  const state = { rows: [], day: null, drawn: "", pinned: null, timer: 0, moved: false };
  const dayOf = (row) => timelineBucketKey(row.when, "day");

  //: Called by every paint with the rows on the page. The calendar is a day's page of its own.
  function sync(rows = state.rows) {
    state.rows = rows;
    pageAside.toggle(document.getElementById("timeline-aside-toggle"), TIMELINE_ASIDE_KEY, "The day beside the feed");
    const on = aside.wanted() && timelineViewMode() !== "calendar" && rows.length > 0;
    if (aside.show(on)) {
      const open = scroller.querySelector(".timeline-row[data-open], tr.timeline-row:has(+ .timeline-detail-row)");
      if (open) closeTimelineRow(open);
      if (!on) Object.assign(state, { day: null, drawn: "", pinned: null });
    }
    if (!on) return;
    if (!rows.some((row) => row.key === state.pinned)) state.pinned = null;
    //: The day already shown while it is on the page, else today or the newest day before it, else what is ahead.
    const today = timelineBucketKey(new Date(), "day");
    const kept = rows.some((row) => dayOf(row) === state.day);
    draw(kept ? state.day : dayOf(rows.find((row) => dayOf(row) <= today) || rows[0]));
  }

  function draw(day, key = null) {
    const rows = state.rows.filter((row) => dayOf(row) === day);
    const said = JSON.stringify(rows.map((row) => [row.key, row.title, row.snippet, row.done, row.words]));
    state.day = day;
    if (state.drawn !== day + said) {
      state.drawn = day + said;
      aside.name.textContent = aside.name.title = timelineBucketLabel(day, "day");
      aside.count.textContent = nounCount(rows.length, "item");
      aside.count.hidden = false;
      aside.body.replaceChildren(...rows.map(itemOf));
      rows.slice(0, DAY_ITEMS_OPEN).forEach((row, at) => (aside.body.children[at].open = true));
      //: Only a panel that was scrolled: the write lays the page out, right after the feed was drawn (74 + 31 ms at 4x, L-general-6451).
      if (state.moved) aside.el.scrollTop = 0;
      state.moved = false;
    }
    const item = key && [...aside.body.children].find((el) => el.dataset.key === key);
    if (!item) return;
    item.open = true;
    //: The panel's own scroll, never the page's.
    aside.el.scrollTop += item.getBoundingClientRect().top - aside.name.getBoundingClientRect().bottom - 16;
  }

  function itemOf(row) {
    const item = Object.assign(document.createElement("details"), { className: "page-aside-item" });
    item.dataset.key = row.key;
    const head = Object.assign(document.createElement("summary"), { className: "fold-summary" });
    const name = Object.assign(document.createElement("span"), { className: "ph-text", textContent: row.title });
    head.append(timelineRowElement.kindMark(row), name);
    head.title = row.title;
    const detail = Object.assign(document.createElement("div"), { className: "timeline-row-detail" });
    item.append(head, detail);
    item.addEventListener("toggle", () => item.open && !detail.childElementCount && openTimelineRowDetail(detail, row, true));
    return item;
  }

  function pick() {
    if (!aside.on || !scroller.offsetParent) return;
    const box = scroller.getBoundingClientRect();
    if (state.pinned) {
      const held = timelineOnScreenRow(state.pinned)?.getBoundingClientRect();
      if (held && held.bottom > box.top && held.top < box.bottom) return;
      state.pinned = null;
    }
    //: At its start the feed says today; further down, the row a third of the way into the view.
    if (scroller.scrollTop < 8) return;
    for (let step = 0; step < 6; step++) {
      const at = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 3 + step * 24)?.closest?.(".timeline-row");
      const row = at && scroller.contains(at) && state.rows.find((one) => one.key === at.dataset.key);
      if (row) return draw(dayOf(row));
    }
  }
  const timelineOnScreenRow = (key) => scroller.querySelector(`.timeline-row[data-key="${CSS.escape(key)}"]`);

  const day = {
    sync,
    //: A row pressed in the feed: its day, with that item open. False when there is no panel, and the row opens in place.
    open(row) {
      if (!aside.on) return false;
      state.pinned = row.key;
      draw(dayOf(row), row.key);
      return true;
    },
  };

  //: Waits for its page: the bundle it comes with can load before the page is built.
  onSurface("timeline", () => {
    scroller = document.getElementById("timeline-scroll");
    aside = pageAside({
      host: scroller.parentElement,
      id: "timeline-aside",
      title: "This day",
      key: TIMELINE_ASIDE_KEY,
      page: () => scroller,
      reading: 600,
      most: 720,
      back: () => focusTimelineRow(state.pinned || state.rows.find((row) => dayOf(row) === state.day)?.key),
      said: "The day is hidden. Options shows it again.",
      sync: () => sync(),
    });
    scroller.addEventListener("scroll", () => {
      clearTimeout(state.timer);
      if (aside.on) state.timer = setTimeout(pick, 200);
    }, { passive: true });
    aside.el.addEventListener("scroll", () => (state.moved = aside.el.scrollTop > 0), { passive: true });
    document.getElementById("timeline-aside-toggle")?.addEventListener("click", () => {
      aside.turn();
      document.getElementById("timeline-options-menu")?.removeAttribute("open");
    });
    pageAside.timeline = day;
  });
})();
