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
                "A .json file with a \"$schema\" naming another JSON document in the Library is checked against it.\n"
                "## What is flagged\n- Name it by title or file name. A wrong type, a missing or unknown key, or a value outside the list or range is underlined.\n"
                "- A quote where a key goes, or Ctrl+Space, lists the schema's keys with their descriptions.\n"
                "- Nothing is fetched from the web. A missing schema is flagged once."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        #: L-documents-50: documents-code-lint.js, the Ruff extra.
        {
            "id": "code-lint",
            "keywords": ("lint", "linter", "ruff", "unused import", "undefined name", "duplicate key", "unreachable code", "python lint"),
            "body": (
                "A .js or .ts file with no syntax errors is also checked for likely mistakes, underlined as warnings.\n"
                "## JavaScript and TypeScript\n- It flags a duplicate key, an assignment in a condition, code after a return and a duplicate case.\n"
                "- It flags a comparison with NaN, and a typeof compared with a word it never gives.\n"
                "## Python\n- A .py file that compiles is checked by Ruff once you install {name:pkgLint} in Settings, Packages.\n"
                "- It is a {size:ruff} download, {disk:ruff} on disk. Unused imports, variables and undefined names are underlined.\n"
                "- Ruff's own fix shows in the hover card where it has one.\n"
                "- Format then lays a .py file out with Ruff's formatter; without it Format only trims line ends and offers the package.\n"
                "## Limits\n- It runs on this computer and works offline.\n"
                "- Not checked yet: CSS and SQL show no underlines, and TypeScript types are removed when it runs, not checked, so a wrong type is not flagged."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "searxng",  # this and sign-in: Settings popovers with no Guide topic (L-world-class-781)
            "keywords": ("searxng", "install searxng", "run searxng", "start searxng", "self-hosted search", "let tessellate run searxng", "search engine on my computer"),
            "body": (
                "Settings, Web search, SearXNG: the recommended way to search.\n"
                "## What it is\n- It is a self-hosted search engine the app installs and runs for you in one click, with no Docker, account or setup of your own.\n"
                "- It gives better results than scraping DuckDuckGo, cannot be rate-limited the way scraping can, and the query never leaves your own network.\n"
                "- It must be on this computer or your network; the app never searches someone else's server.\n"
                "- The app's own listens on this computer only.\n"
                "## Running it\n- Tessellate sets it up and starts and stops it, so there is nothing to edit.\n"
                "- While it runs the badge says Running, the card names the port, and Stop stops it.\n"
                "- Steps for running it yourself are at the foot of the card.\n"
                "- To use one you run yourself, add json under search.formats in its settings.yml and restart it.\n"
                "- Then press Auto-detect, which tries the usual ports and fills in the address."
            ),
            "badge": {"label": "Web search", "section": "websearch"},
        },
        {
            "id": "sign-in",
            "keywords": ("signing in", "sign in", "password when the app opens", "ask for a password", "open without a password", "skip the password", "no password on open"),
            "body": (
                "Settings, Account & security, Signing in and locking.\n"
                "- Ask for a password when the app opens is on by default.\n"
                "- Off, the app opens on this computer without asking.\n"
                "- Another device still needs the password, and so do private notes, asked when you open one.\n"
                "- Turning it off asks for your current password.\n"
                "- The app is single-user: one notebook, one password; for a separate notebook, run it with another data folder."
            ),
            "badge": {"label": "Account & security", "section": "account"},
        },
        #: L-general-992: tasks-view.js.
        {
            "id": "note-tasks",
            "keywords": (
                "tasks in my notes", "task list", "sub-task", "sub-tasks", "subtasks", "projects", "new project",
                "someday", "park a task", "rename a task", "rename a to do", "edit a task", "to dos", "my to do list", "checklist lines", "tasks tab", "task due",
            ),
            "body": (
                "Notes, Tasks shows every checklist line in your notes as one list.\n"
                "## Add and tick\n- A task is a checkbox line (- [ ]); an indented box under it is a sub-task.\n"
                "- The note holding them is the project, named by its first line.\n"
                "- New task adds to your Inbox note; New project makes a note with its first task.\n"
                "- A card's add row adds to that note; Enter or Add keeps the field for the next one.\n"
                "- A card's menu marks all done, renames, moves, copies, prints or deletes the project.\n"
                "- Words like fri 3pm set a due time and every friday a repeat, shown as chips.\n"
                "- Day, Time and Priority chips set the rest.\n"
                "- Typing high or low after an exclamation mark sets a priority.\n"
                "## Tick and projects\n- Ticking a box edits the note, kept in its History, and its toast has Undo.\n"
                "- A repeating task keeps its box open when ticked and moves to its next date.\n"
                "## Change a task\n- To rename a task, press its title, change the words and press Enter.\n"
                "## From another app\n"
                "- To bring a list in from Todoist or a CSV, use Settings, Import & export, Import from another app.\n"
                "## Arrange tasks\n- Drag a task by its grip to reorder, or use Alt+Up and Alt+Down, or Move up.\n"
                "- Drag it onto another card, or use Move to in its menu, to change its project.\n"
                "- Pasted lines become a task each. Search tasks and Sort by narrow and order the list.\n"
                "- Ctrl+click or Shift+click picks several tasks: Done, Move or Delete, one Undo.\n"
                "- Press a task for words, due, priority, sub-tasks, notes and the project to move it to.\n"
                "## Keys and menu\n- Keys: n new task, x ticks, arrows move, Delete removes.\n"
                "- A task's menu adds a sub-task or sets a reminder; ticking either ticks the other.\n"
                "- Someday writes #someday on the line; a note tagged someday parks all its tasks.\n"
                "- The bar shows Open, Due today, Next 7 days, Overdue, Someday or Done.\n"
                "- Private notes stay out of the list.\n"
                "- Ask Atlas to add, tick, park, rename, delete or prioritise a task by its words.\n"
                "- For example, tick off the book flights task; it asks first."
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
                "Notes, Promises lists what you owe people and what they owe you.\n"
                "## What it reads\n- It reads sentences you write: I told Lena I'd send her two case studies, borrowed Dan's drill.\n"
                "- Also still waiting on Tom for the budget, or Priya to test the wording.\n"
                "- In a meeting, an action item with @Priya beside it is something they owe you.\n"
                "- No model is used; a row is the sentence, and pressing it opens the note there.\n"
                "- Likely by means the day was guessed from what it is, as in a Christmas present.\n"
                "- Private and archived notes ask for nothing.\n"
                "## How a row moves\n- A later note saying it happened (Sent Priya the scope) moves it to Settled, with that sentence.\n"
                "- One raised in more than one note is marked Came up again, and one with a day shows when it is due.\n"
                "- One unmentioned for two months moves to Gone quiet.\n"
                "- Tick it here, its box in a note or its reminder: one tick does all three, and answers say it is done.\n"
                "- Undo opens it again in every one. A repeating reminder rolls on and settles nothing.\n"
                "## Rows and questions\n- Press a name for everything between you and that person.\n"
                "- A row can be with several people: one tick covers all, and one person done leaves the rest.\n"
                "- The row's menu has Remind me, and Set aside for a row that is not a promise.\n"
                "- Every change has Undo.\n"
                "- Ask or Chat answer what do I owe people, what am I waiting on or what have I borrowed.\n"
                "- Also what's outstanding with Priya and did I ever send Lena the case studies.\n"
                "- A reminder that names a person brings what is open between you in its Brief."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        #: api/routes_still_open.py, still-open.js.
        {
            "id": "still-open",
            "keywords": (
                "still open", "loose ends", "open loops", "unfinished", "everything i have to do", "outstanding",
                "what have i not finished", "put off", "put it off", "snooze a task", "late reminders",
            ),
            "body": (
                "Reminders, Still open is everything your notes leave open, in one list. You add nothing to it: it reads your notes.\n"
                "## What is in it\n- Yours to do: unticked tasks, promises you made and reminders whose time has gone.\n"
                "- Waiting on somebody: what other people said they would do.\n"
                "- Not answered yet: questions your notes ask.\n"
                "- What is late stands first. Archived and private notes stay out.\n"
                "## Finish a row\n- Tick it. The note, Tasks, Promises, Questions and Reminders all say so, and its toast has Undo.\n"
                "- Ticking a question marks it answered. Its menu can also name the note that answers it.\n"
                "- On a phone, swipe a row to the right.\n"
                "## Not now, or never\n- The arrow on a row puts it off to tomorrow. Its menu has the weekend, next week and any day.\n"
                "- It waits under Later as a reminder and comes back on its day. Bring back now takes the reminder away.\n"
                "- To let a row go: a task moves to Someday, a promise is set aside, a question is dropped, a reminder goes to the bin.\n"
                "## Look round\n- Press a row's words to open its note at that line. The menu in the bar shows one kind.\n"
                "- Look for answers in my notes checks your open questions against what you have written since.\n"
                "- Add something to do writes a task into your Inbox note.\n"
                "- The Still open widget puts the first eight on the Dashboard: add it from Customise, Widgets."
            ),
            "badge": {"label": "Reminders", "tab": "reminders"},
        },
        {
            "id": "guesses",
            "keywords": ("guess", "guesses", "my guesses", "prediction", "predictions", "mark as a guess", "not a guess", "how did my guess turn out"),
            "body": (
                "Notes, Promises also keeps the guesses you write down and asks once how each turned out.\n"
                "## What counts\n- A guess of yours about what will happen: I bet it rains Saturday, no way Tom sells by June, 70% the lease is renewed.\n"
                "- Plans, hopes, questions, advice and what somebody else reckons are left alone.\n"
                "- One it missed: select words of it in the note, then Mark as a guess in the menu.\n"
                "- A line added to an old note counts from that edit, or from a date written by it.\n"
                "## How it turned out\n- After its day (three months on, if it has none) it is asked once: Right, Wrong, Partly or Drop it.\n"
                "- Those still ahead are behind one line; a row's menu has Not a guess.\n"
                "- One you see and leave is not asked again; one not seen for two months is let go.\n- Your answers are under Settled, to read or change; from five, the counts show."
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
                "Ask Atlas in Chat where something is (show me where reminders are, take me to the graph). It takes you there: it opens the tab or menu and rings the control.\n"
                "## Stopping it\n- A frame rings the window and a bar says Atlas is showing you, with a Stop button.\n"
                "- Stop, Escape or any click, key or scroll of yours ends it at once.\n"
                "## Limits\n- Atlas only points at places in Tools and features; it never presses, types or changes anything.\n"
                "- Changes still ask you first.\n"
                "- Each place shown, not found or stopped is a row in Library, Activity.\n"
                "- Turn it off in Settings, Tools it can use, Which ones it may use, Find on screen."
            ),
            "badge": {"label": "Chat", "tab": "chat"},
        },
        #: L-general-749: ai/briefing.py, Settings, General, Briefing.
        {
            "id": "briefing",
            "keywords": ("briefing", "morning briefing", "daily briefing", "daily brief", "schedule a briefing", "brief me", "weekday briefing", "what is due today"),
            "body": (
                "Settings, General, Notifications and briefing.\n"
                "## What it is\n- A briefing is a chat written for you: never (default), daily, weekdays or Mondays, at your time.\n"
                "- It lists what is due today, what is overdue and which notes changed since the last one, and is kept in Chat titled with the day.\n"
                "## When it runs\n- It is written once when its time comes while Tessellate is open.\n"
                "- If the app was closed, one is written when it next opens, not one per missed day.\n"
                "- Switching it on never writes one for a time that has already passed today."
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
                "Keep in every chat is a note's menu row (the three dots, under Atlas).\n"
                "## What it does\n- A kept note rides every chat and agent turn, ahead of what the search finds.\n"
                "- The model gets the first few hundred characters, marked as pinned by you.\n"
                "- It can read the rest when it needs it.\n"
                "## Limits\n- Three notes at most; a fourth is refused until you press Stop keeping in chat on one.\n"
                "- The undo bar undoes that too.\n"
                "- A private note is never offered, since it stays out of the AI.\n"
                "- A note made private after pinning is left out until it is readable again.\n"
                "- A chat about an earlier day leaves pinned notes out."
            ),
            "badge": {"label": "Chat", "tab": "chat"},
        },
        #: L-general-747: contacts.js, the Library's Contacts tab.
        {
            "id": "contacts",
            "keywords": (
                "contact", "contacts", "contact book", "address book", "phone number", "email address",
                "interaction log", "log a call", "people i know", "person record", "birthday", "vcf", "import contacts",
                "join contacts", "merge contacts", "join two contacts", "merge two contacts", "duplicate contact", "same person twice",
            ),
            "body": (
                "Library, Contacts keeps the people you know as records on this computer.\n"
                "## Make one\n- Use New contact, or Make a contact in a person's page menu.\n"
                "- Mark a name, email or phone number anywhere and choose Contact, or press a name in Promises: make a contact, or add it to one you have.\n"
                "- Add a detail, on their page, adds a phone, email, address, link, birthday, another name, or anything you name.\n"
                "- Press a line to change it: Enter keeps it, Escape leaves it, and the bin removes it, with Undo.\n"
                "- A name already here is flagged as you type: Open shows that contact, Keep both keeps two.\n"
                "- Join with another contact, in a contact's menu, makes two of one person into one, with Undo.\n"
                "## Birthdays\n- Type a birthday as you say it: 4 March 1990, or 4 March. A 29 February one shows on the 28th in a short year.\n"
                "- It shows each year on the Timeline's calendar, the Dashboard and Reminders, never a private contact's.\n"
                "## Import and export\n- Import contacts (.vcf), in the Contacts menu, shows who is new and who is here before anything is kept.\n"
                "- An import adds what is missing, links too, and has Undo. Export saves all but private ones.\n"
                "- Press a phone number or email to call or write; the pencil beside it changes it.\n"
                "## What happened\n- Write what happened and press Enter: it is kept under today. Another day has the day, and Link a note joins notes.\n"
                "- Linked contacts: pick a kind, then Link a contact.\n"
                "- With it are the notes, meetings, events, goals and saved links that name them, newest first.\n- Before you meet, on their page, is what to know first.\n- Under a short list are people your notes name often, with Add and Not now.\n"
                "## Privacy and search\n- Make private seals it and its name with your password. No private or binned note is listed on a contact.\n"
                "- Search reads a contact's words, never a private one.\n"
                "- Delete keeps the notes, and has Undo.\n"
                "## In Chat\n- Say add a contact called Sarah Lee, phone 0412 555 019, or log a call with Sarah Lee: asked about the lease.\n"
                "- The card waits for Confirm, and Undo takes it back."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        #: L-general-8508: contact-brief.js.
        {
            "id": "before-you-meet",
            "keywords": (
                "before you meet", "before i meet", "prepare for a meeting with someone", "what do i owe someone", "what do they owe me",
                "worth raising", "bring up with", "brief on a person", "talking points",
            ),
            "body": (
                "Before you meet is one page on a person, read from your notes, events and log.\n"
                "## What it says\n- What you owe them and what they owe you, each with Done and Undo.\n"
                "- What is worth raising, the last time you met, and what you wrote about them since.\n"
                "## Use it\n- Add your own points under Worth raising. They are kept in a note, To raise with that person, which goes private, moves and joins with them.\n"
                "- Untick what can wait, then Start meeting makes the ticked ones its agenda.\n"
                "- Print one page puts it on paper.\n"
                "## Where it is\n- On a contact's page, on an event with a contact in it on the Timeline, and behind Brief on a reminder that names them.\n"
                "- A private or binned note is never read for it."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "contacts-web",
            "keywords": (
                "contacts web", "how people are connected", "how contacts are connected", "people in common", "in common",
                "link contacts", "group contacts", "sort contacts", "filter contacts", "who knows who", "most connected",
            ),
            "body": (
                "See how the people you keep are connected, as a list or as a map.\n"
                "## The web\n- See the web, in Contacts or on a contact, draws people as dots on the Graph. So does Contacts beside Options there.\n"
                "- There is a line for each way two people are connected, coloured by kind. The key switches each kind off and on.\n"
                "- Hover or click a line for why; press a person to open them.\n"
                "- A trait many share is one hub dot, not a line per pair. Group people by company, tag, email domain or first letter.\n"
                "- Private contacts are never drawn.\n"
                "## On a contact\n- In common lists contacts with the same company, tag, address or work email.\n"
                "- Contact on a person's page opens it, and Open their page goes back.\n"
                "## In the list\n- Sort by name, last contact, last mention or most connected.\n"
                "- Group by company, tag or first letter; a chip filters."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "contact-names",
            "keywords": (
                "@ mention", "mention someone", "mention a person", "at sign", "tag a person", "mention",
                "nickname", "nicknames", "also called", "link a name", "stop offering", "another name", "other names",
            ),
            "body": (
                "Type @ and a name to mention someone, wherever you write.\n"
                "## Mentions\n- Contacts come first, then people in your notes, and New contact makes one with Undo.\n"
                "- A mention opens the contact and shows who on hover. Renaming offers to change its mentions.\n"
                "- In Chat and Ask, a question with @Name in it reads the notes that name them.\n"
                "- Type a contact's name without @ and Link is offered: the key shown on it reaches it. Stop offering turns that off.\n"
                "- Notes that say a contact's name join it by themselves, old ones too: see Connections, or a reminder that names them.\n"
                "## Nicknames\n- On a contact, Also called keeps other names. Add a name, or × to remove.\n"
                "- Notes, search, Tasks, dates and Ask count them, including notes already written.\n"
                "- An ordinary word like Rose counts only with a capital. Somebody else's name asks first.\n"
                "- While private spaces are closed, only people with an ordinary contact can be given other names, merged, listed or briefed.\n"
                "- A name your notes use, like Gen or a first name alone, is offered there.\n"
                "- In Chat, call Genevieve Gen or stop calling Genevieve Gen does the same after you confirm it."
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
                "The grey word that finishes what you are typing in a document learns from you, on this device only.\n"
                "## What it learns\n- A word you take with Tab moves up, and a word you type past moves down.\n"
                "- A word you take and then put back (Backspace or Ctrl+Z) moves down further.\n"
                "- What it learns fades as you write, so old habits do not stick.\n"
                "## Count and reset\n- Settings, General, Writing shows how many words it has learned.\n"
                "- Reset word suggestions forgets them all, and Undo brings them back."
            ),
            "badge": {"label": "General", "section": "general", "target": "pref-word-tune-reset"},
        },
    ]
)
