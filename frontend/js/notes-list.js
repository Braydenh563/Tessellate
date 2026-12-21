// notes-list.js: the edit form, the notes filter, incremental rendering, list
// keyboard (a note card's menu panels are in note-panels.js, loaded on first use).
// Moved out of app.js on 2026-09-26 as one contiguous
// range (INBOX 426 cc, docs/roadmap/agent-remaining/appjs-split.md). A classic
// script sharing app.js's globals, loaded in app.js's old order; nothing in an
// earlier file calls into it while the page loads (scratchpad/appjs-map.js
// --check).

//: **Capture's strip is the shape it ends up in from its first paint.** The
//: fold, the name and the tools group (More, layout, line numbers) are drawn
//: by documents.js, which loads after the first paint: at 390 the strip drew
//: expanded (two rows, 104px) and folded to the 54px collapsed bar when the
//: bundle landed, a 50px shift. The markup says collapsed, which is the
//: default (`docToolbarCollapsed`: collapsed unless the saved choice is "0");
//: this undoes it for a saved "0" and keeps the key and the default in step
//: with that reading (tests/test_capture_strip_first_paint.py).
function foldNoteToolbarForFirstPaint() {
  const bar = document.getElementById("note-toolbar");
  if (!bar) return;
  let collapsed = true;
  try {
    collapsed = (prefs.get("doc-toolbar-collapsed", null) ?? "1") === "1";
  } catch {
    collapsed = false; // private mode: the expanded shape is the safe default, as the bundle's
  }
  bar.classList.toggle("is-collapsed", collapsed);
  //: **The folded strip opens when pressed** (the owner, 2026-10-10: "The
  //: note capture subtab formatting toolbar wont open"). Until the note box
  //: is first focused its tools are not mounted, and "Formatting" is a
  //: label with nothing behind it; a press focuses the box, which mounts
  //: the editor and the tools with it.
  bar.addEventListener("click", (event) => {
    //: The path, not `closest`: a button's icon is replaced as it is pressed (`setLabel`), and the
    //: detached icon no longer has a button above it, so the press fell through to unfold what it had folded.
    if (event.composedPath().some((node) => node.matches?.("button, select, .seg"))) return;
    if (!bar.querySelector(".doc-toolbar-tools")) startNewNote();
    else if (bar.classList.contains("is-collapsed")) setDocToolbarCollapsed(false);
  });
}
//: The strip is in the Notes surface's template, built on first use, so it is not in the page when this file loads.
onSurface("notes", foldNoteToolbarForFirstPaint);

//: Read by navigation.js's `hasUnsavedWork` (WORLD_CLASS_PLAN 22.1 item 4).
//: the note slice (`appState.get("note")`) alone says a form is *open*, not that anything in it has
//: changed; comparing every field back to `entry` at guard time would need
//: the same `entry` object this closure already has, so it is cheaper and
//: less to keep in step to set this once, here, than to reconstruct it from
//: the DOM later. Reset to false at the top of every fresh form (only one is
//: ever open, per the comment on `textarea.id` below) and on both ways out.
let noteFormDirty = false;
//: **The open form's unsaved fields, kept across redraws** (INBOX 432). The
//: form is rebuilt from `entry` by every `renderEntries()`, and that runs on
//: a star pressed elsewhere, a filter keystroke, a background filing, a tab
//: switch: measured, two edits typed into an open note were silently put
//: back to the saved text by the next redraw. Keyed by the note's id; cleared
//: on Save and on Cancel, the only two ways the form closes on purpose.
let noteFormDraft = null;

//: Ask before throwing away a form with changes in it. Answers true when it
//: is fine to leave (nothing changed, or the person agreed).
async function noteFormMayClose() {
  if (appState.get("note") === null || !noteFormDirty) return true;
  return confirmDialog("Discard your changes to this note?", { confirmLabel: "Discard" });
}

//: **One focus contract after an act** (audit 1031 N11): when an act leaves
//: the keyboard on the page (the control it was on went away or was hidden),
//: it goes to `target`, a node or a function that finds one after the redraw.
//: Nothing moves if the person has already gone somewhere else, so a tab
//: change does not pull focus into a hidden tab. Hidden counts as lost: the
//: browser only moves focus off a node just hidden after this frame.
function restoreFocusTo(target) {
  const give = () => {
    const here = document.activeElement;
    if (here && here !== document.body && here.isConnected && here.checkVisibility?.() !== false) return;
    const el = target instanceof Node ? target : target();
    if (!el?.isConnected || el.checkVisibility?.() === false) return;
    restoreFocusTo.giving = true;
    el.focus({ preventScroll: true });
    restoreFocusTo.giving = false;
  };
  give(); //: 1682
  requestAnimationFrame(give);
}

//: The control of a note's row that holds the keyboard, as classes (without
//: the state ones: "is-favourite" flips with the act) to find it in the redrawn row.
function heldNoteControl() {
  const el = document.activeElement;
  const li = el?.closest?.("#entry-list > li[data-id]");
  //: A word half typed in a row's field (a tag not yet entered) goes with it: the rebuilt field was empty (L-general-746).
  const typed = el.matches("input[type=text]") ? el.value : "";
  return li && { id: li.dataset.id, cls: [...el.classList].filter((t) => !t.startsWith("is-")).join("."), typed };
}

function restoreNoteControl(held) {
  if (!held) return;
  restoreFocusTo(() => {
    const li = noteRowFor(held.id);
    //: Else the row itself (Save changes closed its form), which a script may focus.
    if (li && !li.hasAttribute("tabindex")) li.tabIndex = -1;
    const control = held.cls && li?.querySelector(`.${held.cls}`);
    if (held.typed && control?.matches("input[type=text]") && !control.value) control.value = held.typed;
    return control || li;
  });
}

//: Every "edit this note" goes through here, so a form with changes is
//: never swapped for another note's without asking.
async function openNoteEditor(id, { focusTags = false } = {}) {
  if (appState.get("note") !== null && appState.get("note") !== id && !(await noteFormMayClose())) return false;
  if (appState.get("note") !== id) {
    const formWasOpen = appState.get("note") !== null;
    noteFormDirty = false;
    noteFormDraft = null;
    //: The copy kept on this device goes with a form the person closed over (note-edit-panels.js); a kept copy
    //: nobody has opened yet stays, and its note's form restores it (L-general-461).
    if (formWasOpen && typeof forgetNoteEditLocally === "function") forgetNoteEditLocally();
  }
  const prevEditing = appState.get("note");
  setEditingNote(id);
  //: **On a phone the note page is put away first.** Tapping a note opens it
  //: as a full-page sheet (`openNotePage`, phone-shell.js) and its Edit button
  //: lands here, but the form is drawn into the list, which is behind that
  //: sheet: Edit did nothing anyone could see (found by the deepflows sweep at
  //: 390 wide). The page closes, and the form is there to type in.
  notePageClose?.();
  //: The caret goes into the form (WCAG 2.4.3); it was left on <body>.
  if (focusTags) focusTagsAfterRender = id;
  else focusBodyAfterRender = id;
  if (!swapNoteRows(prevEditing, id)) await renderEntries();
  requestAnimationFrame(() => scrollEditingEntryIntoView(id));
  return true;
}

//: **An edit opens or closes by swapping its row** (L-ui-modernisation-335): the form is one `<li>`, so the
//: rows named are redrawn in place and the other few hundred are left alone (a whole redraw was 1.2 s at 221
//: notes, 1.5 s at 500, at 4x CPU). False when any of them is not on screen as a plain row (a windowed run, a
//: stale list, a held menu, a card not yet loaded): the caller then redraws the list, as before.
function swapNoteRows(...ids) {
  const list = document.getElementById("entry-list");
  if (!list || list.dataset.stale || !window.entryItem || window.notesSidebarOwed) return false;
  if (document.querySelector('#entry-list > li [aria-haspopup="menu"][aria-expanded="true"]')) return false;
  const swaps = [];
  for (const id of new Set(ids.filter((v) => v != null))) {
    const old = noteRowFor(id);
    const entry = allEntries.find((e) => String(e.id) === String(id));
    if (!old || !entry || old.parentElement !== list || entry.content_truncated && appState.get("note") === id) return false;
    swaps.push([old, entry]);
  }
  for (const [old, entry] of swaps) {
    const li = window.entryItem(entry, { actions: true, linksShown: notesViewMode !== "rows" ? 2 : 0, host: list });
    if (old.classList.contains("thread-child")) {
      li.classList.add("thread-child");
      li.style.marginLeft = old.style.marginLeft;
    }
    old.replaceWith(li);
  }
  noteWindow.masonry?.changed();
  applyEntryListTabOrder(list);
  return true;
}

// Category <select> shared by capture (guided mode) and the edit form.
function fillCategoryOptions(select, selected) {
  if (!select) return;
  select.replaceChildren();
  //: Every category, empty ones included, in the sidebar's order (INBOX 432).
  const names = [...new Set([...categoryMeta.keys(), ...allEntries.map((e) => e.category)])]
    .filter(Boolean)
    .sort(compareCategoryNames);
  if (selected === null) {
    const auto = document.createElement("option");
    auto.value = "";
    auto.textContent = "Let Atlas decide";
    select.appendChild(auto);
  }
  for (const name of names) {
    const option = document.createElement("option");
    option.value = name;
    option.textContent = name;
    if (name === selected) option.selected = true;
    select.appendChild(option);
  }
  const custom = document.createElement("option");
  custom.value = "__new__";
  custom.textContent = "+ New category…";
  select.appendChild(custom);
}

// "" → null (AI decides); "__new__" → ask for a name; else the value.
// Returns undefined when the user cancels the prompt.
async function resolveCategoryChoice(select) {
  if (select.value === "") return null;
  if (select.value !== "__new__") return select.value;
  // promptDialog resolves to trimmed text, or "" for cancel: one shape for
  // both, so there is no null to check the way window.prompt needed.
  const name = await promptDialog("Name for the new category", "", { confirmLabel: "Create" });
  return name || undefined;
}

// Text filter (Wave J): match note content or any tag, case-insensitive.
// --- the notes filter ------------------------------------------------------------
// Same lesson as the server's keyword search: a single substring match means
// the words have to be typed in the order they appear, which nobody can guess.
// This one also understands a few operators, because narrowing by tag or
// category is the thing you actually want once you have more than a few
// hundred notes: and it needs no AI whatsoever.
//
//   tag:work            only notes tagged "work"
//   cat:recipes         only notes in that category (category: also works)
//   is:favourite        favourite (is:pinned too) / private / linked / untagged
//   is:review           filings to check: unsure, or left in Uncategorised
//   tags:<2             fewer than 2 tags, also <=, >, >=, = (or bare N)
//   before:tuesday      made before / after a day: 2026-09-14, today, yesterday,
//   after:2026-06       a weekday, a month name, or 7d, 2w, 3m ago (`parseNoteQuery.day`)
//   -picnic             notes that do NOT mention "picnic"
//   "exact phrase"      that phrase, verbatim
//   type: prop: links: rel: entity:   the structure (GRAPH_PLAN KG7), asked
//                       of the server (`/entries/query`), which the table and
//                       the graph ask too, so all three show the same notes
//
// Anything else is a plain word: all of them must appear, in any order.

//: KG7: the structural terms, `-` included, quoted or [[bracketed]] values whole.
//: And `prop:key="a value"` whole (query.py's `_TOKEN`).
const LIVE_QUERY_RE = /(^|\s)(-?(?:type|prop|links|rel|entity):(?:\[\[[^\]]{1,120}\]\]|"[^"]{1,200}"|[^\s"=<>!]{1,60}[=<>!]{1,2}"[^"]{1,200}"|\S+))/gi;
//: The ids the server gives for these terms, or null while it is asked.
function liveQueryIds(q) {
  return noteEngine.ask(noteEngine.live, q, () => apiJson(`/entries/query?q=${encodeURIComponent(q)}`, { silent: true }).then((body) => ({ ids: new Set(body.ids || []) })), new Set());
}

//: **The operators the engine owns** (`kind:`, `has:`, `space:`): the Notes
//: parser had no meaning for them (each was a plain word that matched
//: nothing), and `GET /search` (`search/query.py`) has all three. They are
//: asked of the engine, the way `type:` and `prop:` are asked of
//: `/entries/query`, and the list keeps its own order and its own look.
const ENGINE_QUERY_RE = /(^|\s)((?:kind|has|space|is(?=:(?:archived|done|open|urgent|clipped)(?:\s|$))):(?:"[^"]{1,200}"|[^\s"]+))/gi;
//: One object for this file's engine state (the global-scope ratchet counts
//: top-level `let`s): `ids` answers `q`, `pending` is the question in the air,
//: `capped` says the engine's page (50) was full, `semanticFor` is the box text
//: the Semantic toggle's results were loaded for, and `rank` their order.
//: `jumpId` is set by `flashEntry` while it renders: the first paint must reach that id.
//: `ask` is the one way a query is put to the server: the answer is kept on `slot` under `q`, `null` comes back until it
//: lands (the list is redrawn then), and `fail` stands in for a refused ask. `body` is a note's words asked of the index
//: (INBOX 1525): the rows hold a preview, `/search?ids_only` the whole text, and the rows answer until it has (and when
//: it fails or says null).
const noteEngine = {
  q: "", ids: null, pending: "", capped: false, semanticFor: "", semanticDown: false, fullTotal: 0, rank: new Map(), jumpId: null,
  //: The words to mark in the one note a search result opened (`flashEntry`).
  opened: { id: null, terms: [] },
  body: { q: "", ids: null, pending: "" },
  live: { q: "", ids: null, pending: "" },
  ask(slot, q, load, fail, done = renderEntries) {
    if (slot.q === q) return slot.ids;
    if (slot.pending !== q) {
      slot.pending = q;
      load()
        .then((got) => slot.pending === q && (Object.assign(slot, got, { q, pending: "" }), done()))
        .catch(() => slot.pending === q && Object.assign(slot, { q, ids: fail, capped: false, pending: "" }));
    }
    return null;
  },
  bodyIds(query) {
    const text = [...query.words, ...query.phrases.map((p) => `"${p}"`), ...query.exclude.map((w) => `-${w}`)].join(" ");
    return noteEngine.literal(noteEngine.body, text);
  },
  //: The same match for a picker's words (the `[[` link menu, Attach notes): `redraw` runs when it lands.
  pick: { q: "", ids: null, pending: "" },
  literal(slot, text, redraw) {
    return noteEngine.ask(slot, text, () => apiJson(`/search?q=${encodeURIComponent(clipFor("search", text))}&kind=note&ids_only=true`, { silent: true }).then((r) => ({ ids: r.ids && new Set(r.ids) })), null, redraw);
  },
};

//: The ids the engine gives for these operators, or null while it is asked.
//: Notes only (`kind=note`) unless the terms name a kind themselves.
//: Every page of the engine's answer, up to 500 notes (audit 1031 N16); `more` is true only if page ten had more.
function engineQueryIds(q) {
  const kind = /(^|\s)kind:/i.test(q) ? "" : "&kind=note";
  return noteEngine.ask(noteEngine, q, async () => {
    const ids = new Set();
    let more = false;
    for (let page = 1; page <= 10; page++) {
      const body = await apiJson(`/search?q=${encodeURIComponent(clipFor("search", q))}${kind}&limit=50&page=${page}`, { silent: true });
      for (const hit of body.hits || []) if (hit.kind === "note") ids.add(hit.id);
      if (!(more = Boolean(body.more))) break;
    }
    return { ids, capped: more };
  }, new Set());
}

// `tags:<2`, `tags:<=1`, `tags:0` and so on: "how many tags", not "which
// ones" (that's plain `tag:`). Asked for directly: a way to find the notes
// that only ever got the janitor's default filing and never a second look,
// since `is:untagged` alone only ever answered the zero case.
const TAG_COUNT_RE = /^tags:(<=|>=|<|>|=)?(\d+)$/;

//: The review queue (WORLD_CLASS_PLAN section 17, row 1): the janitor was
//: unsure, or left the note in Uncategorised, and nobody has decided since.
//: The server's `review_queue_count` is the same rule.
function entryNeedsReview(entry) {
  if (!entry || entry.user_filed || entry.is_draft || entry.is_board || entry.filing_state === "pending") return false;
  const unsure = entry.ai_confidence > 0 && entry.ai_confidence < REVIEW_THRESHOLD;
  return unsure || !entry.category || entry.category === "Uncategorised";
}

//: A waiting note shows it on the card (L-general-615): its chip read "Uncategorised" like any other, and the
//: choices lived only in a toast already gone. One tap opens the same pick as the category menu's Move.
function needsCategoryChip(entry) {
  if (!entry.id || entry.deleted_at || !entryNeedsReview(entry) || (entry.category && entry.category !== "Uncategorised")) return null;
  const flag = chip("ph:folder-simple Needs a category", "review needs-category", (event) => {
    event.stopPropagation();
    chooseNoteCategory([entry.id], entry.category);
  });
  flag.title = "Waiting for a category: pick one";
  return flag;
}

//: **The Notes tab, filtered, from anywhere.** The palette's "Show untagged
//: notes", the dashboard's Loose ends widget and the untagged nudge in the
//: bell all land here (INBOX 162: "notes with no tags or other things arent
//: highlighted"): one route to "the notes I mean" rather than three copies
//: of the same four lines.
function showNotesFilter(query) {
  switchTab("notes");
  //: Your notes, whichever sub-tab was last open (the owner, 2026-10-10: "I
  //: pressed show them, but it just navigated me to the Ask subtab").
  showNotesSection("browse");
  const search = $("note-search");
  search.value = query;
  search.dispatchEvent(new Event("input"));
  search.focus();
}

//: A feature that needs the meaning engine says so when it is not ready (audit 1031 N25);
//: a still-warming engine is not a missing one.
function meaningEngineMissing() {
  return Boolean(modelStatus) && modelStatus.embedding_ready === false && !modelStatus.embedding_warming;
}

const MEANING_ENGINE_WORDS = "The meaning engine is not ready, so only the words are compared. Set it up in Settings, Models.";

//: The `is:` words the filter knows (`matchesSearch` below). Any other is a typo or a
//: filter that does not exist, and an empty list says so (audit 1031 N18).
const NOTE_FLAGS = "pinned favourite favourites favorite starred private linked draft drafts untagged untitled review".split(" ");

function parseNoteQuery(raw) {
  const query = {
    words: [],
    phrases: [],
    exclude: [],
    tags: [],
    categories: [],
    groups: [],
    flags: [],
    tagCount: null,
    titles: [],
    before: null,
    after: null,
    structural: [],
    engine: [],
  };
  raw = (raw || "").replace(LIVE_QUERY_RE, (_, lead, term) => {
    query.structural.push(term);
    return lead || " ";
  });
  raw = raw.replace(ENGINE_QUERY_RE, (_, lead, term) => {
    query.engine.push(term);
    return lead || " ";
  });
  //: `tag:"two words"` and `cat:"Home office"` first, then bare quoted
  //: phrases, so neither's spaces become word breaks.
  const named = (raw || "").replace(/\b(tag|cat|category|in|title|group):"([^"]+)"/gi, (_, key, value) => {
    const v = value.toLowerCase().trim();
    const k = key.toLowerCase();
    if (k === "tag") query.tags.push(v);
    else if (k === "title") query.titles.push(v);
    else if (k === "group") query.groups.push(v);
    else query.categories.push(v);
    return " ";
  });
  // Pull quoted phrases out first so their spaces don't become word breaks.
  const remainder = named.replace(/"([^"]+)"/g, (_, phrase) => {
    query.phrases.push(phrase.toLowerCase().trim());
    return " ";
  });
  for (const token of remainder.split(/\s+/)) {
    if (!token) continue;
    const lower = token.toLowerCase();
    const tagCountMatch = TAG_COUNT_RE.exec(lower);
    //: `#trip` is how a card shows a tag, so it is how people type one
    //: (INBOX 432: it matched nothing); `tag:#trip` the same.
    //: A bare `tag:` is still being typed: it narrows nothing yet.
    if (/^(tag:#?|#|category:|cat:|in:|title:|group:|is:|kind:|has:|space:)$/.test(lower)) continue;
    if (lower.startsWith("tag:")) query.tags.push(lower.slice(4).replace(/^#/, ""));
    else if (lower.startsWith("#") && lower.length > 1) query.tags.push(lower.slice(1));
    else if (lower.startsWith("category:")) query.categories.push(lower.slice(9));
    else if (lower.startsWith("cat:")) query.categories.push(lower.slice(4));
    else if (lower.startsWith("in:")) query.categories.push(lower.slice(3));
    else if (lower.startsWith("title:")) query.titles.push(lower.slice(6));
    else if (lower.startsWith("group:")) query.groups.push(lower.slice(6));
    else if (/^(before|after):\S+$/.test(lower) && parseNoteQuery.day(lower.split(":")[1])) {
      //: A span leaves its whole extent out: before March is before the 1st, after March is after the 31st (as Find anything does).
      const [key, word] = lower.split(":");
      query[key] = parseNoteQuery.day(word)[key === "before" ? "first" : "last"];
    }
    else if (lower.startsWith("is:")) query.flags.push(lower.slice(3));
    else if (tagCountMatch) {
      query.tagCount = { op: tagCountMatch[1] || "=", n: Number(tagCountMatch[2]) };
    } else if (lower.startsWith("-") && lower.length > 1) query.exclude.push(lower.slice(1));
    else query.words.push(lower);
  }
  return query;
}

//: The day a `before:` or `after:` word names, as the first and last local day of its span (Find anything reads the same words, `search/query.py`): 2026-09 or 2026-09-14, today, yesterday, tomorrow, a weekday (the latest one up to today, today included), a month name (the latest one up to this month, the whole month), or 7d, 2w, 3m ago. Null for any other word, which stays a plain word.
parseNoteQuery.day = function (word, now = new Date()) {
  const NOTE_WEEKDAYS = "sunday monday tuesday wednesday thursday friday saturday".split(" ");
  const NOTE_MONTHS = "january february march april may june july august september october november december".split(" ");
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const shifted = (days) => new Date(today.getFullYear(), today.getMonth(), today.getDate() - days);
  const single = (d) => ({ first: iso(d), last: iso(d) });
  const stated = /^(\d{4})-(\d{2})(?:-(\d{2}))?$/.exec(word);
  if (stated) return stated[3] ? single(new Date(+stated[1], +stated[2] - 1, +stated[3])) : { first: `${word}-01`, last: iso(new Date(+stated[1], +stated[2], 0)) };
  const named = { today: 0, yesterday: 1, tomorrow: -1 };
  if (Object.hasOwn(named, word)) return single(shifted(named[word]));
  const ago = /^(\d{1,3})([dwm])$/.exec(word);
  if (ago) return single(ago[2] === "m" ? new Date(today.getFullYear(), today.getMonth() - +ago[1], today.getDate()) : shifted(+ago[1] * (ago[2] === "w" ? 7 : 1)));
  const prefix = (names) => (word.length >= 3 ? names.findIndex((n) => n.startsWith(word)) : -1);
  const weekday = prefix(NOTE_WEEKDAYS);
  if (weekday >= 0) return single(shifted((today.getDay() - weekday + 7) % 7));
  const month = prefix(NOTE_MONTHS);
  if (month < 0) return null;
  const year = month > today.getMonth() ? today.getFullYear() - 1 : today.getFullYear();
  return { first: iso(new Date(year, month, 1)), last: iso(new Date(year, month + 1, 0)) };
};

//: In a category: filed there, or also put there by hand (L-world-class-173).

function noteQueryIsEmpty(query) {
  return (
    !query.words.length &&
    !query.phrases.length &&
    !query.exclude.length &&
    !query.tags.length &&
    !query.categories.length &&
    !query.groups.length &&
    !query.flags.length &&
    !query.tagCount &&
    !query.titles.length &&
    !query.before &&
    !query.after &&
    !query.structural.length &&
    !query.engine.length
  );
}

function matchesTagCount(tagCount, n) {
  switch (tagCount.op) {
    case "<":
      return n < tagCount.n;
    case "<=":
      return n <= tagCount.n;
    case ">":
      return n > tagCount.n;
    case ">=":
      return n >= tagCount.n;
    default:
      return n === tagCount.n;
  }
}

//: True while the list on screen is the engine's answer to the box (the
//: Semantic toggle is on and its results were loaded for this very text).
function noteSemanticLoaded() {
  return Boolean(noteSearch) && noteEngine.semanticFor === noteSearch && Boolean($("semantic-search-toggle")?.checked);
}

//: The query is parsed once a search, not once a note.
const _noteQueryParsed = { raw: null, query: null };
function matchesSearch(entry) {
  if (!noteSearch) return true;
  if (_noteQueryParsed.raw !== noteSearch) Object.assign(_noteQueryParsed, { raw: noteSearch, query: parseNoteQuery(noteSearch) });
  const { query } = _noteQueryParsed;
  if (noteQueryIsEmpty(query)) return true;

  if (query.structural.length) {
    const ids = liveQueryIds(query.structural.join(" "));
    if (!ids || !ids.has(entry.id)) return false;
  }
  if (query.engine.length) {
    const ids = engineQueryIds(query.engine.join(" "));
    if (!ids || !ids.has(entry.id)) return false;
  }
  // A private note's words are not searchable anywhere (/search, finder, ?q= answer none), so the filter agrees.
  const { content, tags, category, haystack } = noteFold(entry);

  // A tag: or cat: filter is a statement about which notes count at all.
  //: A tag matches whole, or as the parent of a nested one (`tag:home`
  //: finds "home" and "home/garden", not "homework": INBOX 432).
  if (query.tags.length && !query.tags.every((t) => tags.some((tag) => tag === t || tag.startsWith(`${t}/`)))) {
    return false;
  }
  if (query.groups.length && !query.groups.every((g) => (entry.groups || []).some((n) => n.toLowerCase() === g))) return false;
  if (query.titles.length) {
    const title = noteSortName(entry).toLowerCase();
    if (!query.titles.every((t) => title.includes(t))) return false;
  }
  //: Days compared as YYYY-MM-DD in local time, the date the card shows.
  if (query.before || query.after) {
    const made = entry.created_at ? new Date(entry.created_at) : null;
    if (!made || Number.isNaN(made.getTime())) return false;
    const day = `${made.getFullYear()}-${String(made.getMonth() + 1).padStart(2, "0")}-${String(made.getDate()).padStart(2, "0")}`;
    if (query.before && !(day < query.before)) return false;
    if (query.after && !(day > query.after)) return false;
  }
  if (query.categories.length && !query.categories.some((c) => category.includes(c))) {
    return false;
  }
  for (const flag of query.flags) {
    //: `is:favourite` is the name the rest of the app now uses; `is:pinned` is
    //: kept because it is in this app's own help text, in saved filters people
    //: already have, and in muscle memory. Two spellings of one flag is a
    //: smaller cost than breaking a filter somebody saved.
    if (/^(pinned|favou?rites?|starred)$/.test(flag) && !entry.pinned) {
      return false;
    }
    if (flag === "private" && !entry.is_private) return false;
    //: A [[wiki link]] in the text is a link too (INBOX 432).
    //: A clipped row holds 300 characters: the server says whether the whole text has one (`wiki_linked`).
    if (flag === "linked" && !(entry.links || []).length && !(entry.wiki_linked ?? /\[\[[^\]\n]{1,120}\]\]/.test(entry.content || ""))) return false;
    if ((flag === "draft" || flag === "drafts") && !entry.is_draft) return false;
    if (flag === "untagged" && tags.length) return false;
    if (flag === "untitled" && entry.title) return false;
    //: A word that is no filter narrows to nothing, and the empty list says so (`noMatchHint`).
    if (!NOTE_FLAGS.includes(flag)) return false;
    //: The review queue (section 17, row 1): unsure or Uncategorised filings
    //: nobody has decided on (`entryNeedsReview`, above).
    if (flag === "review" && !entryNeedsReview(entry)) return false;
  }
  if (query.tagCount && !matchesTagCount(query.tagCount, tags.length)) return false;
  const unwanted = query.exclude.some((word) => haystack.includes(word));
  //: With Semantic on, the list *is* the engine's answer for these words, which
  //: includes notes that share none of them; testing the words again here
  //: would drop exactly the notes the toggle exists to find.
  if (noteSemanticLoaded() || !(query.words.length || query.phrases.length || query.exclude.length)) return !unwanted;
  //: **Literal text, on both halves** (INBOX 1525 review): every word and phrase somewhere, in any order, inside a
  //: word too. The row holds a note's first 300 characters and the server's literal match (`engine.match_ids`) the
  //: whole text: a note is in when either finds it, and a server still asking, or failed, leaves the rows' own
  //: answer, never every note. A `-word` can be past a clipped row's preview, so there the server decides.
  const served = noteEngine.bodyIds(query);
  const held = !unwanted && query.phrases.every((phrase) => content.includes(phrase)) && query.words.every((word) => haystack.includes(word));
  return Boolean(served?.has(entry.id)) || (held && !(served && entry.content_truncated && query.exclude.length));
}

// The inline marks the writing side inserts (MD_ACTIONS' toolbars in
// documents.js, which editor.js's "/" menu reuses) and INLINE_MD below reads
// back. One table, so a mark cannot be written that the renderer does not
// draw: the Red/Grey highlight bug lived in the gap between the two.
// tests/test_code_documents.py runs each mark through INLINE_MD. `$` math is
// drawn by documents.js's docMathTree; `%%` comments are never rendered.
const MD_INLINE_MARKS = {
  bold: "**",
  italic: "*",
  strike: "~~",
  code: "`",
  highlight: "==",
};

// Code spans match first and are never re-read, so `**x**` in backticks stays
// literal; `_` italics are left out because snake_case is common in notes.
// Images and links come after the original four groups so callers keyed to
// m[1]..m[4] (`notePreviewText`) keep working; both accept a same-origin
// `/media/...` URL, where a note's uploads live.
// **The link and image groups are length-bounded on purpose**: an unbounded
// `[^\]\n]+` against an unclosed `[` is O(n²) per line (CodeQL's
// js/polynomial-redos); 200 and 500 characters are far past any real link.
// `==text==` highlights are characters in `content`, like every other mark,
// so search, export and the AI read them with no new column; bounded by
// excluding their own delimiter. The eight colours are the toolbars' eight
// (MD_COLOURS, documents.js) and the stylesheet's: a missing one printed its
// own name ("red|text"). tests/test_highlight_colours.py pins all three.
// Then a board text run, `{{size=24 ink=red|words}}`: the
// grammar is read here, at boot, and drawn by documents.js (`MD_RUN`, `mdRunNode`).
// The last is `<u>`, `<sup>` or `<sub>`, the three the Underline, Superscript and Subscript actions write
// (documents-md-actions.js): balanced, no attributes, plain text inside; appendInlineRun builds each as an element
// of our own, and any other tag, or one with an attribute, stays text (L-general-437).
// The `<u>` run text is a named group (`htmltext`) so the numbered capture count stays at fourteen; readers take the last group.
const INLINE_MD =
  /`([^`\n]+)`|\*\*([^*\n]+?)\*\*|~~([^~\n]+?)~~|==(?:(yellow|green|blue|pink|purple|orange|red|grey)\|)?([^=\n]+?)==|\+\+(yellow|green|blue|pink|purple|orange|red|grey)\|([^+\n]+?)\+\+|\*([^*\n]+?)\*|!\[([^\]\n]{0,200})\]\(([^)\n]{1,500})\)|\[([^\]\n]{0,200})\]\(([^)\n]{1,500})\)|\{\{((?:(?:size|font|ink|hl)=[a-z0-9]{1,12} ?){1,4})\|([^}\n]{1,2000}?)\}\}|<(?<htmlmark>u|sup|sub)>(?<htmltext>[^<\n]{1,500}?)<\/\k<htmlmark>>/g;

// `appendInline`'s own grammar, before it was merged into renderInlineMarkdown
// below: adds `__bold__`/`_italic_` and bare `https://…` autolinking, and its
// Kept textually separate from INLINE_MD so neither caller's matching moves; selected by `options.underscoreSyntax`.
const INLINE_MD_LEGACY =
  /`([^`]+)`|\*\*([^*]+)\*\*|__([^_]+)__|~~([^~]+)~~|==(?:(yellow|green|blue|pink|purple|orange|red|grey)\|)?([^=]+?)==|\+\+(yellow|green|blue|pink|purple|orange|red|grey)\|([^+]+?)\+\+|\*([^*]+)\*|(?<![\w])_([^_]+)_(?![\w])|!\[([^\]]{0,200})\]\(([^)\s]{1,500})\)|\[([^\]]{0,200})\]\(([^)\s]{1,500})\)|(https?:\/\/[^\s)]+)|\{\{((?:(?:size|font|ink|hl)=[a-z0-9]{1,12} ?){1,4})\|([^}\n]{1,2000}?)\}\}|<(?<htmlmark>u|sup|sub)>([^<\n]{1,500}?)<\/\k<htmlmark>>/g;

// Same allowlist an <img src> or <a href> built from note text has to pass:
// an absolute http(s) URL, or a same-origin relative path (one leading
// slash, not two: `//evil.com/x` is also "one string starting with /" but
// is a protocol-relative link off this origin). Rejects `javascript:`,
// `data:`, and anything else a pasted note could contain.
function isRenderableUrl(url) {
  //: `staged:` is this app's own scheme for a picture whose bytes are still
  //: in the browser (see `captureStagedImages`), renderable, because the
  //: preview draws it from the Blob, and never saved, because the save path
  //: rewrites every one of them to a real url first.
  if (typeof url === "string" && url.startsWith(STAGED_URL_PREFIX)) return true;
  //: An address of this app ("#/notes", "#/notes/12": what the tool answers
  //: link to, `ai/tool_say.py`), only when the router opens it (the owner,
  //: 2026-10-12: "[Open your notes](#/notes)" showed as raw text).
  if (/^#\//.test(url) && appAddressHash(url)) return true;
  return /^https?:\/\//i.test(url) || (url.startsWith("/") && !url.startsWith("//"));
}


//: **One card for every file attached to anything** (INBOX 440 (2), DESIGN.md
//: "A file attached to a note"). The owner: "all of the attachment cards ui
//: and ux and utility need a massive redesign and upgrade." One note measured
//: five shapes for the same idea (an inline thumbnail with a round x, a file
//: card with a save button, a bare thumbnail, two chips stretched to its
//: height), and the edit form's picture card was the one in the report: a
//: name cut to "Gary The Moss Mons...", three unlabelled glyphs under it, no
//: kind, no size, no open, no download, no rename.
//:
//: Now: a tile (the picture, or the kind's glyph on a tint), the whole name
//: on up to two lines, one line of facts, and the card itself is the button
//: that opens the file. Everything else is one ⋯ menu, so a card with seven
//: things it can do still shows one control. What a click *does* lives in
//: attachment-actions.js, loaded on the first click (`attachmentAction` is a
//: lazy entry point): the boot scripts were 79 bytes under their gzip total.
//:
//: `spec`: `name`, `url` (`/media/…`, `/files/{id}`, `staged:…` or "" for a
//: file not uploaded yet), and what the surface knows: `size`, `added`,
//: `thumb()` (a picture's src, for a `/files` image that needs a blob url),
//: `gallery()` (`{items, index}` to page through in the lightbox), and where
//: the file is written down, which is what decides Rename and Remove:
//: `textarea` + `markdown` (the box it is a link in), `attachment` +
//: `onChange` (a note's own file), `staged` (Capture, before Save).
const ATT_KINDS = { pdf: "pdf", mp3: "audio", wav: "audio", ogg: "audio", m4a: "audio", flac: "audio", aac: "audio", opus: "audio", mp4: "video", mov: "video", webm: "video", mkv: "video", m4v: "video" };


function attachmentKind(name, url) {
  const ext = attachmentExt(name, url);
  return /^(png|jpe?g|gif|webp|bmp|svg|avif|heic|heif|ico)$/.test(ext) ? "image" : ATT_KINDS[ext] || "file";
}

//: Facts already known are written at once; a `/media` file's size and day
//: are asked of `/media/meta` once per url (the lightbox's own lookup).
const attachmentMetaCache = new Map();

function attachmentFacts(meta, ext, spec) {
  const day = (iso) => {
    const date = new Date(iso);
    if (!iso || Number.isNaN(date.getTime())) return "";
    const year = date.getFullYear() === new Date().getFullYear() ? undefined : "numeric";
    return date.toLocaleDateString(undefined, { day: "numeric", month: "short", year });
  };
  const write = (size, added) => {
    const parts = [ext ? ext.toUpperCase() : "File", formatFileSize(size), spec.staged ? "attaches on save" : day(added)];
    meta.replaceChildren();
    parts.filter(Boolean).forEach((part, i) => {
      if (i) {
        const dot = document.createElement("span");
        dot.className = "library-file-meta-sep";
        dot.textContent = "·";
        dot.setAttribute("aria-hidden", "true");
        meta.append(dot);
      }
      meta.append(part);
    });
  };
  write(spec.size, spec.added);
  meta.title = "Kind, size and the day it was added";
  const stored = /^\/media\/([^/?#]+)$/.exec(spec.url || "");
  if (!stored || spec.size) return;
  if (!attachmentMetaCache.has(stored[1])) {
    attachmentMetaCache.set(stored[1], apiJson(`/media/meta/${stored[1]}`).catch(() => null));
  }
  attachmentMetaCache.get(stored[1]).then((row) => row && write(row.size, row.created_at));
}

function attachmentCard(spec) {
  const url = spec.url || "";
  const label = spec.name && spec.name !== url ? spec.name : url.split("/").pop();
  const ext = attachmentExt(label, url);
  const kind = attachmentKind(label, url);
  const card = document.createElement("div");
  card.className = "att-card";
  card.dataset.kind = kind;
  if (spec.staged) card.dataset.state = "staged";
  const run = (action) => () => attachmentAction(action, spec, card);

  const open = document.createElement("button");
  open.type = "button";
  open.className = "att-card-open";
  const playable = kind === "audio" || kind === "video";
  const canOpen = !!url;
  open.title = canOpen ? `${playable ? "Play" : "Open"} “${label}”` : `“${label}” attaches when you save`;
  if (!canOpen) open.setAttribute("aria-disabled", "true");
  else open.addEventListener("click", run("open"));
  const tile = document.createElement("span");
  tile.className = "att-card-tile";
  tile.setAttribute("aria-hidden", "true");
  const glyph = document.createElement("i");
  glyph.className = `ph ${attachmentIconClass(url, label) || "ph-file"}`;
  tile.append(glyph);
  if (kind === "image" && url) {
    const img = document.createElement("img");
    img.className = "att-card-thumb";
    img.alt = "";
    img.loading = "lazy";
    img.addEventListener("load", () => tile.classList.add("has-thumb"));
    img.addEventListener("error", () => img.remove());
    Promise.resolve(spec.thumb ? spec.thumb() : mediaSrc(url)).then((src) => (img.src = src), () => img.remove());
    tile.append(img);
  }
  const text = document.createElement("span");
  text.className = "att-card-text";
  const nameEl = document.createElement("span");
  nameEl.className = "att-card-name";
  nameEl.textContent = label;
  nameEl.title = label;
  const meta = document.createElement("span");
  meta.className = "library-file-meta att-card-meta";
  attachmentFacts(meta, ext, spec);
  text.append(nameEl, meta);
  open.append(tile, text);

  //: Grouped: past five rows a menu draws its breaks (DESIGN.md).
  const items = [];
  const add = (action, labelText, title, group, extra = {}) =>
    items.push({ label: labelText, title, group, run: run(action), ...extra });
  const stored = /^\/(?:media|files)\//.test(url) && !spec.staged;
  const editable = !!(spec.textarea || spec.staged || (spec.attachment && spec.onChange));
  if (canOpen) add("open", `ph:${playable ? "play" : "arrow-square-out"} ${playable ? "Play" : "Open"}`, open.title, "open");
  if (stored) add("download", "ph:download-simple Download", `Save “${label}” to this computer`, "open");
  if (spec.textarea || (spec.attachment && spec.onChange)) add("rename", "ph:pencil-simple Rename…", "Change the name this file is shown under", "edit");
  if (stored && !playable) {
    const off = aiIsOff();
    add("describe", "ph:sparkle Describe with AI", off ? `Describing a file needs the local AI. ${AI_OFFLINE_HINT}.` : "Write a short description of this file with the local AI", "edit", { disabled: off });
    add("caption", "ph:text-align-left Edit description…", "Type or change this file's description yourself", "edit");
  }
  if (stored && !playable && kind !== "image") add("to-document", "ph:file-text Save as a document", "Read this file into your documents" + (spec.textarea ? " and link it from this note" : ""), "share");
  if (kind === "image" && url) add("annotate", "ph:pencil-simple Annotate a copy", "Draw on a copy of this picture, saved as a new note", "edit");
  if (kind === "image" && url) add("copy-image", "ph:image Copy image", "Put this picture on the clipboard", "share");
  if (stored) add("copy", "ph:link Copy as a link", "Copy the markdown that shows this file in a note or document", "share");
  if (editable) add("remove", "ph:trash Remove", spec.attachment ? `Delete “${label}” from this note` : `Take “${label}” out of this note`, "remove", { danger: true });
  const more = kebabMenu(items, `Actions for “${label}”`);
  more.querySelector("button").classList.add("att-card-more");
  card.append(open, more);
  return card;
}

//: The name every read-only surface already calls (a note's text, a
//: document, the graph's panel, the timeline): the card, with no Rename or
//: Remove, because none of those surfaces is where the file is written down.
function fileCard(name, url, size) {
  return attachmentCard({ name, url, size });
}

// LaTeX escapes that models reach for when they want a symbol (§35H).
//
// Screenshotted: a bullet reading "Jokes $\rightarrow$ Social Skills", with
// the LaTeX printed literally. That is not a markdown gap, the model was
// asked for an arrow and reached for the notation it saw most in training.
// Rendering a whole maths engine for this would be absurd; translating the
// dozen symbols that actually show up costs nothing and covers all of it.
//
// The prompt also asks for plain Unicode, which prevents most of these. This
// is the half that catches the model doing it anyway.
const LATEX_SYMBOLS = {
  rightarrow: "\u2192", to: "\u2192", longrightarrow: "\u27f6", Rightarrow: "\u21d2",
  leftarrow: "\u2190", gets: "\u2190", Leftarrow: "\u21d0",
  leftrightarrow: "\u2194", Leftrightarrow: "\u21d4", uparrow: "\u2191", downarrow: "\u2193",
  times: "\u00d7", div: "\u00f7", pm: "\u00b1", mp: "\u2213", cdot: "\u00b7",
  leq: "\u2264", le: "\u2264", geq: "\u2265", ge: "\u2265",
  neq: "\u2260", ne: "\u2260", approx: "\u2248", equiv: "\u2261", sim: "\u223c",
  ldots: "\u2026", dots: "\u2026", cdots: "\u22ef",
  infty: "\u221e", deg: "\u00b0", bullet: "\u2022", star: "\u2605",
  checkmark: "\u2713", surd: "\u221a", propto: "\u221d", therefore: "\u2234",
  alpha: "\u03b1", beta: "\u03b2", gamma: "\u03b3", delta: "\u03b4",
  lambda: "\u03bb", mu: "\u03bc", pi: "\u03c0", sigma: "\u03c3", omega: "\u03c9",
  Delta: "\u0394", Sigma: "\u03a3", Omega: "\u03a9",
};

//: **Inline maths, `$formula$` on one line** (INBOX 423c). Mirrors the
//: block delimiter's own currency guard (see `mdMathBlockFrom`'s comment):
//: no space just inside either `$` (a genuine `$ x $` is vanishingly rare
//: and a stray space is nearly always somebody's sentence), and the closing
//: `$` may not be immediately followed by a digit or a second `$` (a price
//: range, "$20 and $30", or a `$$…$$` display block's own second dollar).
//: The two lookarounds around the *opening* `$` (`(?<!\$)`, `(?!\$|\s)`) are
//: what keeps this from ever matching inside a `$$…$$` run at all: both
//: dollars of that pair fail one side or the other, so a display block is
//: never mistaken for two stray inline ones. Read by `unlatex` (which
//: decides what survives to be drawn as maths) and by `renderInlineMarkdown`
//: (which actually draws it); the same object so the two can never
//: disagree about what counts.
const INLINE_MATH_RE = /(?<!\$)\$(?!\$|\s)([^$\n]{1,300}?)(?<!\s)\$(?!\$|\d)/g;

function unlatex(text) {
  // The overwhelmingly common case: nothing to do, and not worth two regex
  // passes over every note and every streaming frame to find that out.
  if (!text || (!text.includes("\\") && !text.includes("$"))) return text;
  const swap = (s) =>
    s.replace(/\\([A-Za-z]+)/g, (whole, name) =>
      Object.prototype.hasOwnProperty.call(LATEX_SYMBOLS, name)
        ? LATEX_SYMBOLS[name]
        : whole
    );
  // The old rule, for everything INLINE_MATH_RE does not claim below:
  // inline maths delimiters are dropped only when the span is actually
  // maths *and* everything in it became plain characters.
  //
  // Both halves are load-bearing. Without the first, "cost $5 and $10 today"
  // is a matching span containing no commands, and the dollars vanish, a
  // notebook full of prices is a much more likely thing than a notebook full
  // of LaTeX. Without the second, a span still holding \frac or \sum gets
  // stripped of its delimiters and left as half-translated notation, which is
  // worse than leaving it alone: the user can at least read the source.
  const swapDollarSpans = (s) =>
    s.replace(/\$([^$\n]{1,200})\$/g, (whole, inner) => {
      if (!/\\[A-Za-z]/.test(inner)) return whole; // not maths: currency, prose
      const plain = swap(inner);
      return /\\[A-Za-z]/.test(plain) ? whole : plain;
    });
  //: A span INLINE_MATH_RE claims is carried through byte for byte, dollar
  //: signs and all: `renderInlineMarkdown` draws it as real maths, through
  //: the same TeX-to-MathML renderer the `$$` blocks already use, rather
  //: than this function reducing it to a Unicode stand-in symbol (what used
  //: to happen to `$\alpha$`, and what always happened to `$x$`: it has no
  //: `\command` for the old rule above to even notice). Everything between
  //: two such spans still gets the old rule, which is why this walks the
  //: text in segments instead of running one `.replace` over the whole
  //: string: the old rule's own `$…$` regex is looser than INLINE_MATH_RE
  //: (no spacing or digit guard) and would otherwise re-match and mangle
  //: the very span just carried through.
  INLINE_MATH_RE.lastIndex = 0;
  let out = "";
  let cursor = 0;
  let m;
  while ((m = INLINE_MATH_RE.exec(text))) {
    out += swap(swapDollarSpans(text.slice(cursor, m.index))) + m[0];
    cursor = INLINE_MATH_RE.lastIndex;
  }
  out += swap(swapDollarSpans(text.slice(cursor)));
  return out;
}

// `compact`: show the alt text, not the <img>, on a label-sized surface (a
// link chip, a sidebar button); the note card's body always gets the image.
//
// `options`, appendInline's differences from the note-card grammar:
//   - `dismissible` (default true): the note-card delete/lightbox chrome.
//     Chat, documents and table cells pass false: no note line to edit.
//   - `autolinkBareUrls` (default false): a plain `https://…` becomes a link.
//   - `underscoreSyntax` (default false): also `__bold__`/`_italic_`, using
//     INLINE_MD_LEGACY (see that constant for why it is a second pattern).
//   - `strikeTag` (default "s"): appendInline's callers use <del>; style.css
//     has separate rules for `.entry-content s` and `.answer del`.
//   - `applyLatex` (default true): appendInline never ran unlatex().
// The allow-list for anything a note's own text can turn into an href:
// web links, mail, this app's own paths and in-page anchors. Everything
// else (javascript:, data:, vbscript:, file:) becomes a dead link rather
// than a live one. Kept beside the renderer that needs it.
function safeHref(url) {
  const value = String(url || "").trim();
  // As a browser reads it: controls dropped (audit 1028 D14).
  const probe = value.replace(/[\0- \x7f]/g, "");
  if (/^(https?:|mailto:|tel:)/i.test(probe)) return value;
  if (/^[/#?.]/.test(probe) || !/^[a-z][a-z0-9+.-]*:/i.test(probe)) return value;
  return "#";
}

//: **CommonMark's angle-bracket autolink, `<https://example.com>`.** INBOX
//: 81: "Web search results in the Sources dropdown: links rendered as
//: Markdown links", with a screenshot of a model's table showing the raw
//: `<https://...>` text. Neither inline pattern here has ever matched that
//: form, so it fell through to plain prose and the reader saw the brackets.
//:
//: Rewritten to `[url](url)` *before* matching rather than added as another
//: alternative to `INLINE_MD`. That pattern's capture groups are addressed by
//: number in the renderer below, and its own comment records a bug where two
//: indices were off by two and every image in the app rendered "undefined":
//: adding a group in the middle of it is exactly how that happens again. A
//: pre-pass cannot move an index.
//:
//: Only http and https, which is the same allowlist `isRenderableUrl`
//: applies afterwards; the point of the check here is to leave anything else
//: (an HTML tag, `<3`, a generic like `Array<T>`) exactly as it was.
function expandAngleAutolinks(text) {
  //: Not after `](`: `[text](<url>)` is CommonMark's angle destination, the
  //: form the slash menu's Web link writes on a line of its own so the lone
  //: link card rule (CHAT_PLAN decision 12) leaves it an inline link.
  return String(text || "").replace(
    /(\]\()?<(https?:\/\/[^\s<>]{1,500})>/g,
    (whole, dest, url) => (dest ? whole : `[${url}](${url})`),
  );
}

//: A bare app address becomes `[Note 12](address)` before matching, as the
//: angle form above does (note text never autolinked a bare URL, and an app
//: link is the one a person pastes to click). Not inside a link, a code span
//: or angle brackets.
function linkAppAddresses(text) {
  return String(text || "").replace(/https?:\/\/[^\s<>()[\]`]*[^\s<>()[\]`.,;:!?]/g, (url, at, whole) => {
    const hash = appAddressHash(url);
    return hash && !/[([`<]/.test(whole.charAt(at - 1)) ? `[${appAddressLabel(hash).replace(/[[\]\n]/g, " ")}](${url})` : url;
  });
}

//: What a bare URL is shown as: the host without its `www.`, then the path
//: shortened to its last meaningful segment, so
//: `https://www.goodreads.com/series/319859-he-who-fights-with-monsters`
//: reads "goodreads.com / …he-who-fights-with-monsters". The query string and
//: fragment are dropped from the label (never from the link): they are
//: tracking and position, not identity. A string the URL parser refuses comes
//: back as it was, so a malformed address is still shown rather than hidden.
const READABLE_URL_SEGMENT = 40;

function readableUrl(url) {
  let parsed;
  try {
    parsed = new URL(url);
  } catch {
    return url;
  }
  const host = parsed.hostname.replace(/^www\./i, "");
  const segments = parsed.pathname.split("/").filter(Boolean);
  if (!segments.length) return host;
  let last = decodeURIComponent(segments.at(-1));
  if (last.length > READABLE_URL_SEGMENT) last = last.slice(0, READABLE_URL_SEGMENT - 1) + "\u2026";
  //: An ellipsis stands in for the middle of a deep path, so "site / … / page"
  //: still says there was more between them.
  return segments.length > 1 ? `${host} / \u2026 / ${last}` : `${host} / ${last}`;
}

//: **A picture at another address is never asked for** (audit 1029 N7). The
//: page's CSP (`img-src 'self' data: blob:`) refuses it, which read as
//: "deleted" and logged four errors a render. The card says so and links to
//: it instead of building the `<img>`.
//: The blank lines before a picture on its own line are the markdown's, not
//: the note's: kept, they stacked on the box's own margin into a 33px gap
//: under a sketch's caption (dog3-1026 row 15).
function appendPictureBox(element, box) {
  const before = element.lastChild?.lastChild || element.lastChild;
  if (before?.nodeType === Node.TEXT_NODE) before.textContent = before.textContent.trimEnd();
  element.appendChild(box);
}

function isRemoteImage(url) {
  return /^https?:\/\//i.test(url) && !url.startsWith(`${location.origin}/`);
}

function remoteImageNote(url) {
  const note = document.createElement("span");
  note.className = "entry-image-note";
  note.title = "This notebook works offline, so pictures from the web are not loaded.";
  const open = document.createElement("a");
  open.href = safeHref(url);
  open.target = "_blank";
  open.rel = "noopener noreferrer";
  open.textContent = "Open link";
  note.append("Remote image not loaded. ", open);
  return note;
}

//: A link label worth reading as inline markdown: it holds emphasis or code.
const LINK_LABEL_MARKUP = /[*_`~=]/;

function renderInlineMarkdown(element, text, terms, compact = false, options = {}) {
  const { underscoreSyntax = false, applyLatex = true } = options;
  // appendInline never cleared `element`, it only ever appended into a
  // freshly created element, except the task-list-checkbox case, which
  // appends a <input type=checkbox> *before* calling appendInline on the
  // rest of the item text. A `replaceChildren()` here would delete that
  // checkbox out from under it, so the note-card renderer's clear-first
  // behaviour is kept only for its own (non-legacy) callers.
  if (!underscoreSyntax) element.replaceChildren();
  if (applyLatex) text = unlatex(text);
  text = expandAngleAutolinks(text);
  if (!compact) text = linkAppAddresses(text);
  //: **Inline maths, cut out before the `**bold**`/`` `code` ``/link
  //: grammar below ever sees it** (INBOX 423c). A span INLINE_MATH_RE
  //: claims (its own comment has the exact rule) is drawn by the same
  //: TeX-to-MathML renderer the `$$` blocks use, one run of ordinary
  //: grammar-matching per gap between formulas rather than one run over the
  //: whole string, so `**bold**` either side of a formula still matches.
  //: A formula *inside* `**bold $x$ text**` does not come out bold: that
  //: would need maths as a token of the grammar below rather than a cut
  //: made before it runs, and nothing reported here asked for that.
  INLINE_MATH_RE.lastIndex = 0;
  let mathCursor = 0;
  let mathMatch;
  let sawMath = false;
  while ((mathMatch = INLINE_MATH_RE.exec(text))) {
    sawMath = true;
    if (mathMatch.index > mathCursor) {
      appendInlineRun(element, text.slice(mathCursor, mathMatch.index), terms, compact, options);
    }
    element.appendChild(mdInlineMathElement(mathMatch[1].trim()));
    mathCursor = INLINE_MATH_RE.lastIndex;
  }
  if (sawMath) {
    if (mathCursor < text.length) appendInlineRun(element, text.slice(mathCursor), terms, compact, options);
    return;
  }
  appendInlineRun(element, text, terms, compact, options);
}

//: The `**bold**`/`` `code` ``/link/image/highlight/bare-url grammar,
//: over one run of text `renderInlineMarkdown` has already established
//: holds no inline maths. Never clears `element`: a run is one piece of a
//: larger call that may already have appended earlier runs and maths nodes.
function appendInlineRun(element, text, terms, compact, options) {
  const { dismissible = true, autolinkBareUrls = false, underscoreSyntax = false, strikeTag = "s" } = options;
  const pattern = new RegExp((underscoreSyntax ? INLINE_MD_LEGACY : INLINE_MD).source, "g");
  let cursor = 0;
  let match;
  // Same reasoning as the clear-first skip above: appendInline appended
  // plain prose as a bare text node, never wrapped in a <span> (it never
  // had search terms to mark). Keeping that distinction means neither
  // mode's DOM shape moves for its own callers.
  const appendProse = (prose) => {
    if (underscoreSyntax) return appendPlainText(element, prose);
    const span = document.createElement("span");
    highlightIconsInto(span, prose, terms);
    element.appendChild(span);
  };
  while ((match = pattern.exec(text)) !== null) {
    if (match.index > cursor) appendProse(text.slice(cursor, match.index));
    // Every branch below consumes the whole match, so the cursor moves now.
    cursor = pattern.lastIndex;
    let code, bold, strike, markColour, mark, inkColour, ink, italic, imageAlt, imageUrl, linkText, linkUrl, bareUrl, runSpec, runText;
    if (underscoreSyntax) {
      let boldStar, boldUnderscore, italicStar, italicUnderscore;
      [
        , code, boldStar, boldUnderscore, strike, markColour, mark, inkColour, ink, italicStar, italicUnderscore,
        imageAlt, imageUrl, linkText, linkUrl, bareUrl, runSpec, runText,
      ] = match;
      bold = boldStar ?? boldUnderscore;
      italic = italicStar ?? italicUnderscore;
    } else {
      [, code, bold, strike, markColour, mark, inkColour, ink, italic, imageAlt, imageUrl, linkText, linkUrl, runSpec, runText] = match;
    }
    //: `[text](<url>)`, the angle destination expandAngleAutolinks leaves alone.
    if (linkUrl && /^<[^<>]+>$/.test(linkUrl)) linkUrl = linkUrl.slice(1, -1);
    // Images and links are their own element kinds, not a wrap-in-a-tag like
    // the four above: built and appended directly rather than falling
    // through to the generic `tag`/`node` shape below, since neither one
    // takes searched-term highlighting inside it (an <img> has no text to
    // highlight, and a link's own text isn't split into marks any more than
    // a code span's is).
    if (imageUrl !== undefined) {
      if (compact) {
        element.appendChild(document.createTextNode(imageAlt || "Image"));
      } else if (isRemoteImage(imageUrl)) {
        appendPictureBox(element, remoteImageNote(imageUrl));
      } else if (isRenderableUrl(imageUrl) && window.imageLayout?.isVideo(imageUrl)) {
        appendPictureBox(element, window.imageLayout.video(imageUrl, imageAlt));
      } else if (isRenderableUrl(imageUrl) && !window.imageLayout && /\.(?:mp4|webm)(?:[?#]|$)/i.test(imageUrl)) {
        //: Drawn before the library bundle (image-layout.js) has loaded: a bare player, never a broken <img> (L-documents-75).
        element.appendChild(Object.assign(document.createElement("video"), { controls: true, preload: "metadata", src: mediaSrc(imageUrl) }));
      } else if (isRenderableUrl(imageUrl)) {
        const img = document.createElement("img");
        img.src = mediaSrc(imageUrl);
        img.alt = imageAlt || "";
        img.className = dismissible ? "attachment-thumb" : "entry-inline-image";
        img.loading = "lazy";
        if (!dismissible) {
          element.appendChild(img);
          window.imageLayout?.(img);
          continue;
        }
        const wrapper = document.createElement("span");
        wrapper.className = "thumb-wrap";
        img.addEventListener("click", (e) => {
          e.stopPropagation();
          openLightbox([{ filename: imageAlt || "Image", getUrl: () => mediaSrc(imageUrl) }], 0);
        });
        const dismissBtn = document.createElement("span");
        dismissBtn.className = "unlink";
        dismissBtn.title = "Remove image from note";
        setLabel(dismissBtn, "ph:x"); // raw "×" glyph vs Phosphor icon font mismatch mis-centers the icon
        // `match` is one `let` reused by every pass of the while loop and is
        // `null` by the time anyone clicks, so each button captures its own
        // text here ("the remove button doesn't work").
        const originalText = match[0];
        dismissBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          wrapper.dispatchEvent(new CustomEvent("remove-inline-image", {
            bubbles: true,
            detail: { originalText }
          }));
        });
        makeUnlinkAccessible(dismissBtn);
        wrapper.appendChild(img);
        wrapper.appendChild(dismissBtn);
        // Asked for directly: a deleted image left a broken-image glyph in
        // the note that referenced it, a closable "deleted" box instead.
        // Only dismisses the placeholder from this render; the note's own
        // markdown line is left alone; editing it back out is a further,
        // separate feature.
        img.addEventListener("error", async () => {
          if (await keptAsLockedPicture(img)) return; // sealed, not deleted (L-general-790)
          const placeholder = Object.assign(document.createElement("span"), { className: "entry-image-note" });
          placeholder.append(document.createTextNode(`${imageAlt || "Image"} deleted`));
          const dismiss = document.createElement("span");
          dismiss.className = "unlink";
          dismiss.title = "Dismiss";
          setLabel(dismiss, "ph:x"); // raw "×" glyph vs Phosphor icon font mismatch mis-centers the icon
          dismiss.addEventListener("click", (e) => { e.stopPropagation(); placeholder.remove(); });
          makeUnlinkAccessible(dismiss);
          placeholder.appendChild(dismiss);
          wrapper.replaceWith(placeholder);
        });
        appendPictureBox(element, wrapper);
        window.imageLayout?.(img);
      } else {
        element.appendChild(document.createTextNode(match[0]));
      }
      continue;
    }
    if (linkUrl !== undefined) {
      if (isRenderableUrl(linkUrl)) {
        const iconClass = attachmentIconClass(linkUrl);
        if (iconClass) {
          // **A file, not a link: this fixes a dead end.** A plain
          // `<a href="/media/x.pdf">` navigates without the `X-Auth-Token`
          // header, so the browser left the app for the unlock guard's 401
          // JSON, with no way back in the desktop shell. The lightbox already
          // reads these files (`/media/text`); a note's own files now go to
          // it. `compact` (a preview row, a chip) has room for a line, not a card.
          element.appendChild(
            compact ? fileChip(linkText, linkUrl) : fileCard(linkText, linkUrl)
          );
        } else {
          const a = document.createElement("a");
          // Only schemes a note may point at. A `[x](javascript:...)` link
          // would otherwise be a click-to-run script in a note that came
          // from an import or a shared file; the CSP blocks it today, and
          // this is the second lock in case the CSP is ever loosened.
          //: An address of this app (INBOX 483) is the hash alone, so a click
          //: opens the view in this window; other web links open a new tab.
          const linkTarget = appAddressHash(linkUrl) || linkUrl;
          a.href = safeHref(linkTarget);
          if (linkTarget === linkUrl && /^https?:\/\//i.test(linkUrl)) {
            a.target = "_blank";
            a.rel = "noopener noreferrer";
          }
          //: `[https://x.com/a/b](https://x.com/a/b)` is how a model writes a
          //: bare URL when it has been told to use markdown: the same address
          //: twice, and the same wall of slug on screen. Shown as the bare
          //: form is (see `readableUrl` below); a link whose words differ from
          //: its address is a real label and is left alone.
          const labelIsTheUrl = !linkText.trim() || linkText.trim() === linkUrl.trim();
          if (labelIsTheUrl) a.title = linkUrl;
          if (!labelIsTheUrl && LINK_LABEL_MARKUP.test(linkText)) {
            //: `[**Title**](#/note/3)`: the composer's own link for a bold
            //: title (owner, 2026-10-27: the weekly digest showed the
            //: asterisks). The label is read as inline text again, so bold,
            //: italic and code draw inside the link; no bare-URL autolink
            //: (no link inside a link) and compact (no picture inside one).
            appendInlineRun(a, linkText, terms, true, { ...options, autolinkBareUrls: false, dismissible: false });
          } else {
            highlightInto(a, labelIsTheUrl ? (/^https?:/i.test(linkUrl) ? readableUrl(linkUrl) : appAddressLabel(linkTarget)) : linkText, terms);
          }
          element.appendChild(a);
        }
      } else {
        element.appendChild(document.createTextNode(match[0]));
      }
      continue;
    }
    if (bareUrl !== undefined) {
      if (autolinkBareUrls) {
        const a = document.createElement("a");
        a.href = bareUrl;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        //: The address is the tooltip; the words are the site and the path
        //: (`readableUrl`), since nobody reads a hundred-character slug.
        a.title = bareUrl;
        highlightInto(a, readableUrl(bareUrl), terms);
        element.appendChild(a);
      } else {
        const span = document.createElement("span");
        highlightInto(span, bareUrl, terms);
        element.appendChild(span);
      }
      continue;
    }
    //: A run (`{{size=24 ink=red|words}}`, documents.js `mdRunNode`): its words are read as inline text again, so bold or
    //: a link inside it still draws. Drawn plain until the Library's scripts are in (the grammar is here so a preview and
    //: a search read the words either way).
    if (runText !== undefined) {
      const [node, host] = typeof mdRunNode === "function" ? mdRunNode(runSpec) : Array(2).fill(document.createElement("span"));
      appendInlineRun(host, runText, terms, compact, options);
      element.appendChild(node);
      continue;
    }
    if (match.groups?.htmlmark) { const el = document.createElement(match.groups.htmlmark); highlightInto(el, match[match.length - 1], terms); element.appendChild(el); continue; }
    const tag = code
      ? "code"
      : bold
        ? "strong"
        : strike
          ? strikeTag
          : mark
            ? "mark"
            : ink
              ? "span"
              : "em";
    const node = document.createElement(tag);
    // Distinguishes a `==highlight==` from highlightInto's own <mark> below
    // (used for search-term matches), same tag, different meaning, so they
    // need different styling or a highlighted note reads as "this matched
    // your search" with no search active.
    // `++red|text++`, a foreground colour, the counterpart to the highlight's
    // background one. The colour is part of a class name, never an inline
    // style: this app's CSP rejects inline styles outright (a whole batch of
    // them was found doing nothing once), and a closed allowlist means every
    // colour that can be typed has a theme-aware rule written for it.
    if (ink) node.className = `text-ink text-ink-${inkColour}`;
    if (mark) {
      // `==text==` is the plain (yellow) highlight; `==green|text==` picks one
      // of a small named set. An allowlist baked into the pattern itself, not
      // a free-form colour: the value lands in a class name, and every colour
      // that can appear here therefore has a stylesheet rule written for it
      // (05-sidebars-themes.css) that is theme-aware in both light and dark.
      node.className = markColour
        ? `text-highlight text-highlight-${markColour}`
        : "text-highlight";
    }
    // A code span is literal by definition, so it is never searched-highlighted
    // into pieces: the rest still is, or filtering would stop marking any
    // word that happened to sit inside emphasis.
    if (code) node.textContent = code;
    else highlightInto(node, bold || strike || mark || ink || italic, terms);
    element.appendChild(node);
  }
  if (cursor < text.length) appendProse(text.slice(cursor));
}

// Inline formatting: **bold**/__bold__, *italic*/_italic_, `code`, ~~strike~~,
// ==highlight==, [text](http…url), images, and bare http(s) URLs. Built with textContent
// only: note/answer text can never inject markup. Was its own ~90-line
// hand-rolled parser with its own `isRenderableUrl` gate call; now a thin
// wrapper over renderInlineMarkdown (ROADMAP.md §0/§2): see that function's
// `options` comment for exactly which behaviours these five overrides
// reproduce and why each one is there.
function appendInline(parent, text) {
  renderInlineMarkdown(parent, text, [], false, {
    dismissible: false,
    autolinkBareUrls: true,
    underscoreSyntax: true,
    // `.answer del`/`.bubble-answer del`/`.dash-body del` (style.css) style
    // this tag specifically: appendInline's own callers always used <del>,
    // not the note-card renderer's <s>, and the CSS was written for that.
    strikeTag: "del",
    applyLatex: false,
  });
}

// Mirrors manager.extract_title's own rule (the first non-blank line, and
// only that line) so the body shown under a title never repeats it, called
// only when the backend has already said this note has a title, so this
// never has to decide on its own whether a line "looks like" a heading.
function bodyWithoutTitleLine(content) {
  const lines = stripFrontmatter(content).split("\n");
  let i = 0;
  while (i < lines.length && lines[i].trim() === "") i++;
  if (i >= lines.length) return content;
  lines.splice(i, 1);
  //: Every blank line after the title, not one: a second left the clamped
  //: preview with nothing but its "..." (INBOX 458).
  while (lines[i] !== undefined && lines[i].trim() === "") lines.splice(i, 1);
  return lines.join("\n");
}

// The note a [[wiki link]] names, or null.
//
// One resolver, because there were two: renderNoteText matched notes by the
// opening words and layerDocWikiLinks matched documents by exact title, so the
// same [[name]] meant different things depending on which pane rendered it.
// Notes are matched first and by prefix (that is what the "[[" menu inserts:
// a note's opening words, `editorLinkMatches`); documents fall back to an exact,
// case-insensitive title. Private notes are never a target: they cannot be
// linked, and resolving to one would leak that it exists.
//: **The lowercased forms a wiki lookup compares against, computed once per note, not per link.**
//: Lowercasing every note's whole body twice per `[[link]]` (`opening` and `openingTitle`, the plain form and the one
//: with its heading marker stripped) cost 267 ms of self time in 14 s of ordinary use at
//: four thousand notes. The forms are cached on the entry, keyed by the content they came from (an edit
//: invalidates them by construction), and only the first `WIKI_PREFIX_MAX` characters are lowercased, since every
//: comparison is a `startsWith` against a title; a longer needle falls back to the full string.
const WIKI_PREFIX_MAX = 300;

function wikiForms(entry, needleLength) {
  const content = entry.content || "";
  if (needleLength > WIKI_PREFIX_MAX) {
    const full = content.toLowerCase();
    return { opening: full, title: full.replace(/^#{1,6}[ \t]*/, "") };
  }
  if (entry._wikiSrc !== content) {
    const head = content.slice(0, WIKI_PREFIX_MAX).toLowerCase();
    entry._wikiSrc = content;
    entry._wikiOpening = head;
    entry._wikiTitle = head.replace(/^#{1,6}[ \t]*/, "");
  }
  return { opening: entry._wikiOpening, title: entry._wikiTitle };
}

//: The same trick for the imported-vault path: a file stem is derived from
//: `source_path` with a split, a pop and a regex, which was also being redone
//: per link per note.
function wikiStem(entry) {
  const path = entry.source_path || "";
  if (entry._wikiStemSrc !== path) {
    entry._wikiStemSrc = path;
    entry._wikiStem = path.split("/").pop().replace(/\.(md|markdown)$/i, "").toLowerCase();
  }
  return entry._wikiStem;
}

//: **A board or a map named by its id**, the form the "/" menu and "Add to a note" write: `board:12|House jobs`,
//: `map:12|The house` (INBOX 309). An id, not the title every other `[[link]]` uses: a renamed board and a deleted
//: one look the same to a title resolver, silently. The title travels with it anyway, as the tombstone's name and
//: because `_reference_rows` (routes_entries.py) counts references by a LIKE on the label. `whiteboard` and
//: `mindmap` are accepted spellings of the same two things.
const BOARD_REF_PATTERN = /^\s*(board|whiteboard|map|mindmap)\s*:\s*(\d{1,9})\s*(?:\|\s*([^|]*))?$/i;

function boardEmbedRef(name) {
  const match = BOARD_REF_PATTERN.exec(String(name || ""));
  if (!match) return null;
  return {
    id: Number(match[2]),
    title: (match[3] || "").trim(),
    //: What the writer *said* it was, used only until the board itself is
    //: found: the board's own `type` is the truth, and a map turned into a
    //: whiteboard after the note was written should draw as a whiteboard.
    map: /map/i.test(match[1]),
  };
}

//: The board a reference points at, or null when it is really gone.
//:
//: Two lookups, in this order. The id is exact and is what the writer meant.
//: The title is the fallback for the one case an id cannot survive: a board
//: exported and imported again, or restored from a backup, keeps its name and
//: takes a new id. Trying it before calling anything missing is the difference
//: between a tombstone that is right and one that is merely early.
function boardEmbedTarget(ref) {
  if (!ref || !ref.id) return null;
  const byId = mapBoardById(ref.id);
  if (byId) return byId;
  if (!ref.title) return null;
  return mapBoardTitled(ref.title.toLowerCase());
}

function resolveWikiTarget(name) {
  //: An id-addressed board is answered before anything is lower-cased or
  //: scanned: it names exactly one thing, and the notes-then-documents walk
  //: below could only ever find something else called "board:12".
  const ref = boardEmbedRef(name);
  if (ref) {
    const board = boardEmbedTarget(ref);
    return board ? { kind: "board", entry: board } : null;
  }
  //: `[[Target|Shown]]` finds the note by its target (`wikiLinkTarget`).
  const needle = String(wikiLinkTarget(name) || "").trim().toLowerCase();
  if (!needle) return null;
  const entries = typeof allEntries !== "undefined" ? allEntries : [];
  //: **A vault's links name the file.** An imported note carries the path it
  //: came from, and Obsidian writes `[[Roadmap]]` for `Projects/Roadmap.md`, 
  //: so this is tried first, and matched exactly: a file called "Index"
  //: should not lose to a note that merely opens with the word "index". Same
  //: rule as `find_by_wiki_name` in entry/manager.py, which is what makes the
  //: link the backend stores and the link this pane draws point at one note.
  const vaultNote = entries.find(
    (e) => !e.is_private && e.source_path && wikiStem(e) === needle
  );
  if (vaultNote) return { kind: "note", entry: vaultNote };
  //: **A board is a link target, and it is not a note.** MINDMAP_PLAN.md §5
  //: item 12 asks for a map chip in note bodies, and the `@`/`[[` picker in
  //: editor.js has offered boards as targets since it was written, so the
  //: link could already be *typed* and resolved to something. What it resolved
  //: to was `{kind: "note"}`, and the click called `flashEntry`, which scrolls
  //: the Notes tab to a row that is not there: a board is filtered out of
  //: every note list in the app. So the link worked, looked like a note, and
  //: went nowhere.
  //:
  //: Matched on the board's *title* with the `# ` stripped, and by prefix on
  //: the raw content underneath, because both forms exist in real notes: the
  //: picker used to insert the whole first line (`[[# My map]]`) and now
  //: inserts the title (`[[My map]]`).
  //:
  //: **Read from the board index, not from `allEntries`.** `GET /entries` is
  //: the notes list and no longer carries boards at all (see its `boards`
  //: parameter, a map called "test" was showing up as a note, reported), so
  //: this used to resolve against a list that will not have the board in it.
  //: `mapBoardIndexCache` is `/whiteboard/boards`, which is the list of
  //: boards by definition, and it is already loaded for the map chips.
  const board = mapBoardTitled(needle);
  if (board) return { kind: "board", entry: board };
  //: **Two ways a note's opening words can be written, and both resolve.** The
  //: `[[` picker inserts the note's first line *verbatim*, `# ` and all, so
  //: matching the content by prefix is what makes `[[# Girl with bell]]`
  //: resolve. Anybody typing a link by hand writes the title they can see,
  //: `[[Girl with bell]]`, and that matched nothing at all: the note's content
  //: starts with the hash, so the prefix test failed on the first character.
  //: Reported by the agent that built the document embeds, which had to avoid
  //: the shape in its own fixture.
  //:
  //: The second comparison strips a leading heading marker from the *content*
  //: rather than adding one to the needle, because the marker is one to six
  //: hashes and any amount of space, and the content is where that is known.
  //: One pass, not a `filter` into a four thousand entry array followed by
  //: two `find`s over it. The plain-opening match still wins over the
  //: marker-stripped one, which is what the two passes were for: it is
  //: remembered rather than searched for twice.
  let note = null;
  let titleMatch = null;
  for (const entry of entries) {
    if (entry.is_private || entry.is_board) continue;
    const forms = wikiForms(entry, needle.length);
    if (forms.opening.startsWith(needle)) {
      note = entry;
      break;
    }
    if (!titleMatch && forms.title.startsWith(needle)) titleMatch = entry;
  }
  note = note || titleMatch;
  if (note) return { kind: "note", entry: note };
  //: **The document list the documents editor holds, when this one is
  //: empty.** `editorDocumentCache` is filled only once the `[[` picker has
  //: been opened, so until then every `![[A document]]` in the Read view said
  //: "Nothing called A document yet" while the Live view of the same line,
  //: which resolves through documents.js's own `docs`, drew it: two views of
  //: one line disagreeing (found by `scratchpad/ui-sweeps/blockbar.js`).
  const cached = typeof editorDocumentCache !== "undefined" && editorDocumentCache?.length
    ? editorDocumentCache
    : null;
  const docList = cached || (typeof docs !== "undefined" && Array.isArray(docs) ? docs : []);
  if (!docList.length) loadEmbedDocuments();
  const doc =
    docList.find((d) => (d.title || "").trim().toLowerCase() === needle) ||
    //: Reported directly: "still cant open note links from the document
    //: editor", on a link whose visible text ended mid-word ("...and
    //: progr"). Exact match only fails both plausible causes of that: a
    //: shorter string was written into the `[[...]]` than the document's
    //: current title (however that happened), or the document was
    //: retitled after the link was made. A prefix match is the same
    //: fallback `note` above already gets for exactly the same reason,
    //: and a link that is a genuine prefix of a longer title is a much
    //: likelier accident than two documents sharing one.
    docList.find((d) => (d.title || "").trim().toLowerCase().startsWith(needle));
  if (doc) return { kind: "document", doc };
  return null;
}

//: **Documents for a note card's embeds, fetched once** (review 1107): on the Notes tab nothing had filled the documents list yet
//: (`docs` is the Library's, `editorDocumentCache` the `[[` picker's), so a note holding `![[A diagram]]` drew "Nothing called
//: ... yet" for a diagram that exists, also after a reload. The first miss asks for the list, then the cards are drawn again.
let embedDocumentsAsked = false;
function loadEmbedDocuments() {
  if (embedDocumentsAsked) return;
  embedDocumentsAsked = true;
  apiPagedList("/documents", DOCUMENTS_PAGE_SIZE)
    .then((list) => {
      if (!list.length) return;
      editorDocumentCache = list;
      renderEntries();
    })
    .catch(() => {});
}

// A note card's text: block constructs first, then the inline pass.
// Not renderMarkdown: this pass keeps search-term highlighting. Block
// constructs are handled here; the rest is inline, appended to `element`.
function renderNoteText(element, text, terms, prose = (s) => s) {
  element.replaceChildren();
  const lines = String(text ?? "").replace(/\r\n/g, "\n").split("\n");
  let buffer = [];
  const flush = () => {
    if (!buffer.length) return;
    renderNoteInline(element, prose(buffer.join("\n")), terms);
    buffer = [];
  };

  let i = 0;
  while (i < lines.length) {
    const line = lines[i];

    const embedded = line.match(/^\s*!\[\[([^[\]]{1,120})\]\]\s*$/);
    if (embedded) {
      flush();
      element.appendChild(mdEmbedElement(embedded[1].trim(), 0));
      i++;
      continue;
    }

    //: The structural blocks the "/" menu writes (INBOX 421 b: they had to
    //: work "in documents and notes"), through the same builders the page
    //: renderer uses. A column is rendered by this function, so it keeps the
    //: card's search highlighting.
    const columns = mdColumnsFrom(lines, i);
    if (columns) {
      flush();
      element.appendChild(mdColumnsElement(columns.columns, (host, body) => renderNoteText(host, body, terms, prose)));
      i = columns.end;
      continue;
    }
    //: **A table or a code fence draws as it does everywhere else** (audit
    //: 1029 N8: the card showed `| a | b |` and the fence's backticks as
    //: text). Search terms are not marked inside the block.
    const blockEnd = mdBlockEnd(lines, i);
    if (blockEnd) {
      flush();
      const box = document.createElement("div");
      box.className = "entry-md-block";
      renderMarkdown(box, lines.slice(i, blockEnd).join("\n"));
      element.appendChild(box);
      i = blockEnd;
      continue;
    }
    const maths = mdMathBlockFrom(lines, i);
    if (maths) {
      flush();
      element.appendChild(mdMathElement(maths.tex));
      i = maths.end;
      continue;
    }
    const rule = mdDividerKind(line);
    if (rule) {
      flush();
      element.appendChild(mdRuleElement(rule));
      i++;
      continue;
    }
    //: The contents block: the note's headings, indented by level.
    if (MD_TOC_LINE.test(line)) {
      flush();
      const toc = mdTocElement();
      const list = toc.querySelector(".md-toc-list");
      const entries = mdTocEntries(lines.join("\n"));
      const top = entries.length ? Math.min(...entries.map((e) => e.level)) : 1;
      for (const entry of entries) {
        const item = document.createElement("li");
        item.className = `md-toc-item md-toc-depth-${Math.min(3, entry.level - top)}`;
        renderInlineMarkdown(item, entry.text, terms);
        list.appendChild(item);
      }
      if (!entries.length) {
        const empty = document.createElement("li");
        empty.className = "md-toc-empty";
        empty.textContent = "Headings you add appear here.";
        list.appendChild(empty);
      }
      element.appendChild(toc);
      i++;
      continue;
    }

    if (/^\s*>\s?/.test(line)) {
      const quoted = [];
      let j = i;
      while (j < lines.length && /^\s*>\s?/.test(lines[j])) {
        quoted.push(lines[j].replace(/^\s*>\s?/, ""));
        j++;
      }
      const box = mdCalloutElement(quoted, 0);
      if (box) {
        flush();
        element.appendChild(box);
        i = j;
        continue;
      }
      //: A plain quote draws as one (audit 1031 N26); its body goes back through this
      //: function, so nested quotes nest and search words stay marked.
      flush();
      element.appendChild(mdQuoteElement(quoted, (host, body) => renderNoteText(host, body.join("\n"), terms, prose)));
      i = j;
      continue;
    }

    //: **A task reads as a task** (qa-1005): "- [x] Beta invite list" was the
    //: card's own text, dash and brackets included, where the note page and a
    //: document draw the same line as a box (`.md-task`, navigation.js).
    //: Inline, so the card stays one paragraph and its clamp and highlighting
    //: work as before; the line breaks either side stay in the text, and the
    //: empty buffer entry is the break after it (`flush` joins with "\n").
    const task = line.match(/^\s*[-*+]\s+\[([ xX])\]\s+(.*)$/);
    if (task) {
      flush();
      if (element.childNodes.length) element.append("\n");
      const item = document.createElement("span");
      item.className = "entry-task";
      const box = document.createElement("input");
      box.type = "checkbox";
      box.disabled = true;
      box.checked = task[1].toLowerCase() === "x";
      //: axe `label` (critical, 20 boxes): the box sat beside its words with
      //: no name of its own. The state comes first so a screen reader says it
      //: before the sentence, and the words are the task with its markdown
      //: marks taken off, as the card draws them.
      box.setAttribute("aria-label", `${box.checked ? "Done" : "To do"}: ${task[2].replace(/[*_`~]|\[\[|\]\]/g, "").trim()}`);
      //: A disabled control says why (vibecheck, "muted disabled"): the card is
      //: a preview, and a note's tasks are ticked on its own page. The words
      //: carry it, not the box: a disabled box swallows the tap (no click, an
      //: 18px dead spot in a card that opens on tap), so the box lets it fall
      //: through (`pointer-events: none`) and the tooltip cannot live on it.
      item.title = "Open the note to tick this off";
      item.appendChild(box);
      renderNoteInline(item, task[2], terms);
      element.appendChild(item);
      buffer.push("");
      i++;
      continue;
    }

    //: A heading line is a span the Headings row of the ⋯ menu can scroll to
    //: (S74); drawn as the text it always was, hashes off.
    const heading = /^#{1,6}[ \t]+(\S.*?)(?:\s+#+)?\s*$/.exec(line);
    if (heading) {
      flush();
      if (element.childNodes.length) element.append("\n");
      renderNoteInline(element.appendChild(Object.assign(document.createElement("span"), { className: "note-heading" })), heading[1], terms);
      buffer.push("");
      i++;
      continue;
    }

    buffer.push(line);
    i++;
  }
  flush(); noteRowGlance(element);
}

// The inline half: [[wiki links]], emphasis, and search-term highlighting.
// Appends to `parent`; does not clear it.
function renderNoteInline(element, text, terms) {
  const pattern = /\[\[([^[\]]{1,120})\]\]/g;
  let cursor = 0;
  let match;
  while ((match = pattern.exec(text)) !== null) {
    if (match.index > cursor) {
      const span = document.createElement("span");
      renderInlineMarkdown(span, text.slice(cursor, match.index), terms);
      element.appendChild(span);
    }
    const name = match[1].trim();
    //: **A link that names a map draws as a map chip** (MINDMAP_PLAN.md §5
    //: item 12: "note bodies"). Resolved here rather than on click, which is
    //: what every other kind still does, because the *shape* of the control
    //: depends on the answer: a chip carries the map's icon and node count,
    //: and neither can be decided after the element is already on screen.
    //: One `find` over `allEntries` per wiki link, on a list that is already
    //: in memory: the same lookup the click handler was doing anyway.
    const mapTarget = resolveWikiTarget(name);
    if (mapTarget && mapTarget.kind === "board") {
      const board = mapBoardById(mapTarget.entry.id) || {
        id: mapTarget.entry.id,
        title: name,
        type: "map",
      };
      element.appendChild(mapChip(board));
      cursor = pattern.lastIndex;
      continue;
    }
    const link = document.createElement("button");
    link.type = "button";
    link.className = "wiki-link";
    link.dataset.wiki = name;
    const label = wikiLinkLabel(name);
    link.textContent = label;
    link.title = `Go to the note starting "${label}"`;
    link.addEventListener("click", (event) => {
      event.stopPropagation();
      const target = resolveWikiTarget(name);
      if (target && target.kind === "note") flashEntry(target.entry.id);
      else if (target && target.kind === "board") openWhiteboardBoard(target.entry.id);
      else if (target && target.kind === "document") openDocument(target.doc.id);
      // Nothing by that name yet, offer to make it rather than dead-ending.
      // A link you typed on purpose is the clearest possible statement that
      // the thing should exist; making the user go and create it by hand, then
      // come back, is the friction this removes.
      else offerToCreateWikiTarget(name);
    });
    element.appendChild(link);
    //: A link to nothing says so and offers the note (audit 1029 N22).
    if (!mapTarget && wikiLinkTarget(name).trim()) {
      element.appendChild(chip("Create", "", (event) => { event.stopPropagation(); offerToCreateWikiTarget(name); }));
    }
    cursor = pattern.lastIndex;
  }
  if (cursor < text.length) {
    const span = document.createElement("span");
    renderInlineMarkdown(span, text.slice(cursor), terms);
    element.appendChild(span);
  }
}

//: `terms` is "the words to highlight", and **every caller that has nothing to
//: highlight passes something falsy rather than `[]`**, `chatSourcesPanel`
//: passes a literal `null`, which is what a snippet with no search behind it
//: honestly is. This read `terms.length` directly and threw
//: `Cannot read properties of null (reading 'length')`.
//:
//: The throw is worth recording because of where it landed rather than what it
//: was. `renderInlineMarkdown` is called while a saved conversation's Sources
//: panel is being built, which happens inside `openConversation`, so the
//: exception aborted the rest of that function, including the
//: `loadConversationList()` at its end that repaints the sidebar. Reported as
//: "I clicked on other chat conversations in the chat sidebar but the
//: conversations didnt visibly select in the sidebar": the click worked, the
//: fetch worked, and an unrelated null check three calls down stopped the row
//: from ever being marked. Nothing was logged where anyone would look.
//:
//: Normalised here, at the one place that reads it, rather than at each call
//: site: the next caller to pass `null` should not have to know either.
//: **`:ph-name:` is an icon in the reading view** (MINDMAP_PLAN.md decision
//: 46): the token the icon and emoji picker inserts for a Phosphor icon,
//: drawn as the glyph in prose (never inside code: only the plain runs of
//: `appendInlineRun` come here) and left as its words for every other reader.
//: The name is held to Phosphor's own character set, and it is only ever a
//: class: nothing typed reaches the markup.
const INLINE_ICON_RE = /:ph-([a-z0-9-]+):/g;

function appendPlainText(element, text) {
  let cursor = 0;
  for (const match of text.matchAll(/\[([ xX])\](?!\S)|:ph-([a-z0-9-]+):/g)) {
    const icon = match[2] && appendPlainText.icon?.(match[2]);
    if (match[2] && !icon) continue;
    element.append(text.slice(cursor, match.index));
    if (icon) element.append(icon);
    else {
      const box = document.createElement("input");
      box.type = "checkbox";
      box.className = "md-task-inline";
      box.disabled = true;
      box.checked = match[1] !== " ";
      box.ariaLabel = box.checked ? "Done" : "Not done";
      element.append(box);
    }
    cursor = match.index + match[0].length;
  }
  element.append(text.slice(cursor));
}

function highlightIconsInto(element, text, terms) {
  if (!text.includes(":ph-")) {
    highlightInto(element, text, terms);
    return;
  }
  element.replaceChildren();
  let cursor = 0;
  for (const match of text.matchAll(INLINE_ICON_RE)) {
    if (match.index > cursor) {
      const part = document.createElement("span");
      highlightInto(part, text.slice(cursor, match.index), terms);
      element.appendChild(part);
    }
    const icon = document.createElement("i");
    icon.className = `ph ph-${match[1]} md-inline-icon`;
    icon.setAttribute("role", "img");
    icon.setAttribute("aria-label", match[1].replace(/-/g, " "));
    element.appendChild(icon);
    cursor = match.index + match[0].length;
  }
  if (cursor < text.length) {
    const part = document.createElement("span");
    highlightInto(part, text.slice(cursor), terms);
    element.appendChild(part);
  }
}

function highlightInto(element, text, terms) {
  element.replaceChildren();
  if (!terms || !terms.length) {
    element.textContent = text;
    return;
  }
  // One pass, longest terms first so "bread rolls" wins over "bread".
  const ordered = [...terms].sort((a, b) => b.length - a.length);
  const lower = text.toLowerCase();
  let cursor = 0;
  while (cursor < text.length) {
    let bestAt = -1;
    let bestTerm = "";
    for (const term of ordered) {
      const at = lower.indexOf(term, cursor);
      if (at !== -1 && (bestAt === -1 || at < bestAt)) {
        bestAt = at;
        bestTerm = term;
      }
    }
    if (bestAt === -1) {
      element.appendChild(document.createTextNode(text.slice(cursor)));
      return;
    }
    if (bestAt > cursor) {
      element.appendChild(document.createTextNode(text.slice(cursor, bestAt)));
    }
    const mark = document.createElement("mark");
    mark.textContent = text.slice(bestAt, bestAt + bestTerm.length);
    element.appendChild(mark);
    cursor = bestAt + bestTerm.length;
  }
}

// Sort comparator for the chosen mode (Wave J). Pinned always floats to
// the top first, matching the server's own ordering.
function noteEditedTime(entry) {
  return Date.parse(entry.edited_at || entry.created_at || "") || 0;
}

function noteSortName(entry) {
  return (entry.title || notePreviewText(entry.content || "") || "").replace(/^[#\s]+/, "").trim();
}

function sortEntries(entries) {
  const byPinned = (a, b) => Number(b.pinned) - Number(a.pinned);
  const modes = {
    newest: (a, b) => b.id - a.id,
    oldest: (a, b) => a.id - b.id,
    //: `edited_at` is set only when a person changes the text, title, tags or
    //: category (not on opening or filing); a note never edited counts from
    //: when it was written (INBOX 432).
    edited: (a, b) => noteEditedTime(b) - noteEditedTime(a) || b.id - a.id,
    //: By what the card shows as its name, not the raw text (INBOX 432:
    //: every "# " heading sorted first), and "note 2" before "note 10".
    az: (a, b) => noteSortName(a).localeCompare(noteSortName(b), undefined, { numeric: true, sensitivity: "base" }),
    "most-used": (a, b) => b.access_count - a.access_count || b.id - a.id,
    //: The server's own fading order, by position rather than by a score
    //: recomputed here: `ai/resurface.py` weighs age, links and opens, and a
    //: second copy of those weights in the browser is the two-answers shape
    //: this app has paid for before. A note the ranking has not reached (it
    //: is capped, and a dismissed note is not in it) sorts after every note
    //: that is in it, rather than jumping to the top on a missing key.
    forgotten: (a, b) => {
      const far = forgottenOrder.size + 1;
      return (forgottenOrder.get(a.id) ?? far) - (forgottenOrder.get(b.id) ?? far) || b.id - a.id;
    },
  };
  //: A Semantic search under the default order is a ranking, so it is shown
  //: ranked (best first); it used to be re-sorted newest first here, which
  //: threw away the only thing the toggle computes. Any other sort the person
  //: chose is still theirs.
  const ranked = noteSort === "newest" && noteSemanticLoaded() && noteEngine.rank.size;
  const place = (e) => noteEngine.rank.get(e.id) ?? noteEngine.rank.size;
  const cmp = ranked ? (a, b) => place(a) - place(b) : modes[noteSort] || modes.newest;
  return [...entries].sort((a, b) => byPinned(a, b) || cmp(a, b));
}

const noteWindow = { win: null, fill: (li) => li, heights: new Map(), mode: "", items: null, list: null };

//: Kept while it still holds the list: the walk read the computed style of every
//: ancestor, which settled the page a Notes press had just drawn (88ms of style
//: at 4x, INBOX 1534). A resize forgets it, as the one place the scroller moves.
function notesScroller(list) {
  if (notesScroller.kept?.contains(list)) return notesScroller.kept;
  //: The Notes column is the scroller by its own rule (04-chat-dock-appearance.css,
  //: `#tab-notes .layout>.tab-main`), so it is found by selector: the walk's first
  //: computed-style read still cost 93ms of style at 4x on the first Notes press (L705).
  const column = list.closest("#tab-notes .layout > .tab-main");
  if (column) return (notesScroller.kept = column);
  for (let el = list.parentElement; el && el !== document.body; el = el.parentElement) {
    if (/(auto|scroll)/.test(getComputedStyle(el).overflowY)) return (notesScroller.kept = el);
  }
  return null;
}
onViewportResize({ write: () => (notesScroller.kept = null) });

//: Built on a first draw; unbuilt rows go in runs of `run` (L-world-class-873).
const NOTE_WINDOW = { first: 12, run: 50 };
//: **Note `id`'s row in the Notes list**, built or a shell, its run opened if
//: it was folded into one (L-world-class-873). Every lookup of a Notes row by
//: id comes here: a query alone misses a row inside a run.
function noteRowFor(id) {
  const list = document.getElementById("entry-list");
  if (!list || id == null || id === "") return null;
  if (noteWindow.win && noteWindow.list === list) {
    noteWindow.win.rowFor(Number(id));
    noteWindow.masonry?.changed();
  }
  const key = CSS.escape(String(id));
  return list.querySelector(`:scope > li[data-id="${key}"]`) || list.querySelector(`li[data-id="${key}"]`);
}

function renderWindowed(list, items, buildItem, { keep, afterChunk, settled, grown } = {}) {
  if (grown) {
    //: The window stays; the new rows join its end and the rows built say how many there are now.
    noteWindow.items = items;
    noteWindow.win.add(list, grown);
    noteWindow.masonry?.changed();
    for (const li of list.querySelectorAll(":scope > li[aria-setsize]")) li.setAttribute("aria-setsize", items.length);
    afterChunk?.();
    return;
  }
  noteWindow.win?.stop();
  if (noteWindow.mode !== notesViewMode) noteWindow.heights.clear();
  noteWindow.mode = notesViewMode;
  noteWindow.items = items;
  noteWindow.list = list;
  const win = windowRows(notesScroller(list), {
    heights: noteWindow.heights,
    guess: notesViewMode === "rows" ? 50 : 132,
    keyOf: (item) => item[0].id,
    run: NOTE_WINDOW.run,
    //: Cards sit `--space-3` apart (01-forms-settings.css); rows touch.
    gap: notesViewMode === "rows" ? "" : "var(--space-3)",
    tag: (li, item) => { li.dataset.id = item[0].id; },
    //: Built rows say where they are in the whole list; the shells are hidden
    //: from screen readers.
    build: (item, i) => {
      const li = buildItem(item, i);
      li.setAttribute("aria-posinset", i + 1);
      li.setAttribute("aria-setsize", noteWindow.items.length);
      return li;
    },
    stays: (li) => li.contains(document.activeElement) || Number(li.dataset.id) === appState.get("note")
      || li.matches(':has(textarea, details[open], [contenteditable="true"], .action-menu:not(.hidden))'),
    //: Every row the window builds or folds back is placed again in the Cards gallery (notes-list-view-late.js).
    onFill: (li) => {
      entryCardControls(li, li.tabIndex === 0);
      noteWindow.masonry?.changed();
    },
    onSettle: () => {
      noteWindow.masonry?.changed();
      settled?.();
    },
  });
  noteWindow.win = win;
  noteWindow.fill = win.fill;
  //: A redraw builds the rows that were built before it (the same place in
  //: the list), the note being jumped to or edited, or the first screenful.
  win.add(list, items, (item, i) => (keep.size ? keep.has(item[0].id) : i < NOTE_WINDOW.first));
  noteWindow.masonry?.changed();
  afterChunk?.();
}

// BACKLOG §77 item 1, the user-facing page-size control, deliberately kept
// separate from §86's scroll-chunking (`renderIncrementally`, library.js): that stays
// one continuous scroll under "All notes" (the default, and this function's
// no-op path). A numeric size instead slices whatever list renderEntries was
// about to paint down to one page and updates the Prev/Next bar.
//
// Threads are the one place this is a known, accepted simplification: a
// thread and its children can, at a page boundary, split across two pages
// (part 2 of §77, routing a wiki-link click to the *right* page, depends
// on sort/filter state and is scoped separately, not solved here).
function paginateNotesForDisplay(items) {
  const bar = $("notes-pagination");
  if (notesPageSize === "all") {
    bar.classList.add("hidden");
    return items;
  }
  const pageSize = Number(notesPageSize);
  const totalPages = Math.max(1, Math.ceil(items.length / pageSize));
  notesCurrentPage = Math.min(Math.max(1, notesCurrentPage), totalPages);
  const start = (notesCurrentPage - 1) * pageSize;
  //: One page is not paging: "Page 1 of 1" under a single note was a bar
  //: with nothing to do (INBOX 432).
  bar.classList.toggle("hidden", totalPages <= 1);
  $("notes-page-status").textContent = `Page ${notesCurrentPage} of ${totalPages}`;
  $("notes-page-prev").disabled = notesCurrentPage <= 1;
  $("notes-page-next").disabled = notesCurrentPage >= totalPages;
  return items.slice(start, start + pageSize);
}

// **The exact order the Notes list would paint, computed without painting
// it.** Split out of `renderEntries` (BACKLOG §77 item 2, routing a
// wiki-link click to the right *page*) so there is exactly one place that
// decides "what order do these notes render in", used both to actually
// render them and to answer "which page would note N land on" before a
// jump. Threads are the reason this can't be a plain sort-then-slice: a
// child's position depends on its parent's position, not on the child's own
// sort key, so `renderEntries`'s own thread-flattening (`ordered`,
// `addWithChildren`) lives here, and `renderEntries` calls it.
//
// Reads the same module-level filter state `renderEntries` does
// (`draftsOnly`, `activeCategory`, `noteSearch`, `noteSort`), a caller that
// wants a *different* view's ordering (see `resolveNotePage` below) sets
// those first, the same way `flashEntry` already resets category/search/
// drafts before it ever draws anything.
function orderedNotesForCurrentView(visible = libraryVisibleRows()) {
  const flat = Boolean(noteSearch) || noteSort !== "newest";
  if (flat) return sortEntries(visible).map((entry) => [entry, 0]);

  const visibleIds = new Set(visible.map((e) => e.id));
  const childrenOf = new Map();
  for (const entry of visible) {
    if (entry.parent_id && visibleIds.has(entry.parent_id)) {
      if (!childrenOf.has(entry.parent_id)) childrenOf.set(entry.parent_id, []);
      childrenOf.get(entry.parent_id).push(entry);
    }
  }
  const ordered = [];
  const addWithChildren = (entry, depth) => {
    ordered.push([entry, depth]);
    const children = (childrenOf.get(entry.id) || []).slice().reverse();
    for (const child of children) addWithChildren(child, depth + 1);
  };
  for (const entry of visible) {
    const parentVisible = entry.parent_id && visibleIds.has(entry.parent_id);
    if (!parentVisible) addWithChildren(entry, 0);
  }
  return ordered;
}
