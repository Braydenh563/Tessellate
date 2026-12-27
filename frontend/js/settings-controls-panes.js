// settings-controls-panes.js: the pane renderers: feature models, account, autonomous review and the tool switches.
// Split out of settings-controls.js (L-world-class-914): wrapped, sharing `window.SettingsControlsKit` (`SC`) with its siblings, loaded after it in the `settingsControls` bundle (lazy-entries.js), in the order that list gives.

(() => {
  const SC = window.SettingsControlsKit;
  const { renderMcpSnippet, wire } = SC;
  wire("tool-filter").addEventListener("input", applyToolFilter);

  // ---- B56: Auto says what it resolved to (settings-controls.js is lazy, off the boot budget) ----

  //: **Auto says what it resolved to** (INBOX 904 B56): each Appearance select with an Auto option names the
  //: answer in the option itself ("Auto (compact now)"); what Auto means stays in its title.
  function renderAutoChoices() {
    const word = (id, resolved, meaning) => {
      const option = document.getElementById(id)?.querySelector('option[value="auto"]');
      if (!option) return;
      const text = `Auto (${resolved})`;
      if (option.textContent !== text) option.textContent = text;
      if (meaning) option.title = meaning;
    };
    const dens = effectiveDensity();
    word("density-seg", `${dens} now`, "Compact on a window 700px tall or less, the look's own spacing on a taller one");
    const perf = smallMachine() || lessTransparencyWanted();
    word("perf-mode", perf ? "on now" : "off now", "On for a machine with 2 cores or 4 GB or fewer, or when your system asks for less transparency");
    const still = reducedMotionWanted();
    word("progress-motion", still ? "still now" : "moving now", "Follows reduced motion: your system's, or this app's own");
    word("bg-motion", still ? "still now" : "moving now", "Follows reduced motion: your system's, or this app's own");
    afterCharacters(() => {
      const { look, reason } = atlasLookReason();
      const from = { "face-looks": "from Face looks", "your-look": "from your own look", default: "main look" }[reason] || "";
      word("atlas-look", from ? `${look}, ${from}` : look, "Matches Face looks when it is one look, otherwise the look you chose for your own face");
    });
  }

  //: B56: Auto names what it resolved to for the model in use. The server's
  //: answer is `chat_model_small` (True, False, or None for "the name has no
  //: size in it", which the runner treats as off).
  function renderSmallModelAuto() {
    const option = document.getElementById("small-model-mode")?.querySelector('option[value="auto"]');
    if (!option || typeof modelStatus === "undefined" || !modelStatus) return;
    const small = modelStatus.chat_model_small;
    const text = `Auto (${small === true ? "on" : "off"} now)`;
    if (option.textContent !== text) option.textContent = text;
    option.title =
      small === true
        ? `Small model: one tool per step`
        : small === false
          ? `Not small: the whole toolbox`
          : `No size in the name: counts as not small`;
  }
  settingsReadouts.auto = renderAutoChoices;
  settingsReadouts.smallModel = renderSmallModelAuto;
  settingsReadouts.featureRows = renderFeatureModelRows;

  //: **Expand all / Collapse all in a pane's dock** (INBOX 904 B14: "each settings
  //: page should have an expand and collapse all sections button at the top").
  //: A pane with two or more folds gets one worded ghost in its `.dock-actions`,
  //: before the icon run; one fold or none has nothing to open all of. It says
  //: what pressing it does: Expand all while any fold is shut, Collapse all once
  //: every one is open. `toggle` does not bubble, so the pane listens in the
  //: capture phase and the label follows folds opened by hand too.
  function ensureSettingsFoldAll(box) {
    if (!box) return;
    ensurePaneTabs(box);
    const folds = () => [...box.querySelectorAll("details")].filter((d) => !d.parentElement.closest("details"));
    const bar = box.querySelector(":scope > .settings-pane-title");
    if (!bar || folds().length < 2) return;
    let button = bar.querySelector("[data-fold-all]");
    const paint = () => {
      const shut = folds().some((d) => !d.open);
      button.dataset.foldAll = shut ? "expand" : "collapse";
      setLabel(button, shut ? "ph:arrows-out-line-vertical Expand all" : "ph:arrows-in-line-vertical Collapse all");
      button.title = shut ? "Expand all" : "Collapse all";
      button.title = shut ? "Open every section on this page" : "Close every section on this page";
    };
    if (!button) {
      let actions = bar.querySelector(".dock-actions");
      if (!actions) {
        actions = document.createElement("div");
        actions.className = "dock-actions";
        bar.appendChild(actions);
      }
      button = document.createElement("button");
      button.type = "button";
      button.className = "ghost small settings-fold-all";
      button.dataset.foldAll = "expand";
      button.addEventListener("click", () => {
        const open = button.dataset.foldAll === "expand";
        for (const fold of folds()) fold.open = open;
        paint();
      });
      //: Worded ghosts first, any icon-only run after them (the '?' is beside the title).
      actions.insertBefore(button, actions.querySelector(".icon-only"));
      box.addEventListener("toggle", paint, true);
    }
    if (box.id === "settings-appearance") {
      ensureAppearancePopOut(box);
      //: Peek joins the pane's own buttons (L-ui-modernisation-6973: one row for the four).
      const peek = $("settings-peek");
      if (peek && peek.parentElement !== button.parentElement) button.parentElement.prepend(peek);
    }
    paint();
  }

  //: **An open first section draws no head** (L-ui-modernisation-6972): its tab, chosen on arrival, says the same
  //: word, whatever is open below it. Decided as the pane is shown; shutting it gives its head back, and a keyboard
  //: reaching it shows it. A head holding a control of its own stays, and so does one with another group above it
  //: (Privacy): there the tab's words are not what stands under it.
  function watchLoneFold(box, tabs, aim) {
    const echoFold = () => {
      const first = tabs().map(aim).find((fold) => fold?.matches("details"));
      let above = first?.closest(".fold-help-wrap") || first;
      while ((above = above?.previousElementSibling) && !above.matches(".settings-group, .fold-help-wrap"));
      first?.classList.toggle("fold-echo", first.open && !above
        && !first.querySelector(":scope > summary :is(button, input, select, .pop-count)"));
    };
    echoFold();
    document.addEventListener("settings-section-shown", () => afterFrames(echoFold, 1));
    box.addEventListener("toggle", (event) => {
      if (!event.target.open) event.target.classList.remove("fold-echo");
    }, true);
  }

  //: **A pane's glyph tab row** (INBOX 1478, DESIGN.md "A popup's anatomy"): a
  //: `.pane-tabs` nav in the markup whose buttons name a section by
  //: `data-target`. A press opens the section's fold and goes to it (the pane is
  //: one scroll, so nothing is hidden and Find and Expand all still reach
  //: everything); a scroll marks the section it stops in (`paneTabsFollow`).
  function ensurePaneTabs(box) {
    const nav = box?.querySelector(":scope > .pane-tabs");
    if (!nav || nav.dataset.wired) return;
    nav.dataset.wired = "1";
    ensureModule("popupAnatomy");
    //: Where the row and the sections are now: the pane, or the Appearance panel while the page's own nodes are in it.
    const home = () => nav.closest("#appearance-panel") || box;
    const centre = paneTabsStrip(nav);
    //: **The row is built from the folds on the page** (L-general-569, the owner 2026-12-16: "the settings quick nav bars dont
    //: always match or cover all the titles of sections"): one tab per top-level fold, in page order, worded as its
    //: summary. The markup writes the row too (`test_every_folding_settings_pane_has_a_jump_row` keeps the two equal), so
    //: this only adds a tab for a fold a script drew after the row was written and fixes a label that drifted.
    //: Reads text only: no layout is asked for.
    function syncPaneTabs() {
      const folds = [...home().querySelectorAll("details.settings-group.settings-fold:not([data-fold-exempt])")].filter(
        (fold) => !fold.parentElement.closest("details") && !fold.classList.contains("help-group-fold"),
      );
      const tabs = [...nav.querySelectorAll("button[data-target]")];
      folds.forEach((fold, i) => {
        const head = fold.querySelector(":scope > summary")?.cloneNode(true);
        if (!head) return;
        head.querySelectorAll(".pop-count, .fold-now, button").forEach((x) => x.remove());
        const title = head.textContent.replace(/\s+/g, " ").trim();
        let tab = tabs.find((t) => home().querySelector(t.dataset.target) === fold);
        if (!tab && (fold.dataset.foldKey || fold.id)) {
          tab = document.createElement("button");
          tab.type = "button";
          tab.dataset.target = fold.dataset.foldKey ? `[data-fold-key="${fold.dataset.foldKey}"]` : `#${fold.id}`;
          const glyph = document.createElement("i");
          glyph.className = "ph ph-caret-circle-right pop-tab-glyph ph-lead";
          glyph.setAttribute("aria-hidden", "true");
          tab.append(glyph, title);
          tab.title = title;
          tabs.push(tab);
        }
        if (!tab) return;
        const word = [...tab.childNodes].find((n) => n.nodeType === Node.TEXT_NODE);
        if (word && word.nodeValue !== title) word.nodeValue = title;
        if (nav.children[i] !== tab) nav.insertBefore(tab, nav.children[i] || null);
      });
    }
    syncPaneTabs();
    //: A fold drawn later (hello-unlock.js, Account) asks for the same pass.
    nav.addEventListener("pane-tabs-sync", syncPaneTabs);
    //: Live, not a snapshot: a fold drawn later (`syncPaneTabs`) brings its tab after this runs.
    const tabs = () => [...nav.querySelectorAll("button[data-target]")];
    const aim = (tab) => home().querySelector(tab.dataset.target);
    let marked = null;
    const mark = (on) => {
      if (on === marked) return;
      if (marked) centre(on);
      marked = on;
      for (const tab of tabs()) {
        tab.classList.toggle("active", tab === on);
        tab.setAttribute("aria-current", String(tab === on));
      }
    };
    for (const tab of tabs()) tab.title ||= tab.textContent.trim();
    nav.addEventListener("click", (event) => {
      const tab = event.target.closest("button[data-target]");
      if (!tab || !nav.contains(tab)) return;
      const el = aim(tab);
      if (!el) return;
      if (el.matches("details")) el.open = true;
      choose(tab);
      el.scrollIntoView({ block: "start", behavior: reducedMotionWanted() ? "auto" : "smooth" });
      if (tab.dataset.focus) $(tab.dataset.focus)?.focus({ preventScroll: true });
    });
    const choose = paneTabsFollow(box, { nav, home, tabs, aim, mark });
    watchLoneFold(box, tabs, aim);
    mark(tabs()[0]);
    //: Dock and row are both sticky (01-forms-settings.css): their heights are the offsets the row sticks at and a jump target stops below.
    //: The dock may be written after this runs (`ensureSettingsPaneTitle`), so it is looked up on each measure.
    //: On the shared observer (`observeSize`, prefs.js), whose jobs are `{read, write}` pairs: reads
    //: for every box first, then writes, so a resize never forces a layout between two panes.
    //: Written in rem, which the dock and the row are sized in: a new text size moves neither number, and a write restyles
    //: everything in the pane (L-general-8555: 1,800 elements, 200 ms of a press at 4x CPU).
    let watched = null;
    const stick = {
      read: () => {
        const dock = box.querySelector(":scope > .dock");
        if (dock && dock !== watched) {
          watched = dock;
          observeSize(dock, stick);
        }
        //: A dock that scrolls away (a phone's actions line) takes no room above the stuck row.
        const dockH = dock && getComputedStyle(dock).position === "sticky" ? dock.offsetHeight : 0;
        //: A target with no box (its group is not drawn, e.g. Models with no backend) cannot be scrolled to, so its tab hides.
        const rem = (px) => `${+(px / remPx()).toFixed(3)}rem`;
        return [rem(dockH), rem(dockH + nav.offsetHeight), tabs().map((tab) => !!aim(tab)?.getClientRects().length)];
      },
      write: ([dockH, stickH, shown]) => {
        tabs().forEach((tab, i) => { tab.hidden = !shown[i]; });
        observeSize.vars(box, { "--pane-dock-h": dockH, "--pane-stick-h": stickH });
      },
    };
    observeSize(nav, stick);
    //: A target shown or hidden changes its size from or to nothing, which re-runs the job and brings its tab back.
    for (const tab of tabs()) observeSize(aim(tab), stick);
    //: **No read here** (L-general-1108: the first measure and write in the Settings press laid the opening pane out, 71ms of
    //: forced style at 4x): `observeSize` reports a box it is newly given on the next frame's resize phase, before paint.
  }

  const remPx = () => parseFloat(getComputedStyle(document.documentElement).fontSize);

  //: **The tab says where the page is** (the owner, 2026-12-22: "when Im on general settings, and I press expand all, the
  //: quick nav selection goes to the last section on what you use even though it is still scrolled to the top"). Each fold
  //: that opened used to mark its own tab, so the last of them won, and a scroll marked nothing. Now the section in view is
  //: the last one whose head has reached the row, the last of all at the foot of the page. A tab pressed or a section opened by
  //: hand is the person's own choice and stays marked until they scroll: a short last section can never reach the row.
  //: Returns `choose(tab)`, which marks a tab that way.
  function paneTabsFollow(box, { nav, home, tabs, aim, mark }) {
    let held = false;
    let frame = 0;
    let scroller = null;
    const place = () => {
      frame = 0;
      if (held || !nav.getClientRects().length) return;
      const shown = tabs().filter((tab) => !tab.hidden && aim(tab));
      if (!shown.length) return;
      scroller = aim(shown[0]).closest(".modal-content, .appearance-panel-body");
      if (!scroller) return;
      const top = scroller.scrollTop;
      //: In the panel the row stands over the scroller, not in it.
      const stuck = scroller.contains(nav) ? (parseFloat(box.style.getPropertyValue("--pane-stick-h")) || 0) * remPx() : 0;
      const line = scroller.getBoundingClientRect().top + stuck + 16;
      const foot = top > 0 && top + scroller.clientHeight >= scroller.scrollHeight - 2;
      const reached = shown.filter((tab) => aim(tab).getBoundingClientRect().top <= line);
      mark(foot ? shown.at(-1) : reached.at(-1) || shown[0]);
    };
    const later = () => { frame ||= afterFrames(place, 1) || 1; };
    const choose = (tab) => {
      held = true;
      mark(tab);
    };
    //: A pane left and come back to opens at its top, so a tab pressed the last time is no longer the choice.
    document.addEventListener("settings-section-shown", () => {
      held = false;
      later();
    });
    const own = (event) => {
      if (!event.target.contains?.(home()) && !home().contains(event.target)) return;
      if (event.type === "pointerdown" && event.target !== scroller) return;
      if (event.type === "keydown" && !["ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home", "End", " "].includes(event.key)) return;
      held = false;
    };
    for (const type of ["wheel", "touchmove", "pointerdown", "keydown"]) document.addEventListener(type, own, { capture: true, passive: true });
    //: Captured, because the pane's scroller is the dialog's, or the pop-out panel's while Appearance is in it.
    document.addEventListener("scroll", (event) => {
      if (event.target === document || !(event.target.contains(box) || (home() !== box && event.target.matches(".appearance-panel-body")))) return;
      later();
    }, { capture: true, passive: true });
    //: On the document, because the sections leave the pane for the panel and come back.
    document.addEventListener("click", (event) => {
      const head = home().contains(event.target) && event.target.closest("summary");
      const hit = head && !event.target.closest("button") && tabs().find((tab) => aim(tab) === head.parentElement);
      if (hit && !head.parentElement.open) choose(hit);
    });
    document.addEventListener("toggle", (event) => {
      if (home().contains(event.target)) later();
    }, true);
    return choose;
  }

  //: The Pop out button at the top of Settings, Appearance: the same controls in
  //: a panel beside the app (appearance-panel.js, INBOX 1435).
  function ensureAppearancePopOut(box) {
    const actions = box.querySelector(":scope > .settings-pane-title .dock-actions");
    if (!actions || actions.querySelector("[data-pop-out]")) return;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost small";
    button.dataset.popOut = "appearance";
    button.title = "Open Appearance beside the app";
    button.setAttribute("aria-description", "See each change without closing Settings");
    setLabel(button, "ph:arrow-square-out Pop out");
    button.addEventListener("click", () => openAppearancePanel());
    actions.insertBefore(button, actions.firstChild);
  }

  //: **A model per feature, the list in Settings, Models** (moved here from
  //: ai-tools.js: only the open Settings window draws it). `renderFeatureModels`
  //: keeps the state the rest of the app reads and calls this.
  function renderFeatureModelRows(status) {
    const list = $("feature-models-list");
    //: **Only when something moved.** The status poll asks every three seconds
    //: while Settings is open, and every answer rebuilt each row and its
    //: enhanced select (20 rows and 34 menus replaced during a 40-step scroll
    //: of Help), invalidating the page under whatever was being scrolled.
    const sig = JSON.stringify([featureModelRows, featureModelNames, featureModels.follow, status.feature_models_overridden]);
    if (!list || list.dataset.sig === sig) return;
    list.dataset.sig = sig;
    list.replaceChildren();
    list.removeAttribute("aria-busy");
    for (const row of featureModelRows) {
      const line = document.createElement("div");
      line.className = "feature-model-row";
      line.dataset.feature = row.key;
      //: Read by the stylesheet, which tints the state line of a row that is on
      //: a model of its own: the list's only job is to make those findable.
      line.dataset.overridden = row.overridden ? "1" : "0";

      const name = document.createElement("div");
      name.className = "feature-model-name";
      const label = document.createElement("span");
      label.className = "feature-model-label";
      label.textContent = row.label;
      const state = document.createElement("span");
      state.className = "feature-model-state";
      state.textContent = featureModelState(row);
      state.title = row.note || "";
      name.append(label, state);

      const select = document.createElement("select");
      select.setAttribute("aria-label", `Model for ${row.label}`);
      select.title = `Model for ${row.label}`;
      //: The "inherited" option names what it inherits, so the list can be read
      //: without opening anything: every row says which model it is on. The two
      //: "Same as ..." options (INBOX 430) are the sentinels themselves, so
      //: picking one round-trips to `applyFeatureModel` unchanged and the
      //: backend stores the sentinel, not a name that would go stale the next
      //: time that role's model changes.
      fillModelSelect(
        select,
        featureModelNames,
        [
          { value: "", label: `Inherited: ${row.inherits}` },
          row.composer && featureModels.option(),
          { value: featureModels.follow.chat, label: "Same as chat model" },
          { value: featureModels.follow.utility, label: "Same as {name:backgroundModel|low}" },
        ],
        featureModels.chosen(row)
      );
      select.addEventListener("change", () => applyFeatureModel(row.key, select.value));

      //: Disabled until the row is overridden, because a reset on a row that is
      //: already on its default is a control that does nothing when pressed.
      const reset = smallButton(
        "ph:arrow-counter-clockwise",
        row.overridden
          ? `Reset ${row.label} to the model it inherits`
          : `${row.label} is already on the model it inherits`,
        () => applyFeatureModel(row.key, "")
      );
      //: Named, because `enhanceSelect` wraps the select beside it in a shell
      //: with a button of its own: "the first button in the row" stopped being
      //: this one the moment the select was enhanced.
      reset.classList.add("icon-only", "feature-model-reset");
      reset.disabled = !row.overridden;

      line.append(name, select, reset);
      list.appendChild(line);
    }

    const count = Number(status.feature_models_overridden || 0);
    const reset = $("feature-models-reset");
    const note = $("feature-models-reset-note");
    if (reset) {
      //: The mass reset says how many it would clear and does nothing when the
      //: answer is none, rather than reporting success over a no-op.
      reset.disabled = count === 0;
      reset.title = count
        ? `Hand ${count === 1 ? "one feature" : `${count} features`} back to the model they inherit`
        : "No feature has a model of its own yet";
    }
    if (note) {
      note.textContent = count === 0
        ? "No feature has a model of its own yet."
        : count === 1
          ? "One feature is on a model of its own."
          : `${count} features are on models of their own.`;
    }
  }

  //: Labelled once each pane is built: the words read only built panes, so a status poll builds none (L675).
  onSurface("settings-appearance", renderAutoChoices);
  onSurface("settings-tools", renderSmallModelAuto);

  async function renderAccount() {
    //: A later visit keeps the last facts until the answer lands: cleared first, they flashed grey each time.
    const facts = $("account-facts");
    showSkeletons(facts, 3, "li");
    const info = await apiJson("/auth/account").catch(() => null);
    if (!info) {
      clearSkeletons(facts);
      const li = Object.assign(document.createElement("li"), { className: "muted" });
      const said = Object.assign(document.createElement("span"), { textContent: "Couldn't read the account state." }); //: One span, so the column does not stretch the button.
      said.append(" ", smallButton("ph:arrow-clockwise Try again", "Read the account again", () => renderAccount()));
      (li.append(said), facts.replaceChildren(li));
      return;
    }
    const rows = [
      ["Password", info.configured ? "Set" : "Not set yet"],
      [
        "Created",
        info.created_at ? new Date(info.created_at).toLocaleDateString() : "Unknown",
      ],
      [
        "Private notes",
        info.vault_exists
          ? info.vault_open
            ? "Unlocked in this window. On disk they stay sealed"
            : "Locked. Unlock to read them"
          : "No encrypted notes yet",
      ],
      ["Open sessions", String(info.active_sessions)],
      //: INBOX 663: the recovery key's row and its one button, drawn by
      //: account-recovery.js (lazy: the boot scripts' total cap).
      await recoveryAccountRow(info),
    ];
    if (typeof info.vault_open === "boolean") vaultOpen = info.vault_open;
    $("account-password-on-open").checked = info.password_on_open !== false;
    renderPinSettings(info.pin);
    //: "Unlock with Windows Hello", beside the PIN (hello-unlock.js).
    if (info.hello) privateSpaces("hello", "settings", info.hello);
    renderLanAccess().catch(() => {});
    renderSessions().catch(() => {});
    facts.replaceChildren(...rows.map(([label, value]) => {
      //: A label column and a value column (`.account-facts`), not "Label: value"
      //: in bold run-in: four facts read as a table, so they are laid out as one.
      const li = document.createElement("li");
      const name = document.createElement("span");
      name.className = "account-fact-label";
      name.textContent = label;
      const text = document.createElement("span");
      text.textContent = value;
      li.append(name, text);
      return li;
    }));
    clearSkeletons(facts); // after: cleared before the recovery key's answer, the pane under the list jumped up and back
  }

  //: "PIN for this computer" (owner, 2026-10-12): the fields show only where a
  //: PIN can be set, which is this computer with an OS protected store; the
  //: line under the heading says why when it cannot.
  function renderPinSettings(pin) {
    const state = $("account-pin-state");
    if (!state || !pin) return;
    const usable = pin.available && pin.here;
    $("account-pin-fields").classList.toggle("hidden", !usable);
    $("account-pin-set").classList.toggle("hidden", !usable);
    $("account-pin-set").textContent = pin.set ? "Change PIN" : "Set up a PIN for this computer";
    $("account-pin-forget").classList.toggle("hidden", !(pin.set && pin.here));
    if (!pin.here) {
      state.textContent = "A PIN can be set up only on the computer this notebook runs on.";
    } else if (!pin.available) {
      state.textContent = "This computer has no protected store for a PIN, so the password is the only way in here.";
    } else {
      state.textContent = pin.set
        ? "A PIN is set: the lock screen takes it or your password, on this computer only."
        : "Unlock on this computer with a few digits instead of your password.";
    }
  }

  // The review panel for the background librarian (ROADMAP §40 item 2).
  //
  // A true dry-run is not available here, the agent picks each call from the
  // result of the last one, so a pass with the writes stubbed out stops
  // resembling the pass that would really run, and a preview that lies is worse
  // than no preview. What is available is honest and nearly as useful: every
  // write already captured the call that reverses it, so the pass can be read
  // back and undone one item at a time. `changeRow` is the same renderer the
  // chat uses for a skill's result, so Undo here goes through exactly the path
  // the chat's own Undo buttons do.
  async function renderAutonomousReview() {
    const box = $("autonomous-review");
    const list = $("autonomous-review-list");
    if (!box || !list) return;

    const pass = await apiJson("/tasks/autonomous/last").catch(() => null);
    const changes = pass?.changes || [];
    box.classList.toggle("hidden", changes.length === 0);
    if (!changes.length) return;

    const when = pass.finished_at ? whenText(pass.finished_at) : "";
    $("autonomous-review-title").textContent =
      `What the last run changed, ${nounCount(changes.length, "thing")}` + (when ? `, ${when}` : "");
    list.replaceChildren(...changes.map((change) => changeRow(change)));
  }

  function renderToolChoices(prefs) {
    //: `#pref-mcp-writes` sits here (Other apps) and was filled only by `renderAutonomousSettings`,
    //: so after a reload it read off over a preference that was on (L-ui-modernisation-82, deepflows).
    $("pref-mcp-writes").checked = Boolean(prefs.mcp_writes_enabled);
    renderToolFocus(prefs.tool_focus || "auto");
    renderSmallModelMode(prefs.small_model_mode || "auto");
    renderRunBudget(prefs);
  }

  async function renderToolSettings() {
    renderMcpSnippet();
    //: From what the app holds, before the ask: the markup's own values read as three changed rows, and "Reset 3
    //: changes" stood in the title for half a second, then left and moved Expand all by 142px.
    if (prefsCache) renderToolChoices(prefsCache);
    const list = $("tool-list");
    showSkeletons(list, 4, "li");
    const [catalog, prefs] = await Promise.all([
      apiJson("/chat/tools").catch(() => null),
      apiJson("/preferences").catch(() => null),
    ]);
    clearSkeletons(list);
    //: Never drawn from a guess: every switch read on, and the first press saved that over the real list.
    if (!catalog || !prefs) {
      const failed = document.createElement("li");
      list.replaceChildren(failed);
      delete list.dataset.drawn;
      return surfaceFailed(failed, "the tools", renderToolSettings);
    }
    prefsCache = prefs;
    renderToolChoices(prefs);
    const disabled = new Set(prefs.disabled_tools || []);
    //: A revisit with the same catalog and switches keeps its rows: the rebuild of 73 rows was a 34 to 62 ms
    //: style pass and 41 ms of layout at 4x CPU a few hundred ms after every Tools switch (2026-11-21).
    const drawn = JSON.stringify([catalog, [...disabled].sort()]);
    if (list.dataset.drawn === drawn && list.querySelector(":scope > .tool-group-head")) return applyToolFilter();
    list.dataset.drawn = drawn;
    list.replaceChildren();
    //: Grouped by what a tool does to the notebook (CHAT_PLAN, INBOX 71: "a
    //: grouped table (read, write, destructive)"), each group under an
    //: `h4.setting-subhead` (DESIGN.md: a subdivision inside a group) that
    //: spans both columns. Within a group, the catalog's own order.
    //: Every width, not only a phone's (L-ui-modernisation-384: Tools was 7,087px with 93 rows; shut, it is the heads).
    const shut = true;
    for (const [key, title] of TOOL_GROUPS) {
      const members = catalog.filter((t) => (t.group || "read") === key);
      if (!members.length) continue;
      const head = document.createElement("li");
      head.className = "tool-group-head";
      head.dataset.group = key;
      const h4 = document.createElement("h4");
      h4.className = "setting-subhead";
      //: Each group folds to its head (90 rows were 9,660px of Tools, L-ui-modernisation-372, -384); a filter shows every match.
      const fold = document.createElement("button");
      fold.type = "button";
      fold.className = "linklike tool-group-fold";
      const size = document.createElement("span");
      size.className = "muted";
      size.textContent = String(members.length);
      setLabel(fold, `ph:caret-right ${title}`);
      fold.append(" ", size);
      fold.setAttribute("aria-expanded", String(!shut));
      fold.addEventListener("click", () => {
        const open = fold.getAttribute("aria-expanded") !== "true";
        fold.setAttribute("aria-expanded", String(open));
        for (const row of list.querySelectorAll(`:scope > li[data-group="${key}"][data-tool]`)) row.classList.toggle("is-folded", !open);
      });
      h4.append(fold);
      head.append(h4);
      //: One switch for the group (audit 1031 HR14: seventy-two switches in ten groups).
      const all = document.createElement("button");
      all.type = "button";
      all.className = "linklike tool-group-all";
      all.addEventListener("click", () => saveToolGroup(head));
      head.append(all);
      list.append(head);
      for (const tool of members) appendToolRow(list, tool, disabled, key);
      if (shut) for (const row of list.querySelectorAll(`:scope > li[data-group="${key}"][data-tool]`)) row.classList.add("is-folded");
    }
    applyToolFilter();
  }

  //: Moved here from skills.js (audit 1031, the boot gzip budget): Tools and features is
  //: the only caller of every function below.
  // --- Wave O: agent-tools toggles ----------------------------------------------------

  // How many tool descriptions each message carries (§11a). Saved on change
  // rather than behind an Apply button, the search-engine picker taught us
  // that a control which saves nothing until later reads as broken, because
  // the next status poll paints the old value back over it.
  function renderToolFocus(current) {
    for (const radio of document.querySelectorAll('input[name="tool-focus"]')) {
      radio.checked = radio.value === current;
      radio.onchange = async () => {
        if (!radio.checked) return;
        const status = $("tool-focus-status");
        setLabel(status, "ph:spin Saving…");
        prefsCache = await apiJson("/preferences", {
          method: "PUT",
          body: JSON.stringify({ tool_focus: radio.value }),
        });
        status.textContent =
          radio.value === "auto"
            ? "Each message is offered the tools it needs."
            : "Every message is offered every tool.";
      };
    }
  }

  //: **The Phase B setting, given the control it never had.** `small_model_mode`
  //: has been on GET/PUT /preferences since the skills reform's backend half,
  //: read by the chat route on every run, with nothing anywhere in the app that
  //: could change it, so every notebook ran on `auto` whatever its owner wanted.
  //: Saved on change for the same reason the tool-focus radios above are: a
  //: control that waits for an Apply button reads as broken here, because the
  //: next preferences render paints the old value back over it.
  function renderSmallModelMode(current) {
    const select = $("small-model-mode");
    if (!select) return;
    select.value = current || "auto";
    renderSmallModelAuto();
  }

  //: **The run budget** (Brief 13), the same shape as the two controls above:
  //: saved on change, because a control that waits for an Apply button reads as
  //: broken here, the next preferences render paints the old value back over it.
  //: Both fields together in one request, so a person who edits one and then the
  //: other does not race two writes of the same preferences file.
  function renderRunBudget(prefs) {
    const tokens = $("run-budget-tokens");
    const seconds = $("run-budget-seconds");
    if (tokens) tokens.value = String(prefs.run_budget_tokens ?? "");
    if (seconds) seconds.value = String(prefs.run_budget_seconds ?? "");
  }

  //: **One save at a time.** Each save is a read-modify-write of `disabled_tools`
  //: from `prefsCache`, which only the previous save's answer refreshes: two
  //: presses inside one round trip both started from the same list and the second
  //: PUT dropped the first's change (found by the deepflows sweep at 390: a tool
  //: pressed off came back on after a reload, about one run in six). Saves run in
  //: order, each reading the list the one before it left.
  let toolSaves = Promise.resolve();
  const queueToolSave = (save) => {
    toolSaves = toolSaves.then(save, save);
    return toolSaves;
  };

  //: One tool's switch, saved. A refused save puts the switch back and says why:
  //: the handler used to `await` with nothing to catch it, so a 422 was an
  //: unhandled rejection and the switch stayed where the server disagreed (found
  //: by the deepflows sweep, which turned all the tools off).
  function saveToolSwitch(check, name) {
    const wanted = check.checked;
    return queueToolSave(async () => {
      const next = new Set(prefsCache.disabled_tools || []);
      if (wanted) next.delete(name);
      else next.add(name);
      try {
        prefsCache = await apiJson("/preferences", {
          method: "PUT",
          body: JSON.stringify({ disabled_tools: [...next] }),
        });
      } catch (error) {
        check.checked = !wanted;
        toast(error.message || voiceLine("failed", "save that tool setting"), true);
        return;
      }
      // The "N of 51 on" count is only true until someone flips one.
      applyToolFilter();
    });
  }

  //: The boxes a group's switch acts on: its rows on screen, so a filter is never
  //: overstepped, and not the one the web opt-in holds off.
  function toolGroupBoxes(key) {
    const rows = $("tool-list")?.querySelectorAll(`:scope > li[data-tool][data-group="${key}"]`) || [];
    return [...rows]
      .filter((row) => !row.classList.contains("hidden"))
      .map((row) => row.querySelector("input[type=checkbox]"))
      .filter((check) => check && !check.disabled);
  }

  //: The group switch says what a press does now: off while any is on, else on.
  function toolGroupAllPaint(head) {
    const button = head.querySelector(".tool-group-all");
    if (!button) return;
    const boxes = toolGroupBoxes(head.dataset.group);
    const words = boxes.some((check) => check.checked) ? "Turn all off" : "Turn all on";
    button.hidden = !boxes.length;
    button.textContent = words;
    button.setAttribute("aria-label", `${words} in ${head.querySelector("h4").textContent}`);
  }

  //: A group in one save; the boxes follow the answer and a failure leaves them as they were.
  function saveToolGroup(head) {
    const boxes = toolGroupBoxes(head.dataset.group);
    if (!boxes.length) return Promise.resolve();
    const turnOn = !boxes.some((check) => check.checked);
    return queueToolSave(async () => {
      const next = new Set(prefsCache.disabled_tools || []);
      for (const check of boxes) {
        const name = check.closest("li").dataset.tool;
        if (turnOn) next.delete(name);
        else next.add(name);
      }
      try {
        prefsCache = await apiJson("/preferences", {
          method: "PUT",
          body: JSON.stringify({ disabled_tools: [...next] }),
        });
      } catch (error) {
        toast(error.message || voiceLine("failed", "save those tool settings"), true);
        return;
      }
      for (const check of boxes) check.checked = turnOn;
      applyToolFilter();
    });
  }

  //: The four groups, in the order a person scanning for risk reads them.
  const TOOL_GROUPS = [
    ["read", "Reads your notebook"],
    ["write", "Changes your notebook"],
    ["confirm", "Asks you first"],
    ["online", "Reaches the web"],
  ];

  function appendToolRow(list, tool, disabled, group) {
    const li = document.createElement("li");
    li.dataset.group = group;
    //: What a Tools and features row for this tool lands on (`ai-tool` in
    //: REVEAL_TARGETS).
    li.dataset.tool = tool.name;
    const label = document.createElement("label");
    label.className = "tool-row setting-check";
    const check = document.createElement("input");
    check.type = "checkbox";
    check.checked = !disabled.has(tool.name);
    // web_search is gated by the separate online opt-in, show why it's off.
    if (tool.online && !tool.enabled && !disabled.has(tool.name)) {
      check.checked = false;
      check.disabled = true;
      check.title = "Enable web search in Preferences first";
    }
    check.addEventListener("change", () => saveToolSwitch(check, tool.name));
    const text = document.createElement("span");
    const name = document.createElement("strong");
    name.textContent = tool.title;
    text.append(name);
    // The chips sit on their own line under the name, not after it on the
    // same one: the switch is centred on the name's line (the grid in
    // 03-dashboard-widgets.css), and a chip that wrapped would have made
    // that line two lines tall and pulled the switch off the name again.
    if (tool.destructive || tool.online) {
      const tags = document.createElement("span");
      tags.className = "tool-tags";
      if (tool.destructive) tags.append(chip("confirms first", "item-label is-warn"));
      if (tool.online) tags.append(chip("online", "item-label"));
      text.append(tags);
    }
    const desc = document.createElement("span");
    desc.className = "muted tool-desc";
    desc.textContent = tool.description;
    desc.title = tool.description || ""; // clamped to two lines; the whole of it on hover
    // The description goes *inside* the label's text column, not beside the
    // label in the <li>. That is what lets this row be `.setting-check`'s
    // grid, name and description stacked in column one, switch hard right , 
    // instead of a flex row whose switch tracked the length of each name.
    // It also makes the description part of the control's own hit area, the
    // way the hint under every other setting already is.
    text.append(desc);
    label.append(check, text);
    li.append(label);
    // Matched against by the filter below. Stored on the row rather than
    // re-read from the DOM on every keystroke, and lower-cased once here
    // instead of once per row per keystroke.
    li.dataset.search = `${tool.name} ${tool.description || ""}`.toLowerCase().replace(/_/g, " ");
    list.appendChild(li);
  }

  //: Narrow a fifty-one item list, and say how many are on.
  //:
  //: The first audit of Settings measured this section at **5,708px**, by some
  //: way the longest scroll in the app, with every tool a name plus a
  //: paragraph of description. Finding one meant scrolling past fifty others,
  //: and nothing anywhere answered the question the list actually raises: how
  //: many of these are switched on?
  //:
  //: Filtering hides rows rather than re-rendering them, so a checkbox keeps
  //: its state and its listener while you type. Re-rendering would also lose
  //: focus from the filter field on every keystroke.
  function applyToolFilter() {
    const list = $("tool-list");
    const box = $("tool-filter");
    const count = $("tool-count");
    const empty = $("tool-filter-empty");
    if (!list) return;
    const needle = (box?.value || "").trim().toLowerCase();
    list.classList.toggle("is-filtering", Boolean(needle));
    const rows = [...list.querySelectorAll(":scope > li[data-tool]")];
    let shown = 0;
    const groupsShown = new Set();
    for (const row of rows) {
      const hit = !needle || (row.dataset.search || "").includes(needle);
      row.classList.toggle("hidden", !hit);
      if (hit) {
        shown++;
        groupsShown.add(row.dataset.group);
      }
    }
    //: A group's head goes with its last matching row.
    for (const head of list.querySelectorAll(":scope > li.tool-group-head")) {
      head.classList.toggle("hidden", !groupsShown.has(head.dataset.group));
      toolGroupAllPaint(head);
    }
    empty?.classList.toggle("hidden", shown > 0 || !rows.length);
    if (count) {
      // Two different questions, so two different answers: with no filter the
      // useful number is how many are enabled; while filtering it is how many
      // the search actually found.
      const on = rows.filter((r) => r.querySelector("input[type=checkbox]")?.checked).length;
      count.textContent = needle
        ? `${shown} of ${rows.length}`
        : `${on} of ${rows.length} on`;
    }
  }
  //: A tool row in a shut group opens the group (deep link, reveal, Settings find); true when it did.
  function toolGroupOpen(el) {
    const row = el?.closest("#tool-list > li.is-folded");
    row?.parentElement.querySelector(`.tool-group-head[data-group="${row.dataset.group}"] .tool-group-fold`)?.click();
    return Boolean(row);
  }

  ensureSettingsFoldAll.tabs = ensurePaneTabs;
  Object.assign(window, { toolGroupOpen, ensureSettingsFoldAll, renderAccount, renderAutonomousReview, renderToolSettings });
})();
