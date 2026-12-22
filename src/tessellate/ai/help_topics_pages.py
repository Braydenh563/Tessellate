"""Guide topics the help popovers' facts moved to (docs/DESIGN.md, "Words"): one per job, so no topic is a wall.

Each stands with its group and its title, the same shape as the other topic files; `help_topics_more` joins them in."""

from __future__ import annotations

PAGE_TOPICS: list[dict] = [
    {
        "id": "writing-keys",
        "keywords": ("ctrl+s", "slash menu", "tab key", "category list", "skip to the list",),
        "badge": {"label": "Keyboard shortcuts", "section": "shortcuts"},
        "body": (
            "The keys for writing, and for walking the category list from the keyboard.\n"
            "## While writing\n- Ctrl+S saves.\n"
            "- Ctrl+/ opens the blocks and commands menu. In a document it comments the line instead.\n"
            "- Ctrl+J has Atlas write at the cursor.\n"
            "- Ctrl+Shift+E opens actions for the selected text. A right-click on the selection brings its popup back.\n"
            "## The category list\n- The category list is one Tab stop. Arrows, Home and End walk it.\n"
            "- The right arrow reaches a row's menu.\n"
            "- The first Tab offers Skip to the list."
        ),
    },
    {
        "id": "search-operators",
        "keywords": ("operator", "tag:", "before:", "is:pinned", "has:image", "recent searches",),
        "badge": {"label": "Notes", "tab": "notes", "target": "note-search"},
        "body": (
            "The words that narrow a search, alone or together.\n"
            "## By tag, kind and place\n- tag:recipes finds things tagged recipes. cat:work, or -cat:work, goes by category.\n"
            "- in:work keeps one space or category.\n"
            "- kind:chat keeps one kind: note, document, board, map, file, bookmark, reminder, chat or recording.\n"
            "- tags:<2 goes by how many tags a thing has.\n"
            "- Spaces, saved searches, templates, flashcard and quiz sets, meetings and contacts are found by name, each its own kind.\n"
            "## By date and state\n- before:2026-01 and after:2025-06-30 go by the day written. before:tuesday leaves Tuesday out.\n"
            "- has:image, file, link, reminder, task or highlight keeps what carries one.\n"
            "- is:pinned, archived, done, open or draft keeps that state. is:deleted looks in the bin.\n"
            "## Exact words and leaving out\n- title:budget looks in titles only, and a \"quoted phrase\" keeps words in that order.\n"
            "- -word leaves out anything that says it. -tag:work, -kind:, -is: and -title: leave out what matches.\n"
            "- An unknown filter is named under the box.\n"
            "- Numbers match as typed.\n"
            "## Suggestions\n- Shift+Delete removes a lit recent search.\n"
            "- The chat box offers the end of your last word in grey too.\n"
            "- Suggestions come from this notebook and this device, and nothing is sent anywhere."
        ),
    },
    {
        "id": "notes-filter",
        "keywords": ("filter box", "tag:", "is:pinned", "has:link", "space:", "prop:",),
        "badge": {"label": "Notes", "tab": "notes"},
        "body": (
            "What the Notes filter box understands, with no AI.\n"
            "## Words\n- Two words match both, in any order, with or without accents, so cafe finds café and 18500 finds 18,500.\n"
            "- \"a quoted phrase\" matches exactly. -word or NOT word leaves out, and OR or | takes any.\n"
            "## Tags, categories and dates\n- tag:work, cat:recipes (or in:), #tag and title:. A tag includes its nested tags, such as work/meetings.\n"
            "- before: and after: take a date such as 2026-09 or a day word: today, tuesday, march or 2w.\n"
            "## Kinds of note\n- is:favourite (is:pinned still works), is:private, is:linked, is:untagged, is:draft and is:review.\n"
            "- tags:<2 also takes <=, >, >= or a bare number for exactly that many.\n"
            "- has:link, has:file, has:image, has:task or has:reminder. space:work keeps that space.\n"
            "- kind:note asks the search engine.\n"
            "## Properties, links and views\n- type:meeting, prop:status=open, prop:effort>2, links:[[Kiln plan]], rel:supports and entity:\"Sam Lee\". A minus in front of one excludes it.\n"
            "- A bar then offers the same notes as a Table or on the graph.\n"
            "- Filter options matches by meaning and keeps a search. Narrow only the notes list here.\n"
            "## On a card\n- A category chip opens its options. A tag chip shows its notes, and its menu renames or removes it.\n"
            "- The plus beside the tags adds one. The calendar chip lists dates mentioned, which are not reminders.\n"
            "- A link chip opens the other note, and the Connections column says why. Drag or Alt+Up and Alt+Down reorders cards."
        ),
    },
    {
        "id": "connections-column",
        "keywords": ("backlinks", "mentioned not linked", "related notes", "connections sheet",),
        "badge": {"label": "Notes", "tab": "notes", "target": "entry-list"},
        "body": (
            "What is joined to the note you are reading, in a column or a sheet.\n"
            "## What it lists\n- The note is the one you clicked, or the one in view as you scroll, marked at its left edge.\n"
            "- It lists notes it links to, and notes linking to it with the sentence that says so.\n"
            "- \"Mentioned, not linked\" shows notes and documents naming it, with a Link button.\n"
            "- Link is greyed out when the name has a square bracket, which a [[link]] cannot hold.\n"
            "- \"Forgotten, and close to this\" shows notes not opened in a while.\n"
            "- Documents, boards and maps it is used in, and files it shows, are listed too.\n"
            "## Numbers and counts\n- Numbers you keep lists numbers you write again and again. Press one for every reading.\n"
            "- Outlined counts at the top tally each kind.\n"
            "## Open it elsewhere\n- A note's Connections sheet shows the same, as rows with a glyph, title and kind or day, under count chips.\n"
            "- On a wide window, Open in the sidebar docks it as the column.\n"
            "- Hidden, it comes back from the notes list's More menu. In narrow windows it is Connections on the note's menu.\n"
            "- A binned link offers Restore."
        ),
    },
    {
        "id": "recordings-library",
        "keywords": ("recordings", "waveform", "transcript", "subtitles", "speakers", "trim",),
        "badge": {"label": "Notes", "tab": "notes", "target": "mic-note"},
        "body": (
            "Meetings, lectures and voice notes are listed here, to play, mark, trim and label.\n"
            "## Find and play\n- Sort by newest, oldest, name or longest. Search finds a name or words said, and a hit plays from its line.\n"
            "- Play at 0.5 to 2x with a playhead and time, and press or drag the waveform to seek.\n"
            "- Import audio, in the more menu, keeps a file from this computer as a recording.\n"
            "- Captions, beside it, writes what the microphone hears. It shows once Live captions is installed.\n"
            "## Mark and trim\n- M, the pin or Marker (while recording) marks a moment with an optional comment.\n"
            "- A mark plays from its time and opens the transcript there.\n"
            "- Trim keeps a part as a new recording. The original stays until you empty the bin.\n"
            "- Delete puts a recording in the bin. The more menu has Download audio and Transcribe.\n"
            "- Transcribing runs in the background, with progress, Stop and a notification.\n"
            "## The transcript\n- Lines show their times. Press one to play from there, and download them as SRT or VTT subtitles.\n"
            "- With the Speakers bundle (Settings, Packages), voices are labelled Speaker 1, Speaker 2, on this computer.\n"
            "- Label speakers by voice does it for an old transcript. Rename a speaker names a label for good.\n"
            "- Without the bundle, with the local AI on, turns are labelled from what was said (Name the speakers redoes it).\n"
            "## Saving and safety\n- Audio is saved every 10 seconds, so closing the tab loses only the last few, and says \"Recording recovered\".\n"
            "- Files are webm or ogg as recorded, or wav after a trim.\n"
            "## The recorder\n- Open brings the recorder back from its bar. Pause and Resume hold and carry on, and Discard drops the take.\n"
            "- Microphone under the name has Test: it records three seconds and plays them back.\n"
            "- Read and trim the transcript before saving. It is a meeting note under Notes, or goes under the meeting's Notes.\n"
            "- Stop transcribing ends it. An hour of talking can be a document."
        ),
    },
    {
        "id": "tray-cards",
        "keywords": ("tray", "carry", "card menu", "submenu",),
        "badge": {"label": "Library", "tab": "library"},
        "body": (
            "Hold cards across pages, and reach a card menu's submenus.\n"
            "## The tray\n- The tray in the status bar holds cards while you change page.\n"
            "- Drop a card on it (held over, it opens) or choose Add to tray.\n"
            "- Drag cards out, or click one to paste it where you typed, attach it to the chat or open it.\n"
            "- Chat sources and diagrams carry too.\n"
            "## Card menu rows\n- A row with an arrow opens a list beside it, such as Text and description or Copy and arrange.\n"
            "- Point at it, press it or press Right arrow or Enter. Left arrow or Escape goes back.\n"
            "- On a phone it opens as a page of the menu with a back row."
        ),
    },
    {
        "id": "picker-extras",
        "keywords": ("recent emoji", "skin tone", "drag an icon",),
        "badge": {"label": "Library", "tab": "library"},
        "body": (
            "What the emoji and icon picker remembers.\n"
            "- Search by name, a related word (party finds the popper) or a shortcode without the colons.\n"
            "- Skin tone, on the Emoji tab, applies to people and hands and is remembered on this device.\n"
            "- Recent keeps your last twenty picks.\n"
            "- Drag a tile into any text box or onto a board."
        ),
    },
    {
        "id": "popup-agent",
        "keywords": ("agent popup", "quick ask", "run the plan", "starters",),
        "badge": {"label": "Chat", "tab": "chat"},
        "body": (
            "The popup agent asks or acts from any tab, without leaving it.\n"
            "## Open and type\n- Ctrl+Shift+A opens and closes it, as does Agent in the status bar. On a phone it is a sheet from More.\n"
            "- Ctrl+/ where you are not writing opens it with the command list.\n"
            "- Enter sends, Shift+Enter starts a line, Down moves into the starters and Escape closes.\n"
            "- The ... menu's Open in chat carries the conversation on in the Chat tab.\n"
            "## What it uses\n- It has the same model, tools and notebook as Chat, so what it writes or files is real.\n"
            "- Tick the box below it to hand it what you have open.\n"
            "- It remembers the conversation until you press Start over.\n"
            "## With no model\n- Every starter answers from your notes.\n"
            "- An act (remind me, tag, link, add to today's note) is a card you confirm and can undo.\n"
            "## Plans and files\n- A plan it draws waits for Run the plan, listing each step's writes. Stop ends it between steps, and Ctrl+Z undoes its last write.\n"
            "- While it works, Enter queues what you type, with Edit and Remove.\n"
            "- Add up to four files of any kind by paperclip, drop or paste. Nothing is saved until you send."
        ),
    },
    {
        "id": "attach-picker",
        "keywords": ("attach panel", "note picker", "add to message",),
        "badge": {"label": "Chat", "tab": "chat"},
        "body": (
            "Tick what your next message should read: notes, documents, files, pictures or mind maps. Upload a file adds something new from this device.\n"
            "## Keys and cards\n- The arrows move, Space or Enter ticks, Enter in the search box is Done and Escape closes.\n"
            "- Each tab's count says how many of its kind are attached.\n"
            "- What you tick shows as a card above the box, with an x to take it off.\n"
            "- Press a card for a preview with Open. Once sent, the cards sit above your message."
        ),
    },
    {
        "id": "ask-quoted",
        "keywords": ("from your notes", "no AI", "composer", "comparison", "timeline",),
        "badge": {"label": "Notes", "tab": "notes"},
        "body": (
            "With the AI switch off, the app picks sentences from your notes and strings them together.\n"
            "## The answer\n- The answer is on the first line, then other notes joined by how they relate: also, later, separately or but.\n"
            "- A when question gets a timeline, and a comparison gets two sides.\n"
            "- It ends with a few questions to ask next. Tell me more, or the second one, follows on.\n"
            "## What it will not do\n- Every sentence is quoted from a note and cited. Only joining words, counts and dates are added.\n"
            "- It never answers yes or no for you, and says which of your words no note mentions.\n"
            "## The switch\n- With the switch on, your model writes, and a From your notes line under it opens the quoted answer beside it.\n"
            "- With no model the switch is greyed, its hover text and notice say why, and it returns with a model."
        ),
    },
    {
        "id": "goal-cards",
        "keywords": ("add a step", "use again", "task notes",),
        "badge": {"label": "Notes", "tab": "notes"},
        "body": (
            "The smaller things the cards on Notes, Goals and Notes, Tasks can do.\n"
            "- Press + Add a step or Add a line at a card's foot to type one. Escape closes it.\n"
            "- Use again copies a goal or list with every step unticked.\n"
            "- Finishing and deleting offer Undo.\n"
            "- A task's details hold notes, written as indented lines under the task."
        ),
    },
    {
        "id": "note-formatting",
        "keywords": ("bold", "highlight", "wiki link", "math", "callout",),
        "badge": {"label": "Notes", "tab": "notes"},
        "body": (
            "A note is plain text, and these few things do something extra.\n"
            "## Links and tags\n- Type [[ and the first words of a note, then pick it, for a link chip on the saved note.\n"
            "- Type @ and a name to pick a contact or make one. The name opens the contact.\n"
            "- #word anywhere tags the note when saved, and #project/garden nests. The tags field takes them too, comma separated.\n"
            "## Styles\n- A # title on the first line becomes the note's title, like the \"Optional title\" box.\n"
            "- **bold**, *italic*, `code`, ~~struck~~, ==highlight==, [text](url) and $x^2$ all show on the saved note.\n"
            "- ==green|highlight== picks a colour, also blue, pink, purple or orange, or use the formatting bar.\n"
            "- Cards draw tables, code, quotes, callouts and tasks. Later headings show as plain text, and lists as bullets.\n"
            "## Beside Save\n- Private seals just this note, out of search and Atlas. It shows Private on with a filled lock.\n"
            "- It starts on when Settings, Account & security says new notes start private, and a reload keeps it.\n"
            "- Guessed chips come from how you filed before. Save takes the category (press to remove), and a plus tag needs pressing.\n"
            "- A private note gets no guesses. A line beside Save names the space, set in the space menu at the top left.\n"
            "- / at a line's start or after a space opens the blocks menu. / while not typing jumps to search."
        ),
    },
    {
        "id": "export-details",
        "keywords": ("export", "full backup", "csv", "markdown", "api key", "attachments",),
        "badge": {"label": "Import & export", "section": "data"},
        "body": (
            "What each export holds, and what an import brings along.\n"
            "## Exports\n- A full backup is a zip of the database, media and settings. The one to keep for a new computer.\n"
            "- A model API key is left out, so enter it again.\n"
            "- JSON, CSV and Markdown hold your notes only, with categories and links.\n"
            "- Documents, boards, reminders, bookmarks and chats are left out of them.\n"
            "- Bookmarks are only in the full backup.\n"
            "## Private notes\n- Before writing private notes as readable text, an export says how many and can leave them out.\n"
            "- A Markdown file keeps the private mark, and importing it needs private notes unlocked.\n"
            "## Imports\n- Files a note carries, such as an Evernote attachment or a Notion or Obsidian image, come along as attachments."
        ),
    },
    {
        "id": "search-strictness",
        "keywords": ("minimum similarity", "above-average margin", "fewer results",),
        "badge": {"label": "Search and index", "section": "searchindex"},
        "body": (
            "Two numbers decide what a search by meaning shows.\n"
            "- Minimum similarity drops any match below that score, however few results that leaves.\n"
            "- Above-average margin also asks a note to beat the rest of the results by that many standard deviations.\n"
            "- It stops a model that scores everything closely from letting unrelated notes through.\n"
            "- Raise either for fewer, surer results, lower them if search feels strict. Reset to default undoes both."
        ),
    },
    {
        "id": "answer-progress",
        "keywords": ("Reaching Atlas", "Reading your notes", "thinking", "writing", "progress", "waiting",),
        "badge": {"label": "Chat", "tab": "chat"},
        "body": (
            "While an answer is coming, the line under it says what is happening.\n"
            "## What it reads\n- Reaching Atlas, Reading your notes, Waking the model, Atlas is thinking or Atlas is writing.\n"
            "- A tool shows as Atlas and the tool's name.\n"
            "- With no model it says Working it out without a model.\n"
            "## Turn the dots off\n- With Progress indicators set to Still, the line has no dots."
        ),
    },
    {
        "id": "composer-badge",
        "keywords": ("composer", "badge", "From your notes", "no AI", "who wrote it",),
        "badge": {"label": "Notes", "tab": "notes"},
        "body": (
            "The badge by the name says who wrote an answer: Composer, or Atlas with the model's name. Hover or click the badge for what that means.\n"
            "## Without a model\n- Composer, from your notes, means no AI: the app picked sentences from your notes and joined them.\n"
            "- From the help means the app's own help text, and Composer alone a greeting, count, time or sum.\n"
            "- Every sentence in a notes answer is quoted from a note and cited.\n"
            "- The only words the app adds are joining words and the counts and dates it measured.\n"
            "- It does not guess, so it can miss what a model would work out.\n"
            "## With a model\n- A model's answer shows the model's name, and its sentences are new wording.\n"
            "- To use a model, turn on the AI switch in Ask when a model is running.\n"
            "- Or connect one in Settings, Models."
        ),
    },
    {
        "id": "skill-build",
        "keywords": ("new skill", "SKILL.md", "Markdown skill", "tools", "check the result",),
        "badge": {"label": "Skills", "section": "skills"},
        "body": (
            "A skill is a job you run with one click from the Chat tab.\n"
            "## What it holds\n- It has what to do, the steps, the tools it may use and anything to ask you first.\n"
            "- Naming its tools helps a small model use them, and only those are offered in a run.\n"
            "- With none ticked it uses whatever is on in Settings, Tools it can use.\n"
            "- Ticking a few is safer and leaves more room in a small model's context.\n"
            "- Destructive steps still ask for your approval.\n"
            "## As a Markdown file\n- A file in the skills folder is a skill; its name is the skill's name and its text what to do.\n"
            "- A \"## Steps\" list gives the steps; front matter can set the description, tools and inputs.\n"
            "- A saved file is listed without a restart; edit or delete it in the folder.\n"
            "## Check the result\n- After the last step the app can run a counting tool itself and compare the number.\n"
            "- So \"I tagged them\" becomes \"no note is left untagged\".\n"
            "- Pick a tool the skill may use, then what the count should be.\n"
            "- Unchanged compares against the reading before the run, for a skill that only reads.\n"
            "- A run that stopped early is never reported as checked."
        ),
    },
    {
        "id": "adapt-quiet",
        "keywords": ("more of this", "less of this", "quiet hours", "fewer suggestions", "nudges",),
        "badge": {"label": "Learned from you", "section": "memory", "target": "settings-adapt"},
        "body": (
            "You can steer how often the app offers you things unasked.\n"
            "## More or less\n- More of this and Less of this are in the menu on a Rediscover card or forgotten connection.\n"
            "- Also on a pattern, a note's suggested tags and each suggestion row.\n"
            "- Less shows fewer of that kind.\n"
            "## Quiet hours\n- Quiet hours are learned from when you turn suggestions down, or set with Edit (22, 23 or none).\n"
            "- Then the Dashboard, the Tidy count and nudges offer nothing; a list you open still shows."
        ),
    },
    {
        "id": "model-jobs",
        "keywords": ("utility model", "vision model", "OCR", "per feature", "inherited", "Same as chat model",),
        "badge": {"label": "Models", "section": "models"},
        "body": (
            "Each job can run on the chat model, a small utility model or one of its own.\n"
            "## Utility model\n- Quick background jobs run on it, so a big slow chat model is not tied up filing notes.\n"
            "- Point it at a small fast model, such as llama3.2, or leave Same as chat model.\n"
            "## Pictures and scans\n- Vision model on Auto-detect uses the first installed model that can see images.\n"
            "- Pick one by hand if you have several or Auto-detect misses the one you want.\n"
            "- OCR model on Automatic prefers GLM-OCR, DeepSeek-OCR or PaddleOCR-VL, then the vision model.\n"
            "- Scanned PDFs also need the \"Read scanned PDFs\" extra, in Settings, Packages.\n"
            "## Per feature\n- A feature left on \"inherited\" follows the chat model, or the utility model if it runs in background.\n"
            "- Give one its own model, such as a bigger one for drafting or a small one for the Guide.\n"
            "- The box in Chat, Ask and the Writing room has the same choice: change either and both follow.\n"
            "- Reset on a row returns it to inherited; the button below resets all and says how many."
        ),
    },
    {
        "id": "tools-budget",
        "keywords": ("small model mode", "run budget", "tokens per step", "time limit", "Needs a larger model",),
        "badge": {"label": "Tools it can use", "section": "tools"},
        "body": (
            "Small model mode and Run budget help small models and stop a run going wrong.\n"
            "## Small model mode\n- It offers one tool at a time; Auto decides from the model's name, or set On or Off.\n"
            "- A model under about 8 billion parameters does far better with one tool than twenty.\n"
            "- Each skill step gets only the tool it needs, with a worked example of the call.\n"
            "- A skill measured below 80% on small models then shows Needs a larger model.\n"
            "- Auto reads the size in the name: qwen3:4b is small, llama3.3:70b is not. A name with no size means off.\n"
            "## Run budget\n- It caps one skill run's tokens per step and seconds; 0 means no limit.\n"
            "- A run is one turn per step, plus a retry and up to two rewrites, each with fresh tool rounds.\n"
            "- A run that reaches the cap stops between rounds, says so, and shows its changes with Undo.\n"
            "- A nine step skill gets nine times the token figure.\n"
            "- There is no time limit out of the box: a local model is slow, not wrong.\n"
            "- A nine step skill on a 4B model took 23 minutes to reach step three.\n"
            "- A skill may also cap its own tool calls and steps; a run past a cap stops, says which and keeps Undo."
        ),
    },
    {
        "id": "web-private",
        "keywords": ("privacy", "cookies", "tracking", "what is sent", "search words",),
        "badge": {"label": "Web search", "section": "websearch"},
        "body": (
            "Web search is the one part of Tessellate that goes online.\n"
            "## What leaves\n- It is off until you turn it on, and then only your search words leave, never your notes.\n"
            "- A search using words from a note, or a page you did not name, asks and shows all it would send.\n"
            "- With your own SearXNG the words stay on your network and no third party sees them.\n"
            "## How it sends\n- The request looks like an ordinary browser's and never names Tessellate.\n"
            "- No cookies are kept between searches.\n"
            "- Words go in the body of the request, not the web address, so they stay out of access logs.\n"
            "- Tracking parameters are stripped from result addresses before you see them.\n"
            "- The full model is in docs/PRIVACY.md.\n"
            "- Read walled sites like a browser asks a page again the way a browser would, when it refuses the plain reader. It needs a package from Settings, Packages."
        ),
    },
    {
        "id": "search-models",
        "keywords": ("pull a model", "minimum similarity", "rebuild index", "files missing", "repair",),
        "badge": {"label": "Search and index", "section": "searchindex"},
        "body": (
            "Search by meaning can be tuned, repaired and rebuilt.\n"
            "## Tune results\n- Search relevance has Minimum similarity and Above-average margin.\n"
            "- Raise them for fewer, surer results, lower them if search feels too strict.\n"
            "- Reset to default undoes both.\n"
            "## Get another model\n- Pull a model by name takes a Hugging Face repo (owner/name) or an Ollama name.\n"
            "- It checks online only when you press Pull, then downloads as a background task.\n"
            "- Found on this computer is read without going online.\n"
            "- A model with only some files says Files missing and offers Reinstall.\n"
            "- The app also repairs the one search uses, as a background task.\n"
            "## Install and rebuild\n- Running from source needs the fastembed package, with ONNX Runtime and no PyTorch.\n"
            "- The download is made once and needs the internet; off, keyword search keeps working.\n"
            "- Rebuild search index redoes both the word index and what semantic search matches.\n"
            "- It re-reads every note with its category, tags and attached text."
        ),
    },
    {
        "id": "phone-certificate",
        "keywords": ("certificate", "hotspot", "Bluetooth", "fingerprint", "installed app",),
        "badge": {"label": "Account & security", "section": "account"},
        "body": (
            "The phone trusts a small certificate authority made on this computer.\n"
            "## What it covers\n- It can only vouch for addresses on your own network.\n"
            "- A new computer address gets a new certificate under it, so trusted phones are not asked.\n"
            "- Before trusting it, compare its SHA-256 fingerprint; if it differs, stop.\n"
            "- Traffic uses https on port 8443; Regenerate certificate makes every device warn once more.\n"
            "- Download it from Settings on the phone with Trust this certificate on your phone.\n"
            "## Hotspot\n- Join this computer to the phone's hotspot; a certificate for the new address is made at once.\n"
            "- Bluetooth only carries a hotspot; the app cannot use it directly.\n"
            "## Install as an app\n- Installing gives Tessellate its own window, icon and a place in the phone's share sheet.\n"
            "- A shared page, selection or photo lands in Capture.\n"
            "- The copy on this computer still serves it; when not running, the installed app says so.\n"
            "- On iPhone, tap Share, then Add to Home Screen."
        ),
    },
    {
        "id": "backup-details",
        "keywords": ("restore a full backup", "second copy", "safety copy", "quick check",),
        "badge": {"label": "Import & export", "section": "data"},
        "body": (
            "A full backup or a daily one can be restored, and the current notebook is saved first.\n"
            "## Restore a full backup\n- A sealed file asks for its password; a wrong one changes nothing.\n"
            "- The notebook is replaced, then attached files are put back without deleting any.\n"
            "- Settings in the file replace yours, except the API key and the sign-in switch.\n"
            "- You are signed out; unlock with the restored notebook's password.\n"
            "## The second copy\n- A synced folder also works, and it keeps the same number of backups.\n"
            "- A drive that is not connected is noted on the backup, which still succeeds.\n"
            "## What made a copy\n- A row names the daily backup, Back up now, or a safety copy kept a day.\n"
            "- Safety copies come before an update, a restore or a skill that can write.\n"
            "- Each is opened and read back after copying; older ones show only their size.\n"
            "## Safety\n- A backup made before a note was made private still has its text; Make private offers a fresh one.\n"
            "- Each start the app quick-checks the notebook file; on failure, restore the newest backup.\n"
            "- Backups stay in your data folder and never leave this computer."
        ),
    },
    {
        "id": "recovery-keys",
        "keywords": ("recovery key", "reset password", "re-encrypt", "sessions", "forgot password",),
        "badge": {"label": "Account & security", "section": "account"},
        "body": (
            "A recovery key is a second way to open your private notes.\n"
            "## The recovery key\n- It is shown once; keep it away from this computer.\n"
            "- The app never stores it, only a copy of the encryption key locked with it, so it cannot show it again.\n"
            "- Download .txt asks where; in the desktop app it starts in Documents and refuses the notebook folder.\n"
            "- A key beside the notebook would open it for anyone who copies it.\n"
            "- Replacing it asks your password; using it or re-encrypting also gives you a new one.\n"
            "## Resetting\n- With the key you choose a new password, keep private notes and sign other sessions out.\n"
            "- Without it, a reset leaves private notes sealed; a sealed backup still opens with its password.\n"
            "- The reset needs a code from the terminal, or from a file in the data folder without one.\n"
            "- Either way only on this computer; Allow other devices on this network is turned off.\n"
            "## Re-encrypting\n- Changing your password only re-locks the key; re-encrypt if a backup may have reached someone.\n"
            "- It is all or nothing: if one note fails, every note stays as it was.\n"
            "- Notes a reset sealed stay sealed, and a recovery key is replaced and shown once.\n"
            "## Sessions\n- Unlocking makes a token kept in memory, so restarting the app locks it again.\n"
            "- Changing your password ends other sessions; End signs one out, and yours ends with Lock."
        ),
    },
    {
        "id": "document-ai-edit",
        "keywords": ("AI edit", "suggest an edit", "rewrite", "write", "remove", "replace with this",),
        "badge": {"label": "Documents", "tab": "documents"},
        "body": (
            "The Edit mode of the AI panel proposes a change to a document, which you accept or discard.\n"
            "## Pick what it does\n- Edit rewrites what is selected, or the whole document when nothing is.\n"
            "- Write adds new text at the caret, or at the end of the document.\n"
            "- Remove takes out what you name, and shows you what it took.\n"
            "## Run and accept\n- Type what you want and press Suggest an edit. Stop ends a run and leaves the document untouched.\n"
            "- The answer arrives as a suggestion. Nothing is written into the file until you accept it.\n"
            "- Changed lines are listed so you can skip any of them.\n"
            "- Atlas's version is a box you can edit before pressing Replace with this. Cancel throws it away.\n"
            "- History, at the top of the panel, lists every past AI edit to this document and undoes one."
        ),
    },
    {
        "id": "code-run-panel",
        "keywords": ("run panel", "problems", "tests", "console", "debug tab", "output",),
        "badge": {"label": "Library", "tab": "library"},
        "body": (
            "The panel under the editor holds a run's output and the tools beside it.\n"
            "## Tabs\n- Problems lists every underline and Tests each test.\n"
            "- Each test is listed with its time, and a failure is underlined on its line.\n"
            "- The Console (Ctrl+Shift+Y) evaluates a line in what the run left: Python for a .py file, JavaScript for the rest.\n"
            "- It runs in its own worker, apart from any page the file shows. Up recalls the last line.\n"
            "- Debug (F5, or the Debug tab's first button) runs to the first breakpoint. See Debugging code.\n"
            "## Open and size it\n- The head's buttons are icons; point at one for its name.\n"
            "- Ctrl+J shows or hides the panel. Ctrl+Shift+M opens Problems, Ctrl+Shift+Y the Console, Ctrl+Shift+D Debug.\n"
            "- Drag the top edge to set its height, which is kept for each tab."
        ),
    },
    {
        "id": "code-snippets",
        "keywords": ("snippets", "save snippet", "tags", "insert snippet",),
        "badge": {"label": "Library", "tab": "library"},
        "body": (
            "The Snippets tab keeps ready-made code and your own.\n"
            "## Find and insert\n- It lists Yours first, then this file's language. Show every language lists the rest.\n"
            "- The search matches names, tags and languages, and #io matches the tag io.\n"
            "- Press a row or Enter to insert it at the caret, or drag a row into the text and it lands where a bar shows.\n"
            "- The text scrolls when you drag near its top or bottom edge.\n"
            "- One Ctrl+Z takes it out. Built-in rows have stops that Tab walks.\n"
            "## Save your own\n- The panel's Save keeps the selected code, and #words in the name you give become its tags.\n"
            "- Each of your rows has a menu to insert, rename or retag, and delete. Saving, renaming and deleting each undo.\n"
            "- Snippets belong to the notebook, not to one document."
        ),
    },
    {
        "id": "documents-sidebar",
        "keywords": ("documents sidebar", "recent documents", "new document", "outline", "linked from", "references",),
        "badge": {"label": "Library", "tab": "library"},
        "body": (
            "The sidebar beside a document lists your recent documents and what is in the open one.\n"
            "## Recent and new documents\n- Recent lists the latest eight documents you changed. Press one to open it; its ⋯ menu renames, archives or deletes it.\n"
            "- New starts an empty document. Its arrow starts an empty file of another type: Documents, Data or Code.\n"
            "- The layout button beside New starts from a template: a meeting, plan, lecture and more, or a code file.\n"
            "- The flow arrow beside that opens the Diagram builder on an empty diagram.\n"
            "- On a narrow sidebar, the help, template and diagram buttons sit in the More menu (three dots) beside New.\n"
            "- All in Library opens every document, to search, sort and manage them.\n"
            "## Outline\n- Outline lists this document's headings; press one to jump to it. Many headings add a filter box.\n"
            "- Comments lists every highlight with a remark. Section links lists each labelled link; press one to select both.\n"
            "- Linked from shows notes and documents that link here, with the sentence, and ones that only name it.\n"
            "- Link turns those words into a [[link]]. Notes it draws on lists the notes added to this document.\n"
            "- References holds saved links, and Attach a bookmark adds one. A section with nothing in it is left out.\n"
            "- Where are my documents kept? says where the files live."
        ),
    },
    {
        "id": "documents-toolbar",
        "keywords": ("document toolbar", "formatting bar", "AI model pill", "grip", "file type", "phone bar",),
        "badge": {"label": "Library", "tab": "library"},
        "body": (
            "The bar over a document holds its views, tools and menus.\n"
            "## The bar\n- Formatting shows the formatting toolbar (Ctrl+Shift+X). The view switch has Edit and Read.\n"
            "- Edit can show Live, Source, Split or Plain, which is just the text.\n"
            "- AI edit asks Atlas to rewrite the document or selection. Press the pill beside it to pick another model.\n"
            "- In Live, drag the grip beside the block under the pointer to move it, or press Alt+Up or Alt+Down.\n"
            "- A code file adds Format (Shift+Alt+F), Run (Ctrl+Shift+Enter), Go to line (Ctrl+G), Assistant and Snippets.\n"
            "- F1 opens the command list, each with its key.\n"
            "## On a phone\n- The bar at the foot holds Tab, Undo and the brackets instead of the writing buttons.\n"
            "- Snippets, Format and Assistant are the first rows of the ⋯ menu. Beside prose, Snippets reads Sections.\n"
            "- Focus hides everything but the page (F11).\n"
            "## File types\n- The type button in the foot (Markdown, Python and so on) lists Documents, Data and Code types, with a filter field.\n"
            "- Markdown is the rich text editor. A .csv or .tsv file adds Grid, and a .mmd diagram opens the builder."
        ),
    },
    {
        "id": "documents-more-menu",
        "keywords": ("more menu", "download", "page view", "autocorrect", "delete document",),
        "badge": {"label": "Library", "tab": "library"},
        "body": (
            "The ⋯ menu in a document's bar holds its downloads, page settings and writing switches.\n"
            "## Document and downloads\n- Connections, History, Replace in every document, Copy app link, Paste special and Model for this feature are there.\n"
            "- So are Extract notes, Map the headings and Delete document.\n"
            "- Downloads are .md, .html, slides (each heading starts one), with images, .docx and PDF.\n"
            "- Downloads open the print dialog, and a diagram adds .svg, .png and Copy as picture.\n"
            "## Page and code\n- Set page width, text size, line spacing and the toolbar row there.\n"
            "- Page view shows the paper's width and a line where each page ends.\n"
            "- Code switches are wrap, whitespace, minimap and Vim keys.\n"
            "## Writing switches\n- Dim all but this paragraph, Keep this line centred, Margin reader and Serif for reading are there.\n"
            "- So are Autocorrect, Autocorrect in this document (keeps one document as typed) and Suggest words.\n"
            "- Suggest changes adds Review the next change, Accept all changes and Reject all changes. Read aloud is there too."
        ),
    },
    {
        "id": "diagram-window",
        "keywords": ("diagram builder window", "shelf", "fold list", "fold picture", "unsaved diagram changes",),
        "badge": {"label": "Documents", "tab": "documents"},
        "body": (
            "The builder window draws with blocks, and the picture follows.\n"
            "## Views and picking\n- Picture gives the drawing the room, List gives the blocks list the room, and Source is the text.\n"
            "- A line beside them says which view you are in.\n"
            "- Pick a block in the picture or the list and it is picked in the other too.\n"
            "- Shift, Ctrl or Cmd and click picks several blocks; a press on empty space or Escape lets go.\n"
            "## Build\n- Press N to add a box, Tab on the last box to add one joined to it, and Enter to name it.\n"
            "- Insert on a block adds one after it, Delete removes it and Ctrl+Z undoes.\n"
            "- Dragging a block on the picture reorders the blocks, because the picture lays itself out.\n"
            "- The shelf's left arrow folds the shelf to one button.\n"
            "- On a mind map or timeline, a shelf tile pressed or dropped on the picture adds after the picked block.\n"
            "## Move around\n- Drag the window by its title bar to move it.\n"
            "- Pan the picture with Space and drag, a right-drag or the wheel, and Fit brings it back.\n"
            "- [ and ] fold the list and the picture, F6 leaves the blocks, Ctrl+Enter keeps the diagram and ? lists keys.\n"
            "## Unsaved changes\n- If the page closes with this window open, the next open offers your changes back."
        ),
    },
    {
        "id": "board-format-line",
        "keywords": ("fill style", "gradient", "corners", "dashes", "arrow body", "bend points", "arrowhead",),
        "badge": {"label": "Library", "tab": "library"},
        "body": (
            "The Style tab sets how a shape is filled and how its lines are drawn.\n"
            "## Fill\n- Colour is inside a shape or box, and its switch turns it on or off.\n"
            "- Opacity runs from 0 clear to 100 solid; drag, type or pick from the arrow. The line keeps its own.\n"
            "- Style is solid, hatch, cross hatch, dots, dashes or zigzag, in the fill's colour.\n"
            "- Gradient sets the colour the fill fades to and which way. A Picture hides the fill colour while it is there.\n"
            "## Line and corners\n- Colour, Width in pixels, Pattern (solid, dashed or dotted) and Opacity set a line or edge.\n"
            "- Corners are sharp, rounded or one smooth curve through the points, with Radius in pixels.\n"
            "- Corner radii rounds each corner separately; all empty is the default.\n"
            "- Dashes takes your own dash and gap lengths, such as 8 4. Flow moves dashes along the line to show direction.\n"
            "## Connector\n- Path is curved, straight, elbow, entity relation or isometric. The last two take no bends.\n"
            "- Shape draws a line, double line, block, flex or tapered arrow, pipe or wire.\n"
            "- An arrow's head is at the end, or at any end with a mark. Start and End set the marks and their size.\n"
            "- Jumps hop over a line underneath, and Jump size is the hop's width. Bend points are x, y pairs; empty clears them.\n"
            "- Arrow body and Arrow head set a block or flex arrow's thickness and head; empty follows the line width.\n"
            "- An end dropped on another connector's line moves with it, and floats free if that line is deleted."
        ),
    },
    {
        "id": "board-format-text",
        "keywords": ("line spacing", "letter spacing", "wrap words", "connector label", "text on path",),
        "badge": {"label": "Library", "tab": "library"},
        "body": (
            "The Text tab sets the words in a shape, box or connector label.\n"
            "## Font and paragraph\n- Font sets the face, Size in pixels, Colour, Opacity of the words, and bold, italic, underline or strikethrough.\n"
            "- Align and Vertical place the words across and down the box.\n"
            "- Line spacing is a multiple of the text size (empty is automatic), and Letter spacing is in pixels.\n"
            "- Fit shrinks text to fit the shape. Direction is left to right, right to left or vertical.\n"
            "- Text shadow goes under the words only; the box keeps its own Shadow.\n"
            "## Shape label\n- Background and Outline put a box behind the words, each with a switch.\n"
            "- Position is inside the shape, or above, below, left or right of it.\n"
            "- Width is where words wrap (empty follows the shape). Wrap words off keeps lines whole.\n"
            "- Rich text reads the words as markdown, so lists, bold, italic and links show.\n"
            "- Spacing keeps pixels clear at the top, right, bottom and left.\n"
            "## Connector label\n- Position slides the label along the connector. Colour, Size and Look set its colour, size, bold and chip.\n"
            "- Text on path sets the label along the line, turning with it.\n"
            "- Second label adds a label for the other end, in the first one's size and colour, with its own Position."
        ),
    },
    {
        "id": "board-picture-format",
        "keywords": ("crop picture", "brightness", "contrast", "alt text", "replace picture", "captions", "svg",),
        "badge": {"label": "Library", "tab": "library"},
        "body": (
            "A picture on a board can be cropped, adjusted and filed from the Format panel.\n"
            "## Crop and adjust\n- Crop cuts it to a shape; a square cropped to an ellipse is a circle.\n"
            "- The button beside Crop crops on the picture: drag the box's handles or nudge with arrows, and Escape ends.\n"
            "- Trim edges is the same cut in percent from each side. Undo puts it back, and exports match.\n"
            "- Edit turns a quarter, flips and greys out, and the last button clears them. The file is untouched.\n"
            "- Brightness and Contrast are in percent; 100 or empty is as shot.\n"
            "## File, words and captions\n- File swaps in another picture, keeping place, size, crop and style. Undo brings the old one back.\n"
            "- Alt text is what a screen reader says. A dropped file starts with its file name; empty reads its Layers name.\n"
            "- An SVG is cleaned first, so it stays sharp. Scripts, outside links and web content come out.\n"
            "- A cleaned file's original can be kept, shown only as a picture. One that cannot be cleaned becomes a PNG.\n"
            "- Library files a board picture in the Library, where it is searched and captioned. Until then it stays unlisted.\n"
            "- Captions draws a saved picture's caption under it, on every board and in a note's popup in the Graph.\n"
            "- The timeline view of that popup shows captions too, and its menu has the same switch."
        ),
    },
    {
        "id": "mind-map-ring",
        "keywords": ("ring", "topic colour", "core idea", "line label", "straighten line", "map canvas", "rail",),
        "badge": {"label": "Library", "tab": "library"},
        "body": (
            "Every action on a map has one place, starting at the topic's ring.\n"
            "## The ring and the bar\n- Click a topic: its ring adds a topic under it or beside it, folds, deletes, connects, or opens More.\n"
            "- A topic's bar sets bold, core idea, size, colour, icon, shape and the line's own weight.\n"
            "- Right-click a topic, More, Topic colour (Branch colour past the first trunk).\n"
            "## Lines and branches\n- Right-click a line to reverse, label or cut it. Double-click it to label it, and its grip straightens it.\n"
            "- More, Branch draws a boundary or summarises a topic; select several side by side to summarise them together.\n"
            "- More, Topic, Comment… starts a thread. Present, in the top bar, shows one branch at a time, and Esc ends.\n"
            "## The canvas\n- Double-click the canvas for a new trunk, and right-click it for the map's menu.\n"
            "- Escape takes back a drag you have not let go of. Ctrl+0 or Shift+1 fits the map; Ctrl+1 is 100%.\n"
            "- The canvas's background colour is in View, in the top bar, and PNG or SVG export keeps it.\n"
            "- The rail adds a new trunk, focuses one branch, sets the layout and tidies."
        ),
    },
    {
        "id": "graph-lines",
        "keywords": ("solid line", "dashed", "dotted", "layout", "matrix", "treemap",),
        "badge": {"label": "Graph", "tab": "graph"},
        "body": (
            "What you are looking at on the graph.\n"
            "## Lines and dots\n- Solid lines are links you or Atlas made, dashed ones trains of thought and dotted ones similar.\n"
            "- A bigger dot has more links, and a small dark spot on it means the note has references.\n"
            "## Layouts\n- Force lets links pull notes together. Tree, Radial and Arc lay them out from one note.\n"
            "- Treemap boxes notes by category, sized by their links. Tessellation gives each note a cell of a tiled plane.\n"
            "- Matrix lists notes down and across, a filled square where two link. Past 300 notes it groups by category.\n"
            "- Timeline runs left to right by when notes were made, with links as arcs above.\n"
            "- Subway, under More, draws each category as a line and each note as a station.\n"
            "## Shape, colour and size\n- Organic follows the links, Clusters gathers each category and Galaxy puts the best-connected in the middle.\n"
            "- Colour paints dots by category, topic, note type, age, tag or another rule.\n"
            "- Size grows a dot for more connections, a longer note or a more recent one.\n"
            "- Without a search model, Map of meaning uses shared words. Settings, Search and index installs one."
        ),
    },
    {
        "id": "graph-show",
        "keywords": ("similarity", "groups", "gravity", "minimap", "skin",),
        "badge": {"label": "Graph", "tab": "graph", "target": "graph-options-toggle"},
        "body": (
            "Extra nodes, filters, groups and physics on the graph.\n"
            "## Show\n- Entities draws people, places and things as nodes joined to the notes that mention them.\n"
            "- Documents and Boards add a node per attached document, mind map or whiteboard.\n"
            "- Similarity joins each note to its two closest matches with a faint dashed line, darker when stronger.\n"
            "- Point at a note to see how close each match is, and raise Match strength to keep only the closest.\n"
            "## Filter and Groups\n- Show up to hides notes made after the slider's date, and Play replays them in order.\n"
            "- Type words under Groups and press Add, and matching notes, later ones too, take one colour.\n"
            "- A group's colour wins over Colour, and the x beside it removes it.\n"
            "## Display\n- Labels name the best-connected notes and favourites, more as you zoom. Off, only the pointed-at note is named.\n"
            "- The minimap shows the whole map. Pick its corner or Off, drag on it to move, or fold it.\n"
            "- Skin is Plain, Night sky (notes as stars) or Sea chart (ink on parchment).\n"
            "## Physics\n- Gravity pulls notes to the middle, Spread sets how far apart linked notes sit and Link force how hard they pull.\n"
            "- Length by similarity sits closer matches nearer, and Group by category gathers each category.\n"
            "- Reshuffle layout starts again, and pinned notes stay put."
        ),
    },
    {
        "id": "reminder-after",
        "keywords": ("triage", "overdue", "outlook", "google calendar", "ics",),
        "badge": {"label": "Reminders", "tab": "reminders"},
        "body": (
            "What happens after a reminder falls due, and how to use other calendars.\n"
            "## Late and done\n- Overdue has Triage: keep, drop or reschedule each or all, and Undo restores.\n"
            "- Ticking off a reminder from a note asks how it went and adds that line. Skip adds nothing.\n"
            "- A reminder naming a person or topic your notes know offers Brief: promises, then their last notes.\n"
            "## Other calendars\n- Add all to calendar (.ics) in the More menu saves every upcoming one, each with its due or early alert.\n"
            "- Add to Google Calendar and Add to Outlook open that service's page, only when you press them.\n"
            "- Import a calendar (.ics) reads a file as reminders or events, and names any it skipped."
        ),
    },
    {
        "id": "desktop-window",
        "keywords": ("system tray", "tray icon", "close to tray", "keep running", "console window", "dev view", "user view", "quit the app", "x button",),
        "badge": {"label": "Desktop companion", "section": "appearance", "target": "desktop-companion-row"},
        "body": (
            "In the desktop app, choose what closing the window does and whether a console shows.\n"
            "## Close the window\n- Closing the window keeps Tessellate in the tray: the X button hides the window and the app keeps running.\n"
            "- Press the tray icon to bring the window back. Right-click it and choose Quit to close the app and stop its background work.\n"
            "- With that off, closing the window quits.\n"
            "## The console\n- Dev view: keep a console window open shows a console beside the app. It is on by default.\n"
            "- With it off there is only the app window and the tray icon. The tray icon's menu switches it too, and the app restarts briefly."
        ),
    },
]

PAGE_META: dict[str, dict] = {
    "writing-keys": {"title": "Writing keys and list keys", "path": "Keyboard"},
    "search-operators": {"title": "Search operators and suggestions", "path": "Find anything"},
    "notes-filter": {"title": "Filtering the notes list", "path": "Notes tab, the filter box"},
    "connections-column": {"title": "The Connections column", "path": "Notes tab, beside the list"},
    "recordings-library": {"title": "Recordings in the Library", "path": "Library, Recordings"},
    "tray-cards": {"title": "The tray and card menus", "path": "The tray in the status bar"},
    "picker-extras": {"title": "Recent picks and skin tone in the picker", "path": "Any emoji and icon picker"},
    "popup-agent": {"title": "The popup agent", "path": "Ctrl+Shift+A, or Agent in the status bar"},
    "attach-picker": {"title": "Choosing what a message reads", "path": "Chat, Attach under the box"},
    "ask-quoted": {"title": "Answers quoted from your notes", "path": "Ask, From your notes"},
    "goal-cards": {"title": "Goal cards and task details", "path": "Notes, Goals and Tasks"},
    "note-formatting": {"title": "Formatting in a note", "path": "Notes, Capture"},
    "export-details": {"title": "What exports and imports carry", "path": "Settings, Import & export"},
    "search-strictness": {"title": "Search strictness numbers", "path": "Settings, Search and index, Search relevance"},
    "answer-progress": {"title": "While an answer is coming", "path": "Chat tab, the line under an answer"},
    "composer-badge": {"title": "The badge on an answer", "path": "Chat and Ask, the badge by the name"},
    "skill-build": {"title": "Writing your own skill", "path": "Settings, Skills, New skill"},
    "adapt-quiet": {"title": "More of this and quiet hours", "path": "Settings, What it knows about you, Learned from you"},
    "model-jobs": {"title": "A model for each job", "path": "Settings, Models"},
    "tools-budget": {"title": "Small models and run limits", "path": "Settings, Tools it can use, Budget"},
    "web-private": {"title": "What a web search sends", "path": "Settings, Web search"},
    "search-models": {"title": "Tuning and repairing search", "path": "Settings, Search and index"},
    "phone-certificate": {"title": "The phone certificate", "path": "Settings, Account & security, Other devices"},
    "backup-details": {"title": "Backups and restoring in detail", "path": "Settings, Import & export, Backups"},
    "recovery-keys": {"title": "Recovery key, resets and re-encrypting", "path": "Settings, Account & security"},
    "document-ai-edit": {"title": "Ask Atlas to edit a document", "path": "Library tab, Documents, the AI button, Edit"},
    "code-run-panel": {"title": "The run panel: problems, tests, console and debug", "path": "A code document, the panel under the editor"},
    "code-snippets": {"title": "Snippets and your own sections", "path": "A code document, Snippets (beside Run; on a phone, the ⋯ menu)"},
    "documents-sidebar": {"title": "The documents list and outline sidebar", "path": "Library tab, Documents, the sidebar"},
    "documents-toolbar": {"title": "The document bar and file types", "path": "Library tab, Documents, the bar over the page"},
    "documents-more-menu": {"title": "The document's ⋯ menu", "path": "Library tab, Documents, the ⋯ menu in the bar"},
    "diagram-window": {"title": "The diagram builder window", "path": "A diagram, Edit as blocks or Diagram builder"},
    "board-format-line": {"title": "Fill, line and connector settings on a board", "path": "A board's Format panel, Style tab"},
    "board-format-text": {"title": "Text and label settings on a board", "path": "A board's Format panel, Text tab"},
    "board-picture-format": {"title": "Crop, adjust and file a picture on a board", "path": "A board, a picture, Format panel"},
    "mind-map-ring": {"title": "The topic ring, lines and the map canvas", "path": "A mind map, click a topic"},
    "graph-lines": {"title": "What the graph's dots, lines and layouts mean", "path": "Graph tab"},
    "graph-show": {"title": "What the graph's Options add to the map", "path": "Graph tab, Options"},
    "reminder-after": {"title": "Late, done and saved to a calendar", "path": "Reminders tab"},
    "desktop-window": {"title": "The app window, tray and console", "path": "Settings, General"},
}

#: Which topic each follows in the Guide's list, and so its group.
PAGE_AFTER: dict[str, str] = {
    "writing-keys": "shortcuts",
    "search-operators": "search",
    "notes-filter": "notes-controls",
    "connections-column": "notes-list",
    "recordings-library": "voice",
    "tray-cards": "object-move",
    "picker-extras": "emoji-and-icons",
    "popup-agent": "chat-controls",
    "attach-picker": "chat-attach-cards",
    "ask-quoted": "answers-from-notes",
    "goal-cards": "goals-lists",
    "note-formatting": "markdown",
    "export-details": "import-export",
    "search-strictness": "search-index",
    "answer-progress": "ask-chat",
    "composer-badge": "answers-from-notes",
    "skill-build": "skills",
    "adapt-quiet": "adapt",
    "model-jobs": "models",
    "tools-budget": "tools-setting",
    "web-private": "websearch",
    "search-models": "search-index",
    "phone-certificate": "phone",
    "backup-details": "import-export",
    "recovery-keys": "lock",
    "document-ai-edit": "document-ai-ask",
    "code-run-panel": "code-run",
    "code-snippets": "code-panel",
    "documents-sidebar": "documents",
    "documents-toolbar": "documents",
    "documents-more-menu": "documents",
    "diagram-window": "diagram-blocks",
    "board-format-line": "board-format",
    "board-format-text": "board-format",
    "board-picture-format": "board-format",
    "mind-map-ring": "mind-map-controls",
    "graph-lines": "graph",
    "graph-show": "graph-display",
    "reminder-after": "reminders-controls",
    "desktop-window": "desktop-companion",
}

PAGE_LEADS: dict[str, str] = {
    "writing-keys": "The keys for writing, and for walking the category list.",
    "search-operators": "The words that narrow a search, alone or together.",
    "notes-filter": "What the Notes filter box understands, with no AI.",
    "connections-column": "What is joined to the note you are reading.",
    "recordings-library": "Play, mark, trim and label what you recorded.",
    "tray-cards": "Hold cards across pages, and reach a card menu's submenus.",
    "picker-extras": "What the emoji and icon picker remembers.",
    "popup-agent": "Ask or act from any tab, without leaving it.",
    "attach-picker": "Tick the things your next message should read.",
    "ask-quoted": "How an answer with no AI is put together.",
    "goal-cards": "What the cards on Goals and Tasks can do.",
    "note-formatting": "A note is plain text, with a few things that do something extra.",
    "export-details": "What each export holds, and what an import brings along.",
    "search-strictness": "The two numbers that decide what a search by meaning shows.",
    "answer-progress": "The line under a coming answer says what is happening.",
    "composer-badge": "The badge by the name says who wrote an answer: Composer, or Atlas with the model's name.",
    "skill-build": "A skill of your own says what to do, in what steps, with which tools.",
    "adapt-quiet": "You can steer how often the app offers you things unasked.",
    "model-jobs": "Each job can run on the chat model, a small utility model or one of its own.",
    "tools-budget": "Two settings help small models and stop a run that goes wrong.",
    "web-private": "Web search is the one part of Tessellate that goes online.",
    "search-models": "Search by meaning can be tuned, repaired and rebuilt.",
    "phone-certificate": "The phone trusts a small certificate authority made on this computer.",
    "backup-details": "A full backup or a daily one can be restored, and the current notebook is saved first.",
    "recovery-keys": "A recovery key is a second way to open your private notes.",
    "document-ai-edit": "The Edit mode of the AI panel proposes a change to a document, which you accept or discard.",
    "code-run-panel": "The panel under the editor holds a run's output and the tools beside it.",
    "code-snippets": "The Snippets tab keeps ready-made code and your own.",
    "documents-sidebar": "The sidebar beside a document lists your recent documents and what is in the open one.",
    "documents-toolbar": "The bar over a document holds its views, tools and menus.",
    "documents-more-menu": "The ⋯ menu in a document's bar holds its downloads, page settings and writing switches.",
    "diagram-window": "The builder window draws with blocks, and the picture follows.",
    "board-format-line": "The Style tab sets how a shape is filled and how its lines are drawn.",
    "board-format-text": "The Text tab sets the words in a shape, box or connector label.",
    "board-picture-format": "A picture on a board can be cropped, adjusted and filed from the Format panel.",
    "mind-map-ring": "Every action on a map has one place, starting at the topic's ring.",
    "graph-lines": "What you are looking at on the graph.",
    "graph-show": "Extra nodes, filters, groups and physics.",
    "reminder-after": "What happens after a reminder falls due, and calendar files.",
    "desktop-window": "Choose what closing the window does, and whether a console shows beside it.",
}
