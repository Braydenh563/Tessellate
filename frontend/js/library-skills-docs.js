// library-skills-docs.js: the skills dashboard and logs, and the Documents list state, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right before library.js, so top-level order is unchanged.

function renderSkillCards(query = "") {
  const grid = document.getElementById("skills-grid");
  const empty = document.getElementById("skills-empty");
  if (!grid) return;
  const term = query.trim().toLowerCase();
  const byKind = skillCardsCache.filter(({ skill }) =>
    skillKindFilter === "yours" ? !skill.builtin : skillKindFilter === "builtin" ? Boolean(skill.builtin) : true
  );
  const matches = (term
    ? byKind.filter(
        ({ skill }) =>
          skill.name.toLowerCase().includes(term) ||
          (skill.description || "").toLowerCase().includes(term) ||
          (skill.steps || []).some((step) => step.toLowerCase().includes(term))
      )
    : byKind
  ).sort(SKILL_SORTS[skillSort()]);
  //: **Dealt into columns, in reading order** (INBOX 450), the Library grid's
  //: own move (`libraryColumnCount`): card i goes to column i mod n. A grid
  //: row is as tall as its tallest card, so a short card stood over a gap
  //: down to the next row, and opening one card's steps made every card in
  //: its row that tall and empty. A column grows alone.
  const cols = skillColumnCount(grid);
  grid.dataset.cols = cols;
  const columns = Array.from({ length: cols }, () => {
    const col = document.createElement("div");
    col.className = "skills-col";
    return col;
  });
  matches.forEach(({ skill, lastRun }, i) => columns[i % cols].appendChild(skillCard(skill, lastRun)));
  grid.replaceChildren(...columns);
  watchSkillColumns(grid);

  //: The filter's rows carry their counts, so "Yours (0)" says why the page
  //: looks the way it does before anyone opens it (INBOX 665: a select now,
  //: it was a pill well of three).
  const yours = skillCardsCache.filter(({ skill }) => !skill.builtin).length;
  const counts = { all: skillCardsCache.length, yours, builtin: skillCardsCache.length - yours };
  nounCount.dock("library-skills", counts.all, "skill");
  const kindSelect = $("skills-kind");
  if (kindSelect) {
    for (const option of kindSelect.options) {
      const text = `${option.dataset.label} (${counts[option.value]})`;
      if (option.textContent !== text) option.textContent = text;
    }
    if (kindSelect.value !== skillKindFilter) {
      kindSelect.value = skillKindFilter;
      kindSelect.dispatchEvent(new Event("change"));
    }
  }

  if (!empty) return;
  empty.replaceChildren();
  empty.classList.toggle("hidden", matches.length > 0);
  if (matches.length > 0) return;
  //: One empty state, with the one action that fits: a library with no skills
  //: of its own is asked to write one; a filter that matched nothing is asked
  //: to let go of the filter.
  const title = document.createElement("p");
  title.className = "empty-title";
  const hint = document.createElement("p");
  const action = document.createElement("button");
  action.type = "button";
  action.className = "ghost small";
  if (skillCardsCache.length === 0 || (skillKindFilter === "yours" && !term && yours === 0)) {
    title.textContent = "No skills of your own yet";
    hint.textContent = "A skill is a named job: what to do, the steps to take, the tools it may use.";
    setLabel(action, "ph:plus New skill");
    action.addEventListener("click", () => $("skills-add-new")?.click());
  } else {
    title.textContent = "No skills match";
    hint.textContent = term ? `Nothing fits “${query.trim()}” here.` : "None of these fit the filter.";
    setLabel(action, "ph:x Clear search and filter");
    action.addEventListener("click", () => {
      skillKindFilter = "all";
      const search = $("skills-search");
      if (search) search.value = "";
      renderSkillCards("");
      search?.focus();
    });
  }
  empty.append(title, hint, action);
}

onDomReady(() => onSurface("library", () => {
  const sort = $("skills-sort");
  if (sort) {
    sort.value = skillSort();
    sort.addEventListener("change", () => {
      try {
        prefs.set(SKILL_SORT_KEY, sort.value);
      } catch {
        // Kept for this visit only.
      }
      renderSkillCards($("skills-search")?.value || "");
    });
  }
  $("skills-kind")?.addEventListener("change", (event) => {
    if (event.target.value === skillKindFilter) return;
    skillKindFilter = event.target.value;
    renderSkillCards($("skills-search")?.value || "");
  });
}));

async function renderSkillsDashboard() {
  const container = document.getElementById("skills-dashboard-list");
  if (!container) return;
  const read = Promise.all([
    loadSkills(),
    apiJson("/preferences").catch(() => ({})),
    apiJson("/audit?limit=100&entity_type=skill", { silent: true }).catch(() => []),
  ]);
  showSkeletons(container, 3, "div", read);
  const [skills, prefs, runs] = await read;
  const lastRuns = skillLastRunIndex(runs);
  clearSkeletons(container);
  if (loadSkills.saidFailed(container, "div", renderSkillsDashboard)) return;
  container.replaceChildren();

  // --- background workers, in this app's own controls ------------------------
  //
  // The same three preferences as Settings, Background tasks, and written
  // through `setPreference` for the reason that fix already documents: these
  // used to write straight to the server and update nothing locally, so
  // `savePrefs`, which rebuilds the whole object from the *other* screen's
  // DOM: silently switched them back off again. Reported as "the automated
  // tasks option keeps automatically disabling itself even when turned on".
  //: **Folded, on the app's `details.settings-fold` recipe.** It was a card
  //: of its own, 235px tall at 1440, above the skills it is not about: the
  //: first thing on the page was three switches set once and left, and the
  //: first skill began 230px lower than it had to. The summary carries the
  //: group's label and, beside it, whether it is on, so a closed fold still
  //: answers the question the card answered.
  const workers = document.createElement("details");
  workers.className = "settings-fold skills-workers";
  const workersHead = document.createElement("summary");
  const workersTitle = document.createElement("span");
  workersTitle.textContent = "Background workers";
  const workersState = document.createElement("span");
  workersState.className = "muted text-sm skills-workers-state";
  workersState.textContent = prefs.autonomous_tasks_enabled ? "On" : "Off";
  workersHead.append(workersTitle, workersState);
  const workersHint = document.createElement("p");
  workersHint.className = "muted text-sm";
  workersHint.textContent =
    "Atlas works through your notebook on a schedule set in Settings. Each change is listed there and undoes on its own.";
  const workerToggle = (id, key, label, on) => {
    const wrap = document.createElement("label");
    // The app's own pill toggle, not the `.switch`/`.slider` markup that used
    // to be here and exists nowhere else in this codebase.
    //: **Now the settings switch** (DESIGN.md: "An on/off setting:
    //: `label.setting-check` with the switch first"). The pill toggle drew
    //: each job as an outlined accent pill in bold accent text, the loudest
    //: thing on the page for a setting (pass2.md finding 16); these are the
    //: same three preferences Settings shows, so they now look like them.
    wrap.className = "setting-check";
    const box = document.createElement("input");
    box.type = "checkbox";
    box.id = id;
    box.checked = on;
    box.addEventListener("change", (event) => {
      setPreference(key, event.target.checked);
      if (key === "autonomous_tasks_enabled") {
        const state = document.querySelector(".skills-workers-state");
        if (state) state.textContent = event.target.checked ? "On" : "Off";
      }
    });
    const text = document.createElement("span");
    text.textContent = label;
    wrap.append(box, text);
    return wrap;
  };
  // The master switch, on its own, reported directly: it "should be
  // separate from the other two as they are like what the agent is running
  // in the background." Tag notes / Link related notes are jobs the agent
  // does *while* it's running, not independent switches of their own kind;
  // grouping all three as identical pills said otherwise.
  const masterRow = document.createElement("div");
  masterRow.className = "skills-worker-master";
  masterRow.appendChild(
    workerToggle(
      "skills-auto-toggle",
      "autonomous_tasks_enabled",
      "Run in the background",
      Boolean(prefs.autonomous_tasks_enabled)
    )
  );
  const jobsHint = document.createElement("p");
  jobsHint.className = "muted text-xs skills-worker-jobs-hint";
  jobsHint.textContent = "What it does while running:";
  const workersRow = document.createElement("div");
  workersRow.className = "skills-worker-toggles";
  workersRow.append(
    workerToggle("skills-auto-tag", "auto_tag_enabled", "Tag notes", prefs.auto_tag_enabled !== false),
    workerToggle(
      "skills-auto-link",
      "auto_link_enabled",
      "Link related notes",
      prefs.auto_link_enabled !== false
    )
  );
  workers.append(workersHead, workersHint, masterRow, jobsHint, workersRow);
  workers.open = false;
  // --- the skills themselves --------------------------------------------------
  //: The search box is markup now, in this sub-tab's dock, because a Library
  //: sub-tab's search belongs in its head row beside the title like the other
  //: six. It used to be built here and appended below the background-workers
  //: card, which is where it rendered: a card and a half beneath the heading.
  //:
  //: `oninput` rather than `addEventListener`: this function runs again every
  //: time the sub-tab is opened, and on an element that now outlives the
  //: render a listener added per visit would re-render the cards once for
  //: every visit ever made. Assigning the handler replaces it instead.
  const search = $("skills-search");
  if (search) search.oninput = () => renderSkillCards(search.value);

  const grid = document.createElement("div");
  grid.id = "skills-grid";
  grid.className = "skills-grid";
  const empty = document.createElement("div");
  empty.id = "skills-empty";
  empty.className = "empty-state hidden";
  // Appended *outside* the grid: the previous version put its empty state
  // inside a grid whose cards went somewhere else entirely, so an empty
  // library rendered as a blank page.
  //: That no model is connected is said once, above the list (DESIGN.md), not on each card.
  const offline = document.createElement("div");
  offline.id = "skills-offline";
  offline.className = "ai-offline-note notice hidden";
  offline.dataset.offlineLine = "Needs a model: most skills here.";
  //: The workers are set once and left, so they follow the skills.
  container.append(offline, grid, empty, workers);
  renderAiOfflineNotice(offline, offline.dataset.offlineLine);

  skillCardsCache = skills.map((skill) => ({ skill, lastRun: lastRuns.get(skill.name) }));
  renderSkillCards(search ? search.value : "");
}

// The AI Skills page is rendered when its sub-tab is opened, by the sub-tab
// handler below: not by monkey-patching `switchTab`, which is what this used
// to do (`window.switchTab = function(name) { originalSwitchTab(name); … }`).
// That wrapper ran two network-backed renders every time *any* Library
// sub-tab was opened, and it depended on load order: whichever script
// happened to run last owned the global. See `librarySubtabs` below.

//: **The skill logs sidebar collapses through the shared sidebar recipe
//: now** (INBOX 430), not this hand-built fold: `#skills-sidebar` carries
//: `.sidebar-panel` and is one of `SIDEBAR_IDS` (app.js), so it gets the
//: same collapse toggle, drag-resize and hover-peek-while-collapsed the
//: other three sidebars have, remembered the same way
//: (`sidebarWidth:skills-sidebar`), rather than a one-off
//: `skills-logs-collapsed` class and its own `mm-skill-logs-collapsed` key.
//: `#skills-logs-collapse` no longer exists in the markup; nothing here
//: reaches for it any more.

onSurface("library", () => {
  $("skills-logs-clear")?.addEventListener("click", async () => {
    const ok = await confirmDialog("Clear the skill run log? This can't be undone.");
    if (!ok) return;
    await apiJson("/audit?entity_type=skill", { method: "DELETE" }).catch((e) => toast(e.message, true));
    renderSkillLogs();
  });
});

async function renderSkillLogs() {
  const logList = document.getElementById("skills-logs-list");
  if (!logList) return;
  //: The placeholder only for an empty list: over a list already drawn it
  //: blanked the logs for the length of the fetch on every visit.
  if (!logList.children.length) logList.innerHTML = "<p class='muted'>Loading logs…</p>";
  
  // **Filtered in SQL, not here, and asking for 20 of *everything* was half
  // the reason this panel looked broken.** Reported as "I dont think the
  // skill logs work in the ai skills section in the library??", and it had
  // two independent causes, either of which alone was enough:
  //
  // 1. Nothing in the app ever wrote a `skill` audit row. The filter below
  //    looked for `entity_type === "skill"`; a grep for a `log_action` call
  //    with that entity type found none. `skill_runner._record_run` writes
  //    one now.
  // 2. Even once they exist, `/audit?limit=20` returns the last twenty
  //    things that happened *of any kind*, and this then filtered those in
  //    the browser: so on any notebook where the last twenty events were
  //    note edits, a real history of skill runs rendered as "none found".
  const skillLogs = await apiJson("/audit?limit=50&entity_type=skill").catch(() => null);
  if (!skillLogs) return surfaceFailed(logList, "your skill runs", renderSkillLogs);
  surfaceRecovered(logList);
  logList.innerHTML = "";
  //: Clear with nothing to clear is a control that does nothing, so it says
  //: why it is resting (DESIGN.md: a disabled control says why in its title).
  const clear = $("skills-logs-clear");
  if (clear) {
    clear.disabled = !skillLogs.length;
    clear.title = skillLogs.length ? "Clear this log" : "Nothing to clear yet";
  }

  $("skills-sidebar")?.restFolded?.(!skillLogs.length);

  if (!skillLogs.length) {
    logList.innerHTML =
      "<p class='muted'>No skill runs yet. Run a skill from the chat and it will be listed here.</p>";
    return;
  }
  
  // createElement rather than an `innerHTML` template per row, per this file's
  // own rule. Worth noting what the old template actually contained: a
  // trailing `</div>` with nothing open to close, which the HTML parser
  // silently discarded on every single row. That is the argument for the rule
  // in one line: a structural mistake in a string is invisible, and the same
  // mistake in `append()` calls does not compile.
  for (const log of skillLogs) {
    const div = document.createElement("div");
    div.className = "entry-item";

    const head = document.createElement("div");
    head.className = "row space-between";
    const action = document.createElement("strong");
    // The detail carries the skill's name and outcome; `log.action` is just
    // "ran", which as a heading told the reader nothing they did not already
    // know from the panel they were looking at.
    action.textContent = (log.detail || "").split(", ")[0] || log.action;
    const when = document.createElement("span");
    when.className = "muted text-sm";
    when.textContent = whenText(log.created_at);
    head.append(action, when);

    const detail = document.createElement("div");
    detail.className = "muted text-sm log-detail";
    detail.textContent = (log.detail || "").split(", ").slice(1).join(", ")
      || log.detail || "";

    div.append(head, detail);
    logList.appendChild(div);
  }
}

//: The image gallery's own expanded-caption set used to sit here, next to
//: these two. It is gone, not moved: a card's description is unclamped by
//: opening the card's one fold now (`openRowReadings`, and `captionClamped`
//: in renderLibraryImagesGallery), because four affordances under one picture
//: is what INBOX 115 was reporting. The capability the original ask wanted
//: ("the image caption can't be expanded or collapsed") is unchanged; the
//: button that carried it is one fewer thing on the card.
// The two OCR fields below the caption. Asked for directly:
// "make the ocr extracted text in the image gallery collapsible and
// expandable like the image captions as well", captionText got the clamp
// fix above; these two never did, so a long transcription still grew the
// tile unboundedly.
const libraryExpandedOcr = new Set();
const libraryExpandedVisionOcr = new Set();
//: All three are keyed by `mediaRowKey(image)` rather than `image.id`. An
//: `Attachment` and a `MediaUpload` have separate id sequences and this one
//: grid renders both kinds, so `id` alone names two rows at once: expanding
//: attachment 1's reading also expanded upload 1's, on whichever sub-tab
//: they happened to share.
// Which documents are ticked in the Library's Documents sub-tab: this
// view's own selection, separate from `librarySelection` (the "All" view's),
// because this section never populates `libraryItems` and mixing the two
// would let a checkbox here report "selected" while the "All" view's own
// bulk-delete silently found nothing to act on.
const libraryDocsSelection = new Set();

// BACKLOG §77's page-size pattern, extended to the Library's Documents
// sub-tab (§89 item 1): a plain newest-first list with no due/overdue
// framing to protect, unlike Reminders, so a straight full-list page slice
// is safe here.
let libraryDocsPageSize = prefs.get("library-docs-page-size", null) || "all";
let libraryDocsCurrentPage = 1;

// The Library sub-tab drafts were supposed to live in from the start, a
// stray comment already claimed "the sidebar/Library Drafts filter... is
// what makes them findable" and HISTORY.md said the same, but no
// library-view-drafts section ever existed to check off. Reported live:
// "there is no drafts section in the library." Fetches its own list rather
// than trusting Notes-tab state (`allEntries`) to already be loaded, the
// Library can be opened first, before Notes ever has been.
// Documents, on their own Library sub-tab.
//
// Reuses GET /documents, the same call the editor's sidebar makes, rather
// than adding an endpoint, and openDocument() to open one, so there is exactly
// one code path from "a document in a list" to "the editor showing it".
//
// This replaces the Drafts list that used to live here. Drafts are now a chip
// in the All view's filter row (LIBRARY_KINDS in app.js, _drafts() in
// routes_library.py) because a draft is a state a note is in, not a separate
// kind of object.
//: Sorting for the Documents sub-tab. Same local, no-round-trip approach as
//: the media gallery and the links list: the page of documents is already in
//: memory by the time this runs.
//:
//: Sorted **before** paging, which is the only order that makes a page mean
//: anything: sorting a slice would reorder ten rows within a page and leave
//: the pages themselves in the server's order, so "longest first" would show
//: the longest of page two rather than the longest there is.
let libraryDocsAll = [];
const LIBRARY_DOC_SORTS = {
  newest: (a, b) => String(b.updated_at || "").localeCompare(String(a.updated_at || "")),
  oldest: (a, b) => String(a.updated_at || "").localeCompare(String(b.updated_at || "")),
  az: (a, b) => String(a.title || "").localeCompare(String(b.title || ""), undefined, { sensitivity: "base" }),
  za: (a, b) => String(b.title || "").localeCompare(String(a.title || ""), undefined, { sensitivity: "base" }),
  //: A document list has no file size, but it does have a word count, which
  //: is what "how big is this one" actually means here. The field is `words`
  //: (routes_documents.py's `_summary`), not `word_count`: reading the wrong
  //: name would have made every document sort as zero and the order look
  //: arbitrary rather than broken, which is the failure that hides longest.
  longest: (a, b) => (Number(b.words) || 0) - (Number(a.words) || 0),
  custom: libraryCustomCmp("docs", (doc) => `document:${doc.id}`),
};

//: **Filtering documents by a property they declare about themselves**
//: (DOCUMENTS_PLAN Phase 3 item 4's second clause, "searchable from the
//: Library's filter").
//:
//: The filter is client-side, which is what OPEN.md's recorded next step
//: asked for and what the shape of this list allows: `apiPagedList` below
//: reads the documents to the end, so every row is already in memory and
//: narrowing them costs no round trip and no keystroke latency. What the
//: browser could *not* do for itself is see the properties: a document's
//: content is never sent to the list (`_summary()` in routes_documents.py
//: sends a preview, because a document runs to thousands of words), so the
//: frontmatter is parsed on the server and rides along on the row as
//: `properties` (`core/docmeta.py`). That is the same division the plan's
//: section 11 made for backlinks, and for the same reason: a client-side
//: scan would have found nothing and reported it as "no properties".
//:
//: **One control, not two.** A key picker beside a value picker would be two
//: controls saying one thing, and would put this dock at the seven-control
//: ceiling. One select, grouped by key, offers exactly the pairs some
//: document on screen actually has.
//:
//: Kept in memory rather than in `localStorage`, unlike the sort: a sort
//: that survives a reload shows the same documents in a remembered order,
//: while a filter that survives one shows a list with most of the notebook
//: missing and no obvious reason why.
let libraryDocsProperty = "";

//: The separator inside an option's value. A unit separator, because it is
//: the one character that cannot appear in a key or a value: both come from
//: a line of text that a newline has already ended.
const LIBRARY_DOC_PROP_SEP = "\u001f";

//: The pairs on offer, and how many documents each one has. Rebuilt on every
//: render from the rows themselves, so a property nobody uses any more leaves
//: the control on the next pass rather than sitting there matching nothing.
function libraryDocsPropertyOptions(docs) {
  const counts = new Map();
  for (const doc of docs) {
    const props = doc && doc.properties;
    if (!props || typeof props !== "object") continue;
    for (const [key, values] of Object.entries(props)) {
      for (const value of Array.isArray(values) ? values : []) {
        const id = `${key}${LIBRARY_DOC_PROP_SEP}${value}`;
        counts.set(id, (counts.get(id) || 0) + 1);
      }
    }
  }
  return counts;
}

function libraryDocsMatchesProperty(doc) {
  if (!libraryDocsProperty) return true;
  const [key, value] = libraryDocsProperty.split(LIBRARY_DOC_PROP_SEP);
  const values = doc && doc.properties && doc.properties[key];
  return Array.isArray(values) && values.includes(value);
}

//: The select's own contents.
//:
//: **Grouped by key, `<optgroup>` per one.** The first shape kept this flat,
//: an option reading `status: draft (2)` rather than a group, because
//: `enhanceSelect` (sheets-selects.js) built its menu by walking `select.options`,
//: which drops which `<optgroup>` an option came from: the grouping existed
//: only in a control the reader never saw. INBOX 273 taught the shared
//: opener to draw a group's label, which is the recipe fifty-one other
//: selects use too, so the workaround comes back out: the key is the
//: group's name now, said once, and each option is just its value.
function renderLibraryDocsPropertyFilter(docs) {
  const select = document.getElementById("library-docs-property");
  if (!select) return;
  const counts = libraryDocsPropertyOptions(docs);
  //: **A filter that is set stays on the control even when nothing on screen
  //: has it, at a count of zero.** The first shape of this dropped it instead,
  //: and that was wrong in a way the probe caught: the options are built from
  //: what the *search* left, so searching while a property was chosen removed
  //: that property from the offer, which silently cleared the filter and put
  //: the whole notebook back. A control that turns itself off is worse than an
  //: option reading "(0)", which at least says what is set and can be cleared
  //: by hand.
  if (libraryDocsProperty && !counts.has(libraryDocsProperty)) counts.set(libraryDocsProperty, 0);
  const any = document.createElement("option");
  any.value = "";
  any.textContent = "Any property";
  const groups = new Map();
  for (const [id, count] of [...counts.entries()].sort((a, b) => a[0].localeCompare(b[0]))) {
    const [key, value] = id.split(LIBRARY_DOC_PROP_SEP);
    const option = document.createElement("option");
    option.value = id;
    //: The count is the half that makes this worth opening: "draft" alone
    //: does not say whether it is one document or forty.
    option.textContent = `${value} (${count})`;
    let group = groups.get(key);
    if (!group) {
      group = document.createElement("optgroup");
      group.label = key;
      groups.set(key, group);
    }
    group.appendChild(option);
  }
  select.replaceChildren(any, ...groups.values());
  select.value = libraryDocsProperty;
  //: Nothing to filter by is not an empty control: a select with one option
  //: reading "Any property" is a control that looks broken. The Filter button
  //: is away until some document on screen has a property, which is also the
  //: state most notebooks are in on day one.
  const menu = $("library-docs-filter-menu");
  menu.classList.toggle("hidden", counts.size === 0);
  libraryFilter.sync(menu);
}

onDomReady(() => onSurface("library", () => {
  const select = document.getElementById("library-docs-property");
  if (!select) return;
  select.addEventListener("change", () => {
    libraryDocsProperty = select.value;
    //: Back to page one, for the same reason a re-sort goes back: page four
    //: of a list that has just become shorter is a slice nobody asked for.
    libraryDocsCurrentPage = 1;
    renderLibraryDocuments();
  });
}));

const LIBRARY_DOC_SORT_KEY = "library-docs-sort";

function libraryDocSort() {
  const stored = prefs.get(LIBRARY_DOC_SORT_KEY, null);
  return LIBRARY_DOC_SORTS[stored] ? stored : "newest";
}

onDomReady(() => onSurface("library", () => {
  const select = document.getElementById("library-docs-sort");
  if (!select) return;
  select.value = libraryDocSort();
  select.addEventListener("change", () => {
    prefs.set(LIBRARY_DOC_SORT_KEY, select.value);
    //: Back to page one: staying on page four of a list that has just been
    //: reordered shows a slice of rows nobody asked to look at.
    libraryDocsCurrentPage = 1;
    renderLibraryDocuments();
  });
}));

//: Each file is its own request, so one that cannot be read does not take the
//: others with it, and says so by name. The headers are written out in full:
//: a FormData body needs the browser's own multipart boundary (so no
//: `Content-Type`), and passing `headers` to `api()` replaces its defaults
//: whole, which is why the workspace goes in by hand (without it the document
//: lands in the default space whichever one is open).
//: `asFile`: what the importer turns down is handed back to be kept as a file (L-general-4610), not only refused.
async function importLibraryDocuments(files, asFile) {
  const made = [];
  for (const file of files) {
    try {
      //: A Word file is read here by Mammoth (documents-word.js, Brief 42), which keeps its headings, lists and tables;
      //: the server's extraction keeps only the words. One with tracked changes goes to the server, whose reader keeps
      //: them as suggestions, with its fields already lines (`upload`). The converter Mammoth's page is handed to is
      //: documents.js's, so the library bundle comes first.
      const word = /\.docx$/i.test(file.name) && (await ensureModule("library")) && (await lazyScript("/js/documents-word.js"))
        ? await docWordImport(file)
        : null;
      const form = new FormData();
      form.append("file", word?.upload || file);
      const document_ = word && !word.upload
        ? await toast.importFile("/documents", { method: "POST", body: JSON.stringify({ title: word.title, content: word.content, file_type: "md", imported: true }) })
        : await toast.importFile("/documents/import", { method: "POST", headers: authHeaders(), body: form });
      made.push(document_);
    } catch (error) {
      //: A server that answered and said no: an unreachable one is not a reason to file it differently.
      if (asFile && error.status) asFile(file);
      else toast(voiceLine("failed", `import “${file.name}”`, error.message || "the file could not be read"), true);
    }
  }
  if (!made.length) return;
  offerCreatedDocsUndo(made);
  //: Both lists: dropped on All, the files were added and the list in front did not change (L-general-4607).
  await Promise.all([renderLibraryDocuments(), loadLibrary()]);
  // The list is already on screen and redrawn, so "Show them" would be a
  // button that does nothing; only a single import has somewhere to go.
  if (made.length > 1) {
    toast(`Added ${nounCount(made.length, "file")} to your documents.`);
    return;
  }
  if (made[0].already_here) return; //: the "already here" notice has said it, with its own button
  toastAction(`Added “${made[0].title}” to your documents.`, "Open it", () => {
    switchTab("documents");
    openDocument(made[0].id);
  }, { go: { open: "doc", id: made[0].id } });
}

//: A search that is already on when the list first draws (no unfiltered draw came before) has
//: nothing for the first reorder to store, so it read the visible rows only (polish5 1031: 0 held, 4 shown).
//: Read the whole list once, behind the draw, and keep a newer unfiltered draw's if one lands first.
function seedLibraryDocsAll() {
  apiPagedList("/documents", DOCUMENTS_PAGE_SIZE)
    .then((all) => { if (!libraryDocsAll.length) libraryDocsAll = all; })
    .catch(() => {});
}

//: New document, and its caret's file types: the same blank page the editor's "+" opens, with the keyboard in
//: it and nothing made until it is written in (L-general-4604, 4605). switchTab first, or the editor stays
//: hidden behind the Library tab.
async function libraryNewDocument(fileType = null) {
  const named = listFilter.words($("library-docs-search"));
  if (!(await ensureModule("library"))) return lazyLoadFailed();
  switchTab("documents");
  //: Through `window`: the editors are in by now, and a bare name would ask the
  //: list bundle for a stand-in it does not need (test_library_list_bundle.py).
  await window.startBlankDocument(fileType === "md" ? null : fileType, named);
}

//: The caret beside New document: the Documents list's own type picker, built
//: once the table is in (renderLibraryDocuments loads it).
function libraryDocsNewMount() {
  //: New diagram in the dock's more menu (1679, open item: the list offered none on an empty install or at 390; an unlabelled
  //: icon after the filled button until 2026-12-22). Built here, not in index.html, which is capped at a fixed element count; the same door as the Create menu's (`diagramModel.door`, documents-mermaid.js).
  {
    const open = async () => {
      await ensureModule("library");
      await diagramModel.door({ doc: true });
    };
    const more = $("library-docs-more-menu");
    if (more && !$("library-docs-new-diagram")) {
      const b = document.createElement("button");
      b.id = "library-docs-new-diagram";
      b.type = "button";
      b.className = "doc-dock-menu-item";
      b.title = "Start a diagram as a document";
      setLabel(b, "ph:flow-arrow New diagram");
      b.addEventListener("click", open);
      $("library-docs-import").before(b);
    }
    //: Today (L-documents-64): the day's document, opened or made from the "Daily" template, before the
    //: more menu, so the filled button stays the row's last. The day's title is the template's own (`docTemplateFill`), so the button and the gallery row agree by one spelling.
    if (more && !$("library-docs-today")) {
      const b = document.createElement("button");
      b.id = "library-docs-today";
      b.type = "button";
      b.className = "ghost small";
      b.title = "Open or start today's document";
      b.setAttribute("aria-description", "Open today's document, or start it from the Daily template");
      setLabel(b, "ph:calendar-check Today");
      b.addEventListener("click", async () => {
        await ensureModule("library");
        const template = DOC_TEMPLATES.find((t) => t.id === "daily");
        const day = window.docTemplateFill(template).title;
        //: In quotes, its title and not that day's documents. A failed look-up must not start a second copy.
        const found = await apiJson(`/documents?q=${encodeURIComponent(`"${day}"`)}&limit=50`).catch((e) => toast(voiceLine("failed", "look for today's document", e.message), true));
        if (!found) return;
        const doc = found.find((d) => (d.title || "").trim() === day);
        switchTab("documents");
        if (doc) openDocument(doc.id);
        else await window.createDocument(template);
      });
      more.before(b);
    }
    const empty = $("library-docs-empty");
    if (empty && !$("library-docs-empty-diagram")) {
      const b = document.createElement("button");
      b.id = "library-docs-empty-diagram";
      b.type = "button";
      b.className = "ghost small";
      setLabel(b, "ph:flow-arrow New diagram");
      b.addEventListener("click", open);
      empty.append(b);
    }
  }
  const slot = $("library-docs-new-slot");
  if (!slot || slot.firstChild || !docFileTypes.length) return;
  const { wrap, opener } = docTypeMenu((ext) => libraryNewDocument(ext), "Start a document of another type");
  opener.id = "library-docs-new-type";
  opener.classList.remove("icon-only", "ghost");
  opener.classList.add("split-button-caret");
  setLabel(opener, "ph:caret-down");
  opener.title = "New document of another type";
  slot.replaceChildren(wrap);
}

//: Scroll paging of the unfiltered list (L-world-class-68): `cursor` is the next page's.
window.libraryDocsScroll = { page: 50, cursor: null, total: 0, gen: 0, all: false };

//: What the Documents list shows for `needle`: `{ docs, scrolled, cursor, total }`, `scrolled` when it is one page with the rest on scroll.
libraryDocsScroll.read = async (needle) => {
  // `q` searches title *and* content server-side (routes_documents.py): 
  // client-side filtering alone could only ever match a title, since a
  // document's body is never sent to the browser in the list view.
  //
  //: Read to the end rather than one page (`apiPagedList`, documents.js).
  //: `GET /documents` returns a page now (INBOX 117), and this list sorts
  //: and pages *client-side* below: on one page of the server's rows,
  //: sorting oldest-first would show the oldest of the newest two hundred
  //: and call it the oldest, and the pager would offer pages that do not
  //: exist. With `q` given the server counts the matches, not the table,
  //: so the loop ends on the size of the search.
  //: With nothing narrowing it (no search, no property, newest first, no page
  //: size), one page and the rest on scroll; any narrowing reads it all.
  const all = (q) => apiPagedList(q ? `/documents?q=${encodeURIComponent(q)}` : "/documents", DOCUMENTS_PAGE_SIZE);
  const whole = async (q) => {
    const docs = await all(q);
    return { docs, scrolled: false, cursor: null, total: docs.length };
  };
  const onePage = !needle && !libraryDocsProperty && libraryDocSort() === "newest" && libraryDocsPageSize === "all" && !libraryDocsScroll.all;
  if (!onePage) return whole(needle);
  const first = await api(`/documents?limit=${libraryDocsScroll.page}`);
  const docs = await first.json();
  //: A tree needs the whole list (a closed parent hides its children), so a page with a sub-page reads the rest.
  if (docs.some((d) => d.parent_id != null)) return whole("");
  return { docs, scrolled: true, cursor: first.headers.get("X-Next-Cursor"), total: Number(first.headers.get("X-Total-Count")) || docs.length };
};

//: A reorder needs every document placed, so the first one on a partial list
//: reads the rest and redraws the whole list, then asks for the move again.
libraryDocsScroll.fill = function () {
  libraryDocsScroll.all = true;
  renderLibraryDocuments();
};

//: The next page when the list's end scrolls into view; a button too.
libraryDocsScroll.watch = function (list) {
  if (!libraryDocsScroll.cursor) return;
  const gen = libraryDocsScroll.gen;
  const more = document.createElement("button");
  more.type = "button";
  more.className = "ghost small library-docs-more";
  more.textContent = "Show more documents";
  list.after(more);
  let busy = false;
  const seen = "IntersectionObserver" in window ? new IntersectionObserver((e) => e.some((x) => x.isIntersecting) && next(), { rootMargin: "200px" }) : null;
  async function next() {
    if (busy || gen !== libraryDocsScroll.gen || !libraryDocsScroll.cursor) return;
    busy = true;
    try {
      const response = await api(`/documents?limit=${libraryDocsScroll.page}&cursor=${encodeURIComponent(libraryDocsScroll.cursor)}`);
      const rows = await response.json();
      if (gen !== libraryDocsScroll.gen) return;
      libraryDocsScroll.cursor = response.headers.get("X-Next-Cursor");
      libraryDocsAll = libraryDocsAll.concat(rows);
      //: A sub-page on a later page needs the tree over the whole list: read it all and redraw.
      if (rows.some((d) => d.parent_id != null)) return libraryDocsScroll.fill();
      for (const doc of rows) list.appendChild(libraryDocsScroll.item(doc));
      renderLibraryDocsPropertyFilter(libraryDocsAll);
    } catch {
      return;
    } finally {
      busy = false;
    }
    if (!libraryDocsScroll.cursor) {
      seen?.disconnect();
      more.remove();
    }
  }
  more.addEventListener("click", next);
  seen?.observe(more);
};
