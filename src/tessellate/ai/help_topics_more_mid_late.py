"""The Guide's reference, part two, the last of the middle block: its final entries.

Moved out of `help_topics_more_mid.py` whole (a pure move, text and order
unchanged); `MID_TOPICS` extends itself with `MID_LATE_TOPICS` at the end, so the
Guide's order is the one it always had. Data only: no behaviour.
"""

from __future__ import annotations

MID_LATE_TOPICS: list[dict] = []
MID_LATE_TOPICS.extend(
    [
        #: L-documents-42: documents-json-schema.js.
        {
            "id": "json-schema",
            "keywords": ("json schema", "$schema", "schema lint", "key completion", "validate json", "json keys"),
            "body": (
                "A .json file whose top-level object has a \"$schema\" naming another "
                "JSON document in the Library (its title or file name) is checked "
                "against it: a wrong type, a missing or unknown key, or a value "
                "outside the list or range is underlined, and a quote where a key "
                "goes (or Ctrl+Space) lists the schema's keys with their descriptions. "
                "Nothing is fetched from the web; a schema not in the Library is one note."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        #: L-documents-50: documents-code-lint.js, the Ruff extra.
        {
            "id": "code-lint",
            "keywords": ("lint", "linter", "ruff", "unused import", "undefined name", "duplicate key", "unreachable code", "python lint"),
            "body": (
                "A .js or .ts file that parses is also checked for the mistakes that "
                "parse: a duplicate key in an object, an assignment where a condition "
                "goes, code after a return, a duplicate case, a comparison with NaN and "
                "a typeof compared with a word it never gives, each underlined as a "
                "warning. A .py file that compiles is checked by Ruff once you install "
                "Python lint (Ruff) in Settings, Packages (a 3.7 MB download, 10 MB on "
                "disk): an unused import or variable or a name that is not defined is "
                "underlined, with Ruff's own fix in the hover card where it has one. "
                "Format then lays a .py file out with Ruff's formatter; without it "
                "Format only trims line ends and offers the package. "
                "It runs on this computer and works offline. Not checked yet: CSS and SQL "
                "show no underlines, and TypeScript types are removed when it runs, "
                "not checked, so a wrong type is not flagged."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "searxng",  # this and sign-in: Settings popovers with no Guide topic (L-world-class-781)
            "keywords": ("searxng", "install searxng", "run searxng", "start searxng", "self-hosted search", "let tessellate run searxng", "search engine on my computer"),
            "body": (
                "Settings, Web search, SearXNG: the recommended way to search. It is a self-hosted search "
                "engine the app installs and runs for you in one click, with no Docker, account or setup of "
                "your own. It gives better results than scraping DuckDuckGo, cannot be rate-limited the way "
                "scraping can, and the query never leaves your own network. It has to be on this computer or "
                "your own network: the app never sends searches to somebody else's instance, and the one it "
                "runs for you listens on 127.0.0.1 only."
            ),
            "badge": {"label": "Web search", "section": "websearch"},
        },
        {
            "id": "sign-in",
            "keywords": ("signing in", "sign in", "password when the app opens", "ask for a password", "open without a password", "skip the password", "no password on open"),
            "body": (
                "Settings, Account & security, Signing in and locking. Ask for a password when the app opens is on by "
                "default. Turned off, the app opens on this computer without asking; another device on your "
                "network still needs the password, and so do private notes, which stay encrypted and ask for "
                "it when you open one. Turning it off asks for your current password. The app is single-user: "
                "one notebook, one password; for a separate notebook, run it with another data folder."
            ),
            "badge": {"label": "Account & security", "section": "account"},
        },
        #: L-general-992: tasks-view.js.
        {
            "id": "note-tasks",
            "keywords": (
                "tasks in my notes", "task list", "sub-task", "sub-tasks", "subtasks", "projects", "new project",
                "someday", "park a task", "to dos", "my to do list", "checklist lines", "tasks tab", "task due",
            ),
            "body": (
                "Notes, Tasks shows every checklist line in your notes as one list. "
                "Drag a task by its grip (or Alt+Up and Alt+Down, or Move up in its menu) to reorder it; "
                "its details hold a priority and free-text notes; Atlas can add, tick, "
                "park, rename, prioritise and delete tasks. "
                "A task is a line written as - [ ] something; a box indented under it "
                "is its sub-task; the note that holds them is the project, named by its "
                "first line. New task adds to your Inbox (a note headed Inbox, made with "
                "the first task); New project makes a note with its first task; the add "
                "row on a card adds a task to that note (the Inbox's field is always there), and Enter or Add "
                "keeps the field for the next one. Words like fri 3pm set the due time and every friday a repeat, "
                "shown as chips before you press Enter; the Day, Time and Priority chips (or !high or !low typed) "
                "set what the words left out. Ticking a box edits the "
                "note, kept in its History, and its toast has Undo. Click a task for its "
                "details: words, due, priority, sub-tasks and the project to move it to. "
                "Keys: n a new task, x ticks, the arrows move, Delete removes. "
                "A task's menu adds a sub-task, sets a reminder "
                "(shown as the task's due time; ticking either ticks the other) or parks "
                "it for Someday, which writes #someday on the line; a note tagged someday "
                "parks all of its tasks. The bar shows Open, Someday or Done. Private "
                "notes stay out of the list. Ask Atlas to list, add, tick, park, rename, "
                "delete or prioritise a task by its words, such as tick off the book "
                "flights task; it edits the note as the tab does and asks first."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        #: ai/promises.py, promises-view.js.
        {
            "id": "promises",
            "keywords": (
                "promises", "promise", "what do i owe", "who owes me", "owed", "waiting on", "borrowed", "lent",
                "commitments", "follow up with someone", "i said i would", "between me and",
            ),
            "body": (
                "Notes, Promises lists what you owe people and what they owe you, read out "
                "of the sentences you already write: I told Lena I'd send her two case "
                "studies, still waiting on Tom for the budget, borrowed Dan's drill, Priya "
                "to test the wording. No model is used and nothing is copied: a row is the "
                "sentence, and pressing it opens the note there. "
                "When a later note says it happened (Sent Priya the scope) the promise "
                "moves to Settled with that sentence beside it. One raised in more than "
                "one note is marked Came up again, one with a day shows when it is due, "
                "and one nobody has mentioned for two months moves to Gone quiet. "
                "Tick one when it is done; a tick box in its note is ticked too. Press a "
                "name for everything between you and that person. One row can be with several "
                "people (buy Gene and Jayden a present): it counts for each, one tick covers "
                "all, and a note saying one person's is done leaves the rest. Likely by means "
                "the day was guessed from what it is, as in a christmas present. The row's menu has Remind "
                "me and Set aside, for a row that is not a promise. Every change has Undo. "
                "Private and archived notes ask for nothing. "
                "Ask or Chat answer from the same list, with or without a model: what do I "
                "owe people, what am I waiting on, what's outstanding with Priya, what have "
                "I borrowed, did I ever send Lena the case studies. A reminder that names a "
                "person brings what is open between you in its Brief."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        #: L-chat-990: screen-driver.js, ai/screen_places.py.
        {
            "id": "screen-driving",
            "keywords": (
                "show me where", "take me to", "walk me through", "show me around", "agent drives the screen",
                "atlas is showing you", "frame around the window", "stop atlas", "drive the app", "screen audit log",
            ),
            "body": (
                "Ask Atlas in Chat where something is (show me where reminders are, take me to "
                "the graph) and it takes you there: it opens the tab or the menu and rings the "
                "control. While it does, a frame rings the window and a bar at the top says "
                "Atlas is showing you, with a Stop button. Stop, Escape, or any click, key or "
                "scroll of yours ends it at once. Atlas only moves and points at places listed "
                "in Tools and features; it never presses, types or changes anything this way, "
                "and changes still ask you first. Every place it showed, could not find or was "
                "stopped before is a row in Library, Activity. Switch it off in "
                "Settings, Tools it can use, Which ones it may use (find_on_screen)."
            ),
            "badge": {"label": "Chat", "tab": "chat"},
        },
        #: L-general-749: ai/briefing.py, Settings, General, Briefing.
        {
            "id": "briefing",
            "keywords": ("briefing", "morning briefing", "daily briefing", "daily brief", "schedule a briefing", "brief me", "weekday briefing", "what is due today"),
            "body": (
                "Settings, General, Notifications and briefing. A briefing is a chat written for you on a schedule: never (the "
                "default), every day, on weekdays or every Monday, at the time you pick. It "
                "lists what is due today, what is overdue and which notes changed since the "
                "last one, and is kept in Chat titled with the day. It is written once when "
                "its time comes while Tessellate is open; if the app was closed then, one "
                "briefing is written when it next opens, not one per missed day. Switching it "
                "on never writes one for a time that has already passed today."
            ),
            "badge": {"label": "General", "section": "general", "target": "briefing-row"},
        },
        {
            "id": "pinned-chat-context",
            "keywords": (
                "keep in every chat", "pin a note to chat", "pinned note in chat", "pinned context", "always in chat",
                "stop keeping in chat", "chat always knows", "remember this note in chat",
            ),
            "body": (
                "Keep in every chat is a note's menu row (the three dots, under Atlas). A note kept this way "
                "rides every chat and agent turn, ahead of what the search finds: the first few hundred "
                "characters, marked as pinned by you, so the model can read the rest with get_note when it needs "
                "it. Three notes at most; a fourth is refused until you stop one with Stop keeping in chat, "
                "which also undoes from the undo bar. A private note is never offered: it stays out of the AI, "
                "and one made private after pinning is left out until it is readable again. A chat about an "
                "earlier day leaves pinned notes out."
            ),
            "badge": {"label": "Chat", "tab": "chat"},
        },
        #: L-general-747: contacts.js, the Library's Contacts tab.
        {
            "id": "contacts",
            "keywords": (
                "contact", "contacts", "contact book", "address book", "phone number", "email address",
                "interaction log", "log a call", "people i know", "person record", "birthday",
            ),
            "body": (
                "Library, Contacts keeps the people you know as records on this computer; New contact "
                "makes one (or Make a contact in a person's page menu, from the names your notes use). "
                "A contact has a name, an About line, Contact details (a phone, an email, an address "
                "or a link, each with a label, and a phone or an email opens your phone or mail app) "
                "and Fields you name yourself, a birthday or where you met; Edit changes them. "
                "Interactions is the log: Log adds what happened with its day and Link a note joins "
                "notes to the line; a line's menu edits, links or removes it. Events lists the "
                "reminders and events that name them, Promises the open ones in your notes, Named with the people "
                "your notes name beside them, and Named in the notes, documents and boards that do. In a wide window "
                "the page is beside the list. Under a short list are people your notes name often who are not "
                "contacts yet, with Add and Not now. A contact is "
                "the stored form of the person your notes name, so Contact on their page opens it "
                "and Open their page goes back. Make private seals it with your password, as a "
                "private note is, and a private or binned note is never listed on a contact. "
                "Search finds a contact by any of its words; contacts are not in the notebook's "
                "search. Delete removes the contact and its log (with Undo); the notes stay. In Chat, add a contact called "
                "Sarah Lee, phone 0412 555 019 or log a call with Sarah Lee: asked about the lease makes a card that "
                "waits for Confirm, with or without a model, and Undo takes it back; Chat leaves a private contact alone."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "contact-names",
            "keywords": (
                "@ mention", "mention someone", "mention a person", "at sign", "tag a person", "mention",
                "nickname", "nicknames", "also called", "another name", "other names",
            ),
            "body": (
                "Mention someone by typing @ and a name wherever you write (notes, documents, boards, reminders, tasks, comments): "
                "contacts come first, then people your notes name, and New contact makes one without stopping you, with Undo. "
                "A mention opens the contact, and hovering it shows who they are; renaming the contact offers to change its mentions. "
                "In Chat and Ask, a question with @Name in it reads the notes that name them. "
                "On a contact, Also called keeps the other names they go by: Add a name takes a nickname, its × removes it, and "
                "notes that say it, search, Tasks, dates and Ask count it as them, notes already written too. A name "
                "that is an ordinary word, as Rose is, counts only with a capital; one that is somebody else's asks "
                "first; one your notes give (everyone calls her Gen) is offered there. "
                "In Chat, call Genevieve Gen or stop calling Genevieve Gen does the same after you confirm it."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        #: L-documents-314: documents-complete.js, the `word_tune` preference.
        {
            "id": "word-suggestions-learn",
            "keywords": (
                "word suggestions", "suggestions learn", "learns my words", "wrong word suggested",
                "reset word suggestions", "stop suggesting a word", "tunes itself", "adapts to me",
            ),
            "body": (
                "The grey word that finishes what you are typing in a document learns from you, on this "
                "device only. A word you take with Tab moves up, a word you type past moves down, and a "
                "word you take and then put back (Backspace or Ctrl+Z) moves down further. The small "
                "weights fade as you write and stay bounded, so old habits do not stick. Settings, General, "
                "Writing shows how many words it has learned, and Reset word suggestions forgets them all "
                "(Undo brings them back)."
            ),
            "badge": {"label": "General", "section": "general", "target": "pref-word-tune-reset"},
        },
    ]
)
