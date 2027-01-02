// settings-controls-about.js: the About pane, embedding backend choice, skills list and the open-refresh table.
// Split out of settings-controls.js (L-world-class-914): wrapped, sharing `window.SettingsControlsKit` (`SC`) with its siblings, loaded after it in the `settingsControls` bundle (lazy-entries.js), in the order that list gives.

(() => {
  const SC = window.SettingsControlsKit;
  const { wire, wireLearnedSection } = SC;

  //: The About page's emblem is in its own pane (L675), built on first open and parked on close, which
  //: releases its art: drawn at each open of About (`OPEN_REFRESH`) when the holder has none. On the
  //: "settings" surface it ran before the pane existed, so About showed no logo (the owner, 2026-12-07).
  window.drawAboutEmblem = function () {
    const holder = document.getElementById("about-emblem");
    if (holder && !holder.querySelector(".emblem-art")) renderEmblemWhenShown(holder, 64, true);
  };

  wire("embedding-apply").addEventListener("click", applyEmbeddingBackend);

  onSurface("settings-memory", wireLearnedSection);

  wirePrefsDirtyMarks();

  // Mark a picker as "user has a pending choice" so the status poll stops
  // resetting it (Wave N bug fix).
  for (const id of ["chat-model-select", "embedding-model-select"]) {
    wire(id).addEventListener("change", () => ($(id).dataset.userChosen = "1"));
  }
  onSurface("settings-searchindex", () => {
    for (const radio of document.querySelectorAll('input[name="emb-backend"]')) {
      radio.addEventListener("change", () => {
        $("embedding-model-select").dataset.userChosen = "1";
        // The radio itself needs the latch too: the choice isn't saved until
        // "Apply & re-index", and without this the next status poll put the old
        // backend back the instant focus left the radio.
        radio.dataset.userChosen = "1";
        //: The picker's enabled state follows the radio immediately rather than
        //: waiting for the next status poll: choosing Ollama and finding the
        //: model list still greyed for a second reads as the choice not having
        //: taken. It says which backend is *selected*, which is the question the
        //: control is about; whether it is applied is what Apply is for.
        syncEmbeddingPickerState();
        if (radio.checked && radio.value === "fastembed") applyEmbeddingBackend();
      });
    }
  });

  //: Settings, About: the install row (settings-wiring.js holds the browser's offer).
  window.renderInstallRow = function () {
    const row = document.getElementById("about-install-row");
    if (!row) return;
    const installed =
      window.matchMedia?.("(display-mode: standalone)").matches || navigator.standalone === true;
    const iphone =
      /iPhone|iPad|iPod/.test(navigator.userAgent) ||
      (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
    const canPrompt = Boolean(installPrompt.event);
    row.classList.toggle("hidden", installed || !(canPrompt || iphone));
    $("about-install").classList.toggle("hidden", !canPrompt);
    $("about-install-note").textContent = canPrompt
      ? "Opens in its own window, with its own icon."
      : "On iPhone: tap Share, then Add to Home Screen.";
  };
  onSurface("settings-about", renderInstallRow);

  wire("about-install").addEventListener("click", async () => {
    const offered = installPrompt.event;
    if (!offered) return;
    installPrompt.event = null; // the event can be used once
    offered.prompt();
    await offered.userChoice.catch(() => {});
    renderInstallRow();
  });

  onSurface("settings-shortcuts", () => ($("pref-single-keys").checked = singleKeysOn()));

  onSurface("settings-privacy", () => {
    for (const button of document.querySelectorAll("#privacy-range [data-range]")) {
      button.addEventListener("click", () => {
        privacyRange = button.dataset.range;
        renderPrivacyRange();
      });
    }
  });

  async function applyEmbeddingBackend() {
    const backend = document.querySelector('input[name="emb-backend"]:checked')?.value;
    const model = $("embedding-model-select").value || null;
    if (!backend) return;
    // Guard the #1 misconfiguration: a chat model chosen as the search engine.
    if (backend === "ollama") {
      if (!model) {
        toast("Pick a model for search by meaning first, for example nomic-embed-text.", "info");
        return;
      }
      if (!looksLikeEmbeddingModel(model)) {
        const proceed = (await confirmDialog(
          `"${model}" doesn't look like a model for search by meaning. With a chat ` +
            "model, search by meaning will not work. Download and " +
            "pick one such as nomic-embed-text instead.\n\nApply anyway?"
        ));
        if (!proceed) return;
      }
    }
    const ok = (await confirmDialog(
      `Switching the search engine reads all ${allEntries.length} of your ` +
        "notes again. Notes and keyword search stay " +
        "available while it runs. Continue?"
    ));
    if (!ok) {
      // Backing out puts the saved backend back on screen, rather than leaving
      // a radio selected for a switch that never happened.
      clearEmbeddingBackendLatch();
      refreshModelStatus();
      return;
    }
    const was = modelStatus, choice = JSON.stringify({ backend, model: backend === "ollama" ? model : null });
    try {
      const switched = () => api("/models/embedding-backend", { method: "POST", body: choice });
      const body = await switched();
      clearEmbeddingBackendLatch(); // applied: polling may reflect it again
      refreshModelStatus();
      if (body?.reindex_started) offerEmbedSwitchUndo(body.message || "Switching the search model.", was, switched);
    } catch (error) {
      toast(error.message, true);
    }
  }

  // Let the status poll own the radios again. Called once a choice is applied,
  // and when the user backs out of applying it, otherwise a cancelled switch
  // would leave the radio showing a backend that was never saved, which is the
  // same lie in the opposite direction.
  function clearEmbeddingBackendLatch() {
    delete $("embedding-model-select").dataset.userChosen;
    for (const radio of document.querySelectorAll('input[name="emb-backend"]')) {
      delete radio.dataset.userChosen;
    }
  }

  // Heuristic: does this Ollama model look like it can produce embeddings?
  // Chat/generation models can't, Ollama answers /api/embed with 501, and
  // picking one by mistake is the #1 way people break the search engine.
  function looksLikeEmbeddingModel(name) {
    return /embed|minilm|bge|gte|e5|arctic/i.test(name || "");
  }

  //: The Skills pane's list, moved from skills.js on 2026-11-12 (the boot-script gzip
  //: cap): only the pane and a save after a gesture draw it, and `saveSkillList`'s call
  //: reaches it through its stand-in (`LAZY_ENTRY_POINTS`, app.js).
  function skillRow(skill) {
    const li = rowEdit.row(document.createElement("li"), skill.name);
    const row = document.createElement("div");
    row.className = "entry-meta skill-row";
    //: A title, a label and facts, not six pills of one weight (owner: "there
    //: is still missing distinguishing between titles that used to be
    //: badges"). The recipe is `.item-title`, `.item-label` and `.item-fact`
    //: in 07-whiteboard-misc.css, shared with the personas.
    row.appendChild(chip(skill.name, "item-title"));
    //: Yours is marked, the shipped ones are not: "Built-in" was a pill on every row of a list that is nearly all built in.
    if (!skill.builtin && !skill.folder) row.appendChild(chip("Yours", "item-label"));
    if (skill.folder) {
      const from = chip("From the skills folder", "item-label");
      from.title = `The file ${skill.file}; edit or delete it there`;
      row.appendChild(from);
    }
    if (skill.changes) row.appendChild(chip("ph:pencil-simple Changes notes", "item-fact item-writes"));
    if (skill.needs_larger_model) {
      const larger = chip("Needs a larger model", "item-fact");
      larger.title = skill.needs_larger_model;
      row.appendChild(larger);
    }
    if ((skill.steps || []).length) {
      row.appendChild(chip(nounCount(skill.steps.length, "step"), "item-fact"));
    }
    if ((skill.tools || []).length) {
      row.appendChild(chip(`${skill.tools.length} tools`, "item-fact"));
    }
    for (const item of skill.inputs || []) row.appendChild(chip(`Asks for ${item.name}`, "item-fact"));
    // Its own class, not `persona-preview`. That one is `white-space: nowrap`
    // with an ellipsis, which is right for a persona (one line of voice) and
    // wrong here: a skill's description is the only thing that says what it
    // *does*, and clipping it to the width left over after five chips showed
    // three words. Reported twice. It wraps onto its own line now.
    const note = document.createElement("span");
    note.className = "muted skill-blurb";
    note.textContent = skill.description || skill.prompt;
    row.appendChild(note);
    if (!skill.builtin && !skill.folder) {
      const actions = document.createElement("span");
      actions.className = "entry-actions";
      actions.appendChild(
        rowEdit.button(skill.name, () => skillEditor("edit", skill))
      );
      actions.appendChild(
        smallButton("Delete", "Remove this skill", async () => {
          if (!(await confirmDialog(`Delete the “${skill.name}” skill?`))) return;
          await saveSkillList(customSkills().filter((s) => s.name !== skill.name)).catch((error) => toast(error.message, true));
        })
      );
      li.append(row, actions);
    } else {
      li.appendChild(row);
    }
    return li;
  }

  async function renderSkillSettings() {
    const list = $("skill-list");
    if (!list) return loadSkills();
    showSkeletons(list, 3, "li");
    try {
      await loadSkills();
    } finally {
      clearSkeletons(list);
    }
    if (!loadSkills.saidFailed(list, "li", renderSkillSettings)) rowEdit.fill(list, allSkills().map(skillRow));
    $("skills-count").textContent = String(allSkills().length);
    renderSkillFolderLine();
    if (!$("skill-tool-list").children.length) skillEditor("blank", true);
    renderGuideSettings();
  }

  //: Where the skills folder is and which of its files did not load (B8): a file
  //: that is not in the list says why here rather than being silently absent.
  function renderSkillFolderLine() {
    const line = $("skill-folder-line");
    if (!line) return;
    const folder = skillsState.folder || {};
    line.textContent = folder.path
      ? `Skills folder: ${folder.path}. A Markdown file saved there is listed here without a restart.`
      : "";
    for (const problem of folder.problems || []) {
      const item = document.createElement("span");
      item.className = "skill-folder-problem";
      item.textContent = problem.file ? `${problem.file}: ${problem.message}.` : `${problem.message}.`;
      line.append(document.createElement("br"), item);
    }
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  // ---- read on every open, per pane (moved from openSettingsModal, L675) ----
  //
  // Each reads what can change while the window is closed. `openSettingsModal.refresh` runs it now for a pane
  // that is built and at the build for one that is not, so an open builds only the pane it shows (reading
  // these there built About, Data and Appearance on every first open). `onSurface` queues a function once.
  //: The build stamp (L-general-6), as the facts grid's values (L-ui-modernisation-36): the commit this server runs,
  //: when it started, and a read-only data folder said plainly, with the notebook's id (which copy answers). One object feeds the tiles and the copied text.
  let aboutFactsNow = [];

  function aboutFacts(health) {
    const started = health?.started_at ? new Date(health.started_at) : null;
    const startedText = started && !Number.isNaN(started.getTime())
      ? clockOptions.day(started, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit", ...clockOptions() })
      : "Not available right now";
    const motion = aboutMotionText();
    return [
      ["Version", health?.version ? String(health.version) : "Not available right now"],
      ["Address", `${location.host}${location.port ? "" : " (the default port)"}`],
      ["Build", health?.source_commit ? aboutBuild(health) : "Not available right now"],
      ["Running since", startedText],
      ["Data folder", health ? `${health.data_dir_writable === false ? "Read-only, so nothing new can be saved" : "Writable"}${health.data_dir_id ? `, notebook ${health.data_dir_id.slice(0, 12)}` : ""}` : "Not available right now"],
      ...(health?.update_failed ? [["Notebook update", "Did not finish at start. Restart Tessellate. The log has the detail (Settings, Logs)."]] : []),
      ["Companion motion", motion],
    ];
  }

  //: "26 Dec 2026, bdedd11": the day in words beside the commit, the commit alone where no day is known. Read as a
  //: local date (the parts), so no zone moves it.
  function aboutBuild({ source_commit: commit, source_date: day }) {
    const [y, m, d] = String(day || "").split("-").map(Number);
    const said = y ? clockOptions.day(new Date(y, m - 1, d), { day: "numeric", month: "short", year: "numeric" }) : "";
    return [said, commit.slice(0, 7)].filter(Boolean).join(", ");
  }

  function aboutMotionText() {
    if (typeof nameMarkBuddyMotion !== "function") return "Not available right now";
    const { mode, reason } = nameMarkBuddyMotion();
    const word = { full: "Moves freely", fades: "Fades only", still: "Stays still" }[mode];
    return `${word}${reason && NMB_MOTION_WHY[reason] ? `. ${NMB_MOTION_WHY[reason]}` : ""}`;
  }

  const ABOUT_FACT_IDS = { Version: "about-version", Address: "about-address", Build: "about-build", "Running since": "about-started", "Data folder": "about-data", "Companion motion": "about-motion" };

  async function refreshAboutPane() {
    //: The version alone: "46 entries loaded" was a debugging line (the
    //: client's cache size, drafts included) sitting beside the Health
    //: section's own count of the same thing, and the two disagreed.
    const aboutHealth = await apiJson("/health").catch(() => null);
    //: Where it is served from, read from the page itself so it is the address in use (the owner, 2026-11-07).
    let folder = "";
    const fill = () => {
      const facts = aboutFacts(aboutHealth);
      aboutFactsNow = facts;
      for (const [name, value] of facts) $(ABOUT_FACT_IDS[name]).textContent = value;
      if (folder) $("about-data").textContent = `${folder}\n${$("about-data").textContent}`;
      //: One Try again for every "Not available right now" the one read left; inside `fill`, which rewrites the tiles.
      if (!aboutHealth) $("about-version").append(" ", smallButton("ph:arrow-clockwise Try again", "Read this copy's details again", () => refreshAboutPane()));
    };
    fill();
    //: Where it is on disk, on the page only: Copy details goes into bug reports, and a path carries a person's name.
    apiJson("/storage", { silent: true }).then((storage) => ((folder = storage?.data_dir || ""), fill()), () => {});
    //: The motion line waits for the companion's file (`afterCharacters`), not a `typeof` that skipped it.
    afterCharacters(fill);
    $("pref-update-check").checked = Boolean(prefsCache?.update_check_enabled);
    $("pref-auto-update").checked = Boolean(prefsCache?.auto_update_enabled);
    $("pref-update-bar").checked = prefsCache?.show_update_bar !== false;
    $("pref-update-channel-main").checked = prefsCache?.update_channel === "main";
    $("pref-update-beta").checked = prefsCache?.update_beta === true;
    $("update-check-status").textContent = "Asks GitHub once, now.";
    $("update-apply-now").classList.toggle("hidden", !(checkForUpdate.last?.update_available && checkForUpdate.last.can_auto_apply));
    $("update-version-select").classList.add("hidden");
    $("update-install-version").classList.add("hidden");
    $("update-version-status").textContent = "Install a release by its number, newer or older.";
    refreshAboutDesktop(await desktopShell());
  }

  function refreshAboutDesktop(isDesktop) {
    for (const id of ["desktop-console-row", "desktop-console-hint", "desktop-tray-row", "desktop-tray-hint", "desktop-advanced-fold", "about-restart-row"]) {
      // Desktop-only: there is no console or tray in a browser tab, and a setting whose effect is
      // unreachable reads as broken. The restart row the same: /system/restart can only ever do something
      // in the packaged desktop app on Windows (the one platform _spawn_desktop knows how to relaunch), but
      // the gate is desktop-ness alone and the backend's own platform check is the final word, so a browser
      // tab never offers the button while a desktop build on macOS or Linux finds out when it tries.
      $(id).classList.toggle("hidden", !isDesktop);
    }
    if (!isDesktop) return;
    $("pref-show-console").checked = Boolean(prefsCache?.show_console_on_startup);
    // Defaults to on, and `?? true` rather than `Boolean(...)` matters: an
    // install that has never touched this has no stored value, and Boolean()
    // of undefined would render the default as off.
    $("pref-close-to-tray").checked = prefsCache?.close_to_tray ?? true;
    //: Off unless chosen: a second launch brings the open window forward.
    $("pref-new-window-on-launch").checked = Boolean(prefsCache?.new_window_on_launch);
  }

  //: The companion's switch is a stored preference the desktop app reads, so it is set from
  //: any tab on this computer, not only from the desktop window (the owner, 2026-11-04: "the
  //: atlas desktop comnpanion toggle is gone??", INBOX 1631). Another device has no say in
  //: what this computer's desktop shows, so it has no row. Outside the desktop window a line
  //: says when it takes effect. Built here, not in index.html, so the boot document's
  //: element count (tests/test_boot_diet3.py) and the shared scope's name count do not grow.
  async function refreshCompanionRow() {
    const isDesktop = await desktopShell();
    //: Off unless chosen: the corner companion only shows once it is turned on.
    if (isDesktop) $("pref-desktop-companion").checked = Boolean(prefsCache?.desktop_companion);
    const onThisComputer = isDesktop || (await healthFacts())?.this_computer !== false;
    $("desktop-companion-row").classList.toggle("hidden", !onThisComputer);
    const companionHelp = $("desktop-companion-help");
    let companionNote = document.getElementById("desktop-companion-note");
    if (isDesktop || !onThisComputer) return companionNote?.remove();
    if (companionNote) return;
    companionNote = document.createElement("p");
    companionNote.id = "desktop-companion-note";
    companionNote.className = "muted";
    companionNote.textContent = "The companion shows on the desktop while the desktop app runs with its window minimised or in the tray; set it here or there.";
    companionHelp.after(companionNote);
  }

  async function refreshExportsPane() {
    const isDesktop = await desktopShell();
    $("open-exports-row").classList.toggle("hidden", !isDesktop);
    $("export-save-dir-row").classList.toggle("hidden", !isDesktop);
    //: The exports list is for every shell, not only the desktop: on a browser
    //: tab it is the only way back to a file the app saved (INBOX 159).
    renderExportsList();
    if (isDesktop) $("pref-export-dir").value = prefsCache?.export_save_dir || "";
  }

  //: Copy details: the same facts the tiles show, one per line, for a bug report (L-ui-modernisation-36).
  wire("about-copy-details").addEventListener("click", async (event) => {
    const lines = ["Tessellate", ...aboutFactsNow.map(([name, value]) => `${name}: ${value}`), "Licence: GNU Affero General Public License v3"];
    if (await copyToClipboard(lines.join("\n"), event.currentTarget)) toast(voiceLine("done", "Copied the details"));
    else toast(voiceLine("failed", "copy the details", "select the tiles and copy them by hand"), "info");
  });

  const OPEN_REFRESH = [
    ["settings-about", refreshAboutPane],
    ["settings-appearance", refreshCompanionRow],
    ["settings-data", refreshExportsPane],
    // Rebuilt each open rather than once at startup: the list reflects saved
    // preferences, and those can change from another window or a restore.
    ["settings-appearance", renderStatusBarSettings],
    // Re-read every open, not cached: the panel shows what the *currently
    // selected* model recommends, and changing the chat model is the most likely
    // reason to come back here.
    ["settings-models", loadSamplingSettings],
    ["settings-about", loadChangelog],
    //: After the paint that shows the window, not in the click: its box check took the first layout (L-general-550, 26-41ms at 4x).
    ["settings-about", () => afterFrames(() => setTimeout(() => drawAboutEmblem(), 0))],
  ];
  openSettingsModal.refresh = () => {
    for (const [pane, run] of OPEN_REFRESH) onSurface(pane, run);
  };
  //: The About page's emblem is in its own pane (L675), built on first open and parked on close, which
  //: releases its art: drawn at each open of About (`OPEN_REFRESH`) when the holder has none. On the
  //: "settings" surface it ran before the pane existed, so About showed no logo (the owner, 2026-12-07).
  function drawAboutEmblem() {
    const holder = document.getElementById("about-emblem");
    if (holder && !holder.querySelector(".emblem-art")) renderEmblemWhenShown(holder, 64, true);
  }

  // ---- writing guides (L-chat-842) ----
  //
  // The person's own guides are the `writing_guides` preference, so a save or a delete goes through
  // PUT /preferences and Settings' history undoes it. A built-in's edit is saved as one of its name,
  // which replaces it; Reset deletes that copy and the built-in is back. Editing is in the row (row-edit.js).
  async function saveGuides(list) {
    if (!guidesNow.read) throw new Error(voiceLine("failed", "read your writing guides, so nothing was changed"));
    prefsCache = await apiJson("/preferences", { method: "PUT", body: JSON.stringify({ writing_guides: list }) });
    await renderGuideSettings();
  }

  //: Read from GET /guides at each draw, not from `prefsCache`, so a save never writes back a stale list.
  let guidesNow = { guides: [], shipped: new Set() };

  function ownGuides() {
    return guidesNow.guides.filter((g) => !g.builtin).map(({ builtin, ...g }) => g);
  }

  const sameName = (one, other) => one.toLowerCase() === other.toLowerCase();

  function editGuide(guide) {
    //: A built-in keeps its name: the name is what makes the saved copy an edit of it.
    const shipped = guidesNow.shipped.has(guide.name.toLowerCase());
    const others = guidesNow.guides.filter((g) => g !== guide).map((g) => g.name);
    rowEdit.open({
      list: $("guide-list"),
      key: guide.name,
      label: `the “${guide.name}” guide`,
      title: `Edit ${guide.name}`,
      fields: [
        ...(shipped ? [] : [{ name: "name", label: "Name", value: guide.name, max: 40, required: "A guide needs a name." }]),
        { name: "when", label: "Words that suggest it, with commas", value: guide.when, max: 200 },
        { name: "body", label: "How the answer should be laid out", value: guide.body, rows: 4, max: 2000, required: "Say what the guide asks for." },
        { name: "examples", label: "Examples of the form (optional)", value: guide.examples, rows: 2, max: 2000 },
        { name: "use_examples", label: "Send the examples too: better on small models, and they take more room", value: guide.use_examples, check: true },
      ],
      check: ({ name }) => name && rowEdit.taken("guide", name, others) && [rowEdit.taken("guide", name, others), "name"],
      save: (now) => {
        const next = { ...guide, name: guide.name, ...now };
        delete next.builtin;
        const before = ownGuides();
        const at = before.findIndex((g) => sameName(g.name, guide.name));
        return saveGuides(at < 0 ? [...before, next] : before.with(at, next)).then(() => ({ key: next.name }));
      },
    });
  }

  //: The person's version of a shipped guide goes for good, so it is asked first.
  async function resetGuide(guide, drop) {
    const items = [{ key: "edit", label: `Your version of ${guide.name}`, detail: guide.when ? `Offered for: ${guide.when}` : "" }];
    const picked = await askReset("Reset guide", items, { note: "Turn off to keep your version." });
    if (picked) await drop();
  }

  function guideRow(guide) {
    const li = rowEdit.row(document.createElement("li"), guide.name);
    const row = document.createElement("div");
    row.className = "entry-meta skill-row"; // the skills list's anatomy
    row.appendChild(chip(guide.name, "item-title"));
    if (!guide.builtin) row.appendChild(chip("Yours", "item-label"));
    if (guide.use_examples && guide.examples) row.appendChild(chip("With examples", "item-fact"));
    const when = document.createElement("span");
    when.className = "muted skill-blurb";
    when.textContent = guide.when ? `Offered for: ${guide.when}` : "Attached by hand only";
    row.appendChild(when);
    const actions = document.createElement("span");
    actions.className = "entry-actions";
    actions.appendChild(rowEdit.button(guide.name, () => editGuide(guide)));
    if (!guide.builtin) {
      const word = guidesNow.shipped.has(guide.name.toLowerCase()) ? "Reset" : "Delete";
      const drop = () =>
        saveGuides(ownGuides().filter((g) => !sameName(g.name, guide.name)))
          .then(() => ($("guide-status").textContent = `${guide.name}: ${word === "Reset" ? "back to the built-in" : "deleted"}.`))
          .catch((error) => toast(error.message, true));
      actions.appendChild(smallButton(word, `${word} the ${guide.name} guide`, word === "Reset" ? () => resetGuide(guide, drop) : drop));
    }
    li.append(row, actions);
    return li;
  }

  async function renderGuideSettings() {
    const list = $("guide-list");
    if (!list) return;
    const got = await apiJson("/guides").catch(() => null);
    if (!got) {
      guidesNow.read = false;
      const failed = document.createElement("li");
      list.replaceChildren(failed);
      return surfaceFailed(failed, "your writing guides", renderGuideSettings);
    }
    const { guides = [], builtin_names: shipped = [] } = got;
    guidesNow = { guides, shipped: new Set(shipped.map((n) => n.toLowerCase())), read: true };
    rowEdit.fill(list, guides.map(guideRow));
  }

  wire("guide-save").addEventListener("click", () => {
    const guide = {
      name: $("guide-name").value.trim(),
      when: $("guide-when").value.trim(),
      body: $("guide-body").value.trim(),
      examples: $("guide-examples").value.trim(),
      use_examples: $("guide-use-examples").checked,
    };
    const status = $("guide-status");
    const wrong = !guide.name || !guide.body ? "A guide needs a name and what it asks for." : rowEdit.taken("guide", guide.name, guidesNow.guides.map((g) => g.name));
    status.classList.toggle("error", Boolean(wrong));
    if (wrong) return (status.textContent = wrong);
    saveGuides([...ownGuides(), guide]).then(
      () => {
        for (const id of ["guide-name", "guide-when", "guide-body", "guide-examples"]) $(id).value = "";
        $("guide-use-examples").checked = false;
        status.textContent = `Added “${guide.name}”.`;
      },
      (error) => (status.classList.add("error"), (status.textContent = error.message))
    );
  });

  Object.assign(window, { renderSkillSettings });
})();
