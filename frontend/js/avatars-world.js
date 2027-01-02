// avatars-world.js: what the companion sees on the page: ledges, obstacles, popups, dodging
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const kst = K.st;
  const { NAME_MARK_BUDDY_NEVER_COVER, nameMarkBuddyStill, nmb } = K;
  function nameMarkBuddyTab() {
    for (const name of typeof TABS !== "undefined" ? TABS : []) {
      const page = document.getElementById(`tab-${name}`);
      if (page && !page.classList.contains("hidden")) return name;
    }
    return "app";
  }

  function nameMarkBuddyShown(el) {
    if (!el) return null;
    const box = nmb.place.rect(el);
    return box.width > 0 && box.height > 0 && box.bottom > 0 && box.top < innerHeight && box.right > 0 && box.left < innerWidth ? box : null;
  }

  //: **A perch that can still be seen** (INBOX 462, the owner: "the
  //: companion perches dont handle collapsed sidebars at least in the chat
  //: tab"). A folded sidebar keeps its rows laid out, faded to nothing and
  //: clipped to a 48px rail, so their boxes stayed and it sat on in the air
  //: over a row nobody could see (companioncollapse.js: still on Chat's
  //: "New chat" at 227,726 with the rail 48px wide). Inside a folded sidebar
  //: (even peeked open on hover: it closes again on its own) or faded out,
  //: a perch is gone.
  function nameMarkBuddyPerchShown(el) {
    const box = nameMarkBuddyShown(el);
    if (!box || el.closest(".sidebar-collapsed")) return null;
    return typeof el.checkVisibility !== "function" || el.checkVisibility({ opacityProperty: true, visibilityProperty: true }) ? box : null;
  }

  //: The two ledges every page has: the top bar's lower edge and the bottom
  //: bar's upper one (the phone's tab dock where it has one).
  //: A ledge runs along the page: a bar down its side (the new look's rail) or one there is only a pixel of is none.
  //: In the new look the one box is the ledge, at the head of the page or, on a phone, at its foot.
  function nameMarkBuddyLedges() {
    const ledges = { top: null, bottom: null };
    for (const el of document.querySelectorAll(".blend-one, #top-bar, #phone-tab-dock, #status-bar")) {
      const box = nameMarkBuddyShown(el);
      if (!box || box.width < 200 || box.height > innerHeight / 3) continue;
      const end = box.top < innerHeight / 2 ? "top" : "bottom";
      if (ledges[end] && !el.classList.contains("blend-one") && el.id !== "phone-tab-dock") continue;
      if (ledges[end]?.el.classList.contains("blend-one")) continue;
      ledges[end] = { el, left: box.left, right: box.right, top: box.top, bottom: box.bottom, width: box.width, height: box.height };
    }
    return ledges;
  }

  //: **No message on show is covered, nor what it carries** (L-general-8510, the owner's picture: Atlas over the end of a
  //: sent message, its small picture and its "..." menu; INBOX 443 kept only the latest clear). Each bubble, its line of time
  //: and picture, and the sources beside them, cut to the pane they scroll in, so one scrolled out of sight blocks nothing.
  //: Five pixels wider at the sides than drawn: the hair and the ribbon sway that far out of its shape.
  const NMB_CHAT_WORDS = "#chat-messages .msg, #chat-messages .msg-meta, #tab-chat .chat-source-card";
  function nameMarkBuddyChatBoxes() {
    const pane = nameMarkBuddyShown(document.getElementById("chat-messages"));
    if (!pane) return [];
    const boxes = [];
    for (const el of document.querySelectorAll(NMB_CHAT_WORDS)) {
      const box = nameMarkBuddyShown(el);
      if (!box) continue;
      const inside = el.closest("#chat-messages");
      const top = inside ? Math.max(box.top, pane.top) : box.top;
      const bottom = inside ? Math.min(box.bottom, pane.bottom) : box.bottom;
      if (bottom > top) boxes.push({ left: box.left - 5, right: box.right + 5, top, bottom });
    }
    return boxes;
  }

  //: The messages seen in the chat's pane, newest first, each cut to the pane:
  //: read from the bottom up and stopped at the first one above it.
  function nameMarkBuddyMessages() {
    const pane = nameMarkBuddyShown(document.querySelector("#chat-messages"));
    if (!pane) return [];
    const msgs = document.querySelectorAll("#chat-messages .msg");
    const boxes = [];
    for (let i = msgs.length - 1; i >= 0; i -= 1) {
      const box = nameMarkBuddyShown(msgs[i]);
      if (box && box.top < pane.bottom && box.bottom > pane.top) {
        boxes.push({ left: box.left, right: box.right, top: Math.max(box.top, pane.top), bottom: Math.min(box.bottom, pane.bottom) });
      } else if (boxes.length) break; // one column: nothing further up is in the pane
    }
    return boxes;
  }

  //: Every box it must stay clear of, measured once per placement: the tab's
  //: own controls, the chrome's, and whatever floats over the page. Inside
  //: `nameMarkBuddyMeasureOnce`, measured the first time only.
  function nameMarkBuddyObstacles(tab) {
    const held = nmb.obstaclesHeld;
    if (held?.tab === tab) return held.boxes.slice();
    kst.nameMarkBuddyTextCache = new WeakMap();
    //: A popup's whole box, not only the controls in it (INBOX 430: the
    //: notifications panel was blocked by it): it is where the reader is
    //: looking the moment it opens.
    const boxes = nameMarkBuddyPopups();
    boxes.push(...nameMarkBuddyControlBoxes(tab), ...nameMarkBuddyAttention());
    for (const root of nameMarkBuddyFloaters()) nameMarkBuddyControlsIn(root, boxes);
    //: **No chat message is ever covered** (INBOX 443, L-general-8510), read live: an answer still being written grows.
    //: Its time, picture and sources are kept with the controls, and so is the room its hair sways in at a bubble's sides
    //: (`nameMarkBuddyChatBoxes`). The words check alone let its legs hang over a bubble's empty edge.
    if (tab === "chat") {
      boxes.push(...nameMarkBuddyMessages());
      //: **Nor the composer below its top edge** (lane CB, the owner: it sat on
      //: the bottom bar with its body over the composer's strip, in the gap
      //: between controls, so no control box saw it). The top 24px stay free:
      //: sitting on the dock's edge, its legs dangle 20px over it.
      const dock = nameMarkBuddyShown(document.querySelector("#tab-chat .chat-dock"));
      if (dock) boxes.push({ left: dock.left, right: dock.right, top: dock.top + 24, bottom: dock.bottom });
    }
    if (held) Object.assign(held, { tab, boxes: boxes.slice() });
    return boxes;
  }

  //: **Only what is near it** (INBOX 1463 and 1465, the owner's lag log:
  //: `nameMarkBuddyTick` 198 to 202ms). Whether it still covers nothing is a
  //: question about the few boxes under and around its own shape: the tab's
  //: controls (`nameMarkBuddyControlBoxes`, kept until the page changes) and
  //: what floats over the page, kept to those within `NMB_NEAR_PX` of it. A hit
  //: test at the points of its shape was measured first and lost: 60 of them
  //: took 20 to 35ms at 4x CPU on 14,000 to 17,000 elements (hitcost.js),
  //: as long as the sweep they were to replace.
  const NMB_NEAR_PX = 24;
  function nameMarkBuddyNear(x, y, pose, legs = "", tab = nameMarkBuddyTab()) {
    const shape = K.nameMarkBuddyShape(x, y, pose, legs);
    const near = (b) => shape.some((p) => b.right > p.left - NMB_NEAR_PX && b.left < p.right + NMB_NEAR_PX && b.bottom > p.top - NMB_NEAR_PX && b.top < p.bottom + NMB_NEAR_PX);
    return nameMarkBuddyObstacles(tab).filter(near);
  }

  //: **The tab's controls, measured once while the page holds still.** The
  //: whole sweep (a box for every control on the tab and the window's bars)
  //: is kept until the page changes under it: a scroll or a resize
  //: (`nameMarkBuddyIndexReset`), an element added, removed or re-classed in a
  //: tab (the views observer below), another tab, or `NMB_COVERS_MAX_MS`, for
  //: whatever moves with none of those (a panel's own transition).
  const NMB_COVERS_MAX_MS = 15000;
  //: **What stands between the bars and the page** (L-general-8500, a blind tester on a phone: it sat over "Don't check", and over
  //: the close button of the same question). A notice under the top bar, the recording and captions docks and the find bar are in no page and
  //: in neither bar, so their buttons were in no list it keeps clear of.
  const NMB_STRIPS = ["recording-dock", "captions-dock", "global-find-bar"];
  function nameMarkBuddyStrips() {
    const out = NMB_STRIPS.map((id) => document.getElementById(id)).filter(Boolean);
    for (let el = document.getElementById("top-bar")?.nextElementSibling; el?.classList.contains("notice"); el = el.nextElementSibling) out.push(el);
    return out;
  }
  function nameMarkBuddyControlBoxes(tab) {
    if (nmb.covers?.tab === tab && performance.now() - nmb.covers.at < NMB_COVERS_MAX_MS) return nmb.covers.boxes;
    const boxes = [];
    for (const id of [`tab-${tab}`, "top-bar", "status-bar", "phone-tab-dock"]) nameMarkBuddyControlsIn(document.getElementById(id), boxes);
    for (const strip of nameMarkBuddyStrips()) nameMarkBuddyControlsIn(strip, boxes);
    if (tab === "chat") boxes.push(...nameMarkBuddyChatBoxes());
    nmb.covers = { tab, boxes, at: performance.now() };
    return boxes;
  }
  //: **Read while it is carried, not at the release** (lag-1109: the release read was the first read after the drag,
  //: 49 to 119 ms at 4x). Once the frame that drew the pick-up is done the page is clean and the 142 boxes are cheap;
  //: the release then finds them kept (`nmb.covers`) and only the figure's own box is read.
  //: Also in flight: a change to the page drops the boxes (`nmb.covers = null`), and the landing frame then read
  //: them all, 297 to 323 boxes and 92 ms at 4x; it is read again after the next clean frame instead.
  nmb.warmCovers = () => {
    if (nmb.warming) return;
    nmb.warming = true;
    afterFrames(() => setTimeout(() => {
      nmb.warming = false;
      if (!nmb.flight && !document.getElementById("nm-buddy")?.classList.contains("nm-buddy-dragging")) return;
      if (nmb.coversCool()) nmb.covers = null;
      const tab = nameMarkBuddyTab();
      nameMarkBuddyControlBoxes(tab);
      //: **The throw's world is read here too** (L-general-1005, the owner's log: release 7411ms, 7175 of it forced layout):
      //: the pointer-up is the first read after the carry's writes, and at 4x it paid 36 to 81ms for the ledges alone before
      //: the plan. Carried, the page is clean; the release uses this while the boxes and the index it was made from are still
      //: the ones kept (`nmb.worldKept`, avatars-build.js).
      if (nmb.flight || !K.nameMarkBuddyWorld) return;
      const world = K.nameMarkBuddyWorld(tab);
      nmb.warmWorld = { tab, world, covers: nmb.covers, index: kst.nameMarkBuddyIndex, at: performance.now() };
    }), 1);
  };
  //: The carried world, if nothing it was made from has changed since (the observers drop the boxes and the index on any change).
  nmb.worldKept = (tab, since) => {
    const w = nmb.warmWorld;
    nmb.warmWorld = null;
    return w && w.tab === tab && w.at >= since && w.covers && w.covers === nmb.covers && w.index && w.index === kst.nameMarkBuddyIndex ? w.world : null;
  };
  //: **Kept warm the whole flight, whatever dropped them** (wc-lane-cp: a 36-read landing frame, 130ms at 4x, 1 run in 3): a
  //: bar's new size and an index reset drop the boxes without the views observer's warm, and boxes kept from before the
  //: throw can age past `NMB_COVERS_MAX_MS` in the air. Asked by the flight's frame; cheap when warm.
  nmb.coversCool = () => !nmb.warming && (!nmb.covers || performance.now() - nmb.covers.at >= NMB_COVERS_MAX_MS - 3000);
  function nameMarkBuddyControlsIn(root, boxes) {
    if (!root) return;
    const found = root.matches(NAME_MARK_BUDDY_NEVER_COVER) ? [root] : [];
    for (const el of [...found, ...root.querySelectorAll(NAME_MARK_BUDDY_NEVER_COVER)]) {
      if (el.closest("#nm-buddy")) continue;
      //: Not one in a card the browser is skipping (`content-visibility: auto`, a Library card off the window): its
      //: box read laid that card out, every card on the page, 10ms forced at 4x on a Library press (L-ui-modernisation-367).
      //: A skipped card is off the window, so nothing in it is under the companion.
      if (el.checkVisibility && !el.checkVisibility({ contentVisibilityAuto: true })) continue;
      const box = nameMarkBuddyShown(el);
      if (box) boxes.push(box);
    }
  }
  //: What floats over the page and comes and goes on its own (a toast, a
  //: dialog, a floating button), found by id and class, never by a selector
  //: over the whole document: one such query over 17,000 elements was 6 to
  //: 50ms of the sweep at 4x CPU (parts3.js).
  function nameMarkBuddyFloaters() {
    const out = [document.getElementById("toast-box"), document.getElementById("scroll-top")];
    for (const root of nmb.liveRoots()) {
      for (const name of ["pointer-menu-host", "dock-fab", "chat-jump-latest"]) {
        if (root.classList.contains(name)) out.push(root);
        out.push(...root.getElementsByClassName(name));
      }
      if (root.classList.contains("modal-overlay") && !root.classList.contains("hidden")) out.push(root);
      for (const el of root.getElementsByClassName("modal-overlay")) if (!el.classList.contains("hidden")) out.push(el);
    }
    return out;
  }
  //: **Never over what you are working in** (INBOX 1463, the owner: "a non
  //: intrusive companion"). The focused control as a whole when it is small
  //: (a field, a button, a select: up to `NMB_FOCUS_AREA`), and in a page you
  //: write in, the line the caret is on with `NMB_CARET_PAD` either side: the
  //: editor itself is a control already, and when nothing clear is left (a
  //: page of text) the caret is the one place it may never be. Read live, two
  //: boxes, never kept: the caret moves with every key.
  const NMB_FOCUS_AREA = 120000;
  const NMB_CARET_PAD = 48;
  function nameMarkBuddyAttention() {
    const boxes = [];
    const el = document.activeElement;
    //: **Nor its own menu's focused row** (L-general-798, companionmenu "right-click mid-poof"): the menu escapes to
    //: `<body>`, out of `.pointer-menu-host`, so its focused row read as a control to keep clear of, the companion went
    //: click-through under the press that opened it, and the next right-click fell to the page behind.
    if (el && el !== document.body && !el.closest("#nm-buddy, .nm-viewer, .pointer-menu-host") && !nmb.menu?.contains(el)) {
      const box = nameMarkBuddyShown(el);
      if (box && box.width * box.height <= NMB_FOCUS_AREA) boxes.push(box);
    }
    const caret = nameMarkBuddyCaret();
    if (caret) boxes.push(caret);
    return boxes;
  }
  function nameMarkBuddyCaret() {
    const sel = window.getSelection?.();
    const node = sel?.rangeCount ? sel.focusNode : null;
    const host = (node?.nodeType === 1 ? node : node?.parentElement)?.closest("[contenteditable='true'], .cm-content");
    if (!host || host.closest("#nm-buddy")) return null;
    const range = document.createRange();
    range.setStart(node, Math.min(sel.focusOffset, node.nodeType === 3 ? node.length : node.childNodes.length));
    let box = range.getBoundingClientRect();
    //: An empty line has no box of its own: its block's first line stands in.
    if (!box.height) box = (node.nodeType === 1 ? node : node.parentElement).getBoundingClientRect();
    if (!box.height || box.bottom < 0 || box.top > innerHeight) return null;
    const bottom = Math.min(box.bottom, box.top + 32);
    return { left: box.left - NMB_CARET_PAD, right: box.right + NMB_CARET_PAD, top: box.top - 6, bottom: bottom + 6 };
  }

  //: **A window just shown holds its throws two frames** (INBOX 1634 d: `spotNow` 5582ms, 5400 of it layout,
  //: 8 s after the window came back from the tray). The first layout after a hidden web view is shown is the
  //: whole page's, and a throw's plan is the first to read. `cold` is up from the show until the second frame
  //: after it; a release in that time waits for it (`nameMarkBuddyAfterWarm`), a shake is not a throw.
  function nameMarkBuddyWarmUp() {
    nmb.cold = true;
    requestAnimationFrame(() => requestAnimationFrame(() => {
      nmb.cold = false;
      for (const run of nmb.warmQueue.splice(0)) run();
    }));
  }
  function nameMarkBuddyAfterWarm(run) {
    if (!nmb.cold) return false;
    nmb.warmQueue.push(run);
    return true;
  }
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) nameMarkBuddyWarmUp();
  });

  //: One landing's worth of choosing (`fn`) on one measure of the page: a
  //: throw's landing asked for the obstacles two to four times (the drop, the
  //: step along, the open-air search), 8 to 88ms at 1x CPU on Notes (throw5.js).
  //: `taken` (`nameMarkBuddyTakeSurfaces`): the measure made earlier, before the
  //: release's writes, answered from instead of read again.
  function nameMarkBuddyMeasureOnce(fn, taken) {
    const outer = nmb.obstaclesHeld;
    const boxes = nmb.place.boxes;
    nmb.obstaclesHeld = outer || taken?.held || { tab: null, boxes: null };
    if (taken && !boxes) nmb.place.boxes = taken.rects;
    try {
      return fn();
    } finally {
      nmb.obstaclesHeld = outer;
      nmb.place.boxes = boxes;
    }
  }

  //: **Every box a landing reads, taken in one pass before any write** (INBOX 1667, the owner's log,
  //: 2026-11-07, Windows: `spotNow` 5956ms, 5774 of it forced layout, on the Dashboard). The landing
  //: was worked out after the release had restyled the figure (`nameMarkBuddyPut`, the drag class), so
  //: its first rect read paid for a whole page layout, and the read of 142 controls' boxes and the
  //: bars' came after it. Taken here, in the release's read phase with the world, it reads a clean page
  //: (a landing's 142 rects are free once one layout is done) and the landing does no read at all.
  function nameMarkBuddyTakeSurfaces() {
    const held = { tab: null, boxes: null };
    const outer = nmb.obstaclesHeld;
    nmb.obstaclesHeld = held;
    try {
      nameMarkBuddyObstacles(nameMarkBuddyTab());
    } finally {
      nmb.obstaclesHeld = outer;
    }
    const rects = new Map();
    for (const id of ["top-bar", "phone-tab-dock", "status-bar"]) {
      const bar = document.getElementById(id);
      if (bar) rects.set(bar, bar.getBoundingClientRect());
    }
    return { held, rects };
  }

  //: **Out of the way of a popup** (INBOX 430, the owner: "move out of the
  //: way of popups (the notifications panel was blocked by it)"). Every
  //: surface that opens over the page and can land where it sits: the
  //: notifications panel, a menu, a select's list, a '?' popover. Its own
  //: menu is not one: that opens at it on purpose. The guided tour's ring
  //: and card are two more (INBOX 430, "Atlas spills out of its ring in the
  //: tour"): the ring is a hole in the tour's dim, and a companion perched by
  //: the control it rings showed through the hole and ran out under the dim
  //: (tourspill.js: 86 to 90px past the ring on Library's "Make something
  //: new" and the status bar's "Find").
  //: A dock's "more" menu is a `<details>`, not an `.action-menu`, so it was
  //: missed (the owner, 2026-10-11, over Notes' Reload / Manage tags menu:
  //: "the companion still covers some parts of the ui and doesnt move out of
  //: the way"); any open details menu and any shown menu or listbox counts.
  //: Found by id, class and tag (`nameMarkBuddyPopupEls`), not by one
  //: selector over the whole document: that query alone was 15 to 50ms at
  //: 4x CPU on the Library and the dashboard (parts3.js), on every check.
  function nameMarkBuddyPopups() {
    const boxes = [];
    for (const el of nameMarkBuddyPopupEls()) {
      if (el === nmb.menu || el.classList.contains("hidden") || el.closest("#nm-buddy, .nm-viewer")) continue;
      const box = nameMarkBuddyShown(el);
      if (box) boxes.push(box);
    }
    return boxes;
  }
  const NMB_POPUP_IDS = ["notif-panel", "tour-spot", "tour-card", "wb-format", "wb-sidebar-panel"];
  //: Every menu and list the app draws with a role of menu or listbox is one
  //: of these classes (roles.js: 136 under the first three, 18 under the rest);
  //: a new kind of menu adds its class here.
  const NMB_POPUP_CLASSES = ["action-menu", "select-menu", "help-popover", "space-menu", "wb-board-menu", "wb-shape-menu", "wb-lib-list", "nav-history-menu", "rich-picker-list", "doc-suggest-menu", "doc-complete-list"];
  function nameMarkBuddyPopupEls() {
    const out = NMB_POPUP_IDS.map((id) => document.getElementById(id)).filter(Boolean);
    for (const root of nmb.liveRoots()) {
      if (root.localName === "dialog" && root.open) out.push(root);
      else if (NMB_POPUP_CLASSES.some((name) => root.classList.contains(name))) out.push(root);
      for (const name of NMB_POPUP_CLASSES) out.push(...root.getElementsByClassName(name));
      for (const d of root.getElementsByTagName("details")) if (d.open && /menu/.test(d.className)) out.push(...[...d.children].filter((c) => c.tagName !== "SUMMARY"));
      for (const d of root.getElementsByTagName("dialog")) if (d.open) out.push(d);
    }
    return out;
  }
  //: Checked a moment after any press or key (the way a popup opens), from
  //: boxes only. Over one, it fades at once, so the popup is readable that
  //: frame, and then steps aside on the check it already has; once nothing
  //: is over it any more, it fades back.
  function nameMarkBuddyDodge() {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || nmb.visit || nameMarkBuddyBehindCover()) return;
    //: Not mid-flight or carried: the press that let it go is a click too,
    //: and its look (a layout read, 7 to 56ms) landed in the flight's frames
    //: (the owner's lag log, 2026-10-27). Looked at once it is down; and not under a board gesture (mapperf).
    if (nmb.flight || buddy.classList.contains("nm-buddy-dragging") || buddy.hasAttribute("data-board-moving")) {
      clearTimeout(nmbDodgeTimer);
      nmbDodgeTimer = setTimeout(nameMarkBuddyDodge, 400);
      return;
    }
    //: The drawn figure's box, not the face button's: the tail and the
    //: skirt hang below the button, and a tour ring under them was missed.
    const face = buddy.querySelector(".nm-figure") || buddy.querySelector(".nm-buddy-face") || buddy;
    const me = nameMarkBuddyDodge.box(face);
    const hit = [...nameMarkBuddyPopups(), ...nameMarkBuddyAttention()].find((b) => b.left < me.right && b.right > me.left && b.top < me.bottom && b.bottom > me.top);
    const over = !!hit;
    //: **It looks before it steps aside** (Brief 88, N8): the first look that finds a popup over it turns its eyes to
    //: the popup, a beat that costs no layout (the box is already read), and lets go when it has gone.
    if (over && !buddy.classList.contains("nmb-dodge")) nameMarkBuddyDodge.glance(hit);
    if (buddy.classList.contains("nmb-dodge") !== over) nameMarkBuddyDodge.ghost(buddy, over);
    buddy.classList.toggle("nmb-dodge", over);
    if (!over) return;
    if (!nmb.pinned) queueNameMarkBuddyCheck();
    //: Looked at again while it is faded, so it fades back as soon as it has
    //: stepped out from under (or the popup has gone), not at the next press.
    clearTimeout(nmbDodgeTimer);
    nmbDodgeTimer = setTimeout(nameMarkBuddyDodge, 500);
  }
  //: Faded to a ghost, it is not a place the keyboard may stop either: a face nobody can see took Tab and left focus on
  //: nothing (AI3). **Not `inert`** (L-general-1786): it is inherited, so each toggle restyled all 930 parts drawn inside
  //: the face (11 to 17ms at 1x, frames of 92ms at 4x on a tab switch). Its controls leave the tab order and the
  //: accessibility tree instead, and the CSS takes their pointer (`#nm-buddy.nmb-dodge`, characters-lazy.css).
  nameMarkBuddyDodge.ghost = function nameMarkBuddyDodgeGhost(buddy, over) {
    for (const el of buddy.querySelectorAll("button, a[href], input, select, textarea, [tabindex]")) {
      if (over) {
        if (!el.hasAttribute("data-nmb-tab")) el.setAttribute("data-nmb-tab", el.getAttribute("tabindex") ?? "");
        el.tabIndex = -1;
        el.setAttribute("aria-hidden", "true");
        if (el === document.activeElement) el.blur();
      } else if (el.hasAttribute("data-nmb-tab")) {
        const was = el.getAttribute("data-nmb-tab");
        if (was === "") el.removeAttribute("tabindex");
        else el.setAttribute("tabindex", was);
        el.removeAttribute("data-nmb-tab");
        el.removeAttribute("aria-hidden");
      }
    }
  };
  //: Its box from where it was put (the shape's union), as long as it stands or sits still: only a walk in
  //: flight (a running animation) has moved from `nmb.x, y`, and a settled page has the rect for the asking.
  nameMarkBuddyDodge.box = function nameMarkBuddyDodgeBox(face) {
    if (Number.isFinite(nmb.x) && Number.isFinite(nmb.y) && nmb.anim?.playState !== "running") {
      const shape = K.nameMarkBuddyShape(nmb.x, nmb.y, nmb.pose, nmb.legs);
      return { left: Math.min(...shape.map((b) => b.left)), right: Math.max(...shape.map((b) => b.right)), top: Math.min(...shape.map((b) => b.top)), bottom: Math.max(...shape.map((b) => b.bottom)) };
    }
    return face.getBoundingClientRect();
  };
  nameMarkBuddyDodge.glance = function nameMarkBuddyDodgeGlance(box) {
    if (nameMarkBuddyStill() || document.documentElement.dataset.motion === "reduced" || nameMarkBuddyAsleep(document.getElementById("nm-buddy"))) return;
    nameMarkBuddyAim([(box.left + box.right) / 2, (box.top + box.bottom) / 2]);
    clearTimeout(nmb.releaseTimer);
    nmb.releaseTimer = setTimeout(nameMarkBuddyRelease, 900);
  };
  let nmbDodgeTimer = 0;
  let nmbDodgeLate = 0;
  //: **A letter typed in a field does not look at the page** (audit 1101, row
  //: 23's CE3 leftover). The look walks every menu and dialog class in the
  //: document (`nameMarkBuddyPopupEls`: live collections that rescan the whole
  //: DOM after each edit, 19ms a look at 4x CPU in a 7,000-line file, twice per
  //: key burst). A plain character cannot open a menu (`/` and `@` can), and a
  //: list it does open (completions, suggestions) hangs from the caret's left
  //: edge, rightwards and down (or up where there is no room), so the look is
  //: made only when the companion is inside that area (the attention box's own
  //: 48px to the left, `NMB_TYPING_REACH` right, up and down) or is already
  //: faded. Its own box is its placed position, not a layout read: a caret box
  //: is the one read.
  const NMB_TYPING_REACH = 300;
  const NMB_TYPING_REACH_RIGHT = 440;
  function nameMarkBuddyTypingKey(e) {
    if (e.type !== "keyup" || e.ctrlKey || e.metaKey || e.altKey || !/^[^/@]$/.test(e.key || "")) return false;
    return !!e.target?.closest?.("input, textarea, [contenteditable='true'], .cm-content");
  }
  function nameMarkBuddyTypingFar() {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || buddy.classList.contains("nmb-dodge") || !Number.isFinite(nmb.x) || nmb.anim?.playState === "running") return false;
    const shape = K.nameMarkBuddyShape(nmb.x, nmb.y, nmb.pose, nmb.legs);
    return !nameMarkBuddyAttention().some((a) => shape.some((p) => p.left < a.right + NMB_TYPING_REACH_RIGHT && p.right > a.left && p.top < a.bottom + NMB_TYPING_REACH && p.bottom > a.top - NMB_TYPING_REACH));
  }
  function nameMarkBuddyDodgeTyping() {
    if (!nameMarkBuddyTypingFar()) nameMarkBuddyDodge();
  }
  for (const type of ["click", "keyup"]) {
    document.addEventListener(type, (e) => {
      if (!document.getElementById("nm-buddy")) return;
      clearTimeout(nmbDodgeTimer);
      clearTimeout(nmbDodgeLate);
      //: Looked after a frame has drawn what the press changed: the timer alone landed
      //: between the press's writes and the frame, and its boxes settled the layout
      //: (146 to 191ms at 4x, INBOX 1534).
      const look = nameMarkBuddyTypingKey(e) ? nameMarkBuddyDodgeTyping : nameMarkBuddyDodge;
      const afterPaint = () => nmb.afterCalm(look);
      nmbDodgeTimer = setTimeout(afterPaint, 80);
      //: And once the page has settled: a tour step that changes tab, or a
      //: panel that slides in, lands its box after the first look.
      nmbDodgeLate = setTimeout(afterPaint, 700);
    }, { passive: true, capture: true });
  }
  function nameMarkBuddyUnghost(buddy) { nameMarkBuddyDodge.ghost(buddy, false); }
  Object.assign(K, { NMB_COVERS_MAX_MS, nameMarkBuddyAfterWarm, nameMarkBuddyLedges, nameMarkBuddyMeasureOnce, nameMarkBuddyNear, nameMarkBuddyObstacles, nameMarkBuddyPerchShown, nameMarkBuddyShown, nameMarkBuddyTab, nameMarkBuddyUnghost });
  //: avatars-shape.js loads after this file and fills the rest of `nmb.measure`; whichever runs first makes it.
  (nmb.measure ||= {}).obstacles = nameMarkBuddyObstacles;
  Object.assign(window, { nameMarkBuddyLedges, nameMarkBuddyMeasureOnce, nameMarkBuddyTab, nameMarkBuddyTakeSurfaces });
})();
