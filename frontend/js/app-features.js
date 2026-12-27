// app-features.js: the rows "Tools and features" lists, the palette's registry and the Quick access row that reads it,
// as data the first screen never needs. Lazy (lazy-entries.js `LAZY_MODULES.appPalette`, `quickAccess`), so `paletteFeatureRows`,
// `openFeatures` and `paletteAbouts` (below) wait for it. Not a `LAZY_ENTRY_POINTS` stand-in: callers read the array at once.
//: What the palette caught from the field it was opened over (`paletteCaught`,
//: app-palette.js, lazy): nothing yet when that file is not in, so a caller
//: other than the palette (Tools and features, audit 1031 Z17) cannot throw,
//: and nothing once the row it ran has started (`live`, INBOX 1530 g).
function paletteCaughtNow() {
  return typeof paletteCaught === "undefined" || !paletteCaught.live ? { target: null, selection: "", start: null, end: null, range: null } : paletteCaught;
}

//: Two of the palette's row helpers live here, not in settings-panes.js (boot): every caller
//: (the palette, Quick access, Tools and features) loads this file first, and the boot
//: scripts have no room (test_static_compression.py).
//: **A row's keycap: the way to run it without the palette.** A chord the
//: row declares by its registry name (`chord`, read from the live
//: `shortcuts` table, so a rebinding shows here as it is), the editor's own
//: rows' `keys`, and for a tab the "t" then a letter jump. A palette that only
//: performs an action teaches nobody the key for it.
function paletteKeys(match) {
  if (match.keys) return match.keys;
  if (match.chord && typeof shortcuts !== "undefined") return shortcuts[match.chord]?.keys || "";
  if (match.tab && typeof TAB_JUMP_KEYS !== "undefined") {
    const letter = Object.keys(TAB_JUMP_KEYS).find((key) => TAB_JUMP_KEYS[key] === match.tab);
    if (letter) return `T ${letter.toUpperCase()}`;
  }
  return "";
}

//: **A row's one line of what it does.** Its own `about` first; then the
//: line "Tools and features" already writes for the same place (the rows
//: share their `reveal` with `featureCatalog`, so the two lists cannot
//: describe one control two ways); then the shortcut registry's label.
function paletteAbouts() {
  const abouts = new Map();
  const catalog = featureCatalog();
  for (const group of catalog) {
    for (const item of group.items || []) {
      if (item.reveal && item.desc && !abouts.has(item.reveal)) abouts.set(item.reveal, item.about || item.desc);
    }
  }
  return abouts;
}


// --- the "everything this app does" browser ----------------------------------
// Grouped, searchable, and every entry either jumps you there or explains
// itself: the fastest way to discover features you didn't know existed.
function featureCatalog() {
  const groups = [
    { group: "Audio", items: [
      { name: "New meeting", desc: "A meeting on one page: a timed agenda, notes, decisions and who does what.", reveal: "meeting-new" },
      { name: "Wrap up a meeting", desc: "Open the last meeting's page: decisions, who does what and the next date.", reveal: "meeting-wrap" },
      { name: "Record a meeting", desc: "Record a meeting or lecture, saved as you go; written out when the Voice notes package is installed.", reveal: "meeting" },
      { name: "Voice note", desc: "A voice memo, kept in Library, Recordings.", reveal: "voice-note" },
      { name: "Dictation", desc: "Speak a note into Capture; the Voice notes package types it.", reveal: "notes-dictation" },
      { name: "Recordings", desc: "Every recording kept: play at 0.5 to 2x, the waveform, markers, trim.", reveal: "recordings" },
      { name: "Audio overview", desc: "Your notes, or a brief before a meeting, read aloud in a natural voice and saved as a recording; needs the Natural voice package.", reveal: "studio" },
      { name: "Live captions", desc: "Write what the microphone hears as you go, on this computer; run it again to stop and save a note.", act: () => toggleLiveCaptions() },
    ] },
    { group: "Capture & notes", items: [
      { name: "Capture a thought", desc: "Save anything; Atlas files it into a category and suggests tags.", reveal: "notes-capture", chord: "newNote" },
      { name: "Templates", desc: "Start a note from a prefilled shape (daily plan, project, decision, trip…).", reveal: "notes-template" },
      { name: "Improve writing", desc: "Proofread a note before saving, no model needed; rewrite or condense it with AI.", reveal: "notes-improve" },
      // A sub-tab of Notes: it was in the palette but in no row of this list of what the app can do.
      { name: "Writing room", desc: "Turn rough thoughts into a drafted note, section by section.", reveal: "writing-room" },
      { name: "Follow along", desc: "A note's numbered steps one at a time in large type, with timers for the times in them.", act: () => ensureModule.follow() },
      { name: "Sketch pad", desc: "Draw something and save it as a note with a caption.", reveal: "sketch", chord: "quickSketch" },
      { name: "Attachments", desc: "Attach files and images to any note.", reveal: "notes-attach" },
      // Beside Attachments, which is the entry a person who has files in the notebook is already reading. Asked for
      // directly: "I want an easier and more accessible way to access the ocr workspace as a proper and more central
      // feature." This browser and the command palette are the app's two answers to that, and the reader was in neither.
      { name: "OCR workspace", desc: "Open a PDF or picture beside the text read from it, page by page.", reveal: "page-reader" },
      //: The reader's own row in Settings, Packages (the target `extra-row`,
      //: which the OCR workspace's Manage and Install also go to).
      { name: "Reading engines", desc: "RapidOCR and Tesseract, which read the text in pictures, and whether each is here.", reveal: "extra-row", arg: "rapidocr" },
      { name: "Threads", desc: "Continue a thought to build a train of related notes.", reveal: "notes-thread" },
      { name: "Note links", desc: "Type [[ to point one note at another; the link works both ways.", reveal: "notes-capture" },
      { name: "Checklists", desc: "Tick items off inside a note; the dashboard tracks what is left.", reveal: "notes-checklist" },
      { name: "Private notes", desc: "Encrypt a note so it is readable only while the app is unlocked.", reveal: "notes-private" },
      { name: "Pins & tags", desc: "Pin important notes and organise with tags.", reveal: "notes-favourite" },
      //: INBOX 691: the tidying tools, each findable here: no use having them unknown.
      { name: "Tidy", desc: "Reviews with no AI: weak links, stray tags, notes without a category, duplicates, old reminders.", reveal: "tidy" },
      { name: "Specific link reasons", desc: "Name what two linked notes share, a tag, a name, a week or a sentence each, instead of “similar in meaning”.", reveal: "tidy-links" },
      { name: "Find duplicates", desc: "Notes that say much the same thing, merged into one with nothing lost.", reveal: "tidy-duplicates" },
      { name: "Manage tags", desc: "Rename, merge or remove tags across every note.", reveal: "tag-manager" },
      { name: "Filings to check", desc: "Notes Atlas filed with little certainty, each with Accept, Refile and Split.", reveal: "notes-review" },
      { name: "Bin", desc: "Deleted notes, documents, reminders, pictures, files, recordings and OCR readings are recoverable until the bin is cleared.", reveal: "recycle-bin" },
    ]},
    { group: "Ask & chat", items: [
      { name: "Ask your notes", desc: "Questions answered strictly from your own notes.", reveal: "notes-ask" },
      { name: "Chat", desc: "A full conversation with your notebook, saved and resumable.", reveal: "chat-input" },
      { name: "Attach to a message", desc: "Point a message at notes, documents, files, images or a map you already have.", reveal: "chat-attach" },
      { name: "Saved conversations", desc: "Every chat is kept, searchable, and can be picked up later.", reveal: "chat-conversations" },
      { name: "Personas", desc: "Change the voice Atlas writes in: its own, Coach, Analyst, or yours.", reveal: "settings:personas" },
      { name: "Run a skill", desc: "One-click requests like “Summarise my week”; can act on your notes.", reveal: "settings:skills" },
      { name: "Agent mode", desc: "Let Atlas use its tools, search your notes, open a page, create, tag, link and organise.", reveal: "chat-agent-mode", chord: "agentMode" },
      // The popup agent has the same capability as Chat's agent mode and is
      // reachable from every tab, which is exactly why it needs a row: a chord
      // nobody has been told about is not a feature anyone has.
      { name: "Ask from anywhere", desc: "The agent, over whatever you are working on, in any tab.", reveal: "agent-palette", chord: "askAgent" },
      { name: "What it knows about you", desc: "See, correct or forget what Atlas remembers and has learned.", reveal: "settings:memory" },
      { name: "Web search", desc: "Off by default. It goes online only when you turn it on.", reveal: "chat-web-search" },
      { name: "Export chat", desc: "Download a conversation as Markdown.", reveal: "chat-export" },
      { name: "Search relevance", desc: "How strict search by meaning is about what counts as a match.", reveal: "set-search-relevance" },
      //: Chat's answers that need no model (ai/utilities.py), named nowhere in
      //: either list, so "calculator" and "convert" found nothing (Brief 90).
      { name: "Quick answers", desc: "Sums, percentages, unit and currency conversions, dates and word counts, answered in Chat with no model.", reveal: "chat-answers" },
    ]},
    // **Documents had no rows at all**, and the editor is one of the largest
    // surfaces in the app: blocks, an outline, breadcrumbs, a spelling and
    // style check with its own dictionary, tables, properties, block links and
    // embeds, version history. Every row below opens the control it names on
    // the newest document (`revealDocument`, app.js), and with no document at
    // all it rings New document instead: a document-scoped action with no
    // document open is a row that would otherwise do nothing.
    { group: "Documents", items: [
      { name: "New document", desc: "Long-form writing in Markdown, with live formatting as you type.", reveal: "doc-new", chord: "newDocument" },
      { name: "Document templates", desc: "Start from a prefilled document instead of a blank page.", reveal: "doc-templates" },
      { name: "Code editor", desc: "A code file with highlighting, formatting and its own keys, kept beside your documents.", reveal: "doc-code" },
      { name: "Blocks and the “/” menu", desc: "Type / for headings, quotes, callouts, tables, columns and embeds.", reveal: "doc-insert" },
      { name: "Outline", desc: "Every heading as a list you can jump around by, marking where you are.", reveal: "doc-outline" },
      { name: "Breadcrumbs", desc: "The heading trail above the text says where in the document the cursor is.", reveal: "doc-crumbs" },
      { name: "Find and replace", desc: "Search the document, step through matches, replace one or all.", reveal: "doc-find" },
      { name: "Focus mode", desc: "Hide everything but the text you are writing.", reveal: "doc-focus" },
      { name: "Document properties", desc: "Title, tags and your own fields, stored as front matter at the top.", reveal: "doc-properties" },
      { name: "Tables", desc: "Build and edit Markdown tables without counting pipes.", reveal: "doc-tables" },
      { name: "Block links and embeds", desc: "Link or quote a single paragraph from anywhere, by its own short id.", reveal: "doc-insert" },
      { name: "Backlinks", desc: "What points at this document, from notes, maps, chats and other documents.", reveal: "doc-connections" },
      { name: "Spelling and style", desc: "Findings in the margin for spelling, repeated words and clumsy phrasing.", reveal: "doc-prose" },
      { name: "Your dictionary", desc: "Words you have taught it, so they stop being flagged everywhere.", reveal: "doc-dictionary" },
      { name: "Word goal", desc: "Set a target and watch the count, reading time and structure as you write.", reveal: "doc-word-goal" },
      { name: "Version history", desc: "Earlier saves of a document, with what changed, restorable, and when each part was written beside the text.", reveal: "doc-history" },
      { name: "AI edit", desc: "Rewrite, shorten, translate or review a passage, with the change reviewable before it lands.", reveal: "doc-ai" },
      { name: "Export a document", desc: "Download it as Markdown, or print it to PDF with its formatting kept.", reveal: "doc-export" },
    ]},
    // Boards and maps were in the same position as Documents: built, reached
    // from the Library's own sub-tab, and mentioned nowhere in the list of
    // what the app does. A map is a board, so the two
    // share a group rather than pretending to be separate canvases.
    { group: "Boards, maps & drawing", items: [
      { name: "New board", desc: "A whiteboard of cards, drawings, images and links you arrange yourself.", reveal: "board-new" },
      { name: "Mind maps", desc: "Topics branching from one central idea, each topic a real note.", reveal: "map-create" },
      { name: "Grow a map by keyboard", desc: "Tab adds a branch off the selected topic, Enter one beside it.", reveal: "map-keyboard" },
      { name: "Map templates", desc: "Start a map from a shape: a decision, a project, a subject to revise.", reveal: "map-templates" },
      { name: "Arrange as mind map", desc: "Re-tidy a sprawling board into a readable tree in one move.", reveal: "board-arrange" },
      { name: "Board overview", desc: "A miniature of the whole board, to see where you are and jump.", reveal: "board-overview" },
      { name: "Find a card", desc: "Search the board you are on and step through the matches.", reveal: "board-find" },
      { name: "The tool rail", desc: "Select, draw, shapes, text, links and images, grouped by what they do.", reveal: "board-tools" },
      { name: "Context bar", desc: "The properties of whatever is selected, above the selection itself.", reveal: "board-context" },
      { name: "Export a board", desc: "Save the board, or just what you selected, as an image.", reveal: "board-export" },
    ]},
    // The Library is the app's filing cabinet and had no rows either, which
    // left six sub-tabs of real surfaces undiscoverable from here.
    { group: "Library", items: [
      { name: "Everything in one place", desc: "Notes, chats, documents, files and boards in one list you can filter.", tab: "library" },
      { name: "Your documents", desc: "Every document, with its size, when you last touched it, and a preview.", reveal: "library-docs" },
      { name: "Images", desc: "Every picture in the notebook, with its caption and where it is used.", reveal: "library-images" },
      { name: "Files", desc: "PDFs and other files, with a first-page preview and what has been read from them.", reveal: "library-files" },
      { name: "Bookmarks", desc: "Bookmarks, grouped, with the page's own title and description.", reveal: "library-links" },
      { name: "Skills", desc: "The skills you can run, what each one does, and how to add your own.", reveal: "library-skills" },
      { name: "Contents", desc: "A table of contents for the whole notebook, by category and tag.", reveal: "library-contents" },
      { name: "Where a file is used", desc: "Every file says which notes, documents and boards reference it.", reveal: "library-files" },
    ]},
    { group: "Map & discovery", items: [
      { name: "Graph view", desc: "Your notes as a network of links, threads and similarity.", tab: "graph" },
      { name: "Contacts web", desc: "People as dots, a line for each way two are linked: company, tag, notes, events.", reveal: "contacts-web" }, { name: "Edit on the map", desc: "Click any item on the map to edit its text and tags there.", reveal: "graph-edit" },
      { name: "Map layouts", desc: "Web, Tree, Radial, Matrix, Timeline, Subway, or a scene in 3D: Galaxy, Brain, Islands, City, Spiral, Ocean, in the map's bar.", reveal: "graph-layout" }, { name: "Lines on the map", desc: "Main lines or all lines, and a bubble per category when zoomed out.", reveal: "graph-lines" }, { name: "Physics controls", desc: "Gravity, Spread and Link force sliders reshape the layout; Reshuffle layout deals a new one.", reveal: "graph-physics" },
      { name: "Suggestions", desc: "Links to add, disagreements, names to merge and link types, decided one by one.", reveal: "suggestions" },
      { name: "Suggested links", desc: "Atlas proposes connections between related notes.", reveal: "graph-suggest" },
      { name: "People and things", desc: "One page about any person, project or place: its notes, open items, documents, boards and what is new. Type any name.", reveal: "entities" }, { name: "Numbers you keep", desc: "A number you write down again and again, like a weight or a 5k time, as a line over time.", reveal: "kept-numbers" },
      { name: "Kinds of link", desc: "Say what a link is (Part of, Cites, your own), with its name from the other end.", reveal: "relation-types" },
      { name: "Note types", desc: "Meeting, Book, your own: a kind of note with its fields, kept at the top of each note.", reveal: "note-types" },
      { name: "Timeline", desc: "Everything you have made, in order, as a grid or a branching line.", tab: "timeline" },
      { name: "Zoom the timeline", desc: "By day, week, month or year, with a jump back to today.", reveal: "timeline-zoom" },
      { name: "Timeline bands", desc: "Group the timeline by category, tag or kind of thing.", reveal: "timeline-bands" },
      { name: "On this day", desc: "Notes you captured on this date in past months resurface.", reveal: "widget-on-this-day" },
      { name: "Related notes", desc: "See notes that mean something similar to the one you're reading.", reveal: "notes-related" },
      { name: "Find on this screen", desc: "Searches the words of whatever tab you are looking at.", reveal: "global-find", chord: "find" },
    ]},
    { group: "Plan & focus", items: [
      { name: "Reminders", desc: "Due dates with priority, repeats, snooze and notifications.", tab: "reminders" },
      { name: "Reminders in plain words", desc: "Type “call mum tomorrow evening” and Atlas schedules it.", reveal: "reminder-magic" },
      { name: "Focus timer", desc: "A ring timer with 5 to 60 minute presets or any length from 1 to 180, optional breaks, a chime at the end and today's focused minutes.", reveal: "widget-focus" },
      { name: "Digest", desc: "Your day from the notes with no AI, and an AI recap of the week on request.", reveal: "widget-digest" },
      { name: "Tensions", desc: "Find where your notes contradict each other, a decision reversed, a date that moved.", reveal: "tensions" },
      // Resurfacing had shipped on two surfaces (the sort and the widget) and
      // was named on neither list.
      { name: "Forgotten first", desc: "Sort your notes by what is slipping out of reach: old, unlinked, unopened.", reveal: "notes-forgotten" },
      { name: "Rediscover", desc: "Three faded notes a day, with the reason each one surfaced.", reveal: "widget-rediscover" },
      { name: "Loose ends", desc: "How much of the notebook is connected, and the oldest notes that are not.", reveal: "widget-orphans" },
      { name: "Unfinished", desc: "Notes with checklist items still waiting to be ticked.", reveal: "widget-unfinished" },
      { name: "Category mix", desc: "What share of your notes each category holds, as a pie.", reveal: "widget-mix" },
      { name: "Writing pace", desc: "How many words you have written each day this fortnight.", reveal: "widget-pace" },
      { name: "Activity heatmap", desc: "A year of capture activity at a glance.", reveal: "widget-heatmap" },
      { name: "The manual", desc: "Every help topic on one page, to search or print.", reveal: "manual" },
      { name: "Statistics", desc: "Your notebook, reminders and usage, counted over any stretch of days, with a box to ask it in.", reveal: "statistics" },
      { name: "This week", desc: "Notes made, words written and reminders done, against last week, and one feature not used lately.", reveal: "widget-week" },
      { name: "Streaks", desc: "How many days in a row you've captured something.", reveal: "widget-streak" },
    ]},
    { group: "Make it yours", items: [
      { name: "Theme", desc: "Light, dark, or follow your system.", reveal: "set-theme", chord: "toggleTheme" },
      { name: "New design", desc: "A preview: every page laid out afresh. The same switch puts the old one back.", reveal: "set-design" },
      { name: "Accent colour", desc: "Presets or any custom colour you like.", reveal: "set-accent" },
      { name: "Typography & density", desc: "Font, text size, and how roomy the layout feels.", reveal: "set-typography" },
      { name: "Corner rounding & glass", desc: "Tune the shape and blur of every surface.", reveal: "set-radius" },
      { name: "Animated background", desc: "Aurora, waves, rain or a place from the screensaver behind the app.", reveal: "set-background" },
      { name: "A companion on screen", desc: "A small character that keeps its own place and reacts to what you do.", reveal: "set-companion", chord: "toggleCompanion" },
      { name: "Your look", desc: "Shuffle the face drawn from your name, or choose its parts yourself.", reveal: "settings:preferences" },
      { name: "Accessibility", desc: "High-contrast mode and the Motion choice.", reveal: "set-contrast" },
      { name: "Technical names", desc: "Each thing by its technical name, with the plain one in its tooltip.", reveal: "set-names" },
      { name: "Custom CSS", desc: "For tinkerers: your own style overrides.", reveal: "set-custom-css" },
      { name: "Zoom the whole app", desc: "Ctrl with plus or minus scales every surface, and Ctrl+0 puts it back.", act: () => nudgeZoom(1) },
      { name: "Tray", desc: "Hold a few cards (notes, documents, boards, pictures) while you change page, then paste or drag them out.", act: () => $("status-tray")?.click() },
      { name: "Your own order", desc: "Drag a card, or press Alt+Up or Alt+Down on it, to set Custom order in Notes and the Library; Ctrl+C copies a card.", reveal: "notes-order" },
      { name: "Dashboard layout", desc: "Show, hide, reorder and widen widgets.", reveal: "dash-layout" },
      // Workspaces are the top-left control every tab is filtered by, and
      // nothing in either list said they existed.
      { name: "Workspaces", desc: "Keep work, study and home in separate notebooks that share one app.", reveal: "workspace-new" },
      { name: "Note templates", desc: "Edit the shapes a new note can start from, or write your own.", reveal: "settings:templates" },
    ]},
    { group: "Data & control", items: [
      { name: "Export", desc: "Download everything as JSON, Markdown or CSV, or one web page anybody can open.", reveal: "set-export" },
      { name: "Import markdown", desc: "Bring in notes from an Obsidian-style vault.", reveal: "set-import-md" },
      { name: "Backups", desc: "Snapshot your notebook and restore it later.", reveal: "set-backups" },
      { name: "Sync between computers", desc: "Over the home network or through a folder you choose; a change made on both keeps the other words in History.", reveal: "sync-group" },
      { name: "Models", desc: "Choose the chat, utility, vision and reading models, and download more.", reveal: "settings:models" },
      { name: "Search and index", desc: "The search engine, the index it builds, and how strict a match must be.", reveal: "settings:searchindex" },
      { name: "AI tool permissions", desc: "Decide exactly what Atlas is allowed to do.", reveal: "settings:tools" },
      { name: "Filing and pictures", desc: "How a new note gets its category and tags, and what happens to a picture you save.", reveal: "settings:filing" },
      { name: "Background tasks", desc: "What the app is doing in the background, and what it has finished.", reveal: "settings:tasks" },
      { name: "Packages", desc: "The optional extras (OCR, speech, vision) and whether they are installed.", reveal: "settings:extras" },
      { name: "Account & security", desc: "Change your password, and what happens when the app locks.", reveal: "settings:account" },
      { name: "Where your data went", desc: "Every connection the app made, and whether anything left this computer.", reveal: "settings:privacy" },
      { name: "Logs", desc: "What the app and the models have been doing, in plain text.", reveal: "settings:logs" },
      ...featureCatalog.restItems(),
      { name: "Command palette", desc: "Run a command or go to a place; its last row searches everything.", reveal: "palette", chord: "palette" },
      //: Brief 90: the search over everything had no line here, so Ctrl+K
      //: "find anything" found nothing (deepen72b.js).
      { name: "Find anything", desc: "One search over notes, documents, boards, files, bookmarks, reminders and chats, with filters.", reveal: "finder", chord: "findAnything" },
      { name: "Keyboard shortcuts", desc: "The full list, over any screen; change any of them in Settings.", reveal: "shortcuts", chord: "help" },
      { name: "Help", desc: "How the parts of the app fit together, in the app itself.", reveal: "settings:help" },
      { name: "Updates", desc: "Which version you are on, and whether a newer one is out.", reveal: "set-updates" },
      { name: "Welcome card", desc: "Show the first start's card again.", reveal: "onboarding" },
    ]},
    //: Each row declares where it goes (`tab`, `reveal` or `act`) and
    //: `catalogueRun` (below) makes the `run` the dialog calls, so every row
    //: lands on what it names (tests/test_catalogue_reveal.py).
  ];
  //: The popup tools (settings-panes.js `POPUP_TOOLS`) join their groups from
  //: the registry, so a new tool is listed here by adding one entry there.
  for (const tool of POPUP_TOOLS) {
    groups.find((group) => group.group === tool.group)?.items.push({ name: tool.name, desc: `${tool.about} Keys: ${tool.keys.split(" or ").map(chordLabel).join(" or ")}.`, act: tool.open });
  }
  return groups.map((group) => ({ ...group, items: group.items.map((item) => catalogueRun(item.chord && shortcutHint(item.chord) ? { ...item, about: item.desc, desc: `${item.desc} Keys: ${shortcutHint(item.chord)}.` } : item)) })); // a row with a chord says its keys as they are now
}

//: Lock and the screensaver, apart so the list above stays within its line seed.
featureCatalog.restItems = () => [
  { name: "Lock", desc: "Password-protect the app on shared devices.", act: () => lockNow() },
  { name: "Start screensaver", desc: "A quiet scene over the whole window now; any key or touch ends it.", act: () => screensaverDo("start"), chord: "screensaver" },
  { name: "View background", desc: "The animated background and the bottom bar, nothing else; Exit or any key brings the app back.", act: () => screensaverDo("view"), chord: "viewBackground" },
  { name: "Shuffle background", desc: "Another of the backgrounds you tick, now.", act: () => shuffleBackground() },
  { name: "Change background by itself", desc: "Every 15 minutes, hour or day, as set in Appearance; again turns it off.", act: () => shuffleBackground("switch") },
  { name: "Screensaver settings", desc: "Which scene, how long it waits, where it may start, and a preview.", reveal: "set-screensaver" },
  ...(window.screensaverScenes || []).map((scene) => ({ name: `Screensaver: ${scene.name}`, desc: scene.about, act: () => screensaverDo("start", scene.id) })),
];

//: A row's declaration, turned into the `run` the three lists call.
function catalogueRun(row) {
  if (typeof row.run === "function") return row;
  let run = () => {};
  if (row.reveal) run = () => revealFeature(row.reveal, row.arg);
  else if (row.tab) run = () => switchTab(row.tab);
  else if (typeof row.act === "function") run = row.act;
  return { ...row, run };
}

//: **Every palette row is in the catalogue** (audit 1031 Z3): about fifty ("Count words", "Open the bin") were
//: in the palette and not in "Tools and features". Rows the groups above have no line for (by name, or by the
//: place they reveal) join one derived group, so a command added to `paletteCommands` needs no second edit.
function featureCommandRows(groups) {
  const names = new Set();
  const places = new Map();
  for (const group of groups) {
    for (const item of group.items) {
      names.add(item.name.toLowerCase());
      if (item.reveal) places.set(`${item.reveal}:${item.arg ?? ""}`, item);
    }
  }
  const items = [];
  //: The open document's, map's and board's own commands carry a `group`; the rows
  //: that are always there do not.
  for (const row of paletteCommands().filter((r) => !r.group)) {
    const name = richPickerSplitLabel(row.label).text;
    const place = row.reveal ? `${row.reveal}:${row.arg ?? ""}` : "";
    if (names.has(name.toLowerCase())) continue;
    //: A row the list already has under another name is found by the
    //: palette's words too ("Dictate a note" finds Dictation): `also` is
    //: read by the search and not drawn.
    const held = places.get(place);
    if (held) {
      held.also = `${held.also || ""} ${name} ${row.keywords || ""}`;
      continue;
    }
    names.add(name.toLowerCase());
    items.push({ name, desc: row.about || "A command in the palette.", run: row.run });
  }
  return { group: "More commands", items };
}

//: The popup tools (settings-panes.js `POPUP_TOOLS`): Calculator and equations over the box it is handed (`{target}`; its Insert buttons write there), else on its own. The box is passed, never remembered: a default of the palette's last box sent the shortcuts dialog's and the Guide's opens to a field from an earlier palette (INBOX 1530 g).
async function popupToolMaths(caught = {}) {
  const target = popupToolMaths.box(caught.target);
  await ensureModule("replyKit");
  openCalculator("", "work", { target });
}

//: The box the palette was opened over when it takes text, focused, else null (the Insert of the calculator and the pick of the picker then go nowhere but the clipboard). By id first: `editorSurfaceKind` answers null until the Library bundle has loaded, so a palette opened over the Chat box early dropped its box and the dialog opened with no Insert.
popupToolMaths.box = (target) => {
  const fit = target?.isConnected && (target.id === "question" || target.id in EDITOR_SURFACES || (typeof editorSurfaceKind === "function" && editorSurfaceKind(target)));
  if (fit) target.focus();
  return fit ? target : null;
};

//: The picker's tab for a palette row (INBOX 1544).
popupToolMaths.glyph = (mode) => editorPickGlyph(popupToolMaths.box(paletteCaughtNow().target), null, mode);

function renderToolShortcutList(list) {
  if (!list) return;
  list.textContent = "";
  for (const tool of POPUP_TOOLS) {
    const li = document.createElement("li");
    const keys = document.createElement("span");
    keys.className = "shortcut-keys";
    for (const chord of tool.keys.split(" or ")) {
      const kbd = document.createElement("kbd");
      kbd.textContent = chord.startsWith("/") ? chord : (typeof chordLabel === "function" ? chordLabel(chord) : chord);
      keys.appendChild(kbd);
    }
    const words = document.createElement("span");
    words.textContent = tool.where;
    li.append(keys, words);
    list.appendChild(li);
  }
}

//: The palette's filter rows (a property of `paletteCommands`, not a shared name): the fastest route to "the notes I mean" without remembering the operator syntax (`paletteCommands`).
paletteCommands.filterRows = function () {
  return [
    ["ph:star Show favourites", "is:favourite"], ["ph:tag Show untagged notes", "is:untagged"],
    ["ph:lock Show private notes", "is:private"], ["ph:link Show linked notes", "is:linked"],
    ["ph:check-square Show filings to check", "is:review"],
  ].map(([label, query]) => ({
    label,
    about: `The notes list, filtered to ${query}.`,
    act: () => showNotesFilter(query),
  }));
};

//: The bell's count in words, for the palette's Open notifications row (L693).
function notificationsUnreadSaid() {
  const readAt = notificationsReadAt();
  const forced = forcedUnreadIds();
  const n = storedNotifications().filter((item) => isNotificationUnread(item, readAt, forced)).length;
  return n ? `${n} unread.` : "All caught up.";
}

//: Paper, lists brought in, notes brought back, what changed. Here: Quick access loads this file without palette-objects.
paletteCommands.keepRows = () => [
  { label: "ph:newspaper What's new", reveal: "whats-new", keywords: "whats what is new what changed changes changelog release notes latest features after update version history", about: "What changed in each version, newest first." },
  { label: "ph:printer Print the calendar", reveal: "timeline-print", keywords: "print month week day paper pdf hard copy planner wall", about: "The month, week or day on screen, on paper or as a PDF." },
  { label: "ph:printer Print the tasks", reveal: "tasks-print", keywords: "print to do list todo checklist paper pdf hard copy", about: "Notes, Tasks as a list with boxes to tick by hand." },
  { label: "ph:printer Print the reminders", reveal: "reminders-print", keywords: "print reminders list due paper pdf hard copy", about: "The reminders you see, by when they are due." },
  { label: "ph:check-square Bring in a task list", reveal: "set-import-tasks", keywords: "import todoist tasks csv to do list asana ticktick from another app", about: "A Todoist export, or any CSV with a name, a date and a project." },
  { label: "ph:clock-counter-clockwise Take one note back from a backup", reveal: "set-backups", keywords: "restore recover lost old note look inside backup previous version", about: "Look inside, in a backup’s menu, finds the note and brings it back." },
];

//: The dashboard hero's own menu (dash-hero.js), from anywhere.
paletteCommands.hero = () =>
  [
    ["ph:arrows-clockwise Write the greeting again", "writeAgain", "regenerate dashboard message new line", "A new greeting on the dashboard, in the voice it has now."],
    ["ph:mask-happy Change the greeting's voice", "openMenu", "persona dashboard message personality", "The dashboard greeting's voice, beside the greeting."],
    ["ph:clock Clock and text look", "openLook", "dashboard clock font typeface size colour seconds dial style", "How the dashboard's time, date and greeting look."],
  ].map(([label, run, keywords, about]) => ({
    label,
    keywords,
    about,
    act: async () => {
      await switchTab("dashboard");
      await ensureModule("dashHero");
      refreshAiGreeting.dressHero();
      refreshAiGreeting[run]();
    },
  }));

paletteCommands.everyday = () => [
  //: Everyday words for what lives on a note (L-general-4641).
  { label: "ph:stack Move notes to another space", keywords: "move to workspace", about: "Tick the notes, then More, Move to space.", act: () => switchTab("notes").then(() => { enterSelectMode(); hud("Tick notes, then More, Move to space"); }) },
  { label: "ph:export Share a note or copy its link", keywords: "share copy link export send", about: "A note's menu, Share and export.", act: () => switchTab("notes").then(() => hud("Open a note's menu, then Share and export")) },
  { label: "ph:list-numbers Follow along", keywords: "steps step by step recipe cook cooking repair instructions checklist timer one at a time", about: "A note's numbered steps one at a time in large type, with timers.", act: () => ensureModule.follow() },
  { label: "ph:folders Note groups", keywords: "groups gather collection set", about: "Notes you gathered by hand.", act: () => openNoteGroupsSheet() },
  { label: "ph:download-simple Export your notes", keywords: "export download my notes markdown zip json csv take out copy save everything", about: "Markdown, a website, JSON or CSV, or a full backup.", reveal: "export-notes" },
];

//: Activity's Agent runs and History tabs are rows of their own: they sat four presses deep (L-world-class-780).
function paletteCommands() {
  const [editor, board] = paletteCommands.groups();
  //: And an open map's (whiteboard-map.js, lazy for the same reason).
  if (typeof mapPaletteCommands === "function") editor.push(...mapPaletteCommands());
  //: Every row below declares where it goes (tests/test_catalogue_reveal.py) and `catalogueRun` makes its `run`;
  //: the editor's rows are commands on the document already open, so they keep their own.
  return [
    ...editor,
    ...board,
    { label: "ph:clipboard Go to Dashboard", tab: "dashboard", about: "Today at a glance: recent notes, reminders and widgets." },
    { label: "ph:clipboard-text Copy diagnostics", about: "Lag and errors as text. No note text.", act: () => ensureModule("diagnostics").then(() => diagCopy()) },
    { label: "ph:magnifying-glass-plus Zoom in", about: "Make everything in the app a step larger.", act: () => nudgeZoom(1) },
    { label: "ph:magnifying-glass-minus Zoom out", about: "Make everything in the app a step smaller.", act: () => nudgeZoom(-1) },
    { label: "ph:arrow-counter-clockwise Reset zoom to 100%", about: "Back to the size the app was drawn at.", act: () => { setZoom(100); hud("Zoom 100%"); } },
    { label: "ph:note Go to Notes", tab: "notes", about: "Every note, with capture, filters and the reading pane." },
    { label: "ph:chat-circle Go to Chat", tab: "chat", about: "A conversation with your notebook, saved as you go." },
    { label: "ph:graph Go to Graph", tab: "graph", about: "Your notes as a map of what links to what." },
    { label: "ph:file-text Go to Documents", tab: "documents", about: "Long-form writing, with blocks, an outline and history." },
    //: Two tabs the palette could not reach. The Library holds six sub-tabs of
    //: real surfaces (documents, images, files, links, skills, contents) and
    //: the Timeline is a top-level tab, and neither had a command: a jump list
    //: missing two of the seven places you can be is the one kind of gap that
    //: teaches people not to use it.
    { label: "ph:books Go to Library", tab: "library", about: "Documents, images, files, links, skills and boards." },
    { label: "ph:clock-counter-clockwise Go to Timeline", tab: "timeline", about: "Everything you have written, by the day it happened." },
    { label: "ph:calendar-blank Calendar", keywords: "month week day agenda birthdays", about: "A month, a week or a day, on the Timeline: what is due, birthdays and holidays.", reveal: "timeline-calendar" }, { label: "ph:alarm Go to Reminders", tab: "reminders", about: "What is due, and what you asked to be told about." },
    // Features reachable *only* from inside one surface are exactly the ones a
    // palette has to carry, or they are found by accident or not at all.
    // The inbox is a sheet; the board's overview and find bar live on a
    // board you have to be on already.
    { label: "ph:tray Suggestions: links, disagreements, names and link types", reveal: "suggestions" },
    { label: "ph:users People and things in my notes", reveal: "entities" }, { label: "ph:hash Numbers I keep in my notes", reveal: "kept-numbers" },
    { label: "ph:tag Kinds of link: Part of, Cites and your own", reveal: "relation-types" },
    { label: "ph:list-bullets Note types: Meeting, Book and their fields", reveal: "note-types" },
    { label: "ph:scales Tensions: find where I disagreed with myself", reveal: "tensions" },
    //: Atlas is a surface with no tab of its own, which is exactly what a
    //: command palette is for (INBOX 224).
    //: The row wears Atlas's own face rather than a glyph (the owner: "find
    //: anything search" should have the avatar too), see `renderPalette`.
    { label: "Ask Atlas about the app", mark: "atlas", reveal: "atlas-help", chord: "askAtlas" },
    //: A companion that went somewhere it cannot be reached (INBOX 426 k).
    { label: "ph:arrow-counter-clockwise Call the companion back", about: "Bring the companion back to its corner of the window.", act: () => nameMarkBuddyCallBack() },
    //: Both did nothing at all unless a board was already on screen: the
    //: palette opens from every tab, and the two functions act on the board
    //: that is open. The reveal opens one first (the newest), and with no
    //: board at all rings the button that makes one.
    { label: "ph:map-trifold Board overview", reveal: "board-overview", about: "The whole board at once, to jump to any part of it." },
    { label: "ph:magnifying-glass Find on this board", reveal: "board-find", about: "Search the open board's cards, text and labels; Ctrl+H replaces." },
    //: Capture is a sub-tab of Notes: focusing its box while another was showing did nothing.
    { label: "ph:pencil-simple New note", reveal: "notes-capture", chord: "newNote" },
    //: Every chord is in the palette or says why it cannot be (tests/test_consistency_contract.py).
    { label: "ph:calendar-check Open today's note", reveal: "todays-note", chord: "todaysNote", about: "Today's page, or a new one titled with the day." },
    { label: "ph:lightning Quick note", about: "A note saved without leaving this page.", chord: "quickNote", act: () => openQuickNote() },
    { label: "ph:clipboard-text Paste as a note", about: "What you copied, saved as a new note.", chord: "pasteNote", act: () => pasteClipboardAsNote() },
    { label: "ph:file-text New document", reveal: "doc-new", chord: "newDocument" },
    { label: "ph:calendar-plus Import a calendar (.ics)", keywords: "ics calendar import events outlook google apple reminders file", about: "Events from another calendar become reminders, with Undo.", reveal: "reminders-import-ics" }, { label: "ph:calendar-blank Export reminders to a calendar (.ics)", keywords: "ics calendar export download events", about: "Every open reminder in this space, one file.", reveal: "reminders-export-ics" }, { label: "ph:clock-counter-clockwise Restore a full backup", keywords: "restore backup recover bundle zip everything back", about: "Bring back a whole notebook from a backup file.", reveal: "restore-bundle" }, { label: "ph:power Start with the computer", keywords: "startup autostart boot login sign in launch automatically", about: "Run in the background when you sign in, so reminders ring.", reveal: "start-with" }, { label: "ph:text-aa Text size", keywords: "font size bigger smaller larger zoom accessibility", about: "How big the app's words are drawn.", reveal: "text-size" }, { label: "ph:upload-simple Upload a file", keywords: "add picture image photo pdf video import library", about: "A picture, a PDF or any file, added to your Library.", act: () => ensureModule("libraryAdd").then(() => addLibraryFiles.pick()) },
    { label: "ph:flow-arrow New diagram", about: "A flowchart, sequence, mind map or timeline built from blocks.", act: () => lazyScript("/js/documents-mermaid.js").then(() => diagramModel.door({ doc: true })) },
    { label: "ph:code New code file", act: () => ensureModule("library").then(() => LIBRARY_CREATE_BY_KIND.code.run()) },
    { label: "ph:sparkle Write a note from rough thoughts", reveal: "writing-room", keywords: "writing room desk draft" },
    { label: "ph:chat-circle New chat", reveal: "chat-new", chord: "newChat" }, { label: "ph:download-simple Save chat", act: () => chatCopyDoor("save"), keywords: "save chat conversation transcript export file markdown text", about: "The whole chat as a Markdown or text file." },
    { label: "ph:ghost Private chat", reveal: "chat-private", about: "A chat that is not saved or remembered." }, { label: "ph:copy Copy chat", act: () => chatCopyDoor("copy"), keywords: "copy chat conversation transcript thinking sources clipboard", about: "The whole chat, with thinking and sources if you keep them ticked." },
    // The popup agent (Ctrl+Shift+A) is Chat's tool-calling agent, reachable from anywhere but
    // only by knowing its chord; this "what can I do here" list is where it belongs.
    { label: "ph:strategy Ask the agent anything", reveal: "agent-palette", chord: "askAgent" },
    { label: "ph:scribble-loop New sketch", reveal: "sketch", chord: "quickSketch", keywords: "quick sketch draw drawing keep note save picture", about: "Draw something and keep it as a note." },
    { label: "ph:users-three New meeting", reveal: "meeting-new", about: "Agenda, notes, decisions and action items." }, // a command, not a search (INBOX 644 and 666)
    { label: "ph:calendar-check Plan today", reveal: "plan-today", keywords: "plan my day schedule fit in tasks free time morning", about: "Today by the hour, with what is waiting beside it." },
    { label: "ph:checks Wrap up a meeting", reveal: "meeting-wrap", keywords: "decisions tasks action items next meeting finish end minutes", about: "The last meeting's decisions, tasks and next date, saved at once." },
    {
      // Reachable from anywhere, which is the point. Asked for directly: "I
      // would also like the meeting notes popup to be expanded as a proper
      // feature with more capabilities and expansion which is also accessible
      // throughout the app, not just from the dashboard." A recording is
      // started the moment a meeting starts, and "go to the Dashboard first"
      // is exactly the friction that means it does not get started at all.
      label: "ph:microphone Record a meeting or lecture",
      reveal: "meeting",
      chord: "recordMeeting",
    },
    { label: "ph:microphone Voice note", reveal: "voice-note" },
    { label: "ph:microphone Dictate a note", reveal: "notes-dictation" },
    { label: "ph:microphone Recordings", reveal: "recordings" },
    { label: "ph:arrows-clockwise Sync between computers", reveal: "sync-group", keywords: "sync folder usb syncthing two computers merge devices pair network", about: "Keep two computers level, over the home network or through a folder." },
    { label: "ph:waveform Make an audio overview", reveal: "studio", about: "Your notes read aloud in a natural voice, saved as a recording." },
    {
      // The same ask about the page reader, in the same words: "I want an
      // easier and more accessible way to access the ocr workspace as a proper
      // and more central feature." It had four doors and every one of them
      // started from a file you had already found, which is no answer to "I
      // want to read something". `openPageReader` (library.js) opens it on what
      // you were last reading, else your newest readable file; the decision and
      // what was deliberately left out is in UI_MODERNISATION_PLAN.md, "how
      // the page reader is reached".
      //: "OCR" in the words (the owner, 2026-10-10: searching "ocr" in the
      //: palette, Find anything and Quick access's list found nothing).
      label: "ph:scan OCR workspace: read a document or image",
      reveal: "page-reader",
    },
    {
      // Asked for directly: "add creating a new board to the command
      // palette and tools and features as well", the only way in before
      // this was the Add button inside the whiteboard's own board-picker
      // panel, unreachable without already being on that tab.
      label: "ph:folders New whiteboard board",
      reveal: "board-create",
      about: "A blank board for cards, drawings, images and links.",
    },
    {
      //: The Library's New, Mind map, from anywhere: Untitled map N, its
      //: root in edit (MINDMAP_PLAN 15, rows 1 and 2).
      label: "ph:tree-structure New mind map",
      reveal: "map-create",
    },
    //: The Library's sub-tabs, as commands. These are the two halves of the
    //: file gallery, and getting to either meant three clicks through a tab
    //: and a sub-tab strip that scrolls on a narrow window.
    { label: "ph:image Browse images", reveal: "library-images" },
    { label: "ph:paperclip Browse files", reveal: "library-files" },
    //: Named as the Library's tab names it (reach.js, L-world-class-132: "Library >
    //: Bookmarks" had no command, the row said "links").
    { label: "ph:bookmark-simple Browse bookmarks", reveal: "library-links", keywords: "links saved pages" },
    { label: "ph:folders Browse boards and maps", reveal: "library-boards", keywords: "boards whiteboards maps mind maps library gallery", about: "Every board and mind map, in the Library." },
    { label: "ph:microphone Browse recordings", reveal: "library-recordings", keywords: "recordings audio meetings library", about: "Every recording, in the Library." },
    { label: "ph:address-book Browse contacts", reveal: "library-contacts", keywords: "contacts people address book phone email library", about: "The people you keep records of, in the Library." },
    { label: "ph:graph See the contacts web", reveal: "contacts-web", keywords: "contacts people connections web graph links who knows network", about: "The map of how the people you keep are linked." }, { label: "ph:address-book New contact", reveal: "contact-new", keywords: "contact person add address book", about: "Keep a person's details and a log of what happened." },
    { label: "ph:lightning Browse skills", reveal: "library-skills", keywords: "skills library run", about: "The skills you can run, in the Library." },
    { label: "ph:list-bullets Library contents", reveal: "library-contents", keywords: "contents table category tag library", about: "A table of contents for the whole notebook." },
    {
      //: The whole list of what the app can do, from the list of what the app
      //: can do: the features browser was reachable from a dashboard button
      //: and nowhere else, and it is the answer to "what was that thing
      //: called", which is exactly the question the palette is opened with.
      label: "ph:compass Tools and features",
      reveal: "features",
      about: "Everything the app can do, a line each, and where it is.",
    },
    {
      //: Resurfacing shipped as a sort and a widget and was named in neither
      //: list. The sort is the half a person can act on: it re-ranks the notes
      //: they are already looking at by what is slipping out of reach.
      label: "ph:hourglass Show forgotten notes first",
      reveal: "notes-forgotten",
    },
    {
      //: The word list the document spelling check reads, which is otherwise
      //: only reachable from inside a suggestion popup on a flagged word, so
      //: "what have I taught it" had no door at all.
      label: "ph:book-bookmark Words you have taught it",
      reveal: "doc-dictionary",
    },
    {
      //: Ctrl+F is bound globally (`openGlobalFind`) and the palette is where
      //: a person looks for a key they have forgotten.
      label: "ph:magnifying-glass Find on this screen",
      reveal: "global-find",
      chord: "find",
    },
    {
      //: Workspaces filter every tab in the app from one control in the top
      //: left, and nothing in the palette mentioned them.
      label: "ph:folders New workspace",
      reveal: "workspace-new",
    },
    { label: "ph:pencil-simple Rename space", reveal: "space-rename", keywords: "workspace name icon private edit", about: "Change this space's name, icon or privacy." },
    { label: "ph:stack Board layers", reveal: "board-layers", keywords: "order front back paint sidebar", about: "The open board's layers: what sits in front, hide and lock." },
    { label: "ph:globe Browse the web in Chat", reveal: "chat-web-search", keywords: "web search online internet turn on off", about: "Chat's Web switch: search the web here, opt-in." },
    // Filters as commands: the fastest route to "the notes I mean", no operator syntax to remember.
    ...paletteCommands.filterRows(),
    { label: "ph:trash Open the bin", reveal: "library-bin", keywords: "bin trash deleted binned restore recover", about: "Everything you threw away, in the Library, ready to restore." }, //: UX-08: places Ctrl+K could not reach (tests/test_palette_synonyms.py).
    { label: "ph:archive Archived notes", reveal: "library-archived", keywords: "archive archived shelved hidden put away", about: "Notes you archived, in the Library, out of the notes list." },
    { label: "ph:question Questions your notes ask", reveal: "notes-questions", keywords: "questions open questions", about: "The open questions found in your notes." },
    { label: "ph:check-square Tasks in your notes", reveal: "notes-tasks", keywords: "tasks to do todo checklist sub-tasks projects someday", about: "Every checklist line of your notes in one list, by project." },
    { label: "ph:handshake Promises in your notes", reveal: "notes-promises", keywords: "promises owe owed waiting on borrowed lent said I would follow up commitments people", about: "What you owe people and what they owe you, read from your notes." },
    { label: "ph:list-checks Still open", reveal: "still-open", keywords: "loose ends open loops unfinished outstanding pending everything to do late waiting", about: "Every task, promise, question and late reminder in one list." },
    { label: "ph:target Goals and lists", reveal: "notes-goals", keywords: "goals lists checklist shopping packing progress", about: "Goals with steps and progress, and lists you tick off." },
    { label: "ph:chat-text Ask your notes", reveal: "notes-ask", keywords: "ask question answer search my notes", about: "An answer quoted from your own notes, with or without a model." },
    { label: "ph:question Ask the Guide", reveal: "atlas-help", keywords: "guide help how do i how does where is question", about: "Ask how anything in the app works, or what your notes say." }, //: "guide" found the tour (CHAT_PLAN 9 row 3)
    //: The tour's third door (the e2e flow pass): the Dashboard's first-run
    //: tile and Settings, Help were the only two (tests/test_palette_synonyms.py).
    { label: "ph:compass Take the guided tour", keywords: "tour walkthrough guide how to start show me around", about: "A short walk round the app, pointing at the real controls.", act: () => openTour("basics") },
    //: INBOX 1304: Get started, hidden or done, comes back from the palette too.
    { label: "ph:list-checks Show first steps", keywords: "unhide get started", act: () => lazyScript("/js/first-run.js").then(() => getStartedShow()) },
    { label: "ph:arrow-u-up-left Undo", keywords: "undo take back revert", about: "Undo the last change, wherever it was made.", chord: "undo", act: () => performUndo() },
    { label: "ph:arrow-u-up-right Redo", keywords: "redo", about: "Do again what Undo took back.", chord: "redo", act: () => performRedo() },
    {
      label: "ph:magnifying-glass What can I type in the filter?",
      reveal: "notes-filter-help",
      about: "The words the notes filter understands, like is:favourite.",
    },
    { label: "ph:gear Settings, Models", reveal: "settings:models", about: "Which local model answers, and where it runs." },
    { label: "ph:mask-happy Settings, Personas", reveal: "settings:personas" },
    { label: "ph:lightning Settings, Skills", reveal: "settings:skills" },
    { label: "ph:toolbox Settings, Tools it can use", reveal: "settings:tools" },
    { label: "ph:palette Settings, Appearance", reveal: "settings:appearance", keywords: "theme colour color accent font text size look", about: "The look, the accent colour, the glass and the text size." },
    { label: "ph:user-circle Settings, Profile", reveal: "settings:preferences", about: "Your name, and what the app knows to call you." },
    { label: "ph:sliders Settings, General", reveal: "settings:general", keywords: "recycle bin auto-clear chat history notifications", chord: "settings" },
    { label: "ph:floppy-disk Settings, Import & export", reveal: "settings:data", keywords: "backup backups restore import export data", about: "Bring notes in, take everything out, and back up." },
    { label: "ph:brain Settings, What it knows about you", reveal: "settings:memory", keywords: "what it remembers memory preference standing instruction forget everything privacy", about: "All it remembers or has learned, to correct, stop or forget." },
    { label: "ph:file-dashed Settings, Templates", reveal: "settings:templates", about: "The shapes a new note or document can start from." },
    { label: "ph:shield-check Settings, Account & security", reveal: "settings:account", keywords: "recovery key forgot forgotten password reset", about: "The password, the lock and when it asks for it." },
    { label: "ph:globe-hemisphere-west Settings, Privacy", reveal: "settings:privacy", about: "What has connected to the internet, and what can." },
    { label: "ph:folder-simple Settings, Filing and pictures", reveal: "settings:filing", keywords: "filing notes style category tags ask when unsure captions background tasks", about: "How new notes are filed, and what happens to pictures." },
    { label: "ph:list-checks Settings, Background tasks", reveal: "settings:tasks", about: "What the app is working on while you write." },
    { label: "ph:magnifying-glass Settings, Search and index", reveal: "settings:searchindex", keywords: "reindex rebuild strict match relevance engine", about: "The search engine, the index it builds, and how strict a match must be." },
    { label: "ph:currency-circle-dollar Update exchange rates", keywords: "currency rates exchange euro dollar pound convert european central bank refresh", about: "Gets the European Central Bank's daily rates, once. Rates you typed are kept.", act: () => ensureModule("settingsControls").then(() => showSettingsSection.updateCurrencyRates()) },
    { label: "ph:lightbulb Learned from your notes", was: "what it learned", reveal: "learned-from-notes", keywords: "learned facts forget clear check", about: "What the app picked up from your notes, to check or clear." },
    { label: "ph:student Learned from you", was: "adapt to me", reveal: "learned-from-you", keywords: "adapt to me learned habits reset", about: "What the app learned from how you work, to edit or reset." },
    { label: "ph:globe Settings, Web search", reveal: "settings:websearch", keywords: "searxng online internet", about: "Whether answers may search the web, and through which engine." },
    { label: "ph:heartbeat Health", reveal: "settings:about", keywords: "integrity check last backup last error data folder size status storage disk space files", about: "How the notebook is: last backup, last error, what is running, size, integrity." },
    { label: "ph:chart-bar Statistics", quick: "statistics", keywords: "stats numbers counts usage what you use week review growth", about: "Your notebook, reminders and usage, counted over any stretch of days, with a box to ask it in.", act: () => openStatistics() },
    ...paletteCommands.hero(), { label: "ph:sliders-horizontal Customise the dashboard", keywords: "customize quick access tiles arrange layout highlights", about: "Add, remove and reorder the Quick access tiles.", reveal: "dash-customise" },
    { label: "ph:book-open-text Open the manual", reveal: "manual" },
    //: The small tools (Brief 89, UI_MODERNISATION utilities rows 2 to 4):
    //: "timer 10 minutes" and "insert template ..." also build rows from the words (`utilityPaletteRows`, app-palette.js).
    ...POPUP_TOOLS.map((t) => ({ label: `${t.icon} ${t.name}`, keywords: t.keywords, about: t.about, keys: t.keys, quick: `tool-${t.id}`, act: () => t.open(paletteCaughtNow().target) })),
    //: The picker's three tabs, each its own row (INBOX 1544): a pick goes into the box the palette was opened over, or is copied.
    { label: "ph:smiley Emoji", keywords: "emoji emoticon smiley sticker kaomoji face insert", about: "Pick an emoji; it goes where you were writing, or is copied.", keys: "Ctrl+;", act: () => popupToolMaths.glyph("emoji") },
    { label: "ph:shapes Icons", keywords: "icon icons glyph phosphor insert shortcode", about: "Pick an icon; it goes where you were writing as :ph-name:, or is copied.", keys: "Ctrl+Shift+;", act: () => popupToolMaths.glyph("icon") },
    { label: "ph:pi Symbols", keywords: "symbol symbols arrow greek currency euro degree copyright maths character insert", about: "Arrows, maths, Greek, currency and writing marks; one goes where you were writing, or is copied.", keys: "Ctrl+'", act: () => popupToolMaths.glyph("symbol") },
    //: Over a note, Chat or a board's text; an open document has its own "Insert an equation" row (docPaletteCommands), so this one steps aside there.
    ...(editor.some((c) => /equation/i.test(c.label)) ? [] : [{ label: "ph:function Insert equation", keywords: "equation formula maths math latex fraction root integral matrix insert write", about: "The equation editor, over the box you were writing in: Insert puts it there as TeX, or Copy takes it.", keys: "Alt+=", act: () => openMathEditor({ target: popupToolMaths.box(paletteCaughtNow().target) }) }]),
    //: A list with ticks on screen (L-ui-modernisation-25): the three keys navigation.js answers, as palette rows, through the same scope.
    ...(openSelectionScope() ? [
      { label: "ph:checks Select all in this list", keywords: "select all tick every row batch", about: "Ticks every row of the list on screen.", keys: "Ctrl+A", act: () => openSelectionScope()?.selectAll() },
      { label: "ph:x-square Clear the selection", keywords: "deselect untick clear selection none", about: "Unticks every row.", keys: "Esc", act: () => openSelectionScope()?.clear() },
      { label: "ph:trash Delete what is selected", keywords: "delete remove selected ticked rows bin", about: "The ticked rows, with the same confirm or Undo as the bar's Delete.", keys: "Delete", act: () => openSelectionScope()?.remove() },
    ] : []),
    ...paletteCommands.captureRows(editor), ...paletteCommands.keepRows(),
    { label: "ph:text-aa Count words", keywords: "word count characters letters reading time selection length", about: "Words, characters and reading time of the selected text, or of the editor.", act: () => { const caught = { ...paletteCaughtNow() }; ensureModule("utilities").then(() => countSelection(caught)); } },
    { label: "ph:cards Review due cards", keywords: "review spaced repetition flashcards study quiz due memory", about: "Cards from your notes, asked again just before you would forget them.", act: () => ensureModule("utilities").then(() => ensureModule.review()) },
    { label: "ph:scales Compare two models blind", keywords: "blind ab compare models vote which answer better benchmark", about: "Two of your models answer one prompt as A and B; vote, then see who was who.", act: () => ensureModule("modelBench").then(() => ensureModule.blindCompare()) },
    { label: "ph:cpu Local engine llama-server", keywords: "llama.cpp llama-server gguf engine download run model server", about: "Download llama.cpp's server once and run it on this computer.", act: () => ensureModule("modelBench").then(() => ensureModule.llamaEngine()) },
    { label: "ph:translate Translate this", keywords: "translate translation spanish french german italian portuguese language offline selection passage", about: "The selected passage into another language, offline (a package).", act: () => { const caught = { ...paletteCaughtNow() }; ensureModule("translate").then(() => translateCaught(caught)); } },
    { label: "ph:activity Activity", keywords: "running jobs stop background model unload memory agent runs", about: "Every job running now, with Stop, and the agent's runs.", act: () => openActivity("running") },
    { label: "ph:activity Activity, Agent runs", keywords: "agent runs plans steps past tasks", about: "The agent's runs this session, step by step.", act: () => openActivity("runs") },
    { label: "ph:clock-counter-clockwise Activity, History", keywords: "history finished jobs past background done", about: "Every run since the app started.", act: () => openActivity("history") },
    { label: "ph:stop-circle Stop the model", keywords: "unload free memory model stop generating", about: "Stop any answer and unload the model from memory.", act: () => ensureModule("activity").then(() => window.stopActivityModel()) },
    { label: "ph:package Settings, Packages", reveal: "settings:extras", about: "Optional parts: speech, reading pages, better search." },
    { label: "ph:tree-evergreen Settings, Logs", reveal: "settings:logs", about: "What happened, for when something did not work." },
    { label: "ph:question Settings, Help", reveal: "settings:help", about: "How the app works, a section at a time." },
    { label: "ph:info Settings, About", reveal: "settings:about", about: "The version you have and whether a newer one exists." },
    { label: "ph:archive Back up now", keywords: "backup snapshot save a copy", about: "Save a copy of the whole notebook, now.", act: () => { openSettingsModal("data"); backupNow(); } },
    { label: "ph:export Export markdown", about: "Every note as a Markdown file, in one download.", act: () => downloadExport("markdown") },
    { label: "ph:globe Save notes as a web page", keywords: "export html website share publish browser", about: "Every note in one page that opens in any browser.", act: () => saveWebCopy() },
    { label: "ph:palette Appearance panel", keywords: "pop out theme colour text font layout background art motion peek look panel", about: "Every look setting in a panel beside the app.", act: () => openAppearancePanel() },
    { label: "ph:arrows-out Toggle full screen", keywords: "fullscreen maximise window f11", about: "The whole window fills the screen, and back (F11 outside the editor).", act: () => appFullscreen.toggle() },
    { label: "ph:circle-half Toggle light/dark", keywords: "theme dark mode light mode night", names: ["dark", "dark mode", "light", "light mode"], chord: "toggleTheme", act: toggleTheme },
    //: INBOX 430: also in Find anything; the row says which it will do, since this list is built per query.
    { label: nameMarkBuddyShowing() ? "ph:eye-slash Hide companion" : "ph:person-simple Show companion", chord: "toggleCompanion", act: () => nameMarkBuddyToggle(), keywords: "companion atlas character" },
    ...(nameMarkBuddyShowing() ? [{ label: "ph:crosshair Focus companion", keywords: "companion atlas keyboard tab reach arrow keys menu", about: "Put the keyboard on it: arrow keys move it, Enter says hello, Shift+F10 opens its menu.", act: () => setTimeout(() => document.querySelector("#nm-buddy .nm-buddy-face")?.focus(), 150) }] : []),
    { label: "ph:keyboard Keyboard shortcuts", reveal: "shortcuts", chord: "help", keywords: "bold italic underline heading formatting keys" }, ...paletteCommands.everyday(),
    //: INBOX 896: the status bar's wifi icon, by name, from anywhere.
    { label: "ph:wifi-high Other devices", keywords: "lan network wifi phone open close trusted networks address", about: "Whether a phone on this network can open the app, with the switch and the trusted networks.", chord: "lanPanel", act: () => openLanPanel() },
    { label: "ph:arrow-left Go back", about: "To the page or view you were on before.", chord: "navigateBack", act: () => stepTabHistory(-1) },
    { label: "ph:arrow-right Go forward", about: "Forward again, after going back.", chord: "navigateForward", act: () => stepTabHistory(1) },
    { label: "ph:arrows-clockwise Reload the app", about: "Fetches fresh files first, so the newest version loads.", chord: "forceReload", act: () => forceReloadApp() },
    //: The one way in to private notes was a chip on a card (audit 1031 N49).
    { label: "ph:lock-key Unlock private notes", keywords: "unlock private notes vault password open", about: "Enter your password to read your private notes.", act: () => unlockPrivateNotes() },
    ...paletteCommands.restRows(),
    { label: "ph:clock-counter-clockwise Where you left off", keywords: "unsaved typed draft recent resume pick up", about: "Every box that holds words you typed and have not saved, one press to jump back to it.", act: () => typedWords("open") },
    //: The top bar's other controls, so each is in the palette too (ledger 1410).
    { label: "ph:gear Open Settings", chord: "settings", act: () => openSettingsModal() },
    { label: "ph:bell Open notifications", keywords: "bell unread", about: notificationsUnreadSaid(), act: () => openNotifications() },
    { label: "ph:circles-four Switch space", act: () => $("space-switcher-btn")?.click() },
    { label: "ph:shield-check Privacy record", keywords: "local offline online chip what left this device", about: "What has and has not left this device.", act: () => openSettingsModal("privacy") },
    { label: "ph:pulse What Atlas is doing", keywords: "ai status dot model busy idle", about: "The status dot: what the model is doing right now.", act: () => $("ai-status")?.click() },
    { label: "ph:power Quit Tessellate", act: () => quitApp() },
  ].map(catalogueRun);
}
//: The open document's, map's and board's own commands, split from `paletteCommands`.
paletteCommands.groups = () => {
  //: **The documents editor's own commands, at the top, while one is open**
  //: (DOCUMENTS_PLAN Phase 4 item 4). The plan named `Ctrl+K` for an editor
  //: palette of its own, which is the chord this one already has: two
  //: palettes on one key is the collision the agent palette's comment records
  //: being caught twice. So the editor contributes a group here instead, and
  //: `docPaletteCommands` (documents.js) returns nothing at all unless the
  //: Documents tab is showing with a document in it. Guarded by `typeof`
  //: because that file is in the Library's lazy bundle and the palette opens
  //: from every tab, including before it has ever been fetched.
  const editor = typeof docPaletteCommands === "function" ? docPaletteCommands() : [];
  //: The open board's commands, the same way (FEAT-11, whiteboard-commands.js):
  //: nothing unless a board is on screen, which needs the bundle in.
  const board = typeof wbPaletteCommands === "function" ? wbPaletteCommands() : [];
  return [editor, board];
};

//: The rows that bring words in by ear or by paste (libr-1011 1220, L-general-704, L-general-708), apart from `paletteCommands` so it stays within its line seed.
paletteCommands.captureRows = function (editor) {
  return [
    { label: "ph:quotes Paste a highlight", about: "A passage with its address and title, saved as a quote note.", keywords: "paste highlight quote passage source url clipping cite", act: () => pasteHighlight() },
    //: With no document open the editor's own "Cite a source" row is absent; this one says where citing is.
    ...(editor.some((c) => /cite a source/i.test(c.label)) ? [] : [{ label: "ph:quotes Cite a source", keywords: "citation reference bibliography harvard apa mla", about: "Open a document, then press References.", act: () => switchTab("documents") }]),
    { label: "ph:microphone Record a thought", quick: "record-thought", keywords: "record thought voice note speak dictate say microphone quick idea transcribe", about: "Say it, and it is written down and filed as a note, on this computer. Run it again to stop.", act: () => recordThought() },
    { label: "ph:closed-captioning Live captions", quick: "captions", keywords: "live captions subtitles transcribe speech microphone listen real time stop", about: "Write what the microphone hears as you go, on this computer. Run it again to stop and save a note.", act: () => toggleLiveCaptions() },
  ];
};

//: Lock, and the screensaver's two rows beside it, first for the words people use for it (`was`; the owner asked for it by name).
paletteCommands.restRows = function () {
  const was = ["screensaver", "screen saver", "lock screen picture", "lock screen scene"];
  return [
    //: The margin reader loads with the editors: before it is here there is no note to go to.
    { label: "ph:notepad Go to the earlier note", keywords: "margin whisper reader related notes beside writing", about: "To the note beside what you are writing, and back.", chord: "marginNote", act: () => (globalThis.marginGo ? marginGo() : toast("No earlier note beside this paragraph.", "info")) },
    { label: "ph:lock Lock Tessellate", about: "Close the notebook until the password is typed again.", act: lockNow },
    { label: "ph:moon-stars Start screensaver", quick: "screensaver", was, keywords: "screen saver lock picture companion home clock idle rest night", about: "A quiet scene over the whole window; any key or touch ends it.", chord: "screensaver", act: () => screensaverDo("start") },
    { label: "ph:frame-corners View background", keywords: "animated background art wallpaper alone only without ui interface hide everything clean full screen see zen relax enjoy", about: "The background and the bottom bar, nothing else; Exit or any key brings the app back.", chord: "viewBackground", act: () => screensaverDo("view") },
    { label: "ph:shuffle Shuffle background", keywords: "animated background art wallpaper next another random change different now", about: "Another of the backgrounds ticked in Settings, now.", act: () => shuffleBackground() },
    { label: "ph:clock-clockwise Change background by itself", keywords: "animated background art wallpaper rotate slideshow cycle shuffle timer on off automatic", about: "On, it moves between the ones ticked in Settings; again keeps the one showing.", act: () => shuffleBackground("switch") },
    { label: "ph:sliders-horizontal Screensaver settings", was, keywords: "screen saver lock picture scene wait idle minutes dim preview", about: "Which scene, how long it waits and where it may start, with a preview.", reveal: "set-screensaver" },
    ...(window.screensaverScenes || []).map((scene) => ({ label: `ph:image Screensaver: ${scene.name}`, keywords: `scene lock picture ${scene.group === "saver" ? "battery saver" : scene.group}`, about: scene.about, act: () => screensaverDo("start", scene.id) })),
  ];
};

//: **Quick access** (INBOX 461; the owner of the Start something row: "make
//: this a quick access section ... what is there can be default"). Up to
//: `QUICK_ACCESS_MAX` tiles, the same five as before until the person
//: arranges them. A tile is one of `QUICK_START` or a command from the
//: palette's own registry (`paletteCommands`, below): any row that
//: declares a `tab` or `reveal` has a stable key (`tab:x`, `reveal:x`) and the
//: one line it already says about itself, so nothing here is a second list of
//: what the app can do. A key that no longer names a command is dropped, and a
//: list that resolves to nothing is the default five.
function quickCatalogue(only = null) {
  const out = new Map();
  const abouts = paletteAbouts();
  let rows = [];
  try {
    rows = paletteCommands();
  } catch {
    // A command that cannot be built must not take the dashboard with it.
  }
  for (const row of rows) {
    //: A row that is an act (no tab, no reveal) is a tile only when it says so
    //: with `quick`, a short stable name: Live captions is one (libr-1011 1220).
    const key = row.keys && !row.quick ? "" : row.tab ? `tab:${row.tab}` : row.reveal ? `reveal:${row.reveal}` : row.quick ? `act:${row.quick}` : "";
    //: `only`: the ids a caller will look up. The parts of the other ~300 rows are skipped (5 to 19 ms at 4x
    //: on every return to the dashboard, which asked for five tiles; INBOX 1778 d).
    if (only && !only.has(key)) continue;
    const parts = key && paletteRowParts(row, abouts);
    if (parts && parts.about && !out.has(key)) out.set(key, { id: key, icon: parts.icon.replace(/^(ph:)?/, "ph:"), label: parts.label, hint: parts.about, run: row.run });
  }
  return out;
}

function quickAccessItems(saved, catalogue) {
  const links = [];
  for (const id of Array.isArray(saved) ? saved : []) {
    const link = QUICK_START.find((l) => l.id === id) || catalogue.get(id);
    if (link && !links.includes(link)) links.push(link);
  }
  return (links.length ? links : QUICK_START).slice(0, QUICK_ACCESS_MAX);
}

function quickAccessCurrent() {
  const saved = prefsCache?.dashboard_quick_access;
  return quickAccessItems(saved, quickCatalogue(new Set(Array.isArray(saved) ? saved : [])));
}

function renderQuickLinks() {
  const box = $("dash-quicklinks");
  if (!box) return;
  if (dashEditMode) return quickAccessEdit();
  const heading = document.createElement("p");
  heading.className = "launch-label";
  heading.textContent = "Quick access";
  const head = document.createElement("div");
  head.className = "launch-head";
  //: **Its own ⋯ on the title's line, at the right** (the owner, 2026-10-10: "a subtle like meatball icon in the
  //: top right on the same line as the quick access title"). On the heading's line it covers nothing.
  head.append(heading, kebabMenu(dashQuickItems(), "Quick access options"));
  const row = document.createElement("div");
  row.className = "launch-row launch-row-start edge-fade scroll-row";
  const tints = quickTints();
  quickAccessCurrent().forEach((link, index) => row.appendChild(quickLinkButton(link, quickTintKey(link.id, index, tints))));
  const group = document.createElement("div");
  group.className = "launch-group";
  group.append(head, row);
  box.replaceChildren(group);
  window.edgeFadeWire?.(row);
}

function paletteRowParts(match, abouts) {
  const { icon, text } = richPickerSplitLabel(match.label);
  const chordLabel = match.chord && typeof shortcuts !== "undefined" ? shortcuts[match.chord]?.label : "";
  return {
    icon: icon || "ph:dot-outline",
    //: Atlas's own face stands in its tile (the owner: "find anything
    //: search" should have the avatar too).
    face: match.mark === "atlas" && typeof atlasAvatar === "function" ? atlasAvatar(20) : match.category ? categoryMark(match.category) : null,
    label: text,
    about: match.about || abouts.get(match.reveal) || chordLabel || "",
    //: A row whose only way in is the palette says nothing: "press Ctrl+K to do it without the palette" (L-timeline-3167).
    keys: paletteKeys(match) === keysOr("palette", "the command palette") ? "" : paletteKeys(match),
  };
}

//: **A tile's highlight** (INBOX 589, the owner: "only the new note link
//: widget is a different colour. should the one in the first position be
//: highlighted by default with the option to highlight the others other
//: colours too??"). The key a tile is painted with: a choice the person made
//: (`dashboard_quick_tints`, tile id to "accent", "none" or a
//: `CATEGORY_PALETTE` key; set from the tile's menu while arranging) wins;
//: without one, the first tile is the accent and the rest are plain. By
//: position, not by name: whatever is put first is where the eye starts, so
//: New note moved to third is no longer the row's suggestion. "" is plain.
function quickTintKey(id, index, tints) {
  const chosen = tints && typeof tints === "object" ? tints[id] : undefined;
  if (chosen === "none") return "";
  if (chosen === "accent" || Object.hasOwn(CATEGORY_PALETTE, chosen ?? "") || hexRgb.six(chosen)) return chosen;
  return index === 0 ? "accent" : "";
}
