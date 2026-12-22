// Settings, General: Simple mode and What you use (WORLD_CLASS_PLAN H9,
// row 27). Loaded when that section opens (settings.js).
//
// What you use reads the local usage ledger (core/usage.py, counted by
// `usageCount` in navigation.js): the most used tabs and commands as count
// tiles that open them, and the ones not used in ninety days as chips, which
// is the list a person can act on. The known features are this page's own:
// its tabs and its palette commands, so a command never run at all is named
// too. The tiles and chips are the Statistics page's (statistics.js).
//
// Simple mode is a per-device switch (`simpleMode` in localStorage, read by
// theme-boot.js before first paint): `data-simple="on"` on <html> hides the
// tabs and settings a new person does not need (02-chat-graph.css lists
// them). Every hidden place still opens from the palette.

(() => {
  const USAGE_TABS = ["dashboard", "notes", "chat", "graph", "library", "timeline", "reminders"];
  const SIMPLE_HIDDEN_TABS = ["graph", "timeline", "reminders"];

  async function usageLabels() {
    //: The palette's rows (`paletteCommands`) are in app-features.js, lazy.
    await lazyScript("/js/app-features.js");
    const labels = {};
    for (const tab of USAGE_TABS) {
      const button = document.querySelector(`#tab-bar button[data-tab="${tab}"]`);
      labels[`tab:${tab}`] = `${(button?.textContent || tab).trim()} tab`;
    }
    for (const command of paletteCommands()) {
      //: "Go to Notes" is the Notes tab again: opening the tab counts `tab:notes`, so the
      //: palette row read as never used beside a tab used daily.
      if (command.tab && labels[`tab:${command.tab}`]) continue;
      const name = usageFeatureName(command.label);
      if (name && !labels[name]) labels[name] = String(command.label).replace(/(^|\s)ph:[\w-]+/g, " ").trim();
    }
    return labels;
  }

  async function renderUsage() {
    renderSimpleMode();
    const most = $("usage-most");
    const unused = $("usage-unused");
    if (!most) return;
    const labels = await usageLabels();
    let summary;
    try {
      summary = await apiJson("/usage/summary", { method: "POST", body: JSON.stringify({ known: Object.keys(labels) }) });
    } catch {
      surfaceFailed(most, "your usage counts", renderUsage);
      return;
    }
    surfaceRecovered(most);
    await ensureModule("statistics");
    const line = (text) => Object.assign(document.createElement("p"), { className: "muted text-sm", textContent: text });
    //: Only features this page still offers: a retired command's count has no name to show.
    const top = summary.features.filter((f) => labels[f.name]).slice(0, 6);
    //: Settings goes first, or what a tile opens is behind it. Closing steps the history back to the
    //: tab underneath a moment later, so a tab switched to before that was switched back again.
    const open = (name) => async () => {
      closeSettingsModal();
      for (let i = 0; i < 40 && location.hash.startsWith("#/settings"); i += 1) await new Promise((done) => setTimeout(done, 25));
      return statsCard.openFeature(name);
    };
    most.replaceChildren(
      ...(top.length
        ? [line("Most used"), statsCard.tiles(top.map((f) => [f.count, labels[f.name], labels[f.name], open(f.name)]))]
        : [line("Nothing counted yet.")])
    );
    const names = summary.unused.map((n) => labels[n] || n);
    //: Only claimed once the ledger reaches back that far; a younger notebook says "yet" (L-ui-modernisation-347).
    const ageDays = summary.since ? (Date.now() - Date.parse(summary.since)) / 86400000 : 0;
    const window = ageDays >= summary.unused_days ? `Not used in ${nounCount(summary.unused_days, "day")}` : "Not used yet";
    unused.replaceChildren(
      ...(names.length
        ? [line(`${window} (${names.length})`), statsCard.chips(names)]
        : [line(`Everything here was used in the last ${nounCount(summary.unused_days, "day")}.`)])
    );
  }

  function applySimpleMode(on) {
    if (on) document.documentElement.dataset.simple = "on";
    else delete document.documentElement.dataset.simple;
    try {
      prefs.set("simpleMode", on ? "1" : "0");
    } catch {
      // A private window can refuse storage; the mode still applies for now.
    }
    //: The tab in front would vanish under the person: go to the dashboard.
    if (on && SIMPLE_HIDDEN_TABS.includes(prefs.get("activeTab", null))) switchTab("dashboard");
  }

  function renderSimpleMode() {
    const box = $("pref-simple-mode");
    if (box) box.checked = document.documentElement.dataset.simple === "on";
  }

  //: Settings, Keyboard shortcuts, Capture from anywhere: the exact command for
  //: this install (`GET /capture/command`), and its Copy.
  async function renderCaptureCommand() {
    const code = $("capture-command");
    if (!code) return;
    const reply = await apiJson("/capture/command", { silent: true }).catch(() => null);
    if (reply && reply.command) code.textContent = reply.command;
    renderCaptureHotkey();
  }

  //: The global key (core/hotkey.py): its saved combination, and the system's answer when
  //: another program already holds it, so the person can pick another.
  async function renderCaptureHotkey() {
    const input = $("pref-capture-hotkey");
    if (!input) return;
    input.value = prefsCache?.quick_capture_hotkey || "";
    const on = $("pref-capture-hotkey-on");
    if (on) on.checked = prefsCache?.quick_capture_hotkey_on !== false;
    const s = await apiJson("/hotkey/status", { silent: true }).catch(() => null);
    const line = $("capture-hotkey-status");
    //: An empty preference means the server's default (core/hotkey.py), so it is the one that says it.
    if (s && !input.value) input.value = s.combo || "";
    if (!s || !s.supported) {
      input.disabled = $("pref-capture-hotkey-on").disabled = true;
      line.textContent = s ? s.reason : "";
      return;
    }
    line.textContent = s.registered ? `${s.combo} opens a new note from any app.` : s.reason;
    line.classList.toggle("warn", Boolean(s.reason) && !s.registered && prefsCache?.quick_capture_hotkey_on !== false);
  }

  //: Wired when Settings is built, never by asking for its ids here: this file is preloaded after boot, and
  //: `$("usage-clear")` on the unbuilt surface built all of Settings (a 151 ms task at 4x CPU, bootlongtasks.js).
  onSurface("settings", () => {
    SURFACES.wire("capture-command-copy", "click", async () => {
      //: Through the shared helper, which falls back where the clipboard API
      //: is not allowed (tests/test_log_console.py).
      if (await copyToClipboard($("capture-command").textContent)) toast(voiceLine("done", "Copied. Paste it as the command your shortcut runs"));
      else toast(voiceLine("failed", "copy here", "select the command and copy it"), "info");
    });

    const saveHotkey = async () => {
      await setPreference("quick_capture_hotkey", $("pref-capture-hotkey").value.trim());
      await setPreference("quick_capture_hotkey_on", $("pref-capture-hotkey-on").checked);
      renderCaptureHotkey();
    };
    SURFACES.wire("pref-capture-hotkey", "change", saveHotkey);
    SURFACES.wire("pref-capture-hotkey-on", "change", saveHotkey);
    SURFACES.wire("pref-simple-mode", "change", (event) => applySimpleMode(event.target.checked));
    SURFACES.wire("usage-clear", "click", async () => {
      try {
        const before = await apiJson("/usage/summary", { method: "POST", body: JSON.stringify({ known: [] }) });
        await apiJson("/usage", { method: "DELETE" });
        //: And the palette's learned order, which is the same habit kept per
        //: browser (app-palette.js `palettePick`, Brief 90).
        prefs.remove("palette-picks");
        prefs.remove("palette-recent");
        const restore = async () => {
          await apiJson("/usage/restore", { method: "POST", body: JSON.stringify({ features: before.features }) });
          renderUsage();
        };
        const clearAgain = async () => {
          await apiJson("/usage", { method: "DELETE" });
          renderUsage();
        };
        if (before?.features?.length) offerUndo("Clear usage counts", "Every count is cleared.", restore, clearAgain);
        else toast("Every count is cleared.");
      } catch (error) {
        toast(error.message || voiceLine("failed", "clear the counts"), true);
      }
      renderUsage();
    });
  });

  //: **What fills the window, by part** (the owner, 2026-10-10: "i expect to see
  //: a dropdown to see my token distribution stats"). From the turn's own
  //: `stats.composition` (agent.py and routes_chat.py estimate it at four
  //: characters a token, the budgeter's own rate), so the parts say "about";
  //: the total is the model's count when it reported one. Here, not in
  //: chat.js, for the boot scripts' gzip ratchet (test_static_compression.py).
  function renderChatContextPop(stats, used, window, pct) {
    const parts = stats.composition || {};
    $("chat-context-pop-total").textContent = `${compactTokens(used)} of ${compactTokens(window)} tokens (${pct}%)`;
    $("chat-context-pop-fill").style.width = `${pct}%`;
    //: The window's reason; older turns keep the static sentence (L-chat-179).
    if (stats.context_reason) $("chat-context-pop-why").textContent = stats.context_reason;
    $("chat-context-pop-rows").replaceChildren(...[["notes", "Your notes and the question"], ["history", "Earlier turns"], ["tool_schemas", "Tools"], ["system", "Instructions"]]
      .filter(([key]) => parts[key])
      .flatMap(([key, label]) => [["dt", label], ["dd", `about ${compactTokens(parts[key])}`]])
      .map(([tag, text]) => Object.assign(document.createElement(tag), { textContent: text })));
  }

  //: The pill opens what fills the window, and the thing that fixes it is the
  //: popover's one action: a number with no move attached is a number people
  //: learn to ignore, and a number that silently compacted the chat when
  //: pressed was the other mistake (the owner, 2026-10-10). chat.js loads this
  //: file when the pill first shows, so the popover is wired before it can be
  //: pressed. Its stylesheet is fetched from here rather than listed in
  //: `LAZY_MODULES`: app.js is at its own gzip cap (APP_JS_CAP).
  onSurface("chat", () => {
    wireHelpPopover($("chat-context"), $("chat-context-pop"));
    $("chat-context-compact").addEventListener("click", () => {
      closeHelpPopovers();
      lazyScript("/js/chat-late.js").then((ok) => (ok ? compressChatContext() : lazyLoadFailed()));
    });
    $("chat-context-window").addEventListener("click", () => {
      closeHelpPopovers();
      openSettingsModal("models", "model-context-window");
    });
  });

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { renderCaptureCommand, renderChatContextPop, renderUsage, usageLabels });
})();
