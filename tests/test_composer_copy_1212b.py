"""Composer audit 1212 answer copy: group headings are sentences (L-chat-490, built as L-chat-465 on the hub).

Source text: deep audit Composer 2026-12-12 row 21, "More loosely related to
cloud computing." and "More from social connections." printed as sentences.
"""
from tessellate.ai import composer_casing, composer_clean, composer_frame


def test_loose_group_heading_is_a_full_sentence():
    loose = composer_frame.Group(ids=[1, 2], band="loose")
    said = composer_frame.group_line(loose, [], "cloud computing")
    assert said == "The rest are only loosely related to cloud computing."
    near = composer_frame.Group(ids=[3], band="loose", in_topic=True)
    assert composer_frame.group_line(near, [], "social connections") == "The last note is also filed under social connections."


def test_the_new_heading_is_still_dropped_when_nothing_follows():
    head = "The rest are only loosely related to cloud computing."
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

    assert composer_casing.own_casing("aws", ["Aws is at the start.", "Deploy on AWS."]) == "AWS"
    assert composer_casing.own_casing("japan", ["Trip to Japan"]) == "Japan"
    assert composer_casing.own_casing("japan", ["no mention in lower japan"]) == "japan"
    assert composer_casing.own_casing("Tom", ["tom"]) == "Tom"
