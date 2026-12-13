// capture-ask.js: capture, notes and documents, Ask, suggested questions, Ask
// history. Moved out of app.js on 2026-09-26 as one contiguous range (INBOX 426
// cc, docs/roadmap/agent-remaining/appjs-split.md). A classic script sharing
// app.js's globals, loaded in app.js's old order; nothing in an earlier file
// calls into it while the page loads (scratchpad/appjs-map.js --check).

// --- capture -----------------------------------------------------------------

// --- notes ↔ documents ------------------------------------------------------
// Asked for directly: "a way to link documents to new notes I create in the
// capture tab… the documents and notes sections need to be more integrated".
// The picker adds; the chips are how you take one back off before saving.

const captureDocuments = new Set();

//: Files waiting to become attachments on a note that does not exist yet.
//: The long "why staging" explanation lives on `handleFileUpload`, which is
//: the only thing that fills this.
//:
//: **Declared here, ~19,000 lines before its first write, and that is the
//: fix for a real crash.** It was originally declared next to
//: `handleFileUpload`, near the end of the file, but `renderCaptureFiles`
//: reads it, and the draft-restore IIFE calls that at module load time, from
//: *earlier* in the file. `let` is hoisted into the temporal dead zone
//: rather than initialised, so that read threw `Cannot access
//: 'captureStagedFiles' before initialization`, which aborted the rest of
//: app.js: `initAuth` never ran, the splash never hid, and the app sat on
//: its loading screen forever. The boot guard added the same session caught
//: it; without it the cause would have been a silent hang.
//:
//: `node --check` does not catch this: it is valid syntax and a runtime
//: ordering fault. The lesson for anything similar: module-level state read
//: during load must be declared above every path that runs at load.
let captureStagedFiles = [];

let captureDocumentTitles = new Map();
// The last list the server gave us, so removing a chip can put that document
// back in the adder's menu without a second round trip.
let captureDocumentList = [];

//: Filing options (owner, 2026-11-11, decision 6): a kebabMenu by the Filing row for
//: `ask_when_unsure`, the key Settings writes. A block of its own adds no shared name; wired
//: once the Notes surface is built, so a document made elsewhere (documents.js calls
//: `loadCaptureDocuments`) cannot build the Notes template just to fill this slot.
onSurface("notes", () => {
  async function render(on) {
    const slot = $("capture-filing-options");
    if (!slot) return;
    if (typeof on !== "boolean") on = Boolean((await apiJson("/preferences").catch(() => null))?.ask_when_unsure);
    const flip = async () => {
      //: Read back: `setPreference` toasts a failed save, and the label must not flip then.
      await setPreference("ask_when_unsure", !on);
      render();
    };
    slot.replaceChildren(
      kebabMenu(
        [
          {
            ...makeMenuItem(`ph:${on ? "check-circle" : "circle"} Ask me when it is not sure: ${on ? "on" : "off"}`, "Unsure filings wait for you", flip),
            group: "Filing",
          },
          {
            ...makeMenuItem("ph:gear Filing settings", "In Settings, Background tasks", () => openSettingsModal("tasks", "pref-ask-when-unsure")),
            group: "Settings",
          },
        ],
        "Filing options",
      ),
    );
  }
  document.addEventListener("filing-options", () => render());
  //: Delegated: `$()` on a Settings id would build it at load.
  document.addEventListener("change", (e) => {
    if (e.target?.id === "pref-ask-when-unsure") render(e.target.checked);
  });
});

//: **Template variables** (WORLD_CLASS_PLAN 5 item 4). `{date}` was the one
//: a note template had; `{{date}}` and `{{time}}` read the same way (one or
//: two braces), `{{clipboard}}` is what is on the clipboard when the template
//: is used, and `{{cursor}}` is where the caret lands. The preview shows the
//: clipboard as a placeholder rather than reading it before anything is chosen.
const NOTE_TEMPLATE_CURSOR = "{{cursor}}";

//: The date a template or the "/" menu writes (audit 1031 N24): the words the
//: app uses everywhere else ("Oct 31, 2026"), not the numeric "10/31/2026".
const stampDate = (when) => when.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });

//: **More variables, and fields** (L-world-class-22). `{{title}}` is the
//: Capture title field's text, `{{weekday}}` the day's name, `{{space}}` the
//: space the window is in (empty under All spaces). `${Label}` is a prompted
//: field, the documents' `${Name}` (`docSectionFill`) for a note: asked for
//: once and filled at every place it stands (`noteTemplateForUse`).
function noteTemplateText(raw, clipboard = "[clipboard]", fields = {}) {
  const now = new Date();
  return String(raw || "")
    .replace(/\{\{?date\}\}?/g, stampDate(now))
    .replace(/\{\{?time\}\}?/g, now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", ...clockOptions() }))
    //: One brace or two, as {date} is: the Journal's `{weekday}` came out as written from the "/" menu.
    .replace(/\{\{?weekday\}\}?/g, now.toLocaleDateString(undefined, { weekday: "long" }))
    .replaceAll("{{title}}", document.getElementById("entry-title")?.value.trim() || "")
    .replaceAll("{{space}}", activeSpaceId() === SPACE_ALL ? "" : (spacesCache.find((space) => space.id === activeSpaceId())?.name || ""))
    .replaceAll("{{clipboard}}", clipboard)
    //: Last, so an answer is text and never a variable.
    .replace(/\$\{([^}]+)\}/g, (whole, label) => (Object.hasOwn(fields, label.trim()) ? fields[label.trim()] : whole));
}

//: The rich editor mounted over `box`, or null: `noteSurfaceFor` lives in
//: the documents bundle, which may not have arrived, and its answer is
//: read, so it cannot be a stand-in. The one guard for every caller.
function noteSurfaceIfAny(box) {
  return typeof noteSurfaceFor === "function" ? noteSurfaceFor(box) : null;
}

// ROADMAP.md Tier 2 §16d, asked for directly: an optional title field
// where a note is created. Not a second stored field, it writes the same
// leading `# heading` line `manager.extract_title` already reads on every
// note (§43), so a title typed here reads back identically to one typed
// as the note's own first line. Only prepended when the title box actually
// has something in it, so a note with no title is unchanged from today.
//: **Under the property block, never above it** (meetings-644 audit, item 6).
//: A note of a type opens with its `---` block, and a block is a block only
//: at the very top: a title written above it turned every property into
//: body text. So the heading goes after the closing fence when there is one.
function withTitle(content, title) {
  const trimmed = (title || "").trim();
  const body = stripFrontmatter(content);
  return trimmed ? `${content.slice(0, content.length - body.length)}# ${trimmed}\n\n${body.replace(/^\n+/, "")}` : content;
}

// **Tag suggestions while composing, not just after saving.** Reported
// directly: "the ai and application doesnt suggest tags either before
// creating a new note or after". `/entries/suggest-tags` needs only the
// draft's text and title (INBOX 781: the same engine as the note card's and
// Tag and file with Atlas), so it runs on the Capture box, debounced.
let captureTagSuggestTimer = null;
let captureTagSuggestSeq = 0; // invalidated on every keystroke, a slow reply
// to an earlier, shorter draft must never overwrite what a newer one asked for.

//: Says an empty note cannot be saved, and wipes that line as soon as the person answers it. Bound
//: once per complaint rather than at startup, so a composer that never
//: errored carries no listener at all, and `{ once: true }` means the pair
//: cannot accumulate over a session of near-misses.
//: The note limit, said before Save (L-ui-modernisation-331); on `captureNeedsWords` so the shared scope gains no name.
captureNeedsWords.overLimit = (text, show = (m) => { $("save-status").textContent = m; $("save-status").classList.add("error"); }) => {
  const over = text.length - 500000; // MAX_NOTE_CONTENT, api/schemas.py
  if (over > 0) show(`This note is ${over.toLocaleString()} characters over the 500,000 limit. Shorten it or split it in two.`);
  return over > 0;
};
function captureNeedsWords() {
  const status = $("save-status");
  status.textContent = "Write something first, then save.";
  status.classList.add("error");
  const clear = () => {
    if (!status.classList.contains("error")) return;
    status.textContent = "";
    status.classList.remove("error");
  };
  $("entry-content")?.addEventListener("input", clear, { once: true });
  $("entry-title")?.addEventListener("input", clear, { once: true });
}


// --- ask ----------------------------------------------------------------------

// Conversation memory (Round 1): the running conversation, sent back so the
// model can handle "and what about…". Capped so requests stay small.
let conversation = [];
//: Indexes into `conversation` the question on screen followed on from, and
//: the chain a pressed next-question chip hands the next question (INBOX 490).
let askTrail = [];
let askTrailPending = null;
const MAX_CLIENT_HISTORY = 4;
let askController = null; // AbortController for the in-flight stream
let lastQuestion = ""; // powers the Retry button

// Honest label for how the matching notes were found.
const SEARCH_MODE_LABELS = {
  // Both searches ran and their rankings were fused, the normal case whenever an embedding backend
  // is up. Named for what it is: "semantic search" would now be a half-truth, and the label is the
  // app's own account of how it found what it is showing you.
  hybrid: "meaning + keywords",
  semantic: "semantic search",
  keyword: "keyword search",
  recent: "recent notes", // broad question → showing recent entries
  // These two were missing and rendered raw, so the panel said "dated", the
  // internal name, in a strip whose whole job is telling you in plain words how
  // the app found what it is showing you.
  dated: "by date",
  none: "nothing searched",
  // Matched the subject, not the stated time, see the note above
  // renderChatMeta's empty-results branch for the reasoning (§38 bug report:
  // a joke tagged joke/jokes/funny, asked about as "two weeks ago", was
  // actually three).
  outside_range: "matched, wrong time",
  //: The question named a category ("notes in Health"): its notes, newest
  //: first (search_manager._named_category).
  category: "that category",
  //: The notes written in the asked time ("what did I write this week"): it
  //: rendered raw, "Sources: 6 notes · window" (L-chat-299).
  window: "written then",
  named: "named in the answer", // no search ran: the app's own reader named these (the owner, 2026-12-13)
};

// Say something to a screen reader without putting anything on screen. Used
// for changes whose only visible signal is colour or position.
//: `settle`: wait that long for the last call (a list drawn three times in one
//: filter says its count once); `once`: not again while the last settled line is
//: the same, so a redraw of an unchanged list is silent (audit 1028 S92).
function announce(message, { settle = 0, once = false } = {}) {
  const region = $("live-region");
  if (!region) return;
  if (settle) {
    clearTimeout(announce.timer);
    announce.timer = setTimeout(() => {
      if (once && announce.said === message) return;
      announce.said = message;
      announce(message);
    }, settle);
    return;
  }
  // Clearing first guarantees the change is seen as new even when the same
  // message is announced twice in a row.
  region.textContent = "";
  requestAnimationFrame(() => (region.textContent = message));
}

// Jump to an entry in the Notes tab and flash it, shared by search
// results, most-used, and related-notes chips.
//: What the popup agent's "Use the open note" toggle reads when nothing is
//: being edited: the last note this session actually opened. `flashEntry` is
//: every route to a note there is (a search result, a citation, the graph, a
//: wiki link), which is why the tracking sits here rather than at the dozen
//: call sites.
let lastOpenedEntryId = null;

//: **What a sentence is matched on: its letters and digits, nothing else**
//: (INBOX 318). The grounded sentence is the answer's markdown source and the
//: page holds what the renderer made of it, and the two differ in exactly the
//: characters that carry no words: `**` and `*` vanish, a list's `- ` is
//: drawn as a bullet, a link keeps its text and loses its target, and
//: emphasis cuts one sentence into three text nodes. Measured with an answer
//: shaped the way a model writes (a lead-in, a list with bold labels, a
//: closing sentence with one word in italics): the grounding named every note
//: and not one marker was placed, because the old search looked for the raw
//: sentence inside one text node at a time. Compared on letters and digits
//: across the whole block, the formatting cannot make a sentence unfindable,
//: and it cannot make one match in the wrong place either: a sentence of a
//: dozen words is the same run of letters wherever it is drawn.
const CITATION_WORD_CHAR = /[\p{L}\p{N}]/u;

//: Where the marker goes once the sentence's last letter is found: after the
//: punctuation that closes it, and outside any bold or italic the sentence
//: ended inside, so the digit is not drawn bold because the last word was.
const CITATION_CLOSING = /[.!?:;,)\]"'”’…。！？）」』】〕]/
const CITATION_INLINE_TAGS = new Set(["STRONG", "EM", "B", "I", "A", "CODE", "MARK", "S", "DEL", "SPAN"]);
//: **One mark per run, at its end** (the owner, 2026-09-24: "the amount of
//: intext referencing like with the 1's is a little excessive"; a four-sentence
//: paragraph from one guide carried four). Sentences of one paragraph backed by
//: the same notes are one claim, so one mark where the run ends; it stays where
//: the set of notes or the paragraph changes, and its hover passage moves to
//: the run's last mark.
const CITATION_BLOCK = "p, li, blockquote, td, th, h1, h2, h3, h4, h5, h6, dd";
//: **A cited note's pictures beside its citation** (INBOX 502): up to three
//: lazy thumbnails after the chip; one opens the note's pictures in the
//: lightbox. Alt: the caption or reading (`picture_alts`), else the Markdown's.
const GROUNDING_THUMBS = 3;
const pictureItems = (pictures) =>
  pictures.map((p) => ({ filename: p.url.split("/").pop(), getUrl: () => mediaSrc(p.url) }));

//: The Evidence checks switch, read once and again after Settings writes it
//: (`evidenceSwitchReset`). Unknown counts as on: the view is the default.
let evidenceSwitchLoad = null;
let evidenceChecksKnown = null;

let evidenceViewCount = 0;

//: **Pictures inside the answer** (INBOX 526): the model writes `[picture N]` (N = the note's prompt number, `.2` for
//: its second picture); the token becomes a figure after its block. No token: a cited note whose pictures are the
//: point gets one after its first citation. Three at most; run after the citations, on every answer surface.
const PICTURE_TOKEN = /\[picture (\d{1,3})(?:\.(\d{1,2}))?\]/gi;

//: **An answer starts at its first word** (L-chat-657): a leading blank line or zero-width mark drew an empty first
//: paragraph (23px plus its margin, measured at 950px); a first line's own indent stays (a code block).
function answerLead(text) {
  const s = String(text ?? "");
  const run = s.match(/^[\s​-‏⁠﻿]*/)[0];
  if (run.length === s.length) return "";
  return run.lastIndexOf("\n") < 0 ? s.replace(/^[​-‏⁠﻿]+/, "") : s.slice(run.lastIndexOf("\n") + 1);
}
//: A live paint holds back a half-written token. Here, not in capture-ask-more: the live renderer below calls it
//: synchronously, and a lazy stub answers a first call with a promise (Chat streaming before Notes was ever opened).
function holdPictureTokens(text) {
  const clean = String(text ?? "").replace(PICTURE_TOKEN, "");
  const tail = clean.match(/\[[^\]\n]{0,14}$/);
  return tail && "[picture 9.9]".startsWith(tail[0].toLowerCase().replace(/\d+/g, "9")) ? clean.slice(0, tail.index) : clean;
}
const FIGURES_MAX = 3;
const PICTURE_ASK = /\b(picture|photo|image|screenshot|sketch|drawing|diagram|whiteboard|scan|show me|look(s|ed)? like)/i;

//: **The answer, kept** (CHAT_PLAN B12): a note, a document, or a mind map of the notes it cites, from the ⋯ beside
//: Copy; each goes on the undo stack. Built on first use in ask-compose.js (lazy).
let askKept = null;

// Longer than the backend's own 120s per-chunk Ollama timeout (see the
// idle-read guard inside streamChat below) so a real "offline" answer from
// that always has time to arrive first.
const STREAM_IDLE_TIMEOUT_MS = 150_000;

//: **How long after the notes are in before "Waking the model…"** (INBOX 649).
//: A model already in memory starts its first token well inside this; one
//: that is being loaded from disk does not, and that quiet is the only signal
//: the stream gives, so it is the one honest basis for the phase.
const MODEL_LOAD_HINT_MS = 5000;

// Live markdown while streaming. Re-parsing the WHOLE accumulated answer on
// every animation frame is what made long answers feel laggy (each frame
// rebuilt the entire DOM). We now coalesce updates to ~15fps and skip the
// work entirely when the text hasn't changed: smooth, and far less main-
// thread churn, so other animations (the typing dots) don't stutter.
const LIVE_RENDER_INTERVAL_MS = 66;
//: `afterPaint`, when given, runs after every paint: a paint rebuilds the box
//: from raw markdown, so anything written into it afterwards (the Ask tab's
//: citation markers, placed while the answer streams, INBOX 320) has to be
//: written again each time or it lasts a fifteenth of a second.
// LIVE-BLOCKS-BEGIN
//: **Where a streaming answer can be cut into finished blocks** (audit 1028 E34).
//: Returns the offset of the last line that starts a new block after a blank
//: line, outside any fence, or `from` when there is none yet, or -1 when the
//: text holds a construct that spans blank lines or points back at an earlier
//: block (maths, columns, footnotes, a contents list), which is drawn whole.
//: A line that may continue the block above (an item, a table row, a quote,
//: an indented line) never starts one, and neither does a half-typed line.
//: A property of the renderer, not a name of its own: the shared scope is capped.
liveMarkdownRenderer.blockBreak = (text, from) => {
  if (/\[\^|\$\$|\[TOC\]|^\s*:::/im.test(text)) return -1;
  let best = from;
  let fenced = false;
  let blank = false;
  for (let at = from, end; (end = text.indexOf("\n", at)) !== -1; at = end + 1) {
    const line = text.slice(at, end);
    const fence = line.trim().startsWith("```");
    if (!fenced && blank && line.trim() && (fence || !/^(?:\s|[-*+](?:\s|$)|\d+[.)](?:\s|$)|[|>])/.test(line))) best = at;
    if (fence) fenced = !fenced;
    blank = !line.trim();
  }
  return best;
};
// LIVE-BLOCKS-END
function liveMarkdownRenderer(box, afterPaint = null) {
  let latest = "";
  let rendered = null;
  let timer = null;
  let lastRun = 0;
  //: Finished blocks are drawn once and kept (`kept` is their markdown, `keptCount` the nodes they made); a flush
  //: draws only the text after them into a scratch box and swaps it for what followed, so its cost is the open block,
  //: not the answer so far. Text that no longer starts with `kept` (a held-back picture token) or a box emptied by
  //: someone else starts over from the whole text.
  let kept = "";
  let keptCount = 0;
  const draw = (text) => {
    const scratch = document.createElement("div");
    renderMarkdown(scratch, text);
    box.append(...scratch.childNodes);
  };
  const paint = (clean) => {
    if (!clean.startsWith(kept) || box.childNodes.length < keptCount) [kept, keptCount] = ["", 0];
    const cut = liveMarkdownRenderer.blockBreak(clean, kept.length);
    if (cut < 0) [kept, keptCount] = ["", 0];
    while (box.childNodes.length > keptCount) box.lastChild.remove();
    if (cut > kept.length) {
      draw(clean.slice(kept.length, cut));
      kept = clean.slice(0, cut);
      keptCount = box.childNodes.length;
    }
    draw(clean.slice(kept.length));
  };

  let gap = LIVE_RENDER_INTERVAL_MS;
  const flush = () => {
    timer = null;
    lastRun = performance.now();
    if (latest === rendered) return; // nothing new since last paint
    rendered = latest;
    paint(holdPictureTokens(latest));
    afterPaint?.();
    gap = Math.max(LIVE_RENDER_INTERVAL_MS, (performance.now() - lastRun) * 4);
  };

  const render = (text) => {
    latest = answerLead(text);
    if (timer) return;
    const wait = Math.max(0, gap - (performance.now() - lastRun));
    timer = setTimeout(flush, wait);
  };
  //: **The last paint has to be cancellable, or it lands after the turn is
  //: over.** Measured while fixing INBOX 40: a skill run's citation markers
  //: were placed correctly and then vanished within a frame or two, and this
  //: is what removed them. Every delta schedules a paint up to
  //: `LIVE_RENDER_INTERVAL_MS` in the future; the stream then ends,
  //: `finalise()` re-renders each step from its raw markdown and the caller
  //: puts the markers in, and *then* the timer that was already armed fires
  //: and repaints the box from `latest`, throwing them away again. Nothing
  //: about it is visible: the prose is identical, only the markers are gone,
  //: which is why it read as "citations do not work in a skill run" rather
  //: than as a race.
  render.stop = () => {
    if (timer) clearTimeout(timer);
    timer = null;
    rendered = latest; // so a later call cannot decide it still owes a paint
  };
  return render;
}

// --- suggested questions (Round 1) ----------------------------------------------

// --- Ask history: browse back through every notes-only question, not just
// the last five as reask chips. Requested directly: "I want the ask feature
// to be basically a personal notes browser." Every turn behind this panel
// was already written server-side by chat_stream (routes_ask_history.py);
// this is read, search, pin, delete and "reopen" only. ---------------------

let askHistoryOpen = false;
//: The badge's last answer, kept so Get started (first-run.js) reads it instead of
//: asking again: at boot both asked within half a second, and a POST between them
//: (`/recordings/recover`) emptied the GET cache. `null` until the badge has read.
let askBadgeTotal = null;

//: Every tags field gets the tag list under it (tag-suggest.js, lazy: the
//: first focus loads it). It replaced a `<datalist>`, whose arrow and list
//: Chromium drew at its own size and alignment (INBOX 435).
//: Typing or a press after Escape opens it again in the field that kept the
//: focus.
for (const type of ["focusin", "input", "click"]) {
  document.addEventListener(type, (event) => {
    const box = event.target;
    if (box.matches?.("#entry-tags, .note-edit-tags > input")) openTagSuggest(box);
    //: Every search box carries `data-search-scope`: the first focus loads its
    //: suggestions (search-suggest.js, lazy), and typing or a press after Escape
    //: opens them again. Not a `LAZY_ENTRY_POINTS` stand-in: app.js is at its cap.
    else if (box.matches?.("input[data-search-scope]")) ensureModule("searchSuggest").then(() => openSearchSuggest(box));
  });
}

//: A press on Private before quick-note.js has loaded (it is preloaded 3 s after boot) loads it and flips the lock itself:
//: its own listener is attached after this click has gone by. Once `lock` exists its listener takes every press.
onSurface("notes", () => {
  $("entry-private")?.addEventListener("click", async (event) => {
    if (!createNoteSafely.lock && (await ensureModule("quickNote"))) createNoteSafely.lock.flip(event.target.closest("button"), "captureDraftPrivate");
  });
});

//: Open questions (WORLD_CLASS_PLAN I3, row 7): the Notes, Questions view is
//: questions-view.js, lazy (INBOX 688 moved it to make room for the Ask box's
//: answer switch). The Ask scope it sets stays here: `askQuestion` reads it.
let askScope = null;

//: `showAskAsOf` is in the lazy gesture-kit.js (a stand-in, lazy-entries.js).

//: From app.js (its cap), 2026-10-06; read at call time only.
// --- capture templates (Wave B) ---------------------------------------------------

const BUILTIN_TEMPLATES = [
  { name: "Journal", description: "A day in a few lines: gratitude, what happened, tomorrow.", content: "# {weekday}, {date}\n\n> [!quote] Today in one line\n> {{cursor}}\n\n## Grateful for\n\n- \n- \n\n## What happened\n\n## On my mind\n\n## Tomorrow I will\n\n- [ ] \n" },
  { name: "Daily plan", description: "The one thing, a top three and the day's shape.", content: "# Plan for {weekday}, {date}\n\n> [!tip] The one thing that matters today\n> {{cursor}}\n\n## Top three\n\n- [ ] \n- [ ] \n- [ ] \n\n## Schedule\n\n| When | What |\n| --- | --- |\n| Morning | |\n| Afternoon | |\n| Evening | |\n\n## Later, not today\n\n- \n\n## End of day\n\n- Done: \n- Carry over: \n" },
  { name: "Weekly review", description: "Wins, lessons and next week's three.", content: "# Week of {date}\n\n## Wins\n\n- {{cursor}}\n\n## What did not go to plan\n\n- \n\n> [!note] What I would tell myself on Monday\n> \n\n## Next week's three\n\n- [ ] \n- [ ] \n- [ ] \n\n## Energy\n\nOut of 10: \n" },
  { name: "Meeting", description: "Agenda, notes, decisions and who does what.", content: "---\ntype: Meeting\n---\n## Agenda\n\n1. {{cursor}}\n\n## Notes\n\n## Decisions\n\n> [!success] Decided\n> \n\n## Action items\n\n| Who | What | By when |\n| --- | --- | --- |\n| | | |\n\n## Follow up\n\n- [ ] \n" },
  { name: "Project", description: "Why, what done looks like, milestones and risks.", content: "# ${Project}\n\n> [!abstract] Why this project\n> {{cursor}}\n\n## Done looks like\n\n- \n\n## In and out of scope\n\n| In | Out |\n| --- | --- |\n| | |\n\n## Milestones\n\n| Milestone | Target | Status |\n| --- | --- | --- |\n| | | Not started |\n\n> [!warning] Risks\n> \n\n## Next actions\n\n- [ ] \n" },
  { name: "Decision", description: "Options weighed, the call made and when to revisit it.", content: "# Decision: ${Decision}\n\n## Context\n\n{{cursor}}\n\n## Options\n\n| Option | For | Against |\n| --- | --- | --- |\n| | | |\n| | | |\n\n> [!success] We decided\n> \n\n## Why\n\n## Revisit on\n\n- [ ] \n" },
  { name: "Idea", description: "The problem, how it could work and a first small step.", content: "# ${Idea}\n\n> [!question] What problem does it solve?\n> {{cursor}}\n\n## How it could work\n\n## Who it is for\n\n## What would make it fail\n\n## First small step\n\n- [ ] \n" },
  { name: "Book notes", description: "The big idea, key points, quotes and what you will use.", content: "# ${Book}\n\nBy ${Author}, started {date}\n\n> [!abstract] The big idea\n> {{cursor}}\n\n## Key points\n\n1. \n\n## Quotes\n\n> [!quote]\n> \n\n## How I will use it\n\n- [ ] \n\n## Rating\n\nOut of 5: \n" },
  { name: "Class notes", description: "Questions beside notes, then a summary in your own words.", content: "# ${Subject}, {date}\n\n## Key questions\n\n- {{cursor}}\n\n## Notes\n\n## Summary\n\n> [!abstract] In my own words\n> \n\n## To review\n\n- [ ] \n" },
  { name: "Trip", description: "Bookings, a day by day plan, packing and budget.", content: "# Trip to ${Place}\n\n## Bookings\n\n| What | Details | Booked |\n| --- | --- | --- |\n| Travel | | No |\n| Stay | | No |\n\n## Day by day\n\n### Day 1\n\n- {{cursor}}\n\n## Packing\n\n- [ ] Passport and tickets\n- [ ] Chargers\n- [ ] \n\n## Budget\n\n| Item | Cost |\n| --- | --- |\n| | |\n" },
  { name: "Recipe", description: "Serves, times, a ticked shopping list and the method.", content: "# ${Dish}\n\n> [!info] At a glance\n> Serves: \n> Prep: \n> Cook: \n\n## Ingredients\n\n- [ ] {{cursor}}\n\n## Method\n\n1. \n\n## Notes for next time\n\n- \n" },
  { name: "Contact", description: "Details at a glance, what matters to them and follow ups.", content: "# ${Name}\n\n| Detail | |\n| --- | --- |\n| Phone | |\n| Email | |\n| Where we met | |\n| Birthday | |\n\n## About them\n\n{{cursor}}\n\n## Follow ups\n\n- [ ] \n" },
];

async function loadTemplates() {
  // Built-ins + the user's own (kept in preferences). Shared with the two
  // other boot readers (A2): at boot this joins the one request in flight, and
  // afterwards it reads the cache every PUT in this file keeps current, which
  // is why `saveTemplateList` (PUT, then this) still shows the new template.
  await loadPreferences().catch(() => prefsCache);
  // Saved filters live in the same payload, so draw them while it's fresh.
  renderSavedSearches();
  //: Saved searches are the search box's sidebar rows (search.js, lazy),
  //: fetched now only when there are some to draw.
  if (prefsCache?.saved_finds?.length) ensureModule("search");
  //: The Capture box's picker reads `templateCatalogue()` when it opens
  //: (`openNoteTemplateDialog`), so there is nothing to pre-build here: a
  //: template saved in Settings is in the next opening without a redraw.
}
