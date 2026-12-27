// The blended design's own drawing (design/blend/system.md), loaded only with `data-design="blend"` on the root. It adds
// three things the app did not have: the sentence that opens the day, the picture of every subject as a line through
// time, and a note read as a page with what is already known beside it. Everything else is the app's own code, restyled.
const blend = {
  wide: window.matchMedia("(min-width: 600px)"),
  two: window.matchMedia("(min-width: 820px)"), // room for a list and a page side by side
  data: null,
  //: One read of the notes and the reminders for the sentence, the picture and the timeline; a write empties it.
  read() {
    blend.data ||= Promise.all([
      apiJson("/entries?limit=500", { silent: true }).catch(() => []),
      openReminders().catch(() => []),
    ]).then(([entries, reminders]) => {
      const notes = entries.filter((e) => !e.is_draft && !e.is_private && !e.is_board && e.created_at)
        .map((e) => ({ id: e.id, name: blend.name(e), subject: e.category || "Unfiled", at: parseServerTime(e.created_at), pinned: e.pinned, to: (e.links || []).map((l) => l.entry_id), text: e.content }))
        .sort((a, b) => a.at - b.at);
      const byId = new Map(notes.map((n) => [n.id, n]));
      const due = reminders.filter((r) => !r.done && r.due_at)
        .map((r) => ({ id: r.id, reminder: r, name: r.text, note: r.entry_id, subject: byId.get(r.entry_id)?.subject || null, at: parseServerTime(r.due_at) }))
        .sort((a, b) => a.at - b.at);
      return { notes, due, byId };
    });
    return blend.data;
  },
  name: (e) => e.title || noteNamePlain(e.content, 60) || "Untitled note",
  el(tag, cls, ...kids) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    node.append(...kids);
    return node;
  },
  svg(tag, attrs, parent) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    parent?.appendChild(node);
    return node;
  },
  //: **One watcher for the whole layer**: `act` gets the changes at `root` that its own options ask for.
  watched: [],
  watch(root, options, act) {
    blend.watched.push({ root, options, act });
    const all = blend.watched.filter((w) => w.root === root).map((w) => w.options);
    const attributeFilter = all.flatMap((o) => o.attributeFilter || []);
    blend.watcher ||= new MutationObserver(blend.changed);
    blend.watcher.observe(root, { childList: all.some((o) => o.childList), subtree: all.some((o) => o.subtree), ...(attributeFilter.length ? { attributes: true, attributeFilter } : {}) });
  },
  changed(changes) {
    for (const { root, options, act } of blend.watched) {
      const mine = changes.filter((c) => (c.type === "childList" ? options.childList : options.attributeFilter?.includes(c.attributeName)) && (c.target === root || (options.subtree && root.contains(c.target))));
      if (mine.length) act(mine);
    }
  },
  dayStart: (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()),
  dayGap: (a, b) => Math.round((blend.dayStart(b) - blend.dayStart(a)) / 86400000),
  clock: (d) => d.toLocaleTimeString([], { hour: "numeric", ...(d.getMinutes() ? { minute: "2-digit" } : {}), ...clockOptions() }),
  //: "this morning", "yesterday", "on Thursday", "on 3 January": said as a person says it.
  when(at, now = new Date()) {
    const days = blend.dayGap(now, at);
    if (days === 0 && at < now) return at.getHours() < 12 ? "this morning" : at.getHours() < 18 ? "this afternoon" : "this evening";
    if (days === 0) return `today at ${blend.clock(at)}`;
    if (days === -1) return "yesterday";
    if (days === 1) return `tomorrow at ${blend.clock(at)}`;
    if (Math.abs(days) < 7) return `on ${at.toLocaleDateString(undefined, { weekday: "long" })}`;
    return `on ${at.toLocaleDateString(undefined, { day: "numeric", month: "long" })}`;
  },
  open(item) {
    const id = item.note === undefined ? item.id : item.note;
    if (!id) return switchTab("reminders");
    flashEntry(id);
    if (blend.two.matches) surfaceBuild("notes"), blend.note(id);
  },
  link(item) {
    const a = blend.el("a", "blend-said", item.name.replace(/\s*\([^)]*\)$/, ""));
    const note = item.note === undefined ? item.id : item.note;
    a.href = note ? `#/notes/${note}` : "#/reminders";
    a.addEventListener("click", (e) => (e.preventDefault(), blend.open(item)));
    return a;
  },
};

//: **The opening sentence**, in place of a greeting, a count of reminders and a streak: what you last wrote and what is
//: next, each a link. By rule, from your own titles; no model, and nothing said that a press does not open.
blend.sentence = ({ notes, due }, now = new Date()) => {
  const out = [];
  const today = notes.filter((n) => blend.dayGap(n.at, now) === 0);
  const last = notes.at(-1);
  if (today.length > 2) out.push("You wrote ", blend.link(last), ` and ${today.length - 1} more today. `);
  else if (today.length === 2) out.push("You wrote ", blend.link(today[0]), " and ", blend.link(today[1]), " today. ");
  else if (last) out.push("You wrote ", blend.link(last), ` ${blend.when(last.at, now)}. `);
  else return ["Nothing written yet. Write the first line and it starts from there."];
  const late = due.filter((r) => r.at < now);
  const next = due.find((r) => r.at >= now);
  if (late.length) out.push(blend.link(late[0]), late.length > 1 ? ` and ${late.length - 1} more are overdue. ` : " is overdue. ");
  if (next) {
    out.push("Next is ", blend.link(next), `, ${blend.when(next.at, now)}`);
    const same = due.filter((r) => r !== next && blend.dayGap(r.at, next.at) === 0 && r.at >= now).length;
    out.push(same ? `, with ${same} more that day.` : ".");
  } else if (!late.length) out.push("Nothing is waiting.");
  return out;
};

blend.subject = async (name) => {
  blend.room.of = null;
  switchTab("notes");
  showNotesSection("browse");
  activeCategory = name;
  renderSidebar();
  renderEntries();
};

// --- The frame -----------------------------------------------------------------------------------------------------------
//: **One rail and one line in place of three bars.** The page's own main button is moved to the one spot it always has, so
//: its menu, its state and its words stay its own; what the bars held as pictures is in More by name, pressed through the
//: button it always was.
//: The same pieces stand in two frames: from 600 px a rail and a line, below it a line that names the page over the app's own
//: bottom bar. Each borrowed node leaves a marker, so narrowing the window puts it back where its own code expects it.
blend.homes = new Map();
blend.borrow = (node) => {
  if (!node || blend.homes.has(node)) return node;
  const home = document.createComment("");
  node.before(home);
  blend.homes.set(node, home);
  return node;
};
blend.giveBack = () => {
  for (const [node, home] of blend.homes) if (node.closest(".blend-line, .blend-here, .blend-tools, .blend-parts, .blend-side, .blend-foot, .blend-busy, .blend-seek, .dock-menu-list, #timeline-daystrip, #graph-card .dock-find")) home.replaceWith(node); else home.remove();
  blend.homes.clear();
};
blend.button = (icon, word, act, cls = "") => {
  const b = blend.el("button", cls, blend.el("i", `ph ph-${icon}`), blend.el("span", "", word));
  b.type = "button";
  b.addEventListener("click", act);
  return b;
};
//: **A button seldom pressed is a row of the menu beside it.** The button itself stays, unseen, where it was, so whatever
//: it opens still opens from there; the row presses it. Asked again whenever a menu is drawn afresh.
blend.tuck = (menu, b, icon, word, first) => {
  const list = menu?.querySelector(".dock-menu-list, .action-menu");
  if (!list || !b) return;
  const key = b.id || word;
  b.classList.add("is-under");
  if (list.querySelector(`[data-tucks="${key}"]`)) return;
  const inKebab = list.matches(".action-menu");
  const act = () => (inKebab && closeActionMenus(), setTimeout(() => (b.matches("input") ? b.focus() : b.click())));
  const row = blend.button(`${icon} ph-lead`, word, act, inKebab ? "menu-item" : "doc-dock-menu-item");
  row.dataset.tucks = key;
  if (inKebab) row.role = "menuitem";
  if (first) list.prepend(row); else list.append(row);
};
blend.tucks = () => {
  const help = "Help with this page";
  blend.tuck($("dash-more"), document.querySelector("#dash-customise button"), "sliders-horizontal", "Customise the dashboard", true);
  blend.tuck($("dash-more"), $("dash-help-toggle"), "question", help);
  const notes = $("notes-more-menu");
  blend.tuck(notes, $("capture-bar-picture"), "paperclip", "Attach files to a new note", true);
  blend.tuck(notes, $("capture-bar-list"), "list-checks", "Start a to-do list", true);
  blend.tuck(notes, $("capture-bar-input"), "plus", "Add a note here", true);
  if (blend.wide.matches) blend.tuck(notes, $("search-help"), "question", help);
  blend.tuck($("chat-actions-menu"), $("chat-help-toggle"), "question", help);
  blend.tuck($("chat-sidebar-view"), $("chat-new-folder"), "folder-plus", "New folder", true);
  const chats = document.querySelector("#chat-sidebar-view .kebab-opener");
  if (chats && !chats.dataset.was) {
    chats.dataset.was = chats.className;
    chats.querySelector("i").className = "ph ph-dots-three";
    chats.title = chats.ariaLabel = "Sort, group and file your chats";
  }
  for (const id of ["dash-more", "chat-actions-menu", "chat-sidebar-view"]) {
    const host = $(id);
    if (host && !blend.watched.some((w) => w.root === host)) blend.watch(host, { childList: true, subtree: true }, blend.tucks);
  }
  //: Closing the box you added a note in hands the keys back to the menu it came from.
  const bar = $("capture-bar");
  if (bar && !blend.watched.some((w) => w.root === bar)) blend.watch(bar, { attributes: true, attributeFilter: ["class"] }, () => bar.classList.contains("is-open") || (document.activeElement === document.body && notes.querySelector("summary").focus()));
};
blend.untuck = () => {
  for (const row of document.querySelectorAll("[data-tucks]")) row.remove();
  for (const b of document.querySelectorAll(".is-under")) b.classList.remove("is-under");
  const chats = document.querySelector("#chat-sidebar-view .kebab-opener[data-was]");
  if (chats) chats.querySelector("i").className = "ph ph-sort-descending", delete chats.dataset.was;
};
//: **The bar says where you are and the ways to see it; at its end stand one ⋯, one Find and one main button.** What
//: looks through a page stands at the head of the page, always top left. Nothing is made here: each page's own controls
//: are set in these places, and go home when the window is a phone.
blend.bar = (line) => {
  const here = blend.el("div", "blend-here");
  const tools = blend.el("div", "blend-tools");
  const set = (slot, key, ...nodes) => {
    const group = blend.el("div");
    group.dataset.of = key;
    slot.append(group);
    group.append(...nodes.filter(Boolean).map(blend.borrow));
    return group;
  };
  const show = (key) => {
    for (const slot of [here, tools]) for (const group of slot.children) group.classList.toggle("is-here", group.dataset.of === key);
  };
  //: The page's one menu: its own where it has one, else one like it.
  const menuOf = (dock) => {
    const own = dock.dataset.dockName === "timeline" ? $("timeline-options-menu") : dock.querySelector(".dock-actions > .dock-more");
    if (own) return own;
    const more = blend.el("details", "doc-dock-menu dock-menu dock-more is-made", blend.el("summary", "ghost small icon-only doc-dock-menu-btn", blend.el("i", "ph ph-dots-three")), blend.el("div", "doc-dock-menu-list dock-menu-list"));
    more.firstChild.title = more.firstChild.ariaLabel = "More";
    return more;
  };
  //: A button in words is a row of the menu, never a neighbour of pictures.
  const row = (list, b) => {
    const last = list.querySelector(".blend-ask-help");
    if (last) last.before(blend.borrow(b)); else list.append(blend.borrow(b));
    if (b.id === "library-docs-today") b.append(blend.el("span", "is-made", "'s document"));
    b.dataset.was = b.className;
    b.className = `doc-dock-menu-item${b.classList.contains("hidden") ? " hidden" : ""}`;
    if (!b.textContent.trim()) b.append(blend.el("span", "is-made", ` ${b.ariaLabel || b.title}`));
  };
  //: In a menu a choice says what it chooses, on the line above it.
  const said = (list) => {
    for (const s of list.querySelectorAll("select")) {
      if (s.closest(".dock-menu-section")?.querySelector(".dock-menu-label")) continue;
      const word = s.id === "timeline-year" ? "Year" : (s.ariaLabel || s.title).replace(/^(Sort|Group) .*/, "$1 by").replace(/^Which (\w+) to show$/, "Show");
      const label = blend.el("span", "is-made muted dock-menu-label", word);
      label.ariaHidden = "true"; // the choice has its own name
      (s.closest(".select-shell") || s).before(label);
    }
  };
  const find = { library: () => blend.two.matches && document.querySelector(".blend-side"), reminders: () => [...document.querySelectorAll(".reminders-rail")].find((rail) => rail.offsetWidth), timeline: () => document.querySelector(".timeline-daystrip-head") };
  const take = (dock, tab) => {
    const key = dock.dataset.dockName;
    //: Whatever a narrow bar had folded away comes out first, so the same things are always in the same places.
    fitDock.open(dock);
    dock.dataset.bar = key;
    const part = (name) => dock.querySelector(`:scope > .${name}`);
    const help = dock.querySelector(".graph-help-toggle");
    const more = menuOf(dock);
    const list = more.querySelector(".dock-menu-list");
    //: On a phone the views of Timeline and Reminders are a row of the page, and every other page's are in its menu.
    const phone = !blend.wide.matches;
    if (phone && tab === "graph") $("graph-search").placeholder = "Search graph";
    //: The line names the part of Notes already, so its bar gives its menu alone, at every width.
    const part_of = phone || tab === "notes";
    const views = phone && ["timeline", "reminders"].includes(tab) ? null : part("dock-arrange");
    if (part_of) set(here, key, part("dock-nav"));
    else set(here, key, ...[...(part("dock-identity")?.children || [])].filter((n) => n !== help), ...(tab === "library" || !views ? [] : [...views.children].filter((n) => n !== more && n.id !== "graph-people-group" && !n.querySelector?.("#graph-people-group"))));
    const kept = ["timeline-jump-today", "graph-options-toggle"];
    const rest = [...(part("dock-actions")?.children || [])].filter((n) => n !== more && n !== help && !kept.includes(n.id) && !n.matches(".dock-fab-slot"));
    const group = set(tools, key, ...rest.filter((n) => n.tagName !== "BUTTON"), more);
    //: A choice in words has no room beside a phone's name: it is the menu's first line.
    if (part_of) for (const n of rest) if (n.matches("select, .select-shell")) list.prepend(blend.el("div", "dock-menu-section is-made", n));
    if (views?.children.length) list.prepend(blend.borrow(views));
    views?.classList.add("dock-arrange-folded");
    for (const b of rest) if (b.tagName === "BUTTON") row(list, b);
    //: "What is this page?" is the menu's last row; the button it presses stands unseen on the menu's opener.
    if (help) {
      list.append(blend.button("question ph-lead", "Help with this page", () => setTimeout(() => help.click()), "doc-dock-menu-item blend-ask-help"));
      group.append(blend.borrow(help));
      help.classList.add("is-under");
    }
    if (phone && tab === "library") blend.tuck(more, $("blend-select"), "check-square", "Select", true);
    const to = phone ? null : find[tab]?.();
    if (to && part("dock-find")) {
      const box = blend.el("div", "blend-seek");
      box.dataset.of = key;
      box.append(blend.borrow(part("dock-find")));
      to.prepend(box);
    }
    if (tab === "timeline") {
      const dots = blend.el("i", "ph ph-dots-three is-made dock-more");
      more.querySelector("summary").prepend(dots);
      $("timeline-days-later").after(blend.borrow($("timeline-jump-today")));
      const year = $("timeline-year");
      const chooser = year.closest(".select-shell") ? [year.closest(".select-shell")] : [year, year.nextElementSibling?.matches(".select-opener") && year.nextElementSibling].filter(Boolean);
      list.prepend(blend.el("div", "dock-menu-section is-made", ...chooser.map(blend.borrow)));
    }
    if (tab === "graph") part("dock-find").append(blend.borrow($("graph-options-toggle")));
    said(list);
    dock.classList.toggle("is-on-bar", tab !== "graph" && Boolean(to));
  };
  //: A button a page adds later, beside its menu, is a row of the menu too.
  blend.watch(tools, { childList: true, subtree: true }, () => {
    for (const b of tools.querySelectorAll(":scope > div > button:not(.graph-help-toggle)")) row(b.parentElement.querySelector(".dock-menu-list"), b);
  });
  return {
    slots: [here, tools],
    //: Home again: the groups are empty once `blend.giveBack` has run.
    clear() {
      for (const group of document.querySelectorAll(".blend-here > div, .blend-tools > div, .blend-seek")) group.remove();
      for (const extra of document.querySelectorAll(".blend-ask-help, .dock-more.is-made, .dock-menu-list .is-made")) extra.remove();
      for (const b of document.querySelectorAll("button[data-was]")) (b.className = b.dataset.was), delete b.dataset.was;
      for (const views of document.querySelectorAll(".dock[data-bar] > .dock-arrange-folded")) views.classList.remove("dock-arrange-folded");
      blend.untuck();
      for (const dock of document.querySelectorAll(".dock[data-bar]")) dock.classList.remove("is-on-bar"), delete dock.dataset.bar;
    },
    place(tab) {
      const kind = document.querySelector("#library-subtabs > .active")?.getAttribute("aria-controls");
      const phone = !blend.wide.matches;
      const section = document.querySelector("#notes-subtabs > .active")?.getAttribute("aria-controls");
      if (section === "ask") blend.ask();
      const page = { notes: (phone || section === "ask") && `#${section}`, library: `#${kind}`, reminders: "#reminder-list-card", timeline: "#tab-timeline", graph: "#graph-card" }[tab];
      const dock = page ? [...document.querySelectorAll(`${page} .dock[data-dock-name]`)].find((d) => !d.closest("#wb-canvas-view")) : null;
      //: A page of the Library is chosen before it is shown: measured, and set, once it is.
      if (dock && !dock.dataset.bar && !dock.parentElement.offsetWidth) return void (line.dataset.of = "", show(""), setTimeout(() => dock.parentElement.offsetWidth && blend.shell.place(), 60));
      if (dock && !dock.dataset.bar) take(dock, tab);
      if (phone && tab === "chat" && !here.querySelector('[data-of="chat"]') && $("chat-actions-menu")) {
        const bar = document.querySelector("#chat-main .chat-toolbar");
        set(here, "chat", bar.querySelector(".dock-nav"));
        set(tools, "chat", $("chat-actions-menu"), $("chat-help-toggle"));
      }
      if (tab === "dashboard" && !tools.querySelector('[data-of="dashboard"]')) set(tools, "dashboard", $("dash-more"), $("dash-customise"), $("dash-help-toggle"));
      blend.tucks();
      show(dock?.dataset.bar || tab);
      //: One word for looking through a page, and the page's own name after it.
      const box = phone && dock?.querySelector(".dock-search input");
      if (box) box.placeholder = `Search ${dock.dataset.dockName.replace(/^library-?/, "") || "library"}`;
      for (const box of document.querySelectorAll(".blend-seek")) box.classList.toggle("is-here", box.dataset.of === dock?.dataset.bar);
      line.dataset.of = dock?.dataset.bar || "";
    },
  };
};
blend.quick = (row, rule) => {
  for (const link of document.querySelectorAll("#dash-quicklinks .quick-link")) row(link.querySelector("i")?.className || "", (link.querySelector(".quick-link-label") || link).textContent.trim(), link);
  rule();
  for (const item of document.querySelectorAll("#dash-quicklinks .menu-item")) row(item.querySelector("i")?.className || "", item.textContent.trim().replace("quick access", "this list"), item);
};
blend.shell = () => {
  if (blend.shell.on) return;
  blend.shell.on = true;
  const line = blend.el("div", "blend-line");
  const title = blend.el("strong", "blend-title");
  title.role = "heading";
  title.ariaLevel = "1";
  //: **One Find**: the box that has your notes first, then what the app can do; its last row is the search of everything.
  const find = blend.button("magnifying-glass", "Find or do anything", () => openPalette(), "blend-find");
  const chord = chordLabel(shortcuts.palette.keys);
  find.id = "blend-find";
  find.title = `Find or do anything (${chord})`;
  find.append(blend.el("kbd", "", chord));
  $("palette-input").placeholder = "Find or do anything";
  const main = blend.el("div", "blend-main");
  const parts = blend.el("div", "blend-parts");
  const busy = blend.el("div", "blend-busy");
  const foot = blend.el("div", "blend-foot");
  //: Dashboard's box already takes a note, so its button holds the rest: your own Quick access, by name.
  const own = blend.button("plus", "New", () => blend.menu(own, blend.quick), "blend-new");
  own.setAttribute("aria-haspopup", "menu");
  main.append(own);
  const more = blend.button("dots-three", "More", () => blend.more(more));
  more.setAttribute("aria-haspopup", "menu");
  foot.append(blend.button("gear-six", "Settings", () => $("settings-btn").click(), "is-settings"), more);
  //: Before the page, as they are read: Tab goes the rail, the line, then what is under it.
  $("app-main").before(parts, line);
  $("top-bar").append(busy, foot);
  //: Settings is a page beside the rail, so the rail leaves it for the place pressed.
  $("top-bar").addEventListener("click", (e) => {
    if (document.body.classList.contains("settings-open") && e.target.closest('[role="tab"]')) $("settings-close").click();
  });
  const side = blend.side();
  const bar = blend.bar(line);
  const everyKind = blend.shell.all(side, "Every kind of thing");
  const everyPart = blend.shell.all($("notes-subtabs"), "Every part of Notes");
  blend.shell.place = () => {
    const tab = document.body.dataset.tab;
    title.textContent = document.querySelector("#tab-bar > .active .tab-label")?.textContent || "Settings";
    afterFrames(blend.shell.phoneHead, 1);
    setTimeout(blend.shell.phoneHead, 250); // a page that floats its button late
    //: An open board is the whole page: its own bar is the line, and "Boards" on it is the way back.
    document.documentElement.toggleAttribute("data-board", tab === "library" && ["library-view-whiteboard", "wb-canvas-view"].every((id) => $(id) && !$(id).classList.contains("hidden")));
    //: The chosen kind is on screen in the row that scrolls, however it was reached.
    if (!blend.two.matches) blend.shell.show(document.querySelector(".blend-side.has-kind .library-chip.active") || document.querySelector("#library-subtabs > .active"));
    if (!blend.wide.matches) bar.place(tab), blend.shell.named();
    if (!blend.wide.matches) return void (tab === "notes" && blend.shell.show(document.querySelector("#notes-subtabs > .active"), $("notes-subtabs")));
    foot.querySelector(".is-settings").ariaCurrent = document.body.classList.contains("settings-open") ? "page" : null;
    const part = tab === "library" ? document.querySelector("#library-subtabs > .active")?.id : tab === "notes" && document.querySelector("#notes-subtabs > .active")?.getAttribute("aria-controls");
    main.classList.toggle("is-quiet", blend.own.includes(part));
    const here = BLEND_MAIN[part] ? part : tab;
    const at = document.querySelector(BLEND_MAIN[here] || "none");
    const node = at?.closest(".menu-wrap, .split-button, .doc-dock-menu") || at;
    if (node && node.parentElement !== main) main.append(blend.borrow(node)), (node.dataset.main = here);
    for (const kid of main.children) kid.classList.toggle("is-here", kid.dataset.main === here || (kid === own && ![...main.children].some((k) => k.dataset.main === here)));
    bar.place(tab);
    document.documentElement.style.setProperty("--line-end", `${find.offsetWidth + main.offsetWidth + everyPart.offsetWidth + 32}px`);
    if (tab === "notes") blend.shell.show(document.querySelector("#notes-subtabs > .active"), parts);
  };
  blend.shell.phoneHead = blend.phoneHead();
  //: A phone's title is what you are in: the subject you chose, the chat you opened, else the page.
  blend.shell.named = () => {
    if (blend.wide.matches) return;
    const tab = document.body.dataset.tab;
    const own = tab === "chat" ? $("chat-title") : tab === "notes" && $("browse")?.offsetWidth ? $("entries-heading-label") : null;
    const page = document.querySelector("#tab-bar > .active .tab-label")?.textContent || "Settings";
    const name = own?.textContent.trim();
    title.textContent = name && !["All notes", "Chat", "New chat"].includes(name) ? name : page;
  };
  blend.shell.show = (tab, row = side) => {
    if (!tab?.offsetWidth || row.scrollWidth <= row.clientWidth) return;
    row.scrollTo({ left: tab.offsetLeft - (row.clientWidth - tab.offsetWidth) / 2 });
  };
  blend.shell.fit = () => {
    const wide = blend.wide.matches;
    blend.giveBack();
    bar.clear();
    everyPart.remove();
    everyKind.remove();
    if (wide) {
      line.append(title, bar.slots[0], everyPart, bar.slots[1], find, main);
      parts.append(blend.borrow($("notes-subtabs")));
      busy.append(...["status-task", "status-timer", "status-activity"].map($).filter(Boolean).map(blend.borrow));
      foot.prepend(blend.borrow($("notif-btn").closest(".notif-wrap")));
    } else {
      document.querySelector("#top-bar .space-switcher").after(bar.slots[0], title);
      document.querySelector("#top-bar .header-controls").prepend(find, bar.slots[1]);
      $("notes-subtabs").after(everyPart);
      //: The app floated the page's main button before this gave it back: asked again, it takes its place at the head.
      floatPrimaryActions(matchMedia(PHONE_FAB).matches);
    }
    //: Library's choices are a column with room for one, a row that scrolls without.
    side.append(blend.borrow($("library-subtabs")), blend.borrow($("library-filters")));
    blend.two.matches ? $("app-main").before(side) : $("tab-library").prepend(side);
    if (!blend.two.matches) side.after(everyKind);
    const floor = $("blend-floor");
    if (floor) blend.two.matches ? document.body.append(floor) : document.querySelector(".blend-box").after(floor);
    blend.shell.place();
  };
  blend.shell.fit();
  const parted = { attributes: true, attributeFilter: ["class"] };
  for (const id of ["library-subtabs", "notes-subtabs"]) blend.watch($(id), { ...parted, subtree: true }, () => blend.shell.place());
  for (const part of [document.body, $("library-view-whiteboard"), $("wb-canvas-view")]) part && blend.watch(part, parted, () => blend.shell.place());
  //: A frame later, once the app's own watchers of the same width have moved what is theirs.
  for (const query of [blend.wide, blend.two, matchMedia("(min-width: 1100px)")]) query.addEventListener("change", () => afterFrames(blend.shell.fit, 1));
  blend.two.addEventListener("change", () => afterFrames(blend.note.turn, 2));
};
//: **A row longer than the phone has its whole list behind one press**, at the row's end, so nothing is found only by sliding.
blend.shell.all = (row, name) => {
  const b = blend.button("caret-down", name, () => blend.menu(b, (put, rule) => {
    let last = null;
    for (const real of row.querySelectorAll("button")) {
      if (real.hidden || getComputedStyle(real).display === "none") continue;
      if (last && last !== real.parentElement) rule();
      last = real.parentElement;
      put(real.classList.contains("active") ? "ph ph-check" : "", real.textContent.trim().replace(/\s*\d+$/, ""), real);
    }
  }), "blend-all");
  b.setAttribute("aria-haspopup", "menu");
  b.setAttribute("aria-label", name);
  return b;
};
//: **A phone has one head.** What this page makes is a + at its end, and its "?" is a row of the head's menu.
//: A document's bar holds its name back while the page's own first heading says it.
blend.docHead = () => {
  const main = document.querySelector("#tab-documents .doc-main");
  const page = $("doc-preview");
  if (!main || !page || blend.docHead.on) return;
  blend.docHead.on = true;
  const read = () => {
    const head = page.offsetWidth ? page.querySelector("h1, h2, h3") : $("doc-editor")?.querySelector(".cm-line");
    const name = $("doc-title").value.trim();
    const said = name && head?.offsetWidth && head.textContent.replace(/^#+ /, "").trim().startsWith(name);
    main.classList.toggle("is-at-head", Boolean(said && head.getBoundingClientRect().bottom > $("doc-panes").getBoundingClientRect().top + 8));
  };
  main.addEventListener("scroll", () => resizeNextFrame(read), { capture: true, passive: true });
  //: The name is set after the page is, and the first line of a page being written is the editor's.
  let soon = 0;
  const later = () => (clearTimeout(soon), (soon = setTimeout(() => resizeNextFrame(read), 90)));
  for (const pane of [page, $("doc-editor")]) if (pane) blend.watch(pane, { childList: true, subtree: true }, later);
  $("doc-panes") && blend.watch($("doc-panes"), { attributes: true, attributeFilter: ["class"] }, () => resizeNextFrame(read));
};
blend.phoneHead = () => {
  const word = (id, press) => {
    const b = blend.el("button", "blend-word hidden");
    Object.assign(b, { id, type: "button", tabIndex: -1 });
    b.addEventListener("click", press);
    $("top-bar").append(b);
    return b;
  };
  const ask = () => [...document.querySelectorAll(".tab-page:not(.hidden) .graph-help-toggle, .blend-tools > .is-here .graph-help-toggle")].find((b) => b.offsetWidth && b.closest(".dock, .blend-page-bar, .dash-dock"));
  const help = word("blend-help", () => setTimeout(() => ask()?.click()));
  //: The head's + is on every screen, in one place: the page's own when it floats one, else this one, which presses the
  //: page's or offers everything that can be new.
  const make = blend.button("plus", "New", () => (make.dataset.presses ? $(make.dataset.presses).click() : blend.menu(make, blend.quick)), "blend-make");
  $("top-bar").append(make);
  //: A list is for reading until you say you are choosing: its tick boxes come with this, and with the first tick.
  const pick = word("blend-select", () => {
    if (!document.body.classList.toggle("blend-picking")) for (const box of document.querySelectorAll(".tab-page:not(.hidden) :is(.library-card-tick, .doc-list-tick, .library-tile-tick):checked")) box.click();
    blend.shell.phoneHead();
  });
  return () => {
    if (blend.wide.matches) return;
    help.classList.toggle("hidden", !ask());
    pick.classList.toggle("hidden", document.body.dataset.tab !== "library");
    pick.dataset.menuLabel = document.body.classList.contains("blend-picking") ? "ph:x Stop choosing" : "ph:check-square Select";
    const part = document.body.dataset.tab === "notes" ? document.querySelector("#notes-subtabs > .active")?.getAttribute("aria-controls") : "";
    const at = ["tasks", "goals"].includes(part) && document.querySelector(BLEND_MAIN[part]);
    make.dataset.presses = at ? at.id : "";
    make.ariaLabel = make.title = at ? at.textContent.trim() : "New";
    make.classList.toggle("hidden", [...document.querySelectorAll(".dock-fab")].some((b) => b.offsetWidth && getComputedStyle(b).visibility !== "hidden"));
  };
};
//: On a phone every menu is the same sheet from the bottom edge, with its name and a way out at the top, whichever of the
//: app's two kinds of menu it is.
document.addEventListener("toggle", (e) => {
  const list = e.target.matches?.("details[open].dock-menu, details[open].doc-dock-menu") && !blend.wide.matches && e.target.querySelector(".dock-menu-list, .doc-dock-menu-list");
  if (!list || list.querySelector(".blend-menu-head")) return;
  const opener = e.target.querySelector("summary");
  const shut = blend.button("x", "Close", () => ((e.target.open = false), opener.focus()), "ghost small icon-only");
  const name = opener.title || opener.ariaLabel || "More";
  list.prepend(blend.el("div", "blend-menu-head", blend.el("strong", "", name === "More" ? "More actions" : name), shut));
}, true);
//: **What belongs to the app and not to the page** is in the bottom bar's More, in pairs, under the places and the tools:
//: each row is the header's own button, with that button's words, its state and its absence.
blend.sheet = (list, close) => {
  list.classList.add("blend-places");
  list.append(blend.el("hr"));
  const put = (icon, word, id, run) => {
    const real = id && $(id);
    if (id && (!real || real.matches(".hidden, .status-slot-off"))) return;
    const row = sheetRow(`ph ph-${icon} tab-icon`, word, () => (close(), setTimeout(run || (() => real.click()))));
    row.disabled = Boolean(real?.disabled);
    list.append(row);
  };
  put("caret-left", "Back", "status-back");
  put("caret-right", "Forward", "status-forward");
  put("arrow-counter-clockwise", "Undo", "status-undo");
  put("arrow-clockwise", "Redo", "status-redo");
  put("bell", "Alerts", "notif-btn");
  put("clock-counter-clockwise", "Recent places", "status-nav-history");
  put("tray", "Tray", "status-tray");
  put("circles-four", "Spaces", "space-switcher-btn");
  put("wifi-high", "Other devices", "status-lan");
  put("shield-check", "Privacy record", "privacy-chip");
  put("sparkle", "What Atlas is doing", "ai-status");
  put("gear", "Background tasks", "status-task");
  put("circle-half", "Light or dark", "", toggleTheme);
  put("moon-stars", "Screensaver", "", () => screensaverDo("start"));
  put("lock", "Lock", "lock-btn", lockNow);
  put("power", "Quit Tessellate", "", quitApp);
};
const BLEND_MAIN = { notes: "#notes-new-note", library: "#library-new-doc", reminders: "#reminders-new", timeline: "#timeline-add", graph: "#graph-add-node", chat: "#chat-new", ...{ "library-subtab-docs": "#library-docs-new", "library-subtab-boards": "#wb-boards-new", "library-subtab-images": "#library-images-upload", "library-subtab-files": "#library-images-upload", "library-subtab-recordings": "#recordings-record", "library-subtab-links": "#bookmark-add", "library-subtab-contacts": "#contacts-new", "library-subtab-skills": "#skills-add-new", goals: "#goals-new-goal", tasks: "#tasks-new-task" } };
//: These have a main button of their own beside what they make, so the line's stands back.
blend.own = ["capture", "writing-room", "ask"];
//: Library's two rows of choices are one column: what kind of thing, with how many. A kind that only filters All is a press
//: on All and the filter, so every row in it does the same thing.
blend.side = () => {
  const side = blend.el("div", "blend-side");
  side.dataset.for = "library";
  const all = $("library-subtab-all");
  side.addEventListener("click", (e) => {
    const chip = e.target.closest(".library-chip");
    //: A kind chosen from another view (Skills, then Bin) goes to All first, and that step does not undo the choice.
    if (chip && !all.classList.contains("active")) (side.stepping = true), all.click(), (side.stepping = false);
    if (!side.stepping && e.target.closest("#library-subtab-all") && libraryKind !== "all") $("library-filters").querySelector('[data-kind="all"]')?.click();
    side.classList.toggle("has-kind", libraryKind !== "all" && all.classList.contains("active"));
    blend.shell.place?.();
  });
  //: A page's own box names what it looks through; the one in the corner looks through everything.
  for (const [of, name] of [["library", "Search"], ["reminders", "Search reminders"], ["timeline", "Search"]]) {
    for (const field of document.querySelectorAll(`#tab-${of} .dock-search input`)) field.placeholder = blend.wide.matches ? name : "Search";
  }
  return side;
};

//: One menu, for whatever a button holds: each row an icon, a word and the button it presses.
blend.menu = (opener, fill, foot = "") => {
  const was = $("blend-more-menu");
  if (was) return was.hidePopover();
  const items = [];
  let group = 1;
  fill((icon, word, real) => real && items.push({ label: `${icon.replace(/^ph ph-([\w-]+).*$/, "ph:$1")} ${word}`.trim(), group, disabled: Boolean(real.disabled), run: () => real.disabled || (menu.hidePopover(), real.click()) }), () => group++);
  //: The rows, their arrow keys and typing to one are the app's menu; the popover, its look and its place are the blend's.
  const menu = kebabMenu(items, opener.textContent.trim() || "More").querySelector(".action-menu");
  menu.className = "blend-more-menu";
  menu.id = "blend-more-menu";
  menu.popover = "auto";
  for (const row of menu.querySelectorAll(".menu-item")) row.classList.remove("menu-item", "menu-item-unavailable");
  for (const line of menu.querySelectorAll(".menu-sep")) line.replaceWith(document.createElement("hr"));
  //: The app's Escape closes its own menus, and keeps the popover from closing itself.
  menu.addEventListener("keydown", (e) => e.key === "Escape" && menu.hidePopover());
  menu.addEventListener("toggle", (e) => e.newState === "closed" && (menu.remove(), opener.setAttribute("aria-expanded", "false"), document.activeElement === document.body && opener.focus()));
  if (foot && matchMedia("(hover: hover)").matches) menu.append(blend.el("p", "blend-menu-foot", foot));
  document.body.append(menu);
  menu.showPopover();
  opener.setAttribute("aria-expanded", "true");
  const r = opener.getBoundingClientRect();
  const low = innerHeight - r.bottom < 200 && !(blend.wide.matches && r.left < 92);
  const left = r.left < innerWidth / 2;
  if (low) Object.assign(menu.style, { top: "auto", bottom: `${innerHeight - r.top + 6}px`, left: left ? `${r.left}px` : "auto", right: left ? "auto" : `${Math.max(8, innerWidth - r.right)}px`, transformOrigin: left ? "bottom left" : "bottom right" });
  else if (r.left < 200) Object.assign(menu.style, { left: `${r.right + 8}px`, bottom: `${Math.max(12, Math.min(innerHeight - r.bottom, innerHeight - 12 - menu.offsetHeight))}px`, top: "auto", right: "auto", transformOrigin: "bottom left" });
  else Object.assign(menu.style, { right: `${innerWidth - r.right}px`, top: `${r.bottom + 6}px`, left: "auto", bottom: "auto", transformOrigin: "top right" });
  //: A window as short as a phone on its side, or zoomed twice: the menu scrolls and stays whole.
  menu.style.maxHeight = low ? `${r.top - 18}px` : r.left < 200 ? `${innerHeight - 24}px` : `${innerHeight - r.bottom - 18}px`;
  menu.querySelector('button:not([aria-disabled="true"])')?.focus();
};
//: Everything the two bars held as a picture, by its name.
blend.more = (opener) => blend.menu(opener, (put, rule) => {
  const row = (icon, word, id) => $(id) && (id === "ai-status" || !$(id).classList.contains("hidden")) && put(`ph ph-${icon}`, word, $(id));
  row("arrow-left", "Back", "status-back");
  row("arrow-right", "Forward", "status-forward");
  row("clock-counter-clockwise", "Where you have been", "status-nav-history");
  row("arrow-u-up-left", "Undo", "status-undo");
  row("arrow-u-up-right", "Redo", "status-redo");
  rule();
  row("sun", "Theme", "theme-btn");
  row("arrows-out-simple", "Full screen", "fullscreen-btn");
  row("alarm", ($("status-reminders").title || "Reminders"), "status-reminders");
  row("command", "Commands", "status-command");
  row("tray", "Tray", "status-tray");
  row("robot", "Ask an agent", "status-agent");
  row("lifebuoy", "Ask how something works", "status-guide");
  row("sparkle", "What Atlas is doing", "ai-status");
  row("shield-check", "What leaves this computer", "privacy-chip");
  row("wifi-high", "Open on your phone", "status-lan");
  rule();
  row("lock-simple", "Lock", "lock-btn");
  row("power", "Quit Tessellate", "quit-btn");
}, "Hold Alt to see every key");

// --- Find ----------------------------------------------------------------------------------------------------------------
//: **Read it before you open it**: beside the results, the row you are on says its own words, not its row again.
blend.peek = async (pane, thing) => {
  const mine = (blend.peek.on = {});
  if (thing?.kind === "image" && thing.thumb) return pane.append(Object.assign(blend.el("img", "blend-peek-picture"), { src: thing.thumb, alt: "" }));
  if (!["note", "meeting", "document"].includes(thing?.kind)) return;
  const note = thing.kind === "document" ? null : (await blend.read()).byId.get(Number(thing.id));
  const text = note ? note.text : (await apiJson(`/${thing.kind === "document" ? "documents" : "entries"}/${thing.id}`, { silent: true }).catch(() => null))?.content;
  if (blend.peek.on !== mine || !text) return;
  const about = pane.querySelector(".rich-picker-preview-about") || pane.appendChild(blend.el("p", "rich-picker-preview-about"));
  if (note) {
    const subject = blend.el("b", "", note.subject);
    subject.style.setProperty("--subject", categoryDotColour(note.subject));
    about.replaceChildren(subject, ` ${note.at.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" })}`);
  }
  //: Its lines as lines: a heading is a heading, and what the app keeps at the top of a file is not something it says.
  const lines = text.replace(/^---\n[\s\S]*?\n---\n/, "").split("\n").map((l) => l.trim()).filter((l) => /[\p{L}\p{N}]/u.test(l));
  const plain = (l) => l.replace(/^([#>\-*]+|\d+[.)])\s+(\[[ xX]\]\s*)?/, "").replace(/\[\[|\]\]|[*_`]/g, "");
  if (lines.length && plain(lines[0]) === (note?.name || thing.title)) lines.shift();
  about.after(blend.el("div", "blend-peek", ...lines.slice(0, 14).map((l) => blend.el(/^#+\s/.test(l) ? "b" : "p", "", plain(l).slice(0, 320)))));
};

// --- Hold Alt ------------------------------------------------------------------------------------------------------------
//: **The keyboard, learned in place.** Hold Alt and every control in view wears its letter; Alt and the letter presses it.
//: The rail's letters never move. A quick Alt, and any combination that is not a letter on show, stay the browser's.
blend.keys = () => {
  //: Places are numbers, by where they stand; what is on the page has a letter, and never one the app already uses.
  const rail = ["dashboard", "notes", "library", "reminders", "timeline", "graph", "chat"];
  const taken = () => new Set(Object.values(shortcuts).map((s) => /^Alt\+([A-Z0-9])$/.exec(s.keys)?.[1]));
  let shown = null;
  let timer = 0;
  const hide = () => {
    clearTimeout(timer);
    timer = 0;
    for (const { badge } of shown?.values() || []) badge.remove();
    shown = null;
  };
  const seen = (node) => {
    const r = node.getBoundingClientRect();
    if (r.width < 8 || r.height < 8 || r.top < 0 || r.bottom > innerHeight || r.right > innerWidth || !node.checkVisibility({ visibilityProperty: true, opacityProperty: true })) return null;
    return node.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)) || node.matches(".blend-parts *, #tab-bar *") ? r : null;
  };
  const show = () => {
    hide();
    shown = new Map();
    const theirs = taken();
    const put = (node, letter) => {
      const r = seen(node);
      if (!r || !letter || shown.has(letter) || theirs.has(letter)) return;
      const badge = blend.el("span", "blend-key", letter);
      badge.setAttribute("aria-hidden", "true");
      //: On a place's corner; under a word, so the word it is for can still be read.
      const corner = r.width > 60 && r.height > 44;
      badge.style.left = `${corner ? r.right - 14 : r.left + r.width / 2}px`;
      badge.style.top = `${corner ? r.top + 6 : Math.min(innerHeight - 12, r.bottom + 4)}px`;
      shown.set(letter, { node, badge });
    };
    rail.forEach((tab, i) => put($(`tab-btn-${tab}`), String(i + 1)));
    put($("blend-find"), "F");
    const open = document.querySelector(".modal:not(.hidden), dialog[open]");
    const room = open || document;
    const rest = room.querySelectorAll(open ? "button, input, select, textarea" : ".blend-main button, .blend-foot button, .blend-parts button, .tab-page:not(.hidden) :is(.dock, .blend-page-bar, .blend-box, .chat-dock, .library-filters) :is(button, input, select, textarea, summary)");
    for (const node of rest) {
      const name = `${node.getAttribute("aria-label") || node.innerText || node.placeholder || ""}`.toUpperCase().replace(/[^A-Z]/g, "");
      put(node, [...name, ..."QWZXJKVYBPUHMIOASE"].find((l) => !shown.has(l) && !theirs.has(l)));
    }
    document.body.append(...[...shown.values()].map((s) => s.badge));
  };
  document.addEventListener("keydown", (e) => {
    if (e.key === "Alt" && !e.ctrlKey && !e.shiftKey && !e.metaKey) {
      if (!e.repeat && !shown && !timer) timer = setTimeout(show, 350);
      if (shown) e.preventDefault();
      return;
    }
    clearTimeout(timer);
    timer = 0;
    const letter = /^(?:Key|Digit)(\w)$/.exec(e.code)?.[1];
    //: Known by heart, it is pressed before the letters show, and does the same. Not on a Mac, where Option writes a sign.
    if (!shown && letter && e.altKey && !e.ctrlKey && !e.shiftKey && !e.metaKey && !/Mac/.test(navigator.platform)) show();
    if (!shown) return;
    const hit = shown.get(letter);
    hide();
    if (!hit) return;
    e.preventDefault();
    e.stopPropagation();
    hit.node.matches("input, textarea, select") ? hit.node.focus() : hit.node.click();
  }, true);
  document.addEventListener("keyup", (e) => {
    if (e.key !== "Alt") return;
    if (shown) e.preventDefault();
    hide();
  }, true);
  window.addEventListener("blur", hide);
};

// --- Dashboard ---------------------------------------------------------------------------------------------------------
//: A note the box wrote can be taken back, as one written on Notes can.
blend.offerNoteUndo = (id, text) => {
  const again = async () => {
    blend.data = null;
    blend.dashboard();
    await refreshEntries([id]);
    renderDashboard({ refresh: true });
  };
  offerUndo(
    "Created a note",
    "Note kept",
    async () => {
      await api(`/entries/${id}`, { method: "DELETE" });
      //: The words are yours again, where you wrote them, unless you have begun on others.
      const field = $("blend-box-text");
      if (!field.value) (field.value = text), field.dispatchEvent(new Event("input"));
      await again();
    },
    async () => {
      await api(`/entries/${id}/restore`, { method: "POST" });
      await again();
    }
  );
};
//: **The one box.** Enter does what the lit word says; a question lights Ask, "remind me" lights Remind, a press overrides.
//: Under a finger there is no Shift: Return is a new line of the note, and the button, which is always there to see, keeps it.
blend.box = () => {
  const box = blend.el("form", "blend-box");
  const field = blend.el("textarea");
  field.id = "blend-box-text";
  field.rows = 1;
  field.placeholder = "Write it down, or ask";
  field.setAttribute("aria-label", field.placeholder);
  const foot = blend.el("div", "blend-box-foot");
  foot.setAttribute("role", "radiogroup");
  foot.setAttribute("aria-label", "What Enter does");
  const go = blend.el("button", "blend-box-go");
  //: What a reminder will be, said while it is typed: the server's own reading, and nothing is made.
  const says = blend.el("span", "blend-box-when");
  says.setAttribute("aria-live", "polite");
  field.value = prefs.get("boxDraft", "");
  const finger = matchMedia("(pointer: coarse)");
  let kind = "note";
  let chosen = false;
  let asked = 0;
  const said = (at) => {
    const words = blend.when(at);
    return words[0].toUpperCase() + words.slice(1) + (/ at |^this/.test(words) ? "" : ` at ${blend.clock(at)}`);
  };
  const when = () => {
    clearTimeout(asked);
    const text = field.value.trim();
    if (kind !== "remind" || !text) return void (says.textContent = text && kind === "note" && !finger.matches ? "Shift+Enter for a new line" : "");
    asked = setTimeout(async () => {
      await ensureModule("dateField");
      const read = await dateFieldWire.read(text, false, { silent: true, readOnly: true }).catch(() => null);
      if (field.value.trim() === text && kind === "remind") says.textContent = read ? said(new Date(`${read.date}T${read.time}`)) : "Say a day or a time";
    }, 250);
  };
  const kinds = { note: ["Note", "Keep note"], ask: ["Ask", "Ask your notes"], remind: ["Remind me", "Set reminder"] };
  const set = (name) => {
    kind = name;
    for (const b of foot.querySelectorAll("[role=radio]")) b.setAttribute("aria-checked", String(b.dataset.kind === name));
    go.replaceChildren(kinds[name][1], ...(finger.matches ? [] : [blend.el("kbd", "", "Enter")]));
    field.enterKeyHint = finger.matches && name === "note" ? "enter" : "send";
    go.hidden = !field.value.trim();
    when();
  };
  for (const [name, [word]] of Object.entries(kinds)) {
    const b = blend.el("button", "", word);
    b.type = "button";
    b.dataset.kind = name;
    b.setAttribute("role", "radio");
    b.addEventListener("click", () => ((chosen = true), set(name), field.focus()));
    foot.append(b);
  }
  //: On a phone the line has no New, so what else can be started stands at the end of the box's own row.
  const other = blend.button("dots-three", "Something else", () => blend.menu(other, blend.quick), "blend-other");
  other.setAttribute("aria-haspopup", "menu");
  other.setAttribute("aria-label", other.textContent);
  foot.append(says, other, go);
  const read = () => {
    const text = field.value.trim();
    text ? prefs.set("boxDraft", field.value) : prefs.remove("boxDraft"); // unsent words outlive a reload
    if (!text) chosen = false;
    if (!chosen) set(/\?$/.test(text) ? "ask" : /^remind me\b/i.test(text) ? "remind" : "note");
    else set(kind);
  };
  field.addEventListener("input", read);
  field.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing && field.enterKeyHint === "send") e.preventDefault(), box.requestSubmit();
  });
  box.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = field.value.trim();
    if (!text) return;
    const doing = kind;
    //: Emptied as it is sent, not when the answer comes: what is typed next is the next thing, and none of it is lost.
    field.value = "";
    read();
    try {
      if (doing === "ask") {
        switchTab("chat");
        $("chat-new").click();
        await sendChatMessage(text);
      } else if (doing === "remind") {
        toast(reminderMadeUndo.says(await reminderMadeUndo.make(text)));
      } else {
        const made = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: text, defer_filing: true }) });
        blend.floor.fresh = made.id;
        blend.offerNoteUndo(made.id, text);
      }
      if (doing !== "ask") blend.data = null, blend.dashboard(), loadEntries().then(() => renderDashboard({ refresh: true }));
    } catch (error) {
      toast(error.message, true);
      field.value = [text, field.value].filter(Boolean).join("\n"); // the words come back to the box
      chosen = true;
      set(doing);
      read();
    }
  });
  box.append(field, foot);
  read();
  return box;
};

//: **The floor**: one tile a note, one patch a subject. A patch grows outward from its middle, so its oldest notes are its
//: heart and what is new is at its edge, still bright. Point at a tile and the notes it is joined to light up with it: the
//: constellation, on a floor. From the keyboard it is one stop of the Tab walk and the arrows step to the nearest tile.
blend.floor = (host, { notes, due, byId }) => {
  const W = host.clientWidth;
  const H = host.clientHeight;
  if (!W || !H) return;
  //: What the words under the tiles take: no tile and no name stands behind them.
  const room = H - (W < 500 ? 112 : 88);
  const { shown, r, cells, seeds, tiles } = blend.floor.lay(notes, W, H, room);
  const points = (x, y, size) => [0, 1, 2, 3, 4, 5].map((i) => `${(x + size * Math.sin((i * Math.PI) / 3)).toFixed(1)},${(y - size * Math.cos((i * Math.PI) / 3)).toFixed(1)}`).join(" ");
  const svg = blend.svg("svg", { viewBox: `0 0 ${W} ${H}`, tabindex: 0, role: "application", "aria-label": `${shown.length} notes as tiles. Arrow keys move, Enter opens.` });
  const ground = blend.svg("path", { class: "blend-cell", d: cells.map((c) => `M${points(c.x, c.y, r).replaceAll(" ", "L")}Z`).join("") }, svg);
  ground.setAttribute("aria-hidden", "true");
  const now = Date.now();
  const at = new Map();
  for (const t of tiles) {
    const days = (now - t.note.at) / 86400000;
    //: New is vivid and settles towards the ground it lies on: down into the dark, up into the paper.
    const age = Math.min(1, Math.sqrt(Math.max(0, days) / 30));
    t.shape = blend.svg("polygon", { points: points(t.x, t.y, r - 1.25), class: `blend-tile${t.note.id === blend.floor.fresh ? " is-new" : ""}` }, svg);
    t.shape.style.fill = `oklch(from ${categoryDotColour(t.note.subject)} ${(blend.dark() ? 0.72 - 0.36 * age : 0.66 + 0.2 * age).toFixed(3)} ${(blend.dark() ? 0.12 - 0.072 * age : 0.13 - 0.085 * age).toFixed(3)} h)`;
    at.set(t.note.id, t);
  }
  const joins = blend.svg("path", { class: "blend-joins" }, svg);
  const named = blend.floor.names(svg, seeds);
  for (const d of due) {
    const t = at.get(d.note);
    if (!t || t.due) continue;
    t.due = d;
    //: At the foot of its tile, or at the head of it where a subject's name runs across the foot.
    const foot = t.y + r * 0.52;
    const under = named.some((n) => Math.abs(n.x - t.x) < n.wide / 2 + 4 && foot > n.y - 18 && foot < n.y + 8);
    blend.svg("circle", { cx: t.x, cy: under ? t.y - r * 0.52 : foot, r: Math.max(2.5, r * 0.15), class: "blend-due-dot" }, svg);
  }
  const says = blend.el("div", "blend-floor-says");
  const words = blend.el("p", "");
  says.append(words);
  if (document.querySelector('#dash-grid > [data-widget="art"]')) says.append(blend.floor.views());
  const rest = () => words.replaceChildren(blend.el("b", "", `${nounCount(notes.length, "note")}, a tile each`), blend.el("span", "", due.length ? "Strong colour is new. A dot is due." : "Strong colour is new."));
  let picked = null;
  //: Pointing at a subject's name lights its whole patch and says what a press does.
  const patch = (name) => {
    const own = name ? tiles.filter((t) => t.note.subject === name) : [];
    host.classList.toggle("is-patch", own.length > 0);
    if (!own.length) return rest();
    for (const t of tiles) t.shape.classList.toggle("is-lit", own.includes(t));
    words.replaceChildren(blend.el("b", "", name), blend.el("span", "", `${nounCount(own.length, "note")}. Press to open the subject.`));
  };
  const pick = (t) => {
    if (host.classList.contains("is-patch")) patch(null);
    if (t === picked) return;
    for (const x of tiles) x.shape.classList.remove("is-picked", "is-lit");
    picked = t;
    host.classList.toggle("is-picking", Boolean(t));
    if (!t) return joins.setAttribute("d", ""), rest();
    const near = [...new Set([...t.note.to, ...notes.filter((n) => n.to.includes(t.note.id)).map((n) => n.id)])].map((id) => at.get(id)).filter(Boolean);
    t.shape.classList.add("is-picked", "is-lit");
    for (const n of near) n.shape.classList.add("is-lit");
    joins.setAttribute("d", near.map((n) => `M${t.x},${t.y}L${n.x},${n.y}`).join(""));
    words.replaceChildren(blend.el("b", "", t.note.name), blend.el("span", "", [t.note.subject, blend.when(t.note.at), t.due && `due ${blend.when(t.due.at)}`, near.length && `joined to ${near.length}`].filter(Boolean).join(", ")));
  };
  blend.floor.hands(svg, { tiles, r, pick, patch, picked: () => picked });
  rest();
  host.replaceChildren(...host.querySelectorAll(":scope > .dash-body"), svg, says);
  blend.floor.fresh = null;
};
//: Where each note's tile stands: a patch for each subject, grown cell by cell from its seed.
blend.floor.lay = (notes, W, H, room) => {
  const shown = notes.slice(-600);
  const groups = new Map();
  for (const n of shown) groups.set(n.subject, [...(groups.get(n.subject) || []), n]);
  const subjects = [...groups.keys()].sort((a, b) => groups.get(b).length - groups.get(a).length);
  const r = Math.max(9, Math.min(34, Math.sqrt((W * room * 0.7) / (Math.max(shown.length, 24) * 2.6))));
  const step = r * Math.sqrt(3);
  const cells = [];
  for (let row = -1; row * r * 1.5 < H + r; row++) for (let col = -1; col * step < W + step; col++) cells.push({ x: col * step + (row & 1 ? step / 2 : 0), y: row * r * 1.5 });
  //: Seeds on a sunflower spiral, the largest in the middle; each patch then takes its nearest free cell in its turn.
  const seeds = subjects.map((name, i) => {
    const far = subjects.length > 1 ? Math.sqrt((i + 0.35) / subjects.length) : 0;
    const turn = i * 2.39996 - 0.9;
    return { name, x: W / 2 + Math.cos(turn) * far * W * 0.38, y: room * 0.5 + Math.sin(turn) * far * room * 0.42, left: [...groups.get(name)] };
  });
  const free = new Set(cells.filter((c) => c.y > r * 0.6 && c.y < room - r * 0.8 && c.x > step * 0.6 && c.x < W - step * 0.6));
  const tiles = [];
  //: The patch furthest behind its share takes the next cell, so all of them close together and none is walled in; a cell
  //: that touches its own patch is worth a longer reach than one that does not.
  for (const s of seeds) (s.all = s.left.length), (s.own = []);
  while (free.size) {
    const s = seeds.filter((x) => x.left.length).sort((x, y) => x.own.length / x.all - y.own.length / y.all)[0];
    if (!s) break;
    let best = null;
    let near = Infinity;
    for (const c of free) {
      const touches = !s.own.length || s.own.some((o) => Math.hypot(o.x - c.x, o.y - c.y) < step * 1.1);
      const d = Math.hypot(c.x - s.x, c.y - s.y) + (touches ? 0 : 1e4);
      if (d < near) (near = d), (best = c);
    }
    free.delete(best);
    const tile = { note: s.left.shift(), ...best };
    s.own.push(tile);
    tiles.push(tile);
  }
  return { shown, r, cells, seeds, tiles };
};
//: Each patch's name, on its heart.
blend.floor.names = (svg, seeds) => {
  const named = [];
  for (const s of seeds) {
    //: The name stands on the patch's heart, its oldest and darkest tiles.
    const own = s.own.slice(0, 3);
    if (!own.length) continue;
    const mid = { x: own.reduce((a, t) => a + t.x, 0) / own.length, y: own.reduce((a, t) => a + t.y, 0) / own.length + 5, wide: s.name.length * 9.5 };
    //: Two small patches side by side can put their names on one line: the later one steps down clear of it.
    for (const n of named) if (Math.abs(n.x - mid.x) < (n.wide + mid.wide) / 2 && Math.abs(n.y - mid.y) < 20) mid.y = n.y + (mid.y < n.y ? -20 : 20);
    //: A patch at the edge keeps its whole name inside the picture.
    mid.x = Math.max(mid.wide / 2 + 4, Math.min(svg.viewBox.baseVal.width - mid.wide / 2 - 4, mid.x));
    named.push(mid);
    const word = blend.svg("text", { class: "blend-patch-name", x: mid.x, y: mid.y }, svg);
    word.textContent = s.name;
    word.addEventListener("click", () => blend.subject(s.name));
  }
  return named;
};
//: The pointer and the keys on the floor: `pick` lights a tile, `picked` says which is lit.
blend.floor.hands = (svg, { tiles, r, pick, patch, picked }) => {
  const under = (e) => {
    const box = svg.getBoundingClientRect();
    const x = e.clientX - box.x;
    const y = e.clientY - box.y;
    const t = tiles.reduce((a, b) => ((b.x - x) ** 2 + (b.y - y) ** 2 < (a.x - x) ** 2 + (a.y - y) ** 2 ? b : a), tiles[0]);
    return t && Math.hypot(t.x - x, t.y - y) < Math.max(r, 16) ? t : null;
  };
  svg.addEventListener("pointermove", (e) => {
    if (e.pointerType === "touch") return;
    const name = e.target.closest(".blend-patch-name")?.textContent;
    pick(name ? null : under(e));
    if (name) patch(name);
  });
  svg.addEventListener("pointerleave", () => pick(null));
  svg.addEventListener("click", (e) => {
    if (e.target.closest(".blend-patch-name")) return;
    const t = under(e);
    if (t) blend.open(t.note);
  });
  svg.addEventListener("focus", () => svg.matches(":focus-visible") && !picked() && pick(tiles.reduce((a, b) => (b.note.at > a.note.at ? b : a), tiles[0])));
  svg.addEventListener("blur", () => pick(null));
  svg.addEventListener("keydown", (e) => {
    const way = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowUp: [0, -1] }[e.key];
    const on = picked();
    if (e.key === "Enter" && on) return e.preventDefault(), blend.open(on.note);
    if (!way || !on) return;
    e.preventDefault();
    const ahead = tiles.map((t) => ({ t, along: (t.x - on.x) * way[0] + (t.y - on.y) * way[1], off: Math.abs((t.x - on.x) * way[1]) + Math.abs((t.y - on.y) * way[0]) })).filter((o) => o.along > 2);
    if (ahead.length) pick(ahead.reduce((a, b) => (b.along + b.off * 2 < a.along + a.off * 2 ? b : a)).t);
  });
};
//: Two pictures of the same notes in one place: the floor, and the constellation, which is the app's own widget stood there.
blend.floor.views = () => {
  const now = document.documentElement.dataset.floor === "sky" ? "sky" : "tiles";
  const group = blend.el("div", "seg blend-views");
  group.setAttribute("role", "group");
  group.setAttribute("aria-label", "Your notebook as");
  for (const [value, word] of [["tiles", "Tiles"], ["sky", "Sky"]]) {
    const b = blend.el("button", value === now ? "active" : "", word);
    b.type = "button";
    b.setAttribute("aria-pressed", String(value === now));
    b.addEventListener("click", () => {
      document.documentElement.dataset.floor = value;
      for (const x of group.children) x.classList.toggle("active", x === b), x.setAttribute("aria-pressed", String(x === b));
      blend.floor.sky();
    });
    group.append(b);
  }
  return group;
};
//: The constellation is drawn by its own widget; its body stands in the floor while Sky is chosen, and a redraw of the
//: widgets makes a new one, which takes the old one's place.
blend.floor.sky = () => {
  const floor = $("blend-floor");
  const fresh = document.querySelector('#dash-grid > [data-widget="art"] > .dash-body');
  if (!floor || dashEditMode || document.documentElement.dataset.floor !== "sky" || !fresh) return;
  floor.querySelector(".dash-body")?.remove();
  fresh.querySelector(".art-holder")?.setAttribute("data-fills", "1");
  floor.prepend(fresh);
  window.dispatchEvent(new Event("resize"));
};
blend.dashboard = async () => {
  const page = $("tab-dashboard");
  let open = $("blend-open");
  if (!open) {
    open = blend.el("p", "blend-open");
    open.id = "blend-open";
    const floor = blend.el("section", "blend-floor");
    floor.id = "blend-floor";
    floor.setAttribute("aria-label", "Your notebook as a floor of tiles");
    page.querySelector(".dash-head").after(open, blend.box(), $("dash-submessage"));
    //: Wide, it stands beside the page and does not scroll with it; on a phone it is the next thing down.
    blend.two.matches ? document.body.append(floor) : page.querySelector(".blend-box").after(floor);
    blend.watch($("dash-grid"), { childList: true }, () => blend.floor.sky());
    observeSize(floor, { write: () => blend.dashboard.data && blend.floor(floor, blend.dashboard.data) });
  }
  const data = await blend.read();
  if (blend.dashboard.data === data) return;
  blend.dashboard.data = data;
  open.replaceChildren(...blend.sentence(data));
  blend.floor($("blend-floor"), data);
};

// --- Notes -------------------------------------------------------------------------------------------------------------
//: **A note is a page**, drawn by the app's own card (`entryItem`, as the phone's note page is), so a tick, a tag and the
//: menu work here as they do in the list. Beside it, what is already known: each linked note in its own words with the
//: reason it is linked, the notes that point here, and what is due.
blend.note = async (id, { focus = false, quiet = false } = {}) => {
  const page = blend.note.page();
  if (!page) return;
  //: Another note is being written in on this page: it is saved, dropped or stayed with, as the app asks everywhere else.
  const writing = appState.get("note");
  if (writing !== null && writing !== id && page.querySelector(".note-edit-box")) {
    if (!(await noteFormMayClose({ opening: true }))) return;
    blend.note.id = null;
    await closeNoteForm();
  }
  blend.note.id = id;
  for (const li of $("entry-list").querySelectorAll("li.is-open-note")) li.classList.remove("is-open-note");
  noteRowFor(id)?.classList.add("is-open-note");
  await ensureModule("entryCard");
  const entry = await fullEntry(id).catch(() => null);
  if (blend.note.id !== id) return;
  if (!entry) return page.replaceChildren(), (blend.note.id = null);
  //: A write elsewhere asks for this page again: the same words are left alone, where they are scrolled and selected.
  const drawn = JSON.stringify(entry);
  const same = quiet && page.dataset.drawn === drawn;
  page.dataset.drawn = drawn;
  if (same) return blend.note.aside(entry, page.querySelector(".blend-page"), page.querySelector(".blend-beside"));
  const title = blend.name(entry);
  const article = blend.el("article", "blend-page");
  const list = blend.el("ul", "entry-list blend-page-list");
  //: Drawn open, as the phone's page is: a folded card runs its paragraphs together and its tick boxes are a picture.
  const wasOpen = expandedNotes.has(id);
  expandedNotes.add(id);
  const item = entryItem(entry, { actions: writing !== id, host: article });
  if (!wasOpen) expandedNotes.delete(id);
  item.querySelector(".entry-content")?.classList.remove("entry-clamped");
  item.querySelector(":scope > .entry-more")?.remove();
  entryItem.dropRepeatedTitle(item, title);
  let head = item.querySelector(".entry-title");
  if (!head) {
    item.prepend((head = blend.el("p", "entry-title", title)));
    const whole = noteNamePlain(entry.content) === title;
    if (!entry.title && !(whole && blend.offFirstLine(item.querySelector(".entry-content")))) head.classList.add("visually-hidden");
  }
  blend.unfilled(item);
  blend.closer(item);
  head.setAttribute("role", "heading");
  head.setAttribute("aria-level", "2");
  list.append(item);
  const bar = blend.el("div", "blend-page-bar");
  const edit = blend.el("button", "blend-edit", "Edit");
  edit.type = "button";
  edit.addEventListener("click", () => openNoteEditor(id));
  const actions = item.querySelector(".entry-actions");
  //: The star is said once, by its button; the pencil is the word beside it.
  for (const twin of item.querySelectorAll(".chip.favourite, .entry-actions > button:has(.ph-pencil-simple)")) twin.remove();
  bar.append(blend.where(entry), blend.day(entry), ...(actions ? [...actions.childNodes] : []), edit);
  article.append(bar, list);
  const beside = blend.el("aside", "blend-beside");
  beside.setAttribute("aria-label", "What you already know");
  const held = page.contains(document.activeElement);
  const kept = page.dataset.note === String(id) ? page.scrollTop : 0;
  page.dataset.note = id;
  page.replaceChildren(article, beside);
  page.scrollTop = kept;
  if (held) edit.focus({ preventScroll: true });
  if (focus) article.tabIndex = -1, article.focus({ preventScroll: true });
  blend.note.form();
  return blend.note.aside(entry, article, beside);
};
//: A part of a meeting nobody has filled in yet says so, instead of a lone dash or an empty tick box.
blend.unfilled = (item) => {
  for (const head of item.querySelectorAll(".meeting-open:scope .note-heading")) {
    const under = [];
    for (let next = head.nextSibling; next && !next.classList?.contains("note-heading"); next = next.nextSibling) under.push(next);
    if (under.some((n) => /[\p{L}\p{N}]/u.test(n.textContent) || n.querySelector?.("img"))) continue;
    under.forEach((n) => n.remove());
    head.after(blend.el("span", "blend-none", "\n\nNone yet.\n\n"));
  }
};
//: The line under a heading starts under it: the empty line written between them is the page's to give.
blend.closer = (item) => {
  for (const head of item.querySelectorAll(".entry-content .note-heading")) {
    const walk = document.createTreeWalker(head.parentElement, NodeFilter.SHOW_TEXT);
    walk.currentNode = head;
    let next = walk.nextNode();
    while (next && head.contains(next)) next = walk.nextNode();
    if (next) next.data = next.data.replace(/^\n{2,}/, "\n");
  }
};
//: **Who is in the room**: beside a meeting, each person with a mark, who they are to you, and the last note that names them.
blend.company = async (item, entry) => {
  const names = [...(item?.querySelectorAll(".meeting-glance .is-name") || [])].map((b) => b.textContent.trim());
  if (!names.length) return [];
  const [{ notes }, held] = await Promise.all([blend.read(), apiJson("/contacts?limit=500", { silent: true }).catch(() => null)]);
  const known = new Map((held?.contacts || []).map((c) => [c.name.toLowerCase(), c]));
  return [blend.el("h3", "", "In the room"), ...names.map((name) => {
    const who = blend.el("div", "blend-who");
    const mark = blend.el("span", "contacts-avatar", name.split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase());
    mark.setAttribute("aria-hidden", "true");
    mark.style.setProperty("--subject", categoryDotColour(name));
    const says = blend.el("div", "", thingKind.link("person", name, name));
    const about = known.get(name.toLowerCase())?.description;
    if (about) says.append(blend.el("p", "", about));
    const last = notes.filter((n) => n.id !== entry.id && !n.text.startsWith("## Agenda") && n.text.includes(name.split(" ")[0])).at(-1);
    if (last) says.append(blend.el("small", "", "Last in ", blend.link(last)));
    who.append(mark, says);
    return who;
  })];
};
blend.day = (entry) => {
  //: "Friday, December 4", and "December 4" where the page is narrow.
  const at = parseServerTime(entry.created_at);
  const day = blend.el("span", "blend-made");
  day.append(blend.el("span", "blend-roomy", `${at.toLocaleDateString(undefined, { weekday: "long" })}, `), at.toLocaleDateString(undefined, { day: "numeric", month: "long" }));
  return day;
};
blend.where = (entry) => {
  const where = blend.el("button", "blend-where", entry.category || "Unfiled");
  where.type = "button";
  where.title = `Show ${entry.category || "unfiled"} notes`;
  where.style.setProperty("--subject", categoryDotColour(entry.category || ""));
  where.addEventListener("click", () => blend.subject(entry.category));
  return where;
};
blend.note.aside = async (entry, article, beside) => {
  const [data, back, company] = await Promise.all([blend.read(), apiJson(`/entries/${entry.id}/backlinks`, { silent: true }).catch(() => null), blend.company(article, entry)]);
  if (blend.note.id !== entry.id || !beside?.isConnected) return;
  beside.replaceChildren(...blend.beside(entry, data, back, company));
  blend.level(article, beside, blend.name(entry));
};
//: **The note is written where it is read.** The app draws its form in the list's row; the form itself (its caret, its
//: half-written words, its editor) moves to the page and a plain row takes its place. A second one, drawn because the list
//: was drawn again meanwhile, is dropped for the one being written in.
blend.note.form = () => {
  const open = $("blend-note")?.querySelector(".blend-page-list > li");
  const asked = $("entry-list").querySelector(":scope > li:has(.note-edit-box)");
  const id = appState.get("note");
  if (!asked) return Boolean(open?.querySelector(".note-edit-box")) && id === null && blend.note(blend.note.id).then(() => $("blend-note").querySelector(".blend-edit")?.focus({ preventScroll: true }));
  const entry = allEntries.find((e) => e.id === id);
  if (!entry || !blend.two.matches) return;
  if (blend.note.id !== id) return blend.note(id);
  //: Its page is still being fetched and another's stands there: the page asks for the form itself once it is drawn.
  if ($("blend-note").dataset.note !== String(id)) return;
  const held = document.activeElement;
  const keep = asked.contains(held) && held;
  asked.replaceWith(entryItem(entry, { host: $("entry-list") }));
  noteRowFor(id)?.classList.add("is-open-note");
  if (open.querySelector(".note-edit-box") && !asked.anew) return (entryItem.live = open), (renderEditForm.bodyKeys = blend.note.keys);
  blend.note.keys = renderEditForm.bodyKeys;
  open.replaceWith(asked);
  asked.closest(".blend-page").classList.add("is-writing");
  (keep || asked.querySelector(".note-edit-box")).focus({ preventScroll: true });
};
//: **A past note stands level with the line it bears on.** By rule: the words of its title and of the reason it is linked,
//: less the ones this note's own title already says, looked for in the page. The words found are underlined where they
//: stand (a highlight, so the note's own markup is not touched), and pointing at either lights both.
blend.words = (text) => (String(text || "").toLowerCase().match(/[\p{L}\p{N}]{4,}/gu) || []).map((w) => w.slice(0, 6)).filter((w) => !blend.words.dull.has(w));
blend.words.dull = new Set("with from that this then than them they what when where which week weeks notes note about into over have before after next first last three four five days month other every".split(" ").map((w) => w.slice(0, 6)));
blend.level = (article, beside, title) => {
  const content = article.querySelector(".entry-content");
  const rows = [...beside.querySelectorAll(".blend-gloss")];
  if (!content || !rows.length || !window.CSS?.highlights) return;
  const own = new Set(blend.words(title));
  const lines = [];
  const walk = document.createTreeWalker(content, NodeFilter.SHOW_TEXT);
  for (let t; (t = walk.nextNode()); ) lines.push([...t.data.matchAll(/[\p{L}\p{N}]{4,}/gu)].map((m) => ({ t, word: m[0].toLowerCase().slice(0, 6), from: m.index, to: m.index + m[0].length })));
  const found = [];
  for (const row of rows) {
    const name = blend.words(row.querySelector("b").textContent).filter((w) => !own.has(w));
    let best = null;
    //: The most of its words that stand together: neighbours are one phrase, one word alone stands alone.
    lines.forEach((line, i) => line.forEach((first) => {
      if (!name.includes(first.word)) return;
      const hits = line.filter((h) => h.from >= first.from && h.to - first.from < 40 && name.includes(h.word));
      const score = new Set(hits.map((h) => h.word)).size;
      if (score > (best?.score || 0)) best = { score, first, last: hits.at(-1), at: i * 1e5 + first.from };
    }));
    if (!best) continue;
    const range = new Range();
    range.setStart(best.first.t, best.first.from);
    range.setEnd(best.last.t, best.last.to);
    found.push({ row, range, at: best.at });
  }
  found.sort((a, b) => a.at - b.at);
  const lit = (one) => {
    CSS.highlights.set("blend-lit", new Highlight(...(one ? [one.range] : [])));
    for (const f of found) f.row.classList.toggle("is-lit", f === one);
  };
  CSS.highlights.set("blend-said", new Highlight(...found.map((f) => f.range)));
  lit(null);
  const head = rows[0].previousElementSibling;
  let after = head;
  for (const f of found) after.after(f.row), (after = f.row), f.row.classList.add("is-level");
  const rest = rows.filter((r) => !r.classList.contains("is-level"));
  //: What bears on a line is never behind "more"; what is only linked is, past the fifth of all of them.
  for (const f of found) f.row.classList.remove("is-more");
  rest.forEach((r, i) => r.classList.toggle("is-more", rows.length > 6 && found.length + i >= Math.max(5, found.length + 1)));
  const behind = rest.filter((r) => r.classList.contains("is-more")).length;
  const more = beside.querySelector(".blend-more");
  if (more) behind ? (more.textContent = `${behind} more`) : more.remove();
  if (found.length && rest.length) rest[0].before(blend.el("h3", "", "Also linked"));
  for (const f of found) for (const [type, on] of [["pointerenter", f], ["focus", f], ["pointerleave", null], ["blur", null]]) f.row.addEventListener(type, () => lit(on));
  content.addEventListener("pointermove", (e) => lit(found.find((f) => [...f.range.getClientRects()].some((r) => e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom)) || null));
  content.addEventListener("pointerleave", () => lit(null));
  const stand = () => {
    const level = beside.getBoundingClientRect().left >= article.getBoundingClientRect().right;
    const want = found.map((f) => (level ? f.range.getBoundingClientRect().top : 0));
    for (const f of found) f.row.style.marginTop = "";
    let pushed = 0;
    if (head) head.style.marginTop = "";
    const tops = found.map((f) => f.row.getBoundingClientRect().top);
    found.forEach((f, i) => {
      const push = Math.max(0, Math.round(want[i] - tops[i] - pushed));
      //: The heading comes down with the first of them, so no gap opens under it.
      if (push) (i || !head ? f.row : head).style.marginTop = `${push}px`;
      pushed += push;
    });
  };
  blend.level.stop?.();
  const job = { write: stand };
  observeSize(article, job, true);
  blend.level.stop = () => observeSize.stop(article, job);
};
//: The first lines of a note as they were written, its title line and its marks taken out.
blend.excerpt = (note, most = 96, near = null) => {
  const lines = String(note?.text || "").split("\n").map((l) => l.replace(/^\s*([#>\-*]+|\d+[.)])\s+(\[[ xX]\]\s*)?/, "").replace(/\[\[|\]\]|[*_`]/g, "").trim()).filter(Boolean);
  if (lines[0] === note?.name) lines.shift();
  //: The sentence that shares most with the note being read, where one does; else how it begins.
  const said = near && lines.flatMap((l) => l.split(/(?<=[.!?])\s+/));
  const score = (l) => new Set(blend.words(l).filter((w) => near.has(w))).size;
  const best = said?.length > 1 ? said.reduce((a, b, i) => (score(b) > score(said[a]) ? i : a), 0) : 0;
  const words = (best ? said.slice(best) : lines).join(" ");
  return words.length > most ? `${words.slice(0, most).replace(/[\s,.;:]+\S*$/, "")}…` : words;
};
//: One past note as it stands beside your words: its name, what it says, why it is here.
blend.gloss = (note, reason, near) => {
  const a = blend.el("a", "blend-gloss");
  a.href = `#/notes/${note.id}`;
  a.style.setProperty("--subject", categoryDotColour(note.subject || ""));
  a.append(blend.el("b", "", note.name), blend.el("q", "", blend.excerpt(note, 96, near)));
  if (reason) a.append(blend.el("span", "", reason));
  a.addEventListener("click", (e) => (e.preventDefault(), blend.open({ id: note.id })));
  return a;
};
//: **Past notes beside what you are writing.** By rule, on this machine: a word counts for more the fewer notes hold it; a
//: note is shown when it shares two such words, or one that is in its name. After a pause, at most three, and nothing you
//: are typing moves. The words shared are the reason, so a wrong one can be seen to be wrong.
blend.whisper = () => {
  const field = $("entry-content");
  if (blend.whisper.on || !field) return;
  blend.whisper.on = true;
  const beside = blend.el("aside", "blend-beside blend-whisper");
  beside.setAttribute("aria-label", "From your notes");
  $("capture").append(beside);
  let later = 0, shown = "";
  const tell = async () => {
    const text = `${$("entry-title").value} ${field.value}`;
    const said = new Set(blend.words(text));
    const data = said.size && (await blend.read().catch(() => null));
    const held = data ? blend.whisper.find(said, data.notes) : [];
    const key = held.map((h) => h.note.id + h.shared.join()).join();
    if (key === shown) return;
    shown = key;
    const full = new Map((text.match(/[\p{L}\p{N}]{4,}/gu) || []).map((w) => [w.toLowerCase().slice(0, 6), w]));
    beside.replaceChildren(...(held.length ? [blend.el("h3", "", "What you already know")] : []), ...held.map((h) => blend.gloss(h.note, `Also says ${h.shared.map((w) => full.get(w)).slice(0, 3).join(", ")}`, said)));
  };
  const soon = () => (clearTimeout(later), (later = setTimeout(tell, 600)));
  for (const f of [field, $("entry-title")]) f.addEventListener("input", soon);
  soon();
};
blend.whisper.find = (said, notes) => {
  if (blend.whisper.of !== notes) {
    const held = new Map();
    blend.whisper.rows = notes.map((note) => ({ note, name: new Set(blend.words(note.name)), words: new Set(blend.words(`${note.name} ${note.text}`)) }));
    for (const row of blend.whisper.rows) for (const w of row.words) held.set(w, (held.get(w) || 0) + 1);
    Object.assign(blend.whisper, { of: notes, held });
  }
  const weight = (w) => Math.log(notes.length / blend.whisper.held.get(w));
  return blend.whisper.rows
    .map((row) => {
      const shared = [...said].filter((w) => row.words.has(w) && weight(w) > 1.2).sort((a, b) => weight(b) - weight(a));
      const named = shared.filter((w) => row.name.has(w));
      return { note: row.note, shared, score: shared.length > 1 || named.length ? shared.reduce((n, w) => n + weight(w) * (row.name.has(w) ? 2 : 1), 0) : 0 };
    })
    .filter((row) => row.score)
    .sort((a, b) => b.score - a.score)
    .slice(0, 3);
};
blend.beside = (entry, data, back, company = []) => {
  const out = [...company];
  const near = new Set(blend.words(data.byId.get(entry.id)?.text || entry.content));
  const gloss = (note, reason) => blend.gloss(note, reason, near);
  const due = data.due.filter((r) => r.note === entry.id);
  if (due.length) {
    out.push(blend.el("h3", "", "Coming up"), ...due.slice(0, 3).map((r) => {
      const p = blend.el("p", "blend-due", blend.el("b", "", r.name), blend.el("span", "", blend.when(r.at).replace(/^on /, "")));
      return p;
    }));
  }
  const seen = new Set([entry.id]);
  const links = (entry.links || []).filter((l) => !seen.has(l.entry_id) && seen.add(l.entry_id));
  const known = (l) => data.byId.get(l.entry_id) || { id: l.entry_id, name: l.preview, text: "" };
  //: A link with a reason says more than one without, so it comes first.
  links.sort((a, b) => Boolean(b.reason) - Boolean(a.reason));
  if (links.length) {
    out.push(blend.el("h3", "", "What you already know"));
    const rows = links.map((l) => gloss(known(l), l.reason));
    out.push(...rows);
    if (rows.length > 6) {
      rows.slice(5).forEach((r) => r.classList.add("is-more"));
      const more = blend.el("button", "blend-more", `${rows.length - 5} more`);
      more.type = "button";
      more.addEventListener("click", () => (more.remove(), rows.forEach((r) => r.classList.remove("is-more"))));
      out.push(more);
    }
  }
  const mentions = (back?.mentions || []).filter((m) => !seen.has(m.id ?? m.entry_id));
  if (mentions.length) out.push(blend.el("h3", "", "Mentioned, not linked"), ...mentions.slice(0, 3).map((m) => gloss(known({ entry_id: m.id ?? m.entry_id, preview: m.preview || m.name || m.title }))));
  if (!out.length) out.push(blend.el("p", "blend-none", "Nothing is linked to this note yet."));
  return out;
};
//: **A subject has a room**: everything about it, gathered where its notes are listed. Its tiles in the order they were
//: written, a sentence, what is still open in it, and the documents, boards, pictures and people that belong to it. A thing
//: nobody filed belongs where most of the words in its name are used; nothing is moved, and nothing here asks a model.
//: The Library's own way of opening a thing, fetched with it the first time.
blend.thing = (item) => ensureModule("libraryList").then(() => openLibraryItem(item)).catch((error) => toast(error.message, true));
blend.room = async (name) => {
  const wide = blend.two.matches;
  const page = wide ? blend.note.page() : $("browse");
  if (!page) return;
  blend.note.id = null;
  for (const li of $("entry-list").querySelectorAll("li.is-open-note")) li.classList.remove("is-open-note");
  const ask = (url) => apiJson(url, { silent: true }).catch(() => null);
  const [{ notes, due }, tasks, library, people] = await Promise.all([blend.read(), ask("/note-tasks"), ask("/library"), ask("/contacts?limit=500")]);
  if (blend.room.of !== name || blend.note.id || wide !== blend.two.matches) return;
  const own = notes.filter((n) => n.subject === name);
  const mine = new Set(own.map((n) => n.id));
  const room = blend.el("article", "blend-page blend-room has-subject");
  room.style.setProperty("--subject", categoryDotColour(name));
  const bar = blend.el("div", "blend-page-bar");
  const about = blend.button("chat-circle", "Ask", () => (switchTab("chat"), sendChatMessage(`What do I know about ${name}?`)), "blend-edit");
  about.append(blend.el("span", "blend-roomy", `about ${name}`));
  about.setAttribute("aria-label", `Ask about ${name}`);
  bar.append(blend.el("span", "blend-made", own.length ? `${nounCount(own.length, "note")} since ${own[0].at.toLocaleDateString(undefined, { day: "numeric", month: "long" })}` : "Nothing here yet"), about);
  const said = blend.el("p", "blend-room-says");
  const next = due.find((r) => mine.has(r.note));
  if (own.length) said.append("Last written: ", blend.link(own.at(-1)), ` ${blend.when(own.at(-1).at)}. `, ...(next ? ["Next is ", blend.link(next), `, ${blend.when(next.at)}.`] : []));
  room.append(bar, blend.el("h2", "", name), blend.room.tiles(own), said);
  const open = blend.room.open((tasks?.projects || []).filter((p) => mine.has(p.entry_id)), due.filter((r) => mine.has(r.note)));
  if (open.length) room.append(blend.room.part("Still open", open, open[0].children.length));
  const kept = blend.room.kept(name, notes, library?.items || library || []);
  const pictures = kept.filter((item) => item.kind === "image" && item.thumb_url);
  if (pictures.length) room.append(blend.room.part("Pictures", [blend.el("div", "blend-room-pictures", ...pictures.slice(0, 6).map((item) => {
    const b = blend.button("", "", () => blend.thing(item));
    b.title = item.title;
    b.replaceChildren(Object.assign(new Image(), { src: item.thumb_url, alt: item.title, loading: "lazy" }));
    return b;
  }))], pictures.length));
  const beside = blend.el("aside", "blend-beside");
  beside.setAttribute("aria-label", `Also in ${name}`);
  const row = (icon, word, kind, act) => {
    const b = blend.button(icon, word, act, "blend-room-row");
    b.append(blend.el("small", "", kind));
    return b;
  };
  const words = { document: ["file-text", "Document"], board: ["chalkboard", "Board"], map: ["tree-structure", "Map"], link: ["bookmark-simple", "Bookmark"], chat: ["chat-circle", "Chat"], recording: ["microphone", "Recording"], file: ["paperclip", "File"] };
  const things = kept.filter((item) => words[item.kind]).map((item) => row(words[item.kind][0], item.title, words[item.kind][1], () => blend.thing(item)));
  const also = (title, rows) => rows.length && (wide ? beside.append(blend.el("h3", "", title), ...rows) : room.append(blend.room.part(title, rows, rows.length)));
  also("Also here", things);
  const text = own.map((n) => n.text).join("\n");
  const named = (people?.contacts || []).filter((c) => text.includes(c.name));
  also("People", named.map((c) => row("user", c.name, "", () => ensureModule("contacts").then(() => openContact(c.id)))));
  const joined = (n) => n.to.length + own.filter((o) => o.to.includes(n.id)).length;
  const first = own.filter((n) => joined(n) > 1).sort((a, b) => joined(b) - joined(a)).slice(0, 3);
  also("Where to start", first.map((n) => blend.gloss(n, `Joined to ${joined(n)} notes`)));
  //: A phone has one column: the subject stands at the head of its own list, its parts folded to a line each.
  if (!wide) return page.querySelector(":scope > .blend-room")?.remove(), page.prepend(room);
  page.replaceChildren(room, beside);
  page.scrollTop = 0;
};
//: True when the list has just been turned to another subject, and the page with it.
blend.room.turned = () => {
  $("entry-list").classList.toggle("is-one-subject", Boolean(activeCategory));
  const same = activeCategory === (blend.room.of ?? null);
  if (same && (!activeCategory || blend.note.id)) return false;
  const at = blend.two.matches ? $("blend-note") : $("browse");
  if (same && at.querySelector(".blend-room")) return true;
  blend.room.of = activeCategory;
  if (activeCategory) return (blend.note.id = null), blend.room(activeCategory), true;
  for (const old of document.querySelectorAll(".blend-room")) old.remove();
  return false;
};
blend.room.part = (title, kids, count) => blend.two.matches
  ? blend.el("section", "blend-room-part", blend.el("h3", "", title), ...kids)
  : blend.el("details", "blend-room-part", blend.el("summary", "summary-line", title, blend.el("small", "", String(count)), blend.el("i", "ph ph-caret-right")), ...kids);
//: Its notes as the tiles they are on the Dashboard's floor, oldest first, two rows of them; each is a link to its note, and
//: the line under them names the one the pointer, the finger or the keyboard is on. A finger is wider than a tile, so it
//: slides along them and the name is what it presses; every note is in the list beside them too.
blend.room.tiles = (own) => {
  const box = blend.el("div", "blend-room-tiles");
  const said = blend.el("p", "blend-room-tile");
  const say = (n) => {
    box.querySelector(".is-on")?.classList.remove("is-on");
    if (!n) return said.replaceChildren(own.length > 1 ? "A tile a note, oldest first" : "");
    box.querySelector(`[data-note="${n.id}"]`).classList.add("is-on");
    said.replaceChildren(blend.link(n), ` ${blend.when(n.at)}`);
  };
  const at = (e) => own.find((n) => String(n.id) === document.elementFromPoint(e.clientX, e.clientY)?.closest("[data-note]")?.dataset.note);
  const strip = blend.el("div", "blend-room-strip");
  own.slice(-45).forEach((n, i, all) => {
    if (i % 15 === 0) strip.append(blend.el("div", ""));
    const a = blend.el("a", "", blend.el("i", ""), blend.el("span", "visually-hidden", n.name));
    a.href = `#/notes/${n.id}`;
    a.dataset.note = n.id;
    //: As on the floor: new is the strong colour, and what is old settles into the ground it lies on.
    const age = 1 - (i + 1) / all.length;
    a.style.setProperty("--lit", (blend.dark() ? 0.75 - 0.3 * age : 0.62 + 0.24 * age).toFixed(3));
    a.style.setProperty("--deep", (0.12 - 0.065 * age).toFixed(3));
    a.addEventListener("focus", () => say(n));
    strip.lastChild.append(a);
  });
  let finger = false;
  strip.addEventListener("pointerdown", (e) => ((finger = e.pointerType !== "mouse"), finger && say(at(e))));
  strip.addEventListener("pointermove", (e) => at(e) && say(at(e)));
  strip.addEventListener("pointerleave", (e) => e.pointerType === "mouse" && say());
  strip.addEventListener("click", (e) => {
    const tile = e.target.closest("[data-note]");
    if (!tile) return;
    e.preventDefault();
    if (!finger || !e.detail) blend.note(Number(tile.dataset.note));
  });
  box.append(strip, said);
  say();
  return box;
};
//: What is not done: the boxes still to tick in its notes, by the app's own tick (and its Undo), and its reminders.
blend.room.open = (projects, due) => {
  const row = (words, tick, where) => {
    const box = blend.el("input", "");
    box.type = "checkbox";
    box.addEventListener("change", () => tick(box));
    return blend.el("li", "", blend.el("label", "", box, blend.el("span", "blend-task-words", words)), where);
  };
  const rows = projects.flatMap((project) => project.tasks.filter((t) => !t.done).map((task) => {
    const where = blend.link({ id: project.entry_id, name: project.title });
    return row(task.text, (box) => ensureModule("tasksView").then(() => loadReminders.tickTask(project, task, box.checked)), where);
  }));
  const dated = due.map((r) => {
    const when = blend.button("", blend.when(r.at).replace(/^on /, ""), () => flashReminder(r.reminder.id), "blend-link");
    when.title = "Open this reminder";
    return row(r.name, (box) => loadReminders.tick(r.reminder, box), when);
  });
  return dated.length || rows.length ? [blend.el("ul", "", ...dated, ...rows)] : [];
};
//: A thing with no subject of its own goes where the words of its name are used most, if anywhere.
blend.room.kept = (name, notes, items) => {
  const held = new Map();
  for (const n of notes) for (const w of new Set(blend.words(`${n.name} ${n.text.slice(0, 600)}`))) {
    const by = held.get(w) || held.set(w, new Map()).get(w);
    by.set(n.subject, (by.get(n.subject) || 0) + 1);
  }
  return items.filter((item) => item.kind !== "note" && item.kind !== "tag" && item.kind !== "activity").filter((item) => {
    if (item.detail === name) return true;
    const votes = new Map();
    for (const w of new Set(blend.words(item.title))) {
      const by = [...(held.get(w) || [])].sort((a, b) => b[1] - a[1]);
      const all = by.reduce((n, [, c]) => n + c, 0);
      if (by.length && by[0][1] / all > 0.6) votes.set(by[0][0], (votes.get(by[0][0]) || 0) + by[0][1]);
    }
    return [...votes].sort((a, b) => b[1] - a[1])[0]?.[0] === name;
  });
};
blend.note.page = () => {
  let page = $("blend-note");
  const layout = document.querySelector("#tab-notes > .layout");
  if (page || !layout || !$("entry-list")) return page;
  page = blend.el("div", "blend-note");
  page.id = "blend-note";
  layout.querySelector(".tab-main").after(page);
  //: "All notes" opens the subjects over the list, where a column of them stood all day.
  const head = $("entries-heading");
  const opener = blend.el("button", "blend-subjects");
  opener.type = "button";
  opener.setAttribute("aria-expanded", "false");
  opener.setAttribute("aria-controls", "sidebar");
  head.replaceWith(opener);
  opener.append(head);
  const shut = (open) => (layout.classList.toggle("shows-subjects", open), opener.setAttribute("aria-expanded", String(open)));
  opener.addEventListener("click", () => shut(!layout.classList.contains("shows-subjects")));
  $("sidebar").addEventListener("click", (e) => e.target.closest("#category-list li") && setTimeout(() => shut(false), 120));
  document.addEventListener("pointerdown", (e) => layout.classList.contains("shows-subjects") && !e.target.closest("#sidebar, .blend-subjects, .action-menu, .modal") && shut(false));
  layout.addEventListener("keydown", (e) => e.key === "Escape" && layout.classList.contains("shows-subjects") && (shut(false), opener.focus()));
  const list = $("entry-list");
  list.addEventListener("click", (e) => {
    const li = e.target.closest("li[data-id]");
    if (!li || !blend.two.matches || (typeof selectMode !== "undefined" && selectMode) || li.querySelector("textarea")) return;
    if (e.target.closest("button, a, input, select")) return;
    e.stopPropagation();
    blend.note(Number(li.dataset.id));
  }, true);
  //: Single keys on the list, as a list of mail has them: j and k move, Enter reads, e edits.
  document.addEventListener("keydown", (e) => {
    if (document.body.dataset.tab !== "notes" || e.ctrlKey || e.metaKey || e.altKey || !/^[jke]$/.test(e.key)) return;
    if (e.target.closest("input, textarea, select, [contenteditable], .modal") || $("browse").classList.contains("hidden")) return;
    if (e.key === "e") return blend.note.id && (e.preventDefault(), openNoteEditor(blend.note.id));
    const rows = [...list.querySelectorAll("li[data-id]")];
    const at = rows.findIndex((li) => Number(li.dataset.id) === blend.note.id);
    const li = rows[Math.min(rows.length - 1, Math.max(0, at + (e.key === "j" ? 1 : -1)))];
    if (!li) return;
    e.preventDefault();
    li.scrollIntoView({ block: "nearest" });
    blend.note(Number(li.dataset.id));
  });
  let jumped = typeof lastOpenedEntryId === "number" ? lastOpenedEntryId : null;
  blend.watch(list, { childList: true }, () => {
    //: A note reached from elsewhere (a search, a link, the graph) is the page too: `flashEntry` says which.
    if (typeof lastOpenedEntryId === "number" && lastOpenedEntryId !== jumped) return blend.note((jumped = lastOpenedEntryId));
    if (blend.room.turned()) return;
    const li = blend.note.id && noteRowFor(blend.note.id);
    if (li) li.classList.add("is-open-note");
    if (!blend.note.id) return blend.notes();
    blend.note.form();
    //: What the menu asks for ("Remind me", "Add to thread") the app draws in the list's row; here it belongs under the note.
    const open = page.querySelector(".blend-page-list > li:not(:has(.note-edit-box))");
    const had = open?.querySelector(":scope > .inline-action");
    const asked = li?.querySelector(".inline-action");
    if (asked && open) had?.remove(), open.append(asked);
    else if (had) blend.note(blend.note.id);
  });
  return page;
};
//: **A window made narrow, or wide again, keeps the note you are on.** Beside the list there is room for a page; without it
//: the row opens as the app opens it there, and what is being written goes with it, caret, words and all.
blend.note.turn = () => {
  const page = $("blend-note");
  if (!page) return;
  const id = blend.note.id;
  if (blend.two.matches) {
    const open = notePageOpenId ?? id;
    notePageClose?.();
    blend.note.id = null;
    if ($("entry-list").querySelector(":scope > li:has(.note-edit-box)")) return blend.note.form();
    return open ? blend.note(open) : blend.notes();
  }
  const form = page.querySelector(".blend-page-list > li:has(.note-edit-box)");
  const row = noteRowFor(id);
  if (form && row) row.replaceWith(form), (entryItem.live = form), form.scrollIntoView({ block: "nearest" });
  else if (row && document.body.dataset.tab === "notes" && !$("browse").classList.contains("hidden")) row.click();
  page.replaceChildren();
  blend.rows();
};
blend.notes = () => {
  blend.whisper();
  if (!blend.two.matches || !blend.note.page() || blend.note.id || blend.room.of) return;
  const first = $("entry-list").querySelector("li[data-id]");
  if (first) blend.note(Number(first.dataset.id));
};
//: **Most notes have no heading: their first line is their name.** Said once, as the name, and not again as the first words.
//: The line comes off what is drawn, never off the note; a line with a tick box or a picture in it is left where it is.
blend.offFirstLine = (content) => {
  const walk = document.createTreeWalker(content, NodeFilter.SHOW_TEXT);
  const line = [];
  for (let text = walk.nextNode(); text; text = walk.nextNode()) {
    const lead = line.some((n) => n.data.trim()) ? 0 : text.data.length - text.data.trimStart().length;
    const end = text.data.indexOf("\n", lead);
    line.push(text);
    if (end < 0) continue;
    const range = document.createRange();
    range.setStart(content, 0);
    range.setEnd(text, end);
    if (range.cloneContents().querySelector("input, img, svg, pre, table")) return false;
    range.deleteContents();
    text.data = text.data.trimStart();
    return true;
  }
  return false;
};
blend.nameRow = (li) => {
  const name = li.querySelector(":scope > .entry-title");
  const content = li.querySelector(":scope > .entry-content");
  if (!content || (name && !name.dataset.first) || li.querySelector(".note-edit-box")) return;
  //: Drawn again (a tick box pressed, the whole note arrived): the line is back at the head of it.
  if (name && !content.textContent.trimStart().startsWith(name.dataset.first)) return;
  const entry = allEntries.find((e) => String(e.id) === li.dataset.id);
  if (!entry || entry.title) return;
  if (!name) {
    const made = blend.el("p", "entry-title", blend.name(entry));
    made.dataset.first = noteNamePlain(entry.content, 24).replace(/…$/, "") || " ";
    content.before(made);
  }
  if (!blend.offFirstLine(content)) content.classList.add("is-said");
};
blend.rows = () => {
  $("entry-list").querySelectorAll(":scope > li[data-id]").forEach(blend.nameRow);
  if (!blend.two.matches) blend.room.turned();
  //: On a phone the editor fills the screen; saved or let go, it gives way to the note it was opened from.
  const writing = document.querySelector("#entry-list > li.is-editing");
  document.body.classList.toggle("blend-writing", Boolean(writing) && !blend.wide.matches);
  if (writing) return void (blend.rows.of = writing.dataset.id);
  const back = blend.rows.of && !blend.wide.matches && document.querySelector(`#entry-list > li[data-id="${blend.rows.of}"]`);
  blend.rows.of = null;
  if (back && document.body.dataset.tab === "notes") back.click();
};
//: On a phone a note reached from elsewhere (a search, a link, the map) opens as its page, as a tap on its row does.
blend.reached = (changes) => {
  if (blend.wide.matches) return;
  const li = changes.map((c) => c.target).find((n) => n.matches("li.is-opened:not(.is-editing)") && !n.dataset.reached);
  if (!li) return;
  li.dataset.reached = "";
  setTimeout(() => (delete li.dataset.reached, li.click()), 120);
};
// --- Chat --------------------------------------------------------------------------------------------------------------
//: **An answer beside what it rests on.** The app's own source cards, drawn as the notes they are: number, name, the words
//: used. A press is the card's own press; pointing at a citation points at its source, and the other way about.
blend.answer = (msg) => {
  const cards = [...msg.querySelectorAll(".chat-source-card, .chat-sources .record-card")];
  const key = cards.map((c) => c.dataset.cite || c.textContent).join("|");
  if (msg.dataset.blendSources === key) return;
  msg.dataset.blendSources = key;
  msg.querySelector(":scope > .blend-sources")?.remove();
  if (!cards.length) return;
  const aside = blend.el("aside", "blend-sources");
  aside.setAttribute("aria-label", "From your notes");
  //: A source wears the number its citation wears in the answer; one the answer never cites wears none.
  //: Counted from 1 in the order they are met: what was read and not used leaves no gap (1, 4).
  const numbers = new Map();
  for (const c of msg.querySelectorAll(".answer-citation")) {
    const of = String(c.dataset.noteId);
    if (!numbers.has(of)) numbers.set(of, String(numbers.size + 1));
    const link = c.querySelector(".answer-citation-link") || c;
    if (link.textContent.trim() !== numbers.get(of)) link.textContent = numbers.get(of);
  }
  const row = (card) => {
    const words = card.querySelector(".chat-source-snippet")?.textContent.trim();
    const kind = card.querySelector(".chat-source-meta, .record-meta");
    const number = numbers.get((card.dataset.obj || card.dataset.cite || "").split(":").pop()) || "";
    const b = blend.el("button", "blend-gloss blend-source", blend.el("b", "", blend.el("i", "blend-cite", number), blend.el("span", "", card.querySelector(".chat-source-title, .entry-title")?.textContent.trim() || "Note")));
    b.type = "button";
    b.dataset.number = number;
    const subject = card.querySelector("[data-category-dot]")?.dataset.categoryDot;
    if (subject) b.style.setProperty("--subject", categoryDotColour(subject));
    if (words) b.append(blend.el("q", "", words));
    const facts = kind?.matches(".record-meta") ? [...kind.children].map((k) => k.textContent.trim()).filter(Boolean).join(" · ") : kind?.textContent.trim();
    if (facts) b.append(blend.el("small", "", facts));
    b.addEventListener("click", () => card.click());
    //: A reminder found as a source can be done or put off from here, as on its own card.
    const acts = [...card.querySelectorAll("button")].filter((a) => a.innerText.trim() || a.textContent.trim());
    if (!acts.length) return b;
    return blend.el("div", "blend-source-acts", b, ...acts.map((act) => {
      const a = blend.el("button", "blend-more", act.textContent.trim());
      a.type = "button";
      a.addEventListener("click", () => act.click());
      return a;
    }));
  };
  aside.append(...cards.slice(0, 5).map(row));
  if (cards.length > 5) {
    const more = blend.el("button", "blend-more", `${cards.length - 5} more`);
    more.type = "button";
    more.addEventListener("click", () => more.replaceWith(...cards.slice(5).map(row)));
    aside.append(more);
  }
  msg.append(aside);
  //: A chat opens on its last question, not half way down the answer: what it rests on arrives after the app has scrolled.
  const pane = msg.parentElement;
  const asked = msg.previousElementSibling;
  if (pane.id !== "chat-messages" || chatStreaming || pane.dataset.stuck === "0" || msg !== pane.lastElementChild || !asked) return;
  pane.heldQuestion = asked;
  keepAtBottom(pane);
};
blend.cited = (e) => {
  const on = e.type === "pointerover" || e.type === "focusin";
  const cite = e.target.closest?.(".answer-citation-link");
  const source = e.target.closest?.(".blend-source");
  const msg = (cite || source)?.closest(".msg");
  if (!msg) return;
  const number = cite ? cite.textContent.trim() : source.dataset.number;
  for (const b of msg.querySelectorAll(".blend-source")) b.classList.toggle("is-cited", on && b.dataset.number === number);
  for (const c of msg.querySelectorAll(".answer-citation-link")) c.classList.toggle("is-cited", on && c.textContent.trim() === number);
};
//: **The box you ask in**: what goes into the message is added from the left, who answers it and Send are at the right.
//: The app's own buttons do the work and stand unseen under the button that offers them, so what they open opens there.
blend.asking = () => {
  const bar = document.querySelector(".chat-dock-bar");
  if (!bar) return;
  const web = $("web-search-toggle");
  const add = blend.button("plus", "Add to the message", () => blend.menu(add, (row) => {
    row("ph ph-paperclip", "Attach a note or a file", $("attach-note"));
    row("ph ph-lightning", "Run a skill", $("chat-skills-btn"));
    row("ph ph-compass", "Plan it first", $("chat-plan"));
    row("ph ph-smiley", "Emoji or symbol", $("chat-emoji"));
    row("ph ph-globe", web.getAttribute("aria-pressed") === "true" ? "Stop searching the web" : "Search the web too", web);
  }), "blend-ask-add");
  const modes = [...document.querySelectorAll("#chat-mode-seg > button")];
  const who = blend.button("caret-down", "", () => blend.menu(who, (row, rule) => {
    for (const mode of modes) row(mode.classList.contains("active") ? "ph ph-check" : "", mode.dataset.chatMode === "agent" ? "Agent, can use tools" : "Ask, from your notes", mode);
    rule();
    row("ph ph-user-circle", document.querySelector("#chat-voice-pill .chat-voice-words")?.textContent.replace(" · ", ", ") || "Voice and length", $("chat-voice-pill"));
    row("ph ph-gear", "More chat options", $("chat-dock-more-btn"));
  }), "blend-ask-who");
  for (const b of [add, who]) b.setAttribute("aria-haspopup", "menu");
  add.title = "Add to the message";
  who.title = "Who answers, and how";
  const said = () => (who.querySelector("span").textContent = modes.find((m) => m.classList.contains("active"))?.textContent.trim() || "Ask");
  blend.watch($("chat-mode-seg"), { attributes: true, subtree: true, attributeFilter: ["class"] }, said);
  said();
  bar.prepend(add);
  $("chat-send").before(who, $("mic-chat"));
  bar.append($("chat-emoji"));
};
//: **Ask is one question and its answer.** Before it: things worth asking, from your own notes. After it: the question as
//: the page's heading, the answer under it, the notes it came from beside it. The box stands at the foot in both, where a
//: thumb is and where Chat has it; who answers and how is one button, saying what is set. The app's own controls do the work.
blend.ask = () => {
  const page = $("ask");
  if (!page || page.dataset.blend === "") return;
  page.dataset.blend = "";
  const box = page.querySelector(".ask-composer");
  const controls = box.querySelector(".ask-controls");
  const field = $("question");
  const ai = $("ask-use-ai");
  const length = $("ask-mode-select");
  const open = "What do you want to know?";
  const name = blend.el("h2", "blend-asked", open);
  const again = $("new-chat-btn");
  const all = blend.button("caret-right", "Every question you have asked", () => $("ask-history-toggle").click(), "blend-ask-all");
  const who = blend.button("caret-down", "", () => blend.menu(who, (row, rule) => {
    const pick = (on, word, act, disabled = false) => row(on ? "ph ph-check" : "", word, { disabled, click: act });
    pick(!ai.checked, "In your own words", () => ai.checked && ai.click());
    pick(ai.checked, ai.disabled ? "Written by AI (no model yet)" : "Written by AI", () => ai.checked || ai.click(), ai.disabled);
    rule();
    for (const o of length.options) pick(o.selected, `${o.textContent.trim()} answer`, () => ((length.value = o.value), length.dispatchEvent(new Event("change", { bubbles: true })), said()));
    rule();
    row("ph ph-calendar-blank", $("ask-as-of-row").classList.contains("hidden") ? "As your notes were on a past day" : "Back to your notes as they are now", $("ask-time-travel"));
    row("ph ph-sliders-horizontal", "How close a match must be", $("ask-search-tune"));
  }), "blend-ask-who");
  who.setAttribute("aria-haspopup", "menu");
  who.title = "Who answers, and how";
  const said = () => (who.querySelector("span").textContent = `${ai.checked ? "AI" : "Your words"}, ${length.selectedOptions[0]?.textContent.trim().toLowerCase() || "normal"}`);
  controls.prepend(who);
  page.prepend(blend.el("div", "blend-asked-head", name, again));
  $("recent-questions").after(all);
  //: What the question will be asked of is said in the box it is asked in.
  box.prepend($("ask-scope"), $("ask-as-of-row"));
  page.append($("ask-status"), box);
  const results = $("chat-results");
  const draw = () => {
    const done = !results.classList.contains("hidden");
    const past = !$("ask-history-panel").classList.contains("hidden");
    page.classList.toggle("is-answered", done && !past);
    page.classList.toggle("is-past", past);
    name.textContent = past ? "Every question you have asked" : (done && lastQuestion) || open;
    all.hidden = $("ask-history-badge").classList.contains("hidden");
  };
  //: The heading says the question, so the box is free for the next one.
  blend.watch(page, { attributes: true, subtree: true, attributeFilter: ["class"] }, () => {
    draw();
    said();
  });
  blend.watch($("ask-btn"), { attributes: true, attributeFilter: ["class"] }, () => {
    if (!$("ask-btn").classList.contains("hidden") && !$("ask-status").classList.contains("error") && field.value.trim() === lastQuestion) field.value = "", field.dispatchEvent(new Event("input", { bubbles: true }));
  });
  ai.addEventListener("change", said);
  length.addEventListener("change", said);
  draw();
  said();
};
//: **A new chat opens with a question for each subject**, asked of the note you last wrote there: it shows what can be
//: asked and what the notebook holds, with nothing to read first. With no notes yet, the app's own starters stand.
blend.starts = async (empty) => {
  if (!empty || empty.querySelector(".blend-starts")) return;
  const title = empty.querySelector(".empty-title");
  const { notes, due } = await blend.read();
  if (!notes.length || !empty.isConnected || empty.querySelector(".blend-starts")) return;
  const groups = new Map();
  for (const n of notes) groups.set(n.subject, [...(groups.get(n.subject) || []), n]);
  const box = blend.el("div", "blend-starts");
  box.setAttribute("role", "group");
  box.setAttribute("aria-label", "Try asking");
  //: A row is the question it sends, word for word.
  const row = (subject, question, colour) => {
    const b = blend.el("button", "", blend.el("b", "", subject), blend.el("span", "", question));
    b.type = "button";
    if (colour) b.style.setProperty("--subject", colour), b.classList.add("has-subject");
    b.addEventListener("click", () => sendChatMessage(question));
    box.append(b);
  };
  if (due.length) row("This week", "What is due this week?");
  for (const [subject, own] of [...groups].filter(([name]) => name).sort((a, b) => b[1].length - a[1].length).slice(0, 4)) {
    //: The newest with something still to tick is worth asking after; else the subject itself.
    const open = own.slice(-6).reverse().find((n) => /\[ \]/.test(n.text || ""));
    row(subject, open ? `What is left on ${open.name}?` : `What do I know about ${subject}?`, categoryDotColour(subject));
  }
  title.textContent = title.textContent.replace(/^(Explore your notebook|Chat) with (.+)$/, "Ask $2");
  title.after(box);
  empty.classList.add("has-starts");
};
blend.chat = () => {
  const list = $("chat-messages");
  if (!list || blend.chat.on) return;
  blend.chat.on = true;
  blend.asking();
  document.querySelector('.phone-sidebar-opener[aria-controls="chat-sidebar"]')?.append(blend.el("span", "blend-chats", "Your chats"));
  let soon = 0;
  const seen = new IntersectionObserver(([on]) => {
    const name = $("chat-title").textContent.replace(/(…|\.\.\.)$/, "").trim();
    $("chat-title").classList.toggle("is-said", on.isIntersecting && Boolean(name) && on.target.textContent.trim().startsWith(name));
  }, { root: list, threshold: 0.5 });
  const all = () => {
    soon = 0;
    blend.starts(list.querySelector(".chat-empty:not(.chat-empty-private)"));
    //: A chat is named by its first question: while that is on the screen the bar does not say it again.
    const first = list.querySelector(".msg.user .msg-body");
    if (first !== blend.chat.first) {
      blend.chat.first = first;
      seen.disconnect();
      $("chat-title").classList.remove("is-said");
      if (first) seen.observe(first);
    }
    for (const msg of list.querySelectorAll(".msg.assistant")) blend.answer(msg);
  };
  blend.watch(list, { childList: true, subtree: true }, () => (soon ||= setTimeout(all, 150)));
  for (const type of ["pointerover", "pointerout", "focusin", "focusout"]) list.addEventListener(type, blend.cited);
  all();
};

// --- Timeline ----------------------------------------------------------------------------------------------------------
//: **The feed on its subjects' lines**: every row's stop is on the lane of its subject, dotted above now and solid below,
//: the picture Dashboard has, at the size of a page. The feed draws and windows its own rows; this only marks them.
blend.timeline = async () => {
  const feed = $("timeline-feed");
  if (!feed) return;
  const data = await blend.read();
  const tally = new Map();
  for (const n of data.notes) if (n.subject !== "Unfiled") tally.set(n.subject, (tally.get(n.subject) || 0) + 1);
  const subjects = [...tally].sort((a, b) => b[1] - a[1]).slice(0, 10).map(([name]) => name);
  subjects.forEach((name, i) => feed.style.setProperty(`--lane-${i}`, categoryDotColour(name)));
  const colour = (i) => `var(--lane-${i})`;
  //: `one` is the lane to leave lit while its name is pointed at.
  let lit = -1;
  const lay = (one = -1) => ((lit = one), mark());
  const paint = (i, share) => `oklch(from ${colour(i)} ${blend.dark() ? "max(l, 0.74)" : "l"} c h / ${share.toFixed(2)})`;
  //: **A line says when its subject was on your mind**: full where its notes are, faint through the weeks it was let be.
  //: With no room for a line each (a phone) they are one, which takes the colour of what it passes.
  const lanes = () => {
    const all = [...feed.querySelectorAll(".timeline-bucket-head, .timeline-row")];
    const at = all.map((el) => (el.classList.contains("has-stop") ? Number(el.dataset.lane) : -1));
    const wide = blend.wide.matches;
    feed.style.setProperty("--lanes", wide ? subjects.length : 1);
    const near = (lane, y) => (lit < 0 ? Math.min(1, 0.1 + at.reduce((sum, l, j) => sum + (l === lane ? Math.exp(-Math.abs(j + 0.5 - y) / 1.6) : 0), 0)) : lane === lit ? 1 : 0.06);
    const lane = (i, y) => [y, y + 0.5, y + 1].map((k) => paint(i, near(i, k))).join(",");
    const own = (y) => (at[y] >= 0 ? paint(at[y], 1) : "color-mix(in srgb, var(--ink) 22%, transparent)");
    const ribbon = (y) => [y ? `color-mix(in oklab, ${own(y - 1)}, ${own(y)})` : own(y), own(y), y + 1 < all.length ? `color-mix(in oklab, ${own(y)}, ${own(y + 1)})` : own(y)].join(",");
    all.forEach((el, y) => {
      const here = (wide ? subjects.map((_, i) => lane(i, y)) : [ribbon(y)]).map((stops) => `linear-gradient(${stops})`).join(",");
      if (el.lanes !== here) el.style.setProperty("--lanes-here", (el.lanes = here));
    });
  };
  //: The lines are named once, over the list (which opens scrolled to now), in their order; a name opens its room.
  const key = $("blend-lanes") || blend.el("div", "blend-lanes");
  key.id = "blend-lanes";
  key.setAttribute("role", "group");
  key.setAttribute("aria-label", "The lines, by subject");
  key.replaceChildren(...subjects.map((name, i) => {
    const b = blend.el("button", "has-subject", name);
    b.type = "button";
    b.title = `Open ${name}`;
    b.style.setProperty("--subject", categoryDotColour(name));
    b.addEventListener("click", () => blend.subject(name));
    for (const [type, on] of [["pointerenter", i], ["focus", i], ["pointerleave", -1], ["blur", -1]]) b.addEventListener(type, () => lay(on));
    return b;
  }));
  if (!key.isConnected) feed.closest(".timeline-body").before(key);
  feed.style.setProperty("--lanes-place", subjects.map((_, i) => `calc(${i} * var(--lane-step) + 4px) 0`).join(","));
  const mark = () => {
    const now = new Date();
    let last = null;
    for (const li of feed.querySelectorAll(".timeline-row")) {
      const row = timelineById.get(li.dataset.key);
      //: A reminder has no subject of its own: it stands on its note's.
      const due = row?.kind === "reminder" && data.due.find((r) => String(r.id) === String(row.id) || r.name === row.title);
      const lane = subjects.indexOf(due ? due.subject : row?.category);
      li.dataset.lane = lane;
      li.style.setProperty("--lane", blend.wide.matches ? lane : 0);
      if (lane >= 0) li.style.setProperty("--subject", colour(lane));
      li.classList.toggle("has-stop", lane >= 0);
      //: A row that is not a note says what it is, in the word the filter uses, where a note's subject stands.
      const meta = li.querySelector(".timeline-row-meta");
      if (meta && row && row.kind !== "note") meta.dataset.kind = TIMELINE_KIND_NAMES[row.kind];
      const ahead = Boolean(row?.when && row.when > now);
      li.classList.toggle("is-ahead", ahead);
      li.classList.toggle("is-now", !ahead && last === true);
      last = ahead;
    }
    for (const head of feed.querySelectorAll(".timeline-bucket-head")) {
      const first = head.parentElement.querySelector(".timeline-row");
      head.classList.toggle("is-ahead", Boolean(first ? first.classList.contains("is-ahead") : head.parentElement.dataset.bucket > todayKeyOf(now)));
    }
    lanes();
  };
  const todayKeyOf = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  blend.timeline.mark = mark;
  mark();
  if (blend.timeline.on) return;
  blend.timeline.on = true;
  const marking = { write: () => blend.timeline.mark() };
  blend.wide.addEventListener("change", () => blend.timeline.mark());
  blend.watch(feed, { childList: true, subtree: true }, () => resizeNextFrame(marking));
};
blend.dark = () => document.documentElement.dataset.mode === "dark";

//: The phone's note page gets the same company: what is already known, under the note, in place of its link chips.
//: A name's page leads with what there is. The parts with nothing in them are said in one line at its foot, not in five.
blend.named = (sheet) => {
  const parts = [...sheet.querySelectorAll(".entity-section")];
  const bare = parts.filter((part) => part.children.length === 2 && part.lastElementChild.classList.contains("inbox-empty"));
  if (!bare.length) return;
  const names = bare.map((part) => part.firstElementChild.textContent.toLowerCase());
  for (const part of bare) part.hidden = true;
  const list = new Intl.ListFormat("en", { type: "disjunction" }).format(names);
  parts.at(-1).after(blend.el("p", "blend-none", `Its notes hold nothing yet for ${list}.`));
};
blend.body = async (changes) => {
  const added = changes.flatMap((c) => [...c.addedNodes]);
  added.filter((n) => n.dataset?.sheet === "contact").forEach(blend.person);
  added.filter((n) => n.dataset?.sheet === "entity").forEach(blend.named);
  const sheet = added.find((n) => n.dataset?.sheet === "note");
  const id = Number(location.hash.match(/notes\/(\d+)/)?.[1] || blend.note.tapped);
  const list = sheet?.querySelector(".note-page-list");
  if (!list || !id) return;
  const beside = blend.el("li", "blend-beside");
  list.append(beside);
  const [entry, data] = await Promise.all([fullEntry(id), blend.read()]).catch(() => []);
  if (!entry) return;
  //: Its subject and its day stand by the way back; its name is the page's first line and scrolls with it.
  const title = sheet.querySelector(".sheet-head > .sheet-title");
  title?.replaceWith(blend.el("p", "blend-page-bar", blend.where(entry), blend.day(entry)));
  if (title) list.prepend(blend.el("li", "blend-day", title));
  const card = list.querySelector("li[data-id]");
  if (card) blend.unfilled(card), blend.closer(card);
  beside.replaceChildren(...blend.beside(entry, data, null, await blend.company(card, entry)));
  blend.level(list, beside, blend.name(entry));
};
blend.watch(document.body, { childList: true }, (changes) => blend.body(changes));
document.addEventListener("click", (e) => (blend.note.tapped = e.target.closest?.("#entry-list li[data-id]")?.dataset.id || blend.note.tapped), true);
document.addEventListener("notebook-written", () => {
  blend.data = null;
  clearTimeout(blend.again);
  blend.again = setTimeout(() => (document.body.dataset.tab === "notes" && blend.note.id ? appState.get("note") === null && blend.note(blend.note.id, { quiet: true }) : blend.arrive()), 400);
});
blend.arrive = () => {
  const name = document.body.dataset.tab;
  blend.shell();
  blend.shell.place?.();
  if (name === "dashboard") blend.dashboard();
  if (name === "notes") blend.notes();
  if (name === "chat") blend.chat();
  if (name === "timeline") blend.timeline();
  if (name === "documents") blend.docHead();
};
//: **A person, not a form.** The page opens on who they are to you, in the words you gave them; then what has passed
//: between you, dated down the left; how to reach them stands at the side. The app's own sections, told apart by name.
blend.person = (host) => {
  for (const mark of host.querySelectorAll(".contacts-avatar:not([style])")) {
    const name = mark.parentElement.querySelector(".contacts-row-name, h3")?.textContent || "";
    mark.style.setProperty("--subject", categoryDotColour(name));
  }
  const body = host.querySelector(".contact-page-body:not([data-read])");
  if (!body) return;
  body.dataset.read = "";
  for (const part of body.querySelectorAll(".contact-section")) part.dataset.part = part.querySelector(".entity-section-title")?.textContent || "";
  const about = body.querySelector(".contact-description");
  if (!about) return;
  const part = about.closest(".contact-section");
  body.prepend(about);
  if (!part.querySelector(":scope > :not(.contact-section-head)")) part.remove();
};
blend.people = () => blend.person($("library-view-contacts"));
//: **A note's row in the Library is its first line, then what it goes on to say**: the app runs the two together as one bold
//: name when a note has no title of its own.
blend.library = () => {
  blend.shelves();
  for (const name of $("library-grid").querySelectorAll(".library-note:not([data-named]) > .library-card-top > .library-card-title")) {
    const card = name.closest(".library-card");
    card.dataset.named = "";
    const words = name.lastElementChild || name;
    const [first, ...rest] = words.textContent.split(" · ");
    if (!rest.length || first.length < 3) continue;
    let said = card.querySelector(":scope > .library-card-preview");
    if (!said) {
      said = Object.assign(document.createElement("p"), { className: "library-card-preview" });
      card.querySelector(":scope > .library-card-top").after(said);
      card.classList.remove("library-card-bare", "library-card-whole");
    }
    said.prepend(rest.join(" · ").replace(/…$/, "") + " ");
    words.textContent = first;
  }
};
//: All of the Library opens on what has a face: the last pages, boards and pictures, each shelf's name the way to the
//: rest of it. The list the tab already read is all it needs. A search, a filter, another kind or cards put it away.
blend.shelves = () => {
  const grid = $("library-grid");
  let all = $("blend-shelves");
  if (!all) grid.before((all = Object.assign(blend.el("div", ""), { id: "blend-shelves" })));
  const kinds = [
    ["docs", ["document"], blend.shelves.page],
    ["boards", ["board", "map"], blend.shelves.board],
    ["images", ["image"], blend.shelves.picture],
  ];
  const asked = $("library-search").value.trim() || document.querySelector("#library-view-documents .dock-filter-clear:not(.hidden)");
  const on = libraryKind === "all" && !asked && libraryCurrentPage === 1 && grid.classList.contains("library-list");
  const has = kinds.map(([, of]) => libraryItems.filter((i) => of.includes(i.kind)).sort((a, b) => b.updated_at.localeCompare(a.updated_at)));
  all.hidden = !on || !has.some((of) => of.length);
  const drawn = JSON.stringify([blend.dark(), has.map((of) => of.slice(0, 6).map((i) => [i.id, i.updated_at, i.title]))]);
  if (all.hidden || all.dataset.drawn === drawn) return;
  all.dataset.drawn = drawn;
  all.replaceChildren(
    ...kinds.flatMap(([part, , face], k) => {
      if (!has[k].length) return [];
      const tab = $(`library-subtab-${part}`);
      const shelf = blend.el("section", "blend-shelf");
      const more = blend.el("button", "blend-shelf-name", tab.textContent.trim());
      more.type = "button";
      more.append(blend.el("span", "muted", String(has[k].length)));
      more.addEventListener("click", () => tab.click());
      const row = blend.el("div", "blend-shelf-row");
      row.append(...has[k].slice(0, 6).map((item) => blend.shelves.face(item, face)));
      shelf.append(more, row);
      return [shelf];
    }),
    blend.el("h2", "blend-shelf-rest", "Everything"),
  );
};
blend.shelves.face = (item, face) => {
  const tile = blend.el("button", "blend-face");
  tile.type = "button";
  const name = libraryCard.called(item);
  tile.setAttribute("aria-label", `Open ${name}`);
  if (item.kind !== "image") Object.assign(tile.dataset, { obj: `${item.kind}:${item.id}`, objTitle: name });
  tile.addEventListener("click", () => openLibraryItem(item));
  tile.append(...face(item, name));
  return tile;
};
blend.shelves.page = (item, name) => {
  const page = blend.el("span", "blend-page-face");
  const code = !["md", "txt", null, undefined].includes(item.file_type);
  const words = item.preview.startsWith(`${name} · `) ? item.preview.slice(name.length + 3) : item.preview;
  page.append(blend.el("b", "", name), blend.el("span", code ? "is-code" : "", words || "Nothing written yet"));
  return [page, blend.el("span", "blend-face-says", [item.detail, libraryCard.age(item)].filter(Boolean).join(", "))];
};
blend.shelves.pictured = (src, name, item) => {
  const picture = Object.assign(blend.el("img", "blend-face-picture"), { alt: "", loading: "lazy", decoding: "async" });
  if (src) picture.src = src;
  const says = blend.el("span", "blend-face-says");
  says.append(blend.el("b", "", name), libraryCard.age(item));
  return [picture, says];
};
blend.shelves.board = (item, name) => {
  const bare = blend.el("span", "blend-face-picture is-bare");
  bare.append(Object.assign(blend.el("i", item.kind === "map" ? "ph ph-tree-structure" : "ph ph-chalkboard"), { ariaHidden: "true" }));
  const parts = blend.shelves.pictured("", name, item);
  //: A picture is kept in each look the board was seen in, so the other look stands in; one never opened shows its sign.
  //: Asked for off the page: the app marks a picture that fails on it as one gone from a note.
  const looks = blend.dark() ? ["dark", "light"] : ["light", "dark"];
  const [picture] = parts;
  const ask = () => looks.length && (picture.src = `/media/board-thumb/${item.id}?look=${looks.shift()}`);
  picture.loading = "eager";
  picture.addEventListener("error", ask);
  picture.addEventListener("load", () => bare.replaceWith(picture));
  ask();
  return [bare, parts[1]];
};
blend.shelves.picture = (item, name) => blend.shelves.pictured(mediaSrc(item.thumb_attachment_id ? `/files/${item.thumb_attachment_id}` : item.thumb_url), name, item);
//: After the app has wired itself: the frame moves nodes its own files look up as they load.
const blendStart = () => {
  if (typeof whenScriptsLoaded !== "function") return setTimeout(blendStart, 30);
  return whenScriptsLoaded().then(() => {
    blend.arrive();
    blend.watch(document.body, { attributes: true, attributeFilter: ["data-tab"] }, () => blend.arrive());
    blend.keys();
    $("palette-preview").addEventListener("palette:lit", (e) => blend.peek(e.currentTarget, e.detail));
    blend.watch($("entry-list"), { childList: true, subtree: true }, blend.rows);
    blend.watch($("entry-list"), { attributes: true, attributeFilter: ["class"], subtree: true }, blend.reached);
    $("entry-list").querySelectorAll(":scope > li[data-id]").forEach(blend.nameRow);
    blend.watch($("library-grid"), { childList: true }, blend.library);
    blend.watch($("library-view-contacts"), { childList: true, subtree: true }, blend.people);
    blend.person($("library-view-contacts"));
  });
};
blendStart();
