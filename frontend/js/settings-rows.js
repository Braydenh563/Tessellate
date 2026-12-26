// settings-rows.js: a setting is a row with a default and a reset
// (WORLD_CLASS_PLAN 25f, decision 52).
//
// Loaded by settings-find.js (itself lazy, with the first open of Settings),
// so none of this is in the boot budget. Three things:
//
// 1. **Changed from its default, said so.** A row whose control holds anything
//    but its default carries `.setting-modified` (a bar at its edge) and a
//    reset button; a pane with changed rows gets "Reset N" in its title bar.
//    A reset sets the control and fires its own event, so the save is the one
//    the control already makes: there is no second way to write a setting.
// 2. **Where it is kept, said so.** A look setting the notebook does not keep
//    (it is not in `mirroredUiKeys`, ai-tools.js) is marked "On this device".
//    Performance mode is the machine's, and sizes (`DEVICE_ONLY_KEYS`) are the
//    screen's; the rest follow the person.
// 3. **The settings as a file**: Settings, Import and export, Your settings.
//
// The registries are walked by tests/test_settings_rows.py against every key
// GET /preferences returns, so a new preference gets a row or a stated reason.

//: Preferences the notebook keeps (GET /preferences), each with the one
//: Settings control that shows it. `ui` is what the control shows for the
//: default when the two differ (a blank filing wait reads as 15); `on` and
//: `off` are a switch's two values when they are words, not true and false;
//: `radio` names a radio group by its `name`.
(() => {
  const SETTING_ROWS = [
    { key: "recycle_bin_days", id: "pref-bin-days" },
    { key: "conversation_retention_days", id: "pref-chat-retention" },
    { key: "search_min_similarity", id: "pref-search-min-sim" },
    { key: "search_relative_z_margin", id: "pref-search-z-margin" },
    { key: "communication_style", id: "pref-style" },
    { key: "composer_voice", id: "pref-voice" },
    { key: "response_mode", id: "pref-answer-length" },
    { key: "personas_off", id: "pref-personas-off" },
    { key: "personal_wording", id: "pref-personal-wording" },
    { key: "writing_style", id: "pref-writing-style" },
    { key: "week_start", id: "pref-week-start" },
    { key: "briefing_frequency", id: "pref-briefing-frequency" },
    { key: "briefing_time", id: "pref-briefing-time" },
    { key: "season_hemisphere", id: "pref-season-hemisphere" },
    { key: "holiday_region", id: "pref-holiday-region" },
    { key: "before_includes_day", id: "pref-before-includes-day" },
    { key: "date_order", id: "pref-date-order" },
    { key: "time_format", id: "pref-time-format" },
    { key: "reminder_time", id: "pref-reminder-time", ui: "09:00" },
    { key: "snooze_minutes", id: "pref-snooze-minutes" },
    { key: "quiet_hours", id: "pref-quiet-hours" },
    { key: "birthday", id: "pref-birthday" },
    { key: "insight_level", id: "pref-insight" },
    { key: "smart_punctuation", id: "pref-smart-punctuation" },
    { key: "link_offers", id: "pref-link-offers" },
    { key: "check_link_text", id: "pref-check-link-text" },
    { key: "autocorrect", id: "pref-autocorrect" },
    { key: "profile_enabled", id: "pref-profile-enabled" },
    { key: "notifications_muted_except_reminders", id: "pref-notif-mute-except-reminders" },
    { key: "session_idle_ttl_minutes", id: "account-idle-ttl" },
    { key: "private_space_idle_minutes", id: "account-private-idle" },
    { key: "semantic_auto_install", id: "pref-semantic-auto-install" },
    { key: "search_rerank_enabled", id: "pref-search-rerank" },
    { key: "ai_first_filing", id: "pref-ai-first-filing" },
    { key: "auto_file_sensitive", id: "pref-auto-file-sensitive" },
    { key: "ask_when_unsure", id: "pref-ask-when-unsure" },
    { key: "new_notes_private", id: "pref-new-notes-private" },
    { key: "filing_style", id: "pref-filing-style" },
    { key: "background_filing", id: "pref-background-filing" },
    { key: "warm_search_model_at_launch", id: "pref-warm-search-model" },
    { key: "filing_wait_seconds", id: "pref-filing-wait", ui: 15 },
    { key: "auto_caption_images", id: "pref-auto-caption-images" },
    { key: "auto_read_image_text", id: "pref-auto-read-image-text" },
    { key: "file_pasted_pictures", id: "pref-file-pasted-pictures" },
    { key: "autonomous_tasks_enabled", id: "pref-autonomous-tasks" },
    { key: "category_icons_auto", id: "pref-category-icons" },
    { key: "auto_tag_enabled", id: "pref-auto-tag" },
    { key: "auto_link_enabled", id: "pref-auto-link" },
    { key: "auto_dedupe_enabled", id: "pref-auto-dedupe" },
    { key: "auto_stale_review_enabled", id: "pref-auto-stale-review" },
    { key: "learned_audit_enabled", id: "pref-learned-audit" },
    { key: "auto_capture_enabled", id: "pref-auto-capture" },
    { key: "mcp_writes_enabled", id: "pref-mcp-writes" },
    { key: "autonomous_tasks_interval_hours", id: "pref-autonomous-interval" },
    { key: "autonomous_tasks_model", id: "pref-autonomous-model" },
    { key: "battery_efficient_mode", id: "pref-battery-mode" },
    { key: "smart_model_routing_enabled", id: "pref-smart-model-routing" },
    { key: "pick_model_by_task", id: "pref-pick-model-by-task" },
    { key: "local_only_ai", id: "local-only-ai" },
    { key: "offline_lock", id: "privacy-offline-lock" },
    { key: "search_provider", id: "search-provider-auto", radio: "search-provider" },
    { key: "dashboard_persona", id: "dashboard-persona-select" },
    { key: "tool_focus", id: "tool-focus-auto", radio: "tool-focus" },
    { key: "small_model_mode", id: "small-model-mode" },
    { key: "run_budget_tokens", id: "run-budget-tokens" },
    { key: "run_budget_seconds", id: "run-budget-seconds" },
    { key: "web_search_enabled", id: "pref-web-search" },
    { key: "web_store_enabled", id: "pref-web-store" },
    { key: "web_browser_reads", id: "pref-web-browser-reads" },
    { key: "quick_capture_hotkey", id: "pref-capture-hotkey" },
    { key: "quick_capture_hotkey_on", id: "pref-capture-hotkey-on" },
    { key: "power_animations_battery", id: "pref-power-animations-battery" },
    { key: "power_animations_mains", id: "pref-power-animations-mains" },
    { key: "power_art_battery", id: "pref-power-art-battery" },
    { key: "power_art_mains", id: "pref-power-art-mains" },
    { key: "power_jobs_battery", id: "pref-power-jobs-battery" },
    { key: "power_jobs_mains", id: "pref-power-jobs-mains" },
    { key: "power_warmup_battery", id: "pref-power-warmup-battery" },
    { key: "power_warmup_mains", id: "pref-power-warmup-mains" },
    { key: "web_search_expand", id: "pref-web-expand" },
    { key: "searxng_url", id: "pref-searxng" },
    { key: "searxng_autostart", id: "searxng-autostart" },
    { key: "update_check_enabled", id: "pref-update-check" },
    { key: "auto_update_enabled", id: "pref-auto-update" },
    { key: "show_update_bar", id: "pref-update-bar" },
    { key: "update_channel", id: "pref-update-channel-main", on: "main", off: "stable" },
    { key: "update_beta", id: "pref-update-beta" },
    { key: "voice_model", id: "voice-model-select" },
    { key: "voice_skip_silence", id: "voice-skip-silence" },
    { key: "voice_language", id: "voice-language-select" },
    { key: "voice_vocabulary", id: "voice-vocabulary" },
    { key: "show_console_on_startup", id: "pref-show-console" },
    { key: "close_to_tray", id: "pref-close-to-tray" },
    { key: "new_window_on_launch", id: "pref-new-window-on-launch" },
    { key: "desktop_companion", id: "pref-desktop-companion" },
    { key: "status_bar_clock", id: "status-bar-clock-toggle" },
  ];

  //: Appearance, kept in `localStorage` and mirrored to the notebook (every key
  //: in `mirroredUiKeys`; `perf` and the sizes in `DEVICE_ONLY_KEYS` stay on the device). The default is the active theme's value, else
  //: APPEARANCE_DEFAULTS (settings.js), else `base`. `seg` names a segmented
  //: group's data attribute. Zoom, the accent and the palette are left out:
  //: each already has its own reset beside it.
  const LOOK_ROWS = [
    { key: "fontsize", id: "fontsize-seg", seg: "fontsize" },
    { key: "font", id: "font-seg" },
    { key: "density", id: "density-seg", ui: "auto" },
    { key: "note-font", id: "note-font" },
    { key: "code-font", id: "code-font" },
    { key: "read-leading", id: "read-leading" },
    { key: "read-measure", id: "read-measure" },
    { key: "contrast", id: "contrast-toggle", on: "on", base: "off" },
    { key: "technical-names", id: "technical-names-toggle", on: "on", base: "off" },
    { key: "motion", id: "motion-seg", seg: "motionChoice" },
    { key: "ui-motion", id: "ui-motion-toggle", on: "on", off: "off" },
    { key: "reply-motion", id: "reply-motion-toggle", on: "on", off: "off", base: "on" },
    { key: "panel-pos", id: "panel-restore-toggle", on: "on", off: "off", base: "on" },
    { key: "panel-push", id: "panel-push-toggle", on: "on", off: "off", base: "on" },
    { key: "progress-motion", id: "progress-motion" },
    { key: "show-thinking-words", id: "pref-show-thinking-words", on: "on", off: "off" },
    { key: "perf", id: "perf-mode" },
    { key: "glass", id: "glass-toggle", on: "on", off: "off" },
    { key: "glass-controls", id: "glass-controls-toggle", on: "on", off: "off" },
    { key: "page-wash", id: "page-wash-toggle", on: "on", off: "off" },
    //: One dial over two keys: 0 is the sheen off, which is how it starts.
    { key: "glass-sheen-strength", id: "glass-sheen-strength", ui: "0", by: "glass-sheen" },
    { key: "glass-blur", id: "glass-blur" },
    { key: "glass-opacity", id: "glass-opacity" },
    { key: "radius", id: "radius-slider" },
    { key: "border-style", id: "border-style-seg", seg: "borderChoice" },
    { key: "shadow-intensity", id: "shadow-intensity" },
    { key: "bgArt", id: "bg-art-toggle", on: "on", base: "off" },
    { key: "bg-style", id: "bg-art-style", seg: "bgStyle" },
    { key: "bg-motion", id: "bg-motion" },
    { key: "bg-intensity", id: "bg-intensity" },
    { key: "bg-intensity", id: "glass-bg" },
    { key: "bg-turn", id: "bg-turn" },
    { key: "bg-hour", id: "bg-hour" },
    { key: "bg-pace", id: "bg-pace" },
    { key: "bg-colours", id: "bg-colours" },
    { key: "bg-sky", id: "bg-sky" },
    { key: "bg-year", id: "bg-year" },
    { key: "bg-face", id: "bg-face" },
    { key: "avatar-motion", id: "avatar-motion" },
    { key: "avatar-follow", id: "avatar-follow", on: "on", off: "off" },
    { key: "avatar-buddy", id: "avatar-buddy" },
    { key: "atlas-style", id: "atlas-style" },
    { key: "assistant-avatar", id: "assistant-avatar" },
    { key: "atlas-look", id: "atlas-look" },
    { key: "face-look", id: "face-look" },
    { key: "dash-mark", id: "dash-mark" },
  ];

  //: Kept in this browser like the look, but not part of it: no theme sets them and the settings file does
  //: not carry them. `base` is what the reader of each key takes when nothing is stored.
  const DEVICE_ROWS = [
    { key: "hideOfflineNotice", id: "pref-hide-offline-notice", on: "on", base: "off" },
    { key: "hideBigModels", id: "suggested-hide-big", on: "1", base: "0" },
    { key: "ask-answer-from", id: "ask-answerer-select", base: "ai" },
    { key: "searchSuggest", id: "pref-search-suggest", on: "on", base: "on" },
    { key: "nameOffer", id: "pref-name-offer", on: "on", base: "on" },
    { key: "singleKeys", id: "pref-single-keys", on: "on", base: "on" },
    { key: "simpleMode", id: "pref-simple-mode", on: "1", base: "0" },
    { key: "read-aloud-voice", id: "pref-read-aloud-voice", base: "browser" },
    { key: "read-aloud-voice-name", id: "pref-read-aloud-voice-name", base: "" },
    { key: "read-aloud-rate", id: "pref-read-aloud-rate", base: "1" },
    { key: "status-autohide", id: "status-autohide-toggle", on: "on", base: "off" },
    { key: "lock-notices", id: "lock-notices-toggle", on: "on", base: "off" },
    { key: "avatar-buddy-size", id: "avatar-buddy-size", base: "1" },
    { key: "avatar-buddy-actions", id: "avatar-buddy-actions", base: "calm" },
    { key: "avatar-buddy-motion", id: "avatar-buddy-motion", base: "follow" },
    { key: "avatar-buddy-rest", id: "avatar-buddy-rest", base: "still" },
    { key: "avatar-buddy-entrances", id: "avatar-buddy-showy", on: "showy", base: "quiet" },
  ];

  //: Saved by a route of their own, so `/preferences/defaults` has no word on them: `own` is the default, in
  //: the control's terms. "Let other devices in" is left out on purpose: a pane-wide reset from a phone would
  //: put that phone out.
  const OWN_ROWS = [
    { key: "backup-retention", id: "backup-retention", own: "10" },
    { key: "password-on-open", id: "account-password-on-open", own: "true" },
    { key: "lan-ask", id: "account-lan-ask", own: "true" },
    { key: "lan-any", id: "account-lan-any", own: "false" },
    { key: "lan-plain", id: "account-lan-plain", own: "false" },
  ];

  //: The defaults the server gives a fresh notebook, fetched once per page.
  const settingRowsState = { defaults: null, loading: null, wired: false, timers: [] };

  function settingDefaults() {
    if (settingRowsState.defaults) return Promise.resolve(settingRowsState.defaults);
    settingRowsState.loading ||= apiJson("/preferences/defaults", { silent: true })
      .then((body) => (settingRowsState.defaults = body))
      .catch(() => {
        settingRowsState.loading = null;
        return null;
      });
    return settingRowsState.loading;
  }

  // --- what a control shows -------------------------------------------------------

  function settingRadio(row, value) {
    return document.querySelector(`#settings-modal input[name="${row.radio}"][value="${value}"]`);
  }

  function settingSegButton(row, value) {
    const attr = row.seg.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);
    return $(row.id)?.querySelector(`button[data-${attr}="${value}"]`);
  }

  //: The control's state as a string, comparable with `settingShows`.
  function settingNow(row) {
    const el = $(row.id);
    if (!el) return null;
    if (row.radio) return document.querySelector(`#settings-modal input[name="${row.radio}"]:checked`)?.value ?? "";
    if (row.seg) return el.querySelector("button.active")?.dataset[row.seg] ?? "";
    if (el.type === "checkbox") return el.checked ? "true" : "false";
    return el.value;
  }

  //: What the control shows for `value`, in `settingNow`'s terms.
  function settingShows(row, value) {
    const el = $(row.id);
    if (el?.type === "checkbox" && !row.radio) {
      return (row.on !== undefined ? String(value) === row.on : value === true) ? "true" : "false";
    }
    return value === null || value === undefined ? "" : String(value);
  }

  function sameSettingValue(a, b) {
    if (a === b) return true;
    //: "0.25" and "0.250", "30" and "30.0": a number box rewrites what it holds.
    return a !== "" && b !== "" && !Number.isNaN(Number(a)) && Number(a) === Number(b);
  }

  function lookBase(row) {
    return themeValue(row.key) ?? APPEARANCE_DEFAULTS[row.key] ?? row.base;
  }

  //: The value a reset puts back, in the control's own terms.
  function settingDefaultShown(row) {
    if (row.own !== undefined) return row.own;
    if (row.look) return settingShows(row, row.ui ?? lookBase(row));
    const value = row.ui ?? settingRowsState.defaults?.[row.key];
    return settingShows(row, value);
  }

  //: The default in words a person reads, for the reset's own title: the choice's name, On or Off, the number.
  function settingDefaultWords(row) {
    const shown = settingDefaultShown(row);
    const el = $(row.id);
    if (el?.type === "checkbox" && !row.radio) return shown === "true" ? "on" : "off";
    if (row.seg) return settingSegButton(row, shown)?.textContent.trim() || "";
    if (row.radio) return settingRadio(row, shown)?.closest("label")?.querySelector("strong")?.textContent.trim() || "";
    if (el?.tagName === "SELECT") return [...el.options].find((option) => option.value === shown)?.textContent.trim() || "";
    return shown.length > 40 ? "" : shown || "empty";
  }

  function settingIsModified(row) {
    if (row.own !== undefined) {
      //: An empty box has not been filled from its route yet.
      const now = settingNow(row);
      return Boolean(now) && !sameSettingValue(now, row.own);
    }
    if (row.look) {
      //: A look setting with nothing stored is the theme's or the default.
      if (row.by) return appearancePref(row.by) === "on";
      const stored = prefs.get(row.key, null);
      if (stored == null) return false;
      return row.ui !== undefined || !sameSettingValue(String(stored), String(lookBase(row)));
    }
    if (!settingRowsState.defaults || !(row.key in settingRowsState.defaults)) return false;
    const now = settingNow(row);
    return now !== null && !sameSettingValue(now, settingDefaultShown(row));
  }

  // --- the row and its marks ------------------------------------------------------

  //: The row a person reads as one setting. An appearance row is a
  //: `.setting-row` holding its words and, in a `.row` of its own, the control;
  //: the outer one is the setting, so it is asked for first.
  function settingRowEl(row) {
    const el = $(row.id);
    return el?.closest(".setting-row") || el?.closest("label.setting-check, label.check-row, .check-row, .row") || el?.parentElement || null;
  }

  //: A row's name for its reset's label: the words a person reads beside it,
  //: never a slider's value ("14px").
  function settingRowName(row, rowEl) {
    const own = $(row.id);
    const words = rowEl.querySelector(":scope > .setting-label") || own?.labels?.[0] || rowEl;
    const text = settingRowText(words);
    const named = /[a-z]{3}/i.test(text) ? text : own?.getAttribute("aria-label");
    return (named || "this setting").slice(0, 80);
  }

  //: A row the window is not showing (a desktop-only row in a browser, a panel
  //: whose switch is off) holds whatever its markup said, not the setting.
  function settingRowShown(rowEl, pane) {
    const hidden = rowEl.closest(".hidden");
    return !hidden || hidden === pane || !pane.contains(hidden);
  }

  //: Where the reset and the chip go: right after the setting's name where the
  //: row has a name of its own (an appearance row, a switch with a line under
  //: it), so the row neither grows nor gives up width; at the row's end
  //: otherwise. Measured before: rows 12 to 38px taller once marked, the
  //: third child wrapping under a two-column row.
  function settingMarkHost(rowEl, own) {
    //: A bare control in a group (Auto-lock when idle) has no row: the group is its
    //: "row", and a mark appended there was a lone reset under Lock everywhere now
    //: (the owner, 2026-12-13). It goes on the control's own label instead.
    const label = own?.labels?.[0];
    if (label && rowEl === own.parentElement && !rowEl.matches(".setting-row, .row, .setting-check, .check-row, .select-shell")) return { host: label, before: null };
    const named = rowEl.querySelector(":scope > .setting-label > span:first-child");
    if (named) return { host: named.matches(".setting-hint-row") ? named : settingNameLine(named.parentElement), before: null };
    const words = rowEl.matches("label.setting-check") ? rowEl.querySelector(":scope > span") : null;
    if (words) return { host: settingNameLine(words), before: null };
    return { host: rowEl, before: null };
  }

  //: A switch's words are a flex column (the name, then its line), so a mark
  //: put beside the name would take a line of its own. The name goes into the
  //: one-line row the "?" toggles already use (`.setting-hint-row`).
  function settingNameLine(words) {
    const line = words.querySelector(":scope > .setting-hint-row");
    if (line) return line;
    const made = document.createElement("span");
    made.className = "setting-hint-row";
    while (words.firstChild && !(words.firstChild.nodeType === 1 && words.firstChild.matches("small, .setting-hint, div, p"))) {
      made.appendChild(words.firstChild);
    }
    words.prepend(made);
    return made;
  }

  function settingResetButton(row, rowEl) {
    let button = rowEl.querySelector(`.setting-reset[data-setting-key="${row.key}"]`);
    if (button) return button;
    button = document.createElement("button");
    button.type = "button";
    button.className = "icon-only ghost small setting-reset";
    button.dataset.settingKey = row.key;
    const name = settingRowName(row, rowEl);
    const words = settingDefaultWords(row);
    button.title = words ? `Reset to default: ${words}` : "Reset to default";
    button.setAttribute("aria-label", `Reset ${name} to its default`);
    const icon = document.createElement("i");
    icon.className = "ph ph-arrow-counter-clockwise";
    icon.setAttribute("aria-hidden", "true");
    button.appendChild(icon);
    //: Inside a `label` the press must not also toggle the switch it sits by.
    button.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      resetSettingRow(row);
    });
    //: **Always beside the control it resets** (the owner, 2026-12-23, on these rows: "shocking in structure"): at the
    //: far end of the name's line, or on a switch's row between the words and the switch. It stood under the name, or
    //: between the name and its "?", wherever the words had left it.
    const place = rowEl.matches("label.setting-check") && rowEl.querySelector(":scope > span") ? { host: rowEl, before: null } : settingMarkHost(rowEl, $(row.id));
    place.host.insertBefore(button, place.before);
    //: A reset beside or inside a dropdown's shell keeps its gap from it in
    //: settings-controls-lazy.css (an inline margin here missed the inside case).
    return button;
  }

  function settingScopeChip(row, rowEl) {
    if (!row.look || rowEl.querySelector(".setting-scope")) return;
    if (mirroredUiKeys().includes(row.key)) return;
    const scope = chip("", "setting-scope");
    //: A small screen on the page; the words are its tooltip and what a screen reader hears.
    const screen = document.createElement("i");
    screen.className = "ph ph-monitor";
    screen.setAttribute("aria-hidden", "true");
    const words = document.createElement("span");
    words.className = "visually-hidden";
    words.textContent = "On this device";
    scope.replaceChildren(screen, words);
    scope.title = "On this device only";
    scope.setAttribute("aria-description", "Another browser, computer or phone has its own.");
    const place = settingMarkHost(rowEl, $(row.id));
    place.host.insertBefore(scope, place.before || place.host.querySelector(":scope > :is(.graph-help-toggle, .setting-hint-toggle)"));
  }

  function paintSettingRow(row, pane) {
    const rowEl = settingRowEl(row);
    if (!rowEl) return false;
    settingScopeChip(row, rowEl);
    const modified = settingRowShown(rowEl, pane) && settingIsModified(row);
    if (rowEl.classList.contains("setting-modified") !== modified) rowEl.classList.toggle("setting-modified", modified);
    const button = modified ? settingResetButton(row, rowEl) : rowEl.querySelector(`.setting-reset[data-setting-key="${row.key}"]`);
    if (button) button.hidden = !modified;
    return modified;
  }

  function allSettingRows() {
    return [...SETTING_ROWS, ...OWN_ROWS, ...[...LOOK_ROWS, ...DEVICE_ROWS].map((row) => ({ ...row, look: true }))];
  }

  function settingRowsIn(pane) {
    return allSettingRows().filter((row) => {
      const el = document.getElementById(row.id);
      return el && pane.contains(el);
    });
  }

  //: The names "Never offer a link to this name" put away (documents-prose.js):
  //: how many, and the way to have them all offered again. Shown only with some.
  function renderLinkIgnoredRow() {
    const kept = Array.isArray(prefsCache?.link_offer_ignored) ? prefsCache.link_offer_ignored : [];
    $("pref-link-ignored-row").classList.toggle("hidden", !kept.length);
    $("pref-link-ignored-count").textContent =
      kept.length === 1 ? "1 name is not offered as a link." : `${kept.length} names are not offered as links.`;
  }

  SURFACES.wire("pref-link-ignored-reset", "click", async () => {
    const before = Array.isArray(prefsCache?.link_offer_ignored) ? [...prefsCache.link_offer_ignored] : [];
    const put = async (names) => {
      prefsCache = await apiJson("/preferences", {
        method: "PUT",
        body: JSON.stringify({ link_offer_ignored: names }),
      }).catch(() => prefsCache);
      renderLinkIgnoredRow();
    };
    await put([]);
    offerUndo("Link offers back on for every name", "Every name is offered as a link again.", () => put(before), () => put([]));
  });

  //: What the word suggestions learned (documents-complete.js `word_tune`): how many words carry a
  //: weight, and the way to forget them all, with Undo.
  function renderWordTuneRow() {
    const kept = Object.keys(prefsCache?.word_tune || {});
    $("pref-word-tune-row").classList.toggle("hidden", !kept.length);
    $("pref-word-tune-count").textContent =
      kept.length === 1 ? "Word suggestions have learned 1 word." : `Word suggestions have learned ${kept.length} words.`;
  }

  SURFACES.wire("pref-word-tune-reset", "click", async () => {
    const before = { ...(prefsCache?.word_tune || {}) };
    const put = async (weights) => {
      prefsCache = await apiJson("/preferences", {
        method: "PUT",
        body: JSON.stringify({ word_tune: weights }),
      }).catch(() => prefsCache);
      renderWordTuneRow();
    };
    await put({});
    offerUndo("Word suggestions reset", "Word suggestions start fresh.", () => put(before), () => put({}));
  });

  function paintSettingRows(name) {
    if (name === "general") { renderLinkIgnoredRow(); renderWordTuneRow(); }
    const pane = $(`settings-${name}`);
    if (!pane) return;
    const changed = settingRowsIn(pane).filter((row) => paintSettingRow(row, pane));
    paintSectionReset(pane, changed);
  }

  //: "Reset N" in the pane's title bar, only while something in it is changed.
  function paintSectionReset(pane, changed) {
    const bar = pane.querySelector(":scope > .settings-pane-title, :scope > .dock");
    let button = pane.querySelector(".settings-reset-section");
    if (!bar) return;
    if (!button && changed.length) {
      button = document.createElement("button");
      button.type = "button";
      button.className = "ghost small settings-reset-section";
      button.addEventListener("click", () => resetSettingSection(pane));
      bar.appendChild(button);
      window.watchPaneHead?.(pane);
    }
    if (!button) return;
    button.hidden = !changed.length;
    button.textContent = changed.length === 1 ? "Reset 1 change" : `Reset ${changed.length} changes`;
    button.title = "Put changed settings back to default";
    button.setAttribute("aria-description", "Puts changed settings in this section back to default. You choose which.");
  }

  // --- resetting ------------------------------------------------------------------

  function fireSettingEvents(el) {
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }

  //: Puts the control at `shown` and lets the control's own handler save it, so a reset writes exactly
  //: what choosing that value by hand writes, and so does its Undo.
  function putSettingRow(row, shown) {
    const el = $(row.id);
    if (!el) return;
    if (row.radio) {
      const radio = settingRadio(row, shown);
      if (radio) {
        radio.checked = true;
        fireSettingEvents(radio);
      }
    } else if (row.seg) {
      settingSegButton(row, shown)?.click();
    } else if (el.type === "checkbox") {
      el.checked = shown === "true";
      fireSettingEvents(el);
    } else {
      el.value = shown;
      fireSettingEvents(el);
    }
  }

  //: One reset for a row and for a pane: every row named goes to its default, with one Undo over the lot.
  function resetSettingRows(rows, label, message) {
    const put = (which) => {
      //: The controls' own saves raise no notice or Undo of their own: each replaced this one's and put back one row.
      settingsLook.hush = Date.now() + 3000;
      for (const { row, was, base } of kept) putSettingRow(row, which === "was" ? was : base);
      scheduleSettingRowsPaint(currentSettingsSection, [60, 600]);
    };
    const kept = rows.map((row) => ({ row, was: settingNow(row), base: settingDefaultShown(row) }));
    put("base");
    offerUndo(label, message, () => put("was"), () => put("base"));
  }

  function resetSettingRow(row) {
    const name = settingRowName(row, settingRowEl(row));
    resetSettingRows([row], `Reset ${name}`, `Back to default: ${name}.`);
  }

  //: **A pane's reset names what it will put back, each one to untick** (L-general-6355; Appearance's `askResetSections`).
  function askSettingRows(rows) {
    return new Promise((resolve) => {
      const make = (tag, className, text = "") => Object.assign(document.createElement(tag), { className, textContent: text });
      const overlay = make("div", "modal-overlay confirm-overlay");
      overlay.setAttribute("role", "dialog");
      overlay.setAttribute("aria-modal", "true");
      overlay.setAttribute("aria-labelledby", "reset-rows-name");
      const title = make("h3", "confirm-title", "Reset settings");
      title.id = "reset-rows-name";
      const list = make("div", "reset-sections");
      const { close, open } = dialogLife(overlay, (answer) => resolve(answer || null));
      const boxes = rows.map((row) => {
        const label = make("label", "checkbox-label");
        const box = Object.assign(make("input", ""), { type: "checkbox", checked: true });
        label.append(box, make("span", "", settingRowName(row, settingRowEl(row))));
        list.append(label);
        return box;
      });
      const ticked = () => rows.filter((_, at) => boxes[at].checked);
      const go = smallButton("Reset", "Reset the ticked settings", () => close(ticked()), false);
      go.classList.add("danger");
      list.addEventListener("change", () => { go.disabled = !ticked().length; });
      const cancel = smallButton("Cancel", "Cancel", () => close(null));
      const actions = make("div", "row confirm-actions");
      actions.append(cancel, go);
      const card = make("div", "card modal-card confirm-card");
      card.append(title, make("p", "muted", "Untick anything you want to keep."), list, actions);
      overlay.append(card);
      open(confirmDialog.host());
      cancel.focus();
    });
  }

  async function resetSettingSection(pane) {
    let rows = settingRowsIn(pane).filter((row) => settingRowEl(row)?.classList.contains("setting-modified"));
    if (rows.length > 1) rows = await askSettingRows(rows);
    if (!rows?.length) return;
    if (rows.length === 1) return resetSettingRow(rows[0]);
    resetSettingRows(rows, `Reset ${rows.length} settings`, `${rows.length} settings are back to their defaults.`);
  }

  // --- when to paint --------------------------------------------------------------

  function scheduleSettingRowsPaint(name, delays) {
    for (const timer of settingRowsState.timers) clearTimeout(timer);
    settingRowsState.timers = delays.map((ms) => setTimeout(() => {
      if (currentSettingsSection === name) paintSettingRows(name);
    }, ms));
  }

  //: Called by `settingsSectionOpened` (settings-find.js) on every section
  //: shown. The panes fill from their own fetches after they are shown, so the
  //: rows are painted again once those have had time to land; a change made in
  //: the window repaints at once.
  function settingRowsWatch(name) {
    if (!settingRowsState.wired) {
      settingRowsState.wired = true;
      const modal = $("settings-modal");
      const repaint = () => scheduleSettingRowsPaint(currentSettingsSection, [30, 500]);
      modal?.addEventListener("change", repaint);
      modal?.addEventListener("input", repaint);
      modal?.addEventListener("click", (event) => {
        if (event.target.closest?.(".seg button")) repaint();
      });
      // The folder's sheet says when it has run: the one last-synced line follows (decision 14).
      document.addEventListener("sync-folder-done", () => paintSync(() => apiJson("/sync/status")));
    }
    if (name === "data") paintSync(() => apiJson("/sync/status"));
    settingDefaults().then(() => scheduleSettingRowsPaint(name, [0, 400, 1200]));
  }

  // --- the settings file ----------------------------------------------------------

  //: The look settings only this browser keeps, which the server's export cannot
  //: see, so the file carries them beside the notebook's own.
  function browserOnlySettings() {
    const mirrored = new Set(mirroredUiKeys());
    const out = {};
    for (const row of LOOK_ROWS) {
      if (mirrored.has(row.key) || DEVICE_ONLY_KEYS.includes(row.key)) continue;
      const value = prefs.get(row.key, null);
      if (value != null) out[row.key] = String(value).slice(0, 400);
    }
    return out;
  }

  async function settingsFileSnapshot() {
    const body = await apiJson("/preferences/export");
    return { ...body, this_browser: browserOnlySettings() };
  }

  async function exportSettingsFile() {
    const status = $("settings-file-status");
    try {
      const body = await settingsFileSnapshot();
      const day = new Date().toISOString().slice(0, 10);
      await downloadJson(`tessellate-settings-${day}.json`, body);
      status.textContent = `Exported ${Object.keys(body.preferences).length + Object.keys(body.this_browser).length} settings.`;
    } catch (error) {
      status.textContent = error.message;
      toast(error.message, true, { action: ["Try again", exportSettingsFile] });
    }
  }

  //: Writes the file's look settings into this browser, which is where the app
  //: reads them from: the notebook's copy (`ui_state`) only seeds an empty one.
  function applyLookSettings(file) {
    const mirrored = new Set(mirroredUiKeys());
    const local = new Set(LOOK_ROWS.map((row) => row.key).filter((key) => !mirrored.has(key)));
    const fromNotebook = file.preferences?.ui_state || {};
    const fromBrowser = file.this_browser || {};
    for (const [key, value] of Object.entries(fromNotebook)) {
      if (mirrored.has(key) && typeof value === "string") prefs.set(key, value);
    }
    for (const [key, value] of Object.entries(fromBrowser)) {
      if (local.has(key) && !DEVICE_ONLY_KEYS.includes(key) && typeof value === "string") prefs.set(key, value);
    }
    applyAppearance();
    if (currentSettingsSection === "appearance") renderAppearance();
  }

  async function applySettingsFile(file) {
    const result = await apiJson("/preferences/import", { method: "POST", body: JSON.stringify(file) });
    prefsCache = result.preferences;
    applyLookSettings(file);
    return result;
  }

  function settingsImportWords(result) {
    const applied = result.applied.length;
    const head = applied === 1 ? "1 setting changed" : `${applied} settings changed`;
    if (!result.skipped.length) return `${head}.`;
    const names = result.skipped.slice(0, 4).map((row) => `${row.key} (${row.reason})`).join(", ");
    return `${head}; skipped ${names}${result.skipped.length > 4 ? ", and more" : ""}.`;
  }

  async function importSettingsFile(fileHandle) {
    const status = $("settings-file-status");
    try {
      const file = JSON.parse(await fileHandle.text());
      const before = await settingsFileSnapshot();
      const result = await applySettingsFile(file);
      status.textContent = settingsImportWords(result);
      offerUndo(
        "Import settings",
        `Settings imported: ${settingsImportWords(result)}`,
        //: Undo replaces the lists whole: the import merged them by name.
        () => applySettingsFile({ ...before, replace_lists: true }).then(() => scheduleSettingRowsPaint(currentSettingsSection, [0])),
        () => applySettingsFile(file).then(() => scheduleSettingRowsPaint(currentSettingsSection, [0]))
      );
      scheduleSettingRowsPaint(currentSettingsSection, [0, 500]);
    } catch (error) {
      const words = error instanceof SyntaxError ? "That file is not a settings file. Choose one made with Export settings." : error.message;
      status.textContent = words;
      //: A file the import cannot use is the person's pick, not a fault: it says
      //: why, and the server names each setting it skipped and its reason.
      toast(words, "info");
    }
  }

  function wireSettingsFile() {
    SURFACES.wire("settings-file-export", "click", exportSettingsFile);
    SURFACES.wire("settings-file-import", "click", () => $("settings-file-input").click());
    SURFACES.wire("settings-file-input", "change", ({ target: input }) => {
      const chosen = input.files?.[0];
      input.value = "";
      if (chosen) importSettingsFile(chosen);
    });
  }

  // --- sync between computers (WORLD_CLASS_PLAN B6) --------------------------------

  //: One sentence for both ways in (decision 14): the failure as the server words it, or when, which way and how much.
  function syncLine(s) {
    if (s.error) return s.error;
    if (!s.synced_at) return s.paired ? "Not synced yet." : "Not synced yet: pair over the home network, or sync through a folder.";
    const when = relativeTime(new Date(s.synced_at * 1000).toISOString());
    const way = s.via === "folder" ? "through a folder" : "over the home network";
    const both = s.conflicts ? ` ${nounCount(s.conflicts, "change")} made on both computers; the other words are in History, a board's in a copy beside it.` : "";
    const links = s.links ? ` and ${nounCount(s.links, "link")}` : "";
    //: `left` is the server's sentence: what waits for an unlock, and what a sync does not carry.
    return `Last synced ${when} ${way}, ${nounCount(s.applied, "change")}${links} brought in.${both}${s.left ? ` ${s.left}` : ""}`;
  }

  //: The paired computer, or the form to pair one (WORLD_CLASS_PLAN B6, decision 10).
  //: The fingerprint is the one Settings, Other devices shows on that computer.
  function paintPaired(s) {
    $("sync-pair-row")?.classList.toggle("hidden", !!s.address);
    $("sync-paired-row")?.classList.toggle("hidden", !s.address);
    $("sync-now").disabled = !s.paired;
    if (!s.address) return;
    const unreadable = s.private_readable ? "" : " Its private notes stay unreadable here until you pair again with both notebooks unlocked.";
    $("sync-paired").textContent = `Paired with ${s.address}, certificate ${s.fingerprint}.${unreadable}`;
  }

  async function paintSync(request) {
    const line = $("sync-status");
    if (!line) return;
    try {
      const s = await request();
      paintPaired(s);
      line.textContent = syncLine(s);
    } catch (error) {
      line.textContent = error.message;
      line.append(" ", smallButton("ph:arrow-clockwise Try again", "Try the sync again", () => paintSync(request)));
      $("sync-now").disabled = false;
    }
  }

  async function syncNow() {
    const button = $("sync-now");
    button.disabled = true;
    await paintSync(() => apiJson("/sync/now", { method: "POST" }));
  }

  async function syncPair() {
    const button = $("sync-pair");
    const password = $("sync-password");
    button.disabled = true;
    $("sync-status").textContent = "Pairing; the other computer may ask before letting this one in.";
    await paintSync(() => apiJson("/sync/pair", {
      method: "POST",
      body: JSON.stringify({ address: $("sync-address").value, password: password.value }),
    }));
    //: The first press only shows the certificate to check; the password stays typed for the second.
    if ($("sync-pair-row")?.classList.contains("hidden")) password.value = "";
    button.disabled = false;
  }

  async function syncUnpair() {
    await paintSync(() => apiJson("/sync/pair", { method: "DELETE" }));
  }

  //: For a notebook folder copied to a second computer (both have the one sync ID): a new id here, and the
  //: other computers pair again. Notes already shared may reach them once more, as copies.
  async function syncReset() {
    const ok = await confirmDialog(
      "Make a new sync ID for this notebook? Computers paired with it will need to pair again, and notes already shared may reach them a second time.",
      { confirmLabel: "Make a new ID" },
    );
    if (ok) await paintSync(() => apiJson("/sync/reset", { method: "POST" }));
  }

  // --- Reveal replies ---------------------------------------------------------------

  //: Settings, Appearance, Reveal replies (INBOX 1300 C28: `replyReveal`,
  //: reply-kit.js) and Panels open where you left them (INBOX 1434:
  //: panel-movable.js): kept on this device, like Interface animations.
  //: Settings, Account, "Show timers and reminders on the lock screen" (INBOX 1553): off until turned
  //: on, on this device (utility-tools.js lists them on the lock card). The key goes when it is off.
  onSurface("settings-account", () => {
    const box = $("lock-notices-toggle");
    box.checked = prefs.get("lock-notices", null) === "on";
    box.addEventListener("change", () => {
      if (box.checked) prefs.set("lock-notices", "on");
      else prefs.remove("lock-notices");
      ensureModule("utilities").then(() => lockNotices.refresh());
    });
  });

  //: Settings, Appearance, Screensaver: its own file, once the pane is built.
  onSurface("settings-appearance", () => ensureModule("screensaverSettings"));

  onSurface("settings-appearance", () => {
    for (const [id, key] of [["reply-motion-toggle", "reply-motion"], ["panel-restore-toggle", "panel-pos"], ["panel-push-toggle", "panel-push"]]) {
      const box = $(id);
      box.checked = prefs.get(key, "on") !== "off";
      box.addEventListener("change", () => prefs.set(key, box.checked ? "on" : "off"));
    }
    const hide = $("status-autohide-toggle");
    hide.checked = prefs.get("status-autohide", "off") === "on";
    hide.addEventListener("change", () => { prefs.set("status-autohide", hide.checked ? "on" : "off"); syncStatusHide(); });
  });

  //: At load, not at the first section shown: a press held for this file (`data-late`, settings-controls.js) is let go as it arrives.
  wireSettingsFile();
  SURFACES.wire("sync-now", "click", syncNow);
  SURFACES.wire("sync-pair", "click", syncPair);
  SURFACES.wire("sync-unpair", "click", syncUnpair);
  SURFACES.wire("sync-reset", "click", syncReset);
  SURFACES.wire("sync-folder-open", "click", () => openFolderSync());

  paintSettingRow.looks = LOOK_ROWS; //: the looks and their controls, for the change toast (settings-controls-appearance.js)
  Object.assign(window, { paintSettingRow, settingDefaults, settingRowsIn, settingRowsWatch });
  //: Read by scratchpad/ui-sweeps/settingsrows.js; a property, not a name in the shared scope.
  paintSettingRow.sweep = { SETTING_ROWS, LOOK_ROWS, DEVICE_ROWS, OWN_ROWS, settingRowEl, settingRowName, settingNow, settingsFileSnapshot, importSettingsFile };
})();
