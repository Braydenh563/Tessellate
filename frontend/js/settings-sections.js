// settings-sections.js: what each section draws when shown, the pane titles, the folds, the job overview and the currency rates.
// Split out of settings.js (L-world-class-914): wrapped, loaded in the `settingsControls` bundle (lazy-entries.js) before settings-controls-appearance.js, so it is here before the Settings window can be drawn.
// Shared `let`s stay in settings.js; this file reads and writes them as globals.

(() => {
  function ensureSettingsPaneTitle(box, name) {
    //: Not "any `.help-head` child": Background tasks ends on one (Quit
    //: Tessellate), which used to count as its title and left the pane with none.
    if (!box || box.querySelector(":scope > .settings-pane-title, :scope > .dock")) return;
    const label = document.querySelector(`#settings-nav [data-section="${name}"]`)?.textContent.trim();
    if (!label) return;
    //: A pane whose first group is already named the same (Logs) would
    //: say it twice, one heading straight over the other.
    const firstHeading = box.querySelector("h3")?.textContent.trim().toLowerCase();
    if (firstHeading === label.toLowerCase()) return;
    //: The pane's dock (INBOX 599): the bar every tab and Library view opens
    //: with, here holding only the title, as the panes written in the markup do.
    const head = document.createElement("div");
    head.className = "dock settings-pane-title";
    const identity = document.createElement("div");
    identity.className = "dock-identity";
    const title = document.createElement("h3");
    title.textContent = label;
    identity.appendChild(title);
    head.appendChild(identity);
    box.prepend(head);
  }

  //: **A pane does not say its name twice** (L-ui-modernisation-8250): the chosen row of the list beside it
  //: (the jump list on a phone) already does, so the pane's first h3 is marked `.jump-echo` and clipped, still a
  //: heading to a screen reader. An h3 in a fold's summary is that fold's only name, so it stays (audit 1030 Y3).
  //: Below 820px a title with its '?' stays: the '?' sits right after the words it explains (DESIGN.md).
  const narrowPane = matchMedia("(max-width: 819.98px)");
  narrowPane.addEventListener("change", () => window.echoSettingsPaneTitle?.(currentSettingsSection));
  function echoSettingsPaneTitle(name) {
    //: Written only when it changes: a remove and add on every call was two class mutations a key that marked the pane
    //: stale for the search index (L-world-class-359). Never in the pane still on screen: it went down.
    const head = document.querySelector(`#settings-${CSS.escape(name)} h3`);
    const label = document.querySelector(`#settings-nav [data-section="${CSS.escape(name)}"]`)?.textContent.trim().toLowerCase();
    const want = head && !head.closest("summary") && !(narrowPane.matches && head.parentElement.querySelector(":scope > [data-help-for]"))
      && head.textContent.trim().toLowerCase() === label && head;
    for (const h of document.querySelectorAll("#settings-modal h3.jump-echo")) if (!pageArrives.holds(h)) h.classList.toggle("jump-echo", h === want);
    want && want.classList.toggle("jump-echo", true);
  }

  //: The head of a pane stands over its jump row (L-ui-modernisation-8250), so what is under it keeps clear of it:
  //: the width of what the head still shows, as `--pane-head-w`. Watched, so "Collapse all" or "Reset 2 changes"
  //: arriving moves the room with it. Call again after adding a control to the head.
  const headRoom = new WeakMap();
  function watchPaneHead(box) {
    const dock = box?.querySelector(":scope > .dock.settings-pane-title");
    if (!dock) return;
    let job = headRoom.get(box);
    if (!job) {
      job = {
        //: With the dock's own gap between them: counted as 8 each, the words under them ran up to the first button.
        read: () => {
          const shown = [...dock.querySelectorAll(":scope > .dock-identity > [data-help-for], :scope > .dock-actions, :scope > .settings-reset-section")]
            .map((el) => el.offsetWidth).filter(Boolean);
          return shown.reduce((sum, width) => sum + width + (parseFloat(getComputedStyle(dock).columnGap) || 0), 0);
        },
        write: (width) => {
          box.classList.toggle("pane-head-over", width > 0);
          observeSize.vars(box, { "--pane-head-w": `${width}px` });
        },
      };
      headRoom.set(box, job);
    }
    for (const el of dock.querySelectorAll(":scope > .dock-identity > [data-help-for], :scope > .dock-actions, :scope > .settings-reset-section")) observeSize(el, job);
  }

  //: The section's own scrolling ancestor. Shared with the back/forward
  //: history (navigation.js), which remembers where in a section you were.
  //: Asked on every scroll event of a section (navigation.js), so the walk, a computed style
  //: per ancestor and a forced style recalculation straight after a scroll,
  //: is done once per pane and window width (the phone band moves it).
  //: Kept on the panes' shared parent, not on each pane: the walk starts above the pane, so sibling panes
  //: find the same box, and a first show no longer forces the style of the pane it just built
  //: (L-world-class-355: 10 of the Appearance first show's 76 ms at 4x CPU).

  //: **A section is built, and what it reads is asked for, while the pointer is on its way to its row** (L-ui-modernisation-6800):
  //: a first visit took 170 to 300 ms from the press, of building and of waiting for the answer. The press takes what is
  //: already on its way (`openSettingsSection`). A section read ahead writes to itself alone; those `renderPrefs` fills write to
  //: every open field, so for them the preferences are asked for and the press does the writing: a passing pointer never loses a
  //: word being typed. With a change still to be saved they wait for the press.
  const SECTIONS_READ_AHEAD = ["skills", "tools", "templates", "memory", "websearch", "privacy", "extras", "filing", "models", "shortcuts", "about", "help"];
  const SECTIONS_OF_PREFS = ["preferences", "general", "searchindex", "personas", "account"];
  function sectionAhead(name) {
    const first = !$(`settings-${name}`)?.dataset.arrived;
    const shown = name === currentSettingsSection && !$("settings-modal").classList.contains("hidden");
    if (!first || shown || sectionAhead.kept?.name === name) return;
    surfaceBuild(`settings-${name}`);
    const pane = $(`settings-${name}`);
    enhanceAllSelects(pane);
    ensureSettingsPaneTitle(pane, name);
    ensureSettingsFoldAll(pane);
    const ofPrefs = SECTIONS_OF_PREFS.includes(name);
    if (!(ofPrefs ? !prefsDirty && !prefsSaveInFlight : SECTIONS_READ_AHEAD.includes(name)) || currentSettingsSection === "logs") return;
    sectionAhead.works = [];
    if (name === "help") {
      renderTourReplay();
      window.renderHelpTopics?.(true);
    }
    fillSettingsSection(name, ofPrefs && loadPreferences.ahead());
    sectionAhead.kept = { name, at: performance.now(), work: Promise.all(sectionAhead.works) };
  }
  sectionAhead.works = [];
  function openSettingsSection(name) {
    const early = sectionAhead.kept;
    sectionAhead.kept = null;
    sectionAhead.works = [];
    const ofPrefs = SECTIONS_OF_PREFS.includes(name);
    const ready = early?.name === name && performance.now() - early.at <= 4000;
    let filled;
    if (!ready) filled = fillSettingsSection(name, ofPrefs && renderPrefs());
    else filled = ofPrefs ? Promise.all([early.work, renderPrefs(loadPreferences.kept).catch(() => {})]) : early.work;
    openSettingsModal.drawn = ready ? filled : Promise.all(sectionAhead.works); // a link's landing waits for it
    return filled;
  }
  document.getElementById("settings-nav")?.addEventListener("pointerover", (event) => {
    const name = event.target.closest?.("[data-section]")?.dataset.section;
    clearTimeout(sectionAhead.rests); //: a pointer that only crosses the list builds nothing
    if (name) sectionAhead.rests = setTimeout(sectionAhead, 40, name);
  });

  //: The sections that are one draw and nothing else.
  const SECTION_DRAWS = {
    general: () => renderPrefs.regions(),
    websearch: () => renderWebSearch(),
    skills: () => renderSkillSettings(),
    templates: () => renderTemplateSettings(),
  };

  //: What each section draws when it is shown: split out of showSettingsSection (L-world-class-914), with the
  //: Settings window's other lazy code, so a section opened from a boot file is drawn after settingsControls is in.
  //: `filling`: for a section `renderPrefs` fills, that work, or only the answer it will need when the section is read ahead.
  function fillSettingsSection(name, filling = null) {
    const pane = $(`settings-${name}`);
    //: What a pane draws from a read comes with the pane (`pageArrives`): after it, Skills' Add your own went down 1,738px.
    const comes = (work) => {
      const drawn = Promise.resolve(work).catch(() => {});
      sectionAhead.works.push(drawn);
      pageArrives.over(pane)?.wait(drawn);
    };
    //: Per pane, once it is built: on the window's open the pane shown first did not exist yet, so its long hints
    //: stood open until the next visit. Idempotent, so coming back costs nothing.
    collapseLongSettingHints(pane);
    // The log stream is the only section that holds a connection open, so it is
    // the only one that has to be told it is no longer being looked at.
    if (name !== "logs") closeLogs();
    if (name === "logs") renderLogs();
    const read = filling && filling.catch(() => {});
    if (read) comes(read);
    if (SECTION_DRAWS[name]) comes(SECTION_DRAWS[name]());
    //: Personas draws from the read above, not a second GET of the same document (INBOX 1696 f).
    if (name === "personas") comes(renderPersonas(read));
    if (name === "tools") {
      comes(renderToolSettings());
      //: `#pref-mcp-writes` sits in Tools and was filled only by
      //: `renderAutonomousSettings`, so Tools opened first showed it unchecked
      //: over a preference that was on (L523, the Models case below over again). Through `setPreference.read`,
      //: which a press inside it cannot lose (L-general-73).
      setPreference.read()
        .then((prefs) => {
          prefsCache = prefs;
          $("pref-mcp-writes").checked = Boolean(prefs.mcp_writes_enabled);
        })
        .catch(() => {});
    }
    //: What it knows about you (L-ui-modernisation-2868): the three lists draw from the lazy bundle.
    if (name === "memory") {
      //: The scheduled-check switch (L584) is filled by `renderAutonomousSettings` too, for this page opened first.
      if (prefsCache) $("pref-learned-audit").checked = prefsCache.learned_audit_enabled ?? true;
      comes(ensureModule("settingsControls").then(() => Promise.all([renderMemorySettings(), renderAdapt(), renderLearned()])));
    }
    if (name === "filing") {
      comes(setPreference.read().then((prefs) => {
        prefsCache = prefs;
        renderAutonomousSettings.filing();
      }));
    }
    if (name === "tasks") {
      comes(renderTasks()); // fill it in now, then poll
      comes(renderAutonomousReview());
      setPreference.read()
        .then((prefs) => {
          prefsCache = prefs;
          renderAutonomousSettings();
        })
        .catch(() => {});
    }
    //: `#pref-smart-model-routing` sits in Models, beside the utility picker it
    //: governs, and was only ever filled by `renderAutonomousSettings`, which
    //: runs when *Background tasks* opens. So Settings opened on Models showed
    //: the raw HTML default, unchecked, over a preference that ships on:
    //: measured, the box read false while `/preferences` said true, and the
    //: first click "turned on" a switch that was already on. The same shape the
    //: comment on `renderAutonomousSettings` records, one section over.
    if (name === "models") {
      apiJson("/preferences")
        .then((prefs) => {
          prefsCache = prefs;
          $("pref-smart-model-routing").checked = prefs.smart_model_routing_enabled ?? true;
          $("pref-pick-model-by-task").checked = Boolean(prefs.pick_model_by_task);
        })
        .catch(() => {});
      comes(renderModelBench());
    }
    if (name === "general") {
      comes(renderUsage());
    }
    if (name === "appearance") renderAppearance();
    if (name === "shortcuts") {
      renderShortcutList();
      renderCaptureCommand();
    }
    if (name === "account") comes(renderAccount());
    if (name === "privacy") {
      comes(renderPrivacyReceipt());
      comes(ensureModule("privateCheck"));
    }
    //: After the pane has painted: the first show of Data loaded and ran three lazy files and read layout, 195 ms
    //: of the arrow key at 4x CPU (scratchpad/ui-sweeps/handlerlag.js); the pane's rows fill a frame later.
    if (name === "data") {
      afterFrames(() => {
        if (currentSettingsSection !== "data") return;
        ensureModule("webClip");
        ensureModule("appImport");
        renderBackups();
        renderBackupRetention();
        ensureModule("settingsData").then(() => {
          renderSettingsClear();
          renderSettingsHistory();
        });
      });
    }
    if (name === "extras") comes(renderExtras());
    if (name === "searchindex") {
      //: Search suggestions are kept on this device (search-suggest.js).
      $("pref-search-suggest").checked = prefs.get("searchSuggest", "on") !== "off";
      $("pref-name-offer").checked = prefs.get("nameOffer", "on") !== "off";
      comes(renderEmbedChoices());
      comes(showSettingsSection.loadCurrencyRates());
    }
    //: The Atlas row's starter chips, with the chat's bundle (help-chat.js).
    if (name === "help") renderAtlasStarters();
    //: Settings, About, Maintenance: settings-controls.js, the window's lazy file.
    if (name === "about") {
      comes(renderHealthBlock());
      comes(ensureModule("settingsControls").then(() => renderMaintenance()));
    }
  }

  //: **Long Settings panes fold their tuned-once groups** (INBOX 424 m:
  //: Appearance was 4,115px with 151 controls). Each group is a
  //: `details.settings-fold` carrying a `data-fold-key` (DESIGN.md, the recipe
  //: index): the markup says which one starts open (the first), and after
  //: that the reader's own choice is kept, per group, in this browser. Open is
  //: a property of how the pane is used rather than of one visit, which is the
  //: recipe's own rule. A deep link opens the fold it lands in
  //: (`openSettingsModal`), and that counts as opening it.
  const SETTINGS_FOLDS_KEY = "settingsFolds";

  function settingsFoldState() {
    try {
      const saved = prefs.json(SETTINGS_FOLDS_KEY, {});
      return saved && typeof saved === "object" && !Array.isArray(saved) ? saved : {};
    } catch {
      return {};
    }
  }

  function restoreSettingsFolds() {
    const state = settingsFoldState();
    for (const fold of document.querySelectorAll("#settings-modal details.settings-fold[data-fold-key]")) {
      const key = fold.dataset.foldKey;
      if (typeof state[key] === "boolean") fold.open = state[key];
    }
  }

  function wireSettingsFolds() {
    const root = document.getElementById("settings-modal");
    //: **Two delegated listeners on the dialog, not 19 on the folds** (L-ui-modernisation-206): a
    //: `toggle` does not bubble, so it is heard in the capture phase.
    root.addEventListener("toggle", (event) => {
      const fold = event.target;
      if (!fold.matches?.("details.settings-fold[data-fold-key]")) return;
      const now = settingsFoldState();
      now[fold.dataset.foldKey] = fold.open;
      try {
        prefs.set(SETTINGS_FOLDS_KEY, JSON.stringify(now));
      } catch {
        // A private window: the fold still works, it just is not remembered.
      }
    }, true);
    //: A '?' on a folded group's head explains what is inside it, so
    //: pressing it opens the group too. It sits beside the summary rather
    //: than in it (`placeFoldHelp`), so the press cannot toggle the fold.
    //: Heard on `window` in the capture phase: menus.js's one capture listener on `document` stops every
    //: '?' press before anything beneath it runs, so the per-fold listeners this replaces never fired.
    window.addEventListener("click", (event) => {
      const help = event.target.closest?.("#settings-modal .fold-help-wrap > .fold-help");
      const fold = help?.parentElement.querySelector(":scope > details.settings-fold[data-fold-key]");
      if (fold) fold.open = true;
    }, true);
  }

  //: **A fold head's '?' is beside its `<summary>`, drawn where it was in it**
  //: (INBOX 433). A button inside a summary is a control inside a control:
  //: axe-core's nested-interactive (WCAG 4.1.2) counted six in Settings, and
  //: a screen reader announced the fold and could not reach its '?' as one.
  //: So the '?' is the wrapper's first child (before the fold, so the Tab
  //: order is the '?' and then the head, not the '?' after everything the
  //: open fold holds), and the summary keeps an empty `.fold-help-slot` of the
  //: button's size where the button was, so the head is laid out exactly as
  //: before. This puts the button over its slot. Measured, because the slot
  //: moves with the head's height, which differs by surface and by pointer
  //: (36px, 44, 46, 50 measured; `scratchpad/ui-sweeps/foldhelp.js`); a
  //: shared size observer on the wrapper and the summary re-places it whenever
  //: either changes size, which is also when a hidden pane is first shown.
  //: **The rects are divided by the dialog's own scale** (INBOX 1514): Settings
  //: rises from `scale: 0.985` over 240ms (07-whiteboard-misc.css, the dialog
  //: motion), the observer fires on the first laid-out frame, and a bounding
  //: rect is drawn size, so the offsets came out short of the real ones (up to
  //: 9.8px at 1440) and stayed, because a scale changes no layout size and the
  //: observer never fires again. The wrapper's computed `width` is its layout
  //: width, the same on every frame, so the ratio is the scale at that moment.
  function placeFoldHelp(wrap) {
    const help = wrap.querySelector(":scope > .fold-help");
    const slot = wrap.querySelector(":scope > details > summary .fold-help-slot");
    if (!help || !slot || !slot.checkVisibility()) return null;
    //: A clipped head (`fold-echo`) has no slot to stand over: the '?' keeps the group's corner, from the stylesheet.
    const clipped = slot.closest("summary").offsetWidth <= 2;
    const box = wrap.getBoundingClientRect();
    const at = slot.getBoundingClientRect();
    const layoutWidth = parseFloat(getComputedStyle(wrap).width);
    const scale = layoutWidth > 0 && box.width > 0 ? box.width / layoutWidth : 1;
    //: **Reads for every wrap, then the writes** (L-general-1108: a write and the next wrap's rect read, one style and layout
    //: of the opening pane each, 56ms at 4x): the function reads, and returns the write for the caller to run after the last read.
    const top = `${(at.top - box.top) / scale}px`;
    const left = `${(at.left - box.left) / scale}px`;
    return () => {
      help.style.top = clipped ? "" : top;
      help.style.left = clipped ? "" : left;
      help.style.right = clipped ? "" : "auto";
    };
  }

  const foldHelpsSeen = new WeakSet();
  //: **On the shared observer** (`observeSize`, prefs.js; L-general-1106): an observer of this file's own ran after the shared
  //: one, whose jobs write `--pane-dock-h` on the pane, and its first rect read paid the restyle of the whole opening pane
  //: (52ms median at 4x). A job's read runs with every other job's reads, then the writes: `placeFoldHelp` reads, its closure writes.
  function wireFoldHelps() {
    const wraps = [...document.querySelectorAll("#settings-modal .fold-help-wrap")].filter((wrap) => !foldHelpsSeen.has(wrap));
    for (const wrap of wraps) {
      foldHelpsSeen.add(wrap);
      const place = { read: () => placeFoldHelp(wrap), write: (write) => write?.() };
      observeSize(wrap, place);
      observeSize(wrap.querySelector(":scope > details > summary"), place);
    }
  }

  //: The folds are in Settings' lazy body (settings-body.js), not in the page at
  //: boot: run when it is built, or the '?' is never placed and no fold remembers.
  //: A group a script adds after the pane was built (Windows Hello, hello-unlock.js) asks for the same two things the pane's own got.
  window.settingsFolds = { place: wireFoldHelps, restore: restoreSettingsFolds };
  onSettingsPanes(wireFoldHelps);
  onSettingsPanes(restoreSettingsFolds);
  onSurface("settings", wireSettingsFolds);

  // Settings, Background tasks, Background jobs: every kind in one column,
  // the ones that have never run included, so the absence of a job reads as
  // "not run yet" rather than "this app cannot do that".
  //: The last import's report beside "Last run" where imports are made: the status line's own link goes with a
  //: reload, and the report holds that import's Undo.
  function renderLastImport() {
    const line = document.querySelector('[data-job-line="import"]:not([data-job-bare])');
    const id = jobRunsList?.find((run) => run.kind === "import")?.report || "";
    if (!line || line.dataset.report === id) return;
    line.dataset.report = id;
    line.parentElement.querySelector(".last-import-report")?.remove();
    if (!id) return;
    const button = smallButton("ph:file-text Report of the last import", "What it read, wrote and left out, and its Undo", async () => {
      if (await ensureModule("appImport")) openImportReport(id);
    });
    button.classList.add("quiet", "last-import-report");
    line.after(button);
  }

  function renderJobOverview() {
    renderLastImport();
    //: Background tasks is built on its first visit (L675), and showing it fetches these again.
    const list = document.getElementById("job-runs-list");
    if (!list || !jobRunsList) return;
    //: A kind that has never run and has nothing to press is a name in one closing line, not a row of its own: fifteen
    //: rows of "Not run yet." buried the four that had run.
    const rows = jobRunsList.filter((run) => run.ran || run.can_run || run.report);
    const never = jobRunsList.filter((run) => !rows.includes(run)).map((run) => run.label);
    const drawn = rows.map((run) => `${run.kind}:${run.report || ""}`).join();
    if (list.children.length && list.dataset.drawn === drawn) return;
    list.dataset.drawn = drawn;
    list.replaceChildren();
    for (const run of rows) {
      const li = document.createElement("li");
      const name = document.createElement("strong");
      name.textContent = run.label;
      const line = document.createElement("p");
      line.className = "status job-line";
      line.setAttribute("role", "status");
      line.dataset.jobLine = run.kind;
      line.dataset.jobBare = "1";
      li.append(name, line);
      //: One place for a row's presses, at its end.
      const acts = document.createElement("div");
      acts.className = "job-runs-acts";
      //: The last import's page of counts and skipped items (ledger 1406).
      if (run.report) {
        const page = smallButton("ph:file-text Report", `Open the report of the last ${run.label.toLowerCase()}`, async () => {
          if (await ensureModule("appImport")) openImportReport(run.report);
        });
        page.classList.add("quiet");
        acts.append(page);
      }
      //: A scheduled pass says when it runs and has Run now (INBOX 713, the
      //: owner: "is it possible to manually run them").
      if (run.can_run) {
        const when = document.createElement("p");
        when.className = "muted task-detail";
        when.textContent = run.schedule || "";
        const go = smallButton("ph:play Run now", `Run ${run.label} now`, async () => {
          const result = await apiJson(`/jobs/passes/${encodeURIComponent(run.kind)}/run`, { method: "POST" }).catch((e) => ({ started: false, failed: true, error: e, message: e.message }));
          //: Already running is an expected answer, a plain toast; a request
          //: that threw is a fault, the red one.
          if (result.failed) toast(result.error.message, true);
          else toast(result.message, "info");
          refreshBackgroundTasks();
        });
        go.classList.add("job-run-now", "quiet");
        li.append(when);
        acts.append(go);
      }
      if (acts.childElementCount) li.append(acts);
      list.appendChild(li);
    }
    if (never.length) {
      const li = document.createElement("li");
      li.className = "job-runs-never muted";
      li.textContent = `Not run yet: ${never.join(", ")}.`;
      list.appendChild(li);
    }
  }

  // --- currency rates (L519; Update rates, the owner 2026-12-22) -------------------
  //: The table currency answers use, as "EUR 0.88" lines: read from and saved to
  //: `/utilities/rates`, which keeps whose each rate is (the person's, the European
  //: Central Bank's, the built-in one) and its day. Undo puts the whole table back.
  //: The bank is asked only by a press: the button here or the palette's row.
  function currencyRatesText(rates) {
    return Object.entries(rates).filter(([code]) => code !== "USD").map(([code, rate]) => `${code} ${rate}`).join("\n");
  }

  const saidDay = (iso) => new Date(`${iso}T12:00`).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });

  //: "Yours: EUR, GBP from 22 December 2026. The other 17 are the European Central Bank's rates from 21 December 2026."
  function currencyRatesSaid(body) {
    const byDay = {};
    for (const [code, day] of Object.entries(body.own)) (byDay[day] ||= []).push(code);
    const yours = Object.entries(byDay).sort(([a], [b]) => (a < b ? 1 : -1)).map(([day, codes]) => `${codes.join(", ")} from ${saidDay(day)}`);
    const every = Object.keys(body.rates).length - 1;
    const banks = (body.bank?.codes || []).filter((code) => !(code in body.own)).length;
    const left = every - Object.keys(body.own).length - banks;
    const said = (n, last, whose, day) => n ? `${n === every ? `All ${n}` : last ? `The other ${n}` : n} ${n === 1 ? "is" : "are"} ${whose} from ${saidDay(day)}.` : "";
    return [
      yours.length ? `Yours: ${yours.join("; ")}.` : "",
      said(banks, !left, "the European Central Bank's", body.bank?.date),
      said(left, true, "built-in", body.built_in_date),
    ].filter(Boolean).join(" ");
  }

  //: The person's own rates the bank has one for too: what "Use the bank's" would drop.
  const currencyRatesOver = (body) => (body.bank?.codes || []).filter((code) => code in body.own);

  //: "EUR 0.88" or "EUR: 0.88" per line; answers `{ rates }` or `{ error }`.
  function currencyRatesParse(text) {
    const rates = {};
    for (const raw of text.split("\n")) {
      const line = raw.trim();
      if (!line) continue;
      const match = line.match(/^([A-Za-z]{3})\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)$/);
      if (!match || Number(match[2]) <= 0) return { error: `Write each line as a code and a rate above 0, like EUR 0.88: "${line}".` };
      rates[match[1].toUpperCase()] = Number(match[2]);
    }
    return { rates };
  }

  //: The form: one IIFE hung on `showSettingsSection`, so the shared scope does not grow.
  (() => {
    //: The table on show, so Save can tell a changed line from one that was there.
    let shown = null;
    const today = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);

    function currencyRatesPaint(body) {
      shown = { ...body, day: today() };
      $("currency-rates-date").value = shown.day;
      $("currency-rates-text").value = currencyRatesText(body.rates);
      $("currency-rates-status").textContent = currencyRatesSaid(body);
      const over = currencyRatesOver(body);
      $("currency-rates-bank").classList.toggle("hidden", !over.length);
      $("currency-rates-bank").textContent = `Use the bank's for ${over.length > 3 ? `your ${over.length}` : over.join(", ")}`;
    }

    //: True when Save has something to keep: a line that differs, or a new day for rates that are already the person's.
    function currencyRatesChanged(rates, day) {
      const codes = Object.keys(shown.rates).filter((code) => code !== "USD");
      if (codes.some((code) => code in rates ? rates[code] !== shown.rates[code] : code in shown.own)) return true;
      if (Object.keys(rates).some((code) => !(code in shown.rates))) return true;
      return day !== shown.day && !shown.built_in;
    }

    async function loadCurrencyRates() {
      if (!$("currency-rates-group")) return;
      if (!$("currency-rates-group").dataset.wired) {
        $("currency-rates-group").dataset.wired = "1";
        $("currency-rates-save").addEventListener("click", () => saveCurrencyRates());
        $("currency-rates-update").addEventListener("click", () => updateCurrencyRates());
        $("currency-rates-bank").addEventListener("click", () => saveCurrencyRates({ bank: true }));
        $("currency-rates-reset").addEventListener("click", () => resetCurrencyRates());
      }
      try {
        currencyRatesPaint(await apiJson("/utilities/rates", { silent: true }));
      } catch (error) {
        $("currency-rates-status").textContent = `Couldn't load the rates: ${error.message}`;
      }
    }

    //: Every write: what came back is drawn when the form is on the page (the palette's press may come before it is).
    async function writeCurrencyRates(path, method, sent) {
      const body = await apiJson(`/utilities/rates${path}`, { method, body: sent && JSON.stringify(sent) });
      if ($("currency-rates-group")) currencyRatesPaint(body);
      return body;
    }

    function currencyRatesUndo(label, message, before, after) {
      const put = (body) => () => writeCurrencyRates("/table", "PUT", { table: body.table });
      offerUndo(label, message, put(before), put(after));
    }

    //: What is wrong, in the error colour, with the caret in the field it is about; "" clears it.
    function currencyRatesWrong(sentence, field) {
      const status = $("currency-rates-status");
      status.classList.toggle("error", Boolean(sentence));
      if (sentence) status.textContent = sentence;
      $("currency-rates-text").setAttribute("aria-invalid", String(field === "currency-rates-text"));
      if (field) $(field).focus();
    }

    //: Update rates. Lines typed and not saved are the person's too, so the press waits for them.
    async function updateCurrencyRates() {
      const button = $("currency-rates-update");
      const form = button && shown;
      //: Said beside the button, or in a notice when the press came from the palette with this pane out of sight.
      const refuse = (sentence, field) => (button?.checkVisibility() ? currencyRatesWrong(sentence, field) : toast(sentence, "info"));
      if (form && $("currency-rates-text").value.trim() !== currencyRatesText(shown.rates)) {
        return refuse("Save the rates you changed in Settings first, or put them back, then update.", "currency-rates-text");
      }
      if (form) currencyRatesWrong("");
      if (button) setBusy(button, true, "Updating…");
      try {
        const before = await apiJson("/utilities/rates", { silent: true });
        const after = await writeCurrencyRates("/update", "POST");
        if (after.changed) currencyRatesUndo("Update exchange rates", after.message, before, after);
        else toast(after.message);
      } catch (error) {
        refuse(error.message);
      } finally {
        if (button) setBusy(button, false);
      }
    }

    //: Back to built-in rates: each rate of the person's own, and the bank's as one, can be kept.
    async function resetCurrencyRates() {
      try {
        const before = await apiJson("/utilities/rates", { silent: true });
        const items = Object.keys(before.own).map((code) => ({
          key: code, label: `${code}, your rate`, detail: `${before.rates[code]} from ${saidDay(before.own[code])}`,
        }));
        if (before.bank) items.push({ key: "bank", label: "The European Central Bank's rates", detail: `From ${saidDay(before.bank.date)}` });
        const picked = await askReset("Back to built-in rates", items, { same: "These are already the built-in rates." });
        if (!picked) return;
        currencyRatesWrong("");
        let after;
        if (picked.length === items.length) after = await writeCurrencyRates("", "DELETE");
        else {
          const table = structuredClone(before.table);
          for (const code of picked) {
            delete table.rates?.[code];
            delete table.dates?.[code];
          }
          if (picked.includes("bank")) delete table.bank;
          after = await writeCurrencyRates("/table", "PUT", { table });
        }
        currencyRatesUndo("Back to built-in rates", "Currency rates reset.", before, after);
      } catch (error) {
        currencyRatesWrong(error.message);
      }
    }

    //: Save rates; `bank` drops the person's own where the bank has one.
    async function saveCurrencyRates({ bank = false } = {}) {
      const status = $("currency-rates-status");
      const typed = !bank;
      const parsed = typed ? currencyRatesParse($("currency-rates-text").value) : {};
      if (parsed.error) return currencyRatesWrong(parsed.error, "currency-rates-text");
      if (typed && !$("currency-rates-date").value) return currencyRatesWrong("Say the date your rates are from.", "currency-rates-date");
      currencyRatesWrong("");
      if (typed && shown && !currencyRatesChanged(parsed.rates, $("currency-rates-date").value)) {
        status.textContent = `No rate changed, so there is nothing to save. ${currencyRatesSaid(shown)}`;
        return;
      }
      try {
        const before = await apiJson("/utilities/rates", { silent: true });
        const over = currencyRatesOver(before);
        const rates = bank ? Object.fromEntries(Object.keys(before.own).filter((code) => !over.includes(code)).map((code) => [code, before.rates[code]])) : parsed.rates;
        const after = await writeCurrencyRates("", "PUT", { date: typed ? $("currency-rates-date").value : today(), rates });
        const [label, message] = bank
          ? ["Use the bank's rates", `${over.join(", ")} now ${over.length === 1 ? "uses" : "use"} the European Central Bank's rates.`]
          : ["Save currency rates", "Saved the currency rates."];
        currencyRatesUndo(label, message, before, after);
      } catch (error) {
        currencyRatesWrong(error.message);
      }
    }

    showSettingsSection.loadCurrencyRates = loadCurrencyRates;
    showSettingsSection.updateCurrencyRates = updateCurrencyRates;
  })();

  //: Runs `run` as each Settings pane is built. Settings is one surface per pane (L675), so a hook on "settings"
  //: alone ran before any pane existed: About's logo, the Logs buttons and the remembered folds (2026-12-07).
  function onSettingsPanes(run) {
    onSurface("settings", () => { for (const [name, entry] of SURFACES) if (entry.parent === "settings") onSurface(name, run); });
  }

  openSettingsModal.section = sectionAhead; //: the one the gear opens on, made ready with the window
  Object.assign(window, { echoSettingsPaneTitle, ensureSettingsPaneTitle, watchPaneHead, fillSettingsSection: openSettingsSection, renderJobOverview });
})();
