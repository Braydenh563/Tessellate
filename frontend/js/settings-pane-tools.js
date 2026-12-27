// settings-pane-tools.js: the settings search filter, the pane focus, the changelog, the integrity line, the sampling knobs and the long-hint collapse.
// Split out of settings.js (L-world-class-914): wrapped, loaded in the `settingsControls` bundle (lazy-entries.js) before settings-controls-appearance.js, so it is here before the Settings window can be drawn.
// Shared `let`s stay in settings.js; this file reads and writes them as globals.

(() => {
  // CHANGELOG.md, rendered in Settings, About (§36E). Loaded once per session
  // and only when the settings panel is opened, it is several thousand words
  // and nobody is waiting for it at startup.
  let changelogLoaded = false;
  //: **The changelog renders when it is opened, not when Settings is.**
  //:
  //: Measured during the first audit of Settings (ROADMAP.md item 7: it had
  //: never been measured): `#changelog-body` held **21,452 words across ~505
  //: paragraphs**, laid out on every single open of Settings -> About, while
  //: the `<details>` around it showed 47 pixels of that. It is not a visual
  //: problem, the fold clips it, and the panel reads as compact, which is
  //: exactly why it went unnoticed. It is DOM weight and layout work for
  //: content nobody has asked to see yet.
  //:
  //: The fetch stays eager, because its answer decides whether the control is
  //: shown at all: a packaged build may not ship the file, and offering a
  //: disclosure that opens onto nothing is worse than not offering one. Only
  //: the render waits, since that is the expensive half.
  //:
  //: `toggle` rather than `click`: a `<details>` can also be opened by the
  //: keyboard, by find-in-page, and programmatically, and `toggle` is the one
  //: event that fires for all of them.
  async function loadChangelog() {
    if (changelogLoaded) return;
    //: Only the About pane shows the fold: the 1 MB file is fetched when About is (`showSettingsSection`), not on every open (L-general-161).
    if (typeof currentSettingsSection !== "undefined" && currentSettingsSection !== "about") return;
    const fold = $("changelog-fold");
    const body = $("changelog-body");
    if (!fold || !body) return;
    const data = await apiJson("/changelog?limit=60", { silent: true }).catch(() => null);
    if (!data || !data.markdown) {
      // A packaged build may not ship the file. Hiding the control is better
      // than offering one that opens onto nothing.
      fold.classList.add("hidden");
      return;
    }
    changelogLoaded = true;
    fold.classList.remove("hidden");
    const paint = () => {
      if (fold.dataset.rendered) return;
      fold.dataset.rendered = "1";
      //: **Sixty lines at a time** (INBOX 1620: the fold's `toggle` 259ms in the owner's log, and
      //: `closeSettingsModal` 208ms after it): the whole file is 1.7MB, 11,650 elements and a
      //: 444,000px page at once. At 4x CPU the toggle was 1,576ms and closing Settings 2,116ms.
      //: A part ends at an entry or a version heading.
      let next = 0;
      let first = data;
      const more = Object.assign(document.createElement("button"), { type: "button", className: "ghost small", textContent: "Show older changes" });
      more.addEventListener("click", async () => {
        const page = first || (await apiJson(`/changelog?limit=60&offset=${next}`, { silent: true }).catch(() => null));
        first = null;
        if (!page) return;
        const part = document.createElement("div");
        more.before(part);
        //: The first part starts at the newest change: the file's own opening is about how it is kept, not what changed.
        renderMarkdown(part, page.markdown.replace(/^# Changelog\n[^]*?\n(?=- |## )/, "").replace("## [Unreleased]", "## Newest changes"));
        //: Revealed (after an update, Ctrl+K) while still empty, it had no height to scroll to the top with.
        if (!next && fold.classList.contains("feature-reveal")) fold.scrollIntoView({ block: "start" });
        next = page.next;
        more.classList.toggle("hidden", next == null);
      });
      body.append(more);
      more.click();
    };
    if (fold.open) paint(); // already open from a previous visit
    fold.addEventListener("toggle", () => {
      if (fold.open) paint();
    });
  }

  //: PLAN.md B9's frontend half: `GET /debug/health` already assembled every
  //: number cheaply (its own docstring's whole design constraint is <20ms on
  //: an empty notebook), so this just paints them, no polling, since About is
  //: somewhere you glance at, not a status bar. Read once per section open,
  //: the same "rebuilt each open rather than cached" rule `openSettingsModal`
  //: already uses for the model-status and backup rows just above this one in
  //: the file.
  function paintIntegrity(check) {
    $("health-integrity").textContent = check && check.at
      ? `${check.ok ? "Sound" : `Problems: ${check.result}`} · ${Object.entries(check.index || {}).filter(([k, v]) => v && k !== "notes").map(([k, v]) => `${v} ${k} indexed`).join(", ") || "nothing indexed"} of ${check.index?.notes ?? 0} notes · ${relativeTime(check.at)}`
      : "Not checked yet";
  }

  // --- finding a setting (§36B) ------------------------------------------------------
  //
  // Eighteen sections, grouped four ways. The grouping helps, and it is only
  // ever right for some people, "where do I turn off web search?" is a guess
  // between The AI and System until you have learned the layout, and "where is
  // the corner rounding?" is a guess even after you have.
  //
  // So the search looks inside each section's rendered text rather than only at
  // its title. Typing "theme", "corner", "password" or "backup" then lands on
  // the section that actually contains that word, which is the question people
  // are really asking.
  //
  // Text is read live rather than indexed once: several sections are filled in
  // by JS after their first paint (the model list, the tool catalog, the saved
  // looks), and an index built at startup would be searching empty panels.
  //
  // "Live" does not have to mean "recomputed per keystroke", though, and it
  // used to. `section.textContent` walks a whole subtree and builds one
  // string, `.toLowerCase()` then copies it, and both ran for every one of
  // them on every character typed.
  //
  // Measured on a fresh notebook at 1440x900 (scratchpad sweep, 2026-09-19):
  // 17 sections, 63,093 characters rebuilt and lowercased per pass, 0.265 ms
  // uncached against 0.005 ms cached, so 53x. A quarter of a millisecond is
  // not a stall on this machine and it is not claimed to be one. It is worth
  // removing anyway because of which way it moves: the sections that hold the
  // most text are the ones filled in from the notebook (the model list, the
  // tool catalog, the skills, the saved looks), so the cost grows with how
  // much someone has, on exactly the machines least able to absorb it. The
  // cache also means the input needs no debounce, which is the other way this
  // gets "fixed" and the one that trades a real 200 ms delay on every
  // keystroke for a saving of a quarter of one.
  //
  // So the string is cached per section and thrown away the moment anything
  // under the modal actually changes, which is the event the "read it live"
  // comment above was really about. A `WeakMap` keyed by the section element
  // so a section that is ever replaced wholesale takes its entry with it.
  //
  // Only `childList` and `characterData` are observed, deliberately not
  // `attributes`: `filterSettings` and `showSettingsSection` both toggle
  // classes on elements inside this very subtree, and observing those would
  // make every filter pass invalidate the cache it had just filled.
  let settingsTextCache = new WeakMap();
  let settingsTextObserver = null;

  function settingsSectionText(section) {
    if (!settingsTextObserver) {
      const modal = $("settings-modal");
      if (modal) {
        settingsTextObserver = new MutationObserver((records) => {
          //: A pane's findable rows (settings-find.js `settingRowsScan`, INBOX 1620) go stale with the
          //: pane, by the same records; a pane's own hidden flip, which every search makes, is neither.
          //: Only the pane a change is in: the results list and the count are outside every pane, and dropping all
          //: 22 panes' text on each key made the next key read them all again (L-world-class-359).
          for (const rec of records) {
            const at = rec.target.nodeType === 1 ? rec.target : rec.target.parentElement;
            if (rec.type === "attributes" && at?.classList.contains("settings-section")) continue;
            const pane = at?.closest(".settings-section");
            //: An attribute changes no text (the rows below still go stale with it).
            if (rec.type === "attributes");
            else if (pane) settingsTextCache.delete(pane);
            else if (rec.type === "childList" && at?.querySelector(".settings-section")) settingsTextCache = new WeakMap();
            if (pane) window.settingRowsScan?.partial.delete(pane);
            if (pane && window.settingRowsScan?.panes.delete(pane)) window.settingRowsScan?.warmSoon?.();
          }
        });
        settingsTextObserver.observe(modal, {
          childList: true,
          subtree: true,
          characterData: true,
          attributes: true,
          attributeFilter: ["class", "hidden", "open", "title", "aria-label", "aria-hidden", "data-keys", "data-find", "data-synonyms"],
        });
      }
    }
    if (!section) return "";
    const cached = settingsTextCache.get(section);
    if (cached !== undefined) return cached;
    const text = `${section.textContent || ""} ${appName.bothIn(section)}`.toLowerCase();
    settingsTextCache.set(section, text);
    return text;
  }

  //: **Help text through the server** (L-general-514): the search holds the slim topics (no text), so after the shared pause the server
  //: names the topics whose text holds the words and each hit's search text gets them (`_helpBase` is the row's own, kept to reset).
  const helpBodyFind = debounced(async (query) => {
    const rows = [...document.querySelectorAll("#help-topics details[data-topic]")];
    if (!rows.length || rows[0]._topic?.body !== undefined || helpBodyFind.last === query) return;
    helpBodyFind.last = query;
    const found = await apiJson(`/help/topics?slim=true&q=${encodeURIComponent(query)}`, { silent: true }).catch(() => null);
    if (!found || $("settings-search").value.trim().toLowerCase() !== query) return;
    const ids = new Set(found.groups.flatMap((g) => g.topics.map((t) => t.id)));
    let added = false;
    for (const row of rows) {
      row._helpBase ??= row._help;
      const hit = ids.has(row.dataset.topic) && !row._helpBase.includes(query);
      added ||= hit && !row._help.endsWith(query);
      row._help = hit ? `${row._helpBase} ${query}` : row._helpBase;
    }
    if (added) filterSettings(query);
  });

  //: The list's one Tab stop stays on a button that shows: the open page, or the first match when it is filtered out.
  function oneTabStop(buttons) {
    const shown = buttons.filter((b) => !b.classList.contains("hidden"));
    const stop = shown.find((b) => b.classList.contains("active")) || shown[0];
    for (const button of buttons) button.tabIndex = button === stop ? 0 : -1;
  }

  //: After the typing pauses, not on every key: building the matched pane (Appearance reads the page's styles) was
  //: 100 to 190 ms of the key that changed the match at 4x CPU, and a fast "dark mode" switched panes twice on the way
  //: (scratchpad/ui-sweeps/handlerlag.js). The result list and the nav filter above are already on screen.
  function settingsMatchSoon(query, first, row) {
    clearTimeout(filterSettings.showTimer);
    if (!first || (first === currentSettingsSection && !row)) return;
    filterSettings.showTimer = setTimeout(function showFirstSettingsMatch() {
      if ($("settings-search").value.trim().toLowerCase() !== query) return;
      if (first !== currentSettingsSection) showSettingsSection(first, true);
      window.settingRowPeek?.(row);
    }, 160);
  }

  function filterSettings(term) {
    const query = term.trim().toLowerCase();
    const count = $("settings-search-count");
    const buttons = [...document.querySelectorAll("#settings-nav button[data-section]")];

    if (!query) {
      for (const button of buttons) button.classList.remove("hidden");
      for (const label of document.querySelectorAll("#settings-nav .nav-group-label")) {
        label.classList.remove("hidden");
      }
      oneTabStop(buttons);
      count.classList.add("hidden");
      if (typeof renderSettingResults === "function") renderSettingResults("");
      clearTimeout(filterSettings.showTimer);
      window.settingRowPeek?.(null);
      return;
    }

    //: Every pane is searched, so a query builds the ones not yet visited (L675).
    for (const name of SETTINGS_SECTIONS) surfaceBuild(`settings-${name}`);
    //: The topics are findable settings too: draw them on the first query, then ask again.
    const topics = document.getElementById("help-topics");
    if (topics && (!topics.firstElementChild || topics.dataset.dropping)) {
      window.renderHelpTopics?.()?.then(() => {
        if ($("settings-search").value.trim().toLowerCase() === query) filterSettings(query);
      });
    }
    helpBodyFind(query);
    let matches = 0;
    //: Each word, or a word meaning the same thing (settings-find.js
    //: `settingQueryAlts`, once that file has loaded): "night" keeps the
    //: section with the theme in it. Held at a word start (meaning.js,
    //: `meaningHolds`, Brief 94): "bin" is not in "binding". Most words, not
    //: every word (its third argument): "bigger letters" keeps the text size.
    const alts = typeof settingQueryAlts === "function" ? settingQueryAlts(query) : [[query]];
    const holds = (text) =>
      text.includes(query) ||
      (typeof meaningHolds === "function" ? meaningHolds(alts, text, true) : alts.every((said) => said.some((w) => text.includes(w))));
    for (const button of buttons) {
      const section = $(`settings-${button.dataset.section}`);
      const hit =
        holds(button.textContent.toLowerCase()) ||
        (section && holds(settingsSectionText(section)));
      button.classList.toggle("hidden", !hit);
      if (hit) matches += 1;
    }
    // A group label with nothing under it is a heading for an empty list.
    for (const label of document.querySelectorAll("#settings-nav .nav-group-label")) {
      const group = label.nextElementSibling;
      const anyVisible =
        group && [...group.querySelectorAll("button[data-section]")].some((b) => !b.classList.contains("hidden"));
      label.classList.toggle("hidden", !anyVisible);
    }
    oneTabStop(buttons);

    count.classList.remove("hidden");
    //: The settings themselves, under the field (settings-find.js).
    const settingsFound = typeof renderSettingResults === "function" ? renderSettingResults(query) : 0;
    count.textContent = settingsFound
      ? renderSettingResults.words(settingsFound)
      : matches
        ? nounCount(matches, "section")
        : `Nothing matches "${term.trim()}". Try another word.`;
    // The first match is shown rather than leaving the pane on what it was
    // (dog2 item 18: "phone" listed results over the Models pane).
    const first = settingsFound ? renderSettingResults.found[0]?.section : buttons.find((b) => !b.classList.contains("hidden"))?.dataset.section;
    settingsMatchSoon(query, first, settingsFound ? renderSettingResults.found[0] : null);
  }


  //: **A section chosen with the pointer hands the keys to the pane** (INBOX
  //: 426 u: "keeps scroll jumping me between sections"). A click left the
  //: focus on the nav button, and the nav's own arrow keys (above) walk the
  //: sections, so the reading keys a person then pressed to scroll the page
  //: they had just opened switched them to the next one, back to its top:
  //: measured, three ArrowDowns from Appearance landed on Import & export
  //: with the pane never moved, and PageDown and Space did nothing at all.
  //: A press from the keyboard (`detail` 0) keeps the focus in the list,
  //: where the arrows are what a keyboard user expects.
  function focusSettingsPane() {
    document.querySelector("#settings-modal .modal-content")?.focus({ preventScroll: true });
  }

  //: **Focus lands on the section's heading after a switch** (INBOX 444). The
  //: pane used to take the focus itself, which a screen reader announces as
  //: nothing; the heading says where you are, and the reading keys still scroll
  //: the pane because a focused heading's nearest scrolling ancestor is the pane.
  function focusSettingsHeading(name) {
    const pane = $(`settings-${name}`);
    const head = pane?.querySelector(":scope > .settings-pane-title h3, :scope > .help-head h3, h3");
    if (!head) return focusSettingsPane();
    head.tabIndex = -1;
    //: A frame on: the section was just switched, and focusing laid it out inside the press.
    afterFrames(() => head.focus({ preventScroll: true }), 1);
  }

  // --- advanced response settings (sampling) -------------------------------------
  //
  // Asked for directly: expose top-k, top-p, repeat penalty and the rest,
  // "because different models require different parameters to get the same
  // result", and detect them per model if that is possible.
  //
  // It is, and the detection is not a guess: a GGUF ships its author's
  // recommended parameters, Ollama reports them in /api/show, and the server
  // reads them (see ai/sampling.py). Every row therefore starts at what the
  // model itself asks for, and says so, "0.6 because this model recommends it"
  // and "0.6 because you set it" are different facts and only the second has
  // anything to revert to.
  //
  // The knob table comes from the server rather than being repeated here, for
  // the same reason the file-type table does: a slider whose range disagrees
  // with what the backend accepts is a bug nobody can see until a request is
  // rejected.

  async function loadSamplingSettings() {
    const box = $("sampling-box");
    if (!box) return;
    samplingState = await apiJson("/models/sampling", { silent: true }).catch(() => null);
    renderSamplingRows();
  }

  // --- settings rows: one shape, and the prose out of the way ------------------
  //
  // Reported: "there is often a spacing issue between elements and excessive
  // paragraph texts in places", with a screenshot of Settings, and later
  // "fix and reimagine the ui design for the settings pages".
  //
  // Measured before this: **six paragraphs over 160 characters, the longest
  // 385**, and setting rows at 22px, 37px and 91px, a four-fold height spread
  // decided entirely by whether a row happened to carry an explanation. A list
  // whose items are three different sizes is not a list you can scan, and the
  // scan is the whole job of a settings page: find the one switch you came for.
  //
  // The prose itself is good and worth keeping, it explains *consequences*,
  // which is exactly what a settings hint should do and what most apps omit.
  // So it is not cut; it is collapsed. Every row is the same height at rest,
  // with a hint one click away on the rows that have one.
  //
  // Long ones only. A six-word hint costs nothing to read and hiding it behind
  // a control would be more chrome than text, the threshold is where a hint
  // stops being a label's tail and starts being a paragraph.
  const SETTINGS_HINT_INLINE_CHARS = 90;
  //: Ids for switches that had none, so their label can name them (below).
  let settingSwitchSeq = 0;

  //: A long list shows its first rows; the rest wait behind one press, as an answer's sources do (palette.js).
  function keepRowsShort(list, keep) {
    const rest = [...list.children].slice(keep);
    if (rest.length < 2) return;
    for (const row of rest) row.hidden = true;
    const more = document.createElement("button");
    more.type = "button";
    more.className = "ghost small";
    more.textContent = `Show ${rest.length} more`;
    const last = document.createElement("li");
    more.addEventListener("click", () => {
      for (const row of rest) row.hidden = false;
      last.remove();
      rest[0].querySelector("button")?.focus();
    });
    last.append(more);
    list.append(last);
  }

  function collapseLongSettingHints(root) {
    const scope = root || document.getElementById("settings-modal");
    if (!scope) return;
    // Any depth, not `label > small`: most hints sit inside a `<span>` that
    // wraps the label's text, so a direct-child selector matched none of the
    // twenty-three that exist. Checked live rather than assumed, the first
    // version of this ran, found nothing, and changed no measurement.
    //: `.setting-label` rows (a label word beside a select) carry the same
    //: hints; their long ones collapse the same way (Brief 4).
    //: Not a hint with an id: that is a status line a render fills and empties
    //: (`renderProgressMotionHint`, the perf, art and clear lines). Collapsed
    //: while it had words, it left a stray '?' on a line of its own once the
    //: render emptied it (the owner, 2026-11-01, Progress indicators).
    for (const hint of scope.querySelectorAll("label small.muted:not([id]), .setting-label small.muted:not([id])")) {
      if (hint.dataset.collapsible) continue;
      const text = (hint.textContent || "").trim();
      if (text.length <= SETTINGS_HINT_INLINE_CHARS) continue;
      hint.dataset.collapsible = "1";
      hint.classList.add("setting-hint", "is-collapsed");

      const toggle = document.createElement("button");
      toggle.type = "button";
      toggle.className = "ghost small icon-only setting-hint-toggle";
      setLabel(toggle, "ph:question");
      // The label text, so the control says which setting it explains rather
      // than being one of a column of identical "?"s to a screen reader.
      const label = (hint.parentElement.textContent || "")
        .replace(text, "")
        .trim()
        .slice(0, 60);
      toggle.title = `What does “${label}” do?`;
      toggle.setAttribute("aria-label", toggle.title);
      toggle.setAttribute("aria-expanded", "false");
      // The same popover every other "?" in this app opens (app.js), rather
      // than this control's own inline expand, reported directly: "the search
      // relevance '?' popup tooltip is completely different from all other
      // tooltips like it, same with the 'keep the ai on this machine' tooltip".
      // `wireHelpPopover` handles the click (including the preventDefault a
      // hint living inside a <label> needs, or opening it would toggle the very
      // setting it explains), the placement, and all three ways it closes.
      wireHelpPopover(toggle, hint);
      // **On the label's own line, not under it.** Reported with a
      // screenshot ("the 'keep the ai on this machine' line in settings needs
      // visual fixing and alignment"): this used to be
      // `hint.insertAdjacentElement("afterend", toggle)`, which made the
      // button a sibling of the label text inside `.setting-check > span`, 
      // and that span is a flex *column*, so every element child becomes its
      // own row. The "?" sat on a line of its own beneath the setting it
      // explains, which reads as a broken row rather than a control.
      //
      // Wrapping the label's leading nodes and the button together in one
      // flex row fixes it structurally instead of fighting the column with
      // margins: text and "?" share a line, the hint still opens underneath.
      // The disclosure order stays correct for a screen reader too, the
      // button now precedes the region its `aria-expanded` describes.
      const parent = hint.parentElement;
      // **A `.setting-check` row puts the "?" in the right-hand control
      // cluster, next to the switch, not mid-sentence.** Reported: "the 'keep
      // the AI on this machine' toggle and '?' icon need to be swapped and
      // properly aligned." Measured before the change: the label text ran to
      // x=724, the "?" sat at 732 as a 32px circle, and the switch was at
      // 1089: 325 pixels of empty row between two controls that belong to
      // each other, with the heavier of the two interrupting the sentence.
      //
      // `.setting-check` is a grid (04-chat-dock-appearance.css), and its
      // whole point is that the switches down a group form one straight
      // right edge. So the button becomes a grid item of its own in the
      // column beside the switch, rather than a child of the label span.
      // Every other label shape in Settings is flex or block flow with no
      // such column, and there the button still needs the wrapping row
      // below: a bare child of `.setting-check > span` (a flex *column*)
      // lands on a line of its own under the label, which is what the
      // previous report about this same row was.
      const settingCheck = parent.closest(".setting-check");
      if (settingCheck) {
        const box = settingCheck.querySelector("input[type=checkbox]");
        settingCheck.insertBefore(toggle, box);
        //: **The row's words must still toggle the row's switch.** A label
        //: activates its first labelable descendant, and the "?" is a button,
        //: placed above, before the checkbox: pressing "Keep Atlas on this
        //: machine" opened its help and left the setting as it was (found by the
        //: deepflows sweep). Naming the checkbox with `for` is what a label
        //: uses when it has one, wherever the button sits.
        if (box && settingCheck.tagName === "LABEL") {
          if (!box.id) box.id = `setting-switch-${++settingSwitchSeq}`;
          settingCheck.htmlFor = box.id;
        }
        continue;
      }
      const row = document.createElement("span");
      row.className = "setting-hint-row";
      while (parent.firstChild && parent.firstChild !== hint) {
        row.appendChild(parent.firstChild);
      }
      row.appendChild(toggle);
      parent.insertBefore(row, hint);
    }
  }

  //: **A Help group is a closed fold** (L-ui-modernisation-384): thirteen heads over 9,833px of closed
  //: topics; shut, the pane is its heads, and a search or a deep link opens what it holds. Remembered like the rest.
  function helpGroupFold(head, list, title) {
    const key = `help-${title.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;
    const fold = Object.assign(document.createElement("details"), { className: "settings-fold help-group-fold", open: prefs.json("settingsFolds", {})?.[key] === true });
    const summary = document.createElement("summary");
    summary.appendChild(head);
    fold.dataset.foldKey = key;
    fold.append(summary, list);
    return fold;
  }

  //: **The Hugging Face token** (L-general-735): one saved secret, two fields (Models and Search and index). The
  //: server keeps it in the keyring or an owner-only file and never sends it back, so a field only knows "set".
  const hfTokenPaint = (isSet) => {
    for (const where of ["models", "search"]) {
      const clear = $(`hf-token-clear-${where}`);
      if (clear) clear.classList.toggle("hidden", !isSet);
      const input = $(`hf-token-${where}`);
      if (input) input.placeholder = isSet ? "A token is saved" : "hf_... (optional)";
    }
  };
  //: The token never comes back to the page, so Undo and Redo are one server swap of the saved and the previous token.
  const hfTokenSwap = async () => hfTokenPaint((await apiJson("/models/hf-token/swap", { method: "POST" })).set);
  const hfTokenSend = async (where, token) => {
    const note = $(`hf-token-note-${where}`);
    try {
      const reply = await apiJson("/models/hf-token", { method: "PUT", body: JSON.stringify({ token }) });
      $(`hf-token-${where}`).value = "";
      hfTokenPaint(reply.set);
      note.textContent = reply.set ? "Saved. Downloads from Hugging Face now send it." : "Removed.";
      offerUndo("Hugging Face token", reply.set ? "Token saved." : "Token removed.", hfTokenSwap, hfTokenSwap);
    } catch (e) {
      note.textContent = e.message || "Couldn't save the token.";
    }
  };
  for (const where of ["models", "search"]) {
    SURFACES.wire(`hf-token-save-${where}`, "click", () => hfTokenSend(where, $(`hf-token-${where}`).value));
    SURFACES.wire(`hf-token-clear-${where}`, "click", () => hfTokenSend(where, ""));
    SURFACES.wire(`hf-token-${where}`, "keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        hfTokenSend(where, event.target.value);
      }
    });
  }
  apiJson("/models/hf-token", { silent: true }).then((r) => hfTokenPaint(!!r?.set)).catch(() => {});

  //: **One line that scrolls, always in reach** (the owner, 2026-12-22: "some settings pages quick nav sections are quite tall
  //: and also they arent all sticky", then "scrolls to keep the current section in the middle ... while sticky at the top and it
  //: has arrows on wither side to scroll it or scroll on hover sideways or two finger trackpad scroll ot touch drag"). Fourteen
  //: tabs wrapped to four lines, too tall to stick, so the longest pages had no row at all once scrolled. It is the scroll row
  //: recipe (the fades and `scrollRowArrows`) in a box of its own: the box is what sticks, so the arrows stay with the row.
  //: Returns `centre(tab)`, which brings a tab to the middle.
  function paneTabsStrip(nav) {
    const bar = document.createElement("div");
    bar.className = "pane-tabs-bar scroll-row-host";
    nav.before(bar);
    bar.append(nav);
    nav.classList.add("edge-fade", "scroll-row");
    nav.classList.add("scroll-rail");
    edgeFadeWire(nav);
    //: A wheel over the row moves the row, and the page again once the row is at its end.
    nav.addEventListener("wheel", (event) => {
      if (event.ctrlKey || event.shiftKey || Math.abs(event.deltaX) >= Math.abs(event.deltaY)) return;
      const room = nav.scrollWidth - nav.clientWidth;
      if (event.deltaY < 0 ? nav.scrollLeft <= 1 : nav.scrollLeft >= room - 1) return;
      event.preventDefault();
      nav.scrollBy({ left: event.deltaY * (event.deltaMode ? 16 : 1) });
    }, { passive: false });
    const middle = (tab) => tab.offsetLeft - nav.offsetLeft - nav.clientLeft - (nav.clientWidth - tab.offsetWidth) / 2;
    //: The chosen tab is whole whenever the row changes size: a narrower window, a reset arriving beside it, the page
    //: shown again. Not once the person has moved it out of sight: an arrow coming or going is a change of size too,
    //: and it threw the row back from where they had got to.
    const whole = () => {
      const tab = nav.querySelector("button.active");
      const at = tab ? tab.offsetLeft - nav.offsetLeft - nav.clientLeft - nav.scrollLeft : 0;
      return !tab || (at >= 0 && at + tab.offsetWidth <= nav.clientWidth);
    };
    let kept = true;
    nav.addEventListener("scroll", () => (kept = whole()), { passive: true });
    observeSize(nav, {
      read: () => {
        if (!nav.clientWidth) kept = true;
        return kept && nav.clientWidth && !whole() ? middle(nav.querySelector("button.active")) : null;
      },
      write: (left) => { if (left !== null) nav.scrollTo({ left, behavior: "auto" }); },
    });
    //: One Tab stop, the section you are in; the arrows, Home and End walk the names, as on every other row of tabs.
    const stop = (tab) => nav.querySelectorAll("button").forEach((one) => (one.tabIndex = one === tab ? 0 : -1));
    stop(nav.querySelector("button.active:not([hidden]), button:not([hidden])"));
    nav.addEventListener("focusin", (event) => event.target.matches("button") && stop(event.target));
    nav.addEventListener("keydown", (event) => {
      const names = [...nav.querySelectorAll("button")].filter((one) => one.getClientRects().length);
      const at = names.indexOf(event.target);
      const next = names[{ ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: names.length - 1 }[event.key]];
      if (at < 0 || !["ArrowRight", "ArrowLeft", "Home", "End"].includes(event.key)) return;
      event.preventDefault();
      next?.focus();
    });
    return (tab) => {
      //: The page's own place moving on does not take the row from under the keyboard.
      const walked = nav.querySelector("button:focus-visible");
      if (walked && walked !== tab) return;
      if (tab) stop(tab);
      if (!tab || nav.scrollWidth <= nav.clientWidth + 1) return;
      nav.scrollTo({ left: middle(tab), behavior: reducedMotionWanted() ? "auto" : "smooth" });
    };
  }

  Object.assign(window, { collapseLongSettingHints, filterSettings, focusSettingsHeading, helpGroupFold, keepRowsShort, loadChangelog, loadSamplingSettings, paintIntegrity, paneTabsStrip, settingsSectionText });
})();
