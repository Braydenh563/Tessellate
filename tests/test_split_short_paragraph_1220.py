"""L-chat-1220: a short three-subject paragraph under a heading is three notes."""
from tessellate.ai import no_model_text

TEXT = (
    "# Uni is done!! :D\n"
    "I finished my assignment and handed it in today. I went to the gym and did legs. "
    "I am going golf at Windaroo on Saturday with Dave."
)


def test_three_subjects_three_notes():
    parts = no_model_text.split_notes(TEXT, 8)
    assert len(parts) == 3
    assert "assignment" in parts[0].content and "gym" in parts[1].content and "golf" in parts[2].content


def test_one_subject_stays_one_note():
    one = "# Trip\nI booked the hotel in Cairns. The hotel has a pool. The hotel is near the pier."
    assert len(no_model_text.split_notes(one, 8)) == 1
