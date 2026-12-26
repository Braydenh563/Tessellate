// Settings, Packages: the optional extras, their bundles, and acting on
// several at once (INBOX 595). Loaded when the section opens (settings.js
// calls `renderExtras`, a stand-in in app.js's LAZY_ENTRY_POINTS until this
// file arrives), so none of it is in the boot scripts.
//
// Each extra is a feature the app already offers and cannot run: the
// microphone buttons need faster-whisper, the desktop window needs pywebview,
// search by meaning needs fastembed. The catalogue is the
// **server's**, and every install is chosen by id from an allowlist there:
// the client never sends a package name. See `core/extras.py` for why that
// is the whole security property; a bundle is a list of those same ids,
// resolved on the server.
//
// The owner, 2026-10-05: "should we bundle multiple packages together for
// bulk download ... with the ability to install/uninstall/reinstall
// individual ones or in bulk??" So, from the top: Bundles (one row each,
// Install for what is missing, the rest behind its ⋯), then every package as
// a row with a tick (the selection bar acts on what is ticked: the recipe
// index's "bar of actions for the things you have selected") and its own ⋯
// (Reinstall, Remove; DESIGN.md's `kebabMenu`).

//: This screen's state, one object (tests/test_global_scope_ratchet.py).
//: `selected` survives the poll's redraw; `bulkSeen` is set once a bulk action was started or
//: seen running from this screen, so the last one's outcomes are shown to the person who asked
//: for them and not, stale, to someone opening Settings a day later.
(() => {
  const packagesUi = { poll: null, selected: new Set(), bulkSeen: false, body: null, status: null };

  // Poll only while something is running, and only while the panel is open.
  function packagesPollAgain(body) {
    clearTimeout(packagesUi.poll);
    if (!(body.running || body.model_downloading) || !settingsModalOpen() || currentSettingsSection !== "extras") return;
    packagesUi.poll = setTimeout(renderExtras, 1500);
  }

  //: Two empty boxes read as "nothing here". Rows already drawn stay.
  function packagesFailed() {
    if (packagesUi.body) return;
    const failed = document.createElement("li");
    failed.className = "empty-state";
    $("extras-bundles").replaceChildren(failed);
    surfaceFailed(failed, "the packages", renderExtras);
  }

  //: What Run does with each kind of code file, in the server's own lines (`core/runtable.py`), so a package's row
  //: and this list never disagree. Read once: it changes only with the app.
  async function packagesRunTypes() {
    const list = $("run-types-list");
    if (!list || list.firstChild) return;
    const body = await apiJson("/documents/file-types", { silent: true }).catch(() => null);
    if (!body?.run_summary) {
      //: A heading over nothing reads as "nothing can be run".
      const failed = document.createElement("li");
      list.replaceChildren(failed);
      surfaceFailed(failed, "what Run can do", () => { list.replaceChildren(); packagesRunTypes(); });
      return;
    }
    list.replaceChildren(...body.run_summary.map((line) => Object.assign(document.createElement("li"), { textContent: line })));
  }

  async function renderExtras() {
    const list = $("extras-list");
    if (!list) return;
    //: Skeleton rows until the catalogue answers (INBOX 596): only into an empty list, never over the rows of
    //: a running install. As many as the catalogue had, so what lands pushes nothing down (K21).
    showSkeletons(list, packagesUi.body?.extras.length || 12, "li");
    packagesRunTypes();
    const body = await apiJson("/extras", { silent: true }).catch(() => null);
    clearSkeletons(list);
    if (!body) return packagesFailed();
    packagesUi.body = body;
    const bulk = body.bulk || { items: [], running: false };
    if (bulk.running) packagesUi.bulkSeen = true;
    //: A tick on a package that is no longer in the catalogue cannot be acted on.
    const known = new Set(body.extras.map((extra) => extra.id));
    for (const id of [...packagesUi.selected]) if (!known.has(id)) packagesUi.selected.delete(id);

    //: The poll redraws every row; the focus goes back to the control that had
    //: it (a tick, a bundle's Install), so a keyboard user is not thrown to
    //: the top of the page every second and a half.
    const focusKey = document.activeElement?.dataset?.packagesFocus || "";

    packagesRenderBundles(body);
    packagesPaintRows(list, body);
    packagesSyncBar();

    if (focusKey) document.querySelector(`[data-packages-focus="${CSS.escape(focusKey)}"]`)?.focus();

    packagesShowStatus(list, body);
    packagesPollAgain(body);

    // The model-size choice only means anything once faster-whisper is
    // actually there to load one.
    const voiceExtra = body.extras.find((e) => e.id === "voice");
    //: A fresh read, not the cached one: other surfaces leave `prefsCache` holding a few keys
    //: (desk-companion.js). The three option rows are on screen whether or not faster-whisper
    //: is installed (only the size picker waits for it), so they read the saved values either
    //: way: unfilled, the skip switch showed off over a saved on (L-ui-modernisation-82).
    prefsCache = (await apiJson("/preferences").catch(() => null)) || prefsCache;
    $("voice-skip-silence").checked = prefsCache?.voice_skip_silence ?? true;
    $("voice-language-select").value = prefsCache?.voice_language || "";
    $("voice-vocabulary").value = prefsCache?.voice_vocabulary || "";
    const wrap = $("voice-model-wrap");
    if (wrap) {
      wrap.classList.toggle("hidden", !voiceExtra?.installed);
      $("voice-model-state")?.classList.toggle("hidden", !voiceExtra?.installed);
      if (voiceExtra?.installed) {
        $("voice-model-select").value = prefsCache?.voice_model || "base";
        voiceModelsWire();
        voiceModelsPaint();
      }
    }
  }

  // --- dictation model sizes (B61) ----------------------------------------------
  //
  // A size is fetched the first time it is used, not when it is chosen, so the
  // choice itself downloads nothing; but nothing said so, nor which sizes were
  // already here, nor how to get one off the disk. `GET /voice/status` knows
  // (`models`), `DELETE /voice/models/<size>` removes one.

  const voiceModels = { states: {}, wired: false };

  const VOICE_SIZE_NAMES = { tiny: "Tiny", base: "Base", small: "Small", medium: "Medium" };

  async function voiceModelsPaint() {
    const select = $("voice-model-select");
    if (!select) return;
    const status = await apiJson("/voice/status", { silent: true }).catch(() => null);
    if (!status || !status.models) return;
    voiceModels.states = status.models;
    for (const option of select.options) {
      const state = voiceModels.states[option.value];
      option.dataset.base = option.dataset.base || option.textContent;
      const mark = !state ? "" : state.installed ? " (on this computer)" : ` (${state.approx} to download)`;
      if (option.textContent !== option.dataset.base + mark) option.textContent = option.dataset.base + mark;
    }
    const size = select.value;
    select.dataset.chosen = prefsCache?.voice_model || "base"; // the saved size, not one still being confirmed
    const state = voiceModels.states[size];
    const name = VOICE_SIZE_NAMES[size] || size;
    $("voice-model-note").textContent = !state
      ? ""
      : state.installed
        ? `${name} is on this computer (${formatFileSize(state.bytes)}).`
        : `${name} is not on this computer yet. It downloads (${state.approx}) the first time you dictate with it, so that needs a connection.`;
    $("voice-model-remove").classList.toggle("hidden", !state?.installed);
  }

  function voiceModelsWire() {
    if (voiceModels.wired) return;
    voiceModels.wired = true;
    const select = $("voice-model-select");

    let reverting = false;
    select.addEventListener("change", async () => {
      if (reverting) return;
      const size = select.value;
      const state = voiceModels.states[size];
      const name = VOICE_SIZE_NAMES[size] || size;
      //: Choosing a size that is not here is the moment a download is committed
      //: to (it happens at the first dictation), so ask now and let a change of
      //: mind cost nothing.
      if (state && !state.installed) {
        const ok = await confirmDialog(
          `Use the ${name} dictation model?\n\nIt is not on this computer. It downloads (${state.approx}) the first time you dictate with it. Nothing downloads until then.`,
          { confirmLabel: "Use it", danger: false }
        );
        if (!ok) {
          select.value = select.dataset.chosen || "base";
          reverting = true;
          select.dispatchEvent(new Event("change"));
          reverting = false;
          voiceModelsPaint();
          return;
        }
      }
      select.dataset.chosen = size;
      await setPreference("voice_model", size);
      voiceModelsPaint();
    });
    $("voice-model-remove").addEventListener("click", async () => {
      const size = select.value;
      const name = VOICE_SIZE_NAMES[size] || size;
      const state = voiceModels.states[size];
      const ok = await confirmDialog(
        `Remove the ${name} dictation model?\n\nIt frees ${formatFileSize(state?.bytes || 0)}. It downloads again the next time you dictate with it.`,
        { confirmLabel: "Remove" }
      );
      if (!ok) return;
      try {
        const done = await apiJson(`/voice/models/${encodeURIComponent(size)}`, { method: "DELETE" });
        toast(done.message);
      } catch (error) {
        toast(error.message || voiceLine("failed", "remove that model"), true);
      }
      voiceModelsPaint();
    });
  }

  //: Redraw the rows in place (INBOX 1776, the owner: "while installing a
  //: package, the scroll jumps up and down or bumps a little"). Every poll used
  //: to rebuild every row, and the OCR row's language picker fetches its
  //: content after it is mounted, so each rebuild collapsed that row and
  //: regrew it (228px, 234px, 228px: scrollHeight moved by 6px every tick,
  //: measured). A row whose state is unchanged is kept as it is; the one
  //: installing only has its step text swapped; a changed row replaces itself.
  function packagesRowKey(extra, body) {
    const { step, fraction, ...rest } = extra;
    const item = packagesUi.bulkSeen && !body.bulk?.running ? (body.bulk?.items || []).find((row) => row.id === extra.id) : null;
    return JSON.stringify([rest, Boolean(body.running), Boolean(body.offline_lock), item]);
  }

  //: A download knows its bytes, so its bar is a real fraction (0 to 1, from
  //: `/extras`); pip does not, so a bar with no value stays the moving one.
  function packagesSetBar(bar, fraction) {
    if (!bar) return;
    if (typeof fraction === "number" && fraction >= 0 && fraction <= 1) {
      bar.max = 1;
      bar.value = fraction;
      bar.title = `${Math.round(fraction * 100)}%`;
    } else {
      bar.removeAttribute("value");
      bar.removeAttribute("title");
    }
  }

  function packagesPaintRows(list, body) {
    const old = new Map([...list.children].map((li) => [li.id, li]));
    const rows = body.extras.map((extra) => {
      const key = packagesRowKey(extra, body);
      const kept = old.get(`extra-row-${extra.id}`);
      if (kept && kept._packagesKey === key) {
        if (extra.installing) {
          kept.querySelector(".extras-install-progress-text").textContent = extra.step || "Installing…";
          packagesSetBar(kept.querySelector(".extras-install-progress-bar"), extra.fraction);
        }
        const pick = kept.querySelector(".extras-pick");
        if (pick) pick.checked = packagesUi.selected.has(extra.id);
        return kept;
      }
      const fresh = packagesRow(extra, body);
      fresh._packagesKey = key;
      return fresh;
    });
    const same = rows.length === list.children.length && rows.every((li, i) => list.children[i] === li || list.children[i].id === li.id);
    if (same) rows.forEach((li, i) => { if (list.children[i] !== li) list.children[i].replaceWith(li); });
    else list.replaceChildren(...rows);
  }

  //: Which package the status line and pip's log are about: the one a bulk
  //: action has in hand, the last of a finished bulk action, else the single
  //: install's (`installing`, or `last` once it has ended).
  function packagesStatusRow(body) {
    const bulk = body.bulk || {};
    const items = bulk.items || [];
    if (bulk.running) return items.find((item) => item.outcome === "running")?.id || "";
    if (packagesUi.bulkSeen && bulk.message) return items[items.length - 1]?.id || "";
    return body.installing || body.last || "";
  }

  //: The status line and the log say how the install in hand went, so they sit
  //: **under that package's row** (INBOX 1777, the owner's screenshot: the
  //: Speaker labels "installed" line and "What pip is doing" under the Live
  //: captions row, the last one, which they were not about). With nothing to
  //: say, or no row to say it under, they go back after the list. A repaint
  //: that replaces a row takes them with it; they are held in `packagesUi`
  //: because `$()` cannot find a detached node.
  function packagesShowStatus(list, body) {
    const ui = packagesUi;
    ui.status ||= { line: $("extras-status"), wrap: $("extras-log-wrap"), log: $("extras-log") };
    const { line, wrap, log } = ui.status;
    line.textContent = packagesStatusLine(body);
    wrap.classList.toggle("hidden", !body.log.length);
    log.textContent = body.log.join("\n");
    const row = line.textContent || body.log.length ? document.getElementById(`extra-row-${packagesStatusRow(body)}`) : null;
    const host = row && list.contains(row) ? row : null;
    const parent = host || list.parentElement;
    if (line.parentElement === parent && wrap.parentElement === parent) return;
    if (host) host.append(line, wrap);
    else list.after(line, wrap);
  }

  //: The line under the list: a bulk action's place in its list and the
  //: package in hand, or how it ended; otherwise the single install's step.
  function packagesStatusLine(body) {
    const bulk = body.bulk || {};
    if (bulk.running) {
      const now = (bulk.items || []).find((item) => item.outcome === "running");
      const place = `${Math.min(bulk.done + 1, bulk.total)} of ${bulk.total}`;
      return now ? `${place}: ${now.label}. ${body.step || ""}`.trim() : `${place}.`;
    }
    if (packagesUi.bulkSeen && bulk.message) return bulk.message;
    if (body.running) return body.step;
    if (body.outcome === "completed") return `${body.step}`;
    if (body.outcome === "failed") return `Install failed. ${body.step}`;
    return "";
  }

  //: What a package can have done to it now, for the bar and the bundles.
  function packagesCan(extra, action) {
    if (extra.installing || extra.queued) return false;
    //: What came with the app is not installed or fetched in bulk: only a copy
    //: the person fetched themselves can go (LEDGER 2900).
    if (extra.bundled && action !== "uninstall") return false;
    if (action === "install") return !extra.installed && !extra.unavailable;
    if (action === "reinstall") return extra.installed && !extra.unavailable;
    //: The packaged app keeps its own desktop window (INBOX 904 B27).
    return extra.installed && extra.removable !== false;
  }

  // --- bundles -----------------------------------------------------------------

  function packagesRenderBundles(body) {
    const host = $("extras-bundles");
    if (!host) return;
    const byId = new Map(body.extras.map((extra) => [extra.id, extra]));
    host.replaceChildren(
      ...(body.bundles || []).map((bundle) => {
        const members = bundle.extras.map((id) => byId.get(id)).filter(Boolean);
        const installed = members.filter((extra) => extra.installed).length;
        const missing = members.filter((extra) => packagesCan(extra, "install"));
        const li = document.createElement("li");
        li.className = "extras-row extras-bundle";
        li.id = `extras-bundle-${bundle.id}`;

        const head = document.createElement("div");
        head.className = "entry-meta";
        const title = document.createElement("span");
        title.className = "entry-title";
        const name = document.createElement("strong");
        name.textContent = bundle.label;
        title.append(
          name,
          chip(
            `${installed === members.length ? "ph:check-circle " : ""}${installed} of ${members.length} installed`,
            installed === members.length ? "item-label is-ok" : "item-label"
          )
        );
        head.appendChild(title);

        const actions = document.createElement("span");
        actions.className = "entry-actions";
        if (missing.length && !body.running) {
          const install = smallButton(
            "ph:download-simple Install",
            `Install the ${missing.length === 1 ? "missing package" : `${missing.length} missing packages`} of ${bundle.label}`,
            () => packagesBulk("install", missing, bundle.id)
          );
          install.dataset.packagesFocus = `bundle-install-${bundle.id}`;
          actions.appendChild(install);
        }
        const reinstallable = members.filter((extra) => packagesCan(extra, "reinstall"));
        const removable = members.filter((extra) => packagesCan(extra, "uninstall"));
        const busy = "Wait for the install in hand to finish.";
        actions.appendChild(
          kebabMenu(
            [
              {
                label: "ph:check-square Select its packages",
                //: And takes you to them (INBOX 695, the owner: "it didn
                //: navigate scroll me to them"): the bundle's first package
                //: row, centred, its tick focused, and a line saying how many.
                run: async () => {
                  const picked = members.filter((extra) => (!extra.unavailable || extra.installed) && (!extra.bundled || extra.own_copy));
                  for (const extra of picked) packagesUi.selected.add(extra.id);
                  await renderExtras();
                  const row = picked.length ? document.getElementById(`extra-row-${picked[0].id}`) : null;
                  row?.scrollIntoView({ block: "center", behavior: reducedMotionWanted() ? "auto" : "smooth" });
                  row?.querySelector(".extras-pick")?.focus({ preventScroll: true });
                  toast(`Selected ${nounCount(picked.length, "package")}.`, "info");
                },
              },
              {
                label: "ph:arrow-clockwise Reinstall all",
                disabled: body.running || !reinstallable.length,
                title: body.running ? busy : reinstallable.length ? "" : "Nothing here is installed yet.",
                run: () =>
                  body.running || !reinstallable.length
                    ? toast(body.running ? busy : "Nothing here is installed yet.", "info")
                    : packagesBulk("reinstall", reinstallable, bundle.id),
              },
              {
                label: "ph:trash Remove all",
                danger: true,
                disabled: body.running || !removable.length,
                title: body.running ? busy : removable.length ? "" : "Nothing here is installed yet.",
                run: () =>
                  body.running || !removable.length
                    ? toast(body.running ? busy : "Nothing here is installed yet.", "info")
                    : packagesBulk("uninstall", removable, bundle.id),
              },
            ],
            `More for ${bundle.label}`)
        );
        head.appendChild(actions);
        li.appendChild(head);

        const about = document.createElement("p");
        about.className = "muted extras-enables";
        about.textContent = bundle.about;
        const more = packagesMore();
        more.append(about);
        //: The names people read, and only a few: the languages bundle listed forty raw model ids. One package
        //: needs no list: the bundle is that package.
        const names = members.map((extra) => extra.label || extra.id);
        if (names.length > 1) {
          const meta = document.createElement("p");
          meta.className = "muted small";
          meta.textContent = names.length > 4 ? `${names.slice(0, 3).join(", ")} and ${names.length - 3} more` : names.join(", ");
          more.append(meta);
        }
        li.append(more);
        //: No Install above when every missing package cannot be installed in one click: say so (W24).
        //: The package's own reason, as a line of the card and not in the head's action column: there a long reason
        //: ran nowrap off the card and squeezed the name to "A" over "I" (L-ui-modernisation-411).
        if (!missing.length && members.some((extra) => extra.unavailable && !extra.installed)) {
          const why = document.createElement("p");
          why.className = "muted extras-caveat";
          setLabel(why, `ph:traffic-cone ${members.find((extra) => extra.unavailable && !extra.installed).unavailable}`);
          li.appendChild(why);
        }

        //: Where each of its packages is in the bulk action in hand (INBOX 696,
        //: the owner: "it just stayed as the 2/3 packages I had installed until
        //: it just suddenly updated, there was no progress indicator"): a bar
        //: over the packages, then one line each, waiting, installing, done.
        //: **Under the bundle pressed, and nowhere else** (the owner, 2026-10-10:
        //: "I pressed install on the documents package and the progress bars
        //: appeared for the vision package"). Read scanned PDFs is in both
        //: bundles, so Vision drew a bar and a "waiting" row for Documents'
        //: install. A bundle's own Install, Reinstall or Remove all owns the
        //: whole action; one started from the selection bar shows each
        //: package under the first bundle that holds it.
        const bulk = body.bulk || {};
        const shownIn = (id) => packagesUi.bulkBundle || (body.bundles || []).find((each) => each.extras.includes(id))?.id;
        const mine = (bulk.items || []).filter((item) => bundle.extras.includes(item.id) && shownIn(item.id) === bundle.id);
        if (mine.length && (bulk.running || packagesUi.bulkSeen)) {
          if (bulk.running) li.appendChild(taskTotalBar(mine, bundle.label, (body.extras || []).find((each) => each.installing)?.fraction));
          li.appendChild(taskSteps(mine, { bars: false }));
        }
        return li;
      })
    );
  }

  // --- one row per package -----------------------------------------------------

  //: A row's tick, or null. **No tick on a row that cannot be installed**
  //: (INBOX 1777, the owner's screenshot: an empty square on "Live captions"
  //: beside a greyed Install): a tick offers the selection bar's actions on
  //: the row, and there are none.
  function packagesPick(extra) {
    if (extra.unavailable && !extra.installed) return null;
    if (extra.bundled && !extra.own_copy) return null;
    const pick = document.createElement("input");
    pick.type = "checkbox";
    pick.className = "extras-pick select-check";
    pick.checked = packagesUi.selected.has(extra.id);
    pick.disabled = Boolean(extra.installing || extra.queued);
    pick.setAttribute("aria-label", `Select ${extra.label}`);
    pick.dataset.packagesFocus = `pick-${extra.id}`;
    pick.addEventListener("change", () => {
      if (pick.checked) packagesUi.selected.add(extra.id);
      else packagesUi.selected.delete(extra.id);
      packagesSyncBar();
    });
    return pick;
  }

  //: A closed "Details" fold below 600px, open above it (set once, when the row is drawn).
  function packagesMore() {
    const more = document.createElement("details");
    more.className = "extras-more";
    more.open = !matchMedia("(max-width: 599.98px)").matches;
    const summary = document.createElement("summary");
    summary.textContent = "Details";
    more.append(summary);
    return more;
  }

  //: On this computer: installed, or part of the app (even turned off).
  const packagesHere = (extra) => Boolean(extra.installed || extra.bundled);

  // The state, beside the name. "Installed" means it works (OCR counts Tesseract too, core/extras.py).
  function packagesHereChip(extra) {
    if (extra.off) return chip("ph:minus-circle Turned off", "item-label");
    if (extra.damaged) return chip("ph:warning Files missing", "item-label");
    if (extra.bundled) return chip("ph:check-circle Comes with the app", "item-label is-ok");
    return chip("ph:check-circle Installed", "item-label is-ok");
  }

  function packagesRow(extra, body) {
    const li = document.createElement("li");
    li.className = "extras-row";
    //: So a feature that needs this extra can open Settings at its row (Run
    //: on a .py document opens `extra-row-pyodide`).
    li.id = `extra-row-${extra.id}`;

    const head = document.createElement("div");
    head.className = "entry-meta";
    // The name and its state chip are one flex item, the actions the other
    // (INBOX 107c): the title is the column that shrinks and wraps, so the
    // actions stay on the name's line at every width above the phone.
    const title = document.createElement("span");
    title.className = "entry-title";
    //: The tick sits in the title column, before the name, so it never adds a
    //: column the row's layout would have to fit; the two are one group
    //: (`.extras-name`) so the name wraps beside its tick rather than under it
    //: (measured at 390 without it: the tick alone on a line, the name below).
    const name = document.createElement("strong");
    appName.put(name, extra.says);
    const named = document.createElement("span");
    named.className = "extras-name";
    const pick = packagesPick(extra);
    if (pick) named.append(pick);
    named.append(name);
    title.append(named);
    head.appendChild(title);

    const actions = document.createElement("span");
    actions.className = "entry-actions";
    if (extra.installing) {
      const busy = document.createElement("div");
      busy.className = "muted extras-install-progress";
      const text = document.createElement("span");
      text.className = "extras-install-progress-text";
      text.textContent = extra.step || "Installing…";
      const bar = document.createElement("progress");
      bar.className = "task-progress extras-install-progress-bar";
      packagesSetBar(bar, extra.fraction);
      busy.append(text, bar);
      actions.appendChild(busy);
    } else if (extra.queued) {
      //: Waiting its turn (a bulk action, or pressed during an install): said beside the name, with no
      //: button, since one would only be refused.
      title.appendChild(chip("ph:hourglass-medium Waiting", "item-label"));
    } else if (packagesHere(extra)) {
      title.appendChild(packagesHereChip(extra));
      actions.appendChild(packagesRowMenu(extra, body));
    } else if (extra.unavailable) {
      //: No Install at all on a row that cannot be installed (L-ui-modernisation-411, the owner: a chip and an
      //: Install button said two things); the chip says it and the reason is under the row.
      //: A computer the engine has no build for will not get one by waiting.
      title.appendChild(extra.no_build ? chip("ph:prohibit Not for this computer", "item-label extras-soon") : chip("ph:hourglass Not ready yet", "item-label extras-soon"));
    } else {
      const install = smallButton("ph:download-simple Install", `Install ${extra.label}`, () => packagesInstallOne(extra));
      if (body.running) install.title = "Installs after the current one.";
      actions.appendChild(install);
    }
    head.appendChild(actions);
    li.appendChild(head);

    const enables = document.createElement("p");
    enables.className = "muted extras-enables";
    enables.textContent = extra.enables;
    //: On a phone the description and facts fold under a "Details" line: 29 rows of 300px made Extras 12,557px
    //: tall (L-ui-modernisation-372). Open at desktop widths, where they cost a line or two.
    const more = packagesMore();
    more.append(enables);

    //: Installed, the row says what is there: its version and the size of its
    //: own files (never its dependencies', core/extras.footprint). Before,
    //: what it will cost to fetch.
    const meta = document.createElement("p");
    meta.className = "muted extras-meta";
    const facts = packagesHere(extra)
      ? [extra.packages.join(", "), extra.version ? `version ${extra.version}` : "", extra.disk_bytes ? `${formatFileSize(extra.disk_bytes)} on disk` : ""]
      : [extra.packages.join(", "), extra.size];
    meta.textContent = [...facts, extra.licence].filter(Boolean).join(" · ");
    more.append(meta);
    li.appendChild(more);

    //: How it ended in the bulk action this screen started: a failure or a
    //: skip in its own words, under the row it is about.
    const item = packagesUi.bulkSeen && !body.bulk?.running ? (body.bulk?.items || []).find((row) => row.id === extra.id) : null;
    if (item && item.message && item.outcome !== "completed") {
      const outcome = document.createElement("p");
      outcome.className = `muted extras-caveat extras-outcome is-${item.outcome}`;
      const icon = { failed: "ph:warning", skipped: "ph:minus-circle", cancelled: "ph:stop-circle" }[item.outcome] || "ph:info";
      setLabel(outcome, `${icon} ${item.message}`);
      li.appendChild(outcome);
    }

    //: The language choice (ocr-engine.js); the buttons stay this row's own.
    if (extra.id === "ocr" && extra.installed) ocrEngineMount(li.appendChild(document.createElement("div")), { settings: true });

    // Said before the button is pressed, not after.
    if (extra.caveat) {
      const caveat = document.createElement("p");
      caveat.className = "muted extras-caveat";
      setLabel(caveat, `ph:warning ${extra.caveat}`);
      more.appendChild(caveat);
    }
    // The reason the button is grey, in full: also enforced by core/extras.py.
    if (extra.unavailable) {
      const why = document.createElement("p");
      why.className = "muted extras-caveat";
      setLabel(why, `ph:traffic-cone ${extra.unavailable}`);
      more.appendChild(why);
    }
    return li;
  }

  //: An installed row's ⋯: Reinstall, then Remove. Reinstall is the way out of
  //: the state detection cannot see (`find_spec` answers "is it there", not
  //: "is it sound": a half-finished download or a wheel for the wrong platform
  //: imports and does not work); it is the rarer need, so it is in the menu
  //: rather than a button. A library nothing calls has nothing to fix, so its
  //: Reinstall says why rather than running.
  function packagesRowMenu(extra, body) {
    const items = extra.bundled ? packagesBundledItems(extra, body) : packagesInstalledItems(extra, body);
    return kebabMenu(items, `More for ${extra.label}`);
  }

  function packagesInstalledItems(extra, body) {
    const busy = "Wait for the install in hand to finish.";
    const items = [
      {
        label: "ph:arrow-clockwise Reinstall",
        disabled: Boolean(body.running || extra.unavailable),
        title: body.running ? busy : extra.unavailable || "",
        run: () => (body.running || extra.unavailable ? toast(body.running ? busy : extra.unavailable, "info") : packagesReinstallOne(extra)),
      },
    ];
    //: No Remove at all on a package the build keeps (the packaged app's own
    //: desktop window, INBOX 904 B27): a row that is offered and refused is a
    //: trap, and the server refuses it as well.
    if (extra.removable !== false) {
      items.push({
        label: "ph:trash Remove",
        danger: true,
        disabled: Boolean(body.running),
        title: body.running ? busy : "",
        run: () => (body.running ? toast(busy, "info") : packagesRemoveOne(extra)),
      });
    }
    return items;
  }

  //: The ⋯ of a row that came with the app (LEDGER 2900): on or off, a newer
  //: version when asked, another one instead, and a copy of the person's own.
  function packagesBundledItems(extra, body) {
    const item = (label, reason, run, more = {}) => ({
      label,
      disabled: Boolean(reason),
      title: reason,
      run: () => (reason ? toast(reason, "info") : run()),
      ...more,
    });
    const busy = body.running ? "Wait for the install in hand to finish." : "";
    const locked = body.offline_lock ? "The Offline lock is on. Turn it off in Settings, Privacy." : "";
    const items = [
      extra.off
        ? item("ph:power Turn on", "", () => packagesSwitchBundled(extra, true))
        : item("ph:power Turn off", "", () => packagesSwitchBundled(extra, false)),
      item("ph:cloud-check Check for a newer version", locked || busy, () => packagesCheckNewer(extra)),
    ];
    if (extra.damaged && extra.id === "semantic") items.unshift(item("ph:download-simple Download the missing files", locked || busy, packagesFetchMissing));
    if (extra.id === "semantic") items.push(item("ph:swap Choose another model", "", () => openSettingsModal("searchindex")));
    if (extra.kind === "download") items.push(item("ph:arrow-clockwise Download again", locked || busy, () => packagesReinstallOne(extra)));
    if (extra.own_copy) items.push(item("ph:trash Remove your own copy", busy, () => packagesRemoveOne(extra), { danger: true }));
    return items;
  }

  async function packagesFetchMissing() {
    const text = `Download the missing search files?\n\n${prefs.limits.search_model_size}, from huggingface.co. It needs the internet.`;
    if (await confirmDialog(text, { confirmLabel: "Download" })) await packagesPost("/embedding-models/bge-small/download");
  }

  async function packagesSwitchBundled(extra, on) {
    const set = async (value) => {
      const result = await apiJson(`/extras/${extra.id}/bundled`, { method: "POST", body: JSON.stringify({ on: value }) });
      renderExtras();
      return result;
    };
    const done = await set(on).catch((e) => void toast(e.message, true));
    if (done) offerUndo(`${on ? "Turn on" : "Turn off"} ${extra.short_label || extra.label}`, done.message, () => set(!on), () => set(on));
  }

  //: The one place this screen asks whether there is a newer version, and only
  //: from its menu row. The answer is a sentence; taking it is a second press.
  async function packagesCheckNewer(extra) {
    const path = `/extras/${extra.id}/newer`;
    const found = await apiJson(path).catch((e) => void toast(e.message, true));
    if (!found) return;
    if (found.newer !== "model") {
      if (found.newer === "app") toastAction(found.message, "Open updates", () => openSettingsModal("about"), { record: false });
      else toast(found.message, "info");
      return;
    }
    const ok = await confirmDialog(
      `${found.message}\n\nIt is checked before it is used, and the one that came with the app stays. Your notes don't need reading again.`,
      { confirmLabel: "Download" }
    );
    if (ok) await packagesPost(`/extras/${extra.id}/newer`);
  }

  async function packagesInstallOne(extra) {
    //: A download extra (Pyodide, needle) is pinned files checked against a
    //: written-down hash, and needs no restart; a pip extra comes from PyPI and
    //: does. Both say where it comes from.
    const ok = await confirmDialog(
      extra.kind === "download"
        ? `Install “${extra.label}”?\n\n${extra.size}, downloaded once from ` +
            `${extra.source} and checked to be the genuine file. ` +
            "After that it works offline, with no restart."
        : `Install “${extra.label}”?\n\n${extra.size}. It is downloaded from ` +
            "PyPI to this computer, and Tessellate needs a restart afterwards " +
            "before the feature works.",
      { confirmLabel: "Install", danger: false }
    );
    if (!ok) return;
    packagesPost(`/extras/${extra.id}/install`);
  }

  async function packagesReinstallOne(extra) {
    const ok = await confirmDialog(
      `Reinstall ${extra.label}?\n\nUse this if the feature is switched ` +
        "on but not working. It downloads the package again from " +
        "scratch rather than trusting what is already there."
    );
    if (!ok) return;
    packagesPost(`/extras/${extra.id}/install?reinstall=true`);
  }

  async function packagesRemoveOne(extra) {
    const ok = await confirmDialog(
      `Remove ${extra.label}?\n\nThe feature it turns on stops working. ` +
        "Only the package itself is removed. Anything it pulled in is " +
        "left alone, since something else may be using it."
    );
    if (!ok) return;
    packagesPost(`/extras/${extra.id}/uninstall`);
  }

  async function packagesPost(path, body) {
    const options = { method: "POST" };
    if (body) options.body = JSON.stringify(body);
    const result = await apiJson(path, options).catch((e) => ({ started: false, failed: true, message: e.message }));
    //: A refusal the server words ("Another install is already running.",
    //: "... is already installed.") is a condition, not a fault: a notice, not red.
    toast(result.message, result.failed ? true : result.started ? false : "info");
    renderExtras();
    return result;
  }

  // --- several at once ---------------------------------------------------------

  //: One confirm for the lot, naming each package and what it costs, then one
  //: request: the server walks them in this order as one background job, each
  //: with its own outcome, and one failing never stops the rest.
  async function packagesBulk(action, extras, bundleId = null) {
    if (!extras.length) return;
    const count = extras.length === 1 ? "1 package" : `${extras.length} packages`;
    const names = extras.map((extra) => (action === "install" ? `${extra.label}, ${extra.size}` : extra.label)).join("\n");
    const restart = extras.some((extra) => extra.kind === "pip")
      ? " A package from PyPI needs a restart of Tessellate before its feature works."
      : "";
    const message = {
      install: `Install ${count}?\n\n${names}\n\nEach is downloaded to this computer, one after another; one that fails does not stop the rest.${restart}`,
      reinstall: `Reinstall ${count}?\n\n${names}\n\nEach is downloaded again from scratch rather than trusting what is already there, one after another.${restart}`,
      uninstall: `Remove ${count}?\n\n${names}\n\nThe features they turn on stop working. Only the packages themselves are removed; anything they pulled in is left alone, since something else may be using it.`,
    }[action];
    const ok = await confirmDialog(message, { confirmLabel: { install: "Install", reinstall: "Reinstall", uninstall: "Remove" }[action] });
    if (!ok) return;
    packagesUi.bulkSeen = true;
    //: Whose bar it is: the bundle pressed, or none for the selection bar's.
    packagesUi.bulkBundle = bundleId;
    const result = await packagesPost("/extras/bulk", { action, ids: extras.map((extra) => extra.id) });
    if (result.started) {
      packagesUi.selected.clear();
      packagesSyncBar();
    }
  }

  //: The selection bar: the count first, then only the actions that apply to
  //: what is ticked (Reset-style hiding, as the Learned list's bar does: a
  //: button that would do nothing is not offered).
  function packagesSyncBar() {
    const bar = $("extras-selectbar");
    if (!bar) return;
    const body = packagesUi.body;
    const picked = (body?.extras || []).filter((extra) => packagesUi.selected.has(extra.id));
    bar.classList.toggle("hidden", picked.length === 0);
    $("extras-selected-count").textContent = `${picked.length} selected`;
    const running = Boolean(body?.running);
    for (const [id, action] of [
      ["extras-bulk-install", "install"],
      ["extras-bulk-reinstall", "reinstall"],
      ["extras-bulk-remove", "uninstall"],
    ]) {
      const button = $(id);
      const can = picked.filter((extra) => packagesCan(extra, action));
      button.classList.toggle("hidden", can.length === 0);
      button.disabled = running;
      button.title = running ? "Wait for the install in hand to finish." : "";
    }
  }

  function packagesBulkFromBar(action) {
    const picked = (packagesUi.body?.extras || []).filter((extra) => packagesUi.selected.has(extra.id) && packagesCan(extra, action));
    packagesBulk(action, picked);
  }

  $("extras-bulk-install").addEventListener("click", () => packagesBulkFromBar("install"));
  $("extras-bulk-reinstall").addEventListener("click", () => packagesBulkFromBar("reinstall"));
  $("extras-bulk-remove").addEventListener("click", () => packagesBulkFromBar("uninstall"));
  $("extras-bulk-done").addEventListener("click", () => {
    packagesUi.selected.clear();
    renderExtras();
  });

  // Moved from status.js (boot gzip): Settings, Packages is its only caller.
  // Embedding models are in Settings, Search and index (embed-choices.js). This screen keeps
  // a pointer to them, so "what has this app put on my disk" still leads there.
  $("packages-embed-link")?.addEventListener("click", () => openSettingsModal("searchindex"));

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  //: The rest of a row says a package by name too: read again from the server, which names it as this browser asks.
  document.addEventListener("names-changed", () => { if ($("extras-list")?.firstElementChild) renderExtras(); });

  Object.assign(window, { renderExtras });
})();
