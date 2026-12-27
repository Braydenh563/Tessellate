"""L-chat-1105 composer battery: each row's ask, asked of the 46-note owner notebook (`tests/_owner_asks.py`), model off, fixed clock."""

from __future__ import annotations

from tessellate.ai import cite_marks
from tests import _ask_set, _owner_asks
from tests._clock import pin_clock


def _ask(client, session, monkeypatch, *asks: str) -> list[str]:
    from tessellate.entry import manager

    pin_clock(monkeypatch, _owner_asks.NOW)
    for note in _owner_asks.NOTES:
        manager.create_entry(session, note)
    session.commit()
    history, out = [], []
    for ask in asks:
        got = _ask_set._ask(client, ask, history[-4:])
        history.append({"question": ask, "answer": got["text"]})
        out.append(got["text"])
    return out


def test_a_who_answer_leads_with_who_and_not_a_fragment_list_l1893_l1660(client, session, monkeypatch):
    tom, jess, landlord = _ask(client, session, monkeypatch, "who is Tom?", "what do I know about Jess", "who is my landlord")
    assert "owes you 50" in tom.split("\n")[0], tom
    assert "Named beside" not in jess and "Named beside" not in landlord
    #: Moved from the base: a named note is now a link to it (the CHANGELOG line "an answer names the note it speaks of").
    assert landlord.split("\n")[0].count(":") == 1 and "comes up once in your Landlord note:" in cite_marks.plain(landlord), landlord


def test_a_pay_follow_on_reads_the_rate_and_a_chatty_hello_quotes_no_note_l1893(client, session, monkeypatch):
    work, pay = _ask(client, session, monkeypatch, "where do I work", "and the pay?")
    assert "29.50" in pay.split("\n")[0], pay
    hello = _ask(client, session, monkeypatch, "hey! whatcha doing??")[0]
    assert "](#/notes/" not in hello and "“" not in hello, hello


def test_a_recent_notes_ask_lists_notes_not_the_guide_l1664(client, session, monkeypatch):
    said = _ask(client, session, monkeypatch, "what are my recent notes")[0]
    assert "Guide" not in said and "Dashboard" not in said and "](#/notes/" in said, said


def _last_meta_records(client, ask: str) -> list:
    import json

    with client.stream("POST", "/chat/stream", json={"question": ask, "history": []}) as response:
        metas = [json.loads(line) for line in response.iter_lines() if line.strip() and '"meta"' in line]
    return [m for m in metas if m.get("type") == "meta"][-1].get("raw_results") or []


def test_a_no_match_answer_lists_no_matching_records_l1658(client, session, monkeypatch):
    _ask(client, session, monkeypatch)
    for ask in ("what do I know about sourdough", "what is the capital of France", "what can you answer"):
        assert _last_meta_records(client, ask) == [], ask


def test_a_savings_goal_and_a_pace_ask_read_the_figures_in_the_note_l1659(client, session, monkeypatch):
    goal, pace, slow = _ask(client, session, monkeypatch, "how far am I from my savings goal", "did I run faster last week", "did I run slower")
    assert goal.startswith("You are 3,800 short of your 10,000 savings goal, with 6,200 saved."), goal
    assert pace.startswith("Yes, your latest run was faster: 26 minutes for 5 km on 17 December, against 27 minutes"), pace
    assert slow.startswith("No, "), slow


def test_what_is_due_also_names_the_due_days_past_the_window_l1663(client, session, monkeypatch):
    due, wider = _ask(client, session, monkeypatch, "what is due", "what is due or dated")
    assert "**Due later**" in due and "Milo's vaccination is due on 20 February" in due and "Group assignment for ACC2100 is due 2 May" in due, due
    assert "Due later" not in wider, wider


def test_what_do_i_owe_leads_with_what_you_owe_l1667(client, session, monkeypatch):
    first = _ask(client, session, monkeypatch, "what do I owe")[-1]
    assert first.lstrip().lower().startswith("you owe priya 20"), first
    who = _ask(client, session, monkeypatch, "who owes me")[-1]
    assert who.lstrip().lower().startswith("tom owes you 50"), who


def test_a_note_is_found_by_its_opening_words_l1666(client, session, monkeypatch):
    from tessellate.entry import manager

    manager.create_entry(session, "Karen asked me to bring the cake on Friday for the team.")
    session.commit()
    got = _ask(client, session, monkeypatch, "what is the note that starts Karen asked me")[-1]
    assert got.startswith("That is") and "bring the cake" in got and "manager at the cafe" not in got.split("\n")[0], got


def test_oldest_note_about_golf_and_december_count_l1665(client, session, monkeypatch):
    oldest, december = _ask(client, session, monkeypatch, "what is the oldest note about golf", "list notes from December")
    assert "golf" in oldest.lower() and "Gift ideas" not in oldest, oldest
    assert "46 notes from December" in december, december


def test_a_why_ask_with_no_reason_says_so_l1668(client, session, monkeypatch):
    got = _ask(client, session, monkeypatch, "why did I book the car service")[-1]
    assert got.startswith("Car service is booked") and got.rstrip().endswith("Your notes do not say why."), got
