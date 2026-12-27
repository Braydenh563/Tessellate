"""The Guide's gaps from the engine probe, the status bar's networks entry and their
menu titles. Moved out of `help_topics_more.py` whole (a pure move, text and order
unchanged); `help_topics_more` extends `MORE_TOPICS` and `TOPIC_META` from here at
the point this block used to sit. Data only: no behaviour
(the screensaver's scenes are read from the page's list of them)."""

from __future__ import annotations

from tessellate.ai import screensaver_asks
from tessellate.core.citations import NAMES as CITE_STYLES
from tessellate.core.listing import listed

from tessellate.ai.help_topics_more_gaps_late import GAPS_LATE_META, GAPS_LATE_TOPICS

GAPS_TOPICS: list[dict] = []
GAPS_META: dict[str, dict] = {}

#: The acts Chat does from a sentence: generated from the act registry
#: (`ai/act_registry.py`, CHAT_PLAN decision 53), so a new act is in the Guide the
#: moment it is in the registry, and a renamed one cannot drift.
#: The Guide's gaps from the engine probe (CHAT_PLAN section 2, the help
#: row; `archive/agent-remaining/engine-probe-1010.md`): the phone, two computers,
#: encryption, deleting your data and sharing a note had no topic of their
#: own. `tests/test_guide_gaps.py` holds the probe's table at 1.0.
GAPS_TOPICS.extend([
    {
        "id": "ocr-correct",
        "keywords": (
            "correct the text", "correct a word", "fix a misread word", "ocr is wrong", "wrong word in a scan",
            "underlined words", "unsure words", "words to check", "save the reading", "save a scan as a note",
            "save a scan as a document", "put the reading back", "undo a correction", "see a word in the picture",
        ),
        "body": (
            "Correct what was read by typing in it: the OCR workspace shows picture and text side by side.\n"
            "## Find your place\n- Point at a word, or put the cursor in it, and to see it in the picture, and the other way round.\n"
            "- A dotted underline is a word the reader was unsure of: F8 goes to the next one, Shift+F8 to the one before.\n"
            "- Drag on the picture to read or describe one part.\n"
            "- Type a page number over the text or the picture, or pick one: both go to it.\n"
            "- Drag over the text to select across lines; select all twice takes every page.\n"
            "## Fix and keep\n- A correction saves itself, and the line under the text says so. Offline, it saves when the app is back.\n"
            "- {keys:undo} takes it back, Put back restores a section, and Undo my corrections (the ⋯) the whole page.\n"
            "- Save keeps it as a new note. The arrow beside Save keeps it as a document or adds it to a note you have.\n"
            "- The note names its file, and that link opens the picture beside its text.\n"
            "- On a phone Read, Copy, Ask and Save are along the foot.\n"
            "## Keys\n- Arrows turn pages, plus and minus zoom, 0 fits, F8 goes to the next word to check and Ctrl+F finds."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "address-names",
        "keywords": ("custom domain", "domain name", "localhost", "tessellate.localhost", "short name", "reverse proxy",
                     "caddy", "nginx", "traefik", "my own domain", "address names", "allowed hosts", "rename localhost"),
        "body": (
            "Settings, Account & security, Address names. It sets the name the app opens at.\n"
            "## A short name\n- The short name opens the app at name.localhost on this computer, with no DNS or hosts file.\n"
            "- Browsers answer every .localhost name themselves.\n"
            "- The app accepts only that one, and only from this computer.\n"
            "- With none set it opens at tessellate.localhost, or at 127.0.0.1 where that name does not work.\n"
            "- A new name is a new address, so you sign in once and per-browser settings start fresh; the window and tray use it from the next launch.\n"
            "## A domain\n- A domain is for a reverse proxy (Caddy, nginx, Traefik) that ends https and forwards here.\n"
            "- List the name it serves, such as notes.example.com, so the app accepts it.\n"
            "- The app does not get a certificate or open your router; the proxy does that.\n"
            "- Adding a domain asks for your password; removing one does not.\n"
            "- TESSELLATE_LOCAL_NAME and TESSELLATE_ALLOWED_HOSTS still work and win over the saved values."
        ),
        "badge": {"label": "Account & security", "section": "account"},
    },
    {
        "id": "phone",
        "keywords": ("phone", "on my phone", "mobile", "iphone", "android", "tablet", "ipad", "use it on my phone",
                     "install on my phone", "phone storage", "runs on my phone",
                     "public wifi", "public network", "allow a device", "new device"),
        "body": (
            "Your phone opens this computer's notebook over your own network.\n"
            "## Set it up\n- Turn on Allow other devices on this network (Settings, Account & security, Other devices).\n"
            "- Open the large address it shows on the phone and sign in with your password.\n"
            "- Copy and QR code sit beside it; Phone setup QR code installs the certificate.\n"
            "- Do this once per phone; a trusted address never warns again.\n"
            "- On iPhone, press Install the certificate in Safari on the lock screen and choose Allow.\n"
            "- Then in the iPhone's Settings: General, VPN and Device Management, Tessellate, Install.\n"
            "- Then switch it on in General, About, Certificate Trust Settings.\n"
            "- On Android, open the phone's own security settings: Encryption and credentials, Install a certificate, CA certificate.\n"
            "## Sign in and networks\n- The first sign-in waits, up to three minutes, until you choose Allow on this computer.\n"
            "- On a network you have not trusted (a cafe, an airport) nothing can reach the notebook until you trust it.\n"
            "- The Wi-Fi icon ({keys:lanPanel}) shows open, closed or off, with the switch, address and networks.\n"
            "- A phone's hotspot works too, with no restart.\n"
            "## If it cannot connect\n- Both must be on the same Wi-Fi, not a guest one, and the address must start with https.\n"
            "- This computer's firewall must let the app in; on Windows, choose Private networks.\n"
            "- Other devices shows one line to paste into an administrator Command Prompt.\n"
            "- On iPhone, allow Local Network (Privacy & Security) and pause VPN or ad-blocking apps.\n"
            "## What a phone can do\n- The phone reads and writes the same notebook, with changes showing within seconds.\n"
            "- Nothing goes through the internet, so the computer must be on.\n"
            "- Installing, restoring, quitting and similar settings say Not available on this device.\n"
            "- Nothing installs on the phone; search, models and notes stay on the computer.\n"
            "- A phone that connects once then stops is usually blocked by the Windows firewall."
        ),
        "badge": {"label": "Account & security", "section": "account"},
    },
    {
        "id": "two-computers",
        "keywords": ("keep two computers in step", "same notes on two computers", "two computers", "another computer", "second computer", "sync", "syncing", "laptop and desktop",
                     "move to a new computer", "new computer", "other computer", "use it on two"),
        "body": (
            "One notebook lives on one computer, in its data folder (Settings, About shows where).\n"
            "## Move or open\n- To move to a new computer, save a full backup and restore it there, or copy the data folder while the app is closed.\n"
            "- To use one notebook from a second computer, open it over your network: Settings, Account & security, Other devices.\n"
            "## Keep two level\n- To keep two notebooks level, Sync between computers (Settings, Import & export) has two ways in with one result.\n"
            "- Over the home network, turn on other devices on the other computer.\n"
            "- Type its address and password here and press Pair.\n"
            "- Check the certificate matches its Other devices, then Pair again; only then is the password sent.\n"
            "- Choose Allow on that computer, then press Sync now.\n"
            "- Sync through a folder is for computers not on one network: see Sync through a folder.\n"
            "## What comes over\n- Notes, documents, boards, reminders, links and attached files come over, each in its space.\n"
            "- A change on both keeps the later one; the other words go to History.\n"
            "- Paired while unlocked, each can open the other's private notes, which stay encrypted.\n"
            "- The paired notebook keeps your key: Remove ends its pass but cannot take the key back.\n"
            "- Re-encrypt private notes makes a new key.\n"
            "- Private notes never go into a folder."
        ),
        "badge": {"label": "Import & export", "section": "data"},
    },
    {
        "id": "encryption",
        "keywords": ("encrypted", "encryption", "is my data encrypted", "encrypt my notes", "is it secure", "secure",
                     "who can read my notes"),
        "body": (
            "Private notes are encrypted with a key made from your unlock password; without it their words cannot be read from the data folder.\n"
            "## What is sealed\n- Their tags are sealed the same way, out of the tag list.\n"
            "- A backup holds them only encrypted; copies made before this stay as they were.\n"
            "- Other notes are stored as they are written, in the data folder on your computer, so your disk's own encryption is what keeps them.\n"
            "- There is no switch that encrypts every note: Make private encrypts one.\n"
            "## Backups and keys\n- A full backup can be sealed with a password (Settings, Import & export).\n"
            "- A recovery key (Settings, Account & security) opens private notes if the password is forgotten, and Re-encrypt private notes makes a new key."
        ),
        "badge": {"label": "Account & security", "section": "account"},
    },
    {
        "id": "delete-data",
        "keywords": ("delete my data", "delete everything", "erase my data", "remove my data", "wipe", "uninstall",
                     "start over", "delete all my notes"),
        "body": (
            "Empty the notebook, or see where deleted things go first.\n"
            "## Delete everything\n- Your notebook is in the data folder (Settings, About shows where).\n"
            "- To empty the notebook, press Delete everything in Settings, Import & export.\n"
            "- It asks your password and DELETE, saves a copy first, and keeps password and settings.\n"
            "## The bin\n- Single things wait in the bin, where Restore brings one back. Undo works right after.\n"
            "- It clears after the time in Settings, General, Bin and chat history, or use Empty the bin.\n"
            "## What is removed\n- Spaces and what is in the bin go too. Backups stay.\n"
            "- The copy is Before deleting everything, with pictures, files and recordings in it.\n"
            "- The Undo restores it, and daily backups never push it out of the list.\n"
            "- There is no account to delete: it all lives on this computer.\n"
            "- Uninstalling the app keeps your notes, in the data folder, until you delete that folder.\n"
            "- Take a copy first with Export full backup (Settings, Import & export).\n"
            "- Nothing is kept anywhere else."
        ),
        "badge": {"label": "General", "section": "general"},
    },
    {
        "id": "share-note",
        "keywords": ("share a note", "share this note", "send a note", "share", "sharing", "give someone a note",
                     "email a note", "export one note", "export a note", "export this note", "export a single note",
                     "download a note", "download this note", "download .md", "download as word", "note as word", "save a note as markdown"),
        "body": (
            "Share a note as a file, by its address, or by opening the notebook on another device. Nothing goes through a server.\n"
            "## Send or show it\n- The note's menu, Download .md, saves a Markdown file, and Download as Word saves a .docx. Print or save as PDF opens the print dialog.\n## Several at once\n- Press Select, tick notes, then the bar's ... menu joins them into one, prints them, saves one Word file, or makes them private.\n- One category, tag or search: the menu beside a category or tag has Download .md and Print; the Notes ... menu does the same for what is listed.\n"
            "- A chat answer has both in its actions.\n"
            "- Or copy its address for someone opening this notebook with you.\n"
            "- Or let them open the notebook over your network (Settings, Account & security, Other devices)."
        ),
        "badge": {"label": "Import & export", "section": "data"},
    },
])
#: INBOX 896, 900: the status bar's Other devices icon and its networks,
#: a topic of its own so "lock" stays under the reply budget.
GAPS_TOPICS.append({
    "id": "lan-networks",
    "keywords": ("wifi icon", "lan icon", "lan mode", "trusted network", "untrusted network",
                 "trust a network", "trust this network", "stop trusting", "forget a network",
                 "turn off other devices", "other devices off", "lan off"),
    "body": (
        "Other devices, in the status bar's ⋯, says whether devices on your network can open the app.\n"
        "## The icon\n- Green is open, amber closed on this network (one you have not trusted, or none), plain off.\n"
        "- It stands beside the ⋯ while a device is using the app or asking to, or something is wrong.\n"
        "- It shows on this computer only.\n"
        "## The panel\n- Press it, or {keys:lanPanel}, for the switch, the address to type and Trust this network.\n"
        "- Two lists show one row per network, by Wi-Fi name where readable, with its address range.\n"
        "- Trusted networks have Stop trusting and Forget.\n"
        "- Untrusted networks, seen but kept closed, have Trust (asks your password) and Forget.\n"
        "## The switch\n- Off closes the port and signs other devices out, with no restart.\n"
        "- Losing Wi-Fi or joining an untrusted network closes the port by itself.\n"
        "- Left on and unused for {limit:lan_unused_days} days, it turns itself off and says so in the bell.\n"
        "- Each time a phone opens the app, the privacy receipt lists it as a connection coming in, with its address only.\n"
        "- A phone can never turn it on, trust a network or loosen a setting: those say Not available on this device.\n"
        "- A device outside your own network is never let in.\n"
        "- Turning it on or loosening it asks your password; resetting the password turns it off.\n"
        "## Limits\n- Ending a device's access does not take back a data key a paired notebook already has."
    ),
    "badge": {"label": "Account & security", "section": "account"},
})
GAPS_META.update({
    "searxng": {"title": "SearXNG", "path": "Settings, Web search, SearXNG"},
    "sign-in": {"title": "Signing in", "path": "Settings, Account & security, Signing in and locking"},
    "address-names": {"title": "A name instead of localhost", "path": "Settings, Account & security, Address names"},
    "lan-networks": {"title": "Other devices and networks", "path": "The status bar's ⋯, Other devices, or Settings, Account & security, Other devices"},
    "phone": {"title": "On your phone", "path": "Settings, Account & security, Other devices"},
    "two-computers": {"title": "Two computers", "path": "Settings, Import & export", "target": "sync-group"},
    "settings-reset": {"title": "Resetting and moving your settings", "path": "Settings, Import & export, Export your data", "target": "settings-file-group"},
    "encryption": {"title": "What is encrypted", "path": "Settings, Account & security"},
    "delete-data": {"title": "Deleting your data", "path": "Settings, General, Bin and chat history"},
    "share-note": {"title": "Sharing a note", "path": "A note's menu, Download .md"},
})

#: Held directives (the owner, 2026-12-07, INBOX): said once in a conversation,
#: kept for it on every surface (`ai/chat_directives.py`).
GAPS_TOPICS.append({
    "id": "held-directives",
    "keywords": (
        "talk like a pirate", "talking like a pirate", "stop talking like", "pirate", "24 hour time", "24 hour clock", "british spelling", "american spelling",
        "be brief", "shorter answers", "talk normally", "stop that", "just this chat", "in this chat only",
        "keep it for this chat", "speak to me like", "from now on", "metric units", "make it shorter",
    ),
    "body": (
        "Tell any conversation how to answer and it keeps doing so there until you say stop.\n"
        "## What to say\n- \"talk like a pirate\", \"give me the time in 24 hour time\", \"use British spelling\" or \"be brief\".\n"
        "- Or \"use metric\", \"dates day first\", \"call me Captain in this chat\".\n"
        "- It holds in Chat, Ask, the popup agent, the Guide and the documents assistant, even reopened.\n"
        "- It asks once, as two chips: Just this chat, or Always; typing either works.\n"
        "- Always saves it in Settings, What it knows about you, which every chat reads, model or not.\n"
        "## Stop it\n- \"stop the pirate talk\" ends one; \"stop that\" or \"talk normally\" ends them all.\n"
        "- \"stop using British spelling\" turns a saved one off here; \"forget British spelling\" for good.\n"
        "- \"what's on today in 24 hour time\" is for that answer only; \"make it shorter\" repeats the last.\n"
        "- Notes, documents, drafts, autocorrect and edits are never changed by any of it."
    ),
    "badge": {"label": "What it knows about you", "section": "memory"},
})
GAPS_META["held-directives"] = {"title": "Talking your way in a conversation", "path": "Any chat, or Settings, What it knows about you"}

#: L-chat-627: decisions asked about like a database (moved here whole from
#: `help_topics_more.py`, which is at its size cap).
GAPS_TOPICS.append({
    "id": "ask-decisions",
    "keywords": ("my decisions", "decisions with dates", "every time i changed my mind", "how many times did i change", "decisions i reversed", "first decision", "decisions as a table", "decisions from meetings", "last 12 notes", "notes as a table", "sorted by", "group by", "average words",
                 "any lacking tags", "notes with no tag", "untagged notes", "biggest file", "which category is empty", "how many contacts", "longest recording"),
    "body": (
        "Ask in Chat, Ask or the Statistics page about anything the notebook keeps, like a table: notes, documents, boards, files, recordings, reminders, goals, contacts, bookmarks, chats, links, tags, categories, spaces, note groups, flashcards, entities and revisions.\n"
        "## What you can ask\n- Any wording works, with or without a model. The answer says what it understood (\"notes with no tag, newest first\").\n"
        "- What is missing: \"any lacking tags?\", \"contacts with no birthday\", \"which category is empty\".\n"
        "- One thing's details: \"how big is the lease scan\", \"Lena's phone number\".\n"
        "- Compare (\"more notes in Work or Garden\") and go on (\"only the ones from June\", \"which is the longest\").\n"
        "- Filter (tagged, in a category, containing a word, over 20 words, \"before 2026\", \"older than June\", about a meaning).\n"
        "- Sort (by words, oldest first) or pick (the last 12, the 3 longest, skip the first 2).\n"
        "- Count, total or average, group (by month or category) and add linked notes.\n"
        "- Show it as a table with the columns you name.\n"
        "## Decisions\n- Decisions include every change of mind, reversals and those from meetings."
    ),
    "badge": {"label": "Chat", "tab": "chat"},
})
GAPS_META["ask-decisions"] = {"title": "Asking for records and decisions", "path": "Chat"}

#: L-chat-633: reply-layout.js, answer layouts under a chat answer.
GAPS_TOPICS.append({
    "id": "answer-layouts",
    "keywords": ("answer layout", "notes as a timeline", "a note as a record", "show my notes as cards", "notes as a table", "last 12 notes", "longest notes", "cool layout", "are my notes getting longer", "how do my goals compare", "what are my notes missing", "what is unfinished", "longest title", "random notes"),
    "body": (
        "A chat answer that lists notes or figures draws them under its words, with a model or without.\n"
        "## The layouts\n- Show me the last 12 notes I wrote draws them as cards, and each card opens its note.\n"
        "- What are my longest notes draws a table with figures, with Copy and CSV in the table's bar.\n"
        "- What did I write between 1 and 10 December draws a timeline of those notes by day.\n"
        "- Naming one note, as in Show me the Project sync note, draws its facts.\n"
        "- A list the cards already show comes down to a one-line lead.\n"
        "## Trends and gaps\n- \"Are my notes getting longer\", \"am I writing more or less each month\" and \"how do my goals compare\" answer with the figures in a table.\n"
        "- \"What are my notes missing\" and \"what is unfinished\" name what has a gap, and \"who do I have the most details for\" ranks contacts.\n"
        "- \"Longest title\" ranks titles, and \"3 random notes about travel\" picks that many.\n"
        "## Coming back\n- The words are the same with or without a model.\n"
        "- Statistics tiles and layouts return when you reopen the chat; two asks in one message each get theirs.\n"
        "## Long blocks\n- With no model, a long block folds to its first sentence and length.\n"
        "- Press it to read the whole.\n"
        "- A model's own answer is never folded; only its thinking is, under Thinking."
    ),
    "badge": {"label": "Chat", "tab": "chat"},
})
GAPS_META["answer-layouts"] = {"title": "Answer layouts: note cards and tables", "path": "Chat, under an answer"}

#: L-chat-630: reminders asked about like a database.
GAPS_TOPICS.append({
    "id": "ask-reminders",
    "keywords": ("reminders i finished", "how many reminders have i done", "reminders as a table", "my next reminder", "reminders with status", "reminders i made", "done reminders this month"),
    "body": (
        "Ask Chat about your reminders in any wording; it answers from the list, with or without a model.\n"
        "## Lists\n- Ask for finished ones, a period (this month, in November), how many, or the next few.\n"
        "- Ask for the first or last made, oldest or latest first.\n"
        "- A table takes the columns you name (reminder, due, made, done, status).\n"
        "- \"What's on tomorrow morning?\" lists that part of the day.\n"
        "- \"What's due for the car?\" lists the reminders that name it.\n"
        "## Dates and rates\n- After an answer that gives a day, \"remind me a month before\" (or two weeks, or the day before) counts back from it.\n"
        "- \"How often should I feed the starter?\" gives the rate a note states, such as every 12 hours."
    ),
    "badge": {"label": "Chat", "tab": "chat"},
})
GAPS_META["ask-reminders"] = {"title": "Asking about your reminders", "path": "Chat"}

#: L-chat-628: money asked about like a database.
GAPS_TOPICS.append({
    "id": "ask-money",
    "keywords": ("my spending", "spending by month", "biggest expense", "budgets as a table", "how much has my rent changed", "total spent on", "amounts over"),
    "body": (
        "Ask Chat about money in your notes in any wording, with or without a model.\n"
        "## What you can ask\n- One category by month, a month's biggest or smallest, a total or average.\n"
        "- How a figure changed, amounts over a figure, the top three, or by category.\n"
        "- Oldest or newest first, just the number, or a table with your columns (month, groceries, rent).\n"
        "## What counts\n- An amount is a figure with a currency sign in a sentence, or a line such as Groceries 420 in a budget note."
    ),
    "badge": {"label": "Chat", "tab": "chat"},
})
GAPS_META["ask-money"] = {"title": "Asking about your money", "path": "Chat"}

#: L-chat-3668: saved quizzes and flashcards come back for spaced review.
GAPS_TOPICS.append({
    "id": "study-review",
    "keywords": ("due for review", "review queue", "spaced repetition", "what should i review"),
    "body": (
        "Quizzes and flashcard decks you save from Chat come back for review on a spaced schedule, with or without a model.\n"
        "## Review\n- Ask “what's due for review” for the sets due today, each with a chip that starts it.\n"
        "- A new set is due the next day.\n"
        "- Four in five or better, or every card got, waits longer: 1, 3, 7, 14, 30, then 60 days.\n"
        "- A weaker quiz comes back tomorrow.\n"
        "## Cards from notes\n- A note's ⋯ menu, Add to review, turns its questions and definitions into cards.\n"
        "- Find anything, Review due cards: Space shows the answer, 1 to 4 grade it, and the note's name opens the note.\n"
        "## Your sets\n- The Library card says when a set is next due.\n"
        "- Make a note private and its quizzes and decks are sealed with it, and open again with it."
    ),
    "badge": {"label": "Chat", "tab": "chat"},
})
GAPS_META["study-review"] = {"title": "Spaced review", "path": "Chat"}

#: The owner, 2026-12-13: tables, pictures, files, figures and checklists inside notes, cited as cards.
GAPS_TOPICS.append({
    "id": "answer-items",
    "keywords": ("show me my tables", "my reminders in the answer", "open a reminder from an answer", "notes with images", "the table in", "what files do i have about", "item cards", "table in the answer", "cards in chat", "my checklists", "my diagrams in notes", "documents in matching records"),
    "body": (
        "Chat reads the tables, pictures, files, Mermaid figures and checklists in your notes. They are numbered per note (Table 1, Image 2).\n"
        "## Ask for one\n- Ask “show me my tables”, “notes with images”, “what files do I have about Lisbon”.\n"
        "- “the second table in Budget 2026” quotes that table, cited as Table 2 in its note.\n"
        "- Each item is a card with first rows, a thumbnail or first ticks.\n"
        "- In the note opens the note at that item; Open file opens a file.\n"
        "- The cards come with or without a model, also for a quoted table of a cited note.\n"
        "- Only pictures and files kept in this notebook are shown.\n"
        "## Matching records\n- Matching records lists more than notes, such as documents, boards, recordings, reminders, contacts and saved chats.\n"
        "- Also diagrams, code files, mind maps, files, images, bookmarks, goals, spaces, saved searches and templates.\n"
        "- A card needs every word of the question in it, or a citation; its kind shows and it opens.\n"
        "- A linked note counts when its words, tags or category name the topic.\n"
        "- With the search model on, documents, files, images, recordings, bookmarks, reminders and goals also match by meaning.\n"
        "- Chats, spaces, searches, templates and meaning-only finds are listed, not read; never the open chat.\n"
        "## In the answer\n- The answer reads them too, with a model or without, naming each by kind; its mark opens it.\n"
        "- An empty board or mind map is named as empty.\n"
        "- List my gym stuff names notes, documents, boards, files and reminders.\n"
        "- A reminder, goal, document, board, file, picture, recording, bookmark or contact named is a link.\n"
        "- A reminder card shows when it is due, with Done and Tomorrow, also in Chat's Sources."
    ),
    "badge": {"label": "Chat", "tab": "chat"},
})
GAPS_META["answer-items"] = {"title": "Tables, pictures and files in answers", "path": "Chat, under an answer"}

#: L-documents-300: the AI panel's Ask mode (documents-ai.js, routes_document_ask.py).
GAPS_TOPICS.append({
    "id": "document-ai-ask",
    "keywords": (
        "ask the document", "ask about this document", "question about a document", "ai panel ask", "ask mode",
        "document thread", "answer from the document", "clear the thread",
    ),
    "body": (
        "The AI panel in a document has two modes at the top: Edit and Ask.\n"
        "## The two modes\n- Edit is the panel as it has always been: Atlas proposes a change and you accept or discard it.\n"
        "- Ask answers a question about the document and never proposes a change.\n"
        "## Ask\n- Type the question and press Ask (or Enter).\n"
        "- Atlas answers from the document's text only, and says so when the document does not say.\n"
        "- Each question and answer is kept in a thread for that document, newest at the bottom.\n"
        "- The thread is still there when you open the panel again, even after a reload.\n"
        "- The ... menu above the thread has Clear, which empties it.\n"
        "- The mode you chose is remembered for each document until the app is closed.\n"
        "- Ask needs a model: with none running it says so and keeps nothing.\n"
        "- Answers are shown as text with Markdown formatting, and the document itself is never changed."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
GAPS_META["document-ai-ask"] = {"title": "Ask a question about a document", "path": "Library tab, Documents, the AI button, Ask"}
#: L-documents-251: footnotes, citations, References, the signature block and the print setup's page options.
GAPS_TOPICS.append({
    "id": "document-notes",
    "keywords": ("footnote", "footnotes", "renumber footnotes", "signature block", "signature line"),
    "body": (
        "In a document, Insert (the / menu) has Footnote, Renumber footnotes and Signature block, and the command palette has the same.\n"
        "## Footnotes\n- Footnote (Ctrl+Alt+E) puts a numbered mark after the selection and its empty text at the end.\n"
        "- It renumbers numbered footnotes in reading order. Named ones such as [^note] and anything in code are left alone.\n"
        "- Renumber footnotes does that on demand.\n"
        "- Footnotes side by side read 1, 2, and three or more in a row read 1\u20133.\n"
        "- A source has its own form and styles: see Citing sources.\n"
        "## Signature and printing\n- Signature block adds a line to sign on, a name line and today's date; a picture of a signature is the ordinary Image row.\n"
        "- What stands in the margins of a print (the title, the page number, a different first page) is under printing a document."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
#: L-documents-9600, 9601: citing outgrew the footnotes' topic.
GAPS_TOPICS.append({
    "id": "document-citing",
    "keywords": ("cite a source", "citation", "references list", "reference list", "bibliography", "citation by key", "citation style", "apa", "harvard", "apa 6", "apa 7", "mla", "chicago", "cite a page", "add a citation style", "csl", "bibtex", "ris", "doi", "zotero"),
    "body": (
        "Press Cite in the bar over the page, or type /cite. Pick a source used here, anything kept here, or a new one.\n"
        "## The source\n- Its form takes the title, authors, date, place and page, and shows how the source will read.\n"
        "- A clipped page or a saved link fills in what its page says of itself.\n"
        "- Paste a BibTeX or RIS entry in the search or the form, and the form is filled in.\n"
        "- With an address or a DOI, Look it up asks the web for the title, authors and day. It needs Settings, Web search.\n"
        "- In Edit, press a citation or its source to change it.\n"
        f"## Citation styles\n- References, Citation style (also in the form and in Properties) has {listed(list(CITE_STYLES.values()), 'or')}.\n"
        "- A document's first source starts in the style you chose last, APA 7 until then. The form shows it and can change it.\n"
        "- Its Add a style takes a .csl file (zotero.org/styles has them); Remove takes one out.\n"
        "- Another style rewrites every citation and puts the sources in its order: by name, or as first cited for numbers.\n"
        "- Sources cited side by side, with or without a space, share one mark: 1, 2 or (Ito, 2019; Lee, 2020). A page stands inside it.\n"
        "- Print, Word and Markdown files are written in the same style. Word's References tab can edit them, and a .docx added in the Library brings them back.\n"
        "- Word knows no MLA after the seventh and no APA after the sixth, so it changes to those if it updates such a file.\n"
        "## As text\n- Write [@key, p. 12] to name a page, and [-@key] when the sentence already names the author.\n"
        "- A source is one line: [@lee-2020]: Lee, Kim; Ito, Ren (2020). \"Short naps\". In Sleep, 12(3), 44-59. <https://address>.\n"
        "- Any other wording is kept and listed as typed. A cited key with no source reads key (no source yet).\n"
        "- Citation by key puts [@key] at the cursor, and [@a; @b] reads as one citation; Bibliography adds or refreshes the list at the end."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
GAPS_META["document-citing"] = {"title": "Citing sources", "path": "A document, Cite"}
GAPS_META["document-notes"] = {"title": "Footnotes and signatures", "path": "A document, Insert"}
#: L-documents-254: columns on a selection or the whole document, and the page break command.
GAPS_TOPICS.append({
    "id": "document-columns",
    "keywords": ("columns", "two columns", "three columns", "remove columns", "columns property", "page break", "newpage", "new page", "newspaper columns"),
    "body": (
        "In a document, Insert (the / menu) and the command palette have Columns and Page break.\n"
        "## Columns\n- Columns with lines selected makes a two-column block, split at the blank line nearest the middle.\n"
        "- The block is plain text: :::columns, :::column and :::.\n"
        "- Inside a block, Columns offers Two columns, Three columns and Remove columns, which keeps the text in order.\n"
        "- For the whole document, open Insert, Properties and choose Two columns, Three columns or One column.\n"
        "- That writes columns: 2 or columns: 3 in the front matter.\n"
        "- Whole-document columns show in Read, print and PDF. Headings stay whole; tables, code and title span all columns.\n"
        "- Editing stays one column.\n"
        "## Headings and breaks\n- The headings row sets one font, size and colour for every heading, kept as heading-font, heading-size and heading-color.\n"
        "- The keep with next row says where a page or column may break. Headings stay with the next block by default.\n"
        "- Or headings and colon lines do, or neither (keep-with-next: lead-ins or off).\n"
        "- Both rows apply to Read with columns, print, the HTML export and Word; Edit draws the headings row too.\n"
        "- Page break writes \\newpage on its own line. Live view draws a Page break rule when the cursor is away.\n"
        "- Read view shows a thin dashed rule, and print or PDF starts a new page with no rule.\n"
        "- Page break has no key of its own: Ctrl+Enter already leaves a table and runs a cell in a code file."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
GAPS_META["document-columns"] = {"title": "Columns and page breaks", "path": "A document, Insert, Columns and Page break; Properties, columns"}
#: L-chat-842: writing guides, the instructions the AI writes to (named so they are
#: not confused with the Guide, this help chat).
GAPS_TOPICS.append({
    "id": "writing-guides",
    "keywords": ("writing guide", "writing guides", "guide for writing", "assignment guide", "latex guide", "diagram guide",
                 "meeting notes guide", "house style", "style guide", "few-shot examples", "examples for the ai"),
    "body": (
        "Writing guides are instructions the AI follows while it writes: four come with the app (Assignment, LaTeX, Diagram and Meeting notes).\n"
        "## Your guides\n- Settings, Skills, Writing guides lists them.\n"
        "- Add one with a name, when it applies (a few words, comma separated) and what it asks.\n"
        "- A guide can carry examples; Send the examples too sends them, taking room from your notes.\n"
        "- Edit opens a guide in its own row, with Save and Cancel; Reset brings a built-in back.\n"
        "## Use one\n- In Chat, a request a guide fits offers Use the guide under the box.\n"
        "- Up to three stay on as chips until you remove them.\n"
        "- In a document, the AI panel's Writing guide picker applies one to an edit."
    ),
    "badge": {"label": "Skills", "section": "skills"},
})
#: The owner, 2026-12-22: "there is no way to cancel edits on writing guides in settings".
GAPS_TOPICS.append({
    "id": "settings-row-edit",
    "keywords": ("edit a skill", "edit a persona", "edit a writing guide", "edit a memory", "cancel an edit", "cancel editing",
                 "discard an edit", "rename a skill", "edit something in settings"),
    "body": (
        "Edit on a row in Settings opens that item in its own place in the list.\n"
        "- This covers writing guides, skills, personas, templates, memories, learned things and Adapt to me lines.\n"
        "- Save keeps it; Cancel or Escape puts the row back, asking first when words would be lost.\n"
        "- The Add form under a list only makes new items, so a name the list already has is refused there.\n"
        "- A saved edit can be undone from its message or Recent changes."
    ),
    "badge": {"label": "Skills", "section": "skills"},
})
GAPS_META["settings-row-edit"] = {"title": "Editing an item in Settings", "path": "Settings, Skills, Your skills"}
GAPS_TOPICS.append({
    "id": "persona-draft",
    "keywords": ("generate a persona", "draft a persona", "make a persona", "create a persona", "write a persona for me", "persona with atlas",
                 "new persona from a few words"),
    "body": (
        "Draft with Atlas makes a persona from a few words, such as a blunt editor who hates adverbs.\n"
        "- Type them in Settings, Personas, Add your own.\n"
        "- The button fills in a name and a prompt for you to edit; nothing is saved until you press Add persona.\n"
        "- The dice beside Name picks a random one.\n"
        "- Stop ends a draft part way and Undo puts back what the form held.\n"
        "- With no model connected the draft is put together from your words alone and the form says so."
    ),
    "badge": {"label": "Personas", "section": "personas"},
})
GAPS_META["persona-draft"] = {"title": "Drafting a persona", "path": "Settings, Personas, Add your own"}
GAPS_META["writing-guides"] = {"title": "Writing guides", "path": "Settings, Skills, Writing guides; Chat, Use the guide; a document, AI panel"}


#: L-chat-2223: the three concepts the Guide had no topic for, so "what is a note" and "how do I make a note
#: private" open on the answer, not on Capture or Board history.
GAPS_TOPICS.extend([
    {
        "id": "what-is-note",
        "keywords": ("what is a note", "what are notes", "what's a note", "whats a note", "what is a notebook", "explain notes", "what do notes hold"),
        "body": (
            "A note is one piece of writing in your notebook: a title, a body, tags and a category, with links to other notes.\n"
            "- Add one from Capture or the New note button, or just say it in Chat.\n"
            "- Notes are saved on this computer; the AI files them (tags and category) and Atlas answers from them.\n"
            "- Documents and boards are separate kinds of item in Library, and a private note is sealed with your password."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "what-is-board",
        "keywords": ("what is a board", "what are boards", "what's a board", "whats a board", "explain boards", "what is a mind map", "what is a map", "what's a map", "whats a map", "what is a whiteboard"),
        "body": (
            "A board is a pannable canvas in Library, Boards & maps, for sticky notes, sketches, shapes and note cards, joined by connectors.\n"
            "## Start one\n- Press New board to start a blank one or pick a template.\n"
            "- Boards and mind maps are the same kind of thing: a map can be drawn on, and a board branched with Tab.\n"
            "- A board is not a note: it has its own history, and a note card on a board still opens the real note.\n"
            "- Paste or drop an image straight onto a board. Everything on a board stays searchable.\n"
            "- A connector follows whatever it joins, even when rotated.\n"
            "## The board list\n- Drag a card, or press Alt+Up or Alt+Down on it, to put the list in your own order. Ctrl+C copies a card.\n"
            "- The Tray in the status bar's ⋯ holds cards while you change page.\n"
            "## The top bar\n- From the left: Boards (back to the list), which board or map to show, Insert, Edit, Arrange, View and Board.\n"
            "- Then Sidebar (shapes, icons, frames, your notes and layers), the Format panel and Present.\n"
            "- Edit has undo, select, duplicate and delete. Board has duplicate, export, clear and help.\n"
            "- View switches the grid (Ctrl+'), rulers and panels. Only the board (Ctrl+\\) hides every control until you press Show the controls.\n- Look only is in the Board menu, and as Open to look at in a board's menu in the list.\n- Nothing can be moved or deleted while it is on. It stays so until you press Edit on the top bar.\n"
            "- On a phone, More board commands holds the rest.\n"
            "- Right-click anything (hold on a touch screen) for its menu. Ctrl+K finds any board action by name."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "private-note",
        "keywords": ("make a note private", "make note private", "make it private", "make private"),
        "body": (
            "Open the note's menu and pick Make private: the note is sealed with your password.\n"
            "## What changes\n- It leaves search, the graph, the timeline and Atlas until you open it again.\n"
            "- Make readable takes it back.\n- A copy, a continued thought or a saved selection from it is private too. It cannot be expanded into a document or split.\n- Its reminders say A private reminder while the notebook is locked.\n"
            "## Copies and exports\n- A backup made before still has the text: Make private counts them and offers a fresh one in their place.\n"
            "- An export says how many private notes it would write as readable text, and can leave them out.\n"
            "- A board's card only reads Private note.\n"
            "- python -m tessellate --export writes them without text; --leave-private drops them.\n"
            "## Many notes\n- To keep many notes private, use a private space (Private spaces).\n"
            "- Atlas cannot make a note private from Chat; use the menu."
        ),
        "badge": {"label": "Account & security", "section": "account"},
    },
    {
        "id": "needle",
        "keywords": ("needle",),
        "body": (
            "Needle is the package Tool calling without Ollama (about {size:needle}, in Settings, Packages).\n"
            "- It is a small model that picks and fills the app's tools, with no model server.\n"
            "- It runs tools; it does not write replies.\n"
            "- On Windows, Setup offers it too, and carries it, so it needs no network there."
        ),
        "badge": {"label": "Packages", "section": "extras"},
    },
    {
        "id": "plan-mode",
        "keywords": ("plan mode",),
        "body": (
            "Plan mode is the Plan button in Chat: your next request has its steps shown first, before anything is done.\n"
            "- It needs a model, and turning it on switches Chat to Agent.\n"
            "- It is also Plan first in the / menu."
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    },
    {
        "id": "markdown",
        "keywords": ("markdown", "add a table"),
        "body": (
            "Notes and documents take Markdown: # makes a heading, - a list, - [ ] a to-do, two asterisks round a word bold and [[ a link to a note.\n"
            "- Type / for the block menu: headings, lists, Table, Chart, callouts and more.\n"
            "- To add a table, type / in a note or a document and pick Table; on a board, Insert, Table."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "merge-duplicate",
        "keywords": ("merge notes", "combine notes", "duplicate a note"),
        "body": (
            "Two notes, or up to twenty, become one from the notes list.\n"
            "## Merge\n- In Notes, choose Select, tick them, then More, Merge into one note. The first one ticked keeps its place.\n"
            "- Tidy, Near-duplicate notes finds the ones that say much the same. Tags are kept, the others go to the bin, and Undo is offered.\n"
            "## Compare first\n- Tick two notes and choose More, Compare two notes, or press Compare on a pair in Tidy.\n"
            "## Copy one\n"
            "- To duplicate a note, open its three-dot menu and choose Duplicate."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "app-language",
        "keywords": ("app language", "interface language"),
        "body": (
            "The app's menus and help are in English only; there is no interface language setting.\n"
            "- Spelling can also check French, German and Spanish (Settings, Packages), and dictation and Translate each have their own language choice."
        ),
        "badge": {"label": "Packages", "section": "extras"},
    },
])
GAPS_META.update({
    "needle": {"title": "{name:pkgTools}", "path": "Settings, Packages"},
    "plan-mode": {"title": "Plan mode", "path": "Chat tab, Plan"},
    "markdown": {"title": "Markdown and the / menu", "path": "A note or a document"},
    "merge-duplicate": {"title": "Merging and duplicating notes", "path": "Notes tab, Tidy"},
    "app-language": {"title": "The app's language", "path": "Settings, Packages"},
    "what-is-note": {"title": "What a note is", "path": "Capture"},
    "what-is-board": {"title": "What a board is", "path": "Library, Boards & maps"},
    "private-note": {"title": "Making a note private", "path": "The note's menu, Make private"},
})

GAPS_TOPICS.append(
    {
        "id": "adapt",
        "keywords": (
            "adapt to me", "adapting to me", "adapts to you", "learned about me", "what it learned about me",
            "stop learning", "ignore what it learned", "forget what it learned", "reset what it learned",
            "learned about my writing", "what it learned about your writing", "learned words", "word preferences",
        ),
        "body": (
            "Settings, What it knows about you has a group, Learned from you, from what you do.\n"
            "## What it lists\n- Word suggestions come first, with writing guides linked there: add one or turn it up or down.\n"
            "- Answer styles you asked for are in What it remembers, at the top of the page.\n"
            "- Pick a style, or turn one up or down (shorter or longer, friendlier or formal).\n"
            "- Suggestion pacing, Filing corrections, Dismissed suggestions and Search lessons come next.\n"
            "- New note defaults guess a category, taken unless pressed off, and offer tags with a plus.\n"
            "- Home moves your most used widgets and tab up and opens them first; moved widgets stay.\n"
            "- Answer defaults: asking shorter, longer or plainer three times running sets it, with Undo.\n"
            "## Manage a row\n- Every row says why it is there.\n"
            "- A row's menu edits (where allowed) or forgets it; Forget all drops a group, each with Undo.\n"
            "- Learn from what I do, under Stop learning, stops it and ignores what it learned; switching on brings it back.\n"
            "- Private notes never feed any of it."
        ),
        "badge": {"label": "Learned from you", "section": "memory", "target": "settings-adapt"},
    }
)
GAPS_META["adapt"] = {"title": "Learned from you", "path": "Settings, What it knows about you"}

GAPS_TOPICS.append(
    {
        "id": "app-packages",
        "keywords": (
            "comes with the app", "came with the app", "turn off search by meaning", "newer version of a package",
            "newer model", "update the model", "update bge small", "bundled model", "files missing", "search files are missing",
            "offline from the first launch",
        ),
        "body": (
            "The installer carries search by meaning (BGE Small and ONNX Runtime) and speech detection. Both work offline from the first launch with nothing to download.\n"
            "## Their rows\n- In Settings, Packages their rows say Comes with the app, with version, size and licence.\n"
            "- A row's ⋯ has Turn off (nothing is removed; Turn on brings it back, both with Undo).\n"
            "- Check for a newer version asks GitHub only when pressed, never under the Offline lock.\n"
            "- It also has Choose another model for search, Download again for speech, and Remove your own copy.\n"
            "## Missing or updated\n- Files missing means the search files are gone or damaged.\n"
            "- Download the missing files fetches them ({limit:search_model_size}).\n"
            "- If you said no to that download before the app carried it, search by meaning starts turned off.\n"
            "- A newer model is checked before use, and the app's own stays; notes are not read again.\n"
            "- ONNX Runtime itself arrives with an app update.\n"
            "- A copy run from source has none of this: there the same rows have Install."
        ),
        "badge": {"label": "Packages", "section": "extras"},
    }
)
GAPS_META["app-packages"] = {"title": "What comes with the app", "path": "Settings, Packages"}

GAPS_TOPICS.append(
    {
        "id": "private-by-default",
        "keywords": (
            "new notes start private", "private by default", "make all notes private", "every new note private",
            "lock all my notes", "list my private notes",
        ),
        "body": (
            "New notes start private (Settings, Account & security) seals every new note from its first save. It is off by default.\n"
            "- Such a note is not filed or searched.\n"
            "- The Private row in the Notes sidebar lists them.\n"
            "- Make all notes private, beside it, locks every ordinary note after a confirm.\n"
            "- The app must be unlocked for it. A note's own menu makes it an ordinary note again."
        ),
        "badge": {"label": "Account & security", "section": "account"},
    }
)
GAPS_META["private-by-default"] = {"title": "New notes start private", "path": "Settings, Account & security"}
GAPS_META["ocr-correct"] = {"title": "Correct and keep what was read", "path": "The OCR workspace, the text beside the picture"}



def _scenes_said(**named: str) -> str:
    """The scenes of these groups, from the page's one list of them, a dozen to a line."""
    lines = []
    for group, said in named.items():
        names = [scene["name"] for scene in screensaver_asks.SCENES.values() if scene["group"] == group]
        lines.extend(
            f"- {'And' if start else said}: {', '.join(names[start : start + 12])}.\n" for start in range(0, len(names), 12)
        )
    return "".join(lines)


GAPS_TOPICS.append(
    {
        "id": "screensaver",
        "keywords": (
            "screensaver", "screen saver", "lock screen picture", "lock screen scene", "companion home on the lock screen",
            "start the screensaver", "turn off the screensaver", "idle scene", "shuffle the screensavers", "logo on the screensaver", "screensaver settings", "screensaver minutes",
        ),
        "body": (
            "A quiet scene over the whole window after the lock screen has stood a while, three minutes unless you change it.\n"
            "## Start and stop\n"
            "- Press {keys:screensaver}, or Start screensaver in the command palette or Find anything.\n"
            "- Right-click Lock in the top bar, use the App menu on a phone, or the lock screen's own button.\n"
            "- In Chat, say start the lake screensaver, make the screensaver wait ten minutes, or reset the screensaver.\n"
            "- Any key, press or move of the mouse ends it, and does nothing else.\n"
            "## Choose the scene\n"
            "- Settings, Appearance, Screensaver has a card for each scene, with a live preview.\n"
            f"{_scenes_said(full='Full scenes', light='Light scenes, for a bright room')}"
            "- The companion you chose lives in the full scenes and has its own day there.\n"
            "- Each start is another place: a wood, a sea floor, what a train passes, a quarter of Atlantis, a cave of another colour.\n"
            "- In Above the Earth it is day and night where it is now, and the moon has its real shape.\n"
            "## Make it yours\n- Each scene has its own choices: its hour, who is in it, its colours and how much moves.\n"
            "- Show or hide the time and the app's logo.\n- Shuffle shows the scenes you tick, another every 5 minutes until it dims. Change scene sets how often.\n"
            "- With reduced motion every scene is still, and once it dims nothing moves.\n"
            "## When it starts\n"
            "- Set how long it waits (1 to 60 minutes) and when it dims. Reset to default can be undone.\n"
            "- It may also start while the app is open and idle, and lock the app as it starts.\n"
            "- In the open app it never starts by itself over unsaved words, a recording or sound, a running timer, a presentation or an open dialog.\n"
            "- It shows no note, name or reminder."
        ),
        "badge": {"label": "Screensaver", "section": "appearance", "target": "screensaver-preview"},
    }
)
GAPS_META["screensaver"] = {
    "title": "The screensaver",
    "path": "Settings, Appearance, Screensaver",
    "steps": (
        "Open Settings, Appearance, Screensaver.",
        "Press a scene's card; the preview shows it. Then choose how long it waits.",
        "Press Start now, or {keys:screensaver} from anywhere, the lock screen too.",
    ),
}

GAPS_TOPICS.append(
    {
        "id": "screensaver-savers",
        "keywords": ("battery saver screensaver", "low power screensaver", "light screensaver", "cheap screensaver", "black screensaver", "moon phase", "clock screensaver", "word clock"),
        "body": (
            "The battery savers are mostly black and draw once a second or less, many only once a minute.\n"
            "- Settings, Appearance, Screensaver has them under Battery savers; press a card to see it.\n"
            f"{_scenes_said(saver='Battery savers')}"
            "- In Chat, say start the real moon screensaver, or set the screensaver to clock faces.\n"
            "## What they show\n"
            "- Turning sky is the northern sky at this hour, and names one figure in it a minute.\n"
            "- Real moon is tonight's moon, how much of it is lit and when it is next full or new.\n"
            "- Clock faces is another face every ten minutes: hands, dots, words, leaves or the day. Year ring is a dot for each day.\n"
            "- The time moves to another place each minute, so nothing is burned into the screen.\n"
            "## On battery\n"
            "- One of them is used in place of your scene unless you turn that off, where the browser says it is on battery."
        ),
        "badge": {"label": "Screensaver", "section": "appearance", "target": "screensaver-preview"},
    }
)
GAPS_META["screensaver-savers"] = {"title": "Battery saver screensavers", "path": "Settings, Appearance, Screensaver"}

#: L-documents-3256: what a person can do in Read without editing the words.
GAPS_TOPICS.append(
    {
        "id": "document-reading",
        "keywords": (
            "read mode",
            "read view",
            "tick a checkbox in a document",
            "tick a box while reading",
            "checklist in read",
            "fold a heading in read",
            "continue where i left off",
            "where i left off",
            "reading place",
            "back to top",
            "run a code block",
            "press a date in a document",
            "double click to edit",
            "archived document read-only",
        ),
        "body": (
            "Read is a document as a finished page, and you can still act on it.\n"
            "## Tick, fold and run\n"
            "- Press a tick box, or focus it and press Space. The line is saved, and {keys:undo} takes it back.\n"
            "- Boxes in nested items, quotes, callouts and table cells work too.\n"
            "- A note's boxes tick as well: in its Read view, on its card once opened out, and in the Timeline.\n"
            "- The arrow beside a heading folds its section. A print still has all of it.\n"
            "- Double-click a word to edit exactly there.\n"
            "- Run on a JavaScript, TypeScript, SQL or Python block prints under it, asking there for input(); HTML, CSS and SVG draw there.\n"
            "- It runs in a sandbox, for ten seconds at most. Python needs the Python runner from Settings, Packages.\n"
            "- Press a date (2026-12-30, or 30 December) to open that day's page or set a reminder for it.\n"
            "## Pick up where you left off\n"
            "- A document you had read past the first screen offers Continue at its heading when you open it again.\n"
            "- In Edit it opens where you were and offers Go to top.\n"
            "- The line goes by itself once you scroll or after a few seconds.\n"
            "- The arrow at the bottom right goes back to the top.\n"
            "## Read-only\n"
            "- An archived document, or one in the bin, is read-only and says so above the page, with Unarchive or Restore."
        ),
        "badge": {"label": "Documents", "tab": "documents"},
    }
)
GAPS_META["document-reading"] = {"title": "What you can do in Read", "path": "A document, Read"}
GAPS_TOPICS.append(
    {
        "id": "document-print",
        "keywords": (
            "print",
            "print a document",
            "print or export",
            "save as pdf",
            "print preview",
            "page preview",
            "page setup",
            "paper size",
            "print margins",
            "landscape",
            "header and footer",
            "page numbers",
            "different first page",
            "mirror odd and even pages",
            "page number format",
            "roman page numbers",
            "cover page",
            "contents page",
            "print in black and white",
            "print some pages",
            "print selection",
            "saved print sets",
        ),
        "body": (
            "Print or export shows the real pages beside the options, so what you see is what prints. On a phone the pages are below.\n"
            "## Print or save\n- Open it from a document's ⋯ menu, or {keys:palette} and Print. The browser's own Ctrl+P prints with the same choices.\n"
            "- The arrows or a typed number turn the page, and Fit sets the size. The pages are drawn again when you choose something.\n"
            "- In the Windows app, Save as PDF writes to the exports folder. Printer, Copies and Both sides print with no Windows print window.\n"
            "- The manual prints from the same dialog.\n"
            "## The page\n- Pages prints all, some (1-3, 7) or what you had selected.\n"
            "- Paper is A4, A3, A5, Letter, Legal or Own size, upright or landscape. Own margins take each side in mm.\n"
            "- A style and the text size set the look. More options has the font, line spacing, columns and Black and white.\n"
            "## Header and footer\n- Put the title, the date, the page number or your own words left, middle and right.\n"
            "- Number format is 1, i, a or Page 1 of 3.\n"
            "- Different first page leaves page one's margins empty. Mirror odd and even pages puts the number on the outer side.\n"
            "## What goes in\n- Add a cover page, a contents page, numbered headings, a new page for each main heading or web addresses after links.\n"
            "- Choose whether comments, suggested changes, pictures and finished tasks print.\n"
            "- Headings stay with their text, rows and pictures are never cut in two, and a long table repeats its head.\n"
            "## Keep your choices\n- They are kept for next time. Saved sets keeps several by name, and Reset goes back to the start.\n"
            "- A choice the format cannot carry is not shown: Word has the page and the style, HTML the style, Markdown and plain text none."
        ),
        "badge": {"label": "Documents", "tab": "documents"},
    }
)
GAPS_META["document-print"] = {"title": "Printing a document, or saving it as a PDF", "path": "A document, ⋯, Print or export"}
GAPS_TOPICS.append(
    {
        "id": "document-styles",
        "keywords": (
            "styles",
            "document styles",
            "style gallery",
            "heading style",
            "title style",
            "quote style",
            "caption style",
            "code style",
            "save a style set",
            "word styles",
        ),
        "body": (
            "Styles sets how the title, headings, body text, quotes, captions and code of one document look, as in Word.\n"
            "## Open it\n- Type / and pick Styles, use a document's ⋯ menu, or {keys:palette} and Styles.\n"
            "## Use a style\n- Each style is drawn in its own look. Press one to make the line at the caret, or the selected lines, that style.\n"
            "- Change sets the font, size, colour, weight, italic, alignment and line spacing (Single to Double, as in Word) with a live sample. Reset takes the style back.\n"
            "## Sets\n- Plain, Report and Academic are built in. Save as a set keeps this document's styles by name, to use in any document.\n"
            "- A set, a rename and a delete can all be undone.\n"
            "## Where it shows\n- Edit, Read, print and PDF, HTML export, and Word, which writes them as its own styles; a .docx added in the Library brings them back.\n"
            "- They are kept in the document's properties, so they travel with its Markdown file."
        ),
        "badge": {"label": "Documents", "tab": "documents"},
    }
)
GAPS_META["document-styles"] = {"title": "Styles in a document", "path": "A document, ⋯, Styles"}
GAPS_TOPICS.extend(GAPS_LATE_TOPICS)
GAPS_META.update(GAPS_LATE_META)
