"""L-chat-370: a how-to whose verb no shown note says is out of domain, and quotes no note."""

from tessellate.ai import composer_ood

NOTES = [{"id": 1, "title": "Japan trip", "content": "Flights booked for 12 March, returning 26 March."}]
RESULT = {
    "parts": [("template", "Your note puts it like this: Flights booked.")],
    "grounding": [{"note_id": 1, "sentence": "Flights booked for 12 March, returning 26 March."}],
}


def test_howto_unsaid_is_world_and_quotes_nothing():
    out = composer_ood.framed("how do i change my flight", RESULT, NOTES)
    assert out["out_of_domain"] == "world"
    assert "Flights booked" not in out["text"]


def test_howto_whose_verb_a_note_says_stays():
    notes = [{"id": 1, "title": "Japan trip", "content": "To change my flight, call the airline."}]
    result = {**RESULT, "grounding": [{"note_id": 1, "sentence": notes[0]["content"]}]}
    assert not composer_ood.kind("how do i change my flight", result, notes)
