// phone-dock-folding.js: the dock arrange zone folding into its overflow menu, out of phone-shell.js (L-world-class-914 size cap).
// Classic script, loaded right before phone-shell.js, so top-level order is unchanged.

// --- the dock's arrange zone folds into its own overflow menu ------------------
// UI_MODERNISATION_PLAN.md Phase 9, bands 2 and 3.
//
// Measured with `scratchpad/ui-sweeps/` at four widths, before this existed:
// the Notes and Graph docks are 36px at 1440 and **80px at 1024 and 820** and
// 172px at 390. They wrap. That is the whole of the owner's complaint about
// this app having no responsive design: nothing was designed for a tablet,
// the row simply ran out of width and folded onto a second and a fourth line
// until the chrome ate the page.
//
// The grammar Phase 8 settled already says what to drop first. Identity,
// search and the one primary action are what a narrow surface must keep;
// order and view are settings you change occasionally, and the dock already
// owns a place for a control used occasionally, its `...` menu. So when the
// row runs out of width the `.dock-arrange` zone moves into that menu, and
// when there is room again it moves back out (`fitDock`, INBOX 1520).
//
// **Moved, not cloned, and never hidden.** Two rules this phase is explicitly
// held to, and both have bitten this codebase before. Cloning a control
// leaves two elements with the same id and one of them wired to nothing
// (`initNotesFiltersSheet` carries the same note). And `display: none` on a
// sort select is a control that no longer exists on a tablet, which is not a
// responsive design, it is a smaller app. Moving the same nodes keeps every
// listener, every id and every enhanced `<select>` shell intact, and the
// controls stay one tap away behind a button that is always in the row.

(() => {
  // Where the zone came back to. A comment node would be tidier, but a marker
  // element can be found again after any re-render of the dock around it.
  function dockArrangeSlot(dock) {
    let slot = dock.querySelector(":scope > .dock-arrange-slot");
    if (!slot) {
      slot = document.createElement("span");
      slot.className = "dock-arrange-slot";
      slot.hidden = true;
    }
    return slot;
  }

  // The zone label, created once per menu and removed when the zone leaves.
  function dockArrangeLabel(menu) {
    let label = menu.querySelector(":scope > .dock-arrange-label");
    if (!label) {
      label = document.createElement("span");
      label.className = "muted dock-menu-label dock-arrange-label";
      label.textContent = "Sort and view";
      menu.prepend(label);
    }
    return label;
  }

  // The whole `.dock-arrange` element, in and out of a menu that sits outside it.
  function foldZoneIntoMenu(dock, menu, fold) {
    const inRow = dock.querySelector(":scope > .dock-arrange");
    const inMenu = menu.querySelector(":scope > .dock-arrange");
    //: `data-fold-word`: a zone that sorts nothing says what it holds (Ask's model).
    const own = (inRow || inMenu)?.dataset.foldWord;
    nameFoldedButton(menu, fold && !own && Boolean(inRow || inMenu));
    if (fold && inRow) {
      inRow.replaceWith(dockArrangeSlot(dock));
      inRow.classList.add("dock-arrange-folded");
      const label = dockArrangeLabel(menu);
      //: Only what is in it: a dock whose zone is a view switch alone sorts nothing.
      label.textContent = own || (inRow.querySelector("select") ? "Sort and view" : "View");
      label.after(inRow);
    } else if (!fold && inMenu) {
      inMenu.classList.remove("dock-arrange-folded");
      const slot = dock.querySelector(":scope > .dock-arrange-slot");
      if (slot) slot.replaceWith(inMenu);
      else dock.querySelector(":scope > .dock-find")?.after(inMenu);
      menu.querySelector(":scope > .dock-arrange-label")?.remove();
    }
  }

  //: The `...` that holds the sort says so: "Sort and view" in its tooltip and
  //: name while the zone is inside, "More" again when it is back (blind test
  //: 2026-10-31: a button with no label that held the only way to reorder).
  function nameFoldedButton(menu, folded) {
    const button = menu.closest(".dock-menu")?.querySelector(":scope > summary");
    if (!button) return;
    button.dataset.moreName ||= button.getAttribute("title") || "More";
    const name = folded ? "Sort and view" : button.dataset.moreName;
    button.setAttribute("title", name);
    button.setAttribute("aria-label", name);
  }

  // The arrange zone's other children, in and out of a menu that is one of them.
  // `data-folded-from` records where each came back to, because unlike the zone
  // above these are several elements and they must return in order.
  function foldSiblingsIntoMenu(dock, menu, fold) {
    const zone = dock.querySelector(":scope > .dock-arrange");
    if (!zone) return;
    const holder = menu.closest(".dock-menu");
    if (fold) {
      const moving = [...zone.children].filter(
        (child) => child !== holder && !child.dataset.dockKeep && !child.classList.contains("dock-native-hidden")
      );
      if (!moving.length) return;
      const label = dockArrangeLabel(menu);
      let after = label;
      for (const child of moving) {
        child.dataset.foldedFrom = dock.dataset.dockName;
        child.classList.add("dock-folded-control");
        after.after(child);
        after = child;
      }
    } else {
      const returning = [...menu.querySelectorAll(":scope > [data-folded-from]")];
      for (const child of returning) {
        delete child.dataset.foldedFrom;
        child.classList.remove("dock-folded-control");
        zone.prepend(child);
      }
      if (returning.length) menu.querySelector(":scope > .dock-arrange-label")?.remove();
    }
  }

  //: **A dock folds by width, never by count** (INBOX 1520, the owner: N27, OPEN
  //: row 568): Sort, Cards or Rows and Select stay in the row whenever they
  //: fit, and items go into the ⋯ only when the row runs out of room. The old
  //: rule folded a dock past seven items at every width, so at 1440 the controls
  //: used most sat two clicks away in a row with space to spare. `fitDock` asks
  //: the layout: with everything shown, is the row tight (`dockTight`)? If not, the
  //: arrange zone folds; if they still do not, the secondary actions fold too.
  const dockShown = (el) => !el.hidden && !el.matches(".hidden, .dock-native-hidden, .visually-hidden, .dock-arrange-slot, .dock-action-slot")
    && getComputedStyle(el).display !== "none";

  //: Whether the row has run out of room: a zone wrapped onto a second row, a
  //: zone squeezed until its own words wrap (over 8px taller than the lowest zone) or
  //: overflow (`scrollWidth`), or the row itself overflows. Zones shrink
  //: (`min-width: 0`), so "the zones share one row" alone passes a cramped bar.
  function dockTight(dock) {
    const zones = [...dock.children].filter(dockShown);
    if (zones.length < 2) return false;
    //: A zone with nothing showing (Contacts' actions with no contacts) is 0px tall, not the lowest zone.
    const boxes = zones.map((el) => el.getBoundingClientRect()).filter((b) => b.height);
    const firstRowBottom = Math.min(...boxes.map((b) => b.bottom));
    const lowest = Math.min(...boxes.map((b) => b.height));
    return boxes.some((b) => b.top >= firstRowBottom - 1 || b.height > lowest + 8)
      || zones.some((el) => el.scrollWidth > el.clientWidth + 1)
      || dock.scrollWidth > dock.clientWidth + 1;
  }

  function foldDockArrange(dock, fold) {
    //: A dock whose `...` is only ever the fold's destination (`data-dock-more` names
    //: it) gets the menu when the dock first folds, not in the page (the boot element
    //: cap; the comments section's shell is the pattern). It sits before the dock's
    //: last action, the filled one. Inline: a named function is a global.
    const moreId = dock.dataset.dockMore;
    const actions = dock.querySelector(":scope > .dock-actions");
    if (fold && moreId && actions && !document.getElementById(moreId)) {
      const more = document.createElement("details");
      more.className = "doc-dock-menu dock-menu dock-more";
      more.id = moreId;
      const summary = document.createElement("summary");
      summary.className = "ghost small icon-only doc-dock-menu-btn";
      summary.title = "More";
      summary.setAttribute("aria-label", "More");
      const glyph = document.createElement("i");
      glyph.className = "ph ph-dots-three";
      glyph.setAttribute("aria-hidden", "true");
      summary.append(glyph);
      const list = document.createElement("div");
      list.className = "doc-dock-menu-list dock-menu-list";
      more.append(summary, list);
      actions.insertBefore(more, actions.lastElementChild); //: an empty actions zone takes it too
    }
    const menu = dock.querySelector(":scope > .dock-actions > .dock-more > .dock-menu-list");
    if (menu) {
      //: A zone that is one of the bar's main jobs stays in it at every width (the Graph's Layout).
      foldZoneIntoMenu(dock, menu, fold && !dock.querySelector(":scope > .dock-arrange[data-keep-narrow]"));
      return;
    }
    // A dock whose only overflow menu lives *inside* the arrange zone cannot
    // fold the zone into it, because the zone contains the destination. The
    // Timeline is the one: Phase 8 gave it an `Options` menu in the arrange
    // group and no `...` in the actions group. Folding its siblings into that
    // menu is the same move by the same rule, and it leaves the row at
    // identity + Options + Today + help.
    const inner = dock.querySelector(":scope > .dock-arrange .dock-menu > .dock-menu-list");
    if (inner) foldSiblingsIntoMenu(dock, inner, fold);
  }


  //: **The second fold: a dock's secondary actions, at a phone's width.**
  //: The Boards & maps dock was four rows and 198px at 390, where every other
  //: Library dock is two rows and 114px (pass2.md, Remaining 1). Its title and
  //: its actions need about 480px of a 309px row: New board, New mind map,
  //: refresh, help and the ⋯. The arrange fold above has already emptied the
  //: arrange zone into the ⋯, so what is left is actions, and the grammar says
  //: which of them a narrow row keeps: the one primary, help, and the ⋯ that
  //: holds everything else.
  //:
  //: An action marked `data-fold-narrow` moves into its dock's ⋯ below 600px
  //: and back out above it, by the rule the arrange fold is held to: moved, not
  //: cloned, and never hidden, so it keeps its id, its handler and its title.
  //: In the menu it is a menu row (`.doc-dock-menu-item`), and an icon-only
  //: control gets its accessible name written beside its icon, since a row of
  //: bare icons in a list is a row of guesses.
  //: In the menu's classes, or its row's own again. `hidden` is the page's to say, whichever it wears: kept with the
  //: rest, "Clear done" came back to a wide bar with nothing done, and pushed Open, All and Done into the ⋯.
  function dressAction(control, menuClass) {
    const hidden = control.classList.contains("hidden");
    [control.className, control.dataset.rowClass] = [menuClass || control.dataset.rowClass, control.className];
    control.classList.toggle("hidden", hidden);
  }

  function foldDockActions(dock, fold) {
    const menu = dock.querySelector(":scope > .dock-actions > .dock-more > .dock-menu-list");
    if (!menu) return;
    if (fold) {
      const moving = [...dock.querySelectorAll(":scope > :is(.dock-actions, .dock-identity) > [data-fold-narrow]")];
      let after = null;
      for (const control of moving) {
        const slot = document.createElement("span");
        slot.className = "dock-action-slot";
        slot.hidden = true;
        slot.dataset.for = control.id;
        control.replaceWith(slot);
        dressAction(control, "doc-dock-menu-item dock-folded-action");
        //: A worded control (Select) shows its own short word in the menu, not
        //: its title as a second one: the title ran 437px wide on a phone and
        //: pushed the menu off the window (audit 1028 S21).
        const own = control.querySelector(".dock-word");
        if (own) {
          own.classList.replace("dock-word", "dock-folded-word");
          own.dataset.folded = "1";
        } else if (!control.querySelector(".toolbar-word, .dock-folded-word")) {
          const word = document.createElement("span");
          word.className = "dock-folded-word";
          word.textContent = control.getAttribute("aria-label") || control.title || "";
          control.append(" ", word);
        }
        if (after) after.after(control);
        else menu.prepend(control);
        after = control;
      }
    } else {
      for (const control of menu.querySelectorAll(":scope > .dock-folded-action")) {
        const slot = dock.querySelector(`:scope > * > .dock-action-slot[data-for="${control.id}"]`);
        if (!slot) continue;
        dressAction(control, null);
        const kept = control.querySelector(":scope > .dock-folded-word[data-folded]");
        if (kept) {
          kept.classList.replace("dock-folded-word", "dock-word");
          delete kept.dataset.folded;
        } else control.querySelector(":scope > .dock-folded-word")?.remove();
        //: The space `append(" ", word)` put before the word, left behind as
        //: a trailing text node that would widen the icon button by a glyph.
        if (control.lastChild?.nodeType === Node.TEXT_NODE && !control.lastChild.data.trim()) {
          control.lastChild.remove();
        }
        slot.replaceWith(control);
      }
    }
  }

  //: What the fits so far found, per dock, so a folded dock is not unfolded to be measured again
  //: (L-ui-modernisation-400: the unfold, measure, fold was `dockShown` 33ms and `fitDock` 22ms an eight-resize
  //: run on Notes at 4x). `level` is how far it is folded (0 nothing, 1 the arrange zone, 2 the actions too);
  //: `t[n]` the widest the dock was seen tight with the fold at level n, `f[n]` the narrowest it was seen to
  //: fit there. Tight stays tight narrower and a fit stays a fit wider, so a width at or under `t[0]` and `t[1]`
  //: is known to need level 2 with no unfold. A change of content (a zone that resized with the dock's own
  //: width the same) files the record by content (`swap`). One object, so one name in the shared scope.
  const dockFits = {
    //: The two folds in the dock's own order: one whose sort and view are pressed more than its extra actions
    //: (`data-fold-actions-first`, Notes) gives the actions up first.
    step(dock, n) {
      ((n === 1) === !dock.matches?.("[data-fold-actions-first]") ? foldDockArrange : foldDockActions)(dock, true);
    },
    records: new WeakMap(),
    note(dock, width, at, tight) {
      let was = dockFits.records.get(dock);
      if (!was) dockFits.records.set(dock, (was = { level: 0, t: [-1, -1], f: [Infinity, Infinity] }));
      if (tight) was.t[at] = Math.max(was.t[at], width);
      else was.f[at] = Math.min(was.f[at], width);
      if (was.t[at] >= was.f[at]) {
        was.t[at] = tight ? width : -1; // the two disagree: the content changed, keep this measure alone
        was.f[at] = tight ? Infinity : width;
      }
      return was;
    },

    //: The same decision at a new width of a dock whose fits are on record, split so the resize phase reads before
    //: it writes (prefs.js `observeSize`). `plan` reads and answers the level the row needs when the record
    //: knows it (a fold at level 1 is measured as it stands), else "full". `apply` writes a deeper fold with no
    //: unfold; a shallower one, or a width the record cannot answer, is the full `fitDock`.
    plan(dock, width) {
      const was = dockFits.records.get(dock);
      if (dock.dataset?.bar) return "none"; // its controls are in the page's bar (blend.js `blend.bar`)
      if (!was || !dock.offsetParent) return "full";
      //: The fit depends on the width alone, so the width a full fit just settled is answered, not fitted again
      //: (L-general-535: the Graph dock was fitted twice at 684px, 67 and 71ms at 4x, an echo of its own fold).
      if (width === was.at) return "none";
      let target = -1;
      if (width <= was.t[0]) {
        target = width <= was.t[1] ? 2 : width >= was.f[1] ? 1 : -1;
        //: Tight unfolded is known here, so a fold at level 1 only has to be asked as it stands.
        if (target < 0 && was.level === 1) target = dockFits.note(dock, width, 1, dockTight(dock)).t[1] >= width ? 2 : 1;
      } else if (width >= was.f[0]) target = 0;
      if (target === was.level) return "none";
      return target > was.level ? target : "full";
    },

    apply(dock, plan) {
      if (plan === "full") return fitDock(dock);
      const was = dockFits.records.get(dock);
      if (typeof plan !== "number" || !was) return;
      was.at = null; // folded further than the full fit left it
      if (was.level < 1 && plan > 0) dockFits.step(dock, 1);
      if (was.level < 2 && plan > 1) dockFits.step(dock, 2);
      was.level = plan;
    },

    //: The fits are learnt for what the zones hold. A zone that moves with the dock's width the same files the
    //: record under what it held (`from`) and takes back the one for what it holds now (`to`), keyed by the
    //: widths of the zones that do not flex (L-general-509: Notes' title carries the search count, and dropping
    //: the record made each type and clear a full fit, 67ms over 3 calls at 4x). The same key is a zone the key
    //: cannot see: dropped. Taken back only when the row fits as it stands. Eight kept a dock.
    kept: new WeakMap(),
    swap(dock, from, to) {
      const was = dockFits.records.get(dock);
      dockFits.records.delete(dock);
      if (from === to) return;
      let kept = dockFits.kept.get(dock);
      if (!kept) dockFits.kept.set(dock, (kept = new Map()));
      if (was) {
        kept.delete(from);
        kept.set(from, was);
        if (kept.size > 8) kept.delete(kept.keys().next().value);
      }
      const back = kept.get(to);
      if (!back || !was || !dock.offsetParent || dockTight(dock)) return;
      back.level = was.level;
      back.at = null; //: settled with another fold on: Notes filled again by a space switch kept two rows, "already fitted"
      dockFits.records.set(dock, back);
    },
  };

  //: Everything shown first, then the least that makes the row fit, so the
  //: answer depends on the width alone and not on what was folded before.
  function fitDock(dock) {
    if (!dock.offsetParent || dock.dataset?.bar) return; // not on screen: nothing to measure; the observer fires when it shows
    const width = dock.clientWidth;
    //: Nothing folded and the row fits: no write, so the read after it settles
    //: nothing (36ms of style on a Notes press at 4x, INBOX 1534). This runs in
    //: the observer's report, where the layout is clean.
    if (!dock.querySelector(".dock-arrange-slot, .dock-action-slot, [data-folded-from]") && !dockTight(dock)) return Object.assign(dockFits.note(dock, width, 0, false), { level: 0, at: width });
    foldDockArrange(dock, false);
    foldDockActions(dock, false);
    let level = 0;
    if (dockFits.note(dock, width, 0, dockTight(dock)).t[0] >= width) {
      dockFits.step(dock, 1);
      level = 1;
      if (dockFits.note(dock, width, 1, dockTight(dock)).t[1] >= width) {
        dockFits.step(dock, 2);
        level = 2;
      }
    }
    const record = dockFits.records.get(dock);
    record.level = level;
    record.at = width;
  }

  //: Everything a dock had folded away, out again and in its own places, whatever its width.
  fitDock.open = (dock) => {
    foldDockArrange(dock, false);
    foldDockActions(dock, false);
    dockFits.records.delete(dock);
  };

  function initDockFolding() {
    //: The dock and its title, search and action zones: a count that arrives
    //: late ("12 reminders") or a window dragged wider re-decides. Width only,
    //: so the fold's own change of height does not; never the arrange zone,
    //: which spends its life inside the menu it would be measured in. One job a
    //: dock in the resize phase (prefs.js `observeSize`): whether it needs a fit
    //: is read with every other observer's reads, before any of their writes
    //: (L-ui-modernisation-396: read after their writes, 76 to 126ms a resize at 4x).
    const widths = new WeakMap();
    const fits = new WeakMap();
    const settling = new WeakSet();
    //: A zone's resize dropped as an echo of this dock's own fold may have been real content (a font, a count):
    //: kept here and looked at once the settle is over (L-ui-modernisation-8253).
    const missed = new WeakMap();
    const contentKey = (owner) => [...owner.querySelectorAll(":scope > .dock-identity, :scope > .dock-actions")].map((z) => widths.get(z)).join();
    const fitJob = (owner) => {
      if (!fits.has(owner)) fits.set(owner, {
        read: (entries) => {
          const from = contentKey(owner);
          let moved = false;
          let own = false;
          for (const { target, contentRect } of entries) {
            //: A phone's identity zone can be a strut with no width, which still starts a row once it is tall
            //: (Timeline at 390: its views stayed out on a third row, 174px for 114).
            const size = contentRect.width || -contentRect.height;
            if (widths.get(target) === size) continue;
            widths.set(target, size);
            //: A dock that is not shown reports width 0: nothing to measure, and `fitDock`
            //: would read a layout to find that out (L-general-165). It reports again on show.
            if (size || owner.clientWidth) moved = true;
            if (target === owner) own = true;
          }
          const due = moved && !!owner.offsetParent && (!!owner.querySelector(".dock-arrange-slot, .dock-action-slot, [data-folded-from]") || dockTight(owner));
          //: Only a zone moved, the dock's own width the same: the content changed, so what was learnt is dropped,
          //: unless it is the echo of this dock's own fold a moment ago (a fold moves its zones).
          if (moved && !own) {
            if (settling.has(owner)) {
              missed.set(owner, missed.get(owner) ?? from);
              return false;
            }
            dockFits.swap(owner, from, contentKey(owner));
          }
          return due && dockFits.plan(owner, owner.clientWidth);
        },
        write: (plan) => {
          if (!plan || plan === "none") return;
          dockFits.apply(owner, plan);
          settling.add(owner);
          afterFrames(() => {
            settling.delete(owner);
            if (!missed.has(owner)) return;
            const from = missed.get(owner);
            missed.delete(owner);
            if (!owner.offsetParent || !dockTight(owner)) return;
            dockFits.swap(owner, from, contentKey(owner));
            const again = dockFits.plan(owner, owner.clientWidth);
            if (again && again !== "none") dockFits.apply(owner, again);
          }, 2);
        },
      });
      return fits.get(owner);
    };
    //: Docks of a surface built later (Notes, Timeline) are watched when it is.
    const seen = new WeakSet();
    const watchDocks = () => {
      for (const dock of document.querySelectorAll(".dock[data-dock-name]")) {
        if (seen.has(dock)) continue;
        seen.add(dock);
        observeSize(dock, fitJob(dock));
        for (const zone of dock.querySelectorAll(":scope > .dock-identity, :scope > .dock-find, :scope > .dock-actions")) observeSize(zone, fitJob(dock));
      }
    };
    watchDocks();
    for (const name of SURFACES.keys()) onSurface(name, watchDocks);
  }
  Object.assign(window, { fitDock, initDockFolding });
})();
