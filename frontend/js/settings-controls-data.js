// settings-controls-data.js: duplicate merge, backups, the skill editor, status bar slots and MCP clients.
// Split out of settings-controls.js (L-world-class-914): wrapped, sharing `window.SettingsControlsKit` (`SC`) with its siblings, loaded after it in the `settingsControls` bundle (lazy-entries.js), in the order that list gives.

(() => {
  const SC = window.SettingsControlsKit;
  const { wire } = SC;
  wire("skill-add").addEventListener("click", addSkill);

  wire("profile-delete").addEventListener("click", deleteProfile);

  //: Delete everything (L-general-991): a copy offered first, then the word and the password; the
  //: server takes its own copy before it deletes. The page reloads on an empty notebook.
  wire("erase-backup").addEventListener("click", () => {
    const now = $("backup-now");
    $("erase-backup-status").textContent = now ? "Saving a copy. It is listed in Backups." : "Open Backups to save a copy.";
    if (now) now.click();
  });
  wire("erase-submit").addEventListener("click", async () => {
    const status = $("erase-status");
    status.textContent = "";
    if ($("erase-word").value.trim().toUpperCase() !== "DELETE") {
      status.textContent = "Type DELETE to confirm.";
      return $("erase-word").focus();
    }
    if (!$("erase-password").value) {
      status.textContent = "Enter your password.";
      return $("erase-password").focus();
    }
    const button = $("erase-submit");
    if (button.disabled) return;
    button.disabled = true;
    try {
      const done = await apiJson("/notebook/erase", {
        method: "POST",
        body: JSON.stringify({ password: $("erase-password").value, word: $("erase-word").value }),
        ownsAuthErrors: true,
      });
      $("erase-password").value = $("erase-word").value = "";
      button.disabled = false;
      status.textContent = "Deleted. A copy was saved first.";
      //: Undo restores that copy (the notes, not attached files); redo points back here, as it needs the password again.
      offerUndo("Deleted everything", "Everything was deleted. Undo brings your notes back from the copy.",
        async () => {
          await apiJson("/backups/restore", { method: "POST", body: JSON.stringify({ name: done.backup }) });
          toast("Notes restored from the copy. Attached files are not in it.");
          location.reload();
        },
        async () => toast("To delete everything again, use Delete everything in Settings.", "info"));
      loadEntries().catch(() => {});
    } catch (error) {
      $("erase-password").value = "";
      button.disabled = false;
      status.textContent = error.message || "Nothing was deleted.";
    }
  });

  // ---- from wiring.js (search-boot-1005): renderDuplicateGroups ----
  // Moved whole. Every use is in this file, so it is not needed before this file loads.

  function renderDuplicateGroups(groups) {
    const box = $("duplicate-groups");
    box.replaceChildren();
    for (const group of groups) {
      const card = document.createElement("div");
      card.className = "duplicate-group";

      const head = document.createElement("p");
      head.className = "muted";
      head.textContent = `${nounCount(group.count || group.entries.length, "note")} · ${Math.round(group.similarity * 100)}% alike`;
      card.appendChild(head);

      // Every note ticked by default: the whole point is merging the group.
      const chosen = new Set(group.entries.map((e) => e.id));
      for (const entry of group.entries) {
        const label = document.createElement("label");
        label.className = "duplicate-note";
        const box2 = document.createElement("input");
        box2.type = "checkbox";
        box2.checked = true;
        box2.addEventListener("change", () => {
          if (box2.checked) chosen.add(entry.id);
          else chosen.delete(entry.id);
          merge.disabled = chosen.size < 2;
        });
        const text = document.createElement("span");
        text.textContent = clipText(notePreviewText(entry.content), 160);
        label.append(box2, text);
        card.appendChild(label);
      }

      const row = document.createElement("div");
      row.className = "row";
      const merge = smallButton("ph:arrows-merge Merge these", "Combine them into one note", async () => {
        await mergeDuplicateGroup([...chosen], card);
      }, false);
      const useAi = document.createElement("label");
      useAi.className = "muted";
      const aiBox = document.createElement("input");
      aiBox.type = "checkbox";
      aiBox.id = `merge-ai-${group.entries[0].id}`;
      // Only offer the AI when it can actually do the job.
      const aiReady = !aiIsOff(true);
      aiBox.checked = aiReady;
      aiBox.disabled = !aiReady;
      useAi.append(aiBox, document.createTextNode(
        aiReady ? " let Atlas write the merged note" : " Atlas is not running: notes will be joined"
      ));
      card.dataset.aiBoxId = aiBox.id;
      row.append(merge, useAi);
      card.appendChild(row);
      box.appendChild(card);
    }
  }

  // ---- from wiring.js (search-boot-1005): mergeDuplicateGroup ----
  // Moved whole. Every use is in this file, so it is not needed before this file loads.

  async function mergeDuplicateGroup(ids, card) {
    if (ids.length < 2) return;
    const aiBox = document.getElementById(card.dataset.aiBoxId);
    const useAi = !!(aiBox && aiBox.checked);
    const status = $("duplicate-status");

    // Show what it will say BEFORE anything changes, merging is the one action
    // here that can quietly lose writing, so it shouldn't be a leap of faith.
    status.classList.remove("error");
    status.textContent = "Working out the merged note…";
    let preview;
    try {
      preview = await apiJson("/duplicates/preview", {
        method: "POST",
        body: JSON.stringify({ ids, use_ai: useAi }),
      });
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
      return;
    }
    status.textContent = "";

    const ok = (await confirmDialog(
      `Merge ${nounCount(ids.length, "note")} into one?\n\n` +
        `The merged note will read:\n\n${preview.merged.slice(0, 400)}` +
        `${preview.merged.length > 400 ? "…" : ""}\n\n` +
        `The other ${ids.length - 1} go to the bin, so this is undoable.`
    ));
    if (!ok) return;

    //: The kept note's words and tags as they were, for Undo (INBOX 537): the
    //: others went to the bin, so Undo also brings them back.
    const keeper = await fullEntry(ids[0]).catch(() => null);
    try {
      const result = await apiJson("/duplicates/merge", {
        method: "POST",
        body: JSON.stringify({ ids, use_ai: useAi }),
      });
      card.remove();
      const binned = result.binned_ids || [];
      const swap = (back) => async () => {
        if (keeper) await api(`/entries/${result.id}`, { method: "PUT", body: JSON.stringify(back ? { content: keeper.content, tags: keeper.tags } : { content: result.content }) });
        for (const id of binned) await api(back ? `/entries/${id}/restore` : `/entries/${id}`, { method: back ? "POST" : "DELETE" });
        await refreshEntries([result.id, ...binned]);
      };
      const action = pushUndo(`Merged ${nounCount(result.merged_count, "note")}`, swap(true), swap(false));
      toastAction(`Merged ${nounCount(result.merged_count, "note")}${result.used_ai ? " with Atlas" : ""}.`, "Undo", async () => {
        settleUndoFromToast(action);
        await swap(true)();
      });
      await refreshEntries([result.id, ...binned]);
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
    }
  }

  // Moved from settings-panes.js (boot gzip): every caller is in this file.
  //: Restoring replaces the notebook and ends every session, so the page is
  //: reloaded afterwards: the lock screen is the honest next thing to see.
  async function restoreFullBackup() {
    const input = $("restore-bundle-file");
    const status = $("restore-bundle-status");
    const file = input.files[0];
    if (!file) return;
    input.value = "";
    const sealed = /\.mmenc$/i.test(file.name);
    const password = $("restore-bundle-password").value;
    if (sealed && !password) {
      status.textContent = "That file is sealed. Enter its password, then choose it again.";
      return;
    }
    if (
      !(await confirmDialog(
        "Restore this backup? Your current notebook is snapshotted first, then replaced by the one in the file."
      ))
    )
      return;
    const form = new FormData();
    form.append("file", file, file.name);
    form.append("password", password);
    setLabel(status, "ph:spin Restoring…");
    try {
      const response = await api.upload("/backups/bundle/restore", form);
      const result = await response.json();
      $("restore-bundle-password").value = "";
      status.textContent = `Restored, with ${result.files} attached file${result.files === 1 ? "" : "s"}. Reloading to unlock it.`;
      setTimeout(() => location.reload(), 1200);
    } catch (error) {
      status.textContent = error.message || "The restore did not work. Nothing was changed.";
    }
  }

  // Moved from settings-panes.js (boot gzip): every caller is in this file.
  //: The full backup is a POST, not `/export/backup`'s GET, so a password goes
  //: in the body and not in an address that lands in a log. With one the file is
  //: a sealed .mmenc (`core/backup_bundle.py`); without, the same zip as before.
  async function exportFullBackup() {
    const field = $("export-backup-password");
    const password = field ? field.value : "";
    const response = await api("/backups/bundle", {
      method: "POST",
      body: JSON.stringify({ password: password || null }),
    });
    await saveFile(password ? "tessellate-backup.mmenc" : "tessellate-backup.zip", await response.blob());
    if (field) field.value = "";
  }

  // Moved from settings-panes.js (boot gzip): every caller is in this file.
  async function deleteProfile() {
    if (!(await confirmDialog("Delete your profile text? Atlas will stop personalising answers."))) return;
    prefsCache = await apiJson("/preferences", {
      method: "PUT",
      body: JSON.stringify({ user_profile: "", profile_enabled: false }),
    });
    await renderPrefs();
    toast("Profile data deleted.");
  }

  // Moved from skills.js (boot gzip): every caller is in this file.
  // Merge imported {name, prompt} items over existing ones (imports win
  // on a name clash), used by both skills and personas.
  function mergeNamedPrompts(existing, imported) {
    const cleaned = (imported || []).filter(
      (item) => item && typeof item.name === "string" && typeof item.prompt === "string"
    );
    if (!cleaned.length) return null;
    const names = new Set(cleaned.map((item) => item.name));
    return [...existing.filter((item) => !names.has(item.name)), ...cleaned];
  }

  // Moved from settings.js (boot gzip): a listener inside the Settings window.
  //: **A pane's "New ..." in its bar** (design-rows-1005): Personas, Skills and
  //: Templates carry it in their dock, `data-opens` naming the form's first
  //: field and `data-cancel` the form's Cancel edit. One listener for all
  //: three: it ends an edit in progress (a New that filled the form with the
  //: skill being edited would be a second Edit), opens the form's fold, brings
  //: the form into view under the sticky dock, and puts the cursor in Name.
  document.getElementById("settings-modal")?.addEventListener("click", (event) => {
    const opener = event.target.closest("[data-opens]");
    if (!opener) return;
    const field = document.getElementById(opener.dataset.opens);
    if (!field) return;
    const cancel = opener.dataset.cancel && document.getElementById(opener.dataset.cancel);
    if (cancel && !cancel.classList.contains("hidden")) cancel.click();
    const fold = field.closest("details");
    if (fold) fold.open = true;
    //: The field, not its group: on a phone the Skills form is taller than
    //: the window, and centring the group left Name under the sticky dock.
    field.scrollIntoView({ block: "center" });
    field.focus({ preventScroll: true });
  });

  // Moved from skills.js (boot gzip): Settings, Skills' Add is its only caller.
  async function addSkill() {
    const name = $("skill-name").value.trim();
    const promptText = $("skill-prompt").value.trim();
    const status = $("skill-status");
    status.classList.remove("error");
    if (!name || !promptText) {
      status.textContent = "Both a name and a request are needed.";
      return;
    }
    // Drop any skill with the new name AND (when editing) the one being edited,
    // so saving updates in place and even a rename doesn't leave a duplicate.
    const custom = customSkills().filter(
      (s) => s.name !== name && s.name !== editingSkillName
    );
    const verify = chosenSkillVerify();
    custom.push({
      name,
      prompt: promptText,
      description: $("skill-description").value.trim(),
      steps: SC.textToSteps($("skill-steps").value),
      tools: chosenSkillTools(),
      inputs: SC.textToInputs($("skill-inputs").value),
      ...(verify ? { verify } : {}),
    });
    const wasEditing = editingSkillName;
    try {
      await saveSkillList(custom);
    } catch (error) {
      // The server validates both ways in, so this is the same message the AI
      // would get for the same mistake, an undeclared {{placeholder}}, say.
      status.classList.add("error");
      status.textContent = error.message;
      return;
    }
    await skillEditor("stop");
    status.textContent = wasEditing ? `Updated “${name}”.` : `Saved “${name}”.`;
  }

  //: The block the editor sends, or null. Built here rather than assembled in
  //: `addSkill` so the shape has one home: the server validates it again
  //: (`skills.verify_spec`) and its complaint is what the status line shows.
  function chosenSkillVerify() {
    const tool = $("skill-verify-tool").value;
    if (!tool) return null;
    const predicate = $("skill-verify-expect").value;
    const block = {
      tool,
      expect: {
        [predicate]: predicate === "unchanged" ? true : Number($("skill-verify-value").value) || 0,
      },
    };
    if ($("skill-verify-untagged").checked) {
      block.args = { untagged: true };
      //: `count_notes` answers a filtered question in `count` and an unfiltered
      //: one in `total`, and the verifier tries `total` first, so a filtered
      //: block that did not name its field would read the number it is
      //: filtering away from.
      block.field = "count";
    }
    return block;
  }

  function chosenSkillTools() {
    const box = $("skill-tool-list");
    if (!box) return [];
    return [...box.querySelectorAll("input:checked")].map((input) => input.value);
  }

  // ---- from spaces-find.js: the status bar's slots, drawn only in Settings ----

  //: What shows in the status bar.
  //
  // Asked for: "allow more stuff to be added and removed to the bottom status
  // bar?? maybe??" The bar is a permanent strip across the bottom of every
  // screen, so what belongs on it is taste rather than correctness.
  //
  // **Stored as what is hidden, not what is shown**, and that choice is the
  // whole of the forward-compatibility story: a slot added in a later version
  // appears by default for everyone, instead of being invisible to every user
  // who ever opened this screen and saved a list that could not have named it.
  //
  // Only the slots that are *always* there are listed. The offline badge, the
  // power-saver badge and the running-job slot appear when there is something
  // to say and hide themselves again, and hiding a warning you asked for is a
  // different kind of setting from tidying a permanent one away.
  const STATUS_SLOTS = [
    { key: "ai", label: "AI status", hint: "The dot and emblem saying what the local model is doing" },
    { key: "notes", label: "Note count", hint: "How many notes you have, as a link to them" },
    { key: "reminders", label: "Reminders", hint: "Open and due reminders" },
    { key: "nav", label: "Back and forward", hint: "Move between the pages you have visited" },
    { key: "undo", label: "Undo and redo", hint: "The same undo the rest of the app uses" },
    { key: "command", label: "Command palette hint", hint: "The Ctrl-K reminder" },
    {
      key: "agent",
      label: "Ask the agent",
      hint: "Open the agent over whatever you are doing, from any tab",
    },
    //: Added with INBOX 207, when the Guide left the header cluster. A slot
    //: added later appears by default for everyone, which is what storing the
    //: hidden set rather than the shown one buys (the note above).
    {
      key: "guide",
      label: "Guide",
      hint: "Ask the guide how this app works, from any tab",
    },
    //: Added with INBOX 270. A slot added later appears by default for
    //: everyone, which is what storing the hidden set rather than the shown one
    //: buys (the note above).
    {
      key: "find",
      label: "Find anything",
      hint: "Search your notes, documents, files and the app itself",
    },
    //: INBOX 1467. A few cards held while you go to another page.
    {
      key: "tray",
      label: "Tray",
      hint: "Hold cards to paste or drag somewhere else",
    },
    //: INBOX 896. Shown on this computer only; another device never sees it.
    {
      key: "lan",
      label: "Other devices",
      hint: "Whether a phone on this network can open the app: open, closed or off",
    },
  ];

  function renderStatusBarSettings() {
    const box = $("status-bar-items");
    if (!box) return;
    const hidden = hiddenStatusSlots();
    // The clock's and "Hide until needed" rows are static markup in this same
    // container (settings.html), wrapping as chips alongside STATUS_SLOTS'.
    // `replaceChildren()` below clears only the *generated* rows: the static
    // labels are pulled out first and put back, or a redraw deletes them and
    // settings-rows.js finds no `#status-autohide-toggle` (a load-time throw).
    const fixedLabels = ["status-bar-clock-toggle", "status-autohide-toggle"].map((id) => document.getElementById(id)?.closest("label")).filter(Boolean);
    //: The clock's own opt-in toggle, not one of STATUS_SLOTS (it is off by default, so it is wired apart).
    const wireClock = () => {
      const clockToggle = $("status-bar-clock-toggle");
      if (!clockToggle) return;
      clockToggle.checked = Boolean(prefsCache?.status_bar_clock);
      clockToggle.onchange = () => {
        if (prefsCache) prefsCache.status_bar_clock = clockToggle.checked;
        applyStatusClock();
        setPreference("status_bar_clock", clockToggle.checked);
      };
    };
    //: Drawn once; a later open only sets the ticks (perf audit 1108 P12: 11 listeners and their rows per open).
    const drawn = [...box.querySelectorAll(".status-bar-item")].filter((el) => !fixedLabels.includes(el));
    if (drawn.length === STATUS_SLOTS.length) {
      STATUS_SLOTS.forEach((slot, at) => { drawn[at].querySelector("input").checked = !hidden.has(slot.key); });
      wireClock();
      return;
    }
    box.replaceChildren();
    for (const slot of STATUS_SLOTS) {
      const label = document.createElement("label");
      label.className = "checkbox-label status-bar-item";
      label.title = slot.hint;
      const box_ = document.createElement("input");
      box_.type = "checkbox";
      box_.checked = !hidden.has(slot.key);
      box_.addEventListener("change", () => {
        const next = hiddenStatusSlots();
        if (box_.checked) next.delete(slot.key);
        else next.add(slot.key);
        const list = [...next];
        if (prefsCache) prefsCache.status_bar_hidden = list;
        applyStatusBarSlots();
        setPreference("status_bar_hidden", list);
      });
      const text = document.createElement("span");
      text.textContent = slot.label;
      label.append(box_, text);
      box.appendChild(label);
    }
    // The static rows go back last (see `fixedLabels`): off by default, they read as the odd ones out.
    box.append(...fixedLabels);
    wireClock();
  }

  //: The MCP client snippet (Brief 40), lazy because only the Tools pane draws it (reached
  //: through the settingsControls stub in app.js): the capabilities route knows this
  //: interpreter and this notebook's folder, so the snippet is correct to paste.
  async function renderMcpSnippet() {
    const pre = $("mcp-config-snippet");
    if (!pre) return;
    const caps = await apiJson("/capabilities").catch(() => null);
    const mcp = caps?.features?.mcp;
    const note = $("mcp-config-note");
    const copy = $("mcp-config-copy");
    if (!mcp?.installed || !mcp.config) {
      pre.classList.add("hidden");
      copy.classList.add("hidden");
      $("mcp-skill-row").classList.add("hidden");
      note.textContent = mcp?.reason || "This install cannot start the tool server.";
      note.classList.remove("hidden");
      return;
    }
    pre.classList.remove("hidden");
    copy.classList.remove("hidden");
    note.classList.add("hidden");
    const text = JSON.stringify({ mcpServers: { tessellate: mcp.config } }, null, 2);
    pre.textContent = text;
    copy.onclick = () => copyToClipboard(text, copy);
    //: The same tools for an agent that reads skills (L-general-34): a shell command, with this data folder.
    const skillText = mcp.skill || "";
    const skill = $("mcp-skill-snippet");
    const skillCopy = $("mcp-skill-copy");
    skill.textContent = skillText;
    $("mcp-skill-row").classList.toggle("hidden", !skillText);
    skillCopy.onclick = () => copyToClipboard(skillText, skillCopy);
    //: Folded: 40 lines of tools would push the rest of the pane a screen down.
    const toggle = $("mcp-skill-toggle");
    toggle.onclick = () => {
      const open = toggle.getAttribute("aria-expanded") !== "true";
      toggle.setAttribute("aria-expanded", String(open));
      skill.classList.toggle("hidden", !open);
    };
    renderMcpClients();
  }

  //: The apps given a link (INBOX 1860, routes_mcp.py): one row each with when it was
  //: last used and Revoke (`rowActions`); Make a link shows the token once.
  async function renderMcpClients() {
    const list = $("mcp-client-list");
    if (!list) return;
    $("mcp-client-create").onclick = makeMcpLink;
    const { clients = [] } = await apiJson("/mcp-clients").catch(() => ({}));
    list.replaceChildren(...clients.map(mcpClientRow));
    renderMcpSignIns();
    renderMcpServers();
  }

  //: Outside MCP servers Atlas may call (routes_mcp_servers.py, L-chat-2033): each tool off until ticked.
  async function renderMcpServers() {
    const list = $("mcp-use-list");
    if (!list) return;
    $("mcp-use-add").onclick = addMcpServer;
    const { servers = [], offline_lock: locked = false } = await apiJson("/mcp-servers").catch(() => ({}));
    $("mcp-use-lock").classList.toggle("hidden", !locked);
    list.replaceChildren(...servers.map(mcpServerRow));
  }

  async function addMcpServer() {
    const body = JSON.stringify({ name: $("mcp-use-name").value, command: $("mcp-use-command").value });
    try {
      const made = await apiJson("/mcp-servers", { method: "POST", body });
      $("mcp-use-name").value = "";
      $("mcp-use-command").value = "";
      const drop = async () => { await apiJson(`/mcp-servers/${encodeURIComponent(made.name)}`, { method: "DELETE" }); renderMcpServers(); };
      const again = async () => { await apiJson("/mcp-servers", { method: "POST", body }); renderMcpServers(); };
      offerUndo("Add an outside program", `${made.name} added. Its tools are all off until you tick them.`, drop, again);
    } catch (error) {
      toast(error.message, true);
    }
    renderMcpServers();
  }

  function mcpServerRow(server) {
    const li = document.createElement("li");
    const row = document.createElement("div");
    row.className = "entry-meta";
    const name = document.createElement("strong");
    name.textContent = server.name;
    const facts = document.createElement("span");
    facts.className = "muted";
    facts.textContent = server.tools.length ? `${server.enabled.length} of ${server.tools.length} tools on` : "No tools listed yet. Press Refresh.";
    const call = (path, init) => async () => {
      try {
        await apiJson(`/mcp-servers/${encodeURIComponent(server.name)}${path}`, init);
      } catch (error) {
        toast(error.message, true);
      }
      renderMcpServers();
    };
    const actions = rowActions([
      { label: "Refresh", title: "Start it and list its tools", run: call("/refresh", { method: "POST" }) },
      { label: "Remove", title: "Take it off the list", danger: true, run: call("", { method: "DELETE" }) },
    ], `${server.name} actions`);
    row.append(name, facts, actions);
    li.append(row);
    const tools = document.createElement("div");
    for (const tool of server.tools) {
      const label = document.createElement("label");
      label.className = "setting-check";
      const box = document.createElement("input");
      box.type = "checkbox";
      box.checked = server.enabled.includes(tool.name);
      box.onchange = () => {
        const on = server.tools.map((t, i) => [t.name, tools.querySelectorAll("input")[i].checked]).filter(([, v]) => v).map(([n]) => n);
        call("/tools", { method: "PUT", body: JSON.stringify({ tools: on }) })();
      };
      const text = document.createElement("span");
      text.textContent = tool.description ? `${tool.name}: ${tool.description}` : tool.name;
      label.append(box, text);
      tools.append(label);
    }
    li.append(tools);
    return li;
  }

  //: The scope the two fields give (core/mcp_scope.py): comma-separated names.
  function mcpScope() {
    const names = (id) => $(id).value.split(",").map((name) => name.trim()).filter(Boolean);
    return { categories: names("mcp-client-cats"), tags: names("mcp-client-tags") };
  }

  function mcpScopeWords(scope) {
    const parts = [...(scope?.categories || []), ...(scope?.tags || []).map((tag) => `#${tag}`)];
    return parts.length ? `only ${parts.join(", ")}` : "all notes";
  }

  //: OAuth sign-ins waiting for this computer (routes_mcp_oauth.py, L-world-class-560),
  //: polled while the list is on screen: the person approves the one whose code matches.
  async function renderMcpSignIns() {
    const list = $("mcp-oauth-list");
    if (!list?.isConnected) return;
    const { requests = [] } = await apiJson("/mcp-oauth/requests").catch(() => ({}));
    $("mcp-oauth-head").classList.toggle("hidden", !requests.length);
    list.replaceChildren(...requests.map(mcpSignInRow));
    clearTimeout(settingsControlState.signInPoll);
    if (list.checkVisibility()) settingsControlState.signInPoll = setTimeout(renderMcpSignIns, 4000);
  }

  function mcpSignInRow(request) {
    const li = document.createElement("li");
    const row = document.createElement("div");
    row.className = "entry-meta";
    const name = document.createElement("strong");
    name.textContent = `${request.client_name} (${request.code})`;
    const facts = document.createElement("span");
    facts.className = "muted";
    facts.textContent = `${request.redirect_host}, ${request.asks_writes ? "asks to read and change notes" : "asks to read notes"}`;
    const answer = (verb) => async () => {
      try {
        await apiJson(`/mcp-oauth/requests/${encodeURIComponent(request.id)}/${verb}`, {
          method: "POST",
          body: JSON.stringify(verb === "approve" ? { writes: $("mcp-client-writes").checked, scope: mcpScope() } : {}),
        });
        toast(verb === "approve" ? `${request.client_name} approved. Its page moves on by itself.` : `${request.client_name} was refused.`);
      } catch (error) {
        toast(error.message, true);
      }
      renderMcpClients();
    };
    const actions = rowActions([
      { label: "Approve", title: "Let this app in", description: "Let this app in with the notes chosen above", run: answer("approve") },
      { label: "Deny", title: "Refuse this sign-in", danger: true, run: answer("deny") },
    ], `${request.client_name} sign-in actions`);
    row.append(name, facts, actions);
    li.append(row);
    return li;
  }

  async function makeMcpLink() {
    const field = $("mcp-client-name");
    try {
      const made = await apiJson("/mcp-clients", {
        method: "POST",
        body: JSON.stringify({ name: field.value.trim() || "An app", writes: $("mcp-client-writes").checked, scope: mcpScope(), current_password: $("mcp-client-password").value || null }),
      });
      $("mcp-client-password").value = "";
      const text = JSON.stringify({ mcpServers: { tessellate: { type: "http", url: `${location.origin}/mcp`, headers: { Authorization: `Bearer ${made.token}` } } } }, null, 2);
      $("mcp-client-snippet").textContent = text;
      $("mcp-client-copy").onclick = () => copyToClipboard(text, $("mcp-client-copy"));
      $("mcp-client-made").classList.remove("hidden");
      field.value = "";
      renderMcpClients();
      const id = made.client.id;
      offerUndo("Make a link", `Link made for ${made.client.name}.`, () => mcpLinkSet(id, false), () => mcpLinkSet(id, true));
    } catch (error) {
      toast(error.message, true);
    }
  }

  function mcpClientRow(client) {
    const li = document.createElement("li");
    const row = document.createElement("div");
    row.className = "entry-meta";
    const name = document.createElement("strong");
    name.textContent = client.name;
    const facts = document.createElement("span");
    facts.className = "muted";
    const used = client.last_used ? `last used ${relativeTime(new Date(client.last_used * 1000).toISOString())}` : "not used yet";
    const how = client.kind === "oauth" ? ", signed in with OAuth" : "";
    facts.textContent = `${client.writes ? "Reads and changes notes" : "Reads only"}, ${mcpScopeWords(client.scope)}${how}, ${used}`;
    const actions = rowActions([{
      label: "Revoke",
      title: "Stop this app's link working",
      danger: true,
      run: () => revokeMcpLink(client),
    }], `${client.name} link actions`);
    row.append(name, facts, actions);
    li.append(row);
    return li;
  }

  async function revokeMcpLink(client) {
    if (!(await confirmDialog(`Revoke ${client.name}'s link? That app stops reading the notebook at once.`))) return;
    try {
      await mcpLinkSet(client.id, false);
    } catch (error) {
      toast(error.message, true);
      return;
    }
    $("mcp-client-made").classList.add("hidden");
    offerUndo("Revoke a link", `${client.name}'s link revoked.`, () => mcpLinkSet(client.id, true), () => mcpLinkSet(client.id, false));
  }

  //: Revoke (live false) or bring back (live true) one link; the pair are each other's
  //: Undo and Redo. A revoked row is kept for an hour (mcp_clients.RESTORE_WINDOW).
  async function mcpLinkSet(id, live) {
    const path = `/mcp-clients/${encodeURIComponent(id)}`;
    await apiJson(live ? `${path}/restore` : path, { method: live ? "POST" : "DELETE" });
    renderMcpClients();
  }

  // Open a picker, parse the chosen file, hand the object to `apply`.
  function pickJsonFile(inputId, apply) {
    const input = $(inputId);
    input.onchange = async () => {
      const file = input.files[0];
      input.value = "";
      if (!file) return;
      let data;
      try {
        data = JSON.parse(await file.text());
      } catch {
        return toast("That file isn't valid JSON.", "info");
      }
      //: The apply step is awaited: a refused save (a prompt over its limit)
      //: used to be an unhandled rejection, so an import said nothing at all
      //: (audit 1031 HR12).
      try {
        await apply(data);
      } catch (error) {
        toast(error?.message || voiceLine("failed", "import that file"), "info");
      }
    };
    input.click();
  }

  function textToSteps(text) {
    return text
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);
  }

  function textToInputs(text) {
    return textToSteps(text).map((line) => {
      const [name, ...rest] = line.split(":");
      return { name: name.trim(), label: rest.join(":").trim(), required: true };
    });
  }

  Object.assign(SC, { exportFullBackup, mergeNamedPrompts, pickJsonFile, renderDuplicateGroups, renderMcpSnippet, restoreFullBackup, textToInputs, textToSteps });
  Object.assign(window, { renderStatusBarSettings });
})();
