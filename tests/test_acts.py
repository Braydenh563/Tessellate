"""The act registry (CHAT_PLAN module 3, decision 53; Brief 67): every act
has parse, preview, run, an inverse and a help line; every write act run and
then undone leaves the notebook as it was; the capability line, the Guide's
act topic and Ask's line are generated from it; a model's proposed act is
previewed through it and never runs on its own word."""

from __future__ import annotations

import re
from datetime import datetime

import pytest
from sqlalchemy import select

from tessellate.ai import act_registry, acts, commands, help_chat
from tessellate.core import chat_view
from tessellate.core.database import Contact, ContactInteraction, Conversation, Document, Entity, Entry, EntryLink, Reminder, UserPreference, WhiteboardNode, WhiteboardObject, WhiteboardSketch
from tessellate.entry import manager
from tessellate.repo import goals
from tests._clock import pin_clock

NOW = datetime(2026, 10, 10, 12, 0)


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    """Data here is built from NOW, and the app reads the same pinned clock."""
    pin_clock(monkeypatch, NOW)


def _seed(session):
    for content in (
        "# Boiler service\n\nDue in March. The engineer said the valve was worn.",
        "# Gym log\n\nSquats on Monday, five sets of five.",
        "# Running\n\nRan 5 km on Saturday.",
        "# Knife care\n\nHone before each use.",
        "# Sourdough\n\nFeed the starter at night.",
        "# Dentist\n\nCheck-up on the 21st.",
    ):
        manager.create_entry(session, content)
    session.commit()


def _state(session, categories: bool = False, by_name: bool = False) -> tuple:
    """Everything an act may change, as plain values. The category by its id and by its
    name: a rename keeps the id, so the id alone cannot see rename_category change anything."""
    session.expire_all()
    notes = tuple(
        (e.id, e.content, None if by_name else e.category_id, manager.category_name_for(session, e), e.tags, e.pinned, e.deleted_at is None, e.archived_at is not None)
        for e in session.scalars(select(Entry).order_by(Entry.id))
        if e.deleted_at is None
    )
    links = tuple(sorted((link.source_entry_id, link.target_entry_id) for link in session.scalars(select(EntryLink))))
    reminders = tuple((r.id, r.done, r.due_at, r.text, r.priority) for r in session.scalars(select(Reminder)) if r.deleted_at is None)
    #: The name is a preference, not a row: set_name changes it (G7).
    from tessellate.core import deps

    #: A category made with no note in it is a row of its own: create_category changes it (parity, 1110).
    #: Read only for that act, since a move leaves the category it made behind when it is undone.
    from tessellate.core.database import Category

    made = tuple(sorted(c.name for c in session.scalars(select(Category)))) if categories else ()
    #: The surface acts (L-chat-26): documents, saved skills and the cards on the board.
    live = {None, *(e.id for e in session.scalars(select(Entry).where(Entry.is_board.is_(True), Entry.deleted_at.is_(None))))}
    surfaces = (
        tuple(sorted((d.title, d.content) for d in session.scalars(select(Document)))),
        #: By name: Undo saves the skill again with its defaults filled in.
        tuple(sorted(str(s.get("name")) for s in deps.get_config().get_preference("skills", []))),
        #: The exchange rates are a preference too: update_rates changes it.
        str(deps.get_config().get_preference("currency_rates", {})),
        tuple(sorted(n.entry_id for n in session.scalars(select(WhiteboardNode)))),
        #: The board acts (L-chat-60): every item's place and words, sketches and links included.
        tuple(sorted((n.entry_id, n.x, n.y) for n in session.scalars(select(WhiteboardNode)))),
        #: A binned map keeps its nodes (the bin keeps the whole map), so only a live board's items count; a path's numbers read as numbers.
        tuple(sorted((o.board_id, o.kind, o.data, o.x, o.y, o.parent_id or 0) for o in session.scalars(select(WhiteboardObject)) if o.board_id in live)),
        tuple(sorted((s.board_id or 0, re.sub(r"(\d+)\.0\b", r"\1", s.data)) for s in session.scalars(select(WhiteboardSketch)) if s.board_id in live)),
        #: A suggested preference (remember, L114) is a row that waits for an answer; its Undo drops it.
        tuple(sorted(p.content for p in session.scalars(select(UserPreference)))),
        #: Saved templates (L-chat-289), a preference list like the skills.
        tuple(sorted((str(t.get("name")), str(t.get("content"))) for t in deps.get_config().get_preference("custom_templates", []) or [])),
        #: Goals and their steps (L-chat-290).
        tuple(sorted((g["title"], g["kind"], bool(g["done_at"]), g["term"], g["repeat"], tuple((i["text"], i["done"]) for i in g["items"]), tuple((n["id"], n["item_id"]) for n in g["notes"])) for g in goals.page(session, None, "all")["goals"])),
    )
    #: The chat acts (L-world-class-180): each chat's name, pin and folder, and the sidebar's stored view.
    chats = tuple((c.id, c.title, c.pinned, c.folder or "") for c in session.scalars(select(Conversation).order_by(Conversation.id)))
    #: The contact acts (L-chat-1908): each contact and the lines logged on it.
    chats += tuple((c.id, c.name) for c in session.scalars(select(Contact).order_by(Contact.id))) + tuple((i.id, i.contact_id, i.text) for i in session.scalars(select(ContactInteraction).order_by(ContactInteraction.id)))
    #: The nickname acts (w-nicknames-1222): the other names each person goes by.
    chats += tuple((e.id, e.name, tuple(e.aliases)) for e in session.scalars(select(Entity).order_by(Entity.id)) if e.aliases)
    #: The settings the app acts reach (L-chat-390).
    #: Read as the app reads them, with their defaults: Undo writes the default back, which is the same setting.
    settings = tuple(deps.get_config().get_preference(k, d) for k, d in (("spelling_variant", "auto"), ("grammar_check", True), ("autonomous_tasks_enabled", False), ("desktop_companion", False), ("active_persona", "Atlas")))
    #: The graph topics' names and merges (lane Q), preferences the topic acts write.
    #: Read as the app reads them: an empty edit store is no edits.
    from tessellate.entry import topics as topic_finder

    settings += (deps.get_config().get_preference("graph_topic_names", []), topic_finder.clean_edits(deps.get_config().get_preference("graph_topic_edits", {})))
    return notes, links, reminders, settings, deps.get_config().get_preference("display_name", ""), made, surfaces, chats, chat_view.read(deps.get_config())


def test_every_act_has_parse_preview_run_and_a_help_line():
    for act in acts.ACTS.values():
        parsed = acts.parse(act.example, NOW)
        assert parsed and parsed["intent"] == act.intent, act.example
        assert act.help and act.label and not act.help.endswith("!")
        assert acts.missing(parsed) == [], act.example
    assert set(acts.ACTS) >= set(commands.WRITE_INTENTS) | set(commands.READ_INTENTS)


WRITES = [a for a in acts.ACTS.values() if a.writes]
#: An unpin, an unlink or an untag needs its pin, link or tag first.
_BEFORE = {
    "unpin": "pin the dentist note", "unlink": "link the gym note to the running note", "untag": "tag the boiler note with urgent",
    #: A tag, a category and a binned note must exist before they are renamed or restored.
    "rename_tag": "tag the gym note with gym", "rename_category": "move the gym note to Work", "restore": "delete the passport note",
    #: Parity acts (1110): the category, the tag, the two categories a merge needs.
    "delete_category": ("move the gym note to Hobbies",), "delete_tag": ("tag the gym note with harbor",),
    "merge_categories": ("move the gym note to Work", "move the running note to Job"),
    #: Notes come out of the Archive only once they are in it (L-chat-46).
    "unarchive": ("archive the trip notes",),
    #: A board to rename or copy (L-chat-389).
    "board_rename": ("start a board for the kitchen",), "board_copy": ("start a board for the kitchen",),
    #: Board acts (L-chat-60): an item to move, reword, take off or connect, and the map's nodes.
    "board_move": ("draw a rectangle that says Launch on the whiteboard",), "board_words": ("draw a rectangle that says Launch on the whiteboard",),
    "board_remove": ("draw a rectangle that says Launch on the whiteboard",),
    "board_restore": ("draw a rectangle that says Launch on the whiteboard", "take the Launch shape off the whiteboard"),
    "board_link": ("put the boiler note on the whiteboard", "put the gym log note on the whiteboard"),
    #: Template acts (L-chat-289): a saved template to change or delete.
    "template_section": ("make a template called Lab report with sections Aim, Method and Results",),
    "delete_template": ("make a template called Lab report with sections Aim, Method and Results",),
    #: Goal acts (L-chat-290): a goal and a step to change.
    "goal_step": ("make a goal called Learn Spanish with steps vocab and verbs",), "goal_tick": ("make a goal called Learn Spanish with steps vocab and verbs",),
    "goal_finish": ("make a goal called Learn Spanish with steps vocab and verbs",), "goal_delete": ("make a goal called Learn Spanish with steps vocab and verbs",),
    "goal_link": ("make a goal called Learn Spanish with steps vocab and verbs",),
    "goal_set": ("make a goal called Learn Spanish with steps vocab and verbs",),
    "goal_rename": ("make a goal called Learn Spanish with steps vocab and verbs",),
    "doc_rename": ("write a document called Trip plan: Fly on the 4th",),
}
#: A check of what it learned retires only what no longer holds, and a fresh seed holds nothing stale (tests/test_board_acts_1114.py runs it on a stale claim).
_PAGE_SIDE = frozenset({"set_theme", "check_learned"})
#: A category row is made again by Undo with a new id, so these compare the categories by name.
_BY_NAME = frozenset({"delete_category", "merge_categories"})


@pytest.mark.parametrize("act", WRITES, ids=[a.intent for a in WRITES])
def test_every_write_act_has_an_inverse_that_restores_the_notebook(client, session, act, monkeypatch):
    _seed(session)
    if act.intent in ("delete_document", "doc_append", "doc_replace"):
        session.add(Document(title="Harbor report", content="Findings for the harbor.\n\nBudget: 400 euros."))
        session.commit()
    if act.intent == "goal_link":
        manager.create_entry(session, "# Harbor report\n\nFindings for the harbor.")
        session.commit()
    if act.intent == "delete_skill":
        from tessellate.core import deps

        deps.get_config().set_preference("skills", [{"name": "Weekly tidy", "prompt": "Tidy my notes.", "steps": []}])
    if act.intent == "restore":
        manager.create_entry(session, "# Passport\n\nRenew in May.")
        session.commit()
    if act.intent == "edit_text":
        manager.create_entry(session, "# Wifi\n\nNetwork is Bluegum-5G.")
        session.commit()
    if act.intent == "fact_edit":
        manager.create_entry(session, "# Golf\n\nHandicap: 24")
        session.commit()
    if act.intent in ("archive", "unarchive"):
        manager.create_entry(session, "# Lisbon trip\n\nBook the flights.")
        manager.create_entry(session, "# Trip packing\n\nPassport, charger.")
        session.commit()
    if act.intent == "tag_many":
        #: A fixed clock and fixed dates: "March" is March 2026 as of NOW, whenever the suite runs.
        monkeypatch.setattr(commands, "_now_for_plan", lambda: NOW)
        for entry in session.scalars(select(Entry)):
            entry.created_at = datetime(2026, 3, 12, 9, 0)
        session.commit()
    if act.intent == "update_rates":
        import io

        from tessellate.core import extra_downloads
        from tests.test_currency_rates_update_1222 import bank_file

        #: The bank's site, faked: no test reaches it.
        monkeypatch.setattr(extra_downloads, "_open_url", lambda url, seconds: io.BytesIO(bank_file(day=f"{NOW:%Y-%m-%d}")))
    if act.intent in ("map_node", "map_link"):
        from tessellate.ai import tools

        made = tools.execute_tool(session, "create_mindmap", {"title": "Trips", "root_text": "Paris"})
        tools.execute_tool(session, "add_map_node", {"board_id": made["board_id"], "text": "Rome", "parent_id": made["root_id"]})
    if act.intent in ("chat_rename", "chat_pin", "chat_folder"):
        session.add(Conversation(title="Paris trip planning", messages="[]"))
        session.commit()
    if act.intent == "contact_log":
        session.add(Contact(name="Sarah Lee"))
        session.commit()
    if act.intent in ("contact_nickname", "contact_unnickname"):
        #: Their person is there already: a first other name makes one, which Undo leaves with no other name.
        her = Entity(name="Genevieve", kind="person", aliases=["Gen"] if act.intent == "contact_unnickname" else [])
        session.add(her)
        session.flush()
        session.add(Contact(name="Genevieve", entity_id=her.id))
        session.commit()
    if act.intent in ("topic_rename", "topic_merge"):
        #: The graph's topics (lane Q): three linked notes per tag make the glaze and kiln topics.
        for word in ("glaze", "kiln"):
            made = [client.post("/entries", json={"content": f"{word} note {i}", "tags": [word]}).json()["id"] for i in range(3)]
            for i, a in enumerate(made):
                for b in made[i + 1:]:
                    client.post(f"/entries/{a}/links", json={"target_id": b})
        session.commit()
    if act.intent == "to_reminders":
        manager.create_entry(session, "# Action items\n\n- [ ] book the venue\n- [ ] email the caterer\n")
        session.commit()
    for before_sentence in (lambda x: (x,) if isinstance(x, str) else x)(_BEFORE.get(act.intent, ())):
        setup = acts.preview(session, acts.parse(before_sentence, NOW))
        acts.run(session, setup["card"]["steps"])
        session.commit()
    if act.intent == "uncomplete":
        session.add(Reminder(text="Buy milk", due_at=datetime(2030, 1, 1, 9), done=True))
        session.commit()
    if act.intent in ("reminder_rename", "reminder_priority"):
        session.add(Reminder(text="Call Sam", due_at=datetime(2030, 1, 1, 9)))
        session.commit()
    if act.intent in ("complete", "cancel", "snooze", "reschedule"):
        #: A task is completed, cancelled or snoozed only once one is open;
        #: seeded directly, as the store refuses a reminder due before the
        #: real clock.
        session.add(Reminder(text="Buy milk" if act.intent == "complete" else "Call the dentist", due_at=datetime(2030, 1, 1, 9)))
        session.commit()
    before = _state(session, act.intent in ("create_category", *_BY_NAME), act.intent in _BY_NAME)
    # The app's clock is pinned to NOW, so "on Friday" is the Friday after it.
    planned = acts.preview(session, acts.parse(act.example, NOW))
    card = planned["card"]
    assert card["steps"], act.intent
    done = acts.run(session, card["steps"], card.get("skipped"))
    session.commit()
    assert done["ok"], (act.intent, done)
    #: The theme is the page's preference, not the server's: the step acknowledges it (tests/test_chat_acts_2_1112_d.py).
    assert act.intent in _PAGE_SIDE or _state(session, act.intent in ("create_category", *_BY_NAME), act.intent in _BY_NAME) != before, f"{act.intent} changed nothing"
    assert done["undo"] and done["undo"][0]["name"] == act.inverse, (act.intent, done["undo"])
    undone = acts.run(session, done["undo"])
    session.commit()
    assert undone["ok"], (act.intent, undone)
    assert _state(session, act.intent in ("create_category", *_BY_NAME), act.intent in _BY_NAME) == before, act.intent


def test_read_acts_have_no_inverse_and_write_acts_all_do():
    assert all(a.inverse for a in WRITES)
    assert not any(a.inverse for a in acts.ACTS.values() if not a.writes)


def test_the_capability_line_is_the_registry_said():
    line = acts.capability_line()
    assert line == commands.CAPABILITY_LINE
    for act in acts.ACTS.values():
        if act.writes and act.intent not in ("untag", "unpin", "unlink", "append", *act_registry.BOARD_INTENTS):
            assert act.verb in line or act.label in line, act.label
    #: The board acts are said as a group (L-chat-60), as the object acts are.
    assert all(word in line for word in ("whiteboard", "mind map", "write a document", "save a skill", "what it learned"))


def test_the_guide_topic_is_generated_from_the_registry():
    #: The chat-list sentences are in the "chat-list" topic beside the sort menu they drive (L-world-class-180).
    #: The template sentences are in the "templates" topic beside Settings, Templates (L-chat-289), the goal sentences in "goals-lists" (L-chat-290) and the document-edit sentences in "documents-agent-edit" (L-chat-298) and the topic sentences in "graph" (lane Q), which kept chat-acts in the reply budget.
    body = " ".join(t["body"] for t in help_chat.HELP_TOPICS if t["id"] in ("chat-acts", "chat-acts-boards", "chat-list", "contacts", "contact-names", "templates", "goals-lists", "tasks", "documents-agent-edit", "graph"))
    for act in acts.ACTS.values():
        assert act.example in body
    assert help_chat.topics_for("what can chat do with no model")[0]["id"] == "chat-acts"


def test_ask_names_the_act_it_read():
    assert acts.ask_line(acts.parse("delete the boiler note", NOW)) == (
        "That is something to do (delete a note) rather than to look up: say it in Chat and it is done there, with Undo."
    )


def test_a_models_proposed_act_waits_for_confirm(client, session):
    """Decision 53, moved by the owner's consent order (2026-11-10): a reminder typed and
    the same act proposed by a model are both a card that waits for Confirm."""
    _seed(session)
    typed = acts.preview(session, acts.parse("remind me to call mum on Friday at 9", NOW))
    proposed = acts.propose(session, "remind me to call mum on Friday at 9", NOW)
    assert "run" not in typed and typed["card"]["steps"] == proposed["card"]["steps"]
    assert "run" not in proposed and proposed["card"]["proposed"] is True
    assert acts.propose(session, "what is the boiler pressure?", NOW) is None


def test_palette_rows_come_from_the_registry():
    rows = acts.palette_rows()
    assert [r["intent"] for r in rows] == list(acts.ACTS)
    assert all(r["label"][:1].isupper() and r["example"] for r in rows)


#: INBOX 734: ten ways of saying one reminder.
DENTIST = (
    "remind me to call the dentist on Friday at 9",
    "remind me on Friday at 9 to call the dentist",
    "remind me friday at 9am to call the dentist",
    "remind me to call the dentist friday 9am",
    "on friday at 9 remind me to call the dentist",
    "remind me to call the dentist at 9 on friday",
    "please remind me to call the dentist on Friday at 9",
    "can you remind me to call the dentist friday at 9:00",
    "remind me to call the dentist this friday at 9",
    "set a reminder to call the dentist on friday at 9",
)


@pytest.mark.parametrize("phrase", DENTIST)
def test_a_reminder_is_said_back_with_the_note_it_comes_from(client, session, monkeypatch, phrase):
    """INBOX 734 on the route: the card says "Remind you on Friday at 9: call
    the dentist", names the Dentist note and attaches the reminder to it; the
    words after the colon are the person's own (grounded in what they typed)."""
    from tests.test_composer_route_688 import _ask

    pin_clock(monkeypatch, NOW)
    _seed(session)
    dentist = session.scalars(select(Entry).where(Entry.content.like("# Dentist%"))).one()
    out = _ask(client, phrase, use_tools=False)
    card = out["act"][0]
    assert card["label"] == "Remind you on Friday at 9am: call the dentist", phrase
    #: Audit 1028 E64 moved the intent: the note is named by its title, not "#id".
    assert card["items"] == ["Dentist"]
    assert card["steps"][0]["arguments"]["note_id"] == dentist.id
    #: Said back in the composer's words (CHAT_PLAN 1353), the card's label exact.
    assert "remind you on friday at 9am: call the dentist" in out["text"].lower() and "!" not in out["text"], out["text"]
    assert "call the dentist" in phrase.lower()
    assert session.scalars(select(Reminder)).all() == [], "nothing is set before Confirm"
    from tests._consent import confirmed

    done = confirmed(client, out)  # Confirm words the run as the composer did before the consent order
    assert done["text"].endswith("remind you on Friday at 9am: call the dentist.") and "!" not in done["text"], done["text"]
    session.expire_all()
    reminder = session.scalars(select(Reminder)).one()
    assert reminder.entry_id == dentist.id and reminder.due_at.strftime("%a %H:%M") == "Fri 09:00"


@pytest.mark.parametrize(
    ("due", "said"),
    [(datetime(2026, 10, 10, 17, 0), "today at 5pm"), (datetime(2026, 10, 11, 9, 30), "tomorrow at 9:30am"),
     (datetime(2026, 10, 16, 12, 0), "on Friday at noon"), (datetime(2026, 10, 21, 8, 0), "on 21 October at 8am"),
     (datetime(2027, 1, 4, 9, 0), "on 4 January 2027 at 9am")],
)
def test_reminder_when_says_the_time_against_today(due, said):
    assert commands.reminder_when(due, NOW) == said


@pytest.mark.parametrize(
    ("due", "said"),
    [(datetime(2026, 10, 10, 14, 0), "in 2 hours, at 2pm"), (datetime(2026, 10, 10, 12, 45), "in 45 minutes, at 12:45pm"),
     (datetime(2026, 10, 10, 13, 0), "in an hour, at 1pm"), (datetime(2026, 10, 10, 14, 20), "in about 2 hours, at 2:20pm")],
)
def test_a_reminder_within_three_hours_says_how_soon(due, said):
    """Audit 1029 C47: "remind me in 2 hours" was said back as "today at
    2:32am", which reads as a mistake; within three hours it says how soon."""
    assert commands.reminder_when(due, NOW) == said
