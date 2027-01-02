// blend-wall.js: the wall of subjects on Notes, for the blended design (blend.js calls it; loaded with it).
//
// **Every subject is a row of tiles, and the open one is a field of its own colour with its notes in it.** The rows are the
// app's own category list, moved here whole: their counts, menus, arrow keys, dropped notes and nesting stay its code. The
// field stands under the open row by `order` alone, so a redraw of the list never touches the notes, their scroll or a form.
(() => {
  const WAYS = "category-drafts-row";
  //: **A place's parts stand behind its name**, one spot on every page that has them: Notes at every width, the Library where
  //: its column has no room. The menu is the app's own tabs; what is chosen is what the name says.
  const PARTS = {
    notes: () => [[...document.querySelectorAll("#notes-subtabs > button")]],
    library: () => [[...document.querySelectorAll("#library-subtabs > button")], [...document.querySelectorAll('#library-filters > .library-chip:not(.is-empty, [data-kind="all"], [hidden])')]],
  };
  const parts = () => {
    const word = blend.el("span");
    const b = blend.el("button", "blend-part", word, blend.el("i", "ph ph-caret-down"));
    b.type = "button";
    b.setAttribute("aria-haspopup", "menu");
    const groups = () => PARTS[document.body.dataset.tab]?.() || [];
    const said = (tab) => (tab.id === "library-subtab-all" ? "Everything" : (tab.querySelector(":scope > span:nth-child(2)") || tab).textContent.trim());
    const icon = (tab) => tab.querySelector("i")?.className || `ph ph-${blend.wall.icons[tab.dataset.section || tab.id.replace("library-subtab-", "")] || "note"}`;
    //: A kind that only filters Everything is the one you are in, though the tab behind it is chosen too.
    const chosen = () => {
      const on = groups().map((tabs) => tabs.find((tab) => tab.classList.contains("active")));
      return on[0]?.id === "library-subtab-all" ? on[1] || on[0] : on[0];
    };
    //: Asking and writing are one step in from the notes, so there the name is the way back to them.
    const back = () => ["ask", "capture"].includes(chosen()?.dataset.section);
    b.addEventListener("click", () => {
      if ($("ask").classList.contains("is-past") && back()) return $("ask-history-toggle").click();
      if (back()) return showNotesSection("browse");
      const all = groups();
      blend.menu(b, (put, rule) => all.forEach((tabs, n) => (n && rule(), tabs.forEach((tab) => put(icon(tab), said(tab), tab)))));
      const at = all.flat().indexOf(chosen());
      document.querySelectorAll("#blend-more-menu > button, #blend-more-menu .menu-group > button")[at]?.setAttribute("aria-current", "page");
    });
    b.draw = () => {
      const tab = chosen();
      const out = back();
      b.classList.toggle("is-back", out);
      out ? b.removeAttribute("aria-haspopup") : b.setAttribute("aria-haspopup", "menu");
      word.textContent = out && $("ask").classList.contains("is-past") && chosen().dataset.section === "ask" ? "Ask" : !tab || out ? "Notes" : tab.id === "library-subtab-all" ? "Library" : said(tab);
      b.title = out ? `Back to ${word.textContent}` : document.body.dataset.tab === "library" ? "Every kind of thing" : "Every part of Notes";
    };
    b.draw();
    return b;
  };
  //: What the field says at its head: how many, or how many of them a search found.
  const count = () => {
    const found = /: (\d+ of \d+)$/.exec($("entries-heading-label")?.textContent || "");
    const own = noteWindow.items?.length ?? 0;
    return found ? `${found[1]} notes` : nounCount(own, "note");
  };
  //: **The wall's menu in its groups**: what is shown, what is changed, what is made, what is taken out, what was put away.
  //: What is wanted once in a while stands behind one row that says what it is, and one is open at a time.
  const GROUPS = [
    ["shown", "notes-rail-toggle", "notes-expand-all"],
    ["select-btn", "notes-tidy", "manage-categories-btn", "notes-manage-tags"],
    ["notes-open-archived", "notes-open-bin"],
    [["plus", "Start a note here", "capture-bar-input", "capture-bar-list", "capture-bar-picture"], ["export", "Save or print this list", "notes-download-listed", "notes-print-listed", "notes-web-listed"], ["rows", "How the list loads", "notes-page-size", "notes-refresh"]],
  ];
  const grouped = (list, own) => {
    if (list.querySelector(".blend-rule")) return;
    const rows = [...list.children];
    const help = rows.filter((row) => row.matches("[data-tucks='search-help'], .blend-ask-help"));
    const named = (id) => own[id] || rows.find((row) => row.id === id || row.dataset.tucks === id || row.querySelector(`:scope select#${id}`));
    const put = (id) => (Array.isArray(id) ? blend.fold(id[0], id[1], id.slice(2).map(named).filter(Boolean), "notes-menu") : named(id));
    for (const ids of GROUPS) list.append(...ids.map(put).filter(Boolean), Object.assign(document.createElement("hr"), { className: "blend-rule" }));
    list.append(...rows.filter((row) => row.matches(".dock-menu-section") && row.parentElement === list), ...help);
  };
  //: Cards fill the page until one is opened; then it is the page, and its subject's notes are rows again.
  const cards = () => {
    const on = Boolean($("notes-view-gallery")?.classList.contains("active")) && blend.two.matches && !blend.note.id;
    $("browse").classList.toggle("is-cards", on);
    document.body.classList.toggle("shows-cards", on);
  };
  const draw = () => {
    cards();
    document.body.classList.toggle("shows-wall", !$("browse").classList.contains("hidden"));
    const { list, field, said } = blend.wall;
    const rows = [...list.children];
    const every = rows[0];
    if (!every) return;
    const open = rows.find((li) => li.classList.contains("active"));
    const whole = !open || open === every || open.classList.contains(WAYS) && !open.dataset.nest;
    every.classList.toggle("is-every", true);
    every.classList.toggle("is-open", whole);
    for (const li of rows) {
      const name = li.dataset.category || li.dataset.nest || (li.classList.contains(WAYS) || li === every ? "" : li.querySelector(".category-name")?.title);
      li.classList.toggle("blend-slat", Boolean(name) || li === every);
      li.classList.toggle("is-way", li.classList.contains(WAYS) && !li.dataset.nest);
      if (name) li.style.setProperty("--subject", categoryDotColour(name)), li.classList.add("has-subject");
      if (li === open && !whole) li.classList.add("is-open");
    }
    const word = every.querySelector(".ph-text") || every.querySelector(".category-name");
    if (word) word.textContent = "Every note";
    field.classList.toggle("has-subject", !whole);
    field.classList.toggle("is-every", whole);
    if (whole) field.style.removeProperty("--subject"); else field.style.setProperty("--subject", categoryDotColour(activeCategory || ""));
    const wall = $("browse");
    wall.classList.toggle("is-every", whole);
    wall.style.setProperty("--slats", rows.filter((li) => li.classList.contains("blend-slat")).length);
    said.textContent = count();
  };
  //: **Notes opens on a subject**, the one you were in, or the first time the one you wrote in last; "Every note" is a press.
  const start = () => {
    if (blend.wall.begun) return false;
    if (!allEntries.length || !categoryMeta.size) return false;
    blend.wall.begun = true;
    if (activeCategory || draftsOnly || favouritesOnly || noteSearch || blend.note.id) return false;
    //: A note asked for from elsewhere brings its own subject: another one's list would not hold it ("No such note").
    const asked = noteEngine.opened && allEntries.find((e) => e.id === noteEngine.opened.id);
    if (asked && !noteListed(asked)) return false;
    const kept = asked ? null : prefs.get("notesSubject", null);
    if (kept === "") return false;
    const last = asked || allEntries.filter(noteListed).reduce((a, b) => (!a || b.created_at > a.created_at ? b : a), null);
    const name = categoryMeta.has(kept) ? kept : last?.category;
    if (!name) return false;
    activeCategory = blend.room.of = name;
    //: Beside the wall there is a page, and it opens on the note last written there.
    const first = blend.two.matches && (asked || allEntries.filter((e) => noteListed(e) && inCategory(e, name)).reduce((a, b) => (!a || b.created_at > a.created_at ? b : a), null));
    if (first) blend.note.id = first.id;
    //: The app opened it, not you, so a new note is not kept to it ("In Ideas"): it is filed by what it says.
    ensureModule("notesSidebar").then(() => {
      drawSidebar.viewOff = JSON.stringify({ category: name });
      renderSidebar();
    });
    renderEntries();
    if (first) blend.note(first.id);
    return true;
  };
  //: **The search stands over every subject, so it looks through every note**; a subject pressed then narrows it, and the one
  //: that was open is back when the words are gone.
  const search = { on: false, left: null, off: null };
  const widen = (words) => {
    const on = Boolean(words);
    if (on === search.on) return;
    search.on = on;
    const to = on ? null : activeCategory || search.left;
    if (on) (search.left = activeCategory), (search.off = drawSidebar.viewOff);
    if (to === activeCategory || draftsOnly || favouritesOnly) return;
    if (!on && to === search.left) drawSidebar.viewOff = search.off;
    activeCategory = blend.room.of = to;
    renderSidebar();
  };
  blend.wall = () => {
    const browse = $("browse");
    const list = $("category-list");
    if (blend.wall.field || !browse || !list || !$("entry-list")) return;
    const field = (blend.wall.field = blend.el("div", "blend-field"));
    const said = (blend.wall.said = blend.el("span", "blend-field-count"));
    blend.wall.list = list;
    const sort = $("note-sort");
    field.append(blend.el("div", "blend-field-head", said, sort.closest(".select-shell") || sort), $("saved-finds-box"));
    const dock = browse.querySelector(":scope > .dock");
    //: What is done to the chosen ones stands over the page, so not in the field: its faded foot would cut it.
    for (const node of [...browse.children]) if (node !== dock && node.id !== "batch-bar") field.append(node);
    browse.classList.add("blend-wall");
    browse.append(list, field);
    //: Looking through the notes is one button until it is wanted, then a row of its own.
    const look = blend.button("magnifying-glass", "", () => $("note-search").focus(), "ghost small icon-only blend-look");
    look.title = look.ariaLabel = "Search and filter your notes";
    dock.querySelector(".dock-actions").prepend(look);
    $("note-search").addEventListener("input", (e) => widen(e.target.value.trim()), true);
    $("saved-finds-box").addEventListener("click", (e) => e.target.closest(".saved-search-apply") && widen("a"), true);
    const more = $("notes-more-menu");
    const rows = $("notes-view-rows");
    const gallery = $("notes-view-gallery");
    blend.tuck(more, $("manage-categories-btn"), "folders", "Manage subjects");
    const shown = blend.button("squares-four ph-lead", "", () => (gallery.classList.contains("active") ? rows : gallery).click(), "doc-dock-menu-item");
    const say = () => (shown.lastChild.textContent = gallery.classList.contains("active") ? "Show as a list" : "Show as cards");
    //: A box to tick is Select's sign, and this row ends in a tick of its own.
    const beside = () => $("notes-rail-toggle")?.querySelector(".ph")?.setAttribute("class", "ph ph-sidebar-simple ph-lead");
    const menu = more.querySelector(".dock-menu-list");
    menu.classList.add("is-wall-menu");
    menu.prepend(shown);
    more.addEventListener("toggle", () => (say(), beside(), more.open && grouped(menu, { shown })));
    say();
    blend.watch($("notes-view-gallery"), { attributes: true, attributeFilter: ["class"] }, () => (blend.note.id = null, cards()));
    //: A subject pressed shows its room, the open one's too: its name is the way back to it from a note.
    list.addEventListener("click", (e) => {
      const li = e.target.closest("li");
      if (!li || e.target.closest(".category-actions, .category-caret, button")) return;
      blend.wall.begun = true;
      const name = li.dataset.category || li.dataset.nest || "";
      if (!li.classList.contains("is-way")) prefs.set("notesSubject", name);
      if (!name) return;
      drawSidebar.viewOff = null; //: pressed, so it is yours: a new note goes in it
      blend.note.id = null;
      blend.room.of = undefined;
    }, true);
    $("entry-list").addEventListener("click", (e) => {
      const li = e.target.closest("li[data-id]");
      if (!li || !blend.wide.matches || (typeof selectMode !== "undefined" && selectMode) || li.querySelector("textarea")) return;
      if (e.target.closest("button, a, input, select")) return;
      e.stopPropagation();
      const id = Number(li.dataset.id);
      //: With no room beside the list the note is a page over it, as on a phone, and Back is the list where you left it.
      if (blend.two.matches) return void blend.note(id);
      ensureModule("phoneGestures").then((ok) => ok && refreshNotePageNow.open(allEntries.find((x) => x.id === id), li));
    }, true);
    //: The field scrolls inside itself where a page stands beside it, so the other subjects stay in sight.
    const own = () => (field.toggleAttribute("data-scrolls", blend.two.matches), (notesScroller.kept = null));
    blend.two.addEventListener("change", own);
    own();
    blend.upward();
    blend.watch(list, { childList: true }, draw);
    blend.watch($("entries-heading-label"), { childList: true, characterData: true, subtree: true }, draw);
    draw();
  };
  Object.assign(blend.wall, { parts, draw, cards, start, icons: { browse: "note", capture: "pencil-simple-line", "writing-room": "pen-nib", ask: "chat-circle", questions: "question", goals: "target", tasks: "check-square", promises: "handshake" } });
})();
