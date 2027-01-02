// settings-find.js: finding your way about inside Settings (INBOX 444).
//
// Loaded on the first open of Settings (`LAZY_MODULES.settingsUi`, lazy-entries.js), not
// at boot, so none of this is in the gzip budget `test_static_compression.py`
// counts. Everything here is called from settings.js behind a `typeof` guard,
// so a page that never loaded this file still has the nav, the section filter
// and the arrow keys.
//
// Two things, both measured against a pane 4,700px long at 1440x900 with
// nothing to say where you are in it (scratchpad/ui-sweeps/settingsia.js):
//
// 1. **A setting is found, not only the section that mentions it.** The nav
//    search hid the sections whose text did not contain the word, leaving one
//    long section to read for the field. The results list below the search
//    field names each matching setting (a group head or a control's label)
//    with its section and group; a press opens the section, scrolls to the
//    setting and rings it the way a catalogue row's deep link does.
//
// 2. **A long section has an index.** A strip of the section's own group
//    heads, sticky at the top of the pane, the one you are in marked from
//    `aria-current` (DESIGN.md, "A list that says where you are"), only where
//    it earns its place: four group heads or more and a pane at least one and
//    a half windows tall.

//: The elements a person would call "a setting": a group head, or the label of
//: a control. The outermost match wins (a `label.setting-check` contains its
//: own `span`); a label inside a help popover, the nav or a hidden group is not one.
(() => {
  const SETTING_ROW_SELECTOR = "h3, h4, label, .setting-check, .check-row, .checkbox-label, legend, .setting-label, #help-topics summary"
    //: A button that says a thing with two names is found by either (names.js).
    + ", button:not([data-target])[data-say*='{name:'], button:not([data-target]) > [data-say*='{name:']";

  //: A row's visible words: its text without the helper copy beside it.
  function settingRowText(el) {
    const clone = el.cloneNode(true);
    for (const extra of clone.querySelectorAll("small, .muted, .help-body, .chip, button, select, input, textarea, .fold-help-slot, .status")) {
      extra.remove();
    }
    return (clone.textContent || "").replace(/\s+/g, " ").trim();
  }

  //: What a row says beside its label: its small line, and each choice of its list. Capped: a list of
  //: installed models or fonts can be long, and this is read for every row.
  function settingRowChoices(el) {
    const row = el.matches("label, .setting-label") && el.closest(".setting-row");
    if (!row) return "";
    return [...row.querySelectorAll(".setting-label small, option")].slice(0, 40).map((part) => part.textContent).join(" ").replace(/\s+/g, " ").slice(0, 900);
  }

  //: Every findable setting in the Settings panes, read live from the DOM (the
  //: panes are filled by JS after their first paint) and skipping what a person
  //: cannot see: a pane's own hidden state does not count, a hidden group inside it does.
  //: **Scanned once per open of the palette, not once per key** (audit 1031 PF3:
  //: it cloned every label on each letter, 49 ms of a key at 4x). While the palette
  //: is open nothing edits the panes, so its rows are kept under the open's own
  //: stamp (`data-opened`, set by `openFinder`); every other asker still reads the live panes.
  function settingRows() {
    //: Asked before the first query, so the first word typed is read by meaning.
    meaningAsk();
    const palette = $("finder-overlay");
    if (!palette || palette.classList.contains("hidden") || !palette.dataset.opened) return settingRowsScan();
    if (settingRows.stamp !== palette.dataset.opened) {
      settingRows.stamp = palette.dataset.opened;
      settingRows.rows = settingRowsScan();
    }
    return settingRows.rows;
  }

  //: **A pane is scanned again only when it changed** (INBOX 1620: `settingRowsScan` 452ms over six
  //: keys at 4x CPU). A pane's rows are kept until a mutation inside it (not its own hidden flip,
  //: which the search makes on every key) marks it stale (the observer is `settingsSectionText`'s).
  function settingRowsScan() {
    //: Asked for its side effect: the observer that marks a pane stale (settings.js).
    settingsSectionText(null);
    const rows = [];
    //: The Appearance panel's body counts as the Appearance pane while it hosts the page (empty otherwise; L-ui-modernisation-19).
    for (const pane of document.querySelectorAll("#settings-modal .settings-section, #appearance-panel .appearance-panel-body")) {
      let part = settingRowsScan.panes.get(pane);
      if (!part) settingRowsScan.panes.set(pane, (part = settingRowsScan.pane(pane)));
      rows.push(...part);
    }
    for (const name of SETTINGS_SECTIONS) rows.push(...(settingRowsScan.panes.get(settingRowsScan.away(name)) || []));
    return rows;
  }

  settingRowsScan.panes = new WeakMap();
  //: **A page not in the window yet** (first visit, or put away when Settings closed): its nodes wait in a fragment, and
  //: the same nodes go in when it opens, so a row read there still leads to its setting.
  settingRowsScan.away = (name, parse) => {
    const entry = SURFACES.get(`settings-${name}`);
    if (!entry || entry.done) return null;
    return (parse && SURFACES.fragment(`settings-${name}`, entry)) || entry.frag;
  };
  //: The command palette asks for these, a page per idle slot while it is open: it found a setting only when Settings had
  //: been opened and was still in the page ("corner companion" listed no setting at all).
  settingRowsScan.readAway = (open, then) => {
    const left = [...SETTINGS_SECTIONS];
    const next = () => {
      if (!open()) return;
      const name = left.shift();
      const root = name && settingRowsScan.away(name, true);
      if (root && !settingRowsScan.panes.has(root)) {
        const rows = settingRowsScan.pane(root, performance.now() + 6, name);
        if (rows) settingRowsScan.panes.set(root, rows);
        else left.unshift(name); // the rest of a long page in the next slot
      }
      if (left.length) (window.requestIdleCallback || setTimeout)(next);
      else { settingRows.stamp = null; then(); }
    };
    next();
  };
  //: A pane read in slices (`settingRowsWarm`): the elements still to read and the rows so far. A pane that
  //: changes is dropped from here by settings.js's observer, and the warm starts it again.
  settingRowsScan.partial = new WeakMap();
  //: `until` (a `performance.now()` time) makes the read stop there and answer null; the next call goes on.
  settingRowsScan.pane = function (pane, until = 0, name = pane.dataset.rowsAs || pane.id.slice("settings-".length)) {
    let run = until && settingRowsScan.partial.get(pane);
    if (!run) {
      run = { rows: [], list: [...pane.querySelectorAll(SETTING_ROW_SELECTOR)], at: 0 };
      if (until) settingRowsScan.partial.set(pane, run);
    }
    const { rows, list } = run;
    const nav = document.querySelector(`#settings-nav [data-section="${name}"]`);
    const sectionLabel = nav ? nav.textContent.trim() : name;
    while (run.at < list.length) {
      if (until && performance.now() > until) return null;
      const el = list[run.at++];
      if (el.closest(".help-body, .settings-pane-title, [aria-hidden='true'], .skeleton")) continue;
      //: Outermost only: a label inside a `.setting-check` is the same row.
      const outer = el.parentElement?.closest(SETTING_ROW_SELECTOR);
      if (outer && pane.contains(outer) && !outer.matches("h3, h4")) continue;
      const hiddenBy = el.closest(".hidden");
      if (hiddenBy && hiddenBy !== pane && pane.contains(hiddenBy)) continue;
      const text = settingRowText(el);
      //: A switch's own words can run long ("Load the search model when the
      //: app starts (off: ...)"); it is still a setting, where a long run of
      //: words with no control in it is a paragraph.
      if (text.length < 3 || (text.length > 110 && !el.querySelector("input, select, textarea"))) continue;
      const group = el.closest(".settings-group, details.settings-fold");
      const head = el.matches("h3, h4") ? null : group?.querySelector("h3, h4, summary h3");
      //: A help topic says which group of topics it is in (INBOX 448).
      const where = head ? head.textContent.replace(/\s+/g, " ").trim() : el.closest("[data-help-group]")?.dataset.helpGroup || "";
      //: `data-keys` and `data-find`: a help topic's keywords and text, so it is found by
      //: the words a person types, not only by its title.
      //: The row's whole text too, its helper copy included: a setting is
      //: found by what it does ("battery"), not only by its label.
      //: Then its row's small line and the choices of its list, below its own words: "24 hour" is a choice of Clock (L-general-4739).
      const beside = settingRowChoices(el);
      const haystack = `${text} ${appName.bothIn(el)} ${el.textContent || ""} ${el.getAttribute("title") || ""} ${el.querySelector("input, select, textarea")?.getAttribute("aria-label") || ""} ${el.dataset.keys || ""} ${el.dataset.find || ""} ${el.dataset.synonyms || ""} ${beside}`.toLowerCase();
      rows.push({ section: name, sectionLabel, where, text, haystack, keys: el.dataset.keys || "", find: (el.dataset.find || "").toLowerCase(), synonyms: (el.dataset.synonyms || "").toLowerCase().split(/\s+/).filter(Boolean), el, isHead: el.matches("h3, h4") });
    }
    settingRowsScan.partial.delete(pane);
    return rows;
  };

  //: Matching settings for a typed query: every thing it names must appear, a row that
  //: starts with the word or has it at a word start ranks above one that merely
  //: contains it, and a group head above a control. Capped at a short list.
  //: **Words that mean one thing** (CHAT_PLAN section 2, Brief 94): "night",
  //: "dark" and "theme" find the same setting, "chnage pasword" finds the
  //: password. The rule is meaning.js's (`meaningAlts`, in this bundle); the
  //: rows' own words are its vocabulary, so a slip of a label reads as it.
  //: **The index is read before the first key, a pane per idle slot.** The first letter typed in the search box
  //: scanned all twenty-two panes and tokenized their text in one go (172 ms of 763 over nine keys at 4x CPU,
  //: scratchpad/ui-sweeps/handlerlag.js). Focusing the box starts the same reading, one pane at a time; a pane that changes is dropped from the cache by `settingsSectionText`'s observer and read again as before.
  function settingRowsWarm() {
    //: Only while the window is open (L-general-152): a read still queued when it closed rebuilt every pane the close had just parked (settings left 5,383 elements in the page). Topics drawn here, not by the first query (that draw changed the Help pane under the first key, 14 of 83 ms at 4x), and only once the box is in use: an open that never searches did not fetch the 146 KB of topics (L-general-161).
    if (document.getElementById("settings-modal")?.classList.contains("hidden")) return;
    const topics = document.getElementById("help-topics");
    if ((document.activeElement?.id === "settings-search" || $("settings-search")?.value) && topics && (!topics.firstElementChild || topics.dataset.dropping)) renderHelpTopics();
    //: A pane not yet in the page is built first, one a slot (L-world-class-355): `filterSettings` builds every pane on
    //: the first query, and with twenty-two to build that key was 400 ms at 4x CPU even after a pause on the box.
    const settingIdle = (fn) => (window.requestIdleCallback ? requestIdleCallback(fn, { timeout: 500 }) : setTimeout(fn, 50));
    if (typeof SETTINGS_SECTIONS !== "undefined" && SETTINGS_SECTIONS.some((name) => surfaceBuild(`settings-${name}`))) {
      settingIdle(settingRowsWarm);
      return;
    }
    const words = settingRowsWarm.words;
    if (words) {
      settingRowsWarm.words = null;
      //: The vocabulary too (`settingVocab`): left to the first key it was 15 to 20 ms of that key at 4x.
      settingVocab(words.rows);
      for (const row of words.rows) meaningMissing([], row.haystack);
      meaningMissing([], settingsSectionText(words.pane));
      settingIdle(settingRowsWarm);
      return;
    }
    //: A pane with an entry in the scan map is warm; the observer in settings.js drops the entry when the pane changes.
    const pane = [...document.querySelectorAll("#settings-modal .settings-section")].find((p) => !settingRowsScan.panes.has(p));
    if (!pane) return;
    //: A slice of a few ms; the vocabulary and meanings are the next (`settingRowsWarm.words`). Appearance read whole
    //: was 118 ms at 4x CPU, on the arrow key after the pane's first visit (ui-sweeps/handlerlag.js, L-world-class-621).
    const rows = settingRowsScan.pane(pane, performance.now() + 6);
    //: The vocabulary and meanings are the next slice (`settingRowsWarm.words`), not this one.
    if (rows) { settingRowsScan.panes.set(pane, rows); settingRowsWarm.words = { pane, rows }; }
    settingIdle(settingRowsWarm);
  }
  //: Started when Settings opens and when the box is focused, and again (`settingRowsWarmSoon`, called by the
  //: pane observer in settings.js) a moment after a pane changes, so a key after a visit to a pane finds the rows
  //: read (L-world-class-359: the first key scanned the panes the visits had changed, 63 of 133 ms at 4x CPU).
  function settingRowsWarmSoon(wait = 150) {
    //: Not pushed back by each change: a pane that keeps changing would never be read.
    if (settingRowsWarmSoon.timer && wait) return;
    clearTimeout(settingRowsWarmSoon.timer);
    settingRowsWarmSoon.timer = setTimeout(() => {
      settingRowsWarmSoon.timer = 0;
      settingRowsWarm();
    }, wait);
  }
  //: Delegated, not bound: the Settings body may be parsed after this file
  //: loads (idle parse), so the box need not exist yet.
  document.addEventListener("focusin", (e) => e.target?.id === "settings-search" && settingRowsWarmSoon(0));

  let settingVocabCache = null;
  //: Each row's words are added once, not on every key (perf audit 1108 P4: `meaningWords` over every row was
  //: 37 to 63 ms a key at 4x); a row that is gone leaves its words, which only widens a typo's reach a little.
  function settingVocab(rows) {
    if (!rows && settingVocabCache) return settingVocabCache;
    settingVocabCache ||= new Set();
    for (const row of rows || settingRows()) {
      if (settingVocab.seen.has(row)) continue;
      settingVocab.seen.add(row);
      for (const w of meaningWords(`${row.text} ${row.sectionLabel} ${row.keys}`)) settingVocabCache.add(w);
    }
    return settingVocabCache;
  }
  settingVocab.seen = new WeakSet();
  //: **One word typed as two is that word** when the settings say it as one: "back up" was read as "up" ("back" is a
  //: request's word, as in "get it back") and found "Load the search model when the app starts".
  settingVocab.joined = (query, vocab) => {
    const words = String(query || "").trim().split(/\s+/);
    for (let i = words.length - 2; i >= 0; i--) {
      const one = (words[i] + words[i + 1]).toLowerCase();
      if (vocab.has(one) || vocab.has(`${one}s`)) words.splice(i, 2, one);
    }
    return words.join(" ");
  };

  //: What a query asks for, as one list of words-meaning-the-same per thing
  //: named (`meaningAlts`); filterSettings (settings.js) asks it for the nav.
  function settingQueryAlts(query) {
    const vocab = settingVocab();
    return meaningAlts(settingVocab.joined(query, vocab), vocab);
  }

  //: A query typed before the meaning tables landed is read again with them.
  document.addEventListener("meaning-ready", () => {
    const box = document.getElementById("settings-search");
    if (box?.value) filterSettings(box.value);
    const help = document.getElementById("help-search");
    if (help?.value) helpApplySearch(help.value);
  });

  //: A Guide topic is a row of the Help pane: its entries carry keywords, but a
  //: topic with none, and the group heads above them, are the pane's too (the
  //: "Boards and maps" head ranked as a setting before the feature it names).
  function settingRowIsTopic(row) {
    return Boolean(row.keys) || row.section === "help";
  }

  function findSettings(typed, limit = 8) {
    if (!meaningNamed(typed).length) return [];
    const rows = settingRows();
    const vocab = settingVocab(rows);
    const query = settingVocab.joined(typed, vocab);
    const words = meaningNamed(query);
    const alts = meaningAlts(query, vocab);
    //: Every thing named, or, when no row holds them all, all but one of two
    //: or more ("what the ai remembers about me" is a memory question first).
    //: A help topic is held by meaning in its title and keywords only (its body
    //: names half the app); the words as typed still reach the body.
    const said = (row) => (row.keys ? (row.said ??= `${row.text} ${row.keys}`) : row.haystack);
    const plain = (row) => words.every((w) => row.haystack.includes(w));
    const pick = (miss) => rows.filter((row) => meaningMissing(alts, said(row)) <= miss);
    let found = pick(0);
    if (!found.length && alts.length > 1) found = pick(1);
    //: Within half the nearest row's closeness ("trash" is the bin, not every
    //: row that says "remove", the fifth word of the group).
    const near = new Map(found.map((row) => [row, meaningCloseness(alts, said(row))]));
    const best = Math.max(0, ...near.values());
    found = found.filter((row) => near.get(row) >= best / 2);
    found = found.concat(rows.filter((row) => !found.includes(row) && plain(row)));
    const scored = [];
    for (const row of found) {
      const lower = row.text.toLowerCase();
      let score = row.isHead ? 1 : 0;
      for (const w of words) {
        if (lower.startsWith(w)) score += 3;
        else if (lower.includes(` ${w}`)) score += 2;
        else if (lower.includes(w)) score += 1;
      }
      //: A row whose own name holds a thing ranks above one that holds it only
      //: in its helper copy, and the thing's own name above another word for it.
      score += 4 * meaningCloseness(alts, lower);
      //: Among help topics, one whose title or keywords hold the words as typed outranks
      //: one whose text merely contains them ("suggested downloads" is the model
      //: topic's phrase). Settings rows have no keywords, and are listed first anyway.
      const phrase = words.join(" ");
      if (row.keys && `${lower} ${row.keys}`.includes(phrase)) score += 3;
      else if (row.haystack.includes(phrase)) score += 1;
      //: `data-synonyms` on a setting is the word people use for it ("phone" for
      //: Other devices): a whole-word hit there outranks one inside another word
      //: ("phone" in "Microphone"). Not `data-keys`, which files the row among help topics.
      score += (words.some((w) => row.synonyms.includes(w)) ? 5 : 0) + (words.every((w) => ` ${row.haystack} `.split(/\W+/).includes(w)) ? 6 : 0); //: the typed word above its synonyms (L-general-4696)
      scored.push({ row, score });
    }
    scored.sort((a, b) => b.score - a.score);
    //: One line per text and section: "Models" is a head and also the first
    //: word of a label, and the same words twice is not two settings.
    const seen = new Set();
    const settings = [];
    const topics = [];
    for (const { row } of scored) {
      const key = `${row.section}|${row.text.toLowerCase()}`;
      if (seen.has(key)) continue;
      seen.add(key);
      (settingRowIsTopic(row) ? topics : settings).push(row);
    }
    //: **Settings first, then help topics** (INBOX 448): "password" is a question
    //: about the password settings before the help entry on passwords, so a topic
    //: never outranks a setting. Two places are kept for topics when both match.
    findSettings.total = settings.length + topics.length;
    const room = topics.length ? Math.max(limit - 2, limit - topics.length) : limit;
    const out = settings.slice(0, room);
    return out.concat(topics.slice(0, limit - out.length));
  }

  //: **The pane behind the results stands at the first of them** ("companion" showed Appearance at its Themes, with the
  //: companion four folds further down). Its fold opens for the look and shuts again at the next search, unless something
  //: in it was used: a search is not a choice of what stays open.
  function settingRowPeek(row) {
    if (row && settingRowPeek.at === row.el) return;
    settingRowPeek.at = row?.el;
    settingRowPeek.shut?.();
    if (!row || settingRowIsTopic(row) || !row.el.isConnected) return;
    const fold = row.el.closest("details:not([open])");
    if (fold) {
      fold.open = true;
      const keep = () => { settingRowPeek.shut = null; };
      settingRowPeek.shut = () => {
        settingRowPeek.shut = null;
        fold.open = false;
      };
      for (const type of ["pointerdown", "keydown", "change"]) fold.addEventListener(type, keep, { once: true });
    }
    //: Its section's head first, so the tab row marks that section, then the row itself if it is further down than a screen.
    row.el.closest("details, .settings-group")?.scrollIntoView({ block: "start" });
    (row.el.closest(".setting-row") || row.el).scrollIntoView({ block: "nearest" });
  }

  //: Open the section and bring the setting into view. `flashRevealed` scrolls
  //: only when it is not already in the window and draws the same ring every
  //: catalogue deep link draws.
  function openSettingRow(row) {
    settingRowPeek.shut = null;
    if (row.el.isConnected && window.openAppearancePanel?.reveal?.(row.el)) return;
    showSettingsSection(row.section);
    requestAnimationFrame(() => {
      const el = row.el;
      if (!el.isConnected) return;
      for (let fold = el.closest("details"); fold; fold = fold.parentElement?.closest("details")) fold.open = true;
      window.toolGroupOpen?.(el);
      //: A label whose row lays its parts out itself (`display: contents`: a switch or a button beside its words) has no box
      //: of its own, and a search that picked it went nowhere: the row is what is shown and ringed.
      const shown = el.getClientRects().length ? el : el.closest(".setting-row");
      if (!shown?.getClientRects().length) return;
      const panel = el.closest(".appearance-panel-body");
      //: The panel scrolls inside the window, so "in the window" is not "in view" there.
      if (panel) panel.scrollTop += shown.getBoundingClientRect().top - panel.getBoundingClientRect().top - 12;
      flashRevealed(shown);
      //: The row's control, not its words (OPEN, a11y: "Accent colour" landed on its
      //: DIV): a `.setting-label` stands beside its control inside `.setting-row`, and
      //: a control can be a button group (the swatches), whose chosen button is the
      //: one to land on. A head (h3, h4, legend) names a group and keeps the focus.
      const FIELD = "input:not([type=hidden]), select, textarea";
      const pick = (root) => root?.querySelector?.(FIELD) ||
        root?.querySelector?.('[aria-checked="true"], [aria-pressed="true"], button:not([disabled])');
      const control = el.matches("label") ? el.control || el.querySelector(FIELD)
        : el.querySelector?.(FIELD) || (el.matches(".setting-label") ? pick(el.closest(".setting-row")) || pick(el.nextElementSibling) : null);
      if (control && control.getClientRects().length) {
        (typeof focusSelect === "function" && control.tagName === "SELECT" ? focusSelect : (c) => c.focus({ preventScroll: true }))(control);
      } else {
        shown.tabIndex = -1;
        shown.focus({ preventScroll: true });
      }
    });
  }

  //: Draw the results under the search field. Returns how many there were.
  function settingResultItem(row) {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "settings-result";
    const name = document.createElement("span");
    name.className = "settings-result-name";
    name.textContent = row.text;
    const where = document.createElement("span");
    where.className = "settings-result-where";
    where.textContent = row.where && row.where !== row.text ? `${row.sectionLabel} · ${row.where}` : row.sectionLabel;
    button.append(name, where);
    button.addEventListener("click", () => openSettingRow(row));
    item.appendChild(button);
    return item;
  }

  //: The settings the typed words match, one line each with its section and group: made at
  //: the first search, so no boot parses it.
  function settingResultsList() {
    const made = $("settings-results");
    if (made) return made;
    const list = document.createElement("ul");
    list.id = "settings-results";
    list.className = "settings-results hidden";
    list.setAttribute("aria-label", "Matching settings");
    list.addEventListener("keydown", (event) => settingResultsKey(event) && event.preventDefault());
    $("settings-search-count").after(list);
    return list;
  }

  function renderSettingResults(query) {
    const list = settingResultsList();
    list.replaceChildren();
    const found = query.trim().length >= 2 ? findSettings(query) : [];
    //: filterSettings opens the first one's pane from this list rather than searching again.
    renderSettingResults.found = found;
    renderSettingResults.total = found.length && findSettings.total;
    for (const row of found) list.appendChild(settingResultItem(row));
    list.classList.toggle("hidden", !found.length);
    settingNearAdd(query, found);
    return found.length;
  }

  //: How many match, not how many are listed: the list stops at eight, and its count read as the total.
  renderSettingResults.words = (found) =>
    renderSettingResults.total > found ? `First ${found} of ${renderSettingResults.total} matches` : nounCount(found, "match", "matches");

  //: **Close in meaning** (Brief 94): with an embedding model on, up to three settings
  //: nearest the words by meaning that the words did not reach, under their own head,
  //: once the server has answered and only if the box still says the same.
  function settingNearAdd(query, found) {
    if (query.trim().length < 3) return;
    const rows = settingRows().filter((row) => !row.keys);
    meaningNear(query, rows.map((row) => `${row.text} (${row.sectionLabel})`)).then((picked) => {
      const list = $("settings-results");
      if (!list || $("settings-search")?.value !== query) return;
      const listed = new Set(found.map((row) => `${row.section}|${row.text}`));
      const more = picked.map((i) => rows[i]).filter((row) => row && !listed.has(`${row.section}|${row.text}`)).slice(0, 3);
      if (!more.length) return;
      const head = document.createElement("li");
      head.className = "settings-result-head muted text-sm";
      head.setAttribute("role", "presentation");
      head.textContent = "Close in meaning";
      list.appendChild(head);
      for (const row of more) list.appendChild(settingResultItem(row));
      list.classList.remove("hidden");
    });
  }

  //: Arrow keys inside the results, and from the search field into them.
  function settingResultsKey(event) {
    const buttons = [...document.querySelectorAll("#settings-results .settings-result")];
    if (!buttons.length) return false;
    const at = buttons.indexOf(document.activeElement);
    if (event.key === "ArrowDown") {
      buttons[Math.min(buttons.length - 1, at + 1)].focus();
      return true;
    }
    if (event.key === "ArrowUp") {
      if (at <= 0) $("settings-search")?.focus();
      else buttons[at - 1].focus();
      return true;
    }
    return false;
  }

  // --- a section opens ----------------------------------------------------------------
  //
  // A pane's groups are listed once, in its own tab row (`paneTabsStrip`, settings-controls-panes.js).
  // The sidebar and the phone's section picker list pages only: they used to repeat the groups,
  // so one page named its sections three times.

  //: Called when a section opens: what the last one held is dropped, and this one's rows are watched.
  function settingsSectionOpened(name) {
    //: Leaving Help drops its 1,770 topic nodes; the next Help view or search draws them again (L676). Not while
    //: a search is typed: its results point at those rows.
    //: `getElementById`, not `$`: an unbuilt Help has no topics to drop, and `$` built the pane at every first open (L675).
    const help = document.getElementById("help-topics");
    if (name !== "help" && helpTopicsLoad && help && !$("settings-search").value) {
      helpTopicsLoad = null;
      helpTopicsFull = false;
      //: Empty, or still emptying (`data-dropping`), is the "not drawn" mark; renderHelpTopics fills it. Not a
      //: hand-set aria-busy (test_spinner_recipe): the static one is only for the first load.
      helpTopicsDrop(help);
    }
    //: Each row's changed marker and reset (WORLD_CLASS_PLAN 25f), a file of its own.
    //: After the controls' bundle: its reset asks with a dialog that lives there.
    ensureModule("settingsControls").then(() => lazyScript("/js/settings-rows.js")).then((ok) => ok && settingRowsWatch(name));
  }

  // --- the help topics (INBOX 448 (1)) ----------------------------------------------
  // Settings, Help lists every entry the Guide reads (`GET /help/topics`, from `help_chat.HELP_TOPICS`), grouped. Each group is
  // a head and a `.help-accordion`; a topic is a `details` whose summary carries its keywords in `data-keys` and its text in
  // `data-find`, so the search finds "percentage" as a row. Fetched once per page load; a failed fetch is tried again.
  //: The slim listing (no text or picture, 129 KB) serves the Settings search; Help asks for the whole, 454 KB (L-general-514).
  let helpTopicsLoad = null, helpTopicsFull = false, helpTopicsAsk = 0;
  //: The server writes these with the names the person reads (names.js).
  document.addEventListener("names-changed", () => { helpTopicsLoad = null; });

  //: Leaving Help empties its topics in one `replaceChildren`, in a timer after the next pane's first frame,
  //: so the drop never shares that frame's task: 1,722 hidden nodes are 8 to 22 ms at 4x CPU.
  //: A visit back before the timer (`helpTopicsLoad` set again) keeps the rows.
  function helpTopicsDrop(box) {
    box.dataset.dropping = "1";
    afterFrames(() => setTimeout(() => {
      if (helpTopicsLoad) return;
      box.replaceChildren();
      delete box.dataset.dropping;
    }), 1);
  }

  function helpTopicLink(link) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "linklike";
    if (link.tab) button.dataset.gotoTab = link.tab;
    if (link.section) button.dataset.gotoSection = link.section;
    if (link.target) button.dataset.gotoTarget = link.target;
    button.textContent = `Open ${link.label}`;
    //: The manual's own topic opens the manual itself, not Settings, Help (owner, 2026-10-19).
    if (link.manual) button.addEventListener("click", () => lazyScript("/js/manual.js").then((ok) => ok && openManual()));
    return button;
  }

  // --- emphasis (INBOX 520) -----------------------------------------------------------
  //
  // The topics are the Guide's facts, so they stay plain text; the page decorates
  // its own copy: a hotkey is a `kbd`, a place (`Settings, Models`) a `strong`, a
  // control or a quoted phrase a `code` chip. Names come from the page's own nav.

  const HELP_NAMED_KEYS = String.raw`Ctrl|Alt|Shift|Enter|Esc|Tab|Space|Delete|F\d{1,2}|Up|Down|Left|Right|Home|End|PageUp|PageDown`;
  const HELP_KEYS = [
    String.raw`(?:Ctrl|Cmd|Alt|Shift|Option)(?:\/(?:Cmd|Ctrl))?(?:\+(?:${HELP_NAMED_KEYS}|[A-Za-z0-9](?![A-Za-z])|[\[\]\\/.,=-]))+`,
    String.raw`\b(?:Escape|Esc|Enter|Tab|Space|F\d{1,2}|Delete(?= (?:removes|deletes)))\b`,
    //: "Press m then r": the two letters are keys.
    String.raw`(?<=\b[Pp]ress )[a-z](?= then [a-z](?![\w']))|(?<=\b[Pp]ress [a-z] then )[a-z](?![\w']| letter)`,
  ].join("|");
  const HELP_PLACE = String.raw`[A-Z][A-Za-z]*(?: (?:and|&) [A-Z][A-Za-z]*)?(?![A-Za-z]| [a-z])`;
  let helpEmphasisKey = "";
  let helpEmphasisRx = null;
  let helpNameLists = null;

  function helpAlternation(names) {
    const list = names.map(escapeForFind).sort((a, b) => b.length - a.length);
    return list.length ? list.join("|") : "(?!)";
  }

  //: `text` as [tag, piece] pairs: tag is "kbd", "strong", "code" or "" (plain).
  function helpEmphasis(text, places, tabs) {
    const key = `${places.join("|")}#${tabs.join("|")}`;
    if (key !== helpEmphasisKey) {
      helpEmphasisKey = key;
      const place = `Settings(?:, then|,| ->| →) (?:${helpAlternation(places)})(?![A-Za-z])|Settings(?: ->| →) [A-Z][a-z]+`;
      const tab = `(?:${helpAlternation(tabs)})(?: tab(?:, ${HELP_PLACE})?|, ${HELP_PLACE})`;
      const control = String.raw`(?<=\b[Pp]ress )([A-Z][A-Za-z]*(?: [a-z]+){0,2})(?=[:,.;)]| to\b| and\b| or\b)`;
      helpEmphasisRx = new RegExp(`(${HELP_KEYS})|(${place}|${tab})|${control}|"([^"\\n]{2,60})"`, "g");
    }
    const out = [];
    let at = 0;
    for (const m of text.matchAll(helpEmphasisRx)) {
      if (m.index > at) out.push(["", text.slice(at, m.index)]);
      out.push([m[1] ? "kbd" : m[2] ? "strong" : "code", m[1] || m[2] || m[3] || m[4]]);
      at = m.index + m[0].length;
    }
    if (at < text.length || !out.length) out.push(["", text.slice(at)]);
    return out;
  }

  //: The text in `parent`: emphasis as elements, the typed words marked inside.
  function helpFill(parent, text, rx) {
    helpNameLists ||= [
      [...document.querySelectorAll("#settings-nav button[data-section]")].map((b) => b.textContent.trim()),
      [...document.querySelectorAll("#tab-bar [data-tab] .tab-label")].map((b) => b.textContent.trim()),
    ];
    for (const [tag, piece] of helpEmphasis(text, ...helpNameLists)) {
      const host = tag ? document.createElement(tag) : parent;
      helpMarks(host, piece, rx);
      if (tag) parent.append(host);
    }
  }

  //: Text into `parent`, the typed words wrapped in `<mark>` (DOM nodes only).
  function helpMarks(parent, text, rx) {
    let at = 0;
    for (const m of rx ? text.matchAll(rx) : []) {
      parent.append(text.slice(at, m.index));
      const mark = document.createElement("mark");
      mark.className = "help-hit";
      mark.textContent = m[0];
      parent.append(mark);
      at = m.index + m[0].length;
    }
    parent.append(text.slice(at));
  }

  //: Draw (or redraw, with the words marked) a topic's title, lead, text and place.
  function helpTopicPaint(details, rx) {
    details._painted = true;
    const topic = details._topic;
    const [summary, lead, body, where] = details.children;
    summary.replaceChildren();
    helpMarks(summary, topic.title, rx);
    lead.replaceChildren();
    helpMarks(lead, topic.lead, rx);
    body.replaceChildren(...helpPage(topic.body, (el, words) => helpFill(el, words, rx)));
    //: Drawn with the text, so a closed topic fetches nothing (`help_images.py`, L-world-class-785).
    if (topic.image && !details.querySelector(".help-picture")) {
      const { src, alt, width, height } = topic.image;
      details.append(Object.assign(document.createElement("img"), { className: "help-picture", src, alt, width, height, loading: "lazy", decoding: "async" }));
    }
    const path = where?.firstChild;
    if (topic.path && path) {
      path.replaceChildren("Where: ");
      helpFill(path, topic.path, rx);
    }
  }

  function helpTopicRow(topic) {
    const details = document.createElement("details");
    details.dataset.topic = topic.id;
    details._topic = topic;
    const summary = document.createElement("summary");
    summary.dataset.keys = topic.find.toLowerCase();
    summary.dataset.find = `${topic.lead} ${topic.body || ""}`.toLowerCase();
    details._help = [topic.title, topic.lead, topic.find, topic.body || "", topic.path].join(" ").toLowerCase();
    details._named = `${topic.title} ${topic.find}`.toLowerCase();
    //: The topic's one line (INBOX 1612), first under its title.
    const lead = document.createElement("p");
    lead.className = "help-topic-lead";
    const page = Object.assign(document.createElement("div"), { className: "help-topic-page" });
    details.append(summary, lead, page);
    //: A link to Help from inside Help goes nowhere.
    const link = topic.id === "manual" ? { manual: true, label: "the manual" } : topic.link && topic.link.section !== "help" ? topic.link : null;
    if (topic.path || link) {
      const where = document.createElement("p");
      where.className = "help-topic-links muted";
      where.appendChild(document.createElement("span"));
      if (topic.path && link) where.append(" · ");
      if (link) where.appendChild(helpTopicLink(link));
      details.appendChild(where);
    }
    //: Title and lead only: the text, its emphasis and its place are drawn when the topic is opened or matched
    //: (perf audit 1108 P4: drawing all of them was +2,574 nodes on the first key typed in Settings).
    summary.textContent = topic.title;
    lead.textContent = topic.lead;
    return details;
  }

  // --- search (INBOX 520) -------------------------------------------------------------

  //: The typed words that name something (meaning.js: "how do I" and "my"
  //: name nothing); a topic must hold every one.
  function helpQueryTerms(query) {
    return meaningNamed(query);
  }

  //: How a topic holds the query: above 1 by its name and keywords (`named`), the words
  //: or the things they name (meaning.js: "trash" is "Undo and the bin"), more the
  //: nearer the words typed; 1 by its body's words only; 0 not at all.
  function helpMatches(terms, text, things = null, named = text) {
    const whole = terms.every((term) => named.includes(term));
    if (whole || (things && meaningHolds(things, named))) return 2 + (whole ? 1 : 0) + (things ? meaningCloseness(things, named) : 0);
    return terms.every((term) => text.includes(term)) ? 1 : 0;
  }

  //: A topic held by name must come within this share of the nearest one (the
  //: Guide's runner-up rule, help_chat.py `_RUNNER_UP_SHARE`): "trash" is the
  //: bin's topic, not every topic whose keywords say "remove".
  const HELP_RUNNER_UP = 0.85;

  let helpOpenBefore = null;

  //: Hide what does not match, open what does with the words marked, hide a
  //: group head whose topics are all gone, and say so when nothing is left.
  //: Clearing puts every fold back as it was.
  function helpApplySearch(query) {
    const box = $("help-topics");
    if (!box) return;
    const terms = helpQueryTerms(query);
    const searching = terms.length > 0;
    const things = searching ? meaningAlts(query) : null;
    const escaped = terms.map(escapeForFind).sort((a, b) => b.length - a.length);
    const rx = searching ? new RegExp(escaped.join("|"), "gi") : null;
    if (searching && !helpOpenBefore) helpOpenBefore = new Map([...box.querySelectorAll("details")].map((d) => [d, d.open]));
    let shown = 0;
    let total = 0;
    //: Topics that hold the query by name, when any do; the bodies only when
    //: none does: a body names half the app, so "the little guy in the
    //: corner" listed a dozen topics ahead of the companion's own.
    const lists = [...box.querySelectorAll(".help-accordion")];
    const tiers = new Map();
    for (const list of lists) for (const details of list.children) tiers.set(details, helpMatches(terms, details._help, things, details._named));
    const best = Math.max(0, ...tiers.values());
    const floor = best >= 2 ? Math.max(2, best * HELP_RUNNER_UP) : 1;
    for (const list of lists) {
      let any = false;
      //: The best match first within its group while searching, and the
      //: written order back once the box is cleared (OPEN 1109: a topic held by
      //: its name sat below weaker ones, help top-3 38/60 against Settings' 58/60).
      const order = [...list.children];
      order.forEach((details, at) => { if (details._helpAt === undefined) details._helpAt = at; });
      order.sort((a, b) => (searching ? tiers.get(b) - tiers.get(a) : 0) || a._helpAt - b._helpAt);
      if (order.some((details, at) => details !== list.children[at])) list.append(...order);
      for (const details of list.children) {
        total += 1;
        const hit = !searching || tiers.get(details) >= floor;
        details.classList.toggle("hidden", !hit);
        if (!hit) continue;
        any = true;
        shown += 1;
        details.open = searching || (helpOpenBefore?.get(details) ?? details.open);
        if (searching || details._painted) helpTopicPaint(details, rx);
      }
      const fold = list.parentElement;
      fold.classList.toggle("hidden", !any);
      fold.open = searching ? any : (helpOpenBefore?.get(fold) ?? fold.open);
    }
    //: The tours and the Atlas row are sections of the page too.
    let others = 0;
    for (const group of document.querySelectorAll("#settings-help > .settings-group")) {
      const hit = helpMatches(terms, group.textContent.toLowerCase(), things) > 0;
      group.classList.toggle("hidden", !hit);
      if (hit) others += 1;
    }
    if (!searching) helpOpenBefore = null;
    $("help-empty")?.classList.toggle("hidden", !searching || shown + others > 0);
    const status = $("help-search-status");
    if (status) {
      status.textContent = searching ? `${shown} of ${nounCount(total, "topic")}` : "";
      status.classList.toggle("hidden", !searching);
    }
  }

  function helpSearchBind() {
    const input = $("help-search");
    if (!input || input._bound) return;
    input._bound = true;
    //: The manual (manual.js, lazy): the same topics as one page.
    $("help-open-manual")?.addEventListener("click", () => lazyScript("/js/manual.js").then((ok) => ok && openManual()));
    input.addEventListener("input", () => helpApplySearch(input.value));
    input.addEventListener("keydown", (e) => {
      //: Escape clears the query before it closes the window.
      if (e.key !== "Escape" || !input.value) return;
      e.stopPropagation();
      e.preventDefault();
      input.value = "";
      helpApplySearch("");
    });
  }

  function renderHelpTopics(full = false) {
    helpSearchBind();
    const box = $("help-topics");
    if (!box || (helpTopicsLoad && (helpTopicsFull || !full))) return helpTopicsLoad;
    const ask = ++helpTopicsAsk;
    helpTopicsLoad = apiJson(full ? "/help/topics" : "/help/topics?slim=1")
      .then((data) => {
        if (ask !== helpTopicsAsk) return;
        helpTopicsFull = full;
        const parts = [];
        for (const group of data.groups || []) {
          const head = document.createElement("h3");
          head.textContent = group.title;
          const list = document.createElement("div");
          list.className = "help-accordion";
          list.dataset.helpGroup = group.title;
          for (const topic of group.topics) list.appendChild(helpTopicRow(topic));
          parts.push(helpGroupFold(head, list, group.title));
        }
        box.replaceChildren(...parts);
        box.removeAttribute("aria-busy");
        delete box.dataset.dropping;
        //: One capture listener for the hundred folds: `toggle` does not bubble.
        box.addEventListener("toggle", (event) => {
          const topic = event.target;
          if (topic._topic && topic.open && !topic._painted) helpTopicPaint(topic, null);
        }, true);
        if ($("help-search")?.value) helpApplySearch($("help-search").value);
      })
      .catch(() => {
        if (ask !== helpTopicsAsk) return;
        helpTopicsLoad = null;
        const line = document.createElement("p");
        line.className = "muted";
        line.textContent = "The help topics did not load. Ask Atlas below, or reopen Settings to try again.";
        box.replaceChildren(line);
        box.removeAttribute("aria-busy");
      });
    return helpTopicsLoad;
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  //: One property of the scan object, not a global of its own (the global-name cap).
  settingRowsScan.warmSoon = settingRowsWarmSoon;
  Object.assign(window, { settingRowsDrop: (el) => settingRowsScan.panes.delete(el), findSettings, openSettingRow,
    settingRowsReadAway: settingRowsScan.readAway,
    renderHelpTopics, renderSettingResults, settingQueryAlts, settingResultsKey, settingRowIsTopic,
    settingRowPeek, settingRowText, settingRowsScan, settingsSectionOpened });
})();
