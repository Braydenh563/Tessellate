"""The notebook's overview answer (L-chat-716): "most common topics", "what are my biggest topics".

A topic of the notebook is how it is filed, so the answer lists the categories and the tags by how
many notes each holds, the same counts as "most common categories" and the Dashboard's Top tags
widget (every figure is a count of rows, so the sentence stands with no model).
"""

from __future__ import annotations

import re


from tessellate.ai.stat_answer import StatAnswer

#: "most common topics", "top themes", "biggest subjects": the notebook's own topics, named without
#: its notes or a span ("most common topics in my notes" is the tags' sentence, `_top_subjects`).
_RANKED = re.compile(r"\b(?:most|top|common|commonest|frequent|popular|biggest|largest)\b")
_TOPICS = re.compile(r"\b(?:topics?|themes?|subjects?)\b")
_NAMES_NOTES = re.compile(r"\b(?:notes?|about|write|wrote|written|writing|this|last|past)\b")


def asks(text: str) -> bool:
    return bool(_RANKED.search(text) and _TOPICS.search(text) and not _NAMES_NOTES.search(text))


def answer(cats: StatAnswer, tags: StatAnswer) -> StatAnswer:
    """Categories first (the notebook's filing), then its tags, each with its note count. The caller hands
    both counts in, so this module never imports the one that asks it (the lazy import cycle ratchet)."""
    facts = [{**f, "group": "category", "source": f"category:{f['label']}"} for f in cats.facts]
    facts += [{**f, "group": "tag", "source": f"tag:{f['label']}"} for f in tags.facts]
    if not facts:
        return StatAnswer("topics", "There is nothing filed yet: no categories and no tags.")
    text = " ".join(part.text for part in (cats, tags) if part.facts)
    return StatAnswer("topics", text, facts)
