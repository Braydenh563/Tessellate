// notes-sidebar.js: the category list's draw (`drawSidebar`, with `sidebarRovingRows` and `markSidebarRowCurrent`).
// Moved out of notes-list.js (LEDGER L-world-class-810) to come off the boot file: lazy, the `notesSidebar`
// bundle with a stand-in for `drawSidebar` in lazy-entries.js. `renderSidebar` (notes-list.js) keeps the
// "owed while the tab is hidden" guard, so the file is fetched only when a list is really drawn; nobody
// reads a return value.

(() => {
//: **A category row's press**: filter the list to it (clearing the Drafts and Favourites filters) and bring the
//: list on screen. Lifted out of `drawSidebar` for the size cap; the row itself is still built there.
//: The sidebar's own query rows (Meetings, Private): one choice among the rows, so a category, All, Drafts or
//: Favourites press drops them from the box (L-ui-modernisation-323: Private then All lit both rows).
const SIDEBAR_QUERIES = ["tag:meeting", "is:private"];
function clearSidebarQuery(all) {
  if (!all && !SIDEBAR_QUERIES.includes(noteSearch)) return;
  noteSearch = "";
  const box = $("note-search");
  if (box) box.value = "";
  $("save-search")?.classList.add("hidden");
  notesCurrentPage = 1;
}
function sidebarPickCategory(category) {
  clearSidebarQuery(!category);
  activeCategory = category;
  draftsOnly = false; // exclusive with the Drafts filter below
  favouritesOnly = false; // and with Favourites, for the same reason
  // The list this filters lives in the "browse" sub-tab, and the sidebar
  // is visible from all four, so picking a category while writing a note
  // or asking a question filtered a list that was `display: none`, and the
  // click appeared to do nothing at all. Reported. The same fix
  // `flashEntry` already carries for jumping to a note, for the same
  // reason: a sidebar that is always on screen must be able to bring the
  // thing it controls on screen with it.
  showNotesSection("browse");
  renderSidebar();
  renderEntries();
}

function drawSidebar() {
  // Categories + counts are derived from the loaded entries, the
  // simplest thing that works; no extra endpoint needed yet.
  // Drafts only belong in the Drafts row (user-reported: they were still
  // showing under All/category counts, undercutting the point of a
  // separate section): until saved as a real note, a draft doesn't count.
  const counts = new Map();
  //: Every category the notebook has, not only the ones a loaded note is in:
  //: one made in Manage categories was in the panel and nowhere else
  //: (INBOX 432). Uncategorised only while something is in it.
  for (const name of categoryMeta.keys()) if (name !== "Uncategorised") counts.set(name, 0);
  for (const entry of allEntries) {
    if (!noteListed(entry)) continue;
    for (const name of [entry.category, ...(entry.also_in || [])]) counts.set(name, (counts.get(name) || 0) + 1);
  }

  const ul = $("category-list");
  ul.replaceChildren();

  const addRow = (label, count, category) => {
    const li = document.createElement("li");
    //: "All" is the row for no filter at all, so it is not lit while Drafts
    //: or Favourites is (INBOX 432: two rows looked chosen at once).
    if (category === activeCategory && !draftsOnly && !favouritesOnly && !SIDEBAR_QUERIES.includes(noteSearch)) markSidebarRowCurrent(li);
    //: The row a carried note is dropped on (obj-carry.js `OBJ_FILE_DESTS`).
    if (category && category !== "Uncategorised") li.dataset.category = category;
    const name = document.createElement("span");
    name.className = "category-name";
    //: Every name on one edge (INBOX 437 (4)): All takes a glyph as Drafts
    //: does, a category its colour dot, as on a note's own chip.
    if (!category) setLabel(name, `ph:stack ${label}`);
    else {
      name.textContent = label;
      name.prepend(categoryMark(category, "ph category-row-dot ph-lead"));
    }
    name.title = label;
    const badge = document.createElement("span");
    badge.className = "count";
    badge.textContent = drawSidebar.counted(count);
    li.append(name, badge);
    li.addEventListener("click", () => sidebarPickCategory(category));

    // Rename/delete for real categories only, "All" is a filter, and
    // Uncategorised is where notes land when a category goes away.
    const meta = category ? categoryMeta.get(category) : null;
    //: Round 9 (INBOX 431 (e)): the row's ⋯ is the Manage categories panel's
    //: own menu (Rename, Merge into, Split, Delete, the panel), where two
    //: bare buttons were; and every real category takes a dropped note.
    if (meta && category !== "Uncategorised") {
      const actions = document.createElement("span");
      actions.className = "category-actions";
      const menu = kebabMenu(categoryMenuItems(meta), `Actions for ${category}`);
      menu.addEventListener("click", (event) => event.stopPropagation());
      actions.appendChild(menu);
      li.appendChild(actions);
    }
    if (category) wireCategoryDropTarget(li, category);
    wireSidebarRowKeys(li);
    ul.appendChild(li);
  };

  addRow("All", allEntries.filter(noteListed).length, null);

  const filterRow = (...args) => drawSidebar.filterRow(ul, ...args);
  const toggleFilter = drawSidebar.toggleFilter;

  // Drafts: a filter row beside the categories, always shown (even at 0) so it stays findable.
  filterRow("ph:pencil-simple-line Drafts", allEntries.filter((e) => e.is_draft).length, draftsOnly, "", toggleFilter(true));

  // **Favourites**: built like Drafts, over the pinned notes (see `favouritesOnly`); no second place to star.
  filterRow(
    "ph:star Favourites",
    allEntries.filter((e) => e.pinned && noteListed(e)).length,
    favouritesOnly,
    "Your favourites, which also sit at the top of every list",
    toggleFilter(false)
  );

  //: **Meetings** (INBOX 644: "tucked away"; the Library had a Meetings chip,
  //: the Notes tab nothing). Over what every meeting already carries, the
  //: `meeting` tag (`entry/meetings.py`), so the filter is `tag:meeting` in
  //: the box, visible and editable as a tag chip's is. Always shown, so it is
  //: there to find before the first meeting.
  //: **Private** (INBOX 1695 c) is the same shape over `is:private`.
  const queryRow = (label, keep, query, title) =>
    filterRow(label, allEntries.filter((e) => keep(e) && noteListed(e)).length, noteSearch === query && !draftsOnly && !favouritesOnly, title, () => filterNotesBy(query));
  queryRow("ph:users-three Meetings", (e) => e.tags.includes("meeting"), "tag:meeting", "").classList.add("category-meetings-row");
  queryRow("ph:lock Private", (e) => e.is_private, "is:private", "");
  //: Tags, beside Drafts and Favourites (INBOX 432): a place like them, so a press opens it to the tags most used
  //: (sidebar-more.js, L-general-4620); its last row is the manager, the sheet of every tag.
  const sheetRow = (...args) => drawSidebar.sheetRow(ul, ...args);
  sheetRow("ph:hash Tags", "Your most used tags, and every tag to rename, merge or remove", () => foldSide("tags")).dataset.row = "tags";
  //: Groups of notes gathered by hand (L-world-class-172), a sheet too.
  sheetRow("ph:folders Groups", "Notes you gathered by hand, apart from categories and tags", () => openNoteGroupsSheet());

  //: One order everywhere a list of categories is shown: by name, ignoring
  //: case and accents, numbers in number order (INBOX 432: a bare `.sort()`
  //: put "Zebra" before "alpha" and "Émigré" last).
  for (const [category, count] of [...counts.entries()].sort((a, b) => compareCategoryNames(a[0], b[0]))) {
    addRow(category, count, category);
  }
  //: **The bin, last and quiet** (a tester looked here for a binned note; it was four presses away through the Library).
  sheetRow("ph:trash Bin", "Notes you have binned, to restore or delete for good", () => revealFeature("library-bin")).classList.add("category-bin-row");
  sidebarRovingRows(ul);
  foldSide();
  for (const anchor of [$("capture-defaults"), document.querySelector('#tab-notes #capture-card [data-cc="status"]')]) if (anchor) drawSidebar.viewChip(anchor);
}

//: **A new note belongs where you are looking** (L-general-4653): the open category, `tag:` search or Favourites is
//: preset on both composers as a chip after `anchor`; pressing it takes it off until the view changes.
drawSidebar.viewChip = (anchor) => {
  const tag = /^tag:"?([^"]+?)"?$/.exec(noteSearch.trim())?.[1];
  const view = activeCategory && activeCategory !== "Uncategorised" ? { category: activeCategory }
    : favouritesOnly ? { pinned: true } : tag ? { tag } : null;
  const key = view ? JSON.stringify(view) : "";
  if (drawSidebar.viewOff !== key) drawSidebar.viewOff = null;
  let item = anchor.previousElementSibling;
  if (!item?.classList.contains("note-view-chip")) item = null;
  if (!key || drawSidebar.viewOff === key) return item?.remove();
  if (item?.dataset.view === key) return;
  item?.remove();
  const name = view.category ? `In ${view.category}` : view.tag ? `Tagged ${view.tag}` : "In Favourites";
  item = chip(`ph:x ${name}`, "tag note-view-chip", () => {
    drawSidebar.viewOff = key;
    item.remove();
  });
  item.dataset.view = key;
  item.title = "From the open view. Press to remove.";
  item.setAttribute("aria-label", `${name}. Remove`);
  anchor.before(item);
};

//: What the chip says a save should carry. Off the Notes tab (the dashboard's bar) there is none.
drawSidebar.viewTaken = (anchor) => {
  const item = anchor.previousElementSibling;
  if ($("tab-notes").classList.contains("hidden") || !item?.classList.contains("note-view-chip")) return {};
  return JSON.parse(item.dataset.view);
};

//: **One shape for the rows that are not categories** (Drafts, Favourites,
//: Meetings): a glyph and a name, a count, the current one marked, a press
//: that filters. Three hand-built copies of these eleven lines were how the
//: second and third came to exist; INBOX 644's Meetings made it a helper.
drawSidebar.filterRow = (ul, label, count, current, title, run) => {
  const li = document.createElement("li");
  li.className = "category-drafts-row";
  if (current) markSidebarRowCurrent(li);
  wireSidebarRowKeys(li);
  const name = document.createElement("span");
  name.className = "category-name";
  setLabel(name, label);
  const badge = document.createElement("span");
  badge.className = "count";
  badge.textContent = drawSidebar.counted(count);
  li.append(name, badge);
  if (title) li.title = title;
  li.addEventListener("click", run);
  ul.appendChild(li);
  return li;
};
//: Notes that could not be read are not none (L-general-4810): no number, while the list beside it offers Try again.
//: No figure for zero (DESIGN.md, "Numbers"): an empty row says so by being bare.
drawSidebar.counted = (count) => (loadEntries.failed && !allEntries.length ? "" : count || "");
drawSidebar.toggleFilter = (drafts) => () => {
  clearSidebarQuery(false);
  if (drafts) draftsOnly = !draftsOnly;
  else favouritesOnly = !favouritesOnly;
  if (drafts) favouritesOnly = false;
  else draftsOnly = false;
  activeCategory = null;
  showNotesSection("browse");
  renderSidebar();
  renderEntries();
};

drawSidebar.sheetRow = (ul, label, title, open) => {
  const row = document.createElement("li");
  row.className = "category-drafts-row";
  const name = document.createElement("span");
  name.className = "category-name";
  setLabel(name, label);
  row.append(name);
  row.title = title;
  row.addEventListener("click", open);
  wireSidebarRowKeys(row);
  ul.appendChild(row);
  return row;
};
drawSidebar.pick = sidebarPickCategory;
drawSidebar.queries = SIDEBAR_QUERIES;

//: **One tab stop for the whole category list** (UX1: 62 stops for 31
//: categories, every name and then its ⋯, before the first note). The row that
//: is current (else the first) is the stop; the arrows, Home and End walk the
//: rows (`wireSidebarRowKeys`), and the right arrow reaches a row's ⋯, which
//: is also on Shift+F10 and the context key like every row menu. The stop
//: follows focus, so Tab back into the list lands where it left.
function sidebarRovingRows(ul) {
  ul.setAttribute("role", "tree");
  ul.setAttribute("aria-label", "Notes filters and categories");
  const rows = [...ul.children];
  const stop = rows.find((li) => li.getAttribute("aria-current") === "true") || rows[0];
  for (const li of rows) {
    li.tabIndex = li === stop ? 0 : -1;
    for (const button of li.querySelectorAll(".category-actions button")) button.tabIndex = -1;
  }
  if (ul.dataset.roving) return;
  ul.dataset.roving = "1";
  ul.addEventListener("focusin", (event) => {
    const row = event.target.closest?.("#category-list > li");
    if (!row) return;
    for (const li of ul.children) li.tabIndex = li === row ? 0 : -1;
  });
}

function markSidebarRowCurrent(li) {
  li.classList.add("active");
  li.setAttribute("aria-current", "true");
}

  window.drawSidebar = drawSidebar;
})();
