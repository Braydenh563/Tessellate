"""What it learned about your writing (L-documents-2680): word preferences and answer style, with Add, more/less and Reset all."""

from __future__ import annotations

import importlib

import pytest

from tessellate.ai import adapt
from tessellate.core import deps
from tessellate.core.database import UserPreference

importlib.import_module("tessellate.ai.adapt_sources")  # registers the built-in sources


def _src(session, source_id):
    return next(s for s in adapt.overview(session)["sources"] if s["id"] == source_id)


def _weights():
    return deps.get_config().get_preference("word_tune", {})


def test_the_writing_group_is_words_then_style(session):
    group = [s["id"] for s in adapt.overview(session)["sources"] if s["group"] == "writing"]
    assert group == ["words", "style"]


def test_learned_words_say_which_way_and_offer_more_and_less(session):
    deps.get_config().set_preference("word_tune", {"meeting": 1.6, "very": -0.6, "top": 4})
    items = {i["id"]: i for i in _src(session, "words")["items"]}
    assert "more often" in items["meeting"]["why"] and "less often" in items["very"]["why"]
    assert items["meeting"]["more"] and items["meeting"]["less"]
    assert "more" not in items["top"]


def test_adjusting_a_word_moves_it_clamps_and_undoes(session):
    deps.get_config().set_preference("word_tune", {"meeting": 3.6, "very": 0.8})
    token = adapt.adjust(session, "words", "meeting", 1)
    assert _weights()["meeting"] == 4
    #: Was "the word is dropped". The row's stated intent moved (L-general-2790): "Suggest less often" must
    #: say less and keep the row, not put the word back to neutral and take the row away.
    adapt.adjust(session, "words", "very", -1)
    assert _weights()["very"] == -0.8
    adapt.undo(session, token)
    assert _weights()["meeting"] == 3.6


@pytest.mark.parametrize(("start", "step", "end"), [(0.8, -1, -0.8), (-0.8, 1, 0.8), (1.6, -1, 0.8), (0.82, -1, -0.8)])
def test_a_step_never_lands_on_neutral_so_the_row_stays(session, start, step, end):
    """A neutral weight is not kept, so the row would vanish under the button just pressed."""
    deps.get_config().set_preference("word_tune", {"very": start})
    adapt.adjust(session, "words", "very", step)
    assert _weights() == {"very": end}
    item = _src(session, "words")["items"][0]
    assert ("more often" if end > 0 else "less often") in item["why"]


def test_a_word_is_added_edited_removed_and_reset(session):
    adapt.add(session, "words", "Standup")
    assert _weights() == {"standup": 0.8}
    adapt.edit(session, "words", "standup", "retro")
    assert _weights() == {"retro": 0.8}
    adapt.remove(session, "words", "retro")
    assert _weights() == {}
    for bad in ("", "two words", "a/b", "x" * 41):
        with pytest.raises(adapt.Unsupported):
            adapt.add(session, "words", bad)
    adapt.add(session, "words", "retro")
    changed, token = adapt.reset(session, "words")
    assert changed == 1 and _weights() == {}
    adapt.undo(session, token)
    assert _weights() == {"retro": 0.8}


def _contents(session):
    return sorted(r.content for r in session.query(UserPreference))


def test_a_style_is_added_from_the_choices_and_replaces_its_opposite(session):
    values = [c["value"] for c in _src(session, "style")["choices"]]
    assert {"brief", "detailed", "formal", "friendly"} <= set(values)
    adapt.add(session, "style", "brief")
    token = adapt.add(session, "style", "detailed")
    session.commit()
    assert _contents(session) == ["Give detailed answers."]
    adapt.undo(session, token)
    session.commit()
    assert _contents(session) == ["Keep answers short."]
    with pytest.raises(adapt.Unsupported):
        adapt.add(session, "style", "nonsense")


def test_length_and_tone_step_along_their_ladders(session):
    adapt.add(session, "style", "brief")
    session.commit()
    item = _src(session, "style")["items"][0]
    assert item["more"] == "Longer answers" and "less" not in item
    token = adapt.adjust(session, "style", item["id"], 1)
    session.commit()
    assert _contents(session) == ["Use normal length answers."]
    adapt.adjust(session, "style", item["id"], 1)
    session.commit()
    assert _contents(session) == ["Give detailed answers."]
    adapt.undo(session, token)
    session.commit()
    assert _contents(session) == ["Keep answers short."]


def test_a_style_with_no_ladder_offers_no_more_or_less(session):
    adapt.add(session, "style", "uk")
    session.commit()
    item = _src(session, "style")["items"][0]
    assert "more" not in item and "less" not in item
    with pytest.raises(adapt.Unsupported):
        adapt.adjust(session, "style", item["id"], 1)


def test_reset_all_empties_the_writing_group_only_and_undoes(session):
    adapt.add(session, "words", "retro")
    adapt.add(session, "style", "brief")
    session.add(UserPreference(content="My dentist is Dr Lee", active=True, proposed=False))
    session.commit()
    changed, token = adapt.reset_group(session, "writing")
    session.commit()
    assert changed == 2 and _weights() == {} and _contents(session) == ["My dentist is Dr Lee"]
    adapt.undo(session, token)
    session.commit()
    assert _weights() == {"retro": 0.8} and "Keep answers short." in _contents(session)


def test_the_routes(client):
    added = client.post("/adapt/words", json={"text": "retro"})
    assert added.json()["undo"]
    up = client.post("/adapt/words/retro/adjust", json={"step": 1})
    too_far = client.post("/adapt/words/retro/adjust", json={"step": 5})
    cannot = client.post("/adapt/filing", json={"text": "x"})
    assert (up.status_code, too_far.status_code, cannot.status_code) == (200, 422, 422)
    body = client.post("/adapt/group/writing/reset").json()
    assert body["changed"] == 1 and body["undo"]


def _sent(client):
    return client.get("/preferences").json()["word_tune"]


def test_switched_off_the_word_weights_are_neither_sent_nor_written(client):
    client.put("/preferences", json={"word_tune": {"retro": 1.0}})
    assert _sent(client) == {"retro": 1.0}
    client.put("/adapt/switch", json={"on": False})
    assert _sent(client) is None
    client.put("/preferences", json={"word_tune": {"other": 1.0}})
    client.put("/adapt/switch", json={"on": True})
    assert _sent(client) == {"retro": 1.0}
