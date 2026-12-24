"""Edit a document's text from Chat, with or without a model (L-chat-298): "add Check the tide tables to the
Harbor report document" and "replace 400 euros with 450 euros in the Harbor report document".

Same shape as `goal_acts`: the reader finds the sentence, the planner resolves the title against the documents
(private ones are never matched by a sentence) and draws the card that waits for Confirm. The step is the
agent's own `edit_document` with the whole new text; its history entry and its Undo (the old text) are the
tool's. Every phrasing ends in the word "document" or "doc", so a note or a list is never touched.
"""

from __future__ import annotations

import re

from sqlalchemy import select

from tessellate.core.request_words import ACT_LEAD, QUOTE_CLOSE, QUOTE_OPEN
from tessellate.core.lazyre import lazy_compile

INTENTS = frozenset({"doc_append", "doc_replace"})

_D = r"(?:the\s+|my\s+)?(?P<name>.+?)\s+(?:document|doc)"
_ADD = lazy_compile(rf"{ACT_LEAD}(?:add|append)\s+{QUOTE_OPEN}(?P<text>.+?){QUOTE_CLOSE}\s+(?:to|onto|at the end of)\s+{_D}\W*$", re.I)
_REPLACE = lazy_compile(
    rf"{ACT_LEAD}(?:replace|swap)\s+{QUOTE_OPEN}(?P<old>.+?){QUOTE_CLOSE}\s+with\s+{QUOTE_OPEN}(?P<new>.+?){QUOTE_CLOSE}\s+(?:in|on|throughout)\s+{_D}\W*$", re.I)
_CHANGE = lazy_compile(
    rf"{ACT_LEAD}(?:change|rewrite)\s+{QUOTE_OPEN}(?P<old>.+?){QUOTE_CLOSE}\s+(?:to|into)\s+{QUOTE_OPEN}(?P<new>.+?){QUOTE_CLOSE}\s+(?:in|on|throughout)\s+{_D}\W*$", re.I)
_MAX = 4000


def read(text: str) -> dict | None:
    """The document edit `text` is, or None."""
    said = " ".join((text or "").split())
    if found := _ADD.match(said):
        return {"intent": "doc_append", "name": found.group("name").strip(), "text": found.group("text").strip()[:_MAX]}
    if found := _REPLACE.match(said) or _CHANGE.match(said):
        return {"intent": "doc_replace", "name": found.group("name").strip(), "old": found.group("old").strip()[:_MAX], "new": found.group("new").strip()[:_MAX]}
    return None


def _document(session, wanted: str):  # noqa: ANN001, ANN202
    """The one non-private, non-binned document `wanted` names, or the line saying why not."""
    from tessellate.ai.surface_acts import _one
    from tessellate.core.database import Document

    rows = session.execute(select(Document).where(Document.is_private.is_(False), Document.deleted_at.is_(None))).scalars().all()
    by_title = {d.title: d for d in rows}
    name, why = _one(list(by_title), wanted)
    if name is None:
        return None, {"line": f"I found no document called “{wanted}”." if why == "none" else why}
    return by_title[name], None


def append_by_title(session, parsed: dict, note_ids, c: dict) -> dict | None:  # noqa: ANN001
    """"add skills to my resume": the one document titled exactly that comes before notes that mention the word, when
    no note has that title line (L-chat-947). None otherwise."""
    from tessellate.ai.task_acts import note_called
    from tessellate.core.database import Document

    wanted = str(parsed.get("about") or "").strip().lower()
    if note_ids or not wanted:
        return None
    rows = [d for d in session.query(Document).filter(Document.is_private.is_(False), Document.deleted_at.is_(None)) if (d.title or "").strip().lower() == wanted]
    if len(rows) != 1 or note_called(session, wanted) is not None:
        return None
    return plan(session, {"intent": "doc_append", "name": rows[0].title, "text": parsed.get("content") or ""}, c)


def _card(c: dict, label: str, document, content: str) -> dict:  # noqa: ANN001
    return {"line": c["confirm"](label), "card": c["card"](label, [{"name": "edit_document", "arguments": {"document_id": document.id, "content": content}}])}


def plan(session, parsed: dict, c: dict) -> dict:  # noqa: ANN001
    """The line and card for one of `INTENTS`. `c` is `commands`' lending."""
    document, refusal = _document(session, parsed["name"])
    if refusal:
        return refusal
    title, body = document.title[:50], document.content or ""
    if parsed["intent"] == "doc_append":
        text = parsed["text"]
        return _card(c, f"Add “{text[:60]}” to the end of the document “{title}”", document, f"{body.rstrip()}\n\n{text}" if body.strip() else text)
    old, new = parsed["old"], parsed["new"]
    count = len(re.findall(re.escape(old), body, flags=re.I))
    if not count:
        return {"line": f"The document “{title}” has no “{old[:50]}”."}
    content = re.sub(re.escape(old), lambda _m: new, body, flags=re.I)
    if content == body:
        return {"line": f"The document “{title}” already says “{new[:50]}”."}
    return _card(c, f"Replace “{old[:40]}” with “{new[:40]}” in the document “{title}” ({count} place{'' if count == 1 else 's'})", document, content)
