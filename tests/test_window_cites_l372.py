"""L-chat-372: a window answer that links notes cites them, the hidden ones too."""

from __future__ import annotations

from tests.test_composer_more_chip_l368 import Q, _seed
from tests.test_composer_route_688 import _ask


def test_a_window_answer_cites_every_note_it_found(client, session):
    _seed(session)
    out = _ask(client, Q, use_tools=False, notes_only=True, answer_from="notes")
    #: Counts to twelve are words (deep audit 1212 composer row 22).
    assert "three more" in out["text"].lower(), out["text"]
    grounding = out.get("grounding") or []
    assert len(grounding) == 1, out.keys()
    cited = {row["note_id"] for row in grounding[0]["sentences"]}
    #: Eight listed and the three behind "3 more are not shown".
    assert len(cited) == 11, cited
    assert grounding[0]["support"]["by_model"] is False


def test_an_answer_with_nothing_found_cites_nothing(client, session):
    _seed(session, n=0)
    out = _ask(client, Q, use_tools=False, notes_only=True, answer_from="notes")
    assert not out.get("grounding"), out["text"]


def test_a_recall_list_cut_short_cites_the_notes_it_did_not_list(client, session):
    """The composer's own recall ("what did I write today") says "And three more": those three are sources too."""
    from tessellate.entry import manager

    for i in range(11):
        manager.create_entry(session, f"# Mossy care {i}\n\nMossy needs misting on day {i}.")
    session.commit()
    out = _ask(client, "what did I write today", use_tools=False)
    assert "three more" in out["text"], out["text"]
    rows = out["grounding"][0]["sentences"]
    assert len({row["note_id"] for row in rows}) == 11, rows



def test_one_note_left_over_is_said_in_the_singular(client, session):
    """Deep audit 1212 composer row 22: "1 more are not shown."."""
    from tests.test_composer_more_chip_l368 import _seed as seed_n

    seed_n(session, n=9)
    for seed in range(6):
        text = _ask(client, Q + " " * seed, use_tools=False, notes_only=True, answer_from="notes")["text"]
        assert "one more" in text.lower(), text
        assert "1 more" not in text and "more are" not in text, text
