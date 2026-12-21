"""Deep audit 2026-12-21 N-10: an error on a list item named the item's index ("Check the 1")."""
from tessellate.core.validation_copy import label, sentence


def test_a_list_item_is_named_by_its_list_and_place():
    assert label("tags.1") == "tags (number 2)"
    assert "1 and try" not in sentence("whatever", "tags.1")
    assert sentence("whatever", "tags.1") == "Check the tags (number 2) and try again."


def test_a_plain_field_is_unchanged():
    assert label("content") == label("body.content")
