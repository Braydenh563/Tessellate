"""Agentic tools: the registry, the tool-calling agent loop over the
streaming chat endpoint, the destructive-call confirm flow, skills
preferences, and hallucinated-write recovery."""

from __future__ import annotations

from tests._tool_sig import call

import json

from tessellate.ai import tools
from tessellate.core.database import Reminder
import pytest
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    """Data here is built from SUITE_NOW, and the app reads the same pinned clock."""
    pin_clock(monkeypatch, SUITE_NOW)


def _save(client, content, **extra):
    response = client.post("/entries", json={"content": content, **extra})
    assert response.status_code == 201
    return response.json()


def _stream_events(client, question, **body):
    with client.stream(
        "POST", "/chat/stream", json={"question": question, **body}
    ) as response:
        assert response.status_code == 200
        return [json.loads(line) for line in response.iter_lines() if line]


# --- the registry ---------------------------------------------------------------


# Tools that reach the internet. They stay hidden until the user opts in
# (Wave F), so the registry is always larger than what's offered.
ONLINE_TOOLS = set(tools.ONLINE_TOOLS)


def test_registry_shapes_are_valid_for_ollama(app_state):
    offered = tools.ollama_tools()
    # Expressed as the rule rather than a count, so adding an online tool
    # doesn't fail this test for the wrong reason.
    # Intent moved (acts3, L-chat-46 to 53): a skill_only tool is offered only inside its skill, not in the default list.
    skill_only = {n for n, s in tools.TOOLS.items() if s.skill_only}
    assert {t["function"]["name"] for t in offered} == set(tools.TOOLS) - ONLINE_TOOLS - skill_only
    for item in offered:
        assert item["type"] == "function"
        fn = item["function"]
        assert fn["name"] in tools.TOOLS
        assert fn["description"]
        assert fn["parameters"]["type"] == "object"


def test_destructive_tools_are_flagged():
    assert tools.TOOLS["delete_note"].destructive
    assert tools.TOOLS["delete_tag"].destructive
    # Everything else must be safe to auto-run.
    safe = {n for n, s in tools.TOOLS.items() if not s.destructive}
    assert "create_note" in safe and "search_notes" in safe


def test_execute_search_and_count(ai_client, session):
    _save(ai_client, "buy milk and eggs", category="Shopping")
    _save(ai_client, "a funny scarecrow joke", category="Jokes")

    found = tools.execute_tool(session, "search_notes", {"query": "groceries milk"})
    assert found["found"] >= 1
    assert any("milk" in n["content"] for n in found["notes"])

    counted = tools.execute_tool(session, "count_notes", {})
    assert counted["total"] == 2
    assert counted["by_category"] == {"Shopping": 1, "Jokes": 1}

    one = tools.execute_tool(session, "count_notes", {"category": "Jokes"})
    assert one["count"] == 1


def test_get_current_time_tool(session):
    result = tools.execute_tool(session, "get_current_time", {})
    assert "iso" in result and "human" in result
    # A parseable ISO timestamp.
    from datetime import datetime

    datetime.fromisoformat(result["iso"])


def test_summarize_notes_tool(ai_client, session):
    _save(ai_client, "buy milk and eggs", category="Shopping")
    _save(ai_client, "a funny scarecrow joke", category="Jokes")

    everything = tools.execute_tool(session, "summarize_notes", {})
    assert everything["count"] == 2
    assert len(everything["notes"]) == 2

    just_jokes = tools.execute_tool(session, "summarize_notes", {"category": "Jokes"})
    assert just_jokes["count"] == 1
    assert "Jokes" in just_jokes["period"]


def test_execute_create_edit_tag_pin_link(ai_client, session):
    created = tools.execute_tool(
        session, "create_note", {"content": "call the dentist", "category": "Tasks"}
    )
    assert created["category"] == "Tasks"
    note_id = created["id"]

    tagged = tools.execute_tool(
        session, "tag_note", {"note_id": note_id, "add": ["health", "phone"]}
    )
    assert set(tagged["tags"]) == {"health", "phone"}

    untagged = tools.execute_tool(
        session, "tag_note", {"note_id": note_id, "remove": ["phone"]}
    )
    assert untagged["tags"] == ["health"]

    pinned = tools.execute_tool(session, "pin_note", {"note_id": note_id})
    assert pinned["pinned"] is True

    other = tools.execute_tool(session, "create_note", {"content": "book a checkup"})
    linked = tools.execute_tool(
        session, "link_notes", {"note_id": note_id, "other_note_id": other["id"]}
    )
    assert linked["linked"] == [note_id, other["id"]]

    edited = tools.execute_tool(
        session, "edit_note", {"note_id": note_id, "category": "Health"}
    )
    assert edited["category"] == "Health"

    # Tool actions land in the audit log with the ai_tool action.
    audit = ai_client.get("/audit?limit=100").json()
    assert any(row["action"] == "ai_tool" for row in audit)


def test_execute_reminder_tools(ai_client, session):
    created = tools.execute_tool(
        session,
        "set_reminder",
        {"text": "water the plants", "due_at": "2030-01-02T09:00"},
    )
    assert created["id"]

    listed = tools.execute_tool(session, "list_reminders", {})
    assert [r["text"] for r in listed["reminders"]] == ["water the plants"]

    done = tools.execute_tool(
        session, "complete_reminder", {"reminder_id": created["id"]}
    )
    assert done["done"] is True
    assert session.get(Reminder, created["id"]).done is True


def test_execute_bad_arguments_return_error_not_crash(ai_client, session):
    result = tools.execute_tool(session, "edit_note", {"note_id": 999})
    assert "error" in result
    result = tools.execute_tool(
        session, "set_reminder", {"text": "x", "due_at": "not-a-date"}
    )
    assert "error" in result
    assert tools.execute_tool(session, "no_such_tool", {}) == {
        "error": "Unknown tool 'no_such_tool'"
    }


def test_an_unexpected_exception_is_a_tool_error_not_a_crash(ai_client, session, monkeypatch):
    """A handler can raise something that isn't a ToolError/KeyError/
    TypeError/ValueError: a SQLAlchemy error, a filesystem error, a plain
    bug. That used to propagate straight through execute_tool: agent.py's
    tool loop has no try/except of its own, so one such call killed the
    whole SSE stream mid-turn with no rollback and nothing the model or the
    user ever saw. It must come back as an ordinary tool error instead."""
    import dataclasses

    def boom(session, args):
        raise RuntimeError("the database exploded")

    broken = dataclasses.replace(tools.TOOLS["count_notes"], handler=boom)
    monkeypatch.setitem(tools.TOOLS, "count_notes", broken)
    result = tools.execute_tool(session, "count_notes", {})
    assert "error" in result
    assert "count_notes" in result["error"]


# --- the agent loop over the streaming endpoint -----------------------------------


def test_agent_runs_tool_then_answers(ai_client, fake_ollama):
    fake_ollama.tool_script = [
        [{"name": "create_note", "arguments": {"content": "buy milk", "category": "Shopping"}}]
    ]
    fake_ollama.librarian_reply = "Done: I saved that to Shopping."

    events = _stream_events(ai_client, "save a note to buy milk")

    #: Every write parks for a Confirm card (owner, 2026-11-10, "any and all actions need the
    #: user's consent"): the model proposes, nothing is created until the person confirms.
    confirms = [e for e in events if e["type"] == "confirm"]
    assert len(confirms) == 1 and confirms[0]["name"] == "create_note"
    assert not any(e["content"] == "buy milk" for e in ai_client.get("/entries").json())
    assert events[-1]["type"] == "done"

    # Confirm (the card's button, or a typed yes) runs it.
    ran = ai_client.post("/chat/tools/execute", json=call(confirms[0]["name"], confirms[0]["arguments"]))
    assert ran.status_code == 200
    assert any(e["content"] == "buy milk" for e in ai_client.get("/entries").json())


def test_agent_feeds_tool_results_back_to_model(ai_client, fake_ollama):
    _save(ai_client, "buy milk", category="Shopping")
    fake_ollama.tool_script = [[{"name": "count_notes", "arguments": {}}]]

    #: Not a question the engine counts itself: with a model up, "how many
    #: notes do I have" is the model's from the app's count (`_fact_events`,
    #: 2026-10-27), and this test is about the agent's own rounds.
    _stream_events(ai_client, "use your tools to look over my notebook")

    # Round 2 must contain a tool message with the count result.
    final_round = fake_ollama.tool_rounds[-1]
    tool_messages = [m for m in final_round if m["role"] == "tool"]
    assert len(tool_messages) == 1
    assert json.loads(tool_messages[0]["content"])["total"] == 1


def test_agent_destructive_call_waits_for_confirmation(ai_client, fake_ollama):
    saved = _save(ai_client, "delete me please", category="Junk")
    fake_ollama.tool_script = [
        [{"name": "delete_note", "arguments": {"note_id": saved["id"]}}]
    ]

    events = _stream_events(ai_client, "delete that junk note")

    confirms = [e for e in events if e["type"] == "confirm"]
    assert len(confirms) == 1
    assert confirms[0]["name"] == "delete_note"
    assert confirms[0]["label"] == "Move “delete me please” to the recycle bin"  # the note by title (audit 1029 C47)
    # Nothing was deleted: the tool never ran.
    assert not [e for e in events if e["type"] == "tool"]
    entries = ai_client.get("/entries").json()
    assert any(e["id"] == saved["id"] for e in entries)


def test_confirmed_tool_executes_via_endpoint(ai_client):
    saved = _save(ai_client, "delete me please", category="Junk")

    response = ai_client.post(
        "/chat/tools/execute",
        json=call("delete_note", {"note_id": saved["id"]}),
    )
    assert response.status_code == 200
    assert "recycle bin" in response.json()["label"]

    # Soft-deleted: gone from the list, present in the bin.
    assert all(e["id"] != saved["id"] for e in ai_client.get("/entries").json())
    binned = ai_client.get("/entries?deleted=true").json()
    assert any(e["id"] == saved["id"] for e in binned)


def test_execute_endpoint_rejects_unknown_and_bad_calls(ai_client):
    assert (
        ai_client.post("/chat/tools/execute", json=call("nope")).status_code == 404
    )
    response = ai_client.post(
        "/chat/tools/execute",
        json=call("delete_note", {"note_id": 12345}),
    )
    assert response.status_code == 400


def test_model_without_tool_support_falls_back_to_plain_chat(ai_client, fake_ollama):
    fake_ollama.supports_tools = False
    _save(ai_client, "a funny scarecrow joke")

    events = _stream_events(ai_client, "any funny jokes?")
    answer = "".join(e["delta"] for e in events if e["type"] == "answer")
    # The normal streamed librarian answered instead of the agent.
    assert answer == fake_ollama.librarian_reply
    assert events[-1]["type"] == "done"
    # INBOX 272 part 1: this downgrade used to be silent (routes_chat.py
    # dropped the "unsupported" event with a bare `pass`). It must now
    # reach the client, naming the model and a remedy the user can act on,
    # not just the fact that Agent mode didn't happen.
    unsupported = [e for e in events if e["type"] == "unsupported"]
    assert len(unsupported) == 1
    assert unsupported[0]["model"]
    assert "can't call tools" in unsupported[0]["message"]
    assert "Settings, Models" in unsupported[0]["message"]


def test_use_tools_false_skips_the_agent(ai_client, fake_ollama):
    _save(ai_client, "a funny scarecrow joke")
    events = _stream_events(ai_client, "any funny jokes?", use_tools=False)
    assert not fake_ollama.tool_rounds  # chat_tools was never called
    answer = "".join(e["delta"] for e in events if e["type"] == "answer")
    assert answer == fake_ollama.librarian_reply


def test_agent_works_on_an_empty_notebook(ai_client, fake_ollama):
    fake_ollama.tool_script = [
        [{"name": "create_note", "arguments": {"content": "first ever note"}}]
    ]
    events = _stream_events(ai_client, "save my first note")
    confirm = next(e for e in events if e["type"] == "confirm")  # parked for consent (owner, 2026-11-10)
    assert not ai_client.get("/entries").json()
    ai_client.post("/chat/tools/execute", json=call(confirm["name"], confirm["arguments"]))
    assert any(e["content"] == "first ever note" for e in ai_client.get("/entries").json())


def test_agent_round_limit_is_bounded(ai_client, fake_ollama):
    # A model that calls tools forever must be cut off politely.
    fake_ollama.tool_script = [
        [{"name": "count_notes", "arguments": {}}] for _ in range(50)
    ]
    events = _stream_events(ai_client, "loop forever")
    answer = "".join(e["delta"] for e in events if e["type"] == "answer")
    assert "stopped" in answer.lower()
    assert events[-1]["type"] == "done"


# --- skills preferences -----------------------------------------------------------


def test_skills_preference_roundtrip(client):
    body = {"skills": [{"name": "Weekly review", "prompt": "Summarise my week."}]}
    updated = client.put("/preferences", json=body).json()
    # Stored normalised (§21): a prompt-only skill still round-trips, it just
    # comes back with the empty steps/tools/inputs a skill now has.
    saved = updated["skills"][0]
    assert saved["name"] == "Weekly review"
    assert saved["prompt"] == "Summarise my week."
    assert saved["steps"] == [] and saved["tools"] == []
    assert client.get("/preferences").json()["skills"] == updated["skills"]


def test_tools_enabled_preference_roundtrip(client):
    assert client.get("/preferences").json()["tools_enabled"] is True
    updated = client.put("/preferences", json={"tools_enabled": False}).json()
    assert updated["tools_enabled"] is False


# --- Wave O: hallucinated-write recovery + honesty safety net -----------------------


def test_extract_text_tool_calls_from_wrapper():
    from tessellate.ai.ollama_client import extract_text_tool_calls

    content = (
        'Sure! <tool_call>{"name": "create_note", "arguments": '
        '{"content": "buy milk"}}</tool_call> done.'
    )
    calls, cleaned = extract_text_tool_calls(content, {"create_note", "delete_note"})
    assert calls == [{"name": "create_note", "arguments": {"content": "buy milk"}}]
    assert "<tool_call>" not in cleaned


def test_extract_text_tool_calls_ignores_unknown_tool():
    from tessellate.ai.ollama_client import extract_text_tool_calls

    calls, _ = extract_text_tool_calls('{"name": "not_a_tool"}', {"create_note"})
    assert calls == []


def test_extract_text_tool_calls_bare_json_with_nested_arguments():
    # A bare (untagged) call whose arguments are themselves an object with a
    # list inside: an entirely ordinary shape, not an edge case, and the one
    # the old `\{[^{}]*"name"[^{}]*\}` regex could never match: `[^{}]*`
    # cannot cross a brace at all, so any nested `{` in `arguments` broke the
    # match outright and the whole call was silently dropped. Reported live
    # as "the ai didn't actually call any tools".
    from tessellate.ai.ollama_client import extract_text_tool_calls

    content = (
        'On it: {"name": "create_note", "arguments": '
        '{"content": "buy milk", "tags": ["errand", "home"]}} there you go.'
    )
    calls, cleaned = extract_text_tool_calls(content, {"create_note"})
    assert calls == [
        {"name": "create_note", "arguments": {"content": "buy milk", "tags": ["errand", "home"]}}
    ]
    assert '"name"' not in cleaned


def test_extract_text_tool_calls_multiple_in_one_wrapper():
    # Two calls inside one <tool_call>...</tool_call> pair: both should
    # come back, not just whichever the parser happened to find first.
    from tessellate.ai.ollama_client import extract_text_tool_calls

    content = (
        '<tool_call>{"name": "create_note", "arguments": {"content": "a"}}'
        '{"name": "create_note", "arguments": {"content": "b"}}</tool_call>'
    )
    calls, cleaned = extract_text_tool_calls(content, {"create_note"})
    assert calls == [
        {"name": "create_note", "arguments": {"content": "a"}},
        {"name": "create_note", "arguments": {"content": "b"}},
    ]
    assert "<tool_call>" not in cleaned


def test_agent_recovers_text_emitted_tool_call(ai_client, fake_ollama):
    # The model "narrates" a create as text instead of a structured call, 
    # the client recovers it, so the note is really made (Wave O).
    fake_ollama.text_tool_reply = (
        '<tool_call>{"name": "create_note", "arguments": '
        '{"content": "recovered note"}}</tool_call>'
    )
    events = _stream_events(ai_client, "save a note that says recovered note")
    confirm = next(e for e in events if e["type"] == "confirm")  # recovered, then parked for consent (owner, 2026-11-10)
    assert confirm["name"] == "create_note" and confirm["arguments"]["content"] == "recovered note"
    assert not any(e["content"] == "recovered note" for e in ai_client.get("/entries").json())


def test_agent_warns_on_hallucinated_write(ai_client, fake_ollama):
    # No tool call at all, but the model claims it created a note → the
    # safety net appends an honest warning (Wave O).
    #
    # The wording changed in §35B: the warning now names *which* claim was
    # unsupported, because a turn that claims five things and did one needs to
    # say which four did not happen. The property under test is unchanged, 
    # the user is told, in the answer, that nothing was saved.
    fake_ollama.librarian_reply = "I created a new note titled “Jokes”. Enjoy!"
    #: Not "add a note of jokes": that sentence is an act, so the claim now gives way to its Confirm
    #: card (tests/test_act_claim_guard_1114.py); the heads-up is for a claim with no act behind it.
    events = _stream_events(ai_client, "write me something funny about cats")
    answer = "".join(e["delta"] for e in events if e["type"] == "answer")
    # Was `assert "" in answer`. The warning glyph went away with the rest of
    # the colour emoji: this is prose appended to the model's own answer, and
    # a bitmap emoji in it renders at the OS's whim and cannot follow the
    # theme. What the test is actually for is that the user is TOLD, so it
    # pins the words rather than the decoration.
    assert "Heads up" in answer
    assert "saved a note" in answer
    assert "didn't actually run the tool" in answer


# --- per-tool enable/disable toggles ---------------------------------------------


def test_tool_catalog_lists_tools(client):
    catalog = client.get("/chat/tools").json()
    names = {t["name"] for t in catalog}
    assert {"create_note", "delete_note", "set_reminder"} <= names
    delete = next(t for t in catalog if t["name"] == "delete_note")
    assert delete["destructive"] is True


def test_disabled_tool_is_hidden_and_refused(ai_client):
    from tessellate.ai import tools

    # Disable create_note via the preference.
    ai_client.put("/preferences", json={"disabled_tools": ["create_note"]})
    offered = [t["function"]["name"] for t in tools.ollama_tools()]
    assert "create_note" not in offered

    # And the execute endpoint refuses it too.
    from tessellate.core import deps

    session = deps.get_db().session()
    try:
        result = tools.execute_tool(session, "create_note", {"content": "x"})
        assert "error" in result and "turned off" in result["error"]
    finally:
        session.close()


def test_disabled_tools_preference_roundtrips(client):
    body = client.put("/preferences", json={"disabled_tools": ["delete_tag"]}).json()
    assert body["disabled_tools"] == ["delete_tag"]
    assert client.get("/preferences").json()["disabled_tools"] == ["delete_tag"]


def test_every_tool_can_be_switched_off_at_once(client):
    """The preference once held at most 50 names while the catalogue is longer
    (58 when this was found by `scratchpad/ui-sweeps/deepflows.js`, which
    switched them all off): the 51st switch answered 422 "Check the disabled
    tools" and the page left its switch off over a server that disagreed."""
    from tessellate.ai import tools

    names = [t["function"]["name"] for t in tools.ollama_tools()]
    every = sorted(set(names) | {"web_search", "read_url"})
    response = client.put("/preferences", json={"disabled_tools": every})
    assert response.status_code == 200, response.text
    assert client.get("/preferences").json()["disabled_tools"] == every


def test_the_disabled_tools_cap_leaves_room_to_grow():
    from tessellate.api.routes_settings import PreferencesBody

    field = PreferencesBody.model_fields["disabled_tools"]
    cap = next(m.max_length for m in field.metadata if getattr(m, "max_length", None))
    from tessellate.ai import tools

    assert cap >= 2 * len(tools.ollama_tools())


# --- registry classification: what counts as a read, a write, or a duplicate ---


def test_find_similar_notes_is_a_read_not_a_write():
    """It was added to WRITE_TOOLS. A read listed there counts as work for the
    "you claimed you saved it" checker, labels search-only skills as acting,
    and, the expensive one, trips the write branch in `run_agent`, which
    clears the read-dedup ledger and re-opens every answered read."""
    assert "find_similar_notes" not in tools.WRITE_TOOLS


def test_every_category_tool_that_changes_something_is_a_write():
    """The category tools (INBOX 431 (e)) change the notebook: left out of
    WRITE_TOOLS, a turn that merged two categories counted as having written
    nothing, so the claimed-a-save net could fire on it, and a skill that only
    tidied categories was labelled as answering. Every registered tool with
    "category" in its name is a write except the one that lists them, so a
    category tool added later cannot be forgotten here."""
    category_tools = {name for name in tools.TOOLS if "categor" in name}
    assert {"create_category", "rename_category", "merge_categories", "delete_category"} <= category_tools
    assert category_tools - {"list_categories"} <= tools.WRITE_TOOLS
    assert "list_categories" not in tools.WRITE_TOOLS


def test_there_is_only_one_skill_writing_tool():
    """`generate_skill` wrote raw AI-authored dicts straight into preferences,
    skipping `save_skill`'s schema check, its built-in-name guard, its
    validation of every declared tool name, and MAX_SKILLS. It also called a
    `config.save_preference` method that does not exist, so it could only ever
    have raised."""
    assert "generate_skill" not in tools.TOOLS
    assert "save_skill" in tools.TOOLS


def test_listing_reminders_hands_the_model_a_page_not_the_table(session):
    """Everything a tool returns is spent from the model's context window.

    `_list_reminders` read the whole table; its sibling `list_documents` has
    paged since it was written. A notebook with three hundred reminders would
    have filled the window with reminders and left no room to reason about
    them. The `done` filter moved into SQL at the same time, because
    filtering a page after limiting it is how "show me ten" quietly returns
    two.
    """
    from datetime import timedelta

    from tessellate.ai import tools
    from tessellate.core.database import Reminder

    now = SUITE_NOW
    for i in range(60):
        session.add(
            Reminder(text=f"reminder {i}", due_at=now + timedelta(hours=i), done=i % 2 == 0)
        )
    session.commit()

    page = tools.execute_tool(session, "list_reminders", {})
    assert len(page["reminders"]) < 30, "the whole table went to the model"
    assert page["total"] == 30, page["total"]
    assert all(not r["done"] for r in page["reminders"]), "a done reminder reached the model"

    second = tools.execute_tool(session, "list_reminders", {"offset": len(page["reminders"])})
    first_ids = {r["id"] for r in page["reminders"]}
    assert first_ids.isdisjoint({r["id"] for r in second["reminders"]}), "offset returned the same page"

    withdone = tools.execute_tool(session, "list_reminders", {"include_done": True})
    assert withdone["total"] == 60, withdone["total"]


# --- count_notes takes the filters list_notes takes ------------------------


def test_count_notes_counts_the_untagged_ones(ai_client, session):
    """The filter exists so a skill can state its own postcondition: "no note
    is left untagged" is one integer, and before this it could only be reached
    by paging through `list_notes` and counting in the model's head."""
    _save(ai_client, "tagged one", category="Work", tags=["work"])
    _save(ai_client, "bare note", category="Work")

    counted = tools.execute_tool(session, "count_notes", {"untagged": True})
    assert counted["count"] == 1
    assert "untagged" in counted["label"]
    assert tools.execute_tool(session, "count_notes", {})["total"] == 2


def test_count_notes_and_list_notes_agree_about_untagged(ai_client, session):
    """The two have to answer the same question the same way: a postcondition
    that counted "untagged" differently from the tool that found them would
    pass runs that left work undone."""
    _save(ai_client, "tagged one", category="Work", tags=["work"])
    for index in range(3):
        _save(ai_client, f"bare note {index}", category="Work")

    listed = tools.execute_tool(session, "list_notes", {"untagged": True})
    counted = tools.execute_tool(session, "count_notes", {"untagged": True})
    assert counted["count"] == listed["total_matching"] == 3


def test_count_notes_narrows_untagged_by_category(ai_client, session):
    _save(ai_client, "bare work note", category="Work")
    _save(ai_client, "bare life note", category="Life")

    counted = tools.execute_tool(session, "count_notes", {"untagged": True, "category": "Work"})
    assert counted["count"] == 1
    assert counted["category"] == "Work"


def test_count_notes_takes_a_since_window(ai_client, session):
    _save(ai_client, "recent", category="Work")
    counted = tools.execute_tool(session, "count_notes", {"since": "7"})
    assert counted["count"] == 1
    assert "last 7 days" in counted["label"]


def test_undo_of_a_change_to_several_notes_runs_through_execute(ai_client):
    """`tag_note` on two notes answers with a `{"tool": "batch", "steps": [...]}`
    undo. The Undo button posts it to /chat/tools/execute, which knew no tool
    called "batch" and answered 404, so a multi-note change could not be undone."""
    first = _save(ai_client, "pack the tent")
    second = _save(ai_client, "buy gas canisters")
    done = ai_client.post(
        "/chat/tools/execute",
        json=call("tag_note", {"note_ids": [first["id"], second["id"]], "add": ["trip"]}),
    ).json()
    undo = done["undo"]
    assert undo["tool"] == "batch" and len(undo["steps"]) == 2

    response = ai_client.post("/chat/tools/execute", json={"name": undo["tool"], "steps": undo["steps"], "sig": undo["sig"]})
    assert response.status_code == 200, response.text
    tags = {e["id"]: e.get("tags") or [] for e in ai_client.get("/entries").json()}
    assert "trip" not in tags[first["id"]] and "trip" not in tags[second["id"]]

    # A batch only carries registry tools, never another batch.
    nested = ai_client.post("/chat/tools/execute", json=call("batch", None, [{"tool": "batch", "steps": []}]))
    assert nested.status_code == 404


def test_set_reminder_offers_and_keeps_a_repeat(ai_client, session):
    """Review 5834144051 item 3: planners pass `recurring`; the model can too."""
    from tessellate.ai import tool_say
    from tessellate.ai.tools.tool_table import TOOLS

    prop = TOOLS["set_reminder"].parameters["properties"]["recurring"]
    #: The presets, and since 2026-12-22 a rule too: "every monday and thursday" fits no preset.
    assert all(word in prop["description"] for word in ("none", "daily", "weekly", "monthly", "FREQ=WEEKLY;BYDAY="))
    args = {"text": "water the plants", "due_at": "2030-01-02T09:00", "recurring": "weekly"}
    made = tools.execute_tool(session, "set_reminder", args)
    assert session.get(Reminder, made["id"]).recurring == "weekly"
    #: Said in words, since a rule's own name ("FREQ=WEEKLY;BYDAY=MO,TH") is none.
    assert "then every week" in made["label"]
    assert "every week" in tool_say.say("set_reminder", made, args)["text"]
    plain = tools.execute_tool(session, "set_reminder", {"text": "other", "due_at": "2030-01-03T09:00"})
    assert session.get(Reminder, plain["id"]).recurring == "none" and "then every" not in plain["label"]


def test_list_notes_names_the_categories_when_the_one_asked_for_does_not_exist(ai_client, session):
    """B69, measured on a 1.5B model: it asked for `category: "notes"`, got an
    empty list with no reason, and gave up on a notebook that had eight loose
    ends. An empty list caused by a name that is not a category says so and
    names the ones that exist, like the category tools do."""
    _save(ai_client, "bare note", category="Work")
    _save(ai_client, "other note", category="Life")

    listed = tools.execute_tool(session, "list_notes", {"category": "notes"})
    assert listed["total_matching"] == 0
    assert "no category called" in listed["note_to_model"].lower()
    assert "Work" in listed["note_to_model"] and "Life" in listed["note_to_model"]

    # A real category with nothing in it, and a real one with notes, say nothing.
    assert "note_to_model" not in tools.execute_tool(session, "list_notes", {"category": "Work"})
