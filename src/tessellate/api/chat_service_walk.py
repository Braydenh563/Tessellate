"""The "pick up" offer and its walk-through (L-chat-700).

The composer's "Want to pick up “X” where you left it?" is an offer, so it can be taken: its chips are
Open it, Go through it and Not now, and a bare yes goes through the note. The offer lives in the turn's
frame (`pickup`), which the page sends back with the history, so no server state is held. "Go through"
walks the note's open checklist items one at a time (`walk` in the frame: the note and how many open items
were skipped); Done ticks the item and Edit rewrites it through the usual locked note edit with Undo.
"""

from __future__ import annotations

import re

from tessellate.ai import act_steps, composer_frame, composer_talk, task_acts
from tessellate.api.chat_agent import run_card_events
from tessellate.api.chat_attach import _attached_notes
from tessellate.repo import chat_pool as chat_pool_repo

CHIPS = ("Open it", "Go through it", "Not now")
WALK_CHIPS = ["Done", "Skip", "Edit"]
_GO = re.compile(r"^(?:please\s+)?(?:go through|walk me through|go over|run through)\s+(?P<t>.+?)\W*$", re.I)
_IT = frozenset({"it", "this", "that", "this note", "that note", "the note", "my note"})
_OPEN_IT = re.compile(r"^(?:please\s+)?open it\W*$", re.I)
_NOT_NOW = re.compile(r"^(?:not now|no|nope|no thanks|no thank you|later|maybe later|not yet)\W*$", re.I)
_NEXT = re.compile(r"^(?:skip|skip it|skip this|next|next one|go on|carry on)\W*$", re.I)
_DONE = re.compile(r"^(?:done|done it|done with (?:it|this)|mark (?:it |this )?done|tick (?:it|this)(?: off)?)\W*$", re.I)
_EDIT = re.compile(r"^(?:edit|edit it|edit this|change it|reword it)\W*$", re.I)


def pickup_frame(note_id: int) -> dict:
    return {"pickup": {"note_id": int(note_id)}}


def with_pickup(req, result: dict) -> None:  # noqa: ANN001
    """The turn's frame carries the offer it just made, so the next turn's "yes" can take it."""
    if req.tip_note:
        result["frame"] = {**(result.get("frame") or {}), **pickup_frame(req.tip_note)}


def offer_chips(req) -> tuple[str, ...]:  # noqa: ANN001
    """The offer's chips, on the turn that makes it."""
    return CHIPS if req.tip_note else ()


def _last_frame(req) -> dict:  # noqa: ANN001
    """The frame of the turn just before: an offer is taken up by the next turn only."""
    last = (req.history or [{}])[-1] if req.history else {}
    return last.get("frame") if isinstance(last.get("frame"), dict) else {}


def _note(req, note_id: int):  # noqa: ANN001, ANN202
    found = _attached_notes(req.session, [note_id]) if note_id else []
    return found[0] if found else None


#: A bullet or numbered line that is no checkbox, ticked or not: the items of a plain list (L-chat-1603).
_PLAIN = re.compile(r"^(?P<lead>[ \t]*(?:[-*+]|\d+[.)])[ \t]+)(?!\[[ xX]\])(?P<item>\S(?:[^\n]*[^ \t\n])?)[ \t]*$", re.MULTILINE)


def open_items(content: str) -> list[re.Match]:
    """The unticked checklist lines of a note, in order; a note with no unticked box walks its plain list lines."""
    boxes = list(task_acts._BOX.finditer(content or ""))
    return boxes or list(_PLAIN.finditer(content or ""))


def _titled(req, name: str):  # noqa: ANN001, ANN202
    """The one note titled `name`, else None."""
    name = name.strip(" “”\"'")
    if not name:
        return None
    rows = [e for e in chat_pool_repo.containing_text(req.session, name, 80) if composer_frame.note_title(e.content or "").strip().lower() == name.lower()]
    return rows[0] if len(rows) == 1 else None


def _step_events(note, skip: int) -> list[dict]:  # noqa: ANN001
    """The open item `skip` places down the note's list, with its three chips; or the end of the walk."""
    title = composer_frame.note_title(note.content or "")
    items = open_items(note.content)
    if skip >= len(items):
        said = f"That was the last open item in “{title}”." if skip else f"“{title}” has no open items."
        return [{"type": "answer", "delta": said}, {"type": "offer", "offer": {"kind": "ask", "label": "", "asks": [f"Open “{title}”"]}}]
    item = items[skip].group("item")
    return [
        {"type": "answer", "delta": f"Open item {skip + 1} of {len(items)} in “{title}”:\n\n{item}"},
        {"type": "frame", "frame": {"walk": {"note_id": note.id, "skip": skip}}},
        {"type": "offer", "offer": {"kind": "ask", "label": "", "asks": list(WALK_CHIPS)}},
    ]


def _rewritten(note, skip: int, line: str) -> list[dict]:  # noqa: ANN001
    """The edit step that puts `line` where the open item `skip` stands."""
    m = open_items(note.content)[skip]
    return [act_steps.locked_edit(note.id, note.content, note.content[: m.start()] + line + note.content[m.end():])]


def _act(req, note, skip: int, line: str, label: str) -> list[dict]:  # noqa: ANN001
    done = run_card_events(req.session, label, _rewritten(note, skip, line), [], None)
    req.session.expire_all()
    fresh = _note(req, note.id) or note
    return [*done, *_step_events(fresh, skip)]


def rewrite(req) -> None:  # noqa: ANN001
    """"Open it" after the offer is the open act on that note's title."""
    pick = _last_frame(req).get("pickup")
    if pick and _OPEN_IT.match((req.question or "").strip()) and (note := _note(req, int(pick.get("note_id") or 0))):
        req.question = f"open “{composer_frame.note_title(note.content or '')}”"


def events(req) -> list[dict] | None:  # noqa: ANN001
    """This turn's answer when it takes up the pick-up offer or moves the walk along, else None."""
    question = (req.question or "").strip()
    frame = _last_frame(req)
    if frame.get("walk"):
        return _walk_turn(req, frame["walk"], question)
    pick = frame.get("pickup") or {}
    note = _note(req, int(pick.get("note_id") or 0)) if pick else None
    if note is not None and _NOT_NOW.match(question):
        return [{"type": "answer", "delta": f"Okay, I will leave “{composer_frame.note_title(note.content or '')}” for now."}]
    go = _GO.match(question)
    target = go.group("t").lower() if go else ""
    if note is not None and (composer_talk.is_yes(question) or target in _IT):
        return _step_events(note, 0)
    note = _asked_note(req, go.group("t"), target) if go else None
    return _step_events(note, 0) if note is not None else None


def _asked_note(req, said: str, target: str):  # noqa: ANN001, ANN202
    """The note a typed "go through ..." names: the open one for "it", else the one titled so."""
    if target not in _IT:
        return _titled(req, said)
    if not req.body.note_ids and req.body.open_note_id:
        return _note(req, req.body.open_note_id)
    return None


def _walk_turn(req, walk: dict, question: str) -> list[dict] | None:  # noqa: ANN001
    note = _note(req, int(walk.get("note_id") or 0))
    skip = max(0, int(walk.get("skip") or 0))
    if note is None:
        return None
    items = open_items(note.content)
    if walk.get("editing") and skip < len(items) and question and not _NEXT.match(question):
        text = " ".join(question.split())[:200]
        m = items[skip]
        return _act(req, note, skip, f"{m.group('lead')}[ ] {text}", f"Reword “{m.group('item')}”")
    if _EDIT.match(question) and skip < len(items):
        return [
            {"type": "answer", "delta": f"What should “{items[skip].group('item')}” say instead? Type the new wording."},
            {"type": "frame", "frame": {"walk": {"note_id": note.id, "skip": skip, "editing": True}}},
            {"type": "offer", "offer": {"kind": "ask", "label": "", "asks": ["Skip"]}},
        ]
    if _NEXT.match(question):
        return _step_events(note, skip + 1)
    if _DONE.match(question) and skip < len(items):
        m = items[skip]
        return _act(req, note, skip, f"{m.group('lead')}[x] {m.group('item')}", f"Mark “{m.group('item')}” done")
    return None


def greeting_events(req) -> list[dict]:  # noqa: ANN001
    """A hello with a note open is where the offer to pick it up belongs: the line, its chips and the frame that lets a yes take it."""
    from tessellate.ai import composer_aware
    from tessellate.api.chat_said import _awareness, _reply_seed

    if not (req.body.screen and req.body.open_note_id):
        return []
    recent, seed = _reply_seed(req)
    aware = _awareness(req)
    line = composer_aware.closing(aware, f"{seed}:{req.question}", recent, asked=req.question or "")
    if not composer_aware.resumes(aware, line):
        return []
    return [{"type": "tip", "text": line}, {"type": "frame", "frame": pickup_frame(req.body.open_note_id)}, {"type": "offer", "offer": {"kind": "ask", "label": "", "asks": list(CHIPS)}}]
