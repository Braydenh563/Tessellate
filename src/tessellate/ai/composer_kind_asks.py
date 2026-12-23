"""A question that names a kind of item and, usually, a subject: "which pdfs deal with the
lighthouse", "any targets to do with running", "who do I know at Acme" (L-chat-2880; the owner,
2026-12-22: "all app items and things should be able to show in the matching records and be
retrieved by the composer and ai").

One reading for every kind: a frame ("which", "do I have any", "show me"), the kind's word, a
word that ties it to a subject, the subject. The whole message has to fit, so a sentence that only
mentions a kind is left to the other readers. Contacts and saved links are also listed when named
alone, having no list reader of their own.

Asked after the records reader (`api/chat_extra`), which keeps what it already reads ("documents
about harbor" as a dated list). The words are found by Find anything's own engine."""

from __future__ import annotations

import logging
import re
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import activity, composer_reminders
from tessellate.core import shortcut_keys

log = logging.getLogger(__name__)

#: (kind said, its words, the index kinds searched; contacts are not in the index)
_KINDS = (
    ("diagram", r"diagrams?|flow ?charts?", ("diagram",)),
    ("code", r"code files?|source files?|scripts?", ("code",)),
    ("document", r"documents?|docs?", ("document", "diagram", "code")),
    ("board", r"(?:white ?)?boards?|canvas(?:es)?", ("board",)),
    ("map", r"(?:mind ?)?maps?", ("map",)),
    ("image", r"pictures?|images?|photo(?:graph)?s?|screenshots?|pics?", ("image",)),
    ("file", r"files?|pdfs?|spreadsheets?|attachments?|uploads?", ("file", "image")),
    ("recording", r"recordings?|voice (?:memos?|notes?)|audio (?:files?|clips?)", ("recording",)),
    ("bookmark", r"bookmarks?|(?:saved )?(?:web ?)?links?|web ?pages?|web ?sites?", ("bookmark",)),
    ("goal", r"goals?|targets?|objectives?", ("goal",)),
    ("reminder", r"reminders?|alerts?", ("reminder",)),
    ("task", r"tasks?|to[- ]?dos?|action items?", ("reminder", "goal")),
    ("contact", r"contacts?|address book|people", ()),
)
_WORD = {"code": "code file", "map": "mind map", "task": "task", "bookmark": "bookmark"}
_LISTED_ALONE = ("contact", "bookmark")

_LEAD = r"(?:(?:hey|ok|so|and|please|pls|can you|could you|would you)[, ]+)*"
_FRAME = (
    r"(?:(?:what|which)(?: (?:are|is))?|(?:do|have) (?:i|we)(?: (?:have|got|saved|added|made|set(?: up)?))?|(?:is|are) there|"
    r"(?:show|list|find|give|get|fetch|see|display|pull up|bring up)(?: me)?)"
)
_DET = r"(?:(?:all|any|a|an|some|of|my|the|our|every)\b ?)*"
_HAD = r"(?: (?:do (?:i|we) have|have (?:i|we) (?:got|saved|added|made)|are there|i(?:'ve| have)(?: got| saved| added| made)?|i (?:saved|added|made)))?"
_TIE = (
    r"(?:that (?:are |is )?(?:about|mention(?:s)?|talks? about|says?|covers?|contains?|involves?|names?|deals? with|relates? to)|"
    r"which (?:are about|mentions?|covers?|contains?|involves?)|about|on|regarding|concerning|mentioning|mentions?|covering|containing|"
    r"involving|involves?|with|for|of|around|to do with|deals? with|dealing with|relat(?:e|es|ed|ing) to|connected (?:to|with)|"
    r"(?:talking|talk|speaking) about)"
)
_NOUN = "|".join(f"(?P<{kind}>{words})" for kind, words, _ in _KINDS)
_ASKED = re.compile(
    rf"^{_LEAD}(?:{_FRAME} )?{_DET}(?:{_NOUN}){_HAD}(?: {_TIE} (?:(?:the|my|a|an|our) )?(?P<subject>.+?))?{_HAD}(?: (?:please|at all))?$"
)
#: "Who do I know at Acme": the contacts, asked by where or what they are.
_KNOW = re.compile(rf"^{_LEAD}(?:who (?:do|did) i know|do i know (?:anyone|anybody|someone)) (?:at|from|in|with) (?:(?:the|my) )?(?P<subject>.+)$")
#: "Have we chatted about the roof": an earlier chat, by what was said in it.
_CHATTED = re.compile(
    rf"^{_LEAD}(?:did|have|had) (?:i|we) (?:ever )?(?:ask(?:ed)?(?: (?:you|atlas))?|chat(?:ted)?|talk(?:ed)? to (?:you|atlas))"
    r"(?: (?:anything|something))? (?:about|on) (?:(?:the|my|a|an) )?(?P<subject>.+?)(?: before| yet)?$"
)
#: A subject that is a state, a pronoun or a measure is another reader's question, not words to find.
_NOT_A_SUBJECT = re.compile(
    r"^(?:(?:the )?(?:most|fewest|least|biggest|smallest|largest|highest|lowest|latest|newest|oldest|last|next)\b|more\b|less\b|"
    r"fewer\b|over\b|under\b|no\b|a table\b|tables?\b|(?:it|its|that|this|these|those|them|they|me|each|one)\b)|"
    r"\b(?:due|overdue|done|open|finished|completed|pending|outstanding|and how|how many)\b"
)


def read(typed: str, today: date | None = None) -> tuple[str, str] | None:
    """(kind, subject) of the question, the subject "" for a list of contacts or links; else None."""
    text = " ".join(str(typed or "").lower().replace("?", " ").split()).strip(" .!")
    if len(text) > 120:
        return None
    if found := _KNOW.match(text):
        kind, subject = "contact", found.group("subject")
    elif found := _CHATTED.match(text):
        kind, subject = "chat", found.group("subject")
    elif found := _ASKED.match(text):
        kind = next(kind for kind, _, _ in _KINDS if found.group(kind))
        subject = found.group("subject") or ""
    else:
        return None
    if not subject:
        return (kind, "") if kind in _LISTED_ALONE else None
    if len(subject.split()) > 6 or _NOT_A_SUBJECT.search(subject) or (today and activity._window(subject, today)):
        return None
    return kind, subject


def lists_alone(typed: str) -> bool:
    """Contacts or links named alone: not a table of records, this module's list."""
    asked = read(typed)
    return bool(asked) and not asked[1]


def listing(session: Session, typed: str) -> str | None:
    """"List all my contacts", "what are my bookmarks"."""
    asked = read(typed)
    if not asked or asked[1]:
        return None
    kind = asked[0]
    rows = _all_contacts(session) if kind == "contact" else _all_bookmarks(session)
    if not rows and re.search(r"\bpeople\b", typed, re.I):
        return None  # "my people" with no contacts kept: the people the notes name (`list_entities`)
    if not rows:
        return f"You have no {kind}s yet."
    return f"You have {_counted(kind, len(rows))}:\n\n" + _lines(rows)


def named(session: Session, typed: str) -> str | None:
    """A message that is only an item's or a contact's name (L-chat-2881): the item, linked."""
    from tessellate.ai import composer_items
    from tessellate.core import deps
    from tessellate.search import extras

    wanted = " ".join(typed.lower().split()).strip(" ?.!")
    if not wanted:
        return None
    kinds = tuple(sorted({kind for _, _, index in _KINDS for kind in index}))
    rows = [
        f"the {said} {_link(composer_items.hit_address(said, hit), hit.ref_id, hit.title)}"
        for hit in _hits(session, wanted, kinds)
        if hit.title.lower() == wanted and (said := composer_items.hit_kind(session, hit))
    ]
    rows += [
        f"the contact {_link('contact', int(hit['id']), hit['title'])}"
        for hit in extras.find(session, deps.get_config(), wanted, ["contact"])
        if hit["title"].lower() == wanted
    ]
    return "You have this by that name:\n\n" + _lines(rows) if rows else None


def events(session: Session, typed: str, now: datetime) -> list[dict] | None:
    """The items of the kind asked about the subject asked, or None when the question is not one."""
    try:
        return _events(session, typed, now)
    except Exception:  # noqa: BLE001  # a reader's failure leaves the question to the older readers
        log.exception("chat: the kind and subject reader failed")
        return None


def _events(session: Session, typed: str, now: datetime) -> list[dict] | None:
    asked = read(typed, now.date())
    if not asked or not asked[1]:
        return None
    kind, subject = asked
    if kind == "reminder" and composer_reminders.asks_for_one(typed):
        return None  # "do I have a reminder about rent": when it is due is the answer, the reminder reader's
    if kind == "chat":
        rows = _chats(session, subject, typed)
        #: No chat said it: the notes may, so the question goes on to the older readers.
        return [{"type": "answer", "delta": f"You asked about “{subject}” before:\n\n" + _lines(rows)}] if rows else None
    rows = _found_contacts(session, subject) if kind == "contact" else _found(session, kind, subject)
    if kind == "task":
        rows += _open_lines(session, subject)
    word = _WORD.get(kind, kind)
    if not rows:
        return [{"type": "answer", "delta": f"No {word} matches “{subject}”. Find anything{shortcut_keys.brackets('findAnything')} searches every kind at once."}]
    return [{"type": "answer", "delta": f"You have {_counted(kind, len(rows))} about “{subject}”:\n\n" + _lines(rows)}]


_SHOWN = 8


def _counted(kind: str, n: int) -> str:
    word = _WORD.get(kind, kind)
    return f"one {word}" if n == 1 else f"{activity._n(n)} {word}s"


def _lines(rows: list[str]) -> str:
    more = [f"\nFind anything{shortcut_keys.brackets('findAnything')} lists the other {activity._n(len(rows) - _SHOWN)}."] if len(rows) > _SHOWN else []
    return "\n".join([f"- {row}" for row in rows[:_SHOWN]] + more)


#: Addresses the peek's writer (`activity._link`) has no line for (router.js `ROUTE_OBJECTS`).
_ADDRESS = {"reminder": "reminders", "goal": "notes/goals", "bookmark": "library/links", "contact": "library/contacts", "chat": "chat"}


def _link(kind: str, ident: int, title: str) -> str:
    title = " ".join(str(title).replace("[", "(").replace("]", ")").split())
    path = _ADDRESS.get(kind)
    return f"[{title}](#/{path}/{ident})" if path else activity._link(kind, ident, title)


def _hits(session: Session, subject: str, kinds: tuple[str, ...]) -> list:
    from tessellate.search import engine

    return engine.search(session, subject, kinds=list(kinds), limit=30, hybrid=False)


def _found(session: Session, kind: str, subject: str) -> list[str]:
    from tessellate.ai import composer_items

    kinds = next(kinds for name, _, kinds in _KINDS if name == kind)
    out = []
    for hit in _hits(session, subject, kinds):
        said = composer_items.hit_kind(session, hit)
        #: A picture on a note is addressed as the attachment it is (`composer_items.hit_address`).
        link = _link(composer_items.hit_address(said, hit), hit.ref_id, hit.title)
        out.append(f"the {said} {link}" if kind == "task" else link)
    return out


def _chats(session: Session, subject: str, typed: str) -> list[str]:
    """The earlier chats and Ask turns that said it, never this question's own turn."""
    mine = " ".join(typed.lower().split()).strip(" ?.!")
    out = []
    for hit in _hits(session, subject, ("chat",)):
        if " ".join(hit.title.lower().split()).strip(" ?.!") == mine:
            continue
        #: An Ask turn has no address; a saved chat does.
        out.append(_link("chat", hit.ref_id, hit.title) if hit.source == "conversations" else f"“{hit.title}” (in Ask)")
    return out


def _found_contacts(session: Session, subject: str) -> list[str]:
    from tessellate.core import deps
    from tessellate.search import extras

    hits = extras.find(session, deps.get_config(), subject, ["contact"])
    return [_link("contact", int(hit["id"]), hit["title"]) for hit in hits]


def _all_contacts(session: Session) -> list[str]:
    from tessellate.search import extras

    return [_link("contact", contact.id, contact.name) for contact, _ in extras.contacts(session)]


def _all_bookmarks(session: Session) -> list[str]:
    from tessellate.core.database import Bookmark

    rows = session.scalars(select(Bookmark).order_by(Bookmark.id.desc())).all()
    return [_link("bookmark", row.id, row.title or row.url) for row in rows]


def _open_lines(session: Session, subject: str) -> list[str]:
    """Unticked checklist lines whose words, or whose note's title, hold every word of the subject."""
    from tessellate.ai import study
    from tessellate.core.database import Entry

    words = re.findall(r"[\w'-]+", subject)
    notes = session.scalars(select(Entry).where(
        Entry.is_board == False, Entry.is_deleted == False, Entry.is_private == False,  # noqa: E712
        Entry.content.contains("[ ]")).order_by(Entry.id.desc()))
    out = []
    for note in notes:
        title = activity._title_of(note.content)
        out += [f"{task} ({_link('note', note.id, title)})" for task in study.open_tasks(note.content)
                if all(word in f"{task} {title}".lower() for word in words)]
    return out
