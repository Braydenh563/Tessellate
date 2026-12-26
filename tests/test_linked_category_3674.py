"""A linked note filed under the topic is not a stray, whatever words it holds (L-chat-3674)."""

from types import SimpleNamespace as Note

from tessellate.ai import composer_links


def test_a_linked_note_in_the_topics_category_is_not_a_stray():
    filed, other = Note(id=1, content="Ice Breakers next week", tags=""), Note(id=2, content="Ice Breakers", tags="")
    names = {1: "Gym", 2: "Social"}
    said = composer_links.strays("what do I know about the gym", [filed, other], {1, 2}, lambda e: names[e.id])
    assert said == {2}
