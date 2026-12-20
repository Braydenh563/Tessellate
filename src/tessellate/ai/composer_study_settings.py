"""A quiz or deck's settings, said after the result and applied to the next one (L-chat-702).

"Harder", "10 more", "only golf", "short answers only", "shuffle": each is read from the dialogue, not held on
the server. The settings are the fold of every typed turn since the last study ask (`of`), so a quiz that
rebuilds its deck on every turn rebuilds it the same way. A setting phrase said after a quiz or a deck is a
rebuild with the change (`redo`); the same words said anywhere else are not read here.

The notes hold two kinds of question, a blank to fill ("fill the gap") and a short answer; the settings pick
between them. Multiple choice and true or false are not made from notes, and `lead` says so when they are asked for.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from tessellate.ai import composer_study_base as base
from tessellate.ai.study import Card

_GAP = r"(?:fill(?: in)? the (?:gap|blank)s?|gaps?|blanks?)"
_SHORT = r"(?:short[- ]answers?|definitions?|written answers?|open questions?)"
_FAKE = r"(?:true (?:or|/) ?false|multiple[- ]choice)"
_KIND = re.compile(rf"^(?P<gap>{_GAP})$|^(?P<short>{_SHORT})$|^(?P<fake>{_FAKE})$", re.I)
_LEVEL = re.compile(r"^(?:make (?:it|them) |a bit |a little |much )?(?:(?P<hard>harder|more difficult|tougher|more challenging|hard)|(?P<easy>easier|simpler|more simple|easy))$", re.I)
_MORE = re.compile(r"^(?:(?P<n>\d{1,2})|some|a few|another few)\s+more(?:\s+(?:questions?|cards?|flash\s?cards?))?$", re.I)
_COUNT = re.compile(r"^(?:make (?:it|them) |do |give me |just )?(?P<n>\d{1,2})\s+(?:questions?|cards?|flash\s?cards?)$", re.I)
_ORDER = re.compile(r"^(?:(?P<shuffle>shuffle(?:d)?(?: them| it)?|mix (?:them|it) up|random(?: order)?|in a random order)|(?P<note>in (?:note |the notes' |the note's )?order|note order|in the order (?:i wrote them|they (?:are|were) written)))$", re.I)
_ONLY = re.compile(r"^(?:only|just)\s+(?:the\s+|my\s+|from\s+)?(?P<t>.+?)(?:\s+notes?)?$|^(?P<k>.+?)\s+only$", re.I)
_NO = re.compile(r"^(?:no|without|skip|drop|leave out|not)\s+(?:the\s+)?(?P<k>.+?)(?:\s+questions?)?$", re.I)
_SPLIT = re.compile(r"\s*(?:,|;|\band\b|\bbut\b)\s*", re.I)
#: A reply of the study flow, the only place a setting phrase is read.
_STUDY_ANSWER = re.compile(r"\*\*Quiz on |Quiz finished|so no score|\*\*Q:\*\*|\*\*Flashcards from |Deck done")


@dataclass(frozen=True)
class Settings:
    only: str = ""  # "gap" or "short": the one kind of question wanted
    level: str = ""  # "hard" or "easy"
    order: str = ""  # "shuffle" or "note"
    topic: str = ""  # "only golf": the notes the next round draws on
    count: int | None = None
    more: int = 0  # how many "N more" were said: each is another round of cards
    fake: str = ""  # a kind the notes cannot make that was asked for ("multiple choice")


def _kind(text: str) -> dict | None:
    found = _KIND.match(text.strip())
    if not found:
        return None
    if found["gap"]:
        return {"only": "gap"}
    return {"only": "short"} if found["short"] else {"fake": re.sub(r"\s+", " ", text.strip().lower().replace("/", " or "))}


def _piece(text: str) -> dict | None:
    """What one clause of a setting phrase changes, or None when it is not a setting."""
    text = text.strip(" .!?")
    if found := _LEVEL.match(text):
        return {"level": "hard" if found["hard"] else "easy"}
    if found := _MORE.match(text):
        return {"count": int(found["n"] or 6), "more": 1}
    if found := _COUNT.match(text):
        return {"count": int(found["n"])}
    if found := _ORDER.match(text):
        return {"order": "shuffle" if found["shuffle"] else "note"}
    if found := _NO.match(text):
        return _without(found)
    if found := _ONLY.match(text):
        return _only(found)
    return _kind(text)


def _without(found: re.Match) -> dict | None:
    """"no true or false" leaves what the notes make as it is; "no fill the gap" leaves the short answers."""
    said = _kind(found["k"])
    if not said:
        return None
    return {} if "fake" in said else {"only": "short" if said["only"] == "gap" else "gap"}


def _only(found: re.Match) -> dict | None:
    """"only short answers" is a kind; "only golf" a topic of at most four words."""
    said = _kind(found["k"] or found["t"] or "")
    if said:
        return said
    topic = (found["t"] or found["k"] or "").strip()
    return {"topic": topic} if topic and len(topic.split()) <= 4 and not _SPLIT.search(topic) else None


def parse(text: str) -> dict | None:
    """The settings a sentence changes ("harder, only golf"), or None when any clause is not one."""
    said = " ".join(str(text or "").split()).strip(" .!?")
    if not said or len(said) > 80:
        return None
    changes: dict = {}
    for part in _SPLIT.split(said):
        one = _piece(part)
        if one is None:
            return None
        for key, value in one.items():
            changes[key] = changes.get(key, 0) + value if key == "more" else value
    return changes


def _merge(now: Settings, changes: dict) -> Settings:
    more = now.more + changes.get("more", 0)
    #: A new kind, difficulty or notes replaces the old one; the count is read once, by the rebuild it asks for.
    return replace(now, **{"fake": "", **changes, "more": more})


def of(history: list[dict], question: str = "") -> Settings:
    """The settings in force: every setting phrase typed since the last study ask, in order."""
    now = Settings()
    for text in [*(str(t.get("question") or "") for t in history or []), question or ""]:
        changes = parse(text)
        if changes is not None:
            now = _merge(now, changes)
        elif (found := base.match(text)) is not None and found[0] in ("quiz", "flash"):
            now = Settings()
    return now


def redo(history: list[dict], question: str) -> tuple[str, str, int | None] | None:
    """(kind, topic, count) of the quiz or deck to rebuild when `question` is a setting phrase said right after
    one, else None. The notes are the ask's own unless the phrase names others ("only golf")."""
    changes = parse(question)
    last = str((history or [{}])[-1].get("answer") or "") if history else ""
    if changes is None or not _STUDY_ANSWER.search(last):
        return None
    start = next((f for t in reversed(history) if (f := base.match(str(t.get("question") or ""))) is not None and f[0] in ("quiz", "flash")), None)
    if start is None:
        return None
    settings = of(history, question)
    return start[0], settings.topic or start[1], settings.count or start[2]


def apply(cards: list[Card], settings: Settings) -> list[Card]:
    """`cards` narrowed to the kind and difficulty asked for; a narrowing that leaves under two cards is not made."""
    keep = settings.only or {"hard": "short", "easy": "gap"}.get(settings.level, "")
    if not keep:
        return cards
    narrowed = [c for c in cards if (c.kind == "gap") == (keep == "gap")]
    return narrowed if len(narrowed) >= 2 else cards


def key(name: str, settings: Settings) -> str:
    """The shuffle key of a deck: another "N more" or "shuffle" is another order of the same notes."""
    return f"{name}#{settings.more + 1}" if settings.more else name + ("~shuffle" if settings.order == "shuffle" else "")


def lead(cards: list[Card], settings: Settings) -> str:
    """A line for what was asked and could not be: a kind the notes cannot make, or too few of the kind wanted."""
    if settings.fake:
        return f"Your notes make fill the gap and short answer questions, not {settings.fake}, so these are those."
    keep = settings.only or {"hard": "short", "easy": "gap"}.get(settings.level, "")
    if keep and len([c for c in cards if (c.kind == "gap") == (keep == "gap")]) < 2:
        return f"Your notes hold too few {'fill the gap' if keep == 'gap' else 'short answer'} questions to leave the others out, so this is the mix."
    return ""


def row(settings: Settings) -> list[str]:
    """The settings chips under a quiz or deck: each is a phrase `parse` reads, so a tap is the same as typing it."""
    return ["10 more", "Easier" if settings.level == "hard" else "Harder",
            "Fill the gap only" if settings.only == "short" else "Short answers only",
            "In note order" if settings.order == "shuffle" else "Shuffle"]
