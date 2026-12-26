(() => {
  // menus-help.js: the one help popover every "?" in the app opens: its placement, the open set, and the one
  // capture listener. Split out of menus.js (LEDGER L624, the 800-line bar); loads right after it at boot.
  //: menus.js's own exit wait, reached on a name it already shares.
  const { afterExit: afterMenuExit } = closeActionMenus;
  // **One help popover, for every "?" in the app.** Reported directly, with a
  // screenshot of Settings' own Search-relevance hint: "the search relevance
  // '?' popup tooltip is completely different from all other tooltips like it,
  // same with the 'keep the ai on this machine' tooltip… all the ui and ux
  // needs to be consistent in how it looks, how it functions, and where it is
  // placed."
  //
  // It genuinely was three different things wearing the same "?" icon:
  //   1. `.graph-help-panel`, a floating glass card (Graph, Timeline, three
  //      Library sub-tabs).
  //   2. the same class inside `.settings-section`, where a CSS override made
  //      it `position: static`, so it was not a popover at all, it was a
  //      bordered paragraph that shoved the rest of the form down the page.
  //      That is the "just text in a box" in the screenshot.
  //   3. `.setting-hint`, Settings' own long hints, which expanded inline
  //      with no surface, border or shadow whatsoever.
  //
  // This makes all three the same control: a real popover, lifted to <body> so
  // no card's `overflow` or `backdrop-filter` can clip it (the same escape
  // `wireEscapedActionMenu` above makes, for the same reason), anchored under
  // its own trigger with a caret pointing back at it, and closed the three
  // ways every other popover here closes.
  function placeHelpPopover(panel, trigger, retry = true) {
    //: A trigger re-rendered away (a card redrawn while its popover was open) has no
    //: place to point at: the popover closes rather than land in the window's corner.
    if (!trigger.isConnected) return [...openHelpPopovers].find((o) => o.panel === panel)?.close();
    //: The month is taller than the room beside its field on a phone: its stylesheet stands it at the bottom edge.
    if (panel.classList.contains("date-pop") && window.innerWidth < 600) return void Object.assign(panel.style, { top: "", left: "", maxHeight: "", visibility: "" });
    const margin = 8;
    const anchor = trigger.getBoundingClientRect();
    //: **The other half of the flicker, which this function did not have.**
    //: Reported again after the dropdowns were fixed: "the flickering popup
    //: panels and dropdown panels are still happening", "still happen on some
    //: tooltips". `wireEscapedActionMenu`'s `place` already refuses an
    //: all-zero anchor rect (what a trigger inside a `display: none` or
    //: not-yet-laid-out ancestor reports, which collapses every sum below to
    //: the margin and puts the panel in the top corner); this one measured
    //: the same way and trusted it. Same guard, same shape: one retry on the
    //: next frame, held invisible rather than painted in the corner while it
    //: waits, and out of retries it places as best it can rather than
    //: flashing. A "?" whose trigger is genuinely at the origin also has zero
    //: width and height, so the three-way test cannot mistake a real corner
    //: trigger for an unmeasured one.
    if (!anchor.width && !anchor.height && !anchor.top) {
      if (retry) {
        panel.style.visibility = "hidden";
        requestAnimationFrame(() => placeHelpPopover(panel, trigger, false));
        return;
      }
    }
    // Measured while invisible: the panel is shown at 0,0 for the measure
    // and only then moved, which painted one frame in the top-left corner
    // (reported: "they flicker somewhere else on the screen for a split
    // second"). visibility keeps layout and geometry, so the measure is the
    // same, and nothing paints until the position is set.
    panel.style.visibility = "hidden";
    panel.style.left = "0px";
    panel.style.top = "0px";
    //: Layout size, not the scaled rect of the open grow (L-ui-modernisation-1362).
    const bw = panel.offsetWidth, bh = panel.offsetHeight;
    //: Every read in one place, before the writes below (L-general-501: `scrollHeight` after the
    //: left/top/maxHeight writes laid the tray out a second time, 174 ms forced at 4x). The panel's
    //: border is box minus client, so a capped height's client height is worked out, not re-read.
    const content = panel.scrollHeight;
    const frame = bh - panel.clientHeight;
    // Centred on the trigger, then pulled inside the window, a "?" sitting in
    // a right-hand control cluster would otherwise open half off-screen.
    //: **Clamped to the surface the trigger lives on, not to the window.**
    //: Reported with a screenshot of the search-relevance help hanging off the
    //: right edge of the Settings dialog and over the page behind it: a modal is
    //: narrower than the viewport, so "inside the window" let the popover leave
    //: the thing it belongs to while still being technically on screen. The
    //: window is the fallback for a "?" that is not inside a dialog at all.
    const surface = trigger.closest(".modal-card, .card");
    const bounds = surface?.getBoundingClientRect();
    const minLeft = bounds ? Math.max(margin, bounds.left + margin) : margin;
    const maxLeft = bounds
      ? Math.min(window.innerWidth - margin - bw, bounds.right - margin - bw)
      : window.innerWidth - margin - bw;
    let left = anchor.left + anchor.width / 2 - bw / 2;
    left = Math.min(Math.max(left, minLeft), Math.max(minLeft, maxLeft));
    //: **The window is the hard bound, the surface is the preference** (INBOX
    //: 206, measured at 390x844: the capture popover sat at x=73 with a 358px
    //: body and ran 41px past the right edge of the screen). When the surface
    //: is narrower than the popover plus its margins, which is every card on a
    //: phone, `maxLeft` falls below `minLeft` and the clamp above resolves to
    //: `minLeft`, the card's own left edge, with nothing left to stop the
    //: right-hand side leaving the window. Clamping to the viewport last cannot
    //: make the surface fit worse: it only ever pulls the panel back towards
    //: the middle of the screen.
    left = Math.min(Math.max(left, margin), Math.max(margin, window.innerWidth - margin - bw));
    //: **Never over its own '?'** (INBOX 718: "this popup covers the ? button").
    //: Below the trigger when the whole panel fits there, above when it fits
    //: there, else on the side with more room with its height capped to that
    //: room and scrolling inside (`menuSidePlan`, the menus' rule). The old last
    //: resort, pinning a too-tall panel to the window's bottom edge, slid it up
    //: over the trigger whenever the trigger sat in the lower half.
    const plan = menuSidePlan(bh, anchor, 10, margin);
    const above = plan.up;
    let height = bh;
    if (plan.cap !== null) {
      panel.style.maxHeight = `${plan.cap}px`;
      height = Math.min(bh, plan.cap);
    }
    const top = above ? anchor.top - 10 - height : anchor.bottom + 10;
    panel.style.left = `${Math.round(left)}px`;
    panel.style.top = `${Math.round(top)}px`;
    panel.style.visibility = "";
    panel.classList.toggle("help-popover-above", above);
    //: The caret under a popover that opens upwards stuck out of its scroll box and
    //: gave a short one an 8px scrollbar (the empty tray); one that fits shows it whole.
    panel.style.overflow = above && content <= height - frame + 12 ? "visible" : "";
    // The caret is positioned against the panel, but it has to point at the
    // trigger: which is only the panel's own centre when nothing clamped it.
    const caretX = Math.min(Math.max(anchor.left + anchor.width / 2 - left, 14), Math.max(bw - 14, 14));
    panel.style.setProperty("--help-caret-x", `${Math.round(caretX)}px`);
  }

  //: Every open popover this session, so a second one closes the first and
  //: nothing is left stranded at <body> after a tab switch.
  const openHelpPopovers = new Set();

  function closeHelpPopovers() {
    for (const entry of [...openHelpPopovers]) entry.close();
  }

  //: **One set of page listeners for every popover, here, not four per
  //: wiring.** They used to be added inside `wireHelpPopover`, so each of the
  //: fifty-odd '?'s on the page put its own four on document and window, and a
  //: '?' built after boot (the chat welcome's, rebuilt on every new chat) added
  //: four more each time, each closure holding the welcome it was built for:
  //: listenerrounds.js measured +27 listeners a rebuild, for the life of the
  //: page. These read the open set instead, so wiring a popover costs the two
  //: listeners on its own elements, collected with them.
  document.addEventListener("click", (event) => {
    if (dragFlag.active() || dragFlag.travelled(event)) return;
    for (const entry of [...openHelpPopovers]) {
      if (entry.panel.contains(event.target) || entry.trigger.contains(event.target)) continue;
      entry.close();
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !openHelpPopovers.size) return;
    //: Marked so a handler further down this same press can tell it was spent
    //: closing a popover (the Graph's full-screen exit: one Escape closes the
    //: '?' and the map stays full screen, as the hand-wired Graph help did).
    event.helpPopoverSpent = true;
    //: A "?" open inside a modal takes this Escape for itself: without the
    //: default, the press also asked the dialog to close, and the Quick note
    //: went with its help (INBOX 667). The next Escape closes the dialog.
    if ([...openHelpPopovers].some((entry) => entry.panel.closest("dialog[open]"))) event.preventDefault();
    //: **This press is the popover's alone, in every dialog** (dashcls-1031:
    //: Escape in Settings' '?' closed the whole Settings). The overlays close on
    //: their own document listeners, loaded after this one, and only some read
    //: `helpPopoverSpent`; stopping the press here is the one place that covers
    //: them all. Focus goes back to the '?' so the next Escape has a home.
    event.stopImmediatePropagation();
    const opener = [...openHelpPopovers].pop()?.trigger;
    closeHelpPopovers();
    if (opener?.isConnected) opener.focus({ preventScroll: true });
  });
  onViewportResize({
    write: () => {
      for (const entry of openHelpPopovers) placeHelpPopover(entry.panel, entry.trigger);
    },
  });
  //: "Other browsers" opened inside a popover that fitted (so its overflow was let show): the new lines ran 455px
  //: out of its box at 200% text. It is placed again for its new height, at the scroll it had. `toggle` does not bubble.
  document.addEventListener("toggle", (event) => {
    for (const entry of openHelpPopovers) {
      if (!entry.panel.contains(event.target)) continue;
      const at = entry.panel.scrollTop;
      Object.assign(entry.panel.style, { maxHeight: "", overflow: "" });
      placeHelpPopover(entry.panel, entry.trigger);
      entry.panel.scrollTop = at;
    }
  }, true);
  // A popover is anchored to a rect that scrolls away underneath it; every
  // other floating thing in this app closes rather than chasing it.
  //
  // But the popover's own body scrolls too (INBOX 430: a two-finger touchpad
  // scroll doesn't scroll the popover): it is `overflow-y: auto`, and a
  // `scroll` event fired on it still ran this capturing listener, closing
  // every open popover, because capture reaches every ancestor on the way
  // down to the target regardless of whether the event itself bubbles. With
  // no guard, the first frame of a two-finger scroll on the popover's own
  // text closed it instead of scrolling it, so the gesture looked dead rather
  // than merely closing the thing it was scrolling. `event.target` is the
  // element that actually scrolled; only close a popover for the page moving
  // under its anchor, never for the popover scrolling itself.
  window.addEventListener("scroll", (event) => {
    if (dragFlag.active() || dragFlag.pressing()) return;
    for (const entry of [...openHelpPopovers]) {
      if (entry.panel.contains(event.target)) continue;
      entry.close();
    }
  }, true);

  //: **The help card** (docs/DESIGN.md, "Words"; owner, 2026-12-22: the "?"s were "walls of text"). A '?' says what the thing
  //: is for in one sentence, then at most four short rows, then one link into the Guide, which holds the rest. The key caps
  //: are read from the shortcut table at each open, and an unbound key's cap is hidden (`paintKeys`).
  //: A card in the page every start parses waits in a `<template>` (tests/test_boot_diet3.py), stamped here.
  function dressHelpCard(panel) {
    const kept = panel.querySelector("template");
    if (kept) kept.replaceWith(kept.content);
    paintKeys(panel);
    const { guide } = panel.dataset;
    if (!guide || panel.querySelector(".help-more")) return;
    const more = document.createElement("button");
    more.type = "button";
    more.className = "linklike help-more";
    more.textContent = "More in the manual";
    more.addEventListener("click", async () => {
      closeHelpPopovers();
      if (await lazyScript("/js/manual.js")) openManual(...guide.split("#"));
    });
    panel.append(more);
  }

  //: The same card for a '?' built in JS: `rows` is [lead, text, action whose key it shows]. `guide` is "topic#Heading".
  function helpCard(id, label, sentence, rows = [], guide = "") {
    const make = (tag, text = "") => Object.assign(document.createElement(tag), { textContent: text });
    const card = Object.assign(make("div"), { id, className: "help-body hidden" });
    card.setAttribute("role", "dialog");
    card.setAttribute("aria-label", label);
    card.dataset.guide = guide;
    card.append(make("p", sentence));
    const list = make("ul");
    for (const [lead, text, key] of rows) {
      const row = make("li");
      row.append(make("b", lead), ` ${text} `);
      if (key) row.appendChild(make("kbd")).dataset.keys = key;
      list.append(row);
    }
    if (rows.length) card.append(list);
    return card;
  }

  //: The panel sits at the end of <body>, so Tab past its end left the page with the card still open: it closes
  //: instead, and Tab carries on from its '?' (Shift+Tab stops on the '?').
  function leaveByTab(event, entry) {
    if (event.key !== "Tab" || event.defaultPrevented) return;
    const { panel } = entry;
    const stops = [...panel.querySelectorAll("a[href], button, input, select, textarea, summary, [tabindex]")].filter(
      (node) => node.tabIndex >= 0 && !node.disabled && node.checkVisibility({ visibilityProperty: true }),
    );
    const at = document.activeElement;
    if (event.shiftKey ? at !== panel && at !== stops[0] : at !== (stops.at(-1) || panel)) return;
    if (event.shiftKey) event.preventDefault();
    entry.close();
  }

  function wireHelpPopover(trigger, panel) {
    if (!trigger || !panel || panel.dataset.helpPopover) return;
    panel.dataset.helpPopover = "1";
    let homeParent = null;
    let homeNext = null;
    const entry = {
      panel,
      trigger,
      close() {
        if (!openHelpPopovers.has(entry)) return;
        openHelpPopovers.delete(entry);
        //: Focus that went into the panel on open goes back to its '?' (not when a press elsewhere already moved it).
        const focusInside = panel.contains(document.activeElement);
        panel.classList.add("hidden");
        if (focusInside) trigger.focus({ preventScroll: true });
        trigger.setAttribute("aria-expanded", "false");
        //: For a trigger that stands in for something else while its panel is open (a quick-add chip's picker).
        trigger.dispatchEvent(new Event("help:close", { bubbles: true }));
        //: **After the exit, not now** (motion-1005: "Help popovers close at
        //: once"): moving the node home cancelled its fade, so the placement
        //: and the move wait for `.help-popover.hidden`'s transition, as an
        //: escaped menu does (`afterMenuExit`). Skipped when it opened again.
        afterMenuExit(panel, () => {
          if (openHelpPopovers.has(entry)) return;
          panel.classList.remove("help-popover", "help-popover-above");
          panel.style.left = "";
          panel.style.top = "";
          panel.style.maxHeight = "";
          //: Cleared with the rest of the inline placement: an element left
          //: `visibility: hidden` in its home tree is an element some other
          //: feature will one day show and find invisible.
          panel.style.visibility = "";
          if (homeParent && panel.parentElement !== homeParent) homeParent.insertBefore(panel, homeNext && homeNext.parentNode === homeParent ? homeNext : null);
        });
      },
    };
    const open = () => {
      closeHelpPopovers();
      //: Still leaving from the last close: its home is the one already known.
      clearTimeout(panel._exitTimer);
      //: The '?' stops its click (below), so the page's outside-click close
      //: never reaches an open menu: they stacked (INBOX 796, app-wide as
      //: ledger 936). Opening one shuts the others.
      if (!trigger.closest(".action-menu")) closeActionMenus();
      const home = trigger.closest(".doc-dock-menu-list")?._escapedHome?.parent;
      for (const menu of document.querySelectorAll("details.dock-menu[open]")) if (menu !== home && !menu.contains(trigger)) menu.open = false;
      if (!panel.classList.contains("help-popover")) {
        homeParent = panel.parentElement;
        homeNext = panel.nextSibling;
      }
      //: **Into the open modal, not `<body>`, when the "?" is inside one**
      //: (INBOX 667: the Quick note's "?" showed nothing). A `showModal()`
      //: dialog is in the top layer, above the whole document whatever the
      //: z-index, and makes everything outside it inert, so a panel moved to
      //: `<body>` opened underneath it and could not be reached. The same
      //: escape `wireEscapedActionMenu` uses for its menus.
      (trigger.closest("dialog[open]") || document.body).appendChild(panel);
      //: **Hidden before it is shown, revealed only by the placement**
      //: (INBOX 206: "popups still flicker for a split second at the top left
      //: and then appear in the right place"). Removing `hidden` first and
      //: placing afterwards is safe only while nothing between the two can
      //: yield to the compositor, which is true of this function today and is
      //: not a property anyone editing it can see. Setting `visibility` here
      //: makes the invariant local: the panel is laid out, so it can be
      //: measured, and the only line that can make it visible is the one in
      //: `placeHelpPopover` that runs after `left`/`top` are written.
      panel.style.visibility = "hidden";
      panel.classList.remove("hidden");
      // `.setting-hint`'s own collapsed state is a max-height animation, not a
      // `hidden` class: an inline hint has to be un-collapsed as well, or the
      // popover opens at zero height.
      panel.classList.remove("is-collapsed");
      panel.classList.add("help-popover");
      trigger.setAttribute("aria-expanded", "true");
      openHelpPopovers.add(entry);
      //: A panel that fills itself when it opens (date-field.js): the shared capture listener below stops the press before
      //: any listener on the trigger runs, so a trigger's own click handler never sees it (INBOX 1742: empty date pickers).
      panel._beforeOpen?.();
      dressHelpCard(panel);
      //: The panel's own stop is added at its first open: a '?' never opened (most of Settings' hundred) costs no listener.
      if (!panel._helpStop) {
        panel._helpStop = true;
        panel.addEventListener("click", (event) => event.stopPropagation());
        panel.addEventListener("keydown", (event) => leaveByTab(event, entry));
      }
      placeHelpPopover(panel, trigger);
      //: After it is placed: a panel that fills or focuses into itself once open (lan-watch.js, obj-tray.js).
      panel._afterOpen?.();
      //: A keyboard or screen-reader user hears the text: focus moves into the panel (named for its '?'), unless the panel
      //: already took it to a field of its own. A pointer press sees no ring (script focus is not :focus-visible).
      if (!panel.contains(document.activeElement)) {
        if (!panel.hasAttribute("aria-label") && !panel.hasAttribute("aria-labelledby")) {
          panel.setAttribute("aria-label", trigger.getAttribute("aria-label") || trigger.title || "Help");
        }
        panel.tabIndex = -1;
        panel.focus({ preventScroll: true });
      }
    };
    entry.toggle = () => {
      if (openHelpPopovers.has(entry)) entry.close();
      else open();
    };
    wireHelpPopover.triggers.set(trigger, entry);
  }
  wireHelpPopover.triggers = new WeakMap();
  window.wireHelpPopover = wireHelpPopover;

  //: **One capture listener for every '?'** (perf audit 1108 P4: Settings' first open added 922 listeners, 202 of them
  //: these). The trigger's press is read here, before anything under it: the same stop as the per-trigger listener had,
  //: since these triggers live inside <label>s often enough that a bare click would toggle the setting they explain.
  document.addEventListener("click", (event) => {
    for (let el = event.target; el && el !== document; el = el.parentElement) {
      const entry = wireHelpPopover.triggers.get(el);
      if (!entry) continue;
      event.preventDefault();
      event.stopPropagation();
      //: `_instead`: a trigger that opens something else this time (a sheet when the status bar is off screen) says so
      //: here; a capture listener on the trigger itself never runs, this one stops the press first (INBOX 1742).
      if (!entry.panel._instead?.()) entry.toggle();
      return;
    }
  }, true);
  Object.assign(window, { closeHelpPopovers, helpCard, openHelpPopovers, placeHelpPopover, wireHelpPopover });
})();
