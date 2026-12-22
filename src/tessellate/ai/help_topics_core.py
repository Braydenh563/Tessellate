"""The Guide's reference: `HELP_TOPICS`, one factual entry per feature area.

Moved out of `help_chat.py` whole (audit 1031 AI23, 3,740 lines; a pure move,
text unchanged) so that module stays about how an answer is found. This one is
the table the model answers from and Settings, Help lists, plus the keyword
adjustments applied to it. It imports only `help_topics_more` and the speller's
registry, never `help_chat`, so there is no cycle. `help_chat.HELP_TOPICS` is
this list.
"""

from __future__ import annotations

from tessellate.ai import help_targets, spelling
from tessellate.ai.help_topics_core_mid import MID_TOPICS
from tessellate.ai.help_topics_core_tail import TAIL_TOPICS
from tessellate.ai.help_topics_more import MORE_TOPICS, TOPIC_META
from tessellate.core.shortcut_keys import Topic

# One factual entry per feature area, the model's *only* source of facts
# about the app, and what Settings, Help lists (`#settings-help`, drawn from
# `help_listing` through `GET /help/topics` since INBOX 448; it was thirteen
# hand-copied topics that had drifted from this table). `keywords` decide which entries a question pulls
# in; `badge` is the quick-access chip attached to the reply when this
# entry gets used, so "how do I set a reminder" both answers correctly and
# offers one tap into the Reminders tab.
HELP_TOPICS: list[dict] = [
    {
        "id": "capture",
        "keywords": (
            "capture",
            "note",
            "template",
            "dictate",
            "sketch",
            "improve",
            "proofread",
            "generate title",
            "generate a title",
            "title from its words",
            "draft",
            "tag",
            "category",
            "categorise",
            "write",
            "compose",
        ),
        "body": (
            'Notes tab: the "Add a note" line under the filter row (parted from it by a divider) opens a card over the list, so the list does not move '
            "(title and words, or a to-do list with Note and To-do; the line has a To-do icon that opens it as a list, pictures and files (any the chat takes) from the paperclip or a paste or drop, held as removable chips until you save, Draw for a sketch of your own, a colour, tags and a reminder bell; Close keeps your draft, Escape closes, Ctrl+Enter saves). "
            'Or type into "Capture a thought" and Save. A local AI files '
            "it into a category and suggests tags; you can re-file or edit anytime. "
            "Save as draft keeps it unfiled under Drafts instead, and after either, "
            "Write another takes you back to the box. "
            "Use a template, dictate with the microphone icon, sketch with the "
            'palette icon, or run "Improve" to proofread first, which needs no model (rewording does). '
            "A note's ... menu has Generate title, which with no model takes the title from the "
            "note's first sentence and is named Title from its words; it is offered only on a note that has no title yet. A long note's card opens with a one-line gist, its own first sentence under 90 characters. The Writing room has "
            '"Split into notes", which turns a block of pasted text into several '
            "notes, split by its headings, paragraphs and subjects with no model and by meaning, "
            "auto-linked, with one. The box's formatting toolbar sits under the text and holds Turn into and Ask Atlas "
            "about the selected words; / opens the blocks menu. It folds to a quiet Formatting row: press the word or its "
            "arrow to open it, and the arrow at its end folds it again; the choice is remembered. A formatting toolbar, here or in a document, is one Tab stop: "
            "Tab reaches it once, Left and Right move between its buttons, and Tab goes on to the page."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "ask-chat",
        "keywords": (
            "ask",
            "chat",
            "agent",
            "conversation",
            "tool",
            "question",
            "popup agent",
            "everywhere",
            "calculate",
            "convert",
            "conversion",
            "units",
            "currency", "no-model badge",
        ),
        "body": (
            '"Ask your notes" (Notes tab) and the Chat tab both answer from '
            "saved notes, with the raw notes beside the answer, each saying why it is there; "
            "Enter asks and Escape clears the question, and the clock button "
            "answers from your notes as they were on a day you pick. Its AI switch "
            "picks who answers: off, the answer is marked Composer, from your notes, quoted from your "
            "notes' own sentences with no AI, and it is the answer when no model runs, "
            "in Ask and in Chat; press the badge to read how. "
            "They also see your tab and last actions, locally. "
            "Sums, conversions (at the dated rates named), the time and days "
            'until a date are worked out, model or not; "what did I do last '
            'week" recaps every change, by day; short follow-ups (and last week?, '
            "why?, shorter, no, the gym one) read against the question before; "
            "a cited board, map or document opens in its own place. With no "
            "model, Chat also acts (remind me to..., pin or delete the X note), with Undo. "
            "An answer can end with an offer as a link, or a chart (see Offers and charts in an answer). "
            "A note's "
            "... menu, under Atlas, has Explain this note: read aloud, with its links "
            "and why. Agent mode "
            "(a toggle in Chat) needs a model, and lets the assistant use its tools to search, link, "
            "tag, organise and create; changing or removing asks first, "
            "and after it reads a web page or a clipped or imported note, so "
            "does every change and web request. "
            "Conversations save and rename in the sidebar; the same agent pops "
            "open over any tab with {keys:askAgent} (from More on a phone), "
            "runs with no model, numbers its answers like Chat's, and {keys:undo} takes back its last write. "
            "While an answer is coming, "
            "the line under it says what is happening: Reaching Atlas, Reading "
            "your notes, Waking the model, Atlas is thinking, Atlas is writing, "
            "or Atlas and the tool's name, or with no model Working it out without a model; with "
            "Progress indicators set to Still, no dots."
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    },
    {
        "id": "skills",
        "keywords": ("skill",),
        "body": (
            "Skills are one-click requests shown above the chat box (e.g. "
            '"Summarise my week"). Built-in skills ship with the app; add your '
            "own in Settings, Skills (New skill in the pane's bar opens the form). A skill can use the AI's tools, so it "
            "does the work rather than just describing it (start a Chat message with dry run: and Agent says what it would change, changing nothing). A skill can also be "
            "a Markdown file saved in the skills folder that Settings, Skills "
            "names; it is listed without a restart. A finished skill run ends with Run again: the inputs reopen, filled with the last run's, and OK starts a new run. A skill another program saved is marked From and that program's name in the Library, and each change it makes asks first until you edit it. With no model running, nine built-in skills "
            "still run, read straight off your notes with no AI and labelled as such: Summarise my week, "
            "Daily review, Catch up on a topic, Find loose ends, Auto-tag my notes, Link related notes, "
            "Tidy suggestions, Notebook health check and Find notes worth combining. "
            "Untick a wrong tag or link, then Confirm. "
            "Research a question searches the web at most three times and reads at most five pages per run; it is hidden while Web search is off in Settings. Four of the others look back over your notebook: Prepare for a meeting, Monthly look back, Archive stale notes (it archives only the notes you pick) and Everything about a person. "
            "The others are greyed and marked (needs a model) in the Skills menu, and their Run button on the Library's Skills tab is greyed, with Needs a model beside it: press it to connect one. "
            'Asking how to do something in the app ("run a skill", "how do I back up my notes", "help me with the app") answers with the Guide\'s steps and a button that opens or runs the tool, in Chat and the Agent, with no model; a how-to your notes hold is still answered from them.'
        ),
        "badge": {"label": "Skills", "section": "skills"},
    },
    {
        "id": "graph",
        "keywords": (
            "graph",
            "concept map",
            "mind map",
            "mindmap",
            "network",
            "connected to",
            "untouched since",
            "filter the graph",
            "note panel",
            "node panel",
            "hub",
        ),
        "body": (
            "The Graph tab shows notes as a force-directed map, links and threads "
            "drawn between them, plus optional AI similarity lines. Search "
            "highlights matches (a screen reader finds them in a hidden list), dragging rearranges, and the legend toggles "
            "categories on and off. Mind maps (drawn by you, not the "
            "automatic graph) are made and managed from the Library. A mind "
            "map's topics are notes, kept out of Notes and Recently added; a "
            "search finds them. After Enter names a topic, typing renames it. "
            "The Graph's search box reads filters as well as words: "
            '"connected to Harbor", "untouched since June", "tagged work", '
            '"pinned", "with pictures", "edited last week"; any other '
            "words still have to match, though a slip of one still finds it. The box says how many notes match; Enter jumps to the next "
            "match and pans to it, Shift and Enter to the one before, and Esc clears the search. "
            "Click a note for its panel: Open, Focus, "
            "Pin and Link are at its foot and the ⋯ holds the rest. Focus narrows the map to the notes near "
            "that one: its dot keeps a ring and its name, the chip by the count says which note, and Show all, or Esc on the map, returns. "
            "Trace, in the ⋯ menu, shows how two notes connect: click both, or search for each and press Enter. The panel stands "
            "beside its note and follows it as you pan and zoom; drag its title to "
            "put it somewhere else and it stays there until you close it. A hub's lines "
            "run straight and faint until you point at it. The corner strip zooms out, "
            "in and fits; Ctrl+Plus (or Ctrl+=) zooms in, Ctrl+- out and Ctrl+0 fits. In Chat, ask “what topics do I have”, “notes in the X topic”, "
            '"rename the glaze topic to Pottery" or "merge the glaze and kiln topics": each topic named opens on the graph.'
        ),
        "badge": {"label": "Graph", "tab": "graph"},
    },
    {
        "id": "reminders",
        #: "recurring" is spelt out rather than left to the inflection rule:
        #: doubling the final consonant is exactly the kind of irregularity
        #: that rule deliberately does not guess at.
        "keywords": ("reminder", "due date", "snooze", "recur", "recurring", "early alert", "meeting prep", "brief"),
        "body": (
            "Reminders groups items into Overdue / Today / Upcoming / "
            "Done. To add one, type it in plain words on the Reminders tab, under "
            "Add a reminder (New reminder opens it in a narrow window), and press Add (hedges like “probably "
            "around 7pm” are read as the time, and a place like “when I get "
            "home” is left out of the title; a chip's pencil edits it, a dashed one adds one), or open More options for "
            "each field. Quick set adds your usual times. Overdue has Triage: keep, drop or reschedule each or all "
            "(Undo restores). Ticking off a reminder from a note asks how it went and adds that line "
            "(Skip adds nothing). One naming a person or topic your notes know offers Brief "
            "on its toast: promises, then their last notes. Set a priority, snooze, edit inline, or make one recurring: "
            '"every weekday", "every Monday and Thursday", "the 15th of every month", "the last Friday of the month", '
            'with an early alert like "1 day before". A time unclear or gone, or a repeat that ends, is asked about. '
            'Date and time read "next friday". '
            'Or say "call mum tomorrow evening" in a note and '
            'let the AI schedule it. "Call mum tomorrow at 9 and pay rent on Friday at 5pm" sets two; the chat answers "when is my dentist reminder?" '
            'and does "push the dentist reminder back a day". Notifications fire on the minute '
            "while a tab is open, with Done and Snooze "
            "on them; the desktop app notifies with its window closed. If off, "
            "the list and Settings, General have Allow or the steps. "
            "Remind me is on a note's, document's, board's and file's ⋯ "
            "menu (and in a document, the / menu's Remind me about this), and its row opens what it is about; "
            "right-click a row, or hold it on a phone, for its ⋯ menu. "
            "Select words in a note and Set a reminder in the selection menu "
            'reads a reminder out of them. Tell the chat "I need to call the '
            'dentist on Friday" and a Make this a reminder chip appears under '
            "the reply; nothing is made until you press it."
        ),
        "badge": {"label": "Reminders", "tab": "reminders"},
    },
    {
        "id": "dashboard",
        "keywords": (
            "dashboard",
            "widget",
            "streak",
            "digest",
            "my day",
            "what changed today",
            "quiet topics",
        ),
        "body": (
            "The Dashboard is the at-a-glance home: a plain hello in your persona's voice, "
            "one true line when there is one (an overdue reminder, what is due today, a checklist left open, a milestone), a line "
            "composed from your notes (what you wrote today or last, worded a little differently each visit and every few minutes), what is due and a pattern your notes show (a subject you "
            "keep writing about, a busy week; Tidy lists them), a search box, the Quick access tiles "
            "and widgets. Widgets include reminders, recent notes, stats, your streak, "
            "Most opened this month, Filings to check and Cards due (off until you add it). The Digest widget is your day "
            "with no AI: what is due, open questions, what changed since "
            "yesterday, new lows and highs in numbers you keep, and quiet topics, each a count or a quote that "
            "opens its note. With a model running and Save power off, it rewords the counted lines once the page has shown, and only where every number and link stays the same; quotes are never reworded. The Digest's week, on request, is written by Atlas or, with no model, composed from your notes: what you made, edited and binned, what is overdue and coming. Customise, beside the search box, has Edit "
            "layout and Widgets to show, hide and rearrange them; the layout is "
            "remembered per user."
        ),
        "badge": {"label": "Dashboard", "tab": "dashboard"},
    },
    {
        "id": "library",
        "keywords": (
            "library",
            "bookmark",
            "link shelf",
            "contents",
            "outline",
            "search",
            "find",
            "filter",
            "look for",
            "browse",
        ),
        "body": (
            "The Library is everything already made, in one searchable, "
            "filterable place: notes, documents, chats, files and tags, plus "
            "Bookmarks (a shelf for websites you visit often), Contents (a "
            "hyperlinked outline of the whole notebook) and Skills. "
            "The other sub-tabs are Documents (rows or cards, by the Rows and Cards "
            "buttons beside Sort, each with its first lines or first picture), Boards & maps (whiteboards "
            "and mind maps), Images and Files. Each sub-tab's top bar ends "
            "with a ? that says what it holds. The Highlights chip lists every "
            "passage you marked in a note, each with its note. The Activity chip "
            "lists everything you and Atlas did, and its Export activity button "
            "saves that log as a spreadsheet (when, who, what, which item) to "
            "hand over. Events about private notes are left out of it. The "
            "Library's search reads the same filters as the Graph's: "
            '"connected to Harbor", "untouched since June", "tagged '
            'work", "pinned", "filed under Cooking", and a slipped word still finds its notes. A chat found by words inside '
            'it opens at the message that has them. Drop files anywhere in '
            "the app to add them: pictures and PDFs go to Images, anything "
            "else becomes a document. On the Notes tab, .md and .txt "
            "files become notes instead, with Undo."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "documents",
        "keywords": (
            "document",
            "editor",
            "markdown",
            "code file",
            "live view",
            "source view",
            "word count",
            "character count",
            "search documents",
        ),
        "body": (
            "The document editor (opened from Library, Documents) has four "
            "views: Live (renders as you write), Source, Split and Read. Enter "
            "in the title moves to the body. The Library list's ... menu has Suggest a name. Code "
            "files get line numbers, Tab/Shift+Tab indenting and Ctrl+/ "
            "commenting, in a monospace face; the status bar shows the indent (Spaces: 4 or Tabs), and "
            "pressing it changes it for that document or detects it from the file. Insert opens the / menu (Image opens a "
            'file picker; it takes MP4 or WebM video as a player). Unsaved words are kept per document for two weeks. "Check with AI" reviews a document for wording issues '
            "a spellchecker can't catch. The menu's Map the headings turns its "
            'headings into a new mind map. A mermaid code block (the "/" menu\'s '
            "Flowchart, or any Mermaid diagram: sequence, class, state, ER, Gantt, pie, "
            "mind map, timeline and the rest) draws as a picture in Read and Live, chat and Ask replies, "
            "prints and the HTML export; press "
            "it in Live to edit, and a block it cannot read stays as code with the reason. A table's menu has Chart this table. Download "
            "as and Print open one dialog (PDF, Word, HTML, Markdown, plain text) with the page and style beside a "
            "preview; Ctrl+P reuses it; a code file prints "
            "as monospaced code with line numbers. Pictures: see document pictures. "
            "The status bar counts characters, words, lines and reading time as "
            "the note composer does (an emoji is one character); a code file "
            "shows lines, characters and the language instead; past 200 lines the "
            "caret's place adds a percent through. The type button lists file types; Markdown is rich text, "
            "a .mmd diagram opens beside its picture (Library, Diagrams). Search "
            "documents reads a time window: \"harbor last week\". A note has no PDF export of its own: "
            "press Select, then More, Write a document, and download that as PDF."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "whiteboard",
        "keywords": (
            "whiteboard",
            "sketch pad",
            "canvas",
            "freehand",
            "arrange as a grid",
            "grid of",
            "stack them",
            "sticky date",
            "date on a sticky",
            "export as jpg",
            "export as webp",
            "copy as an image",
            "copy the board as a picture",
        ),
        "body": (
            "The whiteboard (Library, Boards & maps) is a pannable canvas for "
            "sketches and note cards together. Hover (or focus) a Library tile for a larger preview beside the sidebar; Escape or a drag hides it. Freehand sketches also "
            "appear in the Library's Images sub-tab. A board's background colour "
            "and image are kept with the board. Board, Share and save, Export saves a PNG (1x, 2x "
            "or 3x, with a transparent background if you like), JPG, WebP, SVG or PDF named "
            "after the board (PDF: A4 or Letter, per frame or tiled), a zip with its notes, or Copy image (also in {keys:palette}) puts the picture on the clipboard, and Copy as SVG in {keys:palette} puts the SVG there as text (right-click a selection for Export selection, Copy as image and Copy as SVG). Paste text from another app onto a board: a link "
            "becomes a link box, one line a text box, a list a grid of stickies. "
            "In the command palette over a board, say what to do with the "
            'selection (or the whole board): "arrange as a grid of 3", '
            '"put them in a row", "stack them", "align left", "space '
            'them evenly", "same width"; Undo takes it back. A sticky that '
            "names a day shows it as a chip at its foot; press it to set a "
            "reminder for a day still to come. Fit (Shift+1) goes into the canvas you "
            "can see, clear of an open sidebar, Format panel, top bar and tools "
            "dock, and refits when one opens or closes until you pan or zoom "
            "yourself. Touch and pen erase. Drag an item to move it, or type its X and Y in the "
            "Format panel; the context bar over a selection starts with what the item is for "
            "(Open, Crop, Add row, Rename), then its colour, line and words, with the "
            "order in More and lining several up in Align. Draw a link between "
            "cards with the connector (C), from one card to the other; it "
            "ends in an arrow, and the bar over the rail sets its ends while "
            "the tool is held. Strokes and cards stack in one order; a new one "
            "goes on top, frames under all."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "files-images",
        "keywords": ("image", "photo", "caption", "ocr", "vision", "scan", "pdf", "file upload"),
        "body": (
            "Every image is read automatically, up to three ways: an AI caption of what it shows, a vision-model transcription of"
            " any text in it, and Tesseract OCR (or RapidOCR) if that's installed: all editable and searchable. While one runs, "
            "the picture's tile and the open viewer show a Reading or Captioning chip. The viewer says how sure Tesseract was of "
            "its text. A picture named only by a stamp is called by the note it is in, its description or when it was made; Rename "
            "in its menu names it, and its details keep the file name. Add a picture or file by pasting it on the Library, dropping it in the window, or Upload a file in the "
            "command palette. One pasted into something not saved yet stays on this device, through a reload, until you save. A "
            "scanned PDF is rasterised page-by-page and read by an OCR model (no Tesseract needed); you can pick the model or "
            "leave it automatic. In Files, Text opens the words read from a file and Read this reads it; a wide window shows the "
            "file you point at beside the list, with its first page, its words and where it is used. A picture placed on a board "
            "or map is the exception: it stays on the board, unlisted, unsearched and unread, until you right-click it and choose"
            " Library, Add to the image library, or press Save beside Library in Format (then it is filed and read like any "
            "other). Captions, under More there, draws a saved picture's caption as one muted line under it: on a board, under "
            "the pictures in a note's popup in the Graph and its timeline view, and the popup's menu has the same Show picture "
            "captions switch. A file attached to a note says nothing."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "timeline",
        "keywords": ("timeline",),
        "body": (
            "The Timeline tab lists what you wrote newest first, grouped by day, "
            "week, month or year (Auto picks the finest that reads well); the feed "
            "opens on today with the week ahead above it, and an empty day ahead has "
            "an Add for a reminder or an event. It shows as a "
            "feed, as a sortable table or as a calendar of a month, a week or a "
            "day. Kinds chooses notes, boards and maps, documents, "
            "reminders, goals (on their target day) and photos (on the day taken, off until you pick them); Options sets the grouping, Group by (category, tag "
            "or thread) and Show group, and the Time range, where On this day "
            "shows today's date in earlier months and years. In the feed, Ctrl and "
            "the mouse wheel, or a pinch, makes the date groups finer or coarser, "
            "as do + and - on a row. The thin strip at the feed's right edge shows how "
            "much you wrote over the whole range, labelled by month or year (Options, "
            "Dates beside the strip, hides the labels and remembers it); click or "
            "drag it to jump; Shift and drag reads a span, what you wrote in those days with the notes beside it; Options, Review some days asks for the two days, by keyboard or on a phone. The chip under the daily strip offers On this day, and the year menu beside the month narrows the list to one year. A note that names a "
            'day ("on Friday") sits on that day and says All day; one that '
            'names a time too ("on Friday at 3pm") shows that time. '
            'A range ("away 3 to 7 March") sits on its first day and runs through the last in the calendar. '
            "A daily note is an ordinary note whose title is its day, such as 2026-09-13; "
            "the strip under the bar opens or starts one, and its head steps to the day before and after; "
            "after two days running with a daily note, the strip's head says how many days in a row. "
            "A week or more with nothing written shows a line between the dates; its What happened here? "
            "starts a page for the first empty day. A follow-on note branches off the line."
        ),
        "badge": {"label": "Timeline", "tab": "timeline"},
    },
    {
        "id": "memory",
        "keywords": ("remember", "passive capture", "auto capture", "learn about me"),
        "body": (
            "Tessellate can pick up small facts and preferences as you write and "
            "chat, always asking first, never assumed. Accept or decline each "
            "suggestion right in the chat, and review or forget anything it has "
            "learned in Settings, What it knows about you. The page starts with What it remembers (Edit, turn up or down, switch off or remove one; pick an answer style; Forget all of these), then what it learned from you and from your notes, then Stop learning, and last Export or forget. What it remembers also lists the patterns you confirmed, to edit, remove or mark not right. Forget everything empties what it remembers and all it learned, with an Undo, and never touches your notes. Each memory sits in a tier you choose from its three-dot menu: Always in the prompt (carried on every turn, inside a small budget), Recalled when it applies (carried only on a turn whose question shares a word with it), or Keep, never send (kept for you, never sent). A move has Undo, and nothing moves or goes by itself."
        ),
        "badge": {"label": "What it knows about you", "section": "memory"},
    },
    {
        "id": "spaces",
        "keywords": ("space", "workspace", "separate notebook"),
        "body": (
            "A space is a separate notebook inside the same app: notes, "
            "documents, chats and tags kept apart from other spaces. Switch or "
            'create one from the picker at the top of the sidebar; "All '
            'spaces" shows everything together. Deleting a space asks what '
            "happens to its contents: move everything to another space (the "
            "default choice, with a count of what is inside), or delete everything in it "
            "(this skips the bin and cannot be undone, so you type the space's name to confirm); "
            "a category both spaces have is merged. Switching space swaps what you "
            "see in place, with no reload, so the tray and Undo carry across: an Undo made in another space "
            "(from the list or the toast's own button) takes you back to it first. A second window of the app follows a "
            "switch made in the first, and an answer still on its way from the old space is dropped. "
            "A space can be private: Private in New space or Edit space seals everything in it. "
            "In a space the dashboard line under the greeting names it and counts its notes, documents and boards "
            "(not in All spaces). Export this space, in Edit space, downloads that space's notes, documents and boards "
            "as a zip with nothing from another space; a locked private space asks to unlock first. The export button "
            "on a space's row in the picker does the same. "
            "Selected notes move with Move to space under the selection bar's More, files and "
            "reminders with them; when they link to notes staying behind, it asks whether to bring those too. "
            "Moving notes to another space keeps every link: the link's chip names the other space, and both notes list it."
        ),
        "badge": {"label": "Account & security", "section": "account"},
    },
    {
        "id": "appearance",
        "keywords": (
            "theme",
            "dark mode",
            "light mode",
            "accent colour",
            "accent color",
            "font",
            "density",
            "glass",
            "performance",
            "performance mode",
            "animation",
            "animations",
            "slow",
            "laggy",
            "blur",
            "appearance panel",
            "pop out",
            "peek",
        ),
        "body": (
            "Settings, Appearance controls theme (light/dark/system), accent "
            "colour, fonts, density, glass effects and the animated background. "
            "High-contrast and motion options are there for comfort and "
            "accessibility: Motion is Follow the system (the default, which "
            "still Atlas, the background art, the graph and the whiteboard when "
            "your browser asks for reduced motion), Always on (it moves "
            "whatever the browser asks) or Off, and Interface animations (on by "
            "default) keeps the short fades and slides of menus, dialogs and "
            "tabs and a button's press even then (a menu's spring and its "
            "rows arriving in turn stop with Motion off); turn it off and "
            "they are instant. "
            "Font and Density (Typography & layout) are lists you pick from. "
            "Font's Readable is Atkinson Hyperlegible, a face drawn so that "
            "letters easily mistaken for each other (l, I and 1; O and 0) "
            "look different; it ships with the app and works offline. "
            "Density's Auto, the default, is Compact on a window "
            "700px tall or less and the look's own spacing on a taller one. "
            "Glass controls, beside the frosted-glass blur, puts icon buttons in "
            "the same glass; it does nothing while the blur is off. "
            "Performance mode (Effects & accessibility) turns off "
            "the frosted-glass blur, the large animations and the animated "
            "background and slows the graph physics, for a slow or small machine; Auto "
            "switches it on by itself on a machine with 2 cores or 4 GB or fewer, "
            "and On or Off overrides that. The Appearance panel (Pop out at the top, "
            "or {keys:palette}, Appearance, or right-click the theme button) holds the same settings beside the app, with "
            "a strip of sections and a Peek button. The sliders' numbers (Zoom, "
            "Corner rounding, Glass blur) type in too. Settings, Appearance has its own row of "
            "section buttons (Themes, Colour, Type, Effects, Faces) that opens a section and goes to it. Full screen: the top bar's arrows button, F11 (Focus mode on a document) or {keys:palette}."
        ),
        "badge": {"label": "Appearance", "section": "appearance"},
    },
    {
        #: **The strip along the bottom had no entry at all** (INBOX 304). The
        #: app offers "What is the status bar telling me?" under the status
        #: bar's own '?', and the guide had nothing to answer it from: a
        #: suggestion the corpus cannot reach. Written from `STATUS_SLOTS` in
        #: `frontend/js/app.js` and the copy in `#statusbar-help`, which are the
        #: two places that decide what the bar actually shows.
        "id": "statusbar",
        "keywords": ("status bar", "statusbar", "bottom bar", "bottom strip", "the strip"),
        "body": (
            "The status bar is the strip along the bottom of every screen. Under 650 pixels tall, or with Settings, Appearance, Hide until needed, it hides until the pointer meets the bottom edge. It "
            "shows what the local model is doing (a grey sparkle with a slash "
            "means no model is connected and the notebook works without one), "
            "then one of three states: at rest your note count and open "
            "reminders (none open shows nothing), while a job or timer runs "
            "just that, and when something needs you just that (reminders "
            "due, offline, battery saver); then back and forward (the small arrow beside them, or a "
            "right-click on either, lists the places you have been: an icon, the "
            "note's or document's title, a thumbnail when a note opens with a "
            "picture, and the tab in muted text under it; the X beside a row or "
            "Delete takes it off, and Clear this list keeps only where you are), "
            "undo and redo, "
            "Commands with its {keys:palette} hint, and three icons: the agent's "
            "mark (crosses, a circle and an arrow, a play drawn up) for the popup agent, the "
            "compass for Atlas the guide, and the magnifying glass for Find "
            "anything (hover one for its name and keys). On this computer a wifi "
            "icon says whether other devices on your network can open the app: "
            "green open, amber closed on this network, plain off; press it (or "
            "{keys:lanPanel}) for the switch, the address and the trusted networks. The offline "
            "badge, the power-saver badge and the running-job slot appear only "
            "when there is something to say; hover or press the first two (or Tab "
            "to one and press Enter) to read what they mean. Settings, Appearance, Status "
            "bar chooses which of the rest to show."
        ),
        "badge": {"label": "Appearance", "section": "appearance"},
    },
    {
        "id": "shortcuts",
        "keywords": ("shortcut", "keyboard", "hotkey", "command palette"),
        #: Every chord in `DEFAULT_SHORTCUTS` (frontend/js/app.js) is named here,
        #: which `tests/test_help_controls.py` checks against the table, so a
        #: new shortcut fails the build until the guide can answer for it. It
        #: said "g then a letter" until INBOX 410: the chord had been "m" for
        #: months, and the guide was the one place still teaching the old key.
        "body": (
            "The category list is one Tab stop: arrows, Home and End walk it, the right arrow reaches a row's menu. Press ? "
            "for the full list; Settings, Keyboard shortcuts rebinds any of them (press its keys, then "
            "the new ones, or Remove keys; the field above finds one). A setting with a shortcut shows its keys beside its "
            "name: press them to change them. On a Mac Cmd is Ctrl. The first Tab offers Skip to the list. Everywhere: "
            "{keys:palette} the command palette, {keys:findAnything} find anything, {keys:find} find on this page (in a note "
            "you are editing, that note), / jump to search (Chat, Graph: own box), {keys:undo} undo, {keys:redo} redo (on a "
            "phone, More then Commands opens the palette), {keys:navigateBack} and {keys:navigateForward} back and forward, "
            "{keys:renameRow} rename the item you are on, a double-click on Notes or Library in the top bar back to its first "
            "sub-tab, {keys:settings} settings, {keys:toggleTheme} light or dark, {keys:toggleCompanion} show or hide the "
            "companion, {keys:screensaver} start the screensaver, Ctrl+R or F5 reload, {keys:forceReload} reload clearing cached files. Make: {keys:newNote} a new "
            "note, {keys:quickNote} a quick note in place, {keys:newDocument} a new document (in code, Debug), "
            "{keys:todaysNote} today's note, {keys:pasteNote} paste what you copied as a new note, {keys:recordMeeting} "
            "record a meeting, {keys:lanPanel} other devices, {keys:quickSketch} the sketch pad, {keys:whiteboard} the "
            "whiteboard. Writing: {keys:save} save, {keys:editorMenu} the blocks and commands menu (in a document it comments "
            "the line instead), {keys:inlineAi} Atlas writes at the cursor, {keys:selectionActions} actions for the selected "
            "text. AI: {keys:askAgent} the popup agent ({keys:editorMenu} away from writing opens its command list; Open in "
            "chat carries it on in Chat), {keys:askAtlas} ask Atlas about the app, {keys:newChat} a new chat, "
            "{keys:agentMode} agent mode on or off, {keys:stopAI} stop the answer, {keys:attachNote} clip a note to your next "
            "question. Press t then a letter to jump to a tab (m works too); the panel lists Go to and Do with each letter, "
            "marks the tab you are on and takes a click."
        ),
        "badge": {"label": "Keyboard shortcuts", "section": "shortcuts"},
    },
    {
        "id": "models",
        "keywords": (
            "model",
            "ollama",
            "lm studio",
            "vllm",
            "llama.cpp",
            "utility model",
            "chat model",
            "sampling",
            "temperature",
            "no model connected",
            "no model notice",
            "hide notice",
            "banner",
            "popup",
            "chatgpt",
            "openai",
            "gpt",
            "api key",
            "hosted model",
            "cloud model",
            "gemini",
            "pick the model by task",
            "model by task",
        ),
        "body": (
            "Connect a model in Settings, Models, which picks the chat model and an optional smaller "
            "utility model for background jobs. Any OpenAI-compatible server "
            "works, not just Ollama, LM Studio, llama-server, Jan, vLLM. "
            "A hosted model, such as ChatGPT through the OpenAI API with its API "
            "key, works once Keep Atlas on this machine is turned off, since your "
            "notes then leave this computer. "
            "Sampling parameters (temperature, top-p, top-k, min-p, repeat "
            "penalty) are exposed there too, starting at what the model itself "
            "recommends. The No model connected banner above Ask, Chat and "
            'the writing desk says no model is needed for answers from your notes, and can be hidden for good with Hide the "No model '
            'connected" notices under Model backend (saved on this device), '
            "or from the banner itself: the caret beside Connect a model has "
            "Hide these popups, and the toast that follows offers Show them "
            "again; "
            "Atlas still answers from your notes without a model. Until one "
            "is connected, the top of that page says so: its built-in composer, "
            "no AI. Pick the model by task, off by default, lets the utility "
            "model answer short simple questions in Chat and Ask while the chat "
            "model keeps the long or involved ones; it needs two or more chat "
            "models installed, and a model you pick for a feature or with "
            "Regenerate with always wins. There is no single switch that turns Atlas off: a model is "
            "used only while one is connected and running, so stop your model server and answers come "
            "from your notes instead. To keep a model connected but leave plain Ask off it, set Who "
            "answers plain Ask here to Quoted from your notes."
        ),
        "badge": {"label": "Models", "section": "models"},
    },
    {
        "id": "storage",
        "keywords": (
            "backup",
            "auto backup",
            "backup setting",
            "storage",
            "data dir",
            "where is my",
            "export",
            "data folder",
            "import",
            "obsidian",
            "vault",
            "migrate",
            "restore",
        ),
        "body": (
            "Everything lives in a data folder you control: the notebook "
            "database, uploads, and daily local backups. "
            "In Settings, Import & export, Export your data saves your notes as Markdown, JSON or CSV, "
            "and Export full backup saves everything in one file (sealed with a password if you like). "
            "Under Backups, Back up now makes a copy at once, Restore puts one back, and Restore from a file reads a full backup. "
            "Export notebook folder saves each note as markdown with its attachments and a .json file of "
            "every field, plus documents and boards, and From a Tessellate folder reads it back. "
            "Settings, About names the folder, and its Health section says how big it is."
        ),
        "badge": {"label": "Import & export", "section": "data"},
    },
    {
        "id": "studyhelp",
        "keywords": (
            "quiz me",
            "quiz myself",
            "outline a note",
            "what did i write about",
            "flashcards",
            "flash cards",
            "key terms",
            "summarise a note",
            "study help",
            "what is due",
            "plan my week",
            "revise",
            "study without a model",
        ),
        "body": (
            "With no model, Ask and Chat still help you study your notes. "
            "Quizzes run in Chat, model or none (Ask points there): “quiz me on lecture 5” asks from its definitions, bold terms and lists, "
            "and “quiz me” alone offers notes to ask from; “yes” quizzes a mix. "
            "Answer in your own words; “hint”, “skip”, “how did I do”, “multiple choice” and “stop” work any time, even after an aside; after a score “yes” retries the misses. “Save this quiz” "
            "keeps it and its score in the Library (Quizzes); “save them” keeps flashcards (Flashcards). Both open in Chat again. “Make flashcards from this note” (or a category such as “Uni”) writes cards; “study flashcards from” it shows one at a time: flip, then got it or again. “What are the key terms in lecture 5” lists them with their definitions, and "
            "“summarise lecture 5” gives a short version by section (“more” or “shorter”). "
            "“What's due this week”, “what's left to do”, “plan my week”, “when is my exam” and “how long until the exam” read your reminders, your notes' dates "
            "and your open checklist items. It also works out percentages, marks needed, dates "
            "(“what day is 3 weeks from friday”, “how many days since 1 october”) and word counts, and defines common study terms your notes "
            "do not cover. Small answers need no model: “pick one of pizza, sushi, tacos”, “what week is it”, “is 2028 a leap year”, “unix time now”, “log 100” and “2(3+4)”. "
            "“Uppercase: hello”, “sort these lines: ...” and “count characters: ...” work on pasted text as an unsaved draft. After a due or plan list, “the second one” and “why” explain a line and where it came from; "
            "“What did I write about databases this week” lists that time's notes on a topic, dated, and “outline lecture 5” shows a note's headings with a word count each; "
            "after a reply that says a tool is off, “turn it on” links its switch (it never flips it for you). "
            "Every answer about a note is that note's own words."
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    },
    {
        "id": "websearch",
        "keywords": (
            "web search",
            "websearch",
            "internet search",
            "searxng",
            "search the web",
            "search online",
            "look it up online",
        ),
        "body": (
            "Web search is opt-in. Turn it on in Settings, Web "
            "search, or with the Web button in Chat (it asks first; with web on, a click "
            "opens the panel, or turns web off if it is open): only your search words are sent out, "
            "never your notes, and never a question about your own notes or records. "
            "A search with a note's words, or a page you did not name, asks first and shows it. "
            "It runs in Agent mode: there the assistant looks something up online "
            "when asked, and a Chat question your notes do not answer is answered "
            "from the pages found, a line a page, cited by its address. In Ask and in Chat's Ask "
            "mode answers come from your notes only, and the Web button says so; the "
            "Web panel still searches by hand. The pages are in the "
            "Web results fold under the answer: a title reads one there as text, "
            "the arrow opens it outside. "
            "Paste a link and ask to read it: with web search on and no model "
            "the page comes back as its main points, key terms "
            "and sections; with it off you are told and given the setting. "
            "The Web panel says SearXNG is stopped as it opens, with Start. "
            "If a web search cannot run because SearXNG is down, the reply and the Web panel offer "
            '"Start SearXNG" ("Install SearXNG" when absent; the reply also has "Set it up in '
            'Settings", "Open the web panel", "Use another provider" and "Search my notes instead"), and the panel '
            "searches again once it answers. Banter, a single word or a question both fit "
            "is never sent unasked: Did you mean your notes or the web? To start it "
            "yourself with Docker, run: docker run -d --name searxng -p 8888:8080 "
            "-v searxng:/etc/searxng searxng/searxng, then press Auto-detect there. "
            "With SearXNG chosen and no address saved, the reply says it is not "
            "set up and links the setting. In the "
            "reader, Analyse this page lists the page's key points, marks its "
            "key terms in the text and lists its sections, each a link to its "
            "heading; it runs on this device and sends nothing out."
        ),
        "badge": {"label": "Web search", "section": "websearch"},
    },
    {
        "id": "privacy",
        "keywords": (
            "private note",
            "encrypt",
            "password",
            "lock",
            "security",
            "offline",
            "online",
            "internet",
            "cloud",
            "telemetry",
            "tracking",
            "local chip",
        ),
        "body": (
            "Yes, it works offline: Tessellate runs on this computer and needs no account or "
            "internet, and with no model connected it still answers from your notes. "
            "Private notes and their attached files are encrypted at rest with a key derived from your "
            "unlock password. The app binds to localhost, has no account or "
            "telemetry, and nothing leaves your machine unless you ask: web search, a download or a "
            "hosted model. Nobody else can open the notebook over your network until you turn on Other "
            "devices (Settings, Account & security); notes that are not private sit readable in the data "
            "folder. Settings, Privacy, Where your data went lists "
            "every connection the app made, recorded as it happened, Since "
            "launch or All time, one row per place with what it was for (the "
            "file downloaded, the search words); its addresses are under "
            'Addresses. "Nothing left this computer." means none. The '
            "Local chip in the top bar says the same for this launch (Local, "
            "Local network or Online) and opens that record; on a phone it "
            "is a row in the top bar's More menu. Settings, Privacy, Offline lock refuses every "
            "connection past this computer and your network, "
            "whatever else is switched on."
        ),
        "badge": {"label": "Privacy", "section": "privacy"},
    },
    {
        "id": "archive",
        "keywords": ("archive", "archived", "shelved", "out of the way"),
        "body": (
            "Archiving keeps a note, chat or document but gets it out of your "
            "everyday lists: different from the bin, since nothing archived "
            "is ever auto-cleared or at risk of being deleted. The action is "
            "in each item's own menu (next to Delete, not grouped with it), and "
            "for notes Chat does it from a sentence, such as archive the old trip notes "
            "(the card counts them first; Undo brings them back); "
            "everything archived is still reachable from the Library's "
            "Archived filter (also in the Notes ... menu), where Unarchive brings it straight back."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "undo-bin",
        "keywords": ("undo", "redo", "recycle bin", "restore", "deleted", "trash"),
        "body": (
            "Undo and Redo cover everything you change in your notebook. A deleted "
            "note, board, document, reminder, recording or OCR reading goes to the bin, not gone "
            "for good: restore it from the Library (Filter, Include the bin, or Open "
            "the bin from {keys:palette}), or press Undo in the toast right after, which also "
            "has a Go to bin button for a note. Empty the bin, in the bin's strip, clears "
            "everything in it for good, after asking. A deleted picture or file, a past "
            "question, what the notebook learned (even Forget everything), a board "
            "library and a space are kept for two weeks, so Undo brings them back. "
            "{keys:undo} undoes and {keys:redo} or Ctrl+Y redoes; the status bar's "
            "Undo and Redo buttons do the same by click, and every step has a "
            "working Redo. Which history they walk depends on where you are: an "
            "open board or mind map has its own, an open document has its own, and "
            "both are kept while you switch away and back; everywhere else it is the "
            "app's (notes, tags, categories, links, files, bookmarks, renames, "
            "settings, chats, pins and the rest), and that one lasts for the session: "
            "after a reload or a restart it starts empty, while a board, a mind map "
            "and a document keep their last hundred steps. Four things have no Undo, "
            "on purpose: Delete for good and Empty bin, which ask first; sending a "
            "chat message (the chat keeps its own history); asking the model "
            "something (it changes nothing until you accept); and sign-in, lock and "
            "background work. Inside a text box, in a dialog too, Ctrl+Z undoes your typing, and Escape puts an Undo notice away ({keys:undo} still undoes it)."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "voice",
        "keywords": (
            "dictate",
            "dictation",
            "voice",
            "voice note",
            "microphone",
            "meeting",
            "transcribe",
            "recording",
            "recordings",
            "speaker",
            "speakers",
            "who spoke",
            "trim",
            "marker",
            "read aloud",
        ),
        "body": (
            "The microphone icon on the note composer dictates a note using "
            'local Whisper: nothing sent anywhere. "Record a meeting or '
            "lecture\" (the command palette, {keys:recordMeeting}, or a meeting's Record "
            'into it) and "Voice note" keep the audio as a recording, saved '
            "every 2 seconds, even with no add-on; closing the recorder keeps "
            "it recording in a bar with Pause and Stop. The recorder's "
            "Microphone fold (and Settings, General, Microphone) chooses the "
            "input, noise suppression, echo cancellation and automatic gain; "
            "Enhance on save there cuts rumble and "
            "evens the loudness, and the original goes to the bin, one recording "
            "per take. With Live captions installed the words appear as you speak. "
            "With the Voice notes add-on it transcribes in the background "
            "and the transcript is offered to save; saved, the recorder shows its "
            "first lines with Open. "
            "Library, Recordings searches names and transcripts (a hit plays from its line), Import audio keeps a file; "
            "play at 0.5 to 2x with a playhead and the time; drag the waveform to "
            "seek, press M to mark a moment with a comment, Trim, and Download audio (in the more menu); a "
            "transcribed one lists its lines with their times (press one to "
            "play from it; a line's copy button copies it, Shift-click picks a run of "
            "lines, and the transcript's more menu copies the picked lines or all of "
            "them, with or without times) and downloads them as SRT or VTT subtitles; with "
            "the Speakers bundle (Settings, Packages) a transcript labels who speaks by voice, as Speaker 1, 2; "
            "with only the AI on, turns are labelled from what is said. Rename a speaker names a label for good. "
            "A recording's row opens its note. In a note or document, ![[name]] plays a recording and [[name]] opens it. A saved transcript keeps each line's time. "
            "Read aloud plays an answer back to you; its item turns to Stop "
            "reading while it speaks, and Settings, General, Read aloud sets the speed (0.75x to 1.5x)."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    #: INBOX 644: meetings are one shape of note with a sheet of their own.
    {
        "id": "meetings",
        "keywords": (
            "meeting",
            "meetings",
            "meeting notes",
            "new meeting",
            "agenda",
            "action item",
            "action items",
            "attendees",
            "minutes",
            "standup",
            "decisions",
            "summarise meeting",
        ),
        "body": (
            "New meeting (the Dashboard's Quick access, the command palette, "
            "Library's Create, Tools and features) asks for a title, when and "
            'who (a title like "Sync with Ana friday 2pm" fills When and '
            "Who from its chips), then opens the meeting as a note with Agenda, Notes, Decisions "
            "and Action items; Start and open recorder does the same and opens the "
            'recorder, writing into its Notes; press Record in the recorder ({keys:recordMeeting} opens it too). Write an action item as "- [ ] Send the deck '
            '@Sam by Friday": @Name is its owner, the plain words its due. '
            "The meeting chip on the note (or its ... menu, Meeting) opens the "
            "meeting sheet: Remind me makes an action item a reminder, asking "
            "when if the line does not say; Summarise finds the decisions and "
            "action items in your notes, each with the words it came from, and "
            "adds them only when you press Add (Undo takes them back); Record "
            "into it transcribes on this machine and adds the transcript under "
            "Notes; Date and people changes when and who. All of it works "
            "with no AI: Summarise then reads lines saying decided, agreed, "
            "Action or TODO, or a name taking a task, and says so; with the AI "
            "on it rewords the same list. Every meeting is under Notes, "
            "Meetings, and sits on the Timeline at its own date. Its card shows the first agenda item, "
            "the decisions and the open action items; Show the whole note opens the text."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "autonomous",
        #: The last three are the words a person uses for this rather than the
        #: name the feature has: "what can it change on its own" is the
        #: question, and it used to reach the entry about Atlas instead,
        #: because it names Atlas and nothing else matched (INBOX 304).
        "keywords": (
            "background librarian",
            "auto tag",
            "auto-tag",
            "auto link",
            "auto-link",
            "dedupe",
            "duplicate",
            "autonomous",
            "on its own",
            "by itself",
            "without me",
        ),
        "body": (
            "Autonomous background AI is turned on in Settings, Background "
            "tasks. The background librarian then tags, links and flags "
            "duplicate notes on an interval you choose. It is off by default, "
            "since it writes to your notebook without being asked each time. "
            "It never deletes anything and skips itself on battery power. It "
            "also gives a second opinion on notes that were filed by your "
            "notebook's own words while no model was available, moving the "
            "ones the model files elsewhere. After a run, What the last run "
            "changed lists each change with its lines out and in and an Undo; "
            "Keep all accepts the run, Undo all puts every change back."
        ),
        "badge": {"label": "Background tasks", "section": "tasks"},
    },
    {
        #: **The guide's entry about itself** (INBOX 204: "improve its
        #: capabillity and knowledge"). The one question every chat is asked
        #: first, "what are you, and what can you do", was the one question
        #: this one had no reference note for: with no topic matched the
        #: prompt tells the model to say it is not sure, so the guide
        #: answered "I'm not sure" when asked what it was. Its own name is a
        #: keyword because a person who has just read "Atlas" at the top of
        #: the sheet will type it.
        "id": "guide",
        "keywords": (
            "atlas",
            "guide",
            "who are you",
            "what are you",
            "your name",
            "yourself",
            "what can you do",
            "what do you do",
            #: The exact words under this panel's own '?' (`ATLAS_PROMPTS`,
            #: "help-chat-help"). A suggestion the corpus cannot answer is the
            #: worst kind of dead end, which is why
            #: `test_every_question_the_app_offers_to_ask_atlas_is_answerable`
            #: now reads that table against this one (INBOX 304).
            "what can you help",
            "help me with",
        ),
        "body": (
            "Atlas is this app's in-app guide, named for a book of maps. It "
            "answers how-to questions about Tessellate itself from the app's "
            "own help: where a feature lives, what a setting does, which tab "
            "to be on. It answers on the utility model in Settings, Models "
            "whether smart model routing is on or off, and Settings, Models "
            "can give the guide a model of its "
            "own. With no model running it still answers from the help: "
            "the answer is put together for your question, and the Help "
            "topic tab above it shows the topic word for word. "
            "Advice questions (should I use categories or tags?) get a "
            "recommendation first, then the topics it comes from. "
            "It cannot read your notes or documents (ask the "
            "Chat or Ask tab for those), and nothing said to it is saved: the "
            'conversation is gone on reload, and "New chat" clears it now. '
            "It is reachable from the status bar on every tab, from the head "
            "of every Settings pane, from the command palette (Ask the Guide), "
            "from the Help pane in Settings and, on a phone, from More. An answer's "
            "open button lands on the control it is about, ringed. A question "
            "an answer suggests is a button under it: one press asks it, here "
            "and in Chat and Ask."
        ),
        "badge": {"label": "Help", "section": "help"},
    },
    {
        "id": "command-palette",
        "keywords": ("command palette", "jump anywhere", "quick actions", "jump to", "answer in the palette"),
        "body": (
            "{keys:palette|Commands in the status bar} opens the command palette: jump to any tab or "
            "setting, or run a quick action (new note, new "
            "chat, back up now, toggle the theme, and more) without leaving "
            "the keyboard. Type a note's name and the top three matching "
            "notes are listed under the commands (Enter opens one); its "
            "last row, Search everything "
            "for, opens Find anything ({keys:findAnything}) with the words already "
            "searched, for documents, files and the rest. Typed words also find every feature in Tools and "
            "features, every act Chat does (it opens Chat with the words "
            "started) and the matching settings, by what the words mean too "
            '("trash" finds the bin, "keybord" the shortcuts); a word a '
            "letter out offers the nearest, and what you ran for the same words comes first "
            "next time (hover a row to see why it is where it is). "
            "It's a different box from the popup agent "
            "({keys:askAgent}): this one runs fixed commands, that one "
            "answers and acts on an open-ended request. Typed as a "
            'reminder ("remind me friday 9 dentist"), its first row is '
            "that reminder, with its chips under the box; typed as a sum, a conversion or a clock "
            '("15% of 240", "3pm Tokyo in London"), its first row is the answer, and Enter copies it. '
            "A typed act "
            '("merge these notes") gets a row that shows what it would do '
            "before you run it. In the Today digest, the counts in each "
            "sentence are links to the notes they count."
        ),
        "badge": {"label": "Keyboard shortcuts", "section": "shortcuts"},
    },
    {
        "id": "extract-notes",
        "keywords": ("extract notes", "rough thoughts", "writing room", "draft"),
        "body": (
            "Split into notes, in the More menu of the Writing room (Notes "
            "tab), turns a block of pasted free text into several notes "
            "instead of one long one: with no model it cuts at the text's "
            "headings, paragraphs and subjects and links the parts, with one it splits by "
            "meaning and links with reasons. A preview comes first either way. "
            "The Writing room is for turning rough, unstructured thoughts into "
            "a proper note before it's saved: Suggest a title there takes the "
            "title from your own words with no model, while Draft and Refine "
            "need one and say so when pressed. After a Draft the status line "
            "names any time, number or [placeholder] your thoughts and notes do not hold, to check before sending. "
            "A document's menu, a selection of "
            "text, a note under review and a selection of cards on a board have "
            "Extract notes, which does the same for a document, the text or those cards."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "favourites",
        "keywords": ("favourite", "favorite", "star", "starred", "pin", "pinned"),
        "body": (
            "Starring (pinning) a note makes it a favourite and floats it to the top of the list, a parallel way to keep "
            "important notes close, separate from categories or tags. "
            "Favourites show in the sidebar, filter in the Library, and can "
            "sit in their own Dashboard widget."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    #: **Five topics added after an audit against what the app can actually
    #: do.** Asked for directly: "did you make sure full usage guides exist in
    #: the docs for the help ai to use??" The answer was mostly yes, every tab
    #: had an entry: but the checker found five features the help AI could not
    #: describe at all, which means it would have guessed. A help assistant that
    #: guesses is worse than one that says it does not know, so anything it can
    #: be asked about needs an entry here.
    {
        "id": "ocr-workspace",
        "keywords": (
            "ocr",
            "read text",
            "scan",
            "scanned",
            "extract text",
            "transcribe",
            "tesseract",
            "vision model",
            "page read",
            "pdf text",
        ),
        "body": (
            "OCR workspace: open any image or PDF beside the text read from it, from a "
            "file in the Library, from See text on the page in a picture's right-click menu or viewer, "
            "from Commands or Quick access (search ocr), or by pasting a picture into it. A pinch or Ctrl "
            "and the wheel zooms the page about the pointer; a double-click goes from fit to 100% and back. Where "
            "Tesseract or RapidOCR read it, drag across the words on the page "
            "to select them; Ctrl+C copies them in reading order. Find in what "
            "was read marks every match, and Enter or its arrows step through them. "
            "Deleting, cleaning up and reading again all undo with {keys:undo}, "
            "and a deleted reading goes to the bin. The reader button in the tool row (its dot is "
            "green when it can read) picks the AI document "
            "reader (a model built to transcribe a page), the general vision "
            "model where you have a different one installed, Tesseract, or "
            "RapidOCR (English and Chinese, nothing else to install; chosen, it "
            "reads even when Tesseract is ready). The two local ones "
            "need no model, are about ten times faster and are the only readers "
            "that tell you where on the page each block sits; Tesseract first "
            "enlarges small text and evens out a dark page, and reads a "
            "region you draw as one block; the workspace "
            "remembers your choice. Read this page "
            "reads what is on screen; its menu reads every page or a range like "
            "1-5. Ask sends the page to the chat as a chip on your next "
            "message. A PDF with a password asks for it once and keeps it "
            "until the app closes, never saved; a PDF's own bookmarks are under "
            "Contents beside Pages. A read keeps running if you "
            "close the window: it shows in Settings, Background tasks (a range read counts pages as it goes) and can "
            "be stopped from there or from the workspace, and every page that "
            "has been read is remembered, so reopening the document shows the "
            "text again rather than starting over."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "document-history",
        "keywords": (
            "history",
            "history of a document",
            "document history",
            "version",
            "revision",
            "restore",
            "undo edit",
            "previous version",
            "git log",
            "rollback",
            "ai edit log",
            "old version",
            "earlier version",
            "what it used to say",
            "roll back",
            "named version",
            "name this version",
            "compare versions",
            "side by side",
        ),
        "body": (
            "Documents keep a history. The ... menu, History, lists every "
            "version the document has had, newest first, with who changed it "
            "(you, an AI edit, or a restore), how many words it gained or lost, "
            "and the opening of that version. Name this version keeps the text as "
            "it stands under a name (Named shows only those; a row's ... menu "
            'renames one). "Changes" shows a version side by side with the one '
            'after it on a wide window. "View" reads an old version '
            'without changing anything; "Restore" puts it back at once and keeps '
            "the version it replaced: {keys:undo} or the toast's Undo returns the text "
            "you had. Rename, archive, a detached note or link and a dictionary "
            "word undo the same way. A stretch of "
            "editing is one entry, holding the text from before it, however many "
            "autosaves follow; a save that cuts much of the text adds another. The AI "
            'panel has a separate "AI edits" log for reverting one specific '
            "suggestion the model made."
        ),
        "badge": {"label": "Documents", "tab": "documents"},
    },
    {
        "id": "writing-checks",
        "keywords": (
            "spelling",
            "spellcheck",
            "suggestion",
            "proofread",
            "grammar",
            "dictionary",
            "rephrase",
            "wording",
            "autocorrect",
            "flagged",
        ),
        "body": (
            "The document editor checks spelling, spacing and sentence length as "
            "you write, and grammar (agreement, a or an, its or it's) with Harper, "
            "a checker that runs on this computer; note boxes get the "
            "grammar check too, and the dictionary dialog turns it off. Code, "
            "addresses, file paths, emails, units after a number "
            "(10 min, 5 km) and the words of a link are skipped; Check link "
            "text (Settings, General, Writing; or the dictionary dialog) turns the "
            "link words back on. List items, headings and table cells are "
            "never judged as long sentences. It also "
            "checks accessibility: a skipped heading level, an image with no "
            'description, link text like "click here". Where the text names '
            "another note or document, a thin underline offers to turn the first "
            'mention into a [[Note title]] link (under "Links to your notes"; Fix never '
            "applies these). In Live "
            "view a flagged word is underlined: click or "
            'right-click it for corrections, "Add to dictionary" or "Ignore '
            'this for now". A very long document is checked near the view '
            'only (the count says "nearby"). The Suggestions panel lists every finding; clicking '
            "one scrolls to it and opens its answers, the check on a row accepts "
            "its one clear fix and the crossed eye ignores it, and the arrow keys "
            "walk the rows. Fix applies every clear fix at once; the ... in the "
            "panel's head holds Check with AI, Check claims against my notes "
            "(each sentence marked supported, contradicted or not found, with "
            "its note), Hide all suggestions, Dismissed, the "
            "Dictionary and which side the panel docks on. For an awkward "
            'sentence with no mechanical fix, "Ask the AI for wordings" offers '
            "two or three alternatives; nothing changes until you choose. "
            "Manage the dictionary and the spelling preference (American, "
            "British, Australian, Canadian or Indian) from the "
            "dictionary dialog (names are known). LanguageTool, an optional second grammar "
            "checker, is in Settings, Packages."
        ),
        "badge": {"label": "Documents", "tab": "documents"},
    },
    {
        "id": "notebook-questions",
        "keywords": (
            "how many",
            "most common",
            "statistics",
            "stats",
            "count",
            "top tags",
            "busiest",
            "untagged",
            "orphan",
            "most linked",
            "abbreviation",
            "acronym",
            "stand for",
            "short for",
            "summarise this",
            "summarize this",
            "tl;dr",
            "what's in",
        ),
        "body": (
            "You can ask about the notebook itself, not just what is in it: "
            '"what are my most common tags", "how many notes do I have", "how many notes have no '
            'tags", "how many open tasks", "which are my most linked notes", "when do I write '
            'most", notes from a season (it follows your hemisphere; Settings, General, Seasons overrides it), part of a month ("the first week of '
            'October"), a weekend, and notes by the order you made them: "the first note I ever wrote", "my 5th note", "my newest note". A ranked count shows as cards that open their notes. These are counted from your data, so '
            "they are exact with no AI model; a model says the counted answer "
            "in its own words, never a new figure or date. Private and binned notes are never "
            "counted. Your abbreviations are learned the same way: when a "
            "note names Cloud Computing beside CC, asking about CC finds both, "
            'and "what does CC stand for?" says which note told it. '
            '"Summarise this" sums up the document, board or note you have open, or the '
            'category the sidebar is filtered to; "summarise Travel" reads '
            "every note in that category. With a note open, \"what's left to "
            'do?", "when is the deadline?" and "who is involved?" are '
            "answered from that note alone. "
            'Naming a thing opens it: "open Test Document", "go to the budget board", "find the mind map Roadmap" '
            "gives a button for each match, in Ask and Chat, with no model; private notes and documents are never offered. "
            'A request with no direction ("do something cool", "open a note") '
            "gets a question back with choices you can press; an instruction "
            "it does not understand gets the closest things it can do. "
            "With no model running, an answer ends with a line pointing at what to do next, "
            "from your newest note; the Length picker applies (Short keeps the first line only, "
            "Detailed keeps everything). With no model, the active persona opens and closes an answer in its own voice (Atlas stays plain), small talk included."
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    },
    {
        "id": "contradictions",
        "keywords": (
            "contradict",
            "contradiction",
            "tension",
            "disagree",
            "conflict",
            "inconsistent",
            "changed my mind",
            "out of date",
        ),
        "body": (
            "Tessellate can look for places where two of your notes disagree, a "
            "decision you reversed, a fact you later corrected, and show them "
            "side by side with the dates, so you can see which is current. It "
            "runs on demand rather than constantly, because it is a real pass "
            "over the notebook with the local model. It never edits anything: "
            "the point is to show you the pair and let you decide. Open "
            "Suggestions (the Tensions widget's Review disagreements, or the "
            "command palette), choose Tensions and press Start the review. "
            "What a review or the overnight pass already found stays found: "
            "the Tensions widget lists the pairs still to decide, each with "
            "what it is about and which model found it when, and its buttons "
            "open either note, link the two as contradicting, or dismiss the "
            "pair for good. A review only reads pairs it has not read before."
        ),
        "badge": {"label": "Dashboard", "tab": "dashboard"},
    },
]

#: **The vocabulary people actually use, and the topics they asked about that
#: had none** (INBOX 406, measured on `tests/fixtures/help_questions.json`).
#: Kept as edits beside the table rather than rewritten into it, so each
#: entry above still reads as it was written and this block says what the
#: question bank taught: words moved to the topic they name (a note's tags
#: are filing, not capturing), generic words taken off topics they pulled
#: every question towards ("note", "atlas"), and the ways people phrase a
#: thing ("talk to the ai", "pictures", "journal") added where they belong.
_KEYWORDS_ADD: dict[str, tuple[str, ...]] = {
    "capture": (
        "take notes",
        "take a note",
        "make notes",
        "write notes",
        "new note",
        "quick note",
        "quick thought",
        "write a note",
        "make a note",
        "jot",
        "without filing",
        "save a note",
        "create a note",
        "create a new note",
        "add a note",
        "first note",
    ),
    "ask-chat": (
        "talk to",
        "citation",
        "cite",
        "sources",
        "answer from my notes",
        "ask atlas",
        "chat with",
    ),
    "skills": (
        "automate",
        "automation",
        "reorganise",
        "reorganize",
        "reorganising",
        "reorganizing",
        "workflow",
        "routine",
    ),
    "graph": ("see how", "visualise", "visualize", "unlinked", "dotted line", "connections map"),
    "reminders": ("remind", "remind me", "due", "alarm"),
    "dashboard": (
        "home",
        "home page",
        "start page",
        "compact",
        "rearrange",
        "numbers on the dashboard",
    ),
    "library": ("all my files", "old chat", "chats", "everything i have", "my files"),
    "whiteboard": ("board", "draw", "drawing", "sticky", "sticky note", "pen", "infinite canvas"),
    "files-images": ("picture", "pic", "attach", "attachment", "upload"),
    "timeline": (
        "journal",
        "diary",
        "daily note",
        "today's note",
        "last month",
        "last week",
        "what i wrote",
    ),
    "memory": ("forget", "remembers", "about me", "forget everything", "what it knows"),
    "spaces": ("separate", "work and personal", "personal notes", "different notebooks"),
    "statusbar": ("dot", "bottom corner", "at the bottom"),
    "models": (
        "ai model",
        "llm",
        "connect a model",
        "turn off the ai",
        "without the ai",
        "no ai", "need a model", "without a model",
        "local model",
        "which model",
    ),
    "storage": (
        "where is my data kept",
        "back up",
        "disk space",
        "disk",
        "where is my data",
        "data stored",
        "export everything",
        "move my notes",
    ),
    "websearch": (
        "internet",
        "web",
        "google",
        "browse the web",
        "search the internet",
        "search online",
    ),
    "privacy": (
        "private",
        "leave my computer",
        "left my computer",
        "left this computer",
        "where your data went",
        "data leave",
        "sent anywhere",
        "privacy",
        "spy",
    ),
    "undo-bin": ("delete", "by mistake", "bin", "get back", "recover"),
    "voice": ("speak", "speech", "record", "transcribe a recording"),
    "autonomous": ("background", "automatically", "overnight"),
    "command-palette": ("ctrl k", "commands"),
    "extract-notes": ("pull notes out", "split into notes", "from a chat", "out of a chat"),
    "document-history": ("older version",),
    "ocr-workspace": ("scan a document", "scan a page", "read a scan"),
    "writing-checks": ("spell",),
    "guide": ("what is atlas", "who is atlas"),
}

_KEYWORDS_REMOVE: dict[str, tuple[str, ...]] = {
    "capture": ("note", "tag", "category", "categorise", "template", "dictate", "write"),
    "graph": ("mind map", "mindmap"),
    "library": ("search", "find", "filter", "look for", "bookmark", "contents"),
    "privacy": ("password", "lock", "private note", "encrypt", "security"),
    "appearance": ("slow", "laggy"),
    "guide": ("atlas",),
    "storage": ("where is my",),
}

for _topic in HELP_TOPICS:
    _drop = set(_KEYWORDS_REMOVE.get(_topic["id"], ()))
    _topic["keywords"] = tuple(k for k in _topic["keywords"] if k not in _drop) + tuple(
        k for k in _KEYWORDS_ADD.get(_topic["id"], ()) if k not in _topic["keywords"]
    )

HELP_TOPICS.extend([*MID_TOPICS, *TAIL_TOPICS])


#: **Every Settings section, the companion, the faces and the app's layout**
#: (INBOX 430): the second half of the reference, in its own module
#: (help_topics_more.py) so this one stays about how an answer is found.
MORE_TOPICS[:] = map(Topic, MORE_TOPICS)
TOPIC_META.update({topic_id: Topic(meta) for topic_id, meta in TOPIC_META.items()})
HELP_TOPICS[:] = [*map(Topic, HELP_TOPICS), *MORE_TOPICS]
help_targets.apply(HELP_TOPICS)  # each tab-level topic rings its own control (L51)
# The speller reads the help text for the app's own vocabulary (see spelling.set_topic_source).
spelling.set_topic_source(lambda: [*HELP_TOPICS, *MORE_TOPICS])
