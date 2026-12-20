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
            "The Writing room (Notes tab) drafts, rewrites and translates: pick what to write (draft a note, "
            "continue or rewrite the draft, bullets to prose, prose to bullets, "
            "a diagram, or translate), add notes as sources if you want it grounded in "
            "them (a note dropped or pasted from the Tray into Your thoughts is added "
            "as one), and press Draft (the pill in the bar names the model; press it to pick another). The draft stays in the box to edit; save it "
            "as a note when it reads right. Which model writes is set on the "
            "same row, or in Settings, Models. With no model Atlas does it by "
            "rule, marked From your words, and offers only what that does well: tidy and "
            "spellcheck, write up your notes by date, plain or formal words, bullets "
            "either way and a diagram. Refine takes shorter, add a summary, as bullets, "
            "as a list, formal or tidy up; Carry on and Translate come back with a model."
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
            "Settings, Account & security: set a password and the notebook "
            "asks for it when it opens (typed twice the first time). The lock button in the top bar locks it "
            "now, and it locks itself after the idle time you choose there. "
            "Sessions lists each open one with an End button. "
            "After a few wrong passwords the lock screen says how long to wait and "
            "Unlock counts it down. "
            "While it is locked, an open dialog or popover is put away, and "
            "it comes back as it was after you unlock, and the lock screen takes focus. "
            "Words you typed and had not saved are sealed with your password when it locks, "
            "emptied from the page, and put back after you unlock; Where you left off, in the "
            "toast that follows and in the Ctrl+K palette, lists each box that holds them and jumps to it. "
            "To make a note private, open its ... menu and press Make private; Make readable undoes it. "
            "Private notes are encrypted with that password and are never sent "
            "to the AI, so a private note's menu has no Tag and file, Improve writing or title acts. Forgot it? "
            "Press Forgot your password? on the lock screen, on this computer: "
            "with a recovery key (made at setup or in Account & security) you "
            "set a new one and keep private notes; without it, a reset keeps "
            "everything else and leaves private notes sealed. PIN for this "
            "computer: Set up a PIN for this computer (your password, then a "
            "PIN of 4 to 12 digits twice) lets the lock screen take the PIN "
            "or your password, on this computer only; phones always need the "
            "password. The computer's own protected store keeps it, never the "
            "notebook or a backup. Five wrong PINs, a password change or "
            "Forget PIN remove it. Unlock with Windows Hello, under the PIN, "
            "lets the lock screen and private spaces take your face, finger "
            "or Windows PIN on this computer only, with Unlock with Windows "
            "Hello on the lock card; a password change, re-encrypting or a "
            "restore turns it off, and your password always works."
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
            "Find anything (Ctrl+P, or the search box on the dashboard) looks "
            "through notes, documents, boards, mind maps, files, links, reminders, "
            "chats and recordings (by title and by what was said) at once, by your words and by meaning; each result wears "
            "its kind, and the chips narrow it to one. Operators: tag:work, "
            "in:work for a space or category, cat:work (or -cat:work), tags:<2 for how many tags, kind:chat, before:tuesday, after:2025-06-30, "
            "has:image, is:pinned, title:budget for titles only, is:deleted to look in the bin "
            '(otherwise left out), a "quoted phrase", and -word or -tag:work (also -kind:, -is:, -title:) to leave something '
            "out. An unknown filter is named under the box. Numbers match as typed. The star saves a search as a row in the Notes sidebar. A small typo that "
            "finds nothing is searched as the nearest word your notes use, "
            'and the line says "showing results for" it. When nothing matches, '
            "it says what was searched and offers one way on: every kind, "
            "Maybe you mean (a title), a spelling, or a feature. To narrow only the "
            "notes list, use Filter notes on the Your notes tab. Every search box "
            "suggests as you type: your recent searches first, then note titles, "
            "tags and categories that start with your words (a Library list's box: "
            "that list's own titles), with the best match in grey (Tab or Right takes it, Down and Up walk the list; Esc or a click outside closes it). "
            'Chat answers "notes mentioning test" or "notes with test in them" from every note the search finds, one line each with a link, '
            'and says the same count the greeting offers. A language named as a property of a note ("japanese note", "notes written in French") '
            "finds notes by their script or everyday words, with no web search. "
            "A recent search has its own x, the list's foot clears them, Settings, "
            "Import & export, Clear and forget clears every box's at once, and Settings, "
            "General, Search turns the suggestions off."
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
            "Link one note to another by typing [[ and picking its title "
            "from the list. Hover or focus a [[link]] to preview its note. The link shows on both notes as a "
            "connection, with a menu to add a reason, open or remove it. Atlas "
            "also suggests links as you write, and a note's menu has Link "
            "to. The Graph draws them; a note's popup there has Link to… and Suggest links. A note's menu also has Copy wiki "
            "link (a [[link]] for another note) and Copy app link (an address "
            "that opens the note). Delete the [[name]] and its link "
            "goes with it; rename a note and a toast offers to rename the "
            "[[links]] other notes have to it. A note's Connections show the "
            'sentence each linking note says it in, and "Mentioned, not '
            'linked" with a Link button (greyed out, with the reason, for a '
            "note whose opening line has a square bracket). Suggestions (Find links to add on the "
            "Dashboard's Loose ends, Suggest links in the Graph's options, or "
            "the command palette) is one sheet of four kinds: Links lists pairs "
            "worth connecting with every reason (similar wording, people or "
            "things both name, a note both link with, a shared rare tag) "
            "and how sure it is (Link all above 70% over the list links every pair at "
            "least that sure, after asking, and the More menu has Suggest reasons "
            "and Explain your existing links); Tensions, notes that may disagree; Names, one "
            "person or thing named two ways, with Merge; and Link types, a link whose own "
            'sentence says "for example" or "continues". Accepting or '
            "dismissing one teaches it which reasons to trust, "
            "and a dismissed one stays gone. A link's ⋮ has "
            "Kind and properties: a kind says what the link is (Supports, Part "
            "of, your own) and reads from the other note by its other name "
            "(Supported by, Has part); Supersedes marks the newer note, the older shows Superseded by. Kinds of link in the command palette "
            "adds, renames and deletes your own. The assistant can link two "
            "notes with these kinds."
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
            "If Atlas does not answer, the message says why and has Try again and "
            "Settings, Models beside it: Models says whether a "
            "model is connected. Start Ollama (or LM Studio, or a llama.cpp "
            "server), pick a model and press Connect. Everything except Chat, "
            "drafting and skills works without one, and Notes, Ask answers from "
            "your notes. Settings, Logs shows the last errors (a finished task's "
            "Logs, in Background tasks, opens them filtered to it), which is what to "
            "send if you report a problem. If something looks out of date or "
            "broken after an update, open Settings, Import & export and press "
            "Clear app cache: it reloads the app with fresh files and touches "
            "nothing in your notebook. Just below it, Clear and forget removes "
            "the recent searches in every search box, the saved previews, the "
            "Guide's conversation and the suggestions you dismissed, each with "
            "an Undo for ten seconds. Under the dismissed suggestions, Review them "
            "one by one lists each with its own Restore, which offers just that one again. Every setting you change, here or from a switch in the dock, is undoable too, from "
            "the toast, Ctrl+Z and Recent changes in the same section (the last twenty)."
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
            "If the app feels slow, turn on Performance mode in Settings, "
            "Appearance: it switches off the glass, the background art and most "
            "animation. If the AI is slow, the model is the cause, not the app: it runs on "
            "this computer, so a smaller model answers faster (Settings, Models, Test my models times yours). "
            "The built-in search engine uses about 300 MB of memory "
            "while the app is open; choosing Ollama's nomic-embed-text for "
            "embeddings in Settings, Search and index keeps Tessellate itself near 100 MB."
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
            "The guided tour walks through the whole app a section at a time, "
            "pointing at the real controls. Start it from Settings, Help and "
            "guide: Start the tour for all of it, or a part's row, its name over "
            "what it covers, to start there and carry on to the "
            "next; Back and Next move through it, and Finish ends it whenever you "
            "like. The search box under Welcome and tours in Settings, Help keeps "
            "only the topics that hold every word you type, with the words marked; Esc "
            "clears it."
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
            "A persona changes how Atlas talks, not what it knows: answers stay "
            "grounded in your notes whichever one is active. Pick one from the "
            "persona and length pill in the chat's composer bar; "
            "edit the built-ins or write your own in Settings, "
            "Personas (New persona in the pane's bar), where {ai_name} in "
            "your text becomes Atlas's name. The dashboard greeting follows the "
            "persona's words and name: with no model running, any persona greets "
            "you in its own voice, a role and a mood read from them (a grumpy sea "
            "captain, a warm grandmother, a sarcastic robot, Gandalf; typos, "
            "slang and words that mean the same count too), a tone "
            "(gentle, strict) when no role is named, and a voice of its own, the "
            "same every time, for a name with nothing to read. Its lines are "
            "put together from the voice's own words, so two personas rarely "
            "say the same thing. Regenerate "
            "greeting in Settings, Personas picks another line. "
            "An answer from no model opens and closes in that voice too, "
            "around the same facts and sources, with a new line each turn; "
            "Ask again picks other lines. In a narrow window the pill shows only the persona's mark. "
            "A persona never touches your text: spelling fixes, rewrites, "
            "document edits, titles and tags stay plain unless you name one "
            "(rewrite this as the pirate). "
            "Each persona also has thinking words, one per line, shown while an "
            "answer runs; change them in the persona's editor."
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
            "The Writing room translates: put the text in the box and press "
            "Translate, or pick a language under Translate into in the menu "
            "beside Draft. The local model keeps every fact, name, number and "
            "the markdown, and leaves code and links alone. It needs a model "
            "connected. With no model, Translate this in the command palette "
            "turns a selected passage from English into Spanish, French, German, "
            "Italian or Portuguese, or back, on this computer once Translate "
            "offline (and the language's package) is installed in Settings, Packages."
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
            "Capture has templates: pick one from No template above the box and "
            "the note starts with its outline. Save your own from Settings, "
            "Templates (New template in the pane's bar), where Draft with Atlas writes a template from its name "
            "and one line (press it again for another version; nothing is saved "
            "until you add it). The picker's Manage templates opens that page. Chat "
            "makes and changes them too, model or none: “make a template called Lab report with sections Aim, "
            "Method and Results”, “add a section called Discussion to the Lab report template”, “show the Lab "
            "report template”, “delete the Lab report template”, each after you confirm, with Undo. A "
            "new document offers its own gallery of templates too: writing ones (a "
            "letter, report, essay, CV and one-page proposal), planning ones, "
            "and code ones that open in the code view (a Python script, a command "
            "line tool, a FastAPI endpoint, JavaScript with tests, an HTML page, a "
            "SQL schema, a README, a notebook of cells and a p5.js sketch). The Today "
            "button in Library, Documents opens today's document, or starts it from the Daily template. In a "
            'document, the "/" menu\'s Templates group inserts the writing and planning ones.'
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
            "Atlas files each note into a category and suggests tags. Type "
            "#word anywhere in a note to tag it as you write, and the tags "
            "field completes from the tags you use (the arrows, then Enter or "
            "Tab, take one). Change "
            "either from the note's own row (press the category or Add tags), or "
            "choose a category yourself in Capture's Filing menu; while you type, "
            "Capture offers File under a category (with the reason on hover) "
            "beside the suggested tags, and pressing it sets the Filing menu. Move a note to "
            "another category from its ... menu (Move to category) or its category chip, "
            "and to another space from the selection bar's ... menu (Move to space). The categories "
            "are the sidebar of Your notes, with Most used and Saved searches as smaller "
            "groups under its title: the arrow beside Categories, Most used "
            "or Saved searches folds that section (it stays folded), and "
            "Show empty reveals categories with no notes. Settings, Skills has Reorganise my "
            "categories and Clean up my tags for a bigger tidy. On a card, "
            "press a category chip for its options, or drag it onto a category "
            "in the sidebar; press a tag chip to show the notes with that tag, "
            "and right-click it (or press the menu key) to rename or remove it. "
            "The calendar chip lists the dates a note mentions, which is not a "
            "reminder. Tidy, in the Notes bar, reviews weak links, stray tags, "
            "uncategorised and duplicate notes and old reminders."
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
            "latest version",
            "release",
            "changelog",
            "auto update",
            "version",
            "port",
            "address",
        ),
        "body": (
            "Settings, About says which version you have and has the Check for updates button, with the build and when it started, the address and port "
            "the app runs at, and whether the data folder is writable, as a grid of facts; Copy details puts them on the clipboard for a bug report. When a check finds one, a bar appears at the top with an "
            "Update button and a close; the Windows app installs it when you "
            "press Update, and nothing installs before that. Closing the bar "
            "hides it for that version, and Show the update bar turns it off. "
            "Choose Stable (releases only) or Main. The first start asks once "
            "whether to check for updates, and nothing is checked until you "
            "answer. A copy started with start.sh or start.bat pulls the "
            "latest code when it starts only if you turn on Pull the latest "
            "code in Settings, About. The Check for updates "
            "button checks once, whatever the switch says. Also tell me about "
            "beta versions (off by default) makes a check offer a beta or "
            "release candidate when it is the highest version."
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
            "Tessellate, formerly MemoryMap AI, is the same app under a new "
            "name. Only the name changed: your notes, settings, password and "
            "the folder they are kept in stay where they were, and an update "
            "keeps all of it. Settings, About shows the name and the version."
        ),
        "badge": {"label": "About", "section": "about"},
    },
    {
        "id": "notifications",
        "keywords": ("notification", "bell", "alert", "unread", "pop up", "popup", "dismiss"),
        "body": (
            "The bell in the top bar collects what happened while you were "
            "busy: reminders coming due, background jobs you started that finished, and "
            "Atlas's suggestions. The number on it is what you have not seen; "
            "the app's own jobs (a backup, housekeeping, reading a picture) stay in "
            "Settings, Background tasks unless one fails. "
            "A pop-up with a button (Undo, Open it, Show it) is kept here with "
            "the same button: an opener still works after a restart, an Undo "
            "only while it can still be undone, then its line says Undo expired. "
            "Each row has two controls at its right edge: the circle "
            "marks it read or unread, the cross removes just that one; the bin at the bottom "
            "clears them all. "
            "A reminder's row also has Done, which completes it here (a repeating "
            "one moves to its next time). "
            "Reminders also pop up on their own while a tab or the "
            "desktop app is open."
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
            "A document can be code: give it the extension (fix.py, index.html). "
            "You get syntax colours (PHP loads on first open), error underlines listed in the Problems "
            "panel, hover notes, colour swatches, indent guides and self-closing "
            "brackets. Completions and snippets open as you type "
            "(the Code completions topic). HTML, CSS, SCSS, Sass, Stylus and Less have Emmet: type ! or ul>li*3 "
            "and press Enter or Tab; the command palette (Ctrl+K) has Emmet "
            "wrap and balance inward or outward. Keys: Shift+Alt+F formats, "
            "Ctrl+/ toggles a line comment, Shift+Alt+A a block comment, Alt+Z "
            "wraps long lines, Ctrl+G goes to a line, "
            "F8 and Shift+F8 step through problems, "
            "Alt+Enter offers quick fixes, F12 goes to a definition, Shift+F12 "
            "lists every use, F2 renames a name, Ctrl+Shift+F finds in every document, Ctrl+Alt+O or Ctrl+Shift+O goes "
            "to a symbol. Alt+Up and Alt+Down move a line, Shift+Alt+Up and Shift+Alt+Down copy it, "
            "Ctrl+Shift+K deletes it, Ctrl+D picks the next match, Alt+click adds a cursor, Ctrl+Space completes. Ctrl+Shift+Enter runs the file in a sandbox, its "
            "output in a panel under the editor; F5 debugs it (the Debugging "
            "code topic: F9 a breakpoint, F10 steps over, F11 while debugging "
            "steps in (Focus mode otherwise), Shift+F11 steps out, Shift+F5 "
            "stops); Stop ends it. "
            "Blocks fold from the "
            "gutter (Ctrl+Shift+[ and Ctrl+Shift+] fold and unfold, Ctrl+Alt+. toggles one, Ctrl+Alt+[ "
            "and Ctrl+Alt+] all of them). "
            "Its tabs: Output, Problems, Tests, Console (Python or JavaScript, "
            "in what the run left) and Debug. Ctrl+J shows it, Ctrl+Shift+M "
            "Problems, Ctrl+Shift+Y the Console, Ctrl+Shift+D Debug; "
            "Ctrl+Shift+P or F1 runs a command by name (words that match none offer Search notes for), Ctrl+\\ splits the "
            "editor, Ctrl+K Ctrl+S lists the keys here, and Outline follows the "
            "caret. Minimap "
            "maps the whole file; Compare with a saved version or another document "
            "(palette) shows changes inline."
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
            "Documents you open, of any kind (writing, plain text, CSV, diagrams, "
            "code), stay as tabs above the editor once two are open "
            "(up to eight, kept in this browser only). Click a tab, or use the "
            "left and right arrows on one, to switch; the file you leave is saved "
            "first and reopens where you were. The x on a tab closes it (it shows "
            "on the open tab and when you point at one), as do Delete on a "
            "focused tab and a middle-click; closing the open tab shows the "
            "one to its right (the one to its left when it was last). A new "
            "empty page gets its tab at once."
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
            "Vim keys, in the document's ... menu, gives the editor Vim's modes and keys in "
            "code and in documents (not on a touch screen). It is off until you turn it on, and the choice is kept in "
            "this browser. Esc goes to Normal, i inserts, v selects, dd deletes a line, u undoes, "
            ":w saves. The bar shows the mode while it is on: NORMAL, INSERT or VISUAL."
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
            "Completions open as you type in a code document: Enter or Tab "
            "takes one, and the grey ghost text is taken with Tab. Snippets "
            "expand short words such as for, if, try, class, main or sout, and "
            "Tab walks their stops. In Python, a standard library module the "
            "file imports offers its names after the dot (math., os.path.), "
            "each with its signature, and pointing at one shows it. In "
            "JavaScript, a dot after console, Math, JSON or an object the file "
            "declares offers its members. In a p5.js "
            "sketch (a file with setup or draw), p5's own names are offered "
            "with their arguments."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "code-indent",
        "keywords": (
            "indent",
            "indentation",
            "spaces or tabs",
            "tabs or spaces",
            "tab width",
            "indent size",
            "detect indentation",
            "change indentation",
        ),
        #: Written from `docIndentUnit` and `docIndentRender` (documents-file-kind.js).
        "body": (
            "A code document's status bar names its indentation: Spaces: 4, Spaces: 2 or Tabs. Press it to choose "
            "2, 4 or 8 spaces or a tab for this document, or Detect from the file (the default), which follows "
            "what the file already uses and shows it in the row. The choice is kept for the document across "
            "reloads and is what Enter, Tab, Shift+Tab, Format and the indent guides use from then on. It does "
            "not rewrite the indentation already in the file."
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
            "Mind maps live in the Library, under Boards & maps; New's arrow, then Mind "
            "map, opens Untitled map N with its central topic ready to type over "
            "(what you type names the map too). A note's ⋮ menu, under Atlas, Make a mind map, "
            "builds one from that note: its title in the centre, its headings and "
            "lists as branches. In Chat, an answer's Mind map this and the chat menu's "
            "Make a mind map of this chat do the same for the answer or the whole "
            "conversation. Tab adds a child, Enter a sibling (the board's copy and join, Alt+Shift and an arrow, only says so here), and dragging a topic "
            "onto another moves its whole branch (onto Drop here to delete, at "
            "the foot, deletes the topic and its branch); let go between two of "
            "its siblings, at the line that shows, and it takes that place. Right-click a topic for the "
            "ring of actions, where Cross-link joins any two topics. View, How this "
            "map looks sets its branch colours (eight palettes, classic first), its "
            "font, its spacing (Compact, Normal or Roomy) and the look every topic follows "
            "unless it was given its own; a "
            "topic's pickers can still pull it back to the app's own default. "
            "A topic's Add, From the library… points a new topic at a note, "
            "document, file or bookmark: a tab for each with its count (the "
            "arrows move between them; it opens on the one you used last), "
            "type to narrow the list, Down and Enter to choose. A map template "
            "(Library, Templates) dropped on a map with no central topic gets "
            "one: a template with several top-level topics goes under a new "
            "central topic named after it, and one with a single top-level "
            "topic makes that topic the centre."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
]
