// app-palette.js: the Ctrl/Cmd-K palette's window, that is opening and closing
// it, matching what is typed against the app's commands and places (its
// content is Find anything's, INBOX 666, but the top three notes whose title
// matches are offered under the commands, `paletteNoteHits`), drawing the rows and the
// preview, and its keyboard. Moved out of
// settings-panes.js on 2026-10-05 (the boot-script gzip budget, ratchet in
// tests/test_static_compression.py): it opens only by a person's chord or a
// click on "Commands", so none of it is needed to draw the first screen.
// Loaded on first use by `LAZY_MODULES.appPalette` (lazy-entries.js), whose stand-in
// for `openPalette` fetches this file and then calls the real one.
//
// **What stayed at boot, and why.** `paletteCommands` (the registry of rows)
// and `catalogueRun` are read synchronously by other surfaces that are not the palette: Quick access
// on the dashboard, Find anything's action rows, and the Tools and features
// dialog. A stand-in returns a promise, so those could not be lazy without
// making their callers asynchronous; `paletteKeys` and `paletteAbouts`
// are in app-features.js, which every one of them loads first. `closePalette` and `renderPalette` are
// called from boot code only behind a "the palette is open" check, and only
// `openPalette` opens it, so the file is always in by then.
//
// The palette's three listeners (the input, its keys, the backdrop) were
// top-level wiring in settings-wiring.js; they are the last lines here, and
// run when the file loads, which is before `openPalette` shows the overlay.

(() => {
  //: The note, category and tag rows live in palette-notes.js, which the
  //: appPalette bundle loads first (the file size ratchet, L624).
  const kit = window.PaletteKit;
  const { chatPaletteRows, notesPaletteCommands, utilityPaletteRows, paletteWorked, paletteObjectRows, PALETTE_OPEN } = kit;
  let paletteIndex = 0;

  //: **The notes that match what is typed** (audit 1018, item 10): typing a
  //: note's name found only "Search everything for". The top three from the
  //: search route, fetched after a short pause, kept with the words they answer
  //: so a stale answer is never drawn under other words. Commands stay first.
  const paletteNoteHits = kit.noteHits = { query: "", hits: [], timer: null, run: 0 };
  //: Asked for more than shown: the route also returns neighbours by meaning,
  //: and only the lexical matches are kept (every typed word in title or snippet).
  const PALETTE_NOTE_ASK = 15;

  function paletteAskNotes(query) {
    const typed = query.trim();
    const state = paletteNoteHits;
    clearTimeout(state.timer);
    if (typed.length < 2 || typed.startsWith(">") || typed.startsWith("#")) {
      if (state.hits.length) Object.assign(state, { query: "", hits: [] });
      return;
    }
    if (state.query === typed) return;
    const run = ++state.run;
    state.timer = setTimeout(async () => {
      const body = await apiJson(`/search?q=${encodeURIComponent(clipFor("search", typed))}&limit=${PALETTE_NOTE_ASK}`, { silent: true }).catch(() => null);
      if (run !== state.run || !body) return;
      const words = typed.toLowerCase().split(/\s+/).filter(Boolean);
      const hits = (body.hits || []).filter((hit) => {
        const text = `${hit.title || ""} ${hit.snippet || ""} ${hit.type || ""}`.toLowerCase();
        return Boolean(PALETTE_OPEN[hit.kind]) && words.every((w) => text.includes(w));
      });
      if ($("palette-overlay").classList.contains("hidden") || $("palette-input").value.trim() !== typed) return;
      state.query = typed;
      state.hits = hits;
      if (hits.length) renderPalette($("palette-input").value);
    }, 150);
  }

  //: What the palette was opened over (Brief 89, utilities rows 3 and 4): the
  //: field that had the focus and the text selected in it, caught before the
  //: palette's own box takes the focus, so Count words and Insert template act
  //: on the editor the person was in.
  const paletteCaught = { target: null, selection: "", start: null, end: null, range: null, live: false };

  //: The usage ledger's counts (core/usage.py, WORLD_CLASS_PLAN H9): with
  //: nothing typed, the commands this person runs most come first.
  const paletteUsage = new Map();

  //: A command's name in the ledger (`usageFeatureName`, navigation.js).
  function paletteFeature(match) {
    return usageFeatureName(match.label);
  }

  //: **Recent commands** (L-ui-modernisation-285): the last few names run, newest
  //: first, kept per browser like the learned order. With nothing typed they
  //: sit in their own group above the rest.
  const PALETTE_RECENT_MAX = 4;
  function paletteRecentPush(name) {
    const kept = prefs.json("palette-recent", []).filter((n) => n !== name);
    prefs.setJSON("palette-recent", [name, ...kept].slice(0, PALETTE_RECENT_MAX));
  }

  //: The recent rows copied out of `base` (a run row may sit in no other
  //: group), and the rest. A name no longer in the list is skipped.
  function paletteRecentRows(base) {
    const names = prefs.json("palette-recent", []);
    const rows = [];
    for (const name of names) {
      const row = base.find((c) => !c.handoff && paletteFeature(c) === name);
      if (row) rows.push({ ...row, group: "Recent" });
    }
    return rows;
  }

  //: Every run goes through here, so a command run by click and by Enter is
  //: counted once either way. The handoff row ("Search everything for") is a
  //: way into another surface, not a feature, and is not counted.
  function paletteRun(match) {
    const typed = $("palette-input").value.trim().toLowerCase();
    closePalette();
    if (!match.handoff) {
      const name = paletteFeature(match);
      if (name) {
        usageCount(name);
        paletteRecentPush(name);
      }
      if (name && typed) palettePick(typed, name);
    }
    //: The caught box is live for the row's own synchronous start only (`paletteCaughtNow`, app-features.js): a row run from the shortcuts dialog or the Guide, long after, finds none (INBOX 1530 g).
    paletteCaught.live = true;
    try {
      match.run();
    } finally {
      paletteCaught.live = false;
    }
    paletteSettleFocus();
  }

  //: **Focus follows what a command opened** (L-ui-modernisation-338): `closePalette` hands focus back to the
  //: opener, and a command that navigates (Recordings, Dictate, Count words, Translate) left it there, on a tab
  //: button of the page it had just left. Once the run has settled, a focus still on the opener, the tab bar or
  //: the body moves into the topmost open dialog or popup, else the shown page's first control.
  //: Looked at again while a board or document arrives, until a key or a press; a hidden first control takes no focus.
  function paletteSettleFocus() {
    const own = new AbortController();
    for (const kind of ["keydown", "pointerdown"]) document.addEventListener(kind, () => own.abort(), { capture: true, signal: own.signal });
    const settle = (waits) => setTimeout(() => {
      if (own.signal.aborted) return;
      const lost = document.activeElement === document.body || document.activeElement?.closest("#tab-bar");
      const drawn = (el) => el.getClientRects().length && !el.closest("#palette-overlay");
      const open = [...document.querySelectorAll("dialog[open], [role=dialog]:not(.hidden), #space-menu:not(.hidden), .help-popover:not(.hidden)")].filter(drawn);
      const page = lost && (open.pop() || [...document.querySelectorAll("main [role=tabpanel]:not(.hidden)")].find(drawn));
      if (page) [...page.querySelectorAll("button:not([disabled]), input:not([type=hidden]), select, textarea, a[href]")].find(drawn)?.focus({ preventScroll: true });
      if (waits.length) settle(waits); else own.abort();
    }, waits.shift());
    settle([350, 650, 1000]);
  }

  async function openPalette(opts) {
    //: The chord a second time closes it. Once this file loads it replaces the early wrapper in
    //: settings-wiring.js, so the toggle lives here too; `paletteEarly` set means this is the first open.
    if (opts?.toggle && !window.paletteEarly && !$("palette-overlay").classList.contains("hidden")) return closePalette();
    //: Opened early by settings-wiring.js's wrapper while this file loaded: what was typed
    //: meanwhile stays, and an Enter pressed meanwhile runs the first row.
    const early = window.paletteEarly;
    window.paletteEarly = null;
    if (early?.cancelled) return;
    //: "days until 25 Dec" is a different answer tomorrow: each opening asks again.
    paletteWorked.clear();
    if (early) $("palette-input").removeEventListener("keydown", early.onKey);
    overlayReturnFocus = early ? early.returnFocus : document.activeElement;
    //: A text box keeps its own caret through a blur; a rich editor's lives in
    //: the document's selection, which the palette's box is about to take.
    const held = window.getSelection();
    Object.assign(paletteCaught, {
      target: overlayReturnFocus,
      selection: early ? early.selection : String(held || ""),
      start: overlayReturnFocus?.selectionStart ?? null,
      end: overlayReturnFocus?.selectionEnd ?? null,
      range: early ? early.range : held?.rangeCount ? held.getRangeAt(0).cloneRange() : null,
    });
    const typed = early ? $("palette-input").value : "";
    paletteGen.memo.q = "";
    paletteGen.features = null;
    //: The Settings index is read once for this open (`settingRows`, settings-find.js).
    $("palette-overlay").dataset.opened = String(performance.now());
    $("palette-overlay").classList.remove("hidden");
    $("palette-input").value = typed;
    paletteIndex = 0;
    //: The box takes focus before the catalogue is built (108 rows at rest):
    //: typing starts at once (the list is drawn right after, in the same turn).
    $("palette-input").focus();
    const first = early?.enter && paletteMatches(typed)[0];
    if (first) return paletteEnter(first);
    //: The rest-state list kept from the last close is reused when the same rows would be drawn (L-general-521: a
    //: rebuilt window was +599 nodes, 270 ms of a 4x open); a typed query, or any row that moved, draws afresh.
    const kept = paletteView.query === "" && !typed && paletteView.rows.length && paletteView.rows.length <= PALETTE_WINDOW + PALETTE_WINDOW / 2 && paletteMatches("");
    if (kept && kept.length === paletteView.matches.length && kept.every((row, i) => row.label === paletteView.matches[i].label && row.group === paletteView.matches[i].group)) {
      //: The fresh rows' actions replace the kept ones (a closure made at the last open may hold old state).
      paletteView.matches = kept;
      $("palette-list").scrollTop = 0;
      paletteLight();
    } else renderPalette($("palette-input").value);
    //: Words typed while this file loaded had no input listener to ask for
    //: their notes (E2E shell, 2026-10-27: only "Search everything for" showed).
    paletteAskNotes($("palette-input").value);
    quickAddAttach($("palette-input"), "palette", { after: $("palette-input").closest(".palette-head") });
    //: The Settings index (its lazy bundle) is fetched in an idle slot after the open, not by the first key (L-ui-modernisation-384:
    //: the first key was 100 to 140 ms at 4x, the bundle's load and a second full draw when it landed).
    if (!paletteGen.settingsAsked) setTimeout(() => (window.requestIdleCallback ? requestIdleCallback(() => paletteSettingRows("")) : paletteSettingRows("")), 300);

    apiJson("/usage/summary", { method: "POST", body: JSON.stringify({ known: [] }), silent: true })
      .then((res) => {
        paletteUsage.clear();
        paletteGen.memo.q = "";
        for (const f of res.features || []) paletteUsage.set(f.name, f.count);
        if ($("palette-input").value || $("palette-overlay").classList.contains("hidden")) return;
        //: Redrawn only when the counts moved a row: an unchanged order redrew all 24 rows (66 ms at 4x CPU, L-ui-modernisation-384).
        const next = paletteMatches("");
        const shown = paletteView.query === "" ? paletteView.matches : [];
        if (next.length !== shown.length || next.some((row, i) => row.label !== shown[i].label)) renderPalette("", next);
      })
      .catch(() => {});
  }

  function closePalette() {
    $("palette-overlay").classList.add("hidden");
    //: A typed list is emptied on close (laying out 108 old rows inside the opening keystroke was about 40 ms).
    //: Emptied unless it is the rest list (no query): that one is reused by the next open.
    if (paletteView.query !== "") {
      $("palette-list").replaceChildren();
      Object.assign(paletteView, { query: null, matches: [], rows: [], lastGroup: null });
    }
    clearTimeout(paletteNoteHits.timer);
    Object.assign(paletteNoteHits, { query: "", hits: [], run: paletteNoteHits.run + 1 });
    focusBackTo(overlayReturnFocus, "#tab-bar [aria-selected='true']");
    overlayReturnFocus = null;
  }

  //: Read a field that is *supposed* to be a string, without letting one bad
  //: record throw the whole palette away (a command's label and keywords are the
  //: fields read now, and a row built from a name the person typed, a category,
  //: may not be a string).
  function paletteText(value) {
    return typeof value === "string" ? value.toLowerCase() : "";
  }

  //: **The editor's palette** (DOCUMENTS_PLAN 23, I3): a query that starts
  //: with ">" is VS Code's Ctrl+Shift+P, which the code editor opens this
  //: palette on (`docIdeOpenPalette`): the open document's commands only,
  //: matched as VS Code matches, the letters in order with gaps allowed,
  //: runs and word starts first.
  function paletteFuzzyScore(label, needle) {
    if (!needle) return 0;
    const hay = label.toLowerCase();
    let at = -1;
    let score = 0;
    let last = -2;
    for (const ch of needle) {
      if (ch === " ") continue;
      at = hay.indexOf(ch, at + 1);
      if (at < 0) return -1;
      score += at === last + 1 ? 3 : 1;
      if (at === 0 || /[\s:(,-]/.test(hay[at - 1])) score += 2;
      last = at;
    }
    //: A typed word found whole counts for more than the same letters
    //: scattered: "run tests" means the row that says "tests".
    for (const word of needle.split(/\s+/)) if (word && hay.includes(word)) score += word.length * 2;
    return score;
  }

  function paletteEditorMatches(needle) {
    const rows = paletteCommands().filter((c) => c.group === "This document");
    if (!needle) return rows;
    return rows
      .map((c, order) => ({ c, order, score: paletteFuzzyScore(String(c.label).replace(/^ph:[\w-]+\s*/, ""), needle) }))
      .filter((r) => r.score >= 0)
      .sort((a, b) => b.score - a.score || a.order - b.order)
      .map((r) => r.c);
  }

  //: A line that opens like a question ("how do I", "where is", "can I") is one
  //: without its mark (audit 1028 S43: help is a typed question away).
  const PALETTE_ASKS = /^(?:how (?:do|does|can|to|should)|where (?:is|are|do|can)|what (?:is|are|does)|why (?:is|does|do)|can i|is there a way)\b/i;

  function paletteMatches(query) {
    const lowered = query.trim().toLowerCase();
    if (lowered.startsWith(">")) {
      const needle = lowered.slice(1).trim();
      //: A bare ">" outside an editor lists the app's commands rather than an empty "0 results".
      const rows = paletteEditorMatches(needle);
      if (!rows.length && !needle) return paletteBase("");
      //: Nothing in the editor's list is called that: a row carries the words to Find anything, notes only (audit 1028 S62).
      if (rows.length || !needle) return rows;
      const typed = query.trim().slice(1).trim();
      return [{ group: "Search", label: `ph:magnifying-glass Search notes for “${typed}”`, about: "No editor command matches. Find anything searches your notes.", handoff: true, run: () => openFinder(typed, { kind: "note" }) }];
    }
    //: **The app's own commands get a group name too, now that something can
    //: sit above them.** They had none because they were always first and a
    //: header over the top of a list says nothing; with the editor's group
    //: ahead of them, an unlabelled run reads as more of "This document", which
    //: is the one thing it is not. `group` is only set where the row has not
    //: already claimed one, so the editor's stays its own.
    //: The notes rows (`notesPaletteCommands`, below, INBOX 432): a
    //: category to go to, a #tag to show, Move for the note in hand.
    const base = paletteBase(lowered);
    if (!lowered) {
      //: Most used first, within each group, so a group's heading still
      //: comes once; ties keep the registry's own order (a stable sort).
      const used = (c) => paletteUsage.get(paletteFeature(c)) || 0;
      const recent = paletteRecentRows(base);
      const seen = new Set(recent.map((c) => paletteFeature(c)));
      //: Places before tools, and not the tab you are already on (L-ui-modernisation-496): Go to Dashboard is no
      //: answer on the Dashboard, and Copy diagnostics is not what a first press looks for.
      const here = prefs.get("activeTab", "") || "";
      const rest = base.filter((c) => !seen.has(paletteFeature(c)) && !(c.tab && c.tab === here && /^go to /.test(paletteName(c))));
      const groups = [...new Set(rest.map((c) => c.group))];
      const place = (c) => (c.tab ? 1 : 0);
      return [...recent, ...groups.flatMap((g) => rest.filter((c) => c.group === g).sort((a, b) => place(b) - place(a) || used(b) - used(a)))];
    }
    //: Typed text reaches the generated rows too (Brief 90): every feature,
    //: every act and every setting, ranked by `paletteRanked`. At rest the
    //: list stays the hand-written one, which is the app's own short list.
    //: The ranking is kept for the same words for a moment: the notes arriving
    //: 150 ms after a key redrew the palette and ranked all ~700 rows again (W25 D6).
    const memo = paletteGen.memo.q === lowered && performance.now() - paletteGen.memo.at < 2000 ? paletteGen.memo : null;
    const pool = memo ? memo.pool : palettePool(base, lowered);
    const commands = memo ? [...memo.commands] : paletteRanked(pool, lowered);
    if (!memo) {
      if (!commands.length) commands.push(...paletteNearestRows(pool, lowered));
      Object.assign(paletteGen.memo, { q: lowered, at: performance.now(), pool, commands: [...commands] });
    }
    commands.push(...paletteNearRows(pool, lowered, commands));

    //: **A question typed into the palette is a question** (INBOX 224). The
    //: palette is a jump list, so "how do I turn off web search?" matches
    //: nothing in it and the box goes empty, which reads as "this app has no
    //: answer". A line ending in a question mark is offered to Atlas instead,
    //: first, with everything the palette did find underneath.
    if (query.trim().endsWith("?") || PALETTE_ASKS.test(query.trim())) {
      commands.unshift({
        label: `Ask Atlas: ${query.trim()}`,
        mark: "atlas",
        run: () => askAtlasAbout(query.trim()),
      });
    }

    //: **The palette does not search what you keep** (INBOX 666). Notes,
    //: documents, files, boards, reminders and conversations are Find anything's:
    //: the palette is commands and places in the app (tabs, sub-tabs, Settings
    //: pages, actions, a category, a tag). Typed text always ends with one row
    //: that carries it to Find anything, searched at once; when no command
    //: matched it is the only row, so it is the lit one and Enter takes it.
    const typed = query.trim();
    const handoff = {
      group: "Search",
      label: `ph:magnifying-glass Search everything for \u201c${typed}\u201d`,
      //: With nothing else listed, the row says why (row 3).
      about: commands.length
        ? "Find anything searches your notes, documents, files and the app."
        : `No command or setting is called \u201c${typed}\u201d. Find anything searches what you keep.`,
      handoff: true,
      run: () => openFinder(typed),
    };
    //: The act the words describe, first (quickadd.js, CHAT_PLAN decision 50):
    //: "remind me friday 9 dentist" is a reminder, its chips under the box.
    //: Over a board, a sentence that arranges it (whiteboard-commands.js).
    const act = (typeof quickAddPaletteRow === "function" ? quickAddPaletteRow(query) : null)
      || (typeof wbPaletteActRow === "function" ? wbPaletteActRow(query) : null);
    //: A note that matches the words is the answer: the "Close in meaning"
    //: commands (guesses by the search model) would only sit above it.
    const noteRows = paletteObjectRows(typed);
    const worked = utilityPaletteRows(lowered);
    const shownCommands = paletteNoGuesses(commands, noteRows.length, act || worked.length);
    //: Three words or more is a note's opening (audit 1031 N13): its notes lead, as they do over rows that only mention
    //: it, unless they are the words of a command's own name: "back up now" is that command (L-general-3233).
    const lead = [!shownCommands.some((row) => paletteName(row).toLowerCase().includes(lowered)) && typed.split(/\s+/).length > 2, shownCommands.every((row) => row.loose),
      //: The blended design puts the notebook above the commands, unless the words begin a command's own name or are a place.
      noteRows.first === true && !shownCommands.some((row) => row.place || paletteName(row).toLowerCase().startsWith(lowered))].includes(true);
    return [...(act ? [act] : []), ...worked, ...(lead ? noteRows : []), ...shownCommands, ...(lead ? [] : noteRows), handoff];
  }

  //: A guess is dropped beside a real answer: a matching note makes "Close in
  //: meaning" noise, and words that made an act or a worked answer are not a
  //: slip for a command ("nearest is" beside "Remind you").
  function paletteNoGuesses(commands, noted, answered) {
    const guesses = new Set([noted && "Close in meaning", answered && "Nearest"]);
    return commands.filter((row) => !guesses.has(row.group));
  }

  // ---- generated rows (UI_MODERNISATION "the command palette", rows 1, 3 and 5; Brief 90) ----
  // Measured before: 11 of 18 words typed here found no command ("statistics",
  // "timer", "word count", "find anything"), while "Tools and features" listed
  // most of them by name. The palette was a second hand-written list drifting
  // from the first, so typed text now also reaches three sets written once
  // where they live (CHAT_PLAN decision 53; tests/test_palette_coverage.py).

  //: The acts and the Settings index arrive after the palette opens: the acts
  //: are the server's table, the index is in the lazy Settings bundle.
  //: `memo`: the last words ranked and what they ranked (`paletteMatches`); opening the palette, the meaning
  //: tables and the usage counts drop it, as anything that can change the order. `words`: a row's words for
  //: the nearest-word scan, split once per distinct text.
  const paletteGen = { acts: null, actsAsked: false, settings: false, settingsAsked: false, near: null, nearAsked: "", typed: { q: "", act: null, timer: 0 }, memo: { q: "", at: 0, pool: null, commands: [] }, words: new Map(), features: null };

  //: Other words for a row, by where it lands: the words people type that the
  //: row's own name does not use. A key is a reveal target, `tab:<tab>` or
  //: `settings:<pane>` (tests/test_palette_coverage.py checks each exists).
  const PALETTE_ALIASES = {
    "todays-note": "calendar daily journal diary",
    "tab:reminders": "calendar due todo to-do task tasks",
    "board-create": "whiteboard canvas",
    "board-overview": "whiteboard minimap",
    "board-find": "whiteboard",
    "map-create": "mind map mindmap whiteboard",
    "tab:graph": "network links connections",
    "shortcuts": "keys hotkeys keybindings",
    "settings:models": "llm ai ollama download",
    "settings:privacy": "online internet offline network",
    "library-bin": "recycle",
    "page-reader": "ocr scan image picture photo read text",
    "extra-row": "ocr tesseract rapidocr",
    "widget-focus": "timer pomodoro countdown stopwatch",
    "widget-pace": "statistics stats",
    "widget-mix": "pie chart categories share statistics",
    "widget-heatmap": "statistics stats",
    "widget-streak": "statistics stats",
    "doc-word-goal": "word count reading time",
    "chat-answers": "calculator calculate sum maths math percent convert conversion units currency",
    "finder": "find anything search everything",
  };

  //: Words that say nothing about which row is meant ("how do I", "the").
  const PALETTE_FILLER = new Set(["a", "an", "the", "to", "from", "my", "of", "for", "in", "on", "and", "how", "do", "i", "me", "with", "is"]);

  //: The hand-written rows: the app's commands and the notes rows
  //: (`notesPaletteCommands`, below, INBOX 432: a category to go to, a #tag to
  //: show, Move for the note in hand), each with a group.
  function paletteBase(lowered) {
    return [...paletteCommands(), ...chatPaletteRows(), ...notesPaletteCommands(lowered)].map((c) => (c.group ? c : { ...c, group: "Everywhere" }));
  }

  //: Everything typed text can reach: the hand-written rows and the three
  //: generated sets.
  function palettePool(base, lowered) {
    return [...base, ...paletteFeatureRows(base), ...paletteActRows(), ...paletteTypedActRows(lowered), ...paletteSettingRows(lowered)];
  }

  //: Where a row lands, the key `PALETTE_ALIASES` is read by.
  function paletteTarget(row) {
    if (row.reveal) return row.reveal;
    return row.tab ? `tab:${row.tab}` : "";
  }

  //: The meaning tables (meaning.js) arriving after the first keystroke.
  document.addEventListener("meaning-ready", () => {
    paletteGen.memo.q = "";
    paletteRefresh();
  });

  //: Re-draw an open palette when a generated set arrives after the first draw.
  function paletteRefresh() {
    const input = $("palette-input");
    if (!$("palette-overlay").classList.contains("hidden") && input.value.trim()) renderPalette(input.value);
  }

  //: Every feature "Tools and features" lists that no hand-written row already
  //: lands on. A shared landing ("notes-capture" is three features) keeps all
  //: of them, so "note links" still finds its row.
  function paletteFeatureRows(commands) {
    const covered = new Set(commands.map(paletteTarget).filter(Boolean));
    //: One string of every hand-written name, so "does a command already say this" is one `includes` per item, not a pass over
    //: ~120 labels (L-ui-modernisation-384: this ran at every key, a third of the 4x cost of one). A name holds no newline.
    const said = commands.map((c) => paletteText(c.label)).join("\n");
    //: The same hand-written rows as the last key: the same answer (the catalogue only changes with a reload).
    const signature = `${said}\n${[...covered].join(",")}`;
    if (paletteGen.features?.signature === signature) return paletteGen.features.rows;
    const items = featureCatalog().flatMap((group) => group.items);
    const landings = new Map();
    for (const item of items) landings.set(paletteTarget(item), (landings.get(paletteTarget(item)) || 0) + 1);
    const rows = items
      .filter((item) => {
        const target = paletteTarget(item);
        if (said.includes(paletteText(item.name))) return false;
        return !(target && covered.has(target) && landings.get(target) === 1);
      })
      .map((item) => ({ group: "Features", label: `ph:compass ${item.name}`, about: item.desc, reveal: item.reveal, tab: item.tab, run: item.run }));
    paletteGen.features = { signature, rows };
    return rows;
  }

  //: Every act Chat does from one sentence (`act_registry.palette_rows`), as a
  //: row that starts it there with its words in the box and the caret after them.
  function paletteActRows() {
    if (!paletteGen.actsAsked) {
      paletteGen.actsAsked = true;
      apiJson("/read/acts", { silent: true })
        .then((got) => { paletteGen.acts = got.rows || []; paletteRefresh(); })
        .catch(() => {});
    }
    const typed = $("palette-input").value.trim();
    return (paletteGen.acts || []).map((act) => {
      //: The verb is the row's other word, never the example's nouns: "harbor" put Delete a tag over the Harbor notes.
      const verb = String(act.example || "").split(" ")[0];
      const stem = act.stem || `${verb} `;
      //: A sentence that begins as the act does goes to Chat as typed: only the act's first words did, the rest was lost.
      const said = typed.split(/\s+/).length > 2 && [verb, stem.split(" ")[0]].some((w) => typed.toLowerCase().startsWith(`${w.toLowerCase()} `));
      return { group: "Say it in Chat", label: `ph:lightning ${act.label}`, about: act.help, keywords: `${verb} ${act.stem || ""}`, run: () => paletteStartAct(said ? typed : stem) };
    });
  }

  //: **What the typed sentence would do** (CHAT_PLAN B24: "remind me Tuesday 9am
  //: lecture" acts from the palette): the server reads it as Chat would
  //: (`GET /read/act`, no model, nothing written) and the row says the exact
  //: act. Enter sends the sentence to Chat, where the card still waits for
  //: Confirm, so the preview is never the act. Asked 250ms after the last key,
  //: for three words or more; a sentence that is not an act shows no row.
  function paletteTypedActRows(query) {
    const typed = paletteGen.typed;
    //: As typed, capitals and all: the act's words are the person's own.
    const text = ($("palette-input")?.value || query).trim();
    if (text.split(/\s+/).length < 3) {
      typed.q = "";
      typed.act = null;
      return [];
    }
    if (typed.q !== text) {
      typed.q = text;
      typed.act = null;
      clearTimeout(typed.timer);
      typed.timer = setTimeout(() => {
        apiJson(`/read/act?q=${encodeURIComponent(text.slice(0, 2000))}&tz_offset_minutes=${-new Date().getTimezoneOffset()}`, { silent: true })
          .then((got) => {
            if (typed.q !== text) return;
            typed.act = got.act || null;
            if (typed.act) paletteRefresh();
          })
          .catch(() => {});
      }, 250);
    }
    const act = typed.q === text ? typed.act : null;
    if (!act) return [];
    return [
      {
        group: "Say it in Chat",
        label: `ph:lightning ${act.label || act.line}`,
        about: "Preview only: Enter sends it to Chat, where the card waits for your Confirm.",
        keywords: text,
        run: async () => {
          await switchTab("chat");
          sendChatMessage(text);
        },
      },
    ];
  }

  //: Chat, with the act's opening words typed and the caret after them. After
  //: the tab's own focus handling has settled (measured in toggleAgentPalette:
  //: a same-turn focus was gone by the next frame).
  async function paletteStartAct(words) {
    await switchTab("chat");
    setTimeout(() => {
      const box = $("chat-input");
      box.value = words;
      box.dispatchEvent(new Event("input", { bubbles: true }));
      box.focus();
      box.setSelectionRange(words.length, words.length);
    }, 80);
  }

  //: The Settings index's matches (`findSettings`, settings-find.js), four at
  //: most: a setting is found by what it does, not only by its pane's name.
  function paletteSettingRows(query) {
    if (!paletteGen.settingsAsked) {
      paletteGen.settingsAsked = true;
      ensureModule("settingsUi").then((ok) => {
        paletteGen.settings = ok;
        paletteRefresh();
        //: The first key read the Settings index cold (surface parse, ~100 ms at 4x CPU, -384): read it
        //: now, in an idle slot, so a key finds it built.
        if (ok) (window.requestIdleCallback || setTimeout)(() => findSettings("settings", 1));
      });
    }
    if (!paletteGen.settings) return [];
    //: A Guide topic (`settingRowIsTopic`: the Help pane's entries) is its own group and
    //: marked `help`: it explains a feature, so it ranks after the row that
    //: opens one (`paletteRanked`, INBOX 1449).
    return findSettings(query, 4).map((row) => ({
      group: settingRowIsTopic(row) ? "Guide" : "Settings",
      help: settingRowIsTopic(row),
      label: `ph:${settingRowIsTopic(row) ? "book-open-text" : "gear"} ${row.text}`,
      about: `In Settings, ${row.sectionLabel}${row.where ? `, under ${row.where}` : ""}.`,
      //: Its other words are its keys, find words and synonyms; its element's
      //: text is `body`, the loose match (L499: "Last backup" said "newest"
      //: and ranked above New note for "new").
      keywords: `${row.keys} ${row.find || ""} ${(row.synonyms || []).join(" ")}`,
      body: row.haystack,
      run: paletteLater(async () => {
        if (!row.el?.closest("#appearance-panel")) await openSettingsModal(row.section);
        openSettingRow(row);
      }),
    }));
  }

  //: The words that name something: "how do I read text from an image" is
  //: read, text, image.
  function paletteWords(lowered) {
    const words = lowered.split(/\s+/).filter(Boolean);
    const named = words.filter((w) => !PALETTE_FILLER.has(w));
    return named.length ? named : words;
  }

  //: How well a row answers the words: a word of its name starting with them
  //: (4: "timeline" is as much "Go to Timeline" as "Timeline bands") or its
  //: name holding them (3), its other words (2: keywords and aliases), its line of
  //: what it does (1). 0 is no match.
  //: `things` is the query read by meaning (meaning.js, Brief 94): "trash" is
  //: the bin's other word, "keybord" a slip of "keyboard". A row its name or
  //: other words hold that way scores as another word for it (2).
  //: A row's name as a person reads it: the label without its icon token.
  function paletteName(row) {
    return paletteText(row.label).replace(/(^|\s)ph:[\w-]+\s*/g, " ").trim();
  }

  //: Words are read from their first letter; mid-word only from four letters on: "mum" found Minimum similarity
  //: and "ai" found every line with "again" or "email".
  function paletteHolds(text, word) {
    return /^[a-z]{1,3}$/.test(word) ? new RegExp(`(^|[^\\p{L}\\p{N}])${word}`, "u").test(text) : text.includes(word);
  }

  function paletteScore(row, phrase, words, things = null) {
    const label = paletteName(row);
    //: 5: the place these words name in full, one or many ("reminder" is Go to
    //: Reminders), before every act and note that only mentions it (L-ui-
    //: modernisation-32: the chat acts tied it at 4 and list position won).
    //: An "Open X" row names its place too: "settings" is Open settings, not
    //: Settings, Models first by list position (blind test 2026-12-21).
    const place = row.tab ? label.replace(/^go to /, "") : !row.help && label.startsWith("open ") ? label.slice(5) : "";
    //: `row.was` is the name the place had before, still the one people say (L-ui-modernisation-2868).
    //: `row.names` are the words that mean this command in full, so it leads a
    //: feature that merely holds the word ("dark" is the theme switch, not the
    //: "Dark room" screensaver).
    if ([place].concat(row.was || [], row.names || []).some((name) => name && (name === phrase || name === `${phrase}s` || `${name}s` === phrase))) return 5;
    //: A slash or a bracket starts a word too: "dark" begins one in "light/dark".
    if (label.startsWith(phrase) || [" ", "/", "("].some((gap) => label.includes(gap + phrase))) return 4;
    if (paletteHolds(label, phrase)) return 3;
    const named = `${label} ${paletteText(row.keywords)} ${PALETTE_ALIASES[paletteTarget(row)] || ""}`;
    if (paletteHolds(named, phrase) || words.every((w) => paletteHolds(named, w))) return 2;
    if (things && meaningHolds(things, named)) return 2;
    const about = `${named} ${paletteText(row.about).replace(/ for example: .*/, "")} ${paletteText(row.body)}`;
    if (words.every((w) => paletteHolds(about, w)) || (things && meaningHolds(things, about))) return 1;
    //: All but one of two or more things in its name ("what the ai remembers
    //: about me" is What it remembers): loose, so three at most, last.
    return things && things.length > 1 && meaningMissing(things, named) <= 1 ? 1 : 0;
  }

  //: The words every row's name, other words and aliases use: what a slip is
  //: read against.
  function paletteVocab(rows) {
    const out = new Set();
    for (const row of rows) {
      for (const w of meaningWords(`${paletteText(row.label).replace(/(^|\s)ph:[\w-]+/g, " ")} ${paletteText(row.keywords)} ${PALETTE_ALIASES[paletteTarget(row)] || ""}`)) out.add(w);
    }
    return out;
  }

  //: **A row that opens a feature ranks above a Guide topic about it**, for
  //: every feature (INBOX 1449, the owner: "when I used the find everything
  //: search to open the ocr workspace, the help guide section came up before the
  //: actual link to open it"). Both scored 4 for "ocr workspace", and the tie
  //: went to the Guide topic's place in the list. 0: a row that names the thing
  //: (a score of 2 or more), 1: a row that only mentions it, 2: a Guide topic.
  //: Only what the person chose for these words (`picked`) goes first of all.
  function paletteTier(row, score) {
    if (row.help) return 2;
    return row.group === "Say it in Chat" ? 0.5 : score >= 2 ? 0 : 1;
  }

  //: The matching rows, best first, each group's heading once: groups in the
  //: order of their best row, rows within a group by score, then by use.
  //: Rows found only by their line of what they do are three at most: "note"
  //: is in half the app's descriptions.
  function paletteRanked(rows, lowered) {
    const words = paletteWords(lowered);
    const picks = palettePrefixPicks(lowered);
    const things = meaningAlts(lowered, paletteVocab(rows));
    const scored = [];
    let loose = 0;
    rows.forEach((row, index) => {
      const score = paletteScore(row, lowered, words, things);
      if (!score || (score === 1 && ++loose > 3)) return;
      const name = paletteFeature(row);
      //: Between rows of one score, the one nearer the words typed (meaning.js):
      //: "change password" is the password row before the lock. Read on the
      //: name without its icon token: "ph:pencil-simple New note" put "new" at
      //: the 17th letter, so "Finding new versions" in Settings outranked
      //: New note for "new" (L499, the README's palette shot).
      const near = 2 * meaningCloseness(things, paletteName(row)) + meaningCloseness(things, paletteText(row.keywords));
      scored.push({ row, score, index, near, tier: paletteTier(row, score), picked: picks[name] || 0, used: paletteUsage.get(name) || 0 });
    });
    //: A name that holds the words mid-word ("lock" in "block") is dropped when other rows start a word with them.
    const wordStart = scored.some((s) => s.score >= 4);
    if (wordStart) scored.splice(0, scored.length, ...scored.filter((s) => s.score !== 3));
    scored.sort((a, b) => b.picked - a.picked || a.tier - b.tier || b.score - a.score || b.near - a.near || b.used - a.used || a.index - b.index);
    const groups = [...new Set(scored.map((s) => s.row.group))];
    return groups.flatMap((g) => scored.filter((s) => s.row.group === g).map((s) => ({ ...s.row, why: paletteWhy(s, lowered), place: s.score === 5, loose: s.score === 1 && !s.picked })));
  }

  //: **Learned ranking** (row 5): the row a person ran for these exact words
  //: comes first the next time they type them, ahead of how well its name
  //: matches (Raycast's and Alfred's learned order). Kept per browser in the
  //: prefs module, the 80 most recent queries, each the counts of what was run.
  function palettePicks() {
    return prefs.json("palette-picks", {});
  }

  //: **Prefixes count too, at half weight** (OPEN, the palette row:
  //: "Raycast also learns prefixes"; the recommendation taken): "se" lifts
  //: what was run for "settings", below what was run for "se" itself. Two
  //: letters at least, so one letter does not reorder everything.
  function palettePrefixPicks(typed) {
    const all = palettePicks();
    const out = { ...(all[typed] || {}) };
    if (typed.length < 2) return out;
    for (const [query, counts] of Object.entries(all)) {
      if (query === typed || !query.startsWith(typed)) continue;
      for (const [name, n] of Object.entries(counts)) out[name] = (out[name] || 0) + n / 2;
    }
    return out;
  }

  function palettePick(typed, name) {
    const picks = palettePicks();
    const counts = { ...(picks[typed] || {}) };
    counts[name] = (counts[name] || 0) + 1;
    delete picks[typed];
    picks[typed] = counts;
    const keys = Object.keys(picks);
    for (const old of keys.slice(0, Math.max(0, keys.length - 80))) delete picks[old];
    prefs.setJSON("palette-picks", picks);
  }

  //: Why a row is where it is, in one line: the row's title, so the order can
  //: be asked about with a hover rather than guessed.
  const PALETTE_WHY = ["", "Its description has these words", "Another word for it matches", "Its name holds these words", "A word of its name starts with these letters", "It is the place these words name"];
  function paletteWhy({ score, picked, used }, typed) {
    const times = (n) => (n === 1 ? "once" : `${n} times`);
    const reason = picked ? `First because you chose it for \u201c${typed}\u201d ${times(picked)}` : PALETTE_WHY[score];
    return used ? `${reason}; used ${times(used)}.` : `${reason}.`;
  }

  //: **Nothing matched says why, and offers the nearest name** (row 3, CHAT_PLAN
  //: decision 49). Measured before: a word one letter out ("calculater",
  //: "remidner") left the handoff row alone, a list that reads as "this app
  //: has no such thing" when it has. The nearest word of any row's name, its
  //: other words or its aliases, within a letter in four.
  function paletteNearest(rows, typed) {
    let best = null;
    const said = paletteWords(typed).filter((w) => w.length > 2);
    for (const row of rows) {
      const text = `${paletteText(row.label)} ${paletteText(row.keywords)} ${PALETTE_ALIASES[paletteTarget(row)] || ""}`;
      let words = paletteGen.words.get(text);
      if (!words) {
        words = text.replace(/(^|\s)ph:[\w-]+/g, " ").split(/[^a-z0-9]+/).filter((w) => w.length > 2);
        if (paletteGen.words.size > 4000) paletteGen.words.clear();
        paletteGen.words.set(text, words);
      }
      for (const one of said) {
        for (const word of words) {
          const d = paletteDistance(one, word);
          if (d <= Math.max(1, Math.floor(one.length / 4)) && (!best || d < best.d)) best = { row, word, d };
        }
      }
    }
    return best;
  }

  //: Edits between two words (Levenshtein), 99 when the lengths alone rule a
  //: near miss out.
  function paletteDistance(a, b) {
    if (Math.abs(a.length - b.length) > 2) return 99;
    let prev = Array.from({ length: b.length + 1 }, (_, j) => j);
    for (let i = 1; i <= a.length; i++) {
      const row = [i];
      for (let j = 1; j <= b.length; j++) {
        row[j] = Math.min(prev[j] + 1, row[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      }
      prev = row;
    }
    return prev[b.length];
  }

  //: The nearest row, as a row of its own under "Nearest" that says why it is
  //: there; none when nothing is close.
  function paletteNearestRows(rows, typed) {
    const near = paletteNearest(rows, typed);
    if (!near) return [];
    const { text } = richPickerSplitLabel(near.row.label);
    return [{ ...near.row, group: "Nearest", about: `Nothing here is called “${typed}”; the nearest is ${text}.` }];
  }

  //: **Close in meaning** (Brief 94): with an embedding model on, up to three
  //: rows nearest the words by meaning that the words did not reach, under
  //: their own head. Asked once per query (`meaningNear`, meaning.js); the
  //: answer redraws the open palette when it lands.
  function paletteNearRows(pool, lowered, listed) {
    if (paletteGen.near?.q !== lowered) {
      if (paletteGen.nearAsked !== lowered) {
        paletteGen.nearAsked = lowered;
        meaningNear(lowered, pool.map((row) => `${richPickerSplitLabel(row.label).text}. ${row.about || ""}`)).then((picked) => {
          paletteGen.near = { q: lowered, rows: picked.map((i) => pool[i]).filter(Boolean) };
          if (picked.length) paletteRefresh();
        });
      }
      return [];
    }
    const shown = new Set(listed.map((row) => row.label));
    return paletteGen.near.rows
      .filter((row) => !shown.has(row.label))
      .slice(0, 3)
      .map((row) => ({ ...row, group: "Close in meaning", why: "Close in meaning to what you typed, by the search model." }));
  }

  //: Find anything's door into the same rows (search.js): its action rows, and
  //: the nearest feature when nothing at all matched.
  function paletteFind(query) {
    const lowered = query.trim().toLowerCase();
    return lowered ? paletteRanked(palettePool(paletteBase(lowered), lowered), lowered) : [];
  }

  function paletteNearestCommand(query) {
    const lowered = query.trim().toLowerCase();
    const near = lowered && paletteNearest(palettePool(paletteBase(lowered), lowered), lowered);
    return near ? near.row : null;
  }

  //: **The rich picker** (rich-picker.js, DESIGN.md's recipe index): the "/"
  //: menu's rows, group headings and preview, so the palette and the block
  //: menu are one object. The keyboard is unchanged: `paletteKeydown` moves
  //: `paletteIndex` and redraws; the pointer lights the row it is over, so
  //: Enter and a click always mean the same row.
  //: **What is drawn is a window, and the rows are one listener's.** A fresh open
  //: drew 117 rows (+1,086 nodes, +458 listeners) and every key and arrow drew them
  //: all again with two listeners each (audit 1031 PF3, 4x: 10 arrows were 12 long
  //: tasks). Now the first `PALETTE_WINDOW` rows are drawn, more come as the lit
  //: row nears the end, and the list's own click and mousemove find the match by
  //: the row's `data-index` in `paletteView`.
  const PALETTE_WINDOW = 24;
  const paletteView = { query: null, matches: [], abouts: null, rows: [], lastGroup: null, needle: "" };

  function paletteDrawRows(upTo) {
    const list = $("palette-list");
    const { matches, abouts, rows, needle } = paletteView;
    for (let index = rows.length; index < Math.min(upTo, matches.length); index++) {
      const match = matches[index];
      // A heading whenever the group changes; not an option, so the keys skip it.
      if (match.group && match.group !== paletteView.lastGroup) {
        list.appendChild(richPickerGroup(match.group, { className: match.thing ? "palette-group-header is-things" : "palette-group-header" }));
        paletteView.lastGroup = match.group;
      }
      const parts = paletteRowParts(match, abouts);
      const row = richPickerRow({
        ...parts,
        //: The letters marked only where the label is what matched: a note
        //: found by its body would otherwise light letters scattered over a
        //: title that never contained the query.
        query: needle && parts.label.toLowerCase().includes(needle) ? needle : "",
        id: `palette-row-${index}`,
      });
      if (match.why) row.title = match.why;
      row.dataset.index = String(index);
      if (match.thing) row.dataset.kind = (thingKind(match.thing.kind)?.one || match.group).replace(/^./, (c) => c.toUpperCase());
      list.appendChild(row);
      rows.push(row);
    }
  }

  function renderPalette(query, matches = paletteMatches(query)) {
    const list = $("palette-list");
    paletteIndex = Math.min(paletteIndex, Math.max(0, matches.length - 1));
    list.replaceChildren();
    Object.assign(paletteView, { query, matches, abouts: paletteAbouts(), rows: [], lastGroup: null, needle: query.trim().toLowerCase() });
    paletteDrawRows(Math.max(PALETTE_WINDOW, paletteIndex + PALETTE_WINDOW / 2));
    if (!matches.length) {
      const li = document.createElement("li");
      li.className = "muted palette-empty";
      li.textContent = "Run a command or go to a place. Type to see matches.";
      list.appendChild(li);
    }
    //: Only when it changes: arrowing re-renders the list and must not re-announce.
    const count = $("palette-count");
    const counted = matches.length === 1 ? "1 result" : `${matches.length} results`;
    //: The answer is said when it arrives (the count line is aria-live), not only "2 results".
    const said = matches[0]?.group === "Answer" ? `Answer: ${matches[0].why.replace(/\.$/, "")}. ${counted}` : counted;
    if (count.textContent !== said) count.textContent = said;
    paletteLight();
  }

  $("palette-list").addEventListener("click", (event) => {
    const match = paletteView.matches[event.target.closest?.("li[data-index]")?.dataset.index];
    if (match) paletteRun(match);
  });
  $("palette-list").addEventListener("mousemove", (event) => {
    const index = Number(event.target.closest?.("li[data-index]")?.dataset.index);
    if (!Number.isInteger(index) || paletteIndex === index) return;
    paletteIndex = index;
    paletteLight();
  });

  //: Light the chosen row, tell the input which it is (the input keeps the
  //: focus, so it carries `aria-activedescendant`), and show the row in the
  //: pane beside the list: what it does and its key.
  //: The pane hides itself below 44rem (the stylesheet).
  function paletteLight() {
    const { rows, matches, abouts } = paletteView;
    const lit = richPickerSetActive($("palette-list"), rows, paletteIndex);
    const input = $("palette-input");
    if (lit) input.setAttribute("aria-activedescendant", lit.id);
    else input.removeAttribute("aria-activedescendant");
    const pane = $("palette-preview");
    const match = matches[paletteIndex];
    pane.classList.toggle("hidden", !match);
    if (!match) return;
    const parts = paletteRowParts(match, abouts);
    richPickerPreview(pane, {
      ...parts,
      keys: parts.keys.replace(/^T (\w)$/, "T then $1"),
      keysLead: "Press",
      keysTail: "to do it without the palette.",
    });
    pane.dispatchEvent(new CustomEvent("palette:lit", { detail: match.thing || null }));
  }

  //: What the list shows, when it shows what is typed; matched afresh only when a
  //: key beat the render (a key is not a match: three matches per letter typed).
  function paletteShown() {
    const typed = $("palette-input").value;
    return paletteView.query === typed ? paletteView.matches : paletteMatches(typed);
  }

  //: **Enter pressed before a sentence was read waits for its reading**, under a second: "remind me to water plants
  //: tomorrow at 9am" entered in one go ran the row that stood first until the reading came, and no reminder was made.
  function paletteEnter(match) {
    const input = $("palette-input"), asked = input.value;
    if (paletteIndex || match.group === "Do it" || match.group === "Answer" || asked.trim().split(/\s+/).length < 3) return paletteRun(match);
    Promise.race([quickAddSlots(input).catch(() => null), new Promise((done) => setTimeout(done, 900))]).then(() => {
      if ($("palette-overlay").classList.contains("hidden") || input.value !== asked) return;
      const first = paletteIndex ? paletteShown()[paletteIndex] : paletteMatches(asked)[0];
      if (first) paletteRun(first);
    });
  }

  function paletteArrow(step) {
    if (paletteFrame || paletteRank) paletteRenderNow();
    const last = paletteShown().length - 1;
    paletteIndex = Math.min(Math.max(paletteIndex + step, 0), Math.max(last, 0));
    //: Rows beyond the window are drawn as the lit one nears the end of it.
    paletteDrawRows(paletteIndex + PALETTE_WINDOW / 2);
    paletteLight();
    scrollPaletteToActive();
  }

  function paletteKeydown(event) {
    //: Escape is the document handler's (settings-wiring.js): closed here too, the same press closed the layer behind.
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      paletteArrow(event.key === "ArrowDown" ? 1 : -1);
    } else if (event.key === "Enter") {
      const match = paletteShown()[paletteIndex];
      if (!match) return;
      //: The row may focus an editor (New note), and the Enter went on into it as a blank line.
      event.preventDefault();
      paletteEnter(match);
    }
  }

  // Reported live: arrowing past the visible rows left the selection off
  // screen: nothing followed it. `renderPalette` rebuilds the list from
  // scratch on every keypress (replaceChildren), so there is no focused or
  // otherwise browser-tracked element for the browser's own native
  // scroll-on-focus to follow; `.active` is a plain CSS class on an
  // unfocused `<li>`, invisible to that mechanism entirely.
  function scrollPaletteToActive() {
    $("palette-list").querySelector(".active")?.scrollIntoView({ block: "nearest" });
  }

  // Wired here, not at boot: see the header.
  //: **Matched in a task of its own and drawn in the next frame, not inside the key** (L-ui-modernisation-384):
  //: the key's own task (text insertion, 20 ms at 4x CPU) plus matching and drawing 24 rows came to 49 to
  //: 123 ms per key, and matching plus drawing inside one frame still 54 to 58 ms. Keys typed faster than
  //: that are matched and drawn once; an arrow or Enter before the frame reads what is typed.
  let paletteFrame = 0;
  let paletteFrames = 0;  // a fresh token per frame asked for, never reused
  let paletteRank = 0;
  function paletteRenderNow(ranked = null) {
    clearTimeout(paletteRank);
    paletteFrame = paletteRank = 0;
    if ($("palette-overlay").classList.contains("hidden")) return;
    const typed = $("palette-input").value;
    renderPalette(typed, ranked?.query === typed ? ranked.matches : paletteMatches(typed));
  }
  $("palette-input").addEventListener("input", () => {
    paletteIndex = 0;
    if (!paletteRank && !paletteFrame) {
      paletteRank = setTimeout(() => {
        paletteRank = 0;
        const query = $("palette-input").value;
        const ranked = { query, matches: paletteMatches(query) };
        //: The shared frame loop (prefs.js afterFrames), not a loop of its own; a draw made before it (an arrow,
        //: Enter, a close) zeroes paletteFrame, so this one stands down.
        const frame = (paletteFrame = ++paletteFrames);
        afterFrames(() => paletteFrame === frame && paletteRenderNow(ranked), 1);
      });
    }
    paletteAskNotes($("palette-input").value);
  });
  $("palette-input").addEventListener("keydown", paletteKeydown);
  wireBackdropClose($("palette-overlay"), () => closePalette(), "#palette-close, #palette-close *");

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { closePalette, openPalette, paletteCaught, paletteFind, paletteNearestCommand, renderPalette });
  //: Read by scratchpad/ui-sweeps/richpicker.js; a property, not a name in the shared scope.
  renderPalette.sweep = { paletteMatches };
  //: For palette-utility.js, which loads first.
  kit.paletteText = paletteText;
})();
