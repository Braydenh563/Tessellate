"""The Guide's gaps from the engine probe, the status bar's networks entry and their
menu titles. Moved out of `help_topics_more.py` whole (a pure move, text and order
unchanged); `help_topics_more` extends `MORE_TOPICS` and `TOPIC_META` from here at
the point this block used to sit. Data only: no behaviour."""

from __future__ import annotations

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
            "Correct what was read by typing in it: the OCR workspace shows the "
            "picture on one side and its text on the other, and the text is "
            "yours to change. Point at a word, or put the caret in it, and its "
            "place is marked in the picture; point at a word in the picture and "
            "its place in the text is marked. A dotted underline is a word the "
            "reader was unsure of: F8 goes to the next one, Shift+F8 to the one "
            "before. A correction saves itself and the line under the text says "
            "so; with no connection it waits and saves when the app is back. "
            "{keys:undo} takes it back, Put back beside a changed section returns it "
            "to what the reader read, and Undo my corrections in the tool row's "
            "⋯ does the whole page. When it is "
            "right, Save keeps it as a new note; the arrow beside Save keeps it as "
            "a document or adds it to a note you have. The note names the file it "
            "came from, and that link opens the picture beside its text again. On "
            "a phone Read, Copy, Ask and Save are along the foot."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "address-names",
        "keywords": ("custom domain", "domain name", "localhost", "tessellate.localhost", "short name", "reverse proxy",
                     "caddy", "nginx", "traefik", "my own domain", "address names", "allowed hosts", "rename localhost"),
        "body": (
            "Settings, Account & security, Address names. The short name opens the app at name.localhost on "
            "this computer (no DNS or hosts file; browsers answer every .localhost name themselves). The app "
            "accepts only that one, and only from this computer. With none set it opens at tessellate.localhost, "
            "or at 127.0.0.1 where that name does not work. A new name is a new address, so you sign in once and "
            "per-browser settings start fresh; the window and tray use it from the next launch. A domain "
            "name is for a reverse proxy (Caddy, nginx, Traefik) that ends https and forwards to the app: "
            "list the name the proxy serves, such as notes.example.com, and the app accepts it. The app does "
            "not get a certificate or open your router; the proxy does that. Adding a domain asks for your "
            "password; removing one does not. TESSELLATE_LOCAL_NAME and TESSELLATE_ALLOWED_HOSTS still work "
            "and win over the saved values."
        ),
        "badge": {"label": "Account & security", "section": "account"},
    },
    {
        "id": "phone",
        "keywords": ("phone", "on my phone", "mobile", "iphone", "android", "tablet", "ipad", "use it on my phone",
                     "install on my phone", "phone storage", "runs on my phone",
                     "public wifi", "public network", "allow a device", "new device"),
        "body": (
            (
                "Your phone opens this computer's notebook over your own network: turn on Allow other "
                "devices on this network (Settings, Account & security, Other devices), then open the "
                "large address it shows (Copy is beside it, and QR code opens it, Phone setup QR code "
                "installs the certificate; Other addresses folds the rest) on the phone and sign in with your password. On "
                "an iPhone, press Install the certificate on the lock screen, then, in the iPhone's own "
                "Settings app, General, VPN and Device Management to install it and About, Certificate "
                "Trust Settings to trust it; its ? has the steps. The phone's first sign-in waits until "
                "you choose Allow on this computer (a notice with Allow and Deny); allowed devices are "
                "listed with Remove. On a network you have not trusted (a cafe, an airport) nothing can "
                "reach the notebook until you trust it: the wifi icon in the status bar ({keys:lanPanel}) says "
                "open, closed or off, and its panel has the switch, the address and the trusted and "
                "untrusted networks. A phone's hotspot works too, with no restart. If the phone cannot "
                "connect, both must be on the same Wi-Fi (not a guest one), this computer's firewall must"
                " let the app in (on Windows, Other devices shows the one line to paste into an "
                "administrator Command Prompt, for private networks only), and on an iPhone the browser "
                "needs Local Network on (the iPhone's Settings app, Privacy & Security, Local Network) "
                "with any VPN or ad-blocking app (AdGuard's local VPN) paused. The phone reads and writes"
                " the same notebook, and a note changed on one shows on the other within seconds; nothing"
                " goes through the internet, so the computer has to be on. A phone never makes this "
                "computer act: installing, downloading a model, restoring a backup, quitting, opening a "
                "folder and the settings that point this computer elsewhere say Not available on this "
                "device, and an export downloads to the phone itself."
            )
        ),
        "badge": {"label": "Account & security", "section": "account"},
    },
    {
        "id": "two-computers",
        "keywords": ("two computers", "another computer", "second computer", "sync", "syncing", "laptop and desktop",
                     "move to a new computer", "new computer", "other computer", "use it on two"),
        "body": (
            "One notebook lives on one computer, in its data folder (Settings, "
            "About shows where). To move to a new computer, save a full backup and "
            "restore it there, or copy the data folder while the app is closed. To use "
            "one notebook from a second computer, open it over your network: Settings, "
            "Account & security, Other devices. To keep two notebooks level, Sync "
            "between computers (Settings, Import & export) has two ways in with one "
            "result. Sync over the home network: turn on other devices on the other "
            "computer, type its address and password here and press Pair, check that "
            "the certificate it names matches Other devices there and press Pair again "
            "(the password is sent only then), Allow this computer there, and press Sync now. Sync through a folder, for "
            "computers not on the same network: see Sync through a folder. Notes, "
            "documents, boards, reminders, saved links and attached files come over, each in its space; a change made on both "
            "keeps the later one and the other words go to History. Pairing while both "
            "notebooks are unlocked lets each open the other's private notes, which "
            "stay encrypted on both, and the paired notebook keeps your key: Remove in "
            "Other devices ends its pass but cannot take the key back. Private notes never go into a folder."
        ),
        "badge": {"label": "Import & export", "section": "data"},
    },
    {
        "id": "encryption",
        "keywords": ("encrypted", "encryption", "is my data encrypted", "encrypt my notes", "is it secure", "secure",
                     "who can read my notes"),
        "body": (
            "Private notes are encrypted at rest with a key made from your unlock "
            "password; without it their words cannot be read from the data folder. "
            "Their tags are sealed the same way: while the app is locked they are not in the tag list, "
            "and a backup holds them only as ciphertext (copies made before this stay as they were). "
            "Other notes are stored as they are written, in the data folder on your "
            "computer, so your disk's own encryption is what keeps them. There is no switch that "
            "encrypts every note: Make private encrypts one. A full backup can be sealed with a password "
            "(Settings, Import & export). A "
            "recovery key (Settings, Account & security) opens private notes if the "
            "password is forgotten, and Re-encrypt private notes makes a new key."
        ),
        "badge": {"label": "Account & security", "section": "account"},
    },
    {
        "id": "delete-data",
        "keywords": ("delete my data", "delete everything", "erase my data", "remove my data", "wipe", "uninstall",
                     "start over", "delete all my notes"),
        "body": (
            "A deleted note, document or reminder goes to the bin first: Undo or the "
            "bin's Restore brings it back, and the bin clears itself after the time "
            "set in Settings, General, Bin and chat history (or Empty the bin at once). Everything "
            "else is in the data folder (Settings, About shows where). To "
            "empty the notebook, press Delete everything in Settings, Import & export: it asks "
            "for your password and the word DELETE, saves a copy first (Undo restores it, notes only) and keeps your password "
            "and settings. There is no account to delete: it all lives on this computer. Uninstalling "
            "the app keeps your notes, in the data folder, until you delete that folder. Take a copy "
            "first with Export full backup (Settings, Import & export). Nothing is kept anywhere else."
        ),
        "badge": {"label": "General", "section": "general"},
    },
    {
        "id": "share-note",
        "keywords": ("share a note", "share this note", "send a note", "share", "sharing", "give someone a note",
                     "email a note", "export one note", "export a note", "export this note", "export a single note",
                     "download a note", "download this note", "download .md", "download as word", "note as word", "save a note as markdown"),
        "body": (
            "Three ways, none through a server: the note's menu, Download .md, "
            "saves it as a Markdown file to send, and Download as Word as a .docx (a chat answer has the same in its actions); copy its "
            "address (every view has one) for anyone opening this notebook with "
            "you; or let them open the notebook from their phone or computer on "
            "your network (Settings, Account & security, Other devices)."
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
        "The wifi icon in the status bar, on this computer only, says whether other "
        "devices on your network can open the app: green open, amber closed on this "
        "network (one you have not trusted, or no network at all), plain off. Press "
        "it, or {keys:lanPanel}, for its panel (a sheet on a phone-sized window): the switch, "
        "the address to type, Trust this network, and two lists, one row per "
        "network, named by its Wi-Fi name where this computer can read it, its "
        "address range under it. Trusted networks have Stop trusting and Forget; "
        "Untrusted networks, every network the app saw and stayed closed on, have "
        "Trust (asks your password) and Forget, always on the row. The "
        "switch applies at once, with no restart: off closes the port and signs "
        "every other device out, and when the wifi drops or you join a network you "
        "have not trusted the port closes by itself. Left on and unused for 14 days, "
        "it turns itself off and says so in the bell. Each time a phone opens the "
        "app, the privacy receipt lists it as a connection coming in, with its "
        "address only. A phone can never turn it on, trust a network or loosen a "
        "setting: those say Not available on this device."
    ),
    "badge": {"label": "Account & security", "section": "account"},
})
GAPS_META.update({
    "searxng": {"title": "SearXNG", "path": "Settings, Web search, SearXNG"},
    "sign-in": {"title": "Signing in", "path": "Settings, Account & security, Signing in and locking"},
    "address-names": {"title": "A name instead of localhost", "path": "Settings, Account & security, Address names"},
    "lan-networks": {"title": "Other devices and networks", "path": "The wifi icon in the status bar, or Settings, Account & security, Other devices"},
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
        "Tell any conversation how to answer and it keeps doing so there until you say stop: \"talk like a "
        "pirate\", \"give me the time in 24 hour time\", \"use British spelling\", \"be brief\", \"use metric\", "
        "\"dates day first\" or \"call me Captain in this chat\". It holds in Chat, Ask, the popup agent, the "
        "Guide and the documents assistant, and a reopened chat still holds it. It asks once, as two chips "
        "under the answer: Just this chat, or Always (typing either works too). "
        "Always saves it in Settings, What it knows about you, which every chat reads, the app's own "
        "answers as well as the model's. \"Stop the pirate talk\" ends one; \"stop that\" or \"talk normally\" "
        "ends them all; \"stop using British spelling\" turns a saved one off in this chat, and \"forget "
        "British spelling\" turns it off for good. \"What's on today in 24 hour time\" is for that answer only, "
        "and \"make it shorter\" says the last answer again. Notes, documents, drafts, autocorrect and edits "
        "are never changed by any of it."
    ),
    "badge": {"label": "What it knows about you", "section": "memory"},
})
GAPS_META["held-directives"] = {"title": "Talking your way in a conversation", "path": "Any chat, or Settings, What it knows about you"}

#: L-chat-627: decisions asked about like a database (moved here whole from
#: `help_topics_more.py`, which is at its size cap).
GAPS_TOPICS.append({
    "id": "ask-decisions",
    "keywords": ("my decisions", "decisions with dates", "every time i changed my mind", "how many times did i change", "decisions i reversed", "first decision", "decisions as a table", "decisions from meetings", "last 12 notes", "notes as a table", "sorted by", "group by", "average words"),
    "body": (
        "Ask Chat about your notes, tags, categories, links, goals, documents and decisions like a table, in any wording, with or without a model: "
        "filter (tagged, in a category, containing a word, more than 20 words, about a meaning), sort (sorted by words, oldest first), "
        "pick (the last 12, the 3 longest, skip the first 2), count, total or average, group (by month, by category), add linked notes, and show it as a table with the columns you name. "
        "Decisions also answer every time you changed your mind, the ones you reversed and the ones from meetings."
    ),
    "badge": {"label": "Chat", "tab": "chat"},
})
GAPS_META["ask-decisions"] = {"title": "Asking for records and decisions", "path": "Chat"}

#: L-chat-633: reply-layout.js, answer layouts under a chat answer.
GAPS_TOPICS.append({
    "id": "answer-layouts",
    "keywords": ("answer layout", "notes as a timeline", "a note as a record", "show my notes as cards", "notes as a table", "last 12 notes", "longest notes", "cool layout"),
    "body": (
        "A chat answer that lists notes or figures draws them under its words, with a model or without: "
        "Show me the last 12 notes I wrote draws them as cards, and each card opens its note; "
        "What are my longest notes draws a table, its figures at the end of each row, "
        "with Copy and CSV in the table's bar; What did I write between 1 and 10 December draws a timeline of those notes by day; naming one note, as in Show me the Project sync note, draws its facts. "
        "A list of notes the cards already show comes down to a one-line lead. The words say the same with or without a model, the statistics tiles and every layout come back when you reopen the chat, and two asks in one message each get theirs."
    ),
    "badge": {"label": "Chat", "tab": "chat"},
})
GAPS_META["answer-layouts"] = {"title": "Answer layouts: note cards and tables", "path": "Chat, under an answer"}

#: L-chat-630: reminders asked about like a database.
GAPS_TOPICS.append({
    "id": "ask-reminders",
    "keywords": ("reminders i finished", "how many reminders have i done", "reminders as a table", "my next reminder", "reminders with status", "reminders i made", "done reminders this month"),
    "body": (
        "Ask Chat about your reminders in any wording and it answers from the reminders list, with or without a model: "
        "the ones you finished, in a period (this month, in November), how many, the next one or the next few, the first or last you made, "
        "oldest or latest first, or as a table with the columns you name (reminder, due, made, done, status). "
        "\"What's on tomorrow morning?\" lists that part of the day. After an answer that gives a day, \"remind me a month before\" "
        "(or two weeks, or the day before) counts back from it. \"What's due for the car?\" lists the reminders that name it. "
        "\"How often should I feed the starter?\" gives the rate a note states, such as every 12 hours."
    ),
    "badge": {"label": "Chat", "tab": "chat"},
})
GAPS_META["ask-reminders"] = {"title": "Asking about your reminders", "path": "Chat"}

#: L-chat-628: money asked about like a database.
GAPS_TOPICS.append({
    "id": "ask-money",
    "keywords": ("my spending", "spending by month", "biggest expense", "budgets as a table", "how much has my rent changed", "total spent on", "amounts over"),
    "body": (
        "Ask Chat about the money in your notes in any wording and it answers from every amount they hold, with or without a model: "
        "one category by month, a month's biggest or smallest, a total or an average, how a figure changed over time, amounts over a figure, "
        "the top three, by category, oldest or newest first, just the number, or a table with the columns you name (month, groceries, rent). "
        "An amount is a figure with a currency sign in a sentence, or a line such as Groceries 420 in a budget note."
    ),
    "badge": {"label": "Chat", "tab": "chat"},
})
GAPS_META["ask-money"] = {"title": "Asking about your money", "path": "Chat"}

#: The owner, 2026-12-13: tables, pictures, files, figures and checklists inside notes, cited as cards.
GAPS_TOPICS.append({
    "id": "answer-items",
    "keywords": ("show me my tables", "my reminders in the answer", "open a reminder from an answer", "notes with images", "the table in", "what files do i have about", "item cards", "table in the answer", "cards in chat", "my checklists", "my diagrams in notes", "documents in matching records"),
    "body": (
        "Chat reads the tables, pictures, files, mermaid figures and checklists inside your notes, numbered per note (Table 1, Image 2). "
        "Ask show me my tables, notes with images, what files do I have about Lisbon, or the second table in Budget 2026: the answer quotes a table as a real table "
        "and cites it as Table 2 in its note. Under the answer each item is a card with its first rows, a thumbnail or its first ticks; "
        "In the note opens the note at that item, and Open file opens a file. The same cards come with a model or without one, "
        "and an answer that quotes a cited note's table gets its card too. Only pictures and files kept in this notebook are shown. "
        "Matching records lists more than notes: a document, diagram, code file, board, mind map, recording, file, image, bookmark, "
        "reminder, goal, contact, saved chat, space, saved search or template that matches every word of the question (a file, image, recording, bookmark, reminder or goal also by meaning while the search model is on), or that the answer cites, has a card that says its kind and opens it "
        "(a chat, space, saved search or template, or an item found by meaning alone, is listed, not read, and never the chat you are in); "
        "in Chat the same items are among the sources. The answer reads them too, with a model or without: it names each by its kind "
        "(your document, your board, your recording) and its numbered mark opens it; a board or mind map with nothing on it yet is named as empty. "
        "A reminder, goal, document, board, file, picture, recording, bookmark or contact the answer names is a link to it. "
        "A reminder's card says when it is due and has Done and Tomorrow, in Matching records and in Chat's Sources."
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
        "The AI panel in a document has two modes at the top: Edit and Ask. Edit is the panel as it has always been: "
        "Atlas proposes a change and you accept or discard it. Ask answers a question about the document and never "
        "proposes a change. Type the question and press Ask (or Enter). Atlas answers from the document's text only, and "
        "says so when the document does not say. Each question and answer is kept in a thread for that document, "
        "newest at the bottom, and is still there when you open the panel again, even after a reload. The ... menu above "
        "the thread has Clear, which empties it. The mode you chose is remembered for each document until the app is "
        "closed. Ask needs a model: with none running it says so and keeps nothing. Answers are shown as text with "
        "Markdown formatting, and the document itself is never changed."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
GAPS_META["document-ai-ask"] = {"title": "Ask a question about a document", "path": "Library tab, Documents, the AI button, Ask"}
#: L-documents-251: footnotes, citations, References, the signature block and the print setup's page options.
GAPS_TOPICS.append({
    "id": "document-notes",
    "keywords": ("footnote", "footnotes", "renumber footnotes", "references list", "bibliography", "citation by key", "signature block"),
    "body": (
        "In a document, Insert (the / menu) has Footnote, Renumber footnotes, Citation by key, References and Signature block, and the command palette has the same. "
        "Footnote (Ctrl+Alt+E) puts a numbered mark after the selection and its empty text at the end, then renumbers every numbered footnote 1, 2, 3 in reading order, marks and texts together; "
        "named footnotes such as [^note] and anything in code are left alone. Renumber footnotes does that on demand. "
        "Citation by key lists the keys already used and takes a new one; it writes [@key] at the caret and an empty [@key]: line at the end if the key has no source yet. "
        "References adds or refreshes a numbered ## References list at the end, in the order the keys are first cited; a cited key with no source reads key (no source yet). "
        "Signature block adds a line to sign on, a name line and today's date; a picture of a signature is the ordinary Image row. "
        "What stands in the margins of a print (the title, the page number, a different first page) is under printing a document."
    ),
    "badge": {"label": "Documents", "tab": "documents"},
})
GAPS_META["document-notes"] = {"title": "Footnotes, references and signatures", "path": "A document, Insert"}
#: L-documents-254: columns on a selection or the whole document, and the page break command.
GAPS_TOPICS.append({
    "id": "document-columns",
    "keywords": ("columns", "two columns", "three columns", "remove columns", "columns property", "page break", "newpage", "new page", "newspaper columns"),
    "body": (
        "In a document, Insert (the / menu) and the command palette have Columns and Page break. "
        "Columns with lines selected wraps those whole lines in a two-column block, split at the blank line nearest the middle; the block is plain text, :::columns, :::column and :::. "
        "With the caret inside a block, Columns offers Two columns, Three columns and Remove columns, which takes the block apart and keeps the text in order. "
        "To set the whole document in columns, open its properties (Insert, Properties) and choose Two columns or Three columns in the columns row; that writes columns: 2 or columns: 3 in the front matter, and One column removes it. "
        "The whole-document columns show in Read view and in print or PDF, with headings kept whole, and tables, code blocks and the title across every column. Editing stays one column. "
        "The headings row in the same properties sets one font, size and colour for every heading of the document, written as heading-font, heading-size and heading-color in the front matter; it shows in Read view, print, the HTML export and Word. "
        "The keep with next row chooses where a page or column may break: headings stay with the block after them (the default), headings and lines ending in a colon do, or neither (keep-with-next: lead-ins or off). It shows in Read view with columns, print, the HTML export and Word. "
        "Page break writes \\newpage on a paragraph of its own: Live view draws it as a Page break rule while the caret is elsewhere, Read view shows a thin dashed rule, and a print or PDF starts a new page there with no rule. "
        "Page break has no key of its own: Ctrl+Enter already leaves a table and runs a cell in a code file."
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
        "Writing guides are instructions the AI follows while it writes: four come with the app (Assignment, LaTeX, "
        "Diagram and Meeting notes). Settings, Skills, Writing guides lists them; add your own with a name, when it "
        "applies (a few words, comma separated) and what it asks for. A guide can carry examples, sent only when "
        "Send the examples too is ticked, since they take room from your notes. Edit opens a guide in its "
        "own row, with Save and Cancel; Reset brings a built-in back. In Chat, writing a request a guide fits offers Use the "
        "guide under the box; up to three stay on as chips until you remove them. In a document, the AI panel's "
        "Writing guide picker applies one to an edit."
    ),
    "badge": {"label": "Skills", "section": "skills"},
})
#: The owner, 2026-12-22: "there is no way to cancel edits on writing guides in settings".
GAPS_TOPICS.append({
    "id": "settings-row-edit",
    "keywords": ("edit a skill", "edit a persona", "edit a writing guide", "edit a memory", "cancel an edit", "cancel editing",
                 "discard an edit", "rename a skill", "edit something in settings"),
    "body": (
        "Edit on a row in Settings opens that item in its own place in the list: a writing guide, a skill, a persona, a "
        "template, something it remembers, something it learned or a line under Adapt to me. Save keeps it; Cancel or Escape "
        "puts the row back, asking first when words would be lost. The Add form under a list only makes new items, "
        "so a name the list already has is refused there. A saved edit can be undone from its message or Recent changes."
    ),
    "badge": {"label": "Skills", "section": "skills"},
})
GAPS_META["settings-row-edit"] = {"title": "Editing an item in Settings", "path": "Settings, Skills, Your skills"}
GAPS_TOPICS.append({
    "id": "persona-draft",
    "keywords": ("generate a persona", "draft a persona", "make a persona", "create a persona", "write a persona for me", "persona with atlas",
                 "new persona from a few words"),
    "body": (
        "Draft with Atlas makes a persona from a few words, such as a blunt editor who hates adverbs. Type them in Settings, Personas, "
        "Add your own. The button fills in a name and a prompt for you to edit; "
        "nothing is saved until you press Add persona. Stop ends a draft part way and Undo puts back what the form held. "
        "With no model connected the draft is put together from your words alone and the form says so."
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
            "A note is one piece of writing in your notebook: a title, a body, tags and a category, with links to other notes. "
            "Add one from Capture or the New note button, or just say it in Chat. Notes are saved on this computer; "
            "the AI files them (tags and category) and Atlas answers from them. Documents and boards are separate kinds "
            "of item in Library, and a private note is sealed with your password."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "what-is-board",
        "keywords": ("what is a board", "what are boards", "what's a board", "whats a board", "explain boards", "what is a mind map", "what is a whiteboard"),
        "body": (
            "A board is a pannable canvas in Library, Boards & maps: sticky notes, freehand sketches, shapes and note cards "
            "together, joined by connectors. Press New board to start a blank one or pick a template. "
            "A board is not a note: it has its own history, and a note card on a board still opens the real note."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "private-note",
        "keywords": ("make a note private", "make note private", "make it private", "make private"),
        "body": (
            "Open the note's menu and pick Make private: the note is sealed with your vault password and leaves search, "
            "the graph, the timeline and Atlas until you open it again. Make readable takes it back. "
            "A backup made before still has the text: Make private counts them and offers a fresh one in their place. "
            "An export says how many private notes it would write as readable text, "
            "unlocks first and can leave them out; a board's never writes one: its card reads Private note. python -m tessellate --export "
            "asks for no password, so it writes them without their text (--leave-private drops them). "
            "To keep many notes private, use a private space (Private spaces). Atlas cannot make a note private from Chat; use the menu."
        ),
        "badge": {"label": "Account & security", "section": "account"},
    },
    {
        "id": "needle",
        "keywords": ("needle",),
        "body": (
            "Needle, the extra Tool calling without Ollama (about 36 MB, in Settings, Packages), is a small built-in model "
            "that picks and fills the app's tools when no model server is running. It runs tools; it does not write replies."
        ),
        "badge": {"label": "Packages", "section": "extras"},
    },
    {
        "id": "plan-mode",
        "keywords": ("plan mode",),
        "body": (
            "Plan mode is the Plan button in Chat: your next request has its steps shown first, before anything is done. "
            "It needs a model, and turning it on switches Chat to Agent. It is also Plan first in the / menu."
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    },
    {
        "id": "markdown",
        "keywords": ("markdown", "add a table"),
        "body": (
            "Notes and documents take Markdown: # makes a heading, - a list, - [ ] a to-do, two asterisks round a word bold and [[ a link to a note. "
            "Type / for the block menu: headings, lists, Table, Chart, callouts and more. To add a table, type / in a note "
            "or a document and pick Table; on a board, Insert, Table."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "merge-duplicate",
        "keywords": ("merge notes", "combine notes", "duplicate a note"),
        "body": (
            "There is no button that merges any two notes you pick. Notes that say much the same can be merged: Notes, Tidy, "
            "Near-duplicate notes, or Settings, Import & export, Tidy up duplicates; every tag is kept and the others go to the bin. "
            "To join two other notes, copy the text of one into the other, then delete it. To duplicate a note, open its "
            "three-dot menu and choose Duplicate."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "app-language",
        "keywords": ("app language", "interface language"),
        "body": (
            "The app's menus and help are in English only; there is no interface language setting. Spelling can also check "
            "French, German and Spanish (Settings, Packages), and dictation and Translate each have their own language choice."
        ),
        "badge": {"label": "Packages", "section": "extras"},
    },
])
GAPS_META.update({
    "needle": {"title": "Tool calling without Ollama (needle)", "path": "Settings, Packages"},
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
            "Settings, What it knows about you has a group, Learned from you, that lists what the notebook picked up "
            "from what you do. Word suggestions come first (words you took or typed past): add one, turn one up or down "
            "from its menu, or Forget all; writing guides are linked there. How you asked it to answer is in What it remembers, "
            "at the top of the page: pick an answer style, or turn one up or down (shorter or longer, friendlier or more "
            "formal). Then one group each: Suggestion "
            "pacing (from accepts, dismisses and More of this or Less of this on a suggestion), Filing "
            "corrections (notes you moved), Dismissed suggestions, Search lessons (notes you opened after a question), "
            "New note defaults (under Save, the New note form shows a guessed category, which Save "
            "takes unless you press it off, and tags on offer with a plus, added only when you press one), Home (the widgets and tab you use most, which move up and open first; a widget you "
            "move stays where you put it), and Answer defaults and reminder times (ask for shorter, longer or plainer answers three "
            "times running and that becomes the default, said once with Undo that default). Every row says why it is there. The menu on a row "
            "edits it (where the group allows) or forgets it; Forget all on a group drops the lot, and each change has an "
            "Undo. Learn from what I do, under Stop learning, stops all of it and makes the app ignore what it learned; it "
            "keeps it, so switching on again brings it back. Private notes never feed any of it. More of this and Less "
            "of this are in the menu on a Rediscover card, a forgotten connection, a pattern, a note's suggested tags "
            "and each suggestion row; Less shows fewer of that kind. Quiet hours are the hours you mostly turn "
            "suggestions down, or the ones you give with Edit (22, 23 or none): then the Dashboard, the Tidy count "
            "and the nudges offer nothing, and a list you open yourself still shows."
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
            "The installer carries search by meaning (the BGE Small model and ONNX Runtime) and speech detection, so both "
            "work offline from the first launch with nothing to download. In Settings, Packages their rows say Comes with "
            "the app, with version, size and licence. A row's ⋮ has Turn off (nothing is removed; Turn on brings it back, "
            "and each has an Undo); Check for a newer version, which asks this project's page on GitHub only when you "
            "press it and never while the Offline lock is on; Choose another model, for search; Download again, for the "
            "speech model; and Remove your own copy, if you fetched one. Files missing on the row means the search files "
            "are gone or damaged: Download the missing files fetches them (67 MB). If you said no to that download before "
            "the app carried it, search by meaning starts turned off. A newer model is checked before it is used, the "
            "one that came with the app stays, and your notes don't need indexing again. ONNX Runtime itself arrives with "
            "an app update. A copy run from source has none of this: there the same rows have Install."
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
            "Turn on New notes start private to have every new note sealed from its first save, in Settings, Account & "
            "security (off by default). Such a note is not filed and not indexed. Make all notes private, beside it, "
            "locks every ordinary note after a confirm. The Private row in the Notes sidebar lists them."
        ),
        "badge": {"label": "Account & security", "section": "account"},
    }
)
GAPS_META["private-by-default"] = {"title": "New notes start private", "path": "Settings, Account & security"}
GAPS_META["ocr-correct"] = {"title": "Correct and keep what was read", "path": "The OCR workspace, the text beside the picture"}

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
            "In Read, a document's boxes can be ticked: press one, or focus it and press Space. That line changes in the document, is saved, "
            "and Ctrl+Z or Undo takes it back. Boxes in nested items, quotes, callouts and table cells work too, and so do a note's, in its "
            "Read view, on its card once it is opened out, and in the Timeline. "
            "The arrow beside a heading folds its section; a print still has all of it. Double-click a word to edit exactly there. "
            "Run on a JavaScript, TypeScript, SQL or Python code block runs it in a sandbox and prints under the block, for ten seconds at most "
            "(Python needs the Python runner from Settings, Packages). Press a date written like 2026-12-30 to open that day's page or set a "
            "reminder for it. "
            "A document you had read past the first screen offers Continue at its heading when you open it again; in Edit it opens where you "
            "were and offers Go to top. The line goes by itself once you scroll or after a few seconds. The arrow at the bottom right goes back to the top. "
            "An archived document, or one in the bin, is read-only and says so above the page, with Unarchive or Restore."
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
            "Print or export (a document's ⋯ menu, or {keys:palette} and Print) shows the real pages beside the options, on a phone below them: what you see is what prints. "
            "The arrows or a typed number turn the page, and Fit sets the size. The pages are drawn again when you choose something, not while you type. "
            "Pages prints all, some (1-3, 7) or what you had selected. Paper has A4, A3, A5, Letter, Legal and Own size; then orientation, margins (Own takes each side in mm), a style, the text size and Header and footer. "
            "More options has the font, line spacing, columns, what stands left, middle and right in the header and the footer (the title, the date, the page number or your own words), the Number format (1, i, a or Page 1 of 3), "
            "Different first page (nothing in the margins of page one), Mirror odd and even pages (the number on the outer side), a cover page, a contents page, a new page for each main heading, numbered headings, web addresses after links, comments, suggested changes, pictures, finished tasks and Black and white. "
            "A choice the format cannot carry is not shown: Word has the page and the style, HTML the style, Markdown and plain text none. "
            "Your choices are kept for next time; Saved sets keeps several by name, and Reset goes back to the start. "
            "In the Windows app, Save as PDF writes the file to the exports folder, and Printer, Copies and Both sides send it with no Windows print window. "
            "Headings stay with their text, table rows and pictures are never cut in two, and a long table says its head again on each page. "
            "The browser's own Ctrl+P prints the open document with the same choices, and the manual prints from the same dialog."
        ),
        "badge": {"label": "Documents", "tab": "documents"},
    }
)
GAPS_META["document-print"] = {"title": "Printing a document, or saving it as a PDF", "path": "A document, ⋯, Print or export"}
GAPS_TOPICS.append(
    {
        "id": "screensaver",
        "keywords": (
            "screensaver", "screen saver", "lock screen picture", "lock screen scene", "companion home on the lock screen",
            "start the screensaver", "turn off the screensaver", "idle scene", "screensaver settings", "screensaver minutes",
        ),
        "body": (
            "A quiet scene over the whole window after the lock screen has stood for a while (three minutes unless you "
            "change it). Any key, press, touch or move of the mouse ends it; the first one does nothing else, and you "
            "are back where you were. Start it now with {keys:screensaver}, Start screensaver in the command palette or Find "
            "anything, a right-click on Lock in the top bar, the App menu on a phone, the lock screen's own button, or "
            "by asking in Chat (start the screensaver, turn the screensaver off, make the screensaver wait ten "
            "minutes, reset the screensaver). Settings, Account & security, Screensaver has the scene (Companion home, Companion at rest, "
            "Notebook constellation, Clock) with a live preview, how long it waits (1 to 60 minutes), whether it may "
            "also start while the app is open and idle, whether it locks the app as it starts, when it dims, the time, "
            "and for each scene the room's hour, who is in it, its colours and how much moves; Reset to default can be "
            "undone. In the open app it never starts by itself over words you have not saved, a recording, sound, a "
            "running timer, a presentation or an open dialog. It shows no note, name or reminder. With reduced motion "
            "every scene is still, and once it dims nothing moves."
        ),
        "badge": {"label": "Screensaver", "section": "account", "target": "screensaver-preview"},
    }
)
GAPS_META["screensaver"] = {
    "title": "The screensaver",
    "path": "Settings, Account & security, Screensaver",
    "steps": (
        "Open Settings, Account & security, Screensaver.",
        "Pick a scene and how long it waits; the preview shows it.",
        "Press Start now, or {keys:screensaver} from anywhere, the lock screen too.",
    ),
}
