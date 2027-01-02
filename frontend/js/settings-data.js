// settings-data.js: Settings' Privacy record and its Backups and Import panes.
// A lazy piece (lazy-entries.js LAZY_MODULES), moved out of settings-panes.js (INBOX 432):
// nothing runs until one of those panes is opened. State and button wiring stay
// at boot and reach these through LAZY_ENTRY_POINTS.

(() => {
  const { humanBytes } = window.BackupsKit;
  let privacyReceipt = null;

  function privacyWhen(iso) {
    if (!iso) return "";
    return relativeTime(iso);
  }

  //: **One row per place, saying what it was for** (INBOX 807). A name lookup and the
  //: connects to the addresses it returned are one place, grouped under the name a
  //: person recognises; the purposes the code named ("Downloading the English OCR
  //: data") lead, and the raw addresses sit behind the `.task-log` fold.
  const PRIVACY_SCOPE_ORDER = ["internet", "local_network", "this_computer"];

  function privacyGroups(rows) {
    const groups = new Map();
    for (const row of rows) {
      const key = row.name || row.host;
      const group = groups.get(key) || { label: key, rows: [], purposes: [], roles: [], scope: row.scope, last: "" };
      group.rows.push(row);
      for (const words of row.purposes || []) if (!group.purposes.includes(words)) group.purposes.push(words);
      const role = row.role && row.role !== "unattributed" ? row.role : "";
      if (role && !group.roles.includes(role)) group.roles.push(role);
      if (PRIVACY_SCOPE_ORDER.indexOf(row.scope) < PRIVACY_SCOPE_ORDER.indexOf(group.scope)) group.scope = row.scope;
      if (String(row.last || "") > group.last) group.last = String(row.last || "");
      groups.set(key, group);
    }
    return [...groups.values()].sort((a, b) => b.last.localeCompare(a.last));
  }

  function privacyAddressLine(row) {
    const address = row.port ? `${row.host}:${row.port}` : row.host;
    //: INBOX 894: a device on this network opening the app is a row too,
    //: by its address only; it came in, nothing here reached out to it.
    const verb = row.kind === "lookup" ? "Looked up" : row.kind === "incoming" ? "Came in from" : "Connected to";
    return `${verb} ${address}, ${nounCount(row.count, "time")}, last ${privacyWhen(row.last)}`;
  }

  function privacyDestinationRow(group) {
    const li = document.createElement("li");
    li.className = "entry-item privacy-row";
    const head = document.createElement("div");
    head.className = "row align-center privacy-row-head";
    const where = document.createElement("span");
    where.className = "privacy-host";
    where.textContent = group.label;
    head.appendChild(where);
    const scope = document.createElement("span");
    scope.className = "chip";
    chipWords(scope, PRIVACY_SCOPE_WORDS[group.scope] || group.scope);
    head.appendChild(scope);
    li.appendChild(head);
    if (group.purposes.length) {
      const why = document.createElement("p");
      why.className = "privacy-row-why";
      why.textContent = `For: ${group.purposes.join("; ")}`;
      li.appendChild(why);
    }
    const connects = group.rows.filter((row) => row.kind !== "lookup");
    const counted = connects.length ? connects : group.rows;
    const count = counted.reduce((sum, row) => sum + (row.count || 0), 0);
    const incoming = connects.length && connects.every((row) => row.kind === "incoming");
    const verb = incoming ? "came in" : connects.length ? "connected" : "looked up";
    const what = group.roles.length ? group.roles.join(", ") : "No feature named";
    const meta = document.createElement("p");
    meta.className = "library-file-meta privacy-row-meta";
    meta.textContent = [
      what.charAt(0).toUpperCase() + what.slice(1),
      `${verb} ${nounCount(count, "time")}`,
      `last ${privacyWhen(group.last)}`,
    ].join(" · ");
    li.appendChild(meta);
    const fold = document.createElement("details");
    fold.className = "task-log";
    const summary = document.createElement("summary");
    summary.textContent = `Addresses (${group.rows.length})`;
    const pre = document.createElement("pre");
    pre.className = "task-log-lines";
    pre.textContent = group.rows.map(privacyAddressLine).join("\n");
    fold.append(summary, pre);
    li.appendChild(fold);
    return li;
  }

  function renderPrivacyRange() {
    const receipt = privacyReceipt;
    if (!receipt) return;
    const ledger = privacyRange === "ledger";
    const verdictKey = ledger ? receipt.ledger?.verdict : receipt.verdict;
    const [icon, words, warn] = PRIVACY_VERDICTS[verdictKey] || PRIVACY_VERDICTS.stayed_on_this_computer;
    const verdict = $("privacy-verdict");
    verdict.classList.toggle("notice-warn", warn);
    setLabel(verdict, `${icon} ${words}`);
    //: `.linklike` (DESIGN.md's recipe for a word made clickable in prose): the status named a record with no way to it
    //: (INBOX 431). Jumps to the list rather than repeating its facts; `privacy-range-note` states those once already.
    const all = (ledger ? receipt.ledger?.destinations : receipt.destinations) || [];
    const jump = document.createElement("button");
    jump.type = "button";
    jump.className = "linklike";
    jump.textContent = "See the full list";
    //: `openSettingsModal`'s own deep-link path (this section is already open, so it only scrolls and rings
    //: `flashRevealed`, the same cue every catalogue row lands with, INBOX 430).
    jump.addEventListener("click", () => openSettingsModal("privacy", "privacy-destinations"));
    if (all.length) verdict.append(" ", jump); // an empty list has nothing to jump to
    for (const button of document.querySelectorAll("#privacy-range [data-range]")) {
      const on = button.dataset.range === privacyRange;
      button.setAttribute("aria-pressed", String(on));
      //: `.active` too: the `.seg` recipe draws its chosen segment from the class (03-dashboard-widgets.css), so with
      //: aria-pressed alone neither looked chosen (the owner, INBOX 430).
      button.classList.toggle("active", on);
    }
    const since = ledger ? receipt.ledger?.since : receipt.watching_since;
    const totals = (ledger ? receipt.ledger?.totals : receipt.totals) || {};
    const local = totals.this_computer || 0;
    $("privacy-range-note").textContent =
      `Since ${since ? whenText(since) : "this launch"}. ` +
      `${local.toLocaleString()} connection${local === 1 ? "" : "s"} stayed on this computer ` +
      "(your model and the app's own window) and are counted, not listed.";
    //: A name lookup followed by a connect to the address it returned is one
    //: visit, and the connect row carries the name: `privacyGroups` puts them
    //: in one row, and a lookup that led nowhere still has its own (it is a
    //: question that left the machine).
    const groups = privacyGroups(all);
    const list = $("privacy-destinations");
    list.replaceChildren(...groups.map(privacyDestinationRow));
    //: The verdict above says "nothing left" already; this line only carries a record that could not be read.
    $("privacy-empty").classList.add("hidden");
  }

  async function renderPrivacyReceipt() {
    const list = $("privacy-destinations");
    const switchRows = $("privacy-switches");
    showSkeletons(list, 2, "li");
    showSkeletons(switchRows, 3, "li");
    let receipt;
    try {
      receipt = await apiJson("/privacy/receipt", { silent: true });
      clearSkeletons(list);
      clearSkeletons(switchRows);
    } catch {
      clearSkeletons(list);
      clearSkeletons(switchRows);
      surfaceFailed($("privacy-empty"), "the privacy record", () => renderPrivacyReceipt());
      $("privacy-empty").classList.remove("hidden");
      list.replaceChildren();
      return;
    }
    surfaceRecovered($("privacy-empty"));
    privacyReceipt = receipt;
    renderPrivacyRange();

    const model = receipt.model_server || {};
    $("privacy-model").textContent = model.note || "";
    $("privacy-model-meta").textContent = [
      model.url,
      PRIVACY_SCOPE_WORDS[model.scope] || "",
      model.local_only_ai ? "Kept to this computer and your network" : "Hosted models allowed",
    ].filter(Boolean).join(" · ");

    const listening = receipt.listening || {};
    //: A short sentence, then the address block Settings, Other devices draws
    //: (INBOX 867: the run-on list of four addresses was hard to read).
    $("privacy-listening").textContent = listening.other_devices
      ? "Other devices on your network can open it, with your password, at:"
      : listening.held
        ? "Only this computer for now: other devices are kept out on this network."
        : "Only this computer. Nothing on your network can reach it.";
    const where = $("privacy-lan-addresses");
    if (typeof renderLanAddresses === "function") renderLanAddresses(where, listening.other_devices ? listening : {});
    else where?.classList.add("hidden");

    //: The Account facts shape, a label column and a value column: the switches, then what only a press reaches.
    const facts = (id, items) => $(id).replaceChildren(...(items || []).map((item) => {
      const li = document.createElement("li");
      const name = Object.assign(document.createElement("span"), { className: "account-fact-label", textContent: item.label });
      li.append(name, Object.assign(document.createElement("span"), { textContent: item.reaches }));
      //: On or off is the row's answer, so it stands at the row's end, not as the first word of a sentence.
      if ("on" in item) li.append(Object.assign(document.createElement("span"), { className: item.on ? "privacy-switch-on" : "muted", textContent: item.on ? "On" : "Off" }));
      return li;
    }));
    facts("privacy-switches", receipt.switches);
    facts("privacy-on-request", receipt.on_request);
    $("privacy-offline-lock").checked = Boolean(receipt.offline_lock);
  }

  //: **Where the disk went** (BACKLOG section 26, the owner: "can the user see a
  //: visual depiction of the storage size the application takes up"). One bar,
  //: a segment per kind as wide as its share, and the same numbers as a legend,
  //: which is also the bar's accessible name. Weighed afresh: a person who has just emptied the Bin
  //: or deleted backups comes back to see the difference, and the server's answer is a minute old.
  const STORAGE_KINDS = [
    ["database_bytes", "Notebook"],
    ["uploads_bytes", "Attached files", () => storageTo("library-files")],
    ["media_bytes", "Pictures", () => storageTo("library-images")],
    ["bin_bytes", "Files in the Bin", () => storageTo("library-bin")],
    ["backups_bytes", "Backups", () => openSettingsModal("data", "backup-list")],
    ["extras_bytes", "Optional features", () => openSettingsModal("packages")],
    ["other_bytes", "Everything else"],
  ];

  const storageTo = (place) => (closeSettingsModal(), revealFeature(place));

  async function renderStorageBreakdown() {
    const bar = $("storage-bar");
    const legend = $("storage-legend");
    if (!bar || !legend) return;
    lazyScript("/css/settings-data-lazy.css");
    const storage = await apiJson("/storage?fresh=true", { silent: true }).catch(() => null);
    bar.replaceChildren();
    legend.replaceChildren();
    if (!storage) {
      bar.setAttribute("aria-label", "Storage could not be read");
      legend.textContent = "Couldn't read the sizes.";
      return;
    }
    const kinds = STORAGE_KINDS.map(([key, label, go]) => ({ key, label, go, bytes: Number(storage[key]) || 0 }))
      .filter((kind) => kind.bytes > 0).sort((a, b) => b.bytes - a.bytes); // the biggest first: it is what a full disk asks about
    const total = kinds.reduce((sum, kind) => sum + kind.bytes, 0);
    for (const kind of kinds) {
      const segment = document.createElement("span");
      segment.className = "storage-seg";
      segment.dataset.kind = kind.key;
      segment.style.flexGrow = String(kind.bytes);
      bar.appendChild(segment);
    }
    for (const kind of kinds) {
      const item = document.createElement("li");
      const swatch = document.createElement("span");
      swatch.className = "storage-swatch";
      swatch.dataset.kind = kind.key;
      swatch.setAttribute("aria-hidden", "true");
      //: A kind with anything in it opens where it is cleared: "Find room" ends on something to press (L-general-10604).
      const name = kind.go ? Object.assign(document.createElement("button"), { type: "button", className: "link-button", textContent: kind.label, onclick: kind.go }) : kind.label;
      item.append(swatch, name, ` ${humanBytes(kind.bytes)}`);
      legend.appendChild(item);
    }
    const named = (storage.other || []).map((one) => `${one.name} (${humanBytes(one.bytes)})`);
    $("storage-other").textContent = named.length ? `Everything else is mostly ${new Intl.ListFormat("en-GB").format(named)}, in ${storage.data_dir}.` : "";
    const words = `${kinds.map((k) => `${k.label} ${humanBytes(k.bytes)}`).join(", ")}. Together ${humanBytes(total)}.`;
    bar.setAttribute("aria-label", `Storage by kind: ${words}`);
    const sum = document.createElement("li");
    sum.className = "storage-total";
    sum.textContent = `Together ${humanBytes(total)}`;
    legend.appendChild(sum);
    renderStorageBreakdown.orphans();
  }

  //: **Files nothing uses** (L-ui-modernisation-74), a property rather than a new global name. Counted when About opens, deleted only
  //: when asked: a picture uploaded to the gallery alone is one of these and may be
  //: wanted, so the background pass never deletes uploads. The server counts the
  //: bin and older versions as uses, and refuses while a private note is locked.
  renderStorageBreakdown.orphans = async () => {
    const row = $("media-orphans-row");
    if (!row) return;
    const found = await apiJson("/media/orphans?limit=1", { silent: true }).catch(() => null);
    const total = Number(found?.total) || 0;
    row.classList.toggle("hidden", !found || (total === 0 && !found.skipped_private));
    if (!found) return;
    const line = $("media-orphans-line");
    const button = $("media-orphans-delete");
    if (found.skipped_private) {
      line.textContent = "Unlock private notes to check which files are unused.";
      button.classList.add("hidden");
      return;
    }
    line.textContent = `${nounCount(total, "file", "files")} nothing here points at, counting every space, the bin and older versions.`;
    button.classList.remove("hidden");
    button.onclick = async () => {
      if (!(await confirmDialog(`Delete ${nounCount(total, "file", "files")} nothing uses?\n\n${GO_TO_BIN.promise(total)}`))) return;
      try {
        const done = await apiJson("/media/orphans", { method: "DELETE" });
        if (done.skipped_private) toast("Nothing deleted: unlock private notes first.");
        else toastAction(`Moved ${nounCount(done.deleted || 0, "file", "files")} to the bin.`, GO_TO_BIN.label, GO_TO_BIN.run);
      } catch (error) {
        toast(error.message, true);
      }
      renderStorageBreakdown();
    };
  };

  //: The schedule with its last success (WORLD_CLASS 25e, the Backups row): what
  //: the automatic backup is, when it last ran and whether that worked, and when
  //: the next is due. The daily rule is the server's (`passes.schedule`,
  //: `backup.BACKUP_EVERY_HOURS`), so the words come from `/jobs/last-runs` and
  //: the due time is the newest backup plus a day.
  function backupScheduleWords(run, newest) {
    const parts = [];
    const day = (iso) =>
      clockOptions.day(parseServerTime(iso), { weekday: "long", day: "numeric", month: "long", hour: "numeric", minute: "2-digit", ...clockOptions() }) || "";
    if (run?.ran && run.status === "failed") {
      parts.push(`The last try failed${run.error ? `: ${run.error}` : ""}.`);
    } else if (run?.ran && run.finished_at) {
      parts.push(`Last ran ${day(run.finished_at)}${run.status === "ok" ? ", and it worked" : ""}.`);
    } else {
      parts.push("It has not run on this notebook yet.");
    }
    const at = newest ? parseServerTime(newest.created_at) : null;
    if (at) {
      const due = new Date(at.getTime() + 24 * 3600 * 1000);
      parts.push(due.getTime() <= Date.now() ? "Due now." : `Next due ${day(due.toISOString())}.`);
    }
    return parts.join(" ");
  }

  async function renderBackupSchedule(backups) {
    const line = $("backup-schedule");
    if (!line) return;
    const runs = await apiJson("/jobs/last-runs", { silent: true, cacheMs: 1000 }).catch(() => null);
    const run = runs?.jobs?.find((job) => job.kind === "backup");
    line.textContent = backupScheduleWords(BackupsKit.lastRun(run, backups), backups.find((b) => b.latest) || backups[0]);
  }

  //: The second place each backup goes (`backup_copy_dir`): a path on the server's
  //: own disk, so the row is the desktop app's, like "Save exports to". Saved on
  //: blur or Enter; a bad folder is refused with the server's words and the field
  //: goes back to what it was.
  async function renderBackupCopyRow() {
    const row = $("backup-copy-row");
    if (!row) return;
    const desktop = await desktopShell();
    row.classList.toggle("hidden", !desktop);
    if (!desktop) return;
    const stored = prefsCache || (await apiJson("/preferences", { silent: true }).catch(() => ({})));
    $("pref-backup-copy-dir").value = stored.backup_copy_dir || "";
  }

  async function saveBackupCopyDir(value) {
    const input = $("pref-backup-copy-dir");
    if (value === (prefsCache?.backup_copy_dir || "")) return;
    try {
      prefsCache = await apiJson("/preferences", { method: "PUT", body: JSON.stringify({ backup_copy_dir: value }) });
      input.value = prefsCache.backup_copy_dir;
      toast(value ? `Each backup is also copied to ${prefsCache.backup_copy_dir}` : "Backups stay on this computer only.");
    } catch (error) {
      input.value = prefsCache?.backup_copy_dir || "";
      toast(error.message || voiceLine("failed", "use that folder"), true);
    }
  }

  SURFACES.wire("pref-backup-copy-dir", "blur", (event) => saveBackupCopyDir(event.target.value.trim()));
  SURFACES.wire("pref-backup-copy-dir", "keydown", (event) => {
    if (event.key === "Enter") event.target.blur();
  });
  SURFACES.wire("pref-backup-copy-clear", "click", () => {
    $("pref-backup-copy-dir").value = "";
    saveBackupCopyDir("");
  });

  async function renderBackups() {
    const list = $("backup-list");
    renderBackupCopyRow().catch(() => {});
    showSkeletons(list, 2, "li");
    const backups = await loadSurface($("backup-schedule"), "your backups", () => apiJson("/backups"));
    clearSkeletons(list);
    list.replaceChildren();
    if (!backups) return;
    renderBackupSchedule(backups).catch(() => {});
    for (const item of backups) {
      const li = document.createElement("li");
      const row = document.createElement("div");
      row.className = "entry-meta";
      //: Which is newest, when in words, what made it, its size and whether it
      //: was checked (INBOX 804 and 805, the owner: "it is unclear which backup
      //: is the latest, and also the backups need more file info").
      const name = document.createElement("strong");
      const at = parseServerTime(item.created_at);
      name.textContent = at
        ? at.toLocaleString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric", hour: "numeric", minute: "2-digit", ...clockOptions() })
        : item.name;
      name.title = item.name;
      const size = document.createElement("span");
      size.className = "muted";
      size.textContent = relativeTime(item.created_at);
      const actions = rowActions([
        window.whyHeldBack?.() ? null : {
          label: "Restore",
          title: "Roll the notebook back to this backup",
          run: () => BackupsKit.restore(item, renderBackups),
        },
        window.whyHeldBack?.() ? null : {
          label: "ph:magnifying-glass Look inside",
          title: "See what is in it, and bring one back",
          run: () => BackupsKit.lookInside(item),
        },
        {
          label: "ph:trash Delete",
          title: "Delete this backup",
          danger: true,
          run: () => BackupsKit.remove(item, renderBackups),
        },
      ], "More for this backup");
      if (item.latest) row.append(chip("Latest", "item-label is-yours"));
      row.append(name, size, actions);
      li.appendChild(row);
      //: The facts as badges (INBOX 805): what made it, and whether it was
      //: read back after writing, then the size, any second copy and the file.
      const facts = document.createElement("div");
      facts.className = "entry-meta";
      facts.append(chip(item.origin_words || "Made before backups recorded why", "item-label"));
      facts.append(
        item.checked
          ? chip("ph:check-circle Verified", "item-label is-ok")
          : chip("Not verified", "item-label is-warn")
      );
      if (item.files_missing) facts.append(chip(`${nounCount(item.files_missing, "file")} not kept`, "item-label is-warn"));
      const detail = document.createElement("span");
      detail.className = "muted";
      detail.textContent = [
        `notebook ${humanBytes(item.size)}`,
        BackupsKit.holds(item),
        item.copied_to ? `also copied to ${item.copied_to}` : item.copy_error ? `not copied: ${item.copy_error}` : "",
        item.name,
      ].filter(Boolean).join(" · ");
      facts.append(detail);
      facts.title = item.checked ? "Read back after writing" : "Not opened and read back";
      li.appendChild(facts);
      list.appendChild(li);
    }
  }

  // Retention: fetched apart from renderBackups(); its bounds live on GET /storage.
  //: **Say it before a save is the thing that says it** (INBOX 266, item 6). On a
  //: data dir filled to 100%, `data_dir_writable` stayed `true`, a reassurance the
  //: app could not keep. The threshold is the server's (`low_space_bytes`). A full disk is called
  //: full here too (the notice did, and this said "Only 14.9 MB left"), and the way out is what
  //: takes the space, measured, not a guess that it is backups (L-general-10604).
  function renderStorageSpaceNotice(storage) {
    const line = $("storage-space-notice");
    if (!line) return;
    const free = storage && typeof storage.free_bytes === "number" ? storage.free_bytes : null;
    const limit = (storage && storage.low_space_bytes) || 0;
    const full = typeof storage?.low_disk === "number";
    $("backup-now").disabled = full;
    if (free === null || !limit || (free >= limit && !full)) {
      line.classList.add("hidden");
      line.replaceChildren();
      return;
    }
    line.classList.remove("hidden");
    setLabel(
      line,
      full
        ? `ph:warning This disk is full. Notes still save, in the ${humanBytes(storage.low_disk)} kept for this. Backups wait for room. `
        : `ph:warning Only ${humanBytes(free)} left on the disk your notebook is on. `
    );
    line.appendChild(Object.assign(document.createElement("button"), { type: "button", className: "link-button", textContent: "See what takes the space", onclick: () => openSettingsModal("about", "storage-bar") }));
  }

  //: The notebook file's check at start (WORLD_CLASS 25e), beside the list
  //: that is the way back. Silent when it passed.
  function renderIntegrityNotice(check) {
    const line = $("integrity-notice");
    if (!line) return;
    const failed = check && check.ok === false;
    line.classList.toggle("hidden", !failed);
    if (!failed) {
      line.replaceChildren();
      return;
    }
    setLabel(line, `ph:warning ${integrityWords()}`);
  }

  async function renderBackupRetention() {
    const input = $("backup-retention");
    if (!input) return;
    const storage = await apiJson("/storage", { silent: true }).catch(() => null);
    if (!storage) return;
    renderStorageSpaceNotice(storage);
    renderIntegrityNotice(storage.integrity);
    input.min = storage.backup_retention_min;
    input.max = storage.backup_retention_max;
    input.value = storage.backup_retention_count;
    input.dataset.keep = String(storage.backup_retention_count);
    input.title = `Between ${storage.backup_retention_min} and ${storage.backup_retention_max}`;
  }

  async function backupNow(older) {
    //: Given names (Make private's offer), those older backups are swapped for the fresh one.
    if (Array.isArray(older)) return apiJson("/backups/replace", { method: "POST", body: JSON.stringify({ names: older }) }).finally(() => $("backup-list") && renderBackups());
    const status = $("backup-status"), button = Object.assign($("backup-now"), { disabled: true });
    try {
      status.textContent = `Saved ${(await apiJson("/backups", { method: "POST" })).name}.`;
      renderBackups();
    } catch (error) {
      status.textContent = error.message;
    }
    button.disabled = false;
  }

  async function importDirectory() {
    const pathInput = $("import-dir-path").value.trim();
    const status = $("import-dir-status");
    if (!pathInput) {
      status.textContent = "Type a folder path first.";
      return;
    }
    setLabel(status, "ph:spin Starting import…");
    try {
      const response = await apiJson("/import/directory", {
        method: "POST",
        body: JSON.stringify({ path: pathInput }),
      });
      status.textContent = "Import started in the background. Check your library soon.";
      $("import-dir-path").value = "";
    } catch (error) {
      status.textContent = error.message;
    }
  }

  //: The way back from a one-step import (INBOX 464 (18)): choosing the files starts it, so the toast offers Undo, which
  //: moves exactly the notes it made (the ids both endpoints return) to the recycle bin, restorable from there. What an
  //: import did, in one line: made, skipped as already here, failed (the files or notes it could not read). Said even when
  //: nothing was made.
  function importSummary(result) {
    const made = result.imported ?? (result.ids || []).length;
    //: An empty file, and a note in the other app's bin, are left out, not failures: the status line beside this names them.
    const count = (reason) => (result.skipped || []).filter((line) => reason.test(line)).length;
    const empty = count(/: empty$/);
    const binned = count(/: in .+ bin$/);
    const failed = (result.skipped || []).length - empty - binned;
    const parts = [`Imported ${notesAndBoards(made, result.boards?.length || 0)}`, result.documents && nounCount(result.documents, "document"), result.library && `filed ${nounCount(result.library, "file")} in the Library`, result.already && `skipped ${result.already} already here`];
    parts.push(empty && `${empty} empty ${empty === 1 ? "file" : "files"} left out`, binned && `${binned} from the bin left out`, failed && `${failed} failed`);
    return `${parts.filter(Boolean).join(", ")}.`;
  }

  //: The notebook is often still filing what just came in and answers 503, busy: the request is asked again.
  async function patient(send, turn = 1) {
    try {
      return await send();
    } catch (error) {
      if (error?.status !== 503 || turn > 5) throw error;
      await new Promise((go) => setTimeout(go, 500 * turn));
      return patient(send, turn + 1);
    }
  }

  function importsRedrawn() {
    refreshJobRuns(); // "Last run", which says whether that import still stands
    loadEntries().catch(() => {});
    if ($("library-grid")?.checkVisibility()) window.loadLibrary?.().catch(() => {});
    if ($("tasks")?.checkVisibility()) document.dispatchEvent(new CustomEvent("tasks:show"));
  }

  //: An app's import keeps a report of what it made, so the server takes it back and brings it again: the same step then
  //: works after a reload. Without `moved` it is offered now; the report's button passes one, gets the press to run, and
  //: hears of every step, Ctrl+Z's too.
  function undoKept(result, status, moved) {
    const at = `/import/reports/${encodeURIComponent(result.report)}`;
    //: With no status line of its own (a file dropped on the page), the notice says it.
    //: The pane's own line for this import too, where the press was in the report or was Ctrl+Z (L-general-10605).
    const say = (words) => {
      const lines = new Set(document.querySelectorAll(`[data-import-line="${CSS.escape(String(result.report))}"]`));
      if (status) lines.add(status);
      for (const line of lines) {
        const see = line.querySelector(".import-report-open");
        line.textContent = words;
        if (see) line.append(" ", see);
      }
      if (!lines.size && words) toast(words);
    };
    const counted = (done, words) => words.map(([kind, one]) => [done[kind]?.length ?? done[kind], one]).filter(([n]) => n).map(([n, one]) => nounCount(n, one));
    const BIN_HOLDS = ["documents", "media", "recordings", "bookmarks"];
    const also = [["documents", "document"], ["media", "file"], ["recordings", "recording"], ["bookmarks", "link"], ["chats", "chat"], ["reminders", "reminder"]];
    const back = async () => {
      const done = await patient(() => apiJson(`${at}/undo`, { method: "POST", silent: true }));
      importsRedrawn();
      moved?.(true);
      //: What has a place in the Bin is said to be there; a chat and a reminder have none, and only the way back brings them.
      const inBin = counted(done, [["notes", "imported item"], ...also.filter(([kind]) => BIN_HOLDS.includes(kind))]);
      const out = counted(done, also.filter(([kind]) => !BIN_HOLDS.includes(kind)));
      const gone = [inBin.length && `${inBin.join(", ")} moved to the Bin.`, out.length && `${out.join(", ")} taken out.`].filter(Boolean);
      const words = done.updated.length ? ` ${nounCount(done.updated.length, "note")} ${done.updated.length === 1 ? "has its" : "have their"} old words again.` : "";
      const kept = done.kept ? ` ${nounCount(done.kept, "item")} changed since ${done.kept === 1 ? "stays" : "stay"}.` : "";
      const beside = done.beside ? ` ${nounCount(done.beside, "thing")} still in use ${done.beside === 1 ? "stays" : "stay"} too.` : "";
      say(`Undone.${gone.map((line) => ` ${line}`).join("")}${words}${kept}${beside}`);
    };
    const again = async () => {
      const done = await patient(() => apiJson(`${at}/redo`, { method: "POST", silent: true }));
      importsRedrawn();
      moved?.(false);
      const here = counted(done, [["notes", "item"], ...also]);
      const words = done.updated ? ` ${nounCount(done.updated, "note")} updated again.` : "";
      const kept = done.kept ? ` ${nounCount(done.kept, "note")} you wrote in since ${done.kept === 1 ? "keeps its" : "keep their"} words.` : "";
      //: Imported again meanwhile, or restored by hand: nothing was left to bring.
      say(`${here.length ? `Brought back ${here.join(", ")}.` : ""}${words}${kept}`.trim() || "Everything from that import is already here.");
    };
    if (!moved) {
      const [notes, boards] = [result.ids?.length || 0, result.boards?.length || 0];
      const what = notes ? `Imported ${notesAndBoards(notes - boards, boards)}` : result.updated ? `Updated ${nounCount(result.updated, "note")}` : "Import";
      return offerUndo(what, importSummary(result), back, again, { then: { label: "See the report", open: "report", id: result.report } });
    }
    return async (undone) => {
      await (undone ? again() : back());
      if (undone) pushUndo("Brought an import back", back, again);
      else pushUndo("Undid an import", again, back);
    };
  }

  function undoImport(result, status) {
    const ids = result.ids || [];
    if (!ids.length && !result.undoable) {
      toast(importSummary(result));
      return;
    }
    if (result.undoable) return undoKept(result, status);
    const n = ids.length;
    //: The notes in one request, however many, so a page closed now does not leave half of them.
    const move = async (back) => {
      const { moved } = await patient(() => apiJson("/entries/bin-many", { method: "POST", body: JSON.stringify({ ids: ids.map(Number), back }) }));
      importsRedrawn();
      const left = moved.length < n ? ` ${n - moved.length} could not be moved.` : "";
      if (status) status.textContent = (back ? `Brought back ${nounCount(moved.length, "item")}.` : `Undone. ${nounCount(moved.length, "imported item")} moved to the Bin.`) + left;
    };
    //: Rule 1.8: the import is one entry on the undo stack (the bar, Ctrl+Z, the history menu) and the toast's Undo is that
    //: entry. Undo bins exactly the notes it made; redo takes them back out of the bin.
    return offerUndo(`Imported ${notesAndBoards(n, 0)}`, importSummary(result), () => move(false), () => move(true));
  }

  //: What to send, `{files, exclude}`, or null when the preview was closed. A loose file's row is read here, from its
  //: first 400 characters; a zip's come from the server (`inside`), and those unticked go along as `exclude`.
  async function markdownPreview(files, status, zips, inside, skipped) {
    if (!(await ensureModule("appImport"))) return { files, exclude: [] };
    files = files.filter((file) => !zips.includes(file));
    const shown = files.slice(0, 1000);
    const choices = {};
    const rows = await Promise.all(shown.map(async (file, at) => {
      const name = (file.webkitRelativePath || file.name).replace(/\.(md|markdown|txt)$/i, "");
      const text = (await file.slice(0, 400).text().catch(() => "")).replace(/^---[\s\S]*?\n---\s*/, "").trimStart();
      //: A first line that is a heading names the note, as the server's title does.
      const heading = /^#{1,6}\s+([^\n]+)\n?/.exec(text);
      const body = heading ? text.slice(heading[0].length) : text;
      return { key: String(at), title: heading ? heading[1].trim() : name.split("/").pop(), snippet: body.replace(/\s+/g, " ").trim().slice(0, 140), already: false };
    }));
    if (!rows.length && !inside.notes.length) {
      status.textContent = `No notes to import. ${[skipped, ...inside.skipped.slice(0, 5)].filter(Boolean).join("; ")}`;
      return null;
    }
    const left = await importPreview({ label: "your files", rows: [...rows, ...inside.notes], more: files.length - shown.length + inside.more, skipped, choices });
    status.textContent = left ? "" : "Nothing was imported.";
    if (!left) return null;
    const skip = new Set(left);
    return { files: [...files.filter((file, at) => !skip.has(String(at))), ...zips], exclude: left.filter((key) => key.includes("//")), folders: choices.folders !== false };
  }

  async function zippedNotes(zips, status, read) {
    if (!zips.length) return { notes: [], more: 0, skipped: [] };
    setLabel(status, `ph:spin Reading ${nounCount(zips.length, "zip")}…`);
    const form = new FormData();
    for (const zip of zips) form.append("files", zip, zip.webkitRelativePath || zip.name);
    return (await read(form)).json();
  }

  //: What a markdown import did. `already`: passed over, the same file and text are a note here.
  function markdownImported(total, left) {
    const more = total.skipped.length > 20 ? ` and ${total.skipped.length - 20} more` : "";
    return [total.stopped && "Stopped part way.", `Imported ${nounCount(total.imported, "note")}.`,
      total.binned && `${total.binned} went to the bin, where ${total.binned === 1 ? "it was" : "they were"} when exported.`,
      total.already && `${total.already} already in your notebook, left as they are.`, left,
      total.skipped.length ? `Skipped: ${total.skipped.slice(0, 20).join("; ")}${more}` : ""].filter(Boolean).join(" ");
  }

  //: The filename sent is `webkitRelativePath`, the only place a folder picker puts the path, so an imported vault keeps
  //: its tree (`Entry.source_path`) and its `[[wiki links]]`. What cannot come in (`.obsidian/`, images, PDFs) is left out
  //: here, by app-import.js's test and words; without it (a failed load) the names alone are checked.
  async function readPick(input) {
    const picked = [...input.files];
    const read = (await ensureModule("appImport"))
      ? await pickedMarkdown(picked)
      : { chosen: picked.filter((file) => /\.(md|markdown|txt|zip)$/i.test(file.name)), skipped: "" };
    input.value = "";
    return { picked, vault: Boolean(window.vaultFolder?.(picked)), ...read };
  }

  async function importMarkdown(inputId = "import-md-files") {
    const input = $(inputId);
    const status = $("import-md-status");
    if (!input.files.length) {
      status.textContent = inputId === "import-md-folder" ? "Choose a folder first." : "Choose .md files, or a .zip of them, first.";
      return;
    }
    const { picked, vault, chosen, skipped } = await readPick(input);
    //: A folder holding more than notes is a vault: the Obsidian reader takes its canvases and files too.
    if (vault) return importVault(picked, status);
    if (!chosen.length) {
      status.textContent = `No notes to import. ${skipped}`;
      return;
    }
    //: The preview step (INBOX 1520, S36): a tick on each file; those left unticked are never sent.
    const zips = chosen.filter((file) => /\.zip$/i.test(file.name));
    const total = { imported: 0, already: 0, binned: 0, skipped: [], ids: [] };
    try {
      const inside = await zippedNotes(zips, status, (form) => api.upload("/import/markdown/preview", form));
      if (inside.vault) {
        status.textContent = "";
        return importVault(picked, status);
      }
      const ticked = await markdownPreview(chosen, status, zips, inside, skipped);
      if (!ticked) return;
      const { files: keep, exclude, folders } = ticked;
      //: One request takes at most this many files (`MAX_IMPORT_FILES`), so thousands go in batches (L979).
      const IMPORT_MARKDOWN_BATCH = 500;
      for (let at = 0; at < keep.length; at += IMPORT_MARKDOWN_BATCH) {
        const form = new FormData();
        for (const file of keep.slice(at, at + IMPORT_MARKDOWN_BATCH)) form.append("files", file, file.webkitRelativePath || file.name);
        if (exclude.length) form.append("exclude", JSON.stringify(exclude));
        if (!folders) form.append("folders", "0");
        const label = `Importing ${nounCount(keep.length, "file")}${at ? `, ${at} done` : ""}`;
        const watch = window.watchImport ? watchImport(status, label) : setLabel(status, `ph:spin ${label}…`);
        // `api.upload` (F5) sends X-Workspace-ID, without which the notes land in the default space.
        const part = await (await api.upload("/import/markdown", form)).json();
        for (const key of ["imported", "already", "binned"]) total[key] += part[key] || 0;
        for (const key of ["skipped", "ids"]) total[key].push(...part[key]);
        total.stopped = part.stopped || Boolean(watch?.stopped && at + IMPORT_MARKDOWN_BATCH < keep.length);
        if (total.stopped) break;
      }
      status.textContent = markdownImported(total, skipped);
      undoImport(total, status);
      loadEntries().catch(() => {});
    } catch (error) {
      //: Earlier batches stay (and can be undone); say how far it got.
      status.textContent = total.imported ? `${error.message} ${nounCount(total.imported, "note")} came in before it stopped.` : error.message;
      if (total.imported) undoImport(total, status);
    }
  }

  // §37G: a document (PDF/Word/slide deck) becomes one or more notes, via the markitdown extra: the same "Import" pattern
  // as importMarkdown above, one file at a time rather than several, since a document commonly becomes several notes on its
  // own (one per chapter or slide).
  async function importDocument() {
    const input = $("import-document-file");
    const status = $("import-document-status");
    const files = [...input.files];
    if (!files.length) {
      status.textContent = "Choose a file first.";
      return;
    }
    input.value = "";
    //: One Undo for the lot (L-general-4636); a file that will not read is named and the rest still go in.
    const all = { ids: [], imported: 0 };
    const done = [];
    const failed = [];
    for (const file of files) {
      const form = new FormData();
      form.append("file", file);
      setLabel(status, `ph:spin Importing ${file.name}…`);
      try {
        const result = await (await api.upload("/import/document", form)).json();
        all.ids.push(...(result.ids || []));
        all.imported += result.imported;
        done.push(`${nounCount(result.imported, "note")} from ${result.filename}${result.truncated ? " (stopped at the note limit, the rest wasn't imported)" : ""}`);
      } catch (error) {
        failed.push(files.length > 1 ? `${file.name}: ${error.message}` : error.message);
      }
    }
    status.textContent = [done.length ? `Imported ${done.join(", ")}.` : "", ...failed].filter(Boolean).join(" ");
    if (!done.length) return;
    undoImport(all, status);
    loadEntries().catch(() => {});
  }

  // Moved from settings-panes.js (boot gzip): every caller is in this file.
  const PRIVACY_VERDICTS = {
    stayed_on_this_computer: ["ph:shield-check", "Nothing left this computer.", false],
    local_network: ["ph:wifi-high", "Only devices on your own network were contacted.", false],
    internet: ["ph:globe-hemisphere-west", "This app connected to the internet. Each connection is listed below.", true],
  };

  // Moved from settings-panes.js (boot gzip): every caller is in this file.
  const PRIVACY_SCOPE_WORDS = {
    this_computer: "This computer",
    local_network: "Your network",
    internet: "The internet",
  };

  // --- Settings, Data: "Clear and forget" (Brief 86, decision b) ---------------
  // Four rows (owner, 2026-10-11), each saying what it removes and how much, each
  // undoable from its toast for ten seconds (rule 1.8: `offerUndo`): recent
  // searches in every box (prefs.js `searchRecent`); cached previews and thumbnails
  // (nothing on disk, drawn again, so nothing to put back); the Guide's conversation
  // (its only memory); dismissed suggestions (the server marks them forgotten and
  // can mark them remembered, `/suggestions/dismissed`). Lives in the Data pane's
  // own lazy piece: app.js is at its gzip cap.

  function settingsClearCount(n, one, many) {
    return `${n} ${n === 1 ? one : many}`;
  }

  //: The caches that hold a picture or a preview, by name, with what they hold.
  //: Each is a Map in the file that fills it; one not loaded yet holds nothing.
  function previewCaches() {
    const maps = [];
    if (typeof thumbUrlCache !== "undefined") maps.push(thumbUrlCache);
    if (typeof attachmentMetaCache !== "undefined") maps.push(attachmentMetaCache);
    if (typeof referenceCountsCache !== "undefined") maps.push(referenceCountsCache);
    if (typeof _apiCache !== "undefined") maps.push(_apiCache);
    return maps;
  }

  function previewCount() {
    const board = typeof mapBoardIndexCache !== "undefined" && mapBoardIndexCache ? mapBoardIndexCache.size : 0;
    return previewCaches().reduce((sum, map) => sum + map.size, 0) + board;
  }

  function clearPreviews() {
    for (const map of previewCaches()) map.clear();
    if (typeof mapBoardIndexCache !== "undefined") mapBoardIndexCache = null;
  }

  //: What is in the Guide's transcript: [{role, content}], or [] while it is not loaded.
  function guideTurns() {
    return typeof helpChatHistory !== "undefined" && Array.isArray(helpChatHistory) ? helpChatHistory : [];
  }

  //: Paint one row's sentence and switch its button off when there is nothing to clear.
  function paintClearRow(whatId, buttonId, words, count) {
    const what = $(whatId);
    if (what) what.textContent = words;
    const button = $(buttonId);
    if (button) button.disabled = count === 0;
  }

  async function renderSettingsClear() {
    await ensureModule("searchSuggest");
    ensureModule("browserKept").then(() => renderBrowserKept()).catch(() => {});
    const recents = searchRecentAll();
    const total = Object.values(recents).reduce((sum, list) => sum + list.length, 0);
    paintClearRow(
      "clear-recents-what",
      "clear-recents",
      total
        ? `${settingsClearCount(total, "recent search", "recent searches")} in ${settingsClearCount(Object.keys(recents).length, "search box", "search boxes")}, kept on this device.`
        : "No search box has anything remembered.",
      total
    );
    const previews = previewCount();
    paintClearRow(
      "clear-previews-what",
      "clear-previews",
      previews
        ? `${settingsClearCount(previews, "preview", "previews")} held in this window. They are drawn again when needed, so there is nothing to undo.`
        : "Nothing is held right now. Pictures and map previews are kept here while you browse.",
      previews
    );
    const turns = Math.ceil(guideTurns().length / 2);
    paintClearRow(
      "clear-guide-what",
      "clear-guide",
      turns ? `${settingsClearCount(turns, "question", "questions")} in the Atlas guide's conversation, kept in this window only.` : "The Atlas guide's conversation is empty.",
      turns
    );
    const dismissed = await apiJson("/suggestions/dismissed", { silent: true }).catch(() => null);
    const count = dismissed ? dismissed.total : 0;
    const parts = dismissed ? dismissedWords(dismissed) : "";
    paintClearRow(
      "clear-dismissed-what",
      "clear-dismissed",
      count ? `${settingsClearCount(count, "suggestion", "suggestions")} you said no to${parts ? `: ${parts}` : ""}. Clearing lets the app offer them again.` : "You have not dismissed any suggestion.",
      count
    );
    $("dismissed-toggle")?.classList.toggle("hidden", !count);
    if (!count) $("dismissed-list")?.classList.add("hidden");
    if ($("dismissed-toggle")?.getAttribute("aria-expanded") === "true") $("dismissed-toggle").dispatchEvent(new Event("dismissed-refresh"));
  }

  //: **The dismissed suggestions, one row each** (wc3-1110): what was said no to, and Restore (the row-actions recipe),
  //: which offers just that one again. Its Undo is the Clear all route's, so toast, status bar and Recent changes agree. A
  //: long list filters by typing. Wrapped whole: nothing here joins the shared scope.
  (() => {
    async function renderDismissedList() {
      const list = $("dismissed-list");
      if (!list) return;
      const found = await apiJson("/suggestions/dismissed/items", { silent: true }).catch(() => null);
      const items = found?.items || [];
      const rows = items.map(dismissedRow);
      if (found?.more) {
        const more = document.createElement("li");
        more.className = "muted recent-change-empty";
        more.textContent = `${settingsClearCount(found.more, "more is", "more are")} not shown. Clear all offers every one again.`;
        rows.push(more);
      }
      if (!rows.length) {
        const none = document.createElement("li");
        none.className = "muted recent-change-empty";
        none.textContent = "You have not dismissed any suggestion.";
        rows.push(none);
      }
      list.replaceChildren(...rows);
      listFilter(list, { label: "Filter dismissed suggestions", threshold: 20, rows: ":scope > li.recent-change" })?.refresh();
      function dismissedRow(item) {
        const li = document.createElement("li");
        li.className = "entry-item recent-change";
        const words = document.createElement("div");
        words.className = "recent-change-words";
        const label = document.createElement("span");
        label.className = "recent-change-label";
        label.textContent = item.label;
        const kind = document.createElement("small");
        kind.className = "muted";
        kind.textContent = item.kind_label;
        words.append(label, kind);
        li.append(words, rowActions([{ label: "Restore", title: `Offer this again: ${item.label}`, run: () => dismissedRestore(item) }], `Actions for ${item.label}`));
        return li;
      }

      async function dismissedRestore(item) {
        try {
          const done = await apiJson("/suggestions/dismissed/item/restore", { method: "POST", body: JSON.stringify({ key: item.key }) });
          if (!done.restored) return renderSettingsClear();
          settingsClearDone(
            { kind: "dismissed-one", changes: [], words: `Restored a dismissed suggestion: ${item.label}`, data: { key: item.key, ids: done.ids, tensions: done.tensions, note_tags: done.note_tags } },
            `Restored “${item.label}”: it can be offered again.`
          );
        } catch (error) {
          toast(error.message || voiceLine("failed", "restore that suggestion"), true);
        }
      }
    }

    SURFACES.wire("dismissed-toggle", "click", () => {
      const toggle = $("dismissed-toggle");
      const open = toggle.getAttribute("aria-expanded") !== "true";
      toggle.setAttribute("aria-expanded", String(open));
      $("dismissed-list").classList.toggle("hidden", !open);
      if (open) renderDismissedList();
    });
    SURFACES.wire("dismissed-toggle", "dismissed-refresh", renderDismissedList);
  })();

  dismissedWords.kinds = { dismiss_merge: "name merge", dismiss_link_type: "link type", dismiss_link: "link", dismiss_tension: "contradiction", dismiss_resurface: "old note", dismiss_insight: "insight" };

  function dismissedWords(dismissed) {
    const parts = Object.entries(dismissed.by_kind || {}).map(([kind, n]) => {
      const one = dismissedWords.kinds[kind];
      return settingsClearCount(n, one || kind, one ? `${one}s` : kind);
    });
    if (dismissed.tension_pairs) parts.push(settingsClearCount(dismissed.tension_pairs, "contradiction pair", "contradiction pairs"));
    if (dismissed.note_tags) parts.push(settingsClearCount(dismissed.note_tags, "tag turned down on a note", "tags turned down on notes"));
    return parts.join(", ");
  }

  //: **A clear is a change that can be taken back** (decision c): it is kept in Recent changes with what it removed
  //: (`settingsHistoryAdd`), and its toast's Undo is that same entry's, so the toast, the list and the status bar's Undo
  //: agree. `data` is what the way back needs, small enough to keep.
  function settingsClearDone(change, message) {
    change.at = Date.now();
    change.sig = `${change.kind}:${change.words}`;
    change.label = change.words;
    settingsHistoryAdd(change);
    offerUndo(
      change.words,
      message,
      async () => { await settingsHistoryApply(change, "old"); renderSettingsClear(); },
      async () => { await settingsHistoryApply(change, "new"); renderSettingsClear(); },
      { ms: 10000 }
    );
    if (settingsModalOpen()) renderSettingsClear();
  }

  SURFACES.wire("clear-recents", "click", async () => {
    await ensureModule("searchSuggest");
    const before = searchRecentClearAll();
    const total = Object.values(before).reduce((sum, list) => sum + list.length, 0);
    if (!total) return;
    //: The web panel draws its list from the store: it repaints.
    renderWebSearchHistory();
    settingsClearDone(
      { kind: "recents", changes: [], words: "Cleared recent searches", data: { before } },
      `Cleared ${settingsClearCount(total, "recent search", "recent searches")}.`
    );
  });

  SURFACES.wire("clear-previews", "click", () => {
    const count = previewCount();
    if (!count) return;
    clearPreviews();
    toast(`Cleared ${settingsClearCount(count, "preview", "previews")}. They are drawn again when needed.`);
    renderSettingsClear();
  });

  SURFACES.wire("clear-guide", "click", async () => {
    const turns = guideTurns().slice();
    if (!turns.length) return;
    await ensureModule("helpChat");
    helpChatNewChat();
    settingsClearDone(
      { kind: "guide", changes: [], words: "Cleared the Atlas guide's conversation", data: { turns } },
      `Cleared the Atlas guide's conversation (${settingsClearCount(Math.ceil(turns.length / 2), "question", "questions")}).`
    );
  });

  //: The words come back; the badges and sources under an answer do not.
  function restoreGuideTurns(turns) {
    helpChatNewChat();
    helpChatHistory = turns.slice();
    const empty = $("help-chat-empty");
    if (empty) empty.hidden = true;
    $("help-chat-starters")?.classList.add("hidden");
    for (const turn of turns) renderHelpChatMessage(turn.role, turn.content, [], [], null);
  }

  SURFACES.wire("clear-dismissed", "click", async () => {
    try {
      const done = await apiJson("/suggestions/dismissed/clear", { method: "POST" });
      if (!done.cleared) return;
      settingsClearDone(
        { kind: "dismissed", changes: [], words: "Cleared dismissed suggestions", data: { ids: done.ids, tensions: done.tensions, note_tags: done.note_tags } },
        `Cleared ${settingsClearCount(done.cleared, "dismissed suggestion", "dismissed suggestions")}: they can be offered again.`
      );
    } catch (error) {
      toast(error.message || voiceLine("failed", "clear the dismissed suggestions"), true);
    }
  });


  // --- Settings, Data: "Recent changes" (Brief 86, decision c) -------------------
  // Every Settings change and clear is kept with its way back (owner, 2026-10-11). The last twenty
  // (`SETTINGS_HISTORY_MAX`), newest first, on this device, each `{id, at, kind, label, changes, data, undone}`. The eager
  // half is status.js (`noteSettingChange`, called from every `/preferences` answer and every look key in ai-tools.js);
  // this half keeps the list, paints it, applies Undo or Redo. Kinds: "prefs" (PUT /preferences), "look" (browser-side
  // appearance key), "recents", "dismissed", "guide". A change that cannot be reversed is listed without a button and says
  // so.

  //: Not a change the person made (a mirrored copy, a counter), or not one to keep.
  const SETTINGS_HISTORY_SKIP = new Set(["ui_state", "settings_history", "word_tune"]); //: word_tune: learned while typing, not a choice
  const SETTINGS_HISTORY_SECRET = /key|token|secret|password|salt|hash/i;

  //: A value as a person reads it, short: on/off for a switch, the words for text.
  function settingShown(value) {
    if (value === true || value === "on") return "on";
    if (value === false || value === "off") return "off";
    if (value == null) return "default";
    if (value === "") return "empty";
    if (Array.isArray(value)) return nounCount(value.length, "item");
    if (typeof value === "object") return nounCount(Object.keys(value).length, "item"); // was "changed to changed" (L-general-599)
    const text = String(value);
    return text.length > 24 ? `${text.slice(0, 23)}…` : text;
  }
  const SETTING_NAMES = {
    fontsize: "text size", contrast: "high-contrast mode", perf: "performance mode", "ui-motion": "interface animations",
    "reply-motion": "reveal replies", "panel-pos": "panels open where you left them", "panel-push": "move the app aside for a docked panel",
    "progress-motion": "progress indicators", "avatar-motion": "avatar animation", "avatar-follow": "faces follow the pointer",
    "avatar-buddy": "corner companion", "avatar-buddy-size": "companion size", "avatar-buddy-motion": "companion movement",
    "avatar-buddy-rest": "motion at rest", "avatar-buddy-actions": "companion behaviour", "face-look": "face looks", "dash-mark": "dashboard mark",
    custom_templates: "templates", sensitive_filing: "topics that file themselves", bgArt: "background art", "bg-style": "background style",
    "bg-motion": "background motion", "bg-lean": "background leaning with the mouse", "bg-intensity": "background intensity", "bg-hour": "background time of day",
    "bg-pace": "background pace", "bg-colours": "background colours", "bg-sky": "background weather", "bg-year": "background season",
    "bg-face": "background clock face", "bg-turn": "when the background changes", "bg-mix": "backgrounds to change between",
    "wb-bg-color": "whiteboard background colour", "page-bg": "page background"
  }; //: an abbreviation would read as "Bg style" (347; tests/test_setting_names_347.py)
  function settingName(key) {
    const words = SETTING_NAMES[key] || String(key).replace(/([a-z0-9])([A-Z])/g, "$1 $2").toLowerCase().replace(/[_-]+/g, " ").replace(/\s+/g, " ").trim();
    return words.charAt(0).toUpperCase() + words.slice(1);
  }

  const settingItemKey = (item) => (item && typeof item === "object" ? String(item.name ?? JSON.stringify(item)) : String(item));
  //: An object gets back only the parts the change touched, as a list does: a later act on another part stays.
  function settingPartsSide(from, whole, now) {
    if (![from, whole, now].every((v) => v && typeof v === "object" && !Array.isArray(v)) || JSON.stringify(now) === JSON.stringify(from)) return whole;
    const next = { ...now };
    for (const k of new Set([...Object.keys(from), ...Object.keys(whole)])) {
      if (JSON.stringify(from[k]) === JSON.stringify(whole[k])) continue;
      if (k in whole) next[k] = whole[k];
      else delete next[k];
    }
    return next;
  }

  //: The value to write so that `change` stands on `side` again; undefined unsets the key. A list gets back only what the
  //: change itself added, took out or edited: whole, undoing one skill's delete dropped every skill made since.
  function settingSide(change, side) {
    const whole = side === "old" && change.unset ? undefined : change[side];
    const [from, back, now] = [change[side === "old" ? "new" : "old"] ?? [], whole ?? [], prefsCache?.[change.key]];
    if (![from, back, now].every(Array.isArray)) return settingPartsSide(change[side === "old" ? "new" : "old"], whole, now);
    const was = new Map(from.map((item) => [settingItemKey(item), JSON.stringify(item)]));
    const stays = new Set(back.map(settingItemKey));
    const returned = back.filter((item) => was.get(settingItemKey(item)) !== JSON.stringify(item));
    const next = now.filter((item) => stays.has(settingItemKey(item)) || !was.has(settingItemKey(item)));
    if (JSON.stringify(now) === JSON.stringify(from) || (!returned.length && from.every((item) => stays.has(settingItemKey(item))))) return whole;
    for (const item of returned) {
      const at = next.findIndex((other) => settingItemKey(other) === settingItemKey(item));
      next.splice(at < 0 ? back.indexOf(item) : at, at < 0 ? 0 : 1, item);
    }
    return next;
  }
  settingSide.shown = (changes) => (changes.some((c) => c.key === "skills") ? saveSkillList.shown?.() : null);

  //: A list setting says what was added or taken out, not how long it was
  //: ("Personas: 0 items to 1 item", HR17). "" when it is not one clear act.
  function settingListWords(change) {
    const old = Array.isArray(change.old) ? change.old : change.old == null ? [] : null;
    const next = Array.isArray(change.new) ? change.new : change.new == null ? [] : null;
    if (!old || !next) return "";
    const nameOf = (item) => String(item?.name ?? item?.title ?? item).replace(/[_-]+/g, " ");
    const apart = (list, other, by) => ((seen) => list.filter((item) => !seen.has(by(item))))(new Set(other.map(by)));
    const added = apart(next, old, settingItemKey);
    const removed = apart(old, next, settingItemKey);
    const where = settingName(change.key).toLowerCase(); // below: one item edited in its row, or "Skills: 1 item to 1 item"
    const [edited, second] = old.length === next.length ? apart(next, old, (item) => JSON.stringify(item)) : [];
    if (edited && !second) return added.length ? `Renamed ${nameOf(removed[0])} to ${nameOf(edited)} in ${where}` : `Edited ${nameOf(edited)} in ${where}`;
    if (added.length + removed.length !== 1) return "";
    const [item] = added.length ? added : removed;
    if (change.key === "disabled_tools") return `${added.length ? "Turned off" : "Turned on"} ${nameOf(item)}`;
    return `${added.length ? "Added" : "Removed"} ${nameOf(item)} ${added.length ? "to" : "from"} ${where}`;
  }

  //: The control of a stored key: `pref-<key>` in the form, or a look's own list, whose id is its key ("Avatar buddy: default to custom").
  function settingControl(key) {
    if (typeof document === "undefined") return null;
    const own = document.getElementById(key);
    return document.getElementById(`pref-${String(key).replace(/_/g, "-")}`) || (own?.localName === "select" ? own : null);
  }

  //: The words the settings form shows for a stored key (`pref-<key>` with dashes), when it is a short one-liner;
  //: "" otherwise, and the key's own words stand in (L-general-91: a toast named "Before includes day").
  function settingLabelFor(key) {
    const input = settingControl(key);
    const label = input && (input.closest("label") || document.querySelector(`label[for="${input.id}"]`));
    const said = label ? label.textContent.replace(/\s+/g, " ").trim() : input?.getAttribute("aria-label") || "";
    return said && said.length <= 48 ? said : "";
  }

  //: A list's choice in its own words ("24 hour"), not the value it stores ("24").
  function settingChoiceShown(key, value) {
    const choice = value != null && [...(settingControl(key)?.options || [])].find((option) => option.value === String(value));
    if (!choice) return settingShown(value);
    return choice.textContent.includes("(default)") ? "default" : settingShown(choice.textContent.replace(/\s*\(.*/, "").trim());
  }

  function settingChangeWords(change) {
    if (change.words) return change.words;
    const [first] = change.changes;
    const said = change.changes.length === 1 ? settingListWords(first) : "";
    if (said) return said;
    const more = change.changes.length > 1 ? ` and ${change.changes.length - 1} more` : "";
    const label = change.kind === "prefs" ? settingLabelFor(first.key) : "";
    const empty = { quiet_hours: "off", reminder_time: "09:00" }[first.key]; // what "" means there
    const shown = (value) => (empty && !value ? empty : settingChoiceShown(first.key, value));
    const moved = `${shown(first.old)} to ${shown(first.new)}${more}`;
    //: A label with its own colon ("Count the day itself in before: searches") cannot take a second one.
    if (label) return label.includes(":") ? `${label} changed from ${moved}` : `${label}: ${moved}`;
    return `${settingName(first.key)}: ${moved}`;
  }

  const settingsSent = (body) => { try { return JSON.parse(body); } catch { return null; } };
  //: A `/preferences` PUT, diffed against the answer before it (status.js hands both over) on the keys it sent
  //: (`body` and its `unset`), never a flag the server set beside them (L-world-class-941). The look settings
  //: reach the notebook as the `ui_state` copy (ai-tools.js `saveUiState`), each look key a change of its own.
  function settingsPrefsSeen(before, data, body, noToast) {
    const changes = [];
    const asked = settingsSent(body);
    const sent = asked && new Set([...Object.keys(asked), ...[asked.unset || []].flat()]);
    for (const key of Object.keys(data)) {
      if ((sent && !sent.has(key)) || SETTINGS_HISTORY_SKIP.has(key) || SETTINGS_HISTORY_SECRET.test(key)) continue;
      if (JSON.stringify(data[key]) === JSON.stringify(before[key])) continue;
      changes.push({ key, old: before[key], new: data[key] });
    }
    if (changes.length) noteSettingChange({ kind: "prefs", changes }, { noToast });
    const [was, now] = sent && !sent.has("ui_state") ? [{}, {}] : [before.ui_state || {}, data.ui_state || {}];
    const looks = [...new Set([...Object.keys(was), ...Object.keys(now)])]
      .filter((key) => (LOOK_KEYS.includes(key) || key === "themePreset") && was[key] !== now[key])
      .filter((key) => {
        const { [key]: said } = settingsPrefsSeen.said;
        delete settingsPrefsSeen.said[key];
        return said === undefined || said !== now[key];
      })
      .map((key) => ({ key, old: was[key] ?? null, new: now[key] ?? null }));
    if (looks.length) noteSettingChange({ kind: "look", changes: looks });
  }

  //: A look kept on this device, or not part of a theme (text size, zoom, motion), is in no `/preferences` diff above:
  //: the pane reports it, for the same toast and Undo.
  settingsPrefsSeen.onDevice = (changes) => {
    for (const c of changes) if (LOOK_KEYS.includes(c.key)) settingsPrefsSeen.said[c.key] = c.new;
    noteSettingChange({ kind: "look", changes });
  };
  //: Theme looks already said by the line above, so the `/preferences` answer that follows does not say them again.
  settingsPrefsSeen.said = {};

  //: The change a coalescing tick continues, and the toast that will offer its Undo.
  const settingFresh = { last: null };

  //: What a change touched inside a list or an object, so two acts on one key stay two steps (L-general-3231: a skill
  //: deleted and another added at once was one Undo). An item added or taken is never a tick of the change before it.
  function settingPart(c) {
    const [was, now] = [c.old ?? (Array.isArray(c.new) ? [] : {}), c.new ?? (Array.isArray(c.old) ? [] : {})];
    if (typeof was !== "object" || typeof now !== "object") return c.key;
    if (Array.isArray(now) && was.length !== now.length) return `${c.key}#${(settingFresh.n = (settingFresh.n || 0) + 1)}`;
    const parts = [...new Set([...Object.keys(was), ...Object.keys(now)])].filter((k) => JSON.stringify(was[k]) !== JSON.stringify(now[k]));
    return `${c.key}.${parts.join("+")}`;
  }

  //: `change`: {kind, changes: [{key, old, new}], ...}; `words` overrides the
  //: line; `quiet` keeps it off the toast (the caller raised its own Undo).
  function noteSettingChange(change, { quiet = false, noToast = false } = {}) {
    change.at = Date.now();
    if (settingsLook.hush > change.at) quiet = true; //: a reset in settings-rows.js holds its own Undo
    //: A look the Appearance buttons changed raised its own toast and Undo (settings.js).
    const look = change.kind === "look" || change.changes.every((c) => c.key.startsWith("status_bar_"));
    if (look && settingsLook.quiet > change.at) {
      quiet = true;
      change.words = settingsLook.quietWords || change.words;
    }
    change.sig = `${change.kind}:${change.words || ""}:${change.changes.map(settingPart).sort().join(",")}`;
    //: A slider or a typed field is one change, however many ticks: the first
    //: value it had stays the way back.
    const last = settingFresh.last;
    let joined = false;
    const first = (c) => last.change.changes.find((p) => p.key === c.key);
    const back = () => last.change.changes.length === change.changes.length && change.changes.every((c) => first(c) && JSON.stringify(first(c).old) === JSON.stringify(c.new));
    if (last && change.at - last.change.at < 2500 && (last.change.sig === change.sig || back())) {
      change.changes.forEach((c, i) => {
        const before = first(c);
        if (before) change.changes[i] = { ...c, old: before.old };
      });
      clearTimeout(last.timer);
      //: The tick this one continues leaves the stack: one Ctrl+Z for the whole drag.
      const spent = undoStack.indexOf(last.action);
      if (spent !== -1) undoStack.splice(spent, 1);
      joined = true;
    }
    //: On, then off again inside the window: the way back is where it started, so there is nothing to say or to undo
    //: (the toast read "off to off", L-general-91). The first tick's history entry goes too.
    if (joined && change.changes.every((c) => JSON.stringify(c.old) === JSON.stringify(c.new))) {
      settingsHistoryDropLast(last.change.sig);
      settingFresh.last = null;
      return;
    }
    change.label = settingChangeWords(change);
    settingFresh.last = { change, timer: 0, action: null };
    settingsHistoryAdd(change);
    //: A switch or a choice is a step on the one stack (L694), so Ctrl+Z and the
    //: status bar reach it; a caller that raised its own Undo (`quiet`) has one.
    if (!quiet) {
      const action = pushUndo(change.label, () => settingsHistoryApply(change, "old"), () => settingsHistoryApply(change, "new"));
      action.settingChange = change;
      settingFresh.last.action = action;
    }
    if (quiet || noToast) return;
    //: One notice, with the Undo and long enough to use: the toast the control
    //: raised for its own change (a "Saved", found by its age: `toastAt`, stamped when it was drawn;
    //: `getAnimations()` here forced a layout of the whole page, 87 to 189 ms per change, L-general-649) makes way for this one, which waits for it.
    settingFresh.last.timer = setTimeout(() => {
      for (const note of toastHost().querySelectorAll(".toast:not(.error)")) {
        //: One with a button of its own offers something else ("The animated background is off. Turn it on") and stays.
        if (note.about !== "setting" && !note.toastAct && Date.now() - (note.toastAt || 0) < 700) note.remove();
      }
      toastAction(change.label, "Undo", () => settingsHistoryUndo(change), { ms: 10000, record: false, about: "setting" });
    }, 600);
  }

  //: Every box's remembered searches at once (prefs.js keeps one list per scope).
  function searchRecentAll() {
    const found = {};
    const store = prefsStore();
    for (let i = 0; store && i < store.length; i++) {
      const name = store.key(i) || "";
      const scope = name === "webSearchHistory" ? "web" : name.startsWith(SEARCH_RECENT_PREFIX) ? name.slice(SEARCH_RECENT_PREFIX.length) : "";
      const list = scope ? searchRecent.load(scope) : [];
      if (list.length) found[scope] = list;
    }
    return found;
  }

  function searchRecentClearAll() {
    const before = searchRecentAll();
    for (const scope of Object.keys(before)) searchRecent.clear(scope);
    return before;
  }

  function searchRecentRestore(before) {
    for (const [scope, list] of Object.entries(before || {})) prefs.setJSON(searchRecent.key(scope), list);
  }

  const SETTINGS_HISTORY_KEY = "settingsHistory";
  const SETTINGS_HISTORY_MAX = 20;
  //: The largest stored entry; past it the way back is dropped and the row says so.
  const SETTINGS_HISTORY_ENTRY_BYTES = 12000;

  const settingsHistoryBigKept = new Map();

  function settingsHistoryLoad() {
    return prefs.json(SETTINGS_HISTORY_KEY, []).filter((entry) => entry && typeof entry === "object" && entry.id);
  }

  function settingsHistorySave(list) {
    prefs.setJSON(SETTINGS_HISTORY_KEY, list.slice(0, SETTINGS_HISTORY_MAX));
  }

  //: The entry as it is kept: a way back that was never known or is too big is dropped, and the row says "Can't be undone"
  //: rather than offering a button that would fail.
  function settingsHistoryEntry(change) {
    const entry = { ...change, id: change.id || `${change.at}-${Math.random().toString(36).slice(2, 6)}` };
    //: A setting that was never set has no old value to send back: Undo asks the
    //: notebook to unset it (`unset` on PUT /preferences), so every row can undo.
    if (entry.kind === "prefs") entry.changes = (entry.changes || []).map((c) => (c.old === undefined ? { ...c, old: null, unset: true } : c));
    const big = JSON.stringify(entry).length > SETTINGS_HISTORY_ENTRY_BYTES;
    if (big) {
      //: Too big for the browser's store: the way back is held in memory, so it
      //: undoes until the page reloads, and the row says so after that.
      settingsHistoryBigKept.set(entry.id, { changes: entry.changes, data: entry.data });
      entry.big = true;
      entry.changes = (entry.changes || []).map((c) => ({ key: c.key }));
      entry.data = null;
    }
    change.id = entry.id;
    return entry;
  }

  //: Called by status.js `noteSettingChange` once this file is here.
  function settingsHistoryAdd(change) {
    const list = settingsHistoryLoad();
    const entry = settingsHistoryEntry(change);
    //: A slider's ticks are one change (status.js carried the first old value
    //: forward): this replaces the entry the last tick made.
    if (list[0] && list[0].sig === entry.sig && entry.at - list[0].at < 2500) list.shift();
    list.unshift(entry);
    settingsHistorySave(list);
    renderSettingsHistory();
  }

  //: The entry a coalescing tick made, when it is still the newest of that kind.
  function settingsHistoryDropLast(sig) {
    const list = settingsHistoryLoad();
    if (!list[0] || list[0].sig !== sig) return;
    list.shift();
    settingsHistorySave(list);
    renderSettingsHistory();
  }

  function settingsHistoryFind(change) {
    return settingsHistoryLoad().find((entry) => entry.id === change.id) || null;
  }

  //: Reapply one side of a change: "old" is Undo, "new" is Redo. The dock's own switches (chat mode, Web, mute) are drawn
  //: from what they last wrote, so an Undo or Redo of one repaints them; every other control is drawn from the saved value
  //: when its pane opens.
  async function settingsHistoryApply(change, side) {
    //: Nested, not shared: only an Undo here repaints the dock (the global-scope ratchet).
    function settingsRepaintDock(body) {
      if ("tools_enabled" in body) {
        $("tools-toggle").checked = body.tools_enabled === true;
        renderChatModeSeg();
      }
      if ("web_search_enabled" in body) renderWebSearchToggle();
      if ("reminder_time" in body || "snooze_minutes" in body || "quiet_hours" in body) ensureModule("settingsControls").then(() => renderPrefs.ringChanged());
      if ("notifications_muted_except_reminders" in body) {
        renderNotifMuteToggle();
        renderNotificationBadge();
      }
    }
    const kept = settingsHistoryFind(change) || change;
    const held = kept.big ? settingsHistoryBigKept.get(kept.id) : null;
    if (held) Object.assign(kept, held);
    if (kept.noUndo || change.noUndo || (kept.big && !held)) throw new Error("That change can't be undone: its old value was not kept.");
    settingsHistoryBusy = true;
    try {
      if (kept.kind === "prefs") {
        const body = {};
        const unset = [];
        for (const c of kept.changes) {
          const value = settingSide(c, side);
          if (value === undefined) unset.push(c.key);
          else body[c.key] = value;
        }
        if (unset.length) body.unset = unset;
        prefsCache = await apiJson("/preferences", { method: "PUT", noHistory: true, body: JSON.stringify(body) });
        settingsRepaintDock(body);
        //: The avatar look is also held in memory, and every later autosave sends
        //: that copy: left stale, the next unrelated change put the undone look back.
        if ("avatar_style" in body || unset.includes("avatar_style")) {
          await ensureModule("characters");
          await ensureModule("companionSettings");
          setOwnNameMarkStyle(body.avatar_style || {});
          repaintOwnFace();
        }
      } else if (kept.kind === "look") {
        for (const c of kept.changes) {
          if (c[side] == null) prefs.remove(c.key);
          else prefs.set(c.key, c[side]);
        }
        //: The path a fresh load applies the look by (the saved themes' own Apply).
        applyThemeChoice(prefs.get("theme", "system"), false);
        applyAppearance();
        await settingsRedrawOwn(kept.changes);
        settingsLookDrawn();
        //: The Undo's own copy to the notebook, sent now and marked, so the debounced mirror has nothing left to send. A
        //: 2.5 s busy window used to cover it and swallowed the next real change too (L-world-class-49).
        clearTimeout(uiStateSaveTimer);
        if (uiStateSeeded) {
          const state = uiStatePayload();
          await apiJson("/preferences", { method: "PUT", noHistory: true, silent: true, body: JSON.stringify({ ui_state: state }) });
          uiStateOnServer = JSON.stringify(state);
          uiStateRememberSynced(state);
        }
      } else if (kept.kind === "recents") {
        await ensureModule("searchSuggest");
        if (side === "old") searchRecentRestore(kept.data.before);
        else for (const scope of Object.keys(kept.data.before)) searchRecent.clear(scope);
        renderWebSearchHistory();
        renderWebPanelMenu(webEngineInfo);
      } else if (kept.kind === "dismissed") {
        if (side === "old") await apiJson("/suggestions/dismissed/restore", { method: "POST", body: JSON.stringify(kept.data) });
        else kept.data = await apiJson("/suggestions/dismissed/clear", { method: "POST" });
      } else if (kept.kind === "dismissed-one") {
        if (side === "old") await apiJson("/suggestions/dismissed/restore", { method: "POST", body: JSON.stringify(kept.data) });
        else {
          const again = await apiJson("/suggestions/dismissed/item/restore", { method: "POST", body: JSON.stringify({ key: kept.data.key }) });
          kept.data = { ...again, key: kept.data.key };
        }
      } else if (kept.kind === "guide") {
        await ensureModule("helpChat");
        if (side === "old") restoreGuideTurns(kept.data.turns);
        else helpChatNewChat();
      }
    } finally {
      settingsHistoryBusy = false;
    }
    await settingSide.shown(kept.changes);
    kept.undone = side === "old";
    if (held) {
      settingsHistoryBigKept.set(kept.id, { changes: kept.changes, data: kept.data });
      kept.changes = kept.changes.map((c) => ({ key: c.key }));
      kept.data = null;
    }
    const list = settingsHistoryLoad().map((entry) => (entry.id === kept.id ? kept : entry));
    settingsHistorySave(list);
    change.undone = kept.undone;
    renderSettingsHistory();
    //: The pane in front shows the value that is now true.
    if (settingsModalOpen()) showSettingsSection(currentSettingsSection);
  }

  //: What a look put back is drawn by beside its variables: the background, and the Appearance pane. The pane draws itself
  //: when it is opened, so only while it is the one shown: before that its code may not be loaded, and the Undo still works.
  function settingsLookDrawn() {
    if (bgArtOn()) startBgArt();
    else stopBgArt();
    if (currentSettingsSection === "appearance") renderAppearance();
  }

  //: What a control of its own draws besides `applyAppearance`, for an Undo of the look it set.
  async function settingsRedrawOwn(changes) {
    if (changes.some((c) => c.key === "contrast")) document.documentElement.dataset.contrast = prefs.get("contrast", "off");
    if (!changes.some((c) => /^(atlas|face|assistant|dash|avatar)-/.test(c.key))) return;
    await ensureModule("characters");
    await ensureModule("companionSettings");
    atlasRepaint();
    nameMarkRepaintAll();
    repaintAssistantAvatars();
    paintDashEmblem();
    nameMarkBuddyMotionApply();
  }

  async function settingsHistoryUndo(change) {
    try {
      await settingsHistoryApply(change, "old");
      //: The step `noteSettingChange` put on the stack is spent by this Undo.
      const live = undoStack.findIndex((action) => action.settingChange === change);
      if (live !== -1) undoStack.splice(live, 1);
      //: Through the one undo contract (status.js, rule 1.8): an undone change
      //: waits on the redo side, so Redo and Ctrl+Y reach it like any other.
      const action = pushUndo(change.label, () => settingsHistoryApply(change, "old"), () => settingsHistoryApply(change, "new"));
      action.settingChange = change;
      settleUndoFromToast(action);
      toast(`Undone: ${change.label}`);
    } catch (error) {
      toast(error.message || voiceLine("failed", "undo that setting change"), true);
    }
  }

  async function settingsHistoryRedo(change) {
    try {
      await settingsHistoryApply(change, "new");
      //: Done again here, so the redo that waited for it (above) is spent.
      const waiting = redoStack.findIndex((action) => action.settingChange === change);
      //: Done again here, it is a step to undo once more.
      if (waiting !== -1) undoStack.push(...redoStack.splice(waiting, 1));
      renderUndoBar();
      toast(`Done again: ${change.label}`);
    } catch (error) {
      toast(error.message || voiceLine("failed", "do that again"), true);
    }
  }

  function settingsHistoryRow(entry) {
    const li = document.createElement("li");
    li.className = "entry-item recent-change";
    if (entry.undone) li.classList.add("is-undone");
    const words = document.createElement("div");
    words.className = "recent-change-words";
    const label = document.createElement("span");
    label.className = "recent-change-label";
    label.textContent = entry.label;
    const when = document.createElement("small");
    when.className = "muted";
    const ago = relativeTime(new Date(entry.at).toISOString());
    const gone = entry.noUndo || (entry.big && !settingsHistoryBigKept.has(entry.id));
    when.textContent = entry.undone ? `${ago} · undone` : gone ? `${ago} · can't be undone` : ago;
    words.append(label, when);
    li.appendChild(words);
    if (!gone) {
      //: The row-actions recipe (DESIGN.md): a quiet text action, not a bordered
      //: tonal button (INBOX 848).
      const again = entry.undone;
      li.appendChild(
        rowActions(
          [{
            label: again ? "Do again" : "Undo",
            title: again ? `Make this change again: ${entry.label}` : `Put it back: ${entry.label}`,
            run: () => (again ? settingsHistoryRedo(entry) : settingsHistoryUndo(entry)),
          }],
          `Actions for ${entry.label}`
        )
      );
    }
    return li;
  }

  function renderSettingsHistory() {
    //: Not `$`: that builds the Settings window to find it, 100 ms of every light or dark press at 4x CPU. The section
    //: draws the list when it opens (settings-sections.js).
    const list = document.getElementById("recent-changes-list");
    if (!list) return;
    const entries = settingsHistoryLoad();
    if (!entries.length) {
      const none = document.createElement("li");
      none.className = "muted recent-change-empty empty-line";
      none.textContent = "Nothing changed yet. Changes you make in Settings appear here.";
      list.replaceChildren(none);
      return;
    }
    list.replaceChildren(...entries.map(settingsHistoryRow));
  }

  Object.assign(window, { renderPrivacyRange, renderPrivacyReceipt, renderStorageBreakdown, renderBackups, renderBackupRetention, backupNow, importDirectory, undoImport, undoKept, importMarkdown, importDocument, renderSettingsClear, settingsClearDone, settingsPrefsSeen, settingsHistoryBigKept, renderSettingsHistory });
})();
