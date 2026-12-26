"""The graph's topics as the legend shows them: the found ones, with the person's renames, merges and removals laid over."""

from __future__ import annotations

import json
import re

from sqlalchemy.orm import Session

from tessellate.core import deps
from tessellate.core.database import Entry
from tessellate.entry import graph_cache, manager, manager_text, paths
from tessellate.entry import topics as topic_finder
from tessellate.repo import graph_layers

#: The preference holding merges and removals: `{"merges": [[ids]], "excluded": [ids]}`.
TOPIC_EDITS_KEY = "graph_topic_edits"
#: The preference holding renamed topics: `[{"ids": [...], "name": "..."}]`.
TOPIC_NAMES_KEY = "graph_topic_names"


def tags_of(entry: Entry) -> list[str]:
    """The note's tags as a list, whatever shape the column holds. Empty for a
    private note, unlocked too: the hover card and legend show them to anyone looking."""
    if entry.is_private:
        return []
    try:
        tags = json.loads(entry.tags or "[]")
    except (TypeError, ValueError):
        return []
    return [str(t) for t in tags if isinstance(t, (str, int))]


_TITLE_WORD = re.compile(r"[^\W\d_][\w'-]{3,}")


def build(session: Session) -> dict:
    """`entry/topics.build` over the same index as the clusters, with each
    readable note's tags, entities and title words as the naming terms. A
    private note is in a topic (its links are not secret) and lends no word."""
    from tessellate.search.query import STOPWORDS

    index = paths.build(session)
    terms_of: dict[int, set[tuple[str, str]]] = {}
    titles: dict[int, str] = {}
    for entry in index.entries.values():
        if entry.is_private:
            continue
        terms = {("tag", tag.lower()) for tag in tags_of(entry)}
        titles[entry.id] = manager_text.plain_label(entry.content, 80)
        for word in _TITLE_WORD.findall(titles[entry.id].lower()):
            if word not in STOPWORDS:
                terms.add(("word", word))
        terms_of[entry.id] = terms
    for name, entry_id in graph_layers.entity_name_mentions(session):
        if entry_id in terms_of and name and name.strip():
            terms_of[entry_id].add(("entity", name.strip()))
    found = topic_finder.build(index, terms_of, titles)
    topic_of = {str(node): topic["id"] for topic in found for node in topic["ids"]}
    category_of = _category_of(session, index)
    return {"topics": found, "topic_of": topic_of, "category_of": category_of}


def _category_of(session: Session, index) -> dict[str, str]:  # noqa: ANN001
    """Which category each readable note is filed in (a private note's is not
    said, nor is "Uncategorised"), for the topic card's "mostly in" line (L11)."""
    readable = [e for e in index.entries.values() if not e.is_private and e.category_id is not None]
    names = manager.bulk_category_names(session, readable)
    return {
        str(e.id): names[e.category_id]
        for e in readable
        if names.get(e.category_id) not in (None, manager.UNCATEGORISED)
    }


def laid(found: dict) -> tuple[list[dict], dict, dict]:
    """The cached topics with the person's removals, merges and names laid
    over, after the cache so each shows at once without recomputing a topic
    (INBOX 547, ledger L711). Also the note -> topic map of the result."""
    config = deps.get_config()
    edits = topic_finder.clean_edits(config.get_preference(TOPIC_EDITS_KEY, {}))
    edited = topic_finder.apply_edits(found["topics"], edits)
    named = topic_finder.apply_names(edited, config.get_preference(TOPIC_NAMES_KEY, []))
    named = topic_finder.with_categories(named, found.get("category_of", {}))
    return named, topic_finder.topic_of(named), edits


def topics_now(session: Session) -> list[dict]:
    """The topics as the legend shows them, largest first: the cached found
    topics with the renames, merges and removals laid over. Chat's topic reads
    and acts (`chat_extra.topic_events`, `ai/topic_acts`) read this one source."""
    found = graph_cache.cached("topics", graph_cache.fingerprint(session), lambda: build(session))
    return laid(found)[0]
