"""Guide topics that follow `help_topics_more_gaps` (at its size cap), in the same shape.

`help_topics_more_gaps` ends by taking `GAPS_LATE_TOPICS` and `GAPS_LATE_META` in, so a topic
here reaches the Guide, the manual and the '?' cards as any other does.
"""

from __future__ import annotations

GAPS_LATE_TOPICS: list[dict] = []
GAPS_LATE_META: dict[str, dict] = {}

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
            "## Print one\n- Calendar: on the Timeline's Calendar, choose Options, Print. It prints the month, week or day on screen.\n"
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
            "- Undo on the toast takes the notes and their reminders out again.\n"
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
