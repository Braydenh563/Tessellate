// dashboard-activity.js: dashboard boards and activity widgets, out of dashboard.js (L-world-class-914 size cap).
// Classic script, loaded right after dashboard.js, so top-level order is unchanged.

//: A widget with nothing to show is the empty-state recipe (DESIGN.md): one
//: sentence and one action (INBOX 464 (12): eleven were a sentence only).
//: `action` is `{ label, run, tab, sub }`: `run` is a `data-empty-action` the
//: delegated listener (navigation.js) knows, and `tab`/`sub` are where it
//: lives, which the listener opens first. `null` is a decided "nothing to do".
function dashEmpty(body, text, action) {
  const box = document.createElement("div");
  box.className = "empty-state dash-empty";
  const line = document.createElement("p");
  line.textContent = text;
  box.appendChild(line);
  if (action) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost small";
    setLabel(button, action.label);
    button.dataset.emptyAction = action.run;
    if (action.tab) button.dataset.emptyTab = action.tab;
    if (action.sub) button.dataset.emptySub = action.sub;
    box.appendChild(button);
  }
  body.appendChild(box);
}

//: The Boards & maps widget lives in dash-boards.js, loaded on its first
//: draw (moved 2026-10-05 for the boot budget, INBOX 553(d)).
async function renderBoardsWidget(body) {
  if (await ensureModule("dashBoards")) await dashRenderBoards(body);
}

// --- While you were away: the night shift's morning card ---------------------
//
// WORLD_CLASS_PLAN 15, I1: "a 'While you were away' card on the Dashboard each
// morning ... each line opens a review list where every item is accept /
// dismiss / open the note". `GET /night/latest` is the card: the latest pass,
// what it found that is still visible, and the last pass that found anything
// when the latest found nothing, so a quiet night does not blank the morning.
// A line opens its review list in place (`GET /night/runs/{id}/facts`), paged,
// and each row's Dismiss is `DELETE /learned/{id}`, which also stops the same
// thing being worked out again. Accepting is keeping: there is nothing to
// press for a fact that is right.
const NIGHT_KIND_WORDS = {
  claim: ["claim", "claims"],
  question: ["open question", "open questions"],
  tension: ["claim that disagrees with another", "claims that disagree with others"],
  answered: ["question answered later", "questions answered later"],
  date: ["date it names", "dates it names"],
  entity: ["name it mentions", "names it mentions"],
  duplicate: ["note that repeats another", "notes that repeat others"],
};
const NIGHT_PAIR_LEAD = { tension: "Disagrees with", answered: "Answers" };
const NIGHT_PAGE = 5;







// --- Recent activity: the event feed, read with its cursor ---------------------
//
// `GET /events` reads forwards from a cursor (WORLD_CLASS_PLAN B1). The first
// render asks for the newest few with `tail`; every later render asks only for
// what came after the cursor it was handed, so reopening the dashboard reads
// the handful of new rows rather than the log again. No timer: the widget is
// redrawn when the dashboard is, and an idle tab polling a log for a strip
// nobody is looking at is the cost INBOX 266 (7) took out of this app.
const DASH_ACTIVITY_KINDS = "entry,document,board,reminder";
const DASH_ACTIVITY_ROWS = 8;
let dashActivity = { items: [], cursor: null };

const DASH_ACTIVITY_NOUNS = { entry: "Note", document: "Document", board: "Board", reminder: "Reminder" };

async function dashActivityItems() {
  const first = dashActivity.cursor === null;
  const path = first
    ? `/events?tail=${DASH_ACTIVITY_ROWS}&entity_type=${DASH_ACTIVITY_KINDS}`
    : `/events?since=${dashActivity.cursor}&entity_type=${DASH_ACTIVITY_KINDS}`;
  const feed = await apiJson(path, { silent: true });
  dashActivity = {
    items: [...dashActivity.items, ...(feed.items || [])].slice(-DASH_ACTIVITY_ROWS),
    cursor: feed.cursor ?? dashActivity.cursor ?? 0,
  };
  return dashActivity.items;
}

async function renderActivityWidget(body) {
  let items;
  try {
    items = await dashActivityItems();
  } catch {
    surfaceFailed(body, "your recent activity", () => renderActivityWidget(body));
    return;
  }
  if (!items.length) {
    dashEmpty(body, "What you and Atlas change in the notebook shows up here.", { label: "ph:plus New note", run: "capture" });
    return;
  }
  const entries = await dashEntries().catch(() => []);
  const byId = new Map(entries.map((entry) => [entry.id, entry]));
  const ul = document.createElement("ul");
  ul.className = "dash-list";
  for (const item of [...items].reverse()) {
    const entry = item.entity_type === "entry" || item.entity_type === "board" ? byId.get(item.entity_id) : null;
    const noun = DASH_ACTIVITY_NOUNS[item.entity_type] || "Item";
    const name = entry ? noteNamePlain(entry.content, 60) : "";
    const verb = HISTORY_ACTION_WORDS[item.action] || item.action.replace(/_/g, " ");
    //: A compacted run is one line, not a burst of edits (the feed's own
    //: `snapshot` count says how many it stands for).
    const run = item.snapshot ? ` (${item.snapshot} edits)` : "";
    const who = historyActorLabel(item.actor);
    const meta = [who, relativeTime(item.created_at)].filter(Boolean).join(" · ");
    const open = entry && !entry.is_deleted
      ? () => flashEntry(entry.id)
      : item.entity_type === "document" && item.action !== "deleted"
        ? () => {
            switchTab("documents");
            openDocument(item.entity_id);
          }
        : null;
    const title = `${verb}${run}: ${name || noun.toLowerCase()}`;
    if (open) {
      dashActionRow(ul, { title, meta, hint: `Open this ${noun.toLowerCase()}`, onOpen: open });
      continue;
    }
    //: Something that is gone (a note deleted for good, a reminder) has
    //: nothing to open, so it is a plain row rather than a button that does
    //: nothing, which is the "dead control" the vibe check counts.
    const li = document.createElement("li");
    //: The list is a `group` (`dashActionRow` makes it one for its button
    //: rows), so a plain row beside them is no list item: axe `listitem`
    //: (serious) fails an `li` whose parent is not a list.
    li.setAttribute("role", "presentation");
    const text = document.createElement("span");
    text.className = "dash-list-text";
    const titleEl = document.createElement("span");
    titleEl.className = "dash-list-title";
    titleEl.textContent = title;
    const metaEl = document.createElement("span");
    metaEl.className = "dash-list-preview";
    metaEl.textContent = meta;
    text.append(titleEl, metaEl);
    li.appendChild(text);
    ul.appendChild(li);
  }
  body.appendChild(ul);
  const undo = activityActorRow(items, byId, () => {
    //: The undo wrote a `restored` event per note; the feed reads it on the
    //: next render through its cursor, so a fresh read shows it at once.
    body.replaceChildren();
    renderActivityWidget(body);
  });
  if (undo) body.appendChild(undo);
}

//: **Undo what Atlas did** (OPEN.md events-undo, `POST /events/undo`). The
//: activity list is where a change by Atlas, a skill or the auto-filer is
//: seen, so it is where it is taken back: one ghost button under the list per
//: actor that appears in it (a `kebabMenu` when there are several), undoing
//: that actor's changes from the oldest one shown. Always the dry run first,
//: shown as the confirm dialog's body (what goes back, what is left because
//: you changed it since, what cannot be undone), then the same plan applied.
function activityActorName(actor) {
  if (actor === "system:filing") return "the auto-filer";
  if (actor === "system:librarian") return "Atlas's background pass";
  if (actor.startsWith("ai:")) return `Atlas (${actor.slice(3).split("@")[0].replace(/_/g, " ")})`;
  return historyActorLabel(actor) || actor;
}

function activityPlanText(plan, byId, name) {
  const undo = plan.items.filter((item) => item.status === "undo");
  const titled = undo.slice(0, 3).map((item) => {
    const entry = byId.get(item.entity_id);
    const first = entry ? noteNamePlain(entry.content, 40) : "";
    return first ? `“${first}”` : `note ${item.entity_id}`;
  });
  const more = undo.length > titled.length ? ` and ${undo.length - titled.length} more` : "";
  const lines = [
    `${undo.length} note${undo.length === 1 ? " goes" : "s go"} back to how ${undo.length === 1 ? "it was" : "they were"} before ${name} changed ${undo.length === 1 ? "it" : "them"}: ${titled.join(", ")}${more}.`,
  ];
  const since = plan.items.filter((item) => item.status === "changed since").length;
  if (since) lines.push(`${since} you changed since stay${since === 1 ? "s" : ""} as ${since === 1 ? "it is" : "they are"}.`);
  const cannot = plan.items.filter((item) => ["too old", "not undoable", "gone"].includes(item.status)).length;
  if (cannot) lines.push(`${cannot} can't be undone (a board item, or a change too old to have kept its values).`);
  return lines.join(" ");
}

async function undoActorFrom(actor, since, byId, rerender) {
  const name = activityActorName(actor);
  let plan;
  try {
    plan = await apiJson("/events/undo", { method: "POST", body: JSON.stringify({ actor, since }) });
  } catch (error) {
    toast(error.message || voiceLine("failed", "read what would be undone"), true);
    return;
  }
  const undoable = plan.items.filter((item) => item.status === "undo").length;
  if (!undoable) {
    const already = plan.items.every((item) => item.status === "already undone");
    toast(already ? `Already undone: nothing ${name} changed is left to put back.` : `Nothing ${name} changed can be put back from here.`);
    return;
  }
  const ok = await confirmDialog(
    `Undo what ${name} changed?\n\n${activityPlanText(plan, byId, name)}`,
    { confirmLabel: "Undo", danger: false }
  );
  if (!ok) return;
  try {
    const body = JSON.stringify({ actor, since, dry_run: false });
    const done = await apiJson("/events/undo", { method: "POST", body });
    //: The server's redo (L805): Redo re-applies the reversed events, and the
    //: next Undo reverses them again, so this joins the normal stack.
    //: Only the notes the undo touched are re-read (test_refresh_entries).
    const ids = (done.items || []).filter((item) => item.entity_type === "entry").map((item) => item.entity_id);
    const settle = async () => {
      await refreshEntries(ids).catch(() => {});
      rerender();
    };
    if (done.restored?.length) {
      pushUndo(
        `Undid what ${name} changed`,
        async () => {
          await apiJson("/events/redo", { method: "POST", body: JSON.stringify({ restored: done.restored }) });
          await settle();
        },
        async () => {
          done.restored = (await apiJson("/events/undo", { method: "POST", body })).restored;
          await settle();
        }
      );
    }
    toast(`Put back ${nounCount(done.undone, "note")}.`);
    await settle();
  } catch (error) {
    toast(error.message || voiceLine("failed", `undo what ${name} changed`), true);
  }
}

//: Per actor that is not the person, the oldest shown entry event that no
//: undo has reversed yet: undo from just before it, so everything that actor
//: did in the list goes back. A `restored` event in the feed names the events
//: it reversed (`undid`), and those are skipped, so the row goes once an undo
//: has put everything back instead of staying to say "Already undone".
function activityActorStarts(items) {
  const undone = new Set();
  //: A redo names the undo it took back (`redid`): that undo no longer counts.
  const redone = new Set(items.flatMap((item) => (item.action === "redone" && Array.isArray(item.redid) ? item.redid : [])));
  for (const item of items) {
    if (item.action === "restored" && !redone.has(item.id) && Array.isArray(item.undid)) item.undid.forEach((id) => undone.add(id));
  }
  const from = new Map();
  for (const item of items) {
    if (!item.actor || item.actor === "user" || item.actor.startsWith("system:recycle")) continue;
    if (item.entity_type !== "entry" || undone.has(item.id)) continue;
    const at = from.get(item.actor);
    if (at === undefined || item.id < at) from.set(item.actor, item.id);
  }
  return from;
}

function activityActorRow(items, byId, rerender) {
  const from = activityActorStarts(items);
  if (!from.size) return null;
  const row = document.createElement("div");
  row.className = "row activity-undo";
  const actors = [...from.keys()];
  if (actors.length === 1) {
    const [actor] = actors;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost small";
    setLabel(button, `ph:arrow-counter-clockwise Undo what ${activityActorName(actor)} did`);
    button.title = "See what would go back first";
    button.addEventListener("click", () => undoActorFrom(actor, from.get(actor) - 1, byId, rerender));
    row.appendChild(button);
    return row;
  }
  const menu = kebabMenu(
    actors.map((actor) => ({
      label: `ph:arrow-counter-clockwise Undo what ${activityActorName(actor)} did`,
      run: () => undoActorFrom(actor, from.get(actor) - 1, byId, rerender),
    })),
    "Undo what Atlas did"
  );
  const label = document.createElement("span");
  label.className = "muted";
  label.textContent = "Undo what Atlas did";
  row.append(label, menu);
  return row;
}

async function renderDocumentsWidget(body) {
  // `GET /documents` is already ordered by updated_at descending, so the
  // newest-edited are simply the first rows, no client-side sort needed.
  const docs = await apiJson("/documents", { cacheMs: 4000, silent: true }).catch(() => null);
  if (!docs || !docs.length) {
    dashEmpty(body, "Write or import a document and the ones you edited last show up here.", { label: "ph:plus New document", run: "new-document", tab: "library", sub: "library-view-docs" });
    return;
  }
  const ul = document.createElement("ul");
  ul.className = "dash-list";
  for (const doc of docs.slice(0, 6)) {
    const words = doc.words ? `${doc.words.toLocaleString()} word${doc.words === 1 ? "" : "s"}` : "Empty";
    dashActionRow(ul, {
      title: doc.title || "Untitled document",
      obj: `document:${doc.id}`,
      meta: `${words} · ${relativeTime(doc.updated_at)}`,
      hint: "Open this document",
      onOpen: () => {
        switchTab("documents");
        openDocument(doc.id);
      },
    });
  }
  body.appendChild(ul);
}

//: `GET /bookmarks` is already "pinned first, then newest first"
//: (routes_bookmarks.py), the same order the Library tab itself opens with,
//: so this widget and that tab can never disagree about which bookmarks
//: count as "recent". Opens the site directly, in a new tab, the same as
//: clicking a bookmark's own title in the Library does: a bookmark's one
//: job is the page behind it, not a detour through the tab that lists it.
//: `bookmarkAddress` (library.js) is not called here on purpose: this
//: widget can render before Library's own script has ever loaded (the
//: dashboard is usually the first tab open), and `bookmark.title ||
//: bookmark.url` is the same fallback the bookmark-attach pickers already
//: use (app.js, documents.js) for exactly that reason.
async function renderBookmarksWidget(body) {
  const bookmarks = await apiJson("/bookmarks", { cacheMs: 4000, silent: true }).catch(() => null);
  if (!bookmarks || !bookmarks.length) {
    dashEmpty(body, "Save a link to a website you visit often and it will show up here.", { label: "ph:link-simple Add a bookmark", run: "add-link", tab: "library", sub: "library-view-links" });
    return;
  }
  const ul = document.createElement("ul");
  ul.className = "dash-list";
  for (const bookmark of bookmarks.slice(0, 6)) {
    dashActionRow(ul, {
      title: bookmark.title || bookmark.url,
      meta: relativeTime(bookmark.created_at),
      hint: `Open ${bookmark.url}`,
      onOpen: () => window.open(safeHref(bookmark.url), "_blank", "noopener,noreferrer"),
    });
  }
  body.appendChild(ul);
}

//: A markdown task line: `- [ ]` / `* [x]` / `1. [ ]`, with the loose leading
//: whitespace real notes actually contain. Deliberately anchored per line
//: with `m` rather than scanning the whole body, so an indented sub-task
//: counts and a literal "[ ]" mid-sentence does not.
const DASH_OPEN_TASK = /^[ \t]*(?:[-*+]|\d+[.)])[ \t]+\[[ \t]\]/gm;
const DASH_DONE_TASK = /^[ \t]*(?:[-*+]|\d+[.)])[ \t]+\[[xX]\]/gm;

async function renderUnfinishedWidget(body) {
  const entries = await dashEntries();
  const withTasks = [];
  for (const entry of entries) {
    //: A list row holds a note's first 300 characters (INBOX 1525), so the server's counts of the whole text come first.
    const content = entry.content || "";
    if (entry.tasks_open == null && !content.includes("[")) continue; // cheap reject before two regexes
    // `lastIndex` is shared state on a `g` regex, so these must be reset per
    // note or every second note silently scores zero, the classic one.
    DASH_OPEN_TASK.lastIndex = 0;
    DASH_DONE_TASK.lastIndex = 0;
    const open = entry.tasks_open ?? (content.match(DASH_OPEN_TASK) || []).length;
    if (!open) continue;
    const done = entry.tasks_done ?? (content.match(DASH_DONE_TASK) || []).length;
    withTasks.push({ entry, open, done });
  }
  if (!withTasks.length) {
    dashEmpty(body, "Nothing outstanding. Checklists you write as “- [ ] something” appear here until they are ticked.", { label: "ph:plus New note", run: "capture" });
    return;
  }
  // Closest to finished first: a list with one box left is the one worth
  // showing, not the one someone has barely started.
  withTasks.sort((a, b) => a.open - b.open || b.done - a.done);
  const ul = document.createElement("ul");
  ul.className = "dash-list";
  for (const row of withTasks.slice(0, 6)) {
    const first = noteNamePlain(row.entry.content) || "Untitled note";
    const total = row.open + row.done;
    dashActionRow(ul, {
      title: first.replace(/^#{1,6}\s+/, "").slice(0, 70),
      meta: `${row.open} left of ${total}`,
      hint: "Open this note",
      onOpen: () => flashEntry(row.entry.id),
    });
  }
  body.appendChild(ul);
}



/**
 * The Tensions doorway.
 *
 * Explains the idea and opens the review; it does **not** run one. Every
 * other widget renders from `allEntries` or one cached fetch, and a widget
 * that quietly started a model pass over the notebook every time the
 * dashboard drew would be the most expensive thing on the page.
 */
async function renderTensionsWidget(body) {
  //: WORLD_CLASS_PLAN B4: what is already known comes from the derived
  //: tensions table (`GET /entries/tensions/known`), which no model is asked
  //: to fill: a scan's findings, the night shift's, and the pairs linked as
  //: contradicting. The review itself still runs only when asked.
  const [entries, known] = await Promise.all([
    dashEntries(),
    apiJson("/entries/tensions/known?limit=3", { silent: true }).catch(() => null),
  ]);
  const counts = (known && known.counts) || {};
  const pending = (known && known.tensions) || [];
  const accepted = counts.accepted || 0;

  const blurb = document.createElement("p");
  blurb.className = "muted";
  const linked = accepted ? `${accepted} linked as contradicting` : "";
  blurb.textContent = counts.open
    ? [`${nounCount(counts.open, "disagreement")} to look at`, linked].filter(Boolean).join(", ") + "."
    : accepted
      ? `${nounCount(accepted, "place")} where your notes contradict each other.`
      : "Nothing here can tell you where you changed your mind, until you look.";
  body.appendChild(blurb);

  if (pending.length) {
    const list = document.createElement("ul");
    list.className = "dash-list night-facts dash-tensions";
    const left = { n: counts.open || pending.length };
    const gone = () => {
      left.n -= 1;
      if (!list.children.length) {
        const done = document.createElement("p");
        done.className = "muted";
        done.textContent = left.n > 0 ? `${left.n} more in the review.` : "All decided.";
        list.replaceWith(done);
      }
    };
    for (const tension of pending) list.appendChild(dashTensionRow(tension, gone));
    body.appendChild(list);
  } else {
    const explain = document.createElement("p");
    explain.className = "muted dash-tension-explain";
    explain.textContent =
      "Your local model reads pairs of related notes for claims that can't both be right.";
    body.appendChild(explain);
  }

  const open = document.createElement("button");
  open.type = "button";
  open.className = "ghost small";
  const icon = document.createElement("i");
  icon.className = "ph ph-scales ph-lead";
  icon.setAttribute("aria-hidden", "true");
  open.append(icon, entries.length < 2 ? "Nothing to compare yet" : "Review disagreements");
  open.disabled = entries.length < 2;
  open.addEventListener("click", () => openSuggestionsInbox("tensions"));
  body.appendChild(open);
}

//: One known disagreement on the widget: the two notes by name, the reason,
//: and who found it when (B4's "computed by <model> at <ts>"), with the same
//: icon actions as the night card's rows: open either note, link them as
//: contradicting, or dismiss.
function dashTensionRow(tension, onGone) {
  const li = document.createElement("li");
  li.className = "night-fact";
  const text = document.createElement("span");
  text.className = "dash-list-text";
  const title = document.createElement("span");
  title.className = "dash-list-title night-fact-text";
  title.textContent = `${tension.earlier_title || "Untitled note"} and ${tension.later_title || "Untitled note"}`;
  const why = document.createElement("span");
  why.className = "dash-list-preview night-fact-pair";
  why.textContent = tension.explanation || "Linked as contradicting.";
  const meta = document.createElement("span");
  meta.className = "dash-list-preview";
  const who = tension.model === "local" ? "Found without a model" : tension.model === "person" ? "Linked by you" : `Found by ${tension.model}`;
  meta.textContent = [who, tension.computed_at ? relativeTime(tension.computed_at) : ""].filter(Boolean).join(" · ");
  text.append(title, why, meta);
  const actions = document.createElement("span");
  actions.className = "night-fact-actions";
  const button = (icon, label, run) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "ghost small icon-only";
    b.title = label;
    b.setAttribute("aria-label", label);
    setLabel(b, icon);
    b.addEventListener("click", run);
    return b;
  };
  const ids = JSON.stringify({ earlier_id: tension.earlier_id, later_id: tension.later_id });
  const decide = (path, done) => async (event) => {
    const pressed = event.currentTarget;
    pressed.disabled = true;
    try {
      const done = await apiJson(path, { method: "POST", body: ids });
      pushTensionLinkUndo(tension.earlier_id, tension.later_id, path.endsWith("/accept") ? "accept" : "dismiss", done?.created !== false);
      toast(done);
      li.remove();
      onGone();
    } catch (error) {
      pressed.disabled = false;
      toast(error.message || voiceLine("failed", "save that decision"), true);
    }
  };
  actions.append(
    button("ph:arrow-square-out", "Open the earlier note", () => flashEntry(tension.earlier_id)),
    button("ph:arrows-left-right", "Open the later note", () => flashEntry(tension.later_id)),
    button("ph:link", "Link the two notes as contradicting", decide("/entries/tensions/accept", "Linked as contradicting")),
    button("ph:x", "Not a contradiction", decide("/entries/tensions/dismiss", "Dismissed: this pair won't come back.")),
  );
  li.append(text, actions);
  return li;
}

//: **On this day.** A notebook accumulates, and the thing that makes years of
//: it worth having is being handed a page from one of them without asking.
//: Same date, earlier years and earlier months, months as well as years,
//: because a notebook two months old would otherwise never show anything and
//: an empty widget teaches you to remove it.
function renderOnThisDayWidget(body) {
  const now = new Date();
  const day = now.getDate();
  const month = now.getMonth();
  const thisYear = now.getFullYear();
  const entries = (typeof allEntries !== "undefined" ? allEntries : []).filter((entry) => {
    const at = new Date(entry.created_at);
    if (Number.isNaN(at.getTime())) return false;
    if (at.getDate() !== day) return false;
    //: A different year on the same date, or an earlier month this year. Today
    //: itself is excluded: "on this day" that returns what you wrote an hour
    //: ago is a mirror, not a memory.
    if (at.getFullYear() !== thisYear) return true;
    return at.getMonth() !== month;
  });
  if (!entries.length) {
    return dashEmpty(
      body,
      "Nothing from this date yet. What you write today comes back here next month.",
      { label: "ph:plus New note", run: "capture" },
    );
  }
  entries.sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
  //: Grouped by when, because "two years ago" is the fact that makes the row
  //: worth reading and a bare list of notes buries it.
  const seen = new Set();
  const shown = [];
  for (const entry of entries) {
    const at = new Date(entry.created_at);
    //: Counted in months: 10 November last year, seen on 10 October, is
    //: eleven months ago, not "1 year ago", and it used to take the year's
    //: one place from the note written on this very date (Brief 85).
    const months = (thisYear - at.getFullYear()) * 12 + month - at.getMonth();
    const years = months / 12;
    const when = Number.isInteger(years) ? `${nounCount(years, "year")} ago` : `${nounCount(months, "month")} ago`;
    if (seen.has(when)) continue;
    seen.add(when);
    shown.push({ entry, when });
    if (shown.length >= 4) break;
  }
  const list = document.createElement("ul");
  list.className = "dash-list";
  list.setAttribute("role", "group"); // rows are buttons (dashActionRow says why)
  for (const { entry, when } of shown) {
    const li = document.createElement("li");
    li.setAttribute("role", "button");
    li.tabIndex = 0;
    const stamp = document.createElement("span");
    stamp.className = "chip dash-onthisday-when";
    chipWords(stamp, when);
    const text = document.createElement("span");
    text.className = "dash-list-text";
    renderInlineMarkdown(text, noteLabel(entry, 90), null, true);
    li.append(stamp, text);
    const open = () => flashEntry(entry.id);
    li.addEventListener("click", open);
    li.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        open();
      }
    });
    list.appendChild(li);
  }
  body.appendChild(list);
}

//: **Writing pace.** The streak widget answers "did I show up"; this answers
//: "did I write anything when I did", which is a different and more honest
//: question: a one-word note keeps a streak alive.
//:
//: A fortnight rather than a week: seven bars cannot show a trend, and a month
//: of bars in a widget column is a picket fence.
const DASH_PACE_DAYS = 14;

//: The pie widget (L-ui-modernisation-68). SVG circles with a dash per slice, so no
//: path maths; colours set through the CSSOM (`style.stroke`), which the CSP
//: allows where a `style` attribute is refused. The legend is the Categories
//: widget's own share rows (`.cat-row`), each bar in its slice's colour.
renderCategoriesWidget.pie = async function (body) {
  const stats = await fetchDashStats().catch(() => null);
  const all = ((stats && stats.categories) || []).filter((c) => c.count > 0);
  if (!all.length) {
    dashEmpty(body, "Save a few notes and their categories appear here.", { label: "ph:plus New note", run: "capture" });
    return;
  }
  const slices = all.slice(0, 5).map((c) => ({ ...c, colour: categoryDotColour(c.name) }));
  const rest = all.slice(5).reduce((sum, c) => sum + c.count, 0);
  if (rest) slices.push({ name: "Other", count: rest, colour: "var(--muted)", other: true });
  const total = slices.reduce((sum, c) => sum + c.count, 0);
  const pct = (n) => `${Math.round((n / total) * 100)}%`;
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 120 120");
  svg.setAttribute("width", "100%");
  svg.setAttribute("height", "120");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `Notes by category: ${slices.map((c) => `${c.name} ${pct(c.count)}`).join(", ")}`);
  const r = 44;
  const round = 2 * Math.PI * r;
  let at = 0;
  for (const c of slices) {
    const arc = document.createElementNS(NS, "circle");
    for (const [k, v] of Object.entries({ cx: 60, cy: 60, r, fill: "none", "stroke-width": 22, transform: "rotate(-90 60 60)" })) arc.setAttribute(k, v);
    const len = (c.count / total) * round;
    //: A hair of gap between slices, none for a single full ring.
    arc.setAttribute("stroke-dasharray", `${Math.max(0, len - (slices.length > 1 ? 1 : 0))} ${round}`);
    arc.setAttribute("stroke-dashoffset", String(-at));
    arc.style.stroke = c.colour;
    at += len;
    svg.appendChild(arc);
  }
  body.appendChild(svg);
  const list = document.createElement("div");
  list.className = "cat-bars";
  for (const c of slices) {
    const row = document.createElement(c.other ? "div" : "button");
    if (!c.other) {
      row.type = "button";
      row.title = `Show the ${c.name} notes`;
      row.addEventListener("click", () => showCategoryNotes(c.name));
    }
    row.className = "cat-row";
    const label = document.createElement("span");
    label.className = "cat-name";
    label.textContent = c.name;
    const track = document.createElement("span");
    track.className = "cat-track";
    const fill = document.createElement("span");
    fill.className = "cat-fill";
    fill.style.setProperty("--cat-fill", c.colour);
    fill.style.width = pct(c.count);
    track.appendChild(fill);
    const num = document.createElement("span");
    num.className = "cat-count";
    num.textContent = pct(c.count);
    num.title = nounCount(c.count, "note");
    row.append(label, track, num);
    list.appendChild(row);
  }
  body.appendChild(list);
};

function renderPaceWidget(body) {
  const entries = typeof allEntries !== "undefined" ? allEntries : [];
  const days = [];
  const now = new Date();
  for (let back = DASH_PACE_DAYS - 1; back >= 0; back -= 1) {
    const at = new Date(now);
    at.setDate(now.getDate() - back);
    at.setHours(0, 0, 0, 0);
    days.push({ at, words: 0 });
  }
  const first = days[0].at.getTime();
  for (const entry of entries) {
    const at = new Date(entry.created_at);
    if (Number.isNaN(at.getTime()) || at.getTime() < first) continue;
    const index = Math.floor((at.setHours(0, 0, 0, 0) - first) / 86400000);
    if (index < 0 || index >= days.length) continue;
    days[index].words += entry.word_count ?? wordCount(entry.content);
  }
  const total = days.reduce((sum, day) => sum + day.words, 0);
  if (!total) {
    return dashEmpty(body, "No words yet this fortnight. Anything you write today shows up here.", { label: "ph:plus New note", run: "capture" });
  }
  const peak = Math.max(...days.map((day) => day.words), 1);

  const headline = document.createElement("p");
  headline.className = "dash-pace-total";
  const strong = document.createElement("strong");
  strong.textContent = total.toLocaleString();
  headline.append(strong, ` words in ${DASH_PACE_DAYS} days · ${Math.round(total / DASH_PACE_DAYS).toLocaleString()} a day`);
  body.appendChild(headline);

  const chart = document.createElement("div");
  chart.className = "dash-pace-chart";
  chart.setAttribute("role", "img");
  chart.setAttribute(
    "aria-label",
    `Words written each day: ${days.map((d) => `${d.at.toLocaleDateString(undefined, { weekday: "short" })} ${d.words}`).join(", ")}`
  );
  for (const day of days) {
    const column = document.createElement("div");
    column.className = "dash-pace-bar";
    //: A custom property rather than an inline `style` attribute, which this
    //: app's CSP refuses: the same rule the Loose ends meter follows.
    column.style.setProperty("--dash-pace-height", `${Math.round((day.words / peak) * 100)}%`);
    column.title = `${day.at.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "short" })}: ${day.words.toLocaleString()} word${day.words === 1 ? "" : "s"}`;
    //: Today is marked, so the row reads as ending *now* rather than as an
    //: undated fortnight.
    if (day.at.toDateString() === new Date().toDateString()) column.classList.add("is-today");
    chart.appendChild(column);
  }
  body.appendChild(chart);

  const caption = document.createElement("p");
  caption.className = "muted dash-pace-caption";
  const best = days.reduce((a, b) => (b.words > a.words ? b : a));
  caption.textContent = `Best day: ${best.at.toLocaleDateString(undefined, { weekday: "long" })}, ${best.words.toLocaleString()} words`;
  body.appendChild(caption);
}

//: After the app has painted: the agent log stream, then the wheel-scroll wiring
//: (the strips built at run time, the Library sub-tabs and editor toolbars, are in
//: the DOM by then; idempotent per element, `data-wheel-x`). Then recordings a
//: killed tab left: the server finishes them at each start and meetings.js says
//: so once. Hooked here, not in agent-activity.js: that file is wrapped whole and
//: a `window.startApp =` there is a second owner of app.js's global (audit 1028 S66);
//: app.js and the files up to agent-activity.js sit under a gzip total (tests/test_static_compression.py).
const startAppBeforeRecover = window.startApp;
window.startApp = async function () {
  if (startAppBeforeRecover) await startAppBeforeRecover.apply(this, arguments);
  streamAgentLogs();
  wireHorizontalWheelScrolling();
  apiJson("/recordings/recover", { method: "POST", silent: true }).then((r) => r.length && ensureModule("meetings").then(() => noteRecoveredRecordings(r))).catch(() => {});
  window.dispatchEvent(new Event("app-started"));
};
