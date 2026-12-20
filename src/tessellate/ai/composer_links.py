"""A question about a link ("why did I link the packing list to the Lisbon
trip", "how are the Lisbon notes connected"): answered from the link table,
the reason the person wrote, never from the notes' bodies (audit 1031 C49).
Parts only; `composer` wraps them as it does every answer."""

from __future__ import annotations

import re

from tessellate.ai import composer_frame, meaning, realise
from tessellate.core.lazyre import lazy_compile

_ASKS = lazy_compile(
    r"^(?:why|how|what|which|are|is|did|do|does|show|tell)\b.*\b(?:links?|linked|linking|connect(?:s|ed|ion|ions)?|related|relationship)\b", re.I)
#: "how do I link two notes" is a how-to, which the help register answers.
_HOW_TO = lazy_compile(r"\bhow (?:do|can|could|should|would|to)\b|\bhow-to\b", re.I)
_NOT_SUBJECT = frozenset(
    "why how what which are is did do does show tell me the a an of to and with between i my you your link links linked linking "
    "connect connects connected connection connections related relationship together notes note".split())
LINKS_MAX = 3
SHARED_MAX = 4


def asks_about_links(question: str) -> bool:
    text = " ".join((question or "").split())
    return bool(_ASKS.match(text)) and not _HOW_TO.search(text)


def _name_stems(note: dict) -> set[str]:
    first = next((ln for ln in str(note.get("content") or "").splitlines() if ln.strip()), "").lstrip("# ").strip()
    words = [*meaning.words_of(first), *meaning.words_of(str(note.get("category") or "")),
             *(w for t in (note.get("tags") or []) for w in meaning.words_of(str(t)))]
    return {meaning.stem(w) for w in words}


def _asked_stems(question: str) -> set[str]:
    return {meaning.stem(w) for w in meaning.words_of(question) if w not in _NOT_SUBJECT}


def strays(question: str, entries: list, connected: set[int], filed_in=None) -> set[int]:  # noqa: ANN001
    """The notes that came into a topic question only by a link and hold none
    of its words (INBOX 1767 e: "Ice Breakers", two steps from a gym note).
    They are not Matching records for it: the Elsewhere row names them.
    A note filed in a category named for the topic is of it, whatever it says
    (`filed_in(entry)` is its category's name): "what do I know about courses
    and study" lost the two linked Courses & Study notes that name neither word."""
    asked = _asked_stems(question)
    if not (asked and connected) or asks_about_links(question):
        return set()

    def holds(e) -> bool:  # noqa: ANN001
        filed = filed_in(e) if filed_in else ""
        return bool(asked & {meaning.stem(w) for w in meaning.words_of(f"{e.content} {e.tags or ''} {filed or ''}")})

    return {e.id for e in entries if e.id in connected and not holds(e)}


def _pairs(notes: list[dict]) -> list[tuple[dict, dict, str]]:
    by_id = {n["id"]: n for n in notes}
    seen: set[tuple[int, int]] = set()
    out = []
    for note in notes:
        #: A link with no reason is still a link (L-chat-339): `linked_to` holds every one.
        reasons = note.get("link_reasons") or {}
        for other in [*reasons, *(note.get("linked_to") or [])]:
            key = tuple(sorted((note["id"], int(other))))
            if int(other) in by_id and key not in seen:
                seen.add(key)
                out.append((note, by_id[int(other)], reasons.get(other, "")))
    return out


def _shared_words(first: dict, second: dict) -> list[str]:
    """The body words two linked notes share, first note's order: what a
    link with no reason says instead (L-chat-339)."""
    def words(note: dict) -> list[str]:
        body = str(note.get("content") or "").split("\n", 1)[-1]
        return [w for w in meaning.words_of(body) if len(w) > 3 and w not in _NOT_SUBJECT and not w.isdigit()]
    theirs = {meaning.stem(w) for w in words(second)}
    seen: list[str] = []
    for w in words(first):
        if meaning.stem(w) in theirs and w not in seen:
            seen.append(w)
    return seen[:SHARED_MAX]


def link_line(first: dict, second: dict, reason: str) -> list[tuple]:
    """"You linked A to B: why.", as parts."""
    shared = [] if reason else _shared_words(first, second)
    if reason:
        tail = f": {composer_frame.reason_said(reason)}."
    elif shared:
        tail = f", and wrote no reason for it; both mention {realise.join_items(shared)}."
    else:
        tail = ", and wrote no reason for it."
    return [("template", "You linked "), ("title", composer_frame.short_name(first), first["id"]), ("template", " to "),
            ("title", composer_frame.short_name(second), second["id"]), ("template", tail)]


def answer_parts(question: str, notes: list[dict]) -> list[tuple]:
    """The parts of the answer, or [] when the question asks nothing of a link
    or no two notes it names are linked."""
    if not asks_about_links(question):
        return []
    asked = _asked_stems(question)
    if not asked:
        return []
    ranked = []
    for first, second, reason in _pairs(notes):
        a, b = asked & _name_stems(first), asked & _name_stems(second)
        if a and b:
            ranked.append((len(a) + len(b), first, second, reason))
    ranked.sort(key=lambda row: -row[0])
    parts: list[tuple] = []
    for _, first, second, reason in ranked[:LINKS_MAX]:
        parts += ([("template", " ")] if parts else []) + link_line(first, second, reason)
    return parts
