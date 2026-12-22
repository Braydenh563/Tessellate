// dashboard-cards.js: dashboard stats and note widgets, out of dashboard.js (L-world-class-914 size cap).
// Classic script, loaded right after dashboard.js, so top-level order is unchanged.

//: Kept on `refreshAiGreeting` (this and `firstNote`), not as new shared global names.
//: The line under the greeting that names the notebook's one true fact (L-chat-954), from the greeting's
//: cache; hidden while there is nothing true to say.
refreshAiGreeting.paintFact = function () {
  //: Made on first use, not shipped in index.html (the boot page's element cap).
  const sub = $("dash-submessage");
  let el = $("dash-fact");
  if (!el && sub) {
    el = document.createElement("p");
    el.id = "dash-fact";
    el.className = "dash-fact";
    sub.before(el);
  }
  if (!el) return;
  const cached = prefs.json("greetingCache", null);
  //: A time in the fact ("2:11am", the server's words) is written the one way
  //: every time in the app is (`clockOptions`), as the Reminders widget does.
  const time = cached?.at && new Date(cached.at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() });
  el.textContent = (time ? cached.fact?.replace(cached.said, time) : cached?.fact) || "";
  el.hidden = !el.textContent;
  //: The counts under it then leave out "one due today" (01-forms-settings.css).
  el.dataset.about = /\b(?:over)?due\b/i.test(el.textContent) ? "due" : "";
};

//: The empty notebook's line is the action: it opens a new note with the capture field focused (L-chat-957).
refreshAiGreeting.firstNote = function (bit) {
  const go = document.createElement("button");
  go.type = "button";
  go.className = "ghost small";
  go.textContent = bit.textContent;
  go.addEventListener("click", () => startNewNote());
  bit.replaceChildren(go);
};

async function renderStatsWidget(body) {
  const stats = await fetchDashStats();
  const total = document.createElement("p");
  total.className = "dash-big";
  total.textContent = nounCount(noteEngine.shownTotal(stats.total_entries), "note");
  body.appendChild(total);

  // Last-14-days activity strip (theme colours, height = volume).
  const strip = document.createElement("div");
  strip.className = "activity-strip";
  strip.title = "Notes captured per day, last 14 days";
  const peak = Math.max(1, ...stats.per_day);
  for (const count of stats.per_day) {
    const bar = document.createElement("span");
    bar.style.height = `${Math.max(8, (count / peak) * 34)}px`;
    bar.classList.toggle("empty", count === 0);
    bar.title = nounCount(count, "note");
    strip.appendChild(bar);
  }
  body.appendChild(strip);

  const cats = document.createElement("div");
  cats.className = "entry-meta";
  for (const category of stats.categories.slice(0, 5)) {
    cats.appendChild(chip(`${category.name} · ${category.count}`, "", () => showCategoryNotes(category.name)));
  }
  strip.addEventListener("click", () => openStatistics());
  body.append(cats, dashStatsButton("stats-statistics"));
}
// Shared by the Pinned/Most-used/Recent-notes dashboard widgets, reported
// directly for Most Used, but all three shared the same gap: `notePreviewText`
// *strips* markdown syntax down to plain readable text (no literal `**`), which
// isn't the same as *rendering* it, `**bold**` read as clean but unstyled
// "bold", not actual bold text, and an inline image showed nothing at all.
// `renderInlineMarkdown`'s own `compact` mode is exactly what a label-sized
// list row already uses everywhere else in this app for the same reason
// (link chips, the document sidebar), swap to it here too rather than the
// stripped-text path.
// First image in a note's raw markdown, if it has one and the URL is safe to
// load. `renderInlineMarkdown`'s `compact` mode (used below) deliberately
// swaps every image for its alt text, right for a label-sized chip, but a
// dashboard row has room for the real picture, so this widget-only path
// pulls the first one out for a thumbnail instead.
const FIRST_MD_IMAGE = /!\[([^\]\n]{0,200})\]\(([^)\n]{1,500})\)/;
function firstNoteImage(content) {
  const m = FIRST_MD_IMAGE.exec(content || "");
  if (!m) return null;
  const [, alt, url] = m;
  return isRenderableUrl(url) ? { alt, url } : null;
}

//: **An attached picture is a picture too.** Reported: "the widgets and other
//: things dont render attached files on notes like the recently added widget
//: and other areas in the application."
//:
//: The gap is in the model, not the markup: an image *embedded* in the note
//: text is `![](…)` and was found by `firstNoteImage` above, but an image
//: **attached** to the note (`entry.attachments`, its own table, `/files/{id}`)
//: appears nowhere in the note's markdown: so a note whose only picture was
//: attached rather than pasted rendered as a row of text with no picture at
//: all, in every widget, forever.
function noteRowImage(entry) {
  const embedded = firstNoteImage(wikiLinks.words(entry.content || ""));
  //: A picture at another address is never requested (audit 1029 N7), here as in the card.
  if (embedded && !isRemoteImage(embedded.url)) return embedded;
  const attached = (entry.attachments || []).find((file) => file.is_image);
  return attached ? { alt: attached.filename || "", url: `/files/${attached.id}` } : null;
}

// The non-image half of `noteRowImage`, a note's attached PDF, spreadsheet
// or the like has nothing to thumbnail, and previously had nothing shown
// for it at all here: `miniEntryList` only ever asked `noteRowImage`, so a
// note whose only attachment was a document rendered as if it were bare
// text, indistinguishable from a note with nothing attached. Reported
// directly: "files dont render in the widgets and other areas notes are
// shown."
function noteRowFile(entry) {
  const attached = (entry.attachments || []).find((file) => !file.is_image);
  return attached ? { name: attached.filename || "", url: `/files/${attached.id}` } : null;
}

function miniEntryList(body, entries, emptyText, emptyAction = null, whenOf = null) {
  if (!entries.length) {
    if (emptyText) dashEmpty(body, emptyText, emptyAction);
    return;
  }
  const ul = document.createElement("ul");
  ul.className = "dash-list";
  ul.setAttribute("role", "group"); // rows are buttons (dashActionRow says why)
  for (const entry of entries) {
    const li = document.createElement("li");
    li.dataset.obj = `note:${entry.id}`;
    // The wiki-link unwrap notePreviewText also did, renderInlineMarkdown
    // itself doesn't know `[[...]]`, only the full note-body renderer does.
    //: A `---` properties block is never the note's words (stripFrontmatter).
    //: A private note is "Private note" outside its own row and editor (Library, Connections, the graph; L-general-464).
    //: A table's cells (`previewBlocks`) and a list's items stay apart on the one line: "a · b".
    //: A picture's own markup is not words: the thumbnail shows it, and its alt read "Fern|360|left" (2026-12-22).
    const raw = entry.is_private ? "Private note" : previewBlocks(wikiLinks.words(stripFrontmatter(entry.content || "")))
      .replace(/!\[[^\]\n]{0,300}\]\([^)\n]{1,500}\)/g, "").replace(/([^\s.:;,!?])[ \t]*\n(?=[ \t]*(?:[-*+]|\d+\.)[ \t])/g, "$1 ·\n");
    const image = !entry.is_private && noteRowImage(entry);
    if (image) {
      li.classList.add("dash-has-thumb");
      const thumb = document.createElement("img");
      thumb.src = mediaSrc(image.url);
      thumb.alt = image.alt || "";
      thumb.loading = "lazy";
      thumb.className = "dash-list-thumb";
      li.appendChild(thumb);
    }
    const file = !image && !entry.is_private && noteRowFile(entry);
    const textEl = document.createElement("span");
    textEl.className = "dash-list-text";
    if (whenOf) {
      const when = document.createElement("span");
      when.className = "dash-list-when";
      when.textContent = whenOf(entry);
      textEl.appendChild(when);
    }
    // Block syntax first. renderInlineMarkdown is exactly that, INLINE, so a
    // note beginning "# Groceries" rendered the hash as literal text, which is
    // the reported "markdown still isn't rendering" on these widgets: the bold
    // and italics worked and the headings, bullets and quote marks did not, so
    // it looked like nothing was rendering at all.
    //
    // The first line becomes the row's title instead of being flattened into
    // the preview, the same shape the timeline card uses. It is what a person
    // calls the note, and without it every row in a widget starts with the
    // same three words of body text.
    //: A task's box goes with its bullet (L-world-class-178: "- [ ] email Sam" read "[ ] email Sam").
    const flat = raw.replace(/^\s*(?:#{1,6}\s+|>\s?|[-*+]\s+(?:\[[ xX]\]\s+)?|\d+\.\s+)/gm, "").trim();
    const split = flat.indexOf("\n");
    const heading = (split === -1 ? flat : flat.slice(0, split)).trim().replace(/ ·$/, "")
      || ((FIRST_MD_IMAGE.exec(entry.content || "") || [])[1] || "").split("|")[0]; // only a picture: its own name
    const rest = split === -1 ? "" : flat.slice(split + 1).replace(/\s+/g, " ").trim();

    if (heading) {
      const title = document.createElement("span");
      title.className = "dash-list-title";
      const cut = safeMdSlice(heading, 70);
      renderInlineMarkdown(title, cut.text, [], true, { underscoreSyntax: true });
      if (cut.truncated) title.appendChild(document.createTextNode("…"));
      textEl.appendChild(title);
    }
    if (rest) {
      const preview = document.createElement("span");
      preview.className = "dash-list-preview";
      const cut = safeMdSlice(rest, 110);
      renderInlineMarkdown(preview, cut.text, [], true, { underscoreSyntax: true });
      if (cut.truncated) preview.appendChild(document.createTextNode("…"));
      textEl.appendChild(preview);
    }
    if (file) {
      const chipEl = fileChip(file.name, file.url);
      chipEl.classList.add("dash-list-file-chip");
      textEl.appendChild(chipEl);
    }
    li.appendChild(textEl);
    li.title = "Open this note";
    li.addEventListener("click", () => flashEntry(entry.id));
    //: Opens on Enter and Space too, as the boards widget's rows do (INBOX
    //: 446 (5), axe's "scrollable region must have keyboard access"): with no
    //: focus in the list a keyboard could neither open a note nor scroll it.
    li.tabIndex = 0;
    li.setAttribute("role", "button");
    li.addEventListener("keydown", (e) => {
      if ((e.key === "Enter" || e.key === " ") && e.target === li) {
        e.preventDefault();
        flashEntry(entry.id);
      }
    });
    ul.appendChild(li);
  }
  body.appendChild(ul);
}

// GET /entries pages now (ENTRIES_PAGE_SIZE) rather than returning the whole
// notebook: these three widgets used to each fetch their own full copy of
// it independently, which silently would have started missing tags/notes
// past the first page on a large notebook. `allEntries` is the same data,
// already loaded by loadEntries() before any tab (including the dashboard)
// renders, and complete once its own background paging finishes, so
// preferring it is both a correctness fix and three fewer network calls.
// The fetch fallback only matters if a widget somehow renders before that
// first load, and mirrors the pattern renderRandomNoteWidget already uses.
async function renderPinnedWidget(body) {
  const entries = (await dashEntries()).filter((e) => e.pinned);
  miniEntryList(body, entries.slice(0, 5), "Star a note and it shows up here.", { label: "ph:note Open Notes", run: "tab", tab: "notes" });
}

async function renderMostOpenedWidget(body) {
  const entries = await apiJson("/most-opened", { cacheMs: 30000 });
  miniEntryList(body, entries, "Open a few notes and the ones you return to show here.", { label: "ph:note Open Notes", run: "tab", tab: "notes" });
}

//: L-chat-2054: the spaced-repetition queue's due count (`GET /review/summary`), with the sheet one press away.
DASH_WIDGETS.cards.render = async (body) => {
  const { due = 0, total = 0 } = await apiJson("/review/summary", { cacheMs: 5000 });
  if (!total) {
    dashEmpty(body, "No review cards yet. Use Add to review in a note's menu.", { label: "ph:note Open Notes", run: "tab", tab: "notes" });
    return;
  }
  const line = document.createElement("p");
  line.className = "dash-review-count";
  line.textContent = due ? `${nounCount(due, "card")} due` : "No cards due";
  const open = smallButton("ph:cards Review", "Open the review sheet", () => ensureModule("utilities").then(() => ensureModule.review()));
  body.append(line, open);
};

async function renderReviewWidget(body) {
  const queue = await apiJson("/review-queue?limit=5", { cacheMs: 30000 });
  if (!queue.count) {
    dashEmpty(body, "Nothing to check: every filing is settled.", { label: "ph:note Open Notes", run: "tab", tab: "notes" });
    return;
  }
  const line = document.createElement("p");
  line.className = "dash-review-count";
  line.textContent = `${nounCount(queue.count, "note")} to check`;
  const open = smallButton("ph:checks Review them", "Show them in Notes, filtered to is:review", async () => {
    await switchTab("notes");
    showNotesSection("browse");
    const box = $("note-search");
    if (box) {
      box.value = "is:review";
      box.dispatchEvent(new Event("input", { bubbles: true }));
    }
  });
  body.append(line, open);
}

async function renderMostUsedWidget(body) {
  const entries = await apiJson("/entries/most-accessed", { cacheMs: 30000 });
  miniEntryList(body, entries, "Ask questions and your most-used notes appear here.", { label: "ph:chat-circle Ask a question", run: "ask", tab: "chat" });
}

// The graph tab already knows how connected every note is (edges from
// EntryLink rows plus reply threads), this just ranks by how many of those
// edges touch each note, rather than asking the user to eyeball the graph
// for its own densest cluster. Perplexity brainstorm doc review flagged the
// gap: a "most-linked notes / hub" widget was one of the few ideas the app
// didn't already have a version of.
async function renderMostLinkedWidget(body) {
  const [entries, data] = await Promise.all([
    dashEntries(),
    fetchDashGraph().catch(() => null),
  ]);
  const degree = new Map();
  for (const edge of data?.edges || []) {
    if (typeof edge.source === "number") degree.set(edge.source, (degree.get(edge.source) || 0) + 1);
    if (typeof edge.target === "number") degree.set(edge.target, (degree.get(edge.target) || 0) + 1);
  }
  const byId = new Map(entries.map((e) => [e.id, e]));
  const ranked = [...degree.entries()]
    .sort((a, b) => b[1] - a[1])
    .map(([id]) => byId.get(id))
    .filter(Boolean)
    .slice(0, 6);
  miniEntryList(body, ranked, "Link notes to each other and the most-connected ones show up here.", { label: "ph:link Find links to add", run: "suggest-links" });
}

async function renderRecentNotesWidget(body) {
  //: Not a map's topics (UX-06): a map of forty listed forty one-word rows.
  const entries = (await dashEntries()).filter((e) => !e.map_topic);
  //: Each date parsed once, not twice per compare (L-world-class-354: 33ms at 4x on 5,000 notes, CPU profile).
  const newest = entries
    .map((entry) => [new Date(entry.created_at).getTime(), entry])
    .sort((a, b) => b[0] - a[0])
    .map(([, entry]) => entry);
  miniEntryList(body, newest.slice(0, 6), "Your newest notes will appear here.", { label: "ph:plus New note", run: "capture" });
}

async function renderTopTagsWidget(body) {
  const entries = await dashEntries();
  const counts = new Map();
  for (const entry of entries) {
    for (const tag of entry.tags || []) counts.set(tag, (counts.get(tag) || 0) + 1);
  }
  if (!counts.size) {
    dashEmpty(body, "Tag some notes and your top tags show up here.", { label: "ph:tag Show untagged notes", run: "untagged" });
    return;
  }
  const top = [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 12);
  const cloud = document.createElement("div");
  cloud.className = "entry-meta";
  for (const [tag, count] of top) {
    const tagChip = chip(`${tag} · ${count}`, "tag", () => filterNotesByTag(tag));
    tagChip.title = `Show notes tagged “${tag}”`;
    cloud.appendChild(tagChip);
  }
  body.appendChild(cloud);
}

async function renderQuestionsWidget(body) {
  const questions = await apiJson("/chat/recent", { cacheMs: 30000 });
  if (!questions.length) {
    dashEmpty(body, "Your recent questions will appear here.", { label: "ph:chat-circle Ask a question", run: "ask", tab: "chat" });
    return;
  }
  const box = document.createElement("div");
  box.className = "recent";
  for (const question of questions) {
    const chipEl = chip(question.length > 40 ? question.slice(0, 39) + "…" : question, "", () => {
      switchTab("chat");
      sendChatMessage(question);
    });
    chipEl.title = question;
    box.appendChild(chipEl);
  }
  body.appendChild(box);
}

// Weekly digest caching (Wave J, second pass). The AI digest is expensive,
// so once it's generated it STAYS until you regenerate, and it resets
// itself each day. Generation is a module-level promise, so switching
// away from the dashboard never cancels it, whenever it finishes, the
// result is cached and shown next time the widget is on screen.
const DIGEST_KEY = "digestCache";
let digestPromise = null; // the in-flight generation, shared across renders

function todayStamp() {
  return new Date().toISOString().slice(0, 10);
}

function loadDigestCache() {
  try {
    const cached = prefs.json(DIGEST_KEY, null);
    if (cached && cached.date === todayStamp()) return cached.text; // fresh today
  } catch {
    /* corrupt cache: ignore and regenerate */
  }
  return null;
}

// Kicks off (or reuses) one generation. Caches the result for today,
// unless the server says it isn't cacheable (e.g. Ollama was offline).
// Streams the digest, calling onDelta with each chunk so the widget can show
// words as they arrive rather than a spinner. Resolves with the full text.
function generateDigest(onDelta) {
  if (!digestPromise) {
    digestPromise = streamDigest(onDelta)
      .then((result) => {
        if (result.cacheable !== false) {
          prefs.set(
            DIGEST_KEY,
            JSON.stringify({ text: result.text, date: todayStamp() })
          );
        }
        return result.text;
      })
      .finally(() => {
        digestPromise = null;
      });
  }
  return digestPromise;
}

//: `streamDigest.source` is the caption the last streamed digest came with ("" when a model wrote it).
async function streamDigest(onDelta) {
  const response = await api("/insights/digest/stream", { method: "POST" });
  let text = "";
  let cacheable = true;
  streamDigest.source = "";
  // NDJSON: one JSON object per line, same shape as the chat stream.
  await ensureModule("ndjson");
  await api.ndjson(response, (event) => {
      if (event.type === "answer") {
        text += event.delta;
        if (onDelta) onDelta(text);
      } else if (event.type === "answer_final") {
        //: The server took a greeting or an announcement off the digest
        //: (`routes_insights`, `trim_assistant_padding`). The words already
        //: drawn are replaced once, and the trimmed text is what is cached.
        text = event.text || text;
        if (onDelta) onDelta(text);
      } else if (event.type === "done") {
        cacheable = event.cacheable !== false;
      } else if (event.type === "source") {
        //: With no model the server says so ("Your notes, no AI", CHAT_PLAN P7).
        streamDigest.source = event.label || "";
      }
  }, { label: "Digest stream" });
  return { text, cacheable };
}


async function renderDigestWidget(outer) {
  const dayBox = document.createElement("div");
  const body = document.createElement("div");
  outer.replaceChildren(dayBox, body);
  //: Awaited at the end, not dropped (dashcls-1031): the widget counted as
  //: drawn while the day's lines were still in flight, so a revisit swapped in
  //: a 119px body that grew to 259px a fetch later and pushed every card below.
  const dayDrawn = renderDayDigest(dayBox);
  //: **The week under its own label, its source as a footnote** (the owner, 2026-11-04: "clicking
  //: generate this week's digest only shows the line, from your notes, no ai"). The week was all
  //: there, under the card's fold, and its first line was the source caption at body size, so the
  //: one line in view read as the whole answer. Now "This week" labels it, the caption is a muted
  //: footnote, and a click scrolls the card to the week.
  const weekParts = (text) => ({ words: String(text || "").trimStart(), source: streamDigest.source || "" });
  const weekHead = () => {
    const head = document.createElement("p");
    head.className = "eyebrow";
    head.textContent = "This week";
    return head;
  };
  const toWeek = (head) => {
    for (let el = body.parentElement; el && el !== document.body; el = el.parentElement) {
      if (el.scrollHeight > el.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(el).overflowY)) {
        el.scrollTop += head.getBoundingClientRect().top - el.getBoundingClientRect().top;
        return;
      }
    }
  };
  const showDigest = (text, scroll = false) => {
    const { words, source } = weekParts(text);
    const head = weekHead();
    const out = document.createElement("div");
    renderMarkdown(out, words);
    const note = document.createElement("small");
    note.className = "muted";
    note.textContent = source;
    const controls = document.createElement("div");
    controls.className = "row";
    controls.appendChild(
      smallButton("ph:arrows-clockwise Regenerate", "Rebuild this week's digest now", () => {
        prefs.remove(DIGEST_KEY);
        runGeneration();
      })
    );
    body.replaceChildren(...[head, out, source ? note : null, controls].filter(Boolean));
    if (scroll) toWeek(head);
  };

  const runGeneration = () => {
    const thinking = document.createElement("p");
    thinking.className = "muted";
    setLabel(thinking, "ph:spin Thinking about your week…");
    body.replaceChildren(thinking);
    // Live-render the text as it streams in; the ring stays until the first
    // token arrives, then the words take over.
    const live = document.createElement("div");
    const liveHead = weekHead();
    let started = false;
    generateDigest((soFar) => {
      if (!body.isConnected) return;
      renderMarkdown(live, weekParts(soFar).words);
      if (!started) {
        started = true;
        body.replaceChildren(liveHead, live);
        toWeek(liveHead);
      }
    })
      .then((text) => {
        // The widget may have been left/re-rendered while we waited, 
        // only paint if this exact body is still on screen.
        if (body.isConnected) showDigest(text, true);
      })
      .catch((error) => {
        if (!body.isConnected) return;
        const retry = smallButton("ph:sparkle Generate this week's digest", "", runGeneration);
        body.replaceChildren(retry);
        toast(error.message, true);
      });
  };

  const cached = loadDigestCache();
  if (cached !== null) {
    showDigest(cached); // today's digest, kept until you regenerate
  } else if (digestPromise) {
    runGeneration(); // one is already running (from before a tab switch)
  } else {
    //: Never gated on a model (owner-1026b K3): with none, the server
    //: composes the week from the notes' own rows (`activity.week`), and a
    //: model, once on, writes the next one.
    //: Ghost: the Dashboard has one filled button, Save in Quick capture
    //: (unslop 1103, 11: two at once, 208x32 and 58x32).
    const generate = smallButton("ph:sparkle Generate this week's digest", "", runGeneration);
    body.append(generate);
  }
  await dayDrawn;
}

//: **The Notes tab's composer, here** (INBOX 1592, the owner: "like the quick capture section at the
//: top of your notes page"). The card is a copy of that tab's bar (`captureBar`, notes-list.js) and
//: opens in place into the same card (capture-card.js): Note, To-do, Draw, pictures, colour, tags,
//: Ctrl+Enter, one draft and one save path. A redraw while it is open hands it to the new bar.
async function renderQuickCaptureWidget(body) {
  const bar = document.createElement("div");
  bar.className = "capture-bar";
  bar.setAttribute("role", "group");
  bar.setAttribute("aria-label", "Add a note");
  const row = SURFACES.peek("notes", "capture-bar-row").cloneNode(true);
  //: No ids on the copy (two bars on one page): the card finds a bar by class.
  for (const el of [row, ...row.querySelectorAll("[id]")]) el.removeAttribute("id");
  bar.append(row);
  body.append(captureBar(bar));
}

async function renderRemindersWidget(body) {
  // To the end before filtering: taking four open ones out of a first page
  // that happens to be all done would show "no open reminders" to someone who
  // has plenty.
  const reminders = (await openReminders()).filter((r) => !r.done).slice(0, 4);
  //: Birthdays in the next fortnight stand with them (L-general-4686).
  const born = (await lazyScript("/js/birthdays.js")) ? await birthdays.soon() : [];
  if (!reminders.length && !born.length) {
    dashEmpty(body, "No open reminders.", { label: "ph:plus Add a reminder", run: "reminder", tab: "reminders" });
    return;
  }
  const ul = document.createElement("ul");
  ul.className = "dash-list";
  for (const b of born) dashActionRow(ul, { title: birthdays.who(b), meta: birthdays.when(b.day), hint: "Open this contact", onOpen: () => openContact(b.contact_id) });
  for (const reminder of reminders) {
    //: The widgets' own row: the thing to do, then when, as a person would say it.
    dashActionRow(ul, { title: reminder.text, meta: dashDueWords(reminder.due_at), hint: "Open this reminder", onOpen: () => flashReminder(reminder.id) });
    //: Its words as inline Markdown (L-world-class-178: a reminder made from a note showed "**Sam**" raw).
    renderInlineMarkdown(ul.lastElementChild.querySelector(".dash-list-title"), reminder.text, [], true);
    ul.lastElementChild.classList.toggle("overdue", parseServerTime(reminder.due_at) < new Date());
    renderRemindersWidget.check(ul.lastElementChild, reminder);
  }
  body.appendChild(ul);
}

//: The reminders list's own done check on the widget's row (L-general-4674). The row's button moves to the words,
//: since a button cannot hold a checkbox.
//: `tick(box)` for a row that is a task of a note (dash-today.js).
renderRemindersWidget.check = (li, reminder, tick = null) => {
  const words = li.querySelector(".dash-list-text");
  words.tabIndex = 0;
  words.setAttribute("role", "button");
  li.removeAttribute("tabindex");
  li.setAttribute("role", "group");
  const box = document.createElement("input");
  box.type = "checkbox";
  box.className = "dash-check";
  box.title = "Mark done";
  box.setAttribute("aria-label", `Mark done: ${reminder.text}`);
  for (const type of ["click", "keydown"]) box.addEventListener(type, (event) => event.stopPropagation());
  box.addEventListener("change", async () => {
    if (tick) await tick(box).catch((error) => toast(error.message, true));
    else await loadReminders.tick(reminder, box);
    renderDashboard();
  });
  li.prepend(box);
};

//: The two lists of what is due drawn again after an Undo, a Redo or a change made in another place.
renderRemindersWidget.redraw = async () => {
  const grid = renderDashboard.away() ? null : await renderDashboard.filled();
  if (grid) refreshDashWidgets(grid, (widget) => widget.due);
};
{
  //: Drawing them reads the list too, so only a list that says something else draws them.
  const said = (rows) => JSON.stringify((rows || []).map((r) => [r.id, r.due_at, r.text, r.done]));
  let last = null;
  appState.subscribe("reminders", (rows) => {
    const now = said(rows);
    if (last !== null && now !== last) renderRemindersWidget.redraw();
    last = now;
  });
}

//: "Today, 4:00 PM", "Tomorrow, 9:00 AM", "Friday, 9:00 AM" inside a week, then the day by its date.
function dashDueWords(iso, now = new Date()) {
  const due = parseServerTime(iso);
  if (!due) return "";
  const days = Math.round((new Date(due).setHours(0, 0, 0, 0) - new Date(now).setHours(0, 0, 0, 0)) / 86400000);
  const time = due.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", ...clockOptions() });
  const named = { "-1": "Yesterday", 0: "Today", 1: "Tomorrow" }[days];
  const day = named || (days > 1 && days < 7 ? due.toLocaleDateString(undefined, { weekday: "long" }) : "");
  return day ? `${day}, ${time}` : reminderDueText(due);
}

//: Open goals (kind "goal", not lists), newest first: a button each, with "X of Y done" and the Goals tab's bar.
DASH_WIDGETS.goals.render = async function renderGoalsWidget(body) {
  const data = await apiJson("/goals?kind=goal&state=open", { cacheMs: 4000 }).catch(() => null);
  const goals = (data?.goals || []).slice(0, 4);
  if (!goals.length) {
    dashEmpty(body, data ? "No open goals." : "Couldn't load your goals.", { label: "ph:plus Add a goal", run: "goals", tab: "notes" });
    return;
  }
  const ul = document.createElement("ul");
  ul.className = "dash-list dash-goals";
  for (const goal of goals) {
    const { total, done, percent } = goal.progress;
    const onOpen = () => ensureModule("captureAskMore").then(() => flashReminder.one("goal", goal.id));
    dashActionRow(ul, { title: goal.title, meta: total ? `${done} of ${total} done` : "No steps yet", hint: "Open this goal", onOpen });
    const bar = Object.assign(document.createElement("progress"), { className: "dash-goal-bar", max: 100, value: percent, ariaHidden: "true" });
    ul.lastElementChild.querySelector(".dash-list-text").append(bar);
  }
  body.append(ul);
};

// --- activity heatmap (a year of capture activity, GitHub-style) ------------

//: The days grid and its key, for the dashboard's year and the Statistics page's stretch: each
//: cell holds its day's place in `counts` as `data-i`.
renderHeatmapWidget.grid = function heatGrid(counts, first, label) {
  const start = new Date(`${first}T00:00:00`);
  const busiest = Math.max(...counts);
  const grid = document.createElement("div");
  grid.className = "heatmap";
  //: `overflow-x: auto` makes this a scroll container, and Chromium gives
  //: every scroll container a tab stop so a keyboard user can scroll it with
  //: the arrow keys. Measured with a Tab walk: focus lands here, and it was
  //: the one element on the dashboard a screen reader would announce as
  //: nothing at all. A scrollable region that takes focus needs a role and a
  //: name, so it announces as what it is rather than as a bare group.
  //:
  //: `role="img"`, not `group`: the 365 day cells carry `title` text each,
  //: and a group would have a screen reader walk all of them one at a time
  //: to reach the same story the summary line under the grid already tells
  //: in one sentence. This is a graphic drawn out of divs, so it announces
  //: as one, and the tab stop Chromium gives it still scrolls with arrows.
  grid.setAttribute("role", "img");
  grid.setAttribute("aria-label", label);
  //: axe `scrollable-region-focusable` (serious): the grid scrolls sideways
  //: and nothing in it takes focus. An explicit stop, with a ring below
  //: (`.heatmap:focus-visible`), so the arrow keys reach the older weeks.
  grid.tabIndex = 0;
  //: **Full size, scrolled rather than shrunk** (2026-09-09: "it looked better bigger and scrolled to the
  //: right"): cells at `--heat-cell-max` in 03-dashboard-widgets.css, the whole stretch, opened at its end.
  // Pad so each column is a whole week starting on Sunday, and the last one is whole too.
  const lead = start.getDay();
  const cells = [];
  for (let i = 0; i < Math.ceil((lead + counts.length) / 7) * 7; i++) {
    const cell = document.createElement("span");
    const index = i - lead;
    if (index < 0 || index >= counts.length) cell.className = "heat-cell heat-blank";
    else {
      const count = counts[index];
      // Five buckets, scaled against the busiest day so quiet notebooks still show contrast.
      cell.className = `heat-cell heat-${count === 0 ? 0 : Math.min(4, Math.ceil((count / busiest) * 4))}`;
      const day = new Date(start);
      day.setDate(day.getDate() + index);
      cell.dataset.i = index;
      cell.title = `${day.toLocaleDateString()}, ${nounCount(count, "note")}`;
    }
    cells.push(cell);
  }
  //: **Opens at today by CSS alone** (INBOX 1578, then 1741). The grid is `direction: rtl`, so a
  //: scroll box starts at its right edge, and its columns run right to left: the weeks are
  //: appended newest first, which draws them oldest to newest, left to right. The end was read
  //: from the last cell's rect (a layout read of 13k nodes, 70ms at 4x) and re-taken on every
  //: refit; nothing reads it now, and a reader who scrolls away is simply left there.
  for (let w = cells.length - 7; w >= 0; w -= 7) grid.append(...cells.slice(w, w + 7));

  const legend = document.createElement("div");
  legend.className = "heat-legend muted";
  const less = document.createElement("span");
  less.textContent = "Less";
  legend.appendChild(less);
  for (let level = 0; level <= 4; level++) {
    const swatch = document.createElement("span");
    swatch.className = `heat-cell heat-${level}`;
    legend.appendChild(swatch);
  }
  const more = document.createElement("span");
  more.textContent = "More";
  legend.appendChild(more);
  return [grid, legend];
};

async function renderHeatmapWidget(body) {
  const data = await apiJson("/insights/heatmap").catch(() => null);
  if (!data) {
    body.textContent = "Couldn't load your activity.";
    body.classList.add("muted");
    return;
  }
  if (!data.total) {
    dashEmpty(body, "Save some notes and your activity shows up here.", { label: "ph:plus New note", run: "capture" });
    return;
  }

  const [grid, legend] = renderHeatmapWidget.grid(data.counts, data.start, `Activity over the last year, ${nounCount(data.total, "note")}`);
  body.append(grid, legend);

  const summary = document.createElement("p");
  summary.className = "muted";
  //: The busiest day is a date with its count ("10 March, 4 notes"), not a bare
  //: number that reads as a number of days (sweep 1028b W15).
  const top = new Date(`${data.start}T12:00:00`);
  top.setDate(top.getDate() + data.counts.indexOf(data.busiest));
  const busiest = data.busiest ? ` · busiest day ${top.toLocaleDateString(undefined, { day: "numeric", month: "long" })} (${nounCount(data.busiest, "note")})` : "";
  summary.textContent = `${nounCount(data.total, "note")} in the last year${busiest}`;
  //: Brief 89 (statistics row 1): the page is one click from here, the
  //: grid itself and the button below, where it was three (Settings,
  //: General, What you use).
  const stats = dashStatsButton("heatmap-statistics");
  grid.addEventListener("click", () => openStatistics());
  //: In a row so the button is its own width beside the line, not a bar.
  const foot = document.createElement("div");
  foot.className = "row";
  foot.append(summary, stats);
  body.appendChild(foot);
}

// --- category breakdown ------------------------------------------------------

//: `asPie` is the Category mix widget (L-world-class-179): the same counts drawn
//: by the chart recipe (`drawAskChart`, kind "pie", ask-chart.js), never a
//: second chart; each slice wears its category's dot colour and a click shows
//: that category's notes, as a bar here does.
async function renderCategoriesWidget(body, asPie = false) {
  const stats = await fetchDashStats().catch(() => null);
  const categories = ((stats && stats.categories) || []).filter((row) => !asPie || row.count > 0);
  if (!categories.length) {
    dashEmpty(body, asPie ? "Save a few notes and the share each category holds appears here." : "Save a few notes and your categories appear here.", { label: "ph:plus New note", run: "capture" });
    return;
  }
  if (asPie) {
    const host = document.createElement("div");
    host.className = "ask-chart dash-mix";
    body.replaceChildren(host);
    await ensureModule("askHistory");
    const rows = categories.map(({ name, count }) => ({ label: name, value: count, colour: categoryDotColour(name) }));
    drawAskChart(host, {
      kind: "pie",
      by: "category",
      title: "Notes by category",
      rows,
      total: rows.reduce((sum, row) => sum + row.value, 0),
      onPick: (row) => (row.other ? switchTab("notes") : showCategoryNotes(row.label)),
    });
    return;
  }
  const max = categories[0].count || 1;
  const list = document.createElement("div");
  list.className = "cat-bars";
  for (const { name, count } of categories.slice(0, 8)) {
    const row = document.createElement("button");
    row.type = "button";
    row.className = "cat-row";
    row.title = `Show the ${name} notes`;
    const label = document.createElement("span");
    label.className = "cat-name";
    label.append(categoryMark(name), name);
    const track = document.createElement("span");
    track.className = "cat-track";
    const fill = document.createElement("span");
    fill.className = "cat-fill";
    //: Accent unless the person gave this category a colour.
    const chosen = categoryColour(name);
    if (chosen) fill.style.setProperty("--cat-fill", chosen);
    fill.style.width = `${Math.max(6, (count / max) * 100)}%`;
    track.appendChild(fill);
    const num = document.createElement("span");
    num.className = "cat-count";
    num.textContent = count;
    row.append(label, track, num);
    row.addEventListener("click", () => showCategoryNotes(name));
    list.appendChild(row);
  }
  body.appendChild(list);
  //: The review queue's size (WORLD_CLASS_PLAN section 17, row 1): the
  //: filings Atlas was unsure of or left in Uncategorised, with the way in.
  const waiting = (stats && stats.to_review) || 0;
  if (!waiting) return;
  const line = document.createElement("p");
  line.className = "muted night-questions";
  line.textContent = `${nounCount(waiting, "note")} to check where ${waiting === 1 ? "it was" : "they were"} filed.`;
  const open = smallButton("ph:check-square Review filings", "The Notes list, filtered to the filings to check", () => showNotesFilter("is:review"));
  const review = document.createElement("div");
  //: The night widget's question line is the same shape: one recipe, no new rule.
  review.className = "row night-questions-row";
  review.append(line, open);
  body.appendChild(review);
}
