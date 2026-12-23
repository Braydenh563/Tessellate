// page-aside.js: the side panel a wide window shows beside a page (L-general-5701): an answer's sources beside the chat,
// the day beside the Timeline, the connections and the open note beside the Notes list. One frame, one close, one way
// back and one grip for the three; what is in it is each page's own file (chat-aside.js, timeline-aside.js, notes-rail-spy.js).
// Lazy: it comes with those files' bundles, never at boot.

(() => {
  //: Narrower than this a page is as it was: at 1600 a 22rem panel leaves the chat its own 768px bubbles.
  const ASIDE_MIN_WIDTH = 1600;
  const ASIDE_W_MIN = 240;
  const ASIDE_STEP = 16;
  const wide = window.matchMedia(`(min-width: ${ASIDE_MIN_WIDTH}px)`);

  //: `room` is the widest the page beside it allows (it keeps its reading width).
  function asideClamp(width, room, most) {
    return Math.min(Math.max(Math.round(width), ASIDE_W_MIN), Math.max(ASIDE_W_MIN, Math.min(most, room)));
  }

  //: The next width for a key, null to reset, undefined for a key that is not ours. The grip is on the left edge.
  function asideKeyWidth(key, width) {
    if (key === "ArrowLeft") return width + ASIDE_STEP;
    if (key === "ArrowRight") return width - ASIDE_STEP;
    return key === "Home" ? null : undefined;
  }

  // **The width is the grid's `grid-auto-columns`** (the panel is its implicit third track, INBOX 1443); removed, the
  // stylesheet's clamp() is back. The grip is a sibling of the panel on its left edge (not inside it, which scrolls),
  // on a fine pointer at 600px or wider. Arrows move 16px (WCAG 2.5.7), Home or a double click resets.
  // Answers `{ handle, restore }`: `restore` puts the kept width back once, against the room there is when it is drawn.
  function resize(panel, { key, page, reading, most = 560, name }) {
    const grip = { handle: null, restore: null };
    if (!panel || !window.matchMedia("(pointer: fine) and (min-width: 600px)").matches) return grip;
    const layout = panel.parentElement;
    const handle = (grip.handle = document.createElement("div"));
    handle.className = "sidebar-resize notes-rail-resize";
    handle.setAttribute("role", "separator");
    handle.setAttribute("aria-orientation", "vertical");
    handle.setAttribute("tabindex", "0");
    handle.setAttribute("aria-label", `Resize ${name}: arrow keys, or drag`);
    handle.title = "Drag to resize; double-click to reset";
    //: `.sidebar-resize` gives the look; here it sits in column 3 as a grid item, on the panel's left edge.
    Object.assign(handle.style, { position: "static", gridArea: "1 / 3", justifySelf: "start", translate: "-50% 0" });
    handle.hidden = true; // shown with the panel
    panel.after(handle);
    const room = () => Math.floor(panel.getBoundingClientRect().width + (page()?.getBoundingClientRect().width || 0)) - reading - 2;
    //: The one separator recipe: min, max and the width as the panel resizes.
    trackSeparatorValue(handle, panel, ASIDE_W_MIN, most);
    const apply = (width) => {
      if (width == null) {
        layout.style.removeProperty("grid-auto-columns");
        try { prefs.remove(key); } catch { /* blocked storage */ }
        return;
      }
      const px = asideClamp(width, room(), most);
      layout.style.gridAutoColumns = `${px}px`;
      try { prefs.set(key, String(px)); } catch { /* this session only */ }
    };
    let saved = null;
    try { saved = Number(prefs.get(key, "")) || null; } catch { /* blocked */ }
    if (saved) {
      grip.restore = () => {
        grip.restore = null;
        layout.style.gridAutoColumns = `${asideClamp(saved, room(), most)}px`;
      };
    }
    handle.addEventListener("pointerdown", (event) => {
      event.preventDefault();
      const startX = event.clientX;
      const startW = panel.getBoundingClientRect().width;
      trackSeparatorValue.drag((e) => apply(startW + (startX - e.clientX)), null, event);
    });
    handle.addEventListener("keydown", (event) => {
      const next = asideKeyWidth(event.key, panel.getBoundingClientRect().width);
      if (next === undefined) return;
      event.preventDefault();
      apply(next);
    });
    handle.addEventListener("dblclick", () => apply(null));
    return grip;
  }

  //: The frame's own nodes, the Notes column's head and body classes.
  function frame(id, title, card) {
    const el = Object.assign(document.createElement("aside"), { id, className: card ? "card page-aside" : "page-aside", hidden: true });
    el.setAttribute("aria-labelledby", `${id}-title`);
    const head = Object.assign(document.createElement("h3"), { className: "panel-head notes-rail-head" });
    const name = Object.assign(document.createElement("span"), { className: "notes-rail-title", id: `${id}-title`, textContent: title });
    const close = Object.assign(document.createElement("button"), { type: "button", className: "ghost small icon-only page-aside-close", title: "Hide this panel" });
    setLabel(close, "ph:x");
    close.setAttribute("aria-label", "Hide this panel");
    const count = Object.assign(document.createElement("span"), { className: "chip chip-quiet", hidden: true });
    const actions = Object.assign(document.createElement("span"), { className: "row notes-rail-actions" });
    actions.append(close);
    head.append(name, count, actions);
    const subject = Object.assign(document.createElement("p"), { className: "notes-rail-subject", hidden: true });
    const body = Object.assign(document.createElement("div"), { className: "notes-rail-body page-aside-body" });
    el.append(head, subject, body);
    return { el, name, count, close, subject, body };
  }

  // A page's panel. `host` is the grid it is the third column of, `key` keeps the choice to close it, `back` puts the
  // keyboard where it came from, `said` tells where the way back is, `sync` draws the page's answer to "is there
  // anything to show" (`card`: a card like the ones beside it, else a part of theirs): it calls `show(false)` when there is not, so there is never an empty panel.
  function pageAside({ host, id, title, card, key, back, said, sync, ...grip }) {
    const parts = frame(id, title, card);
    host.append(parts.el);
    const { handle, restore } = resize(parts.el, { ...grip, key: `${key}-width`, name: "the side panel" });
    let first = restore;
    const aside = {
      ...parts,
      wanted: () => wide.matches && prefs.get(key, "on") !== "off",
      get on() { return !parts.el.hidden; },
      show(on) {
        if (parts.el.hidden === !on) return false;
        parts.el.hidden = !on;
        host.classList.toggle("has-aside", on);
        if (handle) handle.hidden = !on;
        if (on) first = first?.() ?? null;
        return true;
      },
      //: The way back and the X: the choice is kept, and the page draws itself again.
      turn(on = prefs.get(key, "on") === "off") {
        try { prefs.set(key, on ? "on" : "off"); } catch { /* this visit only */ }
        const held = parts.el.contains(document.activeElement);
        if (!on && held) back();
        sync();
        if (!on) toast(said);
      },
    };
    parts.close.addEventListener("click", () => aside.turn(false));
    parts.el.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      back();
    });
    wide.addEventListener("change", sync);
    //: **The page comes first**: a hidden tab's panel rests, so the switch back draws the page and the panel's head, and what
    //: is in it a frame later (its size and scroll are kept: `contain-intrinsic-size`).
    new ResizeObserver(([{ contentRect }]) => {
      if (contentRect.width) afterFrames(() => parts.body.classList.remove("is-resting"), 2);
      else parts.body.classList.add("is-resting");
    }).observe(parts.el);
    return aside;
  }
  //: A menu row that says whether the panel is on, the Notes column's own wording; none on a window it cannot show on.
  pageAside.toggle = (row, key, words) => {
    if (!row) return;
    const on = prefs.get(key, "on") !== "off";
    row.classList.toggle("hidden", !wide.matches);
    setLabel(row, `${on ? "ph:check-square" : "ph:square"} ${words}`);
    const tick = /^menuitem/.test(row.getAttribute("role") || "");
    if (tick) row.setAttribute("role", "menuitemcheckbox");
    row.setAttribute(tick ? "aria-checked" : "aria-pressed", String(on));
  };
  Object.assign(pageAside, { resize, wide });
  Object.assign(window, { pageAside });
})();
