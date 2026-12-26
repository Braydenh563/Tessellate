"""A linked note filed in the asked topic's own category is of the topic, whatever
words it uses (L-chat-3674, L-general-1570)."""

from tessellate.entry import manager, manager_links

from tests._ask_set import _ask


def test_a_linked_note_filed_in_the_topic_category_is_kept(client, session):
    hub = manager.create_entry(session, "Courses and study plan for the semester", "Courses & Study")
    filed = manager.create_entry(session, "INFO1110 lecture moved to Tuesday", "Courses & Study")
    away = manager.create_entry(session, "Ice Breakers for the camp night", "Social")
    for other in (filed, away):
        manager_links.create_link(session, hub, other)
    session.commit()
    said = _ask(client, "what do I know about courses and study", [])
    shown = " ".join(said["objects"]) + said["text"]
    assert "INFO1110" in shown, shown
    assert "Ice Breakers" not in " ".join(said["objects"]), shown
