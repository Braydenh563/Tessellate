"""The act registry's table (CHAT_PLAN "The deterministic foundation",
decision 53), a leaf with no imports of its own: the acts, the intents that
wait for Confirm, and the text generated from them (the capability line, the
palette rows, the Guide topic, Ask's line). `ai/acts.py` runs the acts over
`ai/commands.py`; `commands.py` and `help_topics_more.py` read this table, so
neither has to import the runner (an import cycle the lints refused).
"""

from __future__ import annotations

import re

from dataclasses import dataclass

from tessellate.ai import act_synonyms, composer_calendar
from tessellate.core.listing import listed
from tessellate.core.lazyre import lazy_compile

#: The act runner's `propose` (acts.py), set when acts.py is imported: the
#: agent's `propose_act` tool (ai/tools) calls it through this leaf rather
#: than importing the runner, which imports commands, which imports tools
#: (the import cycle `tests/test_no_import_cycles.py` refuses).
#: `api/routes_chat.py` imports acts at module level, so the app always has it.
proposer = None

#: `commands.read`, set when commands.py is imported, for the composer's
#: "is this an act it could not finish" check (composer -> commands closes
#: the same cycle). None reads as "cannot tell", and the composer then says nothing.
READER = None


#: The one reading (`reading.read`) and Chat's help sentence
#: (`composer.help_line`), set by those modules when they are imported, for
#: the Guide (`help_chat`): it sits above both in the import graph (tools and
#: the librarian import it), so it reads them through this leaf. Unset, the
#: Guide keeps its keyword rules and its topic text (decision 59, step 4).
reader = None
help_sentence = None


#: `commands.read_typed`, set when `commands` is imported (the routes do), for
#: `intent.classify`: intent sits below commands in the import graph, so it
#: reads the typed commands through this leaf rather than importing them.
def typed_reader(text, now):  # noqa: ANN001, ARG001
    """Replaced by `commands.read_typed` when that module is imported."""
    return None


#: What a sentence calls each setting the set_setting act changes (`app_acts`), in the order they are tried ("desktop companion" before "companion").
SETTING_NAMES = (
    ("desktop_companion", r"(?:desktop|tray|corner window) companion"),
    ("companion", r"(?:corner |little )?(?:companion|buddy|mascot)"),
    ("spelling", r"(?:spell ?check(?:er|ing)?|spelling(?: check(?:er|ing)?)?)"),
    ("grammar", r"(?:gramm[ae]r(?: ?check(?:er|ing)?)?|proofreading)"),
    ("personas", r"(?:using )?(?:the )?personas?(?: voices?)?"),
    ("night", r"(?:night (?:run|shift|pass|job|work)|nightly (?:run|pass)|autonomous (?:optimi[sz]ation|tasks))"),
)
#: `app_howto.standalone` ("how do I make a mind map" names its own process), set when app_howto is imported (Chat's
#: route does), for the composer's lists, which then leave the question to the Guide (L-chat-1907).
def numbered_ask(question):  # noqa: ANN001, ARG001
    """Whether a numbered thing's number is asked ("the table number"); `composer_property` answers it."""
    return False


def standalone_howto(question):  # noqa: ANN001, ARG001
    """Replaced by `app_howto.standalone` when that module is imported."""
    return False


#: Any setting's name, for a reader elsewhere that must not take "turn off spell check" for a phone's verb (`composer_ood`).
#: Settings `setting_asks` reads (web search is a server pref with its own card), so "turn off web search" is not a phone verb either.
SETTING_WORDS = "|".join([*(pattern for _key, pattern in SETTING_NAMES), r"web ?search(?:ing)?"])

#: The question repair (`question_noise.repair`), set when that module is
#: imported (intent, composer and the routes import it), for the Guide: the
#: speller reads the help text, so the Guide importing it back was a cycle
#: (`tests/test_no_import_cycles.py`). Unset, the Guide reads the words as typed.
repair = None

#: The plan reader (`ai/plan_writes.py`: a step's writes, the tools they need,
#: an edit's diff), set when that module is imported. The agent reads it
#: through this leaf because plan_writes imports acts and commands, which
#: import the agent (the import cycle `tests/test_no_import_cycles.py`
#: refuses). `ai/skill_runner.py` (which routes_chat imports at module
#: level) imports it at module level, so the app always has it.
plans = None


def propose(session, text: str, now, note_ids: list[int] | None = None) -> dict | None:  # noqa: ANN001
    """A model's proposed act through the registered runner (acts.propose)."""
    if proposer is None:
        raise RuntimeError("tessellate.ai.acts is not imported, so no act can be proposed")
    return proposer(session, text, now, note_ids)


#: The write intents that wait for Confirm before anything changes: all of them
#: (the owner, 2026-11-10, "any and all actions need the user's consent"). A
#: typed yes confirms the card that waits (`ai/consent.py`), a typed no drops it.
CONFIRM_INTENTS = frozenset({
    "reminder", "event", "complete", "uncomplete", "cancel", "snooze", "reschedule", "archive", "unarchive", "tag_many", "make_board", "new_note", "meeting", "pin", "unpin",
    "delete", "rename", "rename_tag", "rename_category", "create_category", "delete_category", "merge_categories", "delete_tag", "edit_text", "to_reminders", "restore", "move", "tag", "untag", "link", "unlink", "append", "set_name",
    "delete_document", "delete_skill", "board_card", "make_map", "set_theme", "remember", "counter",
    "board_shape", "board_library", "board_link", "board_move", "board_words", "board_remove", "board_restore", "map_node", "map_link", "make_diagram", "make_document", "make_skill", "check_learned",
    "chat_sort", "chat_group", "chat_rename", "chat_pin", "chat_folder", "contact_add", "contact_log",
    "board_rename", "board_copy", "note_export", "notes_export", "set_setting", "study_open", "seed_examples", "update_rates", "topic_rename", "topic_merge",
    "make_template", "template_section", "delete_template",
    "make_goal", "goal_step", "goal_tick", "goal_finish", "goal_delete", "goal_link", "goal_set", "doc_append", "doc_replace", "fact_edit", "reminder_rename", "reminder_priority", "goal_rename", "doc_rename",
})


@dataclass(frozen=True)
class Act:
    """One act: the intent `commands.read` gives, the verb it is said with,
    the slots it needs, what Undo runs, and how Help says it."""

    intent: str
    verb: str
    label: str
    help: str
    example: str
    slots: tuple[str, ...]
    #: The tool Undo runs, or "" for an act that changes nothing.
    inverse: str = ""
    writes: bool = True
    #: The words the palette puts in the box for this act, the caret after
    #: them ("Tag the note about "); "" for an act the palette's own starters
    #: already offer (reminders, a new note, find, summarise).
    stem: str = ""

    @property
    def confirm(self) -> bool:
        return self.intent in CONFIRM_INTENTS

    @property
    def chip(self) -> str:
        """The example as a button says it: a capital first (L-chat-35). The
        example itself stays as typed, since prose quotes it mid-sentence."""
        return self.example[:1].upper() + self.example[1:]


#: In the order the capability line says them.
_ACTS = (
    Act("reminder", "remind", "set a reminder", "Say what and when; it is set after you confirm. Say add buy stamps to my todo, with no time, to put a checklist line on your Todo note instead.",
        "remind me to call mum on Friday at 9", ("text", "due_at"), "delete_reminder"),
    Act("event", "add", "add a calendar event", "Say what and when; it is added to the calendar after you confirm, and Undo bins it.",
        "add an event gym Friday 3pm", ("text", "due_at"), "delete_reminder"),
    Act("complete", "complete", "tick off a task", "Names a reminder, a checklist line, a promise or a plan; it is ticked everywhere it shows after you confirm, and asked about if more than one fits. Say I called the vet and the open job is offered. After a list, tick the first one counts from that list.",
        "tick off buy milk", (), "complete_reminder", stem="Tick off "),
    Act("uncomplete", "complete", "untick a task", "Names a ticked reminder or checklist line; it is reopened after you confirm.",
        "untick buy milk", (), "complete_reminder", stem="Untick "),
    Act("cancel", "cancel", "cancel a task", "Names a reminder or a checklist line; a reminder goes to the bin and a checklist line is taken out of its note, after you confirm.",
        "cancel the dentist task", (), "restore_reminder", stem="Cancel the task "),
    Act("snooze", "snooze", "snooze a reminder", "Names a reminder and a new time; it moves after you confirm. Only reminders have a time, so a checklist line cannot be snoozed.",
        "snooze the dentist task until Friday", ("due_at",), "snooze_reminder", stem="Snooze the task "),
    Act("reschedule", "snooze", "move a reminder to a new time", "Names a reminder and the new time; it moves after you confirm, the card says the old time too, and Undo puts the old time back.",
        "move the dentist reminder to Friday at 9", ("due_at",), "snooze_reminder", stem="Move the reminder "),
    Act("tag", "tag", "tag notes", "Name the notes and the tags. The change waits for you to confirm.",
        "tag the knife note with kitchen", ("tags",), "tag_note", stem="Tag the note about "),
    Act("tag_many", "tag", "tag every note from a month", "Names a month, a week, a tag, a category or notes with none; the card says how many notes it reaches before anything changes, and one Undo puts them all back. Archive, move, pin, untag and delete take a set the same way.",
        "tag everything from March with spring", ("tags",), "tag_note", stem="Tag everything from "),
    Act("archive", "archive", "archive notes", "Names the notes; they leave the lists after you confirm and stay in the Archive, and Undo brings them back. Several at once are counted on the card first.",
        "archive the old trip notes", (), "archive_note", stem="Archive the note about "),
    Act("unarchive", "unarchive", "bring notes back from the archive", "Names notes that are in the Archive; they come back after you confirm, and Undo archives them again.",
        "unarchive the trip notes", (), "archive_note", stem="Unarchive the note about "),
    Act("untag", "untag", "take a tag off", "Name the tag and the notes. It waits for you to confirm.",
        "remove the tag urgent from the boiler note", ("tags",), "tag_note"),
    Act("move", "file", "move notes to a category", "Name the notes and the category. It waits for you to confirm.",
        "move the sourdough note to Cooking", ("category",), "edit_note", stem="Move the note about "),
    Act("new_note", "create", "make a new note", "Start with \"note:\" and the words; saved after you confirm, and Undo takes it back.",
        "note: buy milk and eggs", ("content",), "delete_note"),
    Act("meeting", "create", "start a meeting", "Starts a meeting note after you confirm; Undo bins it.",
        "start a meeting", (), "delete_note", stem="Start a meeting"),
    Act("pin", "pin", "pin a note", "Pins one note to the top of the list after you confirm; Undo unpins it.",
        "pin the dentist note", (), "pin_note", stem="Pin the note about "),
    Act("unpin", "unpin", "unpin a note", "Takes one note's pin off after you confirm; Undo pins it again.",
        "unpin the dentist note", (), "pin_note", stem="Unpin the note about "),
    Act("link", "link", "link two notes", "Names both notes. They are linked after you confirm, and Undo unlinks them.",
        "link the gym note to the running note", (), "unlink_notes", stem="Link the note about "),
    Act("unlink", "unlink", "unlink two notes", "Names both notes. They are unlinked after you confirm, and Undo relinks them.",
        "unlink the gym note from the running note", (), "link_notes", stem="Unlink the note about "),
    Act("rename", "rename", "rename a note", "Names the note and its new heading. It is renamed after you confirm.",
        "rename the gym note to Strength plan", ("title",), "edit_note", stem="Rename the note about "),
    Act("append", "add", "add a line to a note", "Names the words and the note. The line is added after you confirm.",
        "add buy chalk to the gym note", ("content",), "edit_note", stem="Add "),
    Act("delete", "delete", "delete a note", "Always waits for Confirm; the note goes to the bin and Undo restores it.",
        "delete the boiler note", (), "restore_note", stem="Delete the note about "),
    Act("rename_tag", "rename", "rename a tag", "Names the tag and its new name. It is renamed after you confirm, and Undo renames it back. A name that already exists is left to the Tag manager.",
        "rename the tag gym to fitness", ("old", "new"), "rename_tag", stem="Rename the tag "),
    Act("rename_category", "rename", "rename a category", "Names the category and its new name. It is renamed after you confirm, and Undo renames it back. A name that already exists is left to Manage categories.",
        "rename the category Work to Job", ("old", "new"), "rename_category", stem="Rename the category "),
    Act("create_category", "create", "make a category", "Names the category; it is made after you confirm, and Undo takes it away again. A name that already exists is left as it is.",
        "make a category called Hobbies", ("name",), "delete_category", stem="Create a category called "),
    Act("delete_category", "delete", "delete a category", "Names the category; its notes stay, as Uncategorised, and Undo files them back. Waits for Confirm.",
        "delete the category Hobbies", ("name",), "move_notes", stem="Delete the category "),
    Act("merge_categories", "rename", "merge two categories", "Names both; the first goes into the second after you confirm, and Undo files its notes back under it.",
        "merge category Work into Job", ("from", "into"), "move_notes", stem="Merge the category "),
    Act("delete_tag", "delete", "delete a tag", "Names the tag; it comes off every note after you confirm, and Undo puts it back on the same notes.",
        "delete the tag harbor", ("name",), "tag_note", stem="Remove the tag "),
    Act("edit_text", "rename", "replace a note's text", "Names the note and the new words, or one phrase to swap (change Bluegum-5G to 6G in the wifi note); the card shows the old and the new, and Undo puts the old text back.",
        "edit the wifi note: use channel 6", ("content",), "edit_note", stem="Replace the text of "),
    Act("to_reminders", "remind", "make reminders from a list", "Names the note's list and a time; one reminder per open checklist line, after you confirm, and Undo bins them.",
        "turn the action items into reminders for Friday", ("due_at",), "delete_reminder", stem="Set reminders from "),
    Act("restore", "restore", "restore a note from the bin", "Names a note in the bin. It is restored after you confirm, and Undo bins it again.",
        "restore the passport note", (), "delete_note", stem="Restore the note about "),
    Act("set_name", "call", "set your name", "Say what to call you; it is saved after you confirm, and Undo puts the old name back.",
        "call me Sam", ("name",), "set_display_name", stem="Call me "),
    Act("run_skill", "open", "run a skill", "Names a saved skill; the card asks before the run starts, and every change it makes can be undone.",
        "run the daily review skill", ("name",), writes=False, stem="Run the skill "),
    Act("delete_document", "delete", "delete a document", "Names the document; it goes to the bin after you confirm, and Undo brings it back.",
        "delete the document Harbor report", ("name",), "restore_document"),
    Act("delete_skill", "delete", "delete a saved skill", "Names one of your saved skills; it is deleted after you confirm, and Undo saves it again. Built-in skills stay.",
        "delete the skill Weekly tidy", ("name",), "save_skill"),
    Act("board_card", "add", "put a note on the whiteboard", "Names the note; it becomes a card on the board after you confirm, and Undo takes the card off (the note stays).",
        "put the boiler note on the whiteboard", (), "delete_board_item"),
    Act("make_map", "create", "make a mind map", "Names a note, or a title for an empty map; the map is made after you confirm, and Undo bins it.",
        "make a mind map from the boiler note", (), "delete_note"),
    Act("set_theme", "switch", "switch the theme", "Say light, dark or system; the app changes after you confirm, and Undo puts the earlier theme back.",
        "switch to dark mode", ("name",), "set_theme"),
    Act("counter", "add", "count with a counter", "Say add 1 to coffee; it adds a dated line to the note Counter: coffee after you confirm (the note is made the first time), and Undo takes the note or the line back out. Ask how many coffees this week to read it back.",
        "add 1 to coffee", ("name", "n"), "delete_note", stem="Add 1 to "),
    Act("remember", "add", "remember a preference", "Say remember that I prefer, like or want something; it is suggested after you confirm, and stays off until you accept it in Settings.",
        "remember that I prefer short answers", ("preference",), "drop_preference", stem="Remember that "),
    Act("make_board", "create", "start a board", "Names the board; an empty board is made after you confirm and read back to you, and Undo bins it.",
        "start a board for the kitchen", ("title",), "delete_note", stem="Start a board for "),
    Act("board_shape", "add", "draw a shape on the whiteboard", "Say the shape (rectangle, ellipse, diamond or frame) and the words in it; it is drawn on the whiteboard after you confirm, and Undo takes it off.",
        "draw a rectangle that says Launch on the whiteboard", ("shape",), "delete_board_item"),
    Act("board_library", "add", "place a library shape on the whiteboard", "Names a shape or symbol in the board library; one copy is placed on the whiteboard after you confirm, and Undo takes it off.",
        "put a decision symbol from the library on the whiteboard", ("query",), "delete_board_item"),
    Act("board_link", "link", "connect two whiteboard cards", "Names two cards on the whiteboard; a link is drawn between them after you confirm, and Undo removes the link.",
        "connect the Boiler service card to the Gym log card on the whiteboard", ("a", "b"), "drop_board_link"),
    Act("board_move", "move", "move a whiteboard item", "Names an item on the whiteboard and left, right, up or down; it moves a little after you confirm, and Undo moves it back.",
        "move the Launch shape on the whiteboard to the right", ("name", "direction"), "move_board_item"),
    Act("board_words", "rename", "reword a whiteboard item", "Names a shape, sticky, text box or frame on the whiteboard and the new words; it is changed after you confirm, and Undo puts the old words back.",
        "change the Launch shape on the whiteboard to say Ship it", ("name", "text"), "edit_board_item"),
    Act("board_remove", "delete", "take an item off the whiteboard", "Names a shape, sticky, text box, frame or card on the whiteboard; it comes off after you confirm, with its connectors, and Undo puts it back. A card's note stays.",
        "take the Launch shape off the whiteboard", ("name",), "restore_board_item"),
    Act("board_restore", "restore", "put a removed whiteboard item back", "Names a shape, sticky, text box, frame or card Chat took off the whiteboard; it comes back after you confirm, without its connectors, and Undo takes it off again.",
        "put the Launch shape back on the whiteboard", ("name",), "delete_board_item"),
    Act("map_node", "add", "add a topic to a mind map", "Names the topic, the map and, if you like, the parent topic; it is added after you confirm, and Undo takes it off.",
        "add the node Beach under Paris on the Trips mind map", ("text", "map"), "drop_map_node"),
    Act("map_link", "link", "cross-link two mind map topics", "Names two topics of one mind map; a link is drawn between them after you confirm, and Undo removes the link.",
        "link Paris to Rome on the Trips mind map", ("a", "b", "map"), "drop_board_link"),
    Act("make_diagram", "create", "draw a tree of new notes", "Names a root and what hangs under it; a note for each is made and laid out as a tree on the whiteboard after you confirm, and Undo takes the cards off and bins the notes.",
        "draw a diagram of Trips with Paris, Rome and Oslo", ("root", "children"), "delete_board_item"),
    Act("make_document", "create", "write a document", "Names the title and gives the text after a colon (write a document called Harbor report: the findings); it is saved after you confirm, and Undo bins it. With no text, “write” says writing one needs a model, and “new document called Harbor report” makes it empty.",
        "write a document called Harbor report: Findings for the harbor", ("title", "body"), "delete_document"),
    Act("make_skill", "add", "save a skill", "Names the skill and what it does (save a skill called Weekly tidy that tidies my notes); it is saved after you confirm, and Undo deletes it.",
        "save a skill called Weekly tidy that tidies my notes", ("name", "prompt"), "delete_skill"),
    Act("check_learned", "open", "check what it learned", "Re-reads what the notebook has learned against its notes after you confirm; what no longer holds is retired, and Undo puts it back.",
        "check what you have learned", (), "undo_learned_check"),
    Act("chat_sort", "sort", "sort the chat list", "Say recent, oldest, name or most messages; the sidebar lists your chats that way after you confirm, and Undo puts the earlier order back.",
        "sort my chats by name", ("sort",), "edit_chats"),
    Act("chat_group", "group", "group the chat list", "Say day, week or folder (or ungroup my chats); the sidebar groups your chats that way after you confirm, and Undo puts the earlier grouping back.",
        "group my chats by week", ("group",), "edit_chats"),
    Act("chat_rename", "rename", "rename a chat", "Names a saved chat and its new name; it is renamed after you confirm, and Undo puts the old name back.",
        "rename the chat about Paris to Trip plans", ("chat", "title"), "edit_chats"),
    Act("chat_pin", "pin", "pin a chat", "Names a saved chat; it is pinned to the top of the list (or unpinned, with unpin) after you confirm, and Undo reverses it.",
        "pin the chat about Paris", ("chat",), "edit_chats"),
    Act("chat_folder", "move", "move a chat into a folder", "Names a saved chat and a folder; it is filed there after you confirm (a new name makes the folder), and Undo moves it back.",
        "move the chat about Paris to the folder Trips", ("chat", "folder"), "edit_chats"),
    Act("contact_add", "add", "add a contact", "Names a person, with a phone, email, address or link if you have one; they are added to Contacts after you confirm, and Undo removes them.",
        "add a contact called Sarah Lee, phone 0412 555 019", ("name",), "edit_contacts"),
    Act("contact_log", "log", "log a call with a contact", "Names a contact and what happened (a call, meeting or message); the line is logged on them after you confirm, and Undo takes it off.",
        "log a call with Sarah Lee: asked about the lease", ("contact", "text"), "edit_contacts"),
    Act("contact_nickname", "nickname", "give a person a nickname", "Names a person and another name they go by; it counts for them everywhere after you confirm, and Undo takes it off.",
        "call Genevieve Gen", ("contact", "name"), "edit_contacts"),
    Act("contact_unnickname", "nickname", "take a nickname off", "Names a person and one of their other names; it is taken off after you confirm, and Undo puts it back.",
        "stop calling Genevieve Gen", ("contact", "name"), "edit_contacts"),
    Act("make_template", "create", "make a template", "Say its name and its sections; it is saved after you confirm, new notes can start from it, and Undo removes it.",
        "make a template called Lab report with sections Aim, Method and Results", ("name",), "drop_template"),
    Act("template_section", "change", "change a template", "Names a saved template and a section to add or remove; it changes after you confirm, and Undo puts the template back.",
        "add a section called Discussion to the Lab report template", ("name", "section"), "save_template"),
    Act("delete_template", "delete", "delete a template", "Names a saved template; it goes after you confirm, and Undo saves it again.",
        "delete the Lab report template", ("name",), "save_template"),
    Act("show_template", "open", "show a template", "Shows a saved template's text, to read before you change it.", "show the Lab report template", (), writes=False),
    Act("doc_append", "add", "add a line to a document", "Names the text and the document; it goes at the end after you confirm, and Undo puts the old text back.",
        "add Check the tide tables to the Harbor report document", ("text", "name"), "edit_document"),
    Act("doc_replace", "change", "replace words in a document", "Names the old and the new words and the document; every match changes after you confirm, and Undo puts the old text back.",
        "replace 400 euros with 450 euros in the Harbor report document", ("old", "new", "name"), "edit_document"),
    Act("make_goal", "create", "make a goal", "Say its name and, after with steps, its steps; it is made after you confirm, and Undo deletes it.",
        "make a goal called Learn Spanish with steps vocab and verbs", ("name",), "edit_goals"),
    Act("goal_step", "add", "add a step to a goal", "Names the step and the goal; it is added after you confirm, and Undo takes it off.",
        "add grammar to the Learn Spanish goal", ("step", "goal"), "edit_goals"),
    Act("goal_tick", "change", "tick off a goal's step", "Names a step and its goal (untick to undo one); it changes after you confirm, and Undo puts it back.",
        "tick vocab on the Learn Spanish goal", ("step", "goal"), "edit_goals"),
    Act("goal_finish", "change", "finish or reopen a goal", "Names a goal; it is marked achieved (or open again) after you confirm, and Undo reverses it.",
        "finish the Learn Spanish goal", ("goal",), "edit_goals"),
    Act("goal_delete", "delete", "delete a goal or list", "Names a goal, or a list with its kind first (delete the list “Groceries”); it goes with its steps after you confirm, and Undo makes it again.",
        "delete the Learn Spanish goal", ("goal",), "edit_goals"),
    Act("goal_rename", "rename", "rename a goal or list", "Names a goal or list and its new name; it is renamed after you confirm, and Undo puts the old name back.",
        "rename the goal Learn Spanish to Learn Italian", ("old", "new"), "edit_goals"),
    Act("reminder_rename", "rename", "rename a reminder", "Names a reminder and its new words; they change after you confirm, and Undo puts the old words back. The time stays.",
        "rename the reminder Call Sam to Ring Sam", ("old", "new"), "rename_reminder"),
    Act("reminder_priority", "change", "set a reminder's priority", "Names a reminder, or a set such as all reminders due this week, and high, normal or low; it changes after you confirm, and one Undo puts each back.",
        "make the Call Sam reminder high priority", ("priority",), "set_priorities"),
    Act("doc_rename", "rename", "rename a document", "Names a document and its new title; it is renamed after you confirm, and Undo puts the old title back.",
        "rename the document Trip plan to Rome trip", ("old", "new"), "rename_document"),
    Act("goal_link", "link", "link a note to a goal", "Names a note (or a document, board or bookmark) and a goal, or one of its steps (unlink takes it off); it is linked after you confirm, and Undo reverses it.",
        "link the Harbor report note to the Learn Spanish goal", ("note", "goal"), "edit_goals"),
    Act("goal_set", "change", "repeat a list or set a goal's term", "Names a list and how often it repeats (daily, weekly, monthly), or a goal and its term (short, medium, long, someday); it changes after you confirm, and Undo reverses it.",
        "make the Learn Spanish goal long term", ("goal",), "edit_goals"),
    Act("find", "find", "find a note", "Lists the notes that match.", "find my note about the passport", (), writes=False),
    Act("similar", "find", "find similar notes", "Lists the notes closest in meaning to the one named, from the notes.", "find notes similar to the boiler note", (), writes=False),
    Act("open", "open", "open a note", "Opens the one note named.", "open the note about the boiler", (), writes=False),
    Act("open_object", "open", "open a document, board or mind map", "Names a note, document, board or mind map; a button opens it (several matches give one button each).",
        "open the document Test Document", ("name",), writes=False),
    Act("board_rename", "rename", "rename a board", "Names a whiteboard or mind map and its new title; it is renamed after you confirm, and Undo puts the old title back.",
        "rename the Kitchen board to Kitchen renovation", ("name", "title"), "rename_board"),
    Act("board_copy", "create", "duplicate a board", "Names a whiteboard or mind map; a copy is made after you confirm, and Undo bins the copy.",
        "duplicate the Kitchen board", ("name",), "delete_note"),
    Act("note_export", "open", "export a note", "Names a note or document; after you confirm it downloads as a Markdown file. Nothing in the notebook changes.",
        "export the boiler note as markdown", ("name",), writes=False),
    Act("notes_export", "open", "export several notes as a zip", "Names a tag, category or topic; after you confirm the notes in it download as one zip of Markdown files. Private and binned notes stay out, and nothing changes.",
        "export my notes tagged home as a zip", ("tag",), writes=False),
    Act("set_setting", "change", "change a setting", "Turn spell check, grammar check, the night run, the desktop or corner companion on or off, make the text bigger, or change your persona; the card names the setting, and Undo puts it back.",
        "turn off spell check", ("setting",), "set_setting"),
    Act("topic_rename", "rename", "rename a graph topic", "Names a topic and its new name; it is renamed after you confirm, the graph's legend and the note cards show it, and Undo puts the old name back.",
        "rename the glaze topic to Pottery", ("name", "title"), "rename_topic"),
    Act("topic_merge", "rename", "merge two graph topics", "Names both topics; they become one after you confirm, and Undo, or Reset topic edits on the graph, splits them again.",
        "merge the glaze and kiln topics", ("name", "other"), "set_topic_edits"),
    Act("study_open", "open", "reopen saved flashcards or a quiz", "Say review my flashcards or go back to my quiz; the last saved set opens in the Library after you confirm.",
        "review my flashcards", (), writes=False),
    Act("goal_progress", "find", "say how a goal is going", "Names a goal; says its steps done and its target date, from the Goals tab.",
        "how is my Learn Spanish goal going", ("goal",), writes=False),
    Act("fact_edit", "change", "change a fact a note states", "Say change my handicap to 22; the note line that states it is changed after you confirm (the card shows the old and new line), and Undo puts the note back. With no such line it offers to save the fact as a new note.",
        "change my handicap to 22", ("slot", "value"), "edit_note"),
    Act("seed_examples", "add", "add the example notes", "Say add example notes in an empty notebook; the sample notes are added after you confirm, and Undo bins them again.",
        "add example notes", (), "unseed_examples"),
    Act("update_rates", "change", "update the exchange rates", "Gets the European Central Bank's daily rates after you confirm, and at no other time; rates you typed are kept, and Undo puts the old ones back.",
        "update the exchange rates", (), "restore_rates"),
    Act("navigate", "open", "open a part of the app", "Goes to Settings, the graph, the timeline and the rest.",
        "open settings", ("surface",), writes=False),
    Act("summarise", "summarise", "summarise notes", "Says what a set of notes holds, from the notes.",
        "summarise my gym notes", (), writes=False),
)
ACTS: dict[str, Act] = {a.intent: a for a in _ACTS}

#: Every agent tool that writes, and the acts that say the same thing in
#: words, with or without a model (L-chat-288, CHAT_PLAN decision 75): the
#: audit of what Chat can do to the notebook, kept true by
#: `tests/test_act_parity_l288.py`. A string is the LEDGER row that builds
#: the missing act; "agent" marks upkeep a person never asks for in words.
TOOL_ACTS: dict[str, tuple[str, ...] | str] = {
    "add_board_shape": ("board_shape",), "add_map_node": ("map_node",), "add_whiteboard_card": ("board_card",),
    "add_whiteboard_link": ("board_link",), "archive_note": ("archive", "unarchive"), "audit_link_reasons": "agent",
    "add_event": ("event",), "check_learned": ("check_learned",), "complete_reminder": ("complete", "uncomplete"), "delete_reminder": ("cancel",), "export_notes": ("notes_export",),
    "create_category": ("create_category",), "create_document": ("make_document",), "create_mindmap": ("make_map",),
    "create_note": ("new_note", "meeting"), "delete_board_item": ("board_remove",), "delete_category": ("delete_category",),
    "delete_document": ("delete_document",), "delete_note": ("delete",), "delete_skill": ("delete_skill",),
    "delete_tag": ("delete_tag",), "edit_board_item": ("board_words",),
    "edit_chats": ("chat_sort", "chat_group", "chat_rename", "chat_pin", "chat_folder"),
    "edit_contacts": ("contact_add", "contact_log", "contact_nickname", "contact_unnickname"),
    "edit_document": ("doc_append", "doc_replace"), "edit_goals": ("make_goal", "goal_step", "goal_tick", "goal_finish", "goal_delete", "goal_link", "goal_set", "goal_rename", "reminder"),
    #: A checklist line ticked or unticked from words (L-general-1007); adding and parking are the agent's.
    "edit_tasks": ("complete", "uncomplete"), "edit_note": ("edit_text", "fact_edit", "append", "rename", "to_reminders"),
    "generate_diagram": ("make_diagram",), "link_map_nodes": ("map_link",), "link_notes": ("link",),
    "map_from_note": ("make_map",), "merge_categories": ("merge_categories",), "move_board_item": ("board_move",),
    "move_notes": ("move",), "pin_note": ("pin", "unpin"), "place_library_item": ("board_library",),
    "rename_category": ("rename_category",), "rename_tag": ("rename_tag",), "restore_board_item": ("board_restore",),
    "restore_link_reasons": "agent", "restore_note": ("restore",), "save_skill": ("make_skill",),
    "rename_board": ("board_rename",), "duplicate_board": ("board_copy",), "export_note": ("note_export",), "set_setting": ("set_setting",),
    "set_reminder": ("reminder", "snooze", "reschedule"), "tag_note": ("tag", "tag_many", "untag"), "unlink_notes": ("unlink",),
}
#: Notebook features with neither a tool nor an act yet, each with its row
#: (templates were one until `template_acts`, L-chat-289).
FEATURE_GAPS: dict[str, str] = {}


# --- what the surfaces say, generated -------------------------------------------------------


#: Undoing acts ("take a tag off") are the same change the other way: a list names the doing once.
UNDOING = frozenset({"untag", "unpin", "unlink"})

#: The changes by kind, the everyday ones first in each; an act under none is the last kind's.
_CHANGE_HEADS = (
    ("Reminders and events", ("reminder", "event", "complete", "snooze", "reschedule", "uncomplete", "cancel", "reminder_priority", "reminder_rename", "to_reminders")),
    ("Notes", ("new_note", "append", "rename", "edit_text", "pin", "link", "meeting", "fact_edit")),
    ("Filing", ("tag", "move", "archive", "delete", "restore", "tag_many", "unarchive")),
    ("Tags and categories", ("create_category", "rename_tag", "merge_categories", "rename_category", "delete_category", "delete_tag", "topic_rename", "topic_merge")),
    ("Boards and mind maps", ("board_card", "make_map", "board_shape", "make_board", "board_library", "board_link", "board_move", "board_words",
                              "board_remove", "board_restore", "map_node", "map_link", "make_diagram", "board_rename", "board_copy")),
    ("Documents and templates", ("make_document", "doc_append", "make_template", "doc_replace", "doc_rename", "delete_document", "template_section",
                                 "delete_template")),
    ("Goals and lists", ("make_goal", "goal_step", "goal_tick", "goal_finish", "goal_delete", "goal_rename", "goal_link", "goal_set")),
    ("Chats and contacts", ("contact_add", "contact_log", "chat_rename", "chat_sort", "chat_group", "chat_pin", "chat_folder", "contact_nickname",
                            "contact_unnickname")),
    ("The app", ()),
)
#: How many of a kind are named before the press.
_SHOWN = 3


def _changes_by_kind(writes: dict[str, str]) -> list[tuple[str, list[str]]]:
    """Each heading with the labels of its acts; the heading with none named takes the rest."""
    placed = {intent for _, intents in _CHANGE_HEADS for intent in intents}
    rest = tuple(i for i in writes if i not in placed)
    kinds = [(head, [writes[i] for i in intents or rest if i in writes]) for head, intents in _CHANGE_HEADS]
    return [(head, said) for head, said in kinds if said]


def changes_list() -> tuple[str, str]:
    """Every change the registry makes: a short line a kind, and the whole list
    as a fold to press (`[!toggle]`), so an answer is never one long wall."""
    writes = {a.intent: a.label for a in _ACTS if a.writes and a.intent not in UNDOING}
    kinds = _changes_by_kind(writes)
    short = "\n".join(f"- **{head}**: {', '.join(said[:_SHOWN])}{' and more' if len(said) > _SHOWN else ''}." for head, said in kinds)
    full = "\n".join(f"> - **{head}**: {listed(said)}." for head, said in kinds)
    return short, f"> [!toggle]- All {len(writes)} changes\n{full}"


def capability_line() -> str:
    """Agent mode with no model, for a sentence that is not an act."""
    short, full = changes_list()
    return (
        f"With no model running I can do these myself, each after you confirm:\n\n{short}\n\n"
        f"I can also find or open a note. For example: {ACTS['reminder'].example}.\n\n{full}"
    )


def capability_short() -> str:
    """One line for an out-of-domain answer (CHAT_PLAN step 11): three of the
    registry's acts, the utilities, and the reminder's example to try."""
    said = ", ".join(ACTS[i].label for i in ("reminder", "new_note", "tag"))
    return f"I answer from your notes, and I can also {said}, work out sums and convert units. Try asking \u201c{ACTS['reminder'].example}\u201d."


#: Verbs only the app's own menus do (archive and unarchive moved to Chat, L-chat-46). A sentence that opens with one is an act said to the wrong place,
#: so it is answered "done in the app", never searched (audit 1029 C45).
_APP_VERB = lazy_compile(
    r"^(?:(?:and|then|please|can you|could you|would you|just)\s+)*"
    r"(?P<verb>restore|split|merge|duplicate|clone|combine)\s+(?:the|my|a|an|this|that|these|those|all|both|every|\w+)\b",
    re.IGNORECASE,
)


#: "lock the app": the padlock is the page's own button, so chat says where it is (L-chat-948).
_LOCK_APP = lazy_compile(
    r"^(?:(?:and|then|please|can you|could you|would you|just)\s+)*lock\s+(?:(?:down|up)\s+)?(?:the\s+|my\s+)?(?:app|application|tessellate|memorymap|notebook|notes|everything)\b(?:\s+(?:now|please|again))?\W*$",
    re.IGNORECASE,
)


def app_verb(text: str) -> str | None:
    """The app verb a sentence opens with ("archive the scarecrow joke"), or
    None. A question about the verb ("how do I archive a note?") does not open
    with it."""
    found = _APP_VERB.match(" ".join(str(text or "").split()))
    if found:
        return found.group("verb").lower()
    if _LOCK_APP.match(" ".join(str(text or "").split())):
        return "lock"
    #: Emptying a whole calendar or list is not an act here (composer_calendar).
    return "clear" if composer_calendar.bulk(text) else None


def schedules(text: str) -> bool:
    """Whether the sentence puts one thing in the calendar ("schedule lunch with Priya on Thursday at 1pm")."""
    return act_synonyms.restate(text).startswith("add an event ")


def app_verb_line(verb: str) -> str:
    """Where an app verb is done, in one line."""
    if verb == "clear":
        return composer_calendar.CLEAR_LINE
    if verb == "lock":
        return "I cannot lock the app from chat. Press the padlock at the top of the window, or pick Lock Tessellate in the command palette (it needs a password set in Settings)."
    where = {
        "restore": "open the Bin, or the Archive, and use Restore on the note",
        "split": "open the note and use Split in its menu",
        "merge": "use Tidy in Notes, Near-duplicate notes, which merges notes that say much the same",
    }.get(verb, "open the note and use its menu")
    return f"I do not {verb} notes from here: that is done in the app. To do it, {where}."


def ask_line(parsed: dict | None) -> str:
    """What Ask says to a sentence that is an act: where it is done."""
    act = ACTS.get((parsed or {}).get("intent", ""))
    label = act.label if act else ""
    if act and act.intent == "navigate" and (parsed or {}).get("surface"):
        #: Name the place ("open the clock timer"), so the line says what it would open, not just "a part of the app".
        label = " ".join(["open the", str(parsed["surface"]), str(parsed.get("tab") or "")]).strip()
    named = f" ({label})" if label else ""
    return f"That is something to do{named} rather than to look up: say it in Chat and it is done there, with Undo."


def palette_rows() -> list[dict]:
    """One palette row per act: its label, the words it puts in the box
    ("" for an act the palette's own starters already offer), an example and
    its help line (palette.js draws those with a stem under "Do")."""
    return [{"intent": a.intent, "label": a.label[:1].upper() + a.label[1:], "stem": a.stem, "example": a.example,
             "help": f"{a.help} For example: {a.example}."} for a in _ACTS]


#: Acts said as a whole sentence about a kind of thing (a category, a tag, a note's text, a list, a skill)
#: (`parity_acts`): offered by name they would outscore "delete a note" on a bare "delete".
SENTENCE_INTENTS = frozenset({"delete_category", "merge_categories", "delete_tag", "edit_text", "to_reminders", "run_skill"})
BOARD_INTENTS = frozenset({
    "board_shape", "board_library", "board_link", "board_move", "board_words", "board_remove", "board_restore", "map_node", "map_link",
    "make_diagram", "make_document", "make_skill", "check_learned",
})


#: The app acts (L-chat-389 to 391): their sentences ride the boards topic, and the settings one is named in Settings help too.
_APP_BOARD_INTENTS = frozenset({"board_rename", "board_copy", "note_export", "notes_export", "set_setting", "study_open", "seed_examples", "update_rates", "fact_edit", "goal_progress"})
_OWN_TOPIC_INTENTS = frozenset({"reminder_priority", "doc_rename", "goal_rename", "topic_rename", "topic_merge", "set_setting", "study_open", "seed_examples", "update_rates", "fact_edit", "goal_progress", "board_rename", "board_copy", "note_export", "notes_export", "make_template", "template_section", "delete_template", "show_template", "make_goal", "goal_step", "goal_tick", "goal_finish", "goal_delete", "goal_link", "goal_set", "doc_append", "doc_replace", "fact_edit"})


#: The acts pages' headings (docs/DESIGN.md, "Words"), the everyday ones first; an act under none goes to the last heading.
_ACT_HEADS = (
    ("Reminders and events", ("reminder", "event", "complete", "uncomplete", "snooze", "reschedule", "cancel", "reminder_rename", "to_reminders")),
    ("Write and change notes", ("new_note", "meeting", "append", "edit_text", "rename", "pin", "unpin", "link", "unlink")),
    ("File, archive and delete", ("move", "tag", "tag_many", "untag", "archive", "unarchive", "delete", "restore")),
    ("Tags and categories", ("create_category", "rename_category", "merge_categories", "delete_category", "rename_tag", "delete_tag")),
    ("Find and open", ("find", "similar", "open", "open_object", "navigate", "summarise")),
    ("Everything else", ()),
)
_ACT_BOARD_HEADS = (
    ("On the whiteboard", ("board_shape", "board_library", "board_link", "board_move", "board_words", "board_remove", "board_restore")),
    ("Mind maps and diagrams", ("map_node", "map_link", "make_diagram")),
    ("Boards, documents and exports", ("board_rename", "board_copy", "make_document", "note_export", "notes_export")),
    ("Everything else", ()),
)


def _acts_page(lead: str, acts: list, heads: tuple, *after: str, to_a_line: int = 3) -> str:
    """The lead, then each heading's example sentences, a few to a line so none is a wall."""
    placed = {intent for _, intents in heads for intent in intents}
    page = [lead]
    for head, intents in heads:
        said = [f"\"{a.example}\"" for a in acts if (a.intent in intents if intents else a.intent not in placed)]
        page += [f"## {head}"] + [f"- Say {', '.join(said[n:n + to_a_line])}." for n in range(0, len(said), to_a_line)]
    return "\n".join([*page, *(["## After you ask", *(f"- {line}" for line in after)] if after else [])])


def guide_topic() -> dict:
    """The Guide's topic on acts, generated from the registry."""
    #: The examples alone: each says what it does, and the labelled list outgrew the Guide's reply budget.
    #: Template, goal and document-edit acts are named in the Guide's templates, goals and documents topics instead (L-chat-289, 290, 296).
    acts = [a for a in _ACTS if a.intent not in BOARD_INTENTS | _OWN_TOPIC_INTENTS and not a.intent.startswith(("chat_", "contact_"))]
    return {
        "id": "chat-acts",
        "title": "Things Chat does for you",
        "keywords": ("what can chat do", "chat commands", "commands in chat", "do it for me", "acts", "an act",
                     "with no model running", "undo an act", "things chat does"),
        "badge": {"label": "Chat", "tab": "chat"},
        "body": _acts_page(
            "Chat does these from one sentence, with no model.", acts, _ACT_HEADS,
            "Each waits for Confirm, or type yes. Cancel or no drops it.",
            "Undo on the card or {keys:undo} takes it back.",
            "Add buy milk to today's note makes a bullet. Put it in today's note makes a note.",
        ),
    }


def guide_topic_boards() -> dict:
    """The second acts topic: the whiteboard, mind map, document and skill sentences (L-chat-60), split off to stay in the reply budget."""
    return {
        "id": "chat-acts-boards",
        "title": "Boards, maps and documents by sentence",
        "keywords": ("draw a shape by sentence", "connect two cards", "move a card on the board", "add a node to a mind map", "write a document in chat",
                     "save a skill in chat", "check what it learned", "board acts"),
        "badge": {"label": "Chat", "tab": "chat"},
        "body": _acts_page(
            "Say one sentence and a board, map or document changes, with no model.",
            [a for a in _ACTS if a.intent in BOARD_INTENTS | _APP_BOARD_INTENTS], _ACT_BOARD_HEADS,
            "Each waits for Confirm and has Undo.", to_a_line=2,
        ),
    }


# --- the tools a sentence reaches with no model (decision 59, step 1, Brief 84) ---------------

#: The tool each act runs through (`ai/tools`), so a reading of an act names
#: its tool as well as its intent. "navigate" opens a part of the app and
#: runs no tool.
ACT_TOOLS: dict[str, str] = {
    "topic_rename": "rename_topic", "topic_merge": "set_topic_edits", "board_rename": "rename_board", "board_copy": "copy_board", "note_export": "export_note", "notes_export": "export_notes", "set_setting": "set_setting", "study_open": "open_study", "seed_examples": "seed_examples", "update_rates": "update_rates", "fact_edit": "edit_note",
    "reminder": "set_reminder", "event": "add_event", "complete": "complete_reminder", "uncomplete": "complete_reminder", "cancel": "delete_reminder", "snooze": "snooze_reminder", "reschedule": "snooze_reminder", "archive": "archive_note", "unarchive": "archive_note", "tag_many": "tag_note", "make_board": "create_mindmap", "tag": "tag_note", "untag": "tag_note", "move": "edit_note",
    "new_note": "create_note", "meeting": "create_note", "pin": "pin_note", "unpin": "pin_note",
    "link": "link_notes", "unlink": "unlink_notes", "rename": "edit_note", "rename_tag": "rename_tag", "rename_category": "rename_category", "create_category": "create_category", "delete_category": "delete_category", "merge_categories": "merge_categories", "delete_tag": "delete_tag", "edit_text": "edit_note", "to_reminders": "set_reminder", "run_skill": "run_skill", "restore": "restore_note", "append": "edit_note",
    "delete_document": "delete_document", "delete_skill": "delete_skill", "board_card": "add_whiteboard_card", "make_map": "map_from_note", "remember": "save_user_preference", "counter": "create_note",
    "board_shape": "add_board_shape", "board_library": "place_library_item", "board_link": "add_whiteboard_link", "board_move": "move_board_item", "board_words": "edit_board_item", "board_remove": "delete_board_item", "board_restore": "restore_board_item", "map_node": "add_map_node", "map_link": "link_map_nodes",
    "make_diagram": "generate_diagram", "make_document": "create_document", "make_skill": "save_skill", "check_learned": "check_learned",
    "chat_sort": "edit_chats", "chat_group": "edit_chats", "chat_rename": "edit_chats", "chat_pin": "edit_chats", "chat_folder": "edit_chats", "contact_add": "edit_contacts", "contact_log": "edit_contacts", "contact_nickname": "edit_contacts", "contact_unnickname": "edit_contacts",
    "delete": "delete_note", "set_name": "set_display_name", "find": "search_notes", "similar": "find_similar_notes", "open": "get_note", "summarise": "summarize_notes",
}

#: A utility's kind (`utilities.kind_of`) to the tool a model would call for it.
UTILITY_TOOLS: dict[str, str] = {"clock": "get_current_time", "dates": "get_current_time"}

#: "due" as a time, not "due diligence": the end, or a when after it.
_WHEN = r"(?=$|[?.!]| (?:today|tomorrow|tonight|this|next|soon|now|later|on|by|in|before|yet|for me)\b)"


def _listing(nouns: str) -> str:
    """A request for the whole list of one kind of thing, said any of the
    ways people say it ("what tags do I have", "show me every tag I have",
    "all my tags", "which categories are there"), and nothing after the
    noun that makes it a question about one note ("what tags does the
    dentist note have" is not the list). Routing gold:
    `tests/fixtures/composer/routing_1011.json`."""
    ask = r"(?:(?:can|could|would) you |please |pls )?(?:list|show|give|tell|what|which)(?: me)?(?: all| every)?(?: of)?"
    tail = (
        r"(?: (?:do|have|did) i (?:have|got|use|used|made|got going)| i (?:have|use|used|made)| (?:are|r) there| exist| i(?:'ve| have) got)?"
        r"(?: (?:the )?most| so far| now| atm)?(?: (?:please|pls|plz))?[?.]*$"
    )
    return rf"^(?:{ask} |all |every )?(?:(?:are|r) )?(?:all |every )?(?:my |the |your )?(?:{nouns}){tail}"


#: The words that name one tool, most particular first: the first pattern
#: that matches the lowered sentence names the tool, ahead of the act or
#: question the sentence also reads as ("remove the tag urgent from every
#: note" is the tag's deletion, not one note's untagging). Words only, never
#: a date or a unit: those are `ai/recognise.py`'s (`tests/test_one_reader.py`).
TOOL_CUES: tuple[tuple[str, str], ...] = (
    #: The in-built browser's five (L-world-class-182): ahead of read_url, which any address names.
    ("browser_open", r"\bopen .+ in the (?:browser|web panel|panel)\b"),
    ("browser_read", r"\bread (?:the )?(?:open|current) page\b|\bread the page in the (?:browser|panel)\b"),
    ("browser_follow", r"\bfollow the (?:link|\w+ link)\b"),
    ("browser_find", r"\bfind .+ on (?:the|this) (?:open )?page\b"),
    ("browser_back", r"\bgo back a page\b|\bback to the (?:last|previous) page\b"),
    #: The agent takes the person there (L-chat-990): only when the sentence says "on screen" or names a tab or page to be taken to.
    ("find_on_screen", r"\bshow me where\b.+\bon (?:the |my )?screen\b|\btake me to the .+ (?:tab|page|screen)\b|\bpoint (?:me )?(?:to|at) .+ on (?:the |my )?screen\b"),
    ("read_url", r"https?://"),
    ("web_search", r"\b(?:search|look up|google)\b.*\b(?:the web|online|internet)\b"),
    ("edit_document", r"\b(?:rewrite|revise|edit) the document\b|\b(?:rewrite|edit|revise|change)\b.*\b(?:paragraph|section|line|sentence)s? (?:of|in) the .*document\b"),
    ("read_text", r"\bread the (?:dates|amounts|numbers|times|units)\b"),
    ("check_answer", r"\bcheck (?:this|that|the|my) (?:answer|draft|reply)\b"),
    ("propose_act", r"\bsuggest (?:something|an act|a change) to do\b"),
    ("save_user_preference", r"\bremember that i (?:prefer|like|want)\b|\bfrom now on\b"),
    ("ask_user", r"\bask me (?:which|what|before)\b"),
    ("compress_chat", r"\b(?:compress|shorten|condense) (?:this|the) (?:chat|conversation)\b"),
    ("make_plan", r"\bmake (?:me )?a plan\b|\bplan (?:the steps|out)\b"),
    ("search_chat_history", r"\b(?:earlier|previous|past|last|old) (?:chat|conversation)s?\b|\bwhat did we (?:talk|chat) about\b"),
    #: The look-back tools (skill-only, so they have no model-facing name): reached by their own words here.
    ("find_stale_notes", r"\bstale notes\b|\bnotes (?:i|that i) (?:haven't|have not|have never|didn't) (?:touched|opened|edited|looked at)\b|\buntouched for\b"),
    ("count_month_figures", r"\b(?:month(?:'s)? figures|figures for (?:last|this) month|monthly look ?back)\b"),
    ("get_person_page", r"\b(?:person|people) page\b|\bpage for (?:the person|my (?:friend|colleague|manager|mum|mom|dad|sister|brother))\b"),
    ("find_contradictions", r"\bcontradict|\bdisagree\b|\binconsisten"),
    ("check_learned", r"\b(?:check|audit|clean up|re-?read)\b.*\bwhat (?:you|it|atlas) (?:have |has |had )?learned\b|\bcheck what it learned\b"),
    ("audit_link_reasons", r"\b(?:audit|check|fix)\b.*\blink reasons?\b"),
    ("path_between", r"\bhow (?:is|are) .+ (?:related|connected) to\b|\bpath between\b"),
    ("related_notes", r"\bwhat(?:'s| is) (?:connected|linked) to\b|\b(?:connected|linked) to the .+ note\b"),
    ("find_similar_notes", r"\bsimilar to\b|\blike the .+ note\b"),
    ("notebook_structure", r"\b(?:shape|structure|clusters?) of (?:my|the) notebook\b|^how (?:are|r) (?:all )?my notes (?:connected|linked)\b"
     #: The shape asked in its other words: the notes on their own, the clusters (parity, decision 75).
     r"|\bconnected to nothing\b|\b(?:not|isn't|aren't) (?:linked|connected) to anything\b|\b(?:orphan(?:ed)?|unlinked|disconnected|isolated) notes\b|^what are (?:the|my) (?:note )?clusters\b|\bwhich notes (?:have|has) no links\b"),
    ("notebook_overview", r"\boverview of (?:my|the) notebook\b|\bnotebook overview\b|^how (?:big|large) is (?:my|the) notebook\b"),
    #: "count notes about the dentist" counts a subject's notes, which the composer answers (R3-6, D4).
    ("count_notes", r"\bcount (?:my |the )?notes\b(?! (?:about|on|mentioning|mention|containing|that|with)\b)|\bnotes per (?:category|tag)\b"),
    ("list_tags", r"\b(?:list|show|what are) (?:me )?(?:all )?my tags\b|" + _listing("tags?")),
    ("list_categories", r"\b(?:list|show|what are) (?:me )?(?:all )?my categories\b|" + _listing("categories|categorys|category")),
    #: "what tasks do I have", "whats due this week", "what is overdue": the
    #: reminders are the app's task list (decision 75: with a model up too).
    #: A checklist on one note (the open-items ask, `composer_body._STILL_OPEN`) is the composer's.
    #: "what can the reminders tab do": about the part, Help's (L-chat-256), not a list of them.
    #: The checklist lines of the notes (L-general-1007), not the reminders the line below calls tasks.
    ("list_tasks", r"\bchecklist (?:tasks|items|boxes)\b|\btasks\b.*\b(?:in|across) my notes\b"),
    ("edit_tasks", r"\b(?:tick|check) off the .+ task\b|\bpark the .+ task\b|\badd (?:a )?task\b.+ to the .+ note\b|\b(?:rename|delete|remove) the .+ task\b|\b(?:set|change) the priority of the .+ task\b"),
    ("add_event", r"^(?:add|log|record) (?:an? )?(?:calendar )?(?:event|meeting)\b"),
    ("list_events", r"^(?:what|which|list|show)\b.*\b(?:calendar )?events\b"),
    #: The Atlas names, not the notes that mention them (L-chat-1652); "who is Sam" is the entity card's, not a list.
    ("list_entities", r"^(?:(?:list|show)(?: me)?|who are|which|what) (?:(?:all|every|the) )?(?:my )?(?:people|persons|friends|colleagues|contacts)(?: (?:do i know|in my notes|i know|are there))?[?.]?$|^(?:list|show)(?: me)? (?:all |the )?(?:my )?(?:places|projects|organi[sz]ations)(?: in my notes)?[?.]?$|^(?:list|show)(?: me)? (?:the )?(?:people|places|projects) (?:in|from) my notes[?.]?$|^which people do i know[?.]?$|^(?:which|what) (?:people|persons|names) (?:are|come up|appear)(?: mentioned| named)? in my notes[?.]?$|^(?:(?:list|show)(?: me)? |which |what )?(?:everyone|everybody|(?:all |every |the )?(?:people|persons?)) (?:(?:that |who |whom )?(?:i|my notes) (?:mention|name|write about|wrote about|have written about|met|have met|know)|(?:mentioned|named) in my notes)[?.]?$|^who (?:do|does|did) (?:i|my notes) (?:mention|name|write about)(?: in my notes)?[?.]?$"),
    ("list_reminders", r"(?!.*\breminders? (?:tab|page|screen|section|feature)\b)\b(?:what|which|list|show)\b.*\b(?:reminders|alarms)\b|^any reminders\b"
     #: "update on my reminders" asks where they stand, not for notes about the word (L-chat-1576).
     r"|^(?:any |an? )?(?:updates?|news|status|rundown|roundup)(?: on| about| with| for| of)? (?:my |the |all my )?(?:reminders|alarms)\b"
     #: "what's my next reminder" reads the reminders, not notes that say "reminder" (L-chat-480).
     r"|^(?:what|when|which)(?:'s|s| is)? (?:my |the )?(?:next|upcoming|first|soonest|latest|last) (?:reminder|alarm)\b"
     r"|^(?:what|which) (?:reminder|alarm) (?:is|comes(?: up)?) (?:the )?(?:next|first|soonest|last)\b"
     r"|^(?:what|which|list|show)(?: me)?(?: are)?(?: all)? (?:my |the )?(?:open |outstanding )?(?:tasks|to-?dos)\b(?! (?:on|for|in|from|about) )"
     rf"|^(?:what(?:'s|s| is| are)?|which \w+|is (?:there )?anything|anything) (?:(?:is |are )?(?:still )?)?(?:over)?due{_WHEN}"
     rf"|^what (?:do|have) i (?:got |have )?(?:over)?due{_WHEN}"
     #: The bare noun ("reminders", "my reminders", "tasks?"), as tags and
     #: categories already are (INBOX 1357, class B).
     r"|" + _listing("reminders?|tasks|to-?dos|to do list|todo list")),
    ("complete_reminder", r"\bmark\b.*\breminder\b.*\bdone\b|\btick off\b.*\breminder\b"),
    ("list_goals", r"\bhow (?:far|am i)\b.*\bmy (?:goals?|lists?)\b|\bprogress (?:on|of|with) my (?:goals?|lists?)\b|\bgoals (?:and|&) lists\b"),
    ("edit_contacts", r"\b(?:add|new|create) (?:a )?(?:new )?contact\b|\blog (?:a )?(?:call|meeting|message) with\b|\bnickname\b.+\b(?:to|for|is)\b"),
    ("edit_goals", r"\b(?:make|create|start) (?:me )?an? (?:new )?(?:goal|list) (?:called|named)\b|\bto the .+ goal\b|\b(?:finish|delete|reopen) the .+ (?:goal|list)\b"),
    #: Boards, the look-back and study tools (L-chat-381, 395): the acts above run the writes; these name the reads.
    ("duplicate_board", r"^(?:duplicate|clone|copy|make a copy of) (?:the |my )?[\w' -]+ (?:board|map|mind ?map)\s*[.!?]?$"),
    ("export_notes", r"\bexport\b.*\bnotes\b.*\b(?:tagged|in the|about|as a zip|zip)\b|\b(?:zip|bundle) (?:up )?(?:all )?(?:my |the )?notes\b"),
    ("render_mermaid", r"\b(?:check|validate|verify|lint)\b.*\bmermaid\b|\bmermaid\b.*\b(?:valid|parse|syntax)\b"),
    ("list_boards", r"\b(?:list|show) (?:me )?(?:all )?my (?:boards|maps|mind ?maps)\b|\bwhat (?:boards|maps) (?:do i have|did i (?:make|create))\b"),
    ("object_history", r"\bhistory of the .+ (?:note|board|map|document)\b|\bwhen was the .+ (?:note|board|map|document) (?:made|created|last (?:edited|changed))\b|\bhow many times (?:did|have) i (?:edit|edited|change|changed)\b"),
    ("list_everything", r"\bwhat (?:did|have) i (?:make|made|create|created|edit|edited)\b(?! about\b)|\beverything i (?:made|created|wrote|edited)\b"),
    #: The records engine (L-chat-634): a newest-first or change-history ask over the notebook's own rows.
    ("read_records", r"\bthe (?:last|latest|newest) \d+ notes? i (?:wrote|made|created|edited)\b|\bevery time i changed my mind\b"),
    ("start_quiz", r"\bquiz me\b|\bgive me a quiz\b|\btest me on\b"),
    ("start_flashcards", r"\b(?:make|give me|start) (?:me )?(?:some )?flash ?cards\b|\bflash ?cards (?:from|on|for|of)\b"),
    ("list_documents", r"^(?:list|show)(?: me)? (?:all )?my documents[?.]?$|" + _listing("documents|docs")),
    ("list_skills", r"\b(?:list|show) (?:me )?(?:all )?my skills\b|\bwhat skills\b|" + _listing("skills")),
    ("run_skill", r"\brun the .+ skill\b"),
    ("save_skill", r"\bsave (?:this|that|it) as a skill\b"),
    ("delete_skill", r"\bdelete the .+ skill\b"),
    ("list_library", r"\b(?:shape|symbol) library\b|\bwhat shapes\b"),
    ("place_library_item", r"\bfrom the library\b"),
    ("search_whiteboard", r"\bsearch (?:my |the )?(?:white)?boards\b"),
    ("add_whiteboard_card", r"\bput the .+ note on the .*(?:white)?board\b"),
    ("add_whiteboard_link", r"\bconnect the (?:two )?cards\b"),
    ("read_whiteboard", r"\bwhat(?:'s| is) on the .*whiteboard\b|\bread the .*whiteboard\b"),
    ("generate_diagram", r"\bdraw a (?:diagram|tree|flowchart) of\b"),
    ("add_board_shape", r"\bdraw an? (?:rectangle|ellipse|diamond|circle|frame|box)\b"),
    ("restore_board_item", r"\bput the \w+ back on the board\b"),
    ("restore_link_reasons", r"\bput the (?:old )?link reasons? back\b|\bundo the link reason audit\b"),
    ("delete_board_item", r"\btake the \w+ off the board\b"),
    ("move_board_item", r"\bmove the (?:sticky|card|shape|frame|text box)\b.*\bboard\b"),
    ("edit_board_item", r"\bchange the (?:words|text|colour|color|fill) on the (?:sticky|card|shape|frame)\b"),
    ("link_map_nodes", r"\bcross-?link\b"),
    ("add_map_node", r"\badd a node\b"),
    ("map_from_note", r"\b(?:turn|make) (?:the |this |my )?.*note into a (?:mind ?)?map\b|\bmind ?map (?:from|of) (?:the|this|my) .*note\b"),
    ("create_mindmap", r"\b(?:start|make|create) a (?:new )?mind ?map\b"),
    ("read_mindmap", r"\bread the .*mind ?map\b|\bwhat(?:'s| is) on the .*mind ?map\b"),
    ("rename_tag", r"\brename the tag\b"),
    ("delete_tag", r"\b(?:delete|remove) the tag \S+(?: from)? (?:every|all)\b|\bdelete the tag\b"),
    ("create_category", r"\b(?:make|create|add) a (?:new )?category\b"),
    ("rename_category", r"\brename the category\b"),
    #: Notes sent to a space (`tools/moving.py`); to a category is the move act.
    ("move_notes", r"\b(?:move|send|put)\b.*\bnotes?\b.*\b(?:to|into) (?:the |my )?(?:space\b|\w+ space\b)"),
    ("merge_categories", r"\bmerge\b.*\bcategor"),
    ("delete_category", r"\b(?:delete|remove) the category\b"),
    ("restore_note", r"\brestore\b|\bfrom the (?:recycle )?bin\b|\bundelete\b"),
    ("delete_document", r"\bdelete the document\b"),
    ("get_document", r"\b(?:read|open|show) the document\b"),
    ("create_document", r"\bwrite (?:a|me a) (?:document|report|essay|write-up)\b"),
    ("search_files", r"\bin my files\b|\b(?:my|the) (?:photos|scans|attachments|pdfs)\b"),
    ("read_file", r"\bread the .+ file\b|\btext in the .+ file\b"),
    ("list_notes", r"^(?:list|show)(?: me)? (?:all )?my notes(?: (?:as|in) (?:a )?table(?: form)?)?[?.]?$"),
    ("search_help", r"^how (?:do|can) i\b|^where (?:is|do i find)\b"),
)


def cued_tool(text: str) -> str | None:
    """The tool the words alone name (`TOOL_CUES`), or None."""
    low = " ".join(str(text or "").lower().split())
    return next((tool for tool, pattern in TOOL_CUES if re.search(pattern, low)), None)

#: The read tools Chat runs itself with no model and no arguments, the
#: answer drawn in its form by the realiser (`realise.tool_answer`).
NO_MODEL_READS = frozenset({
    "list_tags", "list_categories", "count_notes", "notebook_overview", "list_reminders",
    "list_documents", "list_skills", "list_notes", "notebook_structure", "list_entities",
})

#: The Guide topics that already explain an act (decision 59, step 4): a
#: how-to that reads as one of these acts keeps its topic first, the act's
#: own line next; one whose words reached another topic gets the act first.
ACT_HELP_TOPICS: dict[str, tuple[str, ...]] = {
    "topic_rename": ("graph-display",), "topic_merge": ("graph-display",), "board_rename": ("whiteboard-controls",), "board_copy": ("whiteboard-controls",), "note_export": ("import-export",), "notes_export": ("import-export",), "set_setting": ("settings-overview", "personas", "companion"), "study_open": ("studyhelp",), "seed_examples": ("first-steps",), "update_rates": ("currency-rates",),
    "chat_sort": ("chat-list",), "chat_group": ("chat-list",), "chat_rename": ("chat-list",), "chat_pin": ("chat-list",), "chat_folder": ("chat-list",),
    "contact_add": ("contacts",), "contact_log": ("contacts",),
    "reminder": ("reminders", "reminders-controls"), "event": ("reminders", "timeline"), "complete": ("tasks",), "uncomplete": ("tasks",), "cancel": ("tasks",), "snooze": ("tasks", "reminders"), "reschedule": ("reminders", "tasks"), "archive": ("archive",), "unarchive": ("archive",), "tag_many": ("tags-categories",), "make_board": ("whiteboard",), "meeting": ("meetings", "voice"), "link": ("links",),
    "unlink": ("links",), "tag": ("tags-categories", "tag-manager", "suggested-tags"),
    "untag": ("tags-categories", "tag-manager"), "move": ("tags-categories",), "delete": ("undo-bin",), "restore": ("undo-bin",),
    "rename_tag": ("tags-categories", "tag-manager"), "rename_category": ("tags-categories",), "create_category": ("tags-categories",), "delete_category": ("tags-categories",), "merge_categories": ("tags-categories",), "delete_tag": ("tags-categories", "tag-manager"), "edit_text": ("undo-bin",), "fact_edit": ("undo-bin",), "to_reminders": ("reminders",),
    "make_template": ("templates",), "template_section": ("templates",), "delete_template": ("templates",), "show_template": ("templates",),
    "make_goal": ("goals-lists",), "goal_step": ("goals-lists",), "goal_tick": ("goals-lists",), "goal_finish": ("goals-lists",), "goal_delete": ("goals-lists",), "goal_link": ("goals-lists",), "goal_set": ("goals-lists",), "goal_rename": ("goals-lists",), "reminder_priority": ("reminders-controls", "tasks"), "reminder_rename": ("reminders", "tasks"), "doc_rename": ("documents",),
    "delete_document": ("documents",), "doc_append": ("documents",), "doc_replace": ("documents",), "delete_skill": ("skills",), "board_card": ("whiteboard",), "make_map": ("mind-maps",), "board_shape": ("whiteboard",), "board_library": ("whiteboard",), "board_link": ("whiteboard",), "board_move": ("whiteboard",), "board_words": ("whiteboard",), "board_remove": ("whiteboard",), "board_restore": ("whiteboard",), "map_node": ("mind-maps",), "map_link": ("mind-maps",), "make_diagram": ("whiteboard",), "make_document": ("documents",), "make_skill": ("skills",), "check_learned": ("memory",), "set_theme": ("appearance",), "remember": ("memory",), "counter": ("capture",),
    #: Not pin: Favourites says what a pinned note is, not how to pin one, so
    #: the act's line leads "how do I pin a note" and Favourites follows.
    "find": ("ask-chat",), "similar": ("ask-chat",), "summarise": ("ask-chat",),
    "new_note": ("capture",),
}


def act_topic(intent: str) -> dict:
    """One act as a Guide topic, generated from its row: how it is said in
    Chat, what it does, and that Undo takes it back."""
    act = ACTS[intent]
    said = f"Say it in Chat: “{act.example}”. {act.help}"
    return {
        "id": f"act-{intent}",
        "title": act.label[:1].upper() + act.label[1:],
        "keywords": (),
        "badge": {"label": "Chat", "tab": "chat"},
        "body": said,
        "page": said,
    }


#: Said when a reminder is asked for with no words and no time; the reply that follows is read as both.
ASK_WHAT_AND_WHEN = "What should I remind you about, and when? To set a reminder, say “remind me to call Sam on Friday at 9”."


def names_a_nickname(text: str) -> bool:
    """"call Genevieve Gen" gives a nickname (`nickname_words`), though it opens on a phone assistant's verb."""
    from tessellate.ai import nickname_words  # it reads the notebook's tables: not part of the composer's cold import

    return nickname_words.read(text) is not None
