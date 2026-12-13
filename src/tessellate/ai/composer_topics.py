"""The composer reads the graph's topics (the owner, 2026-12-13: "idk about
topics but maybe I can interface with them more directly?"; "topics?" had me
stumped and "can I search the different topics I have?" got the graph's help).

The topics are the graph's own (`routes_graph.topics_now`: the found topics
with the person's renames, merges and removals laid over), the one source the
legend, the note cards' chips and this reader share. Five asks, each a list of
links: every topic, largest first ("topics?", "what topics do I have"); how
many; which topics hold a word or a note ("search my topics for glaze", "which
topic is the kiln log in"); and one topic's notes ("notes in the glaze topic").
A topic's link opens the graph on it (`#/graph/topic/<note id>`, router.js),
a note's opens the note. A how-to ("how do I merge topics") is the Guide's, so
it is not read here. `chat_extra.topic_events` hands the same text to a model
as facts (decision 75 parity). Renaming and merging are `topic_acts`.
"""

from __future__ import annotations

import re

from tessellate.ai import realise, study
from tessellate.entry import topics as topic_finder

#: Topics listed in one answer; the rest are counted.
SHOWN = 12
#: Notes listed for one topic.
NOTES_SHOWN = 12

_LEAD = r"(?:(?:so|ok|okay|hey|and|um|hmm|please|pls)[, ]+)*"
_ASK = r"(?:can i|could i|how can i|how do i|can you|could you|would you|please|pls)\s+"
_TOPICS = r"(?:(?:different|all|my|the|all the|graph|current|main)\s+)*topics?"
#: A how-to or a definition is the Guide's ("how do I merge topics", "what is a topic").
_HOW_TO = re.compile(
    r"\bwhat (?:is|are) (?:a )?topics?\W*$|\bwhat does\b|\bwhy\b|\bhow (?:do|does) topics?\b|"
    r"\b(?:merge|merging|rename|renaming|remove|removing|reset|delete|split|summari[sz]e|colou?r|drag|work)\b",
    re.I)
_LIST = re.compile(
    rf"^{_LEAD}(?:{_ASK})?(?:(?:what|which)(?: are)?|show(?: me)?|list|see|view|search(?: through)?|give me|tell me|get|browse|look at|go through|do i have(?: any)?|are there(?: any)?)?\s*"
    rf"(?:(?:any|some|my|the|all|all the|all of my|of my|different|main|graph)\s+)*topics?"
    r"(?:\s+(?:do i have|have i got|are there|i have|there are|in my notes|in my notebook|on the graph|so far|i've got))?\W*$",
    re.I)
_COUNT = re.compile(rf"^{_LEAD}how many\s+{_TOPICS}(?:\s+(?:do i have|have i got|are there|is there|there are|on the graph|in my notes))?\W*$", re.I)
_SEARCH = (
    re.compile(rf"^{_LEAD}(?:{_ASK})?(?:search|look through|look in|check)\s+(?:in\s+)?{_TOPICS}\s+(?:for|about|on)\s+(?P<q>.+?)\W*$", re.I),
    re.compile(rf"^{_LEAD}(?:{_ASK})?(?:find|search for|look for)\s+(?P<q>.+?)\s+in\s+{_TOPICS}\W*$", re.I),
    re.compile(rf"^{_LEAD}(?:which|what)\s+topics?\s+(?:is|are|has|have|holds?|covers?)\s+(?:my |the )?(?P<q>.+?)(?:\s+(?:in|under|filed under|part of))?\W*$", re.I),
    re.compile(rf"^{_LEAD}(?:is|are) there (?:a|any) topics?\s+(?:on|about|for|with)\s+(?P<q>.+?)\W*$", re.I),
    re.compile(rf"^{_LEAD}(?:any|a)\s+topics?\s+(?:on|about|for|with)\s+(?P<q>.+?)\W*$", re.I),
)
_NOTES = (
    re.compile(rf"^{_LEAD}(?:{_ASK})?(?:(?:what|which) notes are|(?:show|list|open|give)(?: me)?(?: the)?(?: notes)?|notes|what(?:['’]?s| is))\s+in\s+(?:the |my )?topic\s+(?P<name>.+?)\W*$", re.I),
    re.compile(rf"^{_LEAD}(?:{_ASK})?(?:(?:what|which) notes are|(?:show|list|give)(?: me)?(?: the)?(?: notes)?|notes|what(?:['’]?s| is))\s+in\s+(?:the |my )?(?P<name>.+?)\s+topic\W*$", re.I),
    re.compile(rf"^{_LEAD}(?:{_ASK})?(?:show|open)(?: me)?\s+(?:the |my )?(?P<name>.+?)\s+topic\W*$", re.I),
    re.compile(rf"^{_LEAD}(?:{_ASK})?(?:show|open)(?: me)?\s+(?:the |my )?topic\s+(?P<name>.+?)\W*$", re.I),
)


def topic_link(topic: dict) -> str:
    """The topic's name as a link that opens the graph on it, held by its core note."""
    core = topic.get("core_id") or (topic.get("ids") or [0])[0]
    return f"[{_name(topic)}](#/graph/topic/{int(core)})"


def _name(topic: dict) -> str:
    return str(topic.get("name") or "").strip() or "Untitled topic"


def _terms(topic: dict) -> list[str]:
    return [str(t.get("term") if isinstance(t, dict) else t).lstrip("#") for t in (topic.get("terms") or [])]


def _row(topic: dict) -> str:
    words = [t for t in _terms(topic)[:3] if t.casefold() != _name(topic).lstrip("#").casefold()]
    held = f": {', '.join(words)}" if words else ""
    return f"- {topic_link(topic)} ({realise.count_noun(topic['size'], 'note')}){held}"


def asks(question: str) -> bool:
    """Whether the words are a topics read this module answers (not a how-to)."""
    text = _clean(question)
    if _HOW_TO.search(text):
        return False
    return bool(_LIST.match(text) or _COUNT.match(text) or any(p.match(text) for p in (*_SEARCH, *_NOTES)))


def _clean(question: str) -> str:
    return " ".join((question or "").replace("’", "'").split())


def _list(topics: list[dict]) -> str:
    if not topics:
        return _NONE
    more = [f"And {realise.count_noun(len(topics) - SHOWN, 'more topic')}: the graph's legend under Colour: Topic lists every one."] if len(topics) > SHOWN else []
    head = f"You have {realise.count_noun(len(topics), 'topic')}, the groups of linked notes the graph finds, largest first:"
    first, last = _name(topics[0]).lstrip("#"), _name(topics[-1]).lstrip("#")
    tail = f"Ask “notes in the {first} topic” for one topic's notes, or say “rename the {first} topic to …” or “merge the {first} and {last} topics”."
    return "\n".join([head, "", *[_row(t) for t in topics[:SHOWN]], *more, "", tail if len(topics) > 1 else tail.split(", or say")[0] + "."])


_NONE = "You have no topics yet. A topic is a group of three or more notes that link to each other; the graph finds them as links grow, and Colour: Topic on the graph shows them."


def _count(topics: list[dict]) -> str:
    if not topics:
        return _NONE
    biggest = topics[0]
    return f"You have {realise.count_noun(len(topics), 'topic')}. The largest is {topic_link(biggest)} with {realise.count_noun(biggest['size'], 'note')}."


def find(topics: list[dict], name: str) -> dict | None:
    """The topic a name says (`entry.topics.find`, which the topic acts read too)."""
    return topic_finder.find(topics, name)


def _note(title: str, ident: int) -> str:
    return f"[{title or 'Untitled note'}](#/notes/{int(ident)})"


def _notes_in(topic: dict, titles: dict[int, str]) -> str:
    ids = [i for i in topic.get("ids", []) if int(i) in titles]
    hidden = len(topic.get("ids", [])) - len(ids)
    rows = [f"- {_note(titles[int(i)], i)}" for i in ids[:NOTES_SHOWN]]
    more = [f"And {realise.count_noun(len(ids) - NOTES_SHOWN, 'more note')}: open the topic to see them all."] if len(ids) > NOTES_SHOWN else []
    private = [f"{realise.count_noun(hidden, 'private note').capitalize()} in it {'is' if hidden == 1 else 'are'} not listed."] if hidden else []
    head = f"The topic {topic_link(topic)} holds {realise.count_noun(topic['size'], 'note')}:"
    return "\n".join([head, "", *rows, *more, *private])


def _holding(topics: list[dict], titles: dict[int, str], stems: set[str]) -> list[tuple[dict, list[int]]]:
    """Each topic with the readable notes whose titles hold every word said."""
    hits = ((t, [int(i) for i in t.get("ids", []) if int(i) in titles and stems <= set(study.content_stems(titles[int(i)]))]) for t in topics)
    return [(t, ids) for t, ids in hits if ids]


def _search(topics: list[dict], titles: dict[int, str], query: str) -> str:
    said = _clean(query).strip(" “”\"'")
    stems = set(study.content_stems(said)) - {"topic", "note", "notes"}
    if not stems:
        return _list(topics)
    named = [t for t in topics if stems & set(study.content_stems(" ".join([_name(t), *_terms(t)])))]
    holding = _holding([t for t in topics if t not in named], titles, stems)
    if not named and not holding:
        return f"No topic is about “{said}”, and no note in a topic is titled with it. Ask “what do I know about {said}” to search every note."
    lines = [_row(t) for t in named[:SHOWN]]
    for topic, hits in holding[: max(0, SHOWN - len(lines))]:
        notes = ", ".join(_note(titles[i], i) for i in hits[:3])
        lines.append(f"- {topic_link(topic)} ({realise.count_noun(topic['size'], 'note')}): holds {notes}")
    count = len(named) + len(holding)
    head = f"“{said}” is in {realise.count_noun(count, 'topic')}:" if count > 1 else f"“{said}” is in one topic:"
    return "\n".join([head, "", *lines])


def answer(question: str, topics: list[dict], titles: dict[int, str]) -> str | None:
    """The answer to a topics read, or None when the words are not one (a how-to included).
    `topics` is `routes_graph.topics_now`'s, largest first; `titles` is each readable note's title by id."""
    text = _clean(question)
    if not asks(text):
        return None
    if _LIST.match(text):
        return _list(topics)
    if _COUNT.match(text):
        return _count(topics)
    for pattern in _NOTES:
        if found := pattern.match(text):
            topic = find(topics, found.group("name"))
            if topic is None:
                return _search(topics, titles, found.group("name")) if topics else _NONE
            return _notes_in(topic, titles)
    for pattern in _SEARCH:
        if found := pattern.match(text):
            return _search(topics, titles, found.group("q")) if topics else _NONE
    return None
