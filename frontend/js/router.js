// router.js: every view has an address (WORLD_CLASS_PLAN 22.1 item 1).
//
// Each view gets a hash (`#/notes/12`, `#/chat/45`, `#/docs/7`,
// `#/library/images`, `#/settings/appearance`), and this file keeps three
// things in step: navigation.js's back stack (the source of truth for what a
// step is and how to go back to one, `openHistoryEntry`), the address bar (a
// new view is pushed, a refinement replaces) and the window title.
//
// `popstate` drives navigation: the in-app Back and Forward call `history.go`
// and the browser's answer opens the entry its state names. A hash with no
// entry behind it (a pasted link, a bookmark) opens as a fresh visit; one that
// is not a route (a heading anchor, `#intro`) is left alone. Nothing runs at
// load but the listener and the address the page was opened with, which the
// boot opens after the unlock (`routerRestore`, app.js).

(() => {
  const ROUTE_TABS = { dashboard: "dashboard", notes: "notes", chat: "chat", docs: "documents", library: "library", graph: "graph", timeline: "timeline", reminders: "reminders", settings: "settings", meetings: "Meeting", Manual: "Manual", Statistics: "Statistics" };
  const ROUTE_NOTES_SECTIONS = ["capture", "writing-room", "ask", "questions", "goals", "tasks", "promises"];
  //: The Library's sub-tabs by the word the address uses. Images and Files are
  //: one view (`library-view-media`) in two kinds, so their sections carry the
  //: kind; "All" is the view whose id kept the old name, documents.
  const ROUTE_LIBRARY = { all: "library-view-documents", documents: "library-view-docs", boards: "library-view-whiteboard", images: "library-view-media:images", files: "library-view-media:files", skills: "library-view-skills", links: "library-view-links", contents: "library-view-contents", recordings: "library-view-recordings", contacts: "library-view-contacts", bin: "library-bin" };

  //: The things with an address of their own: the tab, the history section's
  //: prefix and the path word before the id. One table for `routeHash` (a
  //: history entry) and `routeHashFor` (a kind and an id), so a new kind is one row.
  const ROUTE_OBJECTS = {
    note: { tab: "notes", prefix: "note:", path: "notes" },
    chat: { tab: "chat", prefix: "conv:", path: "chat" },
    document: { tab: "documents", prefix: "doc:", path: "docs" },
    //: A diagram is a document file: the tray's Open row and Copy app link reach it (`appAddressLabel` finds `document` first).
    diagram: { tab: "documents", prefix: "doc:", path: "docs" },
    board: { tab: "library", prefix: "board:", path: "library/board" },
    map: { tab: "library", prefix: "board:", path: "library/board" },
    //: A picture, a file and a recording the composer links (lane P); `routerOpen` opens the one item.
    image: { tab: "library", prefix: "image:", path: "library/image" },
    file: { tab: "library", prefix: "file:", path: "library/file" },
    recording: { tab: "library", prefix: "recording:", path: "library/recording" },
    //: The items with a list of their own (owner, 2026-12-22: "there was no card or hyperlink to go to the reminder"); `openOne` opens one.
    reminder: { tab: "reminders", prefix: "reminder:", path: "reminders" },
    goal: { tab: "notes", prefix: "goal:", path: "notes/goals" },
    bookmark: { tab: "library", prefix: "bookmark:", path: "library/links" },
    contact: { tab: "library", prefix: "contact:", path: "library/contacts" },
    graph: { tab: "graph", prefix: "focus:", path: "graph/focus" },
    topic: { tab: "graph", prefix: "topic:", path: "graph/topic" },
    meeting: { tab: "Meeting", prefix: "meeting:", path: "meetings" },
  };
  const ROUTE_OBJECT_LIST = Object.values(ROUTE_OBJECTS);

  //: The hash for one history entry (`{tab, section}`, navigation.js).
  function routeHash(entry) {
    const tab = entry && entry.tab;
    const section = entry && entry.section != null ? String(entry.section) : "";
    const object = ROUTE_OBJECT_LIST.find((row) => row.tab === tab && section.length > row.prefix.length && section.startsWith(row.prefix));
    if (object) return `#/${object.path}/${section.slice(object.prefix.length)}`;
    switch (tab) {
      case "notes":
        return ROUTE_NOTES_SECTIONS.includes(section) ? `#/notes/${section}` : "#/notes";
      case "documents":
        return "#/docs";
      case "library": {
        const word = Object.keys(ROUTE_LIBRARY).find((key) => ROUTE_LIBRARY[key] === section);
        return word ? `#/library/${word}` : "#/library";
      }
      case "reminders":
        return section === "still-open" ? `#/reminders/${section}` : "#/reminders";
      case "settings":
        return section ? `#/settings/${section}` : "#/settings";
      default:
        return ROUTE_TABS[tab] === tab || /^(Manual|Statistics)$/.test(tab) ? `#/${String(tab).toLowerCase()}` : "#/dashboard";
    }
  }

  //: One object's hash (`routeHashFor("note", 12)` is `#/notes/12`), or "" for
  //: a kind with no address or an id that is not a number. With a search index `source`, a picture or a file is
  //: addressed by the table its id is in (L-general-551): an attachment is a `file`, an upload an `image`,
  //: a PDF or a video among them.
  const ROUTE_SOURCE_KINDS = { attachment: "file", attachments: "file", attachment_images: "file", media_images: "image", media: "image" };
  function routeHashFor(kind, id, source) {
    const object = ROUTE_OBJECTS[Object.hasOwn(ROUTE_SOURCE_KINDS, source) ? ROUTE_SOURCE_KINDS[source] : kind];
    return object && /^\d+$/.test(String(id)) ? routeHash({ tab: object.tab, section: object.prefix + id }) : "";
  }

  //: "Copy app link": the full address of one object, to paste into another
  //: app or a note. Origin and path, never the query. True when it was copied.
  async function copyObjectAddress(kind, id, at = "") {
    const hash = routeHashFor(kind, id) + at;
    if (!hash) {
      toast("This has no address until it is saved.");
      return false;
    }
    if (!(await copyToClipboard(location.origin + location.pathname + hash))) return false;
    toast("Link copied.");
    return true;
  }

  //: The "Copy app link" menu row, the same in every object's menu (the wiki
  //: link row, where there is one, is "Copy wiki link"). `id` may be a function,
  //: for a menu built before its object is known (the open chat).
  function appLinkMenuItem(kind, id) {
    return makeMenuItem("ph:link Copy app link", `Copy this ${kind}'s address to open it in the app`, () => copyObjectAddress(kind, typeof id === "function" ? id() : id));
  }

  //: The hash of an address that points at a view of this app (this origin and
  //: page, a route the router opens), or "": a pasted app link then opens in this
  //: window instead of a new tab. Only the hash is ever used as the link.
  function appAddressHash(url) {
    if (!/^(?:https?:\/\/|#\/)/i.test(String(url || "").trim())) return "";
    try {
      const parsed = new URL(String(url).trim(), location.href);
      return parsed.origin === location.origin && parsed.pathname === location.pathname && routeEntry(parsed.hash) ? parsed.hash : "";
    } catch {
      return "";
    }
  }

  //: What an app link reads as in text: the title when the view was visited
  //: (`historyTitles`), else the kind and id ("Note 12"), else the view's name.
  function appAddressLabel(hash) {
    const entry = routeEntry(hash);
    const kind = entry && Object.keys(ROUTE_OBJECTS).find((key) => ROUTE_OBJECTS[key].tab === entry.tab && String(entry.section).startsWith(ROUTE_OBJECTS[key].prefix));
    if (!kind) return (entry && ROUTE_VIEW_NAMES[entry.tab]) || hash;
    const title = (entry.at && historyTitles.get(`${entry.section}/${entry.at}`)) || historyTitles.get(entry.section);
    return title || `${kind.charAt(0).toUpperCase()}${kind.slice(1)} ${entry.section.slice(ROUTE_OBJECTS[kind].prefix.length)}`;
  }

  const OVERLAY_TABS = ["Manual", "Statistics", "Meeting"];
  //: The entry a hash names, or null when the hash is not a route (an empty
  //: one, an in-page anchor, a tab that does not exist, an id that is not one).
  function routeEntry(hash) {
    //: The manual and Statistics are overlays with an address of their own (`#/Manual`, in either case), kept as `{tab: "Manual"}` (router-overlays.js opens them).
    const overlay = /^#\/(manual|statistics)$/i.exec(String(hash || ""));
    if (overlay) return { tab: overlay[1][0].toUpperCase() + overlay[1].slice(1).toLowerCase(), section: null };
    //: A tag's own link, in a reply or a table: the Notes list showing that tag.
    const tagged = /^#\/notes\?tag=([^&]+)$/.exec(String(hash || ""));
    if (tagged) return { tab: "notes", section: null, tag: tagged[1].replace(/(?:%[0-9a-f]{2})+/gi, (run) => { try { return decodeURIComponent(run); } catch { return run; } }) };
    const match = /^#\/([a-z-]+)(?:\/(.*))?$/.exec(String(hash || ""));
    if (!match) return null;
    const tab = ROUTE_TABS[match[1]];
    if (!tab) return null;
    const rest = match[2] || "";
    if (!rest) return tab === "Meeting" ? null : { tab, section: null };
    //: One object's address (`reminders/7`, `notes/goals/7`, `graph/topic/3`): `routeHash` backwards, off the same table.
    //: A board's may go on to one thing on it (`library/board/12/object/34`): `at`, which `openHistoryEntry` shows once the board is open.
    const [, path, id, at] = /^(.+?)\/(\d+)(?:\/((?:node|object|sketch)\/\d+))?$/.exec(hash.slice(2)) || [];
    const row = ROUTE_OBJECT_LIST.find((item) => item.path === path);
    if (row && at) return row === ROUTE_OBJECTS.board ? { tab: row.tab, section: row.prefix + id, at } : null;
    if (row) return { tab: row.tab, section: row.prefix + id };
    const section = tab === "notes" ? ROUTE_NOTES_SECTIONS.includes(rest) && rest : tab === "library" ? ROUTE_LIBRARY[rest]
      : /^(settings\/[a-z-]+|reminders\/still-open)$/.test(hash.slice(2)) && rest;
    return section ? { tab, section } : null;
  }

  //: What the window title calls a view.
  const ROUTE_VIEW_NAMES = { dashboard: "Dashboard", notes: "Notes", chat: "Chat", documents: "Documents", library: "Library", graph: "Graph", timeline: "Timeline", reminders: "Reminders", settings: "Settings", Manual: "Manual", Statistics: "Statistics", Meeting: "Meeting" };

  //: The address the page was opened with, read before anything below rewrites
  //: it: the boot's own first visit (the Dashboard) replaces the address, and
  //: the view that was asked for is opened after the unlock.
  const routerBootHash = location.hash;
  tabHistory.fresh = !routerBootHash; //: opened with no address: Home adapts (dash-home.js) may pick the tab
  //: True while this file is opening an entry: the visits that opening makes
  //: are the same view, so they replace rather than push.
  let routerReplacing = false;
  //: Numbers this page alone gave out: the browser keeps the entries of the page before a reload, and theirs, counted from 1
  //: as well, opened this page's (Back said `#/library` over a note). At or over the first, an entry is this page's.
  const routerFirstId = Date.now();
  let routerNextId = routerFirstId;

  //: The window's title for an entry: the open thing (a note, a document, a
  //: conversation, a board), the view, and the app's name (`setTitleView`,
  //: status.js, keeps the notification count in front of all three).
  function routerPaintTitle(entry) {
    if (typeof setTitleView !== "function" || !entry) return;
    const view = ROUTE_VIEW_NAMES[entry.tab] || "";
    let item = entry.section ? historyTitles.get(entry.section) || "" : "";
    //: A sub-tab by the word its address uses (Images, Capture, Appearance).
    if (!item && entry.section) {
      const word = entry.tab === "library"
        ? Object.keys(ROUTE_LIBRARY).find((key) => ROUTE_LIBRARY[key] === entry.section)
        : entry.tab === "settings" || ROUTE_NOTES_SECTIONS.includes(entry.section) ? entry.section : "";
      if (word) item = word.charAt(0).toUpperCase() + word.slice(1).replace(/-/g, " ");
    }
    setTitleView([item, view].filter(Boolean).join(" · "));
  }

  //: A visit navigation.js has just recorded (`pushed`: a new entry; else the
  //: entry on top was refined in place). Mirrored into the browser's history
  //: with the stack entry's id, so a `popstate` can find it again.
  function routerOnVisit(entry, pushed) {
    if (!entry) return;
    if (!entry.navId) entry.navId = routerNextId++;
    const hash = routeHash(entry);
    //: `depth`: how many of this app's entries sit under this one in the
    //: browser's history, so a step back never leaves the app (router-overlays.js).
    const { depth = 0, navId } = history.state || {};
    const url = `${location.pathname}${location.search}${hash}`;
    try {
      //: The first visit after a reload takes the entry it was reloaded on: pushed over it, the first Back did nothing
      //: (L-whiteboard-10650). `from`: what is under it, for the list a reload emptied (router-overlays.js).
      const under = tabHistory.stack[tabHistory.index - 1];
      const own = pushed && !routerReplacing && navId >= routerFirstId;
      if (own) history.pushState({ navId: entry.navId, depth: depth + 1, from: { tab: under?.tab, section: under?.section } }, "", url);
      else history.replaceState({ ...history.state, navId: entry.navId, depth }, "", url);
      entry.depth = depth + own;
    } catch {
      // A sandboxed or file: page can refuse; the in-app stack still works.
    }
    routerPaintTitle(entry);
  }

  //: The in-app Back and Forward, through the browser's own history, so the
  //: two cannot disagree: `history.go` answers with `popstate`, below. Only
  //: when the entry on screen is one this file mirrored; otherwise (a history
  //: the browser does not have, a page that refused pushState) the stack walks
  //: on its own, the way it did before there was a router.
  function routerGo(delta) {
    const here = tabHistory.stack[tabHistory.index];
    //: `edited`: rows taken off the list (nav-history.js) put the stack and the
    //: browser's history out of step, so the stack walks on its own from then.
    if (!delta || tabHistory.edited || !here || !history.state || history.state.navId !== here.navId) return false;
    //: Nothing of this app's under it (opened at an address): the browser's Back would leave, so the list walks on its own.
    if (history.state.depth + delta < 0) return !(tabHistory.edited = true);
    history.go(delta);
    return true;
  }

  //: Open a view named by an address that has no entry behind it: a pasted
  //: link, a bookmark, a hash typed by hand, a reload. A fresh visit, opened by
  //: the same code the history walk uses, replacing the address it came from.
  async function routerOpen(entry, boot) {
    if (!entry) return false;
    //: An overlay is a visit of its own, so closing it steps back off it. The quick-note bundle's file opens it, and an
    //: address typed early (`#/statistics`) comes before that file has: it was read as a tab and threw.
    if (OVERLAY_TABS.includes(entry.tab)) {
      await ensureModule("quickNote");
      await openHistoryEntry(entry);
      return true;
    }
    routerReplacing = true;
    try {
      //: One item (an image, a file, a recording, a reminder, a goal, a link, a contact) opens at its own card, by the peek's door.
      const item = /^(image|file|recording|reminder|goal|bookmark|contact):(\d+)$/.exec(entry.section || "");
      if (item) {
        const at = document.body.dataset.tab;
        await ensureModule("replyKit");
        if (boot && document.body.dataset.tab !== at) return true; // a tab pressed meanwhile stays
        if (boot) await openCitationPeek.restore(item[1], item[2]);
        else await openCitationPeek.openAddress(`#/library/${item[1]}/${item[2]}`);
        return true;
      }
      await openHistoryEntry(entry);
      if (entry.tag) filterNotesByTag(entry.tag);
    } finally {
      routerReplacing = false;
    }
    return true;
  }

  window.addEventListener("popstate", async (event) => {
    closeActionMenus();
    //: router-overlays.js (lazy): Back with an overlay open closes the overlay.
    if (typeof routerBackHook === "function" && routerBackHook(event)) return;
    const navId = event.state && event.state.navId;
    const index = navId ? tabHistory.stack.findIndex((entry) => entry.navId === navId) : -1;
    if (index >= 0) {
      await goToTabHistory(index, { fromBrowser: true });
      routerPaintTitle(tabHistory.stack[tabHistory.index]);
      return;
    }
    const entry = routeEntry(location.hash);
    if (entry && !globalThis.routerBackHook?.older(entry, event.state)) await routerOpen(entry);
  });

  //: The boot's half (app.js, once the notes are in): the view the page was
  //: opened with, if it named one other than where the app starts. True when
  //: it opened one, so the boot does not also reload the Dashboard over it.
  //: An unlock runs the same boot: from the second call on it is the address
  //: held while locked (the opening one would be a page left long ago).
  let routerRestored = false, routerSettled;
  async function routerRestore() {
    try {
      const entry = routeEntry(routerRestored ? location.hash : routerBootHash);
      //: **A tab pressed first wins.** The page answers before its notes are in, and this waits for them: on a slow start
      //: the reload's own view opened a second later, over the tab just pressed (CI, 2026-12-25: Notes pressed, the
      //: Library back).
      const pressed = !routerRestored && document.body.dataset.tab !== "dashboard";
      routerRestored = true;
      if (pressed || !entry || (entry.tab === "dashboard" && !entry.section)) return false;
      //: A reload is a request to start the view over, not to land in a modal; a pasted or bookmarked `#/settings` still opens it
      //: (L-general-663, the owner's call: Settings does not persist across a reload).
      if (entry.tab === "settings" && performance.getEntriesByType?.("navigation")?.[0]?.type === "reload") return false;
      //: An overlay opens over the tab the boot draws, as a visit of its own so closing steps back off it.
      if (OVERLAY_TABS.includes(entry.tab)) {
        void routerOpen(entry);
        return false;
      }
      return await routerOpen(entry, true);
    } finally {
      routerSettled();
    }
  }
  //: Settled once the view the page was opened on is up: words kept for a document wait for it (note-edit-kept.js), so the
  //: document on its way puts its own back and says so, and they are not sent under it at the same time.
  routerRestore.done = new Promise((done) => (routerSettled = done));
  Object.assign(window, { appAddressHash, appAddressLabel, appLinkMenuItem, copyObjectAddress, routeEntry, routeHash, routeHashFor, routerGo, routerOnVisit, routerPaintTitle, routerRestore });
})();
