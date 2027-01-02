"""The Guide's reference: `HELP_TOPICS`, one factual entry per feature area.

Moved out of `help_chat.py` whole (audit 1031 AI23, 3,740 lines; a pure move,
text unchanged) so that module stays about how an answer is found. This one is
the table the model answers from and Settings, Help lists, plus the keyword
adjustments applied to it. It imports only `help_topics_more` and the speller's
registry, never `help_chat`, so there is no cycle. `help_chat.HELP_TOPICS` is
this list.
"""

from __future__ import annotations

from tessellate.ai import help_page, help_targets, spelling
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
            "proofread", "make concise",
            "generate title",
            "generate a title",
            "title from its words",
            "earlier notes", "notes like this one",
            "draft",
            "tag",
            "category",
            "categorise",
            "write",
            "compose",
        ),
        "body": (
            "The Notes tab's \"Add a note\" line, under the filter row and a divider, opens a card over the list.\n"
            "## Write and save\n- Give it a title and words, or a to-do list, with Note and To-do; Category says where it is filed. The line's To-do icon opens it as a list.\n"
            "- The list does not move. Close keeps your draft, Escape closes and Ctrl+Enter saves.\n"
            "- Or type into \"Capture a thought\" and Save.\n"
            "- Save as draft keeps it unfiled under Drafts. After saving, Write another takes you back to the box.\n"
            "- A local AI files it into a category and suggests tags; you can re-file or edit anytime.\n"
            "- Earlier notes like this one, under Save: up to three as you write (or a count by Save).\n- Press to read (Back closes); Link writes its name at the end.\n"
            "## Add more to a note\n- Add pictures and files (any the chat takes) by paperclip, paste or drop. They wait as removable chips until you save.\n"
            "- There is also Draw for a sketch, a colour, tags and a reminder bell.\n"
            "- Use a template, dictate with the microphone icon or sketch with the palette icon.\n"
            "- \"Improve\" proofreads and makes concise with no model, and you can leave any change out. Rewording needs one.\n"
            "- The Writing room's \"Split into notes\" turns pasted text into several notes by headings, paragraphs and subjects.\n"
            "- With a model it splits by meaning and auto-links them.\n"
            "## Titles and gists\n- A note with no title has Generate title in its ... menu.\n"
            "- With no model it takes the title from the first sentence and is named Title from its words.\n"
            "- A long note's card opens with a one-line gist, its own first sentence under 90 characters.\n"
            "## Formatting\n- The formatting bar sits under the text, with Turn into and Ask Atlas about the selected words. / opens the blocks menu.\n"
            "- It folds to a quiet Formatting row. Press the word or its arrow to open it, and the end arrow folds it.\n"
            "- The choice is remembered.\n"
            "- A formatting toolbar, here or in a document, is one Tab stop: Tab reaches it once.\n"
            "- Left and Right move between its buttons, and Tab goes on to the page."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "ask-chat",
        "keywords": (
            "ask",
            "chat",
            "agent",
            "agent mode",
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
            "\"Ask your notes\" (Notes tab) and the Chat tab both answer from saved notes.\n"
            "## Ask a question\n- The notes it used sit beside the answer, each saying why it is there.\n"
            "- Enter asks and Escape clears the question.\n"
            "- The clock button answers from your notes as they were on a day you pick.\n"
            "- Before the first answer, Try asking offers questions your notes can answer and Ask again your own; its ... menu forgets one or all.\n"
            "- An empty chat greets you with what is due today or your newest note.\n"
            "## Who answers\n- The AI switch picks who answers. Off, or with no model running, the answer is quoted from your notes.\n"
            "- That answer is marked Composer, from your notes; press the badge to read how.\n"
            "- Ask and Chat also see your tab and last actions, locally.\n"
            "## What it can work out\n- Sums, conversions (at the dated rates named), the time and days until a date work, model or not.\n"
            "- \"what did I do last week\" recaps every change, by day.\n"
            "- Short follow-ups (“and last week?”, “why?”, “shorter”, “no, the gym one”) are read with the question before.\n"
            "- A cited board, map or document opens in its own place.\n"
            "- An answer can end with an offer as a link, or a chart (see Offers and charts in an answer).\n"
            "- A note's ... menu, under Atlas, has Explain this note: read aloud, with links and why.\n"
            "## Let it change things\n- With no model, Chat also acts (remind me to..., pin or delete the X note), with Undo.\n"
            "- Agent mode (a toggle in Chat) needs a model, and lets it search, link, tag, organise and create.\n"
            "- It asks first before changing or removing anything.\n"
            "- After it reads a web page or a clipped or imported note, every change and web request asks first.\n"
            "- Conversations save and rename in the sidebar.\n"
            "- The same agent opens over any tab with {keys:askAgent}, or from More on a phone.\n"
            "- It runs with no model, numbers answers like Chat, and {keys:undo} takes back its last write."
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    },
    {
        "id": "skills",
        "keywords": ("skill",),
        "body": (
            "Skills are saved requests (such as \"Summarise my week\"), in the Skills list under the chat box: find one and press it to run it.\n"
            "## Run one\n- Built-in skills ship with the app; add your own in Settings, Skills (New skill).\n"
            "- A skill uses the AI's tools, so it does the work, not just describes it.\n"
            "- Start a Chat message with dry run: and Atlas says what it would change, without changing it.\n"
            "- A step that asks you something waits for your reply; a finished run ends with Run again.\n"
            "- Untick a wrong tag or link, then Confirm.\n"
            "- A skill can also be a Markdown file saved in the skills folder that Settings, Skills names; it is listed without a restart.\n"
            "- A skill another program saved is marked From and its name in the Library.\n"
            "- Each change such a skill makes asks first until you edit the skill.\n"
            "## With no model\n- With no model running, these built-in skills run from your notes, and are labelled so.\n"
            "- Summarise my week, Daily review, Catch up on a topic, Find loose ends, Auto-tag my notes.\n"
            "- Also Link related notes, Tidy suggestions, Notebook health check and Find notes worth combining.\n"
            "- Pin the chats I return to, Archive stale notes and Fix my links show a card: untick what to leave, then Confirm.\n"
            "- \"Make me a form for …\", or a table or board with columns, gives a card that saves as a note.\n"
            "- The others are marked (needs a model) in the menu; Needs a model on the Library tab connects one.\n"
            "## Limits and help\n- Research a question searches the web at most three times and reads five pages a run.\n"
            "- It is hidden while Web search is off in Settings.\n"
            "- Asking \"how do I back up my notes\", \"run a skill\" or \"help me with the app\" gets the Guide's steps and a button, with no model.\n"
            "- A how-to your notes hold is still answered from them."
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
            "The Graph tab shows your notes as a map, with links and threads drawn between them. Show, Similar notes in Options adds lines between notes with a similar meaning.\n"
            "## Look around\n- Contacts, beside Options, maps people instead of notes.\n- Search highlights matches, dragging rearranges, and the legend toggles categories on and off.\n"
            "- A screen reader finds the matches in a hidden list.\n"
            "- The ? by the count explains it; a big map's names follow its dots.\n"
            "- The corner strip zooms out, in and fits, and arrow keys move along it. Ctrl+Plus (or Ctrl+=) zooms in, Ctrl+- out and Ctrl+0 fits.\n"
            "- A hub's lines run straight and faint until you point at it.\n"
            "## Search the map\n- The Graph's search box reads filters as well as words: \"connected to Harbor\", \"untouched since June\", \"tagged work\".\n"
            "- Also \"pinned\", \"with pictures\" and \"edited last week\". Other words still have to match, though a slip still finds one.\n"
            "- The box says how many notes match. Enter jumps to the next match, Shift and Enter back, Esc clears the search.\n"
            "## A note's panel\n- Press a note for its panel: Open, Focus, Pin and Link are at its foot and the ⋯ holds the rest.\n"
            "- Focus narrows the map to the notes near that one; the chip beside the count names it. Show all, or Esc on the map, returns.\n"
            "- The focused dot keeps a ring and its name, and the chip by the count says which note.\n"
            "- Trace, in the ⋯ menu, shows how two notes connect: press both, or search for each and press Enter.\n"
            "- The panel follows its note as you pan and zoom. Drag its title and it stays there until you close it.\n"
            "## Mind maps and topics\n- Mind maps (drawn by you, not the automatic graph) are made and managed from the Library.\n"
            "- A mind map's topics are notes, kept out of Notes and Recently added; a search finds them.\n"
            "- After Enter names a topic, typing renames it.\n"
            "- In Chat, ask “what topics do I have” or “notes in the X topic”, and each topic named opens on the graph.\n"
            "- Chat also takes \"rename the glaze topic to Pottery\" or \"merge the glaze and kiln topics\"."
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
            "Reminders groups items into Overdue, Today, Tomorrow, Next 7 days, Later and Done.\n"
            "## Add one\n- Add a reminder on the Reminders tab: type plain words in the box (New reminder goes there) and press Add.\n"
            "- “probably around 7pm” reads as the time; “when I get home” is left off.\n- Chips under it show how it was read. A chip's pencil edits it, and a dashed chip adds a missing one. More options has every field.\n"
            "- Quick set adds your usual times.\n- An unclear or past time is asked about.\n- A day with no time is set at your usual hour, else 9:00. The row says Time assumed; press it to change.\n"
            "## Several, or no date\n- \"next friday\" works.\n- \"Call mum tomorrow at 9 and pay rent on Friday at 5pm\" sets two.\n"
            "- Pasted lines are listed, then added together.\n- With no date, Keep without a date puts it in your Tasks Inbox.\n"
            "## From elsewhere\n- Or say \"call mum tomorrow evening\" in a note.\n"
            "- Tell the chat \"I need to call the dentist on Friday\" and press its chip.\n"
            "- Select words in a note, then Set a reminder.\n"
            "- Remind me is on a note's, document's, board's and file's ⋯ menu, and in the / menu.\n"
            "- A row opens what it is about; right-click or hold it for its ⋯ menu.\n"
            "- The chat also answers \"when is my dentist reminder?\" and does \"push the dentist reminder back a day\".\n"
            "## Look after them\n- Double-click a row to edit. Ctrl or Shift+click picks several: Done, Move or Delete.\n- Snooze: ten minutes, an hour, or tomorrow at 9am.\n- A reminder can repeat daily, weekly or monthly, under More options.\n- Set a priority, or an alert \"1 day before\".\n"
            "- Or type \"every weekday\", \"last working day\", \"for 4 weeks\", \"until March\" (excluded), "
            "\"not in August\", \"except 25 December\", \"except bank holidays\".\n"
            "## Notifications\n- Notifications fire on the minute while a tab is open, with Done and Snooze on them.\n"
            "- The desktop app notifies when closed.\n"
            "- If notifications are off, the list says so once; Settings, General has Allow. Quiet hours are there too.\n"
            "- A due reminder still chimes. The x hides the “notifications are off” line on this device."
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
            "how do i see what changed",  # longer than the release list's "what changed"
            "quiet topics",
        ),
        "body": (
            "The Dashboard is the at-a-glance home: what is due, a search box, Quick access tiles and widgets.\n"
            "## The greeting\n- A plain hello comes in your persona's voice, with one true line only when there is one.\n"
            "- That line is an overdue reminder, what is due today, a checklist left open or a milestone.\n"
            "- A line composed from your notes says what you wrote today or last, worded differently now and then.\n"
            "- \"N notes to sort\" counts the notes with no category; press it to open Tidy and file them.\n"
            "- It also shows a pattern your notes show, such as a subject you keep writing about. Tidy lists them.\n"
            "## Widgets\n- Widgets include reminders, recent notes, stats, your streak, Most opened this month and Filings to check; Today lists what is overdue or due, tasks included, with ticks.\n"
            "- Cards due is there too, off until you add it.\n"
            "- Customise, beside the search box, has Edit layout and Widgets to show, hide and rearrange them.\n"
            "- Drag a card into any column; its menu has Move left and Move right. The layout is remembered per user.\n"
            "## The Digest widget\n- The Digest widget is your day with no AI: what is due, open questions and what changed since yesterday.\n"
            "- It also has new lows and highs in numbers you keep and quiet topics. Each opens its note.\n"
            "- With a model running and Save power off, it rewords the counted lines, keeping every number and link.\n"
            "- Quotes are never reworded.\n"
            "- The Digest's week, on request, is written by Atlas or, with no model, composed from your notes.\n"
            "- It covers what you made, edited and binned, and what is overdue and coming."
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
            "The Library is everything already made, in one searchable, filterable place.\n"
            "## What is in it\n- Notes, documents, chats, files and tags.\n"
            "- Also Bookmarks (websites you visit often), Contents (an outline of the whole notebook) and Skills.\n"
            "- Other sub-tabs are Documents, Boards & maps (whiteboards and mind maps), Images and Files.\n"
            "- Documents show as rows or cards, by the Rows and Cards buttons beside Sort, with first lines or picture.\n"
            "- Each sub-tab's top bar ends with a ? that says what it holds.\n"
            "## Chips and search\n- Cards are one height a row; a run of the same time is said once, and hovering shows it; a picture's date and note are in its ⋯.\n- An empty page keeps its create button at the top; search, sort and filter wake once there is something.\n"
            "- Filter chips narrow All to one kind. Filter can also {name:matchMeaning|low} or include the bin.\n"
            "- The Highlights chip lists every passage you marked in a note, each with its note.\n"
            "- The Activity chip lists everything you and Atlas did, by day. Export activity saves a spreadsheet: when, who, what, which item.\n"
            "- Events about private notes are left out of it.\n"
            "- Search reads the Graph's filters (\"connected to Harbor\", \"tagged work\", \"pinned\", \"untouched since June\"). Slips still match.\n"
            "- A chat found by words inside it opens at the message that has them.\n"
            "## Drop files in\n- Drop files anywhere to add them: pictures to Images, sound to Recordings, words become documents, the rest goes to Files.\n"
            "- On the Notes tab, .md and .txt files become notes instead, with Undo."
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
            "The document editor opens from Library, Documents, and writes text, data, diagrams and code.\n"
            "## Write and view\n- The four document views are Live (renders as you write), Source, Split and Read.\n"
            "- Enter in the title moves to the body.\n"
            "- Insert opens the / menu (Image opens a file picker; it takes MP4 or WebM video as a player).\n"
            "- A mermaid code block draws as a picture in Read, Live, chat, Ask replies, prints and the HTML export.\n"
            "- The \"/\" menu's Diagram makes one, or write any Mermaid diagram: sequence, class, state, ER, Gantt, pie, mind map or timeline.\n"
            "- Press a diagram in Live to edit it. A block it cannot read stays as code, with the reason.\n"
            "## Find and name\n- The Library list's ... menu has Suggest a name.\n"
            "- Search documents reads a time window: \"harbor last week\".\n"
            "- The menu's Map the headings turns its headings into a new mind map.\n"
            "- A table's menu has Chart this table.\n"
            "## Check and save\n- Unsaved words are kept per document for two weeks.\n"
            "- \"Check with AI\" reviews a document for wording issues a spellchecker can't catch.\n"
            "- Download as and Print open one dialog (PDF, Word, HTML, Markdown, plain text) with its pages beside it: see printing a document.\n"
            "- Share a document by sending that file, or with Copy app link in the ⋯ menu.\n"
            "- A code file prints as monospaced code with line numbers.\n"
            "- A note has no PDF export of its own. Press Select, then More, Write a document, and download that as PDF.\n"
            "## The status bar\n- The status bar counts characters, words, lines and reading time. An emoji is one character.\n"
            "- A code file shows lines, characters and language instead. Past 200 lines, the cursor's place adds how far through you are.\n"
            "- The type button lists file types; Markdown is rich text, a .mmd diagram opens beside its picture (Library, Diagrams).\n"
            "- Line numbers (on for code): right-click the left edge, the ⋯ menu or {keys:palette}. Tab and Shift+Tab indent.\n"
            "- The status bar shows the indent (Spaces: 4 or Tabs). Press it to change it for that document, or detect it from the file."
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
            "The whiteboard (Library, Boards & maps) is a pannable canvas for sketches and note cards together.\n"
            "## Look around\n- Hover (or focus) a Library tile for a larger preview beside the sidebar; Escape or a drag hides it.\n"
            "- Freehand sketches also appear in the Library's Images sub-tab.\n"
            "- A board's background colour and image are kept with the board.\n"
            "- Fit (Shift+1) goes into the canvas you can see, clear of an open sidebar, Format panel, top bar and dock.\n"
            "- It refits when one opens or closes, until you pan or zoom yourself.\n"
            "## Export and paste\n- Board, Share and save, Export saves PNG (1x, 2x or 3x, transparent if you like), JPG, WebP, SVG or PDF.\n- The file has the board's name and title; Title there leaves the title out.\n"
            "- PDF can be A4 or Letter, per frame or tiled. A zip with its notes is there too.\n"
            "- Copy image (also in {keys:palette}) puts the picture on the clipboard, and Copy as SVG in {keys:palette} copies SVG text.\n"
            "- Right-click a selection for Export selection, Copy as image and Copy as SVG.\n"
            "- Paste text from another app onto a board: a link becomes a link box, one line a text box, a list a grid of stickies.\n"
            "## Work with items\n- Drag an item to move it, or type its X and Y in the Format panel.\n"
            "- A note's menu, Add to a board or map, has Undo.\n"
            "- The bar over a selection starts with Open, Crop, Add row or Rename, then colour, line and words. Order is in More.\n"
            "- In the command palette, say what to do with the selection or board: \"arrange as a grid of 3\" or \"align left\".\n"
            "- \"put them in a row\", \"stack them\", \"space them evenly\" and \"same width\" work too; Undo takes it back.\n"
            "- Draw a link with the connector (C), from one card to the other. It ends in an arrow.\n"
            "- The bar over the rail sets its ends while the tool is held.\n"
            "## Stacking, days and erasing\n- Strokes and cards stack in one order; a new one goes on top, frames under all.\n"
            "- A sticky that names a day shows it as a chip at its foot; press it to set a reminder for a day still to come.\n"
            "- The eraser works with touch and a pen too."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "files-images",
        "keywords": ("image", "photo", "caption", "ocr", "vision", "scan", "pdf", "file upload"),
        "body": (
            "Pictures, scans and PDFs, and what the app reads from them.\n"
            "## What is read\n- Every image is read up to three ways: an AI caption, a reading by a vision model and RapidOCR text, which comes with the Windows app.\n"
            "- All of them are editable and searchable. The viewer says how sure the reader was.\n"
            "- While one runs, the picture's tile and the open viewer show a Reading or Captioning chip.\n"
            "- A scanned PDF is read page by page by a text-reading model, chosen or automatic, or by RapidOCR.\n"
            "- One named only by a stamp goes by its note, its description or its date until you Rename it.\n- A file attached to a note says nothing.\n"
            "## In Files\n- Text opens a file's words and Read this reads it.\n"
            "- A wide window shows the pointed file beside the list, with first page, words and where used.\n"
            "- Attach from Library adds an image to any note.\n- Paste a picture or file on the Library, drop it in the window, or use Upload a file in the command palette.\n- One pasted into something not saved yet stays on this device, through a reload, until you save.\n"
            "## Pictures on boards\n- A picture on a board or map stays there, unlisted and unread.\n"
            "- Right-click it: Library, Add to the image library, or press Save beside Library in Format.\n"
            "- Captions, under More there, draws a caption under it: on a board, or under pictures in a note's popup in the Graph and its timeline view.\n"
            "- The popup's menu has Show picture captions."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "timeline",
        "keywords": ("timeline", "search the timeline", "search a month", "find a week"),
        "body": (
            "The Timeline tab lists what you wrote newest first, grouped by day, week, month or year. Auto picks the grouping.\n"
            "## Views and filters\n- The feed opens on today with the week ahead above it. An empty day ahead has Add.\n"
            "- It shows as a feed, a sortable table, or a calendar of a month, a week or a day.\n"
            "- Kinds chooses notes, boards and maps, documents, reminders, goals and images (off at first).\n"
            "- Only a plain note has no icon; one placed by a date it names or a meeting has one.\n"
            "- Options sets the grouping, Group by (category, tag or thread), Show group and the Time range.\n"
            "- On this day shows today's date in earlier months and years (Time range).\n"
            "- Search reads whole notes, and days: yesterday, invoices last week. A chip says which; press it for all.\n"
            "- \"In Find\" opens what is not here.\n"
            "## Zoom and jump\n- In the feed, Ctrl and the wheel, a pinch, or plus and minus on a row make the date groups finer or coarser.\n"
            "- Press or drag the strip at the right edge to jump.\n"
            "- Options, Dates beside the strip hides its labels.\n"
            "- Shift and drag, or Options, Review some days, reads a span with its notes beside it.\n"
            "- The chip under the daily strip turns On this day on and off, and the menu beside the month narrows to one year or goes back.\n"
            "## Where a note sits\n- A note that names a day (\"on Friday\") sits there and says All day. One with a time shows the time.\n"
            "- A note that names more days is on each, once a day, with the line that names it.\n"
            "- A range (\"away 3 to 7 March\") sits on its first day and runs through the last in the calendar.\n"
            "- A daily note is an ordinary note whose title is its day, such as 2026-09-13.\n"
            "- The button beside the strip's month opens or starts one, and the note's head steps a day back or on.\n"
            "- After two days running with a daily note, the strip's head counts the days in a row.\n"
            "- A week or more with nothing written shows a line. What happened here? starts its first day's page.\n"
            "- A follow-on note branches off the line."
        ),
        "badge": {"label": "Timeline", "tab": "timeline"},
    },
    {
        "id": "memory",
        "keywords": ("remember", "passive capture", "auto capture", "learn about me"),
        "body": (
            "Tessellate picks up small facts and preferences as you write and chat, always asking first.\n"
            "## Suggestions\n- Accept or decline each suggestion in the chat; review or forget it in Settings, What it knows about you.\n"
            "- A suggestion also waits at the top of the list until you answer, and nothing is used until yes.\n"
            "- Standing instructions, such as \"always answer in British English\", hold in every conversation.\n"
            "## The page\n- What it remembers comes first: edit, turn up or down, switch off or remove one.\n"
            "- There you can pick an answer style or Forget all of these.\n"
            "- Then what it learned from you and from your notes, Stop learning, and Export or forget.\n"
            "- What it remembers also lists patterns you confirmed, to edit, remove or mark not right.\n"
            "- Two cards on the same notes offer Merge.\n"
            "- Forget everything empties all it remembers and learned, with Undo, and never touches your notes.\n"
            "## Tiers\n- Each memory's three-dot menu sets a tier.\n"
            "- Always in the prompt goes with every message, up to a small limit.\n"
            "- Recalled when it applies goes with a question that shares a word with it.\n"
            "- Keep, never send keeps it for you only.\n"
            "- A move has Undo, and nothing moves or goes by itself."
        ),
        "badge": {"label": "What it knows about you", "section": "memory"},
    },
    {
        "id": "spaces",
        "keywords": ("space", "workspace", "separate notebook"),
        "body": (
            "A space is a separate notebook in the same app, with its own notes, documents, chats and tags.\n"
            "## Switch and see\n- Switch or create one from the picker at the top of the sidebar. \"All spaces\" shows everything.\n"
            "- Switching swaps what you see with no reload, so the tray and Undo carry across.\n"
            "- An Undo made in another space takes you back to it first.\n"
            "- A second window of the app follows a switch made in the first, and an answer still on its way from the old space is dropped.\n"
            "- The dashboard line under the greeting names the space and counts its notes, documents and boards.\n"
            "## Move and export\n- Export this space, in Edit space, downloads its notes, documents and boards as a zip.\n"
            "- Nothing from another space goes in, and a locked private space asks to unlock first.\n"
            "- The export button on a space's row in the picker does the same.\n"
            "- One thing of any kind (note, document, picture, file, recording, link, reminder, contact or chat) moves from its own ⋯ menu, with Undo.\n- Selected notes move with Move to space under the selection bar's More, files and reminders with them.\n"
            "- When they link to notes staying behind, it asks whether to bring those too.\n"
            "- Moving keeps every link. The link's chip names the other space, and both notes list it.\n"
            "## Delete or lock\n- Deleting a space asks whether to move everything to another space (the default) or delete everything in it.\n"
            "- Delete everything skips the bin and cannot be undone, so you type the space's name to confirm.\n"
            "- A category both spaces have is merged.\n"
            "- A space can be private: Private in New space or Edit space seals everything in it."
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
            "Settings, Appearance controls theme (light/dark/system), accent colour, fonts, density, glass and background. Its row of section buttons (Themes, Colour, Text, Glass and more) opens a section and goes to it.\n"
            "## Motion and comfort\n- There are High-contrast and motion options for comfort and accessibility.\n"
            "- Motion is Follow the system (the default), Always on or Off.\n"
            "- Follow the system stills Atlas, background art, the Graph and whiteboard when your browser asks for less motion.\n"
            "- Interface animations (on by default) are short menu, dialog and tab effects, and a button's press.\n"
            "- They play even with Motion off, except a menu's spring and arriving rows. Turned off, all are instant.\n"
            "- The app's logo stops if either is off.\n"
            "- Reveal replies lets a no-model reply rise a block at a time. Motion off fades it, and off shows it at once.\n"
            "## Type and density\n- Font and Density (Text & layout) are lists you pick from.\n"
            "- Readable (Atkinson Hyperlegible) keeps l, I and 1 apart. Lexend is wide and even, Literata a book serif, OpenDyslexic for dyslexia.\n"
            "- Density's Auto (the default) is Compact on a window 700px tall or less, else the look's own spacing.\n"
            "- The sliders' numbers (Zoom, Corner rounding, Blur) type in too.\n"
            "## Glass and speed\n- Settings, Appearance, Glass has four kinds: Clear, Light, Frosted and Thick. Each sets opacity and blur.\n"
            "- New looks Ice, Smoke, Dew and Opal each wear one. Change either; less Opacity shows more.\n"
            "- Shine lights a panel's top edge. Glass panels off makes them solid. Glass controls puts buttons, switches and tabs in glass.\n"
            "- Performance mode turns off blur, large animations and background, and slows graph physics.\n"
            "- Auto switches it on at 2 cores or 4 GB or fewer, and On or Off overrides that.\n"
            "## Open it beside the app\n- The Appearance panel holds the same settings: Pop out, {keys:palette}, Appearance, or right-click the theme button.\n"
            "- It has a strip of sections and a Peek button.\n"
            "- Full screen: the top bar's arrows button, F11 (Focus mode on a document) or {keys:palette}."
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
            "The status bar is the strip along the bottom of every screen.\n"
            "## When it hides\n- It hides until the pointer meets the bottom edge when the window is under 650 pixels tall.\n"
            "- Hide until needed (Settings, Appearance) does the same at any height.\n"
            "## What it shows\n- It shows what the local model is doing. A grey sparkle with a slash means no model is connected.\n"
            "- The notebook works with no model.\n"
            "- At rest it shows open reminders. A job, timer or something needing you (reminders due, offline, battery saver) replaces them.\n"
            "## Buttons\n- Find anything, back, forward, undo and redo are always there. Right-click back or forward for where you have been.\n"
            "- The ⋯ holds the Guide ({keys:askAtlas}), Commands ({keys:palette}), the agent, your note count, the tray, other devices ({keys:lanPanel}) and Navigation history.\n"
            "- One with news comes out beside the ⋯: the agent working or asking you something, cards in the tray, a device using the app.\n"
            "- In Recent places, X or Delete removes a row and Clear this list keeps where you are.\n"
            "## Badges and choosing\n- The offline and power-saver badges and the running-job slot appear only when there is something to say.\n"
            "- Hover or press a badge, or Tab to it and press Enter, to read what it means.\n"
            "- Settings, Appearance, Status bar chooses which of the rest to show."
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
            "See every key in the app and change any of them.\n"
            "- Press {keys:help} for the full list of keys. Settings, Keyboard shortcuts rebinds any of them.\n"
            "## Change a key\n- Press its keys, marked with a pencil, then the new ones, or Remove keys. The field above finds one.\n- A setting with a shortcut shows its keys beside its name: press them to change them. On a Mac, Cmd works for Ctrl.\n"
            "## Everywhere\n- {keys:palette} command palette, {keys:findAnything} find anything, {keys:find} find on this page (in a note you edit, that note).\n"
            "- / jumps to search (Chat and Graph have their own), {keys:undo} undo, {keys:redo} redo (phones: More, Commands).\n"
            "- {keys:navigateBack} and {keys:navigateForward} back and forward, {keys:renameRow} rename, {keys:takeOffer} to an offer under the caret, double-click Notes or Library for their first sub-tab.\n"
            "- {keys:settings} settings, {keys:toggleTheme} light or dark, {keys:toggleCompanion} companion (show or hide the companion), {keys:screensaver} start the screensaver, {keys:viewBackground} see the background without the app.\n"
            "- Ctrl+R or F5 reload, {keys:forceReload} reload clearing cached files.\n"
            "- Press t then a letter to jump to a tab (m works too).\n"
            "## Make something\n- {keys:newNote} new note, {keys:quickNote} Quick note, {keys:newDocument} new document (in code, Debug), {keys:todaysNote} today's note, {keys:save} save.\n"
            "- {keys:pasteNote} paste as a note, {keys:recordMeeting} record a meeting, {keys:lanPanel} other devices.\n"
            "- {keys:quickSketch} sketch pad, {keys:whiteboard} whiteboard, {keys:toast} the newest notice.\n"
            "## AI\n- {keys:askAgent} popup agent ({keys:editorMenu} away from writing adds the command list; its menu has Open in chat).\n"
            "- {keys:askAtlas} Ask Atlas, {keys:newChat} new chat, {keys:agentMode} Agent mode.\n"
            "- {keys:stopAI} stop the answer, {keys:attachNote} clip a note to your next question.\n"
            "- {keys:inlineAi} write at the cursor, {keys:selectionActions} act on selected text, {keys:marginNote} the earlier note beside your writing.\n"
            "## Fixed keys\n- Escape and the other keys every app shares cannot be rebound, so you can always close the dialog you rebind in."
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
            "model by task", "built-in model", "without ollama",
        ),
        "body": (
            "You do not need to use a model: without one, Atlas answers from your notes. Connect a model in Settings, Models, which picks the chat model and an optional smaller one for background jobs.\n"
            "## Connect one\n- Any OpenAI-compatible server works, such as Ollama, LM Studio, llama-server, Jan or vLLM.\n"
            "- No server at all: install the Built-in model bundle in Settings, Packages, then pick Built-in.\n"
            "- Ollama is at ollama.com; capturing notes and keyword search work fine without it.\n"
            "- A blank address means the usual one: Ollama :11434, LM Studio :1234/v1.\n"
            "- A hosted model (ChatGPT through the OpenAI API, say) works once {name:keepAtlas} is off; notes then leave.\n"
            "- Until one is connected, the page says that its built-in composer answers, with no AI.\n"
            "- There is no single switch for Atlas: stop your model server and answers come from your notes.\n"
            "- To keep a model connected but leave plain Ask off it, set Who answers plain Ask to Quoted from your notes.\n"
            "## Choose and tune\n- Sampling parameters (temperature, top-p, top-k, min-p, repeat penalty) start at the model's own advice.\n"
            "- Change one only for a reason; Reset puts it back.\n"
            "- Pick the model by task, off by default, sends short simple questions to the {name:backgroundModel|low}.\n"
            "- Longer ones stay with the chat model. This needs two or more chat models and a {name:backgroundModel|low}.\n"
            "- A model you pick for a feature, or with Regenerate with, always wins.\n"
            "## The No model connected banner\n- It sits above Ask, Chat and the writing desk, and Atlas still answers from your notes.\n"
            "- Its close button hides it until the next start of the app.\n"
            "- Under {name:modelServer}, Hide the \"No model connected\" notices hides it for good, saved on this device.\n"
            "- Or press Hide these notices, the eye beside Connect a model; Show them again is in the toast."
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
            "Everything lives in a data folder you control: the notebook database, uploads, and daily local backups.\n"
            "## Save copies\n- In Settings, Import & export, Export your data saves notes as Markdown, JSON or CSV.\n"
            "- Export full backup saves everything in one file, sealed with a password if you like.\n"
            "- Under Backups, Back up now copies at once, Restore puts one back, Look inside searches it and takes one thing out.\n"
            "- Restore from a file reads a full backup.\n"
            "- Export notebook folder saves each note as markdown with its attachments. Unzipped, Obsidian opens it as a vault: titles, links and boards work.\n"
            "- It also saves documents, boards, pictures, recordings and bookmarks.\n- From a Tessellate folder reads it back. A note you changed in the files comes in beside the one here.\n"
            "## When a save cannot land\n- With the app away, the disk full or the drive unplugged, a note waits on this device and goes in by itself.\n"
            "- A board change waits the same way. One the app refuses stays on the tab until you discard it.\n"
            "## When the disk is full\n- Notes still save: room is kept aside in the folder for this. Pictures, files and backups wait.\n"
            "- Find room, on the notice, lists what takes the space. Press a kind to clear some.\n- The notice goes once there is room, and the room is kept aside again.\n"
            "## Find the folder\n- Settings, About names the folder, and its Health section says how big it is.\n"
            "- Health also lists where the space goes, by kind: the notebook, files, pictures, the bin, what only backups hold, optional features and everything else, its biggest things by name."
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
            "With no model, Ask and Chat still help you study your notes.\n"
            "## Quizzes\n- Quizzes run in Chat, model or none (Ask points there).\n"
            "- \"quiz me on lecture 5\" asks from definitions, bold terms and lists; \"quiz me\" offers notes.\n"
            "- \"yes\" quizzes a mix.\n"
            "- Answer in your own words; \"hint\", \"skip\", \"how did I do\" and \"stop\" work.\n"
            "- Ask for a \"multiple choice\" or \"true or false\" quiz, or say it mid-quiz; \"no multiple choice\" goes back.\n"
            "- After a score \"yes\" retries the misses.\n"
            "- \"Save this quiz\" keeps it in the Library (Quizzes); \"save them\" keeps flashcards (Flashcards).\n"
            "- Both open in Chat again.\n"
            "## Revision\n- \"Make flashcards from this note\" (or \"Uni\") writes cards.\n"
            "- \"study flashcards from\" shows one at a time: flip, then got it or again.\n"
            "- \"What are the key terms in lecture 5\" lists definitions; \"summarise lecture 5\" shortens by section.\n"
            "- Say \"more\" or \"shorter\" to adjust the summary.\n"
            "- \"What's due this week\", \"what's left to do\", \"plan my week\" read reminders, dates and checklists.\n"
            "- \"Which days did I write in May\", \"did I write every day\": days written on.\n"
            "- \"The oldest tasks\", \"newest checklist items\", then \"and the newest one\": open items by the day written.\n"
            "- So do \"when is my exam\" and \"how long until the exam\".\n"
            "## Sums and text\n- It does percentages, marks needed, dates (\"what day is 3 weeks from friday\", \"how many days since 1 october\") and word counts.\n"
            "- It defines common study terms your notes do not cover.\n"
            "- \"pick one of pizza, sushi, tacos\", \"what week is it\" or \"is 2028 a leap year\" need no model.\n"
            "- So do \"unix time now\", \"log 100\" and \"2(3+4)\".\n"
            "- \"Uppercase: hello\", \"sort these lines: ...\" and \"count characters: ...\" work on an unsaved draft.\n"
            "## Follow-ups\n- After a due or plan list, \"the second one\" and \"why\" explain a line.\n"
            "- \"What did I write about databases this week\" lists dated notes; \"outline lecture 5\" shows headings.\n"
            "- \"turn it on\" links a switched-off tool's switch, never flipping it for you.\n"
            "- Every answer about a note is that note's own words."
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
            "Web search is opt-in.\n"
            "## Turn it on\n- Turn it on in Settings, Web search, or with the Web button in Chat (it asks first).\n"
            "- With web on, a press opens the panel, or turns web off if it is open.\n"
            "- Only your search words go out, never your notes, nor a question about your own records.\n"
            "- A search with a note's words, or a page you did not name, asks first and shows it.\n"
            "## Where it works\n- In Agent mode the assistant looks things up when asked.\n"
            "- A Chat question your notes miss is answered from pages found, each line cited by address.\n"
            "- Ask, and Chat's Ask mode, never search the web; the Web panel still searches by hand.\n"
            "- Pages sit in the Web results fold: a title reads one as text, the arrow opens it outside.\n"
            "- Paste a link and ask to read it: with no model you get main points, terms and sections.\n"
            "- With web search off you are told and given the setting.\n"
            "- In the reader, Analyse this page lists key points and terms on this device, sending nothing.\n"
            "## If it does not run\n- The Web panel says SearXNG is stopped as it opens, with Start.\n"
            "- If SearXNG is down, the reply and Web panel offer \"Start SearXNG\" or \"Install SearXNG\".\n"
            "- The reply also offers \"Set it up in Settings\", \"Open the web panel\", \"{name:otherSearch}\" and \"Search my notes instead\".\n"
            "- With SearXNG chosen and no address saved, the reply says it is not set up and links it.\n"
            "- Banter or a doubtful word is never sent unasked. It asks whether you meant your notes or the web.\n"
            "- For Docker: docker run -d --name searxng -p 8888:8080 -v searxng:/etc/searxng searxng/searxng.\n"
            "- Then press Auto-detect."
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
            "sealed",
        ),
        "body": (
            "Yes, it works offline: Tessellate runs on this computer and needs no account or internet. With no model connected it still answers from your notes.\n"
            "## What stays private\n- Private notes and their attached files are kept encrypted on disk, with a key made from your password.\n- Settings, Privacy, Check my private notes says whether each one is sealed, and seals what is not.\n"
            "- The app sends no usage data, and nothing leaves your computer unless you ask. It listens only on this computer.\n"
            "- That means web search, a download or a hosted model.\n"
            "- Nobody else can open the notebook over your network until you turn on Other devices.\n"
            "- That is in Settings, Account & security; notes that are not private sit readable in the data folder.\n"
            "## See and block connections\n- Settings, Privacy, Where your data went lists every connection made, Since launch or All time.\n"
            "- Each place is one row saying what it was for; its addresses are under Addresses.\n"
            "- The app records every connection and address lookup itself, so nothing leaves unlisted.\n"
            "## The chip and the lock\n- \"Nothing left this computer.\" means none.\n"
            "- The Local chip in the top bar (Local, Local network or Online) opens that record.\n"
            "- On a phone it is a row in the top bar's More menu.\n"
            "- Settings, Privacy, Offline lock refuses every connection past this computer and your network.\n"
            "- Refusals say why, even when a feature's own switch is on.\n"
            "- A server named with no dot counts as internet, so use its address or a .local name."
        ),
        "badge": {"label": "Privacy", "section": "privacy"},
    },
    {
        "id": "archive",
        "keywords": ("archive", "archived", "shelved", "out of the way"),
        "body": (
            "Archiving keeps a note, chat or document but takes it out of everyday lists.\n"
            "## Not the bin\n- It differs from the bin: nothing archived is ever auto-cleared or at risk of deletion.\n"
            "## Archive and restore\n- The action is in each item's own menu, next to Delete but not grouped with it.\n"
            "- Chat archives notes from a sentence, such as archive the old trip notes. The card counts them, and Undo restores.\n"
            "- Find them in the Library's Archived filter (also in the Notes ... menu), where Unarchive brings them back."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "undo-bin",
        "keywords": ("undo", "redo", "recycle bin", "restore", "deleted", "trash"),
        "body": (
            "Undo and Redo cover everything you change in your notebook.\n"
            "## The bin\n- A deleted note, board, document or anything else goes to the bin, where Restore brings it back; Restore all takes every one, or those you tick.\n"
            "- It holds reminders, bookmarks, goals, contacts, pictures, files, recordings and OCR readings too, and each comes back whole.\n"
            "- The Notes sidebar ends with Bin. In the Library: Filter, then Include the bin. {keys:palette} has Open the bin.\n"
            "- A note's toast has Go to bin.\n"
            "- In the bin's strip, Restore all brings back everything at once, with one Undo. Empty the bin clears it for good, after asking.\n"
            "- Reminders of a deleted note stay set, and the notice says so. Deleting it for good unlinks them, after asking.\n"
            "- A deleted space, board library, past question or learned note (even after Forget everything) is kept for two weeks.\n"
            "## Undo and redo\n- {keys:undo} undoes, {keys:redo} or Ctrl+Y redoes, and the status bar's buttons do the same.\n"
            "- An open board, mind map or document has its own history. Elsewhere it is the app's.\n"
            "- The app's lasts for the session: after a reload or a restart it starts empty.\n"
            "- But a board, a mind map and a document keep their last hundred steps.\n"
            "- Four things have no Undo: Delete for good, Empty bin, sending a chat message, and asking the model.\n"
            "- Sign-in, lock and background work are not undone either.\n"
            "- In a text box, Ctrl+Z undoes typing. Escape puts an Undo notice away, and Ctrl+Z still undoes.\n- {keys:toast} goes to the newest notice's button from anywhere and back; in a window, so does Tab past its end."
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
            "The microphone on the note composer dictates a note using local Whisper. Nothing is sent anywhere.\n"
            "## Record\n- \"Record a meeting or lecture\" (the command palette, {keys:recordMeeting}) or \"Voice note\" keeps the audio, saved every 2 seconds.\n"
            "- A meeting's Record into it does the same. It works with no package.\n"
            "- Closing the recorder keeps it recording, in a bar with Pause and Stop.\n"
            "- The Microphone fold (and Settings, General, Microphone) sets input, noise suppression, echo cancellation and gain.\n"
            "- Enhance on save evens the loudness, and the original goes to the bin, one recording per take.\n"
            "- With Live captions installed, words appear as you speak.\n"
            "- With Voice notes, it transcribes in the background and offers to save. Saved, you see first lines with Open.\n"
            "## Recordings and notes\n- Library, Recordings searches names and transcripts.\n"
            "- A line copies, Shift-click picks a run of lines, and the transcript's menu copies them, with or without times.\n"
            "- In a note or document, ![[name]] plays a recording and [[name]] opens it.\n"
            "- A saved transcript keeps each line's time.\n"
            "- A recording's row opens its note.\n"
            "## Read aloud\n- Read aloud plays an answer back, and its item turns to Stop reading.\n"
            "- Settings, General, Read aloud sets the speed, 0.75x to 1.5x."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    #: INBOX 644: meetings are one shape of note with a page of their own.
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
            "wrap up a meeting",
            "next meeting",
        ),
        "body": (
            "A meeting is one page: what to talk about, the notes, what was decided and who does what. It is saved as an ordinary note.\n"
            "## Start one\n- New meeting is on the Dashboard's Quick access, the command palette, Library's Create and Tools and features.\n"
            "- A title like \"Sync with Ana friday 2pm\" fills When and Who, and Who offers your contacts. To talk about takes one point per line.\n"
            "## Run it\n- Add a point like \"Cabinet 10 min\" and press Enter. Drag, or Alt and Up or Down, to reorder.\n"
            "- Words left in a box are added when you leave it or finish.\n"
            "- Start meeting times each point and says when it is over; ticking it moves on. Finish tidies the note, with Undo; Start again carries on.\n"
            "- In the notes, start a line with [] for an action item or ! for a decision. \"Send the deck @Sam by Friday\" reads as Sam, by Friday.\n"
            "- Remind me makes a job a reminder. Finish can do it for every job that says when, and set the next meeting.\n"
            "## More\n- The meeting chip on a note, or its ... menu, opens the page.\n"
            "- Before you meet shows how the last one ended, what is open with each person and a birthday near.\n"
            "- Remind me there rings ten minutes before, and moves with the meeting.\n"
            "- Ask \"prepare me for my next meeting\" or \"when did I last meet Ana\" in Ask or Chat; \"how many meetings this month\" counts each by its own date.\n"
            "- Record a meeting with Record ({keys:recordMeeting} in the recorder): this computer writes its words into the notes.\n"
            "- The ... menu: Date and people, Summarise, Edit as text, Print, Next meeting. \"Wrap up a meeting\" in the command palette opens the last one.\n"
            "- Summarise shows the words each line came from and adds only when you press Add. With no AI it reads lines saying decided, agreed, Action or TODO.\n"
            "## Where it lives\n- Every meeting is under Notes, Meetings, and on the Timeline at its own date."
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
            "Autonomous background AI is turned on in Settings, Background tasks.\n"
            "## What it does\n- The background librarian then tags, links and flags duplicate notes on an interval you choose.\n"
            "- It also gives a second opinion on notes that were filed by your notebook's own words while no model was available, moving the ones the model files elsewhere.\n"
            "- It never deletes anything and skips itself on battery power.\n"
            "## Control it\n- It is off by default, since it writes to your notebook without being asked each time.\n"
            "- After a run, What the last run changed lists each change with lines out and in, and Undo.\n"
            "- Keep all accepts the run; Undo all puts every change back."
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
            "Atlas is this app's in-app guide, named for a book of maps.\n"
            "## What it answers\n- It answers how-to questions about Tessellate itself from the app's own help: where a feature lives, what a setting does, which tab to be on.\n"
            "- Advice questions (should I use categories or tags?) get a recommendation first, then the topics it comes from.\n"
            "- Ask it about your notes and it answers from them, as Chat does. Every answer says which it used, and offers the other when either could fit.\n"
            "- Nothing said to it is saved. The conversation is gone on reload, and \"New chat\" clears it now.\n"
            "- With no model running it still answers from the help, put together for your question.\n"
            "- The Help topic tab above the answer shows the topic word for word.\n"
            "## Open it\n- Reach it from the status bar's ⋯ on every tab, or from the head of every Settings pane.\n"
            "- Also from the command palette (Ask the Guide), the Help pane in Settings and, on a phone, More.\n"
            "## Buttons and models\n- An answer's open button lands on the control it is about, ringed.\n"
            "- A question an answer suggests is a button under it: one press asks it, here and in Chat and Ask.\n"
            "- It answers on the {name:backgroundModel|low} (Settings, Models), whether or not background jobs use it too.\n"
            "- Settings, Models can also give the guide a model of its own."
        ),
        "badge": {"label": "Help", "section": "help"},
    },
    {
        "id": "command-palette",
        "keywords": ("command palette", "jump anywhere", "quick actions", "jump to", "answer in the palette"),
        "body": (
            "{keys:palette} opens the command palette, the box that finds things and runs commands: the same one as Find anything ({keys:findAnything}).\n"
            "## Run something\n- Your notebook comes first. Commands sit under Do, or start with > to see only them.\n"
            "- A command or place typed by its full name is first.\n"
            "- Words match by meaning too (\"trash\" finds the bin), and a word a letter out offers the nearest.\n"
            "- What you ran for the same words comes first next time. Hover a command to see why it is there.\n"
            "- A typed act (\"merge these notes\") gets a row that shows what it would do before you run it.\n"
            "## Typed answers\n- Type a reminder (\"remind me friday 9 dentist\") and it is the first row, with its chips under the box.\n"
            "- Type a sum, a conversion or a clock (\"15% of 240\", \"3pm Tokyo in London\") and the answer is first. Enter copies it.\n"
            "- Small tools run here: timer 10 minutes (or 90s timer, countdown 2h), a stopwatch and Count words.\n"
            "## Notes and search\n- Every list ends with New note called your words and Ask Atlas about them.\n"
            "- A short name also offers Everything about it, its own page.\n"
            "- The popup agent ({keys:askAgent}) is a different box: it answers open requests.\n"
            "- In the Today digest, the counts in each sentence are links to the notes they count."
        ),
        "badge": {"label": "Keyboard shortcuts", "section": "shortcuts"},
    },
    {
        "id": "extract-notes",
        "keywords": ("extract notes", "rough thoughts", "writing room", "draft"),
        "body": (
            "Split into notes turns pasted free text into several notes.\n"
            "## Split\n- It is in the More menu of the Writing room (Notes tab).\n"
            "- With no model it cuts at headings, paragraphs and subjects and links the parts.\n"
            "- With a model it splits by meaning and links with reasons.\n"
            "- A preview comes first either way.\n"
            "- The Writing room turns rough thoughts into a note. Suggest a title uses your own words with no model.\n"
            "- Draft and Refine need a model and say so when pressed.\n"
            "- After a Draft the status line names any time, number or [placeholder] your thoughts and notes do not hold, to check before sending.\n"
            "## Extract from elsewhere\n- Extract notes does the same for a document, a text selection, a note under review or selected board cards.\n"
            "- It is in each of their menus."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "favourites",
        "keywords": ("favourite", "favorite", "star", "starred", "pin", "pinned"),
        "body": (
            "Starring (pinning) a note makes it a favourite and floats it to the top of the list.\n"
            "- It keeps important notes close, apart from categories and tags.\n"
            "- Favourites show in the sidebar, filter in the Library, and can sit in their own Dashboard widget."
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
            "rapidocr",
            "vision model",
            "page read",
            "pdf text",
        ),
        "body": (
            "OCR workspace: open any image or PDF beside the text read from it.\n"
            "## Open it\n- From a Library file, See text on the page, Commands or Quick access (search ocr), or by pasting a picture.\n"
            "## The page\n- A pinch or Ctrl and the wheel zooms about the pointer. Double-click goes fit to 100% and back.\n"
            "- Where RapidOCR or Tesseract read it, drag across words to select, and Ctrl+C copies in order.\n"
            "- Find in what was read marks every match, and Enter or its arrows step through them.\n"
            "- Deleting, cleaning up and reading again all undo with {keys:undo}, and a deleted reading goes to the bin.\n"
            "## Readers\n- The reader button (green dot when ready) picks the AI document reader or RapidOCR, or Tesseract if you already have it.\n"
            "- Where you have a different one installed, it can also pick the general vision model.\n"
            "- Your choice is remembered.\n"
            "- RapidOCR and Tesseract need no AI model, are about ten times faster and alone say where blocks sit.\n"
            "- RapidOCR reads print and neat handwriting, and turns a sideways page the right way up. Use an AI vision model for joined-up handwriting.\n"
            "- Read this page reads what is shown. Its menu reads all pages or a range like 1-5.\n"
            "- Ask sends the page to the chat as a chip on your next message.\n"
            "## PDFs and long reads\n- A PDF password is asked once and never saved. A PDF's bookmarks are under Contents beside Pages.\n"
            "- A read continues if closed, in Settings, Background tasks, where you can stop it. Read pages are remembered."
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
            "when was this written",
            "when did i write",
            "dates in the text",
        ),
        "body": (
            "Documents keep a history.\n"
            "## Versions\n- The ... menu, History, lists every version, newest first, with who changed it: you, an AI edit or a restore.\n"
            "- Each shows how many words it gained or lost, and its opening.\n"
            "- Name this version keeps the text under a name. Named shows only those, and a row's ... menu renames one or opens that day on the calendar.\n"
            "- \"Changes\" shows a version side by side with the one after it on a wide window.\n"
            "- \"View\" reads an old version without changing anything.\n"
            "- \"Restore\" puts it back at once and keeps the replaced one. {keys:undo} or the toast's Undo returns your text.\n"
            "- \"Dates in the text\" says beside each part in Read when it was written and last changed. "
            "Press a date for what changed then; the button hides them.\n"
            "- Rename, archive, a detached note or link and a dictionary word undo the same way.\n"
            "## What is kept\n- A stretch of editing is one entry, holding the text from before it. A save that cuts much of the text adds another.\n"
            "- The AI panel has a separate \"AI edits\" log for reverting one specific suggestion the model made."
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
            "The document editor checks spelling, spacing, sentence length and repeated words as you write.\n"
            "## What is checked\n- Grammar is checked by Harper on this computer: agreement, a or an, its or it's. Note boxes too.\n"
            "- The dictionary dialog turns the grammar check off.\n"
            "- It also checks accessibility: a skipped heading level, an image with no description, link text like \"click here\".\n"
            "- Code, addresses, file paths, emails, units after a number and link words are skipped.\n"
            "- Check link text (Settings, General, Writing, or the dictionary dialog) turns link words back on.\n"
            "- List items, headings and table cells are never judged as long sentences.\n"
            "- A very long document is checked near the view only (the count says \"nearby\").\n"
            "- These checks read the text, not its meaning; Check with AI reads for meaning.\n"
            "## Fix a finding\n- In Live view a flagged word is underlined. Press it for corrections, \"Add to dictionary\" or \"Ignore this one\".\n"
            "- The Suggestions panel lists every finding, beside the text when it fits. Press one to go there. Repeats share one row: its tick changes all, Next visits each.\n"
            "- A row's tick accepts its one clear fix, and the crossed eye ignores it.\n"
            "- Fix applies every clear fix at once.\n"
            "- A sentence with no mechanical fix gets \"Ask the AI for wordings\": two or three choices, changing nothing until chosen.\n"
            "## Panel menu and dictionary\n- A thin underline offers to link another note or document you name, as [[Note title]] (Links to your notes).\n"
            "- Fix never applies these.\n"
            "- The panel's ... has Check with AI, Check claims against my notes, Hide all suggestions, Dismissed, Dictionary and dock side.\n"
            "- The dictionary dialog holds your words and spelling: American, British, Australian, Canadian or Indian (names are known).\n"
            "- LanguageTool, an optional second grammar checker, is in Settings, Packages."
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
            "You can ask about the notebook itself, not just what is in it.\n"
            "## Counts and dates\n- \"what are my most common tags\", \"how many notes do I have\", \"how many notes have no tags\".\n"
            "- \"how many open tasks\", \"which are my most linked notes\", \"when do I write most\".\n"
            "- Ask by season (hemisphere aware; Settings, General, Seasons), part of a month or a weekend.\n"
            "- Parts of months work too, such as \"the first week of October\".\n"
            "- Or by order made: \"the first note I ever wrote\", \"my 5th note\", \"my newest note\".\n"
            "- A ranked count shows as cards that open their notes.\n"
            "- Counts are exact with no AI; a model says the counted answer in its own words, adding no figure.\n"
            "- Private and binned notes are never counted.\n"
            "## Summaries and opening\n- Abbreviations are learned from notes: with Cloud Computing beside CC, \"what does CC stand for?\" works.\n"
            "- A subject finds its unit code: \"when is my accounting exam\" reads notes that only say ACC2100.\n"
            "- \"Summarise this\" sums up what you have open, or the category the sidebar is filtered to.\n"
            "- \"summarise Travel\" reads every note in that category.\n"
            "- With a note open, \"what's left to do?\", \"when is the deadline?\" or \"who is involved?\" reads it alone.\n"
            "- \"open Test Document\", \"go to the budget board\" or \"find the mind map Roadmap\" gives a button per match, with no model.\n"
            "- Private notes and documents are never offered.\n"
            "## Vague asks and endings\n- A vague request (\"do something cool\", \"open a note\") gets choices; one it cannot follow gets the closest actions.\n"
            "- With no model running, an answer ends by pointing at what to do next.\n"
            "- Short keeps the first line only, Detailed keeps everything.\n"
            "- With no model, the active persona opens and closes an answer in its own voice (Atlas stays plain), small talk included."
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
            "since then",
            "not the same thing",
        ),
        "body": (
            "Tessellate can find two of your notes that disagree and show them side by side with dates.\n"
            "## A later note that changes an earlier one\n- A day, a price or a choice you changed (\"launch has to be 23 February now\") is quoted under the earlier note as Since then. No model is needed.\n"
            "- A reminder still set for the old day moves with one press, or goes to the bin when the thing is off.\n"
            "- A debt or a promise a later note says is done has Tick it on its reminder.\n"
            "- Not the same thing, on its ⋯ menu, stops it for those two notes.\n"
            "- Ask Chat when it is, how much it is, what you chose, or \"what's the latest on the fence\": it answers with the newer note and quotes the earlier one.\n"
            "## Run a review\n- Open Suggestions (the Tensions widget's Review disagreements, or the command palette).\n"
            "- Choose Tensions and press Start the review.\n"
            "- It runs when you ask, since it reads the whole notebook with the local model.\n"
            "- It never edits anything: the point is to show you the pair and let you decide.\n"
            "## What it keeps\n- What a review or overnight pass found stays in the Tensions widget until you decide.\n"
            "- Each pair shows what it is about, and which model found it when.\n"
            "- Its buttons open either note, link the two as contradicting, or dismiss the pair for good.\n"
            "- A review only reads pairs it has not read before."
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
        "disk is full",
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
help_page.apply([*HELP_TOPICS, *MORE_TOPICS])  # the page (headings, lists) and the running text the answers quote
MORE_TOPICS[:] = map(Topic, MORE_TOPICS)
TOPIC_META.update({topic_id: Topic(meta) for topic_id, meta in TOPIC_META.items()})
HELP_TOPICS[:] = [*map(Topic, HELP_TOPICS), *MORE_TOPICS]
help_targets.apply(HELP_TOPICS)  # each tab-level topic rings its own control (L51)
# The speller reads the help text for the app's own vocabulary (see spelling.set_topic_source).
spelling.set_topic_source(lambda: [*HELP_TOPICS, *MORE_TOPICS])
