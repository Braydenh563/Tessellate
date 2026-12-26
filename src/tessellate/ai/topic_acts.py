"""The graph's topics renamed and merged from Chat, with or without a model
(lane Q, the owner 2026-12-13: "maybe I can interface with them more
directly?"): "rename the glaze topic to Pottery", "merge the glaze and kiln
topics".

Same shape as `app_acts`: the reader finds the sentence, the planner resolves
each name against the topics the legend shows (`graph_topics.topics_now`,
`composer_topics.find`) and draws the card that waits for Confirm. The steps
write the same preferences as the topic card's pencil and its Merge with
(`PUT /graph/topics/name`, `POST /graph/topics/merge`), and Undo puts the
stored name or the stored edits back, as the card's own Undo does.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.core.request_words import ACT_LEAD, QUOTE_CLOSE, QUOTE_OPEN
from tessellate.core.lazyre import lazy_compile

INTENTS = frozenset({"topic_rename", "topic_merge"})
OWN_STEPS = frozenset({"rename_topic", "set_topic_edits"})

_RENAME = (
    lazy_compile(rf"{ACT_LEAD}(?:rename|retitle)\s+(?:the |my )?{QUOTE_OPEN}(?P<old>.+?){QUOTE_CLOSE}\s+topic\s+(?:to|as)\s+{QUOTE_OPEN}(?P<new>.+?){QUOTE_CLOSE}\W*$", re.I),
    lazy_compile(rf"{ACT_LEAD}(?:rename|retitle)\s+(?:the |my )?topic\s+{QUOTE_OPEN}(?P<old>.+?){QUOTE_CLOSE}\s+(?:to|as)\s+{QUOTE_OPEN}(?P<new>.+?){QUOTE_CLOSE}\W*$", re.I),
    lazy_compile(rf"{ACT_LEAD}(?:call|name)\s+the\s+{QUOTE_OPEN}(?P<old>.+?){QUOTE_CLOSE}\s+topic\s+{QUOTE_OPEN}(?P<new>.+?){QUOTE_CLOSE}\W*$", re.I),
)
_MERGE = (
    lazy_compile(rf"{ACT_LEAD}(?:merge|join|combine)\s+(?:the |my )?(?:topics?\s+)?{QUOTE_OPEN}(?P<a>.+?){QUOTE_CLOSE}\s+(?:and|with|into)\s+(?:the |my )?{QUOTE_OPEN}(?P<b>.+?){QUOTE_CLOSE}\s+topics?\W*$", re.I),
    lazy_compile(rf"{ACT_LEAD}(?:merge|join|combine)\s+(?:the |my )?{QUOTE_OPEN}(?P<a>.+?){QUOTE_CLOSE}\s+topic\s+(?:and|with|into)\s+(?:the |my )?(?:topic\s+)?{QUOTE_OPEN}(?P<b>.+?){QUOTE_CLOSE}\W*$", re.I),
    lazy_compile(rf"{ACT_LEAD}(?:merge|join|combine)\s+(?:the )?topics\s+{QUOTE_OPEN}(?P<a>.+?){QUOTE_CLOSE}\s+(?:and|with)\s+{QUOTE_OPEN}(?P<b>.+?){QUOTE_CLOSE}\W*$", re.I),
)
_NAME_CHARS = 80


def _clean(text: str) -> str:
    said = " ".join(str(text or "").split()).strip(" .“”\"'")
    return re.sub(r"\s+topics?$", "", said, flags=re.I).strip(" “”\"'")


def _one_off(word: str, target: str) -> bool:
    """`word` is `target` with one letter dropped, doubled, swapped or changed."""
    if abs(len(word) - len(target)) > 1 or word == target:
        return False
    cut = next((i for i, (a, b) in enumerate(zip(word, target)) if a != b), min(len(word), len(target)))
    return word[cut + 1:] == target[cut + 1:] or word[cut:] == target[cut + 1:] or word[cut + 1:] == target[cut:] or word[:cut] + word[cut + 1:cut + 2] + word[cut] + word[cut + 2:] == target


def topic_slips_put_right(text: str) -> str:
    """"toic" read as "topic": the speller bends it to "toc" or "toxic", so the
    word is put right here, before the speller sees it (tests/test_typo_routing.py)."""
    from tessellate.ai import spelling

    def put_right(word: str) -> str:
        low = word.lower()
        if low in ("topic", "topics") or spelling.is_word(low, strict=True):
            return word
        return next((t for t in ("topic", "topics") if _one_off(low, t)), word)

    return re.sub(r"\b[a-z]{4,7}\b", lambda m: put_right(m[0]), text, flags=re.I)


def read(text: str) -> dict | None:
    """The act a sentence says, or None. Every phrasing names the word "topic"."""
    said = topic_slips_put_right(" ".join((text or "").split()))
    if not re.search(r"\btopics?\b", said, re.I):
        return None
    for pattern in _RENAME:
        if (found := pattern.match(said)) and (old := _clean(found.group("old"))) and (new := _clean(found.group("new"))):
            return {"intent": "topic_rename", "name": old, "title": new[:_NAME_CHARS]}
    for pattern in _MERGE:
        if (found := pattern.match(said)) and (a := _clean(found.group("a"))) and (b := _clean(found.group("b"))):
            return {"intent": "topic_merge", "name": a, "other": b}
    return None


def _topics(session: Session) -> list[dict]:
    from tessellate.entry import graph_topics

    return graph_topics.topics_now(session)


def _one(topics: list[dict], name: str) -> tuple[dict | None, dict | None]:
    from tessellate.entry import topics as topic_finder

    found = topic_finder.find(topics, name)
    if found is None:
        return None, {"line": f"No topic is called “{name[:50]}”. Ask “what topics do I have” to see their names."}
    return found, None


def _card(c: dict, label: str, steps: list[dict]) -> dict:
    return {"line": c["confirm"](label), "card": c["card"](label, steps)}


def plan(session: Session, parsed: dict, c: dict) -> dict:
    """The line and card for one of `INTENTS`. `c` is `commands`' lending."""
    topics = _topics(session)
    topic, refusal = _one(topics, parsed["name"])
    if refusal:
        return refusal
    if parsed["intent"] == "topic_rename":
        if topic["name"] == parsed["title"]:
            return {"line": f"The topic is called “{topic['name']}” already."}
        label = f"Rename the topic “{topic['name']}” to “{parsed['title']}”"
        return _card(c, label, [{"name": "rename_topic", "arguments": {"ids": topic["ids"], "name": parsed["title"]}}])
    other, refusal = _one(topics, parsed["other"])
    if refusal:
        return refusal
    if other["id"] == topic["id"]:
        return {"line": f"“{parsed['name'][:50]}” and “{parsed['other'][:50]}” are the same topic, “{topic['name']}”."}
    label = f"Merge the topics “{topic['name']}” and “{other['name']}”"
    return _card(c, label, [{"name": "set_topic_edits", "arguments": {"merge": [*topic["ids"], *other["ids"]]}}])


# --- steps ------------------------------------------------------------------------------


def _rename_topic(session: Session, args: dict) -> dict:
    from tessellate.core import deps
    from tessellate.entry import graph_topics
    from tessellate.entry import topics as topic_finder

    ids = [int(i) for i in args.get("ids") or [] if str(i).isdigit()]
    if not ids:
        return {"error": "That topic could not be found."}
    name = " ".join(str(args.get("name") or "").split())[:_NAME_CHARS]
    config = deps.get_config()
    stored = config.get_preference(graph_topics.TOPIC_NAMES_KEY, [])
    was = next((row["name"] for row in topic_finder.apply_names([{"ids": ids, "name": ""}], stored) if row.get("found_name") is not None), "")
    config.set_preference(graph_topics.TOPIC_NAMES_KEY, topic_finder.store_name(stored, ids, name))
    said = f"Renamed the topic to “{name}”" if name else "Gave the topic back its found name"
    return {"label": said, "undo": {"tool": "rename_topic", "arguments": {"ids": ids, "name": was}}}


def _set_topic_edits(session: Session, args: dict) -> dict:
    """A merge (`merge`: the notes of every topic joined) or a stored state put back (`edits`, Undo's)."""
    from tessellate.core import deps
    from tessellate.entry import graph_topics
    from tessellate.entry import topics as topic_finder

    config = deps.get_config()
    was = topic_finder.clean_edits(config.get_preference(graph_topics.TOPIC_EDITS_KEY, {}))
    if args.get("merge"):
        edits, label = topic_finder.store_merge(was, [int(i) for i in args["merge"]]), "Merged the topics"
    else:
        edits, label = topic_finder.clean_edits(args.get("edits") or {}), "Put the topics back"
    config.set_preference(graph_topics.TOPIC_EDITS_KEY, edits)
    return {"label": label, "undo": {"tool": "set_topic_edits", "arguments": {"edits": was}}}


def run_step(session: Session, name: str, args: dict) -> dict:
    """Run one of `OWN_STEPS`; a refusal is `{"error"}`, as every step's."""
    return {"rename_topic": _rename_topic, "set_topic_edits": _set_topic_edits}[name](session, args)
