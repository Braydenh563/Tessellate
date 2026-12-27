"""Open a thing by its name (owner, 2026-12-05): `Open "Test Document"` was answered as a topic summary.

"open X", "go to X", "find the board X", "show me the mind map X": the reader finds the verb, the kind word
(note, document, board, mind map) and the name; the planner looks the name up by title among the notes, the
documents and the boards and maps, and answers with a button per match that opens it by the app's own path
(`openLibraryItem`, library-cards.js). One clear match is one line and one button, several are a short list.
It reads only: nothing here writes, a private item is never offered, and a name that matches nothing falls
back to the note search the "open" and "find" acts already ran. No model is involved, so it is the same in
Ask and in Chat.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import note_recency, toolwords
from tessellate.core.calendar_words import MONTHS, WEEKDAY_ALT
from tessellate.core.request_words import ACT_LEAD

INTENTS = frozenset({"open_object"})

#: How many buttons one answer offers.
MAX_BUTTONS = 5

_KINDS = {"note": "note", "document": "document", "doc": "document", "board": "board", "whiteboard": "board",
          "mind map": "map", "mindmap": "map", "map": "map"}
_KIND_WORD = r"(?:note|document|doc|whiteboard|board|mind ?map|map)"
_VERB = r"(?P<verb>open up|open|go to|take me to|pull up|bring up|jump to|find|show me)"
_ARTICLE = r"(?:(?:the|my|a|an)\s+)?"
_ASK = re.compile(rf"{ACT_LEAD}{_VERB}\s+(?P<rest>.+?)\s*[.!]*$", re.I)
_KIND_FIRST = re.compile(rf"^{_ARTICLE}(?P<kind>{_KIND_WORD})\s+(?:(?:called|named|titled)\s+)?(?P<name>.+)$", re.I)
_KIND_LAST = re.compile(rf"^{_ARTICLE}(?P<name>.+?)\s+(?P<kind>{_KIND_WORD})$", re.I)
_QUOTES = " '\"“”‘’"
#: A note with no title, as an answer names it ("your note of 2 December"), and every other way of typing that day
#: that has one reading, whatever the date setting: month first or last, "2nd", "the 2nd of", "Dec", a weekday, ISO.
_MONTH = "|".join(f"{m[:3]}(?:{m[3:]})?" if len(m) > 3 else m for m in MONTHS)
_NTH = r"(?:\d{1,2})(?:st|nd|rd|th)?"
_DAY = (rf"(?:(?:{WEEKDAY_ALT}|mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)\.?,? )?"
        rf"(?:(?:the )?(?P<d>{_NTH}) (?:of )?(?P<m>{_MONTH})\.?(?:,? (?P<y>\d{{4}}))?"
        rf"|(?P<m2>{_MONTH})\.? (?:the )?(?P<d2>{_NTH})(?:,? (?P<y2>\d{{4}}))?"
        r"|(?P<y3>\d{4})-(?P<m3>\d\d)-(?P<d3>\d\d))")
_BY_DAY = re.compile(rf"^(?:your|my|the) note of (?P<day>today|yesterday|{_DAY})$", re.I)
#: A topic or a question, not a title: these stay with the note search and the composer.
_TOPIC = re.compile(
    r"^(?:(?:my |the |all |every |any |some )?(?:notes?|entries|documents|docs|boards|maps)\b(?: (?:about|on|from|with|that|in|of|for|tagged)\b.*)?$"
    r"|(?:about|everything|anything|something|all|every|any|what|where|how|who|when|why|which|me|my|more|less|it|this|that|these|those|similar)\b"
    r"|(?:notes?|entries) (?:about|on)\b"
    r"|checklist items?\b)",  # "open checklist items": the unticked ones (composer_lists), not a note called that
    re.I,
)


def _surfaces() -> set[str]:
    from tessellate.ai.commands_notes import _SURFACES

    return set(_SURFACES)


def _split_kind(rest: str) -> tuple[str | None, str]:
    """("document", "Test") for "document Test" or "Test document"; (None, rest) when no kind word frames it."""
    for form in (_KIND_FIRST, _KIND_LAST):
        shaped = form.match(rest)
        if shaped:
            return _KINDS[re.sub(r"\s+", " ", shaped.group("kind").lower())], shaped.group("name").strip(_QUOTES)
    return None, rest


def _unarticled(text: str) -> str:
    return re.sub(r"^(?:the|my|a|an)\s+", "", text, flags=re.I)


#: "my" and one to four words, the last not a plural ("my tasks", "my notes" are lists, not titles) or a question word.
_OWN_TITLE = re.compile(r"^my\s+(?:(?!(?:about|everything|anything|all|what|where|how|who|when|why|which|more|less)\b)[\w'-]+\s+){0,3}(?![\w'-]*(?<!s)s\b)[\w'-]+$", re.I)


def _is_a_topic(verb: str, rest: str, kind: str | None, quoted: bool, raw: str = "") -> bool:
    """A bare phrase that is a topic or a question, not a title: "find passport", "open everything about X"."""
    if kind == "note" and re.match(r"(?i:about|where|which|that|mentioning|containing)\b|(?:on|with|from|of|for)\b", rest):
        return True  # "open the note about the boiler", "find my note on blood pressure": the note search's
    if kind == "note" and (rest.isdigit() or re.search(r"\snote$", raw, re.I)):
        return True  # "open note 12", "open my passport note": the note act's, with its number and its follow-ons
    if kind is not None or quoted:
        return not rest
    if note_recency.counted_listing(rest):
        return True  # "pull up the dozen notes I wrote most recently": rows to list, not a title (L-general-720)
    if _OWN_TITLE.match(rest) and verb in _OPEN_VERBS:
        return False  # "open my resume": a title said with "my", looked up in documents and notes before any note's words (L-chat-947)
    return not rest or verb in ("find", "show me") or bool(_TOPIC.match(rest))


def read(text: str) -> dict | None:
    """{"intent": "open_object", "verb", "name", "kind", "full"} for "open the document Test Document", else None.

    "find" and "show me" read only with a kind word or a quoted name (a bare "find passport" stays the note
    search, a bare "show me my tasks" stays a question for the composer); "open" and "go to" read bare too."""
    found = _ASK.match(" ".join((text or "").split()))
    if not found:
        return None
    verb = found.group("verb").lower()
    rest = found.group("rest").strip()
    quoted = len(rest) > 1 and rest[0] in "\"“‘'" and rest[-1] in "\"”’'"
    rest = rest.strip(_QUOTES)
    if not rest or rest.lower().removesuffix(" tab").removesuffix(" page").removesuffix(" view") in _surfaces():
        return None
    if re.match(toolwords.WEB_ADDRESS, rest, re.I):
        return None  # a web address is a page to open: "I found no note called https://..." (L-general-720)
    if verb in _OPEN_VERBS and (dated := _BY_DAY.match(rest)):
        return {"intent": "open_object", "verb": verb, "name": rest, "kind": "note", "full": rest, "day": dated["day"]}
    kind, name = _split_kind(rest)
    if _is_a_topic(verb, name, kind, quoted, rest):
        return None
    return {"intent": "open_object", "verb": verb, "name": _unarticled(name), "kind": kind, "full": _unarticled(rest)}


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())




def _matches(rows: list[dict], name: str) -> list[dict]:
    """The rows `name` means: an exact title (case folded) alone, else every row that has all its words."""
    low = " ".join(_words(name))
    exact = [r for r in rows if " ".join(_words(r["title"])) == low]
    if exact:
        return exact
    wanted = _words(name)
    near = [r for r in rows if wanted and all(w in _words(r["title"]) for w in wanted)]
    return near or [r for r in rows if low and low in " ".join(_words(r["title"]))]


def _document_rows(session: Session) -> list[dict]:
    from tessellate.core.database import Document

    rows = session.execute(select(Document.id, Document.title).where(Document.is_private.is_(False))).all()
    return [{"kind": "document", "id": doc_id, "title": title or "Untitled"} for doc_id, title in rows]


def _board_rows(session: Session) -> list[dict]:
    """Boards and mind maps, with private and binned ones left out."""
    from tessellate.entry import boards
    from tessellate.entry.manager_text import extract_title

    rows: list[dict] = []
    for entry, board_type in boards.listed(session):
        if not entry.is_private and not entry.is_deleted:
            title = extract_title(entry.content) or entry.content.strip()[:40] or f"Note {entry.id}"
            rows.append({"kind": "map" if board_type == "map" else "board", "id": entry.id, "title": title})
    return rows


def _note_rows(session: Session, board_ids: set[int]) -> list[dict]:
    from tessellate.ai import study  # the one reader of a note's name (composer_frame.note_title's own)
    from tessellate.core.database import Entry

    entries = session.scalars(select(Entry).where(Entry.is_private.is_(False), Entry.is_deleted.is_(False)).order_by(Entry.id.desc()).limit(2000))
    return [{"kind": "note", "id": e.id, "title": study.title_of(e.content or "", size=120)} for e in entries if e.id not in board_ids and not getattr(e, "is_board", False)]


def _candidates(session: Session, kind: str | None) -> list[dict]:
    """Every openable thing of the kind said (every kind when none), private and binned ones left out."""
    rows = _document_rows(session) if kind in (None, "document") else []
    if kind in (None, "board", "map"):
        rows += [r for r in _board_rows(session) if kind in (None, r["kind"])]
    if kind in (None, "note"):
        rows += _note_rows(session, {r["id"] for r in rows if r["kind"] in ("board", "map")})
    return rows


_KIND_NAME = {"note": "note", "document": "document", "board": "board", "map": "mind map"}
#: The verbs that ask for the thing itself: "find" and "show me" may mean a list, so they stay buttons.
_OPEN_VERBS = {"open", "open up", "go to", "take me to", "pull up", "bring up", "jump to"}


def panel(parsed: dict | None, items: list[dict]) -> dict:
    """The open act's buttons (reply-kit.js `replyOpenPanel`). One thing named with an open verb is opened
    at once (`open_now`, L-chat-313): 'Open “I had three lectures for my…”', typed or a chip, is the act."""
    now = len(items) == 1 and str((parsed or {}).get("verb") or "").lower() in _OPEN_VERBS
    return {"type": "panel", "panel": "open_items", "items": items, **({"open_now": True} if now else {})}


def plan(session: Session, parsed: dict) -> dict:
    """{"line", "open": [{kind, id, title}]} for the things named. A title that is the whole phrase wins ("Test
    Document" is a document called that, not a document called "Test"); else the kind said narrows the rows."""
    if parsed.get("day"):
        return _offered(_written_on(session, parsed["day"]), parsed)
    every = [r for r in _candidates(session, None) if r["title"]]
    whole = " ".join(_words(parsed.get("full") or parsed["name"]))
    found = [r for r in every if " ".join(_words(r["title"])) == whole]
    if not found:
        kinds = {"map": ("map",), "board": ("board",), "document": ("document",), "note": ("note",)}.get(parsed["kind"], ("note", "document", "board", "map"))
        found = _matches([r for r in every if r["kind"] in kinds], parsed["name"])
    return _offered(found, parsed)


def _day_typed(said: str, today: date) -> tuple[int, int, int] | None:
    """(year, month, day) of the words `_BY_DAY` took; a day with no year is this year's, as `day_said` says it."""
    word = said.casefold()
    if word in ("today", "yesterday"):
        day = today - timedelta(days=word == "yesterday")
        return day.year, day.month, day.day
    if not (found := re.fullmatch(_DAY, said, re.I)):
        return None
    if found["y3"]:
        return int(found["y3"]), int(found["m3"]), int(found["d3"])
    month = [m[:3].casefold() for m in MONTHS].index((found["m"] or found["m2"])[:3].casefold()) + 1
    return int(found["y"] or found["y2"] or today.year), month, int(re.match(r"\d+", found["d"] or found["d2"])[0])


def _written_on(session: Session, said: str) -> list[dict]:
    """The notes written on the day `said` names."""
    from tessellate.core import deps
    from tessellate.core.config import loaded_users_clock, user_now
    from tessellate.core.database import Entry

    wanted = _day_typed(said, user_now(deps.get_config()).date())
    rows = {r["id"]: r for r in _note_rows(session, {r["id"] for r in _board_rows(session)}) if r["title"]}
    made = session.execute(select(Entry.id, Entry.created_at).where(Entry.id.in_(rows))).all()
    return [rows[i] for i, at in made if (on := loaded_users_clock(at).date()) and (on.year, on.month, on.day) == wanted]


def _offered(found: list[dict], parsed: dict) -> dict:
    """The line and buttons for what was found: none, one, or a pick."""
    found = found[:MAX_BUTTONS]
    if not found:
        what = _KIND_NAME[parsed["kind"]] if parsed["kind"] else "note, document, board or mind map"
        return {"line": f"I found no {what} called “{parsed['name']}”."}
    if len(found) == 1:
        one = found[0]
        return {"line": f"That is the {_KIND_NAME[one['kind']]} “{one['title']}”.", "open": found}
    return {"line": f"{len(found)} things match “{parsed['name']}”. Pick one to open it:", "open": found}


#: Which acts open what they made (L-chat-376). Rule: a thing you will work in (a meeting, a document, a board)
#: opens; a reminder, tag, pin or plain note stays put, since its Done line already says it. The page maps
#: `kind` to an opener in `chatOpenActTarget`.
_OPENS = {"create_document": ("document", "id"), "create_mindmap": ("map", "board_id")}


def open_target(name: str, result: dict) -> dict | None:
    """{"kind", "id"} for the thing this step made and a person works in, else None."""
    if name == "start_meeting" and result.get("id") is not None:
        return {"kind": "meeting", "id": result["id"]}
    kind, key = _OPENS.get(name, (None, None))
    return {"kind": kind, "id": result[key]} if kind and result.get(key) is not None else None
