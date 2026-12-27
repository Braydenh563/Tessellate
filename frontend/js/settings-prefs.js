// settings-prefs.js: the Settings sections that read /preferences into their
// fields (Preferences, General, Search and index, Personas, Web search, Background
// tasks) and the dirty marks on the Preferences form. Moved out of
// settings-panes.js for the boot gzip budget (tests/test_static_compression.py):
// the only callers are `showSettingsSection` (settings.js) and the Settings
// window's own listeners, all of which run after `openSettingsModal` has
// awaited `ensureModule("settingsControls")`, which loads this file with them.
// `prefsCache`, `savePrefs`, `markPrefsDirty` and `markPrefsSaved` stay in
// settings-panes.js because the status bar and the palette also use them.

//: What a pane's control shows of the saved preferences: [id, property, value]. A value of undefined leaves it alone.
//: Each is filled by `SURFACES.fill`, so reading the preferences for one pane builds none of the others (L675).
const PREFS_FILLS = [
  ["pref-display-name", "value", () => prefsCache.display_name || ""],
  ["pref-semantic-auto-install", "checked", () => prefsCache.semantic_auto_install ?? false],
  ["pref-search-rerank", "checked", () => prefsCache.search_rerank_enabled ?? false],
  ["pref-bin-days", "value", () => prefsCache.recycle_bin_days],
  ["pref-chat-retention", "value", () => prefsCache.conversation_retention_days ?? 0],
  ["pref-search-min-sim", "value", () => prefsCache.search_min_similarity],
  ["pref-search-z-margin", "value", () => prefsCache.search_relative_z_margin],
  ["pref-style", "value", () => prefsCache.communication_style],
  ["pref-voice", "value", () => prefsCache.composer_voice],
  ["pref-writing-style", "value", () => prefsCache.writing_style || "notes"],
  ["pref-week-start", "value", () => prefsCache.week_start || "auto"],
  ["pref-briefing-frequency", "value", () => prefsCache.briefing_frequency || "off"],
  ["pref-briefing-time", "value", () => prefsCache.briefing_time || "08:00"],
  ["pref-season-hemisphere", "value", () => prefsCache.season_hemisphere || "auto"],
  ["pref-birthday", "value", () => prefsCache.birthday || ""],
  ["pref-date-order", "value", () => prefsCache.date_order || "auto"],
  ["pref-time-format", "value", () => prefsCache.time_format || "auto"],
  ["pref-before-includes-day", "checked", () => prefsCache.before_includes_day === true],
  ["pref-insight", "value", () => prefsCache.insight_level || "one"],
  ["pref-profile", "value", () => prefsCache.user_profile],
  ["pref-profile-enabled", "checked", () => prefsCache.profile_enabled],
  ["account-idle-ttl", "value", () => prefsCache.session_idle_ttl_minutes || undefined],
  ["account-private-idle", "value", () => prefsCache.private_space_idle_minutes],
  ["pref-new-notes-private", "checked", () => Boolean(prefsCache.new_notes_private)],
  ["pref-notif-mute-except-reminders", "checked", () => Boolean(prefsCache.notifications_muted_except_reminders)],
  ["pref-smart-punctuation", "checked", () => prefsCache.smart_punctuation === true],
  ["pref-autocorrect", "checked", () => prefsCache.autocorrect !== false],
  ["pref-link-offers", "checked", () => prefsCache.link_offers !== false],
  ["pref-check-link-text", "checked", () => prefsCache.check_link_text === true],
  ["prefs-status", "textContent", () => ""],
];

//: Asked beside the preferences by the General pane (settings-sections.js), whose row it shows: after them, it came a
//: round trip late and pushed the rows under it down.
renderPrefs.regions = () =>
  (renderPrefs.regions.asked ||= apiJson(`/timeline/holidays/regions?locale=${encodeURIComponent(navigator.language || "")}`).catch((error) => {
    renderPrefs.regions.asked = null; // asked again on the next open
    throw error;
  }));
//: The window arrives with its switches as they are saved, not on the page's own defaults for a moment.
renderPrefs.arrives = (name, read) => {
  if (read) pageArrives.over(document.getElementById(`settings-${name}`))?.wait(Promise.all([read, name === "general" && renderPrefs.regions().catch(() => {})]));
};
//: When reminders ring (L-general-4740), drawn again after a change, its Undo and its Redo.
renderPrefs.ring = () => {
  const quiet = prefsCache.quiet_hours;
  const [from, until] = (quiet || "22:00-07:00").split("-");
  for (const [id, value] of [["pref-reminder-time", presetDate.time()], ["pref-snooze-minutes", presetDate.snooze()], ["pref-quiet-from", from], ["pref-quiet-until", until]]) SURFACES.fill(id, (el) => (el.value = value));
  SURFACES.fill("pref-quiet-hours", (el) => (el.checked = Boolean(quiet)));
  SURFACES.fill("quiet-hours-row", (el) => el.classList.toggle("hidden", !quiet));
};
//: **An "automatic" says what it comes to** (first day, date order, clock, seasons): from `locale_reads`, the server's
//: own reading of the browser's locale, and the browser's clock.
renderPrefs.localeReads = () => {
  const reads = prefsCache.locale_reads;
  if (!reads) return;
  const day = new Date(2024, 0, 1 + reads.week_start).toLocaleDateString("en-GB", { weekday: "long" }); // 1 January 2024 was a Monday
  const words = [
    ["pref-week-start", day],
    ["pref-date-order", reads.month_first ? "month first" : "day first"],
    ["pref-time-format", new Intl.DateTimeFormat([], { hour: "numeric" }).resolvedOptions().hour12 ? "12 hour" : "24 hour"],
    ["pref-season-hemisphere", reads.south ? "southern hemisphere" : "northern hemisphere"],
  ];
  for (const [id, value] of words) SURFACES.fill(id, (el) => (el.querySelector('option[value="auto"]').textContent = `Automatic: ${value}`));
};
//: After a change, its Undo or its Redo (settings-data.js): the rows' words, what quiet hours held or let go, the next time to look.
renderPrefs.ringChanged = () => {
  renderPrefs.ring();
  loadReminders();
  checkDueReminders();
};
async function renderPrefs() {
  //: The optional-package notices for what this pane's switches use (extra-notice.js).
  SURFACES.fill("xn-documents", (el) => extraNoticeMount(el, "documents", { fresh: true }));
  SURFACES.fill("xn-semantic", (el) => extraNoticeMount(el, "semantic"));
  //: **A change still waiting for its quiet save is written first.** Profile
  //: and General save 700 ms after the last change (`markPrefsDirty`); opening
  //: either, or Search and index or Personas, lands here, and the GET below
  //: wrote the old value over the form, which the timer then saved: the switch
  //: you had just pressed went back and nothing said so (found by the
  //: deepflows sweep).
  if (prefsDirty) await savePrefs({ quiet: true });
  if (prefsSaveInFlight) await prefsSaveInFlight.catch(() => {});
  prefsCache = await apiJson("/preferences");
  for (const [id, prop, read] of PREFS_FILLS) {
    SURFACES.fill(id, (el) => {
      const value = read();
      if (value !== undefined) el[prop] = value;
      if (id === "pref-profile") updateProfileCount();
    });
  }
  renderPrefs.ring();
  renderPrefs.localeReads();
  //: The saved look, and its controls (avatars.js, once it is in).
  const savedLook = prefsCache.avatar_style || {};
  afterCharacters(() => setOwnNameMarkStyle(savedLook));
  SURFACES.fill("profile-look-parts", () => afterCharacters(mountProfileLook));
  //: Like the chat dock's Length picker, these two save on change (`setPreference`), and the dock's picker is read again.
  SURFACES.fill("pref-answer-length", (el) => {
    el.value = prefsCache.response_mode;
    el.onchange = (event) => setPreference("response_mode", event.target.value).then(loadResponseModes);
  });
  SURFACES.fill("pref-personas-off", (el) => {
    el.checked = prefsCache.personas_off;
    el.onchange = (event) => setPreference("personas_off", event.target.checked);
  });
  //: L-chat-17: the surfaces that speak about the notes (greeting, today line, remarks).
  SURFACES.fill("pref-personal-wording", (el) => {
    el.checked = prefsCache.personal_wording !== false;
    el.onchange = (event) => setPreference("personal_wording", event.target.checked);
  });
  //: Settings, General, State or region (L-timeline-20): the locale's country's states from the holidays library, the
  //: saved one chosen; the row stays hidden for a country with none, and a pick saved under another country shows as
  //: Most states (the server reads it as unset there too).
  SURFACES.fill("pref-holiday-region", async (el) => {
    const body = await renderPrefs.regions().catch(() => ({ regions: [] }));
    const regions = body.regions || [];
    //: The list is rebuilt when it differs: Settings fills on every open, and 59 new options restyled 200 elements.
    if (el.options.length !== regions.length + 1 || regions.some((r, i) => el.options[i + 1].value !== r.value)) {
      el.replaceChildren(new Option("Most states (default)", ""), ...regions.map((r) => new Option(r.name, r.value)));
    }
    //: A bare country is one named for "except bank holidays" where the browser gives none: shown, so it can be cleared.
    const named = /^[A-Z]{2}$/.test(prefsCache.holiday_region || "") && !regions.length ? prefsCache.holiday_region : "";
    if (named) el.add(new Option(new Intl.DisplayNames([], { type: "region" }).of(named), named));
    el.value = named || (regions.some((r) => r.value === prefsCache.holiday_region) ? prefsCache.holiday_region : "");
    el.onchange = (event) => setPreference("holiday_region", event.target.value);
    el.closest("#pref-holiday-region-row")?.classList.toggle("hidden", !regions.length && !named);
  });
  paintUserMarks();
  //: The fields now hold what the server holds, so nothing is unsaved: this
  //: also covers the reopen, since `showSettingsSection` re-renders.
  markPrefsSaved();
}

// --- Settings, Web search ------------------------------------------------------
//
// Its own screen, and its own save. Web search used to be four controls inside
// Preferences, which is why every error message that said "Settings, Web
// search" pointed at a screen that did not exist.
//
// The engine list comes from the server rather than being written out here:
// the frontend and `websearch.PROVIDERS` would otherwise drift, and the first
// symptom would be a radio button the API rejects.
// The Background tasks section's own controls (`#pref-autonomous-tasks` and
// everything under it): pulled out so `showSettingsSection` can populate
// them the moment *that* section opens, not only as a side effect of opening
// Web search. They used to be filled in exclusively by `renderWebSearch`
// despite living in `#settings-tasks`, a different section entirely, open
// Settings, Background tasks directly in a fresh session (never having
// visited Web search) and every checkbox here read its raw HTML default
// (unchecked) instead of what was actually saved. Toggling one of them then
// called `savePrefs()`, which rebuilds the *entire* preferences object from
// the DOM: sending those defaults back to the server and silently
// overwriting the real values. This is "my preferences settings keep
// getting deleted": not one bad field, but a whole section's worth of
// settings reset the moment anything on it was touched without the
// Web-search tab having been opened first in the same session.
//: Settings, Filing and pictures: what happens to a note or a picture when it is saved.
renderAutonomousSettings.filing = function () {
  //: **The standing rules a held topic files by** (L-general-599), under the switch they are the
  //: narrow form of: "Health notes file into Health & Fitness", each with a way to stop it.
  function renderSensitiveRules() {
    const row = $("pref-auto-file-sensitive").closest("label");
    let list = row.parentNode.querySelector(".sensitive-rules");
    if (!list) {
      list = document.createElement("div");
      list.className = "sensitive-rules";
      row.after(list);
    }
    const rules = Object.entries(prefsCache.sensitive_filing || {});
    list.hidden = !rules.length;
    list.replaceChildren(...rules.map(([topic, category]) => {
      const line = document.createElement("p");
      line.className = "muted";
      line.textContent = `${topic} notes file into ${category}. `;
      line.appendChild(smallButton("Stop", `${topic} notes wait for you to choose again`, async () => {
        const kept = { ...(prefsCache.sensitive_filing || {}) };
        delete kept[topic];
        await setPreference("sensitive_filing", kept);
        renderSensitiveRules();
      }));
      return line;
    }));
  }
  $("pref-ai-first-filing").checked = prefsCache.ai_first_filing ?? true;
  $("pref-auto-file-sensitive").checked = Boolean(prefsCache.auto_file_sensitive);
  renderSensitiveRules();
  $("pref-ask-when-unsure").checked = Boolean(prefsCache.ask_when_unsure);
  $("pref-filing-style").value = prefsCache.filing_style || "topic";
  $("pref-background-filing").checked = prefsCache.background_filing ?? true;
  $("pref-warm-search-model").checked = prefsCache.warm_search_model_at_launch ?? true;
  $("pref-filing-wait").value = prefsCache.filing_wait_seconds || 15;
  $("pref-auto-caption-images").checked = prefsCache.auto_caption_images ?? true;
  $("pref-auto-read-image-text").checked = prefsCache.auto_read_image_text ?? true;
  $("pref-file-pasted-pictures").checked = prefsCache.file_pasted_pictures ?? false;
  $("pref-category-icons").checked = prefsCache.category_icons_auto ?? true;
};

function renderAutonomousSettings() {
  $("pref-autonomous-tasks").checked = Boolean(prefsCache.autonomous_tasks_enabled);
  $("pref-auto-tag").checked = prefsCache.auto_tag_enabled ?? true;
  $("pref-auto-link").checked = prefsCache.auto_link_enabled ?? true;
  $("pref-auto-dedupe").checked = prefsCache.auto_dedupe_enabled ?? true;
  $("pref-learned-audit").checked = prefsCache.learned_audit_enabled ?? true;
  $("pref-auto-stale-review").checked = Boolean(prefsCache.auto_stale_review_enabled);
  $("pref-auto-capture").checked = Boolean(prefsCache.auto_capture_enabled);
  $("pref-mcp-writes").checked = Boolean(prefsCache.mcp_writes_enabled);
  $("pref-autonomous-interval").value = prefsCache.autonomous_tasks_interval_hours || 6;
  $("pref-autonomous-model").value = prefsCache.autonomous_tasks_model || "";
  $("pref-battery-mode").checked = Boolean(prefsCache.battery_efficient_mode);
  for (const [item, source] of Power.switches) $(`pref-power-${item}-${source}`).checked = prefsCache[`power_${item}_${source}`] !== false;
  $("pref-smart-model-routing").checked = prefsCache.smart_model_routing_enabled ?? true;
  toggleAutonomousPanel();
}

async function renderWebSearch() {
  //: With the engines, not in the SearXNG card: the card has its own Install & start (2026-12-22).
  SURFACES.fill("xn-searxng", (el) => extraNoticeMount(el, "searxng", { fresh: true }));
  prefsCache = await setPreference.read();
  $("pref-web-search").checked = Boolean(prefsCache.web_search_enabled);
  $("pref-web-store").checked = prefsCache.web_store_enabled !== false;
  $("pref-web-browser-reads").checked = Boolean(prefsCache.web_browser_reads);
  $("pref-web-expand").checked = prefsCache.web_search_expand === true;
  $("pref-searxng").value = prefsCache.searxng_url || "";
  renderAutonomousSettings();
  $("searxng-autostart").checked = Boolean(prefsCache.searxng_autostart);
  $("search-provider-status").textContent = "";

  const picker = $("search-provider-picker");
  picker.replaceChildren();
  const info = await apiJson("/websearch/providers").catch(() => null);
  if (!info) {
    picker.textContent = "Couldn't load the engine list.";
    return;
  }
  for (const provider of info.providers) {
    const row = document.createElement("label");
    row.className = "provider-option";
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "search-provider";
    radio.id = `search-provider-${provider.id}`; // the row reset (settings-rows.js) finds the default by it
    radio.value = provider.id;
    radio.checked = provider.id === info.selected;
    radio.addEventListener("change", () => saveSearchProvider(provider.id));
    const text = document.createElement("span");
    const title = document.createElement("strong");
    title.textContent = provider.label;
    const detail = document.createElement("span");
    detail.className = "muted provider-detail";
    detail.textContent = provider.detail;
    text.append(title, document.createElement("br"), detail);
    row.append(radio, text);
    picker.appendChild(row);
  }
  //: `refreshSearxngHost` is in settings-controls.js; the stand-in
  //: (LAZY_ENTRY_POINTS) loads it for a pane drawn before the window's await.
  refreshSearxngHost().catch(() => {});
}

async function saveSearchProvider(provider) {
  const status = $("search-provider-status");
  try {
    prefsCache = await apiJson("/preferences", {
      method: "PUT",
      body: JSON.stringify({ search_provider: provider }),
    });
    status.classList.remove("error");
    status.textContent = "Saved.";
  } catch (error) {
    status.classList.add("error");
    status.textContent = error.message;
  }
}

//: Every control the payload above reads, so the mark cannot go stale against
//: a field someone adds to one and forgets in the other. A `change` and an
//: `input` both, because a `<select>` and a checkbox fire the first and a
//: text field is worth marking on the keystroke rather than on the blur.
const PREFS_FIELD_IDS = [
  "pref-display-name", "pref-bin-days", "pref-chat-retention",
  "pref-search-min-sim", "pref-search-z-margin", "pref-style",
  "pref-profile", "pref-profile-enabled", "pref-notif-mute-except-reminders",
  "pref-smart-punctuation", "pref-autocorrect",
];

function wirePrefsDirtyMarks() {
  //: Each field's pane is built on its first visit (L675), so its marks wait for it.
  for (const id of PREFS_FIELD_IDS) for (const type of ["input", "change"]) SURFACES.wire(id, type, markPrefsDirty);
  //: The profile head previews the name as it is typed; the rest of the app's
  //: marks wait for the save, since that is when the name is real.
  SURFACES.wire("pref-display-name", "input", (e) => {
    const typed = e.target.value.trim();
    afterCharacters(() => $("profile-avatar")?.replaceChildren(nameMark(typed || "You", 56)));
    const head = $("profile-head-name");
    if (head) head.textContent = typed || "Your profile";
  });
  SURFACES.wire("pref-profile", "input", updateProfileCount);
}

//: Moved from ai-tools.js (boot gzip). Called by settings-models.js's status render and the backend radio
//: in settings-controls.js, both through the settingsControls stand-in (app.js LAZY_ENTRY_POINTS).
//: **A control says whether it is the one in use.** Asked after reading the
//: code: *"does the ai embedding model actually get used??"* It does, in
//: seven places, but only when the backend radio above is set to Ollama, and
//: the built-in backend is the default. So somebody who picked a model here
//: expecting it to be doing the work had a fully enabled, fully ignored
//: control, which is the same class of thing as a disabled control that does
//: not say why: a setting whose state is invisible.
//:
//: Disabled rather than hidden, because hiding it would make the choice
//: unfindable from the radio that names it, and the reason rides on the
//: tooltip so the state is legible without another paragraph on screen.
//:
//: `offline` is passed by the status poll, which knows; the radio's own
//: handler omits it and it is read back off the control the poll last set,
//: so a change of radio cannot claim Ollama is reachable when it is not.
function syncEmbeddingPickerState(offline) {
  const ollamaRadio = document.querySelector('input[name="emb-backend"][value="ollama"]');
  const down = offline === undefined ? Boolean(ollamaRadio?.disabled) : offline;
  const usingOllama =
    document.querySelector('input[name="emb-backend"]:checked')?.value === "ollama";
  const picker = $("embedding-model-select");
  if (!picker) return;
  picker.disabled = down || !usingOllama;
  //: An empty select says nothing: with Ollama off it drew as a blank 46px
  //: box beside a pale Apply button. It names why it is empty instead.
  if (!picker.options.length || picker.options[0].dataset.placeholder) {
    const note = down ? "Needs Ollama running" : "No {name:searchModels|low} installed";
    let option = picker.options[0];
    if (!option) {
      option = document.createElement("option");
      option.value = "";
      option.dataset.placeholder = "1";
      picker.appendChild(option);
    }
    appName.put(option, note);
  }
  picker.title = down
    ? "Ollama is not running"
    : usingOllama
      ? "The model used for search by meaning"
      : "Used only with Ollama";
  const apply = $("embedding-apply");
  if (!apply) return;
  //: **Enabled for the built-in choice too.** It was disabled whenever
  //: Built-in was picked, so switching back from an Ollama model could never
  //: be applied: the backend stayed on Ollama and that model stayed "in use"
  //: and could not be removed (owner, 0.3.31).
  apply.disabled = usingOllama && down;
  apply.title = usingOllama
    ? "Re-read every note with this model"
    : "Switch to built-in and re-read all";
}

//: The profile box's count (moved from settings-panes.js, L611: its callers are here).
//: The prompt reads the first 600 characters of About me
//: (`librarian.PROFILE_ABOUT_CAP_CHARS`); the box stops there, and the count
//: says how much is left. A profile saved before the cap may be longer, and
//: then the line says which part Atlas reads rather than hiding the rest.
const PROFILE_ABOUT_CAP = 600;

function updateProfileCount() {
  const line = $("pref-profile-count");
  const box = $("pref-profile");
  if (!line || !box) return;
  const used = box.value.length;
  line.textContent = used > PROFILE_ABOUT_CAP
    ? `${used} characters; Atlas reads the first ${PROFILE_ABOUT_CAP}.`
    : `${used} of ${PROFILE_ABOUT_CAP} characters.`;
}

//: A number field's range check, said beside it with the bounds and aria-invalid; false means do not send
//: (0, empty and out-of-range included; L-ui-modernisation-360). Its one caller is settings-controls.js,
//: in the same lazy bundle, so it is not in the boot's status.js.
function numberFieldFine(input, status, name) {
  const low = Number(input.min) || 1;
  const high = Number(input.max) || 100;
  const value = Number(input.value);
  const fine = input.value.trim() !== "" && Number.isInteger(value) && value >= low && value <= high;
  input.setAttribute("aria-invalid", String(!fine));
  if (!fine) status.textContent = `${name} a whole number from ${low} to ${high}.`;
  return fine;
}

//: A number of days as typed, or, when it is not a whole number the field allows, the one already saved, said:
//: 2.5 used to become 3 and an empty box 30, without a word (blind test, w-dsgn-settings-1222).
savePrefs.days = (id, saved) => {
  const input = $(id);
  const value = Number(input.value);
  if (input.value.trim() !== "" && Number.isInteger(value) && value >= Number(input.min) && value <= Number(input.max)) return value;
  toast(`Days are a whole number from ${input.min} to ${input.max}. Kept ${saved}.`, "info");
  input.value = saved;
  return saved;
};

//: **A change made while the server is away is kept and saved when it is back** (blind test: it stayed on screen
//: and was gone after a reload). Only a request that got no answer; a refusal is said as it is.
window.keepPreferences = (error, fields) => {
  if (error.status || error.isLockout) return "";
  const first = !keepPreferences.held;
  keepPreferences.held = { ...keepPreferences.held, ...fields };
  if (first) document.addEventListener("server-back", () => {
    const { held } = keepPreferences;
    keepPreferences.held = null;
    apiJson("/preferences", { method: "PUT", body: JSON.stringify(held) }).then((saved) => (prefsCache = saved), (error) => toast(error.message, true));
  }, { once: true });
  return "Not saved yet. It is saved when Tessellate is back.";
};
