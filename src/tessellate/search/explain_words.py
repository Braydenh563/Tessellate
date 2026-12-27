"""Where a search hit's words matched, in the words the Notes list renders (L-general-179).

Split out of `engine.py` (the file size bar, LEDGER L624); it needs nothing from the engine."""

from __future__ import annotations

from tessellate.entry.manager_text import extract_title
from tessellate.entry.properties import strip as strip_properties


def has(text: str, terms: list[str]) -> bool:
    return bool(text) and any(term in text for term in terms)


def explain_words(weight: float, row: dict, terms: list[str]) -> tuple[float, str]:
    """Where the words matched: the title, a tag, or the body."""
    title = (row.get("title") or "").lower()
    body = " ".join((row.get("body") or "").split()).lower()
    # A note's "title" is its own first line, so on a one-line note the title
    # and the body are the same words and "matched the title" would be a
    # distinction the person cannot see. Only say it when there is a title to
    # match that the body does not repeat. A note with no heading has none: its
    # first line stands in for one, and is said as the first line.
    unnamed = row.get("kind") == "note" and not extract_title(row.get("body") or "")
    if not unnamed and body != title and has(title, terms):
        return weight + 0.01, "matched the title"
    if has((row.get("tags") or "").lower(), terms):
        return weight, "matched a tag"
    said = _BODY_PHRASES.get(row.get("kind") or "")
    if said and has(body, terms):
        return weight, said
    return weight, where_in_body(strip_properties(row.get("body") or ""), terms)


#: What a word found inside a thing that is not a note's own text says it matched (L-general-179):
#: a picture's caption or OCR, the words on a board, a transcript line. Notes and documents keep
#: `where_in_body`'s first line or text, which is the same to a reader as what the row quotes.
_BODY_PHRASES = {
    "image": "matched its caption or text",
    "file": "matched its text",
    "recording": "matched what was said",
    "board": "matched the words on it",
    "map": "matched a topic",
    "code": "matched the code",
    "goal": "matched an item",
    "chat": "matched the conversation",
}


def where_in_body(body: str, terms: list[str]) -> str:
    """Which part of a longer note carried the words (audit 1031 N19): a
    title-less note's opening line is what the list shows as its name, so a
    hit there says so; a one-line note has no "where" to say."""
    lines = [line.lower() for line in body.splitlines() if line.strip()]
    if len(lines) < 2 or not terms:
        return "matched your words"
    if any(term in lines[0] for term in terms):
        return "matched the first line"
    return "matched the text" if any(term in " ".join(lines[1:]) for term in terms) else "matched your words"
