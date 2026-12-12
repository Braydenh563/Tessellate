"""Acts on what the app holds besides notes (L-chat-389 to 392): rename or copy a board, export a note,
change a setting, reopen a saved quiz or deck, and schedule a session as a reminder.

Same shape as `surface_acts`: the reader finds the sentence, the planner resolves the name against the
notebook and draws the card that waits for Confirm (or a typed yes, `ai/consent.py`). Nothing here writes
until a card runs. The steps are this module's own (`OWN_STEPS`): each returns the inverse Undo runs.
Page-side settings (the corner companion, the text size) are kept in the browser, so their step only
acknowledges them: the page applies the value and patches the Undo with the one it replaced
(ask-compose.js `applySettingSteps`), as it does for the theme.
"""

from __future__ import annotations

import difflib
import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.lazyre import lazy_compile

INTENTS = frozenset({"board_rename", "board_copy", "note_export", "set_setting", "study_open"})
OWN_STEPS = frozenset({"rename_board", "copy_board", "export_note", "set_setting", "open_study"})

_LEAD = r"^(?:(?:please|pls|can you|could you|would you)\s+)*"
_BOARD_WORD = r"(?:board|mind ?map|map)"
_NO_NAME = frozenset({"a", "an", "the", "my", "this", "that", "it", "all", "every", "note", "notes"})
_PREPOSITION_END = lazy_compile(r"\b(?:on|in|off|from|of|to|onto|into|the|a|an|my)$", re.I)

_RENAME = lazy_compile(rf"{_LEAD}(?:rename|retitle)\s+(?:the |my )?(?P<old>.+?)\s+{_BOARD_WORD}\s+(?:to|as)\s+(?P<new>.+)$", re.I)
_RENAME_NAMED = lazy_compile(rf"{_LEAD}change the name of\s+(?:the |my )?(?P<old>.+?)\s+{_BOARD_WORD}\s+to\s+(?P<new>.+)$", re.I)
_COPY = (
    lazy_compile(rf"{_LEAD}(?:duplicate|copy|clone)\s+(?:the |my )?(?P<n>.+?)\s+{_BOARD_WORD}$", re.I),
    lazy_compile(rf"{_LEAD}make a copy of\s+(?:the |my )?(?P<n>.+?)\s+{_BOARD_WORD}$", re.I),
)
_EXPORT = lazy_compile(
    rf"{_LEAD}(?:export|download)\s+(?:the |my )?(?P<n>.+?)(?:\s+(?:note|document|doc))?(?:\s+(?:as|to|in)\s+(?:a\s+)?(?P<f>markdown|md|text|txt|pdf|html|word|docx))?$", re.I)
_MARKDOWN = frozenset({"", "markdown", "md", "text", "txt"})
_SCHEDULE = lazy_compile(
    rf"{_LEAD}(?:schedule|book|set up|plan)\s+(?:in\s+)?(?:a |an |my |the |some )?(?P<what>[\w' -]{{2,60}}?)\s+(?:for|on|at)\s+(?P<when>.+)$", re.I)
_NOT_A_SESSION = frozenset({"meeting", "call", "event", "appointment"})
_STUDY_OPEN = lazy_compile(
    rf"{_LEAD}(?:review|resume|continue|reopen|go back to|pick up)\s+(?:my |the |our |that |last )?(?P<what>[\w' -]{{0,60}}?)\s*(?P<kind>flash\s?-?cards?|decks?|quiz(?:zes)?)(?:\s+again)?$", re.I)

_TURN = (
    lazy_compile(rf"{_LEAD}(?:turn|switch|set)\s+(?P<on>on|off)\s+(?:the |my )?(?P<what>.+)$", re.I),
    lazy_compile(rf"{_LEAD}(?:turn|switch)\s+(?:the |my )?(?P<what>.+?)\s+(?P<on>on|off)$", re.I),
    lazy_compile(rf"{_LEAD}(?P<on>enable|disable|stop|start)\s+(?:the |my )?(?P<what>.+)$", re.I),
)
_TEXT_STEP = lazy_compile(
    rf"{_LEAD}(?:make|set|turn|increase|decrease|reduce|raise|lower|bump)\s+(?:up\s+)?(?:the |my )?(?:text|font|writing|type)(?:\s+size)?\s*(?:a bit |a little |much )?(?:to |up |down )?"
    r"(?P<how>bigger|larger|smaller|small|normal|large|big|up|down)$", re.I)
_TEXT_SIZE = lazy_compile(rf"{_LEAD}(?:make|set|change)\s+(?:the |my )?(?:text|font) size\s+(?:to\s+)?(?P<how>bigger|larger|smaller|small|normal|large)$", re.I)
_PERSONA = (
    lazy_compile(rf"{_LEAD}(?:change|switch|set|swap)\s+(?:my |the )?persona\s+to\s+(?:the )?(?P<n>.+?)(?:\s+persona)?(?:\s+from now on)?$", re.I),
    lazy_compile(rf"{_LEAD}(?:use|switch to|be)\s+(?:the )?(?P<n>.+?)\s+persona(?:\s+(?:from now on|please))?$", re.I),
)

#: What a sentence calls each setting, in the order they are tried ("desktop companion" before "companion").
_NAMES = (
    ("desktop_companion", r"(?:desktop|tray|corner window) companion"),
    ("companion", r"(?:corner |little )?(?:companion|buddy|mascot)"),
    ("spelling", r"(?:spell ?check(?:er|ing)?|spelling(?: check(?:er|ing)?)?)"),
    ("grammar", r"(?:grammar(?: check(?:er|ing)?)?|proofreading)"),
    ("night", r"(?:night (?:run|shift|pass|job|work)|nightly (?:run|pass)|autonomous (?:optimi[sz]ation|tasks))"),
)

#: One setting: where it is kept (`server` is a preference, `page` the browser's), its key, the value for on and
#: off, how the card names it, and what Undo restores when nothing is known (the page patches in the real one).
SETTINGS: dict[str, dict] = {
    "companion": {"store": "page", "key": "avatar-buddy", "on": "persona", "off": "off", "noun": "the corner companion"},
    "desktop_companion": {"store": "server", "key": "desktop_companion", "on": True, "off": False, "noun": "the desktop companion", "default": False},
    "spelling": {"store": "server", "key": "spelling_variant", "on": "auto", "off": "off", "noun": "spell check", "default": "auto"},
    "grammar": {"store": "server", "key": "grammar_check", "on": True, "off": False, "noun": "grammar check", "default": True},
    "night": {"store": "server", "key": "autonomous_tasks_enabled", "on": True, "off": False, "noun": "the night run (autonomous optimisation)", "default": False},
}
_OFF_WORDS = frozenset({"off", "disable", "stop"})
_SIZES = ("small", "normal", "large")
_SIZE_WORD = {"bigger": "+1", "larger": "+1", "big": "+1", "up": "+1", "smaller": "-1", "down": "-1", "small": "small", "normal": "normal", "large": "large"}


def _text(value: str) -> str:
    return " ".join(value.split()).strip(" .!?\"'“”‘’")


def _named(value: str) -> str:
    name = _text(value)
    return "" if name.lower() in _NO_NAME or _PREPOSITION_END.search(name) else name


def _setting_named(words: str) -> str:
    said = _text(words).lower()
    return next((key for key, pattern in _NAMES if re.fullmatch(pattern, said)), "")


def _toggle(text: str) -> dict | None:
    for pattern in _TURN:
        if found := pattern.match(text):
            setting = _setting_named(found.group("what"))
            if setting:
                return {"intent": "set_setting", "setting": setting, "value": found.group("on").lower() not in _OFF_WORDS and found.group("on").lower() != "off"}
    return None


def _read_text_size(text: str) -> dict | None:
    found = _TEXT_STEP.match(text) or _TEXT_SIZE.match(text)
    return {"intent": "set_setting", "setting": "text", "value": _SIZE_WORD[found.group("how").lower()]} if found else None


def _read_persona(text: str) -> dict | None:
    for pattern in _PERSONA:
        if found := pattern.match(text):
            if name := _named(found.group("n")):
                return {"intent": "set_setting", "setting": "persona", "name": name}
    return None


def _read_board(text: str) -> dict | None:
    for pattern in (_RENAME, _RENAME_NAMED):
        if (found := pattern.match(text)) and (old := _named(found.group("old"))) and (new := _text(found.group("new"))):
            return {"intent": "board_rename", "name": old, "title": new}
    for pattern in _COPY:
        if (found := pattern.match(text)) and (name := _named(found.group("n"))):
            return {"intent": "board_copy", "name": name}
    return None


def _read_export(text: str) -> dict | None:
    found = _EXPORT.match(text)
    name = _named(found.group("n")) if found else ""
    return {"intent": "note_export", "name": name, "format": (found.group("f") or "markdown").lower()} if name else None


def _read_study(text: str) -> dict | None:
    found = _STUDY_OPEN.match(text)
    if not found:
        return None
    return {"intent": "study_open", "kind": "quiz" if found.group("kind").lower().startswith("quiz") else "deck", "name": _text(found.group("what"))}


def _read_session(text: str, reminder) -> dict | None:  # noqa: ANN001
    found = _SCHEDULE.match(text)
    what = _text(found.group("what")) if found else ""
    if not what or what.split()[-1].lower() in _NOT_A_SESSION or not what.lower().endswith(("session", "class", "lesson", "workout", "review")):
        return None
    said = reminder(f"remind me to have a {what} {found.group('when')}")
    return said if said and said.get("intent") == "reminder" else None


def read(text: str, reminder) -> dict | None:  # noqa: ANN001
    """The act `text` is, or None. `reminder` reads "remind me to ..." from a sentence."""
    for reader in (_read_board, _read_export, _read_study, _toggle, _read_text_size, _read_persona):
        if found := reader(text):
            return found
    return _read_session(text, reminder)


# --- plan -------------------------------------------------------------------------------


def _boards(session: Session) -> dict[str, int]:
    from tessellate.core.database import Entry
    from tessellate.entry.manager_text import extract_title

    rows = session.scalars(select(Entry).where(Entry.is_board.is_(True), Entry.deleted_at.is_(None), Entry.is_private.is_(False)))
    return {title: e.id for e in rows if (title := extract_title(e.content))}


def _one(titles: dict[str, int], wanted: str, what: str) -> tuple[str | None, str]:
    from tessellate.ai.surface_acts import _one as one

    name, why = one(list(titles), wanted)
    if name is None:
        return None, f"I found no {what} called “{wanted}”." if why == "none" else why
    return name, ""


def _say(c: dict, label: str, steps: list[dict], items: list | None = None) -> dict:
    return {"line": c["confirm"](label), "card": c["card"](label, steps, [], items or [])}


def _plan_board(session: Session, parsed: dict, c: dict) -> dict:
    boards = _boards(session)
    name, why = _one(boards, parsed["name"], "board")
    if name is None:
        return {"line": why}
    if parsed["intent"] == "board_copy":
        return _say(c, f"Make a copy of the board “{name}”", [{"name": "copy_board", "arguments": {"board_id": boards[name]}}])
    return _say(c, f"Rename the board “{name}” to “{parsed['title']}”", [{"name": "rename_board", "arguments": {"board_id": boards[name], "title": parsed["title"][:100]}}])


def _plan_export(session: Session, parsed: dict, c: dict) -> dict:
    from tessellate.core.database import Document, Entry
    from tessellate.entry.manager_text import extract_title

    if parsed["format"] not in _MARKDOWN:
        return {"line": f"I export a note as markdown, not as {parsed['format']}: say export it as markdown."}
    notes = {extract_title(e.content): ("note", e.id) for e in session.scalars(select(Entry).where(Entry.deleted_at.is_(None), Entry.is_private.is_(False), Entry.is_board.is_(False))) if extract_title(e.content)}
    docs = {d.title: ("document", d.id) for d in session.scalars(select(Document).where(Document.deleted_at.is_(None), Document.is_private.is_(False)))}
    held = {**docs, **notes}
    name, why = _one({k: 0 for k in held}, parsed["name"], "note or document")
    if name is None:
        return {"line": why}
    kind, found = held[name]
    return _say(c, f"Export “{name}” as markdown and download it", [{"name": "export_note", "arguments": {"kind": kind, "id": found}}])


def _persona_names() -> list[str]:
    from tessellate.ai import librarian
    from tessellate.core import deps

    stored = [str(p.get("name") or "") for p in deps.get_config().get_preference("personas", []) or [] if isinstance(p, dict)]
    return list(dict.fromkeys([n for n in (*(str(p["name"]) for p in librarian.BUILTIN_PERSONAS), *stored) if n]))


def _persona(parsed: dict, c: dict) -> dict:
    names = _persona_names()
    wanted = parsed["name"].casefold()
    exact = [n for n in names if n.casefold() == wanted]
    near = exact or difflib.get_close_matches(parsed["name"], names, n=1, cutoff=0.6) or [n for n in names if wanted in n.casefold()][:1]
    if not near:
        return {"line": f"I have no persona called “{parsed['name']}”. The ones you have: {', '.join(names[:8])}."}
    from tessellate.core import deps

    key = "active_persona"
    step = {"name": "set_setting", "arguments": {"store": "server", "key": key, "value": near[0], "previous": deps.get_config().get_preference(key, "Atlas")}}
    return _say(c, f"Switch the persona to {near[0]}", [step])


def _plan_setting(parsed: dict, c: dict) -> dict:
    setting = parsed["setting"]
    if setting == "persona":
        return _persona(parsed, c)
    if setting == "text":
        how = parsed["value"]
        label = {"+1": "Make the text size larger", "-1": "Make the text size smaller"}.get(how, f"Set the text size to {how}")
        return _say(c, label, [{"name": "set_setting", "arguments": {"store": "page", "key": "fontsize", "value": how, "previous": "normal"}}])
    meta = SETTINGS[setting]
    from tessellate.core import deps

    value = meta["on"] if parsed["value"] else meta["off"]
    previous = deps.get_config().get_preference(meta["key"], meta["default"]) if meta["store"] == "server" else meta["off"] if parsed["value"] else meta["on"]
    label = f"{'Turn on' if parsed['value'] else 'Turn off'} {meta['noun']}"
    return _say(c, label, [{"name": "set_setting", "arguments": {"store": meta["store"], "key": meta["key"], "value": value, "previous": previous}}])


def _decks(session: Session, kind: str):  # noqa: ANN202
    from tessellate.api import study_sets
    from tessellate.repo import study as repo

    found = [(d, study_sets.marked(d)) for d in repo.marked_rows(session)]
    return sorted(((d, m) for d, m in found if m and m.get("kind") == kind), key=lambda pair: str(pair[0].updated_at or ""), reverse=True)


def _plan_study(session: Session, parsed: dict, c: dict) -> dict:
    kind = parsed["kind"]
    held = _decks(session, kind)
    word = "flashcards" if kind == "deck" else "quiz"
    wanted = re.sub(r"\b(?:my|the|saved|last)\b", " ", parsed.get("name") or "", flags=re.I).strip().casefold()
    held = [pair for pair in held if not wanted or wanted in pair[0].title.casefold()] or ([] if wanted else held)
    if not held:
        return {"line": f"You have no saved {word} yet. Say make flashcards from a note, or quiz me on a note, and it is kept in the Library."}
    doc, record = held[0]
    label = f"Reopen the saved {word} “{doc.title.split(': ', 1)[-1]}”"
    return _say(c, label, [{"name": "open_study", "arguments": {"document_id": doc.id, "kind": kind, "retake": str(record.get("retake") or "")}}])


def plan(session: Session, parsed: dict, c: dict) -> dict:
    """The line and card for one of `INTENTS`. `c` is `commands`' lending (`commands._parity_helpers`)."""
    intent = parsed["intent"]
    if intent in ("board_rename", "board_copy"):
        return _plan_board(session, parsed, c)
    if intent == "note_export":
        return _plan_export(session, parsed, c)
    if intent == "study_open":
        return _plan_study(session, parsed, c)
    return _plan_setting(parsed, c)


# --- steps ------------------------------------------------------------------------------


def _rename_board(session: Session, args: dict) -> dict:
    from tessellate.api import wb_boards
    from tessellate.core.database import Entry
    from tessellate.entry.manager_text import extract_title

    entry = session.get(Entry, int(args.get("board_id") or 0))
    if entry is None or not entry.is_board or entry.deleted_at is not None or entry.is_private:
        return {"error": "That board could not be found."}
    before = extract_title(entry.content) or "Untitled board"
    wb_boards.rename_board(entry.id, wb_boards.BoardRename(title=str(args["title"])), session)
    return {"label": f"Renamed the board “{before}” to “{args['title']}”", "undo": {"tool": "rename_board", "arguments": {"board_id": entry.id, "title": before}}}


def _copy_board(session: Session, args: dict) -> dict:
    from tessellate.api import wb_boards
    from tessellate.core.database import Entry, WhiteboardNode

    entry = session.get(Entry, int(args.get("board_id") or 0))
    if entry is None or not entry.is_board or entry.deleted_at is not None or entry.is_private:
        return {"error": "That board could not be found."}
    made = wb_boards.duplicate_board(entry.id, session)
    cards = [n.entry_id for n in session.scalars(select(WhiteboardNode).where(WhiteboardNode.board_id == made.id))]
    undo = {"tool": "batch", "steps": [{"tool": "delete_note", "arguments": {"note_id": note_id}} for note_id in (made.id, *cards)]}
    return {"label": f"Made a copy of the board, “{made.title}”", "undo": undo, "id": made.id}


def _export_note(session: Session, args: dict) -> dict:
    from tessellate.core.database import Document, Entry

    kind, found = str(args.get("kind") or "note"), int(args.get("id") or 0)
    row = session.get(Document if kind == "document" else Entry, found)
    if row is None or row.is_private or row.deleted_at is not None:
        return {"error": "That could not be found."}
    path = f"/documents/{found}/export.md" if kind == "document" else f"/entries/{found}/export.md"
    return {"label": "Started the markdown download", "open": {"kind": "export", "id": found, "path": path}}


def _set_server(session: Session, key: str, value) -> dict:  # noqa: ANN001
    from tessellate.api import routes_settings
    from tessellate.core import deps

    config = deps.get_config()
    routes_settings._apply_preference(config, session, key, value)
    session.commit()
    if key in routes_settings._AUTONOMOUS_PREFS:
        routes_settings._wake_autonomous(config, {key})
    return {}


def _set_setting(session: Session, args: dict) -> dict:
    store, key, value, previous = str(args.get("store") or ""), str(args.get("key") or ""), args.get("value"), args.get("previous")
    known = {(m["store"], m["key"]) for m in SETTINGS.values()} | {("server", "active_persona"), ("page", "fontsize")}
    if (store, key) not in known:
        return {"error": "That is not a setting I change."}
    if store == "server":
        _set_server(session, key, value)
    undo = {"tool": "set_setting", "arguments": {"store": store, "key": key, "value": previous, "previous": value}}
    return {"label": f"Changed the setting “{key}”", "undo": undo, "page": {"key": key, "value": value} if store == "page" else None}


def _open_study(session: Session, args: dict) -> dict:
    from tessellate.core.database import Document

    doc = session.get(Document, int(args.get("document_id") or 0))
    if doc is None or doc.deleted_at is not None:
        return {"error": "That saved set could not be found."}
    return {"label": f"Reopened “{doc.title}”", "open": {"kind": str(args.get("kind") or "deck"), "id": doc.id, "title": doc.title.split(": ", 1)[-1], "retake": str(args.get("retake") or "")}}


def run_step(session: Session, name: str, args: dict) -> dict:
    """Run one of `OWN_STEPS`; a refusal is `{"error"}`, as every step's."""
    return {"rename_board": _rename_board, "copy_board": _copy_board, "export_note": _export_note, "set_setting": _set_setting, "open_study": _open_study}[name](session, args)


__all__ = ["INTENTS", "OWN_STEPS", "SETTINGS", "plan", "read", "run_step", "json"]
