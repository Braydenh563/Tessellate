"""L-chat-737: "ok back to the trip, who's going?" asks who is going on the trip."""

import pytest

from tessellate.ai import composer_topic_switch


@pytest.mark.parametrize(
    "said, read",
    [
        ("ok back to the trip, who's going?", "who's going for the trip?"),
        ("Going back to my golf notes: what is my handicap", "what is my handicap for my golf notes?"),
        ("who is going back to the airport", "who is going back to the airport"),
        ("back to the drawing board", "back to the drawing board"),
    ],
)
def test_a_back_to_opener_is_folded_in(said, read):
    assert composer_topic_switch.strip(said) == read


def test_the_composer_answers_the_trip_not_back(client, session, monkeypatch):
    import tests._seed_1031c as seed_c
    from tessellate.entry import manager

    manager.create_entry(session, "Japan trip\n\nWho is going: Sam and Priya.", category_name="Misc")
    session.commit()
    text, _ = seed_c.asker(client, monkeypatch)("ok back to the trip, who's going?")
    assert "Sam and Priya" in text and "“back”" not in text
