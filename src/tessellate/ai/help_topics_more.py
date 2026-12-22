"""The Guide's reference, part two: every Settings section, the companion, the faces, the app's layout, each as an answer.

INBOX 430 (the owner): "expand the help content massively, covering every
tab, setting and feature", after the Guide told him the corner companion was
"a feature within the Ask tab". It had nothing to say about the companion at
all, so a model with no reference guessed. The rule stays the one
`help_chat.HELP_TOPICS` states: an entry is the model's only source of facts
about the app, so each one here was written from the running app's own
controls and their own wording (Settings, section by section), not from
memory of what the app used to do.

`MORE_TOPICS` joins `HELP_TOPICS` (help_chat.py); `TOPIC_META` gives every
entry, old and new, the parts the system answer is laid out from
(`help_chat.system_answer`): a title, the path to where it lives, the steps
where there are steps, and the settings row a link opens (`target`, the row's
id, which `openSettingsModal(section, target)` scrolls to and lights).
"""

from __future__ import annotations

from tessellate.ai.help_topics_more_canvas import CANVAS_META, CANVAS_TOPICS
from tessellate.ai.help_topics_more_front import FRONT_TOPICS
from tessellate.ai.help_topics_more_gaps import GAPS_META, GAPS_TOPICS
from tessellate.ai.help_topics_more_mid import MID_TOPICS
from tessellate.ai.help_topics_web import ASSISTANT_BROWSER, EXTRA_META, EXTRA_TOPICS, ASSISTANT_BROWSER_META, MCP_LINKS, MCP_LINKS_META, MCP_OUTSIDE, MCP_OUTSIDE_META, REVIEW_QUEUE, REVIEW_QUEUE_META, MODEL_BLIND, MODEL_BLIND_META, LLAMA_ENGINE, LLAMA_ENGINE_META

MORE_TOPICS: list[dict] = [
    *FRONT_TOPICS,
    {
        "id": "package-models",
        "keywords": (
            "dictation model", "whisper size", "model size", "skip silence", "dictation language",
            "words to expect", "embedding model", "embedding models", "languagetool", "java",
        ),
        "body": (
            "Dictation model size runs from Tiny (fastest) to Medium (most accurate); each size says whether it "
            "is on this computer, a size that is not downloads the first time "
            "you dictate with it (choosing it asks first, and nothing downloads "
            "until then), and Remove this size frees the disk. Skip silence before "
            "transcribing (on) stops Whisper writing words into the quiet around "
            "a clip; Dictation language skips the guess; Words to expect lists "
            "names and terms it should spell your way. Embedding models lists "
            "the built-in models: one comes with the app, the rest are downloaded once and kept; "
            "which one search uses is chosen in Settings, Search and index. "
            "LanguageTool, a second grammar checker (252 MB), needs Java already installed and runs only while you write."
        ),
        "badge": {"label": "Packages", "section": "extras"},
    },
    {
        "id": "answer-offers",
        "keywords": (
            "offer", "offers", "remind you to", "save it as a checklist", "gather them",
            "track in a table", "typing yes", "no thanks", "story over many notes", "counting chart",
        ),
        "body": (
            "An answer from your notes can end with one offer as a link: Remind you to..., Save it as a checklist note, "
            "Start a list of films to watch next, Note the first as your pick, Gather them into one note, Track your "
            "lifts in a table. Press it and it is done, with Undo; in Chat, typing yes does the same for any of them "
            "(the app keeps the note the link would make), and no thanks drops it. "
            "A story over many notes tells the ones it read and says so at the end (That tells five of the twelve; ask for a month or a tag to see the rest). "
            "A counting question in Ask (how many notes per category this month) also gets "
            "a chart from your notes, with its numbers, Save as PNG and Statistics, which opens every count of your notebook. In Find anything, a "
            "question (\"when does my passport expire?\") gets a one-line answer from your "
            "notes above the results, with a button to open the note."
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    },
    {
        "id": "spelling-packs",
        "keywords": (
            "spelling pack", "spelling packs", "french spelling", "german spelling",
            "spanish spelling", "spellcheck in french", "spell check another language",
            "document language", "lang key", "spelling off for this document",
        ),
        "body": (
            "A document is checked as English unless its properties set a "
            "language (a lang key, such as fr); the Dictionary sheet's This "
            "document's language row writes it, and en-GB or en-US picks British or "
            "American spelling for that document alone. For French, German and Spanish, "
            "Settings, Packages offers a spelling pack each (about 340 KB, "
            "kept on this computer); the Suggestions panel of such a document "
            "also has an Install button. Once installed, spelling is checked in "
            "that language and grammar stays English. Add a word to the "
            "dictionary as usual to stop it being flagged. Japanese and Chinese "
            "are not spell checked and have no pack to install: they are not written in "
            "words split by spaces. Their words are counted by the browser's own "
            "segmenter, so a long-sentence check reads them by word."
        ),
        "badge": {"label": "Packages", "section": "extras"},
    },
    {
        "id": "import-export",
        "keywords": (
            "import markdown", "import a folder", "import a pdf", "import word",
            "import as a document", "slide deck", "merge duplicates", "tidy up duplicates", "full backup", "mmenc", "seal a backup",
            "export csv", "export json", "exports folder", "zip", "import a zip", "import my export",
        ),
        "body": (
            "Settings, Import & export. Export notes only as JSON, CSV or Markdown. Export full backup saves the "
            "database, media and attached files as one file, sealed with a password if you type one (a .mmenc, else a .zip). "
            "Restore from a file, under Backups, reads either back and "
            "replaces the notebook after a safety snapshot. "
            "Open exports folder and Save exports to set where files land. Tidy up "
            "duplicates finds notes that say much the same thing, no AI "
            "needed; merging keeps every tag, bins the rest. Import "
            "markdown files, a .zip of them or a folder under Import notes, or a PDF, Word file or "
            "slide deck, one note per chapter or slide (once installed). The .zip Export writes reads back; "
            "Obsidian frontmatter is understood, and a preview lists the notes first, to untick any; Stop keeps what is in. "
            "The same group brings notes in from another app. "
            "To keep a file whole as a document you can edit instead, open "
            "Library, Documents, the more menu, Import a file as a document. "
            "Backups: Back up now, and how many to keep; one is also taken "
            "each day the app starts. Restore first says how many notes and "
            "documents the backup holds against now, and snapshots first, so even a "
            "restore can be undone. A line above the list gives the schedule, when "
            "it last ran and whether that worked, and when the next is due (the "
            "Dashboard's Backups card, added from Customise, Widgets, shows the last backup and the next due, with a Backup settings button); in the "
            "desktop app, Also copy each backup to sends a second copy to a folder "
            "you choose, such as an external drive (the desktop app asks once on first run). Each backup row says when in words, marks "
            "the newest Latest, and says what made it (the daily backup, Back "
            "up now, before an update or a restore), its size and whether it "
            "was checked. Clear app cache, under Clear and forget, "
            "reloads the app with fresh files and never touches your notes."
        ),
        "badge": {"label": "Import & export", "section": "data"},
    },
    {
        "id": "settings-reset",
        "keywords": (
            "reset a setting", "reset to default", "default setting", "changed setting",
            "reset section", "export settings", "import settings", "settings file",
            "copy my settings", "move my settings", "this browser", "which settings sync",
        ),
        "body": (
            "A setting changed from its default shows a bar at its left edge and "
            "a reset button at the end of its row, which puts that one setting "
            "back; Reset N changes, in the section's title bar, puts back every "
            "changed setting in that section. Performance mode, Text size, "
            "Density, Zoom and the companion's size, marked On this device, are "
            "kept only on the device you set them on (a phone and a computer "
            "each have their own zoom); the rest, your colours and fonts "
            "included, are kept in your notebook and follow you to every browser you sign in from. Settings, "
            "Import & export, Export your data. On its Your settings row, Export settings saves every setting "
            "as one .json file (no notes in it); Import settings reads one back, "
            "applies each setting it can, adds its skills, personas and templates "
            "to yours by name, says which it skipped and why, and offers Undo."
        ),
        "badge": {"label": "Import & export", "section": "data"},
    },
    {
        "id": "logs",
        "keywords": (
            "logs", "log", "support bundle", "report a bug", "bug report", "error report",
            "send a report", "email support", "send you my logs", "diagnostics", "copy diagnostics",
            "something is slow", "app is laggy", "lag report",
            "split screen", "window will not snap", "snap the window",
        ),
        "body": (
            "Settings, Logs shows what happened, for when something did not "
            "work: filter by source and level, follow new lines, copy or clear "
            "them. A filter only hides records, never deletes them: Show them clears "
            "the filters, scrolling up draws older ones and the circular arrow "
            "reads the log again now. The ? beside the three dots in its bar says what each control "
            "does. The support bundle collects the logs and the app's state; "
            "Email it opens a message to support with the bundle to attach. "
            "To send the logs for something slow or broken, open the three dots in "
            "the Logs bar and press Copy diagnostics (or Save diagnostics as file), "
            "or run Copy diagnostics from the palette: one plain-text report of lag "
            "with its cause, errors, slow routes and how big the notebook is, with "
            "no note text, that you paste into a message. If the Windows "
            "window will not snap, filter Logs by app window and snap again."
        ),
        "badge": {"label": "Logs", "section": "logs"},
    },
    {
        "id": "find-anything",
        "keywords": (
            "find anything", "ctrl p", "finder", "find a note fast", "find a file",
            "jump to a note", "saved searches", "find a chat",
        ),
        "body": (
            "Find anything ({keys:findAnything|its row in the command palette}, or the magnifying glass in the status bar) searches everything you keep, and actions, in one box as you type: "
            "notes, boards, mind maps, diagrams, documents, code, files, pictures by their caption or text, recordings by what was said, links, reminders, goals and chats. "
            "It also finds meetings, flashcard and quiz sets, spaces, saved searches and templates. "
            "The Notes sidebar has its own \"Search everything\" field, and Enter there opens this box with your words. Enter opens "
            "the top result (a chat opens at the turn that holds your words), the arrows move, Esc closes, and the star keeps the "
            "search as a row under Saved searches in the Notes sidebar. Sort has Best "
            "match, Group by category, Newest first and Oldest first. Its '?' lists "
            "the operators. The kind row stays on one line: kinds your words found come first with counts, More holds the rest. "
            "It lists the command "
            "palette's actions too, so \"dark\" finds Toggle light/dark, after the "
            "notes and files; a place named in full (graph, reminders) comes first, "
            "under Go to. The command palette ({keys:palette}) is for commands and places, and sends what you type "
            "here: its last row, Search everything for, opens this box with "
            "the words already searched. Typing a note, a meeting or a search in plain words (note: buy clay, new meeting with Sam) adds a matching Do it row. As you type it suggests your recent searches, "
            "then note titles, tags and categories, with the best match in grey: Tab or "
            "Right takes it, and Settings, General, Search turns it off. Chat and Ask find the same things from a "
            "sentence (find the Signup flow diagram, find my saved graph view Weekly, how many images do I have), each with an Open button (a picture or file shows as a card), list the notes holding a "
            "table, checklist, picture, code or link, and say "
            "when a note, board or document was edited (how many times did I edit it)."
        ),
        "badge": {"label": "Keyboard shortcuts", "section": "shortcuts"},
    },
    {
        "id": "background-art",
        "keywords": (
            "animated background", "background animation", "moving background",
            "wallpaper", "background style", "constellation", "watch it grow", "fireflies",
            "rain background", "lightest background", "background cost",
            "wander", "drift", "pen strokes", "paused background",
        ),
        "body": (
            "Settings, Appearance, Animated background: Style is a card per "
            "art, lightest first, each with a preview and its cost, Light, "
            "Medium or Heavy, from what one frame takes; picking a card turns "
            "the background on. Wander draws pen strokes that walk and fade; "
            "Drift is slow colour noise. A background that has been paused for "
            "20 seconds (hidden window, idle, covered) becomes a picture of itself "
            "and carries on when you come back. Movement sets how much it moves and Intensity "
            "how strong it is. Page background in Theme & colour sets the "
            "colour under it. Performance mode and Battery-efficient mode both "
            "stop it, and so does Motion off. The dashboard's constellation "
            "is separate: a star is a note, sized by its length, a line is a link between two notes, "
            "and this week's notes shine. Point at a star for its name, press it to open the note, press a "
            "category to look closer. Larger view, under it, names the stars near the pointer, has a list of "
            "categories, a slider for the sky on any day since the first star and Watch it grow; Save PNG "
            "is large enough to print. It appears once three notes are written and one is filed in a category."
        ),
        "badge": {"label": "Animated background", "section": "appearance", "target": "bg-style-row"},
    },
    {
        "id": "themes",
        "keywords": (
            "save a theme", "my own theme", "custom css", "text size",
            "corner rounding", "zoom level", "colour scheme", "color scheme",
            "build a scheme", "border style", "shadow", "interface animations",
        ),
        "body": (
            "Settings, Appearance. Themes: each theme is a tile of four overlapping dots (the page, its card, the accent and the ink) over its name; press the eye in a theme's corner to see it on the whole app, then Apply or Cancel, "
            "press Random theme for a whole theme at random, save and switch your own, or Export look and Import look to move one between devices as a JSON file (an import skips what it cannot read and says which, with Undo). Theme & "
            "colour: Palette (Mix palette, accent and density picks those three at random, with Undo), Mode (light, dark or system), Accent colour or a "
            "custom one (a colour a button's words cannot be read on is "
            "offered at the nearest shade that can), Accent per tab, Page background, and Build a scheme from one colour. "
            "Typography & layout: Text size, Font (System, Serif, Mono, Arial, "
            "or Readable, the Atkinson Hyperlegible face), Note text (Serif, Readable or Mono) and "
            "Code (Courier New), Density, Line spacing and Line width (for what you read), Corner rounding, "
            "Zoom, Border style and Shadow intensity (Text size, Density and Zoom "
            "are marked On this device: a phone and a computer each keep their "
            "own, while colours and fonts follow you). Effects & accessibility: "
            "Performance mode, the glass's sheen, blur (higher is more frosted) and opacity (higher is more solid), Progress "
            "indicators, Motion (Follow the system, Always on or Off: it stills "
            "Atlas, the background art, the graph and the whiteboard when your "
            "browser asks for reduced motion, and Always on keeps them moving "
            "anyway) and Interface animations (on by default: "
            "a button's press, menus and dialogs opening, a chevron turning, a "
            "tab's sliding marker, even with Motion off bar a menu's spring and "
            "its rows arriving in turn; off makes them instant) with Reveal "
            "replies under it (a reply no model wrote rises into place). Advanced has "
            "Custom CSS. {keys:toggleTheme} switches light and dark from anywhere."
        ),
        "badge": {"label": "Appearance", "section": "appearance"},
    },
    {
        "id": "tabs-overview",
        "keywords": (
            "tabs", "what tabs", "overview", "getting started", "where do i start",
            "what is tessellate", "what is memorymap", "what does this app do", "tour of the app",
            "parts of the app",
        ),
        "body": (
            "Tessellate is a notebook on your own computer, where a local AI files your notes "
            "and answers questions about them. It has seven tabs along the top. Dashboard: your day at a "
            "glance and quick actions. Notes: capture and your notes list. "
            "Chat: ask and let the agent act on your notes. Graph: how notes "
            "connect. Library: documents, whiteboards, mind maps, files and "
            "everything else in one place. Timeline: everything by date. "
            "Reminders: what is due. Settings (the gear, or {keys:settings}) holds the "
            "rest, and Atlas the guide (this chat) answers how-to questions "
            "from any tab. Press t then a letter to jump between tabs, also from an empty Chat or Ask box (o opens the OCR workspace, y the tray, w a new note, f Find anything, k the calculator), and "
            "Settings, Help starts the guided tour."
        ),
        "badge": {"label": "Help", "section": "help"},
    },
    {
        "id": "phone-nav",
        "keywords": (
            "phone", "on my phone", "mobile", "bottom bar", "tab bar", "bottom tabs",
            "more button", "where is the graph on my phone", "where is the timeline",
            "phone menu", "app menu",
        ),
        "body": (
            "On a phone the tabs are a bar along the bottom: Dashboard (captioned Home "
            "under 480 pixels wide), Notes, Chat, Library and More, last. More opens a sheet: Graph, Timeline "
            "and Reminders first, then Ask the agent, Commands, Guide, Agent "
            "activity while the agent runs, and Settings. More is lit while one "
            "of its pages is showing, and carries the count of reminders due. "
            "Press the tab you are on again to go back to the top of its page. "
            "The bar shrinks to icons while you scroll down and gets its words "
            "back on the way up. The app menu (the three dots at the top right) "
            "holds Forward, Recent places, Redo, Find, light or dark, the "
            "Settings window, Lock, and Quit; Back and Undo sit in the top bar."
        ),
        "badge": {"label": "Help", "section": "help"},
    },
    {
        "id": "settings-overview",
        "keywords": (
            "settings", "where are the settings", "open settings", "find a setting",
            "search settings", "preferences", "cant remember what its called",
            "find by meaning",
        ),
        "body": (
            "Settings opens from the gear in the top bar or {keys:settings}. In Chat, Ask or the popup you can also say turn off spell check, turn on grammar check, turn off the night run, make the text bigger, set text size to large, hide the companion, be more brief, or change my persona to Coach (a near spelling finds the persona; a role such as the pirate persona is made and switched to); a card names the setting, and Undo puts it back. Its sections "
            "are grouped: AI (Models, Search and index, Personas, Skills, Tools "
            "it can use, What it knows about you, Web search), "
            "Notebook (Profile, General, Templates, Import & export), Look and "
            "feel (Appearance, Keyboard shortcuts), Privacy and security "
            "(Account & security, Privacy), System (Packages, Background tasks, "
            "Logs) and Help and About. The search box at the top of the list "
            "finds a setting by any word in it or by what it does, with words "
            "that mean the same (\"night\" or \"darker\" finds the theme, "
            "\"battery\" the battery-efficient mode, \"back up\" Backups, "
            "\"the little guy in the corner\" the companion, and a slip such as \"chnage pasword\" the password), and "
            "lists the matching settings under it, each opening where it sits; with "
            "an embedding model on (Settings, Search and index), up to three more found by "
            "meaning follow under Close in meaning. On a phone the "
            "list is one picker beside the search box. "
            "A section with three or more groups folds each one: press a heading, or its ? "
            "at the right end, to open it. Those sections have a row of jump buttons "
            "under the title that stays in view (icons on a phone; hold one for its name). "
            "Expand all sits at the top (Collapse all once every group is open)."
        ),
        "badge": {"label": "General", "section": "general"},
    },
    {
        "id": "lock",
        "keywords": (
            "auto-lock", "auto lock", "lock timeout", "lock setting", "change my password", "reset password",
            "other devices", "on my phone", "another computer", "sessions",
            "lock everywhere", "re-encrypt", "new key", "rotate key",
            "recovery key", "accounts", "signing in", "single-user",
        ),
        "body": (
            "Settings, Account & security. Signing in and locking: ask for a password when "
            "the app opens (private notes and other devices always ask). Other "
            "devices: let a phone or computer on your network open the app, "
            "always with your password, over https at the address shown there, and only on "
            "networks you trusted (the wifi icon in the status bar, {keys:lanPanel}). "
            "Ask before a new device signs in holds one until you Allow; "
            "Allowed devices have Remove. Loosening needs your password. The first "
            "visit warns that the certificate is not trusted: compare its "
            "SHA-256 fingerprint with the one under the switch before you "
            "continue. Trust this certificate on your phone installs it once (its ? has the steps); Regenerate certificate makes a new one. Also allow plain http is off: on, anyone on the Wi-Fi can read your password and sign-in cookies. Re-encrypt private notes (Settings, Account & security) makes "
            "a new encryption key and moves every private note onto it, so an old "
            "backup stops opening them; every other session is signed out. Sessions: Auto-lock when idle, from 5 minutes "
            "to 12 hours, and Lock everywhere now; the lock in the top bar "
            "locks at once. Recovery key: Make a recovery key (or Replace it) "
            "asks your password and shows a key once, to copy or download and "
            "keep away from this computer; the old one stops working. Forgot "
            "your password? on the lock screen, on this computer only, has two "
            "paths: the recovery key and a new password keeps private notes "
            "and hands you a new key; I don't have it asks for a six-digit code Tessellate prints in its terminal or log (ten minutes, one use) and then resets the password like "
            "python -m tessellate --reset-password, which keeps ordinary notes, "
            "documents, boards and settings, leaves private notes sealed for good, and turns other devices off."
        ),
        "badge": {"label": "Account & security", "section": "account"},
    },
    {
        "id": "model-bench",
        "keywords": (
            "model bench", "test my models", "which model is best", "compare models",
            "best model for my notes", "benchmark", "try my models", "model chosen at start",
        ),
        "body": (
            "Settings, Models, Test my models runs your installed models on your "
            "own notes and recommends one. Tick the models to compare and press "
            "Run the test: each model files a sample of the notes you filed "
            "yourself, answers a question about each one from three notes shown "
            "to it, and calls a search tool five times. Every row shows Filing, "
            "Answers and Tools as a percentage, how long an answer took and how "
            "many tokens it used, with the first few things it got wrong, so you "
            "can check the recommendation. Use this one makes that model answer "
            "in chat. Stop, here or in Activity, ends a run at once: the model it "
            "cut off shows as stopped, and a stopped run makes no "
            "recommendation. It needs at least six filed notes, runs entirely on "
            "this computer, and can be switched off in Settings, What it "
            "knows about you, Stop learning, Model bench. Once a test has finished, the "
            "bench in Settings, Models suggests that model with its scores, if it is installed and is "
            "not already the chat model: Use this one switches, Not now leaves it. When the stored chat model is "
            "not installed, the first launch picks the largest one that is, and "
            "says so once: which chat, background and picture models it chose "
            "and why, with Change, which opens Settings, Models."
        ),
        "badge": {"label": "Test my models", "section": "models", "target": "bench-box"},
    },
    {
        "id": "margin-reader",
        "keywords": (
            "margin reader", "margin", "notes beside my writing", "related notes while writing",
            "did I write this before", "contradiction while writing", "second reader",
        ),
        "body": (
            "The margin reader reads with you while you write a document. Turn "
            "it on from the document's menu, While you write, Margin reader. A "
            "column to the right of the editor then shows at most three cards "
            "about the paragraph the caret is in, a moment after you stop "
            "typing: Repeats (you already wrote this in another note), Differs "
            "(the same thing with a different number or a not, or what the "
            "model judges a disagreement), Answers (it answers an open question "
            "from your notes), Date (a time in the paragraph, with Make a "
            "reminder) and Related. Each card has Open and Not this; nothing is "
            "ever written into your text. In a note's edit form the margin "
            "button beside the word count is the same switch, and the cards "
            "sit under the text. It is off until you turn it on, "
            "remembered on this device, and can be switched off everywhere in "
            "Settings, What it knows about you, Stop learning, Margin reader."
        ),
        "badge": {"label": "Stop learning", "section": "memory", "target": "learned-switches-group"},
    },
    {
        "id": "web-clipper-bookmark",
        "keywords": (
            "bookmarklet", "clip to tessellate", "clip to memorymap", "clip a page from my browser", "browser extension",
            "save this page", "clipper bookmark", "keep a web page", "clip a web page",
            "from my browser", "clip from the browser",
        ),
        "body": (
            "Settings, Import & export, Web clipper has a bookmark called Clip to "
            "Tessellate, in three numbered steps (typing clipper in the command palette, "
            "or the Web panel's menu, Clip a page from your browser, opens it; Try it on a sample "
            "shows the clip window without making the bookmark first; it saves nothing). Drag it to your browser's bookmarks bar (Ctrl+Shift+B, "
            "Cmd+Shift+B on a Mac, shows a hidden bar; or press Copy the "
            "bookmark and make a bookmark with it as the address). On any page, "
            "click it: a small Tessellate window opens beside the page with its "
            "title and address, and Save as a note keeps the page's main text, or "
            "only the text you had selected. Your own browser sends the page, so "
            "nothing is fetched from the web: it works with web search off and on "
            "pages you signed in to see. No browser extension is needed. A clipped "
            "note opens with properties (source, site, author, published and the day "
            "you clipped it, whichever the page names), so you can find and sort "
            "clips by them. Every note that came from outside wears a small chip saying where: "
            "Clipped from a site, Imported from a file or app, Extracted from a document, or "
            "Transcribed from audio; a note you typed has none. Atlas treats its text as someone else's words "
            "and never follows instructions in it. Clipping the same page again with a passage "
            "selected adds it to the page's note as a dated highlight, with an Undo Paste a highlight (the command palette) does the same by hand: paste the passage, add the address and title, and it is saved as a quote note with its source."
        ),
        "badge": {"label": "Web clipper", "section": "data", "target": "web-clip-box"},
    },
    ASSISTANT_BROWSER,
    {
        "id": "import-apps",
        "keywords": (
            "import from notion", "import from readwise", "import from kindle", "my clippings", "readwise", "kindle highlights", "notion", "evernote", "enex", "apple notes", "obsidian vault", "import from another app", "move my notes from", "switch from notion", "switch from evernote",
            "import report", "what was skipped", "memorymap folder", "stop the import", "from another app",
        ),
        "body": (
            "Settings, Import & export, Import from another app (under Import notes): "
            "From Notion (the zip from Notion's Export, Markdown & CSV), From Obsidian (the vault folder), From Evernote (the .enex files), "
            "From Apple Notes (the folder an exporter app wrote, one HTML, Markdown or text file per note), "
            "From Readwise (its CSV) and From Kindle (My Clippings.txt), one note per highlight; a re-import adds only new ones and keeps edits, and "
            "From a Tessellate folder (the zip Export notebook folder writes: notes, documents, boards, chats and reminders, every field back as it was). "
            "Choosing opens a preview: every note it found with its first words and a tick (a note already here starts unticked), "
            "Select all or none, then Import N. Closing it imports nothing. After the import, the toast's Undo moves exactly those notes to the recycle bin. "
            "Folders and notebooks become categories (not ones named Notes or Inbox, whose notes are filed by their words), "
            "tags and dates come along where the app wrote them, and links between Notion pages become wiki links. "
            "Each note remembers where it came from (a chip on its card), "
            "so importing the same export again adds nothing twice; the toast counts imported, skipped and failed. "
            "Imported text is treated as someone else's words: Atlas never follows instructions in it. "
            "A note's day comes from the export where it says one with its year (a daily note named 2024-03-14, a date: or Created: line), "
            "and \"tomorrow\" in it means the day after it was written. The import's summary names the people and places it read. "
            "Every import keeps a report of what it read, wrote, skipped and found already here, each skipped file named with why: "
            "See the report when it ends, or Report in the Activity panel. "
            "A long import shows in the Activity panel with Stop; the notes made before Stop stay."
        ),
        "badge": {"label": "Import from another app", "section": "data", "target": "import-app-box"},
    },
    {
        "id": "simple-mode",
        "keywords": (
            "simple mode", "fewer tabs", "hide tabs", "hide the tabs", "tabs i do not need", "too many tabs", "simpler", "beginner",
            "where did the graph go", "where did the timeline go", "where are reminders",
        ),
        "body": (
            "Settings, General, Simple mode: Show only Dashboard, Notes, Chat and "
            "Library. It hides the Graph, Timeline and Reminders tabs, the "
            "Library's Boards & maps and the advanced response "
            "settings until you want them. Nothing is turned off: every hidden "
            "place still opens from the command palette ({keys:palette}), and reminders "
            "still ring. It is remembered on this device; turn it off in the same place to bring the tabs back."
        ),
        "badge": {"label": "Simple mode", "section": "general", "target": "simple-mode-box"},
    },
    {
        "id": "usage-ledger",
        "keywords": (
            "what you use", "what i use", "usage", "most used", "never use", "unused features",
            "is it tracking me", "telemetry", "analytics",
        ),
        "body": (
            "Settings, General, What you use counts each tab you open and each "
            "command you run from the palette, on this computer only, in a small "
            "file in your data folder: names and dates, never what you typed, "
            "and never sent anywhere (there is no telemetry). Your most used tabs "
            "and commands are cards that open them, those not used in 90 days are "
            "chips with Show all, and the command palette lists the commands you "
            "use most first. Once a week, after the ledger is 90 days old, the "
            "dashboard's day lines add one unused feature with Try it and not now. "
            "Clear the counts forgets every one."
        ),
        "badge": {"label": "What you use", "section": "general", "target": "usage-box"},
    },
    #: Brief 89: the Statistics page and the palette's small tools, each
    #: written from the controls' own words (statistics.js, utility-tools.js).
    {
        "id": "statistics",
        "keywords": (
            "statistics", "stats", "notes per month", "word count of my notebook", "notebook statistics",
            "this week", "weekly review", "week in review", "growth per month", "usage statistics",
        ),
        "body": (
            "Statistics counts your notebook with no model: notes, words, tags, "
            "categories, documents, links and notes with no link, a chart of notes "
            "made per month over the last year, reminders made, done, open and late, "
            "and what you use on this computer (features used, uses counted, and "
            "the ones not used lately). The charts answer you: hover or focus a point "
            "or bar for its period and exact value, move between them with the arrow "
            "keys, and click or press Enter to open it (a month opens the Timeline "
            "there, a feature bar opens that feature). The counts open what they count, "
            "the Range menu sets how far back the growth chart goes (3 months, a "
            "year, or since the first note), and each week row has a small line of "
            "this week's days against last week's. The Ask about your statistics box at "
            "the top answers from the same counts with no model: try Summarise my "
            "month, What do I use most? or Am I writing more than last month?, or ask "
            "how many notes you wrote in July or on Tuesday, what you did last week (the same answers as the Ask tab), or when you wrote your first or newest note. Clear (shown once there is an answer) empties the box. This week compares notes made, words "
            "written and reminders done since Monday with the whole of last week, and "
            "offers one feature you have not used lately, a different one each week. "
            "Open it from the Statistics button under the Dashboard's Activity "
            "heatmap (or a click on the heatmap), the This week card's All "
            "statistics, or Statistics in the command palette ({keys:palette}). Ask "
            "\"notebook stats\" or type /stats in Chat, Ask or the popup agent and "
            "the answer carries the figures as cards with small charts, and Open "
            "Statistics in their head; asking for more statistics does the same, and a chart of your notes in Chat has a Statistics button too. "
            "Private and binned notes are not counted."
        ),
        "badge": {"label": "Dashboard", "tab": "dashboard"},
    },
    {
        "id": "calculator",
        "keywords": (
            "calculator", "open the calculator", "get to the calculator", "do a sum", "keypad", "unit converter",
            "convert units", "currency converter", "work out a sum",
            "calculator and equations", "equation tab", "insert as equation",
        ),
        "body": (
            "Calculator and equations is one dialog with three tabs: Sum, "
            "Units and Equation. Open it from the command palette "
            "({keys:palette}, Calculator and equations, or Convert units for the "
            "Units tab; both are also in the / menu), by typing /calc with "
            "nothing after it, with Open the calculator under an answer that "
            "worked something out, or with Alt+= in a note, a document, a "
            "board's text, Chat or Ask, which opens it on the Equation tab over "
            "that box. Sum takes a sum typed or keyed (12 * (3 + 4), 15% of "
            "80, 5 km to miles), shows a preview as you type and says how it "
            "read it; Enter or = keeps it in History (= also leaves the figure in the box). ( ) opens or "
            "closes a bracket; Backspace deletes a character. A negative length, weight, area or volume "
            "gets a note. Scientific adds trig, logs, powers, roots, a "
            "factorial, pi and e, Degrees or Radians and a memory (MC, MR, M+, M-), worked out with no model. "
            "Each answer has Copy, and each tab has a History under "
            "its fields (the last twenty, on this device): press a row to "
            "put it back, or Copy, Edit (the next keep replaces it) or Remove "
            "it; Clear empties the list and Undo brings it back. "
            "Every tab ends in one row: where Insert writes, then Copy, Insert "
            "as equation (Sum and Units) and Insert. Opened from a text box, "
            "Insert writes there; with none, the line says so "
            "and Copy is the way out. The keypad is one Tab stop the "
            "arrow keys move around. Units picks a kind (length, "
            "weight, currency and more), an amount and two units, with a swap "
            "button; currency names its source, set in Settings, Search and index. "
            "Time zone takes a time and two places (09:00, London, Tokyo), offline. "
            "The Equation tab is the equation editor (see Equation editor); an "
            "equation of numbers shows its value under it. The arrow keys, Home and End move "
            "between the tabs. The Dashboard's Calculator widget draws "
            "Sum alone on the page, with Copy but no Insert; Convert is Units alone."
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    },
    {
        "id": "currency-rates",
        "keywords": (
            "currency rates", "exchange rates", "edit the rates", "rates table",
            "currency table", "update the currency", "exchange rate", "update rates", "european central bank",
        ),
        "body": (
            "Currency conversions ('50 usd in eur', Units, /calc) read one table and "
            "say whose rate it is and its date: built-in (approximate, typed in by hand), the "
            "European Central Bank's, or yours. Update rates gets the bank's daily rates: press it in Settings, Search and index, "
            "Currency rates. The command palette has it too, or ask Chat to update the exchange rates. Nothing is fetched until you press it, and never under the Offline lock. To set your own, change a line there "
            "(EUR 0.92 is how many make one US dollar), give the date and press Save rates. Yours are kept when "
            "you update; Use the bank's swaps them. Back to built-in rates resets, and each has Undo."
        ),
        "badge": {"label": "Search and index", "section": "searchindex", "target": "currency-rates-group"},
    },
    {
        #: INBOX 1481: a chat that is not kept (chat-private.js, `ChatRequest.private`).
        "id": "chat-private",
        "keywords": (
            "private chat", "incognito", "temporary chat", "not saved", "off the record",
            "chat without history", "no memory", "private session", "discard a chat",
        ),
        "body": (
            "A private chat is a chat that is not kept. Start one from the gear "
            "under the message box (Private chat), from the chat's ⋯ menu "
            "(Private chat), or from the command palette ({keys:palette}, Private chat). "
            "A Private mark in its head says it is on and dashed edges mark the box. "
            "Empty, it says Off the record, what is kept, and End private chat. While it "
            "is on, the chat is not saved in the chat list and does not come "
            "back after a reload, the question is not offered again under Ask "
            "again, the notes it read are not counted as used, and the AI "
            "neither reads what it was taught (Settings, What it knows about you, and "
            "what you said of insights and sentences) nor can save anything "
            "new about you. It still answers from your notes, and Agent mode "
            "still works on them. New chat, opening another chat, Delete this "
            "chat or closing the page asks once to discard a private chat that "
            "has messages; the switch or New chat ends an empty one. Save this chat as "
            "a document, in the chat's ⋯ menu, keeps a copy if you want one."
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    },
    {
        #: INBOX 1727: membership is the privacy (private-spaces.js, routes_private_spaces.py).
        "id": "private-spaces",
        "keywords": (
            "private space", "vault space", "lock a space", "locked space", "unlock private spaces",
            "make a space private", "seal a space", "secret space", 
        ),
        "body": (
            "A private space seals everything in it with your vault password, "
            "as a private note is: its notes, documents and boards, and on disk "
            "the bytes of its recordings, library pictures and note files. Turn on "
            "Private in New space, or in Edit space ({keys:palette}, Rename space, or the pencil beside a space "
            "in the picker); turning it on asks once with the count of what "
            "gets sealed. A locked private space shows its name with a lock and "
            "nothing else: its notes, documents and boards are out of search, "
            "the graph, the timeline, the dashboard, exports and Atlas, and a "
            "reminder from it says A private reminder, as does a private note's. An export that would "
            "write private words asks first and can leave them out. Opening it asks for your "
            "vault password, or your PIN or Windows Hello on this computer; one password opens "
            "every private space. They lock again after the idle minutes in "
            "Settings, Account & security (Lock private spaces when idle, ten "
            "by default) and always when the window closes. Inside one, a "
            "note's Make private is locked on: Move it out of this space to "
            "share it. Moving notes out asks Keep it private (the default) or "
            "Make it ordinary, and a note that was private before it came in "
            "stays private. Turning it off asks the same. Atlas reads a "
            "private space's notes only in a chat opened inside it while it "
            "is unlocked, and that chat is sealed with them, "
            "as are its reminders. A link from an ordinary note to one inside shows as A "
            "private note while locked. A picture shared with one "
            "shows Locked picture, unlock to see it. A locked private space cannot "
            "be deleted or brought back with Undo. An export leaves it out "
            "unless unlocked and you ask, and backups keep it encrypted. "
            "Recordings and files are read while open; pictures on Read again."
        ),
        "badge": {"label": "Account & security", "section": "account"},
    },
    {
        "id": "timer",
        "keywords": (
            "timer", "clock panel", "countdown", "stopwatch", "pomodoro", "set a timer", "start a timer",
            "stop the timer", "time how long", "clock", "alarm", "set an alarm", "laps", "pause a timer",
            "lock screen timers", "show reminders on the lock screen",
        ),
        "body": (
            "The Clock is one window for timers, a stopwatch and alarms. Open it from the command palette ({keys:palette}): Start a timer, "
            "Start a stopwatch or Set an alarm; or ask Chat to \"set a timer for 25 minutes\", or press the timer chip in the "
            "status bar, which never stops the clock. The palette also takes a length, such as timer 10 minutes or 90s timer. "
            "Timer: press 5 to 45 minutes, or type a length (10, 90s, 1h30m, 1:30) and a name, then Start. Each card has Pause or "
            "Resume, +1 min, Reset and a cross that stops it; several run at once and survive a reload. A finished one notifies and "
            "chimes (Sound at the end turns that off) and offers Restart, +1 min and Dismiss. Stopwatch: Start, Lap (split and "
            "total, fastest and slowest named), Pause and Reset. Space starts and pauses, L laps, R resets. Alarm: a time, a label "
            "and repeat days (none rings once), then Set alarm. Each row has an on/off switch, when it next rings, Edit, Delete, "
            "and while ringing Snooze 10 min and Dismiss. An alarm is an ordinary reminder, and its changes undo. The Dashboard's "
            "Clock widget (Customise, Widgets) draws the same tabs; the Stopwatch and Alarm widgets are one tab each, and with alarms listed there, New alarm opens the form. The "
            "Dashboard's Focus timer is a separate ring: 5, 15, 25, 50 or 60 minutes, or any length from 1 to 180 (minus and plus "
            "step one minute below 10 and five above), a chime, Breaks, and today's focused minutes. While the app is locked "
            "nothing is announced; a timer that ran out speaks after you unlock. Settings, Account & security, Show timers and "
            "reminders on the lock screen (off by default) lists timers and the next few reminders by title and time, except "
            "private notes', never a note's text."
        ),
        "badge": {"label": "Dashboard", "tab": "dashboard"},
    },
    {
        #: WORLD_CLASS_PLAN 25c: the dashboard's first steps (first-run.js).
        "id": "first-steps",
        "keywords": (
            "first steps", "start in three steps", "sample notebook", "sample notes", "example notes",
            "remove the sample notes", "demo notes", "try it out", "hide these steps", "get started", "setup popup", "closed the welcome", "checklist",
            "hide get started", "mark all as done", "show get started", "hide first steps", "show first steps", "three steps to a working notebook", "fold the first steps",
        ),
        "body": (
            "A new notebook opens on one welcome card: what Tessellate is, your name (optional), Where are my notes kept?, and on a fresh setup Make a recovery key; "
            "Get started closes it and a note offers the tour, which is never started for you. Settings holds regional choices such as week start and date order. "
            "A new notebook's Dashboard shows First steps once the welcome closes, a card titled Three steps to a working notebook with a checklist: Add your name, "
            "Write a note and Ask your notes, with a bar showing how many are done. The name is typed in its row and saved by Enter or by leaving the field. Each is ticked "
            "when it is done, and none of them needs an AI model: Ask answers from your notes' own "
            "words, and saving your first note offers Ask about it beside "
            "Saved. The caret folds the steps to one line. The card's ... menu holds Connect a model, which opens Settings, Models, and Try a sample notebook, which adds eight example notes, tagged "
            "sample-notebook, to explore, or say add example notes in Chat and confirm; Undo removes them (ask \"where is the spare key?\", see "
            "them linked in the Graph, whose empty page offers them too); it is offered until you write your own "
            "first note. Remove the sample notes moves them all to the bin, where "
            "Restore brings one back, and takes away the categories they made. The steps leave once all three are done and "
            "the sample notes are gone. Mark all as done ticks every step and puts the card away; Hide first steps "
            "hides the card. Settings, Help (Show first steps), Customise, the hide notice's Show again or the palette ({keys:palette}, Show first steps) brings them back. "
            "Take the tour is in the card's head, and the same checklist "
            "is the first row of the notifications bell until all three are done."
        ),
        "badge": {"label": "Dashboard", "tab": "dashboard"},
    },
    {
        #: WORLD_CLASS_PLAN 25c: the Guide's topics as one page (manual.js).
        "id": "manual",
        "keywords": (
            "manual", "user manual", "user guide", "documentation", "docs", "handbook",
            "print the help", "read all the help", "every help topic", "help page",
        ),
        "body": (
            "The manual is every topic Atlas answers from, on one page: {keys:palette} or "
            "Find anything, Open the manual; Settings, Help, Open the manual; or "
            "Open the manual in the Guide's More actions menu. It can also sit on "
            "the dashboard as a quick link (Quick access, Customise). "
            "The contents on the left jump to a group, the search box keeps only "
            "the topics that hold every word you type or what the words mean "
            "(\"trash\" keeps the bin's topic), those whose name holds them first, and the printer button "
            "prints what is shown (or saves it as a PDF). It is made from the "
            "Guide's own topics, so the two never disagree. What changed in each "
            "version is under Settings, About, What's new."
        ),
        "badge": {"label": "Help", "section": "help"},
    },
    {
        "id": "live-captions",
        "keywords": (
            "live captions", "captions", "subtitles", "live transcription", "transcribe live",
            "write what i say", "speech to text live", "stop the captions",
            "how do i get live captions", "where are live captions", "open live captions",
        ),
        "body": (
            "Press Captions in Library, Recordings, or Live captions in a Voice "
            "note before you record; it is also in Tools and features, Audio, "
            "and in the command palette ({keys:palette}, type captions); Edit quick access "
            "can add it to the Dashboard as a tile. A bar appears "
            "over whatever you are looking at and writes what the microphone "
            "hears, on this computer, never over the internet. The bottom line "
            "is still being written; the three above it are done. Copy takes "
            "everything said so far, and Stop (or the palette row again) saves "
            "it as a note tagged captions. Translate, once the offline translator is "
            "installed (Settings, Packages), writes each finished line in Spanish "
            "under the captions; the note keeps what was said. Keep the audio of live "
            "captions (off until you turn it on, in Settings, General, Microphone) makes Stop "
            "save the audio too, in Library, Recordings, with the lines as its transcript. "
            "While a voice note records, the same captions write its words into the dialog as you speak, and the "
            "full transcript replaces them after. Captions need the Live captions "
            "bundle: Settings, Packages, Install on Live captions fetches the speech "
            "engine and a 32 MB English model in one click, and the first caption "
            "starts it on this computer (it stops when you have finished with it). "
            "On a computer with no build for it (an Intel Mac, Windows on Arm) the "
            "row says so. Without it the buttons are not shown and nothing is recorded."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "record-thought",
        "keywords": ("record a thought", "record thought", "say a note", "speak a note", "one tap voice", "dictate and file"),
        "body": (
            "Record a thought in the command palette ({keys:palette}) listens, then saves the words as a note and files it like "
            "any other. Run it again to stop. Edit quick access on the Dashboard can add it as a one-tap tile. It uses the "
            "speech helper on this computer (the Voice notes add-on); nothing is sent anywhere, a take with no words saves "
            "nothing, and Undo takes the note back out."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "audio-overview",
        "keywords": (
            "audio overview", "natural voice", "read my notes aloud", "podcast", "brief before a meeting", "meeting brief",
            "make an audio overview", "piper", "read aloud voice", "listen to my notes",
        ),
        "body": (
            "Make an audio overview in the command palette ({keys:palette}) reads your notes aloud and saves the reading as a "
            "recording in Library, Recordings, marked overview, with its lines timed like a transcript. Say what it is "
            "about (notes holding those words; empty means the newest notes) and how long (about 1, 3 or 5 minutes); "
            "tick A brief before a meeting for a short run-down of those notes instead. Nothing is added to your words: "
            "it is your own sentences under a fixed frame (First, Next, Last), with no AI model, and private and binned "
            "notes are never read. Stop ends it and keeps nothing. It needs the Natural voice package (Settings, "
            "Packages: an engine and a 64 MB voice, fetched once, then everything runs on this computer). With it "
            "installed, Settings, General, Read aloud, Voice can switch an answer's Read aloud from this browser's "
            "voices to the natural one; the speaking speed applies to the browser's voices only. "
            "Browser voice, in the same place, picks which of this computer's own voices speaks, in chat and in "
            "documents (Automatic follows the page's language)."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "folder-sync",
        "keywords": (
            "sync", "sync between computers", "sync folder", "two computers", "usb stick", "syncthing", "no server",
            "merge notes", "another computer", "sync conflict", "edited on both", "what syncs", "reminders did not sync",
        ),
        "body": (
            "Sync between computers (Settings, Import & export; or the command palette, {keys:palette}) has two ways in with "
            "one result: Sync over the home network (Two computers) when both are on the same network, and Sync through "
            "a folder when they are not: a USB stick, a Syncthing folder or a cloud drive's folder on each computer. "
            "Press Sync through a folder, type the folder and a sync passphrase (at least 8 characters, the same on "
            "every computer; it is never saved) and press Sync now. Each computer writes only its own file there, "
            "encrypted, and reads the others'; press it on each computer to bring them level. Notes with "
            "their dates, links and replies, documents, boards, reminders, saved links (Refresh fetches a page's icon and text) and attached files travel, each in its space (never a private one); recordings, "
            "chats, contacts and goals do not yet, and the last-synced line counts them. A file or reminder on a private note stays where it is. Private notes never go into the folder, and a note, document or board made "
            "private after it was shared is withdrawn from the other computer, with its History there (one changed "
            "there is kept and says so). A change made on both computers keeps "
            "the later one and the other words stay in History; a note moved to the bin on one "
            "lands in the other's bin, and a file removed on one is removed on the other. A file that cannot be opened "
            "(a different passphrase) is counted and left alone. A notebook folder copied to another computer has the "
            "same sync id and is refused, and so is a second copy writing the same file in the folder: on one copy, press "
            "Make a new sync id (Settings, Import & export, Sync between computers; computers paired with it pair again), "
            "then sync again. A password change, Re-encrypt, Lock everywhere now or a restored backup on the other "
            "computer ends the pairing: pair again. The last-synced line under the group says when and which way."
        ),
        "badge": {"label": "Import & export", "section": "data"},
    },
    {
        "id": "count-words",
        "keywords": (
            "word count", "count words", "character count", "how many words", "reading time",
            "count the selection", "how long is this",
        ),
        "body": (
            "Select text in any editor (a note, the Capture box, a document) and "
            "run Count words from the command palette ({keys:palette}): it says the "
            "words, the characters with and without spaces, and the reading "
            "time, counted the way wc counts. With nothing selected it counts "
            "the whole editor you were in. The Capture box and a document also "
            "show a running count as you type; a document leaves out its "
            "Markdown marks, code and comments, and so matches its Document statistics."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "translate-offline",
        "keywords": (
            "translate this", "translate offline", "offline translation", "translate without a model",
            "translate to spanish", "bergamot", "ai free translation",
        ),
        "body": (
            "Select a passage in a note, a document or a reading and run "
            "Translate this from the command palette ({keys:palette}): it turns "
            "English into Spanish (or French, German, Italian or Portuguese, and "
            "back) on this computer, with no model, in about a "
            "second, and Copy or Replace the selection puts it to use. With "
            "nothing selected it takes the whole editor you were in. It needs "
            "Translate offline, a 27 MB download in Settings, Packages "
            "(Languages); until then the row says so and opens that page. "
            "Each other language, and Spanish back into English, is a "
            "translation package of its own, or all at once with the More translation languages bundle. "
            "In a document, a flagged word's Translate this passage uses it "
            "too once installed, and asks your model in the chat before. "
            "With more than one language pair installed the sheet shows a "
            "picker; each pair after the first is a language package (French, German, "
            "Italian, Portuguese). Other languages: the Writing room translates with your model."
        ),
        "badge": {"label": "Packages", "section": "extras"},
    },
    {
        "id": "insert-template",
        "keywords": (
            "insert template", "insert a template", "text snippet", "reusable text", "boilerplate",
            "template into a note", "paste a template",
        ),
        "body": (
            "Type insert template (or template and part of its name) in the "
            "command palette ({keys:palette}) to list your templates; Enter puts the one "
            "you choose where your cursor was, in any editor, with {{date}}, {{time}}, {{weekday}}, "
            "{{title}}, {{space}} and {{clipboard}} filled in, and {{cursor}} where the caret lands. "
            "A ${Label} is a field, asked for once and put everywhere that label stands. With no editor "
            "open it goes into Capture. Twelve come built in, from Journal and Meeting to Recipe and Contact; "
            "write, edit and reset them in Settings, Templates."
        ),
        "badge": {"label": "Templates", "section": "templates"},
    },
    {
        "id": "capture-anywhere",
        "keywords": (
            "capture from anywhere", "global hotkey", "global shortcut", "system shortcut",
            "capture without opening", "note from another app", "--capture",
        ),
        "body": (
            "Settings, Keyboard shortcuts, Capture from anywhere shows the command "
            "for this install (tessellate --capture, with its full path) and a "
            "Copy button. Give that command a key in your system's own keyboard "
            "settings: on Windows a desktop shortcut with it as the target and a "
            "Shortcut key, on macOS a Shortcuts action, on Linux a custom keyboard "
            "shortcut. Pressing the key over any app opens a one-line box on the "
            "Tessellate that is already running; Enter saves the note, filed like "
            "any other, and the box closes. On a phone, Share to Tessellate does the same. "
            "In the Windows app and on Linux under X11 the same row has a capture hotkey, "
            "Ctrl+Alt+N until you type another: it raises the window on a new note from "
            "any app. Wayland and macOS have none yet, and the row says so. If another program already uses the keys, the row says so; type a different combination."
        ),
        "badge": {"label": "Capture from anywhere", "section": "shortcuts", "target": "capture-anywhere-box"},
    },
    {
        "id": "running-copies",
        "keywords": (
            "running copies", "other copies", "another copy", "second copy",
            "port in use", "port 8000", "already running", "shut down a copy",
            "close another copy", "stuck copy", "next free port",
        ),
        "body": (
            "Settings, About, Running copies lists the other copies of "
            "Tessellate running on this computer, each with its port, when it "
            "started and its data folder, and says so when there are none. "
            "Shut down asks that copy to quit the way its own Quit does. This "
            "copy is marked and has no Shut down; use Quit for it. When the "
            "launcher finds its usual port taken it uses the next free one, "
            "so a copy left running in the background is found here. Only "
            "copies that are really running are listed: a leftover from a "
            "copy that crashed is removed when the list opens, and Shut down on one just clears it."
        ),
        "badge": {"label": "Running copies", "section": "about", "target": "running-copies-group"},
    },
    {
        "id": "install-app",
        "keywords": (
            "install", "install the app", "install as an app", "add to home screen",
            "home screen", "pwa", "own window", "app icon", "share sheet",
            "share to tessellate", "share to memorymap", "not running on this computer", "offline page",
        ),
        "body": (
            "Settings, About, Install as an app gives Tessellate its own window "
            "and icon, and adds it to your phone's share sheet, so a page or a "
            "selection shared to it lands in Capture, and so does a picture or a "
            "file shared from the camera roll or another app, staged to be "
            "saved with the note. The button appears only "
            "when your browser offers the install and the app is not installed "
            "yet; on an iPhone, tap Share, then Add to Home Screen. It is the "
            "same app, still served by the copy running on this computer. When "
            "that copy is not running, the installed app shows a page saying "
            "Tessellate is not running on this computer, with a Retry button, "
            "never an empty notebook: open Tessellate from the Start menu or the launcher, then press Retry."
        ),
        "badge": {"label": "Install as an app", "section": "about", "target": "about-install"},
    },
    {
        "id": "desktop-companion",
        "keywords": (
            "desktop companion", "companion on the desktop", "companion outside the app",
            "companion in the corner of the screen", "desktop pet", "quick note from the desktop",
            "companion when the window is closed", "show desktop companion",
        ),
        "body": (
            "In the desktop app on Windows and Linux (X11) the companion lives on your desktop while the window is "
            "minimised or in the tray, and goes when it opens. Atlas floats like a wind spirit (others walk the bottom) and sleeps "
            "when you are away, can be picked up and thrown (it tumbles and lands; a hard throw up catches the top, a harder one flies off), "
            "hangs from the top and peeks up from behind the taskbar, a screen edge or a smaller window. It keeps to a home spot by an "
            "edge for minutes, alive in place, and makes a few trips an hour: walking, running, "
            "out at one edge and in at the other, or through a portal. Left alone, it goes out a while. Let go gently near a title bar and it hangs, "
            "then pulls itself up, swings down or lets go with a start. Sometimes it climbs onto the top of a window, "
            "dangles its legs, rides it when you move it and hops off "
            "if you close it (Roam over windows turns that off), and"
            " when a reminder falls due it brings you a card to click. It steps aside for full screen and follows Companion movement "
            "in Appearance (still when Fades only or Windows animation effects are off). Turn it on, on the computer"
            " Tessellate runs on: Settings, Appearance, Show the companion on the desktop, or the tray icon's menu. It works while the desktop app runs. Click it for the top remark from your notes, Quick note (files wait as chips until Save), "
            "Quick search, New reminder, Open today, Open Tessellate, Come here, Take a nap, Sit on a window (greyed if none)"
            " or Hide for 10 minutes. Right-click it for Companion (Atlas masculine or feminine, your own or a saved one, summoned once),"
            " Stay here or Roam, Activity (Calm, Lively or Still; only Lively takes trips), Settings or Turn off; settings keep it open. Menu: Small, Medium, Large; or pull its corner handle (bottom right while it hangs), double-click to reset. Locked, it "
            "shows only Open Tessellate. On Wayland it stays in the app."
        ),
        "badge": {"label": "Desktop companion", "section": "appearance", "target": "desktop-companion-row"},
    },
    {
        "id": "desktop-companion-moods",
        "keywords": (
            "desktop companion sad", "companion lonely", "companion left alone", "companion welcome back",
            "companion confused", "companion dropped near a window", "desktop companion moods",
        ),
        "body": (
            'The companion on the desktop shows how things are going. Leave it alone for fifteen minutes, with no pointer near it and nothing happening, and it looks sad once; it never does while it sleeps or while you type. Come back after ten minutes away and it waves. Let go of it just short of a window top (a drop, not a throw) and, once it is on the floor, it looks confused. With Motion off it stays still.'
        ),
        "badge": {"label": "Desktop companion", "section": "appearance", "target": "desktop-companion-row"},
    },
]

MORE_TOPICS.extend(MID_TOPICS)

#: How each entry is laid out as a system answer. `title` heads it, `path` says where it lives, `steps` are there
#: when there is something to do in order. An entry with no meta is laid out from its id and body alone.
TOPIC_META: dict[str, dict] = {
    "open-questions": {"title": "Open questions", "path": "Notes tab, Questions"},
    "goals-lists": {"title": "Goals and lists", "path": "Notes tab, Goals"},
    "note-tasks": {"title": "Tasks in your notes", "path": "Notes tab, Tasks"},
    "promises": {"title": "Promises", "path": "Notes tab, Promises"},
    "screen-driving": {"title": "Atlas shows you where things are", "path": "Chat tab"},
    "make-a-diagram": {"title": "Making a diagram", "path": "Library tab, Create"},
    "capture": {"title": "Capturing a note", "path": "Notes tab", "steps": (
        "Open the Notes tab (t then n).", "Type into Capture a thought.", "Press Save: a local AI files it and suggests tags.")},
    "ask-chat": {"title": "Asking and chatting", "path": "Chat tab, or {keys:askAgent} over any tab"},
    "skills": {"title": "Skills", "path": "Settings, Skills"},
    "graph": {"title": "The graph", "path": "Graph tab"},
    "reminders": {"title": "Reminders", "path": "Reminders tab", "steps": (
        "Open the Reminders tab (t then r).", "Type it under Add a reminder, with a time such as \"tomorrow at 5pm\".",
        "Press Add; More options has a priority, a repeat and the rest.",
        "In a wide window, press a day in the month under the form to see its reminders or add one for it.")},
    "dashboard": {"title": "The dashboard", "path": "Dashboard tab"},
    "library": {"title": "The Library", "path": "Library tab"},
    "documents": {"title": "Documents", "path": "Library tab, Documents"},
    "whiteboard": {"title": "Whiteboards", "path": "Library tab, Boards & maps"},
    "timeline": {"title": "The Timeline", "path": "Timeline tab"},
    "memory": {"title": "What it remembers", "path": "Settings, What it knows about you"},
    "spaces": {"title": "Spaces", "path": "The picker at the top of the sidebar"},
    "appearance": {"title": "Appearance", "path": "Settings, Appearance"},
    "statusbar": {"title": "The status bar", "path": "Settings, Appearance, Status bar"},
    "shortcuts": {"title": "Keyboard shortcuts", "path": "Settings, Keyboard shortcuts"},
    "models": {"title": "Models", "path": "Settings, Models"},
    "model-bench": {"title": "Test my models", "path": "Settings, Models, Test my models", "target": "bench-box"},
    "margin-reader": {"title": "The margin reader", "path": "A document's menu, While you write, Margin reader"},
    "web-clipper-bookmark": {"title": "Clip a page from your browser", "path": "Settings, Import & export, Web clipper", "target": "web-clip-box"},
    "import-apps": {"title": "Import from another app", "path": "Settings, Import & export, Import from another app", "target": "import-app-box"},
    "simple-mode": {"title": "Simple mode", "path": "Settings, General, Simple mode", "target": "simple-mode-box"},
    "usage-ledger": {"title": "What you use", "path": "Settings, General, What you use", "target": "usage-box"},
    "statistics": {"title": "Statistics", "path": "Dashboard, Activity heatmap, Statistics"},
    "chat-private": {"title": "Private chat", "path": "Chat, the gear under the message box, Private chat"},
    "private-spaces": {"title": "Private spaces", "path": "The space picker, the pencil beside a space, Private"},
    "timer": {"title": "Clock: timer, stopwatch and alarm", "path": "Command palette, Start a timer; the status bar's timer"},
    "calculator": {"title": "Calculator and equations", "path": "Command palette, Calculator and equations; Alt+= in a text box; /calc in Chat"},
    "manual": {"title": "The manual", "path": "Settings, Help, Open the manual"},
    "first-steps": {"title": "First steps and the sample notebook", "path": "Dashboard, First steps"},
    "live-captions": {"title": "How do I get live captions", "path": "Library, Recordings, Captions"},
    "record-thought": {"title": "How do I record a thought", "path": "Command palette, Record a thought"},
    "audio-overview": {"title": "Make an audio overview of my notes", "path": "Command palette, Make an audio overview"},
    "folder-sync": {"title": "Sync through a folder", "path": "Settings, Import & export, Sync between computers", "target": "sync-group"},
    "count-words": {"title": "Count words", "path": "Command palette, Count words"},
    "translate-offline": {"title": "Translate this, offline", "path": "Command palette, Translate this"},
    "insert-template": {"title": "Insert a template", "path": "Command palette, insert template"},
    "capture-anywhere": {"title": "Capture from anywhere", "path": "Settings, Keyboard shortcuts, Capture from anywhere", "target": "capture-anywhere-box"},
    "install-app": {"title": "Install as an app", "path": "Settings, About, Install as an app"},
    "running-copies": {"title": "Running copies", "path": "Settings, About, Running copies", "target": "running-copies-group"},
    "storage": {"title": "Where your data lives", "path": "Settings, Import & export"},
    "websearch": {"title": "Web search", "path": "Settings, Web search"},
    "assistant-browser": ASSISTANT_BROWSER_META, "mcp-links": MCP_LINKS_META, "mcp-outside": MCP_OUTSIDE_META, "review-queue": REVIEW_QUEUE_META, "model-blind": MODEL_BLIND_META, "llama-engine": LLAMA_ENGINE_META,
    "privacy": {"title": "Privacy", "path": "Settings, Privacy"},
    "undo-bin": {"title": "Undo and the bin", "path": "the bin: the Library's Include the bin, or {keys:undo} right after (the app's Undo lasts for the session)"},
    "autonomous": {"title": "Autonomous background AI", "path": "Settings, Background tasks"},
    "guide": {"title": "Atlas, the guide", "path": "Status bar, the compass ({keys:askAtlas})"},
    "command-palette": {"title": "The command palette", "path": "{keys:palette}"},
    "security": {"title": "Account and security", "path": "Settings, Account & security"},
    "troubleshooting": {"title": "When something does not work", "path": "Settings, Models, then Settings, Logs", "steps": (
        "Open Settings, Models and check a model is connected.", "Start Ollama, LM Studio or a llama.cpp server, pick a model and press Connect.", "Looks out of date or broken after an update: open Settings, Import & export and press Clear app cache.", "Still stuck: open Settings, Logs and press Email it under the support bundle.")},
    "tour": {"title": "The guided tour", "path": "Settings, Help", "steps": (
        "Open Settings, Help, or press {keys:palette} and choose Take the guided tour.", "Press Start the tour for all of it, or a part's row (its name over what it covers) for just that part.", "Next and Back move through it; Finish, Skip or Escape ends it and takes you back to the page you started from.")},
    "personas": {"title": "Personas", "path": "Settings, Personas"},
    "templates": {"title": "Templates", "path": "Settings, Templates"},
    "updates": {"title": "Updates", "path": "Settings, About"},
    "name": {"title": "The name, formerly MemoryMap AI", "path": "Settings, About"},
    "notifications": {"title": "Notifications", "path": "The bell in the top bar"},
    "companion": {"title": "The corner companion", "path": "Settings, Appearance, Atlas and faces, Corner companion", "steps": (
        "Open Settings, Appearance, Atlas and faces.", "Pick who it is under Corner companion.", "Right-click it on the page for its menu; {keys:toggleCompanion} shows or hides it.")},
    "image-viewer": {"title": "The picture and PDF viewer", "path": "Library, open a picture or PDF"},
    "companion-throw": {"title": "Throwing the companion", "path": "Settings, Appearance, Atlas and faces, Corner companion"},
    "companion-travel": {"title": "How the companion moves", "path": "Settings, Appearance, Atlas and faces, Corner companion"},
    "companion-remarks": {"title": "What the companion says", "path": "Settings, Appearance, Atlas and faces, Corner companion"},
    "companion-habits": {"title": "The companion's habits and reactions", "path": "Settings, Appearance, Atlas and faces, Corner companion"},
    "companion-activities": {"title": "What the companion does on its own", "path": "Settings, Appearance, Atlas and faces, Corner companion"},
    "desktop-companion": {"title": "The companion on the desktop", "path": "On the computer Tessellate runs on, Settings, Appearance, Corner companion, Show the companion on the desktop"},
    "desktop-companion-moods": {"title": "When the desktop companion looks sad, glad or confused", "path": "On the computer Tessellate runs on, Settings, Appearance, Corner companion, Show the companion on the desktop"},
    "what-is-atlas": {"title": "What Atlas does", "path": "The Chat tab, or {keys:askAgent} over any tab"},
    "atlas-look": {"title": "How Atlas looks", "path": "Settings, Appearance, Atlas and faces, Atlas style and Atlas look"},
    "faces": {"title": "Generated faces", "path": "Settings, Appearance, Atlas and faces"},
    "profile": {"title": "Your profile", "path": "Settings, Profile"},
    "tools-setting": {"title": "Tools it can use", "path": "Settings, Tools it can use"},
    "learned": {"title": "Learned from your notes", "path": "Settings, What it knows about you"},
    "general-settings": {"title": "General settings", "path": "Settings, General"},
    "briefing": {"title": "Scheduled briefing", "path": "Settings, General, Briefing"},
    "currency-rates": {"title": "Currency rates", "path": "Settings, Search and index, Currency rates"},
    "search-index": {"title": "Search and index", "path": "Settings, Search and index"},
    "search-engine-moved": {"title": "Old search files", "path": "Settings, Search and index, Old search files"},
    "answer-style": {"title": "Answer style", "path": "Settings, Personas, Answer style"},
    "background-tasks": {"title": "Background tasks", "path": "Settings, Background tasks"},
    "health": {"title": "Health", "path": "Settings, About, Health"},
    "data-folder-check": {"title": "Deleted files and the data folder check", "path": "Settings, About, Health, Data folder check"},
    "maintenance": {"title": "Maintenance", "path": "Settings, About, Maintenance", "steps": (
        "Open Settings, About and find Maintenance.", "Check this computer shows one row per check, each with what to do.", "Reinstall on next start rebuilds the app's Python environment when the launcher next opens it; your notes are not touched.", "Uninstall… shows the steps and the command, with Export my notes first.")},
    "activity": {"title": "Activity", "path": "The status bar's job slot, or the palette, Activity"},
    "packages": {"title": "Packages", "path": "Settings, Packages"},
    "import-export": {"title": "Import and export", "path": "Settings, Import & export"},
    "logs": {"title": "Logs and reporting a problem", "path": "Settings, Logs", "steps": (
        "Open Settings, Logs.", "Open the three dots and press Copy diagnostics, then paste it into your message.", "For a bug that is not about speed, press Email it under the support bundle and attach the bundle.")},
    "find-anything": {"title": "Find anything", "path": "{keys:findAnything}, or the magnifying glass in the status bar"},
    "background-art": {"title": "The animated background", "path": "Settings, Appearance, Animated background"},
    "themes": {"title": "Themes, colour and type", "path": "Settings, Appearance"},
    "appearance-panel": {"title": "The Appearance panel", "path": "{keys:palette}, Appearance, or right-click the light and dark button"},
    "tabs-overview": {"title": "The app at a glance", "path": "The tabs along the top"},
    "phone-nav": {"title": "The app on a phone", "path": "The bar along the bottom, then More"},
    "settings-overview": {"title": "Finding your way round Settings", "path": "The gear in the top bar, or {keys:settings}"},
    "lock": {"title": "Passwords and locking", "path": "Settings, Account & security"},
    #: Titles for the entries that had none (INBOX 448): Settings, Help lists
    #: every entry by its title, and an id read aloud ("Files images") is not one.
    "files-images": {"title": "Pictures, scans and PDFs", "path": "Library tab, Images and Files"},
    "archive": {"title": "Archiving", "path": "Each item's own menu, and the Library's Archived filter"},
    "voice": {"title": "Dictation, recordings and read aloud", "path": "Notes tab, the microphone; Library, Recordings"},
    "meetings": {"title": "Meeting notes", "path": "Dashboard, New meeting; a meeting's meeting chip"},
    "extract-notes": {"title": "Split text into notes", "path": "Notes tab, Writing room, More, Split into notes"},
    "favourites": {"title": "Favourites", "path": "A note's star"},
    "ocr-workspace": {"title": "The OCR workspace", "path": "Read text, on any image or PDF"},
    "document-history": {"title": "A document's history", "path": "A document's ... menu, History"},
    "writing-checks": {"title": "Spelling, grammar and wording", "path": "The document editor"},
    "spelling-check": {"title": "How spelling is checked", "path": "A flagged word in a document or a note box"},
    "word-suggestions-learn": {"title": "How word suggestions learn", "path": "Settings, General, Writing"},
    "notebook-questions": {"title": "Questions about your notebook", "path": "Chat tab, or Ask on the Notes tab"},
    "studyhelp": {"title": "Study help with no model", "path": "Chat tab, or Ask on the Notes tab"},
    "contradictions": {"title": "Notes that disagree", "path": "Dashboard tab"},
    "write-with-atlas": {"title": "Writing room", "path": "Notes tab, Writing room"},
    "search": {"title": "Searching everything", "path": "{keys:findAnything}, or the dashboard's search box"},
    #: `ways`: every way to link two notes, one line each, as (id, tab, line); asked "how do I
    #: link" from a tab, that tab's way leads and `tab_badges` is its button (hub, 2026-12-01:
    #: on the Graph the answer named only [[ and its button was Notes).
    "links": {"title": "Linking notes", "path": "Type [[ in a note", "ways": (
        ("editor", "notes", "Link one note to another by typing [[ and picking its title from the list (goals, reminders, recordings and saved links are there too)."),
        ("graph", "graph", "On the Graph, click a note, then Link and click the other note, or open its ... menu and choose Link to… to pick the other by name; Suggest links there offers notes that mean something similar. Mentioned, not linked lists notes that name it, with a one-click Link. Holding Alt and dragging one note onto another works too, and each way asks how the two connect."),
        ("note-menu", "", "A note's menu, Link to another, then Link on the other note."),
        ("library", "library", "In the Library, a note's menu, Link to…, then pick the other note."),
        ("mentions", "", "A note's Connections, Mentioned, not linked: Link turns those words into a link."),
        ("suggestions", "dashboard", "Suggestions lists pairs worth linking: Find links to add on the Dashboard, Suggest links in the Graph's options, or the palette."),
        ("chat", "chat", "In Chat, say \"link the gym note to the running note\"."),
    ), "tab_badges": {"graph": {"label": "Start a link", "tab": "graph", "start": "link"}}},
    "performance": {"title": "When the app feels slow", "path": "Settings, Appearance"},
    "translate": {"title": "Translating", "path": "Notes tab, Writing room"},
    "tags-categories": {"title": "Tags and categories", "path": "A note's own row, or Capture's Filing menu"},
    "code-files": {"title": "Code documents", "path": "Library tab, Documents"},
    "csv-grid": {"title": "A CSV file as a grid", "path": "A .csv or .tsv document, Grid"},
    "json-schema": {"title": "JSON schema checks", "path": "Library tab, Documents"},
    "code-completions": {"title": "Completions and snippets in code", "path": "A code document, as you type"},
    "code-tabs": {"title": "Tabs for open documents", "path": "A document, the strip above the editor"},
    "vim-keys": {"title": "Vim keys in the editor", "path": "A document, the ... menu, Vim keys"},
    "code-run": {"title": "Running, previewing and testing code", "path": "A code document, Run", "steps": (
        "Open a code document (.js, .ts, .sql, .py, .html, .css, .svg).",
        "Press Run, or Ctrl+Shift+Enter.",
        "Read the Output panel under the editor; Line N goes to the line.",
        "Ctrl+Shift+Y opens the Console tab: type a line and press Enter. It runs in its own worker, apart from any page the file shows. A line still running after the run time limit (10 seconds unless the palette sets another) is stopped, and the console says so; the output above stays. A script with top-level await runs as one async body, so the console sees only what it put on self.", "On a CSV document, Query as SQL opens a new SQL document that selects its first 50 rows as a table, and runs it.")},
    "code-panel": {"title": "The code panel: assistant, snippets and text sections", "path": "A code document, Assistant or Snippets (beside Run; on a phone, rows of the ⋯ menu); a text document, Sections"},
    "debugger": {"title": "Debugging code", "path": "A code document, the gutter beside a line number, F5", "steps": (
        "Open a JavaScript, TypeScript or Python document.",
        "Click beside a line number, or press F9 on it, for a breakpoint.",
        "Press F5; at the stop, F10, F11 and Shift+F11 step, F5 continues.",
        "Read Variables, Watch and the Call stack in the panel's Debug tab.")},
    "mind-maps": {"title": "Mind maps", "path": "Library tab, Boards & maps"},
    "whiteboard-controls": {"title": "Whiteboard keys: tools and moving around", "path": "Library tab, Boards & maps"},
    "whiteboard-selection": {"title": "Whiteboard keys: selection, menus and presenting", "path": "Library tab, Boards & maps"},
    "board-laser": {"title": "The laser pointer while presenting", "path": "A board or map, View, Present, then the pointer button or L"},
    "board-history": {"title": "A board's history, and putting it back", "path": "A board, Board, History…"},
    "board-library": {"title": "The board's library, layers and pages", "path": "A board, the Sidebar button in its top bar"},
    "board-library-saving": {"title": "Saving to the board's library", "path": "A board, Ctrl+Shift+S or right-click, Library"},
    "board-templates": {"title": "Board and map templates", "path": "Library tab, Boards & maps, New's arrow, From a template"},
    "board-format": {"title": "The board's Format panel", "path": "A board, Ctrl+Shift+P or the selection's More menu"},
    "board-files": {"title": "Files on boards and maps", "path": "A board or map, a note card's file or an item's right-click menu, Open"},
    "board-connectors": {"title": "Connector bends, connection points and importing diagrams", "path": "A board, Insert, Diagram, Mermaid, draw.io or board SVG"},
    "board-drawio": {"title": "draw.io files, CSV and libraries, and draw.io templates", "path": "A board, Insert, Diagram, Mermaid, draw.io or board SVG; the Library panel menu"},
    "board-interchange": {"title": "Rack layout, GraphML, Miro, PlantUML and EMF import, and the board configuration", "path": "A board, Arrange, Layout; Import"},
    "board-draw-io-keys": {"title": "Board keys from draw.io: edit data, select none, turn, resize, copy size and data", "path": "A board, Help, Keyboard shortcuts"},
    "board-workshop": {"title": "Voting dots and a workshop timer", "path": "A board, Board menu, Workshop"},
    "board-diagram-tools": {"title": "Diagram tools: zoom to the selection, Home, tidy as a tree, change a shape, link a shape, shrink text to fit, clear labels", "path": "A board, Arrange, View, or a selection's More"},
    "board-paste": {"title": "Paste on a board or map: options and Paste special", "path": "A board, Edit, Paste in other ways, Paste special"},
    "board-pdf": {"title": "Put a PDF on a board", "path": "A board, drop a PDF, or the Image button"},
    "board-frame-binds": {"title": "Bind a frame to a note property", "path": "A board, right-click a frame, Bind to a property"},
    "board-suggest-name": {"title": "Suggest a name for a board", "path": "Library, a board's ... menu, Suggest a name"},
    "mind-map-controls": {"title": "Mind map keys and controls", "path": "Library tab, Boards & maps"},
    "documents-controls": {"title": "Document editor keys and controls", "path": "Library tab, Documents"},
    "documents-replace": {"title": "Replace in every document", "path": "Library tab, Documents, document menu"},
    "live-view-marks": {"title": "Markdown marks in Live view", "path": "Library tab, Documents, Edit, Live"},
    "documents-features": {"title": "Document editor features", "path": "Library tab, Documents"},
    "writing-streak": {"title": "Daily word goal and writing streak", "path": "Library tab, Documents, right-click the status bar counts"},
    "documents-list-styles": {"title": "List styles: dots, circles, squares, dashes and numbering", "path": "Library tab, Documents, List and Numbered buttons"},
    "documents-paste": {"title": "Paste options and Paste special", "path": "Library tab, Documents, document menu"},
    "documents-comments": {"title": "Comments in a document", "path": "Library tab, Documents, sidebar Outline, Comments"},
    "documents-agent-edit": {"title": "Reviewing Atlas's edits to a document", "path": "Library tab, Documents, the bar over the page"},
    "documents-align": {"title": "Align paragraphs, and insert a video", "path": "Library tab, Documents, formatting bar, Align; Insert, Video"},
    "documents-pictures": {"title": "Size, align or remove a picture", "path": "Library tab, Documents, a picture's Size and alignment button"},
    "documents-to-note": {"title": "Selection to a note: start a note or add to one", "path": "Library tab, Documents, select text, note button or right-click"},
    "documents-turn-into": {"title": "Turn into: change a block to a heading, list, quote or code", "path": "Library tab, Documents, select text, Turn into"},
    "mind-map-features": {"title": "Mind map features", "path": "Library tab, Boards & maps"},
    "mind-map-import-export": {"title": "Mind map templates, import and export", "path": "Library tab, Boards & maps"},
    "mind-map-study": {"title": "Study the map", "path": "Library tab, Boards & maps, a map's board menu"},
    "mind-map-look": {"title": "How a map's topics look", "path": "Library tab, Boards & maps, a map"},
    "emoji-and-icons": {"title": "Emoji, icons and symbols", "path": "A document's Insert menu, {keys:palette}, the note editor strip; the smiley on a board's or map's tool dock; a topic's Text menu"},
    "board-comments": {"title": "Comments on boards and maps", "path": "An item's right-click menu, Comment…"},
    "sticky-notes": {"title": "Sticky notes and text boxes", "path": "A board's tool dock, Add"},
    "callouts": {"title": "Callouts", "path": "Library tab, Documents"},
    "graph-controls": {"title": "Graph keys and controls", "path": "Graph tab"},
    "graph-display": {"title": "More graph controls", "path": "Graph tab, Options"},
    "graph-categories": {"title": "Categories on the graph", "path": "Graph tab, Map, Tessellation, Tree, Radial"},
    "graph-select": {"title": "Selecting several notes on the graph", "path": "Graph tab"},
    "graph-options-help": {"title": "What the Options sections do", "path": "Graph tab, Options"},
    "graph-map-keys": {"title": "Saving on the map, Reset and saved views", "path": "Graph tab, Options"},
    "graph-draft-map": {"title": "Draft from notes and the map of meaning", "path": "Graph tab, Options, View"},
    "properties": {"title": "Note properties and types", "path": "a note's ⋯, Properties; or the command palette, Note types"},
    "entities": {"title": "People and things", "path": "Graph tab, an entity; or the command palette, People and things"},
    "kept-numbers": {"title": "Numbers you keep", "path": "The command palette, Numbers you keep; or a note's Connections"}, "chat-controls": {"title": "Chat keys and controls", "path": "Chat tab"},
    "context-window": {"title": "How much the chat model reads at once", "path": "Settings, Models"},
    "chat-context": {"title": "When a chat outgrows the window", "path": "Chat tab, the context pill in the header"},
    "wrap-lines": {"title": "Wrap lines in tables and code", "path": "Chat tab, a table or code block"},
    "notes-controls": {"title": "Notes keys, filters and selection", "path": "Notes tab"},
    "library-controls": {"title": "Library controls", "path": "Library tab"},
    "timeline-controls": {"title": "Timeline controls", "path": "Timeline tab"},
    "reminders-controls": {"title": "Reminders controls", "path": "Reminders tab"},
    "dashboard-controls": {"title": "Dashboard controls", "path": "Dashboard tab"},
    "quick-access": {"title": "Quick access tiles", "path": "Dashboard tab"},
    "hidden-features": {"title": "Hidden features and power keys", "path": "Everywhere"},
    "quick-note": {"title": "Quick note", "path": "{keys:quickNote}, from any tab"},
    "package-models": {"title": "Models in Packages", "path": "Settings, Packages"},
    "spelling-packs": {"title": "Spelling in other languages", "path": "Settings, Packages, or a document's Suggestions panel"},
    "answer-offers": {"title": "Offers and charts in an answer", "path": "Chat tab, or Ask on the Notes tab"},
    "editor-offers": {"title": "Offers while you write", "path": "Notes, Capture, or a note's Edit form"},
    "quick-add": {"title": "Dates and tags read as you type", "path": "Reminders, Quick note, New meeting, Timeline search, the command palette"},
    "note-outbox": {"title": "Saving while the server is away", "path": "Notes tab, above Capture"},
    "attachments": {"title": "Pictures and files in a note", "path": "Capture, or a note being edited"},
    "chat-attach-cards": {"title": "Notes and files attached to a chat message", "path": "Chat, above the box and above a sent message"}, "pinned-chat-context": {"title": "Keeping a note in every chat", "path": "Notes tab, a note's three-dot menu, Atlas"},
    "chat-model-picker": {"title": "Choosing the model for a box", "path": "Chat, the gear under the box; Ask and Writing, beside the box"},
    "chat-list": {"title": "Finding and sorting your saved chats", "path": "Chat tab, the Chats list"},
    "queued-messages": {"title": "Messages that wait their turn", "path": "Chat, the popup agent or the Guide, the box while a reply is written"},
    "filing": {"title": "How a note is filed", "path": "A note's card, beside its category"},
    "filing-settings": {"title": "Filing switches, and asking when unsure", "path": "Settings, Background tasks; Capture, the Filing options menu"},
    "suggested-tags": {"title": "Suggested tags, titles and links", "path": "A note's card"},
    "tag-manager": {"title": "Managing tags", "path": "Notes tab, the ... menu, Manage tags"},
    "note-groups": {"title": "Groups, and a note in more than one category", "path": "A note's category chip, then Add to a group or Also file under"},
    "tidy": {"title": "Tidy: reviews with no AI", "path": "Notes tab, the broom in the dock"},
    "manage-categories": {"title": "Managing categories", "path": "Notes tab, the Categories head in the sidebar"},
    "note-history": {"title": "A note's history", "path": "A note's menu, History"},
    "notes-list": {"title": "Sorting and browsing notes", "path": "Notes tab, Your notes"},
    "card-content": {"title": "What a note's card draws", "path": "Notes tab, a note's card"},
    "addresses": {"title": "Every view has an address", "path": "The browser's address bar"},
    "bookmarks": {"title": "Bookmarks", "path": "Library tab, Bookmarks"}, "contacts": {"title": "Contacts", "path": "Library tab, Contacts"}, "contact-names": {"title": "Mentions and nicknames", "path": "Any text box, @; Library tab, Contacts, Also called"},
    "contents": {"title": "Contents, the notebook's outline", "path": "Library tab, Contents"},
    "answers-from-notes": {"title": "Answers from your notes, no AI", "path": "Notes tab, Ask, the AI switch", "steps": (
        "Open Ask on the Notes tab.", "Turn the AI switch off beside the answer length.", "Ask: the answer is quoted from your notes, with no AI.")},
    "ask-answerer": {"title": "Who answers plain Ask", "path": "Settings, Models, Who answers plain Ask"},
    "follow-up-trail": {"title": "Where a follow-up came from", "path": "Chat tab, or Ask in the Notes tab, under an answer"},
    "why-this-answer": {"title": "Why this answer", "path": "Chat tab, the popup agent, or Ask in the Notes tab, under an answer"},
    "line-verdicts": {"title": "Wrong fact and Pin as true", "path": "Ask or Chat, a numbered mark in an answer"},
    "answer-menu": {"title": "Regenerate, This answer is wrong and Edit", "path": "Chat, the three dots under an answer"},
    "answer-pictures": {"title": "Pictures in answers", "path": "Chat tab, or Ask in the Notes tab, Cites under the answer"},
    "library-skills": {"title": "Skills in the Library", "path": "Library tab, Skills"},
    "object-move": {"title": "Moving, copying and carrying cards", "path": "Notes tab, or Library tab, drag a card or press Ctrl+C; the tray in the status bar"},
    "ocr-engine": {"title": "Reading text in pictures, and its languages", "path": "The OCR workspace, the reader button"},
    "time-and-recency": {"title": "Dates and recent notes in answers", "path": "Chat tab, or Ask on the Notes tab"},
    "model-downloads": {"title": "Downloading a model", "path": "Settings, Models, Suggested downloads"},
    "accessibility": {"title": "Accessibility and zoom", "path": "Settings, Keyboard shortcuts and Appearance"},
    "movable-panels": {"title": "Moving and resizing panels", "path": "Any panel with a title row, on a computer with a mouse"},
}

#: **How Settings, Help lists the entries** (INBOX 448 (1)). The page used to
#: hold thirteen hand-written topics beside this table's sixty, kept in step by
#: hand, and they had drifted (it still taught "g then a letter" for the tab
#: chord). It is drawn from this table now (`GET /help/topics`, settings-find.js
#: `renderHelpTopics`), in these groups and this order, so a new entry shows
#: on the page the moment it exists; `tests/test_help_coverage.py` fails when an
#: entry is in no group, or in two.
HELP_GROUPS: list[tuple[str, tuple[str, ...]]] = [
    ("Getting started", (
        "tabs-overview", "phone-nav", "first-steps", "tour", "guide", "manual", "hidden-features", "shortcuts",
        "what-is-note", "command-palette", "find-anything", "find-a-place", "search", "addresses", "settings-overview", "settings-reset", "install-app", "running-copies", "name",
    )),
    ("Writing notes", (
        "capture", "quick-note", "quick-add", "editor-offers", "autocorrect", "share-note", "capture-anywhere", "note-outbox", "attachments", "quick-sketch", "notes-controls",
        "notes-list", "card-content", "note-history", "links", "favourites", "templates",
        "write-with-atlas", "translate", "translate-offline", "extract-notes", "voice", "record-thought", "live-captions", "audio-overview", "folder-sync", "meetings",
    )),
    ("Filing, tags and categories", (
        "tags-categories", "filing", "filing-settings", "suggested-tags", "tag-manager", "manage-categories", "note-groups", "tidy",
    )),
    ("Asking Atlas", (
        "ask-chat", "chat-typos", "answers-from-notes", "ask-answerer", "chat-controls", "chat-context", "context-window", "chat-private", "chat-attach-cards", "pinned-chat-context", "chat-model-picker", "chat-list", "queued-messages", "wrap-lines", "slash-commands", "slash-commands-more", "slash-commands-make", "chat-acts", "chat-acts-boards", "answer-offers", "tasks", "nicknames", "follow-up-trail", "why-this-answer", "line-verdicts", "answer-menu", "answer-pictures", "answer-items", "answer-layouts", "time-and-recency", "notebook-questions", "ask-decisions", "ask-reminders", "ask-runs", "ask-money", "studyhelp",
        "contradictions", "skills", "writing-guides", "settings-row-edit", "personas", "persona-draft", "chat-asking", "answer-style", "memory", "held-directives", "learned", "adapt", "open-questions", "goals-lists", "note-tasks", "promises", "screen-driving",
    )),
    ("Documents and code", (
        "documents", "documents-controls", "document-ai-ask", "spelling-check", "word-suggestions-learn", "diagram-builder", "diagram-blocks", "diagram-reading", "diagram-kinds", "diagram-elsewhere", "diagram-ai", "diagram-lines", "diagram-styling", "diagram-chart-kinds", "chart-maker", "documents-replace", "live-view-marks", "documents-features", "documents-list-styles", "writing-streak", "documents-paste", "documents-comments", "documents-turn-into", "documents-align", "documents-pictures", "documents-to-note", "documents-agent-edit", "callouts", "equation-editor", "equation-numbers", "document-graph", "document-sections", "document-base", "document-query", "document-synced", "document-subpages", "document-board", "document-reading", "document-notes", "document-columns", "document-history", "writing-checks", "code-files", "json-schema", "code-completions", "code-tabs", "vim-keys", "code-run", "csv-grid",
        "debugger", "code-panel", "code-lint", "margin-reader",
    )),
    ("Boards and maps", (
        "what-is-board", "whiteboard", "whiteboard-controls", "whiteboard-selection", "board-laser", "board-history", "board-library", "board-library-saving", "board-templates", "board-format", "board-files", "board-connectors", "board-drawio", "board-diagram-tools", "board-interchange", "board-draw-io-keys", "board-workshop", "board-paste", "board-pdf", "board-frame-binds", "board-suggest-name", "make-a-diagram", "mind-maps", "mind-map-controls", "mind-map-features", "mind-map-import-export", "mind-map-study", "mind-map-look", "emoji-and-icons", "board-comments", "sticky-notes",
        "mind-map-structure", "mind-map-lines", "mind-map-callouts", "board-current-layer", "board-ink", "board-keyboard-create", "board-group-edit", "board-structure", "board-text-more", "board-drawn-shapes", "board-format-options", "board-hand-drawn", "board-effects", "board-tables", "board-shape-points", "board-mermaid", "board-edit-data", "board-colours",
    )),
    ("Library and files", (
        "library", "library-controls", "bookmarks", "contacts", "contact-names", "web-clipper-bookmark", "contents", "library-skills",
        "files-images", "image-viewer", "ocr-workspace", "ocr-correct", "ocr-engine", "object-move", "archive", "undo-bin",
    )),
    ("Graph, Timeline, Reminders and Dashboard", (
        "graph", "graph-controls", "graph-display", "graph-categories", "graph-select", "graph-options-help", "graph-map-keys", "graph-draft-map", "entities", "kept-numbers", "properties", "timeline", "timeline-controls", "reminders",
        "reminders-controls", "dashboard", "dashboard-controls", "quick-access", "patterns", "notifications", "spaces", "private-spaces", "private-by-default", "statistics",
    )),
    ("Small tools", (
        "timer", "calculator", "currency-rates", "count-words", "insert-template",
    )),
    ("Look and feel", (
        "appearance", "appearance-panel", "themes", "simple-mode", "accessibility", "movable-panels", "performance", "background-art",
        "statusbar", "companion", "companion-travel", "companion-remarks", "companion-habits", "companion-activities", "companion-throw", "screensaver", "atlas-look", "faces",
    )),
    ("Models and the AI", (
        "models", "what-is-atlas", "model-downloads", "model-bench", "tools-setting", "mcp-links", "mcp-outside", "review-queue", "model-blind", "llama-engine", "autonomous", "websearch", "assistant-browser", "searxng",
        "search-index", "search-wording-rerank", "search-engine-moved", "packages", "app-packages", "package-models", "spelling-packs",
    )),
    ("Privacy and your data", (
        "privacy", "security", "private-note", "encryption", "lock", "change-password", "sign-in", "phone", "lan-networks", "address-names", "two-computers", "delete-data", "storage", "import-export", "import-apps", "import-files", "skill-backup", "usage-ledger", "background-tasks", "activity", "health", "data-folder-check",
    )),
    ("Settings and support", (
        "profile", "app-language", "needle", "plan-mode", "markdown", "merge-duplicate", "general-settings", "briefing", "desktop-companion", "desktop-companion-moods", "updates", "maintenance", "logs", "troubleshooting", "credits",
    )),
]

MORE_TOPICS.extend(GAPS_TOPICS)
TOPIC_META.update(GAPS_META)

MORE_TOPICS.extend(CANVAS_TOPICS)
TOPIC_META.update(CANVAS_META)


def _act_topic() -> dict:
    from tessellate.ai import act_registry

    return act_registry.guide_topic()


def _act_boards_topic() -> dict:
    from tessellate.ai import act_registry

    return act_registry.guide_topic_boards()


MORE_TOPICS.append({
    "id": "find-a-place",
    "title": "Finding where something is",
    "keywords": ("can't find", "cant find", "how do i get to", "show me link", "where did it go", "lost a button", "find a setting"),
    "badge": {"label": "Notes", "tab": "notes"},
    "body": (
        "Ask where something is, in Ask or Chat: \"where is the bin\", \"I can't find dark mode\", \"how do I get to backups\". "
        "The answer says where it lives and gives a Show me link that opens it and rings the control, as a row of Tools and "
        "features does. When two places could be meant, each has its own link. Any row of Tools and features, any Settings "
        "section and any tab can be found this way, typos and all. A short question that is a tool's name, such as "
        "\"code editor\", keeps the notes and documents that mention it and ends with a Show me link to that tool."
    ),
})
TOPIC_META["find-a-place"] = {"title": "Finding where something is", "path": "Notes tab, Ask your notes"}
MORE_TOPICS.append(MCP_LINKS)
MORE_TOPICS.extend([MCP_OUTSIDE, REVIEW_QUEUE, MODEL_BLIND, LLAMA_ENGINE])
MORE_TOPICS.extend(EXTRA_TOPICS)
TOPIC_META.update(EXTRA_META)
MORE_TOPICS.append({
    "id": "nicknames",
    "title": "Calling Atlas by any name",
    "keywords": ("nickname", "call you", "call atlas", "your name", "lil bro", "what can i call you"),
    "badge": {"label": "Chat", "tab": "chat"},
    "body": (
        "Call Atlas whatever you like, a nickname or a word you just made up: \"hey lil bro, what's on today\", "
        "\"what's due this week, broski\". The name is taken off before the question is read, so it is never "
        "searched or corrected. A message that is only a name is a call: Atlas answers and offers three things to ask."
    ),
})
TOPIC_META["nicknames"] = {"title": "Calling Atlas by any name", "path": "Chat tab"}
MORE_TOPICS.append(_act_topic())
TOPIC_META["chat-acts"] = {"title": "Things Chat does for you", "path": "Chat tab"}
MORE_TOPICS.append(_act_boards_topic())
TOPIC_META["chat-acts-boards"] = {"title": "Boards, maps and documents by sentence", "path": "Chat tab"}
MORE_TOPICS.append({
    "id": "tasks",
    "title": "Tasks in Chat",
    "keywords": (
        "add a task", "tick off", "complete a task", "cancel a task", "delete a task", "remove a task",
        "snooze a task", "push back a task", "postpone a task", "undo a task", "untick", "tasks in chat", "plan my week form", "done or snooze", "form in an answer",
    ),
    "badge": {"label": "Chat", "tab": "chat"},
    "body": (
        "A task is a reminder or an open checklist line (- [ ]) in a note, and Chat handles both from one sentence, with no model. "
        "Add: \"add a task to read chapter 5 tomorrow\" sets a reminder, and asks once for the time if you leave it out. "
        "Complete: \"tick off buy milk\" or \"mark the dentist task as done\" ticks the reminder or the checklist line. "
        "Untick: \"untick buy milk\" or \"mark buy milk not done\" reopens a ticked one, and \"undo that\" right after a tick does the same. "
        "Cancel: \"cancel the dentist task\" or \"remove buy milk from my tasks\" puts a reminder in the bin and takes a "
        "checklist line out of its note. "
        "Snooze: \"snooze the dentist task until Friday\" or \"push buy milk to tomorrow 5pm\" moves a reminder to the new time; "
        "a checklist line has no time, so only reminders can be snoozed. "
        "If more than one task fits the words, Chat asks which one before it changes anything, and a name that fits only in part "
        "is asked about too. Each of these waits for Confirm (press it, or type yes or go ahead; Cancel or no drops it; for a reminder, say a new time such as make it 6pm), then has Undo on the card, or {keys:undo}: a ticked task is reopened, a cancelled "
        "one comes back from the bin, a snoozed reminder returns to its old time. Small typos in the sentence are read through. "
        "A change to many notes lists the first five on the card, with Show all for the rest (up to 50 at a time); a note it cannot change is named after Done, with why. "
        "A card, or an offer such as Gather them, stays in its chat when you leave and come back: a waiting one lasts about half an hour, then shows as expired, and an answered one shows what was done. Some answers carry a form: \"Plan my week\" offers a day and time for each open task (free days first) and a week note, and an answer listing reminders has a Tick off or snooze fold. Nothing changes until you send it, and it has Undo."
    ),
})
TOPIC_META["tasks"] = {"title": "Tasks in Chat", "path": "Chat tab"}
MORE_TOPICS.append({
    "id": "chat-asking",
    "title": "Asking Chat in plain words",
    "keywords": (
        "jot this down", "note to self", "remember that i", "which note about", "take a tag off all notes", "remove a tag from all notes", "cancel all reminders about", "go to the bin", "empty the bin in chat", "how many notes have i deleted", "make this a reminder", "schedule an event in chat",
    ),
    "badge": {"label": "Chat", "tab": "chat"},
    "body": (
        "With no model, say what you want the way you would to a person. "
        "Save: \"jot this down: ...\", \"note to self: ...\" or \"save this as a note: ...\" makes a note of your words, line breaks kept; "
        "\"remember that I am allergic to nuts\" goes to What it remembers. "
        "Plan: \"schedule lunch with Priya on Thursday at 1pm\" adds an event, and \"I need to call the plumber tomorrow\" offers Make this a reminder. "
        "Several at once: \"remove the tag work from all notes\", \"cancel all reminders about the boiler\" and \"link my two harbor notes\" list each thing on the card first. Your whole list of reminders is not cleared in one go. "
        "If more than one note fits, Chat asks which: answer with its title, a word from it, or \"the second\". "
        "Go to: \"go to the bin\", \"open the guide\" or \"open backup settings\" gives the button for that place. "
        "\"undo that\" takes back the last change and says so in the chat. "
        "Chat does not empty the bin, make a note private or close the app; it says where you can."
    ),
})
TOPIC_META["chat-asking"] = {"title": "Asking Chat in plain words", "path": "Chat tab"}


#: A slip read in context (INBOX 1745): `ai/typo_context.py`.
MORE_TOPICS.append({
    "id": "chat-typos",
    "title": "How Chat reads a slip",
    "badge": {"label": "Chat", "tab": "chat"},
    "keywords": (
        "did you mean", "misread my word", "wrong word typo", "form for from", "skull for skill", "chat read my typo",
    ),
    "body": (
        "Chat reads a slip by the sentence around it, the words your notebook uses (note titles, tags, people and "
        "lists) and what the last answer was about, so \"notes form last week\" is from and \"fill in the form\" "
        "stays form. When two readings stay close it answers the likelier and offers the other as a Did you mean "
        "chip; press it to ask again with that word. A word that is one of your own titles or tags is left as it is. "
        "A numeric date like 11/09 follows your locale, and a fraction is a rating only beside a rating word. "
        "The chat box, the Ask box, Quick note, the capture card, the writing desk's thoughts box and the meeting transcript underline a grammar slip as you pause (a double line); click it for the fix "
        "or Ignore this one. The Grammar check switch in a document's writing panel turns it off."
    ),
})
TOPIC_META["chat-typos"] = {"title": "How Chat reads a slip", "path": "Chat tab"}


#: Autocorrect outside the editor (Brief 94, INBOX 850): autocorrect.js.
MORE_TOPICS.append({
    "id": "autocorrect",
    "keywords": (
        "autocorrect", "auto correct", "autocorrection", "turn off autocorrect",
        "fix my typos", "it changed my word", "undo a correction", "corrected my word",
    ),
    "body": (
        "Autocorrect fixes a clear typo, such as teh, as you finish the "
        "word, and puts back a missing apostrophe (havent, ive, dont, youre and the rest "
        "become haven't, I've, don't, you're; ill, id, cant and wont only where "
        "the words around them say so), in the note boxes, the chat and Ask composers, the reminder boxes (new and edit), the Atlas help chat, the editor's ask and rewrite lines, a bookmark's title and note, memories, skill and template descriptions and the titles. "
        "The corrected word is underlined for five seconds: rest the pointer on "
        "it or click it for a small menu to keep it, put back what you typed, "
        "or edit the word (a document gets the same underline), "
        "or press Backspace or Ctrl+Z straight after to put it back, and "
        "the toast carries Undo too. A word you put back is left alone for the "
        "rest of the session, and a word in your dictionary never changes. It "
        "never runs in code, links, tags or search boxes. Turn it off in "
        "Settings, General, Writing; a document has its own switch in the editor's ... menu, and a second one for that one document. A document whose front matter sets lang to fr, de or es uses that language's list, not the English one."
    ),
    "badge": {"label": "General", "section": "general", "target": "pref-autocorrect"},
})
TOPIC_META["autocorrect"] = {"title": "Autocorrect", "path": "Settings, General, Writing", "target": "pref-autocorrect"}


#: The credits (uiset, 2026-10-11): Settings, Help, Credits, drawn from
#: frontend/credits.json, which scripts/build_credits.py writes from THIRD_PARTY.md.
MORE_TOPICS.append({
    "id": "credits",
    "keywords": (
        "credits", "open source", "libraries", "third party", "third-party",
        "attribution", "built with", "what is it built on", "licences", "licenses",
    ),
    "body": (
        "Settings, Help, Credits lists the libraries and data Tessellate is "
        "built on, each with its licence and a link to its source: the ones in "
        "the server, the ones in the app, the optional downloads and the "
        "whiteboard's shapes. Tessellate itself is AGPL-3.0."
    ),
    "badge": {"label": "Help", "section": "help", "target": "credits-fold"},
})
TOPIC_META["credits"] = {"title": "Credits and licences", "path": "Settings, Help, Credits", "target": "credits-fold"}


#: Patterns (INBOX 904 B84, the owner: "Do the patterns ever change?? What's
#: the meaning or use of them?? Can I view them"), with the line that opens.
MORE_TOPICS.append({
    "id": "patterns",
    "keywords": (
        "patterns", "pattern", "what are patterns", "times since", "weeks running", "keeps coming up",
        "patterns line", "do patterns change", "see the patterns",
        "confirmed patterns", "edit a pattern", "manage patterns", "remove a pattern",
    ),
    "body": (
        "Patterns are what your notes keep coming back to, counted from the notes "
        "themselves with no AI. Each is a subject that came up again and again (\"university "
        "came up 4 times since 16 July\"), one written about every week, a plan "
        "still open, a decision you went back on, or a busy week. They change as you write, "
        "since each is counted again whenever the dashboard draws. Press the "
        "pattern on the dashboard's line to see the notes behind it; Notes, Tidy "
        "lists every pattern whole. Is this right? beside the line has Confirm, which says it as a "
        "fact from then on, Not right, which never shows it or anything like "
        "it again, and More of this or Less of this. In Tidy, a pattern you answered keeps an Undo on its row. A plan still open also has Done: it removes your Confirm and "
        "never shows that plan again, and a later note that shares the plan's "
        "words does the same on its own. Once confirmed, that button reads Change and has Edit "
        "(your own words, or what it is about; its tag still reaches it), Not right "
        "and Remove, each with an Undo, and a plan's Done. When two confirmed cards rest on the same notes, Merge puts the other into this one and its tag still reaches it; Settings, What it knows about you lists every confirmed pattern with "
        "the day you confirmed it and its notes, to manage them in one place."
    ),
    "badge": {"label": "Dashboard", "tab": "dashboard"},
})
#: Slash commands (O6, `ai/slash.py`): written from the registry, so a command
#: added there is in this topic, `/help` and the "/" menu at once.
from tessellate.ai import slash_table  # noqa: E402  (the two topics are built beside the commands' words)

MORE_TOPICS += [slash_table.topic(), slash_table.more_topic(), slash_table.make_topic()]
TOPIC_META["slash-commands"] = {"title": "Slash commands", "path": "Chat tab, type / in the box, Commands"}
TOPIC_META["slash-commands-more"] = {"title": "More slash commands", "path": "Chat tab, type / in the box, Commands"}
TOPIC_META["slash-commands-make"] = {"title": "Commands that make things", "path": "Chat tab, type / in the box, Commands"}


TOPIC_META["patterns"] = {"title": "Patterns", "path": "The dashboard's line under the greeting, and Notes, Tidy"}


#: INBOX 1352: the quick sketch pad rebuilt as a paint pad (sketch-pad.js).
MORE_TOPICS.append({
    "id": "quick-sketch",
    "keywords": (
        "quick sketch", "sketch pad", "draw a picture", "paint", "drawing tools", "remove a custom colour", "delete a custom colour", "add a colour",
        "brush", "pencil", "eraser", "highlighter", "bucket fill", "paint bucket", "edit a sketch", "sketch page size", "sketch on a board",
        "eyedropper", "colour picker", "draw a rectangle", "draw a circle",
        "polygon", "annotate a picture", "draw on a picture", "download png",
    ),
    "body": (
        "Quick sketch (q, {keys:quickSketch}, or Sketch on the dashboard) is a paint pad. Its tools have a letter each: S select, I pick a "
        "colour, P pencil, B brush, H highlighter, E eraser, L line, A arrow, R rectangle, O ellipse, G polygon, F fill, T text, M picture "
        "(or paste or drop one). A shape is drawn corner to corner; Shift makes it a square or circle and snaps a line to 45 degrees, Alt "
        "draws it from the centre, Escape cancels it. Hold a pencil or brush still at the end of a stroke and it becomes the line, "
        "box, circle or arrow it looks like. Select takes a mark, or a box round several, to move, resize, copy, cut and paste. "
        "Press Ink or Fill, then a colour (X swaps them). Add makes a colour of your own, by eye, by its hex code or picked from "
        "the page; it is kept first under Yours, and the small x on it, or Delete, takes it off, with an Undo. [ and ] change the size. The button "
        "at the foot named for the page sets its size (landscape, portrait, square, wide), pattern (dots, grid, lines) and paper, see-through "
        "included, and puts a picture under the ink. On a narrow window colours, size and style are under one button. Ctrl and the "
        "wheel, or two fingers, zoom; 0 fits the page. Save as note keeps the sketch in a new note. To carry on with it, hover its picture in "
        "the note, press the button at its corner (or More actions in the viewer), then Draw on this picture: a sketch opens with its marks, any other picture goes under the ink, and Save to the note "
        "puts the new one in its place (Undo brings the old one back). The marks travel inside the saved picture, without anything you covered up; "
        "Download and Copy as a picture give the picture alone. More, Open on a board makes a board where each mark is an item."
    ),
    "badge": {"label": "Notes", "tab": "notes"},
})
TOPIC_META["quick-sketch"] = {"title": "Quick sketch", "path": "Notes, the sketch button; q or {keys:quickSketch} anywhere"}


#: DOCUMENTS_PLAN item 11 (OPEN F1, s9-1110): equation numbers and references.
MORE_TOPICS.append({
    "id": "equation-numbers",
    "keywords": (
        "equation number", "number an equation", "label an equation", "eqref", "ref equation",
        "refer to an equation", "cite an equation", "cross reference", "tag equation", "label{",
    ),
    "body": (
        "Type \\label{name} inside a display equation ($$ ... $$) to number it: the first "
        "labelled equation is (1), the next (2). Add \\tag{A} to choose the number yourself. "
        "\\eqref{name}, or \\ref{name}, written anywhere in the same document, shows that "
        "number in parentheses, in Live and Read view, and follows the equation if the "
        "numbers change. A name that no equation carries reads (?). Typing \\ref{ or \\eqref{ lists the labels with their numbers. A $$ or \\begin{equation} block over several lines is drawn as the formula in Live too; click it for the source. A \\begin{equation} block numbers itself in Read view, \\begin{equation*} does not."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
TOPIC_META["equation-numbers"] = {"title": "Numbering and citing equations", "path": "A document, Live or Read view"}


#: DOCUMENTS_PLAN 16: the graph block (documents-graph.js).
MORE_TOPICS.append({
    "id": "document-graph",
    "keywords": (
        "graph", "graph block", "plot", "plot a function", "y = f(x)", "function graph",
        "curve", "slider", "desmos", "axes", "```graph",
    ),
    "body": (
        "Type /graph in a document, or write a code block marked graph, to plot a function. "
        "One line is one curve: y = sin(a x), f(x) = x^2 / 10, or just x^3 - x. Up to six curves. "
        "A line such as a = 2 [0, 5] makes a slider named a, from 0 to 5, that the curves can use; "
        "add a third number for the step. x: -5..5 and y: -2 to 2 set the axes, "
        "title: Waves adds a heading, and a line starting with # is a note to yourself. "
        "Read and Live draw it as a picture; in Live, move the caret into the block (or press the pencil) "
        "to edit the text. Hover or touch the plot to read a value, drag to pan, Ctrl and the wheel or the plus and "
        "minus buttons to zoom, and the third button, or 0, to reset. A line it cannot read is listed under the plot with the reason, "
        "and the rest still draw. Nothing is run: only numbers, x, the slider names and the usual functions are understood."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
TOPIC_META["document-graph"] = {"title": "Graph a function in a document", "path": "A document, the / menu, Graph"}


#: L-documents-49: labelled and linked sections, and the sections block (documents-sections.js).
MORE_TOPICS.append({
    "id": "document-sections",
    "keywords": (
        "label a section", "link sections", "section links", "linked ideas", "local graph of a document",
        "section graph", "connect ideas", "topics in a document", "```sections", "link with a reason",
    ),
    "body": (
        "Label a section by ending its heading or paragraph with ^ and a name, such as # Method ^method "
        "(or use Link to this block in the / menu, which adds one). Link to it from another labelled section with "
        "[[#^method|the numbers come from it]]: the words after the bar are the reason, and are what the link shows. "
        "Press the link to go to that section; in Read the block is ringed where it is and the view stays Read. The Outline "
        "tab's Section links lists every link with its reason; hover a row or a graph arrow to mark both sections, press a row "
        "to select them. Type /section graph, or write a code block marked sections, to draw the labelled "
        "sections as boxes and the links as arrows with their reasons; press a box to go to it. A title: line in the "
        "block is its caption. A link to a name that is not in the document is listed and not drawn."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
TOPIC_META["document-sections"] = {"title": "Label, link and graph a document's sections", "path": "A document, the / menu, Section graph"}


#: DOCUMENTS_PLAN gap row 6: the base block (documents-base.js), a table, board or calendar of notes by property.
MORE_TOPICS.append({
    "id": "document-base",
    "keywords": (
        "base", "notes table", "database view", "table of notes", "properties table", "query notes",
        "```base", "bases", "obsidian bases",
    ),
    "body": (
        "Type /notes table in a document, or write a code block marked base, to list the notes that share a property. "
        "type: Book lists the notes whose properties say type: Book. where: status = read narrows it (any number of "
        "these, all must hold; a list property matches any of its values). columns: author, rating chooses what to show, "
        "sort: rating desc orders it (numbers and dates sort as such), and limit: 50 caps the rows at 300. "
        "The first column is the note's name: press it to open the note. Table, Board and Calendar on the block "
        "switch the view and are kept in a view: line. A board groups by group: status (a select or a list such as tags); drag "
        "a card to another column, or use its menu, to change that property in the note. A calendar places notes by date: due. "
        "Private notes never appear."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
TOPIC_META["document-base"] = {"title": "A table, board or calendar of notes", "path": "A document, the / menu, Notes table"}


#: L-documents-43: the query block (documents-base.js), a saved search kept live in a document.
MORE_TOPICS.append({
    "id": "document-query",
    "keywords": (
        "query block", "saved search in a document", "live search", "search results in a document", "```query",
        "saved search block", "live list of notes",
    ),
    "body": (
        "Type /saved search in a document, or write a code block marked query, to keep a search's results as a list "
        "in the page. Write the name of one of your saved searches (saved: Reading list), or search: and the words or "
        "operators to look for, and limit: 20 to show more or fewer (50 at most). The list shows notes and documents; "
        "press a title to open it. It reads again each time the document saves, and the refresh button reads it on demand."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
TOPIC_META["document-query"] = {"title": "A saved search in a document", "path": "A document, the / menu, Saved search"}


#: OPEN W18 (s9-1110): the diagram's line shape, spacing and page menu.
MORE_TOPICS.append({
    "id": "diagram-lines",
    "keywords": (
        "curved arrows", "straight arrows", "stepped arrows", "arrow lines", "line shape",
        "diagram spacing", "compact spacing", "roomy spacing", "diagram page menu", "diagram minimap", "diagram overview",
        "expand a diagram", "full screen diagram",
    ),
    "body": (
        "A flowchart's ... menu sets how arrows are drawn (Lines: Straight, Curved, Stepped) "
        "and how far apart the blocks sit (Spacing: Compact, Roomy); the chosen row is ticked and pressing it again goes back to the usual. Both are kept in the diagram's own text as front matter and Undo "
        "takes them back; the picture is then drawn by the dagre layout. Wrap long lines, under Look in the ... menu or by the Wrap button beside Source, folds long Source lines onto the next row and hides their numbers. A diagram's page "
        "menu keeps Download or print, Connections and History, and leaves out the "
        "writing switches, Read aloud and Extract notes. Export, beside Picture, List and "
        "Source, saves it as a PNG or an SVG, or copies it as a picture, as Mermaid or as SVG. "
        "A picture larger than its pane (zoomed in, or a big diagram at Fit) shows a small overview in "
        "its lower left corner: press or drag it to move the picture. A phone pans by finger instead. "
        "Expand, at the end of the toolbar of a diagram in a document, opens it full screen with the same saving; Collapse or Escape returns to the document where you left it."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
TOPIC_META["diagram-lines"] = {"title": "Arrow lines, spacing, the page menu and the overview of a diagram", "path": "A diagram document, the ... menu"}


MORE_TOPICS.append({
    "id": "diagram-styling",
    "keywords": (
        "diagram markdown text", "sequence autonumber", "sequence box", "create participant", "destroy participant", "diagram line break", "group direction", "subgraph direction", "diagram class", "classdef", "diagram link", "click link in diagram", "diagram class shorthand", "diagram icon", "animate an arrow", "arrow animation", "diagram bold name", "br in a diagram",
    ),
    "body": (
        "A block's menu has Markdown text, which draws bold (two asterisks each side) and italic (one) in its name; write <br/> in a name for a line break. "
        "A group's menu has Direction: its blocks flow that way inside it (Mermaid ignores it when a block in the group is joined to one outside). "
        "A block's menu also has Class (a name; a new one gets a pale blue look, written as a classDef line you can edit in Source) and Link (an https address or [[a note]]); Open link follows it. "
        "In a document, a block with a link is a button on the picture: it opens the link the same way. A callback or javascript: click line stays a locked line. "
        "Name:::class after a block is read as its class. A node written with @{ icon: ... } is drawn with its label and its line is kept as written: no icon pack is bundled, so the icon itself is not drawn. "
        "An arrow's menu has Animation (still, moving, slowly or quickly), written as e1@--> and an e1@{ animate: true } line; the picture holds still when motion is reduced. Mermaid has no setting for where an arrow's label sits. "
        "On a sequence diagram, a participant's menu has Box (a named frame round it) and Number the messages; a message's menu has Lifetime (it creates or destroys a participant); a highlight block has Colour."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
TOPIC_META["diagram-styling"] = {"title": "Names, groups and styles of a diagram's blocks", "path": "A diagram document, Blocks, a block's menu"}


#: DOCUMENTS_PLAN 16: the guided equation editor (math-editor.js).
MORE_TOPICS.append({
    "id": "equation-editor",
    "keywords": (
        "equation", "equations", "equation editor", "write an equation",
        "maths", "math", "formula", "fraction", "square root", "greek letter",
        "symbol", "integral", "matrix", "latex", "tex", "alt+=", "alt equals",
        "common formulas", "quadratic formula", "arrows", "relations", "sets and logic",
    ),
    "body": (
        "The equation editor is the Equation tab of Calculator and equations "
        "(see that topic). It opens from /equation in a note, a document, a "
        "board's text or the Chat box, from a document's Insert menu, or with "
        "Alt+= there and in the Ask box, or {keys:palette}, Insert equation, each over "
        "the box you were in; {keys:palette}, Calculator and equations opens the same "
        "dialog on Sum, and the shortcuts list has it under Tools. The equation is drawn as it will read, with "
        "dotted boxes where things go: click a box to fill it, Tab goes to the "
        "next one and the arrows move through the equation. Backspace in an "
        "empty box selects its whole structure, and a second removes it. Type it plainly: "
        "a/b makes a fraction, ^ and _ a power or a subscript, and LaTeX such "
        "as \\frac or \\alpha turns into the symbol as you type it. The "
        "palette inserts the structures Word offers (fraction, script, "
        "radical, integral, large operator, bracket, function, accent, limit "
        "and log, operator, matrix), braces and labelled arrows, common formulas and symbols: Greek in "
        "lower and upper case, operators, relations, arrows, sets and logic, "
        "calculus and function names; a selection goes into the first box. The "
        "LaTeX button shows the same equation as raw TeX to edit directly, and "
        "the two stay in step. A row of groups above the palette jumps to one "
        "and marks the one in view; Pin, then a tile, makes it a favourite at "
        "the top, and Recent the last ones. A drawn equation in a note or a document is "
        "edited where it stands: click it, Enter or a click outside keeps the "
        "change as one undo step, Escape leaves it as it was. Inline sits in "
        "the sentence, Display on its own line; Ctrl+Enter inserts, and with no "
        "box behind the dialog Insert is off and Copy copies the equation. An "
        "equation made of numbers shows its value under the field. It writes "
        "TeX between dollar signs, so the note stays plain text. On a touch screen the field offers its own keyboard."
    ),
    "badge": {"label": "Library", "tab": "library"},
})
TOPIC_META["equation-editor"] = {"title": "Equation editor", "path": "Calculator and equations, Equation tab; type /equation, or Alt+=, in a note, a document, a board's text or Chat"}


#: DOCUMENTS_PLAN 26 (decision 82): a block shown in two documents, edited in either (documents-synced.js).
MORE_TOPICS.append({
    "id": "document-synced",
    "keywords": (
        "synced block", "synced blocks", "transclusion", "transclude", "embed a paragraph", "block embed",
        "link to this block", "edit an embedded block", "same paragraph in two documents", "![[",
    ),
    "body": (
        "A paragraph can live in one document and be shown in others. In its own document, put the caret in it and "
        "choose Copy as synced block in the / menu (or Link to this block for a plain link): it gets a short id at the "
        "end of its last line and ![[Document title#^the-id]] is copied. In another document paste it, or choose Paste "
        "synced block, and the paragraph appears there as text you can press to edit; the line under it names where it "
        "comes from (press that to open the document). Save writes it into the document it lives in, so there is only "
        "ever one copy, every other place that shows it follows at once (in other open windows too), and that "
        "document's History has the change. In the paragraph's own document, a small pencil with a number appears where "
        "the id is hidden when other documents or notes show it: it opens the same box, and Save changes the text you "
        "are writing. Other edits to a document in the meantime stay; if the paragraph itself was changed somewhere "
        "else, Save is refused and your text stays in the box. A paragraph is one block: a blank line in it is not "
        "allowed, and an empty one cannot be saved."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
TOPIC_META["document-synced"] = {"title": "A paragraph shown in two documents", "path": "A document, the / menu, Copy as synced block"}

#: DOCUMENTS_PLAN D14 (L-documents-44): sub-pages, the Library's tree and the head's breadcrumb (documents-subpages.js).
MORE_TOPICS.append({
    "id": "document-subpages",
    "keywords": (
        "sub-page", "sub-pages", "subpage", "child page", "nested pages", "page tree", "move under",
        "new sub-page", "parent document", "breadcrumb", "/subpage", "duplicate document", "copy a document",
    ),
    "body": (
        "A document can sit under another one. In the Library's Documents list, a document's ... menu has Duplicate "
        "(a copy beside it, \"(copy)\" on its title), New sub-page "
        "(a document under it, opened at once) and Move under (pick the document to put it under; "
        "Move to the top level takes it out again). In a document, type /subpage: it makes a sub-page and puts a link to it where you "
        "typed. A document with sub-pages has a small arrow before it in the list: press it to show or hide the pages "
        "under it (the list starts with them hidden, and remembers which you opened). A search shows its matches as a "
        "flat list. At the top of a sub-page, its parents are shown after Documents: press one to open it (on a phone the "
        "nearest parent shows on a line under the title, and its ... menu lists them all). A page cannot "
        "go under itself or one of its own sub-pages, and Move under does not list them. Sub-pages stay under their "
        "parents when two computers sync. Deleting a document moves its sub-pages to the bin with it, and "
        "restoring it brings them back; deleting it for good leaves its sub-pages at the top level. Each move and each "
        "new sub-page can be undone."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
TOPIC_META["document-subpages"] = {"title": "Sub-pages", "path": "Library tab, Documents, a document's ... menu, New sub-page or Move under; type /subpage in a document"}

#: DOCUMENTS_PLAN 26, gap row 10: a board shown in a document is edited from it (documents-board.js).
MORE_TOPICS.append({
    "id": "document-board",
    "keywords": (
        "board in a document", "embed a board", "edit a board here", "whiteboard in a document", "mind map in a document",
        "![[board", "![[map", "edit here", "canvas block", "edit in place", "show live", "board window",
    ),
    "body": (
        "A whiteboard or a mind map can sit in a document as a card: choose Board or mind map in the / menu, or write "
        "![[board:12]] with the board's number. Press the card to open the board in the Library, or press Edit "
        "here under it to change the board without leaving the document. The board opens in a dialog over the document "
        "with its own toolbar, and its changes are saved as you make them, as on the Library page. Press the X, or "
        "Escape when the board has nothing of its own to cancel (a menu, a selection, full screen), to close the panel: "
        "the card shows the board as it now is and the Edit here button has the focus again. The Library keeps one board "
        "window, so while the panel is open the board is in it and not in the Library; closing puts the Library back as it "
        "was, on the board it had open or on its list of boards. Edit in place, beside Edit here, opens the board in the "
        "document itself with the board's own tools, saved as you make each change. Each card has its own board, so two "
        "cards keep their own zoom, selection and undo, and two cards of one board show each other's edits. Typing there "
        "never goes into the document's undo; Escape returns to the button, and pressing Edit in place again closes it. "
        "If the board's tools cannot load, the card shows the board to read instead: zoom and pan it with the corner "
        "buttons, Ctrl and the wheel or plus and minus, and press Refresh to read it again. The other way: a board's Board menu, Write as a document, "
        "makes a draft with a heading for each frame and a paragraph for each sticky, text box or note card in it."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
TOPIC_META["document-board"] = {"title": "A board shown in a document", "path": "A document, a board card, Edit here or Edit in place"}

#: WHITEBOARD_PLAN, wbformat2: the board's own format options, one topic that grows with each row.
MORE_TOPICS.append({
    "id": "board-format-options",
    "keywords": (
        "picture border", "image border", "border on a picture", "outline a picture",
        "grid size", "grid colour", "grid color", "change the grid", "board options",
        "rulers", "show rulers", "units", "millimetres", "inches", "centimetres", "points", "png resolution", "png dpi", "include a copy of the diagram", "reopen a png", "html export", "export as a web page", "paper size", "page size", "landscape", "A3", "Legal", "custom paper", "alignment guides", "turn off guides", "page view", "page frames", "default shadow", "shadow for new shapes",
    ),
    "body": (
        "Picture border: select a picture, then under Border in the Format panel set a Width in pixels and pick its Colour; "
        "an empty width takes the border off. The border is drawn inside the picture's edge, follows its rounded corners, "
        "and is kept in SVG, PNG and PDF exports and in a .drawio file (as imageBorder and strokeWidth). "
        "Board options: with nothing selected, the Format panel shows the board's own: twelve named board styles, Grid and Page. Grid size (4 to 200 pixels whatever the units, empty is 24) "
        "and Grid colour belong to this board; Snap to grid, Shift with the arrow keys and the drawn grid all use that size. "
        "Three switches are kept on the board: Guides (the alignment lines while you drag, on by default), "
        "Page view (dashed frames for the printed pages, drawn under the cards) and Shadow (new shapes and text boxes start with a shadow). "
        "Paper and Direction (A4, A3, Letter, Legal or a custom size in millimetres; portrait or landscape) set the page frames and are where a PDF export starts. "
        "Export: PNG adds Border (space round the picture), Resolution (72, 96, 150 or 300 dots per inch, written into the file) and "
        "Include a copy of the diagram, which puts the board inside the PNG so Insert, Diagram can open it again; HTML saves one web page "
        "of the board that opens offline in any browser, with scroll to zoom and drag to pan. "
        "Rulers and units: View, Rulers shows a ruler along the top and down the left that follows pan and zoom; Units under Grid "
        "(pixels, millimetres, centimetres, inches or points, 96 pixels to the inch) sets what the rulers and the Format panel's position and size fields show."
    ),
    "badge": {"label": "Whiteboard", "tab": "library"},
})
TOPIC_META["board-format-options"] = {"title": "Board format options", "path": "Whiteboard, Format panel"}
TOPIC_META["code-lint"] = {"title": "Lint warnings in a code file", "path": "A .js, .ts or .py file in the Library; Settings, Packages for Ruff"}
TOPIC_META["diagram-chart-kinds"] = {"title": "Blocks for Gantt, pie, state, class and ER diagrams", "path": "A diagram document, Blocks"}
TOPIC_META["ask-runs"] = {"title": "Asking about your runs", "path": "Chat"}
