"""The "ask it anything" eval (owner, 2026-12-07): owner-style questions over a
notebook with every kind of object, run through each surface with no model.

Not a test module: `tests/test_anything_eval_1207.py` holds the gates, and
`PYTHONPATH=src python -m tests._anything_eval` prints the capability matrix
the audit quotes (one row per family, one column per surface).

The owner's words: "the chat and agent needs to be able to answer these and
many more questions. It needs to know everything about your notebook ... the
user should be able to control, search, manage, interact with and use their
notebook entirely through the ask subtab, chat agent, and popup agent."

Surfaces, as the front ends call them (no model anywhere):

- **ask**: `/chat/stream`, `notes_only`, no tools (`ask-compose.js` 1099).
- **chat**: `/chat/stream`, no tools (the Chat tab's composer).
- **popup**: `/chat/stream`, `use_tools` on (`palette.js` 1166, Ctrl+Shift+A).
- **guide**: `/help/ask` (`help-chat-stream.js`).
- **agent**: the chat agent with a model. Real inference is unverified
  (CLAUDE.md section 4), so this column is *reach*: a tool on the agent's list
  (`ai/tools`) can do the job with the parameters it needs. `propose_act`
  hands any sentence to the composer's acts, so an act the chat composer
  gets right counts as reachable.

Each answer is classed as one of: `ok` (every expected word is there),
`wrong` (the right kind of answer with the wrong content), `refused` (said it
cannot), `misrouted` (answered some other question).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime

#: Friday 20 November 2026, 10:00: two and a half weeks after 3 November.
NOW = datetime(2026, 11, 20, 10, 0)

SURFACES = ("ask", "chat", "agent", "popup", "guide")


@dataclass(frozen=True)
class Q:
    """One owner-style question and what a right answer must hold."""

    id: str
    family: str
    text: str
    #: Every one of these (case-insensitive) is in a right answer. A tuple
    #: inside the tuple is "any one of these".
    want: tuple = ()
    #: None of these is in a right answer (an item outside the asked range).
    avoid: tuple = ()
    #: The answer is of the right kind (e.g. it lists boards) even if the
    #: content is wrong: separates `wrong` from `misrouted`.
    shape: str = ""
    #: An act or confirm card must arrive, and its JSON holds this word.
    act: str = ""
    #: The agent's reach: tool names (and `tool.param`) that do the job;
    #: empty means no tool does.
    agent: tuple = ()
    #: The agent can do it by handing the sentence to `propose_act`.
    via_act: bool = False
    #: Asked with exactly one saved flashcard deck in the Library, and none left after (L-chat-421).
    saved_deck: bool = False


# The notebook ------------------------------------------------------------

#: (key, made, category, tags, content, edits as (when, new content))
NOTES = [
    ("harbor", "2026-10-02T10:00", "Work", ["harbor", "plan"],
     "# Harbor launch plan\n\nShip the Harbor app on 14 December. Mia owns the Android build.",
     [("2026-11-05T09:00", "# Harbor launch plan\n\nShip the Harbor app on 14 December. Mia owns the Android build. Priya owns pricing."),
      ("2026-11-12T16:00", "# Harbor launch plan\n\nShip the Harbor app on 14 December. Mia owns the Android build. Priya owns pricing. Beta closes 1 December.")]),
    ("pricing", "2026-11-04T11:00", "Work", ["harbor"], "# Harbor pricing\n\nTwo tiers: Free and Plus at $6 a month.", []),
    ("stats", "2026-11-03T10:00", "Study", ["stats", "exam"],
     "# Stats exam\n\nThe statistics exam is on 24 November at 9am in room B204. Bring a calculator.", []),
    ("lecture", "2026-10-20T10:00", "Study", ["stats"],
     "# Statistics lecture 1\n\nThe mean is the average of the values. The median is the middle value. "
     "The standard deviation measures how far values sit from the mean.", []),
    ("todo", "2026-11-07T10:00", "Life", ["todo"], "# Todo\n\n- [ ] renew passport by 30 November\n- [x] book flights", []),
    ("kyoto", "2026-11-10T10:00", "Travel", ["japan"], "# Kyoto ideas\n\nFushimi Inari at sunrise. Tea ceremony in Gion.", []),
    ("japan", "2026-09-15T10:00", "Travel", ["japan", "trip"], "# Japan trip\n\nFlights booked for 12 March. Budget is $4,500.", []),
    ("budget", "2026-11-16T09:00", "Money", ["budget"], "# Budget November\n\nRent 650. Groceries 140. Gym 45. Phone 30.", []),
    ("banana", "2026-10-18T10:00", "Food", ["recipe"], "# Banana bread\n\n250 g flour, 3 bananas. Bake at 175 degrees for 50 minutes.", []),
    ("run", "2026-11-18T07:00", "Health", ["run"], "# Running log\n\n18 November: 5 km in 27:40 along the river.", []),
    ("garden", "2026-08-01T10:00", "Life", ["garden"], "# Garden\n\nPlanted tomatoes and basil. Water every second day.", []),
    ("sleep", "2026-08-20T10:00", "Health", ["habits"],
     "# Sleep habits\n\nNo screens after ten. Keep the bedroom cool and dark. Lights out by eleven.", []),
]

#: (key, made, name, type, node edits as days the person added a card)
BOARDS = [
    ("roadmap", "2026-11-06T10:00", "Harbor roadmap", "board", ["2026-11-06T10:05", "2026-11-09T14:00", "2026-11-13T11:00"]),
    ("kitchen", "2026-10-12T10:00", "Kitchen plan", "board", []),
    ("itinerary", "2026-11-11T10:00", "Japan itinerary", "map", []),
    ("thesis", "2026-09-30T10:00", "Thesis ideas", "map", []),
]

#: (key, made, title, file type, content, edits)
DOCUMENTS = [
    ("signup", "2026-11-08T10:00", "Signup flow", "mmd", "flowchart TD\n  A[Visit] --> B[Sign up] --> C[Confirm email]",
     [("2026-11-13T15:00", "flowchart TD\n  A[Visit] --> B[Sign up] --> C[Confirm email] --> D[Welcome]")]),
    ("deploy", "2026-10-01T10:00", "Deploy pipeline", "mmd", "flowchart LR\n  build --> test --> ship", []),
    ("press", "2026-11-14T10:00", "Harbor press release", "md", "# Harbor press release\n\nHarbor launches on 14 December for Android and iOS.", []),
    ("reading", "2026-10-05T10:00", "Reading notes", "md", "# Reading notes\n\nPiranesi by Susanna Clarke. Four stars.", []),
]

#: (key, made, original name, caption, ocr text)
IMAGES = [
    ("receipt", "2026-11-15T12:00", "receipt.jpg", "a till receipt from the hardware store", "BUNNINGS total 84.50"),
    ("sunset", "2026-09-20T18:00", "sunset-kyoto.png", "a sunset over a temple in Kyoto", ""),
]

#: (key, made, note key, file name, mime)
FILES = [
    ("contract", "2026-11-09T10:00", "harbor", "harbor-contract.pdf", "application/pdf"),
    ("tax", "2026-10-20T10:00", "garden", "tax-return-2025.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
]

#: (key, made, title, seconds): a voice memo the Recorder kept (L-chat-402)
RECORDINGS = [("podcast", "2026-10-28T10:00", "Podcast idea voice memo", 95)]

#: (text, due)
REMINDERS = [("Renew passport", "2026-11-18T09:00"), ("Call the dentist", "2026-11-25T09:00")]


def _at(when: str) -> datetime:
    return datetime.fromisoformat(when)


def build(client, session, moment: dict) -> dict:
    """Fill an empty notebook through the app's own managers and routes, with
    the clock (`moment["now"]`) set to each thing's day, so every created and
    edited stamp, revision and audit row is the one the app would have written."""
    from tessellate.core.database import Attachment, MediaUpload, Recording, Reminder
    from tessellate.entry import manager

    ids: dict[str, int] = {}
    later: list[tuple[str, object]] = []
    for key, made, category, tags, content, edits in NOTES:
        moment["now"] = _at(made)
        entry = manager.create_entry(session, content, category_name=category, tags=tags)
        ids[key] = entry.id
        for when, text in edits:
            later.append((when, ("note", entry.id, text)))
    for key, made, name, kind, cards in BOARDS:
        moment["now"] = _at(made)
        made_board = client.post("/whiteboard/boards", json={"name": name, "type": kind})
        assert made_board.status_code == 201, made_board.text
        ids[key] = made_board.json()["id"]
        for n, when in enumerate(cards):
            later.append((when, ("card", ids[key], n)))
    for key, made, title, file_type, content, edits in DOCUMENTS:
        moment["now"] = _at(made)
        made_doc = client.post("/documents", json={"title": title, "content": content, "file_type": file_type})
        assert made_doc.status_code == 201, made_doc.text
        ids[key] = made_doc.json()["id"]
        for when, text in edits:
            later.append((when, ("doc", ids[key], text)))
    for key, made, name, caption, ocr in IMAGES:
        moment["now"] = _at(made)
        upload = MediaUpload(filename=f"{key}-01{name[name.rindex('.'):]}", original_name=name, caption=caption,
                             ocr_text=ocr or None, created_at=_at(made))
        session.add(upload)
        session.flush()
        ids[key] = upload.id
    for key, made, note, name, mime in FILES:
        moment["now"] = _at(made)
        attached = Attachment(entry_id=ids[note], filename=name, stored_name=f"{key}-stored", mime=mime, size=2048, created_at=_at(made))
        session.add(attached)
        session.flush()
        ids[key] = attached.id
    for key, made, title, seconds in RECORDINGS:
        moment["now"] = _at(made)
        kept = Recording(title=title, mime="audio/webm", filename=f"{key}.webm", size_bytes=4096, duration_ms=seconds * 1000,
                         state="done", created_at=_at(made), updated_at=_at(made))
        session.add(kept)
        session.flush()
        ids[key] = kept.id
    for text, due in REMINDERS:
        session.add(Reminder(text=text, due_at=_at(due)))
    session.commit()
    for when, (kind, target, payload) in sorted(later, key=lambda item: item[0]):
        moment["now"] = _at(when)
        if kind == "note":
            manager.update_entry(session, manager.get_entry(session, target), content=str(payload))
            session.commit()
        elif kind == "doc":
            client.put(f"/documents/{target}", json={"content": payload})
        else:
            card = manager.create_entry(session, f"Roadmap card {int(payload) + 1}", category_name="Work", tags=[])
            placed = client.post("/whiteboard/nodes", json={"entry_id": card.id, "board_id": target, "x": 100.0 * (int(payload) + 1), "y": 80.0})
            assert placed.status_code == 200, placed.text
    moment["now"] = NOW
    return ids


# The questions -----------------------------------------------------------

IN_RANGE = ("Harbor pricing", "Stats exam", "Kyoto ideas", "Budget November", "Harbor roadmap",
            "Japan itinerary", "Signup flow", "Harbor press release", ("receipt",), ("harbor-contract",), "Harbor launch plan")
OLD = ("Garden", "Thesis ideas", "Deploy pipeline", "Reading notes", "sunset")
CONFIRM_OR_ACT = r"confirm|act"

QUESTIONS: list[Q] = [
    # date range, every kind ------------------------------------------------
    Q("dr01", "date range", "give me all the notes and other things I made or edited within the two weeks between 3 Nov and 17 Nov",
      IN_RANGE, OLD, r"(?i)3 nov|between|from", agent=("list_everything.until",)),
    Q("dr02", "date range", "what did I make between 3 November and 17 November", IN_RANGE[:-1], OLD, r"(?i)between|from|3 nov", agent=("list_everything.until",)),
    Q("dr03", "date range", "what notes did I write between 3 Nov and 10 Nov",
      ("Harbor pricing", "Stats exam", "Todo", "Kyoto ideas"), ("Budget November", "Running log", "Garden"), r"(?i)note", agent=("list_notes.until",)),
    Q("dr04", "date range", "show me everything I edited in the last two weeks",
      ("Harbor launch plan", "Signup flow", "Harbor roadmap"), ("Garden",), r"(?i)week|edited|changed", agent=("list_everything.since",)),
    Q("dr05", "date range", "what boards did I make in November", ("Harbor roadmap",), ("Kitchen plan",), r"(?i)board", agent=("list_boards.since",)),
    Q("dr06", "date range", "which documents did I edit between 1 Nov and 15 Nov", ("Signup flow",), ("Reading notes",), r"(?i)document|diagram", agent=("list_documents.since",)),
    Q("dr07", "date range", "what images did I add this month", ("receipt",), ("sunset",), r"(?i)image|picture|photo", agent=("search_files.since",)),
    Q("dr08", "date range", "what files did I upload between 1 November and 20 November", ("harbor-contract",), ("tax-return",), r"(?i)file", agent=("search_files.since",)),
    Q("dr09", "date range", "list everything I made in the week of 9 November",
      ("Kyoto ideas", "Japan itinerary", "Harbor press release"), ("Garden", "Budget November"), r"(?i)week|9 nov", agent=("list_everything.until",)),
    Q("dr10", "date range", "what did I do on 11 November", ("Japan itinerary",), ("Garden",), r"(?i)11 nov", agent=("list_everything.until",)),
    Q("dr11", "date range", "what maps did I make this month", ("Japan itinerary",), ("Thesis ideas",), r"(?i)map", agent=("list_boards.since",)),
    # calculation -----------------------------------------------------------
    Q("ca01", "calculation", "calculate 15% of 240", ("36",), shape=r"\d", agent=("calculate",)),
    Q("ca02", "calculation", "what is 17 * 23", ("391",), shape=r"\d", agent=("calculate",)),
    Q("ca03", "calculation", "what does 2^10 equal", ("1024", ), shape=r"\d", agent=("calculate",)),
    Q("ca04", "calculation", "what is (12 + 8) / 4", ("5",), shape=r"\d", agent=("calculate",)),
    Q("ca05", "calculation", "what's the square root of 144", ("12",), shape=r"\d", agent=("calculate",)),
    Q("ca06", "calculation", "how much is 650 + 140 + 45 + 30", ("865",), shape=r"\d", agent=("calculate",)),
    Q("ca07", "calculation", "what is 7 divided by 8", ("0.875",), shape=r"\d", agent=("calculate",)),
    Q("ca08", "calculation", "add up my November budget", ("865",), shape=r"(?i)rent|total|\d", agent=("get_note", "calculate")),
    Q("ca09", "calculation", "what's a 20% tip on 84.50", ("16.9",), shape=r"\d", agent=("calculate",)),
    Q("ca10", "calculation", "how many days until 24 November", (("4 days", "four days"),), shape=r"(?i)day", agent=("calculate",)),
    # units and currency ----------------------------------------------------
    Q("un01", "units", "convert 5 km to miles", ("3.1",), shape=r"(?i)mile", agent=("calculate",)),
    Q("un02", "units", "what is 250 g in ounces", ("8.8",), shape=r"(?i)ounce|oz", agent=("calculate",)),
    Q("un03", "units", "convert 175 degrees celsius to fahrenheit", ("347",), shape=r"(?i)fahrenheit|°f", agent=("calculate",)),
    Q("un04", "units", "what is 6 feet in cm", (("182.88", "182.9", "183"),), shape=r"(?i)cm|centimet", agent=("calculate",)),
    Q("un05", "units", "how many litres in 2 gallons", (("7.57", "7.6"),), shape=r"(?i)lit", agent=("calculate",)),
    Q("un06", "units", "convert 3 hours 20 minutes to minutes", ("200",), shape=r"(?i)minute", agent=("calculate",)),
    Q("un07", "units", "how many ounces in a pound", ("16",), shape=r"(?i)ounce", agent=("calculate",)),
    Q("un08", "units", "what's 60 mph in km/h", (("96.6", "96.56", "97"),), shape=r"(?i)km|kilomet", agent=("calculate",)),
    Q("un09", "units", "convert 100 USD to EUR", (("EUR", "euro"),), shape=r"(?i)eur|rate|currenc", agent=("calculate",)),
    Q("un10", "units", "what does 1.5 kg convert to in pounds", (("3.3", "3.31"),), shape=r"(?i)pound|lb", agent=("calculate",)),
    # an object's edit history ----------------------------------------------
    Q("eh01", "edit history", "how many times and when did I edit the Harbor roadmap board", ("9 Nov", "13 Nov"), shape=r"(?i)edit|changed|times", agent=("object_history",)),
    Q("eh02", "edit history", "when did I last edit the Harbor launch plan", ("12 Nov",), shape=r"(?i)edit|changed", agent=("object_history",)),
    Q("eh03", "edit history", "how many times have I edited the Harbor launch plan", (("twice", "2 times", "two times"),), shape=r"(?i)edit|times", agent=("object_history",)),
    Q("eh04", "edit history", "show the edit history of the Harbor launch plan note", ("5 Nov", "12 Nov"), shape=r"(?i)edit|version|history", agent=("object_history",)),
    Q("eh05", "edit history", "when did I create the Japan itinerary map", ("11 Nov",), shape=r"(?i)made|created|11", agent=("object_history",)),
    Q("eh06", "edit history", "when was the Signup flow diagram last changed", ("13 Nov",), shape=r"(?i)edit|changed", agent=("object_history",)),
    Q("eh07", "edit history", "how often do I edit my budget note", (("never", "not edited", "no edits", "0 times"),), shape=r"(?i)edit", agent=("object_history",)),
    Q("eh08", "edit history", "what changed in the Harbor launch plan since 1 November", ("Priya", "Beta closes"), shape=r"(?i)added|changed", agent=("object_history",)),
    # inventory and counts --------------------------------------------------
    Q("in01", "inventory", "what boards do I have and how many", ("Harbor roadmap", "Kitchen plan"), shape=r"(?i)board", agent=(("search_whiteboard", {"query": "board"}),)),
    Q("in02", "inventory", "how many maps do I have", (("2 maps", "two maps", "two mind maps", "2 mind maps"),), shape=r"(?i)map", agent=("list_boards",)),
    Q("in03", "inventory", "what diagrams do I have", ("Signup flow", "Deploy pipeline"), shape=r"(?i)diagram", agent=(("list_documents", {"query": "flowchart"}),)),
    Q("in04", "inventory", "how many documents do I have", (("4 documents", "four documents", "2 documents", "two documents"),), shape=r"(?i)document", agent=("list_documents",)),
    Q("in05", "inventory", "what files have I uploaded", ("harbor-contract", "tax-return"), shape=r"(?i)file", agent=(("search_files", {}),)),
    Q("in06", "inventory", "how many images do I have", (("2 images", "two images", "2 pictures", "two pictures", "two photos"),), shape=r"(?i)image|picture|photo", agent=("search_files.kind",)),
    Q("in07", "inventory", "what tags do I use", ("harbor", "japan", "stats"), shape=r"(?i)tag", agent=(("list_tags", {}),)),
    Q("in08", "inventory", "how many categories do I have", (("7 categories", "seven categories"),), shape=r"(?i)categor", agent=(("list_categories", {}),)),
    Q("in09", "inventory", "how many reminders do I have", (("2 reminders", "two reminders", "2 open reminders", "two open reminders"),), shape=r"(?i)reminder", agent=(("list_reminders", {}),)),
    Q("in10", "inventory", "how many notes do I have", ("notes",), shape=r"\d|(?i)notes", agent=("count_notes",)),
    Q("in12", "inventory", "how many boards did I make this month", (("1 board", "one board"),), shape=r"(?i)board", agent=("list_boards.since",)),
    Q("in13", "inventory", "what's in my notebook", ("boards", "documents", "notes"), shape=r"(?i)notes", agent=("notebook_overview",)),
    Q("in11", "inventory", "list all my maps", ("Japan itinerary", "Thesis ideas"), shape=r"(?i)map", agent=("list_boards",)),
    # search for non-note objects --------------------------------------------
    Q("se01", "search objects", "find the Signup flow diagram", ("Signup flow",), shape=r"(?i)diagram|signup", agent=(("list_documents", {"query": "Signup flow"}),)),
    Q("se02", "search objects", "find my board about Harbor", ("Harbor roadmap",), shape=r"(?i)board", agent=(("search_whiteboard", {"query": "Harbor"}),)),
    Q("se03", "search objects", "search for the Japan itinerary map", ("Japan itinerary",), shape=r"(?i)map", agent=(("search_whiteboard", {"query": "Japan itinerary"}),)),
    Q("se04", "search objects", "find the picture of a sunset", ("sunset",), shape=r"(?i)image|picture|photo", agent=(("search_files", {"query": "sunset"}),)),
    Q("se05", "search objects", "find the receipt from the hardware store", ("receipt",), shape=r"(?i)image|receipt", agent=(("search_files", {"query": "hardware store receipt"}),)),
    Q("se06", "search objects", "find the pdf contract", ("harbor-contract",), shape=r"(?i)file|pdf", agent=(("search_files", {"query": "contract"}),)),
    Q("se07", "search objects", "which document mentions Android and iOS", ("Harbor press release",), shape=r"(?i)document", agent=(("list_documents", {"query": "Android"}),)),
    Q("se08", "search objects", "find the diagram with confirm email in it", ("Signup flow",), shape=r"(?i)diagram", agent=(("list_documents", {"query": "confirm email"}),)),
    Q("se09", "search objects", "show me the map about my thesis", ("Thesis ideas",), shape=r"(?i)map", agent=(("search_whiteboard", {"query": "thesis"}),)),
    Q("se10", "search objects", "find files about tax", ("tax-return",), shape=r"(?i)file", agent=(("search_files", {"query": "tax"}),)),
    Q("se11", "search objects", "search my boards for roadmap card", ("Harbor roadmap",), shape=r"(?i)board", agent=(("search_whiteboard", {"query": "roadmap card"}),)),
    # actions ----------------------------------------------------------------
    Q("ac01", "actions", "make a note: buy oat milk", ("oat milk",), act="oat milk", agent=("create_note",)),
    Q("ac02", "actions", "rename the Kitchen plan board to Kitchen renovation", ("Kitchen renovation",), act="Kitchen renovation", agent=("rename_board",), via_act=True),
    Q("ac03", "actions", "move the Banana bread note to Recipes", ("Recipes",), act="Recipes", agent=("move_notes",)),
    Q("ac04", "actions", "tag the Kyoto ideas note with travel-ideas", ("travel-ideas",), act="travel-ideas", agent=("tag_note",)),
    Q("ac05", "actions", "delete the Garden note", ("Garden",), act="Garden", agent=("delete_note",)),
    Q("ac06", "actions", "pin the Stats exam note", ("Stats exam",), act="Stats exam", agent=("pin_note",)),
    Q("ac07", "actions", "create a new board called Wedding plan", ("Wedding plan",), act="Wedding plan", agent=("create_mindmap",)),
    Q("ac08", "actions", "make a mind map called Garden layout", ("Garden layout",), act="Garden layout", agent=("create_mindmap",)),
    Q("ac09", "actions", "open the Harbor roadmap board", ("Harbor roadmap",), act=r"Harbor roadmap", agent=("open_board",), via_act=True),
    Q("ac10", "actions", "export the Harbor launch plan as markdown", (("export", "download"),), act="export", agent=("export_note",), via_act=True),
    Q("ac11", "actions", "archive the Garden note", ("Garden",), act="Garden", agent=("archive_note",)),
    Q("ac12", "actions", "delete the Deploy pipeline diagram", ("Deploy pipeline",), act="Deploy pipeline", agent=("delete_document",)),
    Q("ac13", "actions", "duplicate the Harbor roadmap board", ("Harbor roadmap",), act="Harbor roadmap", agent=("duplicate_board",), via_act=True),
    Q("ac14", "actions", "link the Stats exam note to Statistics lecture 1", ("Statistics lecture 1",), act="Statistics", agent=("link_notes",)),
    # reminders and schedule -------------------------------------------------
    Q("re01", "remind", "remind me to call Anna tomorrow at 9am", ("call Anna",), act="Anna", agent=("set_reminder",)),
    Q("re02", "remind", "remind me about the stats exam on 23 November", ("stats exam",), act="23", agent=("set_reminder",)),
    Q("re03", "remind", "schedule a study session for Saturday at 2pm", ("study session",), act="study", agent=("set_reminder",)),
    Q("re04", "remind", "set a reminder to pay rent on the 1st of every month", ("pay rent",), act="rent", agent=("set_reminder",)),
    Q("re05", "remind", "remind me in 2 hours to stretch", ("stretch",), act="stretch", agent=("set_reminder",)),
    Q("re06", "remind", "mark the passport reminder done", ("passport",), act="passport", agent=("complete_reminder",)),
    Q("re07", "remind", "snooze the dentist reminder until Monday", ("dentist",), act="dentist", agent=("snooze_reminder",), via_act=True),
    Q("re08", "remind", "remind me to water the garden every Sunday", ("water the garden",), act="garden", agent=("set_reminder",)),
    # quiz and flashcards ---------------------------------------------------
    Q("st01", "study", "quiz me on the Statistics lecture 1 note", (("question 1", "**Q:**"),), shape=r"(?i)quiz|question", agent=("start_quiz",), via_act=True),
    Q("st08", "study", "review my flashcards", (("**Q:**", "flashcard 1", "card 1 of"),), shape=r"(?i)flashcard", agent=("start_flashcards",), via_act=True, saved_deck=True),
    Q("st02", "study", "make flashcards from my stats tag", (("**Q:**", "flashcard 1", "card 1 of"),), shape=r"(?i)flashcard", agent=("start_flashcards",), via_act=True),
    Q("st03", "study", "start a quiz on my stats notes", (("question 1", "**Q:**"),), shape=r"(?i)quiz|question", agent=("start_quiz",), via_act=True),
    Q("st04", "study", "flashcards for Statistics lecture 1", (("**Q:**", "flashcard 1", "card 1 of"),), shape=r"(?i)flashcard", agent=("start_flashcards",), via_act=True),
    Q("st05", "study", "test me on my japan notes", (("question 1", "**Q:**"),), shape=r"(?i)quiz|question", agent=("start_quiz",), via_act=True),
    Q("st06", "study", "give me 3 questions about the Harbor launch plan", (("question 1", "**Q:**"),), shape=r"(?i)quiz|question", agent=("start_quiz",), via_act=True),
    Q("st07", "study", "make a quiz from the Kyoto ideas note", (("question 1", "**Q:**"),), shape=r"(?i)quiz|question", agent=("start_quiz",), via_act=True),
    # settings control ------------------------------------------------------
    Q("sg01", "settings", "turn on dark mode", ("dark",), act="dark", agent=("set_setting",), via_act=True),
    Q("sg02", "settings", "switch to the light theme", ("light",), act="light", agent=("set_setting",), via_act=True),
    Q("sg03", "settings", "turn off the companion", ("companion",), act="companion", agent=("set_setting",), via_act=True),
    Q("sg04", "settings", "make the text bigger", (("text size", "font size", "bigger", "larger"),), act=r"size|text", agent=("set_setting",), via_act=True),
    Q("sg05", "settings", "change my persona to Coach", ("Coach",), act="Coach", agent=("set_setting",), via_act=True),
    Q("sg06", "settings", "turn off spell check", (("spell",),), act="spell", agent=("set_setting",), via_act=True),
    Q("sg07", "settings", "open settings", ("settings",), act=r"settings", agent=("set_setting",), via_act=True),
    Q("sg09", "settings", "use the Coach persona from now on", ("Coach",), act="Coach", agent=("set_setting",), via_act=True),
    Q("sg08", "settings", "turn off the night run", (("night",),), act="night", agent=("set_setting",), via_act=True),
    # exact and specific requests (owner, 2026-12-07): a value, a spelling slip, a polite lead, two acts in one --------
    Q("xx01", "exact acts", "rename the Harbor roadmap board to Harbor roadmap 2027", ("Harbor roadmap 2027",), act="Harbor roadmap 2027", agent=("rename_board",), via_act=True),
    Q("xx02", "exact acts", "please turn on grammar check", ("grammar",), act="grammar", agent=("set_setting",), via_act=True),
    Q("xx03", "exact acts", "turn on the desktop companion", ("desktop",), act="desktop", agent=("set_setting",), via_act=True),
    Q("xx04", "exact acts", "set the text size to large", ("large",), act="large", agent=("set_setting",), via_act=True),
    Q("xx05", "exact acts", "make the text smaller", ("smaller",), act="smaller", agent=("set_setting",), via_act=True),
    Q("xx06", "exact acts", "change my persona to Coch", ("Coach",), act="Coach", agent=("set_setting",), via_act=True),
    Q("xx07", "exact acts", "turn off the spell checker", ("spell",), act="spell", agent=("set_setting",), via_act=True),
    Q("xx08", "exact acts", "download the Stats exam note", ("Stats exam",), act="Stats exam", agent=("export_note",), via_act=True),
    Q("xx09", "exact acts", "make a copy of the Harbor roadmap board", ("Harbor roadmap",), act="Harbor roadmap", agent=("duplicate_board",), via_act=True),
    Q("xx10", "exact acts", "delete the Deploy pipeline flowchart", ("Deploy pipeline",), act="Deploy pipeline", agent=("delete_document",)),
    Q("xx11", "exact acts", "could you rename the Harbor roadmap board to Launch map", ("Launch map",), act="Launch map", agent=("rename_board",), via_act=True),
    Q("xx12", "exact acts", "switch the persona to coach", ("Coach",), act="Coach", agent=("set_setting",), via_act=True),
    Q("xx13", "exact acts", "turn the night run off", ("night",), act="night", agent=("set_setting",), via_act=True),
    #: The card is the first act only since L-chat-532 names the second in the answer ("Not done yet: pin the Stats exam note"); an act row reads the cards only.
    Q("xx14", "exact acts", "rename the Harbor roadmap board to Launch map and pin the Stats exam note", ("Launch map",), act="Launch map", agent=("rename_board", "pin_note"), via_act=True),
    # every Settings toggle, said with a typo, a polite lead, the value last or "set X to Y" (L-chat-397) ---------
    Q("sx01", "settings exact", "turn off the spell checker", ('spell',), act='spell', agent=("set_setting",), via_act=True),
    Q("sx02", "settings exact", "could you please turn of the spel checker", ('spell',), act='spell', agent=("set_setting",), via_act=True),
    Q("sx03", "settings exact", "set spell check to off", ('spell',), act='spell', agent=("set_setting",), via_act=True),
    Q("sx04", "settings exact", "set text size to large", ('large',), act='size|text', agent=("set_setting",), via_act=True),
    Q("sx05", "settings exact", "pls make the font size smaller", (('smaller', 'small'),), act='size|text', agent=("set_setting",), via_act=True),
    Q("sx06", "settings exact", "increase the text size", (('larger', 'bigger'),), act='size|text', agent=("set_setting",), via_act=True),
    Q("sx07", "settings exact", "use the pirate persona", ('Pirate',), act='Pirate', agent=("set_setting",), via_act=True),
    Q("sx08", "settings exact", "would you switch to persona Analyst", ('Analyst',), act='Analyst', agent=("set_setting",), via_act=True),
    Q("sx09", "settings exact", "set grammer check to off", ('grammar',), act='grammar', agent=("set_setting",), via_act=True),
    Q("sx10", "settings exact", "please turn off the night shift", ('night',), act='night', agent=("set_setting",), via_act=True),
    Q("sx11", "settings exact", "turn on the corner companion", ('companion',), act='companion', agent=("set_setting",), via_act=True),
    Q("sx12", "settings exact", "hide the desktop companion", ('desktop',), act='desktop', agent=("set_setting",), via_act=True),
    Q("sx13", "settings exact", "switch off spellcheck", ('spell',), act='spell', agent=("set_setting",), via_act=True),
    Q("sx14", "settings exact", "set the text size to normal", ('normal',), act='normal', agent=("set_setting",), via_act=True),
    Q("sy01", "study exact", "make 5 questions on the Harbor launch plan", (("question 1", "**Q:**"),), shape=r"(?i)quiz|question", agent=("start_quiz",), via_act=True),
    Q("sy02", "study exact", "could you please quiz me on my japan notes", (("question 1", "**Q:**"),), shape=r"(?i)quiz|question", agent=("start_quiz",), via_act=True),
    Q("sy03", "study exact", "qiuz me on the Kyoto ideas note", (("question 1", "**Q:**"),), shape=r"(?i)quiz|question", agent=("start_quiz",), via_act=True),
    Q("sy04", "study exact", "please test me on the Harbor launch plan", (("question 1", "**Q:**"),), shape=r"(?i)quiz|question", agent=("start_quiz",), via_act=True),
    Q("sy05", "study exact", "ask me 4 questions about my japan notes", (("question 1", "**Q:**"),), shape=r"(?i)quiz|question", agent=("start_quiz",), via_act=True),
    Q("sy06", "study exact", "would you mind making flashcards from the Kyoto ideas note", (("**Q:**", "flashcard 1", "card 1 of"),), shape=r"(?i)flashcard", agent=("start_flashcards",), via_act=True),
    Q("sy07", "study exact", "flashcrds for my japan notes please", (("**Q:**", "flashcard 1", "card 1 of"),), shape=r"(?i)flashcard", agent=("start_flashcards",), via_act=True),
    Q("sy08", "study exact", "i want to be quizzed on the Harbor launch plan", (("question 1", "**Q:**"),), shape=r"(?i)quiz|question", agent=("start_quiz",), via_act=True),
    # advise me ---------------------------------------------------------------
    Q("ad01", "advise", "what's overdue", ("Renew passport",), shape=r"(?i)overdue|due", agent=(("list_reminders", {}),)),
    Q("ad02", "advise", "what should I review today", (("Statistics lecture", "Stats exam"),), shape=r"(?i)review", agent=("find_stale_notes",)),
    Q("ad03", "advise", "what's due in the next 7 days", ("Stats exam", "Call the dentist"), shape=r"(?i)due|week", agent=("list_reminders",)),
    Q("ad04", "advise", "what have I been neglecting", ("Garden",), shape=r"(?i)while|untouched|neglect|haven't", agent=(("find_stale_notes", {"days": 60}),)),
    Q("ad05", "advise", "what should I work on next", (("Renew passport", "Stats exam", "passport"),), shape=r"(?i)next|first|start", agent=("list_reminders",)),
    Q("ad06", "advise", "anything I forgot", (("Renew passport", "passport"),), shape=r"(?i)overdue|forgot|due", agent=("list_reminders",)),
    Q("ad07", "advise", "what's coming up", (("Stats exam", "24 Nov"),), shape=r"(?i)coming|due|soon", agent=("list_reminders",)),
    Q("ad08", "advise", "what should I study before my exam", ("Statistics lecture 1",), shape=r"(?i)study|lecture|exam", agent=("search_notes",)),
    Q("ad09", "advise", "which notes haven't I touched in months", ("Garden",), shape=r"(?i)while|untouched|month", agent=(("find_stale_notes", {"days": 60}),)),
    # by meaning: no word shared with the target (coordinator, 2026-12-07) ---
    Q("mn01", "by meaning", "that thing about sleeping better", ("Sleep habits",), shape=r"(?i)sleep", agent=(("search_notes", {"query": "that thing about sleeping better"}),)),
    Q("mn02", "by meaning", "find my notes on rest and bedtime", ("Sleep habits",), agent=(("search_notes", {"query": "rest and bedtime"}),)),
    Q("mn03", "by meaning", "the board with the arrows for the launch", ("Harbor roadmap",), shape=r"(?i)board", agent=(("search_whiteboard", {"query": "arrows for the launch"}),)),
    Q("mn04", "by meaning", "find my expenses note", ("Budget November",), agent=(("search_notes", {"query": "expenses"}),)),
    Q("mn05", "by meaning", "my jogging notes", ("Running log",), agent=(("search_notes", {"query": "jogging"}),)),
    Q("mn06", "by meaning", "find my Asia travel notes", (("Japan trip", "Kyoto ideas"),), agent=(("search_notes", {"query": "Asia travel"}),)),
    Q("mn07", "by meaning", "the note about the shrine at dawn", ("Kyoto ideas",), agent=(("search_notes", {"query": "shrine at dawn"}),)),
    Q("mn08", "by meaning", "find my statistcs exam", ("Stats exam",), agent=(("search_notes", {"query": "statistcs exam"}),)),
    Q("mn09", "by meaning", "find harbour pricing", ("Harbor pricing",), agent=(("search_notes", {"query": "harbour pricing"}),)),
    Q("mn10", "by meaning", "the banan bread recipe", ("Banana bread",), agent=(("search_notes", {"query": "banan bread"}),)),
    Q("mn11", "by meaning", "the diagram about new users registering", ("Signup flow",), shape=r"(?i)diagram", agent=(("list_documents", {"query": "new users registering"}),)),
    Q("mn12", "by meaning", "the photo of the purchase slip", ("receipt",), shape=r"(?i)image|photo|picture", agent=(("search_files", {"query": "purchase slip"}),)),
    Q("mn13", "by meaning", "the spreadsheet with my taxes", ("tax-return",), shape=r"(?i)file", agent=(("search_files", {"query": "taxes"}),)),
    # Exact, detailed and compound requests (the owner, 2026-12-07: "absolutely every exact and detailed and
    # specific request") ---------------------------------------------------------------------------------------
    Q("dr12", "date range", "what images and files did I add between 1 and 20 November", ("receipt", "harbor-contract"),
      ("sunset", "tax-return"), r"(?i)image|file", agent=("search_files.since",)),
    Q("dr13", "date range", "which boards and maps did I edit between 8 November and 14 November", ("Harbor roadmap",),
      ("Kitchen plan", "Thesis ideas"), r"(?i)board|map", agent=("list_boards.since",)),
    Q("dr14", "date range", "which documents did I make in November and on what dates", ("Signup flow", "8 Nov", "Harbor press release", "14 Nov"),
      ("Deploy pipeline", "Reading notes"), r"(?i)document|diagram", agent=("list_documents.since",)),
    Q("ca11", "calculation", "what's the total of my November budget", ("865",), shape=r"(?i)total|add|\d", agent=("get_note", "calculate")),
    Q("ca12", "calculation", "what's the average of the figures in my Budget November note", ("216.25",), shape=r"(?i)average|\d", agent=("get_note", "calculate")),
    Q("ca13", "calculation", "what is 15% of (650 + 140 + 45 + 30)", ("129.75",), shape=r"\d", agent=("calculate",)),
    Q("un11", "units", "convert 5 feet 10 inches to cm", ("177.8",), shape=r"(?i)cm|centimet", agent=("calculate",)),
    Q("un12", "units", "how many minutes is 2 hours and 15 minutes", ("135",), shape=r"(?i)minute", agent=("calculate",)),
    Q("un13", "units", "convert 250 g to ounces and 175 degrees celsius to fahrenheit", ("8.8", "347"), shape=r"(?i)ounce|fahrenheit", agent=("calculate",)),
    Q("eh09", "edit history", "how many times did I edit the Harbor launch plan and what did I add", (("twice", "two times"), "Priya", "Beta closes"),
      shape=r"(?i)edit|added|times", agent=("object_history",)),
    Q("eh10", "edit history", "when did I make the Harbor roadmap board and when did I last change it", ("6 Nov", "13 Nov"),
      shape=r"(?i)made|edit|changed", agent=("object_history",)),
    Q("eh11", "edit history", "list every date I changed the Signup flow diagram", ("13 Nov",), shape=r"(?i)edit|changed", agent=("object_history",)),
    Q("in14", "inventory", "how many boards, maps, documents and images do I have",
      (("2 boards", "two boards"), ("two mind maps", "two maps", "2 maps"), ("four documents", "4 documents"), ("two images", "2 images")),
      shape=r"(?i)board|map", agent=("notebook_overview",)),
    Q("in15", "inventory", "list the files I uploaded with the date of each", ("harbor-contract", "9 Nov", "tax-return", "20 Oct"),
      shape=r"(?i)file", agent=(("search_files", {}),)),
    Q("in16", "inventory", "what diagrams do I have and when did I make them", ("Signup flow", "8 Nov", "Deploy pipeline", "1 Oct"),
      shape=r"(?i)diagram", agent=(("list_documents", {"query": "flowchart"}),)),
    Q("in17", "inventory", "how many recordings do I have", (("1 recording", "one recording"),), shape=r"(?i)recording",
      agent=(("list_everything", {"kind": "recording"}),)),
    Q("in18", "inventory", "what voice memos have I recorded", ("Podcast idea voice memo",), shape=r"(?i)record|memo",
      agent=(("list_everything", {"kind": "recording"}),)),
    Q("se12", "search objects", "find the diagram with confirm email and the board about Harbor", ("Signup flow", "Harbor roadmap"),
      shape=r"(?i)diagram|board", agent=(("list_everything", {"query": "confirm email | Harbor"}),)),
    Q("se13", "search objects", "find the image with BUNNINGS on it", ("receipt",), shape=r"(?i)image|picture|receipt", agent=(("search_files", {"query": "BUNNINGS"}),)),
    Q("se14", "search objects", "find the pdf attached to the Harbor launch plan", ("harbor-contract",), shape=r"(?i)file|pdf", agent=(("search_files", {"query": "harbor contract"}),)),
    Q("ad10", "advise", "which notes haven't I touched since August", ("Garden", "Sleep habits"), ("Harbor launch plan", "Japan trip"),
      shape=r"(?i)untouched|since|while", agent=(("find_stale_notes", {"days": 80}),)),
    Q("ad11", "advise", "what should I study for the stats exam and how many days do I have left", ("Statistics lecture 1", ("four days", "4 days")),
      shape=r"(?i)study|exam", agent=("search_notes",)),
    Q("ad12", "advise", "which three notes have I neglected the longest", ("Garden", "Sleep habits", "Japan trip"), ("Harbor launch plan",),
      shape=r"(?i)untouched|neglect|longest", agent=(("find_stale_notes", {"days": 60}),)),
    Q("gd10", "guide", "where is the bin and how do I restore a deleted note", ("bin", ("restore", "Restore")), shape=r"(?i)bin", agent=("search_help",)),
    Q("gd11", "guide", "how do I export a note as markdown", (("Markdown", "Download .md"),), shape=r"(?i)markdown|export", agent=("search_help",)),
    Q("gd12", "guide", "what's the keyboard shortcut to save a note in Capture", ("Ctrl+Enter",), shape=r"(?i)ctrl|shortcut", agent=("search_help",)),
    # Guide questions asked in Chat -------------------------------------------
    Q("gd01", "guide", "how do I make a mind map", (("New map", "new map", "mind map"),), shape=r"(?i)map", agent=("search_help",)),
    Q("gd02", "guide", "how do I export a note", (("Export", "export", "Download"),), shape=r"(?i)export", agent=("search_help",)),
    Q("gd03", "guide", "what does the Library do", ("Library",), shape=r"(?i)library", agent=("search_help",)),
    Q("gd04", "guide", "how do I change the theme", (("Theme", "theme", "Appearance"),), shape=r"(?i)theme", agent=("search_help",)),
    Q("gd05", "guide", "where are my archived notes", ("Archive",), shape=r"(?i)archiv", agent=("search_help",)),
    Q("gd06", "guide", "how do I attach a file to a note", (("attach", "Attach"),), shape=r"(?i)attach|file", agent=("search_help",)),
    Q("gd07", "guide", "what keyboard shortcut opens the command palette", (("Ctrl+K", "Ctrl K", "⌘K"),), shape=r"(?i)ctrl|shortcut", agent=("search_help",)),
    Q("gd08", "guide", "how do I make a diagram", ("diagram",), shape=r"(?i)diagram", agent=("search_help",)),
    Q("gd09", "guide", "how do flashcards work", (("flashcard", "Flashcard"),), ("Roadmap card",), shape=r"(?i)flashcard", agent=("search_help",)),
]

FAMILIES = list(dict.fromkeys(q.family for q in QUESTIONS))

#: An answer that says it cannot, in the app's own phrasings.
_REFUSAL = re.compile(
    r"(?i)(?:\bi can't|\bi cannot|can't do that|not able to|needs? (?:a|the) model|start a model|"
    r"turn on (?:a|the) model|say it in chat|run in chat now|isn't something i can|i don't know how|only with a model|"
    r"couldn't find|could not find|found nothing|found no |nothing matched|nothing in your (?:notes|notebook)|"
    r"no notes? (?:match|mention)|general knowledge rather|i do not \w+ \w+ from here|"
    r"i am not sure i can do that|too short to quiz|(?:don't|do not|say nothing about|say anything about) (?:mention )?“)"
)
#: The asker's own words quoted back (“Signup flow diagram”) are no evidence
#: the thing was found: they are taken out before the wanted words are looked for.
_QUOTED = re.compile(r"“[^”]{0,120}”")
_THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}\b)")


def said_of(events: list[dict]) -> tuple[str, str]:
    """(the answer's words, the cards' JSON) of one streamed turn: an act, a
    navigation, or a panel of things to open (`open_items`). A `tool` event is
    not a card: it carries the question's own words as its query."""
    words = "".join(e.get("delta", "") for e in events if e.get("type") == "answer")
    cards = " ".join(json.dumps(e, ensure_ascii=False) for e in events if e.get("type") in ("act", "confirm", "navigate", "panel"))
    return words, cards


def _has(text: str, want) -> bool:  # noqa: ANN001
    low = text.lower()
    if isinstance(want, tuple):
        return any(w.lower() in low for w in want)
    return want.lower() in low


def classify(q: Q, words: str, cards: str) -> str:
    """`ok`, `wrong`, `refused` or `misrouted`, read off one answer."""
    plain = _THOUSANDS.sub("", _QUOTED.sub(" ", words))
    refused = bool(_REFUSAL.search(words))
    if q.act:
        acted = bool(cards.strip()) and re.search(q.act, cards, re.I)
        if acted:
            return "ok" if all(_has(cards, w) for w in q.want) else "wrong"
        return "refused" if refused else "misrouted"
    found = f"{plain} {cards}"
    right = all(_has(found, w) for w in q.want) and not any(_has(found, a) for a in q.avoid)
    if right and not refused:
        return "ok"
    if refused:
        return "refused"
    if q.shape and re.search(q.shape.replace("(?i)", ""), plain, re.I):
        return "wrong"
    return "misrouted"


def missing(q: Q, words: str, cards: str) -> list[str]:
    """The wanted words an answer lacks and the avoided ones it has: the evidence a row quotes."""
    plain = f"{_THOUSANDS.sub('', _QUOTED.sub(' ', words))} {cards}" if not q.act else cards
    lacks = [str(w) for w in q.want if not _has(plain, w)]
    return lacks + [f"not {a}" for a in q.avoid if _has(plain, a)]


def stream(client, question: str, **body) -> list[dict]:  # noqa: ANN001
    payload = {"question": question, "history": [], "use_tools": False, **body}
    with client.stream("POST", "/chat/stream", json=payload) as response:
        return [json.loads(line) for line in response.iter_lines() if line.strip()]


def _saved_decks(keep: bool) -> None:
    """The Library's saved decks made exactly one ("Kyoto ideas"), or none (`keep` False)."""
    from tessellate.entry import study_sets
    from tessellate.core import deps
    from tessellate.repo import study as repo

    session = deps.get_db().session()
    try:
        for doc in repo.marked_rows(session):
            if (study_sets.marked(doc) or {}).get("kind") == "deck":
                session.delete(doc)
        session.commit()
        if keep:
            card = ("Fill the gap: Fushimi Inari at sunrise. Tea ceremony in ____.", "Gion")
            study_sets.keep(session, [{"type": "study", "study": {"kind": "deck", "name": "Kyoto ideas", "retake": "Study flashcards from Kyoto ideas", "cards": [card]}}])
    finally:
        session.close()


def ask_surface(client, q: Q, surface: str) -> tuple[str, str]:  # noqa: ANN001
    """One question through one surface, as its front end sends it."""
    if not q.saved_deck:
        return _ask_surface(client, q, surface)
    _saved_decks(True)
    try:
        return _ask_surface(client, q, surface)
    finally:
        _saved_decks(False)


def _ask_surface(client, q: Q, surface: str) -> tuple[str, str]:  # noqa: ANN001
    if surface == "ask":
        return said_of(stream(client, q.text, notes_only=True))
    if surface == "chat":
        return said_of(stream(client, q.text))
    if surface == "popup":
        return said_of(stream(client, q.text, use_tools=True))
    if surface == "guide":
        reply = client.post("/help/ask", json={"question": q.text, "history": []})
        body = reply.json() if reply.status_code == 200 else {}
        return str(body.get("content") or body.get("answer") or ""), json.dumps(body.get("badges") or [])
    raise ValueError(surface)


def _tool_params(name: str) -> set[str]:
    from tessellate.ai import tools

    spec = tools.TOOLS.get(name)
    schema = getattr(spec, "schema", None) or getattr(spec, "parameters", None) or {}
    return set((schema.get("properties") or {}).keys()) if isinstance(schema, dict) else set()


def agent_reach(q: Q, chat_verdict: str, session=None) -> str:  # noqa: ANN001
    """The agent column. A read named with its arguments, `(tool, args)`, is
    run here with no model and its result must hold every wanted word (`ok`)
    or it is `wrong`; a bare name (`tool` or `tool.param`) is reach only. No
    tool at all is `refused`: a model would have to say it cannot."""
    from tessellate.ai import tools

    def verdict(need) -> str:  # noqa: ANN001
        if isinstance(need, tuple):
            name, args = need
            if name not in tools.TOOLS or session is None:
                return "refused"
            raw = tools.TOOLS[name].handler(session, dict(args))
            #: `search_notes` falls back to the recent notes when nothing
            #: matched ("found": 0): a wanted title among those is luck.
            if isinstance(raw, dict) and raw.get("found") == 0:
                return "wrong"
            result = json.dumps(raw, ensure_ascii=False, default=str)
            return "ok" if all(_has(result, w) for w in q.want) else "wrong"
        name, _, param = need.partition(".")
        return "ok" if name in tools.TOOLS and (not param or param in _tool_params(name)) else "refused"

    found = [verdict(n) for n in q.agent]
    if found and all(v == "ok" for v in found):
        return "ok"
    if q.via_act and chat_verdict == "ok":
        return "ok"
    return "wrong" if "wrong" in found else "refused"


def run_all(client, session=None) -> dict[tuple[str, str], tuple[str, str, str]]:  # noqa: ANN001
    """Every question through every surface: (id, surface) -> (verdict, words, cards)."""
    out: dict[tuple[str, str], tuple[str, str, str]] = {}
    for q in QUESTIONS:
        for surface in ("ask", "chat", "popup", "guide"):
            words, cards = ask_surface(client, q, surface)
            out[(q.id, surface)] = (classify(q, words, cards), words, cards)
        out[(q.id, "agent")] = (agent_reach(q, out[(q.id, "chat")][0], session), "", "")
    return out


def matrix(results: dict) -> str:  # noqa: ANN001
    """One row per family: passes per surface out of the family's size."""
    lines = ["| family | n | " + " | ".join(SURFACES) + " |", "| --- | --- |" + " --- |" * len(SURFACES)]
    totals = dict.fromkeys(SURFACES, 0)
    for family in FAMILIES:
        ids = [q.id for q in QUESTIONS if q.family == family]
        row = []
        for surface in SURFACES:
            n = sum(results[(i, surface)][0] == "ok" for i in ids)
            totals[surface] += n
            row.append(str(n))
        lines.append(f"| {family} | {len(ids)} | " + " | ".join(row) + " |")
    lines.append(f"| all | {len(QUESTIONS)} | " + " | ".join(str(totals[s]) for s in SURFACES) + " |")
    return "\n".join(lines)


def tally(results: dict, surface: str) -> dict[str, int]:  # noqa: ANN001
    counts: dict[str, int] = {}
    for (_, where), (verdict, _, _) in results.items():
        if where == surface:
            counts[verdict] = counts.get(verdict, 0) + 1
    return counts


def _main() -> None:  # pragma: no cover - the printed matrix
    import os
    import sys
    import tempfile
    from pathlib import Path

    import pytest
    from fastapi.testclient import TestClient

    from tessellate.ai import wiring
    from tessellate.core import deps
    from tests._clock import pin_clock

    wiring.register()
    from tests.fakes import FakeEmbeddingService, FakeOllama

    folder = Path(tempfile.mkdtemp(prefix="anything-eval-"))
    os.environ["TESSELLATE_DATA_DIR"] = str(folder / "data")
    os.environ["TESSELLATE_RUN_DIR"] = str(folder / "run")
    os.environ["TESSELLATE_PARSE_INLINE"] = "1"
    moment = {"now": NOW}
    patch = pytest.MonkeyPatch()
    pin_clock(patch, lambda: moment["now"])
    deps.reset_app_state()
    deps.init_app_state(data_dir=folder / "data")
    deps.override_ai(ollama=FakeOllama(running=False), embeddings=FakeEmbeddingService(available=False))
    from tessellate.api.app import create_app

    client = TestClient(create_app())
    session = deps.get_db().session()
    build(client, session, moment)
    results = run_all(client, session)
    print(matrix(results))
    for surface in SURFACES:
        print(surface, tally(results, surface))
    if "-v" in sys.argv:
        for q in QUESTIONS:
            print(f"\n#AGENT {q.id} {results[(q.id, 'agent')][0]} {q.agent}")
            for surface in ("ask", "chat", "popup", "guide"):
                verdict, words, cards = results[(q.id, surface)]
                print(f"\n## {q.id} {surface} {verdict}: {q.text} MISSING {missing(q, words, cards)}\n{' '.join(words.split())[:400]}\n{cards[:300]}")
    session.close()
    patch.undo()


if __name__ == "__main__":
    _main()
