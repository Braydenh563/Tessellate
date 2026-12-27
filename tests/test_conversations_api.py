"""Source text: one test reads the chat scripts, because a reopened answer redraws its chart in a browser (the sweep measures it). Conversations: lifecycle, turns, retitling, personas.

(The embedding status-pill tests that used to live here moved to
test_models_api.py: same domain as the rest of /models/status's
coverage.)"""

from __future__ import annotations

from tessellate.ai import librarian


def _save(client, content, **extra):
    response = client.post("/entries", json={"content": content, **extra})
    assert response.status_code == 201
    return response.json()


# --- conversations ----------------------------------------------------------------


def test_conversation_lifecycle(client):
    created = client.post(
        "/conversations",
        json={"question": "what jokes have I saved?", "answer": "A scarecrow one."},
    ).json()
    assert created["title"].startswith("what jokes")
    assert created["turns"] == 1

    client.post(
        f"/conversations/{created['id']}/turns",
        json={"question": "any more?", "answer": "No.", "thinking": "hmm"},
    )
    full = client.get(f"/conversations/{created['id']}").json()
    assert full["turns"] == 2
    assert full["messages"][2]["content"] == "any more?"
    assert full["messages"][3]["thinking"] == "hmm"

    client.put(f"/conversations/{created['id']}", json={"title": "Joke hunt"})
    assert client.get("/conversations").json()[0]["title"] == "Joke hunt"

    client.delete(f"/conversations/{created['id']}")
    assert client.get("/conversations").json() == []


def test_browsing_conversations_sees_as_many_as_searching_does(client):
    """The no-search-term branch capped at 50 while the with-term branch
    capped at 200: browsing without typing a search saw fewer chats than
    searching for one did, with no way to reach the rest either way."""
    for i in range(60):
        client.post("/conversations", json={"question": f"q{i}", "answer": "a"})
    assert len(client.get("/conversations").json()) == 60


def test_retitle_uses_ai(ai_client, fake_ollama):
    created = ai_client.post(
        "/conversations", json={"question": "what jokes have I saved?", "answer": "A few."}
    ).json()
    fake_ollama.librarian_reply = "Saved jokes"
    named = ai_client.post(f"/conversations/{created['id']}/retitle").json()
    assert named["title"] == "Saved jokes"
    assert named["ai_named"] is True


def test_retitle_is_sentence_cased(ai_client, fake_ollama):
    created = ai_client.post(
        "/conversations", json={"question": "any jokes?", "answer": "One."}
    ).json()
    fake_ollama.librarian_reply = "saved jokes"
    named = ai_client.post(f"/conversations/{created['id']}/retitle").json()
    assert named["title"] == "Saved jokes"


def test_retitle_stays_plain_with_an_active_persona(ai_client, fake_ollama):
    # Intent moved: titles used to take the active persona's voice; the
    # owner, 2026-12-07: "personas should not affect ... edits, or rewrites
    # unless the user requests them in a specific persona" (`persona_scope`).
    ai_client.put(
        "/preferences",
        json={
            "personas": [{"name": "Pirate", "prompt": "You are a pirate captain."}],
            "active_persona": "Pirate",
        },
    )
    created = ai_client.post(
        "/conversations", json={"question": "where is the treasure?", "answer": "Here."}
    ).json()
    fake_ollama.librarian_reply = "Treasure hunt"
    named = ai_client.post(f"/conversations/{created['id']}/retitle").json()
    system = fake_ollama.chat_calls[-1][0]["content"]
    assert "pirate captain" not in system.lower()
    assert named["title"] == "Treasure hunt"


def test_retitle_falls_back_without_ai(ai_client, fake_ollama):
    created = ai_client.post(
        "/conversations", json={"question": "how do I bake bread?", "answer": "Slowly."}
    ).json()
    fake_ollama.running = False
    named = ai_client.post(f"/conversations/{created['id']}/retitle").json()
    assert named["ai_named"] is False
    assert named["title"].startswith("how do I bake bread")


def test_retitle_rejects_a_rambling_title(ai_client, fake_ollama):
    created = ai_client.post(
        "/conversations", json={"question": "tell me about pasta", "answer": "Sure."}
    ).json()
    fake_ollama.librarian_reply = (
        "Of course! Here is a great title for this particular conversation about food."
    )
    named = ai_client.post(f"/conversations/{created['id']}/retitle").json()
    assert named["ai_named"] is False
    assert named["title"].startswith("tell me about pasta")


def test_delete_conversation_turn(client):
    created = client.post(
        "/conversations",
        json={"question": "first?", "answer": "one"},
    ).json()
    client.post(
        f"/conversations/{created['id']}/turns",
        json={"question": "second?", "answer": "two"},
    )
    client.post(
        f"/conversations/{created['id']}/turns",
        json={"question": "third?", "answer": "three"},
    )

    # Drop the middle exchange (turn index 1).
    summary = client.delete(f"/conversations/{created['id']}/turns/1").json()
    assert summary["turns"] == 2

    full = client.get(f"/conversations/{created['id']}").json()
    contents = [m["content"] for m in full["messages"]]
    assert contents == ["first?", "one", "third?", "three"]

    # Out-of-range index is a clean 404, not a crash. The request is made
    # outside the assert so it still runs under `python -O`.
    missing = client.delete(f"/conversations/{created['id']}/turns/9")
    assert missing.status_code == 404


def test_conversation_persists_tool_chips(client):
    """Tool-activity chips are saved on the turn so they survive a reload."""
    created = client.post(
        "/conversations",
        json={
            "question": "tidy my tags",
            "answer": "Done.",
            "tools": [{"label": "Merged 2 tags", "ok": True}],
        },
    ).json()
    full = client.get(f"/conversations/{created['id']}").json()
    assert full["messages"][1]["tools"][0]["label"] == "Merged 2 tags"
    assert full["messages"][1]["tools"][0]["ok"] is True


def test_conversation_persists_which_mode_answered(client):
    """ROADMAP §89.4: a saved turn remembers whether Ask or Request answered
    it, so a conversation that spans mode switches shows the right label on
    reload instead of whatever the live toggle happens to show now."""
    created = client.post(
        "/conversations",
        json={"question": "search my notes", "answer": "Found 3.", "used_tools": False},
    ).json()
    client.post(
        f"/conversations/{created['id']}/turns",
        json={"question": "tag them all urgent", "answer": "Done.", "used_tools": True},
    )
    full = client.get(f"/conversations/{created['id']}").json()
    assistants = [m for m in full["messages"] if m["role"] == "assistant"]
    assert assistants[0]["used_tools"] is False
    assert assistants[1]["used_tools"] is True


def test_conversation_omits_used_tools_when_not_sent(client):
    """Older/unset turns get no key at all, not a misleading False."""
    created = client.post(
        "/conversations", json={"question": "hi", "answer": "hello"}
    ).json()
    full = client.get(f"/conversations/{created['id']}").json()
    assistant = [m for m in full["messages"] if m["role"] == "assistant"][0]
    assert "used_tools" not in assistant


def test_replace_last_turn_swaps_answer_in_place(client):
    """Regenerate replaces the last answer instead of appending a new one."""
    created = client.post(
        "/conversations",
        json={"question": "sum up my week", "answer": "first take"},
    ).json()
    cid = created["id"]
    client.post(f"/conversations/{cid}/turns", json={"question": "again", "answer": "v1"})

    resp = client.put(
        f"/conversations/{cid}/turns/last",
        json={"question": "again", "answer": "v2 (better)"},
    )
    assert resp.status_code == 200
    full = client.get(f"/conversations/{cid}").json()
    assert full["turns"] == 2  # not 3: the last pair was replaced, not added
    assert full["messages"][-1]["content"] == "v2 (better)"


def test_delete_turn_removes_one_exchange(client):
    created = client.post(
        "/conversations",
        json={"question": "q1", "answer": "a1"},
    ).json()
    cid = created["id"]
    client.post(f"/conversations/{cid}/turns", json={"question": "q2", "answer": "a2"})

    # Delete the first exchange (index 0): the second should remain and shift up.
    resp = client.delete(f"/conversations/{cid}/turns/0")
    assert resp.status_code == 200
    full = client.get(f"/conversations/{cid}").json()
    assert full["turns"] == 1
    assert full["messages"][0]["content"] == "q2"

    # Deleting the last remaining exchange removes the whole conversation.
    resp = client.delete(f"/conversations/{cid}/turns/0")
    assert resp.json().get("conversation_deleted") is True
    assert client.get("/conversations").json() == []


def _three(client):
    cid = client.post("/conversations", json={"question": "q0", "answer": "a0"}).json()["id"]
    for n in (1, 2):
        client.post(f"/conversations/{cid}/turns", json={"question": f"q{n}", "answer": f"a{n}"})
    return cid


def _said(client, cid):
    return [m["content"] for m in client.get(f"/conversations/{cid}").json()["messages"]]


def test_a_window_behind_deletes_the_turn_it_names(client):
    """L-general-10101: another window deleted q0, and Delete on q1 here (turn 1 as drawn) took out q2."""
    cid = _three(client)
    client.delete(f"/conversations/{cid}/turns/0")
    gone = client.request("DELETE", f"/conversations/{cid}/turns/1", json={"question": "q1"}).json()
    assert gone["turn"] == 0 and [m["content"] for m in gone["removed"]] == ["q1", "a1"]
    assert _said(client, cid) == ["q2", "a2"]


def test_a_turn_that_is_not_there_any_more_is_refused(client):
    cid = _three(client)
    client.delete(f"/conversations/{cid}/turns/1")
    base = f"/conversations/{cid}"
    delete = client.request("DELETE", f"{base}/turns/1", json={"question": "q1"})
    answer = client.put(f"{base}/turns/1/answer", json={"content": "mine", "question": "q1"})
    cut = client.post(f"{base}/truncate", json={"from_turn": 1, "question": "q1"})
    assert [r.status_code for r in (delete, answer, cut)] == [409, 409, 409]
    assert _said(client, cid) == ["q0", "a0", "q2", "a2"]


def test_an_edit_and_a_cut_find_their_turn_where_it_now_stands(client):
    cid = _three(client)
    client.delete(f"/conversations/{cid}/turns/0")
    base = f"/conversations/{cid}"
    edit = client.put(f"{base}/turns/1/answer", json={"content": "mine", "question": "q1"}).json()
    assert edit["edited_turn"] == 0
    # Regenerate on q1 keeps q1 and cuts what follows it.
    cut = client.post(f"{base}/truncate", json={"from_turn": 2, "turn": 1, "question": "q1"}).json()
    assert cut["from_turn"] == 1 and _said(client, cid) == ["q1", "mine"]


def test_deleted_turn_comes_back_in_place(client):
    """Undo for a deleted message (CHAT_PLAN 8 row 5): the DELETE answers with
    the pair it removed, and the restore route puts it back at its index."""
    cid = client.post("/conversations", json={"question": "q1", "answer": "a1"}).json()["id"]
    for n in (2, 3):
        client.post(f"/conversations/{cid}/turns", json={"question": f"q{n}", "answer": f"a{n}"})
    gone = client.delete(f"/conversations/{cid}/turns/1").json()
    assert [m["content"] for m in gone["removed"]] == ["q2", "a2"]
    back = client.post(f"/conversations/{cid}/turns/1/restore", json={"messages": gone["removed"]})
    assert back.status_code == 200
    full = client.get(f"/conversations/{cid}").json()
    assert [m["content"] for m in full["messages"]] == ["q1", "a1", "q2", "a2", "q3", "a3"]
    # Past the end is refused rather than appended somewhere it never was.
    past = client.post(f"/conversations/{cid}/turns/9/restore", json={"messages": gone["removed"]})
    assert past.status_code == 404
    bad = client.post(f"/conversations/{cid}/turns/0/restore", json={"messages": [{"role": "system", "content": "x"}]})
    assert bad.status_code == 422


def test_last_turn_delete_answers_with_the_row(client):
    """Deleting the only turn deletes the chat, so its DELETE carries the row
    for `POST /conversations/restore`, as the chat's own Delete does."""
    cid = client.post("/conversations", json={"question": "q1", "answer": "a1"}).json()["id"]
    gone = client.delete(f"/conversations/{cid}/turns/0").json()
    assert gone["conversation_deleted"] is True and gone["restore"]["id"] == cid
    restored = client.post("/conversations/restore", json=gone["restore"])
    assert restored.status_code == 201
    full = client.get(f"/conversations/{cid}").json()
    assert full["turns"] == 1


# --- personas ---------------------------------------------------------------------


def test_build_messages_keeps_grounding_with_persona(app_state):
    messages = librarian.build_messages(
        "q?", [{"content": "n", "category": "c"}], persona_prompt="You are a pirate."
    )
    system = messages[0]["content"]
    assert system.startswith("You are a pirate.")
    assert "ONLY the notes provided" in system  # grounding survives any persona


def test_chat_uses_selected_persona(ai_client, fake_ollama):
    _save(ai_client, "a funny scarecrow joke")
    ai_client.put(
        "/preferences",
        json={"personas": [{"name": "Pirate", "prompt": "You are a pirate captain."}]},
    )

    ai_client.post("/chat", json={"question": "any jokes?", "persona": "Pirate"})
    assert "pirate captain" in fake_ollama.chat_calls[-1][0]["content"].lower()

    # Built-ins work too, and unknown names fall back to the default.
    ai_client.post("/chat", json={"question": "any jokes?", "persona": "Coach"})
    assert "coach" in fake_ollama.chat_calls[-1][0]["content"].lower()
    ai_client.post("/chat", json={"question": "any jokes?", "persona": "Ghost"})
    assert "librarian" in fake_ollama.chat_calls[-1][0]["content"].lower()


def test_edited_builtin_persona_overrides_and_resets(ai_client, fake_ollama):
    _save(ai_client, "a funny scarecrow joke")
    # Editing a built-in stores an override under the same name…
    ai_client.put(
        "/preferences",
        json={"personas": [{"name": "Librarian", "prompt": "You are a grumpy archivist."}]},
    )
    ai_client.post("/chat", json={"question": "any jokes?", "persona": "Librarian"})
    assert "grumpy archivist" in fake_ollama.chat_calls[-1][0]["content"].lower()

    # …and removing the override resets to the default prompt.
    ai_client.put("/preferences", json={"personas": []})
    ai_client.post("/chat", json={"question": "any jokes?", "persona": "Librarian"})
    # The built-in's own text, which is `librarian.DEFAULT_PERSONA` and now
    # carries the app's name (INBOX 225): asserted through the constant so a
    # rename of the assistant is not a broken test in an unrelated file.
    assert librarian.DEFAULT_PERSONA.lower() in fake_ollama.chat_calls[-1][0]["content"].lower()


def test_active_persona_preference_is_default(ai_client, fake_ollama):
    _save(ai_client, "a funny scarecrow joke")
    ai_client.put(
        "/preferences",
        json={
            "personas": [{"name": "Robot", "prompt": "You are a terse robot."}],
            "active_persona": "Robot",
        },
    )
    ai_client.post("/chat", json={"question": "any jokes?"})  # no persona sent
    assert "terse robot" in fake_ollama.chat_calls[-1][0]["content"].lower()


def test_truncate_drops_a_turn_and_everything_after_it(client):
    """Editing a question must clear the replies to the old wording."""
    created = client.post(
        "/conversations", json={"question": "q1", "answer": "a1"}
    ).json()
    cid = created["id"]
    client.post(f"/conversations/{cid}/turns", json={"question": "q2", "answer": "a2"})
    client.post(f"/conversations/{cid}/turns", json={"question": "q3", "answer": "a3"})

    result = client.post(f"/conversations/{cid}/truncate", json={"from_turn": 1}).json()
    assert result["removed"] == 2
    assert result["conversation_deleted"] is False

    full = client.get(f"/conversations/{cid}").json()
    assert [m["content"] for m in full["messages"]] == ["q1", "a1"]


def test_truncating_from_the_first_turn_removes_the_conversation(client):
    created = client.post(
        "/conversations", json={"question": "only", "answer": "one"}
    ).json()
    result = client.post(
        f"/conversations/{created['id']}/truncate", json={"from_turn": 0}
    ).json()
    assert result["conversation_deleted"] is True
    assert client.get("/conversations").json() == []


def test_truncating_past_the_end_changes_nothing(client):
    created = client.post("/conversations", json={"question": "q", "answer": "a"}).json()
    result = client.post(
        f"/conversations/{created['id']}/truncate", json={"from_turn": 9}
    ).json()
    assert result["removed"] == 0
    full = client.get(f"/conversations/{created['id']}").json()
    assert len(full["messages"]) == 2


def test_a_turn_can_record_the_agent_run_step_by_step(client):
    """The chat shows the agent's work as an ordered timeline, so reopening a
    conversation has to reproduce that order rather than a flattened summary.

    Steps live alongside the existing answer/thinking/tools fields rather than
    replacing them, so a chat saved before steps existed still renders.
    """
    steps = [
        {"kind": "thinking", "text": "I should look this up."},
        {"kind": "tool", "label": "ph:magnifying-glass Searched notes", "ok": True},
        {"kind": "answer", "text": "You have three notes about it."},
    ]
    created = client.post(
        "/conversations",
        json={
            "question": "what do I know?",
            "answer": "You have three notes about it.",
            "thinking": "I should look this up.",
            "tools": [{"label": "ph:magnifying-glass Searched notes", "ok": True}],
            "steps": steps,
        },
    ).json()

    messages = client.get(f"/conversations/{created['id']}").json()["messages"]
    assistant = messages[1]
    assert assistant["steps"] == steps
    # The flattened fields stay, so nothing that reads them breaks.
    assert assistant["content"] == "You have three notes about it."
    assert assistant["tools"] == [{"label": "ph:magnifying-glass Searched notes", "ok": True}]


def test_a_turn_without_steps_still_saves(client):
    """Older clients (and the plain non-agent path) send no steps at all."""
    created = client.post(
        "/conversations", json={"question": "hi", "answer": "hello"}
    ).json()
    assistant = client.get(f"/conversations/{created['id']}").json()["messages"][1]
    assert "steps" not in assistant


def test_a_chat_past_the_page_is_still_reachable_and_findable(client):
    """**The old cap made an old chat unreachable, and unsearchable too.**

    `list_conversations` was a flat `.limit(200)` with no offset, and the
    search filtered *after* it: the post-filter ran over the 200 most recent
    rows, so a chat older than that could not be opened from the sidebar and
    could not be found by searching for its own words either. Same finding as
    INBOX 117 on documents, reminders and media, one list later.
    """
    from tessellate.api import routes_conversations

    size = routes_conversations.CONVERSATIONS_PAGE_SIZE
    oldest = client.post(
        "/conversations", json={"question": "zarquon the marmoset", "answer": "yes"}
    ).json()["id"]
    for index in range(size + 5):
        client.post("/conversations", json={"question": f"Chat {index}", "answer": "ok"})

    first = client.get("/conversations")
    assert len(first.json()) == size
    assert first.headers["X-Total-Count"] == str(size + 6)

    rest = client.get("/conversations", params={"offset": size})
    assert len(rest.json()) == 6
    seen = {c["id"] for c in first.json()} | {c["id"] for c in rest.json()}
    assert oldest in seen, "the oldest chat is past the first page and must still be listed"

    # And searchable: the word is only in the chat the first page does not hold.
    found = client.get("/conversations", params={"q": "zarquon"})
    assert [c["id"] for c in found.json()] == [oldest]
    assert found.headers["X-Total-Count"] == "1"


def test_a_search_pages_over_its_own_matches(client):
    """A searched page counts matches, not rows scanned: a caller paging a
    search must not loop past the end of its own results."""
    for index in range(5):
        client.post("/conversations", json={"question": f"marmoset {index}", "answer": "ok"})
    client.post("/conversations", json={"question": "something else", "answer": "ok"})

    page = client.get("/conversations", params={"q": "marmoset", "limit": 2})
    assert len(page.json()) == 2
    assert page.headers["X-Total-Count"] == "5"
    tail = client.get("/conversations", params={"q": "marmoset", "limit": 2, "offset": 4})
    assert len(tail.json()) == 1


def test_a_stopped_run_keeps_what_resume_needs(client):
    """The chat's Resume and Edit-step buttons survive reopening the chat.

    Reported: they "arent persistent and disappeared when I came back to the
    chat". They were drawn from the live stream's own variables, so the work a
    stopped run had already done was still there with nothing offering to
    carry on from it. The client saves the run's state on the turn and draws
    the same buttons from it on reopen, which is what this holds: the field is
    carried through the save and comes back on the assistant message.
    """
    state = {
        "skill": "Tidy the inbox",
        "skillInputs": {"tag": "unsorted"},
        "stopped": True,
        "stoppedAtStep": 2,
        "pausedForManual": False,
        "ranOutOfRounds": False,
        "hasTools": 3,
    }
    created = client.post(
        "/conversations",
        json={"question": "run it", "answer": "stopped early", "resume": state},
    )
    assert created.status_code == 201
    full = client.get(f"/conversations/{created.json()['id']}").json()
    assistant = [m for m in full["messages"] if m["role"] == "assistant"][0]
    assert assistant["resume"] == state


def test_an_ordinary_turn_carries_no_resume_field(client):
    """Nothing to resume to, nothing stored: the field is omitted rather than
    written as a row of nulls on every answer in the notebook."""
    created = client.post("/conversations", json={"question": "hello", "answer": "hi"})
    full = client.get(f"/conversations/{created.json()['id']}").json()
    assistant = [m for m in full["messages"] if m["role"] == "assistant"][0]
    assert "resume" not in assistant


# --- which persona wrote each reply -------------------------------------------


def test_each_reply_keeps_the_persona_that_wrote_it(client):
    """The owner: "if different personas are used in different chats for the
    chat messages the avatars need to persist for what persona was used."
    A conversation can switch persona between turns, so the name is stored
    per reply, the way `used_tools` is, never read off the picker on reopen."""
    created = client.post(
        "/conversations",
        json={"question": "sum up my week", "answer": "Busy.", "persona": "Coach"},
    ).json()
    client.post(
        f"/conversations/{created['id']}/turns",
        json={"question": "and the numbers?", "answer": "Twelve.", "persona": "Analyst"},
    )
    full = client.get(f"/conversations/{created['id']}").json()
    assistants = [m for m in full["messages"] if m["role"] == "assistant"]
    assert [m["persona"] for m in assistants] == ["Coach", "Analyst"]
    # The question half never carries one: the user is not a persona.
    assert all("persona" not in m for m in full["messages"] if m["role"] == "user")


def test_a_reply_saved_without_a_persona_has_no_key(client):
    """Older turns, and any client that does not send one, read as the default
    assistant (Atlas) on the page. No key rather than a guessed name: the
    server cannot know who wrote a reply it was never told about."""
    created = client.post("/conversations", json={"question": "hi", "answer": "hello"}).json()
    full = client.get(f"/conversations/{created['id']}").json()
    assert "persona" not in full["messages"][1]


def test_regenerating_a_reply_records_the_persona_that_rewrote_it(client):
    """Regenerate replaces the last pair; the new answer is the new persona's."""
    created = client.post(
        "/conversations", json={"question": "again", "answer": "v1", "persona": "Coach"}
    ).json()
    client.put(
        f"/conversations/{created['id']}/turns/last",
        json={"question": "again", "answer": "v2", "persona": "Analyst"},
    )
    full = client.get(f"/conversations/{created['id']}").json()
    assert full["messages"][-1]["persona"] == "Analyst"


def test_editing_a_reply_keeps_its_persona(client):
    """Editing the words of an answer does not change who wrote it."""
    created = client.post(
        "/conversations", json={"question": "q", "answer": "a", "persona": "Coach"}
    ).json()
    response = client.put(
        f"/conversations/{created['id']}/turns/0/answer", json={"content": "a, edited"}
    )
    assert response.status_code == 200
    full = client.get(f"/conversations/{created['id']}").json()
    assert full["messages"][1]["content"] == "a, edited"
    assert full["messages"][1]["persona"] == "Coach"


def test_a_forked_chat_keeps_each_replys_persona(client):
    """A fork copies the thread up to a turn; who wrote each reply goes too."""
    created = client.post(
        "/conversations", json={"question": "q", "answer": "a", "persona": "Coach"}
    ).json()
    client.post(
        f"/conversations/{created['id']}/turns",
        json={"question": "q2", "answer": "a2", "persona": "Analyst"},
    )
    fork = client.post(f"/conversations/{created['id']}/fork", json={"up_to": 1})
    assert fork.status_code == 201
    full = client.get(f"/conversations/{fork.json()['id']}").json()
    assert [m.get("persona") for m in full["messages"] if m["role"] == "assistant"] == [
        "Coach",
        "Analyst",
    ]


def test_a_persona_name_is_bounded_and_trimmed(client):
    """A name, not a prompt: a client posting a paragraph is refused, and a
    blank one is the same as none."""
    too_long = client.post(
        "/conversations", json={"question": "q", "answer": "a", "persona": "x" * 200}
    )
    assert too_long.status_code == 422
    created = client.post(
        "/conversations", json={"question": "q", "answer": "a", "persona": "  Coach  "}
    ).json()
    blank = client.post(
        f"/conversations/{created['id']}/turns",
        json={"question": "q2", "answer": "a2", "persona": "   "},
    )
    assert blank.status_code == 200
    full = client.get(f"/conversations/{created['id']}").json()
    assert full["messages"][1]["persona"] == "Coach"
    assert "persona" not in full["messages"][3]


def test_a_stray_trailing_backslash_never_reaches_a_chat_title():
    from tessellate.api import routes_conversations as rc
    from tessellate.core import first_line

    assert first_line.question_title("what is there about a gaming mouse?\\") == "what is there about a gaming mouse?"
    assert first_line.question_title("  two\n lines  ") == "two lines"
    assert rc._clean_title("Gaming mouse\\") == "Gaming mouse"
    assert len(first_line.question_title("word " * 40)) <= 60


def test_a_reply_keeps_who_wrote_it_and_why_for_a_reload(client):
    """INBOX 1693 (b): a composed greeting drew a Composer badge, a Why trail and
    its timing live, and the reopened chat showed text only. Both facts ride
    with the reply, so the page draws what the live answer drew."""
    body = {
        "question": "hey! whatcha doing??",
        "answer": "Good night. Most recently you wrote [The note](#/notes/1).",
        "elapsed_ms": 1500,
        "by": {"composed": False, "model": ""},
        "why": ["Read the question", "Answered from the app"],
    }
    created = client.post("/conversations", json=body).json()
    client.post(f"/conversations/{created['id']}/turns", json={**body, "question": "again"})
    full = client.get(f"/conversations/{created['id']}").json()
    for reply in [m for m in full["messages"] if m["role"] == "assistant"]:
        assert reply["by"] == {"composed": False, "model": ""}
        assert reply["why"] == ["Read the question", "Answered from the app"]
        assert reply["elapsed_ms"] == 1500


def test_a_reply_without_them_has_neither_key(client):
    created = client.post("/conversations", json={"question": "hi", "answer": "hello"}).json()
    reply = client.get(f"/conversations/{created['id']}").json()["messages"][1]
    assert "by" not in reply and "why" not in reply


def test_chat_turn_keeps_its_chart_for_reopening(client):
    """L-chat-380: the bar of counts a Chat answer drew is saved with the turn, rebuilt from primitives."""
    chart = {"title": "Notes per week", "kind": "bar", "by": "week", "total": 5, "evil": "x",
             "rows": [{"label": "W1", "value": 2, "x": 1}, {"label": "W2", "value": 3}, {"label": "bad", "value": "z"}]}
    created = client.post("/conversations", json={"question": "what did I write?", "answer": "Five notes.", "chart": chart}).json()
    saved = client.get(f"/conversations/{created['id']}").json()["messages"][1]["chart"]
    assert saved == {"title": "Notes per week", "kind": "bar", "by": "week", "total": 5,
                     "rows": [{"label": "W1", "value": 2}, {"label": "W2", "value": 3}]}
    strip = {"type": "panel", "panel": "timeline", "by": "week", "title": "Notes per week", "points": [1, 2], "labels": ["a", "b"], "from": "1 Dec", "to": "7 Dec", "x": 1}
    bad = {"type": "panel", "panel": "timeline", "points": ["z"], "labels": []}
    made = client.post("/conversations", json={"question": "this week?", "answer": "Two.", "panels": [strip, bad, {"panel": "calculator"}]}).json()
    assert client.get(f"/conversations/{made['id']}").json()["messages"][1]["panels"] == [{k: v for k, v in strip.items() if k != "x"}]
    plain = client.post("/conversations", json={"question": "hi", "answer": "Hello."}).json()
    assert "chart" not in client.get(f"/conversations/{plain['id']}").json()["messages"][1]


def test_chat_reload_and_live_path_draw_the_chart_with_one_recipe():
    """Source text: the page draws in a browser, so the wiring is read from the script text (sweep: chart svg 806x220 live and reopened)."""
    from tests._app_js import app_js_text

    js = app_js_text()
    assert "(t.panels ||= []).push(event)" in js and "panels: t.panels || null" in js
    assert "drawAnswerPanels(handles.timeline.holder, message.panels)" in js
    assert "t.chart = event.chart" in js and "chart: t.chart || null" in js
    assert "if (message.chart) ensureModule(\"askHistory\").then(() => drawAskChart.inChat(handles.timeline.holder, message.chart))" in js


def test_regenerating_in_a_window_behind_keeps_the_turns_asked_since(client):
    """Two windows on one chat: A asks a second question, B (still showing one) asks the first again.
    B's `turns/last` wrote its new answer over A's turn, which was then nowhere."""
    made = client.post("/conversations", json={"question": "first question", "answer": "v1"}).json()
    client.post(f"/conversations/{made['id']}/turns", json={"question": "asked in the other window", "answer": "theirs"})
    client.put(f"/conversations/{made['id']}/turns/last", json={"question": "first question", "answer": "v2"})
    said = [m["content"] for m in client.get(f"/conversations/{made['id']}").json()["messages"]]
    assert said == ["first question", "v2", "asked in the other window", "theirs"]
