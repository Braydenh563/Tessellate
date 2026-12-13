"""The whole-notebook tools (L-chat-381): which are writes, and the cues that offer them.

Kept apart from `tool_sets`, which is at its line cap. These tools are `skill_only`, so they cost
the prompt budget nothing until a cue below names them.
"""

from __future__ import annotations

WRITE = {"rename_board", "duplicate_board", "export_note", "set_setting"}
#: They change something already there, so they ask first.
CHANGE = frozenset({"rename_board", "set_setting"})
#: They add something new, so they run with an Undo.
ADD = frozenset({"duplicate_board", "export_note"})

GROUPS: list[tuple[tuple[str, ...], tuple[str, ...]]] = [
    #: The records engine (L-chat-634): rows the app counts, drawn as the answer's layout.
    (
        ("query_records",),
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
        ("export_note", "search_notes"),
        ("export", "download", "as markdown", "save as a file"),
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
