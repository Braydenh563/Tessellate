// === EDITOR LAYER ===========================================================
// The "/" menu, the block frames it inserts, and the caret-anchored popup both
// it and the document's own [[ autocomplete are drawn with.
//
// Why this is a separate file rather than more of app.js: app.js is ~27k lines
// and ROADMAP Tier 4 makes the case, correctly, that a big-bang split must
// not share a diff with live edits to the same code. New code in a new file
// moves the line the right way without that risk, the same way graph.js and
// whiteboard.js already did. Loaded after app.js (see index.html), so every
// global it leans on, $, apiJson, allEntries, MD_ACTIONS, markDocDirty,
// renderDocPreview, prefsCache, noteLabel, toast, is
// already defined.
//
// Two design decisions worth stating up front, because both were the cheap
// option *and* the correct one:
//
// 1. **One delegated listener, not one per textarea.** Every handler here is
//    bound once on `document` and dispatches on `event.target`. Binding
//    per-element would have meant a third `input` listener on `entry-content`
//    (it already legitimately has two, see ALLOWED_DOUBLES in
//    tests/test_frontend_handlers.py) and a fresh entry in that allow-list for
//    every surface added later. Delegation is how "one behaviour across many
//    inputs" is supposed to be written, and it means a new editor surface is
//    one line in EDITOR_SURFACES rather than a wiring change.
//
// 2. **Callouts are `> [!kind] Title`, not a custom fence.** That syntax
//    degrades to an ordinary blockquote in any other markdown reader, 
//    GitHub, Obsidian and Typora all already understand it. A custom fence
//    would render as literal junk the moment a note left this app, and
//    "your notes stay portable" is the whole premise of a local-first
//    notebook that stores plain markdown.

//: tests/test_md_blocks.py runs these lines.
// EDITOR-RANK-BEGIN
//: Rank rows for a query, best first, stable within a tier: a label equal
//: to it ("table" finds Table before Table of contents), a label that
//: starts with it, a word in the label that does, a keyword that does, the
//: label containing it, a keyword containing it, and last the letters in
//: order anywhere in the label ("twc" finds Two columns; three letters at most). No query keeps the
//: table's own order, which is the grouped menu.
function editorFuzzyRank(rows, query) {
  const needle = String(query || "").toLowerCase().trim();
  if (!needle) return rows.slice();
  const scored = [];
  rows.forEach((row, index) => {
    const label = String(row.label || "").toLowerCase();
    const keywords = (row.keywords || []).map((k) => String(k).toLowerCase());
    let score = -1;
    if (label === needle) score = 0;
    //: From three letters the closer label leads among prefixes: "/tab" took Table of contents, first in
    //: menu order, over Table (L-documents-196, audit b2). Shorter keeps the menu order.
    else if (label.startsWith(needle)) score = 0.5 + (needle.length >= 3 ? Math.min(label.length, 400) / 1000 : 0);
    else if (label.split(/[\s-]+/).some((word) => word.startsWith(needle)) || ` ${label}`.includes(` ${needle}`)) score = 1;
    else if (keywords.some((k) => k.startsWith(needle))) score = 2;
    else if (label.includes(needle)) score = 3;
    else if (keywords.some((k) => k.includes(needle))) score = 4;
    //: Letters in order is for a short abbreviation ("tbc"). From four letters
    //: a word that matched nothing else is a word, not an abbreviation: "/file"
    //: ranked the Failure callout first and Enter inserted it (DX7, audit 1102).
    else if (needle.length > 1 && needle.length < 4 && editorFuzzyMatch(label, needle)) score = 5;
    if (score >= 0) scored.push({ row, score, index });
  });
  scored.sort((a, b) => a.score - b.score || a.index - b.index);
  return scored.map((s) => s.row);
}
// EDITOR-RANK-END

//: The built-in note templates, out of capture-ask.js (the boot total): the "/" menu here and note-templates.js, whose
//: bundle has this file first, are all that read them.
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

// Which textareas get the "/" menu, and what each one is allowed to do. The
// value is the context: an AI command that acts on a document has nowhere to
// run inside the capture box, so commands declare which contexts they suit
// and the menu filters rather than offering something that would no-op.
// ---------------------------------------------------------------------------
// Inserting text into an arbitrary textarea
//
// app.js's applyMarkdown() does exactly this job already, but it is hard-wired
// to $("doc-content"), it reads the box, and it calls markDocDirty() and
// renderDocPreview() unconditionally. Rather than duplicate its action table
// (MD_ACTIONS is reused verbatim below), this is the same four insertion
// shapes parameterised by which box to act on, plus a host-notification step
// that does the right thing for whichever surface it landed in.
// ---------------------------------------------------------------------------

//: Rank rows for a query, best first, stable within a tier: a label equal
//: to it ("table" finds Table before Table of contents), a label that
//: starts with it, a word in the label that does, a keyword that does, the
//: label containing it, a keyword containing it, and last the letters in
//: order anywhere in the label ("twc" finds Two columns; three letters at most). No query keeps the
//: table's own order, which is the grouped menu.
function editorFuzzyRank(rows, query) {
  const needle = String(query || "").toLowerCase().trim();
  if (!needle) return rows.slice();
  const scored = [];
  rows.forEach((row, index) => {
    const label = String(row.label || "").toLowerCase();
    const keywords = (row.keywords || []).map((k) => String(k).toLowerCase());
    let score = -1;
    if (label === needle) score = 0;
    //: From three letters the closer label leads among prefixes: "/tab" took Table of contents, first in
    //: menu order, over Table (L-documents-196, audit b2). Shorter keeps the menu order.
    else if (label.startsWith(needle)) score = 0.5 + (needle.length >= 3 ? Math.min(label.length, 400) / 1000 : 0);
    else if (label.split(/[\s-]+/).some((word) => word.startsWith(needle)) || ` ${label}`.includes(` ${needle}`)) score = 1;
    else if (keywords.some((k) => k.startsWith(needle))) score = 2;
    else if (label.includes(needle)) score = 3;
    else if (keywords.some((k) => k.includes(needle))) score = 4;
    //: Letters in order is for a short abbreviation ("tbc"). From four letters
    //: a word that matched nothing else is a word, not an abbreviation: "/file"
    //: ranked the Failure callout first and Enter inserted it (DX7, audit 1102).
    else if (needle.length > 1 && needle.length < 4 && editorFuzzyMatch(label, needle)) score = 5;
    if (score >= 0) scored.push({ row, score, index });
  });
  scored.sort((a, b) => a.score - b.score || a.index - b.index);
  return scored.map((s) => s.row);
}

// Tell the surrounding app that a textarea's value changed under it.
//
// This is the step that is easy to forget and silent when missed: the capture
// box's character count and localStorage draft both hang off its `input`
// event, and the document's autosave hangs off markDocDirty(). Writing
// `.value` from script fires neither, so a note inserted through this menu
// would look right, count wrong, and never be saved as a draft.
function editorNotifyHost(textarea) {
  if (textarea.isDocument) {
    markDocDirty();
    renderDocPreview();
    return;
  }
  textarea.dispatchEvent(new Event("input", { bubbles: true }));
  //: The capture box grows with its content; a scripted write has to ask.
  //: **`.el`, not the surface.** `autoGrow` is app.js's and works on a real
  //: element: it writes `style.height`, and a surface has no `style`. Passing
  //: the surface threw `Cannot set properties of undefined (setting
  //: 'height')` out of every "/" command in the note composer, which still
  //: *inserted* the text, so the menu looked like it worked and the box
  //: silently stopped growing. Found by driving the capture box
  //: (`scratchpad/ui-sweeps/cm-notes.js`), not by reading: the surface wears
  //: enough of a textarea's names that the call site reads as correct.
  if (textarea.classList.contains("autogrow")) {
    autoGrow(textarea.el);
  }
}

//: The slash menu's Web link (INBOX L-mindmap-7, the owner 2026-11-12: inline
//: syntax). Inside a sentence it is `[text](url)`; on a line of its own that
//: form is a Link card (CHAT_PLAN decision 12), so there it writes the
//: CommonMark angle destination `[text](<url>)`, which the card rule skips.
function editorWebLink(t) {
  const { selectionStart: s, selectionEnd: e, value } = t;
  const label = value.slice(s, e) || "link text";
  const lineStart = value.lastIndexOf("\n", s - 1) + 1;
  const nl = value.indexOf("\n", e);
  const lineEnd = nl === -1 ? value.length : nl;
  const alone = !(value.slice(lineStart, s) + value.slice(e, lineEnd)).trim();
  const open = alone ? "(<" : "(";
  const close = alone ? ">)" : ")";
  const scheme = "https://";
  editorSplice(t, s, e, `[${label}]${open}${scheme}${close}`, { from: label.length + 2 + open.length, to: label.length + 10 + open.length });
}

// Replace [start, end) with `text`, then place the caret. `select` picks which
// slice of the inserted text ends up selected, so a placeholder can be typed
// straight over: the behaviour wrapDocSelection() already establishes for the
// formatting toolbar, kept identical here so the two feel like one editor.
//: `writing` holds the trigger check: CodeMirror raises `input` before the caret moves, and Enter wrote a link twice.
function editorSplice(textarea, start, end, text, select) {
  //: CodeMirror gets a transaction, not a whole-document rewrite, so its own undo history stays granular.
  editorSplice.writing = true;
  try {
    if (textarea.kind === "codemirror") textarea.replaceRange(start, end, text);
    else textarea.value = textarea.value.slice(0, start) + text + textarea.value.slice(end);
    const caret = start + (select ? select.from : text.length);
    textarea.setSelectionRange(caret, select ? start + select.to : caret);
  } finally {
    editorSplice.writing = false;
  }
  textarea.focus();
  editorNotifyHost(textarea);
}

//: **An emoji or an icon at the caret** (MINDMAP_PLAN.md decision 46),
//: from the one picker: an emoji as itself, an icon as `:ph-name:`, which
//: the reading view draws. The caret's place is kept while the picker is
//: open, since focus is in its search field by then.
//: `mode` is the tab it opens on: the Emoji, Icons and Symbols doors (the "/"
//: menu, the Insert menus, the palette, the chords) are one picker, three tabs
//: (INBOX 1544). A symbol is inserted as the character. With no box to write
//: into (the palette over nothing) a pick is copied instead of lost.
function editorPickGlyph(box, anchor = null, mode = "emoji", modes = ["emoji", "icon", "symbol"]) {
  //: The palette hands over the element that had the focus (a CodeMirror's content); the surface behind it is what takes a splice.
  const textarea = editorSurfaceFor(box) || box;
  const start = textarea?.selectionStart;
  const end = textarea?.selectionEnd;
  pickIconOrEmoji({
    anchor: anchor || (!textarea || textarea.kind === "codemirror" ? null : textarea),
    title: modes.includes("icon") ? "Insert an emoji, icon or symbol" : "Insert an emoji or symbol",
    modes,
    mode,
    onPick: (choice) => {
      const text = choice.kind === "icon" ? `:ph-${choice.value}:` : choice.value;
      if (textarea) editorSplice(textarea, start, end, text, { from: text.length, to: text.length });
      else navigator.clipboard?.writeText(text).then(() => toast(`Copied ${choice.name}.`, "info"), () => {});
    },
  });
}

// Apply one MD_ACTIONS-shaped action to any textarea.
//
// The shapes (wrap / line / block / insert) are app.js's, deliberately: the
// formatting toolbar and this menu must not drift into two dialects of the
// same markdown. Anything the toolbar can insert, "/" can insert identically.
function editorApplyAction(textarea, action) {
  const { selectionStart: start, selectionEnd: end, value } = textarea;
  const selected = value.slice(start, end);

  if (action.wrap) {
    const body = selected || action.placeholder || "";
    const text = action.wrap + body + action.wrap;
    editorSplice(textarea, start, end, text, {
      from: action.wrap.length,
      to: action.wrap.length + body.length,
    });
    return;
  }
  if (action.line) {
    // Prefix the selected lines, or the current one when nothing is selected.
    const lineStart = value.lastIndexOf("\n", start - 1) + 1;
    const tail = value.slice(end).indexOf("\n");
    const lineEnd = tail === -1 ? value.length : end + tail;
    const target = value.slice(lineStart, Math.max(lineEnd, end));
    const prefixed = target
      .split("\n")
      .map((line) => (line.startsWith(action.line) ? line : action.line + line))
      .join("\n");
    //: An empty line has nothing to select: the caret goes after the
    //: marker, so the to-do slash item then typing writes the item (measured on a board
    //: text box, 2026-10-10: the selected "- [ ] " was typed over).
    editorSplice(textarea, lineStart, Math.max(lineEnd, end), prefixed, {
      from: target.trim() ? 0 : prefixed.length,
      to: prefixed.length,
    });
    return;
  }
  if (action.block) {
    const body = selected || action.placeholder || "";
    const text = action.block + body + (action.suffix || "");
    editorSplice(textarea, start, end, text, {
      from: action.block.length,
      to: action.block.length + body.length,
    });
    return;
  }
  if (action.insert) {
    editorSplice(textarea, start, end, action.insert);
  }
}

//: **The shapes `editorApplyAction` does not implement.**
//:
//: MD_ACTIONS is bigger than the four shapes above: `custom` (image, footnote,
//: link, indent, undo…) and `pre`/`post` (the HTML-ish sup/sub/underline/
//: comment) are both handled by `applyMarkdown` in documents.js and by nothing
//: here. A "/" command wired straight to one of those through
//: `editorApplyAction` matches no branch and returns silently, this repo's
//: "a policy silently refusing the work" shape, and it would have shipped as
//: three menu rows that do nothing.
//:
//: `applyMarkdown` takes a box id and every editor surface has one, so this
//: is a call rather than a second implementation for the two to drift apart.
function editorApplyNamed(textarea, kind) {
  if (typeof applyMarkdown === "function" && textarea.id) {
    applyMarkdown(kind, textarea.id);
    return;
  }
  editorApplyAction(textarea, (typeof MD_ACTIONS === "object" && MD_ACTIONS[kind]) || {});
}

//: **Put one block on a line of its own.**
//:
//: A board object is a block construct: `renderNoteText` and `renderMarkdown`
//: both only recognise `![[...]]` when the line holds nothing else, so an
//: object inserted mid-sentence renders as literal brackets, which is the
//: silent-refusal shape this repo keeps meeting. The leading newlines are
//: counted rather than always added, so inserting into an empty box does not
//: start the note with two blank lines.
function editorInsertBlock(textarea, markdown) {
  const start = textarea.selectionStart;
  const before = String(textarea.value || "").slice(0, start);
  const lead = !before.length || before.endsWith("\n\n") ? "" : before.endsWith("\n") ? "\n" : "\n\n";
  editorSplice(textarea, start, textarea.selectionEnd, `${lead}${markdown}\n\n`, null);
}

//: The "/" menu's rows that point at a thing (a bookmark, a board, a file, a meeting, a goal, a reminder, a recording):
//: the app's one-thing picker on that kind, then its link where the "/" was typed (pick-things.js).
editorInsertBlock.link = (textarea, options) => ensureModule("libraryPick").then((ok) => ok && pickLibraryItemDialog.linkTo(textarea, options));
const editorInsertThing = (textarea, kind) => ensureModule("libraryPick").then((ok) => ok && pickLibraryItemDialog.insert(textarea, kind));

// ---------------------------------------------------------------------------
// The command table
// ---------------------------------------------------------------------------

// `contexts` omitted means "everywhere". `keywords` exists so that typing
// "warn", "box" or "frame" finds the warning callout, the user asked for
// "specialised boxes and frames", which is nobody's idea of the word
// "callout", and a menu you can only search by its internal vocabulary is a
// menu you have to already know.
//: **One row a command** (O6; `ai/slash.py`'s registry, `GET /chat/commands`),
//: so this menu, `/help` and the route cannot drift (tests/test_slash.py).
//: The list is fetched once, on the first "/"; until it arrives, or offline,
//: one row sends `/help`. A command that takes words fills the box with its
//: name and waits for them; one that takes none runs.
const chatSlash = { list: null };
function chatSlashRows(afterPress, boxId = "chat-input", send = sendChatMessage) {
  if (chatSlash.list === null) {
    chatSlash.list = [];
    apiJson("/chat/commands").then((r) => { chatSlash.list = r.commands || []; if (editorMenuState.trigger) editorRefreshMenu(); }).catch(() => { chatSlash.list = null; });
  }
  if (!chatSlash.list.length) {
    return [{ id: "chat-commands", group: "Commands", icon: "ph:terminal", label: "Commands", hint: "exact answers, no AI", keywords: ["command", "slash", "help"], run: afterPress(() => send("/help")) }];
  }
  const fill = (name) => {
    const box = $(boxId);
    box.value = `/${name} `;
    box.focus(); ensureModule("slashArgs").then(() => ensureModule.slashArgs(boxId, name));
  };
  return chatSlash.list.map((c) => ({
    id: `chat-cmd-${c.name}`, group: "Commands", icon: "ph:terminal", label: c.usage, hint: c.summary.replace(/\.$/, ""), keywords: [c.name, "command", "slash"],
    run: afterPress(() => (/[[<]/.test(c.usage) ? fill(c.name) : send(`/${c.name}`))),
  }));
}

//: **What "/" offers in the chat box.** Not the note commands: a callout box
//: or a template pasted into a question is nobody's intent, and the document
//: AI actions have nowhere to run here. Each of these presses a control the
//: dock already has, so the menu is a second door to the same rooms and can
//: never drift from what the buttons do. The slash token is removed by
//: `editorRunItem` before `run` is called, so the question is left clean.
function chatCommands() {
  //: Run `fn` once the press that chose the row is over (see `pick`).
  const afterPress = (fn) => () => {
    if (!editorMenuState.pressing) return fn();
    document.addEventListener("mouseup", () => setTimeout(fn), { once: true, capture: true });
  };
  const press = (id) => afterPress(() => document.getElementById(id)?.click());
  //: **On the next frame, not in this one** (the owner, 2026-09-21: pressing
  //: "A document" in the slash menu showed the picker "for a split second but
  //: then disappears"). Both halves run inside the handler for the click that
  //: chose the menu row, so the picker opened, installed its own
  //: close-on-click-outside listener, and then that very click carried on
  //: bubbling to the document and closed it again. Anything that opens a
  //: surface from inside a click has to let the click finish first.
  //:
  //: **And after the button comes up, when a pointer chose it** (the owner,
  //: 2026-10-10: "I tried to press a note on the slash menu in the chat tab
  //: and the panel flickered then nothing happened"). The row runs on
  //: `mousedown`; a press held longer than a frame (measured: 250 ms) let the
  //: picker open before the `mouseup`, and that press's own `click`, on the
  //: page once the menu had gone, was the picker's click-away. A fast click
  //: passed, which is why the frame alone looked like the fix. The Skills
  //: and Web rows open popovers with the same click-away, so `press` waits
  //: too.
  const pick = (source) => afterPress(() => {
    requestAnimationFrame(() => {
      openNotePicker();
      //: And the source tab a frame after that: the picker renders its own
      //: markup when it opens, so the button is not there to press yet.
      requestAnimationFrame(() => {
        document
          .querySelector(`#note-picker-sources [data-picker-source="${source}"]`)
          ?.click();
      });
    });
  });
  const mode = (name) => () =>
    document.querySelector(`#chat-mode-seg button[data-chat-mode="${name}"]`)?.click();
  return [
    { id: "chat-attach-note", primary: true, group: "Attach", icon: "ph:note", label: "A note", hint: "as context", keywords: ["attach", "note", "reference", "context"], run: pick("notes") },
    { id: "chat-attach-document", primary: true, group: "Attach", icon: "ph:file-text", label: "A document", hint: "from Documents", keywords: ["attach", "document", "doc"], run: pick("documents") },
    { id: "chat-attach-file", primary: true, group: "Attach", icon: "ph:paperclip", label: "A file", hint: "from the Library", keywords: ["attach", "file", "pdf", "spreadsheet"], run: pick("files") },
    { id: "chat-attach-image", group: "Attach", icon: "ph:image", label: "An image", hint: "from the Library", keywords: ["attach", "image", "picture", "photo", "sketch"], run: pick("images") },
    { id: "chat-person", group: "Attach", icon: "ph:address-book", label: "A person", hint: "ask about their notes", keywords: ["contact", "person", "people", "mention", "@"], run: (t) => { editorSplice(t, t.selectionStart, t.selectionEnd, "@"); editorOpenMenu(t, "@"); } },
    { id: "chat-upload", primary: true, group: "Attach", icon: "ph:upload-simple", label: "Upload something new", hint: "any file", keywords: ["upload", "new", "file", "attach"], run: press("attach-image") },
    { id: "chat-web", primary: true, group: "This message", icon: "ph:globe", label: "Web search", hint: "toggle", keywords: ["web", "search", "online", "internet"], run: afterPress(() => toggleWebSearch()) },
    { id: "chat-plan", primary: true, group: "This message", icon: "ph:compass", label: "Plan first", hint: "toggle", keywords: ["plan", "steps", "think"], run: press("chat-plan") },
    { id: "chat-skills", primary: true, group: "This message", icon: "ph:lightning", label: "Skills", hint: "run a saved skill", keywords: ["skill", "skills", "run", "workflow"], run: press("chat-skills-btn") },
    { id: "chat-equation", group: "This message", icon: "ph:function", label: "Equation", hint: "build a formula, Alt+=", keywords: ["equation", "math", "maths", "formula", "symbol"], run: afterPress(() => openMathEditor({ target: document.getElementById("chat-input") })) },
    //: Emoji and symbols from the one picker (L-ui-modernisation-1382); no Icons tab, since a message shows `:ph-name:` as typed.
    { id: "chat-emoji", group: "This message", icon: "ph:smiley", label: "Emoji", hint: "Ctrl+;", keywords: ["emoji", "emoticon", "smiley", "face", "kaomoji"], run: afterPress(() => editorPickGlyph(document.getElementById("chat-input"), document.getElementById("chat-emoji"), "emoji", ["emoji", "symbol"])) },
    { id: "chat-symbol", group: "This message", icon: "ph:pi", label: "Symbol", hint: "Ctrl+'", keywords: ["symbol", "arrow", "currency", "degree", "accent"], run: afterPress(() => editorPickGlyph(document.getElementById("chat-input"), document.getElementById("chat-emoji"), "symbol", ["emoji", "symbol"])) },
    ...POPUP_TOOLS.map((tool) => ({ id: `chat-tool-${tool.id}`, group: "This message", icon: tool.icon, label: tool.name, hint: "opens a panel", keywords: tool.keywords.split(" "), run: afterPress(() => tool.open(tool.id === "diagram" ? document.getElementById("chat-input") : undefined)) })),
    ...chatSlashRows(afterPress),
    { id: "chat-mode-agent", group: "Mode", icon: "ph:strategy", label: "Agent mode", hint: "let it act on the notebook", keywords: ["agent", "mode", "tools", "act"], run: mode("agent") },
    { id: "chat-mode-chat", group: "Mode", icon: "ph:sparkle", label: "Ask mode", hint: "answer only", keywords: ["ask", "chat", "mode", "answer"], run: mode("chat") },
  ];
}

//: **What "/" offers in the Agent popup** (INBOX 1309): the commands only,
//: run through the popup's own turn (`cmdPaletteAsk`, which streams through
//: the same `/chat/stream` that answers a typed command).
function agentCommands() {
  const afterPress = (fn) => () => {
    if (!editorMenuState.pressing) return fn();
    document.addEventListener("mouseup", () => setTimeout(fn), { once: true, capture: true });
  };
  return chatSlashRows(afterPress, "command-palette-input", (text) => cmdPaletteAsk(text));
}

//: **What "/" offers in a skill's steps box** (DOCUMENTS_PLAN Phase 8c: "the
//: skill editor's steps box gets the `/` menu only"). Not the note commands,
//: for the reason `chatCommands` gives about the chat box and more sharply
//: here: this box's own contract, printed on its label, is "one step per
//: line, in order", so a callout, a table or a two-column fence pasted into
//: it is not a step and nothing downstream renders it. `skills.normalise`
//: reads these lines as instructions, not as markdown.
//:
//: What a steps box actually wants is the two vocabularies the rest of the
//: editor beside it already holds, and cannot be typed correctly from memory:
//: the placeholders the "Ask me for" box declares, whose braces are easy to
//: get wrong, and the exact spelling of the tools this skill is allowed to
//: use, which come from the server's catalogue and drift if guessed. Both are
//: read off the form rather than listed here, the same way chat's commands
//: press controls that already exist, so neither can go stale.
function skillCommands() {
  const insert = (text) => (surface) => {
    const start = surface.selectionStart;
    editorSplice(surface, start, surface.selectionEnd, text);
  };
  const commands = [];
  const row = (id, group, icon, label, hint, keywords, text = label) =>
    ({ id, primary: true, group, icon, label, hint, keywords, run: insert(text) });
  //: `name` or `name: question`, one per line, which is what `textToInputs`
  //: in app.js parses. Only the name goes in the braces.
  const inputs = (document.getElementById("skill-inputs")?.value || "")
    .split("\n")
    .map((line) => line.split(":")[0].trim())
    .filter(Boolean);
  //: The same rule as the board row above: an icon, not a typed glyph.
  for (const name of inputs) commands.push(row(`skill-input-${name}`, "Answers you will be asked for", "ph:chat-teardrop-text", `{{${name}}}`, "the answer goes here", ["input", "placeholder", "ask", "variable", name]));
  //: The checked tools, not the whole catalogue: a step naming a tool this
  //: skill is not allowed to use is a step that cannot run.
  const tools = [...document.querySelectorAll("#skill-tool-list input:checked")].map((box) => box.value);
  for (const tool of tools) commands.push(row(`skill-tool-${tool}`, "Tools this skill may use", "ph:wrench", tool, "name it in a step", ["tool", "use", tool]));
  //: An empty menu with no explanation reads as a broken menu. This row says
  //: where the two lists come from, and pressing it does nothing rather than
  //: writing a word nobody asked for.
  if (!commands.length) {
    commands.push({ ...row("skill-nothing-yet", "Nothing to offer yet", "ph:info", "Add an input or tick a tool", "then they appear here", ["input", "tool", "help", "empty"]), run: () => {} });
  }
  return commands;
}

//: **The block catalogue** (INBOX 421 b, the owner: the "/" blocks were
//: "confusing to use, and limited in what they can do and how to use them.
//: they need ot be impressive and an actual proper thing").
//:
//: Read against five tools that do this well. Notion's "/" menu is grouped
//: (Basic blocks, Media, Embeds, Advanced), every row a tile, a name and one
//: line of what it does, with a preview of the block beside the list. Craft
//: and Heptabase lean on the same tile-and-line row. Coda puts "Suggested"
//: (what you used last) first and lets Tab jump between sections. Obsidian's
//: command search is fuzzy (letters in order, anywhere) and shows the key
//: that does the same thing. This table is those five ideas, in this app's
//: own components: groups in a fixed order, a tile, a name, a line and the
//: markdown it writes; "Recent" first; fuzzy search (`editorFuzzyRank`);
//: Tab to the next group; a preview drawn by the renderer that will draw the
//: block (`renderMarkdown`), so the preview cannot disagree with the page.
//:
//: **One table for notes and documents.** A row is left out of the capture
//: box only when what it writes needs a document to mean anything (the
//: properties block, a block reference, an anchored comment, the document
//: AI); every block that renders in a note is offered in a note.
const EDITOR_GROUP_ORDER = [
  "Recent", "Basic", "Structure", "Callouts", "Media", "Embeds", "Advanced", "Edit", "AI", "Templates",
];

//: How many recent blocks lead the menu, and how many are remembered.
const EDITOR_RECENT_SHOWN = 4;
const EDITOR_RECENT_KEPT = 8;
const EDITOR_RECENT_KEY = "editorRecentBlocks";

//: Per viewer, in this browser only: a convenience, never a record, so it
//: is read and written behind try/catch and an empty answer is fine.
function editorRecentIds() {
  try {
    const ids = prefs.json(EDITOR_RECENT_KEY, []);
    return Array.isArray(ids) ? ids.filter((id) => typeof id === "string") : [];
  } catch {
    return [];
  }
}

function editorRememberBlock(id) {
  if (!id) return;
  try {
    const ids = [id, ...editorRecentIds().filter((other) => other !== id)].slice(0, EDITOR_RECENT_KEPT);
    prefs.set(EDITOR_RECENT_KEY, JSON.stringify(ids));
  } catch {
    // Storage blocked: the menu simply has no Recent group.
  }
}

//: **Put a block on lines of its own and select what to type over.**
//: `before` and `after` wrap the placeholder (or the selection, when there is
//: one); blank lines are added only where they are missing, so a block
//: inserted into an empty box does not start it with two empty lines and one
//: inserted between paragraphs does not glue itself to either. A block with
//: nothing to type (a rule, `[TOC]`) leaves the caret on the line after it.
//: `caretInside`: no placeholder text, the caret where it would have started
//: (a callout's body line, which the Live view hints at instead, INBOX 486).
function editorBlock(textarea, before, placeholder = "", after = "", { caretInside = false } = {}) {
  const start = textarea.selectionStart;
  const end = textarea.selectionEnd;
  const value = String(textarea.value || "");
  const body = value.slice(start, end) || placeholder;
  const prior = value.slice(0, start);
  const next = value.slice(end);
  const lead = !prior.length || prior.endsWith("\n\n") ? "" : prior.endsWith("\n") ? "\n" : "\n\n";
  const trail = next.startsWith("\n\n") ? "" : next.startsWith("\n") ? "\n" : "\n\n";
  const text = lead + before + body + after + trail;
  const from = lead.length + before.length;
  if (!body && !after && !caretInside) {
    editorSplice(textarea, start, end, text, { from: text.length, to: text.length });
    return;
  }
  editorSplice(textarea, start, end, text, { from, to: from + body.length });
}

//: The languages the code block's second step offers, in the order people
//: reach for them; the fence word is what GitHub, Obsidian and the Live
//: view's highlighter all key off. Typing after the fence filters them.
const EDITOR_CODE_LANGS = [
  ["Plain text", "text"], ["JavaScript", "js"], ["TypeScript", "ts"], ["Python", "python"],
  ["HTML", "html"], ["CSS", "css"], ["JSON", "json"], ["Shell", "bash"], ["SQL", "sql"],
  ["Markdown", "markdown"], ["YAML", "yaml"], ["Rust", "rust"], ["Go", "go"], ["Java", "java"],
  ["C", "c"], ["C++", "cpp"], ["C#", "csharp"], ["PHP", "php"], ["Ruby", "ruby"],
  ["Swift", "swift"], ["Kotlin", "kotlin"], ["Mermaid diagram", "mermaid"],
];

function editorCodeLanguageRows() {
  return EDITOR_CODE_LANGS.map(([name, fence]) => ({
    id: `code-${fence}`,
    group: "Language",
    icon: "ph:code",
    label: name,
    keys: fence,
    keywords: [fence],
    fence,
  }));
}

//: **Edits with no model** (CHAT_PLAN B26): tighten or summarise the selection, or
//: continue the list the caret ends. The route (`POST /read/edit`) only takes from
//: the text it is given. A textarea takes the result as typed text, so the browser's
//: own Undo puts the original back in one step; CodeMirror gets a transaction.
async function editorNoModelEdit(textarea, op) {
  const from = textarea.selectionStart;
  const to = textarea.selectionEnd;
  const value = String(textarea.value || "");
  const source = op === "continue" ? value.slice(Math.max(0, from - 2000), from) : value.slice(from, to);
  if (!source.trim()) return toast(op === "continue" ? "Put the cursor at the end of a list first." : "Select some text first.", "info");
  const got = await apiJson("/read/edit", { method: "POST", body: JSON.stringify({ op, text: source }) }).catch((e) => toast(e.message, true));
  if (!got) return;
  const nothing = { tighten: "Nothing to tighten in that.", summarise: "There is no sentence there to summarise.", continue: "The cursor is not at the end of a list." }[op];
  if (got.same) return toast(nothing, "info");
  const text = op === "continue" ? `\n${got.text}` : got.text;
  const [label, said] = { tighten: ["Tighten", "Tightened the selection."], summarise: ["Summarise", "Summarised the selection."], continue: ["Continue the list", "Added the next line."] }[op];
  editorPutUndoable(textarea, from, op === "continue" ? from : to, text, label, said);
}

//: **A change the app makes to a box, taken back in one step** (this, and Improve writing's "Use the suggestion"):
//: Ctrl+Z in the box, or the toast's Undo from anywhere, which leaves words typed since alone.
function editorPutUndoable(textarea, from, end, text, label, said) {
  const old = String(textarea.value).slice(from, end);
  const put = (was, now) => {
    if (String(textarea.value).slice(from, from + was.length) !== was) return toast("The text changed since, so nothing was undone.", "info");
    editorSplice(textarea, from, from + was.length, now, null);
  };
  if (textarea.kind === "codemirror" || typeof textarea.setRangeText !== "function") {
    editorSplice(textarea, from, end, text, null);
  } else {
    textarea.focus();
    textarea.setSelectionRange(from, end);
    if (!document.execCommand("insertText", false, text)) editorSplice(textarea, from, end, text, null);
  }
  editorNotifyHost(textarea);
  offerUndo(label, said, () => put(text, old), () => put(old, text));
}

function editorBlockRows(context) {
  const inDocument = context === "document";
  const rows = [];
  const add = (row) => rows.push(row);
  const act = (kind) => (t) => editorApplyAction(t, MD_ACTIONS[kind]);

  // --- Basic: the blocks every page is made of. ---------------------------
  add({ id: "h1", group: "Basic", icon: "ph:text-h-one", label: "Heading 1", about: "The title of the page", keys: "#", keywords: ["h1", "title", "heading", "big"], sample: "# A page title", run: act("h1") });
  add({ id: "heading", group: "Basic", icon: "ph:text-h-two", label: "Heading 2", about: "A section, and a place the contents can jump to", keys: "##", keywords: ["h2", "section", "heading", "anchor"], sample: "## A section", run: act("h2") });
  add({ id: "h3", group: "Basic", icon: "ph:text-h-three", label: "Heading 3", about: "A sub-section", keys: "###", keywords: ["h3", "sub", "heading", "small"], sample: "### A sub-section", run: act("h3") });
  add({ id: "bullets", group: "Basic", icon: "ph:list-bullets", label: "Bulleted list", about: "Points in no particular order", keys: "-", keywords: ["list", "bullet", "ul", "points"], sample: "- First point\n- Second point", run: act("ul") });
  add({ id: "numbered", group: "Basic", icon: "ph:list-numbers", label: "Numbered list", about: "Steps, in order", keys: "1.", keywords: ["ordered", "numbered", "list", "ol", "steps"], sample: "1. First step\n2. Second step", run: act("ol") });
  add({ id: "checklist", group: "Basic", icon: "ph:check-square", label: "To-do list", about: "Tick things off as they are done", keys: "- [ ]", keywords: ["task", "todo", "check", "checkbox", "tick", "checklist", "list"], sample: "- [x] Research\n- [ ] Draft\n- [ ] Send", run: act("task") });
  add({ id: "quote", group: "Basic", icon: "ph:quotes", label: "Quote", about: "Somebody else's words, set apart", keys: ">", keywords: ["quote", "blockquote", "cite"], sample: "> Words worth keeping.", run: act("quote") });
  add({ id: "quote-cite", group: "Basic", icon: "ph:quotes", label: "Quote with attribution", about: "The words, and who said them", keys: "> ... -- Name", keywords: ["quote", "cite", "attribution", "author", "pull quote", "source"], sample: "> Stay hungry, stay foolish.\n> -- Stewart Brand", run: (t) => editorBlock(t, "> ", "Words worth keeping", "\n> -- Who said it") });
  //: MINDMAP_PLAN decision 46: the one icon and emoji picker, from "/".
  add({ id: "emoji", group: "Basic", icon: "ph:smiley", label: "Emoji or icon", about: "Pick from every emoji and icon", keys: ":fire:", keywords: ["emoji", "icon", "sticker", "smiley", "glyph"], run: (t) => editorPickGlyph(t) });
  //: The picker's third tab, on its own row (INBOX 1544): a character a keyboard lacks.
  add({ id: "symbol", group: "Basic", icon: "ph:pi", label: "Symbol", about: "Arrows, maths, Greek, currency and writing marks", keys: "Ctrl+'", keywords: ["symbol", "arrow", "greek", "pi", "currency", "euro", "degree", "copyright", "character"], run: (t) => editorPickGlyph(t, null, "symbol") });
  add({ id: "divider", group: "Basic", icon: "ph:minus", label: "Divider", about: "A hairline between two parts", keys: "---", keywords: ["divider", "rule", "hr", "separator", "line"], sample: "Above\n\n---\n\nBelow", run: (t) => editorBlock(t, "---") });
  //: The three small headings after the blocks people reach for: first in line, they kept every list under the fold.
  add({ id: "h4", group: "Basic", icon: "ph:text-h-four", label: "Heading 4", about: "A heading under a sub-section", keys: "####", keywords: ["h4", "heading"], sample: "#### A smaller heading", run: act("h4") });
  add({ id: "h5", group: "Basic", icon: "ph:text-h-five", label: "Heading 5", about: "Smaller again", keys: "#####", keywords: ["h5", "heading"], sample: "##### A smaller heading", run: act("h5") });
  add({ id: "h6", group: "Basic", icon: "ph:text-h-six", label: "Heading 6", about: "The smallest heading", keys: "######", keywords: ["h6", "heading"], sample: "###### The smallest heading", run: act("h6") });

  // --- Structure: what turns a page of text into a document. ---------------
  add({ id: "toggle", group: "Structure", icon: "ph:caret-circle-right", label: "Toggle", about: "A title that folds its contents away", keys: "> [!toggle]-", keywords: ["toggle", "fold", "collapse", "collapsible", "details", "disclosure", "hide", "accordion"], sample: "> [!toggle]+ What is inside\n> Shown on a click, folded otherwise.", run: (t) => editorBlock(t, "> [!toggle]- ", "Title", "\n> What is inside") });
  add({ id: "callout-fold", group: "Structure", icon: "ph:folder-open", label: "Collapsible callout", about: "A coloured box, folded until clicked", keys: "> [!note]-", keywords: ["fold", "collapse", "collapsible", "callout", "section", "hide"], sample: "> [!note]+ A foldable note\n> Click the title to fold it.", run: (t) => editorBlock(t, "> [!note]- ", "Title", "\n> What is inside") });
  add({ id: "columns", group: "Structure", icon: "ph:columns", label: "Two columns", about: "Side by side, stacked on a phone", keys: ":::columns", keywords: ["columns", "column", "two", "side by side", "split", "layout", "grid"], sample: ":::columns\n**Before**\n\nThe old way.\n:::column\n**After**\n\nThe new way.\n:::", run: (t) => editorBlock(t, ":::columns\n", "Left column", "\n:::column\nRight column\n:::") });
  add({ id: "columns-3", group: "Structure", icon: "ph:squares-four", label: "Three columns", about: "Three side by side, stacked on a phone", keys: ":::columns", keywords: ["columns", "three", "3", "layout", "grid", "side by side"], sample: ":::columns\nOne\n:::column\nTwo\n:::column\nThree\n:::", run: (t) => editorBlock(t, ":::columns\n", "First column", "\n:::column\nSecond column\n:::column\nThird column\n:::") });
  add({ id: "toc", group: "Structure", icon: "ph:list-dashes", label: "Table of contents", about: "Every heading, as links, kept up to date", keys: "[TOC]", keywords: ["toc", "contents", "outline", "index", "headings", "navigation"], sample: "[TOC]\n\n## Introduction\n## Method\n### Results", run: (t) => editorBlock(t, "[TOC]") });
  add({ id: "table", group: "Structure", icon: "ph:table", label: "Table", about: "Rows and columns you can sort and export", keys: "| |", keywords: ["table", "grid", "columns", "rows", "spreadsheet"], sample: "| Task | Owner |\n| --- | --- |\n| Draft | Sam |\n| Review | Ana |", run: (t) => editorApplyNamed(t, "table") });
  add({ id: "break-dots", group: "Structure", icon: "ph:asterisk", label: "Section break", about: "Three dots: a pause inside one topic", keys: "***", keywords: ["break", "section", "dots", "asterism", "divider", "pause"], sample: "End of one part.\n\n***\n\nStart of the next.", run: (t) => editorBlock(t, "***") });
  add({ id: "break-strong", group: "Structure", icon: "ph:equals", label: "Strong divider", about: "A heavy rule: one part ends here", keys: "___", keywords: ["divider", "rule", "thick", "strong", "heavy", "end"], sample: "Part one.\n\n___\n\nPart two.", run: (t) => editorBlock(t, "___") });
  if (inDocument) {
    add({ id: "page-break", group: "Structure", icon: "ph:file-dashed", label: "Page break", about: "What follows starts on a new page when printed", keys: "\\newpage", keywords: ["page", "break", "new page", "print", "pdf", "pagebreak"], sample: "End of chapter one.\n\n\\newpage\n\nChapter two.", run: (t) => editorApplyNamed(t, "pagebreak") });
    add({ id: "columns-selection", group: "Structure", icon: "ph:columns-plus-right", label: "Wrap in columns", about: "Wrap the selected lines in two columns, or change a block", keys: ":::columns", keywords: ["columns", "column", "wrap", "selection", "layout", "split", "newspaper"], run: (t) => editorApplyNamed(t, "columnsel") });
    add({ id: "properties", group: "Structure", icon: "ph:tag", label: "Properties", about: "Tags, status and dates at the top of the document", keys: "---", keywords: ["properties", "frontmatter", "metadata", "tags", "yaml", "status", "aliases"], run: (t) => editorApplyNamed(t, "properties") });
  }

  // --- Callouts: one row per kind, the kind's own line as its description. -
  for (const [kind, meta] of Object.entries(CALLOUT_KINDS)) {
    if (kind === "toggle") continue;
    add({
      id: `callout-${kind}`,
      group: "Callouts",
      icon: meta.icon,
      tint: kind,
      //: "Quote" is also the Basic row; the callout's own title stays `meta.label` (L-documents-2124).
      label: kind === "quote" ? "Quote callout" : meta.label,
      about: meta.about,
      keys: `> [!${kind}]`,
      keywords: ["callout", "box", "frame", "admonition", "panel", kind, meta.label, ...(meta.aliases || [])],
      sample: `> [!${kind}] ${meta.label}\n> ${meta.about}.`,
      //: The kind's name as the title, once, and an empty body with the caret
      //: in it (INBOX 486: "Note Note" then a stock question as the body was
      //: the kind twice and a sentence to delete before writing).
      run: (t) => editorBlock(t, `> [!${kind}] ${meta.label}\n> `, "", "", { caretInside: true }),
    });
  }

  // --- Media ----------------------------------------------------------------
  add({ id: "image", group: "Media", icon: "ph:image", label: "Image", about: "From a file or a link; pasting or dropping works too", keys: "![](url)", keywords: ["image", "picture", "photo", "figure", "screenshot"], run: (t) => editorApplyNamed(t, "image") });
  add({ id: "image-library", group: "Media", icon: "ph:images", label: "Picture from the Library", about: "One you already uploaded", keys: "![](url)", keywords: ["image", "picture", "photo", "library", "uploaded"], run: (t) => editorInsertThing(t, "image") });
  add({ id: "sketch", group: "Media", icon: thingIcon("sketch"), label: "Sketch", about: "Draw one here; it is kept as a picture", keys: "![](url)", keywords: ["sketch", "draw", "drawing", "doodle", "ink", "pen", "picture"], run: (t) => editorInsertThing(t, "sketch") });
  if (inDocument) add({ id: "image-caption", group: "Media", icon: "ph:image-square", label: "Image with caption", about: "Centred, with a line under it", keys: "![Caption|center](url)", keywords: ["image", "caption", "figure", "photo", "centre", "center"], run: (t) => editorBlock(t, "![A caption|center](", "https://", ")") });
  if (inDocument) add({ id: "video", group: "Media", icon: "ph:video-camera", label: "Video", about: "Pick a video file; it plays in Read view", keys: "[name](video.mp4)", keywords: ["video", "movie", "clip", "mp4", "webm", "film", "recording"], run: (t) => editorApplyNamed(t, "video") });
  add({ id: "codeblock", group: "Media", icon: "ph:code", label: "Code block", about: "Pick a language next; highlighted and copyable", keys: "```", keywords: ["code", "fence", "snippet", "program", "language", "syntax"], sample: "```js\nconst answer = 42;\n```", run: (t) => { t.codeBlockStart = { text: t.value, from: t.selectionStart, to: t.selectionEnd }; editorBlock(t, "```", "", "\n\n```", { caretInside: true }); editorOpenMenu(t, "```"); } });
  if (inDocument) {
    //: DOCUMENTS_PLAN 16: a plot with sliders, drawn by documents-graph.js (lazy) in Read and in Live.
    add({ id: "base", group: "Media", icon: "ph:table", label: "Notes table", about: "A table of the notes that have a property", keys: "```base", keywords: ["base", "database", "table", "notes", "properties", "query"], sample: "type: Book\ncolumns: author, rating", run: (t) => editorInsertThing(t, "type") });
    add({ id: "query", group: "Media", icon: "ph:list-magnifying-glass", label: "Saved search", about: "A saved search, live", keys: "```query", keywords: ["saved search"], sample: "saved: Reading list", run: (t) => editorInsertThing(t, "view") });
    //: L-documents-49: the graph of this document's labelled sections (^name) and the [[#^name|why]] links between them.
    add({ id: "sections", group: "Media", icon: "ph:graph", label: "Section graph", about: "This document's labelled sections and their links", keys: "```sections", keywords: ["sections", "local graph", "linked ideas", "labels"], run: (t) => editorBlock(t, "```sections\ntitle: Linked ideas\n```", "", "") });
    add({ id: "graph", group: "Media", icon: "ph:chart-line", label: "Graph", about: "Plot y = f(x) with sliders you can move", keys: "```graph", keywords: ["graph", "plot", "function", "curve", "desmos", "slider", "equation", "chart", "axes"], sample: "y = sin(a x)\na = 1 [0, 5]", run: (t) => editorBlock(t, "```graph\ny = sin(a x)\na = 1 [0, 5]\n```", "", "") });
  }
  add({ id: "chart", group: "Media", icon: "ph:chart-bar", label: "Chart", about: "Paste values, get a bar, line, area, pie, scatter, histogram or table chart", keys: "```chart", keywords: ["chart", "graph", "plot"], run: (t) => ensureModule("chartMaker").then((ok) => ok && drawAskChart.maker.open({ onInsert: (block) => editorBlock(t, block, "", "") })) });
  add({ id: "math", group: "Media", icon: "ph:function", label: "Maths block", about: "A formula on its own line, typeset", keys: "$$ ... $$", keywords: ["math", "maths", "formula", "equation", "latex", "tex", "block"], sample: "$$ e^{i\\pi} + 1 = 0 $$", run: (t) => (t.view ? ensureModule("mathField").then((ok) => ok && openMathInPlace.block(t)) : openMathEditor({ target: t })) });
  add({ id: "math-inline", group: "Media", icon: "ph:math-operations", label: "Inline maths", about: "A formula inside a sentence", keys: "$ ... $", keywords: ["math", "inline", "formula", "latex", "tex"], run: (t) => (t.view ? ensureModule("mathField").then((ok) => ok && openMathInPlace.inline(t)) : openMathEditor({ target: t })) });
  //: DOCUMENTS_PLAN 16: the guided editor (math-editor.js, lazy), Word's Alt+=.
  add({ id: "equation", group: "Media", icon: "ph:function", label: "Equation", about: "Build a formula from a palette, with a live preview", keys: "Alt+=", keywords: ["equation", "math", "maths", "formula", "symbol", "fraction", "greek", "matrix", "integral"], run: (t) => openMathEditor({ target: t }) });
  //: The other popup tools (settings-panes.js `POPUP_TOOLS`): a row each, so "/calc" and "/convert" find them in a note too.
  for (const tool of POPUP_TOOLS) {
    add({ id: `tool-${tool.id}`, group: "Media", icon: tool.icon, label: tool.name, about: tool.about.split(";")[0], keys: tool.keys, keywords: [...tool.keywords.split(" "), ...(tool.keys.match(/\/\w+/g) || []).map((c) => c.slice(1))], run: (t) => tool.open(t) });
  }

  // --- Embeds: other things in this notebook, and the web. ------------------
  add({ id: "wikilink", group: "Embeds", icon: "ph:link", label: "Link to a note", about: "Or a document, board, goal, reminder, file", keys: "[[", keywords: ["link", "note", "wiki", "reference", "connect", "document"], run: (t) => { editorApplyAction(t, { insert: "[[" }); editorOpenMenu(t, "[["); } });
  //: The "@" picker's door here: somebody known, or a new contact from the name typed (mention.js).
  add({ id: "contact", group: "Embeds", icon: "ph:address-book", label: "Contact", about: "Mention somebody, or make a new contact", keys: "@", keywords: ["contact", "person", "people", "mention", "someone", "@"], run: (t) => { editorApplyAction(t, { insert: "@" }); editorOpenMenu(t, "@"); } });
  add({ id: "embed", group: "Embeds", icon: "ph:paperclip", label: "Embed a note or document", about: "Its content, or a card for it, shown here", keys: "![[", keywords: ["embed", "transclude", "include", "inline", "note", "document", "card"], run: (t) => { editorApplyAction(t, { insert: "![[" }); editorOpenMenu(t, "[["); } });
  //: DX7: "/file" used to land on the Failure callout; then on the `[[` list, notes first. The picker shows files alone.
  add({ id: "file-link", group: "Embeds", icon: "ph:file-arrow-up", label: "File attachment", about: "Pick an uploaded file to link here", keys: "[name](file)", keywords: ["file", "attachment", "attach", "upload", "pdf", "document", "download"], run: (t) => editorInsertThing(t, "file") });
  add({ id: "board-object", group: "Embeds", icon: "ph:squares-four", label: "Board or mind map", about: "A live preview of it, here in the text", keys: "![[board:]]", keywords: ["board", "whiteboard", "map", "mindmap", "canvas", "object", "embed", "attach", "diagram"], run: (t) => editorInsertThing(t, "board") });
  //: A saved bookmark as a link where the caret is (owner, 0.3.31: "I want
  //: to attach bookmark links not just general links ... in notes and other
  //: text areas as well, like the / menu").
  add({ id: "bookmark-link", group: "Embeds", icon: "ph:bookmark-simple", label: "Bookmark link", about: "Pick a saved bookmark and link it here", keys: "[Title](url)", keywords: ["bookmark", "link", "reference", "url", "web", "saved", "source"], run: (t) => editorInsertThing(t, "link") });
  //: The things the app keeps, each its own row (owner, 2026-12-22): "/meeting" only pasted a template, "/goal" and "/reminder" found nothing.
  const thing = (kind, icon, label, about, ...keywords) => add({ id: `thing-${kind}`, group: "Embeds", icon, label, about, keys: kind.endsWith("meeting") ? "[[Title]]" : "[Title](#/)", keywords: ["link", ...keywords], run: (t) => editorInsertThing(t, kind) });
  thing("meeting", "ph:users-three", "Meeting", "Link a meeting you have", "call", "sync");
  thing("new-meeting", "ph:users-three", "New meeting", "Start one now and link it here", "call", "sync", "start");
  thing("goal", "ph:target", "Goal", "Link one of your goals", "target", "progress");
  thing("reminder", "ph:alarm", "Reminder", "Link a reminder you set", "remind", "due");
  thing("recording", "ph:microphone", "Recording", "Link audio you recorded", "audio", "voice", "sound");
  add({ id: "link-card", group: "Embeds", icon: "ph:cursor-click", label: "Link card", about: "A saved or typed web link, drawn as a card", keys: "[Title](url)", keywords: ["link", "card", "button", "bookmark", "url", "web", "preview"], run: (t) => editorInsertBlock.link(t, { card: true }) });
  add({ id: "weblink", group: "Embeds", icon: "ph:globe", label: "Web link", about: "A link inside the sentence", keys: "[text](url)", keywords: ["url", "web", "href", "external", "link"], run: (t) => editorWebLink(t) });
  if (inDocument) {
    add({ id: "blockref", group: "Embeds", icon: "ph:link-simple", label: "Link to this block", about: "Copies [[Title#^id]] for this paragraph", keys: "#^", keywords: ["block", "reference", "anchor", "paragraph", "permalink", "copy link", "^"], run: (t) => editorApplyNamed(t, "blockref") });
    add({ id: "syncedcopy", group: "Embeds", icon: "ph:copy", label: "Copy as synced block", about: "Copies ![[Title#^id]] for this paragraph; paste it in another document", keys: "![[#^]]", keywords: ["synced", "block", "transclude", "embed", "copy", "paragraph", "mirror", "^"], run: (t) => editorApplyNamed(t, "syncedcopy") });
    //: D14: a document under this one, linked here (documents-subpages.js, loaded with the Library).
    add({ id: "subpage", group: "Embeds", icon: "ph:file-plus", label: "Sub-page", about: "A new document under this one, linked here", keys: "", keywords: ["subpage", "child", "nested", "page"], run: (t) => window.docSubpagesPiece?.slash(t) });
    add({ id: "syncedpaste", group: "Embeds", icon: "ph:clipboard-text", label: "Paste synced block", about: "Shows the paragraph you last copied as a synced block, editable here", keys: "![[#^]]", keywords: ["synced", "block", "paste", "insert", "embed", "transclude", "paragraph"], run: (t) => editorApplyNamed(t, "syncedpaste") });
  }

  // --- Advanced --------------------------------------------------------------
  add({ id: "footnote", group: "Advanced", icon: "ph:push-pin", label: "Footnote", about: "A numbered mark here, its text at the foot; all renumbered", keys: "[^1]", keywords: ["footnote", "reference", "aside", "note"], run: (t) => editorApplyNamed(t, "footnote") });
  if (inDocument) { add({ id: "cite", group: "Advanced", icon: "ph:quotes", label: "Citation", about: "A source, listed at the foot", keys: "[@]", keywords: ["cite", "source"], run: (t) => editorApplyNamed(t, "cite") }); docNotesRows().forEach((row) => add(row)); }
  add({ id: "comment", group: "Advanced", icon: "ph:eye-slash", label: "Hidden comment", about: "Hidden while reading, a footnote in exports", keys: "%% %%", keywords: ["comment", "private", "hidden", "note to self"], run: (t) => editorApplyNamed(t, "comment") });
  if (inDocument) {
    add({ id: "remind", group: "Advanced", icon: "ph:alarm", label: "Remind me about this", about: "Opens this document when due", keys: "", keywords: ["remind", "reminder", "follow up"], run: () => (currentDoc?.id ? ensureModule("library").then((ok) => ok && remindAbout({ title: currentDoc.title || "this document", documentId: currentDoc.id })) : toast("Save the document first.", "info")) });
    add({ id: "edit-tighten", group: "Edit", icon: "ph:scissors", label: "Tighten the selection", about: "Wordy phrases and fillers out, nothing added; Undo puts it back", keywords: ["tighten", "shorten", "concise", "wordy", "edit"], run: (t) => editorNoModelEdit(t, "tighten") });
  add({ id: "edit-summarise", group: "Edit", icon: "ph:text-align-left", label: "Summarise the selection", about: "Its first and last sentence in place of the whole; Undo puts it back", keywords: ["summarise", "summarize", "summary", "shorten", "edit"], run: (t) => editorNoModelEdit(t, "summarise") });
  add({ id: "edit-continue", group: "Edit", icon: "ph:list-plus", label: "Continue the list", about: "The next line of the list the cursor is at the end of, with days, months and counting filled in", keywords: ["continue", "list", "next", "more", "edit"], run: (t) => editorNoModelEdit(t, "continue") });
  add({ id: "annotate", group: "Advanced", icon: "ph:chat-teardrop-text", label: "Comment on this", about: "A remark on these words, listed in the sidebar", keys: "==text== %%", keywords: ["comment", "annotate", "remark", "review", "feedback", "margin"], run: (t) => editorApplyNamed(t, "annotate") });
  }
  const now = new Date();
  const date = stampDate(now);
  const time = now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", ...clockOptions() });
  add({ id: "stamp-date", group: "Advanced", icon: "ph:calendar-blank", label: "Today's date", about: date, keys: "", keywords: ["date", "today", "stamp", "day"], run: (t) => editorApplyAction(t, { insert: date }) });
  add({ id: "stamp-time", group: "Advanced", icon: "ph:clock", label: "Time now", about: time, keys: "", keywords: ["time", "now", "stamp", "clock"], run: (t) => editorApplyAction(t, { insert: time }) });
  add({ id: "stamp-datetime", group: "Advanced", icon: "ph:calendar-dots", label: "Date and time", about: `${date} ${time}`, keys: "", keywords: ["date", "time", "timestamp", "stamp", "now", "log"], run: (t) => editorApplyAction(t, { insert: `${date} ${time}` }) });

  return rows;
}

//: **A context that is the note's rows, cut** (the boards' text boxes, map
//: topics and comments, 2026-10-10): context to the row ids it keeps, filled
//: by the lazy file that owns those surfaces (whiteboard.js
//: `WB_EDITOR_CONTEXT_ROWS`), so the lists cost the boot nothing.
const EDITOR_CONTEXT_ROWS = {};

//: **More variables, and fields** (L-world-class-22). `{{title}}` is the
//: Capture title field's text, `{{weekday}}` the day's name, `{{space}}` the
//: space the window is in (empty under All spaces). `${Label}` is a prompted
//: field, the documents' `${Name}` (`docSectionFill`) for a note: asked for
//: once and filled at every place it stands (`noteTemplateForUse`). Here, not in capture-ask-late.js: the "/" menu's template preview is its caller in every pack that carries editor.js, and the two Capture-box packs list this file for it.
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

function editorCommands(context) {
  if (context === "chat") return chatCommands();
  if (context === "agent") return agentCommands();
  if (context === "skill") return skillCommands();
  const keep = EDITOR_CONTEXT_ROWS[context];
  if (keep) return editorBlockRows("note").filter((row) => keep.includes(row.id));
  const commands = editorBlockRows(context);

  // --- AI actions ---
  // Document-only, because these route to the document editor's own AI panel
  // and extract-notes preview. Offering them in the capture box would open a
  // panel pointed at whatever document happened to be loaded, acting on text
  // the user cannot see is worse than not offering the command.
  if (context === "document") {
    commands.push(
      {
        //: **The one AI command that does not open a panel.** First in the
        //: group, because it is the one that answers the ask ("the agent or
        //: ai needs to be more directly integrated into the documents"); the
        //: other two are doors to the side pane, which is the right place for
        //: "review the whole document" and the wrong place for "make this
        //: shorter".
        id: "ai-inline",
        group: "AI",
        icon: "ph:sparkle", label: "Ask Atlas to write here",
        about: "Writes at the cursor, for you to keep or undo",
        get keys() { return shortcutHint("inlineAi"); },
        gate: "doc-ai",
        keywords: ["ai", "write", "inline", "here", "cursor", "ask", "generate", "continue"],
        run: (textarea) => inlineAiOpen(textarea),
      },
      {
        id: "ai-edit",
        group: "AI",
        icon: "ph:sparkle", label: "AI edit this selection",
        about: "Rewrite, expand or tighten what is selected",
        gate: "doc-ai",
        keywords: ["ai", "rewrite", "improve", "expand", "edit"],
        run: () => $("doc-ai")?.click(),
      },
      {
        id: "ai-extract",
        group: "AI",
        icon: "ph:scissors", label: "Extract notes from here",
        about: "Split the document into linked notes",
        keywords: ["ai", "extract", "split", "notes"],
        run: () => $("doc-extract")?.click(),
      }
    );
  }

  // The user's own templates first, then the built-ins, the same "yours
  // before ours" ordering loadTemplates() already uses for the dropdown.
  const custom = (typeof prefsCache !== "undefined" && prefsCache?.custom_templates) || [];
  const builtin = BUILTIN_TEMPLATES;
  for (const template of [...custom, ...(context === "document" && typeof DOC_TEMPLATES !== "undefined" ? [] : builtin)]) {
    if (!template?.name || !template?.content) continue;
    commands.push({
      id: `template-${template.name}`,
      group: "Templates",
      icon: "ph:file-text",
      label: commands.some((row) => row.label === template.name) ? `${template.name} template` : template.name,
      about: "Insert this template",
      keywords: ["template", template.name],
      sample: noteTemplateText(template.content).replaceAll(NOTE_TEMPLATE_CURSOR, "").split("\n").slice(0, 8).join("\n"),
      //: The variables the Capture box's picker fills (`noteTemplateForUse`,
      //: WORLD_CLASS_PLAN 5 item 4), so a template behaves the same whichever
      //: way it was reached; the caret lands on its `{{cursor}}`. The range is
      //: read before the clipboard is, which can take a moment.
      run: async (textarea) => {
        const start = textarea.selectionStart;
        const end = textarea.selectionEnd;
        const filled = await noteTemplateForUse(template);
        if (!filled) return;
        const at = filled.caret >= 0 ? filled.caret : filled.text.length;
        editorSplice(textarea, start, end, filled.text, { from: at, to: at });
      },
    });
  }

  //: A document's Templates group is the gallery's own writing and planning
  //: set (audit 1102 DX30), not the note shapes; its heading line is left to
  //: the document's title, and code templates make their own document type.
  if (context === "document" && typeof DOC_TEMPLATES !== "undefined") {
    for (const template of DOC_TEMPLATES) {
      if (!template.content || template.group === "code") continue;
      const text = () => docTemplateFill(template, " ").content.replace(/^#\s+/, "");
      commands.push({
        id: `template-${template.id}`,
        group: "Templates",
        icon: "ph:file-text",
        label: template.title,
        about: template.hint || "Insert this template",
        keywords: ["template", template.title],
        sample: text().split("\n").slice(0, 8).join("\n"),
        //: The caret goes to the first blank, a space straight before a comma
        //: or a line end ("Dear ,", "Thesis: "), so typing starts there.
        run: (textarea) => {
          const filled = text();
          const at = filled.search(/ (?=[,\n])/) + 1 || filled.length;
          editorSplice(textarea, textarea.selectionStart, textarea.selectionEnd, filled, { from: at, to: at });
        },
      });
    }
  }
  return commands;
}

// ---------------------------------------------------------------------------
// The popup itself
// ---------------------------------------------------------------------------

// Where the caret is, in page coordinates.
//
// **One answer for the whole app, asked of the surface itself.** This used to
// be a second mirror implementation: an invisible div with the same text
// metrics, a marker span where the caret is, measured and thrown away, which
// is the only thing a `<textarea>` can do because it exposes no caret
// geometry at all. documents.js has the same technique in `docMirrorPoint`,
// and two copies of a measurement this fiddly is two things to keep in step.
//
// The adapter already has to answer this question for CodeMirror (which does
// have a real API for it, `coordsAtPos`), so it answers it for a textarea too
// and this becomes the one line it always wanted to be. `lineHeight` comes
// back with the point because every caller here places its popup *under* the
// caret's line and needs to know how tall the line is.
function editorCaretPoint(textarea) {
  const at = textarea.coordsAt(textarea.selectionStart);
  return { top: at.top, left: at.left, lineHeight: at.lineHeight, offscreen: Boolean(at.offscreen) };
}

// Put the menu at the caret, then pull it back on screen if it would hang off
// the bottom or the right, a menu you have to scroll the page to read is the
// same as no menu.
//: **Never at a caret the editor has not drawn** (INBOX 421 c). The engine
//: answers "no coordinates" for a position outside the lines it has laid
//: out, and the adapter's fallback for that is the editor's own top left
//: corner, which is the menu "at the top of the screen". The caret is
//: scrolled into view and the menu placed on the next frame; a caret that is
//: still not drawn after that closes the menu rather than parking it.
//: The menu lives in the open dialog its box sits in, and goes home to the
//: page when it closes (audit 1031 N9): a modal dialog is in the top layer, so
//: a menu in `body` opened under the quick note, where nothing could press it.
function editorHomeMenu(box) {
  const host = (box?.el || box)?.closest?.("dialog[open]") || document.body;
  $("editor-menu").parentElement !== host && host.appendChild($("editor-menu"));
}

function editorPositionMenu(textarea, retried = false) {
  editorHomeMenu(textarea);
  const menu = $("editor-menu");
  const { top, left, lineHeight, offscreen } = editorCaretPoint(textarea);
  if (offscreen) {
    if (retried || typeof textarea.scrollIntoView !== "function") return editorCloseMenu();
    textarea.scrollIntoView(textarea.selectionStart);
    requestAnimationFrame(() => {
      if (editorMenuState.open && editorMenuState.textarea === textarea) editorPositionMenu(textarea, true);
    });
    return;
  }
  menu.style.top = "0px";
  menu.style.left = "0px";
  const size = menu.getBoundingClientRect();
  const margin = 8;

  let y = top + lineHeight + 4;
  // Not enough room below: flip above the caret line instead of overflowing.
  if (y + size.height > window.innerHeight - margin) {
    const above = top - size.height - 4;
    y = above > margin ? above : Math.max(margin, window.innerHeight - size.height - margin);
  }
  const x = Math.max(margin, Math.min(left, window.innerWidth - size.width - margin));
  menu.style.top = `${Math.round(y)}px`;
  menu.style.left = `${Math.round(x)}px`;
}

//: The box that keeps the focus names the listbox it types into, so a screen
//: reader hears the menu open and each row the highlight lands on (WCAG 4.1.2).
function editorLinkBox(surface, on) {
  const box = surface?.el;
  if (!box) return;
  for (const name of ["aria-autocomplete", "aria-controls", "aria-haspopup", "aria-activedescendant"]) box.removeAttribute(name);
  if (on) {
    box.setAttribute("aria-controls", "editor-menu-list");
    box.setAttribute("aria-haspopup", "listbox");
    box.setAttribute("aria-autocomplete", "list");
  }
}

function editorCloseMenu(reason = "") {
  const { textarea, trigger } = editorMenuState;
  editorLinkBox(textarea, false);
  editorMenuState.open = false;
  editorMenuState.textarea = null;
  editorMenuState.items = [];
  $("editor-menu")?.classList.add("hidden");
  editorHomeMenu(null);
  //: **A code fence is never left unclosed.** The language step starts from a
  //: written "```", and an unclosed fence turns the rest of the page into
  //: code in every view. Closed any way but by choosing (Escape, a click
  //: elsewhere), the block is finished with whatever language was typed.
  if (trigger === "```" && reason !== "ran" && textarea && editorTokenAt(textarea, "```")) {
    editorFinishFence(textarea, editorTokenAt(textarea, "```").fragment.trim());
  }
  if (textarea && reason !== "ran") textarea.codeBlockStart = null;
  editorMenuState.byButton = null;
}

// The half-typed token immediately before the caret, or null.
//
// "/" only counts at the start of a line or after whitespace, so "and/or",
// "24/7" and a URL never open the menu. "[[" can appear anywhere, because
// there is nothing else it could plausibly mean.
//: The caret's line only (L-documents-26): a token never spans a line break, and
//: slicing a 130,000-character document up to the caret, twice a key, cost about
//: 2.4 ms a key at 4x CPU. The engine's surface hands over the line itself, so a
//: key does not join the whole text either. `start` stays an offset into the text.
function editorTokenAt(textarea, trigger) {
  const caret = textarea.selectionStart;
  const doc = textarea.view?.state?.doc;
  let lineStart, upto;
  if (doc) {
    const line = doc.lineAt(caret);
    lineStart = line.from;
    upto = line.text.slice(0, caret - line.from);
  } else {
    const text = textarea.value;
    lineStart = caret > 0 ? text.lastIndexOf("\n", caret - 1) + 1 : 0;
    upto = text.slice(lineStart, caret);
  }
  const open = upto.lastIndexOf(trigger);
  if (open === -1) return null;
  const fragment = upto.slice(open + trigger.length);
  // A newline means they moved on and left the token behind.
  if (fragment.includes("\n")) return null;
  if (editorTokenAt.closed(trigger, upto, open, fragment)) return null;
  if (doc && (trigger === "/" || trigger === "@") && window.docCmParts?.caretInCode(textarea.view.state, caret)) return null;
  if (trigger === "/") {
    const before = open === 0 ? "\n" : upto[open - 1];
    if (!/\s/.test(before)) return null;
    // A slash command runs on past a space only while some row still holds the words typed so far; else it is prose.
    if (/\s/.test(fragment) && !editorTokenAt.phrase(textarea, fragment)) return null;
  }
  //: The fence is only ever its own line's start, and a language is a word.
  if (trigger === "```") {
    if (open > 0 && upto[open - 1] !== "\n") return null;
    if (/\s/.test(fragment)) return null;
  }
  return { start: lineStart + open, fragment };
}

//: A "[[" already closed is not a token, nor an "@" that does not start a word (an address, "5 @ noon", a citation's
//: "[@key]"), stands in `code`, or is followed by more than a name (`mentionToken`, mention.js; a word until it is in).
editorTokenAt.closed = (trigger, upto, open, fragment) =>
  (trigger === "[[" && upto.slice(open).includes("]]")) ||
  (trigger === "@" && (/[^\s(“"'‘*~>]$/.test(upto.slice(0, open)) || upto.slice(0, open).split("`").length % 2 === 0 ||
    !(window.mentionToken?.(fragment) ?? /^[^\s,;:!?()[\]{}<>|"=`/\\]*$/.test(fragment))));

//: **Two or three words are one command** (DX7, audit 1102): "/page break",
//: "/heading 4" and "/link to a note" closed the menu at the space and left the
//: literal text. A multi-word fragment keeps the menu open while a row's label
//: or a keyword holds it from a word boundary (Notion's rule), at most four
//: words, never starting with a space.
editorTokenAt.phrase = (textarea, fragment) => {
  const phrase = fragment.toLowerCase().replace(/\s+/g, " ");
  if (phrase.startsWith(" ") || phrase.trim().split(" ").length > 4) return false;
  return editorCommands(editorSurfaceKind(textarea) || "note").some((row) =>
    [row.label, ...(row.keywords || [])].some((text) => ` ${String(text).toLowerCase()}`.includes(` ${phrase}`))
  );
};

// The notes a "[[" token could mean. Private notes are excluded for the same
// reason app.js's own [[ suggest excludes them: they cannot be link targets,
// so offering one is a dead end that also reveals it exists.
function editorLinkMatches(needle) {
  const typed = (needle || "").trim().toLowerCase();
  //: A row holds a note's first 300 characters; the server's literal match reads the whole text (INBOX 1525 review), and
  //: reads "ykoto" as Kyoto when nothing holds it (L-chat-3247).
  const served = typed ? editorServed(typed) : null;
  const query = served?.read?.toLowerCase() || typed;
  //: **The note you are naming comes before the notes that mention it.** The
  //: list was every note holding the words anywhere, newest first, cut to six,
  //: so in a notebook where newer notes link to "Alpha project" the picker
  //: offered those, Enter took the first, and Alpha project itself was sixth
  //: or not shown (found by the deepflows sweep). The opening line
  //: starts with the words, then holds them, then only the body does. The sort
  //: is stable, so the list's own order holds within a rank.
  //: **Exact first** (L-general-127, the same three steps as search/title_rank.py): the note whose opening line IS the
  //: words comes before the ones that only start with them, so `[[Titled note 1` offers that note, not "Titled note 10".
  //: A note's first words, past its properties block.
  const firstLine = (e) => stripFrontmatter(e.content).trimStart().split("\n")[0];
  const opening = (e) => firstLine(e).replace(/^#+\s*/, "").toLowerCase();
  //: The note being edited is not a link for itself (the edit form is the one `[[` surface that is a note).
  const self = editorMenuState.textarea?.id === "entry-edit-content" ? appState.get("note") : null;
  const rank = (e) => {
    const line = opening(e);
    return line.trim() === query ? 0 : line.startsWith(query) ? 1 : line.includes(query) ? 2 : 3;
  };
  const notes = (typeof allEntries !== "undefined" ? allEntries : [])
    .filter((e) => !e.is_private && e.id !== self && (!query || (e.content || "").toLowerCase().includes(query) || served?.has(e.id)))
    .map((e, order) => ({ e, order, rank: query ? rank(e) : 0 }))
    .sort((a, b) => a.rank - b.rank || a.order - b.order)
    .map((row) => row.e)
    .slice(0, 6)
    .map((entry) => [entry, [entry.properties?.type || []].flat().some((type) => /^meeting$/i.test(type))])
    .map(([entry, met]) => ({
      id: `note-${entry.id}`,
      group: "Notes",
      icon: met ? "ph:users-three" : "ph:note",
      //: The note's opening line only: its whole text flattened read as the
      //: title then the picture's alt text then the title again (INBOX 784).
      label: noteNamePlain(entry.content, 60) || "(empty note)",
      hint: met ? "meeting" : "note",
      //: The note itself, for the preview: its first lines are what "is
      //: this the one I mean" is answered by (`editorRenderPreview`).
      entry,
      // Link by the note's opening words: that is what resolution matches
      // on. Brackets are stripped first: a note that itself contains a
      // [[link]] would otherwise be inserted verbatim, and the parser would
      // then find the INNER brackets and resolve to the wrong note.
      value: firstLine(entry)
        //: Without the heading marker (audit 1031 N34): `[[# Very long title]]`
        //: put a hash in the text and resolved only by prefix luck; the resolver
        //: strips the marker from the note, so the title alone finds it.
        .replace(/^\s*#{1,6}\s+/, "")
        .replace(/\[\[|\]\]/g, "")
        .replace(/\s+/g, " ")
        .trim()
        //: The whole title, up to what a link can hold (the card's and the document's pattern take 120): a cut at 60 left `[[Atlas project line 183: remember to ask again about Atlas pr]]` in the note (audit 1029 N19).
        .slice(0, 120),
    }))
    .filter((item) => item.value);

  // Documents are link targets too, that is Phase B's whole point, and it is
  // why this list is built here rather than reusing app.js's note-only one.
  const documents = (editorDocumentCache || [])
    .filter((doc) => !query || (doc.title || "").toLowerCase().includes(query))
    .slice(0, 4)
    .map((doc) => ({
      id: `doc-${doc.id}`,
      group: "Documents",
      icon: "ph:file-text",
      label: doc.title || "Untitled",
      hint: "document",
      value: (doc.title || "").replace(/\[\[|\]\]/g, "").trim().slice(0, 120),
    }))
    .filter((item) => item.value);

  //: **Files and images**, the third and fourth kinds. They are not wiki-link
  //: targets, there is no name to resolve, only a url, so each carries the
  //: markdown it wants inserted (`item.markdown`, handled in `editorRunItem`):
  //: an embed for a picture, a plain link for anything else.
  const files = (editorFileCache || [])
    .filter((file) => !query || `${pictureName(file)} ${file.original_name || ""}`.toLowerCase().includes(query))
    .slice(0, 4)
    .map((file) => ({
      id: `file-${file._isAttachment ? "a" : "m"}-${file.id}`,
      group: file._isImage ? "Images" : "Files",
      icon: file._isImage ? "ph:image" : "ph:paperclip",
      label: pictureName(file),
      hint: file._isImage ? "image" : "file",
      markdown: `${file._isImage ? "!" : ""}[${(file.original_name || "file").replace(/[[\]]/g, "")}](${file.url})`,
    }));

  //: **Boards.** A board *is* an Entry (`is_board`) and used to be found in
  //: `allEntries`, but `GET /entries` is the notes list and no longer
  //: returns boards at all (reported: a mind map called "test" appeared in
  //: the Notes list as a note), so the source is now `/whiteboard/boards`
  //: through the same index the map chips read. A notebook with boards still
  //: has to be able to link to one.
  //: Not awaited, and only when the index is empty: this function is
  //: synchronous (it runs on every keystroke of a `[[` token), so the most it
  //: can do is ask for the list and let the *next* keystroke show it. The
  //: request itself is cached for 8s inside `loadMapBoardIndex`, so a burst
  //: of typing costs one call.
  if (!mapBoardRows().length) loadMapBoardIndex();
  const boards = mapBoardRows()
    .filter((b) => b.id != null)
    .filter((b) => !query || String(b.title || "").toLowerCase().includes(query))
    .slice(0, 3)
    .map((board) => ({
      id: `board-${board.id}`,
      group: "Boards",
      icon: board.type === "map" ? "ph:tree-structure" : "ph:squares-four",
      label: String(board.title || "Untitled board").slice(0, 60),
      hint: board.type === "map" ? "mind map" : "board",
      //: **The board's title, not its first raw line.** A board's content is
      //: `# My map`, so this used to insert `[[# My map]]`, which resolved
      //: (the resolver matched by prefix) and read as a stray heading marker
      //: inside a sentence. `resolveWikiTarget` matches a board title with or
      //: without the `#`, so links written the old way still resolve. The
      //: board row's own `title` arrives with the `# ` already stripped, so
      //: the cleaning below is only about brackets and runs of whitespace.
      value: String(board.title || "")
        .replace(/\[\[|\]\]/g, "")
        .replace(/\s+/g, " ")
        .trim()
        .slice(0, 120),
    }))
    .filter((item) => item.value);

  const found = [...notes, ...documents, ...boards, ...files];
  //: Goals, reminders, recordings and bookmarks, then "Create" for a name nothing has (pick-things.js, fetched by the first "[[").
  return typeof pickLibraryItemDialog === "undefined" ? found : [...found, ...(pickLibraryItemDialog.linkRows?.(needle, found, query) || [])];
}

//: The Library's own gallery payload, fetched once per menu session the same
//: way documents are: `/media` and `/files/gallery` are two calls, and doing
//: them per keystroke would put a request behind every letter typed.

async function editorLoadFiles() {
  if (editorFileCache && editorFileCache.length) return;
  const [media, attachments] = await Promise.all([
    //: Read to the end (`apiPagedList`, documents.js): `GET /media` returns
    //: a page now (INBOX 117), and this cache is what the `/` and `[[` menus
    //: offer. A picker missing a file is a file you cannot insert, with
    //: nothing on screen to say it exists.
    apiPagedList("/media", MEDIA_PAGE_SIZE, { silent: true }).catch(() => []),
    apiPagedList("/files/gallery", 200, { silent: true }).catch(() => []),
  ]);
  const rows = [
    ...(Array.isArray(media) ? media : []).map((row) => ({ ...row, _isAttachment: false })),
    ...(Array.isArray(attachments) ? attachments : []).map((row) => ({
      ...row,
      _isAttachment: true,
      url: `/files/${row.id}`,
    })),
  ];
  //: `_isImage` decides embed-or-link, and it is decided here once rather
  //: than by each caller re-sniffing the extension, the same split
  //: `library.js` makes for the gallery.
  editorFileCache = rows.map((row) => ({
    ...row,
    _isImage: isPictureName(row.original_name),
  }));
}

//: **The menu, drawn** (INBOX 421 b). Two columns inside one popup: the list
//: (`#editor-menu-list`, the listbox) and, where the window has room for it,
//: a preview of the row the keyboard or the pointer is on
//: (`#editor-menu-preview`). A row is a tile holding the block's icon, its
//: name over one line of what it does, and the markdown it writes as a key
//: hint on the right: the same three facts a Notion or Craft row carries, in
//: this app's tokens. Group headings stay pinned while their rows scroll.
//:
//: Built with createElement throughout: a row's label can be a note's own
//: title (the `[[` picker), and note text is never parsed as markup.
const editorMenuIcon = (item) => item.icon || "ph:dot-outline";

function editorMenuList() {
  return $("editor-menu-list") || $("editor-menu");
}

function editorRenderMenu() {
  const menu = $("editor-menu");
  const list = editorMenuList();
  const { items, index, trigger, query } = editorMenuState;
  //: **A command that matches nothing says so** (audit 1206 row 21): "/zzzz"
  //: closed the menu without a word. One dimmed row stays until Escape or a
  //: space; with no items, Enter and the arrows go on to the text as before. `[[` says "No notes yet" or "No match" (L-ui-modernisation-476).
  const note = editorMenuNote();
  if (!items.length && !note) return editorCloseMenu();

  list.ariaLabel = trigger === "@" ? "People to mention" : "Insert a block, or link to a note";
  list.dataset.trigger = trigger;
  list.replaceChildren();
  let lastGroup = null;
  items.forEach((item, position) => {
    if (item.group && item.group !== lastGroup) {
      list.appendChild(richPickerGroup(item.group, { className: "editor-menu-group" }));
      lastGroup = item.group;
    }
    //: **The rich picker's row** (rich-picker.js, DESIGN.md's recipe index):
    //: the recipe was taken out of this menu, so this is the one place it is
    //: drawn from and every other picker draws the same row. A callout's tile
    //: wears its kind's ink (`tint`, the `--callout-accent` the block itself
    //: will), so the colour is chosen before the block exists; the keycap is
    //: the markdown the row writes, the part that teaches the syntax behind
    //: the menu so the next time it can simply be typed.
    const row = richPickerRow({
      icon: editorMenuIcon(item),
      tint: item.tint,
      label: item.label,
      about: item.about || item.hint,
      keys: item.keys,
      query: trigger === "/" ? query : "",
      id: `editor-menu-row-${position}`,
      className: "editor-menu-item",
    });
    row.dataset.index = String(position);
    //: **An AI row follows the gate of the control it stands for** (`gate`, an
    //: id; audit 1102 DX28): with no model it is dimmed and says that
    //: control's reason, as `#doc-ai` does, and a press offers a model.
    const gate = item.gate && aiIsOff() ? $(item.gate) : null;
    if (gate) {
      row.setAttribute("aria-disabled", "true");
      row.classList.add("ai-unavailable");
      row.title = gate.title;
    }

    // mousedown, not click: the textarea must not lose focus first, or the
    // caret position the insertion depends on is already gone.
    row.addEventListener("mousedown", (event) => {
      event.preventDefault();
      //: Said to `run` for the press's length: a row that opens a surface
      //: waits for the button to come up (`chatCommands`'s `pick`).
      editorMenuState.pressing = true;
      try {
        editorRunItem(position);
      } finally {
        editorMenuState.pressing = false;
      }
    });
    //: The pointer chooses what the preview shows, without redrawing the
    //: list under it. `mousemove`, not `mouseenter`: a menu that opens under
    //: a pointer resting where the last click was gets an enter event on
    //: whatever row lands there, and took the highlight off the best match
    //: before a key was pressed (measured: Recent's first row lost to the
    //: fourth row down). Only a pointer that moves is choosing.
    row.addEventListener("mousemove", () => {
      if (editorMenuState.index !== position) editorSetActive(position, false);
    });
    list.appendChild(row);
  });
  if (note) {
    //: Under real rows it is not a choice to be counted; alone it is what the listbox holds.
    const said = richPickerRow({ ...note, className: "editor-menu-empty", role: items.length ? "presentation" : "option" });
    if (!items.length) said.setAttribute("aria-disabled", "true");
    list.appendChild(said);
  }

  menu.classList.remove("hidden");
  if (items.length && index >= 0) editorSetActive(Math.min(index, items.length - 1), true);
  else {
    for (const box of [list, editorMenuState.textarea?.el]) box?.removeAttribute("aria-activedescendant");
    editorRenderPreview(null);
  }
  editorPositionMenu(editorMenuState.textarea);
}

//: The row that is not a choice: nothing matches, or what the people list says of itself (`mentionRows`).
function editorMenuNote() {
  const { items, trigger, query } = editorMenuState;
  if (trigger === "@") return items.note;
  if (items.length || (trigger !== "[[" && !(trigger === "/" && query))) return null;
  const linking = trigger === "[[";
  return { icon: "ph:magnifying-glass", label: !linking ? "No command matches" : query ? "No match" : "No notes yet", about: linking && !query ? "Notes you write appear here to link to" : "Press Escape, or a space to keep writing" };
}

//: **The preview**, for "/" rows and for a note a "[[" row would link to
//: (an excerpt and its first picture, `richPickerNote`), and only with room for it (44rem, the
//: width the template dialog's preview also needs before it shows). What it
//: renders is the row's `sample`, through `renderMarkdown`, the renderer the
//: page itself uses, so the preview is the block and not a picture of it.
//: Inert and hidden from assistive tech: the row already says what it is.
const EDITOR_PREVIEW_MIN = 704;

function editorRenderPreview(item) {
  const menu = $("editor-menu");
  const pane = $("editor-menu-preview");
  if (!menu || !pane) return;
  const says = editorMenuState.trigger === "/" || (editorMenuState.trigger === "[[" && Boolean(item?.entry));
  const show = Boolean(item) && says && window.innerWidth >= EDITOR_PREVIEW_MIN;
  menu.classList.toggle("editor-menu-wide", show);
  pane.classList.toggle("hidden", !show);
  //: A hidden pane keeps nothing: "No command matches" sat beside the last row's sample (audit 1212).
  if (!show) return void (pane.replaceChildren(), delete pane.dataset.for);
  if (pane.dataset.for === item.id) return;
  pane.dataset.for = item.id || "";
  let sample = null;
  if (item.sample) {
    sample = document.createElement("div");
    renderMarkdown(sample, item.sample);
    //: A narrow pane: the bar's Copy is an icon like its ⋯, so the caption
    //: keeps one line and the two buttons sit side by side.
    //: A table's Copy comes with its bar (table-block.js, lazy), so it is made so again when that is in.
    const iconOnly = () => {
      for (const copy of sample.querySelectorAll(".code-copy")) {
        copy.classList.add("icon-only");
        copy.querySelector(".ph-text")?.remove();
      }
    };
    iconOnly();
    ensureModule("tableBlock").then(iconOnly);
  }
  richPickerPreview(pane, {
    icon: editorMenuIcon(item),
    tint: item.tint,
    label: item.label,
    about: item.about || item.hint,
    sample,
    keys: item.keys,
  });
  if (item.entry) richPickerNote(pane, item);
}

//: Move the highlight without redrawing the list: the row's classes, the
//: listbox's `aria-activedescendant`, the preview, and (from the keyboard)
//: the row scrolled into the list's view.
function editorSetActive(position, reveal) {
  const list = editorMenuList();
  const { items } = editorMenuState;
  if (!items.length || !list) return;
  const next = Math.max(0, Math.min(position, items.length - 1));
  editorMenuState.index = next;
  for (const row of list.querySelectorAll(".editor-menu-item")) {
    const on = Number(row.dataset.index) === next;
    row.classList.toggle("active", on);
    row.setAttribute("aria-selected", String(on));
    if (on) {
      list.setAttribute("aria-activedescendant", row.id);
      editorMenuState.textarea?.el?.setAttribute("aria-activedescendant", row.id);
      if (reveal) editorRevealRow(list, row);
    }
  }
  editorRenderPreview(items[next]);
}

//: Scrolled within the list only: `scrollIntoView` would also scroll the page
//: behind a fixed popup, and a page scroll closes this menu.
function editorRevealRow(list, row) {
  //: The first row of a group (a Tab jump lands on one) brings its heading
  //: to the top with it, so the jump shows the whole group opening rather
  //: than one row at the bottom edge.
  const before = row.previousElementSibling;
  if (before && before.classList.contains("editor-menu-group")) {
    //: Measured by rects from the row, not `offsetTop` of the heading: a
    //: pinned (sticky) heading reports where it is stuck, not where it sits.
    const inList = row.getBoundingClientRect().top - list.getBoundingClientRect().top + list.scrollTop;
    list.scrollTop = Math.max(0, inList - before.offsetHeight - list.clientTop);
    return;
  }
  const header = list.querySelector(".editor-menu-group");
  const pad = header ? header.offsetHeight : 0;
  const top = row.offsetTop - pad;
  const bottom = row.offsetTop + row.offsetHeight;
  if (top < list.scrollTop) list.scrollTop = Math.max(0, top);
  else if (bottom > list.scrollTop + list.clientHeight) list.scrollTop = bottom - list.clientHeight;
  //: The first row of the list also shows its group's heading.
  if (Number(row.dataset.index) === 0) list.scrollTop = 0;
}

// Apply the highlighted item: drop the trigger token that summoned the menu,
// then let the item do its work at that spot.
function editorRunItem(position) {
  const { textarea, trigger, items } = editorMenuState;
  const item = items[position];
  if (!item || !textarea) return editorCloseMenu();

  //: The language step: the fence and the typed word stay, and the rest of
  //: the block is written after them.
  if (item.fence !== undefined) {
    editorCloseMenu("ran");
    editorFinishFence(textarea, item.fence);
    return;
  }

  const token = editorTokenAt(textarea, trigger);
  if (token) {
    // Remove "/table" (or "[[part") so the command's own text replaces it.
    const keep = trigger === "[[" ? token.start + trigger.length : token.start;
    textarea.value =
      textarea.value.slice(0, keep) + textarea.value.slice(textarea.selectionStart);
    textarea.setSelectionRange(keep, keep);
  }
  editorCloseMenu("ran");
  const gate = item.gate && aiIsOff() ? $(item.gate) : null;
  if (gate) return openModelOffer(gate);
  //: Remembered under its own id, not its "Recent" copy's.
  if (trigger === "/" && item.id && typeof item.run === "function") editorRememberBlock(item.recentOf || item.id);

  if (item.markdown !== undefined) {
    //: **A file is not a `[[wiki link]]`.** Wiki links resolve by *name*
    //: against notes and documents; an image or an attachment has a url and
    //: no name to resolve, so an item like that carries the markdown it wants
    //: inserted and the opening `[[` the trigger left behind is removed
    //: first. Asked for as "cross-link everything: notes, documents, files,
    //: maps from anywhere", the picker covered two of the four.
    const at = textarea.selectionStart;
    //: And the `!` of an `![[`: the markdown says for itself whether it is a picture.
    const open = trigger === "[[" ? at - trigger.length - (textarea.value[at - 3] === "!" ? 1 : 0) : at;
    editorSplice(textarea, open, at, item.markdown, null);
  } else if (item.value !== undefined) {
    // A link target: close the brackets and step past them.
    const at = textarea.selectionStart;
    editorSplice(textarea, at, at, `${item.value}]]`, null);
  } else if (typeof item.run === "function") {
    item.run(textarea);
  }
  item.after?.();
}

//: The `[[` list opens on notes alone and gains documents and files a moment later; an empty first list closes the menu, so the
//: late arrival reopens it while the token is still under the caret (the Embed row opened it with nothing cached: bare `![[`, R12).
function editorOpenMenu(textarea, trigger) {
  //: The word list the documents editor draws at the caret gives way.
  if (typeof hideDocComplete === "function") hideDocComplete();
  editorMenuState.open = true;
  editorMenuState.textarea = textarea;
  editorLinkBox(textarea, true);
  editorMenuState.trigger = trigger;
  editorMenuState.index = 0;
  editorMenuState.walked = false;
  if (trigger === "[[") {
    const again = () => {
      if (editorMenuState.open) editorRefreshMenu();
      else if (editorMenuState.trigger === "[[" && editorMenuState.textarea && editorTokenAt(editorMenuState.textarea, "[[")) editorOpenMenu(editorMenuState.textarea, "[[");
    };
    ensureModule("libraryPick").then(again);
    if (editorDocumentCache === null) {
      editorDocumentCache = [];
      //: Paged to the end: a document missing from this list is a `[[link]]` the menu cannot offer, silently.
      apiPagedList("/documents", DOCUMENTS_PAGE_SIZE)
        .then((docs) => {
          editorDocumentCache = Array.isArray(docs) ? docs : [];
          again();
        })
        .catch(() => {
          editorDocumentCache = [];
        });
    }
    if (editorFileCache === null) {
      editorFileCache = [];
      editorLoadFiles().then(again);
    }
  }
  if (trigger === "@") editorPeopleRows.load();
  const pane = $("editor-menu-preview");
  if (pane) delete pane.dataset.for;
  editorRefreshMenu();
}

// Recompute what the menu should show for whatever is currently before the
// caret. Called on every keystroke while open.
//: **In the chat box, the commands first** (INBOX 1300 C05, the owner: "I
//: wouldn't know the other's are there unless I scroll down quite far"):
//: they are what only this menu has; every other row is a button on the
//: dock as well. The first command sat at 443 px in a 384 px menu.
function editorBareSlashRows(context, recent, grouped) {
  const lead = context === "chat" || context === "agent" ? grouped.filter((row) => row.group === "Commands") : [];
  return [...lead, ...recent, ...grouped.filter((row) => !lead.includes(row))];
}

function editorRefreshMenu() {
  const { textarea, trigger } = editorMenuState;
  if (!textarea || !trigger) return editorCloseMenu();
  const token = editorTokenAt(textarea, trigger);
  if (!token) return editorCloseMenu();

  const changed = editorMenuState.query !== token.fragment;
  if (changed) editorMenuState.walked = false;
  editorMenuState.start = token.start;
  editorMenuState.query = token.fragment;
  const context = editorSurfaceKind(textarea) || "note";
  let items;
  if (trigger === "/") {
    const all = editorCommands(context);
    if (token.fragment) {
      items = editorFuzzyRank(all, token.fragment).slice(0, 40);
    } else {
      //: **Everything, grouped, with what you used last first.** The old
      //: menu showed a curated shortlist with nothing typed, which is how
      //: most of its blocks went unfound ("limited in what they can do and
      //: how to use them"); with pinned group headings and Tab between
      //: groups the whole catalogue is one keystroke per group away.
      const byId = new Map(all.map((row) => [row.id, row]));
      const recent = editorRecentIds()
        .map((id) => byId.get(id))
        .filter(Boolean)
        .slice(0, EDITOR_RECENT_SHOWN)
        .map((row) => ({ ...row, group: "Recent", recentOf: row.id }));
      const order = (row) => {
        const at = EDITOR_GROUP_ORDER.indexOf(row.group);
        return at === -1 ? EDITOR_GROUP_ORDER.length : at;
      };
      const grouped = all
        .map((row, i) => ({ row, i }))
        .sort((a, b) => order(a.row) - order(b.row) || a.i - b.i)
        .map((entry) => entry.row);
      items = editorBareSlashRows(context, recent, grouped);
    }
  } else if (trigger === "```") {
    //: The name typed after the fence is the fence word of one language when it is one ("js"): that row leads, so Enter
    //: keeps what was typed (it took JSON, whose label merely starts with "js"; a blind tester, 2026-12-13).
    const typed = token.fragment.trim().toLowerCase();
    items = editorFuzzyRank(editorCodeLanguageRows(), token.fragment);
    const exact = items.findIndex((row) => row.fence === typed);
    if (exact > 0) items.unshift(...items.splice(exact, 1));
  } else if (trigger === "@") items = editorPeopleRows(token.fragment, textarea);
  else items = editorLinkMatches(token.fragment).slice(0, 30);

  //: A new query starts at the best match (`start`: -1 where Enter stays the writer's); the same query (a redraw,
  //: or the people read again) keeps the row the reader was on, but "Create" gives way to a row that has just been found.
  const top = !editorMenuState.index && editorMenuState.items[0]?.group === "New";
  const held = changed || top ? -1 : items.findIndex((row) => row.id && row.id === editorMenuState.items[editorMenuState.index]?.id);
  const kept = held >= 0 || changed || top || !editorMenuState.items.length ? held : Math.min(editorMenuState.index, items.length - 1);
  editorMenuState.items = items;
  editorMenuState.index = kept >= 0 ? kept : items.start ?? 0;
  editorRenderMenu();
}

//: What the server says of the words typed at a "[[" or an "@"; the menu is painted again when it lands.
function editorServed(words) {
  return typeof noteEngine === "undefined" ? null : noteEngine.literal(noteEngine.pick, words, () => editorMenuState.open && editorRefreshMenu());
}

//: The "@" menu's rows (mention.js, fetched with the first "@"): until they are in, the menu is open and says so.
function editorPeopleRows(fragment, surface) {
  if (window.mentionRows) return mentionRows(fragment, surface, (name) => editorServed(name)?.read);
  return Object.assign([], { note: editorPeopleRows.failed ? { icon: "ph:warning-circle", label: "Your contacts could not be read" } : { icon: "ph:hourglass", label: "Reading your contacts" } });
}
//: Read again at every opening, so a contact made a second ago is there; the rows repaint when the answer lands.
editorPeopleRows.load = () =>
  ensureModule("mention").then((ok) => (editorPeopleRows.failed = !ok) || mentionRefresh()).then(() => {
    if (editorMenuState.open && editorMenuState.trigger === "@") editorRefreshMenu();
  });

// ---------------------------------------------------------------------------
// Wiring: one delegated listener per event, for every surface at once
// ---------------------------------------------------------------------------

//: **Called, not only listened for.** A `<textarea>` raises `input` for every
//: character and this file has always hung the trigger check off that. The
//: engine does not: CodeMirror applies a typed character itself, through its
//: own transaction pipeline, and no bubbling `input` reaches this listener at
//: all. Measured, not reasoned: with the engine mounted the "/" menu and the
//: `[[` picker simply never opened, and nothing logged, which is this repo's
//: "a policy silently refusing the work" shape in the one place it is hardest
//: to notice, because both menus look like they are just not wanted yet.
//:
//: So the body is a function, and documents.js's update listener calls it for
//: the engine. One implementation, two ways in.
function editorHandleInput(textarea, typed = false) {
  if (!textarea || editorSplice.writing) return;
  const kind = editorSurfaceKind(textarea);
  if (!kind && !asSurface.mentions(textarea.el)) return;
  //: A code file's "/" is a comment or a path and "[[" is an index: neither
  //: opens a menu of headings and links (INBOX 1400 dogfood: a `//` comment
  //: at a line start raised "Heading 1" over a .sql file).
  if (editorSurfaceFor(textarea)?.id === "doc-content" && editorDocIsCode()) return;

  if (editorMenuState.open && editorMenuState.textarea === textarea) {
    editorRefreshMenu();
    return;
  }
  // Not open yet: does what was just typed start a token?
  //
  //: "[[" is this menu's in every surface, the note box included (INBOX 430,
  //: the owner on the note box's own list: "this dropdown should show below
  //: the line being written in a separate popup panel like the / command
  //: menu, not below the textbox"). The note box had kept an older list of
  //: its own, `#wiki-suggest`, drawn in the flow under the whole box; it is
  //: gone, and the box has one mechanism for both triggers, placed at the
  //: caret by `editorPlaceMenu`.
  for (const trigger of kind ? ["/", "[[", "@"] : ["@"]) {
    const token = editorTokenAt(textarea, trigger);
    //: An "@" menu put away with Escape stays away while that word is being written.
    if (token && (trigger !== "@" || token.start !== editorMenuState.passed)) return editorOpenMenu(textarea, trigger);
    if (trigger === "@" && !token) editorMenuState.passed = null;
  }
  if (kind && editorHandleInput.fenceOpens(textarea, typed)) return editorOpenMenu(textarea, "```");
  //: A contact named without "@" (name-offer.js, fetched by the first typing where a link is drawn).
  if (typed && editorSurfaceKind.drawsLinks(textarea) && prefs.get("nameOffer", "on") !== "off") {
    if (editorHandleInput.offerName) editorHandleInput.offerName(textarea);
    else ensureModule("nameOffer").then((ok) => ok && editorHandleInput.offerName(textarea));
  }
}

//: A typed "```" at a line start opens the language step (L-documents-236), unless it is a block's closing fence:
//: an odd number of fences above means the caret is inside one. Typed only: a paste ends in a fence too.
//: Beside its function: editor.js loads lazily, so a boot file setting it threw on load (companionscroll sweep).
editorHandleInput.fenceOpens = (textarea, typed) => {
  const token = typed && editorTokenAt(textarea, "```");
  if (!token) return false;
  const above = String(textarea.value || "").slice(0, token.start);
  return (above.match(/^```/gm) || []).length % 2 === 0;
};
