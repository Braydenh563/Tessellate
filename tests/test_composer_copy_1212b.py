"""Composer audit 1212 answer copy: group headings are sentences (L-chat-490).

Source text: deep audit Composer 2026-12-12 row 21, "More loosely related to
cloud computing." and "More from social connections." printed as sentences.
"""
from tessellate.ai import composer_clean, composer_frame


def test_loose_group_heading_is_a_full_sentence():
    loose = composer_frame.Group(ids=[1, 2], band="loose")
    said = composer_frame.group_line(loose, [], "cloud computing")
    assert said == "Two more notes touch on cloud computing only loosely:"
    near = composer_frame.Group(ids=[3], band="loose", in_topic=True)
    assert composer_frame.group_line(near, [], "social connections") == "One more note touches on social connections:"


def test_the_new_heading_is_still_dropped_when_nothing_follows():
    head = "Two more notes touch on cloud computing only loosely:"
    assert composer_clean.paragraphs(["A.", head]) == ["A."]
    assert composer_clean.paragraphs(["A.", head, "B."]) == ["A.", head, "B."]


def test_the_search_by_meaning_hint_is_said_once_per_conversation():
    """L-chat-488: 21 answers closed with the same tail."""
    from tessellate.api.chat_service_composed import _once_per_chat

    hint = "\n\nSearch by meaning is off, so this read your words only."
    assert _once_per_chat(hint, []) == hint
    assert _once_per_chat(hint, [{"answer": "No. Search by meaning is off, so this read your words only."}]) == ""
    assert _once_per_chat("", [{"answer": "x"}]) == ""



def test_a_name_keeps_the_casing_the_notes_write():
    """L-chat-491: "Aws comes up in two notes", "Your japan notes"."""
    from tessellate.ai import composer_chip_subject  # moved from realise.py, at its line cap

    assert composer_chip_subject.own_casing("aws", ["Aws is at the start.", "Deploy on AWS."]) == "AWS"
    assert composer_chip_subject.own_casing("japan", ["Trip to Japan"]) == "Japan"
    assert composer_chip_subject.own_casing("japan", ["no mention in lower japan"]) == "japan"
    assert composer_chip_subject.own_casing("Tom", ["tom"]) == "Tom"
