"""The Guide's reference, part one, middle: the entries `help_topics_core` adds after its keyword adjustments.

Moved out of `help_topics_core.py` whole (L-world-class-914, a pure move: text and order unchanged);
`help_topics_core.HELP_TOPICS` extends with `MID_TOPICS` at the place the literal stood, so the
Guide's order is the one it always had. Data only: no imports.
"""

from __future__ import annotations

MID_TOPICS: list[dict] = [
    {
        "id": "write-with-atlas",
        "keywords": (
            "write for me",
            "write with atlas",
            "writing room",
            "draft a note",
            "rewrite",
            "continue the draft",
            "bullets to prose",
            "prose to bullets",
            "write an essay",
            "write an email",
            "draft",
            "make a diagram",
            "make a flowchart",
            "mind map from text",
            "writing without a model",
            "tidy and spellcheck",
            "make it formal",
        ),
        "body": (
            "The Writing room (Notes tab) drafts, rewrites and translates.\n"
            "## Make a draft\n- Pick draft a note, continue or rewrite, bullets to prose, prose to bullets, a diagram or translate.\n"
            "- Choose a voice and length too.\n"
            "- Add notes as sources so the draft stays true to them. A note dropped or pasted from the Tray into Your thoughts counts.\n"
            "- Press Draft. The pill in the bar names the model, so press it to pick another.\n"
            "- The model is also set on that row, or in Settings, Models.\n"
            "## Keep or undo a draft\n- The draft stays in the box to edit; save it as a note when it reads right.\n"
            "- Your words are never overwritten. Undo steps back, and every draft stays under the box.\n"
            "- The draft is kept for you, sealed once the notebook has a password; the line under it says when it could not be.\n- Saving words from a private note files a private note.\n## Without a model\n- With no model Atlas works by set rules, and marks the result From your words.\n"
            "- It offers tidy and spellcheck, your notes by date, plain or formal words, bullets and a diagram.\n"
            "- Refine takes shorter, add a summary, as bullets, as a list, as prose, formal or tidy up.\n"
            "- It can also make it plain words or a diagram.\n"
            "- Carry on and Translate need a model."
        ),
        "badge": {"label": "Writing room", "tab": "notes"},
    },
    {
        "id": "security",
        "keywords": (
            "password",
            "lock",
            "locked",
            "lock screen",
            "security",
            "sign in",
            "log in",
            "private note", "note private",
            "encrypt",
            "forgot password",
            "ad blocker",
            "recovery key",
            "idle",
            "pin code",
            "set a pin",
            "unlock pin",
            "my pin",
            "quick unlock",
            "windows hello",
            "where you left off",
            "unsaved words after lock",
        ),
        "body": (
            "Settings, Account & security sets a password, typed twice the first time.\n"
            "## Lock and sessions\n- The lock button in the top bar locks it now; it locks itself after the idle time you choose.\n"
            "- Sessions lists each open one with an End button.\n"
            "- After a few wrong passwords the lock screen counts down the wait.\n"
            "- An open dialog or popover is put away meanwhile and comes back.\n"
            "- Every open tab locks together. Unsaved words are sealed with your password and put back after you unlock.\n"
            "- If the lock screen says they are only in this window, unlock there before you close it.\n"
            "- Where you left off, in the toast and the {keys:palette} palette, lists those boxes and jumps there.\n"
            "- Waiting marks sealed words whose box holds others: press to add them.\n"
            "## Private notes\n- To make a note private, open its ... menu and press Make private; Make readable undoes it.\n"
            "- Private notes are never sent to the AI, so their menu has no Tag and file, Improve writing or Ask Atlas.\n"
            "- Private documents too; a chat inside an open private space reads it.\n"
            "## Forgot the password\n- Press Forgot your password? on the lock screen, on this computer.\n"
            "- With a recovery key you set a new one and keep private notes.\n"
            "- Without it, a reset keeps everything else and leaves private notes sealed.\n"
            "## Taken for another device\n- An ad blocker or VPN can do that: open Tessellate from its icon or start file.\n"
            "## PIN and Windows Hello\n- Set up a PIN for this computer takes your password, then 4 to 12 digits twice.\n"
            "- The lock screen then takes the PIN or password, on this computer only; phones need the password.\n"
            "- The computer's own protected store keeps it, never the notebook or a backup.\n"
            "- Five wrong PINs, a password change or Forget PIN remove it.\n"
            "- Unlock with Windows Hello, under the PIN, takes face, finger or Windows PIN on this computer only.\n"
            "- A password change, re-encrypting or a restore turns it off; your password always works.\n"
            "- Windows keeps its key: your notebook and backups get no easier to open.\n"
            "- The switch shows only in a browser that supports it, at a localhost address."
        ),
        "badge": {"label": "Account & security", "section": "account"},
    },
    {
        "id": "search",
        "keywords": (
            "search",
            "find",
            "find anything",
            "look for",
            "filter",
            "where did",
            "locate",
            "ctrl p",
            "operator",
            "search my notes",
            "saved search",
            "search chats",
        ),
        "body": (
            "Find anything ({keys:findAnything}, or the dashboard's search box) searches your notes and everything else, by words and by meaning, and runs commands.\n"
            "## What it looks through\n- Notes, documents, boards, mind maps, files, links, reminders, chats and recordings (by title and by what was said).\n"
            "- Each result wears its kind, and the chips narrow to one.\n"
            "- A document is matched by meaning a section at a time, and opens at that section.\n"
            "- Each result has a line saying why it was found, and a note you open from one has your words marked.\n"
            "- Sums, unit conversions and date questions are answered at the top.\n"
            "- Drag a result by its handle onto the chat, a board, a document or the tray.\n"
            "## Narrow and save\n- Typed filters such as tag:work, cat:work, -word, status:open (a property) or tags:<2 (how many tags) narrow a search.\n"
            "- is:deleted looks in the bin, which is otherwise left out.\n"
            "- The star saves a search as a row in the Notes sidebar.\n"
            "- To narrow only the notes list, use Filter notes on the Your notes tab; the Filter button beside it picks category, tag, date, kind, has a file and favourite.\n"
            "- A small typo that finds nothing is searched as the nearest word your notes use, with \"showing results for\".\n"
            "- When nothing matches, it says what was searched and offers one way on: every kind, Maybe you mean, a spelling or a feature.\n"
            "## Suggestions as you type\n- Every search box suggests recent searches, then titles, tags and categories that start with your words.\n"
            "- Tab or Right takes the grey text, Down and Up walk the list, and Esc or a click outside closes it.\n"
            "- A recent search has its own x. Settings, Search and index, Search boxes turns suggestions off.\n"
            "- Settings, Import & export, Clear and forget clears every box's recent searches.\n"
            "## From Chat\n- Chat answers \"notes mentioning test\" from every matching note, one line and link each, with the same count the greeting offers.\n"
            "- Name a note's language (\"japanese note\", \"notes written in French\") to find it by script or everyday words, with no web search."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "links",
        "keywords": (
            "link",
            "linked",
            "linking",
            "connect",
            "connection",
            "backlink",
            "wiki link",
            "link two notes",
            "related notes",
            "find links",
            "suggested links",
            "why suggested",
            "suggestions",
            "merge names",
            "same person",
            "link type",
            "kind of link",
            "part of",
            "link properties",
        ),
        "body": (
            "Link one note to another by typing [[ and picking its title (goals, meetings and files too).\n"
            "## Make and use links\n- Hover or focus a [[link]] to preview its note.\n- A preview of a note with no words says what it holds, such as A sketch.\n"
            "- The link shows on both notes, with a menu to add a reason, open or remove it.\n"
            "- Atlas suggests links as you write. A note's menu has Link to, like its popup on the Graph.\n"
            "- Its menu has Copy wiki link (a [[link]] for another note) and Copy app link (opens the note).\n"
            "- Delete the [[name]] and its link goes with it; rename a note, picture, file or recording and a message offers to update links (not in code).\n"
            "- In a private space, only its own links change, while it is open.\n"
            "## Suggested links\n- Find links to add (Loose ends), Suggest links (the Graph's ⋯) or the palette open Suggestions.\n"
            "- Suggestions (four kinds): Links, each with a menu for a reason or dismissing; Link types; Tensions, notes that disagree; Names, to Merge.\n"
            "- Link N at 70% or more links every pair that sure, after asking. More has Suggest reasons and Explain your existing links.\n"
            "- Accepting or dismissing one teaches it which reasons to trust, and a dismissed one stays gone.\n"
            "- The sheet's list picks the kind, and each row says how many wait, as in Links (3).\n"
            "- Tensions reads likely pairs with your local model only after Start the review, showing both sides with dates.\n"
            "- Merge in Names keeps the fuller name, moves every mention and keeps the other as an alias.\n"
            "- Link types reads words like \"for example\" or \"evidence\" in a link's sentence. Accepting sets that type.\n"
            "## Kinds of link\n- A link's ⋯ has Kind and properties: Supports, Part of or your own, read back as Supported by or Has part.\n"
            "- Supersedes marks the newer note, and the older shows Superseded by.\n"
            "- Kinds of link in the command palette adds, renames and deletes your own.\n"
            "- The assistant can link two notes with these kinds."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "troubleshooting",
        "keywords": (
            "not working",
            "isnt working",
            "doesnt work",
            "broken",
            "error",
            "no model",
            "cant connect",
            "cannot connect",
            "stuck",
            "crash",
            "fails",
            "logs",
            "not answering",
            "isnt answering",
            "not replying",
            "doesnt answer",
            "get an error",
            "out of date",
            "looks wrong",
            "clear cache",
            "clear the cache",
            "app cache",
            "stale",
            "after an update",
        ),
        "body": (
            "If Atlas does not answer, the message says why, with Try again and Settings, Models. Models there says whether a model is connected.\n"
            "## First steps\n- Start Ollama (or LM Studio, or a llama.cpp server), pick a model and press Connect.\n"
            "- With no model, Ask and Chat still answer from your notes.\n"
            "- Drafting, skills marked needs a model, and Agent mode without “{name:pkgTools}” wait for one.\n"
            "- Settings, Logs shows last errors; this is what to send when you report a problem.\n"
            "- A finished task's Logs, in Background tasks, opens them filtered to it.\n"
            "- After an update, if something looks broken, open Settings, Import & export, {name:refreshFiles}.\n"
            "- It forgets saved copies of pages and scripts, reloads them, and deletes nothing in your notebook.\n"
            "## Clear and undo\n- Clear and forget removes recent searches in every search box, saved previews, the Atlas guide's conversation.\n"
            "- And dismissed suggestions, each with Undo for ten seconds.\n"
            "- What this browser keeps is a list there: searches, previews, drawn diagrams, undo steps, how you left each page, the app's files.\n"
            "- Previews, diagrams and the app's files come back by themselves; words you have not saved are only counted.\n"
            "- Dismissed suggestions are merges, links, link types, contradictions, old-note reminders and insights.\n"
            "- Under the dismissed suggestions, Review them one by one lists each with its own Restore, which offers just that one again.\n"
            "- Every setting change is undoable: the toast, {keys:undo} and Recent changes (the last twenty).\n"
            "- Recent changes also lists clears, stays on this device, and leaves out notes (status bar and bin)."
        ),
        "badge": {"label": "Models", "section": "models"},
    },
    {
        "id": "performance",
        "keywords": (
            "slow",
            "laggy",
            "lag",
            "memory usage",
            "ram",
            "cpu",
            "speed up",
            "freeze",
            "freezes",
        ),
        "body": (
            "If the app feels slow, turn on Performance mode in Settings, Appearance: it switches off the glass, the background art and most animation.\n"
            "## The app itself\n- Settings, Appearance also has the glass and Animated background switches on their own.\n"
            "## A slow AI\n- If the AI is slow, the model is the cause, not the app, as it runs on this computer.\n"
            "- A smaller model answers faster. Settings, Models, {name:testModels} times yours.\n"
            "- The built-in search engine uses about {limit:engine_memory_mb} MB of memory while the app is open.\n"
            "- Ollama's nomic-embed-text in Settings, Search and index keeps Tessellate itself near {limit:app_memory_mb} MB.\n"
            "## On battery\n- Low power (Settings, Background tasks) ticks what may run on battery and when plugged in.\n"
            "- An unticked item rests until the power source changes.\n"
            "- Animations are the companion and Atlas loops, and background jobs are the tidying passes.\n"
            "- Model warm-up loads the search and filing models early.\n"
            "- Unticking Animations makes the companion rest, whatever Motion at rest says.\n"
            "- A computer that cannot say whether it is on battery counts as plugged in."
        ),
        "badge": {"label": "Appearance", "section": "appearance"},
    },
    {
        "id": "tour",
        "keywords": (
            "tour",
            "guided tour",
            "walkthrough",
            "onboarding",
            "tutorial",
            "show me around",
            "getting started",
            "learn the app",
            "new here",
            "search help",
        ),
        "body": (
            "The guided tour walks through the whole app a section at a time, pointing at the real controls.\n"
            "- Start it from Settings, Help and guide, with Start the tour for all of it.\n"
            "- Or press a part's row to start there and carry on to the next.\n"
            "- Back, Next and Finish move through it; left part way, it starts there again.\n"
            "- Search under Welcome and tours narrows the help topics to your words. Esc clears it."
        ),
        "badge": {"label": "Help", "section": "help"},
    },
    {
        "id": "personas",
        "keywords": (
            "persona",
            "personality",
            "sound like",
            "sounds like",
            "character",
            "coach",
            "analyst",
            "voice of atlas",
            "change atlas",
            "greeting voice",
            "regenerate greeting",
            "thinking words",
            "persona pill",
            "response style",
        ),
        "body": (
            "A persona changes how Atlas talks, not what it knows: answers stay grounded in your notes whichever one is active.\n"
            "## Choose or write one\n- Pick one from the persona and length pill in the bar of the chat box.\n"
            "- Edit built-ins or write your own in Settings, Personas (New persona).\n"
            "- {ai_name} in your text becomes Atlas's name.\n"
            "- In a narrow window the pill shows only the persona's mark.\n"
            "- Each persona also has thinking words, one per line, shown while an answer runs.\n"
            "- Change them in the persona's editor.\n"
            "## With no model\n- With no model running, any persona greets you on the Dashboard in its own voice.\n"
            "- A role and mood are read from its words (a grumpy sea captain, a warm grandmother, Gandalf).\n"
            "- Failing a role, a tone (gentle, strict) is read, or its name gets a lasting voice of its own.\n"
            "- Its lines are put together from the voice's own words, so two personas rarely say the same thing.\n"
            "- The ... beside the dashboard greeting writes it again or changes its voice.\n"
            "- An answer from no model opens and closes in that voice too, around the same facts.\n"
            "- Each turn has a new line, and Ask again picks others.\n"
            "## What stays plain\n- A persona never touches your text: spelling fixes, rewrites, edits, titles and tags stay plain.\n"
            "- Name one to use it (rewrite this as the pirate)."
        ),
        "badge": {"label": "Personas", "section": "personas"},
    },
    {
        "id": "translate",
        "keywords": (
            "translate",
            "translation",
            "translator",
            "language",
            "another language",
            "spanish",
            "french",
            "german",
            "chinese",
            "japanese",
        ),
        "body": (
            "The Writing room translates what you put in the box.\n"
            "## In the Writing room\n- Press Translate, or pick a language under Translate into, beside Draft.\n"
            "- The local model keeps facts, names, numbers and markdown, and leaves code and links alone.\n"
            "- It needs a model connected.\n"
            "## Without a model\n- With no model, Translate this in the command palette translates a selected passage on this computer.\n"
            "- It goes between English and Spanish, French, German, Italian or Portuguese.\n"
            "- It needs Translate offline, and that language's package, from Settings, Packages."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "templates",
        "keywords": (
            "template",
            "templates",
            "preset",
            "layout",
            "meeting template",
            "journal template",
            "reuse",
            "code template",
            "starter",
        ),
        "body": (
            "Capture has templates. Template above the box lists them, previewing the note.\n"
            "## Use and make them\n- Use this template starts the note with its outline, never replacing typed text without asking.\n"
            "- Save your own in Settings, Templates (New template).\n"
            "- There Draft with Atlas writes one from its name and one line. Press again for another, nothing saves until added.\n"
            "- The picker's Manage templates opens that page.\n"
            "## Ask in Chat\n- Chat makes and changes them, model or none, after you confirm, with Undo.\n"
            "- Say “make a template called Lab report with sections Aim, Method and Results”.\n"
            "- Or “add a section called Discussion to the Lab report template”.\n"
            "- Or “show the Lab report template” or “delete the Lab report template”.\n"
            "## Document templates\n- A new document offers a gallery: letter, report, essay, CV, proposal and planning templates.\n"
            "- Code ones (Python, FastAPI, JavaScript tests, HTML, SQL, README, notebook, p5.js) open in the code view.\n"
            "- New code file starts on Blank file. Pick a language to make untitled.py, .js and so on.\n"
            "- The Today button in Library, Documents opens today's document, or starts it from the Daily template.\n"
            "- In a document, the \"/\" menu's Templates group inserts the writing and planning ones."
        ),
        "badge": {"label": "Templates", "section": "templates"},
    },
    {
        "id": "tags-categories",
        "keywords": (
            "tag",
            "tagging",
            "hashtag",
            "add a tag",
            "tag a note",
            "tag many notes",
            "tag several notes",
            "category",
            "categories",
            "categorise",
            "categorize",
            "filing",
            "file a note",
            "file my notes",
            "files my notes",
            "refile",
            "move to category",
            "rename category",
            "organise",
        ),
        "body": (
            "Atlas files each note into a category and suggests tags; #word adds your own.\n"
            "## Tag a note\n- Type #word in a note to tag it, anywhere in the words. The tags field completes from your tags (arrows, then Enter or Tab).\n"
            "- Change tags from the note's own row (press Add tags), or press the category there.\n"
            "- Press a tag chip to show the notes with that tag. Right-click it (or the menu key) to rename or remove it.\n"
            "## Tag many notes\n- To add a tag to many notes at once, press Select in Notes, tick them, then press Tags.\n"
            "- Or describe them in Chat: \"tag my notes from last week as recent\", \"move all notes with no category to Home\", \"delete all empty notes\".\n"
            "- Leave some out (\"except the January ones\"), or go on from a list: \"bin them\".\n"
            "- The card says how many and which; Confirm does it, one Undo puts all back. Private notes are never touched.\n"
            "## Change a category\n- In Capture, choose one in the Filing menu, or press the File under suggestion (hover for the reason) to set it.\n"
            "- Move a note to another category from its ... menu (Move to category) or its category chip.\n"
            "- Move it to another space from the same menu (Move to space).\n"
            "- Documents, pictures, files and recordings are filed the same way, from Tags, category and space in their ⋯ menu.\n"
            "- A card's category chip shows why it is there and offers to move it. Or drag the card to a sidebar category.\n"
            "## The sidebar\n- Categories are the sidebar of Your notes, with Most used and Saved searches as smaller groups.\n"
            "- The arrow beside each folds that section, and it stays folded. Show empty reveals categories with no notes.\n"
            "- Uni/Biology sits under Uni, whose arrow folds it, and pressing Uni shows both. The Tags row opens to your most used tags.\n"
            "- The calendar chip lists the dates a note mentions, which is not a reminder.\n"
            "## Bigger tidy-ups\n- Settings, Skills has Reorganise my categories and Clean up my tags for a bigger tidy.\n"
            "- Tidy, in the Notes bar, reviews weak links, stray tags, uncategorised and duplicate notes and old reminders."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "updates",
        "keywords": (
            "update",
            "updates",
            "upgrade",
            "new version",
            "latest version", "newer version",
            "release",
            "auto update",
            "version",
            "port",
            "address",
        ),
        "body": (
            "Settings, About says which version you have and has the Check for updates button.\n"
            "## What About shows\n- It shows the build, start time, address and port, and where the data folder is.\n- The build is the exact copy running: its date and short id, such as 26 Dec 2026, bdedd11.\n"
            "- Copy details puts them on the clipboard for a bug report.\n"
            "## Installing\n- A found update shows a bar with Update and close; the Windows app installs only when pressed.\n"
            "- Closing the bar hides it for that version, and Show the update bar turns it off.\n"
            "- After the first start, a notice under the top bar asks once whether to check for updates; nothing is checked until you answer.\n"
            "- The Check for updates button checks once, whatever the switch says.\n"
            "- The app checks the update's signature and version first, and an update is never an older version.\n"
            "- To go back, press Choose a specific version and pick one marked older; one that cannot open your notebook says so and is not installed.\n"
            "## Which versions\n- Follow the newest changes instead of finished releases is off by default.\n"
            "- Finished releases are numbered, built and tested, a few a month, each saying what changed.\n"
            "- The newest changes are the code day by day: new things sooner, and their mistakes too.\n"
            "- Also tell me about beta versions (off by default) offers a beta when it is the highest.\n"
            "- A final release always outranks its own betas.\n"
            "- A start.sh or start.bat copy pulls new code at launch only with Pull the latest code on.\n"
            "- The packaged app always installs releases, whatever the newest changes switch says."
        ),
        "badge": {"label": "About", "section": "about"},
    },
    {
        "id": "name",
        "keywords": (
            "memorymap",
            "memory map",
            "old name",
            "former name",
            "new name",
            "why the name changed",
            "tessellate",
            "called before",
        ),
        "body": (
            "Tessellate, formerly MemoryMap AI, is the same app under a new name.\n"
            "- Only the name changed. Your notes, settings, password and their folder stayed, and an update keeps all of it.\n"
            "- Settings, About shows the name and the version."
        ),
        "badge": {"label": "About", "section": "about"},
    },
    {
        "id": "notifications",
        "keywords": ("notification", "bell", "alert", "unread", "pop up", "popup", "dismiss"),
        "body": (
            "The bell in the top bar collects reminders coming due, finished background jobs and Atlas's suggestions.\n"
            "## In the list\n- The number on it is what you have not seen.\n"
            "- The app's own jobs stay in Settings, Background tasks unless one fails.\n"
            "- A pop-up with a button (Undo, Open it, Show it) is kept here with the same button.\n"
            "- A button that opens something still works after a restart. Undo works only while it can, then says Undo expired.\n"
            "- The circle marks a row read or unread, the cross removes it and the bin at the bottom clears all.\n"
            "- A reminder's row also has Done, which completes it here (a repeating one moves to its next time).\n"
            "## Quieten it\n- Reminders also pop up on their own while a tab or the desktop app is open.\n"
            "- To quiet them, turn on Mute notifications except reminders in Settings, General.\n"
            "- It is under Notifications and briefing, and a due reminder still gets through.\n"
            "- Quiet hours, beside it, hold reminders until a time you pick. Alarms still ring.\n"
            "- It quiets pop-ups and the panel for background jobs, agent runs and general activity."
        ),
        "badge": {"label": "Dashboard", "tab": "dashboard"},
    },
    {
        "id": "code-files",
        "keywords": (
            "code",
            "code editor",
            "code file",
            "coding",
            "programming",
            "python",
            "javascript",
            "syntax",
            "format code",
            "comment out",
            "emmet",
            "html",
            "css",
            "json",
            "script",
        ),
        #: The code editor's controls reference as well as its description
        #: (INBOX 410): one entry, not two, because a question about a code
        #: document is nearly always about what it can do. Written from
        #: `DOC_COMMANDS` (documents.js) and `docCodeEditing`'s keymap
        #: (documents-code.js); the chords are checked against the first.
        "body": (
            "A document can be code: give it the extension (fix.py, index.html).\n"
            "## What you get\n- You get syntax colours (PHP loads on first open), errors in the Problems panel, hover notes, swatches, guides and closing brackets.\n"
            "- Completions and snippets open as you type (the Code completions topic).\n"
            "- HTML, CSS, SCSS, Sass, Stylus and Less have Emmet: type an exclamation mark or ul>li*3, then Enter or Tab.\n"
            "- The command palette ({keys:palette}) has Emmet wrap and balance inward or outward.\n"
            "## Editing keys\n- Shift+Alt+F formats or trims, Ctrl+/ comments a line, Shift+Alt+A a block, Alt+Z wraps lines.\n"
            "- Ctrl+G goes to a line, F8 and Shift+F8 step through problems, Alt+Enter offers quick fixes.\n"
            "- F12 goes to a definition, Shift+F12 lists uses, F2 renames them (that name only, not another spelled alike). Ctrl+Shift+F finds in every document.\n"
            "- Ctrl+Alt+O or Ctrl+Shift+O goes to a symbol.\n"
            "- Alt+Up and Alt+Down move a line, Shift+Alt+Up and Shift+Alt+Down copy it, Ctrl+Shift+K deletes it.\n"
            "- Ctrl+D picks the next match, Alt+click adds a cursor, Ctrl+Space completes.\n"
            "- Ctrl+Shift+[ and ] fold and unfold, Ctrl+Alt+. toggles one, Ctrl+Alt+[ and Ctrl+Alt+] do all.\n"
            "## Run, panel and compare\n- Ctrl+Shift+Enter runs the file in a sandbox.\n"
            "- The arrow beside Run holds the other ways: selected lines (or the statement at the cursor), tests, Debug, input lines, the time limit.\n"
            "- Panel tabs: Output, Problems, Tests, Console (Python or JavaScript) and Debug (F5; see Debugging code).\n"
            "- The status line counts the problems; press the count for the list.\n"
            "- Ctrl+J shows the panel, Ctrl+Shift+M Problems, Ctrl+Shift+Y the Console, Ctrl+Shift+D Debug.\n"
            "- Ctrl+Shift+P or F1 runs a command by name, else offers Search notes. Ctrl+\\ splits; Ctrl+K Ctrl+S lists keys.\n"
            "- Minimap maps the file. Compare with a saved version or another document (palette) shows changes inline."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "code-tabs",
        "keywords": (
            "code tabs",
            "document tabs",
            "open documents",
            "file tabs",
            "open files",
            "open code files",
            "close tab",
            "close file",
            "switch file",
            "several files",
            "more than one file",
        ),
        #: Written from `documents-tabs.js` (audit 1028 D52).
        "body": (
            "Documents you open stay as tabs above the editor once two are open.\n"
            "## Use tabs\n- Any kind gets a tab: writing, plain text, CSV, diagrams and code. Up to eight, kept in this browser only.\n"
            "- Press a tab, or use the left and right arrows on one, to switch; the file you leave is saved first and reopens where you were.\n"
            "- A new empty page gets its tab at once.\n"
            "## Close a tab\n- The x on a tab closes it, shown on the open tab and when you point at one.\n"
            "- Delete on a focused tab and a middle-click close it too.\n"
            "- Closing the open tab shows the one to its right, or to its left when it was last."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "vim-keys",
        "keywords": (
            "vim",
            "vim keys",
            "vim mode",
            "vi keys",
            "modal editing",
            "normal mode",
            "insert mode",
            "visual mode",
            "dd",
        ),
        #: Written from `documents-ide.js` (L-documents-41).
        "body": (
            "Vim keys, in the document's ... menu, gives the editor Vim's modes and keys in code and in documents (not on a touch screen).\n"
            "- It is off until you turn it on, and the choice is kept in this browser.\n"
            "- Esc goes to Normal, i inserts, v selects, dd deletes a line, u undoes, :w saves.\n"
            "- The bar shows the mode while it is on: NORMAL, INSERT or VISUAL."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "code-completions",
        "keywords": (
            "completion",
            "completions",
            "autocomplete",
            "auto complete",
            "intellisense",
            "snippet",
            "snippets",
            "ghost text",
            "standard library",
            "stdlib",
            "signature",
            "p5 completions",
        ),
        #: Split from `code-files` when that entry passed the Guide's reply
        #: cap; written from `docCodeEditing`'s sources (documents-code.js).
        "body": (
            "Completions open as you type in a code document: Enter or Tab takes one, and the grey ghost text is taken with Tab.\n"
            "## Take a completion\n- Snippets expand short words such as for, if, try, class, main or sout, and Tab moves between their blanks.\n"
            "## Languages\n- In Python, a standard library module the file imports offers its names after the dot (math., os.path.), each with its signature, and pointing at one shows it.\n"
            "- In JavaScript, a dot after console, Math, JSON or an object the file declares offers its members.\n"
            "- In a p5.js sketch (a file with setup or draw), p5's own names are offered with their arguments."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "mind-maps",
        "keywords": (
            "mind map",
            "mindmap",
            "mind-map",
            "branch",
            "child topic",
            "brainstorm",
            "drag to reorder",
            "reorder by dragging",
            "branch colours",
            "branch colors",
            "map font",
            "map theme",
            "palette",
            "from the library",
            "point a topic at a note",
            "link a note to a topic",
            "reference node",
            "make a mind map",
            "map from a note",
        ),
        "body": (
            "Make a mind map in the Library, under Boards & maps: press New's arrow, then Mind map.\n"
            "## Start a map\n- It opens as Untitled map N with its central topic ready to type. An unnamed map takes its centre topic's words.\n"
            "- A new map grows both ways from the centre, or to the right on a phone. Map layout changes it.\n"
            "- A note's ⋯ menu, under Atlas, Make a mind map, builds one from that note: its title in the centre, its headings and lists as branches.\n"
            "- In Chat, an answer's Mind map this and the chat menu's Make a mind map of this chat do the same for the answer or the whole conversation.\n"
            "## Build it\n- Tab adds a child and Enter a sibling. Alt+Shift and an arrow, which copies and joins on a board, only says that here.\n"
            "- Drag a topic onto another to move its branch, or onto Drop here to delete at the foot.\n"
            "- Let go between two of its siblings, at the line that shows, and it takes that place.\n"
            "- Right-click a topic for its menu (hold it, on touch, for the ring). Cross-link joins any two topics.\n"
            "- With the connector (C), drag from one to the other, or tap one and then the other.\n"
            "## Look, attach and templates\n- Format, in the top bar, sets branch colours (the named palettes, or More colours for a scheme from one colour of your own), font and spacing (Compact, Normal or Roomy).\n"
            "- It also sets the look every topic follows unless given its own. A topic's pickers can pull it back to default.\n"
            "- A topic's Add, From the library… points a new topic at a note, document, file or bookmark.\n"
            "- Each has a tab with its count, typing narrows the list, and Down and Enter choose.\n"
            "- A map template dropped on a map with no central topic gets one, named after the template or its only topic."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
]
