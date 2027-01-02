// The blended design's own drawing (design/blend/system.md), loaded only with `data-design="blend"` on the root. It adds
// three things the app did not have: the sentence that opens the day, the picture of every subject as a line through
// time, and a note read as a page with what is already known beside it. Everything else is the app's own code, restyled.
const blend = {
  wide: window.matchMedia("(min-width: 600px)"),
  two: window.matchMedia("(min-width: 820px)"), // room for a list and a page side by side
  data: null,
  //: One read of the notes and the reminders for the sentence, the picture and the timeline; a write empties it.
  //: One that failed is not kept, so the next asks again; till then the notes and reminders already in hand stand in.
  read() {
    const missed = (inHand) => () => ((blend.data = null), inHand() || []);
    blend.data ||= Promise.all([
      apiJson("/entries?limit=500", { silent: true }).catch(missed(() => allEntries)),
      openReminders().catch(missed(() => appState.get("reminders"))),
    ]).then(([entries, reminders]) => {
      const notes = entries.filter((e) => !e.is_draft && !e.is_private && !e.is_board && e.created_at)
        .map((e) => ({ id: e.id, name: blend.name(e), subject: e.category || "Uncategorised", at: parseServerTime(e.created_at), pinned: e.pinned, to: (e.links || []).map((l) => l.entry_id), text: e.content, open: e.tasks_open }))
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
    //: A picture is a letter of the icon font: unhidden, it was the first character of its button's name.
    if (tag === "i") node.setAttribute("aria-hidden", "true");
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
    blend.watcher.observe(root, { childList: all.some((o) => o.childList), characterData: all.some((o) => o.characterData), subtree: all.some((o) => o.subtree), ...(attributeFilter.length ? { attributes: true, attributeFilter } : {}) });
  },
  changed(changes) {
    for (const { root, options, act } of blend.watched) {
      const mine = changes.filter((c) => (c.type !== "attributes" ? options[c.type] : options.attributeFilter?.includes(c.attributeName)) && (c.target === root || (options.subtree && root.contains(c.target))));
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
    return `on ${clockOptions.day(at, { day: "numeric", month: "long" })}`;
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
    a.style.setProperty("--subject", categoryDotColour(item.subject));
    a.addEventListener("click", (e) => (e.preventDefault(), blend.open(item)));
    return a;
  },
};

//: **The opening sentence**, in place of a greeting, a count of reminders and a streak: the one thing that matters most
//: now, and two things to do about it. By rule, from your own titles; no model, and nothing said that a press does not open.
blend.sentence = ({ notes, due }, now = new Date()) => {
  const last = notes.at(-1);
  const late = due.filter((r) => r.at < now);
  const next = due.find((r) => r.at >= now && blend.dayGap(now, r.at) < 7);
  if (late.length) {
    const more = late.length > 1 ? `, and ${late.length - 1} more ${late.length > 2 ? "are" : "is"} late` : "";
    return { words: [blend.link(late[0]), ` was due ${blend.when(late[0].at, now)}${more}.`], on: late[0], acts: [["Mark it done", () => blend.act.done(late[0])], blend.act.move(late[0], now)] };
  }
  if (next) {
    const same = due.filter((r) => r !== next && r.at >= now && blend.dayGap(r.at, next.at) === 0).length;
    const words = ["Next is ", blend.link(next), `, ${blend.when(next.at, now)}${same ? `, with ${same} more that day` : ""}.`];
    return { words, on: next, acts: [next.note ? ["Open the note", () => blend.open(next)] : ["Mark it done", () => blend.act.done(next)], blend.act.move(next, now)] };
  }
  if (last) return { words: ["You last wrote ", blend.link(last), `, ${blend.when(last.at, now)}. Nothing is waiting.`], on: last, acts: [["Carry on with it", () => blend.open(last)], ["Write something new", blend.act.write]] };
  return { words: ["Nothing is written here yet. A note takes one line, and it files itself."], on: null, acts: [["Write the first one", blend.act.write], ["Bring notes in", () => revealFeature("set-import-md")]] };
};
blend.act = {
  write: () => blend.one.open(),
  done: (item) => lazyScript("/js/reminder-follow.js").then(() => followReminder.done(item.id)),
  //: To the day after the one it is on, or after today when that has gone, at the hour it already had.
  move(item, now) {
    const to = new Date(Math.max(blend.dayStart(item.at), blend.dayStart(now)));
    to.setDate(to.getDate() + 1);
    to.setHours(item.at.getHours(), item.at.getMinutes(), 0, 0);
    const day = blend.dayGap(now, to) === 1 ? "tomorrow" : to.toLocaleDateString(undefined, { weekday: "long" });
    return [`Move it to ${day}`, () => lazyScript("/js/reminder-edit.js").then(() => snoozeReminderTo(item.reminder, to))];
  },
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
  for (const [node, home] of blend.homes) if (node.closest(".blend-line, .blend-main, .blend-here, .blend-tools, .blend-parts, .blend-side, .blend-foot, .blend-busy, .blend-seek, .dock-menu-list, #graph-card .dock-find")) home.replaceWith(node); else home.remove();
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
  const act = () => (inKebab && closeActionMenus(), setTimeout(() => b.click())); //: a press, not a focus: what is tucked away is not drawn, and takes none
  const row = blend.button(`${icon} ph-lead`, word, act, inKebab ? "menu-item" : "doc-dock-menu-item");
  row.dataset.tucks = key;
  if (inKebab) row.role = "menuitem";
  if (first) list.prepend(row); else list.append(row);
};
//: Rows of a menu that belong together and are seldom wanted: one row that opens on them in place. Opening one shuts the
//: others of its name, and the menu stays open (the app shuts a menu at any press on a row of it).
blend.fold = (icon, word, rows, name) => {
  if (!rows.length) return null;
  const row = blend.el("summary", "doc-dock-menu-item", blend.el("i", `ph ph-${icon} ph-lead`), blend.el("span", "ph-text", word), blend.el("i", "ph ph-caret-right"));
  const fold = blend.el("details", "blend-fold", row, blend.el("div", "blend-fold-rows", ...rows));
  fold.name = name;
  row.addEventListener("click", (e) => e.stopPropagation());
  return fold;
};
//: A list of choices is that sheet too; one inside a window, a sheet or a menu stays with its box.
blend.choices = (menu, opener, label) => {
  if (!window.matchMedia(PHONE_ACTION_SHEET).matches || opener.closest("[role='dialog'], [role='menu'], .dock-menu-list, .doc-dock-menu-list")) return false;
  openKebabSheet(menu, opener, label);
  return true;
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
  if (!blend.wide.matches) {
    blend.tuck($("chat-actions-menu"), document.querySelector('.phone-sidebar-opener[aria-controls="chat-sidebar"]'), "chats", "Your chats", true);
    blend.tuck($("chat-actions-menu"), $("chat-new-head"), "plus", "New chat", true);
    //: Two fingers do it on the map itself; this is the way with one.
    for (const [id, icon, word] of [["fullscreen", "corners-out", "Full screen"], ["zoom-fit", "arrows-in", "Fit the map to the screen"], ["zoom-out", "minus", "Zoom out"], ["zoom-in", "plus", "Zoom in"]]) blend.tuck($("graph-more-menu"), $(`graph-${id}`), icon, word, true);
  }
  blend.tuck($("chat-sidebar-view"), $("chat-new-folder"), "folder-plus", "New folder", true);
  const chats = document.querySelector("#chat-sidebar-view .kebab-opener");
  if (chats && !chats.dataset.was) {
    chats.dataset.was = chats.className;
    chats.querySelector("i").className = "ph ph-dots-three";
    chats.title = chats.ariaLabel = "Sort, group and file your chats";
  }
  //: The rail's More is the app's; a page's own says so.
  for (const opener of document.querySelectorAll('.tab-page .dock-menu > summary, .dash-more > summary, #dash-more .kebab-opener, .blend-tools summary')) {
    if (/^More( actions)?$/.test(opener.title)) (opener.dataset.said = opener.title), (opener.title = opener.ariaLabel = "More for this page");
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
  for (const opener of document.querySelectorAll("[data-said]")) (opener.title = opener.ariaLabel = opener.dataset.said), delete opener.dataset.said;
  const chats = document.querySelector("#chat-sidebar-view .kebab-opener[data-was]");
  if (chats) chats.querySelector("i").className = "ph ph-sort-descending", delete chats.dataset.was;
};
//: A page's own bar as one menu: what each of its parts becomes there.
blend.asMenu = {
  //: The page's one menu: its own where it has one, else one like it.
  menuOf(dock) {
    const own = dock.querySelector("#timeline-options-menu, .dock-actions > .dock-more") || (dock.dataset.dockName === "timeline" && $("timeline-options-menu"));
    if (own) {
      //: Timeline's says "Options" in a word: here it is the same sign as every page's.
      const says = own.querySelector(".timeline-options-word")?.parentElement;
      says?.replaceChildren(blend.el("i", "ph ph-dots-three"));
      if (says) says.classList.add("icon-only"), (says.title = says.ariaLabel = "More");
      return own;
    }
    const more = blend.el("details", "doc-dock-menu dock-menu dock-more is-made", blend.el("summary", "ghost small icon-only doc-dock-menu-btn", blend.el("i", "ph ph-dots-three")), blend.el("div", "doc-dock-menu-list dock-menu-list"));
    more.firstChild.title = more.firstChild.ariaLabel = "More";
    return more;
  },
  //: A button in words is a row of the menu, never a neighbour of pictures.
  row(list, b) {
    const last = list.querySelector(".blend-ask-help");
    if (last) last.before(blend.borrow(b)); else list.append(blend.borrow(b));
    if (b.id === "library-docs-today") b.append(blend.el("span", "is-made", "'s document"));
    b.dataset.was = b.className;
    b.className = `doc-dock-menu-item${b.classList.contains("hidden") ? " hidden" : ""}`;
    if (!b.textContent.trim()) b.append(blend.el("span", "is-made", ` ${b.ariaLabel || b.title}`));
  },
  //: In a menu a choice says what it chooses, on the line above it.
  said(list) {
    for (const s of list.querySelectorAll("select")) {
      if (s.closest(".dock-menu-section")?.querySelector(".dock-menu-label")) continue;
      const word = (s.ariaLabel || s.title).replace(/^(Sort|Group) .*/, "$1 by").replace(/^Which (\w+) to show$/, "Show");
      const label = blend.el("span", "is-made muted dock-menu-label", word);
      label.ariaHidden = "true"; // the choice has its own name
      (s.closest(".select-shell") || s).before(label);
    }
  },
  //: How a page of the Library is shown is two words, the one it opens with first.
  listed(list) {
    if (!list) return;
    const both = list.parentElement;
    both.append(list);
    both.parentElement.prepend(both);
    list.title = list.ariaLabel = "List";
    for (const b of both.children) if (!b.textContent.trim()) b.classList.remove("icon-only"), b.append(blend.el("span", "is-made", b.ariaLabel));
  },
  folded(views, list) {
    if (views.children.length) list.prepend(blend.borrow(views));
    views.classList.add("dock-arrange-folded");
  },
  //: "What is this page?" is the menu's last row; the button it presses stands unseen on the menu's opener.
  helped(help, list, group) {
    list.append(blend.button("question ph-lead", "Help with this page", () => setTimeout(() => help.click()), "doc-dock-menu-item blend-ask-help"));
    group.append(blend.borrow(help));
    help.classList.add("is-under");
  },
  //: What stands on the line from a page's own bar: on a phone and in Notes its menu's way in alone.
  lead(own, part, views, help, more) {
    if (own) return [part("dock-nav")];
    const ways = !views ? [] : [...views.children].filter((n) => n !== more);
    return [...[...(part("dock-identity")?.children || [])].filter((n) => n !== help), ...ways];
  },
};
//: **On a phone a page is looked through from one place on every page**: the sign beside "...", which opens the page's own
//: field on a line under its name, and puts it away again once it is left empty.
blend.looking = () => {
  const look = blend.button("magnifying-glass", "", () => {
    const dock = look.dock;
    if (!dock.classList.toggle("is-looking")) return look.ariaExpanded = "false";
    look.ariaExpanded = "true";
    dock.querySelector(".dock-find input").focus();
  }, "ghost small icon-only blend-look");
  look.title = look.ariaLabel = "Search this page";
  document.addEventListener("focusout", ({ target }) => {
    const find = target.closest?.(".is-looking > .dock-find");
    if (find) setTimeout(() => find.contains(document.activeElement) || find.querySelector("details[open]") || look.matches(":active") || (find.parentElement.classList.remove("is-looking"), (look.ariaExpanded = "false")), 200);
  });
  look.at = (box, dock) => {
    look.dock = dock;
    look.hidden = !box;
    if (box) box.placeholder = `Search ${dock.dataset.dockName.replace(/^library-?/, "") || "library"}`;
  };
  return look;
};
//: **The bar says where you are and the ways to see it; at its end stand one ⋯, one Find and one main button.** What
//: looks through a page stands at the head of the page, always top left. Nothing is made here: each page's own controls
//: are set in these places, and go home when the window is a phone.
blend.bar = (line) => {
  const { menuOf, row, said, listed, folded, helped, lead } = blend.asMenu;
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
  //: Whatever a narrow bar folded away comes out again and is forgotten: these controls are held here.
  blend.unfold = (dock) => {
    const [arrange, actions, fits] = fitDock.parts;
    arrange(dock, false);
    actions(dock, false);
    fits.records.delete(dock);
  };
  const take = (dock, tab) => {
    const key = dock.dataset.dockName;
    blend.unfold(dock); // first, so the same things are always in the same places
    dock.dataset.bar = key;
    const part = (name) => dock.querySelector(`:scope > .${name}`);
    const help = dock.querySelector(".graph-help-toggle");
    const more = menuOf(dock);
    const list = more.querySelector(".dock-menu-list");
    //: On a phone the ways to see a page are its first line; a page that has none folds the rest in its menu.
    const phone = !blend.wide.matches;
    listed(dock.querySelector('[data-library-view="list"]'));
    if (phone && tab === "graph") $("graph-search").placeholder = "Search graph";
    //: The line names the part of Notes already, so its bar gives its menu alone, at every width.
    const part_of = phone || tab === "notes";
    //: Which of the lists is one line of words of the design's own (blend-days.js).
    const views = ["reminders", "timeline", "graph"].includes(tab) || (phone && tab === "library") ? null : part("dock-arrange");
    const words = set(here, key, ...lead(part_of, part, views, help, more));
    const rest = [...(part("dock-actions")?.children || [])].filter((n) => n !== more && n !== help && n.id !== "graph-options-toggle" && !n.matches(".dock-fab-slot"));
    const group = set(tools, key, ...rest.filter((n) => n.tagName !== "BUTTON"), more);
    //: A choice in words has no room beside a phone's name: it is the menu's first line.
    if (part_of) for (const n of rest) if (n.matches("select, .select-shell")) list.prepend(blend.el("div", "dock-menu-section is-made", n));
    if (views) folded(views, list);
    for (const b of rest) if (b.tagName === "BUTTON") row(list, b);
    if (help) helped(help, list, group);
    //: Beside a mouse a tick comes with the pointer; for a finger on a tablet, and to be found at all, it is a row here too.
    if (tab === "library" && (phone || blend.ticked.includes(key))) blend.tuck(more, $("blend-select"), "check-square", "Select", true);
    if (key === "library-skills") blend.tuck(more, document.querySelector("#skills-sidebar .sidebar-rail-name"), "scroll", "Skill logs");
    //: Looking through a page is a sign at the end of its words until it is wanted, so nothing moves as it opens.
    if (!phone && tab !== "graph" && part("dock-find")) words.append(blend.borrow(part("dock-find")));
    said(list);
    dock.classList.toggle("is-on-bar", !phone && tab !== "graph");
  };
  //: A button a page adds later, beside its menu, is a row of the menu too.
  blend.watch(tools, { childList: true, subtree: true }, () => {
    for (const b of tools.querySelectorAll(":scope > div > button:not(.graph-help-toggle)")) row(b.parentElement.querySelector(".dock-menu-list"), b);
  });
  const look = blend.looking();
  const chosen = (tabs) => document.querySelector(`#${tabs} > .active`)?.getAttribute("aria-controls");
  const barOf = (tab, phone) => {
    const section = chosen("notes-subtabs");
    if (section === "ask") blend.ask();
    const page = { notes: (phone || section === "ask") && `#${section}`, library: `#${chosen("library-subtabs")}`, reminders: tab === "reminders" && blend.reminders.page(), timeline: "#tab-timeline", graph: "#graph-card" }[tab];
    return page ? [...document.querySelectorAll(`${page} .dock[data-dock-name]`)].find((d) => !d.closest("#wb-canvas-view")) : null;
  };
  //: Two pages have no bar to take: a phone's Chat, and the Dashboard.
  const barless = (tab, phone) => {
    if (phone && tab === "chat" && !here.querySelector('[data-of="chat"]') && $("chat-actions-menu")) {
      const bar = document.querySelector("#chat-main .chat-toolbar");
      set(here, "chat", bar.querySelector(".dock-nav"));
      set(tools, "chat", $("chat-actions-menu"), $("chat-help-toggle"));
    }
    if (tab === "dashboard" && !tools.querySelector('[data-of="dashboard"]')) set(tools, "dashboard", $("dash-more"), $("dash-customise"), $("dash-help-toggle"));
  };
  return {
    slots: [here, tools],
    look,
    //: Home again: the groups are empty once `blend.giveBack` has run.
    clear() {
      for (const group of document.querySelectorAll(".blend-here > div, .blend-tools > div")) group.remove();
      for (const word of document.querySelectorAll(".seg > button > .is-made")) word.parentElement.classList.add("icon-only");
      for (const extra of document.querySelectorAll(".blend-ask-help, .dock-more.is-made, .dock-menu-list .is-made, .seg > button > .is-made")) extra.remove();
      for (const b of document.querySelectorAll("button[data-was]")) (b.className = b.dataset.was), delete b.dataset.was;
      for (const views of document.querySelectorAll(".dock[data-bar] > .dock-arrange-folded")) views.classList.remove("dock-arrange-folded");
      blend.untuck();
      for (const dock of document.querySelectorAll(".dock[data-bar]")) dock.classList.remove("is-on-bar"), delete dock.dataset.bar;
    },
    place(tab) {
      const phone = !blend.wide.matches;
      const dock = barOf(tab, phone);
      //: A page of the Library is chosen before it is shown: measured, and set, once it is.
      if (dock && !dock.dataset.bar && !dock.parentElement.offsetWidth) return void (line.dataset.of = "", show(""), setTimeout(() => dock.parentElement.offsetWidth && blend.shell.place(), 60));
      if (dock && !dock.dataset.bar) take(dock, tab);
      barless(tab, phone);
      blend.tucks();
      show(dock?.dataset.bar || tab);
      if (tab === "reminders") blend.reminders.place(here);
      if (tab === "timeline") blend.timeline?.place(here);
      if (tab === "graph") blend.graph?.place(here);
      //: One word for looking through a page, and the page's own name after it.
      look.at(phone && dock?.querySelector(".dock-search input"), dock);
      line.dataset.of = dock?.dataset.bar || "";
    },
  };
};
blend.quick = (row, rule) => {
  for (const link of document.querySelectorAll("#dash-quicklinks .quick-link")) row(link.querySelector("i")?.className || "", (link.querySelector(".quick-link-label") || link).textContent.trim(), link);
  rule();
  for (const item of document.querySelectorAll("#dash-quicklinks .menu-item")) row(item.querySelector("i")?.className || "", item.textContent.trim().replace("quick access", "this list"), item);
};
//: The Library's list of places is beside its side pane too, so that pair needs a wider window.
window.blendPair = "(min-width: 1100px)";
//: The one thing a page makes stands at the box's end; where it has none, that is a note.
blend.makes = (here, main, own) => {
  const at = document.querySelector(blend.main[here] || "none");
  const node = at?.closest(".menu-wrap, .split-button, .doc-dock-menu:not(.dock-more)") || at; // a "…" it was folded into stays with its page
  if (node && node.parentElement !== main) main.append(blend.borrow(node)), node.classList.remove("dock-fab");
  if (node) node.dataset.main = here; // Images and Files share one Upload
  const mine = [...main.children].some((k) => k.dataset.main === here);
  for (const kid of main.children) kid.classList.toggle("is-here", kid.dataset.main === here || (kid === own && !mine));
  return node;
};
//: The line draws a page's controls while the page's code is still on its way: a press on one is kept and made again once
//: that is in, however late. It was lost (2027-01-02: Create pressed as the Library opened did nothing).
blend.early = async (on, tab, works) => {
  await Promise.allSettled(works);
  if (document.body.dataset.tab !== tab) return;
  blend.early.now = on;
  on.click();
  blend.early.now = null;
};
document.addEventListener("click", (e) => {
  const on = e.target.closest?.(".blend-here, .blend-tools, .blend-main, .blend-side") && e.target.closest("button, summary, a");
  if (!on || on.matches('[id^="tab-btn-"]') || on === blend.early.now) return;
  const tab = document.body.dataset.tab;
  //: A page's own tabs work from the start where they have no code to wait for (Notes).
  const arrival = on.role !== "tab" && pageArrives.over($(`tab-${tab}`) || on);
  const code = TAB_MODULES[tab];
  const owed = code && !ensureModule.ready.has(code);
  if (!arrival && !owed) return;
  e.preventDefault();
  e.stopImmediatePropagation();
  const again = () => blend.early(on, tab, [...(arrival?.works || []), owed && ensureModule(code)]);
  arrival ? arrival.last.push(again) : again();
}, true);
//: A phone's title is what you are in: the subject you chose, the chat you opened, else the page.
blend.titled = (title) => {
  if (blend.wide.matches) return;
  const tab = document.body.dataset.tab;
  //: A chat named by its first question says it there; the bar takes it over once that has gone under it.
  const own = tab === "chat" && !$("chat-title").classList.contains("is-said") ? $("chat-title") : null;
  const page = tab === "chat" && !$("chat-private-mark").hidden ? "Private chat" : document.querySelector("#tab-bar > .active .tab-label")?.textContent || "Settings";
  const name = own?.textContent.trim();
  title.textContent = name && !["Chat", "New chat"].includes(name) ? name : page;
};
//: A day's page nobody wrote in: its date is not the title of the next note.
blend.undated = ({ target }) => {
  const named = $("entry-title");
  if (target.closest('[aria-controls="capture"]') && !$("entry-content")?.value.trim() && /^\d{4}-\d\d-\d\d$/.test(named?.value || "")) named.value = "";
};
blend.shell = () => {
  if (blend.shell.on) return;
  blend.shell.on = true;
  const line = blend.el("div", "blend-line");
  const title = blend.el("strong", "blend-title");
  title.role = "heading";
  title.ariaLevel = "1";
  //: **The one box** (blend.one): a press anywhere on it opens it; the button at its end is what this page makes.
  blend.one();
  const find = blend.button("magnifying-glass", "Write, find or ask", () => blend.one.open(""), "blend-find");
  find.id = "blend-find";
  find.title = shortcutTitle("Write, find or ask", "palette");
  find.setAttribute("aria-haspopup", "dialog");
  const main = blend.el("div", "blend-main");
  const one = blend.el("div", "blend-one", find, main);
  const parts = blend.el("div", "blend-parts");
  const busy = blend.el("div", "blend-busy");
  const foot = blend.el("div", "blend-foot");
  $("notes-subtabs")?.addEventListener("click", blend.undated);
  //: Where a page has nothing of its own to make, the button writes; your Quick access is behind the box's plus.
  const own = blend.button("pencil-simple", "Write", () => blend.one.open(), "blend-new");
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
  const part = blend.wall.parts();
  blend.shell.place = () => {
    const tab = document.body.dataset.tab;
    title.textContent = document.querySelector("#tab-bar > .active .tab-label")?.textContent || "Settings";
    afterFrames(blend.shell.phoneHead, 1);
    setTimeout(blend.shell.phoneHead, 250); // a page that floats its button late
    //: An open board is the whole page: its own bar is the line, and "Boards" on it is the way back.
    document.documentElement.toggleAttribute("data-board", tab === "library" && ["library-view-whiteboard", "wb-canvas-view"].every((id) => $(id) && !$(id).classList.contains("hidden")));
    if (!blend.wide.matches) bar.place(tab), blend.shell.named();
    if (document.body.classList.contains("settings-open") && !blend.settings.asked) (blend.settings.asked = true), blend.settings();
    foot.querySelector(".is-settings").ariaCurrent = document.body.classList.contains("settings-open") ? "page" : null;
    side.classList.toggle("is-all", $("library-subtab-all").classList.contains("active"));
    const section = tab === "library" ? document.querySelector("#library-subtabs > .active")?.id : tab === "notes" && document.querySelector("#notes-subtabs > .active")?.getAttribute("aria-controls");
    if (tab === "notes") document.body.classList.toggle("shows-wall", section === "browse");
    //: A class, not a `:has()` on the page: that one was asked again, over every element, at each thing added anywhere.
    document.body.classList.toggle("shows-ask", section === "ask");
    main.classList.toggle("is-quiet", blend.own.includes(section));
    //: A page that is a box to write in needs no second one over it.
    one.classList.toggle("is-away", ["ask", "capture"].includes(section));
    const node = blend.makes(blend.main[section] ? section : tab, main, own);
    //: What writes at the foot of its own page is that page's box; on a phone the two never stand on each other.
    document.documentElement.toggleAttribute("data-boxless", blend.own.includes(section) || tab === "chat" || (tab === "library" && document.documentElement.hasAttribute("data-board")));
    part.draw();
    //: The box and its button say what this page makes.
    const says = blend.says[tab] || blend.says.any;
    find.querySelector("span").textContent = find.ariaLabel = says;
    if (blend.says[tab] && node) node.classList.add("is-adder");
    if (!blend.wide.matches) return;
    (tab === "library" ? line : parts).prepend(part);
    bar.place(tab);
  };
  //: How much of the line the box takes: its own report of its size, as a reading here laid out the page being opened.
  const end = (wide) => blend.wide.matches && document.documentElement.style.setProperty("--line-end", `${wide + 32}px`);
  observeSize(one, { read: () => one.offsetWidth, write: end });
  blend.shell.phoneHead = blend.phoneHead();
  blend.shell.named = () => blend.titled(title);
  blend.shell.fit = () => {
    const wide = blend.wide.matches;
    blend.giveBack();
    bar.clear();
    if (wide) {
      bar.look.remove();
      line.append(title, bar.slots[0], bar.slots[1], one);
      parts.append(part);
      busy.append(...["status-task", "status-timer", "status-activity"].map($).filter(Boolean).map(blend.borrow));
      foot.prepend(blend.borrow($("notif-btn").closest(".notif-wrap")));
    } else {
      document.querySelector("#top-bar .space-switcher").after(bar.slots[0], title, part, bar.look);
      document.querySelector("#top-bar .header-controls").prepend(bar.slots[1]);
      document.body.append(one);
    }
    //: Library's choices are a column with room for one, and behind its name without.
    side.append(blend.borrow($("library-subtabs")), blend.borrow($("library-filters")));
    blend.two.matches ? $("app-main").before(side) : $("tab-library").prepend(side);
    blend.shell.place();
    end(one.offsetWidth);
  };
  blend.shell.fit();
  blend.shell.keep();
};
//: A row that runs past its edge fades there and has the app's own arrows to press (the owner, 2026-12-27: "make sure they all do").
blend.slides = (row) => {
  row.classList.add("edge-fade", "scroll-row");
  edgeFadeWire(row);
  return row;
};
//: What the frame follows once it stands: the space's name, the page on screen and the window's width.
blend.shell.keep = () => {
  for (const row of document.querySelectorAll("#capture .capture-tools-row, .blend-parts")) blend.slides(row);
  const space = $("space-current-name");
  const inSpace = () => document.documentElement.toggleAttribute("data-space", space.textContent.trim() !== "All spaces");
  blend.watch(space, { childList: true, characterData: true, subtree: true }, inSpace);
  inSpace();
  const parted = { attributes: true, attributeFilter: ["class"] };
  for (const id of ["library-subtabs", "notes-subtabs"]) blend.watch($(id), { ...parted, subtree: true }, () => blend.shell.place());
  blend.watch($("ocr-workspace"), { attributes: true, attributeFilter: ["class"] }, () => blend.reader());
  for (const part of [document.body, $("library-view-whiteboard"), $("wb-canvas-view")]) part && blend.watch(part, parted, () => blend.shell.place());
  //: A frame later, once the app's own watchers of the same width have moved what is theirs.
  for (const query of [blend.wide, blend.two, matchMedia("(min-width: 1100px)")]) query.addEventListener("change", () => afterFrames(blend.shell.fit, 1));
  blend.two.addEventListener("change", () => afterFrames(blend.note.turn, 2));
};
//: **A phone has one head.** What this page makes is a + at its end, and its "?" is a row of the head's menu.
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
  //: A list is for reading until you say you are choosing: its tick boxes come with this, and with the first tick.
  const pick = word("blend-select", () => {
    if (!document.body.classList.toggle("blend-picking")) for (const box of document.querySelectorAll(".tab-page:not(.hidden) :is(.library-card-tick, .doc-list-tick, .library-tile-tick):checked")) box.click();
    blend.shell.phoneHead();
  });
  return () => {
    pick.classList.toggle("hidden", document.body.dataset.tab !== "library");
    help.classList.toggle("hidden", blend.wide.matches || !ask());
    const on = document.body.classList.contains("blend-picking");
    pick.dataset.menuLabel = on ? "ph:x Stop choosing" : "ph:check-square Select";
    for (const said of document.querySelectorAll('[data-tucks="blend-select"] > span')) said.textContent = on ? "Stop choosing" : "Select";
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
  put("corners-out", "Full screen", "fullscreen-btn");
  put("moon-stars", "Screensaver", "", () => screensaverDo("start"));
  put("lock", "Lock", "lock-btn", lockNow);
  put("power", "Quit Tessellate", "", quitApp);
};
blend.says = { any: "Write, find or ask", timeline: "Find in time", graph: "Find in the graph" };
blend.main = { notes: "#notes-new-note", library: "#library-new-doc", reminders: "#reminders-new", timeline: "#timeline-add", graph: "#graph-add-node", chat: "#chat-new", ...{ "library-subtab-docs": "#library-docs-new", "library-subtab-boards": "#wb-boards-new", "library-subtab-images": "#library-images-upload", "library-subtab-files": "#library-images-upload", "library-subtab-recordings": "#recordings-record", "library-subtab-links": "#bookmark-add", "library-subtab-contacts": "#contacts-new", "library-subtab-skills": "#skills-add-new", goals: "#goals-new-goal", tasks: "#tasks-new-task" } };
//: The Library's pages whose things can be chosen.
blend.ticked = ["library", "library-docs", "library-boards", "library-media", "library-links"];
//: These have a main button of their own beside what they make, so the line's stands back.
blend.own = ["capture", "writing-room", "ask"];
//: Library's two rows of choices are one column: what kind of thing, with how many. A kind that only filters All is a press
//: on All and the filter, so every row in it does the same thing.
blend.side = () => {
  const side = blend.el("div", "blend-side");
  side.dataset.for = "library";
  const all = $("library-subtab-all");
  all.textContent = "Everything";
  side.addEventListener("click", (e) => {
    const chip = e.target.closest(".library-chip");
    //: A kind chosen from another view (Skills, then Bin) goes to All first, and that step does not undo the choice.
    if (chip && !all.classList.contains("active")) (side.stepping = true), all.click(), (side.stepping = false);
    if (!side.stepping && e.target.closest("#library-subtab-all") && libraryKind !== "all") $("library-filters").querySelector('[data-kind="all"]')?.click();
    side.classList.toggle("has-kind", libraryKind !== "all" && all.classList.contains("active"));
    blend.shell.place?.();
  });
  //: A page's own box names what it looks through; the one in the corner looks through everything.
  for (const field of document.querySelectorAll(":is(#tab-library, #tab-reminders, #tab-timeline) .dock-search input")) field.placeholder = "Search";
  return side;
};

//: One menu, for whatever a button holds: each row an icon, a word and the button it presses.
blend.menu = (opener, fill, foot = "", name = opener.title || opener.ariaLabel || opener.textContent.trim()) => {
  const was = $("blend-more-menu");
  if (was) return was.hidePopover();
  const items = [];
  let group = 1;
  //: A choice wears one tick, at the end of its row; a tick given as its sign is that tick.
  fill((icon, word, real) => real && items.push({ label: `${icon.replace(/^ph ph-(?:check|none)$/, "").replace(/^ph ph-([\w-]+).*$/, "ph:$1")} ${word}`.trim(), group, on: real.on ?? (icon === "ph ph-check" || undefined), more: real.more, key: real.key, danger: real.danger, disabled: Boolean(real.disabled), run: () => real.disabled || (menu.hidePopover(), real.click()) }), () => group++);
  //: The rows, their arrow keys and typing to one are the app's menu; the popover, its look and its place are the blend's.
  const menu = kebabMenu(items, opener.textContent.trim() || "More").querySelector(".action-menu");
  menu.className = "blend-more-menu";
  menu.id = "blend-more-menu";
  menu.popover = "auto";
  for (const row of menu.querySelectorAll(".menu-item")) row.classList.remove("menu-item", "menu-item-unavailable");
  //: A choice says whether it is the chosen one.
  menu.querySelectorAll("button").forEach((b, i) => items[i]?.on !== undefined && ((b.role = "menuitemcheckbox"), (b.ariaChecked = String(items[i].on))));
  //: A row that opens another list ends in an arrow; one with a key or a count ends in that.
  menu.querySelectorAll("button").forEach((b, i) => {
    if (items[i]?.more) b.append(blend.el("i", "ph ph-caret-right is-end"));
    if (items[i]?.key) b.append(blend.el("small", "is-end", items[i].key));
  });
  for (const line of menu.querySelectorAll(".menu-sep")) line.replaceWith(document.createElement("hr"));
  //: The app's Escape closes its own menus, and keeps the popover from closing itself.
  menu.addEventListener("keydown", (e) => e.key === "Escape" && menu.hidePopover());
  menu.addEventListener("toggle", (e) => e.newState === "closed" && (menu.remove(), opener.setAttribute("aria-expanded", "false"), document.activeElement === document.body && opener.focus()));
  if (foot && matchMedia("(hover: hover)").matches) menu.append(blend.el("p", "blend-menu-foot", foot));
  document.body.append(menu);
  menu.showPopover();
  opener.setAttribute("aria-expanded", "true");
  //: Its place is measured from its opener, which another layout moves: crossing over closes it.
  blend.wide.addEventListener("change", () => menu.isConnected && menu.hidePopover(), { once: true });
  if (!blend.wide.matches) return blend.sheetHead(menu, name);
  const r = opener.getBoundingClientRect();
  const low = innerHeight - r.bottom < 200 && !(blend.wide.matches && r.right < 100);
  const left = r.left < innerWidth / 2;
  if (low) Object.assign(menu.style, { top: "auto", bottom: `${innerHeight - r.top + 6}px`, left: left ? `${r.left}px` : "auto", right: left ? "auto" : `${Math.max(8, innerWidth - r.right)}px`, transformOrigin: left ? "bottom left" : "bottom right" });
  else if (blend.wide.matches && r.right < 100) Object.assign(menu.style, { left: `${r.right + 8}px`, bottom: `${Math.max(12, Math.min(innerHeight - r.bottom, innerHeight - 12 - menu.offsetHeight))}px`, top: "auto", right: "auto", transformOrigin: "bottom left" });
  else Object.assign(menu.style, { left: left ? `${r.left}px` : "auto", right: left ? "auto" : `${innerWidth - r.right}px`, top: `${r.bottom + 6}px`, bottom: "auto", transformOrigin: left ? "top left" : "top right" });
  //: A window as short as a phone on its side, or zoomed twice: the menu scrolls and stays whole.
  menu.style.maxHeight = low ? `${r.top - 18}px` : blend.wide.matches && r.right < 100 ? `${innerHeight - 24}px` : `${innerHeight - r.bottom - 18}px`;
  menu.querySelector('button:not([aria-disabled="true"])')?.focus();
};
//: On a phone it is the sheet every other menu there is: what it is for at the top, and a way out beside it.
blend.sheetHead = (menu, name) => {
  menu.prepend(blend.el("div", "blend-menu-head", blend.el("strong", "", !name || name === "More" ? "More actions" : name), blend.button("x", "Close", () => menu.hidePopover(), "ghost small icon-only")));
  menu.querySelector(':scope > button:not([aria-disabled="true"])')?.focus();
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

// --- Hold Alt ------------------------------------------------------------------------------------------------------------
//: **The keyboard, learned in place.** Hold Alt and every control in view wears its letter; Alt and the letter presses it.
//: The rail's letters never move. A quick Alt, and any combination that is not a letter on show, stay the browser's.
//: **A search row closes after a press, not under it**: it went as the press took the focus, and what was pressed (a subject,
//: a chat) had moved up a row before the finger lifted, so the press was lost.
blend.held = () => document.addEventListener("pointerdown", (e) => {
  const row = document.activeElement?.closest(".blend-wall > .dock > .dock-find, .chat-sidebar-search");
  if (!row || row.contains(e.target)) return;
  row.classList.add("is-held");
  const go = () => setTimeout(() => row.classList.remove("is-held"));
  for (const end of ["pointerup", "pointercancel"]) addEventListener(end, go, { once: true, capture: true });
}, true);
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
    const rest = room.querySelectorAll(open ? "button, input, select, textarea" : ".blend-main button, .blend-foot button, .blend-parts button, .tab-page:not(.hidden) :is(.dock, .blend-page-bar, .blend-today, .chat-dock, .library-filters) :is(button, input, select, textarea, summary)");
    const spare = Array.from("QWZXJKVYBPUHMIOASE");
    for (const node of rest) {
      const name = `${node.getAttribute("aria-label") || node.innerText || node.placeholder || ""}`.toUpperCase().replace(/[^A-Z]/g, "");
      put(node, [...name, ...spare].find((l) => !shown.has(l) && !theirs.has(l)));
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
      if (!prefs.get("boxDraft", "")) prefs.set("boxDraft", text);
      await again();
    },
    async () => {
      await api(`/entries/${id}/restore`, { method: "POST" });
      await again();
    }
  );
};
//: **The one box**, in one place on every screen: what you type is found while you type it, and four words under it say
//: what else can be done with it. The lit word is what Enter does, so nothing has to be learnt: a question asks, a day or
//: "remind me" reminds, a long line is kept, a short one finds. A press on another word wins until the box is empty.
//: It is the app's one Find box (search.js) with a field that takes more than a line and these words; none of that is made twice.
//: It is dressed as it is first built, before the box's own files ask for the field.
blend.one = () => onSurface("finder", blend.one.dress, "unshift");
blend.one.field = (old) => {
  const field = blend.el("textarea", old.className);
  for (const a of old.attributes) if (a.name !== "type") field.setAttribute(a.name, a.value);
  field.rows = 1;
  field.placeholder = "Write, find or ask";
  old.replaceWith(field);
  return field;
};
blend.one.words = (does, run) => Object.entries(does).map(([name, [word]]) => {
  const b = blend.el("button", "blend-word", word);
  b.type = "button";
  b.dataset.does = name;
  if (name === "note") b.replaceChildren("Keep", blend.el("span", "", " as a note"));
  b.addEventListener("click", () => run(name));
  return b;
});
//: What the words are for, while none of the four has been chosen.
blend.one.guess = (text, day) => {
  if (/\?$/.test(text)) return "ask";
  if (/^remind me\b/i.test(text) || day) return "remind";
  return text.split(/\s+/).length > 6 || text.includes("\n") ? "note" : "find";
};
//: A note in the results wears its subject.
blend.one.coloured = () => blend.watch($("finder-results"), { childList: true }, () => {
  for (const row of $("finder-results").querySelectorAll('.finder-row[data-obj^="note:"]:not([style])')) {
    const note = allEntries.find((e) => `note:${e.id}` === row.dataset.obj);
    row.style.setProperty("--subject", categoryDotColour(note?.category || ""));
  }
});
blend.one.dress = () => {
  const overlay = $("finder-overlay");
  const card = overlay.querySelector(".finder-card");
  const field = blend.one.field($("finder-input"));
  const acts = Object.assign(blend.el("div", "blend-one-acts"), { role: "group", ariaLabel: "What to do with these words" });
  const does = { remind: ["Remind me", blend.one.remind], note: ["Keep as a note", blend.one.keep], ask: ["Ask", blend.one.ask], find: ["Find", null] };
  let kind = "find";
  let chosen = "";
  let read = 0;
  const run = async (name) => {
    const text = field.value.trim();
    if (!text) return field.focus();
    //: Before the box's files are in, the Enter is left for the opening to press (search.js `openFinder`).
    if (name === "find" && kind === "find" && window.findEarly) return void (window.findEarly.enter = true);
    if (name === "find") return kind === "find" ? finderState.enter() : (light((chosen = "find")), field.focus());
    prefs.remove("boxDraft");
    closeFinder(true);
    try {
      await does[name][1](text);
    } catch (error) {
      prefs.set("boxDraft", text); // the words are in the box when it is opened again
      toast(error.message, true);
    }
  };
  const here = blend.el("button", "blend-one-here");
  here.type = "button";
  const more = blend.button("plus", "Something else", () => blend.menu(more, blend.quick), "blend-one-more");
  more.setAttribute("aria-haspopup", "menu");
  more.title = more.ariaLabel = "Something else that can be new";
  acts.append(...blend.one.words(does, run), more);
  const light = (name) => {
    card.dataset.lit = kind = name;
    field.placeholder = name === "remind" ? "Remind me to" : blend.says.any;
    for (const b of acts.querySelectorAll("[data-does]")) b.classList.toggle("is-lit", b.dataset.does === name), b.dataset.does === name ? b.setAttribute("aria-keyshortcuts", "Enter") : b.removeAttribute("aria-keyshortcuts");
    offer();
  };
  //: Under the words, the one more thing this page can do with them. A reminder's is its whole form, with the words in it.
  const offer = () => {
    const text = field.value.trim();
    const [word, act, icon = "funnel-simple"] = kind === "remind" ? ["Set the time, repeat and alert", blend.one.fill, "alarm"] : blend.one.here[document.body.dataset.tab] || [];
    //: A filter is for a word or two; what only adds (it has its own icon) takes a sentence as well.
    here.hidden = !act || !text || !(["find", "remind"].includes(kind) || (icon === "plus" && kind === "note")) || text.startsWith(">");
    if (act) here.replaceChildren(blend.el("i", `ph ph-${icon}`), word), (here.act = act);
  };
  const typed = () => {
    const text = field.value.trim();
    if (!text) chosen = blend.one.starts || "";
    card.classList.toggle("is-empty", !text && !["remind", "ask"].includes(chosen));
    light(chosen || blend.one.guess(text));
    kind === "note" ? prefs.set("boxDraft", field.value) : prefs.remove("boxDraft");
    clearTimeout(read);
    read = text.includes(" ") && !text.startsWith(">") && setTimeout(dated, 200);
  };
  //: A day in the words makes them a reminder. Asked once the typing rests, and by an Enter that comes sooner.
  const dated = async () => {
    clearTimeout(read);
    read = 0;
    const words = field.value;
    const slots = await quickAddSlots(field).catch(() => null);
    //: What the box has already worked out (a timer, a sum) is its own row, not a reminder.
    if (slots?.due && field.value === words && (window.findEarly || !finderState.view?.rows.some((row) => row.told))) light(chosen || blend.one.guess(words.trim(), true));
  };
  field.addEventListener("input", typed);
  //: An arrow into the list means the row, whatever the words were; otherwise Enter is the lit word.
  let rowed = false;
  field.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") rowed = true;
    else if (e.key !== "Enter") rowed = false;
    if (e.key !== "Enter" || e.isComposing) return;
    //: The two chords the box teaches are two of the words, so they do what the words do.
    const by = { ctrlKey: "note", metaKey: "note", altKey: "ask" };
    const chord = Object.keys(by).find((key) => e[key]);
    if (chord) return e.preventDefault(), e.stopImmediatePropagation(), run(by[chord]);
    if (e.shiftKey) return e.stopImmediatePropagation();
    if (rowed || field.value.startsWith(">") || (kind === "find" && !read)) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    read ? Promise.race([dated(), new Promise((done) => setTimeout(done, 900))]).then(() => run(kind)) : run(kind);
  });
  here.addEventListener("click", () => {
    const text = field.value.trim();
    closeFinder(true);
    prefs.remove("boxDraft");
    here.act(text);
  });
  card.querySelector(".finder-head").after(acts, here);
  //: The words over the list are what the box offers to do with what is typed; the list is what was found.
  overlay.dataset.says = "new ask remind";
  //: The line about the results keeps what is done with a search: sort it, save it, read how it works.
  card.querySelector(".finder-countline").append($("finder-save"), card.querySelector('[aria-controls="finder-help"]'));
  blend.one.coloured();
  const shown = () => {
    const open = !overlay.classList.contains("hidden");
    $("blend-find")?.setAttribute("aria-expanded", String(open));
    if (!open) return void (chosen = blend.one.starts = "", rowed = false);
    chosen = blend.one.starts || "";
    const draft = prefs.get("boxDraft", "");
    if (draft && !field.value) (field.value = draft), field.select(), field.dispatchEvent(new Event("input"));
    typed();
  };
  blend.watch(overlay, { attributes: true, attributeFilter: ["class"] }, shown);
};
//: What a page can do with the words itself, by its tab: [what it says, what it does].
blend.one.here = {};
//: Opened to do one thing (Write, a reminder), it says so from the first letter.
blend.one.open = (starts = "note") => {
  blend.one.starts = starts;
  openPalette();
};
blend.one.again = () => ((blend.data = null), blend.dashboard(), loadEntries().then(() => renderDashboard({ refresh: true })));
blend.one.keep = async (text) => {
  //: With the app out of reach it is kept on this device, as a quick note is.
  const { saved: made } = await createNoteSafely({ content: text });
  if (!made) return toast(voiceLine("done", "Saved on this device. It goes into your notebook as soon as the app answers"));
  blend.floor.fresh = made.id;
  blend.offerNoteUndo(made.id, text);
  blend.one.again();
};
blend.one.remind = async (text) => {
  toast(reminderMadeUndo.says(await reminderMadeUndo.make(text)));
  blend.one.again();
};
//: The whole form, with the words in it: they are read there as they were here.
blend.one.fill = async (text) => {
  await switchTab("reminders");
  await lazyScript("/js/shell-reminders-late.js");
  await openReminderCompose();
  const field = $("reminder-text");
  field.value = text;
  field.dispatchEvent(new Event("input", { bubbles: true }));
};
blend.one.ask = async (text) => {
  switchTab("chat");
  $("chat-new").click();
  await sendChatMessage(text);
};

//: **The land on the Dashboard** (blend-land.js draws it). Point at a tile and it says its name, and the notes it is joined
//: to light up with it. From the keyboard it is one stop of the Tab walk and the arrows step to the nearest tile.
blend.floor = (host, { notes, due }, hero) => {
  const says = blend.floor.says(host);
  const W = host.clientWidth;
  const H = host.clientHeight - says.offsetHeight - 12;
  if (!W || H < 40) return;
  host.classList.toggle("is-bare", !notes.length);
  if (!notes.length) {
    says.firstChild.textContent = "Each note becomes a tile here.";
    host.querySelector(":scope > svg")?.remove();
    return host.prepend(blend.land.bare(W, H, () => blend.one.open()));
  }
  const land = blend.land(notes, W, H, { hero });
  const { tiles, per } = land;
  const svg = blend.svg("svg", { viewBox: `0 0 ${W} ${H}`, width: W, height: H, tabindex: 0, role: "application", "aria-label": `${nounCount(notes.length, "note")} as tiles. Arrow keys move, Enter opens.` });
  blend.land.draw(svg, land);
  const at = new Map();
  for (const t of tiles) for (const n of t.notes) at.set(n.id, t);
  at.get(blend.floor.fresh)?.shape.classList.add("is-fresh");
  const joins = blend.svg("path", { class: "blend-joins" }, svg);
  const dots = [];
  for (const d of due) {
    const t = at.get(d.note);
    if (!t || t.due) continue;
    t.due = d;
    dots.push({ x: t.x, y: t.y, r: 8 });
    blend.svg("circle", { cx: t.x, cy: t.y, r: land.r > 30 ? 5 : 3.5, class: "blend-due-dot" }, svg);
  }
  blend.land.write(svg, blend.land.names(land, { W, H, clear: dots, size: W < 500 ? 15 : blend.land.is.name }), blend.subject);
  const words = says.firstChild;
  const each = per === 1 ? "a tile each" : `${per} to a tile`;
  const rest = () => (words.textContent = `${nounCount(notes.length, "note")}, ${each}. Strong colour is new${dots.length ? ", a dot is due" : ""}.`);
  let picked = null;
  //: Said aloud while the arrows walk the tiles, and never for a pointer passing over them.
  words.ariaLive = "off";
  svg.addEventListener("focus", () => (words.ariaLive = "polite"));
  svg.addEventListener("blur", () => (words.ariaLive = "off"));
  //: Pointing at a subject's name lights its whole patch and says what a press does.
  const patch = (name) => {
    const own = name ? tiles.filter((t) => t.patch.name === name) : [];
    host.classList.toggle("is-patch", own.length > 0);
    if (!own.length) return rest();
    for (const t of tiles) t.shape.classList.toggle("is-lit", own.includes(t));
    words.textContent = `${name}, ${nounCount(own[0].patch.notes.length, "note")}. Press to open the subject.`;
  };
  const pick = (t) => {
    if (host.classList.contains("is-patch")) patch(null);
    if (t === picked) return;
    for (const x of tiles) x.shape.classList.remove("is-picked", "is-lit");
    picked = t;
    host.classList.toggle("is-picking", Boolean(t));
    if (!t) return joins.setAttribute("d", ""), rest();
    const near = [...new Set(blend.land.joined(t.note, notes).map((id) => at.get(id)))].filter((n) => n && n !== t);
    t.shape.classList.add("is-picked", "is-lit");
    for (const n of near) n.shape.classList.add("is-lit");
    joins.setAttribute("d", near.map((n) => blend.land.curve(t, n)).join(""));
    const facts = [t.note.subject, blend.when(t.note.at), t.due && `due ${blend.when(t.due.at)}`, near.length && `joined to ${near.length}`, t.notes.length > 1 && `and ${t.notes.length - 1} more on this tile`];
    words.replaceChildren(blend.el("b", "", t.note.name), ` ${facts.filter(Boolean).join(", ")}`);
  };
  blend.floor.hands(svg, { tiles, r: land.r, pick, patch, picked: () => picked });
  rest();
  host.querySelector(":scope > svg")?.remove();
  host.prepend(svg);
  blend.floor.fresh = null;
};
//: The one line under the land: what a tile is, and what the one under the pointer is.
blend.floor.says = (host) => {
  let says = host.querySelector(":scope > .blend-floor-says");
  if (!says) host.append((says = blend.el("div", "blend-floor-says", blend.el("p"))));
  const views = says.querySelector(".blend-views");
  const both = document.querySelector('#dash-grid > [data-widget="art"]') || host.querySelector(".dash-body");
  if (both && !views) says.append(blend.floor.views());
  else if (!both) views?.remove();
  return says;
};
//: The pointer and the keys on the floor: `pick` lights a tile, `picked` says which is lit.
//: `on` is read afresh, so the ground may be drawn again, or moved and enlarged (`from` says where a point lies on it).
blend.floor.hands = (svg, on) => {
  const { pick, patch, picked, from = (x, y) => [x, y], open = (t) => blend.open(t.note), first = () => null } = on;
  const under = (e) => {
    const { tiles, r } = on;
    const box = svg.getBoundingClientRect();
    const [x, y] = from(e.clientX - box.x, e.clientY - box.y);
    if (on.hit) return on.hit(x, y);
    const t = tiles.reduce((a, b) => ((b.x - x) ** 2 + (b.y - y) ** 2 < (a.x - x) ** 2 + (a.y - y) ** 2 ? b : a), tiles[0]);
    return t && Math.hypot(t.x - x, t.y - y) < Math.max(r, 16) ? t : null;
  };
  svg.addEventListener("pointermove", (e) => {
    if (e.pointerType === "touch" || e.buttons) return;
    const name = e.target.closest(".blend-patch-name")?.dataset.subject;
    pick(name ? null : under(e));
    if (name) patch(name);
  });
  svg.addEventListener("pointerleave", () => pick(null));
  svg.addEventListener("click", (e) => {
    if (e.target.closest(".blend-patch-name")) return;
    const t = under(e);
    if (t) open(t, e);
  });
  svg.addEventListener("focus", () => svg.matches(":focus-visible") && !picked() && pick(first() || on.tiles.reduce((a, b) => (b.note.at > a.note.at ? b : a), on.tiles[0]), true));
  svg.addEventListener("blur", () => pick(null));
  svg.addEventListener("keydown", (e) => {
    const way = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowUp: [0, -1] }[e.key];
    const now = picked();
    if (e.key === "Enter" && now) return e.preventDefault(), open(now);
    if (!way || !now || e.ctrlKey || e.metaKey || e.altKey) return;
    e.preventDefault();
    const ahead = on.tiles.map((t) => ({ t, along: (t.x - now.x) * way[0] + (t.y - now.y) * way[1], off: Math.abs((t.x - now.x) * way[1]) + Math.abs((t.y - now.y) * way[0]) })).filter((o) => o.along > 2);
    if (ahead.length) pick(ahead.reduce((a, b) => (b.along + b.off * 2 < a.along + a.off * 2 ? b : a)).t, true);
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
//: **The first view is today and nothing else**: the sentence, its two acts and the land. The rest is one press down.
blend.dashboard = async () => {
  const page = $("tab-dashboard");
  let open = $("blend-open");
  if (!open) {
    open = blend.el("p", "blend-open");
    open.id = "blend-open";
    const floor = blend.el("section", "blend-floor");
    floor.id = "blend-floor";
    floor.setAttribute("aria-label", "Your notebook, a tile a note");
    const down = blend.button("arrow-down", "", () => $("dash-submessage").scrollIntoView({ behavior: document.documentElement.dataset.motion === "reduced" ? "auto" : "smooth", block: "start" }), "blend-down");
    page.querySelector(".dash-head").after(blend.el("section", "blend-today", blend.el("div", "blend-say", open, blend.el("div", "blend-acts")), floor, down), $("dash-submessage"));
    blend.watch($("dash-grid"), { childList: true }, () => blend.floor.sky());
    //: What stands in the floor takes no column below it: the constellation's own place in the grid is empty until you arrange.
    const letGo = sizeDashWidgets.letGo;
    sizeDashWidgets.letGo = (grid, cards) => letGo(grid, dashEditMode ? cards : cards.filter((card) => card.dataset.widget !== "art"));
    observeSize(floor, { write: () => blend.dashboard.data && blend.floor(floor, blend.dashboard.data, blend.dashboard.on) });
  }
  const data = await blend.read();
  if (blend.dashboard.data === data) return;
  blend.dashboard.data = data;
  const { words, on, acts } = blend.sentence(data);
  open.replaceChildren(...words);
  blend.dashboard.on = on ? (on.note === undefined ? on.id : on.note) : null;
  page.querySelector(".blend-acts").replaceChildren(...acts.map(([word, act], i) => {
    const b = blend.el("button", i ? "blend-word" : "blend-act", word);
    b.type = "button";
    b.addEventListener("click", act);
    return b;
  }));
  const week = data.notes.filter((n) => blend.dayGap(n.at, new Date()) < 7).length;
  page.querySelector(".blend-down > span").textContent = week ? `This week, ${nounCount(week, "note")}` : "Everything else";
  blend.floor($("blend-floor"), data, blend.dashboard.on);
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
    await renderEditForm.close();
  }
  blend.note.id = id;
  blend.wall.cards();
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
  article.classList.add("has-subject");
  article.style.setProperty("--subject", categoryDotColour(entry.category || ""));
  const list = blend.el("ul", "entry-list blend-page-list", blend.note.words(entry, title, article, writing));
  const [bar, edit] = blend.note.line(entry, list);
  article.append(bar, list);
  const beside = blend.el("aside", "blend-beside");
  beside.setAttribute("aria-label", "What you already know");
  const held = page.contains(document.activeElement);
  const again = page.dataset.note === String(id);
  //: The same note drawn again (a tick, its undo) gives the keyboard back to the control it was on.
  const control = again && held && heldNoteControl("#blend-note .blend-page-list > li");
  const kept = again ? page.scrollTop : 0;
  page.dataset.note = id;
  page.replaceChildren(article, beside);
  page.scrollTop = kept;
  if (control) restoreNoteControl(control, () => list.querySelector(":scope > li"), edit);
  else if (held) edit.focus({ preventScroll: true });
  if (focus) article.tabIndex = -1, article.focus({ preventScroll: true });
  blend.note.form();
  return blend.note.aside(entry, article, beside);
};
blend.note.words = (entry, title, article, writing) => {
  const { id } = entry;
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
  //: A name in the words wears its own subject's colour, where the note it names has one.
  const named = new Map(allEntries.map((e) => [blend.name(e).toLowerCase(), e.category]));
  for (const word of item.querySelectorAll(".wiki-link[data-wiki]")) {
    const of = named.get(word.dataset.wiki.toLowerCase());
    if (of) word.classList.add("has-subject"), word.style.setProperty("--subject", categoryDotColour(of));
  }
  head.setAttribute("role", "heading");
  head.setAttribute("aria-level", "2");
  return item;
};
blend.note.line = (entry, item) => {
  const bar = blend.el("div", "blend-page-bar");
  const edit = blend.el("button", "blend-edit", "Edit");
  edit.type = "button";
  edit.addEventListener("click", () => openNoteEditor(entry.id));
  const actions = item.querySelector(".entry-actions");
  //: Whose it is and when, then the two things done to it. The star and the copy are rows of its menu.
  const star = actions?.querySelector(".favourite-btn");
  const copy = actions?.querySelector("button:has(.ph-clipboard)");
  const kebab = actions?.querySelector(".menu-wrap");
  for (const twin of item.querySelectorAll(".chip.favourite, .entry-actions > button:has(.ph-pencil-simple)")) twin.remove();
  bar.append(blend.where(entry), blend.day(entry), edit, ...[star, copy, kebab].filter(Boolean));
  if (kebab) {
    const rows = () => (blend.tuck(kebab, copy, "clipboard", "Copy this note's text", true), blend.tuck(kebab, star, "star", star?.classList.contains("is-favourite") ? "Remove from favourites" : "Add to favourites", true));
    kebab.addEventListener("click", rows);
    rows();
  }
  return [bar, edit];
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
  //: ", begun 9 November", after the subject's name, or ", 9 Nov" on a narrow page; the year where it is not this one.
  const at = parseServerTime(entry.created_at);
  const past = at.getFullYear() !== new Date().getFullYear();
  const on = (month) => at.toLocaleDateString(undefined, { day: "numeric", month, ...(past ? { year: "numeric" } : {}) });
  const day = blend.el("span", "blend-made", blend.el("span", "blend-begun", `, begun ${on("long")}`), blend.el("span", "blend-brief", `, ${on("short")}`), entry.pinned ? blend.el("span", "blend-roomy", ", a favourite") : "");
  day.title = at.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  return day;
};
blend.where = (entry) => {
  const where = blend.el("button", "blend-where", blend.el("i", "blend-hex"), blend.el("span", "", entry.category || "Uncategorised"));
  where.type = "button";
  where.title = "Show its notes";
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
  const over = rows[0].previousElementSibling;
  const head = over?.classList.contains("visually-hidden") ? null : over;
  let after = over;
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
  const lines = String(note?.text || "").split("\n").map((l) => noteNamePlain(l).replace(/^(?:[-*+]|\d+[.)])\s+/, "")).filter(Boolean);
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
  const a = blend.el("a", "blend-gloss has-subject");
  a.href = `#/notes/${note.id}`;
  a.style.setProperty("--subject", categoryDotColour(note.subject || ""));
  a.append(blend.el("i", "blend-hex"), blend.el("b", "", note.name), blend.el("q", "", blend.excerpt(note, 96, near)));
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
    out.push(blend.el("h3", "visually-hidden", "Coming up"), ...due.slice(0, 3).map((r) => {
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
    out.push(blend.el("h3", "visually-hidden", "What you already know"));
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
  const page = wide ? blend.note.page() : blend.wall.field;
  if (!page) return;
  blend.note.id = null;
  blend.wall.cards();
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
  bar.append(blend.el("span", "blend-made", own.length ? `${nounCount(own.length, "note")} since ${clockOptions.day(own[0].at, { day: "numeric", month: "long" })}` : "Nothing here yet"), about);
  const said = blend.el("p", "blend-room-says");
  const next = due.find((r) => mine.has(r.note));
  if (own.length) said.append("Last written: ", blend.link(own.at(-1)), ` ${blend.when(own.at(-1).at)}. `, ...(next ? ["Next is ", blend.link(next), `, ${blend.when(next.at)}.`] : []));
  //: A phone has one column: the open row already says the name and the count, so what belongs with the notes comes after them.
  if (wide) room.append(bar, blend.el("h2", "", name), blend.room.tiles(own), said);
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
  if (!wide) return room.append(about), page.querySelector(":scope > .blend-room")?.remove(), page.append(room);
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
//: Which subject a thing in the Library belongs to: the one it is filed under, else the one whose notes share its name's words.
blend.room.where = (notes) => {
  const held = new Map();
  const subjects = new Set(notes.map((n) => n.subject));
  for (const n of notes) for (const w of new Set(blend.words(`${n.name} ${n.text.slice(0, 600)}`))) {
    const by = held.get(w) || held.set(w, new Map()).get(w);
    by.set(n.subject, (by.get(n.subject) || 0) + 1);
  }
  return (item) => {
    if (subjects.has(item.detail)) return item.detail;
    const votes = new Map();
    for (const w of new Set(blend.words(item.title))) {
      const by = [...(held.get(w) || [])].sort((a, b) => b[1] - a[1]);
      const all = by.reduce((n, [, c]) => n + c, 0);
      if (by.length && by[0][1] / all > 0.6) votes.set(by[0][0], (votes.get(by[0][0]) || 0) + by[0][1]);
    }
    return [...votes].sort((a, b) => b[1] - a[1])[0]?.[0] || "";
  };
};
blend.room.kept = (name, notes, items) => {
  const of = blend.room.where(notes);
  return items.filter((item) => !["note", "tag", "activity"].includes(item.kind) && of(item) === name);
};
blend.note.page = () => {
  let page = $("blend-note");
  const layout = document.querySelector("#tab-notes > .layout");
  if (page || !layout || !$("entry-list")) return page;
  page = blend.el("div", "blend-note");
  page.id = "blend-note";
  $("browse").dataset.beside = page.id; // held with the list while another section comes
  layout.querySelector(".tab-main").after(page);
  blend.wall();
  const list = $("entry-list");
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
    if (typeof lastOpenedEntryId === "number" && lastOpenedEntryId !== jumped) {
      jumped = lastOpenedEntryId;
      blend.wall.begun = true;
      //: Its subject opens with it, unless every note stands open: where you are is where it is kept.
      const to = allEntries.find((e) => e.id === jumped);
      if (blend.room.of && !activeCategory && !draftsOnly && to?.category) return (activeCategory = blend.room.of = to.category), (blend.note.id = jumped), blend.note(jumped), renderSidebar(), renderEntries();
      return blend.note(jumped);
    }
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
  blend.wall();
  if (blend.two.matches) blend.note.page();
  if (blend.wall.start() || !blend.two.matches || !$("blend-note") || blend.note.id || blend.room.of) return;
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
//: A day at the end of a row, as short as it can be said: the hour, the weekday, the date, then the year.
blend.short = (at) => {
  const days = blend.dayGap(at, new Date());
  if (days <= 0) return blend.clock(at);
  if (days < 7) return at.toLocaleDateString(undefined, { weekday: "short" });
  return at.toLocaleDateString(undefined, { day: "numeric", month: "short", ...(at.getFullYear() === new Date().getFullYear() ? {} : { year: "2-digit" }) });
};
blend.nameRow = (li) => {
  const name = li.querySelector(":scope > .entry-title");
  const content = li.querySelector(":scope > .entry-content");
  const entry = allEntries.find((e) => String(e.id) === li.dataset.id);
  if (entry) li.querySelector(":scope > .entry-meta > .entry-date")?.setAttribute("data-short", blend.short(parseServerTime(entry.created_at)));
  if (!content || (name && !name.dataset.first) || li.querySelector(".note-edit-box")) return;
  //: Drawn again (a tick box pressed, the whole note arrived): the line is back at the head of it.
  if (name && !content.textContent.trimStart().startsWith(name.dataset.first)) return;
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
  document.body.classList.toggle("blend-writing", Boolean(writing) && !blend.two.matches);
  if (writing) return void (blend.rows.of = writing.dataset.id);
  const back = blend.rows.of && !blend.two.matches && noteRowFor(blend.rows.of);
  blend.rows.of = null;
  if (back && document.body.dataset.tab === "notes") back.click();
};
//: On a phone a note reached from elsewhere (a search, a link, the map) opens as its page, as a tap on its row does.
blend.reached = (changes) => {
  if (blend.two.matches) return;
  const li = changes.map((c) => c.target).find((n) => n.matches("li.is-opened:not(.is-editing)") && !n.dataset.reached);
  if (!li) return;
  li.dataset.reached = "";
  setTimeout(() => (delete li.dataset.reached, li.click()), 120);
};
//: Ask is a file of its own, read when its page is first opened; it puts its own function here.
blend.ask = () => lazyScript("/js/blend-ask.js").then(() => blend.ask());
//: So is Chat (blend-chat.js): it dresses its answers as Ask does its own.
blend.chat = () => lazyScript("/js/blend-ask.js").then(() => lazyScript("/js/blend-chat.js")).then(() => blend.chat());

//: And Settings (blend-settings.js), the first time it opens.
blend.settings = () => lazyScript("/js/blend-settings.js").then(() => blend.settings(true));

blend.dark = () => document.documentElement.dataset.mode === "dark";

blend.recording = () => $("meeting-overlay")?.classList.contains("hidden") === false;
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
  //: A recorder started with the note stands over its page: the keys, and the room a notice leaves, are the recorder's.
  if (blend.recording()) afterFrames(() => focusBackTo($("meeting-record"), "#meeting-close"));
  //: Its subject is known before the note is: the sheet arrives in its own colour.
  const under = allEntries.find((entry) => entry.id === id)?.category;
  const card = sheet.querySelector(".sheet-card-page");
  if (under && card) card.classList.add("has-subject"), card.style.setProperty("--subject", categoryDotColour(under));
  const beside = blend.el("li", "blend-beside");
  list.append(beside);
  const got = await Promise.all([fullEntry(id), blend.read()]).catch(() => null);
  if (!got?.[0]) return;
  const [entry, data] = got;
  //: Its subject and its day stand by the way back; its name is the page's first line and scrolls with it.
  const title = sheet.querySelector(".sheet-head > .sheet-title");
  title?.replaceWith(blend.el("p", "blend-page-bar", blend.where(entry), blend.day(entry)));
  if (title) list.prepend(blend.el("li", "blend-day", title));
  const page = list.querySelector("li[data-id]");
  if (page) blend.unfilled(page), blend.closer(page);
  if (page && !entry.title) blend.offFirstLine(page.querySelector(".entry-content"));
  blend.refiled.now = () => {
    const now = allEntries.find((e) => e.id === id)?.category;
    if (!sheet.isConnected || !now || now === entry.category) return;
    entry.category = now;
    card.style.setProperty("--subject", categoryDotColour(now));
    sheet.querySelector(".sheet-head > .blend-page-bar")?.replaceChildren(blend.where(entry), blend.day(entry));
    for (const offer of list.querySelectorAll(".filing-choice")) offer.remove();
  };
  beside.replaceChildren(...blend.beside(entry, data, null, await blend.company(page, entry)));
  blend.level(list, beside, blend.name(entry));
};
//: A note filed from its own page is on its new subject at once: the name over it, its colour, and no offer left to take.
blend.refiled = () => blend.refiled.now?.();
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
  //: Nothing is asked for behind the lock: an answer refused there was kept as "no notes".
  if (!authToken()) return void window.addEventListener("app-started", blend.arrive, { once: true });
  blend.wait.later();
  if (name === "dashboard") blend.dashboard();
  if (name === "notes") blend.notes();
  if (name === "chat") blend.chat();
  //: Its own file comes with the Timeline's (blend-time.js).
  if (name === "timeline") ensureModule("timeline").then(() => lazyScript("/js/blend-time.js")).then(() => blend.timeline?.arrive());
  if (name === "graph") ensureModule("graph").then(() => lazyScript("/js/blend-ways.js")).then(() => lazyScript("/js/blend-graph.js")).then(() => blend.graph?.arrive());
  if (name === "documents") ensureModule("library").then(() => lazyScript("/js/blend-doc.js")).then(() => blend.doc?.arrive());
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
//: **The agent is Chat's smaller self**: what it can do is read first, what it said stands over that, and the box is at the
//: foot with everything that goes with a message inside it. The page's own parts, in another order.
blend.agent = () => {
  const card = $("command-palette-overlay").querySelector(".command-palette-card");
  const bar = card.querySelector(".command-palette-bar");
  const intro = $("command-palette-intro");
  const send = $("command-palette-send");
  const title = blend.el("p", "blend-agent-asks", "What should I do?");
  intro.prepend(title);
  title.after($("command-palette-offline"));
  bar.append($("command-palette-attach"), $("command-palette-use-note-label"), $("command-palette-status"), $("command-palette-clear"), $("command-palette-menu"), $("command-palette-stop"), send);
  send.classList.remove("icon-only", "icon-primary");
  setLabel(send, "Send");
  card.append(intro, $("command-palette-results"), $("command-palette-attachments"), bar);
};
//: **Back to top follows the column that was scrolled**: beside each other the notes and the open note each scroll alone.
//: Timeline has none: its top is the far end of what is to come, and Today is on its bar.
blend.upward = () => {
  const page = NESTED_SCROLL_TABS.notes;
  let last = blend.wall.field;
  NESTED_SCROLL_TABS.notes = () => (blend.two.matches && !$("browse").classList.contains("hidden") ? last : page());
  window.addEventListener("scroll", ({ target }) => (target === blend.wall.field || target.id === "blend-note") && (last = target), { passive: true, capture: true });
};
blend.people = () => blend.person($("library-view-contacts"));
//: Said once, on the page the switch opens or the first page after the update: what this is, and the way back in one press.
blend.told = () => {
  if (!sessionStorage.getItem("design-new")) return;
  sessionStorage.removeItem("design-new");
  toast("This is the new design. Your notes and tools are all here.", "info", { action: ["Old design", () => lazyScript("/js/status-late.js").then(() => prefs.design("now"))] });
};
//: After the app has wired itself: the frame moves nodes its own files look up as they load.
blend.start = () => {
  //: Its own later files arrive in their own time: the last of them is waited for as well.
  if (typeof whenScriptsLoaded !== "function" || !blend.days || !blend.wait) return setTimeout(blend.start, 30);
  return whenScriptsLoaded().then(() => {
    blend.days();
    prefs.countTiles = blend.land.counts;
    prefs.noteShown = () => document.body.dataset.tab === "notes" && !$("browse").classList.contains("hidden") && blend.note.id;
    onSurface("palette", blend.agent);
    pageArrives.shape = blend.wait;
    enhanceSelect.sheet = blend.choices;
    blend.arrive();
    blend.watch(document.body, { attributes: true, attributeFilter: ["data-tab"] }, () => blend.arrive());
    blend.keys();
    blend.held();
    blend.watch($("entry-list"), { childList: true, subtree: true }, blend.rows);
    blend.watch($("category-list"), { childList: true, subtree: true }, blend.refiled);
    blend.watch($("entry-list"), { attributes: true, attributeFilter: ["class"], subtree: true }, blend.reached);
    $("entry-list").querySelectorAll(":scope > li[data-id]").forEach(blend.nameRow);
    for (const id of ["library-grid", "library-docs-list", "library-boards-grid"]) blend.watch($(id), { childList: true }, blend.library);
    blend.watch($("library-filters"), { childList: true }, blend.library.counted);
    blend.watch($("library-view-contacts"), { childList: true, subtree: true }, blend.people);
    blend.person($("library-view-contacts"));
    if (!prefs.has("design")) prefs.set("design", "blend");
    if (authToken()) blend.told();
    else window.addEventListener("app-started", blend.told, { once: true });
  });
};
blend.start();
