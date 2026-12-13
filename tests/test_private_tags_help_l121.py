"""The help says a private note's tags are not encrypted (L-general-121).

The backend audit found a private note's tag in plain text in the tag list,
the audit log, revisions, the index and a backup; the recommendation taken
was to say so (sealing tags is in BACKLOG)."""

from tessellate.ai.help_chat import HELP_TOPICS


def test_the_encryption_topic_says_tags_stay_readable():
    topic = next(t for t in HELP_TOPICS if t["id"] == "encryption")
    assert "a private note's tags show in the tag list and a backup" in topic["body"]
