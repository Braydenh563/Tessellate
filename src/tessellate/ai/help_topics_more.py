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

from tessellate.core import runtable
from tessellate.ai.help_topics_more_canvas import CANVAS_META, CANVAS_TOPICS
from tessellate.ai.help_topics_more_front import FRONT_TOPICS
from tessellate.ai.help_topics_more_gaps import GAPS_META, GAPS_TOPICS
from tessellate.ai.help_topics_more_mid import MID_TOPICS
from tessellate.ai.help_topics_pages import PAGE_TOPICS
from tessellate.ai.help_topics_pages_meta import PAGE_AFTER, PAGE_META
from tessellate.core import hotkey, names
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
            "Dictation model size runs from Tiny (fastest) to Medium (most accurate).\n"
            "## Dictation\n- A size says if it is on this computer; otherwise it downloads when you first dictate.\n"
            "- Choosing it asks first, nothing downloads until then, and Remove this size frees the disk.\n"
            "- Skip silence before transcribing (on) stops Whisper writing words into the quiet.\n"
            "- Dictation language skips the guess; Words to expect lists names and terms to spell your way.\n"
            "## Other models\n- {name:searchModels} lists the built-in models: one comes with the app, the rest are downloaded once and kept; which one search uses is chosen in Settings, Search and index.\n"
            "- LanguageTool, a second grammar checker ({size:languagetool}), needs Java already installed and runs only while you write."
        ),
        "badge": {"label": "Packages", "section": "extras"},
    },
    {
        "id": "answer-offers",
        "keywords": (
            "offer", "offers", "remind you to", "save it as a checklist", "gather them",
            "track in a table", "typing yes", "no thanks", "tell chat", "update an older note", "something changed", "story over many notes", "counting chart",
        ),
        "body": (
            "An answer from your notes can end with one offer as a link.\n"
            "## The offers\n- Remind you to..., Save it as a checklist note, or Start a list of films to watch next.\n"
            "- Note the first as your pick, Gather them into one note, or Track your lifts in a table.\n"
            "- Press it and it is done, with Undo.\n"
            "- In Chat, a yes in any words does the same (yeah sure, go on); no thanks drops it.\n"
            "- Change it as you say yes: \"yes but call it Pottery\", or name the choice: \"the second one\".\n"
            "- Tell Chat something new and it names the note it changes: update that one, or save a new one linked to it.\n"
            "## Stories, counts and finding\n- A story over many notes says how many it read (That tells five of the twelve).\n"
            "- Ask for a month or a tag to see the rest.\n"
            "- A counting question in Ask (how many notes per category this month) also gets a chart.\n"
            "- It has its numbers, Save as PNG (with its title, values and key) and Statistics, which opens every count of your notebook.\n"
            "- In Find anything, \"when does my passport expire?\" gets a one-line answer above the results.\n"
            "- A button there opens the note."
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
            "A document is checked as English unless its properties set a language (a lang key, such as fr).\n"
            "## Set a language\n- The Dictionary sheet's This document's language row writes it.\n"
            "- en-GB or en-US picks British or American spelling for that document alone.\n"
            "- French, German and Spanish each have a spelling pack in Settings, Packages.\n"
            "- Spelling stays on this computer. Such a document's Suggestions panel also has an Install button.\n"
            "- Once installed, spelling is checked in that language and grammar stays English.\n"
            "- Add a word to the dictionary as usual to stop it being flagged.\n"
            "## Japanese and Chinese\n- Japanese and Chinese are not spell checked and have no pack.\n"
            "- They are not written in words split by spaces.\n"
            "- The browser counts their words itself, so a long-sentence check reads them by word."
        ),
        "badge": {"label": "Packages", "section": "extras"},
    },
    {
        "id": "import-export",
        "keywords": (
            "import markdown", "import a folder", "import a pdf", "import word",
            "import as a document", "slide deck", "merge duplicates", "tidy up duplicates", "full backup", "mmenc", "seal a backup",
            "export csv", "export json", "exports folder", "one note from a backup", "look inside a backup", "bring a note back", "old version from a backup", "zip", "import a zip", "import my export",
        ),
        "body": (
            "Settings, Import & export.\n## Export\n- Export notes only as JSON, CSV or Markdown.\n"
            "- Export full backup saves database, media and files as one .zip, or a .mmenc with a password.\n"
            "- Restore from a file, under Backups, replaces the notebook after a safety snapshot.\n"
            "- Open exports folder and Save exports to set where files land.\n"
            "## Import notes\n- Import notes takes markdown files, a .zip or folder, or PDF, Word or slide files (once installed).\n"
            "- A PDF, Word file or deck gives one note per chapter or slide.\n"
            "- A .zip the app wrote reads back and Obsidian frontmatter is understood; a preview unticks.\n"
            "- Stop keeps what is in.\n- The same group brings notes in from another app.\n"
            "- Whole file: Library, Documents, more menu, Import a file as a document; repeats say so.\n"
            "- A document's zip does too.\n"
            "- Tidy up duplicates finds notes that say much the same thing, no AI needed; merging keeps every tag, bins the rest.\n"
            "## Backups\n- Backups: Back up now, and how many to keep; one is also taken each day while the app is in use.\n"
            "- Each holds notes and documents with their pictures, files and recordings (each stored once).\n"
            "## Restore\n- Restore first says what comes back, and takes a snapshot, so it can be undone.\n- Look inside, in a row's menu, searches it, reads a thing whole and brings it back.\n"
            "## Schedule and rows\n- A line above the List gives the schedule, last run, whether it worked and when the next is due.\n"
            "- The Dashboard's Backups card (add it from Customise, Widgets) shows both, with Backup settings.\n"
            "- In the desktop app, Also copy each backup to sends a second copy to a folder you choose, such as an external drive (it asks once on first run).\n"
            "- A notice says when the daily one keeps failing and the last good one is over three days old.\n"
            "- Each backup row says when, marks the newest Latest and says what made it, its size, how many files it holds and whether it was checked.\n"
            "- {name:refreshFiles}, under Clear and forget, reloads the app with fresh files and never touches your notes."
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
            "Reset changed settings, and move your settings between computers.\n"
            "## Reset\n- A changed setting shows a bar at its left edge and a reset button that puts back that one.\n"
            "- Reset N changes, in the section's title bar, lists every changed setting in that section.\n"
            "- A reset that changes more than one thing, here or anywhere, lists them first: untick what you want to keep.\n"
            "- Performance mode, Text size, Density, Zoom and the companion's size stay on each device: a small screen (On this device) marks them.\n"
            "- A phone and a computer each have their own zoom. Colours, fonts and the rest follow you to every browser.\n"
            "## Move your settings\n- They are in Settings, Import & export, Export your data.\n"
            "- On its Your settings row, Export settings saves every setting as one .json file, with no notes in it.\n"
            "- Import settings applies what it can, adds skills, personas and templates by name, says what it skipped, and offers Undo.\n"
            "- The file's skills, personas and templates win a name clash.\n"
            "- The time zone, the exports folder and one-time notices stay with the computer."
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
            "Settings, Logs shows what happened, for when something did not work.\n"
            "## Read the log\n- Filter by source and level, follow new lines, copy or clear them.\n"
            "- The log updates live; press the live badge to pause and again to carry on.\n"
            "- Filter by text, switch list or terminal view, or narrow with the three dots.\n"
            "- A filter only hides records, never deletes them: Show them clears the filters, scrolling up draws older ones and the circular arrow reads the log again now.\n"
            "- The ? beside the three dots in its bar says what each control does.\n"
            "## Report a problem\n- The support bundle zips the log, settings and status; Email it opens a message to attach it.\n"
            "- In the Logs bar's three dots, Copy diagnostics or Save diagnostics as file.\n"
            "- Or run Copy diagnostics from the palette, and paste it into a message.\n"
            "- It is one plain-text report of lag and cause, errors, slow requests and notebook size, no note text.\n"
            "- If the Windows window will not snap, filter Logs by app window and snap again."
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
            "Find anything ({keys:findAnything}, or the magnifying glass in the status bar, at the top on a phone) finds notes, everything else you keep, and actions. {keys:palette} opens this same box.\n"
            "## What it finds\n- Notes, boards, mind maps, diagrams, documents, code, files, links, reminders, goals and chats.\n"
            "- Pictures by caption or text, and recordings by what was said.\n"
            "- It also finds meetings, flashcard and quiz sets, spaces, saved searches and templates.\n"
            "- Commands come after your things, under Do, so \"dark\" shows Toggle light/dark.\n"
            "- A place named in full (graph, reminders) comes first, under Go to.\n"
            "- Plain words (note: buy clay, new meeting with Sam) add a matching Do it row.\n"
            "- The Notes sidebar's \"Search everything\" field opens this box on Enter, with your words.\n"
            "## Keys and results\n- Enter opens the top result (a chat at the turn with your words), arrows move, Esc closes.\n"
            "- The star keeps the search as a row under Saved searches in the Notes sidebar; rename a tag, category, space or group and it follows.\n"
            "- Sort has Best match, Group by category, Newest first and Oldest first.\n"
            "- Its '?' lists the typed filters.\n"
            "- Kinds your words found come first with counts, on one line. More holds the rest.\n"
            "## Why a result is there\n- The words found are marked in it, and a related word that found it is named.\n"
            "- When a date is what found nothing, it says so and offers the same words at any date.\n"
            "## Suggestions\n- It suggests recent searches, then titles, tags and categories. Tab or Right takes the grey one.\n"
            "- Settings, Search and index, Search boxes turns that off.\n"
            "## Ask instead\n- {keys:palette} opens this same box. Start with > to see commands only.\n"
            "- Chat and Ask find the same from a sentence, such as find the Signup flow diagram or find my saved graph view Weekly.\n"
            "- So does how many images do I have. Each find has an Open button, and a picture or file shows as a card.\n"
            "- They list notes holding a table, checklist, picture, code or link, and say when something was edited (how many times did I edit it)."
        ),
        "badge": {"label": "Keyboard shortcuts", "section": "shortcuts"},
    },
    {
        "id": "background-art",
        "keywords": (
            "animated background", "background animation", "moving background", "wallpaper", "background style", "fireflies",
            "rain background", "lightest background", "background cost", "wander", "drift", "contour lines", "raked sand", "marbled paper", "marbling", "pen strokes", "paused background", "screensaver as a background", "lake background", "shuffle backgrounds", "rotate backgrounds",
        ),
        "body": (
            "Settings, Appearance, Animated background: Style has three groups of cards, lightest first in each.\n"
            "## Choose\n- Each card has a preview and its cost, Light, Medium or Heavy. Picking one turns the background on.\n"
            "- Wander draws pen strokes that walk and fade; Drift is slow colour noise.\n- Contour lines is a map whose hills move, Raked sand a stone garden being raked, Marbled paper inks on water.\n- Nearly still ones, such as Clock faces, are drawn once a minute or less. Places, such as the lake, use the most power.\n"
            "- Shuffle backgrounds shows another each time the app opens, every 15 minutes, each hour or each day, from the ones you tick. Next background moves on now.\n"
            "- View background, or {keys:viewBackground}, hides all but the bottom bar. Exit, any key or a press brings the app back.\n"
            "- Draw another gives a new picture, Use as screensaver takes it there, and Reset to default undoes it all.\n"
            "## Tune\n- A place also has its hour, weather, season, colours and pace, and Clock faces has the face.\n"
            "- Lean with the mouse moves near things more than far ones.\n- Movement sets how much it moves, Intensity how strong it is, and Page background in Colour the colour under it.\n"
            "- Paused for 20 seconds (hidden window, idle, covered), it becomes a picture of itself until you come back.\n"
            "- Performance mode, Battery-efficient mode and Motion off all stop it."
        ),
        "badge": {"label": "Animated background", "section": "appearance", "target": "bg-style-row"},
    },
    {
        "id": "constellation",
        "keywords": (
            "constellation", "notebook constellation", "larger constellation", "star map of my notes", "watch it grow", "night sky", "sky of my notes",
        ),
        "body": (
            "The dashboard's Notebook constellation draws your notes as a night sky.\n"
            "## Read the sky\n- A star is a note, bigger the longer, brighter the newer, and this week's has a ring.\n"
            "- A line is a link, and a faint thread one between categories.\n"
            "- Categories that share more links stand nearer, and one with more notes is larger.\n"
            "- Dust in a category is its older notes, past the 24 the card draws as stars.\n"
            "- Point at a star for its name (12 or fewer are all named), press to open the note, press a category to look closer.\n"
            "- The line under the sky says how many notes are new this week and names the newest.\n"
            "- It appears once three notes are written and one is filed in a category.\n"
            "## Larger view\n- In Larger view a press reads the note beside the sky, sketches, pictures and files too.\n"
            "- Its linked notes are listed under it. Follow one, and Back returns to where you were.\n"
            "- The arrows step through its category, or what you searched for.\n"
            "- Press the star again, or Open note, to open it. The app's Back returns to the sky at that note.\n"
            "## Move in the larger view\n- Drag to move the sky. Scroll, pinch or the buttons zoom, and Fit (0) shows all of it.\n"
            "- Press a category to look closer: Whole sky goes back, Show in Notes lists its notes.\n"
            "- Key says what the stars and lines mean.\n"
            "- Find a note (or your search key) lights the stars with that name, and Enter reads the next one. Its x or Fit ends the search.\n"
            "- The slider shows past days (Today comes back). Watch it grow fills the sky; each category counts that day.\n"
            "- The most linked and the newest notes are named, and more as you look closer. Escape leaves a category.\n"
            "- The menu beside its title and the card's have {name:rearrange} and Save PNG.\n"
            "- Arrows walk the stars, with Shift they move the sky, Enter opens (here, reads), Space looks closer and Escape goes back a step."
        ),
        "badge": {"label": "Dashboard", "tab": "dashboard"},
    },
    {
        "id": "themes",
        "keywords": (
            "save a theme", "my own theme", "custom css", "text size",
            "corner rounding", "zoom level", "colour scheme", "color scheme",
            "build a scheme", "border style", "shadow", "interface animations",
        ),
        "body": (
            "A theme sets the whole look in one go, and what you change by hand afterwards wins.\n"
            "## Themes\n- Settings, Appearance shows your look, Mode and six suggestions. One press changes the app; Undo puts it back.\n"
            "- All looks lists every theme; chips list Calm, Warm, Cool, Vivid or High contrast ones.\n"
            "- To try a look first, press the eye on its card, then Apply or Cancel.\n"
            "- Random theme picks one; you can save your own.\n"
            "- Export look and Import look move one as JSON. Save as picture makes one Import look reads back.\n"
            "## Colour\n- It has Palette, Accent colour or a custom one, Accent per tab and Page background.\n"
            "- Dark mode palette gives dark mode its own.\n"
            "- Change colours follows the time of day or the season.\n"
            "- Build a scheme makes your own palette, Yours, from a colour, a picture or words (rainy library).\n"
            "- Hint, Tinted or Deep is how much of it the page carries.\n"
            "- Page material adds a faint texture.\n"
            "- Mix palette, accent and density picks those three at random, with Undo.\n"
            "- {keys:toggleTheme} switches light and dark from anywhere.\n"
            "## Type and layout\n- The app's text size: Settings, Appearance, Text & layout, Text size. A document has its own.\n- Font: System, Serif, Literata, Mono, Arial, Readable, Lexend or OpenDyslexic.\n"
            "- Also Density, Line spacing, Line width, Corner rounding, Zoom, Border style and Shadow intensity.\n"
            "- Note text has a face of its own, and so has Code (Courier New).\n"
            "- Text size, Density and Zoom carry a small screen: On this device only. Colours and fonts follow you. A change to a look offers Undo.\n"
            "## Effects\n- Effects & accessibility has Performance mode and Progress indicators; Glass picks a kind first; Fine tune has Opacity, Blur and Shine.\n"
            "- It also has Motion (Follow the system, Always on or Off) and Interface animations with Reveal replies.\n"
            "- Reveal replies covers replies no model wrote.\n"
            "- Motion off stills Atlas, the background art, the Graph and the whiteboard.\n"
            "- Advanced has Custom CSS.\n"
            "- Custom CSS lays on top; clearing the box undoes it."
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
            "Tessellate is a notebook on your own computer, where a local AI files your notes and answers questions about them.\n"
            "## The seven tabs\n- It has seven tabs along the top.\n"
            "- Dashboard: your day at a glance and quick actions.\n"
            "- Notes: capture, and your notes list.\n"
            "- Chat: ask questions, and let the agent act on your notes.\n"
            "- Graph: how notes connect.\n"
            "- Library: documents, whiteboards, mind maps, files and everything else in one place.\n"
            "- Timeline: everything by date.\n"
            "- Reminders: what is due.\n"
            "## Get around\n- Settings (the gear, or {keys:settings}) holds the rest. Atlas the guide (this chat) answers how-to questions from any tab.\n"
            "- Press t then a letter to jump between tabs, also from an empty Chat or Ask box.\n"
            "- There, o opens the OCR workspace, y the tray, w a new note, f Find anything and k the calculator.\n"
            "- Settings, Help starts the guided tour."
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
            "On a phone the tabs are a bar along the bottom: the first four in your tab order, then More. Dashboard is captioned Home under 480 pixels wide.\n"
            "## The More sheet\n- More opens a sheet with the other tabs first.\n"
            "- Then come Ask the agent, Commands, Guide, Agent activity while the agent runs, and Settings.\n"
            "- More is lit while one of its pages is showing, and carries the count of reminders due.\n"
            "## The top of a page\n- A page's filters, sort and extra buttons are in the ... beside its title.\n"
            "## Moving around\n- Press the tab you are on again to go back to the top of its page.\n"
            "- The bar shrinks to icons while you scroll down and gets its words back on the way up.\n"
            "- The app menu (the three dots at the top right) holds Forward, Recent places, Redo and Find.\n"
            "- It also has light or dark, the Settings window, Lock and Quit. Back and Undo sit in the top bar."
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
            "Settings opens from the gear in the top bar or {keys:settings}.\n"
            "## What is where\n- Everyday: General, Appearance, Keyboard shortcuts and Profile.\n"
            "- Notebook: Filing and pictures, Search and index, Templates, and Import & export. AI: Models, Personas, Skills, Tools it can use, What it knows about you and Web search.\n"
            "- Then Privacy and security (Account & security, Privacy), System (Packages, Background tasks, Logs), and Help and About.\n"
            "## Find a setting\n- The search box at the top finds a setting by any word in it or what it does, and lists matches to open.\n"
            "- Words with the same meaning work too (\"night\" finds the theme, \"battery\" the battery-efficient mode), and typos like \"chnage pasword\".\n"
            "- With a search model on (Settings, Search and index), up to three more found by meaning follow under Close in meaning.\n"
            "## Ask to change it\n- In Chat, Ask or the popup, say turn off spell check, turn on grammar check or turn off the night run.\n"
            "- Or make the text bigger, set text size to large, hide the companion, be more brief, or change my persona to Coach.\n"
            "- A card names the setting, and Undo puts it back.\n"
            "## Moving around\n- On a phone the list is one picker beside the search box.\n"
            "- A heading folds a section with three or more groups. Press it, or its ? at the right end, to open it.\n"
            "- Those sections have a row of jump buttons at the top that stays in view (icons on a phone, hold one for its name).\n"
            "- Expand all sits at its end (Collapse all once every group is open), with Peek and Pop out on Appearance.\n"
            "- A first group that is the only one open has no heading: its jump button names it.\n- On Appearance, Peek, Pop out and Expand all are icons (hover for the name)."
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
            "Settings, Account & security. Passwords, other devices, idle locking and recovery are all set here.\n"
            "## Signing in and devices\n- Signing in and locking: ask for a password when the app opens (private notes and other devices always ask).\n"
            "- Other devices lets a phone or computer on your network in, always with your password.\n"
            "- It uses https at the address shown there, only on trusted networks (the wifi icon, {keys:lanPanel}).\n"
            "- Ask before a new device signs in holds one until you Allow; Allowed devices have Remove.\n"
            "- Loosening needs your password.\n"
            "- The first visit warns the certificate is not trusted; compare its SHA-256 fingerprint first.\n"
            "- Trust this certificate on your phone installs it once; Regenerate certificate makes a new one.\n"
            "- Also allow plain http is off: on, anyone on the Wi-Fi can read your password and sign-in cookies.\n"
            "## Sessions and keys\n- Sessions: Auto-lock when idle, from 5 minutes to 12 hours, and Lock everywhere now; the lock in the top bar locks at once.\n"
            "- Re-encrypt private notes makes a new key and moves every private note onto it.\n"
            "- An old backup stops opening them, and every other session is signed out.\n"
            "- Recovery key: Make a recovery key or Replace it asks your password and shows a key once.\n"
            "- Keep it away from this computer; the old one stops working.\n"
            "## Forgot your password?\n- Forgot your password? works on the lock screen, on this computer only.\n"
            "- The recovery key and a new password keep private notes and give you a new key.\n"
            "- I don't have it asks for a six-digit code printed in the terminal or log, ten minutes, one use.\n"
            "- It resets like python -m tessellate --reset-password and turns other devices off.\n"
            "- It keeps ordinary notes, documents, boards and settings; private notes stay sealed for good."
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
            "Settings, Models, {name:testModels} runs your installed models on your own notes and recommends one.\n"
            "## Run it\n- Tick the models to compare and press Run the test.\n"
            "- Each files a sample of notes you filed, and calls a search tool five times.\n"
            "- It also answers a question about each note from three notes shown to it.\n"
            "- It needs at least six filed notes and runs entirely on this computer.\n"
            "- Forty notes over two models takes from a few minutes up to its half-hour limit.\n"
            "- At the time limit it compares the models on the notes all of them finished.\n"
            "- Stop, here or in Activity, ends a run; a stopped run makes no recommendation.\n"
            "- Untick Allow the test, at the top of {name:testModels}, to turn testing off.\n"
            "## Read the result\n- Each row shows Filing, Answers and Tools percentages.\n"
            "- It also shows how long an answer took and how many tokens (pieces of words) it used.\n"
            "- It lists the first few misses, so you can check the recommendation.\n"
            "- Filing is right when it picks your category; an answer is right when it names the source note.\n"
            "- Use this one makes that model answer in chat.\n"
            "- Settings, Models later suggests the winner with scores: Use this one switches, Not now leaves it.\n"
            "- If the stored chat model is not installed, first launch picks the largest one that is.\n"
            "- It says once which chat, background and picture models it chose, with Change to open Settings, Models."
        ),
        "badge": {"label": "{name:testModels}", "section": "models", "target": "bench-box"},
    },
    {
        "id": "margin-reader",
        "keywords": (
            "margin reader", "margin", "notes beside my writing", "related notes while writing",
            "did I write this before", "contradiction while writing", "second reader", "earlier notes while I write",
        ),
        "body": (
            "The margin reader shows earlier notes that bear on what you are writing, quietly beside it, in documents and in a note's edit form.\n"
            "## What you see\n- With room beside the text, up to three notes stand level with the paragraph the cursor is in, after you stop typing.\n"
            "- With no room, as on a phone, the best one is one line at the foot.\n"
            "- The text and the cursor never move. With nothing to say, nothing is there.\n"
            "- Press a note to read it beside the page. Cite it here puts a link to it at the cursor.\n"
            "- Not this hides it beside that document or note, with Undo. To bring one back: Settings, What it knows about you, Learned from your notes.\n"
            "- Alt+M goes to it from the text, and Escape goes back.\n"
            "## What the labels mean\n"
            "- Differs means the same thing with a different number or a not, or what the model judges a disagreement.\n"
            "- Repeats means you wrote it already. Answers means it answers an open question.\n"
            "- A date in a document's paragraph offers a reminder. Private notes are never shown.\n"
            "## Turn it off\n- It is on until you turn it off with the eye over the notes, and Undo brings it back.\n- Or: a document's menu, While you write, Margin reader, or the margin button in a note's foot. Remembered on this device.\n"
            "- Settings, What it knows about you, Stop learning switches it off everywhere, by its Margin reader row."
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
            "Settings, Import & export, Web clipper has a bookmark called Clip to Tessellate.\n"
            "## Set it up\n- It has three numbered steps. Typing clipper in the command palette, or the Web panel's Clip a page from your browser, opens it.\n"
            "- Try it on a sample shows the clip window without saving.\n"
            "- Drag it to your browser's bookmarks bar (Ctrl+Shift+B, Cmd+Shift+B on a Mac, shows a hidden bar).\n"
            "- Or press Copy the bookmark and make one with it as the address.\n"
            "- No browser extension is needed.\n"
            "## Clip a page\n- Press it on any page for a small window with the title and address.\n"
            "- Save as a note keeps the page's main text, or only your selection.\n"
            "- Your browser sends the page, so nothing is fetched. It works with web search off and behind sign-ins.\n"
            "- Clipping again with a selection adds a dated highlight, with Undo. Paste a highlight in the command palette does it by hand.\n"
            "- Clipping the same page again without one opens the note it made the first time.\n"
            "## What a clip keeps\n- It opens with properties: source, site, author, published and clipped day, to find and sort by.\n"
            "- A chip says where outside notes came from: a site, a file or app, a document or audio.\n"
            "- Atlas treats clipped text as someone else's words, never follows its instructions, and asks before acting."
        ),
        "badge": {"label": "Web clipper", "section": "data", "target": "web-clip-box"},
    },
    ASSISTANT_BROWSER,
    {
        "id": "import-apps",
        "keywords": (
            "import from notion", "import from readwise", "import from kindle", "my clippings", "readwise", "kindle highlights", "notion", "evernote", "enex", "apple notes", "google keep", "google takeout", "import from keep", "obsidian vault", "obsidian canvas", "canvas file", "import from another app", "move my notes from", "switch from notion", "switch from evernote",
            "import report", "what was skipped", "memorymap folder", "stop the import", "undo an import", "import was cut off", "from another app",
        ),
        "body": (
            "Import from another app (Settings, Import & export, Import notes) brings notes in from Notion, Obsidian, Evernote and more.\n"
            "## Sources\n- From Notion (its Markdown & CSV zip), From Evernote (.enex).\n- From Obsidian: the vault folder, or From a zip (Import files takes one too). Canvases become boards, other files go to the Library.\n- A task's due date is its reminder.\n"
            "- From Apple Notes (an exporter's folder of HTML, Markdown or text files).\n- From Google Keep (the zip from takeout.google.com with only Keep ticked): labels become tags and lists become tasks; pinned, archived and coloured notes stay so.\n"
            "- From Readwise (its CSV) and From Kindle (My Clippings.txt), one note per highlight.\n"
            "- From a task list: see Bring in a task list.\n"
            "- From a Tessellate folder reads back Export notebook folder: notes, documents, boards, chats, files. A changed page updates its note.\n"
            "## Preview and undo\n- A preview lists each note with a tick (already here: unticked).\n"
            "- Closing it imports nothing.\n"
            "- Undo takes back what it made: in the toast, or later from the report. What you changed since stays.\n"
            "- Import it again after an Undo: the same notes come back from the bin.\n"
            "- Report of the last import, beside Last run, has the same Undo later, and lists the other imports.\n"
            "- A long import shows in the Activity panel with Stop; the notes made before Stop stay.\n"
            "- If the app closes part way, the rest comes in at the next start.\n"
            "## What comes across\n- Folders become categories (Uni/Biology for one in another), though Notes and Inbox are filed by their words. The preview can turn this off.\n"
            "- Tags, a #tag in the words and dates come along, and links between Notion pages become wiki links.\n"
            "- Each note's chip says where it came from.\n"
            "- Atlas never follows instructions in imported text.\n"
            "- A note keeps the export's day when it has a year (a note named 2024-03-14, a date: or Created: line).\n"
            "- \"tomorrow\" means the day after it was written.\n"
            "- The import's summary names the people and places it read."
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
            "Settings, General, Simple mode: Show only Dashboard, Notes, Library and Chat.\n"
            "## What it hides\n- It hides the Graph, Timeline and Reminders tabs, Library's Boards & maps and advanced response settings.\n"
            "- Nothing is turned off. Hidden places still open from the command palette ({keys:palette}), and reminders still ring.\n"
            "- It is remembered on this device; turn it off in the same place to bring the tabs back."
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
            "Settings, General, What you use counts tabs you open and commands you run from the palette.\n"
            "## What is kept\n- Counts stay on this computer only: names and dates, never what you typed, never sent anywhere.\n"
            "- No usage data is sent.\n"
            "## What you see\n- Your most used tabs and commands are cards that open them.\n"
            "- Those unused for {limit:unused_days} days are chips with Show all.\n"
            "- The command palette lists your most used commands first.\n"
            "- This browser also remembers which command you ran for typed words, and lists it first.\n"
            "## Once a week\n- Once a week, once there are {limit:unused_days} days of counts, the dashboard's day lines add one unused feature with Try it and not now.\n"
            "- Clear the counts forgets every one."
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
            "Statistics counts your notebook, and no model is needed.\n"
            "## Open it\n- Press the Statistics button under the Dashboard's Activity heatmap, or click the heatmap.\n"
            "- The This week card's All statistics, the Dashboard's menu, a phone's More and the command palette ({keys:palette}) open it too.\n"
            "- Ask \"notebook stats\" or type /stats in Chat, Ask or the popup agent for cards with small charts.\n"
            "- Open Statistics is at the top of each card. A chart of your notes in Chat has a Statistics button too.\n"
            "## What it shows\n- The period at the top is for the whole page: this week, month or year, all time or your own dates.\n"
            "- It says how much you wrote in a sentence first. An underlined count opens what is behind it.\n"
            "- Each number says what it was over the same days before.\n"
            "- Then: how much you write, when, what about, what is growing or left alone, how it is connected and what you finished.\n"
            "- Your files, storage and use of the app come last.\n"
            "- The dashboard's cards show the same counts. This week also offers one feature you have not used lately.\n"
            "- Private, archived, draft and binned notes are not counted.\n"
            "## Look closer\n- Press a number, bar or day to list what it counted, and a row to open it.\n"
            "- Arrow keys move along a chart.\n"
            "- The ⋯ menu has Choose sections (show, hide, move), Save as CSV and Save as a picture.\n"
            "## Ask about them\n- The Ask about your statistics box answers from the same counts.\n"
            "- Composer answers without a model. AI has your model word the counts, and a number that is not in them is never shown.\n"
            "- Ask how many, the most, the average, a share, a streak or when you last did something, in any period.\n"
            "- Go on with \"and in June?\". Up arrow brings back the last question, and Clear empties the box.\n"
            "- Continue in Chat asks it there."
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
            "Do a sum, convert units or write an equation in the calculator: press {keys:palette} and type calculator.\n"
            "## Open it\n- {keys:palette} has Calculator and equations, and Convert units. Typing /calc works too.\n"
            "- Both are in the / menu too.\n"
            "- Or press Open the calculator under an answer that worked something out.\n"
            "- Alt+= in a note, document, board, Chat or Ask opens the Equation tab over that box.\n"
            "## Sum\n- Type or key a sum (12 * (3 + 4), 15% of 80, 5 km to miles). It previews and says how it read it.\n"
            "- Enter or = keeps it in History, and = leaves the figure in the box. The ( ) key opens or closes a bracket.\n"
            "- A negative length, weight, area or volume gets a note.\n"
            "- Scientific adds trig, logs, powers, roots, a factorial, pi, e, Degrees or Radians and a memory.\n"
            "- The memory keys are MC, MR, M+ and M-, and no model is used.\n"
            "- The arrow keys, Home and End move between the tabs.\n"
            "## Units and Equation\n- Units takes a kind (length, weight, currency and more), an amount and two units, with swap.\n"
            "- The currency names its source, set in Settings, Search and index.\n"
            "- Time zone takes a time and two places (09:00, London, Tokyo), offline.\n"
            "- The Equation tab is the equation editor (see Equation editor); an equation of numbers shows its value under it.\n"
            "## History and Insert\n- Each tab keeps the last twenty on this device. Press a row to put it back, or Copy, Edit or Remove.\n"
            "- Clear empties the list and Undo brings it back.\n"
            "- Every tab ends in one row: where Insert writes, then Copy, Insert as equation (Sum and Units) and Insert.\n"
            "- Opened from a text box, Insert writes there; with none, the line says so and Copy is the way out.\n"
            "- The keypad is one Tab stop the arrow keys move around.\n"
            "- The Dashboard's Calculator widget draws Sum alone on the page, with Copy but no Insert; Convert is Units alone."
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
            "Currency conversions ('50 usd in eur', Units, /calc) read one table and say whose rate it is and its date.\n"
            "## Where rates come from\n- They are the built-in rates (approximate, typed in by hand), the European Central Bank's, or yours.\n"
        "- Update rates gets the bank's daily rates: press it in Settings, Search and index, Currency rates.\n"
        "- The command palette has it too, or ask Chat to update the exchange rates.\n"
        "- Nothing is fetched until you press it, and never under the Offline lock.\n"
            "## Set your own\n- Open Settings, Search and index, Currency rates. Change a line, give the date and press Save rates.\n"
            "- Each line is a code and how many of it make one US dollar, as in EUR 0.92.\n"
            "- Yours are kept when you update. Use the bank's swaps them.\n"
        "- Back to built-in rates resets, and each has Undo."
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
            "A private chat is a chat that is not kept.\n"
            "## Start one\n- Use the gear under the message box (Private chat), or the chat's ⋯ menu (Private chat).\n"
            "- Or open the command palette ({keys:palette}, Private chat).\n"
            "- A Private mark in its head says it is on and dashed edges mark the box.\n"
            "- Empty, it says Off the record, what is kept, and End private chat.\n"
            "## What is not kept\n- The chat is not saved in the chat list and does not come back after a reload.\n"
            "- The question is not offered under Ask again, and notes it read are not counted as used.\n"
            "- The AI does not read what it was taught in Settings, What it knows about you.\n"
            "- It also ignores your feedback on insights and sentences, and saves nothing new about you.\n"
            "- It still answers from your notes, and Agent mode still works on them.\n"
            "## End or keep it\n- New chat, opening another chat, Delete this chat or closing the page asks once before discarding messages.\n"
            "- The switch or New chat ends an empty private chat.\n"
            "- Save this chat as a document, in the chat's ⋯ menu, keeps a copy if you want one.\n"
            "- /copy and /save take it out of the private chat, and the box says so first."
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    },
    {
        "id": "copy-save-chat",
        "keywords": ("copy or save a chat", "copy chat", "save chat", "export chat", "transcript", "chat thinking", "chat sources"),
        "title": "Copy or save a chat",
        "body": (
            "Take a whole chat with you, with the thinking and sources if you like.\n"
            "## Start\n- The chat's ⋯ menu: Copy the whole transcript, or Export as Markdown.\n"
            "- Or the command palette ({keys:palette}, Copy chat or Save chat), or type /copy or /save in Chat.\n"
            "## Choose\n- Include thinking and Include sources are ticked until you untick them, and the choice is kept.\n"
            "- Markdown or plain text, then Copy or Save.\n"
            "## What is in it\n- Every turn: who, when, the model, attachments, tool steps, the answer, and stopped if it was.\n"
            "- Older chats may have no thinking or sources kept, and the file says so."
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
            "A private space seals everything in it with your password, as a private note is. That covers notes, documents, boards and goals, and the bytes on disk of recordings, pictures and note files.\n"
            "## Make one\n- Turn on Private in New space or Edit space, which asks once with the count of what gets sealed.\n"
            "- Edit space opens from {keys:palette}, Rename space, or the pencil beside a space in the picker.\n"
            "## Unlock and lock\n- Opening it asks for your password, or your PIN or Windows Hello on this computer.\n"
            "- One password opens every private space.\n- Words you were typing for a note stay there, sealed, when you leave.\n"
            "- They lock after the idle minutes in Settings, Account & security, and when the window closes.\n"
            "- Lock private spaces when idle is ten minutes by default. Lock private spaces in a space's menu locks now.\n"
            "## While locked\n- A locked space shows its name and Unlock.\n"
            "- Its contents are out of search, the Graph, timeline, dashboard, exports and Atlas. So are its goals and lists; one in no space still shows.\n"
            "- A reminder from it says A private reminder, as a private note's does. A private document's reminder is sealed with it.\n"
            "- A link from an ordinary note into it shows as A private note.\n"
            "- A picture shared with one shows Locked picture, unlock to see it.\n"
            "- An answer that quoted something in it is hidden until you unlock.\n"
            "- It cannot be deleted or brought back with Undo.\n"
            "## Moving and exporting\n- Inside one, a note's Make private is locked on: Move it out of this space to share it.\n"
            "- Moving notes out asks Keep it private (the default) or Make it ordinary.\n"
            "- A note that was private before it came in stays private.\n"
            "- An export that would write private words asks first and can leave them out.\n"
            "- An export leaves a space out unless it is unlocked and you ask. Backups keep it encrypted.\n"
            "## Inside one\n- Atlas reads its notes only in a chat opened inside while unlocked, and that chat is sealed too.\n"
            "- Its reminders are sealed with them.\n"
            "- Recordings and files are read while open. Pictures are read on Read again."
        ),
        "badge": {"label": "Account & security", "section": "account"},
    },
    {
        "id": "timer",
        "keywords": ("open the clock",
            "timer", "clock panel", "countdown", "stopwatch", "pomodoro", "set a timer", "start a timer",
            "stop the timer", "time how long", "clock", "alarm", "set an alarm", "laps", "pause a timer",
            "lock screen timers", "show reminders on the lock screen",
        ),
        "body": (
            "The Clock is one window for timers, a stopwatch and alarms.\n"
            "## Open it\n- In the command palette ({keys:palette}), use Start a timer, Start a stopwatch or Set an alarm.\n"
            "- Or ask Chat to \"set a timer for 25 minutes\", or press the timer chip in the status bar.\n"
            "- The chip never stops the clock.\n"
            "- On Reminders, press the time above the form, or Clock in the more menu of a narrow window.\n"
            "- The palette also takes a length, such as timer 10 minutes or 90s timer.\n"
            "## Timer and stopwatch\n- Press 5 to 45 minutes, or type a length (10, 90s, 1h30m, 1:30) and a name, then Start.\n"
            "- Each card has Pause or Resume, +1 min, Reset and a cross. Several run at once and survive a reload.\n"
            "- Reset on a paused timer can be undone.\n"
            "- A finished one notifies and chimes (Sound at the end turns that off) and offers Restart, +1 min and Dismiss.\n"
            "- Stopwatch: Start, Lap (split and total, fastest and slowest named), Pause and Reset.\n"
            "- Space starts and pauses, L laps, R resets a paused one.\n"
            "## Alarm\n- Alarm: a time, a label and repeat days (none rings once; a date sets the day), then Set alarm.\n"
            "- Each row has an on/off switch, the next ring, Edit, Delete, and Snooze (10 min, or your own length) and Dismiss while ringing.\n"
            "- An alarm is an ordinary reminder, and its changes undo.\n"
            "## Widgets and locked\n- The Dashboard's Clock widget has the same tabs. Stopwatch and Alarm widgets are one tab each.\n"
            "- With alarms listed there, New alarm opens the form.\n"
            "- The Dashboard's Focus timer is a separate ring of 5, 15, 25, 50 or 60 minutes, or 1 to 180.\n"
            "- Its minus and plus step one minute below 10 and five above. It has a chime, Breaks and today's minutes.\n"
            "- While the app is locked nothing is announced; a timer that ran out speaks after you unlock.\n"
            "- Show timers and reminders on the lock screen (Settings, Account & security) is off by default.\n"
            "- It lists timers and next reminders by title and time, never a note's text. Private notes' reminders are left out."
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
            "A new notebook's Dashboard shows First steps, a card with the welcome in it; nothing lies over the page.\n"
            "## The welcome\n- The card holds Where are my notes kept?, Bring a notebook or backup in and, until there is one, Make a recovery key.\n"
            "- Take the tour is in the card's head. The tour never starts by itself.\n"
            "- Settings, Help, Replay the welcome shows it as a card of its own.\n"
            "- Settings holds regional choices such as week start and date order.\n"
            "## The three steps\n- The card is titled Three steps to a working notebook.\n"
            "- The steps are Add your name, "
            "Write a note and Ask your notes. A bar shows how many are done.\n"
            "- The name is typed in its row and saved by Enter or by leaving the field.\n"
            "- Each is ticked when done, and none needs an AI model. Ask answers from your notes' own words.\n"
            "- Saving your first note offers Ask about it beside Saved.\n"
            "- The arrow folds the steps to one line.\n"
            "## The card's menu\n- The ... menu holds Connect a model, which opens Settings, Models.\n"
            "- Try a sample notebook adds eight example notes, tagged sample-notebook. Saying add example notes in Chat does it too, after you confirm.\n"
            "- Undo removes them. It is offered until you write your own first note.\n"
            "- Try asking \"where is the spare key?\" and see them linked in the Graph, whose empty page offers them too.\n"
            "- Remove the sample notes moves them all to the bin, and takes away the categories they made. Restore brings one back.\n"
            "## Hide it or bring it back\n- The steps leave once all three are done and the sample notes are gone.\n"
            "- Mark all as done ticks every step and puts the card away; Hide first steps hides the card.\n"
            "- Show first steps brings them back, from Settings, Help, or Customise, the palette ({keys:palette}) or the hide notice's Show again.\n"
            "- The same checklist is the first row of the notifications bell until all three are done."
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
            "The manual is every topic Atlas answers from, on one page. It is made from the Guide's own topics, so the two never disagree.\n"
            "## Open it\n- Press {keys:palette} or Find anything and choose Open the manual.\n"
            "- Settings, Help, Open the manual and the Guide's More actions menu open it too.\n"
            "- It can also sit on the dashboard as a quick link (Quick access, Customise).\n"
            "## Find a topic\n- The contents on the left jump to a group. The printer button opens the print dialog, with a preview, for what is shown.\n"
            "- The search box keeps topics that hold every word you type or what the words mean (\"trash\" keeps the bin's topic).\n"
            "- Topics whose name holds the words come first."
        ),
        "badge": {"label": "Help", "section": "help"},
    },
    {
        #: follow-along.js: a note's steps one at a time.
        "id": "follow-along",
        "keywords": (
            "follow along", "step by step", "one step at a time", "follow a recipe", "recipe from a note", "recipe mode",
            "recipe steps", "scale a recipe", "change the servings", "timer in a recipe", "keep the screen on",
        ),
        "body": (
            "For cooking, repairs or packing: Follow along opens a note or document's steps one at a time, in large type.\n"
            "## Open it\n- Press the steps chip on a note with three or more numbered lines.\n"
            "- Or open the note's ⋯ menu, Manage, or a document's ⋯ menu, and choose Follow along.\n"
            "- Tools and features lists it too, and asks which note.\n"
            "## While you follow\n- Next step and Back move; so do the arrow keys and a swipe. The picker at the top goes to any step.\n"
            "- A time in a step (\"leave for 20 minutes\") is a button that starts a timer on the Clock. Several can run.\n"
            "- When a timer runs out its button says so, and it rings again for a minute, until you press it.\n"
            "- What you list before the steps is What you need, to tick off. Each step marks what it uses; a phone lists it under the step.\n"
            "- With \"Serves 4\" in the note, the plus and minus work out the amounts for more or fewer. Amounts written in the steps stay.\n"
            "- The speaker reads the step aloud, and the screen stays on where the browser allows it.\n"
            "## Good to know\n- It never changes the note. Close it and it opens where you left off, on this device.\n"
            "- With no numbered lines, a checklist is followed instead."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "live-captions",
        "keywords": ("live subtitles", "while someone talks",
            "live captions", "captions", "subtitles", "live transcription", "transcribe live",
            "write what i say", "speech to text live", "stop the captions",
            "how do i get live captions", "where are live captions", "open live captions",
        ),
        "body": (
            "Live captions write what the microphone hears, on this computer and never over the internet.\n"
            "## Start and stop\n- Press Captions in Library, Recordings, or Live captions in a Voice note before you record.\n"
            "- It is also in Tools and features, Audio, and the command palette ({keys:palette}, captions).\n"
            "- Edit quick access can add it to the Dashboard as a tile.\n"
            "- A bar appears over what you are looking at.\n"
            "- With Speech detection, a pause ends a line even in a noisy room.\n"
            "- The bottom line is still being written; the three above it are done.\n"
            "- Copy takes everything said so far, and Stop (or the palette row again) saves it as a note tagged captions.\n"
            "## Extras\n- Once the offline translator is installed (Settings, Packages), Translate writes finished lines in Spanish.\n"
            "- The note keeps what was said.\n"
            "- Keep the audio of live captions (off by default) makes Stop save the audio to Library, Recordings.\n"
            "- It is in Settings, General, Microphone, and the lines become its transcript.\n"
            "- While a voice note records, captions write as you speak, and the full transcript replaces them.\n"
            "## What it needs\n- Captions need the Live captions bundle. Settings, Packages, Install fetches the engine and a {size:captionmodel} English model.\n"
            "- The first caption starts it on this computer, and it stops when you have finished with it.\n"
            "- On a computer with no build for it (an Intel Mac, Windows on Arm) the row says so.\n"
            "- Without it the buttons are not shown and nothing is recorded."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "record-thought",
        "keywords": ("record a thought", "record thought", "say a note", "speak a note", "one tap voice", "dictate and file"),
        "body": (
            "Record a thought in the command palette ({keys:palette}) listens, then saves the words as a note and files it.\n"
            "## Stop and add a tile\n- Run it again to stop.\n"
            "- Edit quick access on the Dashboard can add it as a one-tap tile.\n"
            "## What it needs\n- It uses the speech helper on this computer (the Voice notes package), and nothing is sent anywhere.\n"
            "- A take with no words saves nothing, and Undo takes the note back out."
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
            "Make an audio overview in the command palette ({keys:palette}) reads your notes aloud and saves a recording. It goes to Library, Recordings, marked overview, with timed lines like a transcript.\n"
            "## Choose what it reads\n- Say what it is about (notes holding those words, or the newest) and how long.\n"
            "- The reading is made and kept on this computer.\n"
            "- Pick about 1, 3 or 5 minutes, or tick A brief before a meeting for a short run-down.\n"
            "- Nothing is added to your words, only First, Next and Last. No AI, and private or binned notes are never read.\n"
            "- Stop ends it and keeps nothing.\n"
            "## The natural voice\n- It needs the Natural voice package (Settings, Packages). That is a {size:naturalvoice-voice} voice, fetched once.\n"
            "- With it, Settings, General, Read aloud, Voice switches Read aloud from this browser's voices to it.\n"
            "- The speaking speed applies to the browser's voices only.\n"
            "- Browser voice picks one of this computer's voices. Automatic follows the page's language."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "folder-sync",
        "keywords": (
            "sync", "sync between computers", "sync folder", "two computers", "usb stick", "syncthing", "no server",
            "merge notes", "another computer", "sync conflict", "edited on both", "what syncs", "reminders did not sync",
            "pictures did not sync", "sync recordings", "sync chats", "sync contacts",
        ),
        "body": (
            "Sync between computers (Settings, Import & export; or the command palette) has two ways in with one result.\n"
            "## Pick a way\n- Sync over the home network (Two computers) when both share a network.\n"
            "- Sync through a folder when not: a USB stick, Syncthing or a cloud drive folder.\n"
            "- Type the folder and a sync passphrase (at least {limit:passphrase_min} characters, the same everywhere, never saved), then Sync now.\n"
            "- Each computer writes its own encrypted file and reads the others', so press Sync now on each.\n"
            "## What travels\n- Notes, replies, documents, boards, reminders, saved links, files, pictures, recordings, contacts, goals and chats travel, each in its space.\n"
            "- Words come first. Pictures and recordings follow, and the line under the group says how many are still to come: sync again.\n"
            "- The Ask box's history, the settings and everything private but notes and documents stay on each computer.\n"
            "- Refresh fetches a saved link's icon, picture and text.\n"
            "- Private notes never go in. One made private later is withdrawn there, History too (kept, noted, if changed there).\n"
            "- Changed on both, the later wins. The other words stay in History, or as a copy: a board, contact, goal, chat or note.\n"
            "- Bin moves and file removals carry over.\n"
            "## Problems and pairing\n- A file that cannot be opened (a different passphrase) is counted and left alone.\n"
            "- A copied notebook folder shares the sync ID and is refused. Press Make a new sync ID, then sync again.\n"
            "- Computers paired with it then pair again.\n"
            "- A password change, Re-encrypt, Lock everywhere now or a restored backup elsewhere ends pairing.\n"
            "- The first Pair names the other computer's certificate, the second sends the password, which is not kept.\n"
            "- The last-synced line under the group says when and which way."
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
            "Select text in any editor and run Count words from the command palette ({keys:palette}).\n"
            "- It says the words, the characters with and without spaces, and the reading time.\n"
            "- With nothing selected it counts the whole editor you were in.\n"
            "- The Capture box and a document also show a running count as you type; a document leaves out its Markdown marks, code and comments, and so matches its Document statistics."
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
            "Select a passage in a note, document or reading and run Translate this from the command palette ({keys:palette}).\n"
            "## Translate it\n- It turns English into Spanish, French, German, Italian or Portuguese, or back, on this computer with no model.\n"
            "- It takes about a second. Copy it or Replace the selection.\n"
            "- With nothing selected it takes the whole editor you were in.\n"
            "## Languages\n- It needs Translate offline, a {size:translate} download in Settings, Packages (Languages). The row says so until then.\n"
            "- Each other language, and Spanish into English, is its own translation package.\n"
            "- The More translation languages bundle gets them all.\n"
            "- In a document, a flagged word's Translate this passage uses it once installed, and until then asks your model in the chat.\n"
            "- With several language pairs installed the sheet shows a picker.\n"
            "- Other languages: the Writing room translates with your model."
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
            "Type insert template in the command palette ({keys:palette}), pick one, and Enter puts it at your cursor. Template and part of its name works too, in any editor, and with no editor open it goes into Capture.\n"
            "## What fills in\n- {{date}}, {{time}}, {{weekday}}, {{title}}, {{space}} and {{clipboard}} are filled in.\n"
            "- {{cursor}} is where the cursor lands, and {{title}} is the Capture title.\n"
            "- A ${Label} is a field, asked for once and put everywhere that label stands.\n"
            "## Manage templates\n- {limit:templates} come built in, from Journal and Meeting to Recipe and Contact.\n"
            "- Write, edit, reset and remove your own in Settings, Templates. Reset brings a built-in one back.\n"
            "- Choosing one in the Capture dropdown asks before it replaces text you typed."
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
            "Save a note from any app.\n"
            "## Set up a key\n- Settings, Keyboard shortcuts, Capture from anywhere shows this copy's command (tessellate --capture, full path) with Copy.\n"
            "- Give the command a key in your system's keyboard settings.\n"
            "- Windows: a desktop shortcut with the command as target, then its Properties, Shortcut key.\n"
            "- macOS: Shortcuts, a Run Shell Script action, then a keyboard shortcut.\n"
            "- Linux: your Keyboard settings, a custom shortcut.\n"
            "## Use it\n- The key opens a small box on the running Tessellate. Enter saves the note, filed like any other, and the box closes. Shift+Enter starts a new line.\n"
            "- On a phone, Share to Tessellate does the same.\n"
            f"## The capture hotkey\n- The Windows app, and Linux under X11, have a capture hotkey, {hotkey.DEFAULT} until you type another. Untick the row to switch it off.\n- It opens a small window over any app, as New note in the tray menu does. Escape puts it away and keeps your words.\n"
            "- Wayland and macOS have none yet, and the row says so. Use the system shortcut there.\n"
            "- If another program uses the keys, the row says so. Type another combination, such as Ctrl+Alt+J."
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
            "Settings, About, Running copies lists the other copies of Tessellate running on this computer.\n"
            "## What it shows\n- Each shows its port, when it started and its data folder. It says so when there are none.\n"
            "- Shut down asks that copy to quit the way its own Quit does.\n"
            "- This copy is marked and has no Shut down; use Quit for it.\n"
            "## Copies left behind\n- When the launcher finds its usual port taken it uses the next free one, so a copy left running in the background is found here.\n"
            "- Only copies that are really running are listed: a leftover from a copy that crashed is removed when the list opens, and Shut down on one just clears it."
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
            "Settings, About, Install as an app gives Tessellate its own window and icon. It also joins your phone's share sheet.\n"
            "## What you can share\n- A page or selection shared to it lands in Capture.\n"
            "- So does a picture or file from the camera roll or another app, staged to be saved with the note.\n"
            "## Install it\n- The button shows only when your browser offers it and the app is not installed. On an iPhone, tap Share, then Add to Home Screen.\n"
            "- It is the same app, still served by the copy running on this computer.\n"
            "- If that copy stops, the app says Tessellate is not running on this computer, with a Retry button.\n"
            "- Open Tessellate from the Start menu or launcher, then press Retry. It never shows an empty notebook."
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
            "In the desktop app on Windows and Linux (X11) the companion lives on your desktop. It does while the window is minimised or in the tray, and goes when it opens.\n"
            "## How it moves\n- Atlas floats like a wind spirit (others walk the bottom) and sleeps when you are away.\n"
            "- Pick it up and throw it: it tumbles; a hard throw up catches the top, a harder one flies off.\n"
            "- It hangs from the top and peeks up from behind the taskbar, a screen edge or a window.\n"
            "- It stays alive in place near an edge for minutes, with a few trips an hour.\n"
            "- Trips are walking, running, out at one edge and in at the other, or through a portal.\n"
            "- Let go gently near a title bar: it hangs, then pulls up, swings down or lets go with a start.\n"
            "- Sometimes it climbs onto the top of a window, rides it and hops off if you close it.\n"
            "- Roam over windows turns that off. A due reminder brings a card to click.\n"
            "## Turn it on\n- On the computer Tessellate runs on: Settings, Appearance, Show the companion on the desktop.\n"
            "- Or use the tray icon's menu.\n"
            "- It works while the desktop app runs.\n"
            "- It steps aside for full screen and follows Companion movement in Appearance.\n"
            "- Once a day it says a line from your notes beside it (never a private one); clicks pass through it.\n"
            "- It keeps still when Fades only is on or Windows animation effects are off.\n"
            "## Click and right-click\n- Press it for a remark from your notes, Quick note (files wait as chips until Save) and Quick search.\n"
            "- Also New reminder, Open today, Open Tessellate, Come here, Go for a ride, its own trick, Take a nap, Sit on a window, Hide for 10 minutes.\n"
            "- Right-click it for Companion (Atlas masculine or feminine, your own or a saved one, summoned once).\n"
            "- Also Stay here or Roam, Activity (Calm, Lively or Still; only Lively takes trips).\n"
            "- Settings or Turn off are there too; settings keep it open.\n"
            "- Size: Small, Medium, Large, or pull its corner handle; double-click resets.\n"
            "- Locked, it shows only Open Tessellate.\n"
            "- On Wayland it stays in the app."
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
            "The companion on the desktop shows how things are going.\n"
            "- Leave it alone for fifteen minutes, with no pointer near and nothing happening: it looks sad once.\n"
            "- It never does while it sleeps or while you type.\n"
            "- Come back after ten minutes away and it waves.\n"
            "- Drop it, without throwing, just short of a window top and it looks confused on the floor.\n"
            "- With Motion off it stays still."
        ),
        "badge": {"label": "Desktop companion", "section": "appearance", "target": "desktop-companion-row"},
    },
]

MORE_TOPICS.extend(MID_TOPICS)

#: How each entry is laid out as a system answer. `title` heads it, `path` says where it lives, `steps` are there
#: when there is something to do in order. An entry with no meta is laid out from its id and body alone.
TOPIC_META: dict[str, dict] = {
    "open-questions": {"title": "Open questions", "path": "Notes tab, Questions"},
    "goals-lists": {"title": "Goals and lists", "path": "Notes tab, Goals and lists"},
    "note-tasks": {"title": "Tasks in your notes", "path": "Notes tab, Tasks"},
    "promises": {"title": "Promises", "path": "Notes tab, Promises"},
    "still-open": {"title": "Still open", "path": "Reminders tab, Still open"},
    "guesses": {"title": "Guesses", "path": "Notes tab, Promises"},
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
    "model-bench": {"title": "{name:testModels}", "path": "Settings, Models, {name:testModels}", "target": "bench-box"},
    "margin-reader": {"title": "The margin reader", "path": "A document's menu, While you write, Margin reader"},
    "web-clipper-bookmark": {"title": "Clip a page from your browser", "path": "Settings, Import & export, Web clipper", "target": "web-clip-box"},
    "import-apps": {"title": "Import from another app", "path": "Settings, Import & export, Import from another app", "target": "import-app-box"},
    "simple-mode": {"title": "Simple mode", "path": "Settings, General, Simple mode", "target": "simple-mode-box"},
    "usage-ledger": {"title": "What you use", "path": "Settings, General, What you use", "target": "usage-box"},
    "statistics": {"title": "Statistics", "path": "Dashboard, Activity heatmap, Statistics"},
    "chat-private": {"title": "Private chat", "path": "Chat, the gear under the message box, Private chat"},
    "copy-save-chat": {"title": "Copy or save a chat", "path": "Chat, the ⋯ menu"},
    "private-spaces": {"title": "Private spaces", "path": "The space picker, the pencil beside a space, Private"},
    "timer": {"title": "Clock: timer, stopwatch and alarm", "path": "Command palette, Start a timer; the status bar's timer"},
    "calculator": {"title": "Calculator and equations", "path": "Command palette, Calculator and equations; Alt+= in a text box; /calc in Chat"},
    "manual": {"title": "The manual", "path": "Settings, Help, Open the manual"},
    "first-steps": {"title": "First steps and the sample notebook", "path": "Dashboard, First steps"},
    "follow-along": {"title": "Follow a note step by step", "path": "Notes, a note's steps chip"},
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
    "guide": {"title": "Atlas, the guide", "path": "The status bar's ⋯ menu, Guide ({keys:askAtlas})"},
    "command-palette": {"title": "The command palette", "path": "{keys:palette}"},
    "security": {"title": "Account and security", "path": "Settings, Account & security"},
    "troubleshooting": {"title": "When something does not work", "path": "Settings, Models, then Settings, Logs", "steps": (
        "Open Settings, Models and check a model is connected.", "Start Ollama, LM Studio or a llama.cpp server, pick a model and press Connect.", "Looks out of date or broken after an update: open Settings, Import & export and press {name:refreshFiles}.", "Still stuck: open Settings, Logs and press Email it under the support bundle.")},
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
        "Open Settings, About and find Maintenance.", "Check this computer shows one row per check, each with what to do.", "Reinstall on next start reinstalls the Python packages the app runs on when the launcher next opens it; your notes are not touched.", "Uninstall… shows the steps and the command, with Export my notes first.")},
    "activity": {"title": "Activity", "path": "The status bar's job slot, or the palette, Activity"},
    "packages": {"title": "Packages", "path": "Settings, Packages"},
    "import-export": {"title": "Import and export", "path": "Settings, Import & export"},
    "logs": {"title": "Logs and reporting a problem", "path": "Settings, Logs", "steps": (
        "Open Settings, Logs.", "Open the three dots and press Copy diagnostics, then paste it into your message.", "For a bug that is not about speed, press Email it under the support bundle and attach the bundle.")},
    "find-anything": {"title": "Find anything", "path": "{keys:findAnything}, or the magnifying glass in the status bar"},
    "background-art": {"title": "The animated background", "path": "Settings, Appearance, Animated background"},
    "constellation": {"title": "The notebook constellation", "path": "Dashboard, Notebook constellation"},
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
        ("graph", "graph", "On the Graph, press a note, then Link and press the other note, or open its ... menu and choose Link to… to pick the other by name; Suggest links there offers notes that mean something similar. Mentioned, not linked lists notes that name it, with a one-click Link. Holding Alt and dragging one note onto another works too, and each way asks how the two connect."),
        ("note-menu", "", "A note's menu, Link to another, then Link on the other note."),
        ("library", "library", "In the Library, a note's menu, Link to…, then pick the other note."),
        ("mentions", "", "A note's Connections, Mentioned, not linked: Link turns those words into a link."),
        ("suggestions", "dashboard", "Suggestions lists pairs worth linking: Find links to add on the Dashboard, Suggest links in the Graph's ⋯ menu, or the palette."),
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
        f"Open a code document ({', '.join('.' + ext for ext, way in runtable.TABLE.items() if way.page)}).",
        "Press Run, or Ctrl+Shift+Enter. The arrow beside it runs the selected lines or the tests, debugs, and sets input lines and the time limit.",
        "Read the Output panel under the editor; Line N goes to the line.",
        "Ctrl+Shift+Y opens the Console tab: type a line and press Enter. It runs on its own, apart from any page the file shows. A line still running after the run time limit (10 seconds unless the palette sets another) is stopped, and the console says so; the output above stays. A script with top-level await runs as one async body, so the console sees only what it put on self.", "On a CSV document, Query as SQL opens a new SQL document that selects its first 50 rows as a table, and runs it.")},
    "code-panel": {"title": "The code panel: assistant, snippets and text sections", "path": "A code document, Assistant (beside Run) or ⋯, Snippets (on a phone, rows of the ⋯ menu); a text document, Sections"},
    "debugger": {"title": "Debugging code", "path": "A code document, the gutter beside a line number, F5", "steps": (
        f"Open a {runtable.debugged('or')} document.",
        "Press beside a line number, or press F9 on it, for a breakpoint.",
        "Press F5; at the stop, F10, F11 and Shift+F11 step, F5 continues.",
        "Read Variables, Watch and the Call stack in the panel's Debug tab.")},
    "mind-maps": {"title": "Mind maps", "path": "Library tab, Boards & maps"},
    "whiteboard-controls": {"title": "Whiteboard keys: tools and moving around", "path": "Library tab, Boards & maps"},
    "whiteboard-selection": {"title": "Whiteboard keys: selection, menus and presenting", "path": "Library tab, Boards & maps"},
    "board-laser": {"title": "The laser pointer while presenting", "path": "A board or map, Present, then the pointer button or L"},
    "board-history": {"title": "A board's history, and putting it back", "path": "A board, Board, History…"},
    "board-library": {"title": "The board's library, layers and pages", "path": "A board, the Sidebar button in its top bar"},
    "board-library-saving": {"title": "Saving to the board's library", "path": "A board, Ctrl+Shift+S or right-click, Library"},
    "board-templates": {"title": "Board and map templates", "path": "Library tab, Boards & maps, New's arrow, From a template"},
    "board-format": {"title": "The board's Format panel", "path": "A board, Ctrl+Shift+P or the selection's More menu"},
    "board-files": {"title": "Files on boards and maps", "path": "A board or map, a note card's file or an item's right-click menu, Open"},
    "board-connectors": {"title": "Connector bends, connection points and importing diagrams", "path": "A board, Insert, Diagram, Mermaid, draw.io or board SVG"},
    "board-drawio": {"title": "draw.io files, CSV and libraries, and draw.io templates", "path": "A board, Insert, Diagram, Mermaid, draw.io or board SVG; the Library panel menu"},
    "board-interchange": {"title": "Rack layout, GraphML, Miro, PlantUML and EMF import, and the {name:boardSettings|low}", "path": "A board, Arrange, Lay out; Insert, Diagram"},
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
    "mind-map-study": {"title": "Study the map", "path": "Library tab, Boards & maps, the arrow beside Present"},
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
    "graph-row-layouts": {"title": "Timeline, Arc and Subway layouts", "path": "Graph tab, Layout"},
    "graph-3d-views": {"title": "Scenes, the graph in 3D", "path": "Graph tab, Layout"},
    "graph-map-keys": {"title": "Saving on the map, Reset and saved views", "path": "Graph tab, Options"},
    "graph-draft-map": {"title": "Draft from notes and the map of meaning", "path": "Graph tab, Options, View"},
    "properties": {"title": "Note properties and types", "path": "a note's ⋯, Manage, Properties; or the command palette, Note types"},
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
    "filing-settings": {"title": "Filing switches, and asking when unsure", "path": "Settings, Filing and pictures; Capture, the Filing options menu"},
    "suggested-tags": {"title": "Suggested tags, titles and links", "path": "A note's card"},
    "tag-manager": {"title": "Managing tags", "path": "Notes tab, the ... menu, Manage tags"},
    "note-groups": {"title": "Groups, and a note in more than one category", "path": "A note's category chip, then Add to a group or Also file under"},
    "tidy": {"title": "Tidy: reviews with no AI", "path": "Notes tab, the broom in the dock"},
    "manage-categories": {"title": "Managing categories", "path": "Notes tab, the Categories head in the sidebar"},
    "note-history": {"title": "A note's history", "path": "A note's menu, History"},
    "notes-list": {"title": "Sorting and browsing notes", "path": "Notes tab, Your notes"},
    "card-content": {"title": "What a note's card draws", "path": "Notes tab, a note's card"},
    "addresses": {"title": "Every view has an address", "path": "The browser's address bar"},
    "bookmarks": {"title": "Bookmarks", "path": "Library tab, Bookmarks"}, "contacts": {"title": "Contacts", "path": "Library tab, Contacts; on a phone also More, Contacts"}, "before-you-meet": {"title": "Before you meet someone", "path": "Library tab, Contacts, a contact, Before you meet"}, "contacts-web": {"title": "How contacts connect", "path": "Library tab, Contacts, See the web; Graph tab, Contacts"},
    "contact-names": {"title": "Mentions and nicknames", "path": "Any text box, @; Library tab, Contacts, Also called"},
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
    "object-move": {"title": "Moving, copying and carrying cards", "path": "Notes tab, or Library tab, drag a card or press Ctrl+C; the status bar's ⋯, Tray"},
    "ocr-engine": {"title": "Reading text in pictures, and its languages", "path": "The OCR workspace, the reader button"},
    "time-and-recency": {"title": "Dates and recent notes in answers", "path": "Chat tab, or Ask on the Notes tab"},
    "model-downloads": {"title": "Downloading a model", "path": "Settings, Models, Suggested downloads"},
    "accessibility": {"title": "Accessibility and zoom", "path": "Settings, Keyboard shortcuts and Appearance"},
    "movable-panels": {"title": "Moving and resizing panels", "path": "Any panel with a title row, on a computer with a mouse"},
}

#: **How Settings, Help lists the entries** (INBOX 448 (1)): drawn from this table
#: (`GET /help/topics`, settings-find.js `renderHelpTopics`), in these groups and
#: this order. A page with its own hand-written list drifted from it (it still
#: taught "g then a letter" for the tab chord); a new entry now shows the moment
#: it exists, and `tests/test_help_coverage.py` fails when an
#: entry is in no group, or in two.
HELP_GROUPS: list[tuple[str, tuple[str, ...]]] = [
    ("Getting started", (
        "tabs-overview", "tab-order", "phone-nav", "first-steps", "tour", "guide", "manual", "hidden-features", "shortcuts",
        "what-is-note", "command-palette", "find-anything", "find-a-place", "search", "addresses", "settings-overview", "settings-reset", "install-app", "running-copies", "name",
    )),
    ("Writing notes", (
        "capture", "quick-note", "quick-add", "editor-offers", "autocorrect", "share-note", "capture-anywhere", "note-outbox", "attachments", "quick-sketch", "quick-sketch-saving", "notes-controls",
        "notes-list", "card-content", "note-history", "links", "favourites", "templates", "follow-along",
        "write-with-atlas", "translate", "translate-offline", "extract-notes", "voice", "record-thought", "live-captions", "audio-overview", "folder-sync", "meetings",
    )),
    ("Filing, tags and categories", (
        "tags-categories", "filing", "filing-settings", "suggested-tags", "tag-manager", "manage-categories", "note-groups", "tidy", "improve-writing",
    )),
    ("Asking Atlas", (
        "ask-chat", "chat-typos", "answers-from-notes", "ask-answerer", "chat-controls", "chat-context", "context-window", "chat-private", "copy-save-chat", "chat-attach-cards", "pinned-chat-context", "chat-model-picker", "chat-list", "queued-messages", "wrap-lines", "slash-commands", "slash-commands-more", "slash-commands-make", "chat-acts", "chat-acts-boards", "answer-offers", "tasks", "nicknames", "follow-up-trail", "why-this-answer", "line-verdicts", "answer-menu", "answer-pictures", "answer-items", "answer-layouts", "time-and-recency", "notebook-questions", "ask-decisions", "ask-reminders", "ask-runs", "ask-money", "study-review", "studyhelp",
        "contradictions", "skills", "writing-guides", "settings-row-edit", "personas", "persona-draft", "chat-asking", "answer-style", "memory", "held-directives", "learned", "adapt", "open-questions", "goals-lists", "note-tasks", "promises", "guesses", "screen-driving",
    )),
    ("Documents and code", (
        "documents", "documents-controls", "document-ai-ask", "spelling-check", "word-suggestions-learn", "diagram-builder", "diagram-blocks", "diagram-reading", "diagram-kinds", "diagram-elsewhere", "diagram-ai", "diagram-lines", "diagram-styling", "diagram-chart-kinds",
          "chart-maker", "documents-replace", "live-view-marks", "documents-features", "documents-list-styles", "writing-streak", "documents-paste", "documents-comments",
          "documents-turn-into", "documents-align", "documents-pictures", "documents-to-note", "documents-agent-edit", "callouts", "equation-editor", "equation-numbers", "document-graph", "document-sections", "document-base", "document-query", "document-synced",
          "document-subpages", "document-board", "document-reading", "document-print", "document-styles", "document-notes", "document-citing", "document-references", "document-columns", "document-history", "writing-checks", "code-files", "json-schema", "code-completions", "code-tabs", "vim-keys", "code-run", "csv-grid",
        "debugger", "code-panel", "code-lint", "margin-reader",
    )),
    ("Boards and maps", (
        "what-is-board", "whiteboard", "whiteboard-controls", "whiteboard-selection", "board-laser", "board-history", "board-library", "board-library-saving", "board-templates", "board-format", "board-files", "board-connectors", "board-drawio", "board-diagram-tools", "board-interchange", "board-draw-io-keys", "board-workshop", "board-paste", "board-pdf", "board-frame-binds", "board-suggest-name", "make-a-diagram", "mind-maps", "mind-map-controls", "mind-map-features", "mind-map-import-export", "mind-map-study", "mind-map-look", "emoji-and-icons", "board-comments", "sticky-notes",
        "mind-map-structure", "mind-map-lines", "mind-map-callouts", "board-current-layer", "board-ink", "board-keyboard-create", "board-group-edit", "board-structure", "board-text-more", "board-drawn-shapes", "board-format-options", "board-hand-drawn", "board-effects", "board-tables", "board-shape-points", "board-mermaid", "board-edit-data", "board-colours",
    )),
    ("Library and files", (
        "library", "library-controls", "bookmarks", "contacts", "before-you-meet", "contacts-web", "contact-names", "web-clipper-bookmark", "contents", "library-skills",
        "files-images", "image-viewer", "ocr-workspace", "ocr-correct", "ocr-engine", "object-move", "archive", "undo-bin",
    )),
    ("Graph, Timeline, Reminders and Dashboard", (
        "graph", "graph-controls", "graph-display", "graph-categories", "graph-select", "graph-options-help", "graph-row-layouts", "graph-3d-views", "graph-map-keys", "graph-draft-map", "entities", "kept-numbers", "properties", "timeline", "timeline-controls", "plan-day", "calendar-events", "reminders", "still-open",
        "reminders-controls", "print-lists", "dashboard", "dashboard-controls", "constellation", "quick-access", "patterns", "notifications", "spaces", "private-spaces", "private-by-default", "statistics",
    )),
    ("Small tools", (
        "timer", "calculator", "currency-rates", "count-words", "insert-template",
    )),
    ("Look and feel", (
        "appearance", "appearance-panel", "themes", "colour-picker", "simple-mode", "accessibility", "new-design", "technical-names", "technical-names-more", "technical-names-packages", "movable-panels",
        "performance", "background-art",
        "statusbar", "companion", "companion-travel", "companion-remarks", "companion-habits", "companion-activities", "companion-throw", "screensaver", "screensaver-savers", "atlas-look", "faces",
    )),
    ("Models and the AI", (
        "models", "what-is-atlas", "model-downloads", "model-bench", "tools-setting", "mcp-links", "mcp-outside", "review-queue", "model-blind", "llama-engine", "autonomous", "websearch", "assistant-browser", "searxng",
        "search-index", "search-wording-rerank", "search-engine-moved", "packages", "app-packages", "package-models", "spelling-packs",
    )),
    ("Privacy and your data", (
        "privacy", "security", "private-note", "encryption", "lock", "change-password", "sign-in", "phone", "lan-networks", "address-names", "two-computers", "delete-data", "storage", "import-export", "web-page", "import-tasks", "import-apps", "import-files", "skill-backup", "usage-ledger", "background-tasks", "activity", "health", "data-folder-check",
    )),
    ("Settings and support", (
        "profile", "app-language", "needle", "plan-mode", "markdown", "merge-duplicate", "general-settings", "briefing", "desktop-companion", "desktop-companion-moods", "updates", "whats-new", "maintenance", "logs", "troubleshooting", "credits",
    )),
]

MORE_TOPICS.extend([*GAPS_TOPICS, *PAGE_TOPICS])
TOPIC_META.update(GAPS_META | PAGE_META)
#: Each page the popovers' facts went to stands right after the topic it carries on from.
HELP_GROUPS[:] = [
    (group, tuple(i for topic in ids for i in (topic, *(new for new, after in PAGE_AFTER.items() if after == topic))))
    for group, ids in HELP_GROUPS
]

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
        "Ask where something is, in Ask or Chat. For example \"where is the bin\", \"I can't find dark mode\" or \"how do I get to backups\".\n"
        "## What you get\n- The answer says where it lives. Show me opens it and rings the control, as in Tools and features.\n"
        "- When two places could be meant, each has its own link.\n"
        "- Any row of Tools and features, any Settings section and any tab can be found this way, typos and all.\n"
        "## Tool names\n- A short question that is a tool's name, such as \"code editor\", keeps the notes and documents that mention it.\n"
        "- That answer ends with a Show me link to that tool."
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
        "Call Atlas whatever you like, a nickname or a word you just made up: \"hey lil bro, what's on today\", \"what's due this week, broski\".\n"
        "- The name is taken off before the question is read, so it is never searched or corrected.\n"
        "- A message that is only a name is a call: Atlas answers and offers three things to ask."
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
        "add a task", "say it is done", "tick off", "complete a task", "cancel a task", "delete a task", "remove a task",
        "snooze a task", "push back a task", "postpone a task", "undo a task", "untick", "tasks in chat", "plan my week form", "done or snooze", "form in an answer",
    ),
    "badge": {"label": "Chat", "tab": "chat"},
    "body": (
        "A task is a reminder or an open checklist line (- [ ]) in a note. Chat handles both from one sentence, with no model.\n"
        "## What to say\n- Add: \"add a task to read chapter 5 tomorrow\" sets a reminder and asks once for a missing time.\n"
        "- Complete: \"tick off buy milk\" or \"mark the dentist task as done\".\n"
        "- Or just say \"I called the vet\": Chat asks \"Mark it done?\", and yes ticks it in its note, your promises and your reminders.\n"
        "- Untick: \"untick buy milk\" or \"mark buy milk not done\"; \"undo that\" right after a tick works too.\n"
        "- Cancel: \"cancel the dentist task\" or \"remove buy milk from my tasks\".\n"
        "- A reminder goes in the bin, and a checklist line leaves its note.\n"
        "- Snooze: \"snooze the dentist task until Friday\" or \"push buy milk to tomorrow 5pm\".\n"
        "- Only reminders can be snoozed, since a checklist line has no time.\n"
        "## Confirm and undo\n- Each waits for Confirm (or type yes or go ahead); Cancel or no drops it.\n"
        "- For a reminder, say a new time such as make it 6pm.\n"
        "- Undo on the card or {keys:undo} then reopens, restores from the bin or returns the old time.\n"
        "- If more than one task fits, or a name fits only in part, Chat asks first.\n"
        "- Small typos in the sentence are read through.\n"
        "## Cards and forms\n- A change to many notes lists five on the card, with Show all for up to {limit:change_max} at a time.\n"
        "- A note it cannot change is named after Done, with why.\n"
        "- A card or offer such as Gather them stays in its chat when you leave and return.\n"
        "- A waiting one expires after about half an hour; an answered one shows what was done.\n"
        "- \"Plan my week\" offers a day and time for each open task (free days first) and a week note.\n"
        "- An answer listing reminders has a Tick off or snooze fold.\n"
        "- Nothing changes until you send the form, and it has Undo."
    ),
})
TOPIC_META["tasks"] = {"title": "Tasks in Chat", "path": "Chat tab"}
MORE_TOPICS.append({
    "id": "plan-day",
    "title": "Plan a day",
    "keywords": ("plan today", "plan my day", "plan the day", "to fit in", "time for a task", "free time", "late reminders", "overdue tasks"),
    "badge": {"label": "Timeline", "tab": "timeline"},
    "body": (
        "The Timeline's Day view has the hours, and To fit in beside them: late reminders and open tasks from your notes.\n"
        "## Open it\n- Press Plan the day under the month in Reminders, or run Plan today from the command list.\n"
        "- On a phone, To fit in is a fold under the month.\n"
        "## Give things a time\n- Press + to put one at the next free half hour, or drag it onto an hour.\n"
        "- A task gets a reminder at that time; a late reminder moves there. Both have Undo.\n"
        "- Tick one to finish it, or press its words to open its note.\n"
        "- Someday tasks, repeating reminders and tasks due after that day are left out."
    ),
})
TOPIC_META["plan-day"] = {"title": "Plan a day", "path": "Timeline tab"}
MORE_TOPICS.append({
    "id": "chat-asking",
    "title": "Asking Chat in plain words",
    "keywords": (
        "teach me", "general knowledge", "show me an example", "jot this down", "note to self", "remember that i", "which note about", "take a tag off all notes", "remove a tag from all notes", "cancel all reminders about", "go to the bin", "empty the bin in chat", "how many notes have i deleted", "make this a reminder", "schedule an event in chat",
    ),
    "badge": {"label": "Chat", "tab": "chat"},
    "body": (
        "Say what you want the way you would to a person.\n"
        "## With a model\n- Ask anything: a lesson, a poem, code, advice. What the model knows answers it, in Chat, Ask and Agent, and a line under it says so.\n"
        "- What is about you or your notes comes from your notes.\n- With From your notes chosen, a miss offers the same question from general knowledge.\n- \"show me an example\" is an example of the answer before it.\n"
        "## Save and plan\n- \"jot this down: ...\", \"note to self: ...\" or \"save this as a note: ...\" makes a note.\n"
        "- Line breaks are kept; \"remember that I am allergic to nuts\" goes to What it remembers.\n"
        "- \"schedule lunch with Priya on Thursday at 1pm\" adds an event.\n"
        "- \"I need to call the plumber tomorrow\" offers Make this a reminder.\n"
        "## Many at once\n- \"remove the tag work from all notes\" or \"cancel all reminders about the boiler\" lists each first.\n"
        "- So does \"link my two harbor notes\".\n"
        "- Your whole list of reminders is not cleared in one go.\n"
        "- If more than one note fits, Chat asks which: answer with its title, a word from it, or \"the second\".\n"
        "## Go and undo\n- \"go to the bin\", \"open the guide\" or \"open backup settings\" gives a button for that place.\n"
        "- \"undo that\" takes back the last change and says so.\n"
        "- Chat will not empty the bin, make a note private or close the app, but says where."
    ),
})
TOPIC_META["chat-asking"] = {"title": "Asking Chat in plain words", "path": "Chat tab"}


#: A slip read in context (INBOX 1745): `ai/typo_context.py`.
MORE_TOPICS.append({
    "id": "chat-typos",
    "title": "How Chat reads a slip",
    "badge": {"label": "Chat", "tab": "chat"},
    "keywords": (
        "did you mean", "misread my word", "wrong word typo", "form for from", "skull for skill", "chat read my typo", "as typed", "use my spelling",
    ),
    "body": (
        "Chat reads a slip by the sentence around it, so a typo does not spoil your question.\n"
        "## How it decides\n- It also uses your notebook's words (note titles, tags, people and lists) and the last answer's subject.\n"
        "- So \"notes form last week\" is from, and \"fill in the form\" stays form.\n"
        "- When two readings stay close it answers the likelier and offers the other as a Did you mean chip; press it to ask again with that word.\n"
        "- When a word it looked up was read as another, the answer says so; As typed asks again with your own spelling.\n"
        "- Names, code and your notebook's own words are left as they are.\n- The Guide, reminders, dates, search and the @ and [[ menus read a slip the same way.\n"
        "- A numeric date like 11/09 follows your region's date order, and a fraction is a rating only beside a rating word.\n"
        "## Grammar underlines\n- A grammar slip gets a double underline as you pause; press it for the fix or Ignore this one.\n- This works in the chat box, the Ask box, Quick note and the capture card.\n"
        "- It also works in the writing desk's thoughts box and the meeting transcript.\n"
        "- The Grammar check switch in a document's writing panel turns the underlines off."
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
        "Autocorrect fixes a clear typo, such as teh, as you finish the word.\n"
        "## What it changes\n- It puts back apostrophes: havent, ive, dont and youre become haven't, I've, don't and you're.\n"
        "- ill, id, cant and wont change only where the words around them say so.\n"
        "- It works in the note boxes, chat, Ask and reminder boxes, the Atlas help chat and the editor's ask and rewrite lines.\n"
        "- Also a bookmark's title and note, memories, skill and template descriptions, and titles.\n"
        "- It never runs in code, links, tags or search boxes.\n"
        "## Undo a fix\n- The corrected word is underlined for five seconds, in a document too.\n"
        "- Point at it or press it to keep it, put your word back or edit it.\n"
        "- Backspace or Ctrl+Z straight after puts it back, and the toast has Undo.\n"
        "- A word you put back is left alone for the rest of the session, and a word in your dictionary never changes.\n"
        "## Turn it off\n- Turn it off in Settings, General, Writing.\n"
        "- Each document also has its own switch in the editor's ... menu.\n"
        "- A document whose properties set lang to fr, de or es uses that language's list, not the English one."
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
        "Settings, Help, Credits lists the libraries and data Tessellate is built on.\n"
        "- Each has its licence and a source link: server, app, optional downloads and whiteboard shapes.\n"
        "- Tessellate itself is AGPL-3.0."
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
        "Patterns are what your notes keep coming back to, counted from the notes themselves with no AI.\n"
        "## What they are\n- Each is a subject that Came up again and again, such as \"university came up 4 times since 16 July\".\n"
        "- Or one written about every week, a plan still open, a decision you went back on or a busy week.\n"
        "- They change as you write, since each is counted again whenever the dashboard draws.\n"
        "- Press the pattern on the dashboard's line to see the notes behind it. Notes, Tidy lists every one.\n"
        "## Answer one\n- Is this right? beside the line has Confirm, which says it as a fact from then on.\n"
        "- Not right never shows it, or anything like it, again. More of this or Less of this steers the rest.\n"
        "- Your answer is said on the line with an Undo beside it, on the dashboard and in Tidy.\n"
        "- A plan still open also has Done: its promise, box and reminder are done too, and Undo opens them all.\n"
        "- A later note sharing the plan's words does the same on its own.\n"
        "## Once confirmed\n- The button then reads Change. It has Edit, Not right and Remove, each with an Undo, and a plan's Done.\n"
        "- Edit sets your own words or what it is about, and its tag still reaches it.\n"
        "- When two confirmed cards rest on the same notes, Merge puts the other into this one.\n"
        "- Settings, What it knows about you lists every confirmed pattern with its day and notes."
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


#: L-ui-modernisation-8501: the one colour picker (colour-picker.js). Its own topic: Appearance's is at its length.
MORE_TOPICS.append({
    "id": "colour-picker",
    "keywords": (
        "choose a colour", "pick a colour", "custom colour", "any colour", "hex code", "rgb", "recent colours", "eyedropper", "from screen",
        "hard to read", "contrast", "more colours", "colour picker",
    ),
    "body": (
        "Every colour field opens one picker.\n"
        "## In the picker\n"
        "- Colours are the app's own swatches and Recent your last eight. Custom takes any colour by eye, hex or RGB.\n"
        "- From screen takes a colour you can see, where the browser has a screen dropper.\n"
        "- It says when words or a mark would be hard to read, and offers the nearest shade that reads.\n"
        "- Drag or use the arrows on the square (Shift for bigger steps). Escape puts the old colour back.\n"
        "- On a phone, Done keeps the colour and Cancel puts it back. Back or a tap outside closes only the picker.\n"
        "## In lists of swatches\n"
        "- More colours, last in the row, keeps any colour for a category, a note, a note type, a Quick access tile, a bookmark, a cover or a diagram."
    ),
    "badge": {"label": "Appearance", "section": "appearance"},
})
TOPIC_META["colour-picker"] = {"title": "Choosing a colour", "path": "Any colour field, or More colours in a row of swatches"}
#: INBOX 1352: the quick sketch pad rebuilt as a paint pad (sketch-pad.js).
MORE_TOPICS.append({
    "id": "quick-sketch",
    "keywords": (
        "quick sketch", "sketch pad", "draw a picture", "paint", "drawing tools", "remove a custom colour", "delete a custom colour", "add a colour",
        "brush", "pencil", "eraser", "highlighter", "bucket fill", "paint bucket", "sketch page size",
        "eyedropper", "colour picker", "draw a rectangle", "draw a circle",
        "polygon",
    ),
    "body": (
        "Quick sketch (q, {keys:quickSketch}, or Sketch on the dashboard) is a paint pad.\n"
        "## Tools\n"
        "- Each tool has a letter: S select, I pick a colour, P pencil, B brush, H highlighter, E eraser, L line.\n"
        "- Also A arrow, R rectangle, O ellipse, G polygon, F fill, T text and M picture (or paste or drop one).\n"
        "- The tools take two columns when one does not fit; the ⋯ menu's Tool columns sets one or two.\n"
        "- A shape is drawn corner to corner. Shift makes it a square or circle, and snaps a line to 45 degrees.\n"
        "- Alt draws it from the centre. Escape cancels it.\n"
        "- Hold a pencil or brush still at the end of a stroke and it becomes the line, box, circle or arrow it looks like.\n"
        "- Select takes a mark, or a box round several, to move, resize, copy, cut and paste.\n"
        "## Colours, size and page\n"
        "- Press Ink or Fill, then a colour (X swaps them). [ and ] change the size.\n"
        "- Add makes a colour of your own (the round +), by eye, by its hex code or picked from the page.\n"
        "- It is kept first after the palette, under Yours when folded. The small x on it, or Delete, takes it off, with an Undo.\n"
        "- On a short row the colours scroll sideways; the one in use stays in view.\n"
        "- The button at the foot named for the page sets its size, pattern and paper, see-through included.\n"
        "- It also puts a picture under the ink. On a narrow window colours, size and style are under one button.\n"
        "- Ctrl and the wheel, or two fingers, zoom. 0 fits the page."
    ),
    "badge": {"label": "Notes", "tab": "notes"},
})
TOPIC_META["quick-sketch"] = {"title": "Quick sketch", "path": "Notes, the sketch button; q or {keys:quickSketch} anywhere"}
MORE_TOPICS.append({
    "id": "quick-sketch-saving",
    "keywords": (
        "save a sketch", "keep a sketch", "edit a sketch", "carry on a sketch", "sketch on a board", "draw on a picture",
        "annotate a picture", "download png", "copy a sketch", "sketch caption", "write under a sketch", "unsaved sketch", "lost a sketch",
    ),
    "body": (
        "A quick sketch can be kept in a note, put back in its place after a change, or taken out as a picture.\n"
        "## Save and carry on\n"
        "- Save as note keeps the sketch in a new note, with what you write in the box beside it. The box grows as you write.\n"
        "- Until then it is kept on this device: after a reload, Carry on brings it back.\n"
        "- In a note or document, / then Sketch draws one into the text.\n"
        "- To carry on, hover its picture in the note and press the button at its corner, then Draw on this picture.\n"
        "- More actions in the viewer has it too. Any other picture goes under the ink.\n"
        "- Save to the note puts the new one in its place, and Undo brings the old one back.\n"
        "- The marks travel inside the saved picture, without anything you covered up.\n"
        "## Take it elsewhere\n"
        "- Copy as a picture gives the picture alone. Download writes its caption above it.\n"
        "- More, Open on a board makes a board where each mark is an item."
    ),
    "badge": {"label": "Notes", "tab": "notes"},
})
TOPIC_META["quick-sketch-saving"] = {"title": "Keeping a sketch", "path": "Quick sketch, Save as note and the ⋯ menu"}


#: DOCUMENTS_PLAN item 11 (OPEN F1, s9-1110): equation numbers and references.
MORE_TOPICS.append({
    "id": "equation-numbers",
    "keywords": (
        "equation number", "number an equation", "label an equation", "eqref", "ref equation",
        "refer to an equation", "cite an equation", "cross reference", "tag equation", "label{",
    ),
    "body": (
        "Type \\label{name} inside a display equation ($$ ... $$) to number it.\n"
        "## Number and cite\n- The first labelled equation is (1), the next (2).\n"
        "- Add \\tag{A} to choose the number yourself.\n"
        "- \\eqref{name} or \\ref{name}, anywhere in the document, shows that number in Live and Read, and follows changes.\n"
        "- A name that no equation carries reads (?).\n"
        "- Typing \\ref{ or \\eqref{ lists the labels with their numbers.\n"
        "## Blocks\n- A $$ or \\begin{equation} block over several lines is drawn as the formula in Live too; press it for the source.\n"
        "- A \\begin{equation} block numbers itself in Read view, \\begin{equation*} does not."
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
        "Type /graph in a document, or write a code block marked graph, to plot a function.\n"
        "## What to type\n- One line is one curve: y = sin(a x), f(x) = x^2 / 10, or just x^3 - x.\n"
        "- Up to six curves.\n"
        "- A line such as a = 2 [0, 5] makes a slider named a, from 0 to 5. A third number sets the step.\n"
        "- x: -5..5 and y: -2 to 2 set the axes, and title: Waves adds a heading.\n"
        "- A line starting with # is a note to yourself.\n"
        "- Nothing is run: only numbers, x, the slider names and the usual functions are understood.\n"
        "## Read and move\n- Read and Live draw it as a picture; in Live, move the cursor into the block (or press the pencil) to edit the text.\n"
        "- Hover or touch the plot to read a value, and drag to pan.\n"
        "- Ctrl with the wheel, or the plus and minus buttons, zooms. The third button, or 0, resets.\n"
        "- A line it cannot read is listed under the plot with the reason, and the rest still draw."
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
        "Label a document's sections, link them, and draw them as a graph.\n"
        "## Label and link\n- Label a section by ending its heading or paragraph with ^ and a name, such as # Method ^method.\n"
        "- Link to this block in the / menu adds one for you.\n"
        "- Link from another labelled section with [[#^method|the numbers come from it]]. The words after the bar are the reason shown.\n"
        "- Press the link to go to that section; in Read the block is ringed where it is and the view stays Read.\n"
        "## See the links\n- The Outline tab's Section links lists every link with its reason; hover a row or a graph arrow to mark both sections, press a row to select them.\n"
        "- Type /section graph, or write a code block marked sections, to draw labelled sections as boxes and links as arrows.\n"
        "- Each arrow shows its reason. Press a box to go to it.\n"
        "- A title: line in the block is its caption.\n"
        "- A link to a name that is not in the document is listed and not drawn."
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
        "Type /notes table in a document, or write a code block marked base, to list the notes that share a property.\n"
        "## Choose notes\n- type: Book lists the notes whose properties say type: Book.\n"
        "- where: status = read narrows it. Give any number; all must hold, and a list property matches any of its values.\n"
        "- columns: author, rating chooses what to show.\n"
        "- sort: rating desc orders it (numbers and dates as such), and limit: 50 caps the rows at 300.\n"
        "- The first column is the note's name: press it to open the note.\n"
        "## Views\n- Table, Board and Calendar on the block switch the view and are kept in a view: line.\n"
        "- A board groups by group: status (a select or a list such as tags).\n"
        "- Drag a card to another column, or use its menu, to change that property in the note.\n"
        "- A calendar places notes by date: due.\n"
        "- Private notes never appear."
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
        "Type /saved search in a document, or write a code block marked query, to keep a search's results as a list in the page. Write a saved search's name (saved: Reading list), or search: with the words or operators to find.\n"
        "## Use it\n- limit: 20 shows more or fewer results, 50 at most.\n"
        "- The list shows notes and documents; press a title to open it.\n"
        "- It searches again each time the document saves, and the refresh button reads it on demand."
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
        "A flowchart's ... menu sets how its arrows and blocks are drawn.\n"
        "## Lines and spacing\n- Lines are Straight, Curved or Stepped, and Spacing is Compact or Roomy.\n"
        "- The chosen row is ticked, and pressing it again goes back to the usual.\n"
        "- Both are kept in the diagram's own text as front matter and Undo takes them back.\n"
        "- Wrap long lines, under Look in the ... menu or by the Wrap button beside Source, folds long Source lines onto the next row and hides their numbers.\n"
        "- A diagram's page menu keeps Download or print, Connections and History, and leaves out the writing switches, Read aloud and Extract notes.\n"
        "## Export and view\n- Export, beside Picture, List and Source, saves it as a PNG or an SVG, or copies it as a picture, as Mermaid or as SVG.\n- Its title and file name are the diagram's title, or the heading over it.\n"
        "- A picture larger than its pane (zoomed in, or big at Fit) shows a small overview in its lower left corner.\n"
        "- Press or drag the overview to move the picture.\n"
        "- A phone pans by finger instead.\n"
        "- Expand, at the end of the toolbar of a diagram in a document, opens it full screen with the same saving.\n"
        "- Collapse or Escape returns to the document where you left it."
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
        "A block's, group's or arrow's menu sets its name, look and links.\n"
        "## Blocks\n- A block's menu has Markdown text, which draws bold (two asterisks each side) and italic (one) in its name.\n"
        "- Write <br/> in a name for a line break.\n"
        "- The menu also has Class. A new name gets a pale blue look, written as a classDef line you can edit in Source.\n"
        "- Link takes an https address or [[a note]], and Open link follows it.\n"
        "- In a document, a block with a link is a button on the picture: it opens the link the same way.\n"
        "- A callback or javascript: click line stays a locked line.\n"
        "- Name:::class after a block is read as its class.\n"
        "## Icons\n- A node written with @{ icon: ... } is drawn with its label, and its line is kept as written.\n"
        "- No icon pack is bundled, so the icon itself is not drawn.\n"
        "## Groups and arrows\n- A group's menu has Direction: its blocks flow that way inside it (Mermaid ignores it when a block in the group is joined to one outside).\n"
        "- An arrow's menu has Animation (still, moving, slowly or quickly), written as e1@--> and an e1@{ animate: true } line.\n"
        "- The picture holds still when motion is reduced.\n"
        "- Mermaid has no setting for where an arrow's label sits.\n"
        "- On a sequence diagram, a participant's menu has Box (a named frame round it) and Number the messages.\n"
        "- A message's menu has Lifetime (it creates or destroys a participant), and a highlight block has Colour."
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
        "common formulas", "arrows", "relations", "sets and logic",
    ),
    "body": (
        "The equation editor writes maths as it will look.\n"
        "## Open it\n- It is the Equation tab of Calculator and equations (see that topic).\n"
        "- Use /equation in a note, document, board text or Chat box, a document's Insert menu, or Alt+= there and in Ask.\n"
        "- {keys:palette}, Insert equation opens it over the box you were in. {keys:palette}, Calculator and equations opens the same dialog on Sum.\n"
        "- Maths block or Inline maths in the / menu, or pressing a drawn equation, opens its field in place, with symbols and Remove. Enter keeps, Escape reverts.\n"
        "## Type the maths\n- Press a dotted box to fill it. Tab goes to the next and the arrows move through the equation.\n"
        "- Backspace in an empty box selects its whole structure, and a second removes it.\n"
        "- Type it plainly: a/b makes a fraction, and ^ and _ make a power or subscript.\n"
        "- LaTeX such as \\frac or \\alpha turns into the symbol as you type it.\n"
        "- The palette has Word's structures, braces, labelled arrows, common formulas and symbols, and Greek letters.\n"
        "- A selection goes into the first box.\n"
        "- A row of groups above the palette jumps to one. Pin, then a tile, makes a favourite, and Recent keeps the last ones.\n"
        "- The LaTeX button shows the raw TeX to edit, and the two stay in step.\n"
        "## Insert and save\n- Inline sits in the sentence, Display on its own line. Ctrl+Enter inserts; with no box behind it, Copy copies.\n"
        "- An equation made of numbers shows its value under the field.\n"
        "- It writes TeX between dollar signs, so the note stays plain text.\n"
        "- On a touch screen the field offers its own keyboard."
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
        "A paragraph can live in one document and be shown in others.\n"
        "## Make a copy\n- Put the cursor in the paragraph and choose Copy as synced block in the / menu. Link to this block makes a plain link.\n"
        "- It gets a short id at the end of its last line, and an embed of it is copied.\n"
        "- In another document paste it, or choose Paste synced block, and the paragraph appears as text you can press to edit.\n"
        "- The line under it names its document. Press it to open that.\n"
        "## Edit it\n- Save writes into the one original, so every place showing it follows at once, and that document's History has it.\n"
        "- In the original, a small pencil with a number shows where the id is hidden. It opens the same box.\n"
        "- If the paragraph changed somewhere else, Save is refused and your text stays in the box.\n"
        "- A paragraph is one block: a blank line in it is not allowed, and an empty one cannot be saved."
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
        "A document can sit under another one.\n"
        "## Make and move\n- A document's ... menu has Duplicate, New sub-page, Move under, Tags, Move to category and Move to bin.\n- It is the same in the Library's lists, the editor's list, and under This document on the open page.\n- On an open document Ctrl+P opens Print or export. Ctrl+click or middle-click a [[link]] opens it in its own window.\n"
        "- Duplicate makes a copy beside it, \"(copy)\" on its title. New sub-page opens a new document under it.\n"
        "- Move under picks a parent, and Move to the top level takes it out again.\n"
        "- In a document, type /subpage: it makes a sub-page and puts a link to it where you typed.\n"
        "## Find your way\n- A document with sub-pages has a small arrow in the list to show or hide them. They start hidden, and your choice is remembered.\n"
        "- A search shows its matches as a flat list.\n"
        "- At the top of a sub-page, its parents are shown after Documents. Press one to open it.\n"
        "- On a phone the nearest parent shows under the title, and its ... menu lists them all.\n"
        "## Limits and deleting\n- A page cannot go under itself or one of its own sub-pages, and Move under does not list them.\n"
        "- Sub-pages stay under their parents when two computers sync.\n"
        "- Deleting a document bins its sub-pages too, and restoring it brings them back. Deleting for good moves them to the top level.\n"
        "- Each move and each new sub-page can be undone."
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
        "A whiteboard or a mind map can sit in a document as a card.\n"
        "## Add and open\n- Choose Board or mind map in the / menu, or type an exclamation mark then [[board:12]], with the board's number.\n"
        "- Press the card to open the board in the Library, or press Edit here under it to change the board without leaving the document.\n"
        "- Edit in place, beside Edit here, opens the board in the document itself with the board's own tools, saved as you make each change.\n"
        "## Edit here\n- The board opens in a dialog over the document with its own toolbar, and its changes are saved as you make them, as on the Library page.\n"
        "- Press the X, or Escape when nothing on the board needs cancelling, to close. The card shows the board as it now is.\n"
        "- While the panel is open the board is not in the Library. Closing puts the Library back as it was.\n"
        "## Good to know\n- Each card keeps its own zoom, selection and undo, and two cards of one board show each other's edits.\n"
        "- Refresh, at the top of that window, reads the board again.\n"
        "- Typing there never goes into the document's undo. Escape returns to the button; pressing Edit in place again closes it.\n"
        "- If the board's tools cannot load, the card shows the board to read, with zoom and pan by corner buttons, Ctrl+wheel or plus and minus.\n"
        "- A board's Board menu, Write as a document, drafts a heading per frame and a paragraph per sticky, text box or note card."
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
        "Picture borders, board settings, page setup and export.\n"
        "## Picture border\n- Select a picture, then under Border in the Format panel set a Width in pixels and pick its Colour.\n"
        "- An empty width takes the border off.\n"
        "- The border is inside the picture's edge, follows rounded corners, and is kept in SVG, PNG, PDF and .drawio.\n"
        "## Board settings\n- With nothing selected, the Format panel shows the board's own: twelve named board styles, Grid and Page.\n"
        "- A board style recolours every shape, line, sticky and text box in one Undo step; unfilled shapes stay unfilled.\n"
        "- Grid size (4 to 200 pixels whatever the units, empty is 24) and Grid colour belong to this board.\n"
        "- Snap to grid, Shift with the arrow keys and the drawn grid use that size.\n"
        "- Guides (on by default), Page view (printed page frames) and Shadow for new items are kept on the board.\n"
        "- Paper (A4, A3, Letter, Legal or custom millimetres) and Direction set page frames and where PDF export starts.\n"
        "## Export and units\n- PNG export adds Border, Resolution (72, 96, 150 or 300 dpi) and Include a copy of the diagram.\n"
        "- That copy lets Insert, Diagram open it again. HTML saves an offline page with scroll to zoom and drag to pan.\n"
        "- View, Rulers shows rulers. Units under Grid sets what rulers and position and size fields show."
    ),
    "badge": {"label": "Whiteboard", "tab": "library"},
})
TOPIC_META["board-format-options"] = {"title": "Board format options", "path": "Whiteboard, Format panel"}
TOPIC_META["code-lint"] = {"title": "Lint warnings in a code file", "path": "A .js, .ts or .py file in the Library; Settings, Packages for Ruff"}
TOPIC_META["diagram-chart-kinds"] = {"title": "Blocks for Gantt, pie, state, class and ER diagrams", "path": "A diagram document, Blocks"}
TOPIC_META["ask-runs"] = {"title": "Asking about your runs", "path": "Chat"}

#: L-general-8600: every thing with two names, read from the one table (core/names.py), so a new pair is listed by itself.
def _names_from(first: str, until: str | None = None) -> str:
    """The pairs from one key up to another, a line each."""
    pairs = names.examples()
    keys = list(pairs)
    return "".join("- {}: {}.\n".format(*pairs[key]) for key in keys[keys.index(first) : keys.index(until) if until else None])


MORE_TOPICS.append({
    "id": "technical-names",
    "keywords": (
        "technical names", "technical name", "plain names", "plain name", "simple names", "simple name",
        "jargon", "other name", "was renamed", "used to be called", "compression", "quantisation", "quantization",
    ),
    "body": (
        "The app says things in plain words. Turn on Technical names in Settings, Appearance to read the technical ones instead.\n"
        "## The other name\n- Whichever shows, the other is in the thing's tooltip and in its '?' card.\n"
        "- Search, the palette and this Guide find a thing by either name.\n"
        "- The switch works at once, and is kept in this browser and in a settings file you export.\n"
        "## Models\n" + _names_from("keepAtlas", "withoutModel")
        + "## Search\n" + _names_from("withoutModel", "tidyAuto")
        + "## Tidying and speed\n" + _names_from("tidyAuto", "otherSearch")
        + "## Web search, storage and import\n" + _names_from("otherSearch", "copyNoteLink").rstrip()
    ),
    "badge": {"label": "Technical names", "section": "appearance", "target": "technical-names-toggle"},
})
MORE_TOPICS.append({
    "id": "technical-names-more",
    "keywords": ("names on a board", "names in documents", "technical names on a board"),
    "body": (
        "The rest of the things with two names; Plain and technical names has the switch and the names in Settings.\n"
        "## Notes, reminders and the dashboard\n" + _names_from("copyNoteLink", "putBackChange")
        + "## Documents and boards\n" + _names_from("putBackChange", "pkgPdf").rstrip()
    ),
    "badge": {"label": "Technical names", "section": "appearance", "target": "technical-names-toggle"},
})
MORE_TOPICS.append({
    "id": "technical-names-packages",
    "keywords": ("names of packages", "technical names of packages", "which library", "which libraries"),
    "body": (
        "What each package in Settings, Packages is called, and the program or model inside it.\n"
        "## Files, voice and search\n" + _names_from("pkgPdf", "pkgRunner")
        + "## Engines\n" + _names_from("pkgRunner", "pkgReads")
        + "## Pictures, code and languages\n" + _names_from("pkgReads", "pkgLocalModel")
        + "## Models and voices\n" + _names_from("pkgLocalModel", "pkgSpelling")
        + "## One for each language\n" + _names_from("pkgSpelling").rstrip()
    ),
    "badge": {"label": "Packages", "section": "extras"},
})
MORE_TOPICS.append({
    "id": "new-design",
    "keywords": (
        "new design", "new look", "old design", "old look", "redesign",
        "go back to the old design", "the app looks different",
    ),
    "body": (
        "The app has a new design: every page is laid out afresh.\n"
        "- To go back to the old one, turn off New design in Settings, Appearance. The app reloads to change.\n"
        "- Your notes, settings, theme and tools are the same in both.\n"
        "- The choice stays on this device, and the same switch brings the new one back."
    ),
    "badge": {"label": "New design", "section": "appearance", "target": "design-toggle"},
})
TOPIC_META["new-design"] = {"title": "The new design", "path": "Settings, Appearance, New design", "target": "design-toggle"}
TOPIC_META["technical-names"] = {"title": "Plain and technical names", "path": "Settings, Appearance, Technical names", "target": "technical-names-toggle"}
TOPIC_META["technical-names-more"] = {
    "title": "More plain and technical names", "path": "Settings, Appearance, Technical names", "target": "technical-names-toggle",
}
TOPIC_META["technical-names-packages"] = {"title": "Names of packages", "path": "Settings, Packages"}
