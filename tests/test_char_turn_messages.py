"""Characterisation of routes_conversations._turn_messages (complexity seed L-world-class-916): which fields the
saved assistant message carries for each kind of turn, and the stamps, at a fixed clock."""

from __future__ import annotations

import pytest

from tessellate.api.routes_conversations import TurnBody, _turn_messages
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _turn(**extra):
    return TurnBody(question="q", answer="a", **extra)


def _saved(**extra):
    return _turn_messages(_turn(**extra))


def test_a_bare_turn_has_the_four_base_keys_and_the_stamps():
    user, assistant = _saved()
    assert user["role"] == "user" and user["content"] == "q"
    assert assistant == {"role": "assistant", "content": "a", "thinking": None, "at": SUITE_NOW.isoformat()}


def test_the_question_is_stamped_back_by_the_clients_elapsed_time_clamped():
    user, assistant = _saved(elapsed_ms=5000)
    assert assistant["elapsed_ms"] == 5000
    assert user["at"] == "2026-08-01T11:59:55+00:00"
    assert _saved(elapsed_ms=-9)[1]["elapsed_ms"] == -9 and _saved(elapsed_ms=-9)[0]["at"] == SUITE_NOW.isoformat()
    assert _saved(elapsed_ms=10**12)[0]["at"] == "2026-07-31T12:00:00+00:00"
    assert _saved(elapsed_ms=0)[1]["elapsed_ms"] == 0


def test_the_optional_lists_are_kept_only_when_set():
    _, a = _saved(tools=[{"label": "x", "ok": True}], tokens=7, stats={"k": 1}, steps=[{"a": 1}], stopped=True)
    assert a["tools"] == [{"label": "x", "ok": True}] and a["tokens"] == 7 and a["stats"] == {"k": 1}
    assert a["steps"] == [{"a": 1}] and a["stopped"] is True
    _, bare = _saved(tools=[], tokens=0)
    assert "tools" not in bare and "tokens" not in bare


def test_the_search_results_bring_their_companions():
    _, a = _saved(raw_results=[{"id": 1}], search_mode="hybrid")
    assert (a["raw_results"], a["search_mode"], a["match_info"], a["connected_ids"]) == ([{"id": 1}], "hybrid", {}, [])
    _, b = _saved(raw_results=[{"id": 1}], match_info={"m": 1}, connected_ids=[3])
    assert b["match_info"] == {"m": 1} and b["connected_ids"] == [3] and b["search_mode"] is None
    assert "search_mode" not in _saved(search_mode="x")[1]


def test_pictures_keep_only_media_urls_clipped():
    url = "/media/" + "p" * 400
    _, a = _saved(picture_alts={url: "w" * 300, "http://evil/x": "no", "/media/b": "5"})
    assert a["picture_alts"] == {url[:300]: "w" * 160, "/media/b": "5"}
    _, b = _saved(picture_sizes={"/media/a": [10, 20, 30], "/media/b": [1], "/x/c": [1, 2], "/media/d": [3, 4]})
    assert b["picture_sizes"] == {"/media/a": [10, 20], "/media/d": [3, 4]}
    assert "picture_alts" not in _saved(picture_alts={})[1]


def test_grounding_brings_a_support_count():
    rows = [{"note_id": 1, "kind": "note", "said": "quoted", "sentence": "Orion says this."}]
    _, a = _saved(sentence_grounding=rows)
    assert a["sentence_grounding"] == rows and "support" in a


def test_used_tools_persona_and_by():
    _, a = _saved(used_tools=False, persona="  Wise  ", by={"composed": 1, "model": "m" * 200})
    assert a["used_tools"] is False and a["persona"] == "Wise"
    assert a["by"] == {"composed": True, "model": "m" * 120}
    _, b = _saved(used_tools=None, persona="   ", by={})
    assert "used_tools" not in b and "persona" not in b and "by" not in b
