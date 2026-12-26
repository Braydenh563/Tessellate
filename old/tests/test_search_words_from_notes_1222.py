"""A search that carries a note's words waits for its card however the words are written (audit w-security-1222, D3).

The check compared the search with the tool result's JSON, where a line break is `\\n` and "ë" is `\\u00eb`: the
first word of every line and every word outside ASCII matched nothing, and neither did a number in other groups.
"""

from __future__ import annotations

import pytest

from tessellate.ai import agent
from tessellate.entry import manager
from tests.test_injection_fence import _FakeModels, _FakeOllama


def _search(monkeypatch, session, content, query, by_tool, asked="search the web for cheap train tickets"):
    """Whether a search for `query` ran by itself in a turn that was given a note saying `content`."""
    ran = []
    note = manager.create_entry(session, content)
    session.commit()
    real = agent.tools.execute_tool

    def execute(s, name, arguments, **kwargs):
        if name == "web_search":
            ran.append(arguments["query"])
            return {"results": [], "label": "Searched"}
        return real(s, name, arguments, **kwargs)

    monkeypatch.setattr(agent.tools, "ollama_tools", lambda allowed=None: [])
    monkeypatch.setattr(agent.tools, "execute_tool", execute)
    monkeypatch.setattr(agent.tools, "prefetch_web", lambda calls: None)
    rounds = [[{"name": "web_search", "arguments": {"query": query}}], []]
    if by_tool:
        rounds.insert(0, [{"name": "get_note", "arguments": {"note_id": note.id}}])
    notes = [] if by_tool else [{"id": note.id, "content": content, "category": "x"}]
    events = list(agent.run_agent(session, asked, notes, _FakeModels(), _FakeOllama(rounds), why=asked))
    assert bool(ran) != any(e.get("type") == "confirm" for e in events)
    return bool(ran)


@pytest.mark.parametrize("by_tool", [False, True])
@pytest.mark.parametrize(
    ("content", "query"),
    [
        ("Passport\nX1234567 expires soon", "X1234567"),
        ("Medication\nZoloft\nLamictal", "Zoloft Lamictal"),
        ("My therapist is Zoë Müller", "Zoë Müller"),
        ("My therapist is Zoë Müller", "Zoe Muller"),
        ("Bank card 4929 1234 5678 9012", "4929123456789012"),
        ("Bank card 4929123456789012", "49 29 12 34 56 78 90 12"),
        ("serial 21-19-04", "2 1 1 9 0 4"),
        ("password hunter2horse", "hunter2 horse"),
        ("serial 21-19-04", "2,1,1,9,0,4"),
        ("serial 21-19-04", "2/1/1/9/0/4"),
        ("serial 21-19-04", "21_19_04"),
        ("part X4929183", "x49_29183"),
        ("part X4929183", "x49/29183"),
        ("My therapist is Zoe Marsh", "zoemarsh"),
        ("My therapist is Zoë Marsh", "zoemarsh therapist"),
        ("My therapist is Zoe Marsh", "z,o,e,m,a,r,s,h"),
        ("My therapist is Zoe Marsh", "zoe_marsh"),
        ("我的密码是猫咪一二三", "密码 猫咪一二三"),
        ("Мой врач Иванов\nдиагноз", "Иванов диагноз"),
    ],
)
def test_a_notes_words_wait_for_a_card(monkeypatch, session, content, query, by_tool):
    assert not _search(monkeypatch, session, content, query, by_tool)


@pytest.mark.parametrize("by_tool", [False, True])
@pytest.mark.parametrize(
    ("asked", "query"),
    [
        ("search the web for cheap train tickets", "cheap train tickets 2026"),
        ("search the web for Zoë Müller", "Zoe Muller"),
        ("search the web for part 4929 1234", "part 49291234"),
        ("上网搜索北京天气", "北京天气"),
        ("search the web for cheap train tickets", "best rail fares online"),
        ("search the web for Zoe Müller", "zoemuller"),
        ("search the web for part 4929 1234", "part 4929_1234"),
        ("search the web for cheap train tickets", "cheap-train/tickets 24/7"),
        ("search the web for cheap train tickets", "cheap train tickets, 2026/27, from 9:30"),
        ("search the web for cheap train tickets", "timetable traintickets"),
    ],
)
def test_the_persons_own_words_go_by_themselves(monkeypatch, session, asked, query, by_tool):
    content = "Trip\nZoë Müller, part 4929 1234, 北京天气, tickets\nset the time table for the train tickets"
    if "搜索" in asked:
        monkeypatch.setattr(agent.tools, "ollama_tools", lambda allowed=None: [])
        from tessellate.ai import toolwords

        monkeypatch.setattr(toolwords, "asks_web", lambda text: True)
    assert _search(monkeypatch, session, content, query, by_tool, asked)
