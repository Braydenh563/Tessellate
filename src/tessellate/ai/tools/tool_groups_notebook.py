"""The whole-notebook tools (L-chat-381): which are writes, and the cues that offer them.

Kept apart from `tool_sets`, which is at its line cap. These tools are `skill_only`, so they cost
the prompt budget nothing until a cue below names them.
"""

from __future__ import annotations

WRITE = {"rename_board", "duplicate_board", "export_note", "export_notes", "set_setting", "edit_tasks"}
#: They change something already there, so they ask first.
CHANGE = frozenset({"rename_board", "set_setting", "edit_tasks"})
#: They add something new, so they run with an Undo.
ADD = frozenset({"duplicate_board", "export_note", "export_notes"})

GROUPS: list[tuple[tuple[str, ...], tuple[str, ...]]] = [
    #: The records engine (L-chat-634): rows the app counts, drawn as the answer's layout.
    (
        ("read_records",),
        ("last ", "newest", "latest", "recent", "table", " per ", " by ", "every ", "how many", "which notes", "decisions", "goals", "show me"),
    ),
    #: The whole notebook by kind and day (L-chat-381). Offered by cue, not in
    #: the full list: a lister for every kind would cost every round.
    (
        ("start_quiz", "start_flashcards"),
        ("quiz me", "quiz", "test me", "flashcard", "flash card", "revise", "revision", "questions about", "study"),
    ),
    (
        ("rename_board", "duplicate_board", "search_whiteboard", "list_boards"),
        ("rename the", "rename board", "duplicate", "copy the board", "copy of the board", "clone", "rename the map", "board called"),
    ),
    (
        ("export_note", "export_notes", "search_notes"),
        ("export", "download", "as markdown", "save as a file", "as a zip", "back up"),
    ),
    #: Check a diagram's Mermaid before saving it in a document (L-chat-844).
    (
        ("render_mermaid", "create_document", "edit_document"),
        ("mermaid", "flowchart", "sequence diagram", "class diagram", "er diagram", "gantt", "state diagram"),
    ),
    #: The agent takes the person there (L-chat-990): a place in Tools and features, ringed on screen.
    (
        ("find_on_screen", "search_help"),
        ("show me where", "where is the", "where do i find", "where can i find", "take me to", "walk me through", "point me to", "show me around"),
    ),
    #: The checklist lines of the notes (L-general-1007): offered by cue, so the full list pays nothing for them.
    (
        ("list_tasks", "edit_tasks", "search_notes"),
        ("my tasks", "task list", "to-do", "todo", "to do list", "open tasks", "tick off", "check off", "the task", "a task", "add a task", "someday"),
    ),
    (
        ("set_setting", "search_help"),
        ("turn off", "turn on", "switch off", "switch on", "disable", "enable", "change my persona", "persona", "make the text", "spell check", "companion", "night run"),
    ),
    (
        ("list_everything", "list_boards", "object_history", "list_documents", "search_files", "search_whiteboard"),
        (
            "everything", "what did i make", "what did i add", "history of", "edit history", "edited",
            "last changed", "when did i", "boards", "maps", "recordings", "graph view", "graph views",
            "diagrams", "code files", "images", "audio", "between", "from the",
        ),
    ),
]
