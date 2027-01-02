// page-park.js: each tab's page built, drawn and laid out at idle, so its first press only shows it. After page-ahead.js.

{
  //: **The tab pages wait laid out** (L-general-13000): the first press on a tab styled, laid out and drew a page the browser had
  //: never seen, tasks of 125 to 200 ms at 4x CPU with 3,000 notes, after a pointer that gave no notice (a tap, a key, a fast
  //: hand). In idle slots after the first page is up each page is built, stands where the page on screen does as `.page-ahead`,
  //: and draws what it opens with; `.page-parked` then keeps its style and layout while nothing of it is painted, focused or
  //: read out (`content-visibility: hidden`). Until its first press alone: a page left goes to `display: none` as before.
  const park = (pageArrives.park = { pages: ["notes", "library", "chat", "timeline", "graph"], busy: 0 });
  //: An idle slot with room in it, four short ones let by at most, so a page that is never still gets there too.
  park.slot = (spare = 8) => new Promise((go) => {
    let short = 0;
    const ask = () => (window.requestIdleCallback ? requestIdleCallback((d) => (d.didTimeout || d.timeRemaining() >= spare || ++short > 4 ? go() : ask()), { timeout: 2000 }) : setTimeout(go, 50));
    ask();
  });
  const waits = (page) => page.classList.contains("hidden") && !document.hidden;
  //: Reading a box inside it settles the page there and then: skipped, it would be left for the press. A row the list skips
  //: until it is near the screen is settled by one inside the row, four to a slot.
  park.settle = async (page) => {
    (page.lastElementChild || page).getBoundingClientRect();
    const rows = [...page.querySelectorAll("#entry-list > li:not(.row-shell), #library-grid > *")];
    while (rows.length) {
      await park.slot(20);
      if (!waits(page)) return;
      for (const row of rows.splice(0, 4)) row.lastElementChild?.getBoundingClientRect();
    }
  };
  //: What a page opens with, drawn while it waits; the press then finds it as a second visit does. Notes at idle; the Library
  //: once the pointer or the focus reaches its tab, for its code and its data are fetched on intent, never in idle (L-general-154).
  park.draws = {
    notes: async () => {
      if (!entriesComplete || !(await ensureModule("entryCard")) || !(await ensureModule("notesSidebar"))) return;
      await park.slot(20);
      const list = $("entry-list");
      if (!waits($("tab-notes"))) return;
      if (window.notesSidebarOwed) (window.notesSidebarOwed = false, drawSidebar());
      if (list.dataset.stale) await renderEntries();
      await renderNotesRail.arrive();
      return !list.dataset.stale;
    },
    library: async () => {
      if (!(await ensureModule("libraryList"))) return;
      lazyTabsReady.add("libraryList");
      await park.slot(20);
      if (!waits($("tab-library"))) return;
      await loadLibrary();
      //: As far as the list fills itself once shown: a screen, and 600px under it.
      const more = () => listWindows.get($("library-grid"));
      while (waits($("tab-library")) && more()?.sentinel.getBoundingClientRect().top < innerHeight + 600) (more().buildNext(), await park.slot());
      return true;
    },
  };
  //: Drawn whole, it comes at its press as a page seen before does: in the next frame, with no hold and no outline.
  park.draw = async (name, page) => (await park.draws[name]?.()) && waits(page) && (page.dataset.arrived = "1");
  //: A skipped page's boxes report to no size observer, so its bars were fitted after it showed (Notes' own went from two rows to
  //: one, 36px, with the list under it): it stands two frames unskipped first, clipped as a hovered one is.
  park.air = async (page) => {
    page.classList.remove("page-parked");
    await new Promise((go) => afterFrames(go, 2));
    await park.slot(20);
    if (!waits(page)) return;
    page.classList.add("page-parked");
    await park.settle(page);
  };
  park.near = (name, page) => {
    if (!page?.classList.contains("page-parked") || page.dataset.arrived || park.near[name] || !park.draws[name]) return;
    park.near[name] = park.draw(name, page).then((drawn) => drawn && waits(page) && park.air(page)).catch(() => {}).finally(() => delete park.near[name]);
  };
  park.one = async (name) => {
    const page = $(`tab-${name}`), on = document.querySelector(".tab-page:not(.hidden)");
    if (!page || !on || !waits(page)) return;
    const built = await SURFACES.whole(name, park.slot);
    while (built?.late?.length) (SURFACES.late(built, 1), await park.slot());
    await park.slot(20);
    if (!waits(page) || pageArrives.ahead.of === page) return;
    pageArrives.box(page, document.querySelector(".tab-page:not(.hidden)").getBoundingClientRect());
    page.classList.add("page-ahead", "page-parked");
    await park.settle(page);
    if (name === "notes") await park.draw(name, page);
    await park.slot(20);
    if (waits(page)) await park.air(page);
  };
  //: A note saved elsewhere owes the list a draw (`renderEntriesWhenShown`): it is drawn here again, not in the press.
  park.owed = () => {
    const page = $("tab-notes");
    clearTimeout(park.busy);
    park.busy = setTimeout(() => waits(page) && page.classList.contains("page-ahead") && park.draw("notes", page).then(() => waits(page) && park.air(page)), 300);
  };
  //: What dirties a waiting page after it was settled (a sheet that came with another page, a filing offer drawn late) is
  //: settled here, a page to a slot, or its first press would pay for it.
  park.again = async () => {
    if (park.again.on) return void (park.again.on = 2);
    do {
      park.again.on = 1;
      for (const page of document.querySelectorAll(".page-parked.hidden")) (await park.slot(20), page.matches(".page-parked.hidden") && (await park.settle(page)));
    } while (park.again.on === 2);
    park.again.on = 0;
  };
  park.all = async () => {
    document.addEventListener("load", (e) => e.target.rel === "stylesheet" && park.again(), true);
    for (const name of park.pages) await park.one(name).catch((error) => console.error(error));
    await park.again();
  };
  document.addEventListener("focusin", (event) => {
    const name = event.target?.closest?.("#tab-bar [data-tab]")?.dataset.tab;
    if (name) park.near(name, document.getElementById(`tab-${name}`));
  });
}
