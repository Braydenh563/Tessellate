"""Adapt to me says why it holds a thing: what the person typed or chose is theirs, not something it "learned"
from them (review of 2026-12-22: a typed word read "Suggested more often: you took it.")."""

from __future__ import annotations

from tessellate.ai import adapt, adapt_answers, adapt_capture, adapt_pacing, learning
from tessellate.api import routes_adapt
from tessellate.core import deps
from tessellate.core.database import UserPreference, utcnow
from tests._clock import SUITE_NOW, pin_clock


def _whys(session, source_id):
    assert routes_adapt.router, "the route's import registers the sources, as the app does"
    source = next(s for s in adapt.overview(session)["sources"] if s["id"] == source_id)
    return {i["id"]: i["why"] for i in source["items"]}


def _page_saves(weights):
    deps.get_config().set_preference("word_tune", weights)


def test_a_word_typed_in_says_the_person_added_it_and_undo_takes_that_back(session):
    _page_saves({"meeting": 1.6})
    token = adapt.add(session, "words", "standup")
    whys = _whys(session, "words")
    assert whys["standup"] == "You added it."
    assert whys["meeting"] == "Suggested more often: you took it."
    adapt.undo(session, token)
    _page_saves({"meeting": 1.6, "standup": 0.8})  # taken while typing, after the Undo
    assert _whys(session, "words")["standup"] == "Suggested more often: you took it."


def test_a_renamed_word_is_one_the_person_added(session):
    _page_saves({"meting": 1.6})
    adapt.edit(session, "words", "meting", "meeting")
    assert _whys(session, "words") == {"meeting": "You added it."}


def test_more_and_less_say_the_person_asked(session):
    _page_saves({"very": -0.3, "really": 0.3, "quite": -0.3, "meeting": 3.2})
    adapt.adjust(session, "words", "very", 1)
    adapt.adjust(session, "words", "really", -1)
    adapt.adjust(session, "words", "meeting", -1)
    whys = _whys(session, "words")
    assert whys["very"] == "Suggested more often: you asked for that."
    assert whys["really"] == "Suggested less often: you asked for that."
    assert whys["quite"] == "Suggested less often: you typed past it or took it back."
    #: Still more often than not, and that is from taking it.
    assert whys["meeting"] == "Suggested more often: you took it."


def test_an_added_word_stays_theirs_through_more_and_less(session):
    adapt.add(session, "words", "retro")
    adapt.adjust(session, "words", "retro", 1)
    adapt.adjust(session, "words", "retro", -1)
    assert _whys(session, "words")["retro"] == "You added it."


def test_a_forgotten_word_that_is_learned_again_was_taken(client, session):
    client.post("/adapt/words", json={"text": "retro"})
    client.put("/preferences", json={"word_tune": {"other": 0.8}})  # faded out of the page's copy
    client.put("/preferences", json={"word_tune": {"other": 0.8, "retro": 0.8}})
    assert _whys(session, "words")["retro"] == "Suggested more often: you took it."


def test_forget_all_from_writing_then_undo_keeps_the_word_theirs(client, session):
    client.post("/adapt/words", json={"text": "retro"})
    client.put("/preferences", json={"word_tune": {}})
    client.put("/preferences", json={"word_tune": {"retro": 0.8}})
    assert _whys(session, "words")["retro"] == "You added it."


def test_a_picked_style_was_added_and_a_stepped_or_edited_one_is_theirs(session):
    adapt.add(session, "style", "brief")
    session.add(UserPreference(content="Use British spelling.", source="atlas", active=True, proposed=False))
    session.commit()
    whys = sorted(_whys(session, "style").values())
    assert whys == ["It saved this from a chat and you accepted it.", "You added this."]
    saved = session.query(UserPreference).filter_by(source="atlas").one()
    token = adapt.edit(session, "style", str(saved.id), "Always use American spelling.")
    session.commit()
    assert _whys(session, "style")[str(saved.id)] == "You added this."
    adapt.undo(session, token)
    session.commit()
    assert _whys(session, "style")[str(saved.id)] == "It saved this from a chat and you accepted it."
    saved.content = "Keep answers short."
    session.commit()
    adapt.adjust(session, "style", str(saved.id), 1)
    session.commit()
    assert _whys(session, "style")[str(saved.id)] == "You added this."


def test_an_answer_length_the_person_typed_is_one_they_chose(session):
    data_dir = deps.get_config().data_dir
    for _ in range(3):
        adapt_answers.record_ask(data_dir, "shorter", utcnow())
    assert _whys(session, "answers")["style"] == "You asked for answers this way three times."
    adapt.edit(session, "answers", "style", "longer")
    assert _whys(session, "answers")["style"] == "You chose this."


def test_a_pace_the_person_typed_says_so_until_their_answers_move_it(session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    data_dir = deps.get_config().data_dir
    adapt_pacing.record(data_dir, "tag", "accept", utcnow())
    adapt.edit(session, "pacing", "tag", "0.5")
    assert _whys(session, "pacing")["tag"] == "Set by you."
    adapt_pacing.record(data_dir, "tag", "accept", utcnow())
    assert _whys(session, "pacing")["tag"] == "From your accepts, dismisses and Less / More presses."


def test_a_renamed_default_says_the_person_renamed_it(client, session):
    #: A default is listed only while a note carries it.
    for category, tag in (("Work", "standup"), ("Office", "daily")):
        client.post("/entries", json={"content": f"{category} note", "category": category, "tags": [tag]})
    data_dir = deps.get_config().data_dir
    for _ in range(3):
        adapt_capture.record_filed(data_dir, "Work", ["standup"], utcnow())
    adapt.edit(session, "capture", "category:Work", "Office")
    adapt.edit(session, "capture", "tag:standup", "daily")
    whys = _whys(session, "capture")
    said = "From your recent notes, under the name you gave it."
    assert whys == {"category:Office": said, "tag:daily": said}
    adapt.remove(session, "capture", "tag:daily")
    assert set(_whys(session, "capture")) == {"category:Office"}


def test_a_filing_rule_the_person_retyped_says_they_changed_it(session):
    learning.record(session, kind="refile", subject={"entry_id": None}, from_value="Ideas", to_value="Work")
    session.commit()
    row_id = next(iter(_whys(session, "filing")))
    adapt.edit(session, "filing", str(row_id), "Projects")
    session.commit()
    assert _whys(session, "filing")[row_id] == "You changed where these go: notes like it are filed in Projects."
