// appearance-panel.js: the Appearance quick panel (INBOX 1435, the owner,
// 2026-10-29: Settings, Appearance is "very large, and hard to navigate", and
// each change meant closing Settings to see it). DESIGN.md recipe
// `appearancePanel`. Lazy (`LAZY_MODULES.appearancePanel`, lazy-entries.js);
// `openAppearancePanel` is a stand-in until it loads.

//: **Moved, not copied.** The panel hosts the Appearance page's own nodes: the
//: page's children (everything but its title bar) are appended to the panel's
//: body and put back when the panel closes, so every control keeps its id, its
//: listeners and its `LOOK_ROWS` row (settings-rows.js), and the appearance
//: sync rule (tests/test_appearance_sync.py) still holds with one set of
//: controls. Fewer moving parts than a second set that has to be kept equal:
//: nothing is built twice, and the Settings page says where its controls went
//: and offers them back.
//:
//: **Non-modal.** No scrim and no focus trap; the app behind stays usable. It
//: is a `[role="dialog"]` with the dialog head, so `panelMovable` drags,
//: resizes and docks it with nothing here. The boot sheets style a setting row
//: through `#settings-modal ...`; `scripts/appearance_panel_css.py` copies those
//: rules under `#appearance-panel` (appearance-panel-lazy.css).
//:
//: **The strip** is the page's own row of section tabs (`ensurePaneTabs`), moved
//: with everything else, so it names every section the page has and has the
//: arrows, the fades and the marking Settings has (the owner, 2026-12-23: "the
//: top nav bar doesnt have the side scroll arrows" and "no quick nav for the
//: effects & accessibility section"; the panel had a list of six typed here).
//: It stands outside the scroller, so it is always in view, and the last one
//: pressed is remembered on this device. **Peek** fades the
//: panel's ground to a token mix (never element opacity), as Settings' does.
//: **Per-control reset** is the page's own `.setting-reset`, painted here with
//: the same functions Settings uses (`paintSettingRow`).
(() => {
  const APPEARANCE_KEY = "appearance-panel-section";
  const APPEARANCE_PANEL = { el: null, body: null, strip: null, peek: null, open: false, timers: [], opener: null };

  //: The tab for a section, by its fold's own key ("glass", or "appearance-glass").
  function appearanceTab(key) {
    const name = String(key || "").replace(/^appearance-/, "");
    return name ? APPEARANCE_PANEL.strip?.querySelector(`button[data-target='[data-fold-key="appearance-${CSS.escape(name)}"]']`) : null;
  }

  //: The per-control resets and the "changed" marks, painted for the panel as
  //: Settings paints its page; waits for the defaults the way Settings does.
  function appearancePaintRows() {
    const body = APPEARANCE_PANEL.body;
    if (!APPEARANCE_PANEL.open) return;
    settingDefaults().then(() => {
      if (APPEARANCE_PANEL.open) settingRowsIn(body).forEach((row) => paintSettingRow(row, body));
    });
  }

  function appearanceSchedulePaint(delays) {
    APPEARANCE_PANEL.timers.forEach(clearTimeout);
    APPEARANCE_PANEL.timers = delays.map((ms) => setTimeout(appearancePaintRows, ms));
  }

  function appearanceSetPeek(on) {
    APPEARANCE_PANEL.el.classList.toggle("peeking", on);
    APPEARANCE_PANEL.peek.setAttribute("aria-pressed", String(on));
    APPEARANCE_PANEL.peek.classList.toggle("is-on", on);
  }

  function appearanceIcon(name) {
    const icon = document.createElement("i");
    icon.className = `ph ph-${name}`;
    icon.setAttribute("aria-hidden", "true");
    return icon;
  }

  function appearanceHeadButton(label, icon, onClick) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "icon-only ghost small dialog-head-btn";
    button.title = label;
    button.setAttribute("aria-label", label);
    button.appendChild(appearanceIcon(icon));
    button.addEventListener("click", onClick);
    return button;
  }

  function appearanceBuild() {
    const panel = document.createElement("div");
    panel.id = "appearance-panel";
    panel.className = "appearance-panel";
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", "Appearance");

    const head = document.createElement("div");
    head.className = "row space-between dialog-head";
    const title = document.createElement("h2");
    title.className = "dialog-head-title";
    const glyph = appearanceIcon("palette");
    glyph.classList.add("pop-glyph");
    title.append(glyph, "Appearance");
    const tools = document.createElement("div");
    tools.className = "row";
    const help = appearanceHeadButton("About the Appearance panel", "question", () => {});
    help.dataset.helpFor = "appearance-panel-help";
    help.setAttribute("aria-controls", "appearance-panel-help");
    help.setAttribute("aria-expanded", "false");
    const peek = document.createElement("button");
    peek.type = "button";
    peek.className = "ghost small";
    peek.setAttribute("aria-pressed", "false");
    peek.title = "Fade the panel to see the app";
    peek.setAttribute("aria-description", "Fade the panel so you can see your changes on the app behind it");
    peek.append(appearanceIcon("eye"), " Peek");
    peek.firstChild.classList.add("ph-lead");
    peek.addEventListener("click", () => appearanceSetPeek(!panel.classList.contains("peeking")));
    const actions = document.createElement("span");
    actions.className = "dialog-head-actions";
    actions.append(
      appearanceHeadButton("Back to Settings", "arrow-square-in", () => {
        closeAppearancePanel();
        openSettingsModal("appearance");
      }),
      appearanceHeadButton("Close (Esc)", "x", () => closeAppearancePanel())
    );
    //: Peek, the panel's one worded action, leads; then the row's tools
    //: (`panelHeadSettle` puts the reset before the '?'), then the window's.
    tools.append(peek, help, actions);
    head.append(title, tools);

    const body = document.createElement("div");
    body.className = "settings-section appearance-panel-body";
    //: A control's own handler runs first; the marks follow what it saved.
    for (const type of ["change", "input"]) body.addEventListener(type, () => appearanceSchedulePaint([30, 500]));
    body.addEventListener("click", (event) => {
      if (event.target.closest?.(".seg button, .setting-reset")) appearanceSchedulePaint([30, 500]);
    });

    const helpBody = helpCard("appearance-panel-help", "About the Appearance panel", "Change how the app looks and see it straight away.", [
      ["Move it", "Drag the top. Drop it at a screen edge to fix it there."],
      ["Peek", "Fades this panel so you can see behind it."],
      ["Go back", "The arrow beside a setting undoes your change."],
    ], "appearance-panel");

    panel.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !event.defaultPrevented && !event.target.closest?.("select, .help-body")) closeAppearancePanel();
    });
    //: The strip's tabs are the page's own; which one was pressed last is the panel's to keep.
    panel.addEventListener("click", (event) => {
      const tab = event.target.closest?.(".pane-tabs button[data-target]");
      if (tab) prefs.set(APPEARANCE_KEY, tab.dataset.target.match(/"appearance-([a-z-]+)"/)?.[1] || "");
    });
    panel.append(head, body, helpBody);
    document.body.appendChild(panel);
    Object.assign(APPEARANCE_PANEL, { el: panel, body, peek });
    initHelpToggles(panel);
  }

  //: The page's children go to the panel; its title bar stays, and under it a
  //: line that says where the controls went and the way to bring them back.
  function appearanceHost() {
    const pane = $("settings-appearance");
    const kept = ".settings-pane-title, .dock";
    //: Wired before it moves: a panel opened from the palette may be the first use of the page.
    ensureSettingsFoldAll.tabs(pane);
    for (const node of [...pane.children]) if (!node.matches(kept)) APPEARANCE_PANEL.body.appendChild(node);
    APPEARANCE_PANEL.strip = APPEARANCE_PANEL.body.querySelector(":scope > .pane-tabs-bar");
    APPEARANCE_PANEL.body.before(APPEARANCE_PANEL.strip);
    const themes = appearanceTab("themes");
    if (!themes.querySelector(".pop-count")) {
      const count = document.createElement("span");
      count.className = "pop-count";
      count.textContent = String(Object.keys(THEME_PRESETS).length);
      themes.appendChild(count);
    }
    //: The settings search reads the body as the Appearance section (settings-find.js), afresh each time.
    APPEARANCE_PANEL.body.dataset.rowsAs = "appearance";
    window.settingRowsDrop?.(APPEARANCE_PANEL.body);
    appearanceNoteGone();
    const note = document.createElement("div");
    note.className = "appearance-popped";
    const line = document.createElement("p");
    line.className = "muted";
    line.textContent = "Appearance is open in its own panel, so you can change things and watch the app.";
    const back = document.createElement("button");
    back.type = "button";
    back.className = "small";
    back.textContent = "Bring it back here";
    back.addEventListener("click", () => {
      closeAppearancePanel();
      appearanceNoteGone();
    });
    note.append(line, back);
    pane.appendChild(note);
    pane.classList.add("appearance-popped-out");
  }

  //: The line belongs to an open panel only: every one there is goes, wherever it stands. One was left over the page's own
  //: controls, saying they were elsewhere, and its button did nothing (the owner, 2026-12-23).
  function appearanceNoteGone() {
    for (const note of document.querySelectorAll(".appearance-popped")) note.remove();
    $("settings-appearance").classList.remove("appearance-popped-out");
  }

  function appearanceUnhost() {
    const pane = $("settings-appearance");
    appearanceNoteGone();
    pane.append(APPEARANCE_PANEL.strip, ...APPEARANCE_PANEL.body.children);
    window.settingRowsDrop?.(APPEARANCE_PANEL.body);
  }

  //: **A setting the panel holds is shown here** (L-ui-modernisation-19). A deep link or a Settings search hit
  //: for one used to open Settings on the "it is in a panel" note and ring nothing. Settings closes (the app has
  //: to stay visible behind the panel, as when the panel opens), the fold opens, and the control is scrolled to
  //: and ringed where it now sits. Answers false for a control the panel does not hold.
  function appearanceReveal(el) {
    if (!APPEARANCE_PANEL.open || !el?.closest("#appearance-panel")) return false;
    if (settingsModalOpen()) closeSettingsModal();
    for (let fold = el.closest("details"); fold; fold = fold.parentElement?.closest("details")) fold.open = true;
    setTimeout(() => {
      const target = el.closest(".select-shell") || el;
      if (target.getClientRects().length) flashRevealed(target);
    }, 0);
    return true;
  }

  async function openAppearancePanel(section) {
    if (APPEARANCE_PANEL.open) {
      appearanceTab(section)?.click();
      return;
    }
    APPEARANCE_PANEL.opener = document.activeElement;
    //: The page's listeners live in settings-controls.js, which Settings fetches
    //: before it opens, and the rows' resets are settings-rows.js; the panel needs
    //: them just as much.
    await Promise.all([ensureModule("settingsControls"), ensureModule("panelMovable"), ensureModule("popupAnatomy"), ensureModule("settingsUi")]).then(() => lazyScript("/js/settings-rows.js"));
    if (APPEARANCE_PANEL.open) return;
    if (!APPEARANCE_PANEL.el) appearanceBuild();
    APPEARANCE_PANEL.open = true;
    //: The phone's floating button stands over the panel's tiles (07 css).
    document.body.classList.add("appearance-open");
    //: Settings is the other way in; the app has to be visible behind the panel.
    if (settingsModalOpen()) closeSettingsModal();
    appearanceHost();
    collapseLongSettingHints(APPEARANCE_PANEL.body);
    renderAppearance();
    APPEARANCE_PANEL.el.hidden = false;
    //: From the top, or at the section asked for or last used: its own tab is pressed, so its fold opens and it is marked.
    APPEARANCE_PANEL.body.scrollTop = 0;
    const tab = appearanceTab(section || prefs.get(APPEARANCE_KEY, "")) || APPEARANCE_PANEL.strip.querySelector("button");
    if (tab !== APPEARANCE_PANEL.strip.querySelector("button")) tab.click();
    appearanceSchedulePaint([0, 400, 1200]);
    tab.focus({ preventScroll: true });
    //: Twenty-seven themes: the one in use is often below the fold.
    setTimeout(() => APPEARANCE_PANEL.body.querySelector('#theme-presets [aria-pressed="true"]')?.scrollIntoView({ block: "nearest" }), 450);
  }

  function closeAppearancePanel() {
    if (!APPEARANCE_PANEL.open) return;
    APPEARANCE_PANEL.open = false;
    document.body.classList.remove("appearance-open");
    //: The controls go home first: whatever fails after this, Settings holds its own page again.
    appearanceUnhost();
    APPEARANCE_PANEL.timers.forEach(clearTimeout);
    //: A theme held under its Apply and Cancel notice ends with the panel, as it
    //: does with Settings.
    settingsLook.endPause?.();
    if (settingsControlState.themeHold) releaseThemeHold();
    appearanceSetPeek(false);
    APPEARANCE_PANEL.el.hidden = true;
    const back = APPEARANCE_PANEL.opener;
    APPEARANCE_PANEL.opener = null;
    //: Pop out closes Settings under itself, so its own button is gone: the keys go to the Settings button.
    (back?.checkVisibility() ? back : $("settings-btn"))?.focus();
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  openAppearancePanel.reveal = appearanceReveal;
  Object.assign(window, { openAppearancePanel });
})();
