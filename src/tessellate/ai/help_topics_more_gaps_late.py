"""Guide topics that follow `help_topics_more_gaps` (at its size cap), in the same shape.

`help_topics_more_gaps` ends by taking `GAPS_LATE_TOPICS` and `GAPS_LATE_META` in, so a topic
here reaches the Guide, the manual and the '?' cards as any other does.
"""

from __future__ import annotations

GAPS_LATE_TOPICS: list[dict] = []
GAPS_LATE_META: dict[str, dict] = {}

GAPS_LATE_TOPICS.append(
    {
        "id": "improve-writing",
        "keywords": (
            "improve writing", "improve my writing", "proofread", "proofread a note", "fix my spelling", "make it shorter", "make concise",
            "wordy", "rewrite my note", "rewrite a note", "custom rewrite", "use the suggestion", "insert below", "undo a rewrite",
        ),
        "body": (
            "Improve writing suggests a cleaner version of a note's words beside your own. Your note does not change until you use it.\n"
            "## What each one does\n- Proofread fixes spelling, doubled words, capitals and spacing.\n"
            "- Make concise takes out wordy phrases and fillers. Both work with no model, and leave words in quotes alone.\n"
            "- Rewrite and Custom need a model. Custom does what you type, such as make it more formal.\n"
            "## Open it\n- Press Improve writing under the note you are writing, or in a saved note's ⋯ menu.\n"
            "- Select some words first and only those are read. With nothing written, type or paste some there.\n"
            "## Choose what to keep\n- Each change is listed, and you can leave any of them out. Both boxes can be edited.\n"
            "- Ask for something different and Suggest again; the arrows go back to an earlier version.\n"
            "- Use the suggestion replaces the words, and Insert below adds it under them. Undo takes either back in one step."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    }
)
GAPS_LATE_META["improve-writing"] = {"title": "Improve writing", "path": "Notes, Capture, Improve writing"}

#: L-general-4748: what changed after an update.
GAPS_LATE_TOPICS.append(
    {
        "id": "whats-new",
        "keywords": (
            "what's new", "whats new", "what is new", "what is new in this version", "new in this version",
            "what changed", "what changed in this version", "what changed after the update", "recent changes",
            "latest changes", "release notes", "changelog", "version history", "new features",
        ),
        "body": (
            "What changed in each version is under Settings, About, What's new. The newest is first.\n"
            "## Open it\n- Press {keys:palette} and type \"what's new\".\n"
            "- After an update, Tessellate says once which version it is now, with a What's new button.\n"
            "- Show older changes, at the end, reads further back.\n"
            "## Where it comes from\n- The list ships with the app, so it opens with no connection."
        ),
        "badge": {"label": "About", "section": "about", "target": "changelog-fold"},
    }
)
GAPS_LATE_META["whats-new"] = {"title": "What's new", "path": "Settings, About"}

#: L-general-4749: print-lists.js, beside the documents' own topic (document-print).
GAPS_LATE_TOPICS.append(
    {
        "id": "print-lists",
        "keywords": (
            "print calendar", "print my calendar", "print the calendar", "print a month", "print my week", "print tasks",
            "print my tasks", "print to do list", "print reminders", "print my reminders", "print a list", "paper planner",
        ),
        "body": (
            "The calendar, your tasks and your reminders print from their own menus, with the pages shown first.\n"
            "## Print one\n- Calendar: on the Timeline's Calendar, choose Options, Print. It prints the month, week or day on screen; a year prints as a list of the days that hold something.\n"
            "- Tasks: in Notes, Tasks, open the ⋯ menu and choose Print. Open, Someday or Done, as the list shows.\n"
            "- Reminders: open the ⋯ menu on the Reminders tab and choose Print.\n"
            "- Or press {keys:palette} and type Print.\n"
            "## What is on the paper\n- What you see: a search or a filter narrows the paper too.\n"
            "- A month is a grid on a sheet turned sideways; a week or a day is a list.\n"
            "- A full day names four notes and says how many more there are.\n"
            "- Tasks and reminders have a box to tick by hand.\n"
            "- The dialog is the documents' own: paper, margins, text size, or save as a PDF."
        ),
        "badge": {"label": "Timeline", "tab": "timeline"},
    }
)
GAPS_LATE_META["print-lists"] = {"title": "Printing the calendar, tasks and reminders", "path": "Timeline tab, Options, Print"}

#: L-general-4746: beside the note sources' own topic (import-apps).
GAPS_LATE_TOPICS.append(
    {
        "id": "import-tasks",
        "keywords": (
            "todoist", "import from todoist", "import tasks", "import my tasks", "import a task list", "bring in a task list",
            "ticktick", "asana", "tasks from a csv", "tasks from another app",
        ),
        "body": (
            "Bring in a task list from Todoist, or any CSV with a name, a date and a project.\n"
            "## Bring it in\n- Settings, Import & export, Import notes: press From a task list and choose the CSV or the backup zip.\n"
            "- Or open the ⋯ menu in Notes, Tasks and choose Bring in a list.\n"
            "- A preview lists each project with a tick. Closing it imports nothing.\n"
            "- Undo takes the notes and their reminders out again.\n"
            "## What you get\n- Each project becomes a note in Notes, Tasks; indented tasks become sub-tasks, sections headings.\n"
            "- Descriptions and comments become the task's notes, and labels become tags.\n"
            "- A date sets a reminder, repeats too; one that has passed or is not in English stays as words under the task.\n"
            "- Todoist's priority 1 becomes high.\n- A project already here is left alone."
        ),
        "badge": {"label": "Import from another app", "section": "data", "target": "import-tasks"},
    }
)
GAPS_LATE_META["import-tasks"] = {
    "title": "Bring in a task list", "path": "Settings, Import & export, Import from another app", "target": "import-tasks",
}

#: L-general-4710 to 4725: what the calendar does with an event, beside the Timeline's own keys (timeline-controls).
GAPS_LATE_TOPICS.append(
    {
        "id": "calendar-events",
        "keywords": (
            "add an event", "add to the calendar", "all day event", "how long an event is", "event end time", "move an event",
            "reschedule an event", "drag an event", "make an event longer", "repeating event", "repeat on the calendar", "jump to a date",
        ),
        "body": (
            "On the Timeline's Calendar you add, move and finish reminders and events without leaving it.\n"
            "## Add\n- Double-click a day or hour, or press Add or N. Add is in the Timeline's bar in every view.\n"
            "- Words set it: \"Conference from 9am to 11am\", \"all day friday\" or \"every week\". A name alone takes the day and time shown.\n"
            "- More options has Repeat and Alert. An event is a reminder with an end, a place and people, or All day.\n"
            "## Change\n- Press one for a card to edit, finish or bin it.\n"
            "- Drag it to another day or hour, or press Alt and an arrow on it. It keeps its length.\n"
            "- Drag an event's foot, or press Alt, Shift and up or down, to change its end. Undo puts any of these back.\n"
            "- A repeat is faint on its coming days, and only its next one moves.\n"
            "## Find a day\n- Arrows walk the days, Page Up and Page Down the months, T is today and Enter or Space opens the day.\n"
            "- The month's name opens a date picker.\n"
            "- On a phone, press a day in the month to list it and what follows. Today comes back to now."
        ),
        "badge": {"label": "Timeline", "tab": "timeline"},
    }
)
GAPS_LATE_META["calendar-events"] = {"title": "Events on the calendar", "path": "Timeline tab, Calendar"}

GAPS_LATE_TOPICS.append(
    {
        "id": "tab-order",
        "keywords": (
            "reorder tabs", "tab order", "move a tab", "rearrange tabs", "order of the tabs", "drag a tab",
            "move left", "move right", "reset the tab order",
        ),
        "body": (
            "The main tabs can be put in your own order. Dashboard stays first, because the app opens there.\n"
            "## Moving a tab\n- Drag it. On a touch screen, hold it first, then drag.\n"
            "- Or right-click or hold it and choose Move left or Move right. Ctrl+Shift+Left or Right moves the focused tab.\n"
            "## Where it shows\n- The phone's bar holds the first four and More the rest.\n"
            "- To go back: Reset the tab order, in the same menu or in Settings, General, Simple mode."
        ),
        "badge": {"label": "Tab order", "section": "general", "target": "tab-order-reset"},
    }
)
GAPS_LATE_META["tab-order"] = {"title": "Changing the order of the tabs", "path": "Drag a tab, or right-click or hold one"}

#: L-chat-8402: what Chat answers that no note holds, with no model running.
GAPS_LATE_TOPICS.append(
    {
        "id": "ask-anything",
        "keywords": (
            "general questions", "general knowledge", "ask anything", "what can chat answer without a model", "teach me something",
            "write an email without a model", "homework help", "20 questions", "play a game", "questions not in my notes", "built-in reference", "chat without a model",
        ),
        "body": (
            "Chat answers more than your notes, with no model and nothing sent anywhere. Your notes always come first.\n"
            "## Learn and look up\n- \"Teach me the quadratic equation\", \"how do volcanoes form\" or \"what is inflation\"; add \"like I'm 5\" for plainer words.\n"
            "- Words, capitals, dates, what a short form stands for, or \"3 facts about Mars\".\n"
            "## Work out\n- Equations with their steps, percentages, savings, bills to split and sums told as a story.\n"
            "- \"Quiz me on fractions\" or on capitals gives practice with the answers underneath.\n"
            "- \"Turn my standup note into an email\" (a text, a checklist, bullets) makes a note over in its own words.\n"
            "- \"20 questions\" plays the game: you think of a thing, it asks, you press Yes, No or Not sure.\n"
            "## Write and fix\n- Emails, letters, speeches, poems, plans, packing lists and short code; gaps in [brackets] are yours to fill.\n"
            "- Paste text after a colon to shorten it, correct it, or make it polite, formal or plainer: \"make this shorter: ...\".\n"
            "## Get advice\n- \"My sink is blocked, what do I do\" or \"how do I ask for a raise\" gives steps. \"Tea or coffee\" weighs the two.\n"
            "## Know where it came from\n- An answer from outside your notes ends with General knowledge, not from your notes, and names its source.\n"
            "- What it does not know it says, with a link to web search and to connecting a model.\n"
            "- A model adds free conversation, longer writing and anything beyond the built-in reference."
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    }
)
GAPS_LATE_META["ask-anything"] = {"title": "Asking about anything, with no model", "path": "Chat tab"}

#: Notes to hand to somebody who has no Tessellate (web-copy.js), beside what each export holds (export-details).
GAPS_LATE_TOPICS.append(
    {
        "id": "web-page",
        "keywords": (
            "save as a web page", "web page of my notes", "share notes with someone", "send notes to a friend", "website from my notes",
            "publish my notes", "open notes without tessellate", "notes in a browser",
        ),
        "body": (
            "Notes save as one web page that anybody can open in a browser, with no Tessellate and no connection.\n"
            "## Save one\n- A category or a tag: open its ⋯ menu and choose Save as a web page.\n"
            "- Any search or filter: the ⋯ menu above the notes, Save what is listed as a web page.\n"
            "- Ticked notes: Select, then More, Save as a web page. All of them: Settings, Import & export.\n"
            "- Type the name the page opens with, and send or keep the file it saves.\n"
            "## In the page\n- A list by category, a search and a map of the links. / goes to the search.\n"
            "- Links between the notes work, and it says which notes link to the one you read.\n"
            "- Pictures, diagrams, tables and formulas are inside the file. Other attached files are named, not included.\n"
            "## Private notes\n- They are always left out, and the window says how many."
        ),
        "badge": {"label": "Import & export", "section": "data", "target": "export-web"},
    }
)
GAPS_LATE_META["web-page"] = {
    "title": "Notes as a web page anyone can open", "path": "Settings, Import & export, Web page", "target": "export-web",
}

#: Captions, cross-references, lists and the index (documents-refs.js): Word's References tab.
GAPS_LATE_TOPICS.append(
    {
        "id": "document-references",
        "keywords": (
            "caption", "captions", "figure number", "table number", "list of figures", "list of tables", "cross-reference",
            "cross reference", "index of a document", "mark for the index", "reference not found", "endnotes",
        ),
        "body": (
            "A document numbers its figures and tables. All of this is under References, beside Formatting, and in the / menu, with Styles for how headings and text look.\n"
            "## Captions\n- A line reading Figure: Words or Table: Words shows as Figure 2: Words, counted down the page.\n"
            "- It is under References and in a table's own menu. End it with ^a-name to point at it. The name is hidden until you are on the line.\n"
            "## Cross-references\n- [[#^a-name]] reads Figure 2, the heading's words or the number of a list line, and jumps there.\n"
            "- [[#^a-name|your words]] keeps your words. Reference not found means the line it named is gone.\n"
            "## Endnotes\n- The property notes: end heads the footnotes Endnotes, at the end of the document.\n"
            "- Your own Notes or Endnotes heading, with nothing under it, takes them instead.\n"
            "## Lists and index\n- [List of figures], [List of tables] and [Index] on a line of their own draw there.\n"
            "- [Bibliography: key1, key2] lists those sources only, in the document's citation style.\n"
            "- %%index: owls%% marks a place for the index, and %%index: birds, owls%% a sub-entry. Marks never show.\n"
            "## Sources\n- References, Sources lists the sources of this document or of every one, and where each is cited.\n"
            "- Edit, Cite here, Remove one never cited, or Merge the same source under two keys."
        ),
        "badge": {"label": "Documents", "tab": "documents"},
    }
)
GAPS_LATE_META["document-references"] = {"title": "Captions, cross-references and an index", "path": "A document"}
