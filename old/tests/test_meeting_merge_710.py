"""L-general-710: a transcript added under Notes keeps the bullets typed during the recording and does not repeat them."""

from __future__ import annotations

from tessellate.entry import meetings as shape

MEETING = "# Weekly\n\n## Notes\n\n- Budget approved for the new laptop\n- Sam will send the deck\n\n## Decisions\n"


def test_typed_bullets_stay_first_and_the_transcript_leaves_out_what_they_say():
    spoken = "We talked about lunch. The budget was approved for the new laptop. Sam will send the deck on Friday afternoon."
    lines = shape.merge_transcript(MEETING, [spoken])
    assert lines[0] == shape.TRANSCRIPT_LABEL
    assert lines[1] == "We talked about lunch. Sam will send the deck on Friday afternoon.", "a sentence that adds detail to a bullet stays"
    out = shape.append_to_section(MEETING, shape.NOTES, lines)
    assert out.index("- Budget approved") < out.index("**Transcript**") < out.index("lunch")


def test_nothing_typed_leaves_the_lines_alone():
    bare = "# Weekly\n\n## Notes\n\n## Decisions\n"
    assert shape.merge_transcript(bare, ["One spoken line here."]) == ["One spoken line here."]


def test_a_transcript_all_typed_adds_nothing():
    assert shape.merge_transcript(MEETING, ["Sam will send the deck."]) == []
