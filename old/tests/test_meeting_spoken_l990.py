"""L-world-class-990: in a transcript "Priya: I will send it" is Priya's task; a real model found nothing
there and the rules did not either."""

from tessellate.entry import meetings

TRANSCRIPT = (
    "[0:00] Michael: Can you email the client the new date today?\n"
    "[0:13] Priya: I will send it this afternoon.\n"
    "Michael: Done. I will book the skip for Thursday.\n"
    "Speaker A: I will think about it."
)


def test_an_attendees_i_will_is_their_action():
    found = meetings.find_items(TRANSCRIPT, ["Michael", "Priya"])["actions"]
    assert [(a["owner"], a["text"]) for a in found] == [
        ("Priya", "@Priya will send it this afternoon"),
        ("Michael", "@Michael will book the skip for Thursday"),
    ]
    assert all(a["quote"] in TRANSCRIPT for a in found)


def test_a_stranger_or_a_plain_i_is_nobodys():
    assert meetings.find_items("I will send it this afternoon.", ["Priya"])["actions"] == []
    assert meetings.find_items("Sam: I will send it this afternoon.", ["Priya"])["actions"] == []
